#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""stock_timeline.py - ordered decode of a stock vendor H2D sampler log.

Lane: wifi-stock-diff (host-only). Stdlib only.

Input: the omo_h2dsampler log (one M record per ring node). Keeps only records
where the node length word equals the frame's own total field (the validity
rule of ../wifi-stock-h2d-census), decodes the g0 id1 config-event key/len and
prints (a) a per-(group,id,key) census with the distinct bodies and (b) the
ordered timeline. No output is written back into the repository by this tool;
the raw bodies it prints are local analysis material only.

Exit codes: 0 ran, 2 usage/input error.
"""
import collections
import re
import sys

M_RE = re.compile(
    r"^M ts_ms=(\d+) ch=(\d+) idx=(\d+) prime=(\d+) node=0x([0-9a-fA-F]+) "
    r"len=(\d+) flags=0x([0-9a-fA-F]+) total=(\d+) group=(\d+) bid=0x([0-9a-fA-F]+) "
    r"vap=(\d+) chip=(\d+) id=(\d+) dst=(\d+) hex=([0-9a-fA-F]*)$")


def parse(path):
    rows = []
    with open(path, errors="replace") as fh:
        for line in fh:
            m = M_RE.match(line.strip())
            if not m:
                continue
            (ts, ch, idx, prime, node, ln, flags, total, grp, bid,
             vap, chip, mid, dst, hx) = m.groups()
            if int(ln) != int(total):
                continue
            b = bytes.fromhex(hx)
            if len(b) < int(total):
                continue
            b = b[:int(total)]
            g, i = int(grp), int(mid)
            key = None
            body = b""
            if g == 0 and i == 1 and len(b) >= 24:
                key = b[20] | (b[21] << 8)
                blen = b[22] | (b[23] << 8)
                body = b[24:24 + blen]
            rows.append((int(ts), g, i, key, int(total), body.hex(), bid, vap, chip))
    return rows


def main(argv):
    if len(argv) != 2:
        sys.stderr.write("usage: stock_timeline.py <sampler log>\n")
        return 2
    rows = parse(argv[1])
    by = collections.OrderedDict()
    for r in rows:
        by.setdefault((r[1], r[2], r[3]), []).append(r)
    print("### per-family census (%d valid records)" % len(rows))
    for k, v in sorted(by.items(),
                       key=lambda kv: (kv[0][0], kv[0][1],
                                       -1 if kv[0][2] is None else kv[0][2])):
        g, i, key = k
        bodies = collections.Counter(x[5] for x in v)
        kname = "0x%04x" % key if key is not None else "-"
        print("g%d id%d key=%s n=%d total=%d distinct_bodies=%d"
              % (g, i, kname, len(v), v[0][4], len(bodies)))
        for b, n in bodies.items():
            print("    n=%3d body(%d)=%s" % (n, len(b) // 2, b))
    print("\n### ordered timeline")
    for ts, g, i, key, total, body, bid, vap, chip in rows:
        kname = "0x%04x" % key if key is not None else "-"
        print("ts=%6d g%d id%d key=%s total=%3d bid=%s vap=%s chip=%s body=%s"
              % (ts, g, i, kname, total, bid, vap, chip, body))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
