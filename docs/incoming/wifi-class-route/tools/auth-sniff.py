#!/usr/bin/env python3
"""auth-sniff.py - the laptop-side 802.11 observer for the bench-ap admission fire.

Runs on the OBSERVER machine (the laptop), NOT on the router. This is the round-87 fire
precondition: prove the client actually transmits its unicast AUTH on air before any
box-side silence is interpreted as a receive-admission failure.

The interface must already be in monitor mode on the AP's channel:

    sudo ip link set wlanX down
    sudo iw dev wlanX set type monitor
    sudo ip link set wlanX up
    sudo iw dev wlanX set channel 6
    sudo python3 auth-sniff.py -i wlanX -s 60

The script only reads (AF_PACKET); it never configures anything and restores nothing. Put the
interface back afterwards with:

    sudo ip link set wlanX down
    sudo iw dev wlanX set type managed
    sudo ip link set wlanX up

What it counts (the BSSID defaults to the bench AP):
  beacon      our AP radiating (subtype 0x08, addr2/addr3 == BSSID)
  probe-req   a client probing (subtype 0x04, addr1 broadcast)
  auth        a unicast AUTH to our BSSID (subtype 0x0b, addr1 == BSSID)  <- the datum
  assoc       a unicast ASSOC/REASSOC to our BSSID (subtypes 0x00/0x02)

Exit status: 0 if at least one AUTH to our BSSID was seen, 1 otherwise (or on setup error).

Usage:
  auth-sniff.py [-i IFACE] [-s SECONDS] [-b BSSID] [-v]

Requires: Linux, root or CAP_NET_RAW, an interface already in monitor mode.
"""

import argparse
import socket
import struct
import sys
import time

DEFAULT_BSSID = "02:00:68:69:35:01"
SSID = b"bench-ap"

AUTH = 0x0B


def mac(b):
    return ":".join("%02x" % x for x in b)


def bssid_bytes(text):
    parts = text.split(":")
    if len(parts) != 6:
        raise argparse.ArgumentTypeError("BSSID must be aa:bb:cc:dd:ee:ff")
    return bytes(int(p, 16) for p in parts)


def main():
    ap = argparse.ArgumentParser(description="802.11 observer for the bench-ap admission fire")
    ap.add_argument("-i", "--iface", required=True, help="monitor-mode interface (e.g. wlp2s0)")
    ap.add_argument("-s", "--seconds", type=int, default=60, help="capture window (default 60)")
    ap.add_argument("-b", "--bssid", type=bssid_bytes, default=bssid_bytes(DEFAULT_BSSID),
                    help="AP BSSID (default %s)" % DEFAULT_BSSID)
    ap.add_argument("-v", "--verbose", action="store_true", help="print every matching frame")
    ap.add_argument("-t", "--timeline", action="store_true",
                    help="print the beacon first/last offsets and a per-second histogram")
    args = ap.parse_args()

    sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0003))
    sock.bind((args.iface, 0))
    sock.settimeout(0.5)

    counts = {"total": 0, "beacon": 0, "probe": 0, "auth": 0, "assoc": 0, "ssid": 0}
    beacon_times = []
    auth_sa = []
    t0 = time.time()
    deadline = t0 + args.seconds

    print("capturing on %s for %ds (BSSID %s, SSID %r)..." %
          (args.iface, args.seconds, mac(args.bssid), SSID.decode()), flush=True)

    while time.time() < deadline:
        try:
            pkt = sock.recv(4096)
        except socket.timeout:
            continue
        except OSError as exc:
            print("capture error: %s" % exc, file=sys.stderr)
            return 1

        if len(pkt) < 24:
            continue
        # radiotap: version(1) pad(1) len(2, LE)
        rt_len = struct.unpack_from("<H", pkt, 2)[0]
        if rt_len + 24 > len(pkt):
            continue
        ofs = rt_len
        fc = pkt[ofs]
        ftype = (fc >> 2) & 0x3
        subtype = (fc >> 4) & 0xF
        addr1 = pkt[ofs + 4:ofs + 10]
        addr2 = pkt[ofs + 10:ofs + 16]
        addr3 = pkt[ofs + 16:ofs + 22]

        counts["total"] += 1
        ours = args.bssid in (addr1, addr2, addr3)
        if SSID in pkt:
            counts["ssid"] += 1

        if ftype == 0:  # management
            if subtype == 0x08 and ours:
                counts["beacon"] += 1
                beacon_times.append(time.time() - t0)
            elif subtype == 0x04 and addr1 == b"\xff" * 6:
                counts["probe"] += 1
            elif subtype == AUTH and addr1 == args.bssid:
                counts["auth"] += 1
                sa = mac(addr2)
                if sa not in auth_sa:
                    auth_sa.append(sa)
                print("AUTH ON AIR: SA=%s DA=%s len=%d" % (sa, mac(addr1), len(pkt)), flush=True)
            elif subtype in (0x00, 0x02) and addr1 == args.bssid:
                counts["assoc"] += 1
                print("ASSOC ON AIR: SA=%s DA=%s subtype=0x%02x" %
                      (mac(addr2), mac(addr1), subtype), flush=True)

        if args.verbose and ours:
            print("frame type=%d subtype=0x%02x a1=%s a2=%s a3=%s" %
                  (ftype, subtype, mac(addr1), mac(addr2), mac(addr3)), flush=True)

    print()
    print("window %.0fs: frames=%d beacon=%d probe_req=%d auth=%d assoc=%d ssid_bytes=%d" %
          (args.seconds, counts["total"], counts["beacon"], counts["probe"],
           counts["auth"], counts["assoc"], counts["ssid"]), flush=True)
    if args.timeline and beacon_times:
        first = beacon_times[0]
        last = beacon_times[-1]
        span = max(0.001, last - first)
        print("beacon timeline: first=%.2fs last=%.2fs span=%.2fs (%.1f/s)" %
              (first, last, last - first, len(beacon_times) / span), flush=True)
        hist = {}
        for bt in beacon_times:
            sec = int(bt)
            hist[sec] = hist.get(sec, 0) + 1
        for sec in sorted(hist):
            print("  t=%2ds: %s" % (sec, "#" * min(60, hist[sec])), flush=True)
    if counts["auth"]:
        print("VERDICT: AUTH-ON-AIR PASS (SA: %s)" % ", ".join(auth_sa), flush=True)
        return 0
    if counts["probe"] + counts["beacon"] + counts["ssid"] == 0 and counts["total"] == 0:
        print("VERDICT: NO FRAMES AT ALL - the interface is not in monitor mode on a live channel",
              file=sys.stderr)
        return 1
    print("VERDICT: NO AUTH TO OUR BSSID - if the client says it is authenticating, the fire is "
          "INVALID (the client never put the auth on air); do not blame the box", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
