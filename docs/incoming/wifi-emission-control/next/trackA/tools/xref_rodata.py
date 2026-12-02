#!/usr/bin/env python3
"""xref_rodata.py - find .text sites that load a given .rodata/.data address in the pinned
vendor module (ET_REL). MOVW+MOVT relocation pairs against section symbols; the address is
decoded from the two instruction imm16 fields (SHT_REL: no explicit addend).
Usage: xref_rodata.py 0x861c [0x8700 ...]
"""
import sys
from elftools.elf.elffile import ELFFile

KO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"
SECBASE = {".text": 0x10000, ".text.unlikely": 0x1730cc, ".init.text": 0x175328}
MOVW, MOVT = 43, 44

def imm16(w):
    return ((w >> 16) & 0xF) << 12 | (w & 0xFFF)

def main():
    targets = {int(x, 16) for x in sys.argv[1:]}
    e = ELFFile(open(KO, "rb"))
    syms = list(e.get_section_by_name(".symtab").iter_symbols())
    secnames = {i: s.name for i, s in enumerate(e.iter_sections())}
    sdata = {s.name: s.data() for s in e.iter_sections()}
    out = []
    for rsec in e.iter_sections():
        if not rsec.name.startswith(".rel"): continue
        tsec = rsec.name[4:]
        if tsec not in SECBASE: continue
        data = sdata[tsec]
        rels = {}
        for rel in rsec.iter_relocations():
            rels[rel["r_offset"]] = (rel["r_info_type"], rel["r_info_sym"])
        for off, (typ, sidx) in sorted(rels.items()):
            if typ != MOVW: continue
            sn = syms[sidx]
            if sn["st_shndx"] == "SHN_UNDEF": continue
            ssec = secnames.get(sn["st_shndx"], "")
            if ssec not in (".rodata", ".data"): continue
            w = int.from_bytes(data[off:off+4], "little")
            lo = imm16(w)
            hi = 0
            t2 = rels.get(off + 4)
            if t2 and t2[0] == MOVT:
                w2 = int.from_bytes(data[off+4:off+8], "little")
                hi = imm16(w2)
            addr = sn["st_value"] + (hi << 16) + lo
            if addr in targets:
                out.append((tsec, off, ssec, addr))
    for tsec, off, ssec, addr in out:
        print("%s+0x%06x -> %s+0x%x  (ghidra 0x%x)" % (tsec, off, ssec, addr, SECBASE[tsec] + off))
    print("hits:", len(out))

if __name__ == "__main__":
    main()
