#!/usr/bin/env python3
"""summ.py -- per-function semantic summary from the Ghidra dump.

For each requested function: address, size in lines, vendor log tags, called functions,
oam log strings, and any hardcoded hcc/config keys it passes to senders.
"""
import re, sys
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from dumpfn import load

CALLRE = re.compile(r'\b([a-zA-Z_][a-zA-Z0-9_]*(?:\.[0-9]+)?)\s*\(')
IGNORE = {'if', 'for', 'while', 'switch', 'return', 'sizeof', 'do', 'else', 'typedef'}


def summarize(name, text):
    lines = text.splitlines()
    tags = []
    for m in re.finditer(r'\{hmac_[a-zA-Z0-9_]+|"[^"]*hmac_[a-zA-Z0-9_]+[^"]*"', text):
        t = m.group(0).strip('"').strip('{')
        tags.append(t)
    seen = {}
    for t in tags:
        seen[t] = seen.get(t, 0) + 1
    calls = {}
    for m in CALLRE.finditer(text):
        c = m.group(1)
        if c in IGNORE or c.startswith(('oam_', 'oal_')):
            continue
        calls[c] = calls.get(c, 0) + 1
    return lines, seen, calls


def main():
    idx, order = load()
    pats = sys.argv[1:]
    for pat in pats:
        hits = [n for n in order if n == pat] or [n for n in order if pat in n]
        for h in hits:
            text = idx[h][1]
            lines, tags, calls = summarize(h, text)
            print(f"\n===== {h} @ {idx[h][0]:08x}  ({len(lines)} lines) =====")
            print("  tags:", ', '.join(sorted(tags)))
            print("  calls:", ', '.join(f"{k}({v})" for k, v in sorted(calls.items())))
            logs = re.findall(r'"(\{[^"]{0,120})"', text)
            for l in logs[:12]:
                print("   log:", l[:150])


if __name__ == '__main__':
    main()
