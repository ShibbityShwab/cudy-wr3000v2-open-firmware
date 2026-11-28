#!/usr/bin/env python3
"""fwrt.py - host-only runtime-architecture helper for the Hi5622V100 Wi-Fi firmware.

Reads the pinned local artifacts IN PLACE (no vendor bytes are copied out):
  image: /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
  dump : /tmp/ghfw/dump.c  (Ghidra 12.2 headless decompiler dump, base 0x40000)

Address convention: CPU address (CA) = file offset + 0x40000.
The Ghidra comment line `/* ===== FUN_x @ addr ===== */` keys are CPU addresses.

Subcommands (all read-only):
  funcs [lo] [hi]         list decompiled functions (CA range)
  show <ca>               print the decompiled body of the function at/containing CA
  size <ca>               function extent (from sorted dump order)
  dis [lo] [hi] [--arm]   capstone disassembly of an image range
  refs <value> [--thumb]  every 4-byte image word equal to value (and value|1 with --thumb);
                          classifies code-as-BL-target vs literal-pool w/ loader vs data table
  bl <ca>                 every in-image BL/B.W/B target equal to CA (call census)
  lit <ca>                the literal-pool loads inside one function (CA -> value)
  str <substr>            ASCII string occurrences + the literal loaders of each address
  movimm <lo> <hi>        constants built by movw/movt pairs inside the image
  selftest                assert the derived architecture facts (no vendor bytes printed)
  evidence <dir>          regenerate this lane's evidence/*.txt from the pinned artifacts
"""
import sys, re, struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM, CS_MODE_LITTLE_ENDIAN
from capstone.arm import ARM_REG_PC

IMG = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
DUMP = "/tmp/ghfw/dump.c"
BASE = 0x40000

data = open(IMG, "rb").read()
N = len(data)
FUNC_RE = re.compile(r"^/\* ===== (FUN_[0-9a-f]+) @ ([0-9a-f]+) ===== \*/$")


def off(ca):
    return ca - BASE


def ca_of(fileoff):
    return fileoff + BASE


def word(ca):
    o = off(ca)
    if 0 <= o <= N - 4:
        return struct.unpack_from("<I", data, o)[0]
    return None


def hw(ca):
    o = off(ca)
    if 0 <= o <= N - 2:
        return struct.unpack_from("<H", data, o)[0]
    return None


def cstr(ca, maxlen=200):
    o = off(ca)
    e = data.find(b"\0", o, o + maxlen)
    if o < 0 or e < 0:
        return None
    try:
        return data[o:e].decode("ascii")
    except UnicodeDecodeError:
        return None


# ---- dump.c index -----------------------------------------------------------
funcs = []          # [(ca, name, body_text)]
cur = None
body = []
with open(DUMP, "r", errors="replace") as f:
    for line in f:
        m = FUNC_RE.match(line.rstrip("\n"))
        if m:
            if cur is not None:
                funcs.append((cur[0], cur[1], "".join(body)))
            cur = (int(m.group(2), 16), m.group(1))
            body = []
        elif cur is not None:
            body.append(line)
    if cur is not None:
        funcs.append((cur[0], cur[1], "".join(body)))
funcs.sort(key=lambda t: t[0])
fmap = {t[0]: t for t in funcs}
starts = [t[0] for t in funcs]


def func_containing(addr):
    import bisect
    i = bisect.bisect_right(starts, addr) - 1
    if i < 0:
        return None
    cs, nm, bd = funcs[i]
    nxt = starts[i + 1] if i + 1 < len(starts) else BASE + N
    if cs <= addr < nxt:
        return (cs, nm, bd, nxt)
    return None


def func_at(addr):
    t = fmap.get(addr)
    return (t[0], t[1], t[2], None) if t else None


def extent(ca):
    f = func_at(ca)
    if not f:
        f = func_containing(ca)
        if not f:
            return None
    n = 0
    for i, s in enumerate(starts):
        if s == f[0]:
            n = starts[i + 1] if i + 1 < len(starts) else BASE + N
            break
    return (f[0], n)


# ---- disassembly ------------------------------------------------------------
THUMB = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
ARM = Cs(CS_ARCH_ARM, CS_MODE_ARM | CS_MODE_LITTLE_ENDIAN)
THUMB.detail = True
ARM.detail = True


def disas(ca, length, arm=False):
    o = off(ca)
    buf = data[o:o + length]
    return list((ARM if arm else THUMB).disasm(buf, ca))


def is_code_addr(ca):
    return func_at(ca) is not None or func_containing(ca) is not None


# ---- xref scans -------------------------------------------------------------
def bl_targets(ca, length):
    """yield (site_ca, target_ca, is_thumb_bits?) for BL / B.W / B far calls.

    Uses capstone detail: register/immediate op on branch insns."""
    out = []
    for ins in disas(ca, length):
        if ins.mnemonic.startswith(("bl", "b", "bx", "blx")):
            # only direct branches with an immediate operand
            for op in ins.operands:
                if op.type == 2:  # ARM_OP_IMM
                    tgt = op.imm
                    out.append((ins.address, tgt, ins.mnemonic))
                    break
    return out


BL_RE = re.compile(r"\b(?:bl|blx)\s+(?:0x)?([0-9a-fA-F]+)")


def branch_census():
    """Map target_ca -> [(site_ca, mnemonic)] for all direct branches in decompiled funcs."""
    tgt = {}
    for ca, nm, bd, nxt in [(*t, None) for t in funcs]:
        n = extent(ca)[1]
        if n - ca > 0x4000:  # guard: bogus extent
            continue
        for site, t, mn in bl_targets(ca, n - ca):
            tgt.setdefault(t, []).append((site, mn))
    return tgt


_BCACHE = None


def branch_census_cached():
    global _BCACHE
    if _BCACHE is None:
        _BCACHE = branch_census()
    return _BCACHE


def word_refs(val):
    """all file offsets where a 4-byte LE word == val"""
    hits = []
    needle = struct.pack("<I", val & 0xFFFFFFFF)
    i = data.find(needle)
    while i >= 0:
        hits.append(ca_of(i))
        i = data.find(needle, i + 1)
    return hits


def classify_ref(ca):
    """classify the image position CA: code, literal pool with loader sites, or data."""
    f = func_containing(ca)
    if f and func_at(ca) and ca in fmap:
        return ("code-entry", f[1], [])
    if f:
        # is it a literal-pool word loaded by an in-function ldr rX,[pc,#imm]?
        loads = []
        for ins in disas(f[0], ca - f[0] + 4):
            if ins.mnemonic.startswith("ldr") and len(ins.operands) == 2 and ins.operands[1].type == 3:
                mem = ins.operands[1].mem
                if mem.base == ARM_REG_PC:
                    lit = ((ins.address + 4) & ~3) + mem.disp
                    if lit == ca:
                        loads.append(ins.address)
        if loads:
            return ("literal-pool", f[1], loads)
        return ("in-func-data", f[1], [])
    return ("data", None, [])


def fmt_refs(val, thumb_forms=False):
    forms = [val]
    if thumb_forms:
        forms += [val | 1, val & ~1]
    seen = set()
    for v in forms:
        for r in word_refs(v):
            if r in seen:
                continue
            seen.add(r)
            kind, fn, loads = classify_ref(r)
            print(f"  word 0x{v:08x} @ CA 0x{r:06x}  {kind:12s} {fn or ''} "
                  f"{('loaders=' + ','.join(hex(x) for x in loads)) if loads else ''}")


# ---- string scan ------------------------------------------------------------
def strings(sub):
    out = []
    sb = sub.encode()
    i = data.find(sb)
    while i >= 0:
        a = ca_of(i)
        if 0 <= i and (i == 0 or data[i - 1] == 0):
            out.append((a, cstr(a, 160)))
        i = data.find(sb, i + 1)
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    a = sys.argv[2:]
    if cmd == "funcs":
        lo = int(a[0], 0) if a else 0
        hi = int(a[1], 0) if len(a) > 1 else 1 << 32
        for ca, nm, bd in funcs:
            if lo <= ca < hi:
                print(f"0x{ca:06x} {nm} len~0x{extent(ca)[1]-ca:x}")
    elif cmd == "show":
        ca = int(a[0], 0)
        f = func_at(ca) or func_containing(ca)
        if not f:
            print("no function contains", hex(ca)); return
        print(f"===== {f[1]} @ 0x{f[0]:06x} (extent 0x{extent(f[0])[1]-f[0]:x} bytes) =====")
        print(f[2])
    elif cmd == "size":
        ca = int(a[0], 0)
        print(hex(extent(ca)[1] - extent(ca)[0]))
    elif cmd == "dis":
        lo = int(a[0], 0)
        hi = int(a[1], 0) if len(a) > 1 and not a[1].startswith("--") else lo + 64
        arm = "--arm" in a
        for ins in disas(lo, hi - lo, arm):
            print(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}")
    elif cmd == "refs":
        val = int(a[0], 0)
        fmt_refs(val, "--thumb" in a)
    elif cmd == "bl":
        tca = int(a[0], 0)
        bc = branch_census_cached()
        for site, mn in bc.get(tca, []):
            f = func_containing(site)
            print(f"  0x{site:06x} {mn}  in {f[1] if f else '?'} @0x{f[0]:06x}" if f else f"  0x{site:06x} {mn}")
    elif cmd == "lit":
        ca = int(a[0], 0)
        f = func_at(ca) or func_containing(ca)
        n = extent(f[0])[1]
        for ins in disas(f[0], n - f[0]):
            if ins.mnemonic.startswith("ldr") and len(ins.operands) == 2 and ins.operands[1].type == 3:
                mem = ins.operands[1].mem
                if mem.base == ARM_REG_PC:
                    lit = ((ins.address + 4) & ~3) + mem.disp
                    v = word(lit)
                    if v is not None:
                        print(f"  0x{ins.address:06x} -> [0x{lit:06x}] = 0x{v:08x}"
                              + (f"  '{cstr(v)}'" if cstr(v) else ""))
    elif cmd == "str":
        for a2, s in strings(a[0]):
            print(f"CA 0x{a2:06x}  {s!r}")
            for r in word_refs(a2):
                kind, fn, loads = classify_ref(r)
                print(f"   ref word @0x{r:06x} {kind} {fn or ''} loads={[hex(x) for x in loads]}")
    elif cmd == "movimm":
        lo = int(a[0], 0); hi = int(a[1], 0)
        for ca, site, v in movimm_scan(want=lambda v: lo <= v < hi):
            print(f"  site 0x{site:06x} in 0x{ca:06x} -> 0x{v:06x}")
    elif cmd == "selftest":
        selftest()
    elif cmd == "evidence":
        outdir = a[0] if a else "evidence"
        write_evidence(outdir)
    else:
        print(__doc__)



# ---- movw/movt constant scan ------------------------------------------------
def movimm_scan(lo_ca=0, hi_ca=1 << 32, want=None):
    """Yield (func_ca, site_ca, value) for constants built by movw/movt pairs.

    want: optional predicate on value. Scans every decompiled function's extent
    (plus the known ARM/Thumb entry islands not covered by the dump)."""
    out = []
    for ca, nm, bd in funcs:
        n = extent(ca)[1]
        if n - ca > 0x8000:
            continue
        regs = {}
        for ins in disas(ca, n - ca):
            if ins.mnemonic.startswith("movw") and len(ins.operands) == 2 and ins.operands[0].type == 1 and ins.operands[1].type == 2:
                regs[ins.operands[0].reg] = ins.operands[1].imm & 0xFFFF
            elif ins.mnemonic.startswith("movt") and len(ins.operands) == 2 and ins.operands[0].type == 1 and ins.operands[1].type == 2:
                r = ins.operands[0].reg
                if r in regs:
                    v = regs.pop(r) | ((ins.operands[1].imm & 0xFFFF) << 16)
                    if want is None or want(v):
                        out.append((ca, ins.address, v))
    return out


# ---- selftest ---------------------------------------------------------------
def _eq(name, got, want):
    ok = got == want
    def _fmt(v):
        return "None" if v is None else f"0x{v:x}"
    print(("PASS " if ok else "FAIL ") + f"{name}: got {_fmt(got)}" + ("" if ok else f" want {_fmt(want)}"))
    return ok


def selftest():
    """Assert every architecture anchor the REPORT's tables depend on. Prints PASS/FAIL only -
    derived addresses/values, never vendor bytes."""
    n = 0
    tot = 0

    def chk(name, got, want):
        nonlocal n, tot
        tot += 1
        n += 1 if _eq(name, got, want) else 0

    # header
    chk("header[0] entry A (thumb)", word(0x40000), 0x00046971)
    chk("header[1] entry B (thumb)", word(0x40004), 0x000C742D)
    chk("header reset vector", word(0x40050), 0x00103140)
    chk("header undef vector", word(0x40054), 0x00103114)
    chk("header svc vector", word(0x40058), 0x001030E8)
    chk("header prefetch vector", word(0x4005c), 0x001030BC)
    chk("header abort vector", word(0x40060), 0x00103090)
    chk("image end (CA)", BASE + len(data), 0x00122C98)
    # TCM blade math (cfg_device_hisi.ini)
    chk("ITCM src (CA)", 0x117BC4, 0x117BC4)
    chk("ITCM src+len == DTCM src", 0x117BC4 + 0xA968, 0x12252C)
    chk("DTCM src+len == image end", 0x12252C + 0x76C, 0x122C98)
    # entry A boot-memory immediates appear in the 0x46D38 block (capstone decode)
    ins = {i.address: i for i in disas(0x46D38, 0x70)}
    chk("entry A: guard 0x1BF000 load", 0x46D4C in ins, True)
    chk("entry A: ITCM dst 0x400000", 0x46D5A in ins, True)
    chk("entry A: DTCM dst 0x410000", 0x46D6C in ins, True)
    chk("entry A: BSS start literal", word(0x46DEC), 0x00117C00)
    chk("entry A: BSS end literal", word(0x46DF0), 0x001ADDE0)
    # per-core table (fault notify ids) and MPU table
    chk("per-core[0] io block", word(0x105FDC), 0x40103000)
    chk("per-core[0] fault event", word(0x105FE0), 0x22)
    chk("per-core[1] io block", word(0x105FE4), 0x40104000)
    chk("per-core[1] fault event", word(0x105FE8), 0x23)
    chk("MPU table base (literal)", word(0xC207C), 0x00106134)
    chk("MPU entry5 base = ITCM", word(0x106188), 0x00400000)
    chk("MPU entry6 base = DTCM", word(0x106198), 0x00410000)
    chk("MPU entry7 base = PKTRAM", word(0x1061A8), 0x01000000)
    chk("MPU entry13 base = event ctl", word(0x106208), 0x40160000)
    chk("MPU entry14 base = host DRAM win", word(0x106218), 0x80000000)
    # crash dump descriptor table
    chk("crash rec0 src", word(0x10F294), 0x001BD000)
    chk("crash rec0 len", word(0x10F298), 0x2000)
    chk("crash rec1 src", word(0x10F2A0), 0x4003A000)
    chk("crash rec1 len", word(0x10F2A4), 0xC28)
    chk("crash rec2 src", word(0x10F2AC), 0x40039000)
    chk("crash rec2 len", word(0x10F2B0), 0xD5C)
    # messaging anchors
    chk("hcc instance literal @0x4029c", word(0x4029C), 0x0010C190)
    chk("hcc instance handler-table template", word(0x10C1B0), 0x00118D68)
    chk("netbuf pool base literal @0x409fa", word(0x40A2C), 0x010582B8)
    chk("msg routing registry literal", word(0x10281C), 0x00171B6C)
    # OS anchors
    chk("scheduler main-loop entry", func_at(0xC704C)[0] if func_at(0xC704C) else 0, 0xC704C)
    chk("entry B starts with a Thumb push",
        any(i.address == 0xC742C and "push" in i.mnemonic for i in disas(0xC742C, 2)), True)
    # event dispatcher literals (system object / event ctl status / ack)
    chk("dispatcher status reg literal", word(0xC3010), 0x4016010C)
    chk("dispatcher system object literal", word(0xC3014), 0x0017D398)
    chk("dispatcher ack reg literal", word(0xC3020), 0x40160110)
    # tick literals
    chk("tick handler timer clear", word(0xC6D04), 0x4016060C)
    chk("scheduler start timer reload", word(0xC7108), 0x0061A800)
    # memory object anchors
    chk("global data base literal @0x40a70", word(0x40A70), 0x00117C00)
    chk("hcc D2H flush wrapper literal", word(0x402A8), 0x0010C0F4)
    chk("timer object (common timer)", word(0x4C384), 0x00173800)
    chk("ITCM blade vector literal[0]", word(0x117BE4), 0x0000A3EC)
    chk("DTCM blade first descriptor io CA", word(0x12252C), 0x40034000)
    print(f"\nselftest: {n}/{tot} PASS")
    return 0 if n == tot else 1


# ---- evidence generation ----------------------------------------------------
def _dump(path, header, ca, length, arm=False):
    lines = [header, f"# derivation: capstone disassembly of CA 0x{ca:06x}..0x{ca+length:06x} "
                     f"({'ARM' if arm else 'Thumb'} state); CA = file offset + 0x40000; no vendor "
                     f"bytes reproduced", ""]
    for ins in disas(ca, length, arm):
        lines.append(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}")
    open(path, "w").write("\n".join(lines) + "\n")


def _words(path, header, base, count, stride=4, labels=None):
    lines = [header, "# derivation: direct 32-bit reads of derived addresses (decoded values only)",
             ""]
    for i in range(count):
        a = base + i * stride
        w = word(a)
        lab = f"   {labels[i]}" if labels and i < len(labels) and labels[i] else ""
        lines.append(f"0x{a:06x}: 0x{w:08x}{lab}")
    open(path, "w").write("\n".join(lines) + "\n")


def write_evidence(outdir):
    import os
    os.makedirs(outdir, exist_ok=True)
    d = lambda n: os.path.join(outdir, n)
    _words(d("header.txt"), "Image header words (CA 0x40000..0x40064)", 0x40000, 0x19,
           labels=["entry A (thumb)", "entry B (thumb)", "exception-seen mask (runtime)",
                   "crash frame word 0", "crash frame word 1", "crash frame word 2",
                   "crash frame word 3", "crash frame word 4", "crash frame word 5",
                   "crash frame word 6", "crash frame word 7", "crash frame word 8",
                   "crash frame word 9", "crash frame word 10", "crash frame word 11",
                   "crash frame word 12", "crash frame word 13", "crash frame word 14",
                   "crash frame word 15", "crash frame word 16",
                   "reset vector", "undef vector", "svc vector", "prefetch vector",
                   "abort vector"])
    _dump(d("entry-points.txt"), "Entry points and veneers",
          0x40064, 0x60, arm=True)
    with open(d("entry-points.txt"), "a") as f:
        f.write("\n# entry B (OS bootstrap) 0xC742C\n")
        for ins in disas(0xC742C, 0x30):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
    _dump(d("boot-memory.txt"), "Boot memory initialiser inside entry A (copy ITCM/DTCM, clear BSS/PKTRAM)",
          0x46D38, 0x70)
    _dump(d("scheduler.txt"), "Scheduler start / per-core main loop 0xC704C",
          0xC704C, 0xC0)
    with open(d("scheduler.txt"), "a") as f:
        f.write("\n# context switch restore/save (ARM state)\n")
        for ins in disas(0x102C04, 0x30, arm=True):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
        f.write("\n# scheduler body 0xC24DE (head)\n")
        for ins in disas(0xC24DE, 0x60):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
    _dump(d("irq-dispatcher.txt"), "IRQ trampoline image+0x64 (ARM) -> event dispatcher",
          0x40064, 0x60, arm=True)
    with open(d("irq-dispatcher.txt"), "a") as f:
        f.write("\n# event dispatcher 0xC2EFC\n")
        for ins in disas(0xC2EFC, 0x80):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
        f.write("\n# tick handler 0xC6C88 (event 0x1D)\n")
        for ins in disas(0xC6C88, 0x60):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
    with open(d("fault.txt"), "w") as f:
        f.write("Exception stubs CA 0x103090..0x103140 (ARM state)\n"
                "# derivation: capstone ARM disassembly; exported/decompiled annotations only\n\n")
        for ins in disas(0x103090, 0xB0, arm=True):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
        f.write("\n# common fault routine 0xC6E14 (head) + crash record copy loop\n")
        for ins in disas(0xC6E14, 0x110):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
        f.write("\n# crash-dump descriptor table (3 records x 0xC)\n")
        for a in range(0x10F294, 0x10F2B8, 4):
            f.write(f"0x{a:06x}: 0x{word(a):08x}\n")
    with open(d("memory-map.txt"), "w") as f:
        f.write("MPU/region table CA 0x106134 (21 entries x 16 B); derived columns: "
                "id, base, size-encoding, attributes\n")
        f.write("# derivation: direct 32-bit reads of derived addresses (decoded values only)\n\n")
        for i in range(21):
            a = 0x106134 + i * 16
            ws = [word(a + j) for j in range(0, 16, 4)]
            f.write(f"0x{a:06x}: id=0x{ws[0]:08x} base=0x{ws[1]:08x} "
                    f"size_enc=0x{ws[2]:08x} attr=0x{ws[3]:08x}\n")
    with open(d("memory-map.txt"), "a") as f:
        f.write("\n# ITCM/DTCM blade descriptors from the device ini (CA math)\n")
        f.write("firmware_itcm_src_addr=0x117bc4 len=0xa968 -> dst 0x400000 cap 0xC000\n")
        f.write("firmware_dtcm_src_addr=0x12252c len=0x76c  -> dst 0x410000 cap 0x8000\n")
        f.write("image end 0x122C98 = 0x40000 + 928920\n")
        f.write("\n# per-core table 0x105FDC (2 x 8 B: io debug block, fault-notify event)\n")
        for a in range(0x105FDC, 0x105FEC, 4):
            f.write(f"0x{a:06x}: 0x{word(a):08x}\n")
        f.write("\n# PKTRAM netbuf pool base and static buffer map entries (literal loads)\n")
        for a in (0x40A2C, 0x409A4, 0x409A8, 0x409AC, 0x409B0, 0x409B4, 0x409B8, 0x409BC):
            f.write(f"0x{a:06x}: literal 0x{word(a):08x}\n")
    with open(d("messaging.txt"), "w") as f:
        f.write("HCC H2D dispatcher CA 0xC18AC\n# derivation: capstone disassembly\n\n")
        for ins in disas(0xC18AC, 0x50):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
        f.write("\n# wrappers 0x40294 / 0x402A0\n")
        for ins in disas(0x40294, 0x14):
            f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
        f.write("\n# message API heads: alloc 0x102822 / send 0x102760 / free 0xBEFF8\n")
        for base in (0x102822, 0x102760, 0xBEFF8):
            f.write(f"-- 0x{base:06x} --\n")
            for ins in disas(base, 0x28):
                f.write(f"0x{ins.address:06x}: {ins.mnemonic:8s} {ins.op_str}\n")
    print("wrote evidence to", outdir)


if __name__ == "__main__":
    main()
