#!/usr/bin/env python3
"""vendor_census.py - enumerate H2D send call sites in the vendor hi5622v100_wifi.ko
Ghidra decompile dump (ko25-dump.c). No vendor bytes are emitted: addresses, symbol
names, literal keys/lengths and argument expressions only.

Usage: vendor_census.py [--dump PATH] [--primitive NAME] [--json OUT]
Inputs: /home/shibbityshwab/vendorassoc/ko25-dump.c  (Ghidra dump, Ghidra addr = sym + 0x10000)
Regen for the vendor module pinned in the MASS-ULTRAWORK brief.
"""
import json, re, sys, argparse

HDR = re.compile(r"^/\* ===== (\S+) @ ([0-9a-fA-F]+) ===== \*/", re.M)
PRIMS = ["hmac_config_send_event", "hcc_msg_tx", "hmac_send_msg", "wal_send_cfg_event"]

def strip_strings(line):
    # remove C string literals so text mentions don't parse as calls
    return re.sub(r'"(?:[^"\\]|\\.)*"', '""', line)

def find_calls(src, prim):
    calls = []
    for m in re.finditer(re.escape(prim) + r"\s*\(", src):
        start = m.end()  # after '('
        depth = 1
        i = start
        n = len(src)
        while i < n and depth:
            c = src[i]
            if c == '(':
                depth += 1
            elif c == ')':
                depth -= 1
            i += 1
        if depth:
            continue
        args = src[start:i-1]
        # declaration / definition: first "arg" has a type keyword
        first = args.split(",")[0].strip()
        if re.match(r'^(const\s+)?(u?int\w*|undefined\d*|byte|ushort|short|int|char|void|long)\b', first) and "*" in first or first == "void":
            continue
        calls.append(args)
    return calls

def split_args(args):
    out, depth, cur = [], 0, ""
    for c in args:
        if c == '(':
            depth += 1
        elif c == ')':
            depth -= 1
        if c == ',' and depth == 0:
            out.append(cur.strip()); cur = ""
        else:
            cur += c
    if cur.strip() or out:
        out.append(cur.strip())
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", default="/home/shibbityshwab/vendorassoc/ko25-dump.c")
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    src = open(a.dump, "r", errors="replace").read()

    # function boundaries
    funcs = []  # (start, name, addr)
    for m in HDR.finditer(src):
        funcs.append((m.start(), m.group(1), int(m.group(2), 16)))
    funcs.sort()

    def enclosing(pos):
        lo, hi = 0, len(funcs)
        while lo < hi:
            mid = (lo + hi) // 2
            if funcs[mid][0] <= pos:
                lo = mid + 1
            else:
                hi = mid
        return funcs[lo-1] if lo else (0, "?", 0)

    rows = []
    for prim in PRIMS:
        for args in find_calls(src, prim):
            pos = src.find(prim + "(")  # not used
            rows.append((prim, args))
    # need position -> walk again properly
    rows = []
    for prim in PRIMS:
        for m in re.finditer(re.escape(prim) + r"\s*\(", src):
            start = m.end(); depth = 1; i = start; n = len(src)
            while i < n and depth:
                if src[i] == '(': depth += 1
                elif src[i] == ')': depth -= 1
                i += 1
            if depth: continue
            args = src[start:i-1]
            first = args.split(",")[0].strip()
            if re.search(r'\b(undefined\d*|uint\w*|int|byte|void|short|char|long)\b', first) and (first.startswith(('undefined','uint','int','byte','void','short','char','long','const'))):
                continue
            fn = enclosing(m.start())
            parts = split_args(args)
            rows.append({
                "prim": prim,
                "caller": fn[1],
                "caller_addr": "0x%x" % fn[2] if fn[2] else "?",
                "nargs": len(parts),
                "args": parts,
                "line": src.count("\n", 0, m.start()) + 1,
            })
    # dedupe (same prim/caller/args)
    seen = set(); uniq = []
    for r in rows:
        k = (r["prim"], r["caller_addr"], tuple(r["args"]))
        if k in seen: continue
        seen.add(k); uniq.append(r)
    rows = uniq

    def lit(s):
        s = s.strip()
        m = re.fullmatch(r'0x([0-9a-fA-F]+)', s)
        if m: return int(m.group(1), 16)
        if re.fullmatch(r'\d+', s): return int(s)
        return None

    print("== H2D send primitives: call-site census ==")
    for prim in PRIMS:
        sub = [r for r in rows if r["prim"] == prim]
        litkeys = [r for r in sub if prim == "hmac_config_send_event" and len(r["args"]) >= 2 and lit(r["args"][1]) is not None]
        print("%-28s total=%3d  literal-key=%3d  indirect=%3d" % (prim, len(sub), len(litkeys), len(sub)-len(litkeys)))
    print()
    print("== hmac_config_send_event: literal-key call sites (key, len, caller) ==")
    keyed = []
    for r in rows:
        if r["prim"] != "hmac_config_send_event": continue
        if len(r["args"]) < 4: continue
        k = lit(r["args"][1]); ln = lit(r["args"][2])
        if k is None: continue
        keyed.append((k, r["args"][2], ln, r["caller"], r["caller_addr"], r["args"][3], r["line"]))
    keyed.sort(key=lambda x: (x[0], x[4]))
    for k, lns, ln, caller, ca, body, line in keyed:
        lns_disp = ("0x%x" % ln) if ln is not None else lns
        print("key=0x%04x len=%-8s caller=%-42s @%s  body=%s" % (k, lns_disp, caller, ca, body[:40]))
    print()
    print("== hmac_config_send_event: indirect-key call sites (key not literal at this site) ==")
    for r in rows:
        if r["prim"] != "hmac_config_send_event": continue
        if len(r["args"]) < 4: continue
        if lit(r["args"][1]) is not None: continue
        print("caller=%-42s @%s args=%s" % (r["caller"], r["caller_addr"], ",".join(r["args"])))
    print()
    print("== other primitives (hcc_msg_tx / hmac_send_msg / wal_send_cfg_event) ==")
    for r in rows:
        if r["prim"] == "hmac_config_send_event": continue
        print("%-22s caller=%-40s @%s args=%s" % (r["prim"], r["caller"], r["caller_addr"], ",".join(r["args"])[:100]))
    if a.json:
        json.dump(rows, open(a.json, "w"), indent=1)
        print("\nwrote " + a.json)

if __name__ == "__main__":
    main()
