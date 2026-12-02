#!/usr/bin/env python3
"""TrackA-4: census every reference to the device RC config block 0x40000280-0x40000300
in (a) the pinned vendor host modules and (b) the pinned Wi-Fi firmware + mask ROM.

For the ET_REL modules:
  * raw u32 scan of .text/.rodata/.data for exact block values,
  * movw/movt formed-constant scan in every sized function,
  * every call to oal_pcie_devca_to_hostva/oal_pcie_inbound_ca_to_va with the
    r1 (CA) argument resolved from a backwards mov/movw/movt chain.
For the firmware (CA = file offset + 0x40000):
  * raw u32 scan of the whole image,
  * Thumb pc-literal scan: every ldr rX,[pc,#imm] whose pool word lies in the block,
  * movw/movt formed-constant scan over the whole Thumb stream.
For the ROM: raw u32 scan.

Prints a machine-readable-ish report; writes nothing.
"""
import struct
import sys

try:
    from elftools.elf.elffile import ELFFile
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
except Exception as e:  # pragma: no cover
    sys.exit("need pyelftools+capstone in .provision-venv: %r" % (e,))

LO, HI = 0x40000280, 0x40000300
EXACT = (0x40000280, 0x400002a8, 0x400002c4, 0x400002c8, 0x400002cc,
         0x400002d0, 0x400002d4, 0x400002d8, 0x400002f0)


def raw_scan(data, base, sections=None, label=""):
    hits = []
    for off in range(0, len(data) - 3):
        v = struct.unpack_from("<I", data, off)[0]
        if v in EXACT:
            where = ""
            if sections:
                for a, b, n in sections:
                    if a <= off < b:
                        where = "%s+%#x" % (n, off - a)
                        break
            hits.append((off + base, v, where))
    return hits


def module_census(path):
    e = ELFFile(open(path, "rb"))
    data = open(path, "rb").read()
    secs = []
    for s in e.iter_sections():
        if s["sh_type"] != "SHT_NOBITS" and s["sh_size"]:
            secs.append((s["sh_offset"], s["sh_offset"] + s["sh_size"], s.name))
    print("### module", path)
    for ca, v, where in raw_scan(data, 0, secs):
        if where.startswith(".rel") or where.startswith(".symtab") or where.startswith(".strtab"):
            print("  (non-content section hit %s value=%#x - ignored)" % (where, v))
            continue
        print("  raw dword CA=%#x value=%#x  section=%s" % (ca, v, where))
    # movw/movt formed constants in sized functions
    st = e.get_section_by_name(".symtab")
    sec_by_idx = {i: s for i, s in enumerate(e.iter_sections())}
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    md.detail = True
    for s in st.iter_symbols():
        if not (s.name and s["st_info"]["type"] == "STT_FUNC"
                and s["st_shndx"] != "SHN_UNDEF" and s["st_size"] > 0):
            continue
        code = sec_by_idx[s["st_shndx"]].data()[s["st_value"]:s["st_value"] + s["st_size"]]
        lo = {}
        for ins in md.disasm(code, s["st_value"]):
            m, ops = ins.mnemonic, ins.operands
            if m == "movw" and len(ops) == 2 and ops[1].type == 2:
                lo[ins.reg_name(ops[0].reg)] = ops[1].imm & 0xffff
            elif m == "movt" and len(ops) == 2 and ops[1].type == 2:
                r = ins.reg_name(ops[0].reg)
                v = ((ops[1].imm & 0xffff) << 16) | lo.get(r, 0)
                if LO <= v <= HI:
                    print("  movw/movt formed value %#x in %s @%#x" % (v, s.name, ins.address))
            elif len(ops) >= 1 and ops[0].type == 1:
                lo.pop(ins.reg_name(ops[0].reg), None)
    # accessor call sites and CA argument
    rels = {}
    for rs in e.iter_sections():
        if not rs.name.startswith(".rel"):
            continue
        tgt = rs["sh_info"]
        st2 = e.get_section(rs["sh_link"])
        for r in rs.iter_relocations():
            rels.setdefault((tgt, r["r_offset"]), []).append(st2.get_symbol(r["r_info_sym"]).name)
    targets = ("oal_pcie_devca_to_hostva", "oal_pcie_inbound_ca_to_va")
    funcs = {}
    for s in st.iter_symbols():
        if s.name and s["st_info"]["type"] == "STT_FUNC" and s["st_shndx"] != "SHN_UNDEF" and s["st_size"] > 0:
            funcs[(s["st_shndx"], s["st_value"])] = (s.name, s["st_size"])
    md2 = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    md2.detail = True
    for (secidx, start), (name, size) in sorted(funcs.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        code = sec_by_idx[secidx].data()[start:start + size]
        insns = list(md2.disasm(code, start))
        vals = {}
        for k, ins in enumerate(insns):
            m, ops = ins.mnemonic, ins.operands
            if m == "movw" and ops and len(ops) == 2 and ops[0].type == 1 and ops[1].type == 2:
                vals[ins.reg_name(ops[0].reg)] = ops[1].imm & 0xffff
                continue
            if m == "movt" and ops and len(ops) == 2 and ops[0].type == 1 and ops[1].type == 2:
                r = ins.reg_name(ops[0].reg)
                vals[r] = ((ops[1].imm & 0xffff) << 16) | vals.get(r, 0)
                continue
            if m in ("bl", "b") and rels.get((secidx, ins.address)):
                t = rels[(secidx, ins.address)][0]
                if t in targets:
                    ca = vals.get("r1")
                    flag = "  <-- RC BLOCK" if (ca is not None and LO <= ca <= HI) else ""
                    print("  accessor %-14s %s @%#x r1=%s%s" % (
                        t, name, ins.address, hex(ca) if ca is not None else "?", flag))
                for r in ("r0", "r1", "r2", "r3", "r12", "lr"):
                    vals.pop(r, None)
                continue
            if ops and ops[0].type == 1 and m not in ("cmp", "cmn", "tst", "teq"):
                vals.pop(ins.reg_name(ops[0].reg), None)


def fw_census(path):
    data = open(path, "rb").read()
    BASE = 0x40000
    print("### firmware", path, len(data), "B; CA = file offset + %#x" % BASE)
    for ca, v, where in raw_scan(data, BASE):
        print("  raw dword CA=%#x value=%#x" % (ca, v))
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    md.skipdata = True
    refs = 0
    for ins in md.disasm(data, BASE):
        try:
            if ins.mnemonic not in ("ldr", "ldr.w") or "pc" not in ins.op_str:
                continue
            imm = int(ins.op_str.split("#")[1].rstrip("]"), 0)
            litca = ((ins.address + 4) & ~3) + imm
            off = litca - BASE
            if not (0 <= off <= len(data) - 4):
                continue
            v = struct.unpack_from("<I", data, off)[0]
            if LO <= v <= HI:
                refs += 1
                print("  pc-literal ref @CA %#x -> pool CA %#x value %#x" % (ins.address, litca, v))
        except Exception:
            continue
    print("  pc-literal refs to block:", refs)
    md3 = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md3.detail = True
    md3.skipdata = True
    lo = {}
    n = 0
    for ins in md3.disasm(data, BASE):
        try:
            m, ops = ins.mnemonic, ins.operands
        except Exception:
            continue
        if m == "movw" and len(ops) == 2 and ops[1].type == 2:
            lo[ins.reg_name(ops[0].reg)] = ops[1].imm & 0xffff
        elif m == "movt" and len(ops) == 2 and ops[1].type == 2:
            r = ins.reg_name(ops[0].reg)
            v = ((ops[1].imm & 0xffff) << 16) | lo.get(r, 0)
            if LO <= v <= HI:
                n += 1
                print("  movw/movt formed value %#x @CA %#x" % (v, ins.address))
        elif len(ops) >= 1 and ops[0].type == 1 and m not in ("cmp", "cmn", "tst", "teq"):
            lo.pop(ins.reg_name(ops[0].reg), None)
    print("  movw/movt formed block values:", n)


def rom_census(path):
    data = open(path, "rb").read()
    print("### ROM", path, len(data), "B; cpu address = file offset")
    for ca, v, where in raw_scan(data, 0):
        print("  raw dword @%#x value=%#x" % (ca, v))


if __name__ == "__main__":
    KO = "rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"
    PL = "rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_plat.ko"
    FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
    ROM = "/home/shibbityshwab/staging-fi/rom16k.bin"
    module_census(KO)
    module_census(PL)
    fw_census(FW)
    rom_census(ROM)
