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

# --- rate control (wifi-subsystems lane, RATE-CONTROL.md) ---
RC_SUBHANDLER_TABLE_CA = 0x10D1BC   # 22 rows {u16 cfg_id, u16 x, u32 fn}, cfg 401..422
RC_SUBHANDLER_ROWS = 22
AR_DESC_TABLE_CA = 0x1048F8         # 26 rows {u8 knob, u8 width, u16 ctx_off, u32 name_ptr}
AR_DESC_ROWS = 26
AR_CTX_ARRAY_LIT = 0xE1690          # literal -> CA of the 2 x 0xE4 ar contexts (BSS)
RATE_TABLE_LIT = 0xE0C90            # literal -> CA of the per-protocol rate table (BSS)
PER_STA_RATE_LIT = 0xE1068          # literal -> CA of the 0x40 x 0x514 per-station rate array (BSS)
RC_FAMILY_HANDLER = 0x6B990         # cfg id range [400,428)
RC_GET_RATION_HANDLER = 0x6BB9C     # cfg id 421 per-station tx/rx rate report

AR_KNOB_NAMES = [
    "sudden_good_delta_gdpt_ratio", "sudden_bad_delta_gdpt_ratio",
    "descend_protocol_pre_thrd", "11b_ascend_protocol_per_thrd",
    "11a_ascend_protocol_per_thrd", "ascend_bw_rate_keep_cnt_thrd",
    "descend_bw_min_pktcnt_thrd", "ascend_bw_probe_pktcnt_min_thrd",
    "descend_bw_probe_pktcnt_min_thrd", "probe_gi_start_intvl_pktnum",
    "probe_reduction_strategy", "probe_per_init_strategy",
    "tx_rate_aging_time", "rx_rate_aging_time",
    "descend_bw_event_trig_per_thrd", "probe_update_best_opt_en",
    "probe_update_best_same_nss_th", "probe_update_best_diff_nss_th",
    "vht_priv_rate_probe_switch", "ht_priv_2_vht_probe_switch",
    "suspect_collision_ppdu_cnt_th", "cfg_vi_spec_per", "cfg_vo_spec_per",
    "gi1_with_2xltf_en", "descend_bw_gdpt_better_thrd",
    "ascend_bw_gdpt_better_thrd",
]


def load(path=FW):
    with open(path, "rb") as f:
        b = f.read()
    return b


def ow(blob, ca, n=4):
    off = ca - CA_BASE
    if off < 0 or off + n > len(blob):
        return None
    if n == 1:
        return blob[off]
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


def rc_subhandlers(blob):
    rows = []
    for i in range(RC_SUBHANDLER_ROWS):
        ca = RC_SUBHANDLER_TABLE_CA + 8 * i
        cid = ow(blob, ca, 2)
        fn = ow(blob, ca + 4, 4)
        if code_ptr_ok(fn):
            rows.append((cid, fn & ~1))
    return rows


def ar_descriptors(blob):
    rows = []
    for i in range(AR_DESC_ROWS):
        ca = AR_DESC_TABLE_CA + 8 * i
        knob = ow(blob, ca, 1)
        width = ow(blob, ca + 1, 1)
        off = ow(blob, ca + 2, 2)
        name_ptr = ow(blob, ca + 4, 4)
        rows.append((knob, width, off, name_ptr))
    return rows


def print_rc(blob):
    base = ow(blob, AR_CTX_ARRAY_LIT, 4)
    rate = ow(blob, RATE_TABLE_LIT, 4)
    sta = ow(blob, PER_STA_RATE_LIT, 4)
    print("# RC cfg-id -> firmware handler, table CA 0x%X (root handler 0x%X)" %
          (RC_SUBHANDLER_TABLE_CA, RC_FAMILY_HANDLER))
    for cid, fn in rc_subhandlers(blob):
        print("cfg id %4d -> handler CA 0x%06X" % (cid, fn))
    print("# ar_dev_param map: 2-band context array @ CA 0x%X (stride 0xE4, band<2)" % base)
    for knob, width, off, name_ptr in ar_descriptors(blob):
        print("knob %2d  u%-2d  ctx+0x%03X  %s" %
              (knob, 8 * width, off, AR_KNOB_NAMES[knob] if knob < len(AR_KNOB_NAMES) else "?"))
    print("# rate table @ CA 0x%X (protocol blocks 0x28/0x50/0x78/0xA0/0xC8/0x140/0xF0/0x118;" %
          rate)
    print("#             entries 0x14 B, rank rate word at +6/+0xA/+0xE/+0x12, rate idx bits 7..10)")
    print("# per-station rate state @ CA 0x%X (0x40 x 0x514; TX rate desc +0x47C; RX recs +0x40+0x10*k)" %
          sta)


def print_readback(blob):
    """Emit the firmware-RAM readback map: CA -> phys -> BAR0."""
    print("# readback map: firmware RAM phys = CA + 0x406B8000; BAR0 = phys - 0x40000000")
    items = [
        ("ar-ctx-band0", ow(blob, AR_CTX_ARRAY_LIT, 4)),
        ("ar-ctx-band1", ow(blob, AR_CTX_ARRAY_LIT, 4) + 0xE4),
        ("rate-table", ow(blob, RATE_TABLE_LIT, 4)),
        ("per-sta-rate-array", ow(blob, PER_STA_RATE_LIT, 4)),
        ("object-pool-descriptor", ow(blob, 0x943C8, 4)),
        ("ba-slot-bind-table", ow(blob, 0x95314, 4)),
        ("ba-slot-records", ow(blob, 0x9531C, 4)),
        ("ampdu-aggr-num", ow(blob, 0x81248, 4)),
    ]
    for name, ca in items:
        phys = ca + RAM_OFF
        print("%-22s CA 0x%08X  phys 0x%08X  BAR0 0x%06X" % (name, ca, phys, phys - 0x40000000))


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

    # --- aggregation / BA anchors ---
    chk("BA relay handler 0x5FF64", g0.get(0x0A) == 0x5FF64)
    chk("A-MPDU start/end handler 0x5E2F4", g0.get(0x0B) == 0x5E2F4)
    chk("TX BA notify handler 0x5DFA0", g0.get(0x1C) == 0x5DFA0)
    chk("send-BAR key 0x00D7 -> 0x8746C", allkeys.get(0x00D7) == 0x8746C)
    chk("dump-BA-bitmap key 0x00F1 -> 0x80E62", allkeys.get(0x00F1) == 0x80E62)
    chk("ampdu-aggr-num key 0x01DB -> 0x8121C", allkeys.get(0x01DB) == 0x8121C)
    chk("BA class key 0x032C -> 0x81250", allkeys.get(0x032C) == 0x81250)
    chk("BA per-slot bind table CA 0x1064260", ow(blob, 0x95314, 4) == 0x1064260)
    chk("BA per-slot record base CA 0x1067BE0", ow(blob, 0x9531C, 4) == 0x1067BE0)
    chk("ampdu aggr num global CA 0x165BD0", ow(blob, 0x81248, 4) == 0x165BD0)

    # --- rate control anchors ---
    rcs = dict(rc_subhandlers(blob))
    chk("RC handler 401 -> 0x6F864", rcs.get(401) == 0x6F864)
    chk("RC handler 409 -> 0x6C4AC", rcs.get(409) == 0x6C4AC)
    chk("RC handler 421 -> 0x6BB9C", rcs.get(421) == 0x6BB9C)
    chk("RC handler 410 -> 0x6BD3C", rcs.get(410) == 0x6BD3C)
    chk("RC handler count 22", len(rcs) == 22)
    ars = ar_descriptors(blob)
    chk("ar descriptor count 26", len(ars) == 26)
    amap = dict((k, (w, o)) for k, w, o, _n in ars)
    chk("ar knob 0 -> u16 ctx+0xC", amap.get(0) == (2, 0x000C))
    chk("ar knob 12 tx_rate_aging u32 ctx+0x34", amap.get(12) == (3, 0x0034))
    chk("ar knob 18 vht_priv u8 ctx+0x74", amap.get(18) == (1, 0x0074))
    chk("ar ctx array CA 0x18B184", ow(blob, AR_CTX_ARRAY_LIT, 4) == 0x18B184)
    chk("rate table CA 0x16F9B0", ow(blob, RATE_TABLE_LIT, 4) == 0x16F9B0)
    chk("per-sta rate array CA 0x18B34C", ow(blob, PER_STA_RATE_LIT, 4) == 0x18B34C)

    print("fw_tables selftest: %d passed, %d failed" % (ok, bad))
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=FW)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--g0", action="store_true")
    ap.add_argument("--cfg", action="store_true")
    ap.add_argument("--alg", action="store_true")
    ap.add_argument("--rc", action="store_true")
    ap.add_argument("--readback", action="store_true")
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
    if a.all or a.rc:
        print_rc(blob)
    if a.all or a.readback:
        print_readback(blob)
    return rc


if __name__ == "__main__":
    sys.exit(main())
