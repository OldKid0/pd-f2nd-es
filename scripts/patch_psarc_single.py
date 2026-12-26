import argparse
import hashlib
import math
import os
import struct
import sys
import zlib

sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

DEFAULT_BASE = os.environ.get("DIVA_BASE", ".")
DEFAULT_SRC = os.environ.get("DIVA_SRC_PSARC", os.path.join(DEFAULT_BASE, "data.psarc"))
DEFAULT_BLOCK = int(os.environ.get("DIVA_BLOCK", "65536"))
DEFAULT_N = int(os.environ.get("DIVA_N", "10343"))
DEFAULT_TARGET = int(os.environ.get("DIVA_TARGET", "5712"))

SRC = DEFAULT_SRC
BLOCK = DEFAULT_BLOCK
N = DEFAULT_N
TARGET = DEFAULT_TARGET
HEADER_SIZE = 32
ENTRIES_SIZE = N * 30
ZLENS_OFF = HEADER_SIZE + ENTRIES_SIZE

def unpack(e):
    return (bytes(e[:16]), struct.unpack_from(">I", e, 16)[0], int.from_bytes(e[20:25], "big"), int.from_bytes(e[25:30], "big"))

def pack(md5, zi, us, off):
    return md5 + struct.pack(">I", zi) + us.to_bytes(5, "big") + off.to_bytes(5, "big") if zi < 2**32 and us < 2**40 and off < 2**40 else None

def main():
    ap = argparse.ArgumentParser(description="Reemplaza una entrada de data.psarc")
    ap.add_argument("--base", default=os.environ.get("DIVA_BASE", "."), help="Carpeta base del proyecto")
    ap.add_argument("--src", default=None, help="data.psarc original")
    ap.add_argument("--patch", default=None, help="Archivo .STR a inyectar")
    ap.add_argument("--out", default=None, help="data.psarc de salida")
    ap.add_argument("--block", type=int, default=None)
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--target", type=int, default=None)
    ap.add_argument("--expected-sha256", default=None)
    args = ap.parse_args()

    global SRC, BLOCK, N, TARGET, ENTRIES_SIZE, ZLENS_OFF
    SRC = args.src if args.src else os.path.join(args.base, "data.psarc")
    if args.block is not None:
        BLOCK = args.block
    if args.n is not None:
        N = args.n
    if args.target is not None:
        TARGET = args.target
    ENTRIES_SIZE = N * 30
    ZLENS_OFF = HEADER_SIZE + ENTRIES_SIZE

    if args.patch is None:
        args.patch = os.path.join(args.base, "work", "STR_ARRAY_EN_test_melt.STR")
    if args.out is None:
        args.out = os.path.join(args.base, "work", "data_test_melt_zlib.psarc")

    src = open(SRC, "rb")
    header = bytearray(src.read(HEADER_SIZE))
    assert header[:4] == b"PSAR"
    old_toc_length = struct.unpack_from(">I", header, 12)[0]
    assert struct.unpack_from(">I", header, 20)[0] == N
    assert struct.unpack_from(">I", header, 24)[0] == BLOCK
    old_data_start = old_toc_length
    toc_body = src.read(old_data_start - HEADER_SIZE)
    assert len(toc_body) == old_toc_length - HEADER_SIZE
    entries = [toc_body[i * 30:(i + 1) * 30] for i in range(N)]
    old_zlen_count = (old_data_start - HEADER_SIZE - ENTRIES_SIZE) // 2
    assert old_data_start - HEADER_SIZE - ENTRIES_SIZE == old_zlen_count * 2
    zlens = list(struct.unpack(f">{old_zlen_count}H", toc_body[ENTRIES_SIZE:]))
    parsed = [unpack(e) for e in entries]
    orig_toc_body = bytes(toc_body)
    orig_zlens = list(zlens)

    _, old_zi, old_us, old_off = parsed[TARGET]
    old_nb = math.ceil(old_us / BLOCK)
    old_zl = zlens[old_zi:old_zi + old_nb]
    old_comp = sum(BLOCK if zl == 0 else zl for zl in old_zl)
    print(f"target[{TARGET}] zIndex={old_zi} uncomp={old_us} offset={old_off} blocks={old_nb} zLengths={old_zl} comp={old_comp}")

    patch_data = open(args.patch, "rb").read()
    new_us = len(patch_data)
    new_nb = math.ceil(new_us / BLOCK)
    new_zl = []
    new_raw_blocks = []
    for k in range(new_nb):
        b = patch_data[k * BLOCK:(k + 1) * BLOCK]
        c = zlib.compress(b, 9)
        if len(c) < len(b):
            new_zl.append(len(c))
            new_raw_blocks.append(c)
        else:
            new_zl.append(0)
            new_raw_blocks.append(b)
    new_comp = sum(len(x) for x in new_raw_blocks)
    extra_blocks = new_nb - old_nb
    new_data_shift = 2 * extra_blocks
    delta = new_data_shift + (new_comp - old_comp)
    print(f"new patch: uncomp={new_us} blocks={new_nb} zLengths={new_zl} comp={new_comp} extra_zLengths={extra_blocks:+d} data_delta={delta:+d}")

    def consumed(zi, us, zls):
        return sum(BLOCK if zls[zi + k] == 0 else zls[zi + k] for k in range(math.ceil(us / BLOCK)))

    zlens[old_zi:old_zi + old_nb] = new_zl
    new_zlen_count = len(zlens)
    assert new_zlen_count == old_zlen_count + extra_blocks
    struct.pack_into(">I", header, 12, old_toc_length + new_data_shift)
    new_data_start = old_toc_length + new_data_shift

    new_entries = [None] * N
    seen = {}
    for i, (md5, zi, us, off) in enumerate(parsed):
        key = (zi, us, off)
        if key in seen:
            new_entries[i] = seen[key]
            continue
        if i == TARGET:
            val = (old_zi, new_us, old_off + new_data_shift)
        else:
            nzi = zi + extra_blocks if zi >= old_zi + old_nb else zi
            noff = off + new_data_shift + (new_comp - old_comp if off > old_off else 0)
            val = (nzi, us, noff)
        assert pack(md5, *val) is not None
        seen[key] = val
        new_entries[i] = val

    new_toc_body = bytearray(ENTRIES_SIZE + new_zlen_count * 2)
    for i in range(N):
        md5, _, _, _ = parsed[i]
        new_toc_body[i * 30:(i + 1) * 30] = pack(md5, *new_entries[i])
    new_toc_body[ENTRIES_SIZE:] = struct.pack(f">{new_zlen_count}H", *zlens)

    uniq_offs = []
    seen_unique = set()
    for i in range(N):
        key = parsed[i][1:]
        if key not in seen_unique:
            seen_unique.add(key)
            uniq_offs.append(new_entries[i][2])
    assert all(uniq_offs[k] < uniq_offs[k + 1] for k in range(len(uniq_offs) - 1))

    with open(args.out, "wb") as dst:
        dst.write(header)
        dst.write(new_toc_body)
        src.seek(old_data_start)
        remaining = old_off - old_data_start
        while remaining > 0:
            chunk = src.read(min(8 * 1024 * 1024, remaining))
            assert chunk
            dst.write(chunk)
            remaining -= len(chunk)
        for b in new_raw_blocks:
            dst.write(b)
        src.seek(old_off + old_comp)
        while True:
            chunk = src.read(8 * 1024 * 1024)
            if not chunk:
                break
            dst.write(chunk)
    src.close()

    old_size = os.path.getsize(SRC)
    actual_size = os.path.getsize(args.out)
    print(f"output size {actual_size} expected {old_size + delta} match {actual_size == old_size + delta}")
    assert actual_size == old_size + delta

    out = open(args.out, "rb")
    assert out.read(HEADER_SIZE) == header
    out_toc_body = out.read(new_data_start - HEADER_SIZE)
    assert out_toc_body == new_toc_body
    out_zlens = list(struct.unpack(f">{new_zlen_count}H", out_toc_body[ENTRIES_SIZE:]))
    assert out_zlens == zlens

    def decompress(f, e, zls):
        _, zi, us, off = unpack(e)
        nb = math.ceil(us / BLOCK)
        f.seek(off)
        res = bytearray()
        for k in range(nb):
            zl = zls[zi + k]
            raw_len = min(BLOCK, us - k * BLOCK)
            read_len = raw_len if zl == 0 else zl
            chunk = f.read(read_len)
            assert len(chunk) == read_len
            if zl == 0 or zl == raw_len:
                res.extend(chunk)
            else:
                d = zlib.decompress(chunk)
                assert len(d) == raw_len
                res.extend(d)
        assert len(res) == us
        return bytes(res)

    seen2 = set()
    ez = 0
    eo = new_data_start
    for i in range(N):
        _, zi, us, off = unpack(out_toc_body[i * 30:(i + 1) * 30])
        key = (zi, us, off)
        if key in seen2:
            continue
        seen2.add(key)
        assert zi == ez, (i, zi, ez)
        assert off == eo, (i, off, eo)
        ez += math.ceil(us / BLOCK)
        eo += consumed(zi, us, out_zlens)
    man = decompress(out, out_toc_body[0:30], out_zlens)
    paths = man.decode("utf-8").split("\n")
    assert len(paths) == N - 1
    md5_err = sum(1 for i in range(1, N) if unpack(out_toc_body[i * 30:(i + 1) * 30])[0] != hashlib.md5(paths[i - 1].upper().encode()).digest())
    print(f"consistency: tocLength={new_data_start} zLengths={ez}/{len(out_zlens)} end={eo}/{actual_size} md5_err={md5_err}")
    assert ez == len(out_zlens) and eo == actual_size and md5_err == 0

    orig = open(SRC, "rb")
    for j in (0, 1, 5711, 5712, 5713, 6000, 9000, 10342):
        d = decompress(out, out_toc_body[j * 30:(j + 1) * 30], out_zlens)
        if j == TARGET:
            assert d == patch_data
            assert args.expected_sha256 is None or hashlib.sha256(d).hexdigest() == args.expected_sha256
        else:
            assert d == decompress(orig, orig_toc_body[j * 30:(j + 1) * 30], orig_zlens), f"mismatch at {j}"
        print(f"verify[{j}] {paths[j - 1] if j > 0 else '<manifest>'} len={len(d)} sha256={hashlib.sha256(d).hexdigest()}")
    orig.close()
    out.close()
    print("PATCH OK")

if __name__ == "__main__":
    main()
