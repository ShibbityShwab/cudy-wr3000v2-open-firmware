#!/usr/bin/env python3
"""callgraph.py - relocation-aware call graph of the pinned vendor module (ET_REL, ARM).
Independent second derivation for the H2D census (the first is the Ghidra decompile dump).

Builds: section layout, function intervals, call/jump edges from .rel.* R_ARM_CALL/JUMP24,
and a backwards r1-literal resolver at hmac_config_send_event call sites.

Queries:
  callgraph.py callers  FUNC
  callgraph.py callees  FUNC
  callgraph.py reach    FUNC [depth]
  callgraph.py keys     [FUNC_FILTER]     # literal-key/call sites of hmac_config_send_event
  callgraph.py senders                    # functions that call the H2D primitives
Inputs: ROOTFS-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko + .provision-venv (capstone/pyelftools)
"""
import sys
from collections import defaultdict, deque
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN

KO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"
PRIMS = ("hmac_config_send_event", "hcc_msg_tx", "hmac_send_msg", "wal_send_cfg_event")
CALLT = ("R_ARM_CALL", "R_ARM_JUMP24", "R_ARM_PC24", "R_ARM_PLT32")

class Mod:
    def __init__(self, path=KO):
        self.f = open(path, "rb"); self.e = ELFFile(self.f)
        self.secs = {}
        self.symtab = self.e.get_section_by_name(".symtab")
        self.symname = {}          # strtab offset -> name
        self.sym_by_index = {}
        self.funcs = defaultdict(list)   # section name -> (start, end, name) merged
        self.sym_val = {}          # name -> (secname, value, size)
        self.fdata = {}
        self.base = {}             # ghidra base per section
        self._load()
    def _load(self):
        e = self.e
        names = [s.name for s in e.iter_sections()]
        for i, s in enumerate(e.iter_sections()):
            if s.name in (".text", ".text.unlikely", ".init.text"):
                self.fdata[s.name] = (s.data(), s["sh_size"])
                self.secs[i] = s.name
        # ghidra bases (empirically: sections laid out sequentially from 0x10000)
        cur = 0x10000
        for n in (".text", ".text.unlikely", ".init.text"):
            self.base[n] = cur
            cur += self.fdata[n][1]
        syms = []
        for idx, sym in enumerate(self.symtab.iter_symbols()):
            self.sym_by_index[idx] = sym
            if sym["st_shndx"] == "SHN_UNDEF":
                continue
            sec = self.secs.get(sym["st_shndx"])
            if sec is None: continue
            self.sym_val[sym.name] = (sec, sym["st_value"], sym["st_size"])
            if sym["st_info"]["type"] == "STT_FUNC" and sym["st_size"] > 0 and not sym.name.startswith("$"):
                syms.append((sec, sym["st_value"], sym["st_value"] + sym["st_size"], sym.name))
        # sort per section, resolve overlaps keeping first
        for sec in self.fdata:
            lst = sorted([x for x in syms if x[0] == sec], key=lambda t: t[1])
            out = []
            for s, a, b, n in lst:
                if out and a < out[-1][1]:
                    continue
                out.append((a, b, n))
            self.funcs[sec] = out
        self.edges = []  # (caller_name, callee_name, site_sec, site_off)
        for sec in self.fdata:
            rsec = e.get_section_by_name(".rel" + sec)
            if rsec is None:
                rsec = e.get_section_by_name(".rela" + sec)
            if rsec is None: continue
            for rel in rsec.iter_relocations():
                typ = rel["r_info_type"]
                if typ not in (28, 29, 1, 27): continue
                sym = self.sym_by_index.get(rel["r_info_sym"])
                if sym is None or sym.name == "": continue
                off = rel["r_offset"]
                caller = self.func_at(sec, off)
                self.edges.append((caller, sym.name, sec, off))
    def func_at(self, sec, off):
        lst = self.funcs[sec]
        lo, hi = 0, len(lst)
        while lo < hi:
            mid = (lo + hi) // 2
            if lst[mid][0] <= off: lo = mid + 1
            else: hi = mid
        if lo == 0: return "?"
        a, b, n = lst[lo-1]
        return n if off < b else "?"
    def callers(self, name):
        return sorted({c for c, t, s, o in self.edges if t == name and c != "?"})
    def callees(self, name):
        return sorted({t for c, t, s, o in self.edges if c == name})
    def reach(self, name, depth=6):
        seen = {name: 0}
        q = deque([name])
        while q:
            cur = q.popleft()
            if seen[cur] >= depth: continue
            for c in self.callees(cur):
                if c not in seen:
                    seen[c] = seen[cur] + 1
                    q.append(c)
        return seen

def resolve_r1(mod, sec, off):
    """Disassemble backwards from the call site and find the last write to r1 before the call.
    Handles mov/movw/movt/mvn/ldr-from-literal; returns int or None (indirect)."""
    secname = sec
    data, size = mod.fdata[secname]
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    start = max(0, off - 48)
    chunk = data[start:off]
    insns = list(md.disasm(chunk, start))
    val = None
    hi16 = None
    for ins in insns:
        m = ins.mnemonic
        ops = ins.op_str.replace(" ", "")
        if not ops.startswith("r1,") and m in ("mov", "movw", "movt", "mvn", "ldr", "adr", "add", "sub"):
            continue
        if m == "mov" and ops.startswith("r1,#"):
            try: val = int(ops.split("#")[1], 0); hi16 = None
            except ValueError: val = None
        elif m == "movw" and ops.startswith("r1,#"):
            try: val = int(ops.split("#")[1], 0) & 0xffff; hi16 = None
            except ValueError: val = None
        elif m == "movt" and ops.startswith("r1,#"):
            try:
                if val is not None: val = (val & 0xffff) | ((int(ops.split("#")[1], 0) & 0xffff) << 16)
                hi16 = None
            except ValueError: val = None
        elif m == "mvn" and ops.startswith("r1,#"):
            try: val = (~int(ops.split("#")[1], 0)) & 0xffffffff
            except ValueError: val = None
        elif m in ("ldr", "adr", "add", "sub"):
            val = None   # r1 recomputed from memory/pc: indirect
    return val

def main():
    m = Mod()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "senders"
    if cmd == "callers":
        for c in m.callers(sys.argv[2]):
            print("%-44s @0x%06x" % (c, m.sym_val[c][1]))
    elif cmd == "callees":
        for t in m.callees(sys.argv[2]):
            print(t)
    elif cmd == "reach":
        depth = int(sys.argv[3]) if len(sys.argv) > 3 else 6
        for k, v in sorted(m.reach(sys.argv[2], depth).items(), key=lambda x: (x[1], x[0])):
            print("  "*v + k)
    elif cmd == "senders":
        print("functions calling an H2D primitive (reloc-derived):")
        by = defaultdict(set)
        for c, t, s, o in m.edges:
            if t in PRIMS: by[t].add(c)
        for p in PRIMS:
            print("%-26s %d callers: %s" % (p, len(by[p]), ", ".join(sorted(by[p]))[:600]))
    elif cmd == "keys":
        flt = sys.argv[2] if len(sys.argv) > 2 else ""
        print("call sites of hmac_config_send_event, r1 literal resolved from disassembly:")
        rows = []
        for c, t, s, o in m.edges:
            if t != "hmac_config_send_event": continue
            if flt and flt not in c: continue
            k = resolve_r1(m, s, o)
            rows.append((c, s, o, k))
        rows.sort(key=lambda r: (r[3] is None, r[3] or 0, r[0]))
        for c, s, o, k in rows:
            ks = ("0x%04x" % k) if k is not None else "INDIRECT"
            print("  key=%-9s caller=%-44s site=%s+0x%x ghidra=0x%x" % (ks, c, s, o, m.base[s] + o))
    else:
        print("unknown command")

if __name__ == "__main__":
    main()
