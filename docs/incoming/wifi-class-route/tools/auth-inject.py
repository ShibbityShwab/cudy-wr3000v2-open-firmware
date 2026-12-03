#!/usr/bin/env python3
"""auth-inject.py - beacon-independent unicast AUTH stimulus for the bench-ap admission test.

Runs on the OBSERVER/CLIENT machine (the one with the Wi-Fi NIC), not on the router. The
interface must already be in monitor mode on the AP's channel:

    sudo ip link set wlanX down
    sudo iw dev wlanX set type monitor
    sudo ip link set wlanX up
    sudo iw dev wlanX set channel 6
    sudo python3 auth-inject.py -i wlanX --sa [client-mac-redacted] --count 5

Why this exists: on a boot where the AP does not radiate its beacon, mac80211 refuses
`iw connect` (no BSS entry) and wpa_supplicant's ap_scan=0 never associates. A crafted
AUTH to the AP's BSSID exercises exactly the hard MAC's unicast receive admission with no
beacon dependency, and the client MAC is ours (SA), so the box's `rx_parse` can name it.

Two stimulus kinds are built:
  --kind probe   a broadcast PROBE REQUEST carrying SSID "bench-ap" (the CONTROL: the box
                 demonstrably delivers broadcast probes, so an unseen probe means the injection
                 path or the box's RX is not working - do not blame the admission)
  --kind auth    the unicast AUTH (the actual admission test)

The AUTH frame is a standard open-system AUTH:
    FC 0xB0 (management, auth) | dur 0 | addr1 DA=BSSID | addr2 SA | addr3 BSSID |
    seq | body {alg=0, seq=1, status=0}
with a minimal 8-byte radiotap header (version 0, len 8, present 0).

Read-only on the router: it just transmits 802.11 frames from this host. No device access.

Usage:
  auth-inject.py -i IFACE --sa CLIENT_MAC [-b BSSID] [-c COUNT] [-t INTERVAL] [-v]

Exit 0 if every send() succeeded, 1 otherwise.
"""

import argparse
import socket
import struct
import sys
import time

BSSID = "02:00:68:69:35:01"
RADIOTAP = bytes([0x00, 0x00, 0x08, 0x00, 0x00, 0x00, 0x00, 0x00])  # version0, len 8, present 0


def mac_bytes(text):
    parts = text.split(":")
    if len(parts) != 6:
        raise argparse.ArgumentTypeError("MAC must be aa:bb:cc:dd:ee:ff")
    return bytes(int(p, 16) for p in parts)


def build_probe(sa, seq):
    fc = bytes([0x40, 0x00])          # management, probe request
    dur = b"\x00\x00"
    addr1 = b"\xff" * 6
    addr3 = b"\xff" * 6
    seq_ctrl = struct.pack("<H", (seq & 0x0FFF) << 4)
    ssid = b"bench-ap"
    ies = bytes([0x00, len(ssid)]) + ssid          # SSID IE
    ies += bytes([0x01, 0x04, 0x02, 0x04, 0x0B, 0x16])  # supported rates
    return RADIOTAP + fc + dur + addr1 + sa + addr3 + seq_ctrl + ies


def build_auth(sa, bssid, seq):
    fc = bytes([0xB0, 0x00])
    dur = b"\x00\x00"
    addr1 = bssid
    addr2 = sa
    addr3 = bssid
    seq_ctrl = struct.pack("<H", (seq & 0x0FFF) << 4)
    body = struct.pack("<HHH", 0, 1, 0)  # open system, auth seq 1, status 0
    return RADIOTAP + fc + dur + addr1 + addr2 + addr3 + seq_ctrl + body


def main():
    ap = argparse.ArgumentParser(description="inject a unicast AUTH at the bench AP")
    ap.add_argument("-i", "--iface", required=True, help="monitor-mode interface")
    ap.add_argument("--sa", type=mac_bytes, required=True, help="client SA (our station MAC)")
    ap.add_argument("-b", "--bssid", type=mac_bytes, default=mac_bytes(BSSID),
                    help="AP BSSID (default %s)" % BSSID)
    ap.add_argument("-c", "--count", type=int, default=5, help="frames to send (default 5)")
    ap.add_argument("-t", "--interval", type=float, default=0.2, help="seconds between frames")
    ap.add_argument("-k", "--kind", choices=["auth", "probe"], default="auth",
                    help="stimulus kind (default auth)")
    ap.add_argument("-v", "--verbose", action="store_true", help="hexdump each frame")
    args = ap.parse_args()

    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW)
    sock.bind((args.iface, 0))

    sent = 0
    for i in range(args.count):
        if args.kind == "probe":
            frame = build_probe(args.sa, i)
        else:
            frame = build_auth(args.sa, args.bssid, i)
        try:
            sock.send(frame)
            sent += 1
        except OSError as exc:
            print("send %d failed: %s" % (i + 1, exc), file=sys.stderr)
            return 1
        if args.verbose:
            print("sent #%d len=%d: %s" % (i + 1, len(frame), frame.hex()), flush=True)
        time.sleep(args.interval)

    print("sent %d %s frames to %s from %s on %s" %
          (sent, args.kind.upper(), ":".join("%02x" % b for b in args.bssid),
           ":".join("%02x" % b for b in args.sa), args.iface), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
