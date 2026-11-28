#!/usr/bin/env python3
"""dumpfn.py -- print decompiled functions from the Ghidra dump by exact name.

usage: dumpfn.py [-r REGEX] [-o OUT] [name ...]
  dumpfn.py hmac_ap_up_rx_mgmt
  dumpfn.py -r '^hmac_ap_' -o /path/out.c
"""
import re, sys, argparse

DUMP = "/home/shibbityshwab/vendormlme/evidence/ko-dump.c"


def load(path=DUMP):
    txt = open(path, encoding="utf-8", errors="replace").read()
    parts = re.split(r"(?=/\* ===== )", txt)
    idx = {}
    order = []
    for f in parts:
        m = re.match(r"/\* ===== (\S+) @ ([0-9A-Fa-f]+) ===== \*/", f)
        if m:
            name, addr = m.group(1), int(m.group(2), 16)
            if name in idx:            # duplicate symbol names: keep both, suffix
                n = 2
                while f"{name}#{n}" in idx:
                    n += 1
                name = f"{name}#{n}"
            idx[name] = (addr, f)
            order.append(name)
    return idx, order


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-r", "--regex")
    ap.add_argument("-o", "--out")
    ap.add_argument("-l", "--list", action="store_true")
    ap.add_argument("names", nargs="*")
    a = ap.parse_args()
    idx, order = load()
    if a.list:
        for n in order:
            print(f"{idx[n][0]:08x} {n}")
        return
    if a.regex:
        pat = re.compile(a.regex)
        sel = [n for n in order if pat.search(n)]
    else:
        sel = []
        for n in a.names:
            if n in idx:
                sel.append(n)
            else:
                hits = [k for k in order if n in k]
                print(f"# no exact match {n!r}; nearest: {hits[:10]}", file=sys.stderr)
        if not sel:
            sys.exit(1)
    outp = open(a.out, "w") if a.out else sys.stdout
    what = f"# {len(sel)} function(s)" if a.regex else f"# {len(sel)} function(s)"
    outp.write(f"/* ===== {what} ===== */\n\n")
    for n in sel:
        outp.write(idx[n][1])
        if not idx[n][1].endswith("\n\n"):
            outp.write("\n")
    if a.out:
        outp.close()
        print(f"wrote {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
