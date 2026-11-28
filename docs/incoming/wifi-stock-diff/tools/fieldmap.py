#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""fieldmap.py - per-key distinct-body field map from a stock H2D sampler log.

Lane: wifi-stock-diff (host-only). Stdlib only. Same validity rule as
stock_timeline.py. Prints, for one g0 id1 config key, the distinct bodies as
offset/hex lines and a nonzero-offset list. Local analysis output only.
"""
import re
import sys

M_RE = re.compile(
    r"^M ts_ms=(\d+) ch=(\d+) idx=(\d+) prime=(\d+) node=0x([0-9a-fA-F]+) "
    r"len=(\d+) flags=0x([0-9a-fA-F]+) total=(\d+) group=(\d+) bid=0x([0-9a-fA-F]+) "
    r"vap=(\d+) chip=(\d+) id=(\d+) dst=(\d+) hex=([0-9a-fA-F]*)$")


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: fieldmap.py <sampler log> <key, e.g. 0x0127>\n")
        return 2
    key = int(argv[2], 0)
    seen = set()
    with open(argv[1], errors="replace") as fh:
        for line in fh:
            m = M_RE.match(line.strip())
            if not m:
                continue
            (ts, ch, idx, prime, node, ln, flags, total, grp, bid,
             vap, chip, mid, dst, hx) = m.groups()
            if int(ln) != int(total):
                continue
            b = bytes.fromhex(hx)[:int(total)]
            if int(grp) != 0 or int(mid) != 1 or len(b) < 24:
                continue
            k = b[20] | (b[21] << 8)
            if k != key:
                continue
            blen = b[22] | (b[23] << 8)
            body = b[24:24 + blen]
            if body in seen:
                continue
            seen.add(body)
            print("=== body len %d ts=%s chip=%s" % (len(body), ts, chip))
            for off in range(0, len(body), 16):
                chunk = body[off:off + 16]
                if any(chunk):
                    print("  +0x%02x: %s" % (off, chunk.hex()))
            nz = ["+0x%02x=%02x" % (off + i, v)
                  for off in range(0, len(body), 16)
                  for i, v in enumerate(body[off:off + 16]) if v]
            print("  nonzero: " + " ".join(nz))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
