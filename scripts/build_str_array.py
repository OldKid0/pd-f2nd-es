"""
build_str_array.py — Construye un STRA (.STR) a partir de una plantilla y un JSON de parche.

Contexto:
    Un archivo STRA (Project DIVA) es una tabla de strings con:
      - cabecera de 64 bytes
      - tabla de entradas (offset u32, sid u32) * count + 1 centinela (0,0)
      - pool de strings UTF-8 con terminador NUL
      - sección POF0: offsets relativos codificados en delta (LE)
      - sección ENRS: pistas de byteswap para PS3 (LE) — opcional
      - marcador EOFC
    Ver docs/BINARY_FORMATS.md para el detalle byte a byte.

Comportamiento:
    - Mantiene el orden original de strings (agrupados por offset) para que la
      recompresión de PSARC se parezca a la original.
    - NO cambia count: si el parche no añade entradas, las secciones POF0 y ENRS
      se copian tal cual desde la plantilla (desplazadas por delta).
    - Si el parche añade entradas nuevas, este script NO sirve: usa build_v4.py
      que reconstruye POF0 y ENRS correctamente.

Uso:
    python build_str_array.py OUT.STR [patch.json] [--template TPL.bin]
"""
import argparse
import hashlib
import json
import os
import struct
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

# Ruta por defecto a la plantilla original (inglés). Se puede sobreescribir
# con --template o la variable de entorno DIVA_STRA_TEMPLATE.
DEFAULT_TEMPLATE = os.environ.get("DIVA_STRA_TEMPLATE", "work/STR_ARRAY_EN_dec.bin")

# Alineación del inicio de POF0 al final del pool (32 bytes en el juego base).
ALIGN = int(os.environ.get("DIVA_ALIGN", "32"))


def parse_stra(data):
    """Lee un STRA Little-Endian y devuelve [(sid, offset, texto), ...].

    Asume: magic 'STRA', count en 0x40, table_start en 0x44 == 0x80.
    Los textos se decodifican como UTF-8 y terminan en NUL.
    """
    assert data[:4] == b"STRA", "Not a STRA file"
    count = struct.unpack_from("<I", data, 0x40)[0]
    table_start = 0x80
    entries = []
    for i in range(count):
        off, sid = struct.unpack_from("<II", data, table_start + i * 8)
        end = data.find(b"\x00", off)
        assert end != -1, f"Missing NUL for id {sid}"
        entries.append((sid, off, data[off:end].decode("utf-8")))
    return entries


def build(template, patches=None):
    """Reconstruye el STRA aplicando `patches` (dict id_str -> texto).

    - `template`: bytes del STRA original (Little-Endian).
    - `patches`: { "id": "texto nuevo" }. Las claves deben ser str para
      encajar con `patches.get(str(sid))`.
    """
    patches = patches or {}
    count = struct.unpack_from("<I", template, 0x40)[0]
    entries = parse_stra(template)
    assert len(entries) == count

    # Agrupar entradas por offset original: si varias comparten offset
    # (strings idénticos deduplicados), se emite una sola vez y todas
    # apuntan al mismo hueco. Preserva el orden relativo del pool original.
    groups = {}
    for idx, (sid, off, text) in enumerate(entries):
        groups.setdefault(off, []).append(idx)
    order = sorted(groups)

    # table_end incluye +1 entrada centinela (0,0) al final.
    table_end = 0x80 + (count + 1) * 8
    assert min(order) == table_end, (hex(min(order)), hex(table_end))

    pool = bytearray()
    text_to_off = {}
    new_offsets = [0] * count

    def emit(text):
        # Deduplicación: si dos textos son idénticos, comparten offset.
        raw = text.encode("utf-8") + b"\x00"
        off = text_to_off.get(raw)
        if off is None:
            off = table_end + len(pool)
            text_to_off[raw] = off
            pool.extend(raw)
        return off

    for off in order:
        for idx in groups[off]:
            sid, _, text = entries[idx]
            new_text = patches.get(str(sid), patches.get(sid, text))
            new_offsets[idx] = emit(new_text)

    # Alinear el inicio de POF0. El resto del archivo (POF0 + ENRS + EOFC)
    # no cambia de contenido porque count no cambia, así que se copia tal cual
    # desde `template` desplazado por delta.
    orig_pof0 = template.find(b"POF0")
    assert orig_pof0 != -1
    new_pof0 = table_end + len(pool)
    while new_pof0 % ALIGN:
        new_pof0 += 1
    delta = new_pof0 - orig_pof0

    # Campos del header que dependen del tamaño total y del offset de POF0.
    # 0x04 = total_size - 0x60; 0x14 = pof0_offset - 0x40 (ambos LE).
    header = bytearray(template[:0x40])
    h04 = struct.unpack_from("<I", header, 0x04)[0]
    h14 = struct.unpack_from("<I", header, 0x14)[0]
    struct.pack_into("<I", header, 0x04, h04 + delta)
    struct.pack_into("<I", header, 0x14, h14 + delta)

    # Tabla nueva: cabecera de 64 bytes (count, table_start, padding) + entradas
    # + centinela (0,0) de 8 bytes.
    table = bytearray(template[0x40:0x80])
    for idx in range(count):
        sid, _, _ = entries[idx]
        table.extend(struct.pack("<II", new_offsets[idx], sid))
    table.extend(b"\x00" * 8)

    out = bytearray()
    out.extend(header)
    out.extend(table)
    out.extend(pool)
    # Padding hasta el POF0 alineado.
    out.extend(b"\x00" * (new_pof0 - (table_end + len(pool))))
    # Cola original: POF0 + ENRS + EOFC, desplazada por delta.
    out.extend(template[new_pof0 - delta:])
    return bytes(out)


def main():
    ap = argparse.ArgumentParser(description="Construye un STRA desde plantilla + JSON de parches")
    ap.add_argument("output", help="Archivo .STR de salida")
    ap.add_argument("patches", nargs="?", help="JSON plano id->texto")
    ap.add_argument("--template", default=DEFAULT_TEMPLATE, help="Plantilla .bin/.STR base")
    args = ap.parse_args()

    template = open(args.template, "rb").read()
    patches = None
    if args.patches:
        patches = json.load(open(args.patches, encoding="utf-8"))
    out = build(template, patches)
    with open(args.output, "wb") as f:
        f.write(out)
    print(f"written {args.output}: {len(out)} bytes (template {len(template)} bytes, delta {len(out) - len(template):+d})")
    print("sha256:", hashlib.sha256(out).hexdigest())


if __name__ == "__main__":
    main()