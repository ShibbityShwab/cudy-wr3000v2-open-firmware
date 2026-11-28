#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""lsw_tables.py - clean-room codecs for the Hi5671Y (luofu) internal LSW tables.

This module is derived from the *format* decode in ../TABLE-FORMATS.md.  It contains
no vendor binary content: every constant below is an offset or a documented bit
position, and the self-test values are synthetic.

Scope (see ../TABLE-FORMATS.md for the evidence grade of each item):

  * IFC / ACL      - 20-byte classifier key (written through the ifc command engine)
                     + 4-byte action word (written through the 16-byte action RAM).
  * VLAN tag act   - the 12-byte tag attribute structure and the 16-byte hardware row
                     in the pfe "pub" window.
  * qid maps       - the two opp-window port->qid tables.
  * EQM indirect   - the command word and the data register addresses.
  * share thresh   - the per-qid "sht" record (EQM table 37).

Run `python3 lsw_tables.py` for the self-test.
"""

import struct

# ---------------------------------------------------------------------------
# 1. Synthetic register addressing (hi_lsw_pub convention)
# ---------------------------------------------------------------------------
# Every LSW register access is `addr = (module_id << 24) | offset`, checked against
# the registered window (see ../REGISTERS.md section 2).  The helpers below return
# the *offset* inside the named window; a driver uses regmap on the DT window.

# PFE window ids (hi_lsw_pfe probe registration order, DT reg-names)
PFE_IFC, PFE_L2, PFE_NAPT, PFE_MCC, PFE_OPP, PFE_PA, PFE_PE, PFE_GLB, PFE_PRBS, PFE_PUB = \
    (0x0, 0x1, 0x3, 0x5, 0x6, 0x7, 0x8, 0x9, 0xA, 0xB)
# DP window ids
DP_DP, DP_EPS, DP_EQM, DP_FAM, DP_IPS = range(0x40, 0x45)


def synth(module_id: int, offset: int) -> int:
    """Return the vendor synthetic address for a {module_id, offset} pair."""
    return (module_id << 24) | offset


def split(addr: int):
    """Split a vendor synthetic address into (module_id, offset)."""
    return (addr >> 24) & 0xFF, addr & 0xFFFFFF


# ---------------------------------------------------------------------------
# 2. IFC / ACL table (hi_lsw_pfe: ifc_write / ifc_del / ifc_dump)
# ---------------------------------------------------------------------------
# Software entry (table-manager data, 24 bytes; key = bytes 0..19, action = 20..23):
#   0x00 u32 valA     match value for field slot A (up to 32 bits)
#   0x04 u16 valB     match value for field slot B
#   0x06 u16 valC     match value for field slot C
#   0x08 u16 igr_bitmap  ingress port bitmap
#   0x0a u8  fidA     field id, slot A (see IFC_FIELDS)
#   0x0b u8  fidB     field id, slot B
#   0x0c u8  fidC     field id, slot C
#   0x0d u8  [7:6] opA, [5:4] label, [3:0] map_pri
#   0x0e u8  [4:0] maskA
#   0x0f u8  [7] eof, [6:5] opB, [4:0] maskB
#   0x10 u8  [6:5] opC, [4:0] maskC (hardware packs only 4 bits, see note)
#   0x11..0x13 reserved (written zero by the vendor paths)
#   0x14 u32 action  [6:0] car_id, [7] car_en, [9:8] pq_en, [12:10] pq,
#                    [18:13] statis_idx
IFC_ENTRY_LEN = 24
IFC_KEY_LEN = 20

# Field-id table (.rodata pointer table resolved from ifc_dump).  Index == fid.
IFC_FIELDS = (
    "none", "dmac", "smac", "stpid", "spbit", "svlan", "ctpid", "cpbit", "cvlan",
    "etype", "session_id", "ppp_protocol", "dipv4", "sipv4", "tos", "ip_protocol",
    "sipv6_l", "sipv6_h", "dipv6_l", "dipv6_h", "tc", "fl", "next_hd", "dport",
    "sport", "icmpv6_type", "rsv", "rsv", "rsv", "rsv", "rsv", "rsv", "eth_encp",
    "ppp_encp", "frm_type", "tag_sum_rf5", "tag_type", "ip_frame", "pkt_tunnel",
    "ip_frag", "l4t", "ptype", "flength", "ip_length",
)
# Comparison operators (.rodata selector table: "=", "!=", "<", ">=").
IFC_OPS = ("=", "!=", "<", ">=")

# IFC hardware access (ifc window = DT window 0x12100000, id 0, size 0x80000)
IFC_CMD = 0x120            # command/status word
IFC_DATA0 = 0x138           # 5 data words: 0x138, 0x13c, 0x140, 0x144, 0x148
IFC_CMD_START = 1 << 31
IFC_CMD_WRITE = 1 << 30
IFC_CMD_ERR = 1 << 29
IFC_CMD_ID_MASK = 0x7F
IFC_ACTION_BASE = 0x50000   # 16-byte action row per entry id
IFC_ACTION_STRIDE = 16
IFC_ACTION_VALID = 1 << 12  # constant bit set on add and on delete
IFC_COUNTER_BASE = 0x60000  # 16-byte counter row: u64 frame @+0, u64 byte @+8
IFC_COUNTER_STRIDE = 16
IFC_MAX_ID = 127            # 7-bit entry id in the command word


def ifc_encode_hw(e):
    """Encode a decoded IFC entry dict into the hardware representation.

    Returns (key20, ctrl4, action4) where key20 is the 5-word command payload,
    ctrl4 is the entry-control word (w4) and action4 is the action RAM word.
    """
    valA = e.get("valA", 0) & 0xFFFFFFFF
    valB = e.get("valB", 0) & 0xFFFF
    valC = e.get("valC", 0) & 0xFFFF
    fidA = e.get("fidA", 0) & 0x3F
    fidB = e.get("fidB", 0) & 0x3F
    fidC = e.get("fidC", 0) & 0x3F
    opA = e.get("opA", 0) & 3
    opB = e.get("opB", 0) & 3
    opC = e.get("opC", 0) & 3
    maskA = e.get("maskA", 0) & 0x1F
    maskB = e.get("maskB", 0) & 0x1F
    maskC = e.get("maskC", 0) & 0x1F
    igr = e.get("igr_bitmap", 0) & 0xFFFF
    label = e.get("label", 0) & 3
    map_pri = e.get("map_pri", 0) & 7
    eof = e.get("eof", 0) & 1
    eid = e.get("id", 0) & IFC_CMD_ID_MASK

    w0 = valA
    w1 = valB | (valC << 16)
    w2 = fidA | (fidB << 8) | (fidC << 16) | (maskA << 24)
    w3 = (igr << 16) | maskB | ((maskC & 0xF) << 5) | (opA << 10) | \
         (opB << 12) | (opC << 14)
    w4 = eid | 0x20000 | (map_pri << 12) | (eof << 16) | (label << 18)
    key20 = struct.pack("<5I", w0, w1, w2, w3, w4)

    act = e.get("action", {})
    action = (((act.get("car_id", 0) & 0x3F) << 5) |
              ((act.get("car_en", 0) & 1) << 4) |
              ((act.get("pq_en", 0) & 3) << 20) |
              ((act.get("pq", 0) & 7) << 22) |
              ((act.get("statis_idx", 0) & 0x3F) << 13) |
              IFC_ACTION_VALID)
    return key20, struct.pack("<I", w4), struct.pack("<I", action)


def ifc_decode_key(key20: bytes):
    """Decode the 20-byte key payload back into fields (inverse of ifc_encode_hw)."""
    w0, w1, w2, w3 = struct.unpack("<4I", key20[:16])
    b13 = (w3 >> 10) & 3          # opA lives in w3 bits 11:10
    # The map_pri/label/eof fields live in the control word (w4), not w0..w3.
    return {
        "valA": w0,
        "valB": w1 & 0xFFFF,
        "valC": (w1 >> 16) & 0xFFFF,
        "igr_bitmap": (w3 >> 16) & 0xFFFF,
        "fidA": w2 & 0xFF, "fidB": (w2 >> 8) & 0xFF, "fidC": (w2 >> 16) & 0xFF,
        "maskA": (w2 >> 24) & 0x1F,
        "opA": b13, "opB": (w3 >> 12) & 3, "opC": (w3 >> 14) & 3,
        "maskB": w3 & 0x1F, "maskC": (w3 >> 5) & 0xF,
    }


def ifc_decode_ctrl(w4: int):
    return {
        "id": w4 & IFC_CMD_ID_MASK,
        "map_pri": (w4 >> 12) & 7,
        "eof": (w4 >> 16) & 1,
        "label": (w4 >> 18) & 3,
        "const_bit17": (w4 >> 17) & 1,
    }


def ifc_decode_action(action: int):
    return {
        "car_en": (action >> 4) & 1,
        "car_id": (action >> 5) & 0x3F,
        "valid": (action >> 12) & 1,
        "statis_idx": (action >> 13) & 0x3F,
        "pq_en": (action >> 20) & 3,
        "pq": (action >> 22) & 7,
    }


def ifc_cmd_write(eid: int, old_cmd: int = 0) -> int:
    """Command word for an IFC key write (bit31 start, bit30 write, id in [6:0])."""
    return (eid & IFC_CMD_ID_MASK) | IFC_CMD_START | IFC_CMD_WRITE | (old_cmd & 0x3FFFFF80)


def ifc_clear_entry(eid: int):
    """The delete shape: 20 zero key bytes + action row word1 = VALID, rest 0."""
    return bytes(20), bytes(4), struct.pack("<I", IFC_ACTION_VALID)


# ---------------------------------------------------------------------------
# 3. VLAN / tag action table (hi_lsw_pfe: tag_write / tag_dump)
# ---------------------------------------------------------------------------
# The table-manager id is 0x708 ("tagact": 63 entries, 12-byte key, 12-byte data).
# Hardware row: pfe "pub" window (+0x12480000) offset 0x54000 + id*16.
TAG_HW_BASE = 0x54000
TAG_HW_STRIDE = 16
TAG_MAX_ID = 62

# Software tag attribute structure (12 bytes, as consumed by tag_write):
#   0x00 u16 svlan word: [11:0] svlan, [12] scfi, [15:13] spri
#   0x02 u16 stpid
#   0x04 u16 cvlan word: [11:0] cvlan, [12] ccfi, [15:13] cpri
#   0x06 u16 ctpid
#   0x08 u16 flags: [1:0] add command, [3:2] del command
#   0x0a u16 reserved
TAG_ATTR_LEN = 12

# hi_tpid_get_idx(): TPID -> 2-bit index; 3 == "not supported" (prints an error).
TPID_INDEX = {0x8100: 0, 0x88A8: 1, 0x9100: 2}
TPID_NAMES = ("0x8100", "0x88a8", "0x9100", "reserved/unsupported")
TPID_IDX_TO_TPID = {0: 0x8100, 1: 0x88A8, 2: 0x9100, 3: None}


def tpid_index(tpid: int) -> int:
    return TPID_INDEX.get(tpid, 3)


def tag_attr_pack(attr) -> bytes:
    """Pack a decoded tag attribute dict into the 12-byte software structure."""
    svlan = (attr.get("svlan", 0) & 0xFFF) | \
            ((attr.get("scfi", 0) & 1) << 12) | \
            ((attr.get("spri", 0) & 7) << 13)
    cvlan = (attr.get("cvlan", 0) & 0xFFF) | \
            ((attr.get("ccfi", 0) & 1) << 12) | \
            ((attr.get("cpri", 0) & 7) << 13)
    flags = ((attr.get("add", 0) & 3) |
             ((attr.get("del", 0) & 3) << 2))
    return struct.pack("<HHHHHH", svlan, attr.get("stpid", 0) & 0xFFFF, cvlan,
                       attr.get("ctpid", 0) & 0xFFFF, flags, attr.get("rsv", 0))


def tag_hw_row(attr):
    """Return the 16-byte tag-action hardware row for a decoded attribute dict."""
    stpid_idx = tpid_index(attr.get("stpid", 0))
    ctpid_idx = tpid_index(attr.get("ctpid", 0))
    add = attr.get("add", 0) & 3
    dly = attr.get("del", 0) & 3
    op = ((dly + 2) if (attr.get("del", 0) & 3) else add) & 7

    w0 = 0
    w1 = 0x8000 | (op << 12)          # bit15 = 1 always; op in bits 14:12
    if add:
        w0 = (attr.get("svlan", 0) & 0xFFF) | \
             ((attr.get("spri", 0) & 7) << 12) | 0x40000 | \
             (((stpid_idx + 1) & 3) << 16)
        w1 |= 1                        # "add present" bit
        if add == 2:                   # replace form also carries the inner tag
            w0 |= (attr.get("cvlan", 0) & 0xFFF) << 20
            w1 |= ((ctpid_idx + 1) & 3) << 2
            w1 |= (attr.get("cpri", 0) & 7) << 4
            w1 |= 0x500
    return struct.pack("<4I", w0 & 0xFFFFFFFF, w1 & 0xFFFFFFFF, 0, 0)


def tag_hw_decode(row: bytes):
    """Decode a 16-byte tag-action hardware row (bench-read verification helper)."""
    w0, w1 = struct.unpack("<2I", row[:8])
    op = (w1 >> 12) & 7
    out = {
        "op": op,
        "op_is_del": op >= 2 and (w1 & 1) == 0,
        "add_present": w1 & 1,
        "svlan": w0 & 0xFFF,
        "spri": (w0 >> 12) & 7,
        "const_bit18": (w0 >> 18) & 1,
        "stpid_index": ((w0 >> 16) & 3) - 1,
        "cvlan": (w0 >> 20) & 0xFFF,
        "ctpid_index": ((w1 >> 2) & 3) - 1,
        "cpri": (w1 >> 4) & 7,
        "const_0x500": (w1 >> 8) & 0x5,
        "const_bit15": (w1 >> 15) & 1,
    }
    if out["stpid_index"] >= 0:
        out["stpid"] = TPID_IDX_TO_TPID.get(out["stpid_index"])
    if out["ctpid_index"] >= 0:
        out["ctpid"] = TPID_IDX_TO_TPID.get(out["ctpid_index"])
    return out


# ---------------------------------------------------------------------------
# 4. Port -> qid maps (hi_lsw_pfe: qid_map_set, called per port/slot)
# ---------------------------------------------------------------------------
OPP_QID_A = 0x42800   # table A: ports 0..15 (8 slots each) and ports > 47
OPP_QID_B = 0x43800   # table B: ports 40..47, 16-byte entries, same word x4
QID_ENTRY_VALID = 0x100


def qid_map_slot(port: int, slot: int):
    """Return (window_offset, words_per_slot, slot_stride_bytes) for a qid-map slot.

    The three id classes of qid_map_set:
      * 0..15   -> table A, one u32 at word index slot + port*8;
      * 40..47  -> table B, four u32 (16-byte entry) at (slot + (port-40)*8)*16;
      * >= 48   -> table A, one u32 at word index slot/2 + port*4 - 64;
      * 16..39  -> not mapped (the vendor prints an "invalid" message).
    Returns None for the invalid class.
    """
    if 0 <= port <= 15:
        return OPP_QID_A, 1, (slot + port * 8) * 4
    if 40 <= port <= 47:
        return OPP_QID_B, 4, (slot + (port - 40) * 8) * 16
    if port >= 48:
        return OPP_QID_A, 1, (slot // 2 + port * 4 - 64) * 4
    return None


def qid_map_word(qid: int) -> int:
    return QID_ENTRY_VALID | (qid & 0xFF)


def port_qid_plan(base_qid: int, q_num: int):
    """The vendor's 8-slot mapping for one port (port_qid_map_set)."""
    if q_num <= 0 or q_num > 8:
        raise ValueError("q_num out of range")
    step = 8 // q_num
    return [base_qid + (i // step) for i in range(8)]


# ---------------------------------------------------------------------------
# 5. EQM indirect table engine (hi_lsw_dp: hi_eqm_write_tab / hi_eqm_read_tab)
# ---------------------------------------------------------------------------
EQM_CMD = 0x48
EQM_WR_DATA = (0x5C, 0x60, 0x64, 0x68, 0x70)   # write data words 0..4
EQM_RD_DATA = (0x4C, 0x50, 0x54, 0x58, 0x6C)   # read data words 0..4
EQM_MAX_WORDS = 5
EQM_RETRIES = 0x3E9                            # 1001 polls
EQM_TAB_MASK = 0x7F
EQM_IDX_MASK = 0xFFFF


def eqm_cmd(tab: int, index: int, write: bool) -> int:
    """Build the EQM indirect command word.

    [15:0] index, [26:20] table id, [30] 1=write 0=read, [31] start/busy.
    Read-back: bit31 still set -> busy; bit29 set -> error.
    """
    v = (index & EQM_IDX_MASK) | ((tab & EQM_TAB_MASK) << 20) | EQM_CMD_START
    if write:
        v |= EQM_CMD_WRITE
    return v


EQM_CMD_START = 1 << 31
EQM_CMD_WRITE = 1 << 30
EQM_CMD_ERR = 1 << 29

# EQM indirect table ids used by the vendor init/dump paths (observed):
EQM_TAB_NAMES = {
    16: "per-qid tag row (5-bit tag + valid)",
    17: "per-qid scheduler profile",
    19: "queue cell-count record",
    32: "per-queue-port deque record",
    34: "per-qid deque map (queue port + slot + valid)",
    35: "per-qid buffer record",
    37: "per-qid share threshold ('sht')",
    81: "per-qid drop counters (read only)",
}

# "sht" (share threshold) record: written through EQM table 37 as 8 bytes.
def sht_record(buf_size, min_threshold):
    """The hi_eqm_set_sht() record: word0 = max((buf*2000)/8000, min), word1 = 0."""
    th = (buf_size & 0xFFFFF) * 2000 // 8000
    if min_threshold > th:
        th = min_threshold
    return struct.pack("<II", th & 0xFFFFFF, 0)


# ---------------------------------------------------------------------------
# 6. Self-test (synthetic values; no vendor bytes)
# ---------------------------------------------------------------------------
def _selftest():
    # IFC round trip: two 16-bit field slots plus a 32-bit slot and an action.
    e = dict(id=5, valA=0x0A000001, valB=0x0800, valC=0x0045, igr_bitmap=0x0FF0,
             fidA=12, fidB=9, fidC=15, opA=1, opB=0, opC=3,
             maskA=31, maskB=16, maskC=8, map_pri=3, label=2, eof=1,
             action=dict(car_id=7, car_en=1, pq=5, pq_en=1, statis_idx=9))
    key20, ctrl, action = ifc_encode_hw(e)
    assert len(key20) == IFC_KEY_LEN and len(ctrl) == 4 and len(action) == 4
    d = ifc_decode_key(key20)
    for k in ("valA", "valB", "valC", "igr_bitmap", "fidA", "fidB", "fidC",
              "maskA", "maskB", "maskC", "opA", "opB", "opC"):
        assert d[k] == e[k], (k, d[k], e[k])
    c = ifc_decode_ctrl(struct.unpack("<I", ctrl)[0])
    assert (c["id"], c["map_pri"], c["eof"], c["label"]) == (5, 3, 1, 2)
    a = ifc_decode_action(struct.unpack("<I", action)[0])
    assert (a["car_id"], a["car_en"], a["pq"], a["pq_en"], a["statis_idx"]) == (7, 1, 5, 1, 9)
    assert a["valid"] == 1
    assert IFC_FIELDS[12] == "dipv4" and IFC_FIELDS[34] == "frm_type" and IFC_FIELDS[36] == "tag_type"
    assert IFC_OPS[0] == "=" and IFC_OPS[3] == ">="
    assert ifc_cmd_write(5) & 0xC0000000 == 0xC0000000
    assert ifc_clear_entry(5)[2] == struct.pack("<I", 1 << 12)

    # Tag table round trip (add form).
    t = dict(svlan=100, spri=5, stpid=0x8100, add=1)
    row = tag_hw_row(t)
    d = tag_hw_decode(row)
    assert (d["svlan"], d["spri"], d["op"], d["add_present"]) == (100, 5, 1, 1)
    assert d["stpid_index"] == 0
    # Del form: op = del+2, no add bit, w0 zero.
    t = dict(add=0, **{"del": 1})
    d = tag_hw_decode(tag_hw_row(t))
    assert d["op"] == 3 and d["add_present"] == 0 and d["svlan"] == 0
    # Replace form carries the inner tag.
    t = dict(svlan=10, spri=1, stpid=0x88A8, add=2, cvlan=20, cpri=2, ctpid=0x8100)
    d = tag_hw_decode(tag_hw_row(t))
    assert (d["cvlan"], d["cpri"], d["stpid_index"], d["ctpid_index"]) == (20, 2, 1, 0)
    attr = tag_attr_pack(dict(svlan=100, spri=5, stpid=0x8100, cvlan=20, cpri=2,
                              ctpid=0x88A8, add=2))
    w0, stpid, cvw, ctpid, flags, rsv = struct.unpack("<HHHHHH", attr)
    assert (w0 & 0xFFF) == 100 and ((w0 >> 13) & 7) == 5
    assert (cvw & 0xFFF) == 20 and ((cvw >> 13) & 7) == 2
    assert stpid == 0x8100 and ctpid == 0x88A8 and (flags & 3) == 2

    # qid maps: ports 4..12 eight slots, ports 40..43 use table B.
    assert qid_map_slot(4, 0) == (OPP_QID_A, 1, (0 + 32) * 4)
    assert qid_map_slot(15, 7) == (OPP_QID_A, 1, (7 + 120) * 4)
    assert qid_map_slot(40, 3) == (OPP_QID_B, 4, 3 * 16)
    assert qid_map_slot(20, 0) is None
    assert port_qid_plan(1, 8) == list(range(1, 9))
    assert port_qid_plan(1, 4) == [1, 1, 2, 2, 3, 3, 4, 4]
    assert qid_map_word(72) == 0x148

    # EQM command word.
    assert eqm_cmd(19, 0, False) == 0x80000000 | (19 << 20)
    assert eqm_cmd(37, 5, True) == 0xC0000000 | ((37 & 0x7F) << 20) | 5
    assert sht_record(0xFFFFFFFF, 2) == struct.pack("<II", (0xFFFFF * 2000) // 8000, 0)
    print("lsw_tables.py: all self-tests passed")


if __name__ == "__main__":
    _selftest()
