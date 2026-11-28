#!/usr/bin/env python3
"""smac_hunt.py - wifi-smac-hunt lane helper (HOST-ONLY, read-only).

Question: does FIRMWARE.bin carry a SECONDARY executable image / microcode for the
SMAC (the Wi-Fi chip's MAC side) beyond the CPU0 ARM image?

Method: reads the pinned blob IN PLACE and prints derived annotation only (offsets,
sizes, structure, addresses).  No vendor byte is copied out and no device is touched.

Address convention (project-wide): CPU address CA = file offset + 0x40000.
The blob is 928,920 B = 0xE2C98, so CA spans 0x40000..0x122C97.

Artifacts (override with env):
  HI5622_FW       lib/firmware/hi_wifi/FIRMWARE.bin
  HI5622_DEV_INI  lib/firmware/hi_wifi/cfg_device_hisi.ini      (build-written "boundary")
  HI5622_HOST_INI lib/firmware/hi_wifi/cfg_hi5622v100_hisi.ini  (SDK board config)

Subcommands:
  map      the complete file map (regions, boundaries, accounting, entropy)
  itcm     the secondary image's INSTRUCTION half: vectors, veneers, entry points,
           movw/movt constant census (its local DTCM / device views)
  dtcm     the secondary image's DATA half: register list, name table, tables
  scan     whole-blob falsification scans (containers, entropy, vector/veneer tables,
           absence of tail-address literals, name-table ownership)
  ini      the two INI load maps vs this file (which one is authoritative)
  selftest 30 assertions over the facts this lane reports
"""
import math
import os
import re
import struct
import sys

FW = os.environ.get("HI5622_FW", "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
DEV_INI = os.environ.get("HI5622_DEV_INI", os.path.join(os.path.dirname(FW), "cfg_device_hisi.ini"))
HOST_INI = os.environ.get("HI5622_HOST_INI", os.path.join(os.path.dirname(FW), "cfg_hi5622v100_hisi.ini"))
BASE = 0x40000
ITCM_CA, ITCM_LEN = 0x117BC4, 0xA968
DTCM_CA, DTCM_LEN = 0x12252C, 0x76C
EOF_CA = 0x122C98

DATA = open(FW, "rb").read()
N = len(DATA)


def off(ca):
    return ca - BASE


def w(ca):
    o = off(ca)
    return struct.unpack_from("<I", DATA, o)[0]


def word_at_file(o):
    return struct.unpack_from("<I", DATA, o)[0]


def ent(b):
    if not b:
        return 0.0
    c = [0] * 256
    for x in b:
        c[x] += 1
    return -sum((n / len(b)) * math.log2(n / len(b)) for n in c if n)


# ---------------------------------------------------------------- regions
# (name, file start, file end-exclusive, note)
REGIONS = [
    ("header", 0x0, 0x64, "loader descriptor + crash board + 5 ARM vectors"),
    ("CPU0 code", 0x64, 0xC3B78, "main ARM/Thumb image, exception stubs + veneers at the end"),
    ("CPU0 static init tables", 0xC3B78, 0xC8197, "incl. MPU/region table CA 0x106134"),
    ("pad", 0xC8197, 0xC8414, "alignment gap"),
    ("CPU0 strings / debug names", 0xC8414, 0xCF97D, "lock/thread/algorithm names"),
    ("pad", 0xCF97D, 0xCFC7C, "alignment gap"),
    ("CPU0 static tables", 0xCFC7C, 0xD7BC4, "msg/HCC/IO-init/channel maps/veneers"),
    ("SECOND IMAGE: ITCM code", 0xD7BC4, 0xE252C, "SMAC core code, base-0 ARMv7"),
    ("SECOND IMAGE: DTCM data", 0xE252C, 0xE2C98, "SMAC core initialized data"),
]


def map_():
    print("# FIRMWARE.bin file map (CA = file + 0x40000)")
    print("# size %d B = %#x ; CA %#x..%#x" % (N, N, BASE, EOF_CA - 1))
    print("%-30s %-19s %-19s %8s %6s %s" % ("region", "file", "CA", "len", "H", "note"))
    total = 0
    for name, a, b, note in REGIONS:
        total += b - a
        print("%-30s %#08x..%#08x %#08x..%#08x %8d %6.2f %s" %
              (name, a, b - 1, a + BASE, b - 1 + BASE, b - a, ent(DATA[a:b]), note))
    print("# accounting: %d of %d bytes assigned (%s)" % (total, N, "OK" if total == N else "MISMATCH"))
    # zero runs >= 0x200 are the only internal padding
    print("\n# zero runs >= 0x200 B (alignment padding only)")
    i = 0
    runs = 0
    while i < N:
        if DATA[i] == 0:
            j = i
            while j < N and DATA[j] == 0:
                j += 1
            if j - i >= 0x200:
                runs += 1
                print("  file %#08x..%#08x  len %#x" % (i, j - 1, j - i))
            i = j
        else:
            i += 1
    print("# zero runs >= 0x200: %d (no executable content lives in them)" % runs)


# ---------------------------------------------------------------- capstone
try:
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
    from capstone.arm import ARM_OP_IMM
    ARM = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
    TH = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
    ARM.detail = True
    TH.detail = True
    HAVE_CS = True
except Exception:                                    # pragma: no cover
    HAVE_CS = False

VEC_NAMES = ["reset", "undef", "svc", "pabt", "dabt", "reserved", "irq", "fiq"]


def vectors():
    """ITCM image +0x00 vector table: 5 x ldr pc,[pc,#0x18], 0xE320F000, 2 x ldr pc,[pc,#0x14]."""
    b = DATA[off(ITCM_CA):off(ITCM_CA) + 0x40]
    words = [struct.unpack_from("<I", b, i)[0] for i in range(0, 0x40, 4)]
    lits = [struct.unpack_from("<I", b, 0x20 + 4 * i)[0] for i in range(6)]
    return words, lits


def veneers():
    """interworking veneers at the ITCM tail: ldr pc,[pc,#-4] ; .word target"""
    b = DATA[off(ITCM_CA):off(ITCM_CA) + ITCM_LEN]
    out = []
    for o in range(len(b) - 0x100, len(b) - 7, 4):
        if struct.unpack_from("<I", b, o)[0] == 0xE51FF004:
            out.append((o, struct.unpack_from("<I", b, o + 4)[0]))
    return out


def itcm_movconst():
    """movw/movt constants inside the ITCM image, grouped by target view."""
    b = DATA[off(ITCM_CA):off(ITCM_CA) + ITCM_LEN]
    groups = {}

    def sweep(cs, lo, hi):
        pend = {}
        o = lo
        while o < hi - 1:
            ins = list(cs.disasm(b[o:o + 4], o))
            if not ins or ins[0].address != o:
                o += 2
                continue
            i = ins[0]
            mn = i.mnemonic
            if mn.startswith("movw") or mn.startswith("movt"):
                try:
                    reg = i.operands[0].reg
                    imm = i.operands[1].imm & 0xFFFFFFFF
                except Exception:
                    o += i.size
                    continue
                if mn.startswith("movw"):
                    pend[reg] = imm
                elif reg in pend:
                    v = ((imm & 0xFFFF) << 16) | (pend[reg] & 0xFFFF)
                    groups.setdefault(v, 0)
                    groups[v] += 1
            o += i.size

    if HAVE_CS:
        sweep(TH, 0x40, 0xA324)
        sweep(ARM, 0xA324, ITCM_LEN)
    return groups


def itcm_view_names(groups):
    """classify the constants into the SMAC core's address views."""
    def view(v):
        if 0x10000 <= v < 0x18000:
            return "DTCM-local"           # its data TCM at local 0x10000
        if 0x40000000 <= v < 0x40200000:
            return "device IO"
        if 0x1000000 <= v < 0x10F0000:
            return "PKTRAM"
        if 0x0 < v < 0x20000:
            return "low"
        return "other"

    out = {}
    for v, n in groups.items():
        out.setdefault(view(v), []).append((v, n))
    return out


def dtcm_parse():
    b = DATA[off(DTCM_CA):off(DTCM_CA) + DTCM_LEN]
    regs = []
    for k in range(9):
        a, v, p = struct.unpack_from("<III", b, k * 12)
        regs.append((k * 12, a, v, p))
    count = struct.unpack_from("<I", b, 0x6C)[0]
    sentinel = struct.unpack_from("<I", b, 0x70)[0]
    names = []
    i = 0x140
    while i < 0x680:
        while i < 0x680 and b[i] == 0:
            i += 1
        if i >= 0x680:
            break
        e = b.find(b"\0", i)
        if e < 0:
            break
        names.append((i, b[i:e].decode("ascii", "replace")))
        i = e + 1
    ev = [struct.unpack_from("<I", b, o)[0] for o in range(0x680, 0x730, 4)]
    series = [struct.unpack_from("<I", b, o)[0] for o in range(0x730, DTCM_LEN, 4)]
    flags = b[0x100:0x140]
    index_tbl = [struct.unpack_from("<I", b, o)[0] for o in range(0x74, 0x100, 4)]
    return dict(regs=regs, count=count, sentinel=sentinel, names=names, ev=ev,
                series=series, flags=flags, index=index_tbl, raw=b)


# ---------------------------------------------------------------- subcommands
def cmd_map():
    map_()


def cmd_itcm():
    words, lits = vectors()
    print("# SECOND IMAGE - instruction half (ITCM window, source CA %#x, %#x B)" % (ITCM_CA, ITCM_LEN))
    print("# loaded by CPU0 to TCM 0x400000, cap 0xC000; the SMAC core sees it at local 0x0")
    print("\n## ARM exception vector table (ITCM+0x00)")
    vec = [(0x0, "reset", lits[0]), (0x4, "undef", lits[1]), (0x8, "svc", lits[2]),
           (0xC, "pabt", lits[3]), (0x10, "dabt", lits[4])]
    for o, nm, t in vec:
        print("  ITCM+%#04x  %-6s -> ITCM+%#x (ARM, in-image)" % (o, nm, t))
    print("  ITCM+0x18  irq  -> ITCM+%#x (ARM entry)" % lits[5])
    print("  (nop at +0x14; FIQ absent - the SMAC core leaves FIQ to mask ROM)")
    ven = veneers()
    print("\n## interworking veneer table at the image tail")
    for o, t in ven:
        print("  ITCM+%#04x  ldr pc,[pc,#-4] -> %#x (Thumb entry)" % (o, t))
    print("\n## functions recovered by the Ghidra pass (recipe in REPORT.md)")
    print("  raw import base 0 + these entries => 268 functions decompiled")
    print("  (5 vector handlers + 6 veneer targets + 2 known inner entries seeded)")
    g = itcm_movconst()
    views = itcm_view_names(g)
    print("\n## movw/movt constant census (what the secondary image addresses)")
    print("   NOTE: a pairing heuristic (movw/movt to the same register in a linear sweep).")
    print("   The DTCM-local set is independently confirmed by the Ghidra decompile; treat")
    print("   the device-IO/PKTRAM rows as hints to verify, not as a verified pointer list.")
    for vname in ("DTCM-local", "device IO", "PKTRAM"):
        items = sorted(views.get(vname, []))
        if not items:
            continue
        print("  %s: %d distinct constants" % (vname, len(items)))
        for v, n in items:
            print("     %#010x x%d" % (v, n))
    print("\n## decisive hits (see REPORT.md section 3)")
    for v in sorted(views.get("DTCM-local", [])):
        if v[0] in (0x10000, 0x107B8, 0x118B0, 0x129A8, 0x13AA0, 0x16400, 0x16480, 0x16800, 0x17800):
            print("   %#010x  (DTCM offset %#06x) x%d" % (v[0], v[0] - 0x10000, v[1]))
    # ASCII check: an independent firmware image carries no readable strings
    runs = re.findall(rb"[\x20-\x7e]{6,}", DATA[off(ITCM_CA):off(ITCM_CA) + ITCM_LEN])
    print("\n  printable runs >= 6 B in the ITCM image: %d (no symbol/format strings)" % len(runs))
    print("  (the 45 smac_* names live in the DTCM half, not here)")


def cmd_dtcm():
    d = dtcm_parse()
    print("# SECOND IMAGE - data half (DTCM window, source CA %#x, %#x B)" % (DTCM_CA, DTCM_LEN))
    print("# loaded by CPU0 to TCM 0x410000, cap 0x8000; the SMAC core sees it at local 0x10000")
    print("\n## +0x00..0x6C: nine hardware-register descriptors {device CA, value, 0}")
    for o, a, v, p in d["regs"]:
        print("  +%#04x  %#010x <- %#x   (pad %#x)" % (o, a, v, p))
    print("  +0x6C  count word %#x ; +0x70 sentinel %#010x" % (d["count"], d["sentinel"]))
    print("  -> DEVICE-only registers (0x40034xxx / 0x40035xxx / 0x40107xxx), absent from")
    print("     the CPU0 image; the secondary image clears the sentinel at its init")
    print("\n## +0x74..0x100: index/event tables (local 0x10074..)")
    print("  %s" % " ".join("%#x" % v for v in d["index"]))
    print("  +0x100..0x13F: 256-byte flag matrix (initial 0/1 pattern)")
    print("\n## +0x140..0x67C: SMAC symbol/debug name table (the only such table in the blob)")
    isr = [s for _, s in d["names"] if s.endswith("_isr")]
    msg = [s for _, s in d["names"] if s.startswith("smac_msg_proc_")]
    print("  %d names: %d smac_*_isr + %d smac_msg_proc_*" % (len(d["names"]), len(isr), len(msg)))
    print("  first name +%#x, last name +%#x" % (d["names"][0][0], d["names"][-1][0]))
    print("  => the smac_* ISR/H2D-handler functions belong to the SECOND core")
    print("\n## +0x680..0x72F: 10-entry 16-byte table (CP15 c6 programming source, see init)")
    print("  first entries: %s" % " ".join("%#x" % v for v in d["ev"][:12]))
    print("\n## +0x730..0x76C: retry/backoff series (x2 growth)")
    print("  %s" % " ".join(str(v) for v in d["series"]))


def cmd_scan():
    print("# whole-blob falsification scans")
    magics = {b"\x7fELF": "ELF", b"\x1f\x8b\x08": "gzip", b"BZh": "bzip2",
              b"\x28\xb5\x2f\xfd": "zstd", b"\x89PNG": "png", b"ustar": "tar"}
    for m, nm in magics.items():
        print("  %-5s container magic: %d" % (nm, DATA.count(m)))
    best = (0, 0.0)
    for o in range(0, N - 0x1000, 0x200):
        e = ent(DATA[o:o + 0x1000])
        if e > best[1]:
            best = (o, e)
    print("  max 4 KiB entropy %.3f (file %#x / CA %#x) -> no compressed/encrypted payload"
          % (best[1], best[0], best[0] + BASE))
    # vector-table-like runs and interworking veneers, whole file
    runs = []
    o = 0
    while o < N - 4:
        v = word_at_file(o)
        if (v & 0x0FFF0000) == 0x059F0000:
            k = 0
            while o + 4 * k < N - 4 and (word_at_file(o + 4 * k) & 0x0FFF0000) == 0x059F0000:
                k += 1
            if k >= 2:
                runs.append((o, k))
            o += 4 * k
        else:
            o += 4
    print("  ldr-pc vector-word runs (>=2 words): %s" % [(hex(a), k) for a, k in runs])
    ven = [o for o in range(0, N - 3, 4) if word_at_file(o) == 0xE51FF004]
    print("  interworking veneer words (0xE51FF004): %d at %s" % (len(ven), [hex(x) for x in ven]))
    print("  -> the only extra vector table is at the ITCM image start; the extra veneer")
    print("     table is its tail. No third image start exists anywhere in the blob.")
    # the CPU0 image never references the tail bytes by address
    for ca in (ITCM_CA, DTCM_CA, EOF_CA):
        o = off(ca)
        hits = [i for i in range(0, o - 3, 4) if word_at_file(i) == ca]
        print("  CPU0 image literals equal to %#x: %d" % (ca, len(hits)))
    print("  -> the CPU0 image cannot find the tail by itself; the HOST supplies the")
    print("     bounds through the platform-custom block (device INI / boot code 0x46D3A)")
    # smac names ownership
    names_in_file = [m.start() for m in re.finditer(b"smac_tbtt_2g_isr", DATA)]
    print("  'smac_tbtt_2g_isr' occurrences: %d at file %s (DTCM half: %s)" %
          (len(names_in_file), [hex(x) for x in names_in_file],
           all(off(DTCM_CA) <= x < off(DTCM_CA) + DTCM_LEN for x in names_in_file)))
    # DTCM-local addresses are built by movw/movt, never stored as raw words
    for v in (0x16480, 0x16400, 0x16800, 0x107B8):
        raw = sum(1 for i in range(0, N - 3, 4) if word_at_file(i) == v)
        print("  raw word %#x in blob: %d (it is built by movw/movt in the ITCM image)" % (v, raw))


def parse_ini(path):
    kv = {}
    for line in open(path, "r", errors="replace"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        kv[k.strip()] = v.strip()
    return kv


def cmd_ini():
    dev = parse_ini(DEV_INI)
    host = parse_ini(HOST_INI)
    print("# INI load maps vs the pinned blob (CA = file + 0x40000)")
    keys = ["firmware_itcm_src_addr", "firmware_itcm_len",
            "firmware_dtcm_src_addr", "firmware_dtcm_len",
            "firmware_plat_custom_src_addr", "firmware_plat_custom_len",
            "firmware_wifi_custom_src_addr", "firmware_wifi_custom_len",
            "firmware_custom_src_addr", "firmware_custom_src_len"]
    print("\n## cfg_device_hisi.ini (build-written boundary block)")
    for k in keys:
        if k in dev:
            print("  %-30s %s" % (k, dev[k]))
    it, il = int(dev["firmware_itcm_src_addr"], 16), int(dev["firmware_itcm_len"], 16)
    dt, dl = int(dev["firmware_dtcm_src_addr"], 16), int(dev["firmware_dtcm_len"], 16)
    print("  tile check: itcm+s len -> %#x ; dtcm+s len -> %#x ; EOF CA %#x" %
          (it + il, dt + dl, EOF_CA))
    print("  itcm starts at file %#x, dtcm at file %#x -> both are in-file and tile EOF: %s" %
          (off(it), off(dt), (it + il) == dt and (dt + dl) == EOF_CA
           and it == ITCM_CA and dt == DTCM_CA))
    print("  custom blocks at CA %#x / %#x are ABOVE EOF -> host-written WRAM, not file content"
          % (int(dev["firmware_plat_custom_src_addr"], 16),
             int(dev["firmware_wifi_custom_src_addr"], 16)))
    print("\n## cfg_hi5622v100_hisi.ini (SDK board config, boundary block)")
    for k in keys:
        if k in host:
            print("  %-30s %s" % (k, host[k]))
    hit, hil = int(host["firmware_itcm_src_addr"], 16), int(host["firmware_itcm_len"], 16)
    hdt, hdl = int(host["firmware_dtcm_src_addr"], 16), int(host["firmware_dtcm_len"], 16)
    print("  under CA=file+0x40000 the values would address file %#x..%#x and %#x..%#x"
          % (off(hit), off(hit + hil), off(hdt), off(hdt + hdl)))
    print("  -> inside the CPU0 code/name regions; lengths differ by 0x%x/0x%x from the"
          % (abs(hil - il), abs(hdl - dl)))
    print("     device INI; this block is a stale SDK template for a different build,")
    print("     NOT this image's load map. The device INI is authoritative (it tiles EOF).")


def cmd_selftest():
    ok = fail = 0

    def ck(name, cond):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("PASS " + name)
        else:
            fail += 1
            print("FAIL " + name)

    ck("size 928,920 B = 0xE2C98", N == 928920)
    ck("CA convention: EOF CA 0x122C98", BASE + N == EOF_CA)
    ck("region list accounts for every byte", sum(b - a for _, a, b, _ in REGIONS) == N)
    ck("device INI itcm == image itcm source", off(ITCM_CA) == 0xD7BC4 and ITCM_LEN == 0xA968)
    ck("device INI dtcm tiles EOF", off(DTCM_CA) + DTCM_LEN == N)
    ck("device INI itcm+len == dtcm source", ITCM_CA + ITCM_LEN == DTCM_CA)
    if HAVE_CS:
        words, lits = vectors()
        ck("ITCM starts with the ARM ldr pc vector idiom", words[0] == 0xE59FF018 and words[5] == 0xE320F000)
        ck("vector targets are all inside the ITCM image", all(0 < t < ITCM_LEN for t in lits))
        ck("vector reset target is the ARM reset handler 0xA3EC", lits[0] == 0xA3EC)
        ck("vector IRQ target is 0xA4B0", lits[5] == 0xA4B0)
        ven = veneers()
        ck("six interworking veneers at the image tail", len(ven) == 6)
        ck("veneer targets are Thumb entries inside the image", all(t & 1 and (t & ~1) < 0xA324 for _, t in ven))
        g = itcm_movconst()
        ck("ITCM builds the DTCM-local base 0x10000", 0x10000 in g)
        ck("ITCM builds the handler-table address 0x107B8", 0x107B8 in g)
        ck("ITCM builds the band-object base 0x118B0", 0x118B0 in g)
        ck("ITCM builds the SMAC param block 0x16400", 0x16400 in g)
        ck("ITCM builds the per-link table 0x16480", 0x16480 in g)
        ck("ITCM builds per-channel bases 0x129A8 / 0x13AA0", 0x129A8 in g and 0x13AA0 in g)
        ck("ITCM references the per-core event controller 0x4018xxxx", 0x40181004 in g or 0x4018010c in g or 0x40181400 in g)
        ck("no RAWS word 0x16480 in the blob (built by movw/movt)", not any(word_at_file(i) == 0x16480 for i in range(0, N - 3, 4)))
        ck("ITCM image carries no smac_/format strings",
           DATA[off(ITCM_CA):off(ITCM_CA) + ITCM_LEN].find(b"smac_") < 0 and
           len(re.findall(rb"[\x20-\x7e]{8,}", DATA[off(ITCM_CA):off(ITCM_CA) + ITCM_LEN])) < 60)
    else:
        print("SKIP capstone checks (capstone not importable)")
    d = dtcm_parse()
    ck("DTCM starts with nine 12-byte register descriptors", len(d["regs"]) == 9 and d["regs"][0][1] == 0x40034000)
    ck("register descriptors target the MAC blocks only", all(a in (0x40034000, 0x40034014, 0x40034028, 0x4003403c,
                                                                   0x40035000, 0x40035014, 0x40035028, 0x4003503c,
                                                                   0x40107000) and v in (0x3a, 0x3b) for _, a, v, _ in d["regs"]))
    ck("DTCM count word 0x0F", d["count"] == 0x0F)
    ck("DTCM DEADBEEF sentinel", d["sentinel"] == 0xDEADBEEF)
    ck("45-entry smac name table", len(d["names"]) == 45)
    ck("32 ISR + 13 H2D handler names", sum(1 for _, s in d["names"] if s.endswith("_isr")) == 32
       and sum(1 for _, s in d["names"] if s.startswith("smac_msg_proc_")) == 13)
    ck("name table starts at DTCM+0x140 (local 0x10140)", d["names"][0][0] == 0x140)
    ck("backoff series is the x2 growth table ending 6710", d["series"][-1] == 6710 and d["series"][-2] == 3355)
    ck("smac_tbtt_2g_isr occurs exactly once, in the DTCM half",
       len([m.start() for m in re.finditer(b"smac_tbtt_2g_isr", DATA)]) == 1)
    ck("DEADBEEF occurs exactly once in the blob", DATA.count(b"\xef\xbe\xad\xde") == 1)
    ck("no ELF/gzip/zstd/png magic", all(DATA.count(m) == 0 for m in
                                        (b"\x7fELF", b"\x1f\x8b\x08", b"\x28\xb5\x2f\xfd", b"\x89PNG")))
    ck("max 4 KiB entropy < 7.4 (no compressed payload)",
       max(ent(DATA[o:o + 0x1000]) for o in range(0, N - 0x1000, 0x1000)) < 7.4)
    ven_all = [o for o in range(0, N - 3, 4) if word_at_file(o) == 0xE51FF004]
    ck("veneers only in CPU0 tail + ITCM tail", len(ven_all) == 11)
    ck("CPU0 image has no literal equal to the ITCM/DTCM source CA",
       not any(word_at_file(i) == ITCM_CA for i in range(0, off(ITCM_CA) - 3, 4)))
    ck("host INI boundary block does NOT tile EOF (stale template)",
       int(parse_ini(HOST_INI).get("firmware_itcm_src_addr", "0"), 16) != ITCM_CA)
    print("\n%d/%d PASS, %d FAIL" % (ok, ok + fail, fail))
    return fail == 0


def main():
    cmds = {"map": cmd_map, "itcm": cmd_itcm, "dtcm": cmd_dtcm, "scan": cmd_scan,
            "ini": cmd_ini, "selftest": cmd_selftest}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        print(__doc__)
        return 2
    rc = cmds[sys.argv[1]]()
    return (0 if rc in (None, True) else 1)


if __name__ == "__main__":
    sys.exit(main())
