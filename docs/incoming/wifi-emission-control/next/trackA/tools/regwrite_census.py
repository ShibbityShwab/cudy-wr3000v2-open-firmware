#!/usr/bin/env python3
"""TrackA-4 register-write census for the vendor hi5622v100 wifi.ko / plat.ko.

Derivation (host-only, read in place):
  * pyelftools reads the pinned ET_REL module: .symtab, sections, relocation sections.
  * capstone disassembles every sized function in .text / .text.unlikely / .init.text.
  * a small abstract interpreter follows the *only* two ways the vendor stack obtains a
    device register pointer:
       (a) the per-chip register-base descriptors  [dev+0x14c] (MAC, 10 slots) and
           [dev+0x150] (PHY, 16 slots), filled by the 10/16-CA tables in .rodata;
       (b) the oal_pcie_devca_to_hostva(dev, ca, out, flag) accessor, which fills
           out[0] = host VA of device CA 'ca' (the out buffer is a stack slot/struct);
       (c) plat.ko only: ioremap(pci_resource) bases used for the PCIe glue registers.
  Every store whose base register carries such a label is reported with its resolved
  device CA (base + offset), width and whether it is a read-modify-write.

Target windows (device CA space, task-9):
  0x40000000-0x4006FFFF  band0/band1 MAC cfg blocks, PCIe glue regs
  0x40050000             MAC live bank            (inside the above)
  0x40160000             intc (outside the vendor inbound region 3)

Usage:
  regwrite_census.py --ko <module.ko> [--json out.json] [--all]
"""
import argparse
import json
import struct
import sys

try:
    from elftools.elf.elffile import ELFFile
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
except Exception as e:  # pragma: no cover
    sys.exit("need pyelftools+capstone in .provision-venv: %r" % (e,))

# ---------------------------------------------------------------- device CA tables
# pinned hi5622v100_wifi.ko .rodata offsets of the per-band register-base CA tables
WIFI_RODATA = 0x167b00
MAC_CA_TABLE_OFF = 0xb60   # 20 words: band0[10] then band1[10]  (rodata+0xb60)
PHY_CA_TABLE_OFF = 0xc4c   # 32 words: band0[16] then band1[16]  (rodata+0xc4c)

REGS = ["r%d" % i for i in range(13)] + ["sp", "lr"]

CONDS = ("eq", "ne", "cs", "hs", "cc", "lo", "mi", "pl", "vs", "vc", "hi", "ls",
         "ge", "lt", "gt", "le", "al")
_BASES = ("ldrd", "strd", "ldrh", "strh", "ldrb", "strb", "ldr", "str",
          "ldmdb", "ldmia", "ldm", "stmdb", "stmia", "stm")


def norm_mnemonic(m):
    """strip an ARM condition-code suffix from a load/store mnemonic."""
    for b in _BASES:
        if m.startswith(b):
            rest = m[len(b):]
            if rest == "" or rest in CONDS:
                return b
            if rest == "sh" or rest == "sb":  # ldrsh/ldrsb
                return b
    return m


CALL_CLOBBER = {"r0", "r1", "r2", "r3", "r12", "lr"}


class Label:
    """abstract value of a register"""
    __slots__ = ("kind", "desc", "slot", "ca", "phys", "off", "stack")

    def __init__(self, kind, desc=None, slot=None, ca=None, phys=None, off=0, stack=None):
        self.kind = kind      # desc | block | devva | io | stackaddr | const
        self.desc = desc      # 0x14c / 0x150 for desc labels
        self.slot = slot      # block slot for block labels
        self.ca = ca          # device CA for devva, or const value
        self.phys = phys      # ioremap phys base
        self.off = off
        self.stack = stack    # stack offset for stackaddr

    def __repr__(self):
        return "Label(%s desc=%r slot=%r ca=%r phys=%r off=%r stack=%r)" % (
            self.kind, self.desc, self.slot, self.ca, self.phys, self.off, self.stack)


def ror32(v, n):
    return ((v >> n) | (v << (32 - n))) & 0xFFFFFFFF if n else v & 0xFFFFFFFF


class Census:
    def __init__(self, path):
        self.path = path
        self.elf = ELFFile(open(path, "rb"))
        self.data = open(path, "rb").read()
        self.sections = list(self.elf.iter_sections())
        self.sec_by_index = {i: s for i, s in enumerate(self.sections)}
        self.symtab = self.elf.get_section_by_name(".symtab")
        self.syms = []
        for s in self.symtab.iter_symbols():
            if not s.name:
                continue
            self.syms.append({
                "name": s.name,
                "value": s["st_value"],
                "size": s["st_size"],
                "shndx": s["st_shndx"],
                "type": s["st_info"]["type"],
            })
        self.undef = {s["name"] for s in self.syms if s["shndx"] == "SHN_UNDEF"}
        self.funcs = {}  # (secidx, addr) -> dict
        self.bysec = {}
        for s in self.syms:
            if s["type"] == "STT_FUNC" and s["shndx"] != "SHN_UNDEF" and s["size"] > 0:
                idx = s["shndx"]
                self.bysec.setdefault(idx, []).append(s)
                self.funcs[(idx, s["value"])] = s
        self.relocs = {}  # (secidx, offset) -> [symname]
        for rs in self.elf.iter_sections():
            if not rs.name.startswith(".rel"):
                continue
            target = rs["sh_info"]
            st = self.elf.get_section(rs["sh_link"])
            for r in rs.iter_relocations():
                nm = st.get_symbol(r["r_info_sym"]).name
                self.relocs.setdefault((target, r["r_offset"]), []).append(nm)
        # rodata CA tables (wifi module only; keyed by section-relative offset)
        self.mac_table = self._ca_table(MAC_CA_TABLE_OFF, 20)
        self.phy_table = self._ca_table(PHY_CA_TABLE_OFF, 32)

    def _ca_table(self, off, n):
        ro = self.elf.get_section_by_name(".rodata")
        if ro is None:
            return None
        base = ro["sh_offset"] + off
        vals = [struct.unpack_from("<I", self.data, base + 4 * i)[0] for i in range(n)]
        return vals

    # ------------------------------------------------------------- helpers
    def reloc_at(self, sec, off):
        return self.relocs.get((sec, off), [])

    def containing_func(self, secidx, off):
        best = None
        for s in self.bysec.get(secidx, []):
            if s["value"] <= off < s["value"] + s["size"]:
                if best is None or s["value"] > best["value"]:
                    best = s
        if best:
            return best
        # nearest preceding function symbol (size-0 / unnamed region)
        cand = [s for s in self.bysec.get(secidx, []) if s["value"] <= off]
        if cand:
            return max(cand, key=lambda s: s["value"])
        return None

    def resolve_block_ca(self, desc, slot, band=0):
        """device CA of descriptor slot; desc 0x14c -> MAC table, 0x150 -> PHY table.
        The tables hold 10 (MAC) / 16 (PHY) CAs per band with .rodata layout
        [band0 entries][band1 entries]; store offsets are BYTE offsets -> index = slot/4."""
        idx = slot // 4
        if desc == 0x14c and self.mac_table:
            base = 10 * band
            if base + idx < len(self.mac_table):
                return self.mac_table[base + idx]
        if desc == 0x150 and self.phy_table:
            base = 16 * band
            if base + idx < len(self.phy_table):
                return self.phy_table[base + idx]
        return None

    def block_ca_pair(self, desc, slot):
        return (self.resolve_block_ca(desc, slot, 0), self.resolve_block_ca(desc, slot, 1))

    # ------------------------------------------------------------- analysis
    def analyse(self):
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        md.detail = True
        found = []
        funcs_with_reg = set()
        for secidx, flist in sorted(self.bysec.items()):
            sec = self.sec_by_index[secidx]
            code = sec.data()
            for f in sorted(flist, key=lambda s: s["value"]):
                start, size, name = f["value"], f["size"], f["name"]
                body = code[start:start + size]
                for insn in md.disasm(body, start):
                    found.append((secidx, name, insn))
        # group by (secidx,name) preserving instruction order
        groups = {}
        for secidx, name, insn in found:
            groups.setdefault((secidx, name), []).append(insn)
        writes = []
        for (secidx, name), insns in groups.items():
            ws = self._function_writes(secidx, name, insns)
            if ws:
                writes.extend(ws)
                funcs_with_reg.add(name)
        return writes, funcs_with_reg

    def _const_of(self, reg, labels, insns_by_addr, idx):
        """resolve a register to an immediate constant if it is a pure mov/movw/movt chain."""
        # forward constant tracking *within this function* up to idx
        vals = {}
        for i in range(idx + 1):
            ins = insns_by_addr[i]
            m, ops = ins.mnemonic, ins.operands
            if m in ("movw", "mov") and len(ops) == 2 and ops[0].type == 1:
                try:
                    vals[ops[0].reg] = ops[1].imm & 0xFFFF if m == "movw" else ops[1].imm & 0xFFFFFFFF
                    continue
                except Exception:
                    pass
            if m == "movt" and len(ops) == 2 and ops[0].type == 1:
                try:
                    lo = vals.get(ops[0].reg, 0) & 0xFFFF
                    vals[ops[0].reg] = ((ops[1].imm & 0xFFFF) << 16) | lo
                    continue
                except Exception:
                    pass
            if m == "mov" and len(ops) == 2 and ops[1].type == 1:
                try:
                    vals[ops[0].reg] = vals.get(ops[1].reg, 0)
                    continue
                except Exception:
                    pass
            # unknown write -> forget
            for op in ops:
                if op.type == 1:
                    vals.pop(op.reg, None)
        if reg in vals:
            return vals[reg]
        return labels.get(reg).ca if labels.get(reg) and labels[reg].kind == "const" else None

    def _function_writes(self, secidx, name, insns):
        """abstract-interpret one function; return list of store records."""
        md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        md.detail = True
        labels = {}
        writes = []
        # stack slot -> devva label (set by oal_pcie_devca_to_hostva out buffer)
        out_slots = {}
        insns_by_addr = {ins.address: ins for ins in insns}
        addrs = [ins.address for ins in insns]
        aidx = {a: i for i, a in enumerate(addrs)}

        def setl(reg, lab):
            if reg:
                labels[reg] = lab

        def rn(ins, rid):
            return ins.reg_name(rid) if rid else None

        def find_reg_id(ins, op):
            return rn(ins, op.reg) if op.type == 1 else None

        for idx, ins in enumerate(insns):
            m, ops = ins.mnemonic, ins.operands
            nm = norm_mnemonic(m)
            rels = self.reloc_at(secidx, ins.address)
            # --- calls ------------------------------------------------------
            if m in ("bl", "blx", "b") and rels:
                target = rels[0]
                # resolve arguments for the accessor family
                if target == "oal_pcie_devca_to_hostva":
                    ca = self._const_of("r1", labels, insns_by_addr, idx - 1) if False else None
                    # r1 constant: scan back a short window for movw/movt to r1
                    ca = self._back_const("r1", insns, idx, window=12)
                    # out pointer argument r2 -> stack slot
                    slot = self._back_stack("r2", insns, idx, window=12)
                    ret = "r0"
                    if slot is not None:
                        out_slots[slot] = Label("devva", ca=ca)
                    setl("r0", Label("devva", ca=ca))  # return code reg clobbered anyway
                    for r in CALL_CLOBBER:
                        labels.pop(r, None)
                    # the mapped VA lands at [sp+slot]; the next ldr from it gets the label
                    continue
                if target == "ioremap":
                    phys = self._back_const("r0", insns, idx, window=12)
                    for r in CALL_CLOBBER:
                        labels.pop(r, None)
                    setl("r0", Label("io", phys=phys))
                    continue
                # generic call: clobber
                for r in CALL_CLOBBER:
                    labels.pop(r, None)
                continue
            # --- load/store -------------------------------------------------
            if nm == "ldr" and len(ops) == 2:
                dst = find_reg_id(ins, ops[0])
                mem = ops[1]
                base = rn(ins, mem.mem.base) if mem.type == 3 else None
                off = mem.mem.disp if mem.type == 3 else 0
                # per-chip register-base descriptors: any [X+0x14c]/[X+0x150] load
                if off == 0x14c:
                    setl(dst, Label("desc", desc=0x14c))
                    continue
                if off == 0x150:
                    setl(dst, Label("desc", desc=0x150))
                    continue
                # stack out slot (devva)
                if base == "sp" and off in out_slots:
                    setl(dst, Label("devva", ca=out_slots[off].ca))
                    continue
                blab = labels.get(base)
                if blab is not None:
                    if blab.kind == "desc":
                        setl(dst, Label("block", desc=blab.desc, slot=off))
                    elif blab.kind == "io":
                        setl(dst, Label("io", phys=blab.phys, off=blab.off + off))
                    elif blab.kind == "devva":
                        # value loaded from device memory: not a base we track further
                        labels.pop(dst, None)
                else:
                    labels.pop(dst, None)
                continue
            if nm == "ldr" and len(ops) == 1:
                # literal pool load: resolve R_ARM_ABS32 relocs to .rodata/.data symbols
                dst = find_reg_id(ins, ops[0])
                lab = None
                for nm in rels:
                    if nm.startswith(".rodata"):
                        off = None
                        # relocation addend may be encoded in instruction; parsed below
                        lab = Label("const", ca=None)
                setl(dst, lab) if lab else labels.pop(dst, None)
                continue
            if m == "add" and len(ops) == 3:
                dst = find_reg_id(ins, ops[0])
                src = labels.get(find_reg_id(ins, ops[1]))
                imm = ops[2].imm if ops[2].type == 2 else None
                if src is not None and imm is not None:
                    setl(dst, Label(src.kind, desc=src.desc, slot=src.slot, ca=src.ca,
                                    phys=src.phys, off=(src.off or 0) + imm, stack=src.stack))
                else:
                    labels.pop(dst, None)
                continue
            if m == "mov" and len(ops) == 2:
                dst = find_reg_id(ins, ops[0])
                if ops[1].type == 1:
                    src = labels.get(find_reg_id(ins, ops[1]))
                    if src:
                        labels[dst] = Label(src.kind, desc=src.desc, slot=src.slot, ca=src.ca,
                                            phys=src.phys, off=src.off, stack=src.stack)
                    else:
                        labels.pop(dst, None)
                elif ops[1].type == 3:
                    pass
                else:
                    labels.pop(dst, None)
                continue
            if nm in ("str", "strh", "strb", "strd"):
                if len(ops) >= 2 and ops[1].type == 3:
                    base = rn(ins, ops[1].mem.base)
                    off = ops[1].mem.disp
                    blab = labels.get(base)
                    kind = None
                    ca = None
                    desc = slot = None
                    if blab is not None:
                        if blab.kind == "block":
                            kind = "block"
                            desc, slot = blab.desc, blab.slot
                            bca, bca1 = self.block_ca_pair(desc, slot)
                            if bca is not None:
                                ca = bca + off
                            ca_b1 = (bca1 + off) if bca1 is not None else None
                        elif blab.kind == "devva":
                            kind = "devva"
                            if blab.ca is not None:
                                ca = blab.ca + off
                        elif blab.kind == "io":
                            kind = "io"
                            p = (blab.phys or 0) + (blab.off or 0) + off
                            ca = None
                            phys = p
                        else:
                            kind = None
                    if kind:
                        width = {"str": 4, "strh": 2, "strb": 1, "strd": 8}.get(nm, 4)
                        writes.append({
                            "func": name,
                            "insn": ins.address,
                            "secidx": secidx,
                            "kind": kind,
                            "desc": desc,
                            "slot": slot,
                            "slot_off": off,
                            "ca": ca,
                            "ca_b1": ca_b1,
                            "width": width,
                            "insn_text": "%s %s" % (m, ins.op_str),
                            "rmw": self._is_rmw(insns, idx, base, off),
                        })
                    continue
                continue
            if nm in ("stm", "stmia", "stmdb", "stmib", "stmda") and len(ops) == 2:
                base = rn(ins, ops[0].reg) if ops[0].type == 1 else None
                blab = labels.get(base)
                if blab is not None and blab.kind == "block":
                    bca = self.resolve_block_ca(blab.desc, blab.slot)
                    writes.append({
                        "func": name, "insn": ins.address, "secidx": secidx,
                        "kind": "block", "desc": blab.desc, "slot": blab.slot,
                        "slot_off": (blab.off or 0), "ca": (bca + blab.off) if bca is not None else None,
                        "width": 4 * (len(ops[1].regs) if hasattr(ops[1], "regs") else 1),
                        "insn_text": "%s %s" % (m, ins.op_str), "rmw": False,
                    })
                continue
            # any other instruction: forget destination regs
            if m not in ("cmp", "cmn", "tst", "teq", "b", "bx", "bne", "beq", "bcc", "bcs",
                         "bhi", "bls", "bge", "blt", "bgt", "ble", "bl", "push", "pop",
                         "nop", "dmb", "dsb", "isb", "svc", "mrs", "msr", "movw", "movt"):
                for op in ops:
                    if op.type == 1:
                        labels.pop(op.reg, None)
        if writes:
            pass
        return writes

    # -- backwards helpers ---------------------------------------------------
    def _back_const(self, reg, insns, idx, window=12):
        """resolve register as a constant from mov/movw/movt sequence before idx."""
        lo = hi = None
        for j in range(idx - 1, max(-1, idx - 1 - window), -1):
            ins = insns[j]
            m, ops = ins.mnemonic, ins.operands
            if not ops or ops[0].type != 1 or ops[0].reg != reg:
                # a write to the register by anything else stops the search
                for op in ops:
                    if op.type == 1 and op.reg == reg and m not in ("cmp", "cmn", "tst", "teq"):
                        return None
                continue
            if m == "movw" and len(ops) == 2 and ops[1].type == 2:
                return (hi << 16 | (ops[1].imm & 0xFFFF)) if hi is not None else (ops[1].imm & 0xFFFF)
            if m == "movt" and len(ops) == 2 and ops[1].type == 2:
                hi = ops[1].imm & 0xFFFF
                continue
            if m == "mov" and len(ops) == 2 and ops[1].type == 2:
                return ops[1].imm & 0xFFFFFFFF
            return None
        return None

    def _back_stack(self, reg, insns, idx, window=12):
        """recognise 'add rX, sp, #imm' / 'mov rX, sp' giving the out-buffer address."""
        for j in range(idx - 1, max(-1, idx - 1 - window), -1):
            ins = insns[j]
            m, ops = ins.mnemonic, ins.operands
            if m == "add" and len(ops) == 3 and ops[0].type == 1 and ops[0].reg == reg:
                if ops[1].type == 1 and ops[1].reg == "sp" and ops[2].type == 2:
                    return ops[2].imm
            if m == "mov" and len(ops) == 2 and ops[0].type == 1 and ops[0].reg == reg:
                if ops[1].type == 1 and ops[1].reg == "sp":
                    return 0
            # stop if something else writes the reg first
            if ops and ops[0].type == 1 and ops[0].reg == reg and m not in (
                    "cmp", "cmn", "tst", "teq"):
                return None
        return None

    @staticmethod
    def _is_rmw(insns, idx, base, off):
        for j in range(idx - 1, max(-1, idx - 8), -1):
            ins = insns[j]
            if norm_mnemonic(ins.mnemonic) == "ldr" and len(ins.operands) == 2 and ins.operands[1].type == 3:
                b = ins.operands[1].mem.base
                bname = ins.reg_name(b) if b else None
                if bname == base and ins.operands[1].mem.disp == off:
                    return True
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ko", required=True)
    ap.add_argument("--json")
    args = ap.parse_args()
    c = Census(args.ko)
    writes, wf = c.analyse()
    print("module:", args.ko)
    print("mac CA table:", " ".join(hex(v) for v in (c.mac_table or [])))
    print("phy CA table:", " ".join(hex(v) for v in (c.phy_table or [])))
    print("writes found:", len(writes), "in", len(wf), "functions")
    for w in sorted(writes, key=lambda w: (w["ca"] is None, w["ca"] or 0)):
        ca = ("0x%08x" % w["ca"]) if w["ca"] is not None else "?"
        extra = ""
        if w["kind"] == "block":
            extra = " block desc=0x%x slot=%#x" % (w["desc"], w["slot"])
        print("  %-44s %-10s %-8s %-6s %s%s" % (
            w["func"][:44], ca, w["kind"], w["width"],
            w["insn_text"], extra))
    if args.json:
        json.dump({"module": args.ko, "mac_table": c.mac_table,
                   "phy_table": c.phy_table, "writes": writes},
                  open(args.json, "w"), indent=1)


if __name__ == "__main__":
    main()
