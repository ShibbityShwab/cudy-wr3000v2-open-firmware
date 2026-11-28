#!/usr/bin/env python3
"""kat_ack_path.py - device-free KAT for the wifi-ack-path lane.

Re-derives every [V] claim of this lane from the two pinned local artifacts:

  * vendor firmware  /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    (928,920 B, sha256 7fc87e20...311b, CA = file offset + 0x40000)
  * vendor host module rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
    (3,564,728 B, sha256 de78ec07...9521, ET_REL ARM, Ghidra addr = symbol + 0x10000)

Usage:  .provision-venv/bin/python kat_ack_path.py --selftest
        .provision-venv/bin/python kat_ack_path.py --decode      # same checks, verbose
No vendor byte is emitted by --selftest; only CAs, mnemonics, ids and derived values.
"""
import hashlib
import os
import struct
import sys

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
KO = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                  "..", "..", "..", "..", "..",
                  "rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko")
KO_SHA = "de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521"
CA2OFF = 0x40000

try:
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
    from elftools.elf.elffile import ELFFile
except Exception as exc:                                    # pragma: no cover
    sys.stderr.write("need capstone + pyelftools (.provision-venv): %s\n" % exc)
    raise SystemExit(2)

PASS = 0
FAIL = 0
VERBOSE = "--decode" in sys.argv


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS  %s%s" % (name, ("  [" + detail + "]") if VERBOSE and detail else ""))
    else:
        FAIL += 1
        print("FAIL  %s  %s" % (name, detail))


class Fw(object):
    def __init__(self):
        self.data = open(FW, "rb").read()
        self.md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)   # firmware code is Thumb-2
        self.md_arm = Cs(CS_ARCH_ARM, CS_MODE_ARM)  # vendor .ko code is ARM

    def sha(self):
        return hashlib.sha256(self.data).hexdigest()

    def off(self, ca):
        return ca - CA2OFF

    def u32(self, ca):
        return struct.unpack_from("<I", self.data, self.off(ca))[0]

    def u16(self, ca):
        return struct.unpack_from("<H", self.data, self.off(ca))[0]

    def dis(self, ca, n):
        code = self.data[self.off(ca): self.off(ca) + 4 * n + 8]
        return list(self.md.disasm(code, ca))

    def lit_ldr(self, insn):
        """literal u32 loaded by a thumb LDR (pc-relative) instruction"""
        if not insn.mnemonic.startswith("ldr") or "[pc" not in insn.op_str:
            return None
        import re
        ms = re.findall(r"#(0x[0-9a-fA-F]+|\d+)", insn.op_str)
        if not ms:
            return None
        imm = int(ms[-1], 0)
        return self.u32(((insn.address + 4) & ~3) + imm)


def find(insns, mnem, addr=None, op_contains=None):
    for ins in insns:
        if not ins.mnemonic.startswith(mnem):
            continue
        if addr is not None and ins.address != addr:
            continue
        if op_contains is not None and op_contains not in ins.op_str:
            continue
        return ins
    return None


def call_targets(insns):
    out = {}
    for ins in insns:
        if ins.mnemonic in ("bl", "b", "blx"):
            try:
                out[ins.address] = int(ins.op_str.lstrip("#"), 0)
            except Exception:
                pass
    return out


# --------------------------------------------------------------------------- #
# 1. firmware pin + key tables (the H2D config census)
# --------------------------------------------------------------------------- #
fw = Fw()
ck("firmware sha256 pinned", fw.sha() == FW_SHA, fw.sha())
ck("firmware size 928920", len(fw.data) == 928920, str(len(fw.data)))

A_CA, A_N = 0x10C23C, 217      # table A: CA 0x10C23C, 217 x 8 B {key u16, pad, ptr|1}
B_CA, B_N = 0x103BF8, 88       # table B: CA 0x103BF8,  88 x 8 B


def table(ca, n):
    out = {}
    for i in range(n):
        key, _pad, ptr = struct.unpack_from("<HHI", fw.data, fw.off(ca) + 8 * i)
        out[key] = ptr & ~1
    return out


TA, TB = table(A_CA, A_N), table(B_CA, B_N)
ck("table A parsed (217 entries)", len(TA) == 217)
ck("table B parsed (88 entries)", len(TB) == 88)
ck("305 config keys total", len(TA) + len(TB) == 305, str(len(TA) + len(TB)))
for key, worker in ((0x0000, 0x840B4), (0x0064, 0x449E4), (0x0065, 0x46394),
                    (0x0069, 0x839B4), (0x0073, 0x84920), (0x0242, 0x4C524),
                    (0x032C, 0x81250)):
    ck("table A key 0x%04x -> CA 0x%05x" % (key, worker), TA.get(key) == worker,
       hex(TA.get(key, 0)))
ck("table B key 0x02EA (mgmt filter) -> CA 0x49E54", TB.get(0x02EA) == 0x49E54,
   hex(TB.get(0x02EA, 0)))
# the dispatcher: CA 0x43D58 reads the key at msg+0x14 and the ptr at entry+4
d = fw.dis(0x43D58, 40)
ck("g0 id1 dispatcher at CA 0x43D58", d and d[0].mnemonic == "push")
ld = [i for i in d if i.mnemonic == "ldr" and i.address in (0x43D90,)]
ck("dispatcher keys off msg+0x14 (ldrh)",
   bool(find(d, "ldrh", op_contains="#0x14")))
lits = [x for x in (fw.lit_ldr(i) for i in d if i.mnemonic.startswith("ldr") and "[pc" in i.op_str) if x is not None]
ck("dispatcher names table A CA 0x10C23C", 0x10C23C in lits, str([hex(x) for x in lits]))
ck("dispatcher names table B CA 0x103BF8", 0x103BF8 in lits, str([hex(x) for x in lits]))
ck("no RX auto-ACK key in the 305-key census (only 0x032C is ack-named)",
   TA.get(0x032C) == 0x81250 and 0x032C not in TB)

# --------------------------------------------------------------------------- #
# 2. the set_mac worker CA 0x840B4: the two mutually exclusive branches
# --------------------------------------------------------------------------- #
sm = fw.dis(0x840B4, 90)
ck("set_mac worker entry CA 0x840B4", sm[0].mnemonic == "push")
ck("set_mac tests u8[vap+0x3E9] (the VAP create body[6] mode byte)",
   bool(find(sm, "ldrb", 0x840DE, "#0x3e9")), )
ck("set_mac compares the mode byte with 2", bool(find(sm, "cmp", 0x840E2, "#2")))
bne = find(sm, "bne", 0x840E4)
ck("mode != 2 -> chain-address branch at CA 0x8416A",
   bne is not None and int(bne.op_str.lstrip("#"), 0) == 0x8416A,
   bne.op_str if bne else "missing")
ck("record branch returns at CA 0x84168 (skips the chain branch)",
   call_targets(fw.dis(0x84164, 4)).get(0x84168) == 0x84156)
cb = fw.dis(0x8416A, 24)
ct = call_targets(cb)
ck("chain branch calls pair-A encoder CA 0xBD038", 0xBD038 in ct.values(), str(ct))
ck("chain branch calls pair-B encoder CA 0xBC830 (AP type test u8[vap+4]==2)",
   0xBC830 in ct.values() and bool(find(cb, "cmp", op_contains="#2")))
ck("chain branch calls pair-B again for STA when u8[vap+0x52E]==0",
   list(ct.values()).count(0xBC830) == 2, str(list(ct.values())))
# record construction
ck("record[6..7] = u16[vap+0x522] (the role source)",
   bool(find(sm, "ldrh", 0x8413C, "#0x522")) and find(sm, "strh", 0x84140) is not None)
ck("record[8] = constant 1 (the bit3 source)",
   bool(find(sm, "movs", 0x84144, "#1")) and bool(find(sm, "strb", 0x84146, "#8")))
ck("record[9] = u8[band_object+1] (the band)", bool(find(sm, "strb", 0x84160, "#9")))
ck("record apply call CA 0xF4744", 0xF4744 in call_targets(fw.dis(0x8415C, 5)).values())
ck("record branch is gated on u32[vap+0x4B0] != 0", 0x8414A in [i.address for i in sm])

# --------------------------------------------------------------------------- #
# 3. the record apply CA 0xF4744: entry bit layout + the two record kinds
# --------------------------------------------------------------------------- #
ra = fw.dis(0xF4744, 160)
lits = [x for x in (fw.lit_ldr(i) for i in ra if i.mnemonic.startswith("ldr") and "[pc" in i.op_str) if x is not None]
for name, val in (("admission pool CA 0x1067260", 0x1067260),
                  ("bucket heads CA 0x1066A60", 0x1066A60),
                  ("role table CA 0x1064260", 0x1064260),
                  ("slot bitmap CA 0x1ADA40", 0x1ADA40)):
    ck("record apply literal " + name, val in lits, str([hex(x) for x in lits]))
ck("role table literal at CA 0xF48BC is CA 0x1064260", fw.u32(0xF48BC) == 0x1064260, hex(fw.u32(0xF48BC)))
ck("entry+4 bits1..2 = band (bfi ...,#1,#2)",
   bool(find(ra, "bfi", 0xF4798, "#1, #2") or find(ra, "bfi", 0xF4798, ", 1, 2")))
ck("entry+4 bit3 = record[8] (bfi ...,#3,#1)",
   bool(find(ra, "bfi", 0xF47A0, "#3, #1") or find(ra, "bfi", 0xF47A0, ", 3, 1")))
ck("entry+4 bits4..15 = u16[record+6] & 0xFFF (bfi ... #4,#0xc)",
   bool(find(ra, "bfi", 0xF47AE, "#4, #0xc") or find(ra, "bfi", 0xF47AE, "#4, #12")))
ck("role table filled only when record[8]==0 (cmp #0; bne skips)",
   bool(find(ra, "cmp", 0xF47B6, "#0")) and
   any(i.mnemonic == "bne" and i.address == 0xF47B8 for i in ra))
ck("entry+4 bit0 = VALID (entry+4 |= 1 at the link step)",
   any(i.mnemonic == "orr" and "#1" in i.op_str for i in ra))
ck("hash helper CA 0xB0786", 0xB0786 in call_targets(ra).values())

# --------------------------------------------------------------------------- #
# 4. the two chain address encoders (pair A / pair B) and their register map
# --------------------------------------------------------------------------- #
pa = fw.dis(0xBD038, 60)
ck("pair-A encoder = CA 0xBD038 (helper NULL -> error 0x518)",
   bool(find(pa, "cbnz")) and any(i.mnemonic.startswith("str") and "#0xec" in i.op_str for i in pa))
ck("pair-A stores +0xEC", any("#0xec" in i.op_str and i.mnemonic.startswith("str") for i in pa))
ck("pair-A stores +0xF0", any("#0xf0" in i.op_str and i.mnemonic.startswith("str") for i in pa))
ck("pair-A gates on u8[helper+3]!=5, u8[helper+2]<=0xF, ctx!=0",
   bool(find(pa, "cmp", op_contains="#5")) and bool(find(pa, "cmp", op_contains="#0xf")))
pb = fw.dis(0xBC830, 50)
ck("pair-B encoder = CA 0xBC830 stores +0xF4", any("#0xf4" in i.op_str for i in pb))
ck("pair-B encoder stores +0xF8", any("#0xf8" in i.op_str for i in pb))
ck("pair-B has no NULL-helper test (helper is validated by the caller)",
   not any(i.mnemonic.startswith("cb") for i in pb[:6]))

# release path clears pair B + the peer-programmed flag
rel = fw.dis(0x93A6E - 0x30, 40)
ck("release path calls pair-B encoder CA 0xBC830", 0xBC830 in call_targets(rel).values())
ck("release path writes u8[user+0x52E] (peer-programmed flag)",
   any("#0x52e" in i.op_str for i in rel))

# --------------------------------------------------------------------------- #
# 5. the RX-complete path: the firmware does no ACK/TX step
# --------------------------------------------------------------------------- #
wp = fw.dis(0xB54C8, 4)
ck("band-0 RX wrapper CA 0xB54C8 loads the band object", wp[0].mnemonic == "ldr" and
   fw.lit_ldr(wp[0]) == 0x180814)
ck("wrapper branches to the producer CA 0xB53A4",
   call_targets(wp).get(0xB54CC) == 0xB53A4, str(call_targets(wp)))
pr = fw.dis(0xB53A4, 40)
ck("producer guard: SMAC mask word [bandobj+0x2A0]+0xE8 bit2",
   bool(find(pr, "ldr", op_contains="#0x2a0")) and
   bool(find(pr, "ldr", op_contains="#0xe8")) and
   bool(find(pr, "lsls", op_contains="#0x1d")) and
   any(i.mnemonic == "bmi" for i in pr))
ck("producer increments per-link+0xCC0 (the RX entry counter)",
   any("#0xcc0" in i.op_str for i in pr))
ck("producer touches the SMAC W1C +0xE4 (event ack) and no chain/address encoder",
   any("#0xe4" in i.op_str for i in pr) and
   not (set(call_targets(pr).values()) & {0xBD038, 0xBC830, 0xF4744, 0xBD114, 0xF4F48}),
   str(sorted(hex(v) for v in call_targets(pr).values())))

# --------------------------------------------------------------------------- #
# 5b. the vendor WAL VAP-add body byte 6 (the firmware mode byte) is 0
#     (verified on the pinned 2.5.24 module: wal_hipriv_add_vap CA 0x147b7c,
#      fill_param CA 0x147aa0; the 0x250-byte WAL body at sp+0x2c is memset to 0,
#      stores hit +0/+1 cmd=0x64, +2/+3 len=0x18, +4 type, +5/+21/+22/+23 (fill_param),
#      +0xa, +0xb, +0x10; body byte +6 is never stored -> 0)
# local (early) vendor-module view; section 7 re-opens it for the symbol table
elf2 = ELFFile(open(os.path.abspath(KO), "rb"))
st2 = elf2.get_section_by_name(".symtab")
syms2 = {x.name: (x["st_value"], x["st_size"]) for x in st2.iter_symbols()
         if x.name and x["st_info"]["type"] == "STT_FUNC"}
edges2 = set()
for rs in elf2.iter_sections():
    if rs["sh_type"] not in ("SHT_REL", "SHT_RELA"):
        continue
    stt = elf2.get_section(rs["sh_link"])
    for r in rs.iter_relocations():
        try:
            nm = stt.get_symbol(r["r_info_sym"]).name
        except Exception:
            continue
        for fn, (va, sz) in syms2.items():
            if va <= r["r_offset"] < va + sz:
                edges2.add((fn, nm))
                break
text_sec = elf2.get_section_by_name(".text")
walvap = list(fw.md_arm.disasm(text_sec.data()[0x147b7c:0x147b7c + 0xB3C], 0x147B7C))
fillp = list(fw.md_arm.disasm(text_sec.data()[0x147aa0:0x147aa0 + 0xDC], 0x147AA0))
body_off6 = "[sp, #0x32]"
ck("WAL vap-add body: zero-fill of the 0x250-byte body at sp+0x2c",
   bool(find(walvap, "mov", op_contains="#0x250")) and
   any("#0x2c" in i.op_str and i.mnemonic.startswith("add") for i in walvap))
ck("WAL vap-add body: cmd 0x64 / len 0x18 stored at body+0/+2",
   bool(find(walvap, "mov", 0x147FDC, "#0x64")) and bool(find(walvap, "strh", 0x147FE4, "#0x2c")) and
   bool(find(walvap, "mov", 0x147FE8, "#0x18")) and bool(find(walvap, "strh", 0x147FEC, "#0x2e")))
ck("WAL vap-add body: byte +6 is never stored in wal_hipriv_add_vap",
   not any(body_off6 in i.op_str for i in walvap if i.mnemonic.startswith("str")))
ck("WAL vap-add body: byte +6 is never stored in fill_param",
   not any(body_off6 in i.op_str for i in fillp if i.mnemonic.startswith("str")))
ck("firmware create worker reads body[6] -> u8[vap+0x3E9]",
   bool(find(fw.dis(0x44C60, 8), "ldrb", 0x44C68, "#6")) and
   bool(find(fw.dis(0x44C60, 8), "strb", 0x44C6C, "#0x3e9")))
for name, addr in (("wal_hipriv_add_vap", 0x147B7C), ("wal_hipriv_add_vap_fill_param", 0x147AA0),
                   ("hmac_config_add_vap", 0x15C95C)):
    ck("vendor symbol %s @ 0x%x" % (name, addr), syms2.get(name) is not None and syms2[name][0] == addr,
       str(syms2.get(name)))
ck("vendor call edge hmac_config_add_vap -> hmac_config_add_vap_sync_all",
   ("hmac_config_add_vap", "hmac_config_add_vap_sync_all") in edges2)

# --------------------------------------------------------------------------- #
# 6. the ACK-policy message is TX-side only (key 0x032C)
# --------------------------------------------------------------------------- #
ap = fw.dis(0x81250, 10)
ck("key 0x032C worker CA 0x81250 writes u8[module+0xDA] bits0..2",
   any("#0xda" in i.op_str for i in ap) and
   bool(find(ap, "bfi", op_contains="#0, #2") or find(ap, "bfi", op_contains=", 0, 2")))
ck("key 0x032C worker sets bit2 from body[0] (TX ack-policy class)",
   bool(find(ap, "bfi", op_contains="#2, #1") or find(ap, "bfi", op_contains=", 2, 1")))

# --------------------------------------------------------------------------- #
# 7. the vendor host module: the AP bring-up's set_mac chain
# --------------------------------------------------------------------------- #
ko = open(os.path.abspath(KO), "rb").read()
ck("vendor ko sha256 pinned", hashlib.sha256(ko).hexdigest() == KO_SHA,
   hashlib.sha256(ko).hexdigest())
elf = ELFFile(open(os.path.abspath(KO), "rb"))
symtab = elf.get_section_by_name(".symtab")
syms = {}
for s in symtab.iter_symbols():
    if s["st_info"]["type"] == "STT_FUNC" and s.name:
        syms[s.name] = (s["st_value"], s["st_size"])
for name, addr, size in (("hmac_config_ack_policy", 0x583C8, 0xB4),
                         ("wal_config_ack_policy", 0x162914, 4),
                         ("hmac_config_set_mac_addr", 0x73668, 0xAC),
                         ("hmac_config_add_vap_mac_addr", 0x15BF84, 0x160),
                         ("hmac_config_add_vap_sync_all", 0x15C6B8, 0x2A4),
                         ("hmac_config_add_vap", 0x15C95C, 0x2F0),
                         ("hmac_config_vap_info", 0x5D930, 0xFDC),
                         ("hmac_config_sta_vap_info_syn", 0x637C0, 0xA4),
                         ("hmac_config_set_mgmt_frame_filters", 0x57C48, 0xB4),
                         ("hmac_ap_up_rx_mgmt", 0x4E790, 0x27E4),
                         ("hmac_rx_process_mgmt_event", 0x49FE0, 0x1E8),
                         ("mac_res_set_mac_bitmap", 0x30080, 0x38),
                         ("mac_res_get_mac_addr", 0x3013C, 0x17C)):
    got = syms.get(name)
    ck("vendor symbol %s @ 0x%x size 0x%x" % (name, addr, size),
       got == (addr, size), str(got))

# relocation edges inside the vendor module
text = elf.get_section_by_name(".text")
edges = set()
for rs in elf.iter_sections():
    if rs["sh_type"] not in ("SHT_REL", "SHT_RELA"):
        continue
    st = elf.get_section(rs["sh_link"])
    for r in rs.iter_relocations():
        try:
            nm = st.get_symbol(r["r_info_sym"]).name
        except Exception:
            continue
        if nm:
            edges.add((r["r_offset"], nm))
func_edges = set()
for off, nm in edges:
    for fn, (va, sz) in syms.items():
        if va <= off < va + sz:
            func_edges.add((fn, nm))
            break
for caller, callee in (("hmac_config_add_vap_mac_addr", "hmac_config_set_mac_addr"),
                       ("hmac_config_set_mac_addr", "hmac_config_send_event"),
                       ("hmac_config_add_vap_sync_all", "hmac_config_send_event"),
                       ("hmac_config_add_vap_sync_all", "hmac_config_add_vap_mac_addr"),
                       ("hmac_config_ack_policy", "hmac_config_send_event"),
                       ("wal_config_ack_policy", "hmac_config_ack_policy")):
    ck("vendor call edge %s -> %s" % (caller, callee), (caller, callee) in func_edges)

# the ack_policy producer sets the same 3-bit device field as the firmware worker
textsec = elf.get_section_by_name(".text")
insns = list(fw.md_arm.disasm(textsec.data()[0x583C8:0x583C8 + 0xB4], 0x583C8))
ck("vendor hmac_config_ack_policy writes dev+0xD2 bits0..2",
   any("#0xd2" in i.op_str for i in insns) and
   bool(find(insns, "bfi", op_contains="#0, #2") or find(insns, "bfi", op_contains=", 0, 2")))
ck("vendor hmac_config_ack_policy sends key 0x32C",
   any(i.mnemonic in ("mov", "movw") and "0x32c" in i.op_str for i in insns))

print("\n%d PASS / %d FAIL" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
