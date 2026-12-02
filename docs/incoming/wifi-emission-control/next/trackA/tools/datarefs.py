#!/usr/bin/env python3
"""datarefs.py - where is a function's address stored (ops/table registration) in the pinned
vendor module, and what table is at a data offset. ET_REL: relocation entries in data sections
point at symbols.
Usage:
  datarefs.py syms                # list data-section symbols (candidate tables)
  datarefs.py refs FUNC           # data locations holding FUNC's address + containing symbol
  datarefs.py table SYMBOL        # entries of the table symbol (relocs within its bounds)
"""
import sys
from collections import defaultdict
from elftools.elf.elffile import ELFFile

KO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"

class Ref:
    def __init__(self):
        self.e = ELFFile(open(KO, "rb"))
        self.secnames = {i: s.name for i, s in enumerate(self.e.iter_sections())}
        self.sym = {}
        for idx, s in enumerate(self.e.get_section_by_name(".symtab").iter_symbols()):
            self.sym[idx] = s
        self.containers = defaultdict(list)  # secname -> (start, end, name, symidx)
        for idx, s in self.sym.items():
            if s["st_shndx"] == "SHN_UNDEF" or s["st_size"] == 0: continue
            sec = self.secnames.get(s["st_shndx"])
            if sec is None: continue
            self.containers[sec].append((s["st_value"], s["st_value"] + s["st_size"], s.name, idx))
        # relocations in any section, target symbol -> [(sec, off, type)]
        self.refs = defaultdict(list)   # target symidx -> list
        self.sec_relocs = defaultdict(list)  # target-section -> [(off, type, symname, symidx)]
        for rsec in self.e.iter_sections():
            if not rsec.name.startswith(".rel"): continue
            tsec = rsec.name[4:]
            for rel in rsec.iter_relocations():
                self.refs[rel["r_info_sym"]].append((tsec, rel["r_offset"], rel["r_info_type"]))
                sn = self.sym.get(rel["r_info_sym"])
                self.sec_relocs[tsec].append((rel["r_offset"], rel["r_info_type"], sn.name if sn else "?", rel["r_info_sym"]))

def containing(secname, off):
    pass

def main():
    m = Ref()
    cmd = sys.argv[1]
    if cmd == "refs":
        want = sys.argv[2]
        idxs = [i for i, s in m.sym.items() if s.name == want]
        if not idxs:
            print("no symbol", want); return
        for idx in idxs:
            print("%s (symidx %d):" % (want, idx))
            for tsec, off, typ in m.refs.get(idx, []):
                # containing data symbol
                cand = [c for c in m.containers.get(tsec, []) if c[0] <= off < c[1]]
                cand.sort(key=lambda c: c[0])
                cont = cand[-1] if cand else None
                print("  %-16s off=0x%06x type=%d  in=%s" % (tsec, off, typ, cont[2] if cont else "?"))
    elif cmd == "table":
        want = sys.argv[2]
        idxs = [i for i, s in m.sym.items() if s.name == want and s["st_size"] > 0]
        for idx in idxs:
            s = m.sym[idx]
            sec = m.secnames.get(s["st_shndx"])
            lo, hi = s["st_value"], s["st_value"] + s["st_size"]
            print("%s sec=%s size=0x%x" % (want, sec, s["st_size"]))
            for off, typ, name, ti in sorted(m.sec_relocs.get(sec, [])):
                if lo <= off < hi:
                    print("  +0x%03x -> %-50s (type %d)" % (off - lo, name, typ))
    elif cmd == "syms":
        for sec in (".data", ".rodata", ".init.data", ".bss"):
            lst = sorted([c for c in m.containers.get(sec, [])], key=lambda c: c[0])
            print("== %s (%d) ==" % (sec, len(lst)))
            for a, b, n, i in lst[:200]:
                print("  0x%06x size=0x%-6x %s" % (a, b - a, n))

if __name__ == "__main__":
    main()
