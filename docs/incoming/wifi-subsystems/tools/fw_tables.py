#!/usr/bin/env python3
"""fw_tables.py - enumerate the Hi5622V100 firmware's host-message dispatch tables.

Reads the pinned firmware IN PLACE (never copies a byte) and prints derived
addresses / keys / handler addresses only.  This is the "who does the firmware
call for this host message" tool for the wifi-subsystems lane.

Pinned artifact (local, never committed):
  /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
  928,920 B  sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
  CPU address (CA) = file offset + 0x40000; Thumb-2; firmware RAM phys = CA + 0x406B8000

Tables decoded here:
  * g0 H2D dispatch          CA 0x10CCFC  12-byte rows {u32 id, u32 fn|1, u32 aux}
  * config-event (g0 id1)    CA 0x10C23C  8-byte rows {u16 key, u16 x, u32 fn}  (217)
  * config-event secondary   CA 0x103BF8  8-byte rows {u16 key, u16 x, u32 fn}  (88)
  * alg-cfg command (g0 id2) CA 0x106EFC  8-byte rows {u16 key, u16 x, u32 fn}, sentinel 0x1451

Usage:
  python3 fw_tables.py --selftest           # assert every pinned anchor
  python3 fw_tables.py --g0                 # group-0 H2D table
  python3 fw_tables.py --cfg                # config-event key table
  python3 fw_tables.py --alg                # alg-cfg command key table
  python3 fw_tables.py --all
"""
import argparse
import hashlib
import os
import struct
import sys

FW = os.environ.get(
    "FW_BIN",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
)
FW_SHA256 = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_SIZE = 928920
CA_BASE = 0x40000              # CA = file offset + CA_BASE
RAM_OFF = 0x406B8000           # firmware RAM phys = CA + RAM_OFF

G0_TABLE_CA = 0x10CCFC
CFG_TABLE_CA = 0x10C23C
CFG2_TABLE_CA = 0x103BF8
ALG_TABLE_CA = 0x106EFC
ALG_SENTINEL = 0x1451


def load(path=FW):
    with open(path, "rb") as f:
        b = f.read()
    return b


def ow(blob, ca, n=4):
    off = ca - CA_BASE
    if off < 0 or off + n > len(blob):
        return None
    if n == 2:
        return struct.unpack("<H", blob[off:off + 2])[0]
    if n == 4:
        return struct.unpack("<I", blob[off:off + 4])[0]
    raise ValueError(n)


def code_ptr_ok(v):
    return (v & 1) == 1 and CA_BASE <= (v & ~1) < CA_BASE + FW_SIZE


def g0_rows(blob, limit=64):
    """12-byte rows {u32 id, u32 fn|1, u32 aux}; the table has holes (fn=0)."""
    rows = []
    for i in range(limit):
        ca = G0_TABLE_CA + 12 * i
        rid = ow(blob, ca, 4)
        fn = ow(blob, ca + 4, 4)
        aux = ow(blob, ca + 8, 4)
        if rid > 0x3F:
            break
        if not code_ptr_ok(fn):
            continue
        rows.append((rid, fn & ~1, aux))
    return rows


def keyed_rows(blob, table_ca, count, sentinel=None):
    """8-byte rows {u16 key, u16 x, u32 fn|1}."""
    rows = []
    for i in range(count):
        ca = table_ca + 8 * i
        key = ow(blob, ca, 2)
        hi = ow(blob, ca + 2, 2)
        fn = ow(blob, ca + 4, 4)
        if sentinel is not None and key == sentinel:
            break
        if not code_ptr_ok(fn):
            continue
        rows.append((i, key, hi, fn & ~1))
    return rows


# ---- role annotations: the rows this lane needs for BA/aggregation + rate control ----
G0_ROLES = {
    0x01: "config-event carrier (keyed table below)",
    0x02: "alg-cfg carrier (keyed table below; key 0x0101 = alg engine)",
    0x0A: "BA relay: ADDBA-rsp / DELBA -> per-TID fw BA context",
    0x0B: "A-MPDU TX start/end -> per-TID slot bind / clear",
    0x1C: "TX BA notify -> internal MAC-core id 0x0B trigger",
}
CFG_KEY_ROLES = {
    0x00D7: "send BAR request (host: hmac_config_send_bar)",
    0x00F1: "dump BA bitmap (host: hmac_config_dump_ba_bitmap) - fw->log readback",
    0x01DB: "set A-MPDU aggregation number",
    0x0101: "alg/rate-control config blob (host hmac_config_alg_send_event via g0 id2)",
}
ALG_KEY_ROLES = {
    0x0101: "alg engine command family: rate control 401..422, TPC 1801..1809, eq 3501.., otp 1901.., ns 4304..",
}


def print_g0(blob):
    print("# group-0 H2D dispatch, table CA 0x%X, 12-byte rows" % G0_TABLE_CA)
    for rid, fn, aux in g0_rows(blob):
        role = G0_ROLES.get(rid, "")
        print("g0 id 0x%02X -> handler CA 0x%06X  aux 0x%X  %s" % (rid, fn, aux, role))


def print_keyed(blob, name, table_ca, count, sentinel, roles):
    print("# %s, table CA 0x%X, %d x 8-byte rows" % (name, table_ca, count))
    rows = keyed_rows(blob, table_ca, count, sentinel)
    for i, key, hi, fn in rows:
        role = roles.get(key, "")
        print("%-3d key 0x%04X hi 0x%04X -> handler CA 0x%06X  %s" % (i, key, hi, fn, role))
    print("# %d rows" % len(rows))


def selftest(blob):
    ok = 0
    bad = 0

    def chk(label, cond):
        nonlocal ok, bad
        if cond:
            ok += 1
        else:
            bad += 1
            print("FAIL: %s" % label)

    chk("size", len(blob) == FW_SIZE)
    chk("sha256", hashlib.sha256(blob).hexdigest() == FW_SHA256)

    g0 = dict((r[0], r[1]) for r in g0_rows(blob))
    chk("g0 id 0x0A -> 0x5FF64", g0.get(0x0A) == 0x5FF64)
    chk("g0 id 0x0B -> 0x5E2F4", g0.get(0x0B) == 0x5E2F4)
    chk("g0 id 0x1C -> 0x5DFA0", g0.get(0x1C) == 0x5DFA0)
    chk("g0 id 0x01 -> 0x43D58", g0.get(0x01) == 0x43D58)
    chk("g0 id 0x02 -> 0xD6068", g0.get(0x02) == 0xD6068)
    chk("g0 row count >= 25", len(g0) >= 25)

    cfg = keyed_rows(blob, CFG_TABLE_CA, 217)
    cfg2 = keyed_rows(blob, CFG2_TABLE_CA, 88)
    allkeys = dict((k, fn) for _, k, _h, fn in cfg)
    allkeys.update((k, fn) for _, k, _h, fn in cfg2)
    chk("cfg key 0x00D7 present (send BAR)", 0x00D7 in allkeys)
    chk("cfg key 0x00F1 present (dump BA bitmap)", 0x00F1 in allkeys)
    chk("cfg key 0x01DB present (aggr num)", 0x01DB in allkeys)
    chk("cfg key 0x032C present (BAW size class)", 0x032C in allkeys)
    chk("cfg key 0x035D present (TWT enable)", 0x035D in allkeys)
    chk("cfg row count >= 200", len(cfg) >= 200)
    chk("cfg2 row count >= 80", len(cfg2) >= 80)

    alg = keyed_rows(blob, ALG_TABLE_CA, 64, sentinel=ALG_SENTINEL)
    akeys = dict((k, fn) for _, k, _h, fn in alg)
    chk("alg sentinel terminates table", len(alg) < 64)
    chk("alg key 0x0101 -> handler in code", akeys.get(0x0101, 0) >= CA_BASE)

    # helper addresses pinned by the decompiler evidence
    chk("obj lookup 0xD6A1E", ow(blob, 0xD6A1E, 4) is not None)
    chk("per-slot bind table base CA 0x1064260 (fw data, in image)",
        ow(blob, 0x95314, 4) == 0x1064260)
    chk("per-slot record base CA 0x1067BE0 (fw data, in image)",
        ow(blob, 0x9531C, 4) == 0x1067BE0)

    print("fw_tables selftest: %d passed, %d failed" % (ok, bad))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=FW)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--g0", action="store_true")
    ap.add_argument("--cfg", action="store_true")
    ap.add_argument("--alg", action="store_true")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(a.fw):
        print("missing firmware artifact: %s (local RE artifact, never committed)" % a.fw)
        return 2
    blob = load(a.fw)
    rc = 0
    if a.selftest:
        rc = selftest(blob)
    if a.all or a.g0:
        print_g0(blob)
    if a.all or a.cfg:
        print_keyed(blob, "config-event (g0 id1)", CFG_TABLE_CA, 217, None, CFG_KEY_ROLES)
        print_keyed(blob, "config-event secondary", CFG2_TABLE_CA, 88, None, CFG_KEY_ROLES)
    if a.all or a.alg:
        print_keyed(blob, "alg-cfg command (g0 id2)", ALG_TABLE_CA, 64, ALG_SENTINEL, ALG_KEY_ROLES)
    return rc


if __name__ == "__main__":
    sys.exit(main())
