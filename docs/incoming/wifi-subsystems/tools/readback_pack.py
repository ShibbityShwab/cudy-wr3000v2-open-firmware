#!/usr/bin/env python3
"""readback_pack.py - emit the firmware-RAM readback lines for the BA and rate-control rungs.

This is the bridge between the decode (tools/fw_tables.py) and a fire: it prints the exact
`bar0read3 <phys>` lines (the existing fire-script helper) for the state the two docs say is
observable, with the expected field at each address.  It reads the pinned firmware only and
prints derived addresses; it never contacts the router.

Usage:
  python3 readback_pack.py --selftest
  python3 readback_pack.py --ba --station-idx 0 --tid 0
  python3 readback_pack.py --rc --band 0
  python3 readback_pack.py --all
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fw_tables as T  # noqa: E402

RAM = 0x406B8000
SLOT = 0x20


def phys(ca):
    return ca + RAM


def emit(label, ca, width_note):
    print("bar0read3 0x%08X   # %s  (CA 0x%08X, %s)" % (phys(ca), label, ca, width_note))


def ba_pack(blob, sta_idx, tid):
    pool = T.ow(blob, 0x943C8, 4)           # literal -> CA of the pool descriptor
    print("# ---- BA: object pool sanity (run after the AP is up) ----")
    emit("pool count (u16@+0x6E8) / stride-lo", pool + 0x6E8, "low 16 = count 0x92")
    emit("pool stride (u32@+0x6EC)", pool + 0x6EC, "expect 0x388")
    emit("pool base (u32@+0x6FC)", pool + 0x6FC, "expect 0x126D18")
    print("# ---- BA: one station's slot context (idx=%d, tid=%d) ----" % (sta_idx, tid))
    print("#   base and stride come from the two reads above; addr = base + idx*stride")
    print("#   + 0xEC + tid*0x20.  With the pinned init values (0x126D18 / 0x388):")
    slot = 0x126D18 + sta_idx * 0x388 + 0xEC + tid * SLOT
    emit("slot+0x10 (u32)", slot + 0x10,
         "bytes: +0x10 BAW u16 | +0x12 count | +0x13 STATE (2 = armed)")
    emit("slot+0x18 (u32)", slot + 0x18,
         "bytes: +0x18 timeout u16 | +0x1A seq/value u16")
    emit("slot+0x00 (u32)", slot, "byte +0x05 = role (1/2)")
    print("# ---- BA: config-key observables ----")
    emit("A-MPDU aggregation number u16", 0x165BD0, "last key 0x01DB value; 0 = cleared")
    print("#   module[0xDA] (key 0x032C bits0..2 / TWT key 0x035D bits6..7):")
    print("#   module = band0 object CA 0x174BF0 [I: same object the handler sees] ->")
    emit("module[0xDA]", 0x174BF0 + 0xDA, "u8; low3 = BAW class, bits6/7 = TWT")


def rc_pack(blob, band):
    ar = T.ow(blob, T.AR_CTX_ARRAY_LIT, 4) + band * 0xE4
    rate = T.ow(blob, T.RATE_TABLE_LIT, 4)
    sta = T.ow(blob, T.PER_STA_RATE_LIT, 4)
    print("# ---- RC: per-band ar context (band %d) ----" % band)
    emit("ar+0x00 (u32)", ar, "byte +0x02 = RATE MODE (0 auto / 1 fixed)")
    for knob, width, off, _n in T.ar_descriptors(blob):
        note = "knob %d %s (u%d)" % (knob, T.AR_KNOB_NAMES[knob], 8 * width)
        if width == 3:
            emit(note + " @+0x%X" % off, ar + off, "u32 read; value low 24 bits")
        elif width == 2:
            emit(note + " @+0x%X" % off, ar + off, "u16 in low half of the u32")
        else:
            emit(note + " @+0x%X" % off, ar + off, "u8 in low byte of the u32")
    print("# ---- RC: rate table (runtime; protocol blocks) ----")
    for name, block in (("legacy/type0", 0x00), ("11n/type1", 0x28),
                        ("vht/type7", 0x78), ("he/type9", 0xA0)):
        for rank in range(2):
            base = rate + block + rank * 0x14
            print("#   %-10s rank%d: " % (name, rank), end="")
            print("rate words at CA 0x%08X (+6,+0xA,+0xE,+0x12)" % base)
            emit("  rank%d words lo" % rank, base + 4, "bytes 6/7 = rate word r0")
            emit("  rank%d words hi" % rank, base + 0xC, "bytes 0xE/0xF = rate word r2")
    print("# ---- RC: per-station rate state array (idx 0..0x3F) ----")
    print("#   element(addr) = CA 0x%08X + idx*0x514" % sta)
    for idx in (0, 1):
        elem = sta + idx * 0x514
        emit("sta%d TX rate desc +0x47C" % idx, elem + 0x47C,
             "6 bytes: phy,bw/gi,mcs,nss codes")
        emit("sta%d TX mu copy +0x4FC" % idx, elem + 0x4FC, "class-6 copy of the above")
        emit("sta%d RX rec k=0 +0x40" % idx, elem + 0x40, "16-byte RX rate record")
        emit("sta%d RX rec k=1 +0x50" % idx, elem + 0x50, "16-byte RX rate record")
    print("# ---- RC: primary readback is the host message, not a raw read ----")
    print("# echo <client-mac> > $D/rc_ration_get   # 30-byte cfg 421 GET; answer in rc_status")
    print("#   value[6..10] = TX phy/bw/nss/mcs/gi; value[11..15] = RX mirror;")
    print("#   value[16..17] = 0 (ok) or 0x8B2D (station/TX record absent)")


def selftest(blob):
    ok = bad = 0

    def chk(label, cond):
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print("FAIL: " + label)

    chk("pool descriptor literal CA 0x170E28", T.ow(blob, 0x943C8, 4) == 0x170E28)
    chk("ar ctx array 0x18B184", T.ow(blob, T.AR_CTX_ARRAY_LIT, 4) == 0x18B184)
    chk("rate table 0x16F9B0", T.ow(blob, T.RATE_TABLE_LIT, 4) == 0x16F9B0)
    chk("per-sta array 0x18B34C", T.ow(blob, T.PER_STA_RATE_LIT, 4) == 0x18B34C)
    chk("phys ar band0 0x40843184", phys(0x18B184) == 0x40843184)
    chk("phys ar band1 0x40843268", phys(0x18B184 + 0xE4) == 0x40843268)
    chk("phys rate table 0x408279B0", phys(0x16F9B0) == 0x408279B0)
    chk("slot0 state u32 CA", 0x126D18 + 0xEC + 0x10 == 0x126E14)
    chk("aggregation number phys", phys(0x165BD0) == 0x4081DBD0)
    print("readback_pack selftest: %d passed, %d failed" % (ok, bad))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=T.FW)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--ba", action="store_true")
    ap.add_argument("--rc", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--station-idx", type=int, default=0)
    ap.add_argument("--tid", type=int, default=0)
    ap.add_argument("--band", type=int, default=0)
    a = ap.parse_args()
    blob = T.load(a.fw)
    rc = 0
    if a.selftest:
        rc = selftest(blob)
    if a.all or a.ba:
        ba_pack(blob, a.station_idx, a.tid)
    if a.all or a.rc:
        rc_pack(blob, a.band)
    return rc


if __name__ == "__main__":
    sys.exit(main())
