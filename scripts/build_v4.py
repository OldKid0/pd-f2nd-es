import argparse
import hashlib
import math
import os
import re
import struct
import sys
import zlib
from pathlib import Path
from Crypto.Cipher import AES

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(os.environ.get("DIVA_BASE", "."))
W = Path(os.environ.get("DIVA_WORK", str(BASE / "work")))
SRC_PSARC = Path(os.environ.get("DIVA_SRC_PSARC", str(BASE / "data.psarc")))
TPL_STRA = W / "STR_ARRAY_EN_dec.bin"
V3_STRA = W / "STR_ARRAY_EN_v3.STR"
FARC_V4 = W / "pv_721_common_v4.farc"
EXTRA_TXT = W / "pv_721_extra_49_60.txt"
OUT_STRA = W / "STR_ARRAY_EN_v4.STR"
OUT_PVDB = W / "PV_DB_v4.PPR"
OUT_PSARC = W / "data_v4.psarc"

DIVA_KEY = b"file access deny"
ALIGN = 0x20

UI_FIXES = {
    6100002: "Selecci\u00f3n de canci\u00f3n",
    6100004: "Volver a editar",
    6100005: "Repetir",
    6010002: "Sonido botones",
    6010004: "Efectos sonido",
    6010006: "Calibrar tiempo bot\u00f3n",
    6010008: "Autoguardado",
    6010010: "\u2605Cargar partida",
    6010011: "\u2605Borrar partida",
    6010012: "Volver al t\u00edtulo",
    6010015: "Ajustar tiempo Edici\u00f3n",
    6010016: "Tam. pantalla",
    6010018: "Profund. 3D",
    6010020: "Instalar datos",
    6010021: "Vol. m\u00fasica",
    6010022: "Vol. botones",
    6010023: "Vol. efectos",
    6010024: "Calibrar tiempo bot\u00f3n",
    6010025: "Ajustar tiempo Edici\u00f3n",
    6010026: "Ajustar prof. 3D",
    6010028: "Vol. Oportunidad",
    6010029: "Sensibilidad de rasgado",
    6010030: "Reiniciar 3D canci\u00f3n",
    6010032: "T\u00e1ctil trasero",
    6010039: "Opc. de juego",
    6010040: "Opc. de sonido",
    6010041: "Opc. de TV",
    6010042: "Calibraci\u00f3n simple",
    6010043: "Importar edici\u00f3n anterior",
    6010044: "Cross-Save",
    6010045: "S\u00cd",
    6010046: "NO",
    6010050: "Auto",
    6010052: "Sensibilidad desliz.",
    6010056: "Men\u00fa Inicio",
    6010057: "Subt\u00edtulos",
}

def parse_stra(data):
    assert data[:4] == b"STRA", "No es STRA"
    count, tbl = struct.unpack_from("<II", data, 0x40)
    assert tbl == 0x80, f"table_start inesperado: 0x{tbl:x}"
    entries = []
    for i in range(count):
        off, sid = struct.unpack_from("<II", data, tbl + i * 8)
        end = data.find(b"\x00", off)
        assert end != -1, f"Falta NUL en sid={sid}"
        entries.append((sid, off, data[off:end].decode("utf-8")))
    return entries

def build_pof0_diva(ptrs):
    enc = bytearray()
    prev = 0
    for p in ptrs:
        diff = p - prev
        assert diff >= 0 and diff % 4 == 0, f"Delta POF0 invalido: {prev:#x} -> {p:#x}"
        q = diff >> 2
        if q <= 0x3F:
            enc.append(0x40 | q)
        elif q <= 0x3FFF:
            enc.append(0x80 | (q >> 8))
            enc.append(q & 0xFF)
        else:
            assert q <= 0x3FFFFFFF
            enc.append(0xC0 | (q >> 24))
            enc.append((q >> 16) & 0xFF)
            enc.append((q >> 8) & 0xFF)
            enc.append(q & 0xFF)
        prev = p
    total_with_prefix = (4 + len(enc) + 3) & ~3
    body = bytearray(struct.pack("<I", total_with_prefix)) + enc
    while len(body) % 16:
        body.append(0)
    dlen = len(body)
    hdr = b"POF0" + struct.pack("<IIIIII", dlen, 0x20, 0x10000000, 0, dlen, 0) + b"\x00" * 4
    return hdr + bytes(body)

def enc_enrs_int(v):
    if v < 0x40:
        return bytes([v])
    elif v < 0x4000:
        return bytes([0x40 | (v >> 8), v & 0xFF])
    return bytes([0x80 | (v >> 24), (v >> 16) & 0xFF, (v >> 8) & 0xFF, v & 0xFF])

def build_enrs_stra(count):
    body = bytearray(struct.pack("<IIII", 0, 2, 0, 0))
    body.extend(enc_enrs_int(0x00) + enc_enrs_int(1) + enc_enrs_int(0x40) + enc_enrs_int(1) + enc_enrs_int(0x10) + enc_enrs_int(2))
    body.extend(enc_enrs_int(0x40) + enc_enrs_int(1) + enc_enrs_int(0x08) + enc_enrs_int(count) + enc_enrs_int(0x10) + enc_enrs_int(2))
    while len(body) % 16:
        body.append(0)
    dlen = len(body)
    hdr = b"ENRS" + struct.pack("<IIIIII", dlen, 0x20, 0x10000000, 0, dlen, 0) + b"\x00" * 4
    return hdr + bytes(body)

def build_stra_v4(extra_lines):
    tpl = TPL_STRA.read_bytes()
    v3_entries = parse_stra(V3_STRA.read_bytes())
    v3_map = {sid: text for sid, _, text in v3_entries}

    orig_entries = parse_stra(tpl)
    orig_count = len(orig_entries)

    orig_pof0 = tpl.find(b"POF0")
    orig_enrs = tpl.find(b"ENRS", orig_pof0)
    orig_eofc1 = tpl.find(b"EOFC", orig_enrs)
    assert orig_pof0 != -1 and orig_enrs != -1 and orig_eofc1 == len(tpl) - 0x40, (
        f"Secciones inesperadas: POF0={orig_pof0:#x} ENRS={orig_enrs:#x} EOFC={orig_eofc1:#x} len={len(tpl):#x}"
    )

    orig_ptrs = [0x44] + [0x80 + i * 8 for i in range(orig_count)]
    orig_pof0_raw = tpl[orig_pof0:orig_enrs]
    orig_enrs_raw = tpl[orig_enrs:orig_eofc1]
    assert build_pof0_diva(orig_ptrs) == orig_pof0_raw, "POF0 original no coincide byte a byte"
    assert build_enrs_stra(orig_count) == orig_enrs_raw, "ENRS original no coincide byte a byte"
    print(f"POF0 + ENRS verificados byte a byte ({orig_count} entradas).")

    orig_sids = {s for s, _, _ in orig_entries}
    missing_ui = [k for k in UI_FIXES if k not in orig_sids]
    assert not missing_ui, f"IDs UI faltantes: {missing_ui}"
    for k in range(12):
        assert (20021558 + k) not in orig_sids, f"SID {20021558 + k} ya existia"

    merged = []
    inserted = False
    for sid, off, orig_text in orig_entries:
        txt = UI_FIXES.get(sid, v3_map.get(sid, orig_text))
        merged.append((sid, off, txt))
        if sid == 20021557:
            for k in range(12):
                merged.append((20021558 + k, None, extra_lines[k]))
            inserted = True
    assert inserted, "No se encontro 20021557"

    new_count = len(merged)
    assert new_count == orig_count + 12
    table_end = 0x80 + (new_count + 1) * 8

    groups = {}
    for idx, (_, off, _) in enumerate(merged):
        if off is not None:
            groups.setdefault(off, []).append(idx)
    extra_idxs = [idx for idx, (_, off, _) in enumerate(merged) if off is None]

    pool = bytearray()
    text_to_off = {}
    new_offsets = [0] * new_count

    def emit(text):
        raw = text.encode("utf-8") + b"\x00"
        o = text_to_off.get(raw)
        if o is None:
            o = table_end + len(pool)
            text_to_off[raw] = o
            pool.extend(raw)
        return o

    for off in sorted(groups):
        for idx in groups[off]:
            new_offsets[idx] = emit(merged[idx][2])
    for idx in extra_idxs:
        new_offsets[idx] = emit(merged[idx][2])

    new_pof0 = table_end + len(pool)
    while new_pof0 % ALIGN:
        new_pof0 += 1

    new_ptrs = [0x44] + [0x80 + i * 8 for i in range(new_count)]
    new_pof0_raw = build_pof0_diva(new_ptrs)
    new_enrs_raw = build_enrs_stra(new_count)

    tbl = bytearray(tpl[0x40:0x80])
    struct.pack_into("<I", tbl, 0x00, new_count)
    for idx in range(new_count):
        tbl.extend(struct.pack("<II", new_offsets[idx], merged[idx][0]))
    tbl.extend(b"\x00" * 8)

    body = bytearray()
    body.extend(tbl)
    body.extend(pool)
    body.extend(b"\x00" * (new_pof0 - (table_end + len(pool))))
    body.extend(new_pof0_raw)
    body.extend(new_enrs_raw)
    body.extend(tpl[orig_eofc1:])

    total_len = 0x40 + len(body)
    hdr = bytearray(tpl[:0x40])
    struct.pack_into("<I", hdr, 0x04, total_len - 0x60)
    struct.pack_into("<I", hdr, 0x14, new_pof0 - 0x40)

    out = bytes(hdr) + bytes(body)
    assert struct.unpack_from("<I", out, 0x04)[0] == len(out) - 0x60
    assert struct.unpack_from("<I", out, 0x14)[0] == new_pof0 - 0x40
    assert out[new_pof0:new_pof0 + 4] == b"POF0"
    assert out[new_pof0 + len(new_pof0_raw):new_pof0 + len(new_pof0_raw) + 4] == b"ENRS"

    chk = dict((s, t) for s, _, t in parse_stra(out))
    assert len(chk) == new_count == 8489
    for k, v in UI_FIXES.items():
        assert chk[k] == v
    assert chk[20021510] == v3_map[20021510]
    for k in range(12):
        assert chk[20021558 + k] == extra_lines[k]

    OUT_STRA.write_bytes(out)
    print(f"OK STRA: {OUT_STRA} ({len(out)}B, count={new_count}, pof0={len(new_pof0_raw)}B, enrs={len(new_enrs_raw)}B, sha={hashlib.sha256(out).hexdigest()[:16]})")
    return out

def patch_diva_pvdb(orig_bytes):
    assert orig_bytes[:8] == b"DIVAFILE", "pv_db.ppr no es DIVAFILE"
    plen, tlen = struct.unpack("<II", orig_bytes[8:16])
    dec = AES.new(DIVA_KEY, AES.MODE_ECB).decrypt(orig_bytes[16:16 + plen])
    plain = dec[:tlen]
    pad_byte = dec[tlen:tlen + 1] if plen > tlen else b"\x00"
    new_plain, cnt = re.subn(rb"pv_721\.lyric\.num=48(?=\r|\n|$)", b"pv_721.lyric.num=60", plain)
    assert cnt == 1, f"Se esperaba 1 coincidencia de pv_721.lyric.num=48, halladas {cnt}"
    new_tlen = len(new_plain)
    new_plen = (new_tlen + 15) & ~15
    enc = AES.new(DIVA_KEY, AES.MODE_ECB).encrypt(new_plain + pad_byte * (new_plen - new_tlen))
    out = b"DIVAFILE" + struct.pack("<II", new_plen, new_tlen) + enc
    chk = AES.new(DIVA_KEY, AES.MODE_ECB).decrypt(out[16:16 + new_plen])[:new_tlen]
    assert chk == new_plain
    OUT_PVDB.write_bytes(out)
    print(f"OK PV_DB: {OUT_PVDB} ({len(out)}B, tlen={new_tlen}, pad={pad_byte.hex()})")
    return out

def patch_psarc_multi(src_path, out_path, repl_by_name):
    def unp(e):
        return (bytes(e[:16]), struct.unpack_from(">I", e, 16)[0], int.from_bytes(e[20:25], "big"), int.from_bytes(e[25:30], "big"))
    def pck(md5, zi, us, off):
        return md5 + struct.pack(">I", zi) + us.to_bytes(5, "big") + off.to_bytes(5, "big")
    def consumed(zi, us, zls, blk):
        nb = math.ceil(us / blk) if us else 0
        return sum((min(blk, us - k * blk) if zls[zi + k] == 0 else zls[zi + k]) for k in range(nb))
    def read_entry(f, e, zls, blk):
        _, zi, us, off = unp(e)
        nb = math.ceil(us / blk) if us else 0
        f.seek(off)
        res = bytearray()
        for k in range(nb):
            zl = zls[zi + k]
            rl = min(blk, us - k * blk)
            chunk = f.read(rl if zl == 0 else zl)
            assert len(chunk) == (rl if zl == 0 else zl)
            res.extend(chunk if (zl == 0 or zl == rl) else zlib.decompress(chunk))
        assert len(res) == us
        return bytes(res)

    src_size = src_path.stat().st_size
    with open(src_path, "rb") as src:
        header = bytearray(src.read(32))
        assert header[:4] == b"PSAR"
        old_toc_len = struct.unpack_from(">I", header, 12)[0]
        N = struct.unpack_from(">I", header, 20)[0]
        blk = struct.unpack_from(">I", header, 24)[0]
        toc_body = src.read(old_toc_len - 32)
        es = N * 30
        zl_cnt = (old_toc_len - 32 - es) // 2
        zlens = list(struct.unpack(f">{zl_cnt}H", toc_body[es:]))
        parsed = [unp(toc_body[i * 30:(i + 1) * 30]) for i in range(N)]
        paths = read_entry(src, toc_body[:30], zlens, blk).decode("utf-8").split("\n")
        assert len(paths) == N - 1

        end_chk, seen_chk = old_toc_len, set()
        for i in range(N):
            key = parsed[i][1:]
            if key in seen_chk:
                continue
            seen_chk.add(key)
            end_chk += consumed(key[0], key[1], zlens, blk)
        assert end_chk == src_size, f"Origen mismatch: {end_chk} vs {src_size}"

        targets, target_names = {}, {}
        for wanted, builder in repl_by_name.items():
            wl = wanted.lower()
            hits = [i for i, p in enumerate(paths, 1) if p.lower() == wl or p.lower().endswith("/" + wl)]
            assert len(hits) == 1, f"Coincidencias para {wanted}: {hits}"
            idx = hits[0]
            orig_data = read_entry(src, toc_body[idx * 30:(idx + 1) * 30], zlens, blk)
            new_data = builder(orig_data) if callable(builder) else builder
            targets[idx] = new_data
            target_names[idx] = paths[idx - 1]
            print(f"  target[{idx}] {paths[idx - 1]}: {len(orig_data)}B -> {len(new_data)}B")

        target_keys = {parsed[idx][1:]: idx for idx in targets}
        for i in range(N):
            if i not in targets and parsed[i][1:] in target_keys:
                raise AssertionError(f"Entrada compartida {i} con target {target_keys[parsed[i][1:]]}")

        uniq = {}
        for i in range(N):
            uniq.setdefault(parsed[i][1:], []).append(i)
        segs = sorted(uniq.items(), key=lambda kv: kv[0][2])

        planned = []
        for (old_zi, old_us, old_off), idxs in segs:
            hit = [i for i in idxs if i in targets]
            if hit:
                assert len(hit) == 1 and len(idxs) == 1
                pdata = targets[hit[0]]
                new_nb = math.ceil(len(pdata) / blk) if len(pdata) else 0
                zls_t, raws_t = [], []
                for k in range(new_nb):
                    b = pdata[k * blk:(k + 1) * blk]
                    c = zlib.compress(b, 9)
                    if len(c) < len(b):
                        zls_t.append(len(c))
                        raws_t.append(c)
                    else:
                        zls_t.append(0)
                        raws_t.append(b)
                planned.append(("patch", idxs, len(pdata), zls_t, raws_t, old_off, 0))
            else:
                old_nb = math.ceil(old_us / blk) if old_us else 0
                zls_t = zlens[old_zi:old_zi + old_nb]
                comp_len = consumed(old_zi, old_us, zlens, blk)
                planned.append(("copy", idxs, old_us, zls_t, None, old_off, comp_len))

        total_zls = sum(len(x[3]) for x in planned)
        new_toc_len = 32 + es + total_zls * 2
        struct.pack_into(">I", header, 12, new_toc_len)
        new_zlens = []
        new_entries = [None] * N
        cur_zi, cur_off = 0, new_toc_len
        for kind, idxs, us, zls_t, raws_t, old_off, comp_len in planned:
            for i in idxs:
                new_entries[i] = (parsed[i][0], cur_zi, us, cur_off)
            new_zlens.extend(zls_t)
            cur_zi += len(zls_t)
            cur_off += sum(len(x) for x in raws_t) if kind == "patch" else comp_len

        print(f"Escribiendo {out_path} ({cur_off}B, delta={cur_off - src_size:+d}B)...")
        with open(out_path, "wb") as dst:
            dst.write(header)
            for i in range(N):
                dst.write(pck(*new_entries[i]))
            dst.write(struct.pack(f">{len(new_zlens)}H", *new_zlens))
            buf_start, buf_len = None, 0
            def flush_copy():
                nonlocal buf_start, buf_len
                if buf_len <= 0:
                    return
                src.seek(buf_start)
                rem = buf_len
                while rem > 0:
                    ch = src.read(min(8 * 1024 * 1024, rem))
                    assert ch
                    dst.write(ch)
                    rem -= len(ch)
                buf_start, buf_len = None, 0

            for kind, idxs, us, zls_t, raws_t, old_off, comp_len in planned:
                if kind == "patch":
                    flush_copy()
                    for b in raws_t:
                        dst.write(b)
                else:
                    if buf_start is not None and buf_start + buf_len == old_off:
                        buf_len += comp_len
                    else:
                        flush_copy()
                        buf_start, buf_len = old_off, comp_len
            flush_copy()

    actual = out_path.stat().st_size
    assert actual == cur_off, f"Size mismatch: {actual} vs {cur_off}"
    with open(out_path, "rb") as out, open(src_path, "rb") as orig:
        assert out.read(32) == header
        otoc = out.read(new_toc_len - 32)
        ozls = list(struct.unpack(f">{len(new_zlens)}H", otoc[es:]))
        assert ozls == new_zlens
        seen2, ez, eo = set(), 0, new_toc_len
        for i in range(N):
            _, zi, us, off = unp(otoc[i * 30:(i + 1) * 30])
            key = (zi, us, off)
            if key in seen2:
                continue
            seen2.add(key)
            assert zi == ez and off == eo
            ez += math.ceil(us / blk) if us else 0
            eo += consumed(zi, us, ozls, blk)
        oman = read_entry(out, otoc[:30], ozls, blk).decode("utf-8").split("\n")
        assert len(oman) == N - 1 and ez == len(ozls) and eo == actual
        md5_err = sum(1 for i in range(1, N) if unp(otoc[i * 30:(i + 1) * 30])[0] != hashlib.md5(oman[i - 1].upper().encode()).digest())
        assert md5_err == 0, f"md5_err={md5_err}"
        for idx, pdata in targets.items():
            got = read_entry(out, otoc[idx * 30:(idx + 1) * 30], ozls, blk)
            assert got == pdata, f"Mismatch target {idx}"
            print(f"  VERIFY OK [{idx}] {target_names[idx]} sha256={hashlib.sha256(got).hexdigest()[:16]}")
        for j in (0, 1, 5711, 5713, 6000, 9000, 9557, 9559, 10342):
            if j in targets:
                continue
            assert read_entry(out, otoc[j * 30:(j + 1) * 30], ozls, blk) == read_entry(orig, toc_body[j * 30:(j + 1) * 30], zlens, blk)
    print(f"BUILD V4 OK -> {out_path} ({actual}B)")

def main():
    ap = argparse.ArgumentParser(description="Genera STR_ARRAY_EN_v4.STR, PV_DB_v4.PPR y data_v4.psarc")
    ap.add_argument("--base", default=os.environ.get("DIVA_BASE", "."), help="Carpeta base del proyecto")
    ap.add_argument("--work", default=None, help="Carpeta de trabajo (default: <base>/work)")
    ap.add_argument("--src-psarc", default=None, help="data.psarc original (default: <base>/data.psarc)")
    args = ap.parse_args()

    global BASE, W, SRC_PSARC, TPL_STRA, V3_STRA, FARC_V4, EXTRA_TXT, OUT_STRA, OUT_PVDB, OUT_PSARC
    BASE = Path(args.base)
    W = Path(args.work) if args.work else BASE / "work"
    SRC_PSARC = Path(args.src_psarc) if args.src_psarc else BASE / "data.psarc"
    TPL_STRA = W / "STR_ARRAY_EN_dec.bin"
    V3_STRA = W / "STR_ARRAY_EN_v3.STR"
    FARC_V4 = W / "pv_721_common_v4.farc"
    EXTRA_TXT = W / "pv_721_extra_49_60.txt"
    OUT_STRA = W / "STR_ARRAY_EN_v4.STR"
    OUT_PVDB = W / "PV_DB_v4.PPR"
    OUT_PSARC = W / "data_v4.psarc"

    assert FARC_V4.exists(), f"Falta {FARC_V4}"
    if EXTRA_TXT.exists():
        raw_lines = [l.rstrip("\r\n") for l in EXTRA_TXT.read_text(encoding="utf-8-sig").splitlines()]
        non_empty = [l for l in raw_lines if l.strip()]
        extra = non_empty if len(non_empty) == 12 else raw_lines[:12]
        assert len(extra) == 12, f"{EXTRA_TXT.name} debe tener 12 lineas (halladas {len(extra)})"
        print(f"Cargadas 12 lineas extra desde {EXTRA_TXT.name}")
    else:
        extra = [""] * 12
        print("Aviso: no existe pv_721_extra_49_60.txt; 20021558..20021569 iran vacias por ahora.")

    stra_v4 = build_stra_v4(extra)
    farc_v4 = FARC_V4.read_bytes()
    patch_psarc_multi(SRC_PSARC, OUT_PSARC, {
        "str_array_en.str": stra_v4,
        "pv_721_common.farc": farc_v4,
        "pv_db.ppr": patch_diva_pvdb,
    })

if __name__ == "__main__":
    main()
