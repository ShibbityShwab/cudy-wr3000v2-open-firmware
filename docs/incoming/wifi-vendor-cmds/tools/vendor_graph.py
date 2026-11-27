#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""vendor_graph.py - parse the vendor hi5622v100_wifi.ko disassembly (objdump -dr)
and build a function call graph plus the H2D message-sender census.

Host-only static analysis.  Reads a LOCAL disassembly text file (never embeds
vendor bytes).  Output is derived addresses/symbols only.

Usage:
  python3 vendor_graph.py parse  DIS   # verify parse counts
  python3 vendor_graph.py callers DIS SYM...
  python3 vendor_graph.py reach  DIS ROOT...
  python3 vendor_graph.py chain  DIS FUNC     # print calls inside FUNC in order
  python3 vendor_graph.py senders DIS          # all H2D sender functions
"""
import re
import sys
from collections import defaultdict, deque

FUNC = re.compile(r"^([0-9a-f]{8}) <([^>]+)>:\s*$")
INSN = re.compile(r"^\s+([0-9a-f]+):\s+([0-9a-f]{8})\s+(\S+)\s*(.*)$")
RELOC = re.compile(r"^\s+([0-9a-f]+):\s+R_ARM_(\S+)\s+(\S+?)(?:\+(0x[0-9a-f]+))?\s*$")
SEC = re.compile(r"^Disassembly of section (.+):\s*$")

# H2D send primitives (imported from plat.ko) and the wifi.ko local wrappers
TX_PRIMS = {
    "hcc_msg_tx", "hcc_msg_tx_to_core", "hmac_hcc_msg_tx_send",
}
CONFIG_SENDERS = {
    "hmac_config_send_event", "hdpp_config_send_event",
}
WAL_SENDERS = {
    "wal_send_cfg_event_msg_tx", "wal_wlan_cfg_module_host_process_entry",
}


def parse(path):
    """Return {name: {'addr':int,'insns':[(addr,mnem,ops)],'relocs':{addr:(type,sym,add)},
    'section':str}} plus the section map."""
    funcs = {}
    cur = None
    section = "?"
    with open(path, "r", errors="replace") as f:
        for ln in f:
            m = SEC.match(ln)
            if m:
                section = m.group(1)
                cur = None
                continue
            m = FUNC.match(ln)
            if m:
                cur = {"addr": int(m.group(1), 16), "name": m.group(2),
                       "insns": [], "relocs": {}, "section": section}
                funcs[m.group(2)] = cur
                continue
            if cur is None:
                continue
            m = RELOC.match(ln)
            if m:
                cur["relocs"][int(m.group(1), 16)] = (
                    m.group(2), m.group(3), int(m.group(4), 0) if m.group(4) else 0)
                continue
            m = INSN.match(ln)
            if m:
                cur["insns"].append(
                    (int(m.group(1), 16), m.group(3), m.group(4).strip()))
    return funcs


def by_name(funcs, name):
    if name in funcs:
        return funcs[name]
    cands = [f for n, f in funcs.items() if n == name or n.endswith("+" + name)]
    if len(cands) == 1:
        return cands[0]
    raise KeyError(f"{name}: {len(cands)} matches")


def call_targets(funcs, fn):
    """Yield (addr, callee_name) for direct BL/BLX relocations inside fn."""
    out = []
    for addr, mnem, ops in fn["insns"]:
        if not mnem.startswith("bl"):
            continue
        rel = fn["relocs"].get(addr)
        if rel and rel[0] in ("CALL", "JUMP24", "PC24"):
            sym = rel[1]
            if sym in funcs:
                out.append((addr, sym))
    return out


def callers_of(funcs, target):
    out = []
    for name, fn in funcs.items():
        for addr, callee in call_targets(funcs, fn):
            if callee == target:
                out.append((name, addr))
    return out


def reach(funcs, roots, maxdepth=8):
    seen = {}
    q = deque((r, 0) for r in roots)
    order = []
    while q:
        name, d = q.popleft()
        if name in seen:
            continue
        seen[name] = d
        order.append((name, d))
        if d >= maxdepth:
            continue
        try:
            fn = by_name(funcs, name)
        except KeyError:
            continue
        for _, callee in call_targets(funcs, fn):
            if callee not in seen:
                q.append((callee, d + 1))
    return order


def imm_scan_back(fn, idx, nback=40):
    """Recover mov/movw+movt immediates per register before insn index idx."""
    vals = {}
    regs = {}
    insns = fn["insns"]
    for j in range(idx - 1, max(0, idx - nback) - 1, -1):
        addr, mnem, ops = insns[j]
        parts = [p.strip() for p in ops.split(",")]
        if not parts:
            continue
        dst = parts[0]
        if mnem in ("mov", "movs") and len(parts) >= 2:
            m = re.match(r"#(0x[0-9a-f]+|\d+)$", parts[1])
            if m and dst not in regs:
                regs[dst] = int(m.group(1), 0)
        elif mnem in ("movw", "mov") and len(parts) >= 2:
            m = re.match(r"#(0x[0-9a-f]+|\d+)$", parts[1])
            if m and dst not in regs:
                regs[dst] = int(m.group(1), 0)
        elif mnem == "movt" and len(parts) >= 2:
            m = re.match(r"#(0x[0-9a-f]+|\d+)$", parts[1])
            if m and dst in regs and ("lo_" + dst) in regs:
                regs[dst] = (regs["lo_" + dst]) | (int(m.group(1), 0) << 16)
        elif mnem in ("ldr", "ldr.w") and len(parts) >= 2:
            # pc-relative literal load: resolve from .word entries
            if parts[1].startswith("[pc") and "r" not in dst:
                pass
        if mnem in ("movw", "mov") and len(parts) >= 2 and dst not in vals:
            m = re.match(r"#(0x[0-9a-f]+|\d+)$", parts[1])
            if m:
                vals[dst] = 0
    return regs


def main():
    cmd = sys.argv[1]
    funcs = parse(sys.argv[2])
    if cmd == "parse":
        print(f"functions: {len(funcs)}")
        print(f"insns: {sum(len(f['insns']) for f in funcs.values())}")
        print(f"relocs: {sum(len(f['relocs']) for f in funcs.values())}")
        return
    if cmd == "callers":
        for sym in sys.argv[3:]:
            print(f"## callers of {sym}")
            for name, addr in sorted(callers_of(funcs, sym), key=lambda x: x[1]):
                print(f"  {name} @ 0x{funcs[name]['addr']:x} (callsite 0x{addr:x})")
        return
    if cmd == "reach":
        for name, d in reach(funcs, sys.argv[3:], maxdepth=10):
            fn = funcs.get(name)
            if fn:
                print(f"d{d} 0x{fn['addr']:08x} {name}")
        return
    if cmd == "chain":
        for name in sys.argv[3:]:
            fn = by_name(funcs, name)
            print(f"## {name} @0x{fn['addr']:08x} section {fn['section']}")
            for addr, mnem, ops in fn["insns"]:
                rel = fn["relocs"].get(addr)
                tag = ""
                if rel and rel[1] in funcs:
                    tag = f"   ; -> {rel[1]}"
                print(f"  {addr:06x} {mnem:8s} {ops}{tag}")
        return
    if cmd == "senders":
        for prim in sorted(TX_PRIMS | CONFIG_SENDERS | WAL_SENDERS):
            cs = callers_of(funcs, prim)
            if cs:
                print(f"## {prim}: {len(cs)} call sites")
                for name, addr in sorted(cs, key=lambda x: x[1]):
                    print(f"  0x{addr:06x} in {name}")
        return
    sys.exit(f"unknown cmd {cmd}")


if __name__ == "__main__":
    main()
