"""
rebuild_dlc_str.py — Reconstruye un DLC .str (Big-Endian + DIVAFILE AES).

Diferencias respecto al juego base:
    - El STRA interno del DLC es **Big-Endian** (>) para count y entradas,
      mientras que los campos 0x04 y 0x14 del header siguen siendo Little-Endian.
    - El archivo externo es DIVAFILE: 'DIVAFILE' + (plen u32 LE, tlen u32 LE)
      + ciphertext AES-128-ECB con la clave pública b"file access deny".
    - No hay ENRS: el DLC no lo necesita.
    - POF0 NO se reconstruye: se copia tal cual del original. En pruebas vimos que
      el cuerpo de POF0 tiene un campo en +0x10 que no reprodujimos exactamente;
      copiarlo es seguro porque POF0 solo apunta a la tabla (0x80+i*8), que no
      cambia de sitio al no cambiar count.

Este script hace SIEMPRE un round-trip (rebuild sin parches) antes de escribir.
Si el round-trip no es byte a byte idéntico al original, aborta: no toca nada.
Esto es obligatorio para detectar formatos raros antes de corromper un DLC.

Uso:
    python rebuild_dlc_str.py ORIGINAL.str [--patch dlcXXX_es.json] [--out SALIDA.str]
    Sin --patch: solo round-trip (validación, sin escribir).
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path
from Crypto.Cipher import AES

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# Clave AES-128-ECB pública del formato DIVAFILE (comunidad de modding).
DIVA_KEY = b"file access deny"

# Alineación del inicio de POF0 dentro del STRA del DLC (múltiplo de 16).
ALIGN = 0x10


def decrypt_diva(raw):
    """Devuelve (plain, pad_byte) desde un DIVAFILE.

    Si el archivo no empieza por b'DIVAFILE', se asume texto plano y pad=0.
    `pad_byte` es el byte con el que se rellena hasta múltiplo de 16 al cifrar;
    se conserva para re-cifrar igual y no cambiar el tamaño de salida.
    """
    if raw[:8] != b"DIVAFILE":
        return raw, b"\x00"
    plen, tlen = struct.unpack("<II", raw[8:16])
    dec = AES.new(DIVA_KEY, AES.MODE_ECB).decrypt(raw[16:16+plen])
    pad = dec[tlen:tlen+1] if plen > tlen else b"\x00"
    return dec[:tlen], pad


def encrypt_diva(plain, pad_byte):
    """Envuelve `plain` en DIVAFILE con AES-128-ECB y `pad_byte` hasta +16."""
    plen = (len(plain) + 15) & ~15
    enc = AES.new(DIVA_KEY, AES.MODE_ECB).encrypt(plain + pad_byte * (plen - len(plain)))
    return b"DIVAFILE" + struct.pack("<II", plen, len(plain)) + enc


def parse_stra_be(data):
    """Lee un STRA Big-Endian (formato DLC). Devuelve (entries, count)."""
    assert data[:4] == b"STRA"
    count = struct.unpack_from(">I", data, 0x40)[0]
    tbl = struct.unpack_from(">I", data, 0x44)[0]
    assert tbl == 0x80, f"table_start inesperado: {tbl:#x}"
    entries = []
    for i in range(count):
        off, sid = struct.unpack_from(">II", data, 0x80 + i*8)
        end = data.find(b"\x00", off)
        assert end != -1, f"Falta NUL sid={sid}"
        entries.append((sid, off, data[off:end].decode("utf-8")))
    return entries, count


def detect_layout(data, count):
    """Detecta gap (0 u 8) entre tabla y pool, y los límites de POF0.

    - gap: bytes entre la tabla (0x80 + count*8) y el primer offset del pool.
      En los DLC vimos 0 u 8 (siempre ceros). Se respeta el del original.
    - pof0 / pof0_end: offset de inicio y fin (exclusivo) del bloque POF0,
      usando el dlen del header (LE) para saltarlo entero.
    """
    table_end = 0x80 + count * 8
    offs = [off for _, off, _ in parse_stra_be(data)[0]]
    gap = min(offs) - table_end
    assert gap in (0, 8), f"gap inesperado: {gap}"
    pof0 = data.find(b"POF0")
    dlen = struct.unpack_from("<I", data, pof0 + 4)[0]
    hlen = struct.unpack_from("<I", data, pof0 + 8)[0]
    pof0_end = pof0 + hlen + dlen
    return gap, pof0, pof0_end


def build_stra_be(data, patches, gap, orig_pof0, orig_pof0_end):
    """Reconstruye el STRA Big-Endian aplicando `patches`.

    `orig_pof0` y `orig_pof0_end` son los límites del POF0 original; se copia
    tal cual. Todo lo que va DESPUÉS de POF0 (tail) también se copia igual,
    porque no depende del pool de strings.
    """
    entries, count = parse_stra_be(data)
    table_end = 0x80 + count * 8
    orig_pof0_raw = data[orig_pof0:orig_pof0_end]
    tail = data[orig_pof0_end:]

    groups = {}
    for idx, (sid, off, txt) in enumerate(entries):
        groups.setdefault(off, []).append(idx)
    order = sorted(groups)

    pool = bytearray()
    text_to_off = {}
    new_offsets = [0] * count

    def emit(text):
        raw = text.encode("utf-8") + b"\x00"
        o = text_to_off.get(raw)
        if o is None:
            # gap se respeta: el primer offset del pool empieza después del gap.
            o = table_end + gap + len(pool)
            text_to_off[raw] = o
            pool.extend(raw)
        return o

    for off in order:
        for idx in groups[off]:
            sid, _, txt = entries[idx]
            new_txt = patches.get(str(sid), patches.get(sid, txt))
            new_offsets[idx] = emit(new_txt)

    # Alinear el inicio de POF0 a múltiplo de 16 rellenando con ceros.
    new_pof0_off_raw = table_end + gap + len(pool)
    pad_to_align = (-new_pof0_off_raw) % ALIGN
    new_pof0_off = new_pof0_off_raw + pad_to_align

    # Tabla BE: cabecera (count, table_start=0x80) + entradas + gap (ceros).
    tbl = bytearray(data[0x40:0x80])
    struct.pack_into(">I", tbl, 0, count)
    struct.pack_into(">I", tbl, 4, 0x80)
    for idx in range(count):
        tbl.extend(struct.pack(">II", new_offsets[idx], entries[idx][0]))
    tbl.extend(b"\x00" * gap)

    body = bytearray()
    body.extend(tbl)
    body.extend(pool)
    body.extend(b"\x00" * pad_to_align)
    body.extend(orig_pof0_raw)   # POF0 intacto (ver docstring del módulo)
    body.extend(tail)            # cola original intacta (normalmente padding+EOFC)

    # 0x04 = total_size - 0x60; 0x14 = pof0_offset - 0x40 (ambos LE).
    total_len = 0x40 + len(body)
    hdr = bytearray(data[:0x40])
    struct.pack_into("<I", hdr, 0x04, total_len - 0x60)
    struct.pack_into("<I", hdr, 0x14, new_pof0_off - 0x40)
    out = bytes(hdr) + bytes(body)
    assert struct.unpack_from("<I", out, 0x04)[0] == len(out) - 0x60
    assert struct.unpack_from("<I", out, 0x14)[0] == new_pof0_off - 0x40
    return out


def main():
    ap = argparse.ArgumentParser(description="Reconstruye un DLC .str Big-Endian + DIVAFILE")
    ap.add_argument("src", help="DLC original .str")
    ap.add_argument("--patch", help="JSON id->texto en español")
    ap.add_argument("--out", help="Salida .str")
    args = ap.parse_args()
    src = Path(args.src)
    raw = src.read_bytes()
    plain, pad = decrypt_diva(raw)
    entries, count = parse_stra_be(plain)
    gap, pof0, pof0_end = detect_layout(plain, count)

    # Round-trip OBLIGATORIO: si no sale idéntico, el layout no es el esperado
    # y no debemos seguir. Mejor detectar antes que corromper un DLC.
    rebuilt = build_stra_be(plain, {}, gap, pof0, pof0_end)
    if rebuilt != plain:
        diff = next((i for i, (a, b) in enumerate(zip(plain, rebuilt)) if a != b), None)
        print(f"ABORT round-trip: len orig={len(plain)} new={len(rebuilt)} diff_at={diff} gap={gap} pof0={pof0:#x} pof0_end={pof0_end:#x}")
        sys.exit(2)

    print(f"Round-trip OK: count={count} gap={gap} pof0={pof0:#x} pof0_end={pof0_end:#x} tail_len={len(plain)-pof0_end} sha256={hashlib.sha256(plain).hexdigest()[:16]}")
    if not args.patch:
        print("Sin --patch: solo round-trip.")
        return
    patches = json.loads(Path(args.patch).read_text(encoding="utf-8"))
    new_plain = build_stra_be(plain, patches, gap, pof0, pof0_end)
    new_raw = encrypt_diva(new_plain, pad)
    out = Path(args.out) if args.out else src.with_suffix(".patched.str")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(new_raw)
    print(f"Escrito {out} ({len(new_raw)}B) sha256={hashlib.sha256(new_raw).hexdigest()[:16]}")


if __name__ == "__main__":
    main()