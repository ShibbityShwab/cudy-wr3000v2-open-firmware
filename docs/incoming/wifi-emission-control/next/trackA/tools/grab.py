#!/usr/bin/env python3
"""grab.py - print one or more function bodies from the vendor-module Ghidra decompiler dump.
Usage: grab.py NAME_OR_HEXADDR [...]   (Ghidra address = module symbol address + 0x10000)
"""
import re, sys

DUMP = "/home/shibbityshwab/vendorassoc/ko25-dump.c"
HDR = re.compile(r"^/\* ===== (\S+) @ ([0-9a-fA-F]+) ===== \*/", re.M)

def main():
    src = open(DUMP, "r", errors="replace").read()
    heads = [(m.start(), m.group(1), int(m.group(2), 16)) for m in HDR.finditer(src)]
    heads.sort()
    for want in sys.argv[1:]:
        w = want.lower()
        found = False
        for i, (pos, name, addr) in enumerate(heads):
            ok = (name.lower() == w)
            if not ok:
                try:
                    ok = (int(w, 16) == addr)
                except ValueError:
                    ok = False
            if ok:
                end = heads[i+1][0] if i+1 < len(heads) else len(src)
                print(src[pos:end])
                found = True
        if not found:
            print("/* NOT FOUND: %s */" % want)

if __name__ == "__main__":
    main()
