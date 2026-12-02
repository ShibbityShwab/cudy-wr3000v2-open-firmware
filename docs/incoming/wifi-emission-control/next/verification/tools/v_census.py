#!/usr/bin/env python3
"""V-A1 independent census of the H2D send surface in the pinned vendor .ko.

Method A: relocation scan (R_ARM_CALL / R_ARM_JUMP24 / R_ARM_PC24 / R_ARM_THM_CALL)
          for each primitive symbol.
Method B: capstone ARM linear disassembly of every SHF_EXECINSTR section; every
          BL/BLX whose target is a primitive's section-relative symbol address.
Method C: r1 (u16 key) resolution at every hmac_config_send_event call site by a
          backwards walk in the enclosing function (mov/movw/movt/ldr-literals).
Written from scratch for verification; imports no trackA tool.
"""
import sys, json, collections
from elftools.elf.elffile import ELFFile
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
from capstone.arm import (ARM_INS_BL, ARM_INS_BLX, ARM_INS_B, ARM_INS_BX, ARM_INS_MOV,
                          ARM_INS_MOVW, ARM_INS_MOVT, ARM_INS_LDR, ARM_INS_LDRB, ARM_INS_LDRH,
                          ARM_INS_LDRSB, ARM_INS_LDRSH, ARM_INS_ADD, ARM_INS_SUB, ARM_INS_ORR,
                          ARM_INS_AND, ARM_INS_EOR, ARM_INS_MVN, ARM_INS_BIC, ARM_INS_RSB,
                          ARM_INS_LSL, ARM_INS_LSR, ARM_INS_ASR, ARM_INS_ROR, ARM_INS_MUL,
                          ARM_INS_UXTB, ARM_INS_UXTH, ARM_INS_SXTB, ARM_INS_SXTH, ARM_INS_CBZ,
                          ARM_INS_CBNZ, ARM_REG_PC, ARM_REG_R1, ARM_OP_REG, ARM_OP_IMM, ARM_OP_MEM)

KO = sys.argv[1] if len(sys.argv) > 1 else "rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko"
PRIMS = ["hmac_config_send_event", "wal_send_cfg_event", "hcc_msg_tx", "hmac_send_msg"]

f = open(KO, "rb")
elf = ELFFile(f)
symtab = elf.get_section_by_name(".symtab")
secs = list(elf.iter_sections())
secname = {i: s.name for i, s in enumerate(secs)}

syms_by_sec = collections.defaultdict(list)
by_name = collections.defaultdict(list)
for st in symtab.iter_symbols():
    shndx = st["st_shndx"]
    if not isinstance(shndx, int):
        continue
    s = dict(name=st.name, value=st["st_value"], size=st["st_size"],
             type=st["st_info"]["type"], bind=st["st_info"]["bind"], sec=shndx)
    syms_by_sec[shndx].append(s)
    by_name[st.name].append(s)
for k in syms_by_sec:
    syms_by_sec[k].sort(key=lambda s: s["value"])

prim_sym = {}
for p in PRIMS:
    cand = [s for s in by_name.get(p, []) if s["type"] == "STT_FUNC"] or by_name.get(p, [])
    if cand:
        prim_sym[p] = cand[0]

# ---------- method A: relocation scan ----------
RELNAMES = {28: "R_ARM_CALL", 29: "R_ARM_JUMP24", 1: "R_ARM_PC24", 10: "R_ARM_THM_CALL"}
reloc_sites = collections.defaultdict(list)
other_relocs = collections.defaultdict(list)   # prim -> list of (target_section_index, offset, type)
for i, sec in enumerate(secs):
    if not sec.name.startswith(".rel") or sec.name == ".rel":
        continue
    tgt_name = sec.name[4:]
    for rel in sec.iter_relocations():
        si = rel["r_info_sym"]
        if si == 0:
            continue
        ts = symtab.get_symbol(si)
        if ts.name in prim_sym:
            rtype = rel["r_info_type"]
            if rtype != 28 and rtype != 29 and rtype != 1 and rtype != 10:
                other_relocs[ts.name].append({"sec": tgt_name, "off": rel["r_offset"],
                                              "rtype": str(rtype)})
                continue
            reloc_sites[ts.name].append({"sec": tgt_name, "off": rel["r_offset"],
                                         "rtype": RELNAMES.get(rtype, str(rtype))})

# ---------- method B / C: disassembly ----------
md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True
md.skipdata = True
EXEC = 0x4
exec_secs = [(i, s) for i, s in enumerate(secs) if (s["sh_flags"] & EXEC) and s["sh_type"] == "SHT_PROGBITS"]

BRANCH_IDS = {ARM_INS_B, ARM_INS_BL, ARM_INS_BLX, ARM_INS_BX, ARM_INS_CBZ, ARM_INS_CBNZ}
WRITER_IDS = {ARM_INS_MOV, ARM_INS_MOVW, ARM_INS_MOVT, ARM_INS_LDR, ARM_INS_LDRB, ARM_INS_LDRH,
              ARM_INS_LDRSB, ARM_INS_LDRSH, ARM_INS_ADD, ARM_INS_SUB, ARM_INS_ORR, ARM_INS_AND,
              ARM_INS_EOR, ARM_INS_MVN, ARM_INS_BIC, ARM_INS_RSB, ARM_INS_LSL, ARM_INS_LSR,
              ARM_INS_ASR, ARM_INS_ROR, ARM_INS_MUL, ARM_INS_UXTB, ARM_INS_UXTH, ARM_INS_SXTB,
              ARM_INS_SXTH}

def writes_pc(ins):
    if ins.id in BRANCH_IDS:
        return True
    if ins.id == ARM_INS_MOV and ins.operands and ins.operands[0].type == ARM_OP_REG \
       and ins.operands[0].reg == ARM_REG_PC:
        return True
    if ins.id == ARM_INS_LDR and ins.operands and ins.operands[0].type == ARM_OP_REG \
       and ins.operands[0].reg == ARM_REG_PC:
        return True
    return False

def func_containing(secidx, addr):
    best = None
    for s in syms_by_sec.get(secidx, []):
        if s["value"] <= addr:
            best = s
        else:
            break
    return best

def resolve_r1(insns, i, secidx, data):
    """resolve the r1 value set for the call at insns[i]; returns (kind, value, detail)"""
    j = i - 1
    func = func_containing(secidx, insns[i].address)
    fstart = func["value"] if func else 0
    steps = 0
    while j >= 0 and steps < 80:
        ins = insns[j]
        if ins.address < fstart:
            break
        if writes_pc(ins):
            break
        ops = ins.operands
        if ops and ops[0].type == ARM_OP_REG and ops[0].reg == ARM_REG_R1 and ins.id in WRITER_IDS:
            if ins.id in (ARM_INS_MOV, ARM_INS_MOVW):
                if len(ops) > 1 and ops[1].type == ARM_OP_IMM:
                    return ("literal-mov", ops[1].imm & 0xFFFF, ins.mnemonic)
                if len(ops) > 1 and ops[1].type == ARM_OP_MEM and ops[1].mem.base == ARM_REG_PC:
                    tgt = ins.address + 8 + ops[1].mem.disp
                    if 0 <= tgt <= len(data) - 4:
                        val = int.from_bytes(data[tgt:tgt+4], "little")
                        return ("literal-ldr", val & 0xFFFF, "@%x" % tgt)
                if len(ops) > 1 and ops[1].type == ARM_OP_REG:
                    return ("reg-copy", None, "r1<-%s" % ins.reg_name(ops[1].reg))
                return ("other", None, ins.mnemonic)
            if ins.id == ARM_INS_MOVT:
                # fold: find preceding movw r1
                k = j - 1
                while k >= 0 and steps < 80:
                    pi = insns[k]
                    if writes_pc(pi):
                        break
                    po = pi.operands
                    if po and po[0].type == ARM_OP_REG and po[0].reg == ARM_REG_R1 and pi.id == ARM_INS_MOVW \
                       and len(po) > 1 and po[1].type == ARM_OP_IMM:
                        return ("literal-movt", ((ops[1].imm << 16) | (po[1].imm & 0xFFFF)) & 0xFFFF, "movw+movt")
                    k -= 1
                return ("other", None, "movt")
            if ins.id in (ARM_INS_LDR,):
                if len(ops) > 1 and ops[1].type == ARM_OP_MEM and ops[1].mem.base == ARM_REG_PC:
                    tgt = ins.address + 8 + ops[1].mem.disp
                    if 0 <= tgt <= len(data) - 4:
                        val = int.from_bytes(data[tgt:tgt+4], "little")
                        return ("literal-ldr", val & 0xFFFF, "@%x" % tgt)
                return ("reg-load", None, ins.mnemonic)
            return ("arith", None, ins.mnemonic)
        j -= 1
        steps += 1
    return ("unresolved", None, "")

census = {}
for prim, psym in prim_sym.items():
    # map call-site keys
    sites = []
    for r in reloc_sites.get(prim, []):
        sites.append(dict(sec=r["sec"], off=r["off"], how="reloc", rtype=r["rtype"]))
    # disassembly: resolved intra-section calls without reloc
    sec_insn_cache = {}
    for secidx, sec in exec_secs:
        data = sec.data()
        insns = list(md.disasm(data, 0))
        sec_insn_cache[secidx] = (insns, data)
        reloc_offs = {(r["sec"], r["off"]) for r in reloc_sites.get(prim, [])}
        for i, ins in enumerate(insns):
            if ins.id not in (ARM_INS_BL, ARM_INS_BLX):
                continue
            if not ins.operands or ins.operands[0].type != ARM_OP_IMM:
                continue
            if (sec.name, ins.address) in reloc_offs:
                continue
            if ins.operands[0].imm == psym["value"] and psym["sec"] == secidx:
                sites.append(dict(sec=sec.name, off=ins.address, how="disasm", rtype=None))
    # resolve keys and caller for each site
    for s in sites:
        try:
            secidx = next(i for i, x in enumerate(secs) if x.name == s["sec"])
        except StopIteration:
            s["caller"] = "?<sec?>"
            continue
        if secidx not in sec_insn_cache:
            s["caller"] = "?<non-exec>"
            continue
        insns, data = sec_insn_cache[secidx]
        idx = {ins.address: i for i, ins in enumerate(insns)}
        i = idx.get(s["off"])
        rep = dict(s)
        if i is not None:
            ins = insns[i]
            rep["insn"] = "%s %s" % (ins.mnemonic, ins.op_str)
            caller = func_containing(secidx, ins.address)
            rep["caller"] = caller["name"] if caller else "?"
            rep["caller_addr"] = caller["value"] if caller else None
            if prim == "hmac_config_send_event":
                kind, val, det = resolve_r1(insns, i, secidx, data)
                rep["key_kind"] = kind
                rep["key"] = val
                rep["key_detail"] = det
        s.update(rep)
    census[prim] = sites

out = {}
for prim, sites in census.items():
    keys = [s.get("key") for s in sites if s.get("key") is not None]
    kinds = collections.Counter(s.get("key_kind", "n/a") for s in sites)
    callers = collections.Counter(s.get("caller") for s in sites)
    out[prim] = {
        "call_sites": len(sites),
        "other_reloc_refs": len(other_relocs.get(prim, [])),
        "other_reloc_by_type": dict(collections.Counter(r["rtype"] for r in other_relocs.get(prim, []))),
        "by_how": dict(collections.Counter(s["how"] for s in sites)),
        "by_rtype": dict(collections.Counter(s["rtype"] for s in sites if s.get("rtype"))),
        "key_kinds": dict(kinds),
        "literal_key_sites": len(keys),
        "distinct_literal_keys": len(set(keys)),
        "caller_functions": len(callers),
        "sites": sites,
    }
print(json.dumps(out, indent=1))
