#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""rx_payload_decode.py - decode the D2H HCC group-1 id-13 delivered-frame
message of the Hi5622V100 firmware (lane wifi-rx-payload2, HOST-ONLY).

The wire layout is decoded in ../PAYLOAD-MAP.md from the firmware builder at
CA 0xB9780/0xBA0A0-0xBA17A and the vendor host decoder (wifi-ap-mgmt T5).
This tool:

  --selftest   asserts the offset map against the COMMITTED LANE EVIDENCE
               (the F1-closed live line + the cited tables of wifi-ap-mgmt,
               wifi-rx-crx-gating, wifi-rx-idx-field, wifi-rx-post-class) and
               round-trips a SYNTHETIC 375-byte fixture built from that layout;
  --layout     prints the offset map table;
  --demo       decodes the synthetic fixture (not vendor bytes);
  --hex HEX    decodes a live captured payload (whitespace/0x separated);
  --hex-file F decodes the payload in a hex-dump file.

It never opens the vendor firmware image and never prints a vendor byte.
"""
import argparse
import re
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
REPO = LANE.parents[3]

# ---------------------------------------------------------------- layout ---
HDR_LEN = 12
INFO_LEN = 48
FRAME_OFF = HDR_LEN + INFO_LEN           # 60
RX_GROUP = 1
RX_ID = 13
HCC_TAG = 0x5A5A
INFO_CHANNEL = 0x07
INFO_FRAME_LEN = 0x11
INFO_ROUTE = 0x15
INFO_CLASS = 0x08
INFO_RSSI = 0x27
INFO_STATUS16 = 0x28
INFO_PAYLOAD_LEN = 0x00
INFO_HDRLEN = 0x02
MIN_FRAME = 24
MAX_FRAME = 1612

# field map rows used by --layout and asserted by --selftest
LAYOUT = [
    (0x00, 12, "HCC header", "group/id/total/tag (see T2)", "firmware builder 0xBA144-0xBA172 + hcc_msg_tx 0x102760"),
    (0x0C, 48, "RX info", "channel/len/class/route/RSSI (see T3)", "firmware normalisation 0xB98EA-0xB9A56"),
    (0x3C, None, "802.11 MPDU", "frame_len = total - 60 bytes", "MPDU copy 0xBA174; host strip 60"),
]

# vendor channel -> frequency (hmac_rx_mgmt_send_to_host)
def chan_to_freq(ch):
    if 1 <= ch <= 13:
        return 2407 + 5 * ch
    if ch == 14:
        return 2484
    if 182 <= ch <= 196:
        return 4000 + 5 * ch
    if 32 <= ch <= 177:
        return 5000 + 5 * ch
    return None


def _u16(b, o):
    return b[o] | (b[o + 1] << 8)


def _s8(v):
    return v - 256 if v >= 128 else v


# 802.11 fixed-body lengths (management subtypes)
FIXED_BODY = {0: 4, 1: 6, 2: 10, 3: 6, 4: 0, 5: 12, 8: 12, 9: 0,
              10: 2, 11: 6, 12: 2, 13: 2}


def _ie_clean(buf):
    """True iff buf is exactly an IE chain (id/len TLVs) with no slack."""
    i = 0
    n = len(buf)
    while i < n:
        if i + 2 > n:
            return False
        ln = buf[i + 1]
        i += 2 + ln
        if i > n:
            return False
    return i == n


def fcs_guess(frame):
    """Heuristic: does the delivered MPDU include the 4-byte 802.11 FCS?

    The firmware copies the MAC RX length verbatim and the vendor passes it to
    cfg80211 unchanged, so the answer is a MAC RX-config property [U].  This
    walks the IE chain after the subtype fixed body: 'fcs' when the IEs consume
    len-4, 'no-fcs' when they consume len, 'ambiguous'/'malformed' otherwise.
    """
    if len(frame) < 24:
        return "short"
    fc = _u16(frame, 0)
    if (fc >> 2) & 3 != 0:
        return "n/a-data"
    body = 24 + FIXED_BODY.get((fc >> 4) & 0xF, 0)
    if len(frame) < body:
        return "short"
    rem = frame[body:]
    clean = _ie_clean(rem)                    # hypothesis: no FCS in frame
    clean4 = len(rem) >= 4 and _ie_clean(rem[:-4])  # hypothesis: 4-byte FCS
    if clean and not clean4:
        return "no-fcs"
    if clean4 and not clean:
        return "fcs"
    if clean and clean4:
        return "ambiguous"                    # both hypotheses parse
    return "malformed"


def decode(buf, wire_len=None):
    """Decode one transport buffer.  Returns (verdict, dict)."""
    out = {}
    if wire_len is None:
        wire_len = len(buf)
    out["wire_len"] = wire_len
    if len(buf) < HDR_LEN:
        return "bad-arg", out
    out["avail"] = len(buf) - HDR_LEN
    hdr = buf[:HDR_LEN]
    out["group"] = hdr[0] & 0x0F
    out["src_nibble"] = hdr[0] >> 4
    if out["group"] != RX_GROUP or _u16(hdr, 6) != RX_ID:
        return "skip", out
    out["dst_nibble"] = hdr[1] >> 4
    out["alloc_nibble"] = hdr[1] & 0x0F
    out["dst_unit"] = hdr[2]
    out["dst_module"] = hdr[3]
    out["total"] = _u16(hdr, 4)
    out["msg_id"] = _u16(hdr, 6)
    out["hdr8"] = hdr[8]
    out["dispatch_idx"] = hdr[9]
    out["tag"] = _u16(hdr, 10)
    payload = buf[HDR_LEN:]
    if out["tag"] != HCC_TAG:
        return "tag-mismatch", out
    if out["total"] != wire_len:
        return "total!=wire-len", out
    if out["total"] < FRAME_OFF + MIN_FRAME:
        return "total<84", out
    if len(payload) < out["total"] - HDR_LEN:
        return "payload-truncated", out
    frame_len = out["total"] - FRAME_OFF
    out["frame_len"] = frame_len
    info = payload[:INFO_LEN]
    out["payload_len"] = _u16(info, INFO_PAYLOAD_LEN)
    out["header_len"] = info[INFO_HDRLEN]
    out["class_nibble"] = info[INFO_CLASS] >> 4
    out["info_len_field"] = _u16(info, INFO_FRAME_LEN)
    out["route"] = _u16(info, INFO_ROUTE)
    out["channel"] = info[INFO_CHANNEL]
    out["rssi"] = _s8(info[INFO_RSSI])
    out["status16"] = _u16(info, INFO_STATUS16)
    if out["info_len_field"] != frame_len:
        return "info-len!=total-60", out
    if not (MIN_FRAME <= frame_len <= MAX_FRAME):
        return "frame-len-out-of-window", out
    freq = chan_to_freq(out["channel"])
    if freq is None:
        return "bad-channel", out
    out["freq"] = freq
    frame = payload[INFO_LEN:INFO_LEN + frame_len]
    out["mpdu"] = frame
    out["fc"] = _u16(frame, 0)
    out["proto"] = out["fc"] & 3
    out["type"] = (out["fc"] >> 2) & 3
    out["subtype"] = (out["fc"] >> 4) & 0x0F
    out["tods"] = frame[1] & 1
    out["fromds"] = (frame[1] >> 1) & 1
    out["protected"] = (frame[1] >> 6) & 1
    out["addr1"] = frame[4:10]
    out["addr2"] = frame[10:16]
    out["addr3"] = frame[16:22]
    out["seq"] = _u16(frame, 22)
    out["fcs_guess"] = fcs_guess(frame)
    return "ok", out


def _mac(a):
    return ":".join("%02x" % b for b in a)


# ------------------------------------------------------------ fixture -----
def fixture(frame_len=315, channel=6, fc0=0xB0, fc1=0x00):
    """SYNTHETIC 375-byte transport built from the documented layout only."""
    total = FRAME_OFF + frame_len
    buf = bytearray(total)
    buf[0] = RX_GROUP | 0x20
    buf[1] = 0x00
    buf[2] = 0x00
    buf[3] = 0x12
    buf[4:6] = total.to_bytes(2, "little")
    buf[6:8] = RX_ID.to_bytes(2, "little")
    buf[8] = 0x00
    buf[9] = buf[1] >> 4
    buf[10:12] = HCC_TAG.to_bytes(2, "little")
    info = memoryview(buf)[HDR_LEN:HDR_LEN + INFO_LEN]
    info[INFO_HDRLEN] = 0x18
    info[0x04] = 0x01
    info[INFO_CHANNEL] = channel
    info[INFO_CLASS] = 0x10
    info[INFO_FRAME_LEN:INFO_FRAME_LEN + 2] = frame_len.to_bytes(2, "little")
    info[INFO_ROUTE:INFO_ROUTE + 2] = (0).to_bytes(2, "little")
    info[INFO_RSSI] = 0xD6                       # -42 dBm
    mpdu = memoryview(buf)[FRAME_OFF:FRAME_OFF + frame_len]
    mpdu[0] = fc0
    mpdu[1] = fc1
    mpdu[4:10] = bytes.fromhex("02 00 68 69 35 01")   # addr1 (BSSID)
    mpdu[10:16] = bytes.fromhex("02 11 22 33 44 55")  # addr2 (client)
    mpdu[16:22] = bytes.fromhex("02 00 68 69 35 01")  # addr3 (BSSID)
    mpdu[22:24] = (0x1234).to_bytes(2, "little")
    return bytes(buf)


# ------------------------------------------------------------- selftest ---
class Checker:
    def __init__(self):
        self.n = 0
        self.fail = 0

    def ck(self, name, cond):
        self.n += 1
        if cond:
            print("PASS %s" % name)
        else:
            self.fail += 1
            print("FAIL %s" % name)

    def eq(self, name, got, want):
        self.ck("%s (got %r)" % (name, got), got == want)


def read_evidence(rel):
    p = REPO / rel
    if not p.is_file():
        print("MISSING evidence file: %s" % p)
        return ""
    return p.read_text(errors="replace")


def selftest():
    c = Checker()

    # 1. the layout constants (the offset map)
    c.eq("hdr 12 B", HDR_LEN, 12)
    c.eq("info 48 B", INFO_LEN, 48)
    c.eq("MPDU at +60", FRAME_OFF, 60)
    c.eq("group 1", RX_GROUP, 1)
    c.eq("id 13", RX_ID, 13)
    c.eq("tag 0x5a5a", HCC_TAG, 0x5A5A)
    c.eq("channel at +7", INFO_CHANNEL, 7)
    c.eq("frame_len at +17", INFO_FRAME_LEN, 17)
    c.eq("route at +0x15", INFO_ROUTE, 0x15)
    c.eq("RSSI at +0x27", INFO_RSSI, 39)
    c.eq("60 = 12 + 48", FRAME_OFF, HDR_LEN + INFO_LEN)

    # 2. the committed evidence anchors (the tool reads ONLY committed text)
    f1 = read_evidence("build/evidence-bench-gates/2026-11-29-F1-CLOSED.txt")
    for a in ("len=375", "hdr g=1 id=13", "total=0x177", "tag=0x5a5a",
              "tag=OK len=OK", "payload[363]"):
        c.ck("F1-closed line contains %r" % a, a in f1)
    apm = read_evidence("opensource/docs/incoming/wifi-ap-mgmt/TABLES.md")
    for a in ("HCC header 12 B | RX info 48 B | 802.11 frame (total - 60) B",
              "**channel number**", "= total - 60", "**RSSI**"):
        c.ck("ap-mgmt T5 contains %r" % a, a in apm)
    crx = read_evidence("opensource/docs/incoming/wifi-rx-crx-gating/TABLES.md")
    for a in ("0xBA0F8", "frame_len = RX-info +0x11", "0xBA146",
              "total = frame_len + 60", "0xBA156", "0xBA150", "id = 13",
              "0xBA174", "0xBA17A"):
        c.ck("crx-gating T1 contains %r" % a, a in crx)
    idx = read_evidence("opensource/docs/incoming/wifi-rx-idx-field/TABLES.md")
    for a in ("+0x41", "+0x47", "+0x4F"):
        c.ck("idx-field T3 contains %r" % a, a in idx)
    post = read_evidence("opensource/docs/incoming/wifi-rx-post-class/TABLES.md")
    for a in ("rxinfo[0x15]", "0xB9D1E"):
        c.ck("post-class T2/T5 contains %r" % a, a in post)

    # 3. the synthetic 375-byte fixture round-trips
    buf = fixture()
    c.eq("fixture length 375", len(buf), 375)
    v, d = decode(buf)
    c.eq("375 B verdict", v, "ok")
    c.eq("total", d["total"], 375)
    c.eq("payload 363", d["avail"], 363)
    c.eq("frame_len 315", d["frame_len"], 315)
    c.eq("MPDU starts at +60", d["mpdu"], buf[60:])
    c.eq("channel 6 -> 2437", d["freq"], 2437)
    c.eq("RSSI -42", d["rssi"], -42)
    c.eq("route 0 (host)", d["route"], 0)
    c.eq("dst nibble 0", d["dst_nibble"], 0)
    c.eq("dispatch idx 0", d["dispatch_idx"], 0)
    c.eq("dst module 0x12", d["dst_module"], 0x12)
    c.eq("class nibble 1", d["class_nibble"], 1)
    c.eq("fc 0x00b0", d["fc"], 0x00B0)
    c.eq("type mgmt", d["type"], 0)
    c.eq("subtype auth 11", d["subtype"], 11)
    c.eq("seq 0x1234", d["seq"], 0x1234)
    c.eq("addr1 bssid", _mac(d["addr1"]), "02:00:68:69:35:01")
    c.eq("addr2 client", _mac(d["addr2"]), "02:11:22:33:44:55")
    c.eq("addr3 bssid", _mac(d["addr3"]), "02:00:68:69:35:01")
    c.eq("263 bytes of IE-less body", len(d["mpdu"]) - 24, 291)
    c.eq("FCS guess on the bare fixture (291 zero bytes is not an IE chain)",
         d["fcs_guess"], "malformed")

    # 4. the channel -> frequency table (vendor formula)
    for ch, f in ((1, 2412), (6, 2437), (13, 2472), (14, 2484), (36, 5180),
                  (165, 5825), (184, 4920)):
        c.eq("chan %u -> %u MHz" % (ch, f), chan_to_freq(ch), f)
    for ch in (0, 15, 31, 178, 197):
        c.eq("chan %u refused" % ch, chan_to_freq(ch), None)

    # 5. field isolation: each byte drives its field
    b = bytearray(fixture())
    b[12 + INFO_CHANNEL] = 11
    v, d = decode(bytes(b))
    c.eq("info+7 drives the channel", (v, d["channel"], d["freq"]), ("ok", 11, 2462))
    b = bytearray(fixture())
    b[12 + INFO_RSSI] = 0xB0
    v, d = decode(bytes(b))
    c.eq("info+0x27 drives RSSI", (v, d["rssi"]), ("ok", -80))
    b = bytearray(fixture())
    b[12 + INFO_FRAME_LEN] = 100
    c.eq("info+0x11 mismatch refused", decode(bytes(b))[0], "info-len!=total-60")
    b = bytearray(fixture())
    del b[-1]
    c.eq("payload one byte short refused",
         decode(bytes(b), wire_len=375)[0], "payload-truncated")

    # 6. fail-closed gates
    b = bytearray(fixture()); b[0] = 2 | 0x20
    c.eq("group 2 -> skip", decode(bytes(b))[0], "skip")
    b = bytearray(fixture()); b[6] = 12
    c.eq("id 12 -> skip", decode(bytes(b))[0], "skip")
    b = bytearray(fixture()); b[10] = 0x11
    c.eq("tag mismatch", decode(bytes(b))[0], "tag-mismatch")
    b = bytearray(fixture())
    c.eq("wire length mismatch", decode(bytes(b), wire_len=374)[0], "total!=wire-len")
    b = bytearray(fixture()); b[4:6] = (80).to_bytes(2, "little")
    c.eq("total < 84 refused", decode(bytes(b), wire_len=80)[0], "total<84")
    b = bytearray(fixture()); b[12 + INFO_CHANNEL] = 0
    c.eq("channel 0 refused", decode(bytes(b))[0], "bad-channel")
    b = bytearray(fixture()); b[12 + INFO_CHANNEL] = 200
    c.eq("channel 200 refused", decode(bytes(b))[0], "bad-channel")

    # 7. a data frame decodes (the delivery decision is the driver's)
    v, d = decode(fixture(fc0=0x08, fc1=0x02))
    c.eq("data frame type 2", (v, d["type"], d["fromds"]), ("ok", 2, 1))
    c.eq("data FCS heuristic n/a", d["fcs_guess"], "n/a-data")

    # 8. the FCS heuristic on synthetic IE chains
    def with_ies(n_ies, fcs, fc0=0xB0):
        base = 24 + FIXED_BODY[11]     # auth: 6-byte fixed body
        ies = b""
        for i in range(n_ies):
            ies += bytes([0x30 + i, 2, 0xAA, 0xBB])
        flen = base + len(ies) + (4 if fcs else 0)
        buf = fixture(frame_len=flen, fc0=fc0)
        mv = bytearray(buf)
        mv[FRAME_OFF + base:FRAME_OFF + base + len(ies)] = ies
        if fcs:
            # an FCS is pseudo-random: model it as bytes that cannot continue
            # the IE chain (id 0x07, length 0xFF -> overruns the frame)
            mv[FRAME_OFF + base + len(ies):FRAME_OFF + base + len(ies) + 4] = \
                b"\x07\xff\xff\xff"
        return bytes(mv)
    # a trailing FCS is 4 bytes that usually do NOT continue the IE chain
    c.eq("IE chain + non-IE trailing 4 bytes -> fcs",
         decode(with_ies(2, True))[1]["fcs_guess"], "fcs")
    # an IE of length 6: dropping its last 4 bytes breaks the chain, so the
    # no-FCS hypothesis is the only clean one
    ie6 = bytes([0x30, 6, 1, 2, 3, 4, 5, 6])
    b6 = bytearray(fixture(frame_len=24 + FIXED_BODY[11] + len(ie6), fc0=0xB0))
    b6[FRAME_OFF + 24 + FIXED_BODY[11]:FRAME_OFF + 24 + FIXED_BODY[11] + len(ie6)] = ie6
    c.eq("IE chain ending on a 6-byte IE -> no-fcs",
         decode(bytes(b6))[1]["fcs_guess"], "no-fcs")
    c.eq("IE chain ending exactly at the last byte -> ambiguous",
         decode(with_ies(2, False))[1]["fcs_guess"], "ambiguous")
    bad = bytearray(with_ies(2, False))
    bad[FRAME_OFF + 24 + 6] = 0x30
    bad[FRAME_OFF + 24 + 7] = 0xFF           # impossible IE length
    c.eq("impossible IE length -> malformed", decode(bytes(bad))[1]["fcs_guess"], "malformed")

    print("\nselftest: %d/%d PASS" % (c.n - c.fail, c.n))
    return 0 if c.fail == 0 else 1


# -------------------------------------------------------------- output ----
FIELD_TABLE = [
    (0x00, 1, "group low nibble = 1"),
    (0x01, 1, "dst nibble (hi) = 0 -> host delivery"),
    (0x02, 1, "dst record +1 (unit)"),
    (0x03, 1, "dst record +0 (module id)"),
    (0x04, 2, "total = 60 + frame_len"),
    (0x06, 2, "message id = 13"),
    (0x08, 1, "[U] header byte 8"),
    (0x09, 1, "dst nibble again (host dispatch index)"),
    (0x0A, 2, "tag 0x5a5a"),
]
INFO_TABLE = [
    (0x00, 2, "payload_len = frame_len - header_len"),
    (0x02, 1, "802.11 header length"),
    (0x04, 1, "RX window-family byte (G6)"),
    (0x07, 1, "channel"),
    (0x08, 1, "class nibble << 4 | flag"),
    (0x09, 1, "forward flag / secondary / misc"),
    (0x11, 2, "frame_len = total - 60"),
    (0x15, 2, "route word (bits 2:3: 0 host / 4 alt / 8 local)"),
    (0x27, 1, "RSSI (s8 dBm-like)"),
    (0x28, 2, "RX status word [U]"),
]


def print_layout():
    print("transport: 12-byte HCC header | 48-byte RX info | frame_len = total-60 MPDU\n")
    print("| offset | size | block | content |")
    print("| ---: | ---: | --- | --- |")
    for off, size, name, desc, src in LAYOUT:
        print("| 0x%03X | %s | %s | %s |" % (off, "-" if size is None else size, name, desc))
    print("\n12-byte header:")
    print("| off | size | field |")
    print("| ---: | ---: | --- |")
    for off, size, desc in FIELD_TABLE:
        print("| 0x%02X | %u | %s |" % (off, size, desc))
    print("\n48-byte RX info (relative to payload start / wire +12):")
    print("| off | size | field |")
    print("| ---: | ---: | --- |")
    for off, size, desc in INFO_TABLE:
        print("| 0x%02X | %u | %s |" % (off, size, desc))


def print_decode(buf, wire_len=None):
    v, d = decode(buf, wire_len)
    print("verdict: %s" % v)
    if v == "skip":
        print("(not the g1 id13 family - the driver ignores it silently)")
        return
    if "total" in d:
        print("transport: total=%u avail=%u frame_len=%s" %
              (d["total"], d["avail"], d.get("frame_len")))
        print("header: group=%u dst_nibble=%u dst_unit=%u dst_module=0x%02x "
              "dispatch_idx=%u tag=0x%04x hdr8=0x%02x" %
              (d["group"], d["dst_nibble"], d["dst_unit"], d["dst_module"],
               d["dispatch_idx"], d["tag"], d["hdr8"]))
    if v != "ok":
        return
    print("rxinfo: channel=%u (%u MHz) rssi=%d class=%u route=0x%04x "
          "payload_len=%u hdr_len=%u status16=0x%04x" %
          (d["channel"], d["freq"], d["rssi"], d["class_nibble"], d["route"],
           d["payload_len"], d["header_len"], d["status16"]))
    print("frame: len=%u fc=0x%04x type=%u subtype=0x%02x seq=0x%04x "
          "addr1=%s addr2=%s addr3=%s" %
          (d["frame_len"], d["fc"], d["type"], d["subtype"], d["seq"],
           _mac(d["addr1"]), _mac(d["addr2"]), _mac(d["addr3"])))
    print("       tods=%u fromds=%u protected=%u fcs_guess=%s" %
          (d["tods"], d["fromds"], d["protected"], d["fcs_guess"]))


def parse_hex(text):
    text = re.sub(r"0x", "", text)
    text = re.sub(r"[^0-9a-fA-F]", "", text)
    if len(text) % 2:
        raise SystemExit("hex string has an odd number of digits")
    return bytes.fromhex(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--layout", action="store_true")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--hex", metavar="HEX")
    ap.add_argument("--hex-file", metavar="FILE")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.layout:
        print_layout()
        return 0
    if args.demo:
        print("# synthetic 375-byte fixture (documented layout; NOT vendor bytes)")
        print_decode(fixture())
        return 0
    if args.hex:
        print_decode(parse_hex(args.hex))
        return 0
    if args.hex_file:
        print_decode(parse_hex(Path(args.hex_file).read_text()))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
