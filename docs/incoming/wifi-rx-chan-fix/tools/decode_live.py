#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""decode_live.py - re-derive the 2026-11-29 g1 id13 refusal block.

HOST-ONLY, no network.  The inputs are the LIVE device telemetry bytes quoted
by the delivery-gate fire (the driver's own "refused reason=bad-channel" line)
- live device output, NOT vendor binary.  The tool asserts the corrected
48-byte RX-info layout (../LAYOUT.md), the header field decode, the absence of
the channel-6 value from the block, and the channel-mode facts the lane's fix
is built on.  It is the Python twin of (and is cross-checked by) the C KAT
tools/rx_chan_fix_selftest.c.

  .provision-venv/bin/python tools/decode_live.py            # decode + asserts
  .provision-venv/bin/python tools/decode_live.py --selftest # asserts only, quiet
"""
import sys

# The 12-byte HCC header of the live refusal (hdr= field).
HDR = bytes.fromhex("01 00 00 00 b0 00 0d 00 00 00 5a 5a")

# The 48-byte RX-info block of the live refusal (info= field).  The printer
# emits exactly HIMG2_RX_INFO_LEN = 48 bytes; the canonical block is the one
# also recorded by the wifi-rx-payload2 KAT.  The long zero run ends with the
# RSSI byte 0xaa exactly at info+0x27 (the vendor cb+39 offset).
INFO = bytes.fromhex(
    "5c 00 18 00 ff a0 00 00 11 0e 00 00 00 ff 04 03 "
    "00 74 00 ff 0f 40 00 ea 08 00 00 ff 0f 00 00 00 "
    "00 00 00 00 00 00 00 aa 00 00 00 00 00 00 00 00")

WIRE_LEN = 176        # the live node length (wire_len=176)
AVAIL = 164           # the live staged payload (avail=164)

# The lane's corrected layout constants (src/hi5622_rx_parse_logic.h).
RX_GROUP = 1
RX_ID = 13
TAG = 0x5A5A
HDR_LEN = 12
INFO_LEN = 48
FRAME_OFF = HDR_LEN + INFO_LEN          # 60
INFO_CHANNEL = 0x07
INFO_FRAME_LEN = 0x11
INFO_ROUTE = 0x15
INFO_PAYLOAD = 0x00
INFO_HDRLEN = 0x02
INFO_RSSI = 0x27
MIN_FRAME = 24
MAX_FRAME = 1612


def u16(b, off):
    return b[off] | (b[off + 1] << 8)


def s8(v):
    return v - 256 if v > 127 else v


def chan_to_freq(ch):
    """Vendor formula; returns (freq, known)."""
    if 1 <= ch <= 13:
        return 2407 + 5 * ch, True
    if ch == 14:
        return 2484, True
    if 182 <= ch <= 196:
        return 4000 + 5 * ch, True
    if 32 <= ch <= 177:
        return 5000 + 5 * ch, True
    return 0, False


def decode():
    assert len(HDR) == HDR_LEN, "header is 12 bytes"
    assert len(INFO) == INFO_LEN, "RX info is 48 bytes"
    group = HDR[0] & 0x0F
    msg_id = u16(HDR, 6)
    tag = u16(HDR, 10)
    total = u16(HDR, 4)
    frame_len = total - FRAME_OFF
    payload_len = u16(INFO, INFO_PAYLOAD)
    header_len = INFO[INFO_HDRLEN]
    ch = INFO[INFO_CHANNEL]
    info_frame_len = u16(INFO, INFO_FRAME_LEN)
    route = u16(INFO, INFO_ROUTE)
    rssi = s8(INFO[INFO_RSSI])
    freq, known = chan_to_freq(ch)

    # ---- assertions: the corrected layout on the live instance ----
    assert group == RX_GROUP and msg_id == RX_ID and tag == TAG
    assert total == WIRE_LEN, "hdr[4:5] = transport total = wire_len"
    assert AVAIL == total - HDR_LEN, "avail = payload after the 12-byte header"
    assert info_frame_len == frame_len, "info+0x11 (u16 LE) == total - 60"
    assert payload_len == frame_len - header_len, "info+0x00 == frame_len - 24"
    assert header_len == 24, "info+0x02 = 24 (802.11 header length)"
    assert MIN_FRAME <= frame_len <= MAX_FRAME
    assert (route & 0x000C) == 0, "route bits 2:3 = 0 -> host delivery"
    assert ch == 0 and not known and freq == 0, "channel byte is 0 (unset)"
    assert rssi == -86, "info+0x27 = 0xaa = -86 dBm"

    # ---- the re-derivation: ch 6 is NOT in this block ----
    assert 0x06 not in INFO, "no 0x06 byte in the 48-byte RX info"
    assert not any(u16(INFO, i) == 2437 for i in range(INFO_LEN - 1)), \
        "no u16 2437 (0x2437) in the 48-byte RX info"
    assert 2437 not in (u16(HDR[i:i + 2], 0) for i in range(HDR_LEN - 1)), \
        "no u16 2437 in the HCC header either"

    return {
        "group": group, "dst_nibble": HDR[1] >> 4, "total": total,
        "msg_id": msg_id, "tag": tag, "frame_len": frame_len,
        "payload_len": payload_len, "header_len": header_len,
        "ch": ch, "freq": freq, "known": known, "rssi": rssi,
        "route": route, "wire_len": WIRE_LEN, "avail": AVAIL,
    }


def main(argv):
    selftest = "--selftest" in argv
    d = decode()
    if not selftest:
        print("live g1 id13 block (2026-11-29 17:00 delivery-gate fire)")
        print("  hdr  : " + " ".join("%02x" % b for b in HDR))
        print("  info : " + " ".join("%02x" % b for b in INFO))
        print()
        print("  hdr[0]&0xF        = %u  group 1 (family)" % d["group"])
        print("  hdr[1]>>4         = %u  dst nibble 0 = host delivery" % d["dst_nibble"])
        print("  hdr[4:5] u16 LE   = %u  0x%04x transport total = frame_len + 60"
              % (d["total"], d["total"]))
        print("  hdr[6:7] u16 LE   = %u  0x%04x message id 13 (NOT a length)"
              % (d["msg_id"], d["msg_id"]))
        print("  hdr[10:11] u16 LE = 0x%04x tag" % d["tag"])
        print("  info+0x00 u16 LE  = %u  payload_len = frame_len - header_len"
              % d["payload_len"])
        print("  info+0x02         = %u  802.11 header length" % d["header_len"])
        print("  info+0x07         = 0x%02x  channel byte UNSET (0 = unknown)" % d["ch"])
        print("  info+0x11 u16 LE  = %u  frame_len = total - 60 (live-confirmed:"
              " the refusal came AFTER this gate)" % d["frame_len"])
        print("  info+0x15 u16 LE  = 0x%04x route word (bits 2:3 = 0 = host)"
              % d["route"])
        print("  info+0x27 s8      = %d  RSSI dBm (0xaa)" % d["rssi"])
        print("  -> freq           = %u MHz (channel_known=%u)"
              % (d["freq"], int(d["known"])))
        print()
        print("  ch-6 scan of the 48-byte block: no 0x06 byte, no u16 2437,")
        print("  no u16 6 anywhere -> the ch-6 value is NOT transported in this")
        print("  message on this boot.  +7 is the firmware's unset per-chip")
        print("  channel cache (u8[chip+0xD72] = 0 under host-driven bring-up).")
        print("  => the old unconditional strict gate was the delivery bug.")
    print("decode_live: ALL ASSERTS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
