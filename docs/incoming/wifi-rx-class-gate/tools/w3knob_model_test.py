#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# w3knob_model_test.py - lane wifi-rx-class-gate (the W3 knob) device-free
# model + source-contract checks for patch 0004-w3-class-field.patch.
#
# Layers (all device-free; no kernel, no device, no firmware):
#   M1  the RMW model: rmw(v) = (v & ~0x1E00) | 0x0200 on the live bench
#       value 0x00004F2E -> 0x0000432E (class nibble 7 -> 1, fwd nibble 7
#       preserved), a 16-nibble sweep + random-pattern sweep of the
#       preserve/set semantics, the mask algebra, the BAR0 window arithmetic
#       (0x3b8000 + (0x400002cc - 0x40000000) == 0x3b82cc).
#   M2  the refuse-rule model: the store's gate ladder re-simulated over a
#       fake ctx (input gate -> windows gate -> once-per-load gate -> zero-
#       read gate -> mapping gate -> one write -> used latch -> after read):
#       every refuse path issues NO write and does not consume the
#       once-per-load latch; the success path writes exactly once, and the
#       after-view warning fires iff the read-back nibble != 1 (the bench's
#       /dev/mem write-view != read-view signature).
#   S   the source contract: the knob is a write-only sysfs attr in the
#       transport group, the constants and the compile-time asserts are in
#       the contract header / transport.c, the struct latch exists, the
#       write path is the driver's own hi5622_reg_write_ca (never /dev/mem),
#       the refuse gates precede the write in source order, no new module
#       parameter (68 stays), and the built module carries the witness
#       strings.
#
# Usage: w3knob_model_test.py <tree> <artifact> [control-artifact]
import os
import re
import subprocess
import sys

checks = 0
fails = 0


def check(cond, msg):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print("FAIL: " + msg)


def read(path):
    with open(path, "r", errors="replace") as fh:
        return fh.read()


# ---------------------------------------------------------------------------
# M1 - the RMW model (mirrors the C: w = (v & ~0x1E00) | 0x0200)
# ---------------------------------------------------------------------------
W3_MASK = 0x1E00
W3_VAL = 0x0200
W3_FWD_MASK = 0x001E
W3_SHIFT = 9
W3_FWD_SHIFT = 1


def rmw(v):
    return (v & ~W3_MASK) | W3_VAL


def nibble(v, shift):
    return (v >> shift) & 0xF


def model_m1():
    # the live bench values (2026-11-28 w3-test pass, box-state-w3b.txt)
    v = 0x00004F2E
    w = rmw(v)
    check(w == 0x0000432E,
          "rmw(0x%08x) == 0x0000432E (the corrected W3) - got 0x%08x" % (v, w))
    check(nibble(v, W3_SHIFT) == 7, "live class nibble (v>>9)&0xF == 7")
    check(nibble(v, W3_FWD_SHIFT) == 7, "live fwd nibble (v>>1)&0xF == 7")
    check(nibble(w, W3_SHIFT) == 1, "rmw class nibble == 1 (the mgmt pass)")
    check(nibble(w, W3_FWD_SHIFT) == 7, "rmw preserves the fwd nibble")
    check((w & ~0x1E00) == (v & ~0x1E00), "rmw touches only bits 9-12")

    # mask algebra (the compile-time asserts must stay true)
    check((W3_MASK & W3_FWD_MASK) == 0, "class mask and fwd mask are disjoint")
    check((W3_VAL & ~W3_MASK) == 0, "class value lies inside the class mask")
    check((W3_MASK & W3_VAL) == W3_VAL, "class value bit is inside the mask")

    # sweep: every input class nibble 0..15 -> output nibble exactly 1,
    # bits 1-4 and every bit outside 9-12 preserved
    import random
    rng = random.Random(0x5622)
    for nib in range(16):
        for _ in range(40):
            lo = rng.getrandbits(9)          # bits 0-8 (incl. fwd 1-4)
            hi = rng.getrandbits(20) << 13   # bits 13-31
            v = lo | (nib << 9) | hi
            w = rmw(v)
            check(nibble(w, W3_SHIFT) == 1,
                  "sweep: input nibble %u -> output nibble 1" % nib)
            check((w & 0x1FF) == (v & 0x1FF),
                  "sweep: bits 0-8 preserved (incl. fwd bits 1-4)")
            check((w & 0xFFFFE000) == (v & 0xFFFFE000),
                  "sweep: bits 13-31 preserved")

    # window arithmetic: device-IO CA -> BAR0 (the build-time assert value)
    bar0 = 0x3B8000 + (0x400002CC - 0x40000000)
    check(bar0 == 0x3B82CC, "BAR0 window arithmetic: 0x3b82cc")


# ---------------------------------------------------------------------------
# M2 - the refuse-rule model (mirrors w3_class_field_store's gate ladder)
# ---------------------------------------------------------------------------
class FakeCtx:
    def __init__(self, windows=True, used=False, read_val=0x00004F2E,
                 mapped=True, sticky=True):
        self.windows = windows
        self.used = used
        self.read_val = read_val
        self.mapped = mapped
        self.sticky = sticky    # True: the device takes the write
        self.writes = []


def w3_store(ctx, buf):
    """Mirror of transport.c w3_class_field_store; returns (ret, warn)."""
    # input gate: only the single token "1" (sysfs_streq semantics)
    if buf.strip() != "1" or "\n" in buf.strip():
        return (-22, False)        # -EINVAL
    if not ctx.windows:
        return (-5, False)         # -EIO
    if ctx.used:
        return (-16, False)        # -EBUSY
    v = ctx.read_val
    if not v:
        return (-5, False)         # -EIO (zero read view)
    if not ctx.mapped:
        return (-5, False)         # -EIO (CA not host-visible)
    w = rmw(v)
    ctx.writes.append(w)
    ctx.used = True
    if ctx.sticky:
        ctx.read_val = w           # the device took the driver's write
    after = ctx.read_val            # the driver's own read view
    warn = nibble(after, W3_SHIFT) != 1
    return (len(buf), warn)


def model_m2():
    # a. bad inputs refuse before anything else, no write, no latch
    for bad in ("", "0", "2", "3", "10", "1x", "yes", "1 1"):
        ctx = FakeCtx()
        ret, warn = w3_store(ctx, bad)
        check(ret == -22 and not ctx.writes and not ctx.used,
              "input %r refused -EINVAL, no write, latch untouched" % bad)
    # b. the sysfs grammar: "1\n" is the single token 1
    ctx = FakeCtx()
    ret, warn = w3_store(ctx, "1\n")
    check(ret == 2 and len(ctx.writes) == 1 and ctx.used,
          "'echo 1' (buf=1\\n) is accepted and fires exactly once")
    # c. windows gate
    ctx = FakeCtx(windows=False)
    ret, warn = w3_store(ctx, "1")
    check(ret == -5 and not ctx.writes and not ctx.used,
          "windows=0 refused -EIO, no write")
    # d. once-per-load gate
    ctx = FakeCtx(used=True)
    ret, warn = w3_store(ctx, "1")
    check(ret == -16 and not ctx.writes, "second fire refused -EBUSY")
    # e. zero read-view gate
    ctx = FakeCtx(read_val=0)
    ret, warn = w3_store(ctx, "1")
    check(ret == -5 and not ctx.writes and not ctx.used,
          "zero read view refused -EIO, no write, latch untouched")
    # f. mapping gate
    ctx = FakeCtx(mapped=False)
    ret, warn = w3_store(ctx, "1")
    check(ret == -5 and not ctx.writes and not ctx.used,
          "unmapped CA refused -EIO, no write")
    # g. success on the live bench values; after-view lands -> no warning
    ctx = FakeCtx(read_val=0x00004F2E)
    ret, warn = w3_store(ctx, "1")
    check(ret == 1 and ctx.writes == [0x0000432E] and ctx.used,
          "success writes exactly the corrected W3 0x0000432E and latches")
    check(not warn, "after nibble 1 -> no warning suffix")
    # h. the bench's failed-write signature: a stubborn register (the
    #    write does not land - /dev/mem's write-view != read-view) -> warn
    ctx = FakeCtx(read_val=0x00004F2E, sticky=False)
    _, warn = w3_store(ctx, "1")
    check(warn, "after nibble != 1 -> the write-view != read-view warning")
    # i. only the once-latch distinguishes; a refused retry never re-writes
    ctx = FakeCtx(read_val=0x00004F2E)
    w3_store(ctx, "1")
    n = len(ctx.writes)
    ret, _ = w3_store(ctx, "1")
    check(ret == -16 and len(ctx.writes) == n,
          "after the fire every re-fire refuses with no new write")


# ---------------------------------------------------------------------------
# S - the source contract (the knob in the tree, the module witness strings)
# ---------------------------------------------------------------------------
def model_source(tree, art, ctrl):
    tr = read(os.path.join(tree, "transport.c"))
    ch = read(os.path.join(tree, "hi5622_contract.h"))
    dh = read(os.path.join(tree, "hi5622_driver.h"))

    # the knob exists and is write-only in the transport group
    check("DEVICE_ATTR_WO(w3_class_field)" in tr, "knob is a write-only attr")
    check("&dev_attr_w3_class_field.attr," in tr, "knob in the transport group")
    check("#include <linux/sysfs.h>" in tr, "sysfs_streq include present")

    # the constants (parsed from the header, not retyped)
    m = re.search(r"#define HI5622_CA_W3_CLASS_FIELD\s+(0x[0-9a-fA-F]+)u", ch)
    check(m and int(m.group(1), 16) == 0x400002CC,
          "contract: CA_W3_CLASS_FIELD == 0x400002cc")
    m = re.search(r"#define HI5622_W3_CLASS_MASK\s+(0x[0-9a-fA-F]+)u", ch)
    check(m and int(m.group(1), 16) == 0x1E00, "contract: CLASS_MASK 0x1e00")
    m = re.search(r"#define HI5622_W3_CLASS_VAL\s+(0x[0-9a-fA-F]+)u", ch)
    check(m and int(m.group(1), 16) == 0x0200, "contract: CLASS_VAL 0x0200")
    m = re.search(r"#define HI5622_W3_FWD_MASK\s+(0x[0-9a-fA-F]+)u", ch)
    check(m and int(m.group(1), 16) == 0x1E, "contract: FWD_MASK 0x1e")
    m = re.search(r"#define HI5622_W3_CLASS_SHIFT\s+(\d+)", ch)
    check(m and int(m.group(1)) == 9, "contract: CLASS_SHIFT 9")
    m = re.search(r"#define HI5622_W3_FWD_SHIFT\s+(\d+)", ch)
    check(m and int(m.group(1)) == 1, "contract: FWD_SHIFT 1")

    # the compile-time asserts
    for s in ("!= 0x3b82ccu", "== HI5622_CA_NEVER_WRITE)",
              "HI5622_W3_CLASS_MASK & HI5622_W3_FWD_MASK",
              "(HI5622_W3_CLASS_VAL & ~HI5622_W3_CLASS_MASK) != 0",
              "& HI5622_W3_CLASS_VAL) !="):
        check(s in tr, "BUILD_BUG_ON family present: " + s[:40])

    # the struct latch
    check("bool\t\t\tw3_class_field_used;" in dh or
          re.search(r"bool\s+w3_class_field_used;", dh),
          "driver.h: the once-per-load latch exists")

    # the gate ladder order: every refuse precedes the write (searched
    # within the store body only - the shared helpers repeat some words)
    store = tr[tr.find("w3_class_field_store"):
               tr.find("DEVICE_ATTR_WO(w3_class_field)")]
    order = [store.find(x) for x in (
        "input '%.8s' is not the single token 1",
        "windows are not programmed yet",
        "already fired once this load",
        "is 0x00000000 (window anomaly",
        "REFUSED - CA 0x%08x is not host-visible",
        "rmw=0x%08x written to device-IO")]
    check(all(o >= 0 for o in order), "all gate strings present in the store")
    check(order == sorted(order), "refuse gates precede the write in source")

    # the write path is the driver's own, called exactly once in the store
    store = tr[tr.find("w3_class_field_store"):tr.find("DEVICE_ATTR_WO(w3_class_field)")]
    check(store.count("hi5622_reg_write_ca") == 1,
          "the store issues exactly ONE driver window write")
    check("never /dev/mem" in tr, "the write path is documented never-/dev/mem")
    check(store.count("hi5622_reg_read_ca") == 2,
          "the store uses the driver read path for before AND after")

    # module identity: 68 params (no new parameter), the witness strings
    ko = os.path.join(art, "hi5622_wifi.ko")
    if os.path.isfile(ko):
        out = subprocess.run(["modinfo", "-p", ko], capture_output=True,
                             text=True)
        parms = [l for l in out.stdout.splitlines() if l.strip()]
        check(len(parms) == 68, "module has 68 params (no new parameter)")
        vm = subprocess.run(["modinfo", "-F", "vermagic", ko],
                            capture_output=True, text=True)
        check("6.18.60" in vm.stdout and "ARMv7 p2v8" in vm.stdout,
              "vermagic 6.18.60 SMP mod_unload ARMv7 p2v8")
        st = subprocess.run(["strings", "-a", ko], capture_output=True,
                            text=True).stdout
        for s in ("W3-CLASS-FIELD: before=",
                  "W3-CLASS-FIELD: REFUSED - input '%.8s' is not the single token 1",
                  "W3-CLASS-FIELD: REFUSED - the endpoint iATU windows are not",
                  "W3-CLASS-FIELD: REFUSED - the knob already fired once",
                  "W3-CLASS-FIELD: REFUSED - the device-IO read view",
                  "W3-CLASS-FIELD: REFUSED - CA 0x%08x is not host-visible",
                  "w3_class_field"):
            check(s in st, "module witness string: " + s[:48] + "...")
        if ctrl and os.path.isfile(os.path.join(ctrl, "hi5622_wifi.ko")):
            def plist(p):
                out = subprocess.run(["modinfo", "-p", p],
                                     capture_output=True, text=True)
                return sorted(l.split(":")[0] for l in
                              out.stdout.splitlines() if l.strip())
            check(plist(ko) == plist(os.path.join(ctrl, "hi5622_wifi.ko")),
                  "parameter SET identical to the beaconfix3 control")
    else:
        check(False, "built module %s absent" % ko)


def main():
    tree = sys.argv[1] if len(sys.argv) > 1 else "/tmp/w3knob-build"
    art = sys.argv[2] if len(sys.argv) > 2 else "/tmp/w3knob-art"
    ctrl = sys.argv[3] if len(sys.argv) > 3 else "/tmp/beaconfix3-control-art"
    model_m1()
    model_m2()
    model_source(tree, art, ctrl)
    print("w3knob_model_test: %d checks, %d failures" % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
