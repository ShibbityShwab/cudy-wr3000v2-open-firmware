#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""dp_ref.py - layout reference + known-answer tests for the wifi-datapath-rev lane.

Host-only, stdlib only. It contains *derived constants* (offsets, widths, bit
positions, address formulas) decoded from the pinned firmware image and the
pinned vendor host module, plus synthetic fixtures built by this file. It
contains and reads no vendor bytes.

Usage:
  python3 dp_ref.py --selftest     # assert every documented layout/KAT
  python3 dp_ref.py --layout       # print the RX-info / descriptor tables
  python3 dp_ref.py --probes       # print the read-only probe pack addresses
"""

import sys

# ---------------------------------------------------------------- constants

FW_CA_BASE = 0x40000          # CA = file offset + 0x40000
RAM_BAR0_BASE = 0x6B8000      # firmware runtime CA R -> BAR0 = base + R
IO_BAR0_BASE = 0x3B8000       # device IO CA -> BAR0 = base + (CA - 0x40000000)
PKTRAM_BAR0_BASE = 0x1D8000   # CA -> BAR0 = base + (CA - 0x1000000)
PHYS_BASE = 0x40000000

RX_INFO_LEN = 0x30
RX_DESC_LEN = 0x20            # hardware descriptor, immediately before the MPDU
RX_HOST_PREFIX = 0x08         # host-private prefix in the vendor RX buffer
RX_BUF_MPDU_OFF = 0x28        # host buffer: descriptor 0x28, then MPDU
D2H_G1_ID13_HDR = 12
D2H_G1_ID13_INFO = 48
D2H_G1_ID13_MPDU = 0x3C       # 12 + 48
HCC_TAG = 0x5A5A

BA_INFO_RECORD = 8
BA_INFO_ENTRIES = 256
BA_INFO_BYTES = BA_INFO_RECORD * BA_INFO_ENTRIES   # 2048

TXQ_CELL = 12
TXQ_TABLE_BYTES = 0x2524
TXQ_TID_MAX = 7
TXQ_USER_MAX = 0x91           # 145

KEY_BODY_LEN = 0x44
KEY_IDX_MAX = 5
KEY_LEN_MAX = 0x20
SEQ_LEN_MAX = 0x10
CIPHER_DATA_MASK = 0x0714     # TKIP CCMP GCMP GCMP-256 CCMP-256
CIPHER_MGMT_MASK = 0x3840     # AES-CMAC BIP-GMAC-128/256 BIP-CMAC-256
CIPHER_WEP_MASK = 0x0022      # WEP40 WEP104

SEC_REGS = (0x40101920, 0x40101924, 0x40101928)
SEC_ACK_BIT = 2
KEY_TABLE_GROUP = 0x01067860  # CA: + band*0x1C0 + key_idx*0x1C
KEY_TABLE_STA = 0x01064260    # CA: + user*0x50
KEY_TABLE_CTX = 0x0107A7E0    # CA: + slot*0x20

# RX info: offset -> (width, name, source descriptor window offset or None)
RX_INFO = {
    0x00: (2, "payload_len", None),
    0x02: (1, "mac_header_len", None),
    0x04: (1, "rx_window_family", 0x12),
    0x05: (1, "flags", None),
    0x06: (1, "module_vap_index", None),
    0x07: (1, "channel", None),
    0x08: (1, "class_nibble", None),
    0x09: (1, "rx_flags_format", None),
    0x0A: (1, "desc_w2", 0x02),
    0x0B: (1, "tid", 0x0D),
    0x0C: (1, "desc_w1b_bit7", 0x1B),
    0x0D: (1, "desc_w1a", 0x1A),
    0x0E: (1, "desc_flags_0e", None),
    0x0F: (1, "desc_w13_hi", 0x13),
    0x10: (1, "band_and_flags", None),
    0x11: (2, "frame_len", 0x16),
    0x13: (2, "user_index", 0x10),
    0x15: (2, "frame_control", 0x0E),
    0x17: (2, "mpdu_seq_num", 0x14),
    0x19: (2, "desc_word_p0", 0x00),
    0x1B: (2, "desc_word_p5", 0x18),
    0x1D: (2, "desc_word_p3", 0x04),
    0x1F: (2, "desc_word_p1", 0x06),
    0x21: (4, "host_chain_word", 0x08),
    0x25: (2, "host_desc_14", 0x0C),
    0x27: (1, "rssi", None),
    0x28: (2, "rx_status", None),
}


def rx_desc_decode(desc):
    """Normalize the 32-byte hw RX descriptor W[] the way both artifacts do.

    Returns a bytearray of the 48-byte info block. Fields with no descriptor
    source (+0x00/+0x02/+0x05/+0x06/+0x07/+0x08 bit0/+0x10/+0x27/+0x28) are
    filled by the callers (header-length computation / firmware completion)
    and stay zero here.
    """
    if len(desc) != RX_DESC_LEN:
        raise ValueError("descriptor must be 32 bytes")
    w = desc
    info = bytearray(RX_INFO_LEN)

    def u16(off):
        return w[off] | (w[off + 1] << 8)

    # +0x04 window family
    info[0x04] = w[0x12]
    # +0x08: class nibble from W[0x03] high nibble, bit0 from W[0x01] bit4
    info[0x08] = (w[0x03] & 0xF0) | ((w[0x01] >> 4) & 0x01)
    # +0x09: bits0/1 = W[0x01] bits6/7 ; bits2-5 = (W[0x1B] & 0xF) << 2
    info[0x09] = ((w[0x01] >> 6) & 0x03) | ((w[0x1B] & 0x0F) << 2)
    # +0x0A = W[0x02]
    info[0x0A] = w[0x02]
    # +0x0B = W[0x0D] low nibble ; +0x0F = W[0x0D] high nibble
    info[0x0B] = w[0x0D] & 0x0F
    info[0x0F] = w[0x0D] >> 4
    # +0x0C = W[0x1B] bit7 ; +0x0D = W[0x1A]
    info[0x0C] = (w[0x1B] >> 7) & 0x01
    info[0x0D] = w[0x1A]
    # +0x0E: bits2-4 = (W[0x04] & 7) << 2 ; bit5 = W[0x07] bit7 ; bits0-1 host
    info[0x0E] = ((w[0x04] & 0x07) << 2) | (((w[0x07] >> 7) & 1) << 5)
    # +0x11 frame_len = u16 W[0x16]
    info[0x11:0x13] = u16(0x16).to_bytes(2, "little")
    # +0x13 user index = u12 u16 W[0x10]
    info[0x13:0x15] = (u16(0x10) & 0x0FFF).to_bytes(2, "little")
    # +0x15 frame control = u16 W[0x0E] verbatim
    info[0x15:0x17] = u16(0x0E).to_bytes(2, "little")
    # +0x17 MPDU seq = u12(u16 W[0x14] >> 4)
    info[0x17:0x19] = ((u16(0x14) >> 4) & 0x0FFF).to_bytes(2, "little")
    # +0x19 = u12 u16 W[0x00]
    info[0x19:0x1B] = (u16(0x00) & 0x0FFF).to_bytes(2, "little")
    # +0x1B = u12 u16 W[0x18]
    info[0x1B:0x1D] = (u16(0x18) & 0x0FFF).to_bytes(2, "little")
    # +0x1D = u12(u16 W[0x04] >> 4)
    info[0x1D:0x1F] = ((u16(0x04) >> 4) & 0x0FFF).to_bytes(2, "little")
    # +0x1F = u12 u16 W[0x06]
    info[0x1F:0x21] = (u16(0x06) & 0x0FFF).to_bytes(2, "little")
    # +0x21 = u32 W[0x08] ; +0x25 = u16 W[0x0C]
    info[0x21:0x25] = u16(0x08).to_bytes(2, "little") + u16(0x0A).to_bytes(2, "little")
    info[0x25:0x27] = u16(0x0C).to_bytes(2, "little")
    return info


def mac_header_len(frame_control):
    """802.11 header length from the FC word (vendor hmac_rx_get_mac_header_len)."""
    tods = (frame_control >> 8) & 1
    fromds = (frame_control >> 9) & 1
    order = (frame_control >> 15) & 1
    ftype = (frame_control >> 2) & 3
    subtype = (frame_control >> 4) & 0xF
    if ftype != 2:          # not data
        return 0x18 + (4 if order else 0)
    return (0x1E if (tods and fromds) else 0x18) + (4 if order else 0) + \
           (2 if (subtype & 0x8) else 0)


def payload_len(frame_control, frame_len):
    hdr = mac_header_len(frame_control)
    return max(0, frame_len - hdr)


def tx_entry_encode(buf_devva, frame_len, path_class, hdr_flag, hdr_nibble, vap_type):
    if frame_len > 0xFFF:
        raise ValueError("frame_len must fit 12 bits")
    if path_class not in (0, 1, 2, 3, 4):
        raise ValueError("path class 0..4")
    if not 0 <= hdr_nibble <= 0xF:
        raise ValueError("hdr nibble 0..15")
    if vap_type not in (1, 2, 3):
        raise ValueError("vap type maps to ctl[21:20] = 1/2/3")
    ctl = (frame_len & 0xFFF)
    ctl |= (path_class & 0x7) << 12
    ctl |= (hdr_flag & 1) << 15
    ctl |= (hdr_nibble & 0xF) << 16
    ctl |= (vap_type & 0x3) << 20
    return buf_devva.to_bytes(4, "little") + ctl.to_bytes(4, "little")


def tx_entry_decode(entry):
    if len(entry) != 8:
        raise ValueError("entry must be 8 bytes")
    buf = int.from_bytes(entry[0:4], "little")
    ctl = int.from_bytes(entry[4:8], "little")
    return dict(buf_devva=buf,
                frame_len=ctl & 0xFFF,
                path_class=(ctl >> 12) & 0x7,
                hdr_flag=(ctl >> 15) & 1,
                hdr_nibble=(ctl >> 16) & 0xF,
                vap_type=(ctl >> 20) & 0x3)


def txq_cell_index(user, tid):
    if not 0 <= tid <= TXQ_TID_MAX:
        raise ValueError("tid 0..7")
    if not 0 <= user <= TXQ_USER_MAX:
        raise ValueError("user 0..145")
    return TXQ_CELL * (tid + 8 * user)


def key_route(cipher_low, key_index):
    """Return 'data' / 'mgmt' / 'wep' / 'reject' exactly like the 0x0078 worker."""
    if cipher_low > 0x0D:
        return "reject"
    bit = 1 << cipher_low
    if bit & CIPHER_DATA_MASK:
        return "data" if key_index <= 3 else "reject"
    if bit & CIPHER_MGMT_MASK:
        return "mgmt" if key_index in (4, 5) else "reject"
    if bit & CIPHER_WEP_MASK:
        return "wep" if key_index <= 5 else "reject"
    return "reject"


def ba_relay(subtype, uid, tid=0, baw=64, timeout=0, amsdu=0, dialog=0, policy=0):
    body = bytearray(32)
    body[0] = 3
    body[1] = subtype
    body[2:4] = uid.to_bytes(2, "little")
    body[7] = tid & 0xF
    body[0x0C:0x0E] = baw.to_bytes(2, "little")
    body[0x10:0x12] = timeout.to_bytes(2, "little")
    body[0x12] = amsdu
    body[0x14] = dialog
    body[0x15] = policy
    return bytes(body)


def ba_ampdu(start, tid, seq, uid, flow=0):
    body = bytearray(8)
    body[0] = 0 if start else 1
    body[1] = tid & 0xF
    if start:
        body[2:4] = seq.to_bytes(2, "little")
    body[4:6] = uid.to_bytes(2, "little")
    body[6] = flow
    return bytes(body)


def ba_notify(uid, tid, value):
    body = bytearray(20)
    body[0:2] = uid.to_bytes(2, "little")
    body[2] = tid & 0xF
    body[3] = value
    return bytes(body)


def g1_id13_frame(frame, channel, rssi, status=0):
    """Build the D2H g1 id13 wire message (12 hdr + 48 info + MPDU)."""
    frame = bytes(frame)
    flen = len(frame)
    info = bytearray(RX_INFO_LEN)
    info[0x02] = 24
    info[0x07] = channel
    info[0x11:0x13] = flen.to_bytes(2, "little")
    info[0x27] = rssi & 0xFF
    info[0x28:0x2A] = status.to_bytes(2, "little")
    hdr = bytearray(12)
    hdr[0] = 1                         # group 1 (hmac D2H)
    hdr[1] = 0                         # dst nibble 0 = host
    hdr[4:6] = (flen + D2H_G1_ID13_MPDU).to_bytes(2, "little")
    hdr[6] = 13
    hdr[0x0A:0x0C] = HCC_TAG.to_bytes(2, "little")
    return bytes(hdr) + bytes(info) + frame


def g1_id13_decode(msg):
    if len(msg) < D2H_G1_ID13_MPDU:
        raise ValueError("short g1 id13 message")
    total = int.from_bytes(msg[4:6], "little")
    if total != len(msg):
        raise ValueError("total != message length")
    if (msg[0] & 0xF) != 1 or msg[6] != 13:
        raise ValueError("not a g1 id13 message")
    if int.from_bytes(msg[0x0A:0x0C], "little") != HCC_TAG:
        raise ValueError("bad HCC tag")
    flen = int.from_bytes(msg[12 + 0x11:12 + 0x13], "little")   # info +0x11
    if flen != total - D2H_G1_ID13_MPDU:
        raise ValueError("info frame_len != total-60")
    return dict(group=msg[0] & 0xF, id=msg[6], total=total, frame_len=flen,
                channel=msg[12 + 0x07], rssi=msg[12 + 0x27],
                frame=msg[D2H_G1_ID13_MPDU:])


# ---------------------------------------------------------------- address formulas

def bar0_io(ca):
    if not 0x40000000 <= ca <= 0x401FFFFF:
        raise ValueError("not an IO CA")
    return IO_BAR0_BASE + (ca - 0x40000000)


def bar0_ram(runtime):
    return RAM_BAR0_BASE + runtime


def bar0_pktram(ca):
    if not 0x01000000 <= ca <= 0x01FFFFFF:
        raise ValueError("not a PKTRAM CA")
    return PKTRAM_BAR0_BASE + (ca - 0x01000000)


def phys(bar0):
    return PHYS_BASE + bar0


PROBES = [
    # (name, ca_formula_address, bar0, expected, note)
    ("firmware region-5 anchor", 0x00040000, bar0_ram(0x00040000), 0x00046971),
    ("D2H bitmap", 0x40039014, bar0_io(0x40039014), 0x00000004),
    ("MAC slot5 band0 +0x10", 0x40040010, bar0_io(0x40040010), 0x02060850),
    ("MSDU-info ptr table", 0x01060850, bar0_pktram(0x01060850), 0x01060850),
    ("SEC ack", 0x40101928, bar0_io(0x40101928), 0x00000004),
    ("PM object state byte", 0x00117C00 + 0x250, bar0_ram(0x00117C00 + 0x250), None),
    ("PM object pointer reg", 0x40101250, bar0_io(0x40101250), 0x00117C00),
    ("key table group band0", 0x01067860, bar0_pktram(0x01067860), None),
]


# ---------------------------------------------------------------- selftest

def _checks():
    out = []

    def ck(cond, name):
        out.append((bool(cond), name))

    # ---- info table geometry: 27 documented fields, 41 bytes; the reserved
    # bytes +0x03 and +0x2A..+0x2F are zero-filled by the producer.
    covered = bytearray(RX_INFO_LEN)
    for off, (width, _n, _s) in sorted(RX_INFO.items()):
        ck(off + width <= RX_INFO_LEN, "info field 0x%02x inside 0x30" % off)
        for b in range(off, off + width):
            ck(covered[b] == 0, "info byte 0x%02x single-owner" % b)
            covered[b] = 1
    reserved = {0x03} | set(range(0x2A, 0x30))
    ck({i for i, v in enumerate(covered) if not v} == reserved,
       "only the documented reserved bytes are uncovered")
    ck(sum(covered) == 41, "41 info bytes documented")
    ck(len(RX_INFO) == 27, "27 info fields")

    # ---- descriptor -> info normalisation KAT
    # synthetic descriptor for a QoS-data frame: W[0x0E] = FC 0x0088,
    # SN 0x123 -> W[0x14] = 0x123 << 4, len 116 -> W[0x16] = 116,
    # user 7 -> W[0x10] = 7, TID 3 -> W[0x0D] = 0x53 (tid 3, hi nibble 5)
    d = bytearray(RX_DESC_LEN)
    d[0x00:0x02] = (0x0AB).to_bytes(2, "little")      # P0
    d[0x0E:0x10] = (0x0088).to_bytes(2, "little")     # FC = QoS data
    d[0x10:0x12] = (7).to_bytes(2, "little")          # user
    d[0x14:0x16] = (0x123 << 4).to_bytes(2, "little")  # SN
    d[0x16:0x18] = (116).to_bytes(2, "little")        # frame_len
    d[0x0D] = 0x53
    info = rx_desc_decode(d)
    ck(int.from_bytes(info[0x11:0x13], "little") == 116, "desc->info frame_len")
    ck(int.from_bytes(info[0x15:0x17], "little") == 0x0088, "desc->info FC word")
    ck(int.from_bytes(info[0x13:0x15], "little") == 7, "desc->info user index")
    ck(int.from_bytes(info[0x17:0x19], "little") == 0x123, "desc->info MPDU SN")
    ck(info[0x0B] == 3, "desc->info TID")
    ck(info[0x0F] == 5, "desc->info +0x0F nibble")
    ck(int.from_bytes(info[0x19:0x1B], "little") == 0xAB, "desc->info P0")
    ck(len(info) == 0x30, "info length 0x30")

    # ---- 802.11 header-length rule (FC word)
    ck(mac_header_len(0x0040) == 0x18 + 0, "probe-req FC -> 24 hdr")
    ck(mac_header_len(0x0088) == 0x18 + 0 + 2, "QoS data FC -> 26 hdr")
    ck(mac_header_len(0x0388) == 0x1E + 2, "4-addr QoS data FC -> 32 hdr")
    ck(mac_header_len(0x8000) == 0x18 + 4, "order bit -> +4")
    ck(payload_len(0x0088, 116) == 116 - 26, "payload_len subtracts hdr")
    ck(payload_len(0x0088, 10) == 0, "payload_len clamps 0")

    # ---- TX ring entry KAT
    e = tx_entry_encode(0x83FD7000, 0x2C2, 2, 1, 0x9, 2)
    ck(len(e) == 8, "TX entry 8 bytes")
    ck(int.from_bytes(e[0:4], "little") == 0x83FD7000, "TX entry buf devva")
    dec = tx_entry_decode(e)
    ck(dec["frame_len"] == 0x2C2, "TX entry len")
    ck(dec["path_class"] == 2, "TX entry class")
    ck(dec["hdr_flag"] == 1, "TX entry hdr flag")
    ck(dec["hdr_nibble"] == 0x9, "TX entry hdr nibble")
    ck(dec["vap_type"] == 2, "TX entry vap type")
    ck(dec["vap_type"] << 20 == 0x00200000, "vap type at ctl 21:20")
    try:
        tx_entry_encode(0, 0x1000, 0, 0, 0, 1)
        ck(False, "12-bit length bound enforced")
    except ValueError:
        ck(True, "12-bit length bound enforced")

    # ---- TXQ cell index
    ck(txq_cell_index(0, 0) == 0, "cell user0/tid0 = 0")
    ck(txq_cell_index(0, 7) == 7 * 12, "cell user0/tid7")
    ck(txq_cell_index(1, 0) == 8 * 12, "cell user1/tid0 = 96")
    ck(txq_cell_index(145, 7) == 12 * (7 + 8 * 145), "cell max index")
    # the 0x2524-byte TXQ table is header + 148 user blocks of 0x40 (the
    # (user,tid) 12-B ring-descriptor cells live in the ready-id2 PKTRAM table)
    ck(0x24 + 148 * 0x40 == TXQ_TABLE_BYTES, "TXQ table = 0x24 + 148*0x40")
    try:
        txq_cell_index(TXQ_USER_MAX + 1, 0)
        ck(False, "user bound enforced")
    except ValueError:
        ck(True, "user bound enforced")

    # ---- BA info record size
    ck(BA_INFO_RECORD * BA_INFO_ENTRIES == 2048, "tx_ba_info = 2048 B")

    # ---- BA wires
    r = ba_relay(1, 0x1234, tid=2, dialog=0x42, policy=1, amsdu=1)
    ck(len(r) == 32 and r[0] == 3 and r[1] == 1, "0x0A relay shape")
    ck(int.from_bytes(r[2:4], "little") == 0x1234, "0x0A uid")
    ck(r[7] == 2 and int.from_bytes(r[0x0C:0x0E], "little") == 64, "0x0A tid/BAW")
    ck(r[0x14] == 0x42 and r[0x15] == 1, "0x0A dialog/policy")
    a = ba_ampdu(True, 2, 0x534, 0x1234)
    ck(len(a) == 8 and a[0] == 0 and a[1] == 2, "0x0B start shape")
    ck(int.from_bytes(a[2:4], "little") == 0x534, "0x0B seq")
    ck(ba_ampdu(False, 2, 0, 0x1234)[0] == 1, "0x0B end flag")
    n = ba_notify(0x1234, 2, 0)
    ck(len(n) == 20 and int.from_bytes(n[0:2], "little") == 0x1234, "0x1C shape")
    ck(n[2] == 2 and n[3] == 0, "0x1C tid/value")

    # ---- key body + cipher classes
    ck(KEY_BODY_LEN == 0x44, "0x78 body 0x44")
    ck(key_route(4, 0) == "data", "CCMP data key")
    ck(key_route(8, 3) == "data", "GCMP data key idx3")
    ck(key_route(4, 4) == "reject", "CCMP at mgmt idx rejected")
    ck(key_route(6, 4) == "mgmt", "AES-CMAC mgmt key")
    ck(key_route(11, 5) == "mgmt", "BIP-GMAC-128 mgmt key")
    ck(key_route(1, 0) == "wep", "WEP40")
    ck(key_route(0, 0) == "reject", "unknown cipher rejected")
    ck(key_route(14, 0) == "reject", "cipher > 0x0D rejected")
    ck(KEY_LEN_MAX == 0x20 and SEQ_LEN_MAX == 0x10, "key/seq bounds")

    # ---- D2H g1 id13 round trip
    frame = bytes(24 + 4)      # 28-byte synthetic mgmt frame
    msg = g1_id13_frame(frame, channel=6, rssi=0xAA, status=0x0040)
    ck(len(msg) == 12 + 48 + len(frame), "g1 id13 total = 60 + frame_len")
    dec = g1_id13_decode(msg)
    ck(dec["frame_len"] == len(frame) and dec["total"] == len(msg), "g1 id13 decode len")
    ck(dec["channel"] == 6 and dec["rssi"] == 0xAA, "g1 id13 channel/rssi")
    ck(dec["frame"] == frame, "g1 id13 frame at +0x3C")
    bad = bytearray(msg)
    bad[0] = 2                    # wrong group
    try:
        g1_id13_decode(bytes(bad))
        ck(False, "g1 id13 group gate")
    except ValueError:
        ck(True, "g1 id13 group gate")

    # ---- probe address formulas
    ck(bar0_io(0x40039014) == 0x3F1014, "IO formula D2H bitmap")
    ck(bar0_io(0x40040010) == 0x3F8010, "IO formula MAC +0x10")
    ck(bar0_ram(0x00040000) == 0x6F8000, "region-5 formula anchor")
    ck(bar0_pktram(0x01060850) == 0x238850, "PKTRAM formula anchor")
    ck(bar0_io(0x40101928) == 0x4B9928, "SEC ack BAR0")
    ck(bar0_ram(0x00117C00 + 0x250) == 0x7CFE50, "PM state BAR0")
    ck(bar0_io(0x40101250) == 0x4B9250, "PM pointer reg BAR0")
    ck(bar0_pktram(0x01067860) == 0x23F860, "group key table BAR0")
    ck(bar0_pktram(0x01064260) == 0x23C260, "STA key table BAR0")
    ck(bar0_pktram(0x0107A7E0) == 0x2527E0, "key ctx BAR0")
    ck(bar0_io(0x4000604C) == 0x3BE04C, "PM trigger BAR0")
    ck(bar0_io(0x4004200C) == 0x3FA00C, "chainA key-access BAR0 band0")
    ck(bar0_io(0x4006200C) == 0x41A00C, "chainA key-access BAR0 band1")
    for name, _ca, b0, exp in PROBES:
        ck(b0 <= 0xFFFFFFFF, "probe %s BAR0 in range" % name)
        if exp is not None:
            ck(exp <= 0xFFFFFFFF, "probe %s expected in range" % name)

    # ---- documentation invariants that must not drift
    ck(D2H_G1_ID13_MPDU == 0x3C and D2H_G1_ID13_HDR + D2H_G1_ID13_INFO == 0x3C,
       "mgmt frame at +0x3C")
    ck(RX_BUF_MPDU_OFF == RX_HOST_PREFIX + RX_DESC_LEN,
       "vendor RX buffer = 8 prefix + 32 desc")
    ck(SEC_ACK_BIT == 2, "SEC ack bit 2")
    return out


def selftest():
    checks = _checks()
    bad = [n for ok, n in checks if not ok]
    for ok, n in checks:
        print(("PASS  " if ok else "FAIL  ") + n)
    print("\n%d checks, %d failed" % (len(checks), len(bad)))
    return 1 if bad else 0


def layout():
    print("# RX descriptor W[0..0x1F] -> 48-byte info map")
    print("| W off | buf off | info target | width | name |")
    print("| ---: | ---: | ---: | ---: | --- |")
    for off, (width, name, src) in sorted(RX_INFO.items(), key=lambda kv: kv[1][2] or 0x100):
        if src is None:
            continue
        print("| 0x%02X | 0x%02X | 0x%02X | %d | %s |" %
              (src, src + RX_HOST_PREFIX, off, width, name))
    print("\n# info fields with no descriptor source (caller/firmware written)")
    for off, (width, name, src) in sorted(RX_INFO.items()):
        if src is None:
            print("  0x%02X  %-20s %d B" % (off, name, width))


def probes():
    print("# read-only probes (BAR0 / phys = 0x40000000+BAR0)")
    for name, ca, b0, exp in PROBES:
        print("%-28s CA 0x%08X  BAR0 0x%08X  phys 0x%08X  expected %s" %
              (name, ca, b0, phys(b0),
               "-" if exp is None else "0x%08X" % exp))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    if "--layout" in sys.argv:
        layout()
        sys.exit(0)
    if "--probes" in sys.argv:
        probes()
        sys.exit(0)
    print(__doc__)
    sys.exit(2)
