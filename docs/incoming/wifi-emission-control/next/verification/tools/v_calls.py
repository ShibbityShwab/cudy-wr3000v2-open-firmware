#!/usr/bin/env python3
"""V-A1 one-off: call-order + r1-literal extractor for a range/symbol of the pinned .ko."""
import sys, json
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
from capstone.arm import (ARM_INS_BL, ARM_INS_BLX, ARM_INS_B, ARM_INS_BX, ARM_INS_MOV, ARM_INS_MOVW,
                          ARM_INS_MOVT, ARM_REG_R1, ARM_OP_REG, ARM_OP_IMM, ARM_OP_MEM)
KO = "rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"
f = open(KO, "rb"); elf = ELFFile(f)
secs = list(elf.iter_sections())
symtab = elf.get_section_by_name(".symtab")
sym = {}
for st in symtab.iter_symbols():
    if isinstance(st["st_shndx"], int):
        sym.setdefault(st.name, []).append((st["st_shndx"], st["st_value"], st["st_size"]))
# relocation map (section name, offset) -> target symbol name
relmap = {}
for sec in elf.iter_sections():
    if not sec.name.startswith(".rel."): continue
    tgt = sec.name[4:]
    for rel in sec.iter_relocations():
        if rel["r_info_sym"] and rel["r_info_type"] in (28,29,1):
            relmap[(tgt, rel["r_offset"])] = symtab.get_symbol(rel["r_info_sym"]).name
md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN); md.detail = True

def section_index(name):
    for i, s in enumerate(secs):
        if s.name == name: return i
    return None

def run(start, stop, label):
    si = section_index(".text")
    sec = secs[si]; data = sec.data()
    code = data[start:stop]
    print("\n### %s  [0x%x..0x%x]" % (label, start, stop))
    prev = {}
    lines = []
    for ins in md.disasm(code, start):
        tag = ""
        key = None
        if ins.id in (ARM_INS_BL, ARM_INS_BLX, ARM_INS_B):
            t = relmap.get((".text", ins.address))
            # resolved jump target (no reloc)
            if t is None and ins.operands and ins.operands[0].type == ARM_OP_IMM:
                t = "0x%x" % ins.operands[0].imm
            tag = "CALL->" + str(t) if ins.id != ARM_INS_B else "TAIL->" + str(t)
        print("  %06x: %-8s %-40s %s" % (ins.address, ins.mnemonic, ins.op_str, tag))
    return

if __name__ == "__main__":
    for arg in sys.argv[1:]:
        if ":" in arg:
            a,b,lab = arg.split(":")
            run(int(a,16), int(b,16), lab)
        else:
            v = sym[arg][0]
            run(v[1], v[1]+v[2], arg)
