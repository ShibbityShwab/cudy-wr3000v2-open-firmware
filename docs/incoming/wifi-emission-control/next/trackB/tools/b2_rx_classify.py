#!/usr/bin/env python3
"""B2 RX-classification KAT - re-derive the TrackB-2 claims from the pinned image.

Reads the pinned vendor firmware IN PLACE (never copies it) and asserts every
address / mnemonic / derived offset quoted in ../B2-rx-classify.md.

No vendor binary bytes are stored in this file: only CAs, mnemonics, operands
and derived values.  Run:

    /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python \
        opensource/docs/incoming/wifi-emission-control/next/trackB/tools/b2_rx_classify.py --selftest

(capstone is the documented workstation dependency; see TOOLING.md.)
"""
import hashlib
import struct
import sys

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
BASE = 0x40000                      # CA = file offset + 0x40000
IMAGE_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
IMAGE_LEN = 928920
SMAC_ITCM = 0x117BC4                # SMAC ITCM local 0 == CA 0x117BC4
HOST_RAM = 0x406B8000               # host phys of a CPU0-RAM CA (prior-lane formula)

D = open(FW, "rb").read()


def raw(ca, n):
    off = ca - BASE
    return D[off:off + max(n, 4)]


def u8(ca):
    return raw(ca, 1)[0]


def u16(ca):
    return struct.unpack("<H", raw(ca, 2))[0]


def u32(ca):
    return struct.unpack("<I", raw(ca, 4))[0]


def norm(s):
    return s.replace(" ", "").replace("#", "").replace("\t", "").replace("{", "").replace("}", "").lower()


def dis(ca, n=4, mode=None):
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN) if mode == "arm" else \
        Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
    return list(md.disasm(raw(ca, n), ca))


# ----------------------------------------------------------------------------
# claim rows: (id, ca, expected mnemonic, expected operand, claim text)
# ----------------------------------------------------------------------------
ROWS = [
    # --- 0xB9780 entry / G1 / Gsel / Gclass -----------------------------------
    ("b9780-entry", 0xB979C, "bl", "#0x409ea",
     "0xB9780 starts from the internal message node: hdr = 0x409EA(msg)"),
    ("g1-a", 0xB97EE, "add.w", "r3, r6, #0x1a00",
     "G1 resolves the per-chip RX context at band-object +0x1A00"),
    ("g1-b", 0xB97F2, "ldr.w", "r8, [r3]",
     "G1 loads u32[band+0x1A00] (NULL -> log 0xA4E, ret 0x8B2D)"),
    ("gsel-flag", 0xB9820, "ldrb", "r7, [r0, #-0x1f]",
     "Gsel reads the raw descriptor byte at 0x40CCE(frame)-0x1F (= node+0x1D)"),
    ("gsel-bit6", 0xB982E, "ubfx", "r7, r7, #6, #1",
     "Gsel's decision bit is bit 6 of node+0x1D (the per-frame forward flag)"),
    ("gclass-byte", 0xB982A, "ldrb", "r4, [r0, #-0x1d]",
     "Gclass reads the raw class byte at node+0x1F"),
    ("gclass-nib", 0xB9832, "lsrs", "r4, r4, #4",
     "Gclass uses the high nibble of node+0x1F"),
    ("gclass-cmp", 0xB9864, "cmp", "r4, #3",
     "Gclass passes only class nibble != 0 and != 3 (log 0xA6A, 0xC510A)"),
    ("normalize-route-load", 0xB9A04, "ldrh", "ip, [r0, #-0x12]",
     "normalize loads the route/D2 u16 from node+0x2A"),
    ("normalize-route-store", 0xB9A26, "strh.w", "ip, [sp, #0x45]",
     "normalize stores that u16 at block[0x15] (dest = rxinfo)"),
    ("normalize-copy", 0xB9A56, "bl", "#0xc1e44",
     "the 48-byte block is memcpy'd over rxinfo = 0x40CBA(frame)"),
    ("normalize-class", 0xB99CC, "ldrb", "r2, [r0, #-0x1d]",
     "normalize copies node+0x1F>>4 into rxinfo[8] high nibble (class preserve)"),
    ("restamp-load", 0xB2DC4, "ldrb", "r3, [r0, #-0x1d]",
     "0xB2CF4 (forward-flag set) reads the class byte node+0x1F"),
    ("restamp-bfi", 0xB2DC8, "bfi", "r3, r7, #4, #4",
     "0xB2CF4 replaces the class nibble with u8[container+7]>>4"),
    ("restamp-store", 0xB2DCC, "strb", "r3, [r0, #-0x1d]",
     "the only CPU0 store to a received-frame descriptor byte in the RX path"),
    # --- module/destination resolution (info[+6]) ---------------------------
    ("module-table", 0xB9BAC, "bl", "#0xf4b58",
     "S5: per-type module lookup FUN_000F4B58(u32[band+0x1A00], rxinfo[4])"),
    ("module-ctx", 0xB9B7A, "mov", "r0, sb",
     "the module id is then resolved through 0x961AE (FUN_000FE578(0,id))"),
    ("module-store", 0xB9BDA, "strb", "r3, [r5, #6]",
     "rxinfo[6] := *module_ctx, the index G7 resolves (NOT a forward flag)"),
    ("module-store-vap", 0xB9F8C, "strb", "r3, [r2, #6]",
     "the module-18 branch re-stamps rxinfo[6] from the per-VAP module object"),
    # --- Gmgmt#1 + SPLIT + D2 ----------------------------------------------
    ("gmgmt", 0xB9CFE, "ldrb", "r2, [r5, #8]",
     "Gmgmt#1 reads rxinfo[8] high nibble = the class nibble"),
    ("gmgmt-cmp", 0xB9D04, "cmp", "r3, #0x10",
     "Gmgmt#1 passes only class == 1 (log 0x984)"),
    ("split-load", 0xB9D16, "ldrh.w", "r3, [r5, #0x15]",
     "SPLIT loads the normalized route/D2 u16 rxinfo[0x15]"),
    ("split-mask", 0xB9D1A, "and", "r3, r3, #0xc",
     "route selector = rxinfo[0x15] bits 2-3"),
    ("split-cmp", 0xB9D1E, "cmp", "r3, #8",
     "route == 8 selects the firmware-local management path"),
    ("split-branch", 0xB9D20, "bne.w", "#0xb9eaa",
     "route != 8 goes to the host delivery entry 0xB9EAA"),
    ("d2-mask", 0xB9D4E, "and", "r3, r3, #0x70",
     "D2 = rxinfo[0x15] bits 4-6"),
    ("d2-cmp", 0xB9D52, "cmp", "r3, #0x40",
     "route-8 frames need D2 == 0x40 to reach the report writer"),
    ("d2-branch", 0xB9D54, "bne.w", "#0xb9e9e",
     "D2 != 0x40 -> log 0x6FC, free, no host message"),
    # --- host route + drain loop (g1 id13) ----------------------------------
    ("route-module", 0xBA07E, "bl", "#0xfe578",
     "host route R1: module ctx lookup by rxinfo[6] (log 0x8A5 on NULL)"),
    ("route-dispatch", 0xBA092, "bl", "#0x914cc",
     "host route R2: FUN_000914CC decides/delivers (and 0x8F77C processes mgmt)"),
    ("drain-len", 0xBA0F8, "ldrh.w", "fp, [r0, #0x11]",
     "drain loop: frame_len = rxinfo[0x11]"),
    ("drain-index", 0xBA0FC, "ldrb", "r0, [r0, #6]",
     "drain loop: G7 index = rxinfo[6] (module id)"),
    ("drain-dest", 0xBA108, "bl", "#0xbc524",
     "G7: dest = FUN_000BC524(rxinfo[6]) (per-module destination stamp)"),
    ("g8", 0xBA114, "cmp.w", "r1, #0x680",
     "G8: frame_len + 0x30 + 0xC <= 0x680 (log 0x497 + band+0xCC5++)"),
    ("g7", 0xBA134, "cbnz", "r0, #0xba144",
     "G7: dest != 0 else log 0x49F and free"),
    ("g1-msg-group", 0xBA14A, "bfi", "r3, sb, #0, #4",
     "host message header: group nibble 1"),
    ("g1-msg-id", 0xBA150, "movs", "r3, #0xd",
     "host message header: id 13 (g1 id0x0d = the vendor mgmt-RX event)"),
    ("g1-msg-len", 0xBA156, "strh.w", "fp, [r4, #4]",
     "host message header: total = frame_len + 0x3C"),
    ("g1-msg-copy", 0xBA174, "bl", "#0x4bdce",
     "MPDU copy into the host message (band, type 2, frame)"),
    ("g1-msg-post", 0xBA17A, "bl", "#0x102760",
     "the host-bound g1 id13 is deposited by hcc_msg_tx"),
    ("drain-pop", 0xBA0C0, "bl", "#0x1024ea",
     "the drain loop only walks frames 0x914CC appended to its list"),
    ("drain-free", 0xBA0E2, "bl", "#0x1024e6",
     "frame nodes are freed after the build/drop"),
    # --- 0x914CC: the host-route dispatcher ---------------------------------
    ("disp-mgmt-type", 0x918E6, "tst.w", "r3, #0xc",
     "0x914CC splits on the 802.11 type: (FC&0xC)==0 -> management path"),
    ("disp-filter-bit", 0x918EC, "ldrh.w", "r2, [fp, #0x188]",
     "mgmt path tests the VAP mgmt-subtype bitmap at module+0x188 (key 0x02EA)"),
    ("disp-marker", 0x91900, "orr", "r3, r3, #0x20",
     "a filtered subtype only sets the rxinfo[5] bit5 marker (not a gate)"),
    ("disp-user-id", 0x914F8, "ldrh.w", "r0, [r3, #0x13]",
     "0x914CC resolves rxinfo[0x13] (the 12-bit MAC-stamped user id)"),
    ("disp-user-lookup", 0x914FC, "bl", "#0xd6a1e",
     "user object = FUN_00094728(0, rxinfo[0x13]) (chip +0x6E8/0x6EC/0x6FC table)"),
    ("disp-vap-mac", 0x91600, "ldr.w", "r0, [r5, #0x190]",
     "the control/data path compares a frame address with module+0x190"),
    ("disp-memcmp", 0x91604, "blx", "#0x1035a8",
     "FUN_001035A8 is a 6-byte memcmp (ARM)"),
    ("disp-sa-lookup", 0x9162C, "bl", "#0x1028f4",
     "0x914CC resolves the SA (MPDU+0xA) through the module station table"),
    ("disp-host-append", 0x9196A, "bl", "#0x102662",
     "only frames whose delivery flag stays 1 are appended to the host list"),
    # --- the 11k-gated AUTH block inside FUN_0008F77C ----------------------
    ("auth-gate-load", 0x8F800, "ldrb.w", "r3, [r3, #0x501]",
     "the auth block is gated by u8[chip_instance+0x501]"),
    ("auth-gate-bit", 0x8F804, "lsls", "r2, r3, #0x1e",
     "bit1 of chip+0x501 (the 11k switch mirror) enables the block"),
    ("auth-gate-branch", 0x8F806, "bpl", "#0x8f82e",
     "bit1 clear -> straight to the general mgmt path"),
    ("auth-user-lookup", 0x8F81C, "bl", "#0xd6a1e",
     "the auth block resolves the MAC-stamped user id rxinfo[0x13]"),
    ("auth-fc-check", 0x8F874, "ldrb", "r3, [r7]",
     "the block applies only to 802.11 authentication frames"),
    ("auth-fc-cmp", 0x8F87A, "cmp", "r3, #0xb0",
     "FC & 0xF0 == 0xB0 (authentication)"),
    ("auth-len", 0x8F87E, "ldrh.w", "r3, [sl, #0x11]",
     "auth duplicate suppression needs len > 0x1D"),
    ("auth-sa-memcmp", 0x8F982, "blx", "#0x1035a8",
     "duplicate test compares the 6-byte SA against the last-auth snapshot"),
    ("auth-drop-dup", 0x8F996, "strb", "r0, [r3]",
     "an identical retried auth clears the host-delivery flag (dropped)"),
    ("auth-drop-rate", 0x8FA18, "strb", "r7, [r3]",
     "the per-user rate-limit path also clears the host-delivery flag"),
    # --- route-8 local report path -----------------------------------------
    ("local-addr-src", 0xBD6C2, "bl", "#0x40cba",
     "0xBD6B8 refetches rxinfo (address-source selector rxinfo[9]&0x3C)"),
    ("local-addr-mpdu", 0xBD6D2, "bl", "#0x40cce",
     "0xBD6B8 can take the address from the MPDU (via 0x8CFF8)"),
    ("addr-select-fc", 0x8D006, "lsls", "r2, r3, #0x1e",
     "0x8CFF8 selects the 802.11 address by the FC ToDS/FromDS bits"),
    ("addr-select-a", 0x8D00A, "adds", "r0, #0xa",
     "no-DS frames: SA = MPDU+0xA (addr2)"),
    ("addr-select-b", 0x8D018, "adds", "r0, #0x10",
     "FromDS frames: SA = MPDU+0x10 (addr3)"),
    ("addr-select-c", 0x8D01A, "adds", "r0, #0x18",
     "WDS frames: SA = MPDU+0x18 (addr4)"),
    ("report-id15", 0xBD7E4, "movs", "r3, #0x15",
     "arg 6 -> hdr[6]=0x15 (deauth request)"),
    ("report-id14", 0xBD7EA, "movs", "r3, #0x14",
     "arg 7 -> hdr[6]=0x14 (disassoc request)"),
    ("report-hdr", 0xBD858, "strh", "r7, [r0, #6]",
     "the report's id is written into the HCC header"),
    ("report-post", 0xBD8A6, "bl", "#0x102760",
     "the route-8 report is posted to the host as g1 id0x14/0x15"),
    # --- the H2D key 0x02C2 worker (chip+0x501 bit1 setter) ----------------
    ("key-2c2-entry", 0x84A44, "push", "{r3, r4, r5, lr}",
     "H2D config-event worker CA 0x84A44 (table key 0x02C2)"),
    ("key-2c2-chip", 0x84A5E, "bl", "#0x581c8",
     "the worker gets the chip instance through FUN_000581C8(0)"),
    ("key-2c2-load", 0x84A78, "ldrb.w", "r3, [r0, #0x501]",
     "it read-modify-writes chip_instance+0x501"),
    ("key-2c2-bfi", 0x84A80, "bfi", "r3, r2, #1, #1",
     "bit1 := body[0] & 1 (the 11k switch mirror)"),
    ("key-2c2-store", 0x84A84, "strb.w", "r3, [r0, #0x501]",
     "the host-settable bit1 write lands in chip+0x501"),
    ("key-2c2-chiplink", 0x581CC, "bl", "#0x943ac",
     "FUN_000581C8(0) = FUN_000943AC(0) = DAT_000943C8 (chip instance 0x170E28)"),
    ("key-2c2-boot-init", 0x48636, "orr", "r3, r3, #2",
     "the chip init sets bit1 = 1 at boot (11k block active by default)"),
    ("key-2c2-boot-store", 0x48646, "strb.w", "r3, [r5, #0x501]",
     "boot default chip+0x501 = bit0(0) | bit1(1)"),
    # --- CPU0 SMAC-complete producer + consumer ----------------------------
    ("producer-entry", 0xB53A4, "push.w", "{r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}",
     "CPU0 IRQ handler (band0 IRQ 49 / band1 IRQ 55) is the g2/id3 producer"),
    ("producer-dequeue", 0xB53D4, "bl", "#0xb084c",
     "producer dequeues a SMAC completion from band+0x348"),
    ("producer-rearm", 0xB5458, "bl", "#0xb52f0",
     "producer re-arms a fresh PPDU descriptor via 0xB52F0"),
    ("producer-post", 0xB5492, "bl", "#0x102760",
     "producer posts the internal g2/id3 message (hdr[0xc]=frame chain)"),
    ("consumer-resolve", 0xBBCC0, "bl", "#0xa4fc8",
     "g2/id3 consumer resolves the band object A4FC8(u8[hdr+0x14], +1)"),
    ("consumer-decode", 0xBBD0C, "bl", "#0xba1c8",
     "consumer runs the per-frame datapath 0xBA1C8"),
    # --- SMAC side (ITCM local 0x2A98 = 2g RX-complete ISR) ----------------
    ("smac-rx-isr", SMAC_ITCM + 0x2A98, "push", "{r4, r5, r6, r7, lr}",
     "SMAC 2g RX-complete ISR (ITCM+0x2A98) scans per-user slots and acks"),
    ("smac-flag", SMAC_ITCM + 0x2AD2, "ldrb.w", "r7, [r3, #0x525]",
     "ISR tests a per-user slot flag before choosing the callback slot"),
    ("smac-cb", SMAC_ITCM + 0x2ACE, "add.w", "r3, r5, r3, lsl #2",
     "ISR indexes the per-user callback table at DTCM 0x129A8+0xCCC"),
    ("smac-ack", SMAC_ITCM + 0x2B3A, "ldr.w", "r2, [r4, #0xe4]",
     "ISR writes the SMAC ack word for the completed source"),
    ("smac-post", SMAC_ITCM + 0x1D4, "ldrb", "r3, [r1]",
     "SMAC queue-insert completion: every admitted frame posts to CPU0"),
]

DERIVED = [
    ("rxinfo-base", "0x40CBA(frame) = 0x409EA(frame) + 0xC", "rxinfo = node + 0xC"),
    ("mpdu-base", "0x40CCE(frame) = 0x409EA(frame) + 0x3C", "MPDU = node + 0x3C"),
    ("raw-class", "0x40CCE-0x1F = 0xC+0x13", "raw class byte = node+0x1F = rxinfo[0x13]"),
    ("raw-route", "0x40CCE-0x12 = 0xC+0x1E", "raw route word = node+0x2A = rxinfo[0x1E]"),
    ("raw-len", "0x40CCE-0xA = 0xC+0x26", "raw length = node+0x32"),
    ("raw-fwd-flag", "0x40CCE-0x1F = node+0x1D", "forward flag = node+0x1D bit6"),
    ("mmio-phys", "CA + 0x3B8000", "device-IO host window (prior lanes)"),
    ("ram-phys", "CA + 0x406B8000", "CPU0-RAM host window (prior lanes)"),
]


def selftest():
    ok = 0
    bad = []

    def check(cond, msg):
        nonlocal ok
        if cond:
            ok += 1
        else:
            bad.append(msg)

    # pins
    check(len(D) == IMAGE_LEN, "image length %d != %d" % (len(D), IMAGE_LEN))
    check(hashlib.sha256(D).hexdigest() == IMAGE_SHA, "image sha256 mismatch")

    # literals / data words
    check(u32(0xA4FF4) == 0x15CA08, "A4FC8 band-object literal")
    check(u32(0xBC564) == 0x170E08, "0xBC524 destination-table base literal")
    check(u32(0x40A2C) == 0x010582B8, "buffer-pool base literal used by 0x409EA")
    check(u32(0x943C8) == 0x170E28, "0x943AC chip-instance literal (0x170E08+0x20)")
    check(HOST_RAM + 0x170E28 + 0x501 == 0x40829329,
          "chip+0x501 host phys (read-only 11k-switch probe address)")

    # H2D config-event handler table (base literal 0x10C23C at CA 0x43E18)
    check(u32(0x43E18) == 0x10C23C, "the H2D config-event handler table base literal")
    check(u32(0x10C8D8) == 0x84A45 and u32(0x10C8DC) == 0x2C2,
          "table slot {handler,key} = {0x84A44, 0x02C2}")
    check(u32(0x10C338) == 0x43321 and u32(0x10C33C) == 0x11F,
          "table slot {handler,key} = {0x43320, 0x011F}")

    # 0xBC524 arithmetic (module < 0x13 else log 0x9C):
    rows = dis(0xBC53E, 8)
    check(rows[0].mnemonic == "cmp" and norm(rows[0].op_str) == norm("r5, #0x12"),
          "0xBC524 module bound cmp r5,#0x12: %s %s" % (rows[0].mnemonic, rows[0].op_str))
    check(any(r.mnemonic == "ldrh.w" and "0x6fc" in r.op_str for r in dis(0xBC550, 2)),
          "0xBC524 reads the u16 base at +0x6FC")
    check(any(r.mnemonic == "ldr.w" and "0x650" in r.op_str for r in dis(0xBC554, 2)),
          "0xBC524 reads the per-module u32 at +0x650")

    # 0x94728 user-object table shape: chip+0x6E8 bound / +0x6EC stride / +0x6FC base
    r = dis(0x94742, 4)
    check(r[0].mnemonic == "add.w" and "0x6e8" in r[0].op_str,
          "0x94728 binds the user-table size at chip+0x6E8")

    # 0x914CC user/DA resolution
    r = dis(0x91600, 2)
    check(r and r[0].mnemonic == "ldr.w" and "0x190" in r[0].op_str,
          "0x914CC compares a frame address with module+0x190")
    a = dis(0x1035A8, 1, mode="arm")[0]
    check(a.mnemonic == "cmp" and norm(a.op_str) == norm("r2, #3"),
          "0x1035A8 is the ARM memcmp helper")

    # instruction rows
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
    for (cid, ca, mn, op, claim) in ROWS:
        ins = list(md.disasm(raw(ca, 4), ca))
        if not ins:
            bad.append("%s: no instruction at %08x" % (cid, ca))
            continue
        i = ins[0]
        if i.mnemonic == mn and norm(i.op_str) == norm(op):
            ok += 1
        else:
            bad.append("%s @%08x: got '%s %s' want '%s %s'" % (cid, ca, i.mnemonic, i.op_str, mn, op))

    # derived offset identities
    check(0x3C - 0x1D == 0xC + 0x13, "class-byte offset identity")
    check(0x3C - 0x1F == 0xC + 0x11, "forward-flag offset identity")
    check(0x3C - 0x12 == 0xC + 0x1E, "route-word offset identity")
    check(0x3C - 0x0A == 0xC + 0x26, "length offset identity")
    check(0x30 + 0xC == 0x3C, "MPDU offset identity")

    print("B2 RX-classification KAT: %d/%d PASS" % (ok, ok + len(bad)))
    for b in bad:
        print("  FAIL:", b)
    return 0 if not bad else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv or len(sys.argv) == 1:
        sys.exit(selftest())
    print(__doc__)
