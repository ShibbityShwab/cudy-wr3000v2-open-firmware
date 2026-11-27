#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# beaconfix3_source_test.py - lane wifi-beacon-fix-0065 source-contract checks
# for the 0003 patch (the intervalstore2 read-address correction: G15c/G19c
# on firmware-CPU 0x15F328, VAP evidence-only), ON TOP of the adapted
# fireprep/beaconfix/beaconfix2 suite layers.
#
# Asserts on the beaconfix3 tree: the 0003 base is the pinned beaconfix2
# (0002-applied) state; the G15c interval gate polls u32[band+0xDB8] at CPU
# 0x15F328 (the worker 0x8558D's fire-proven store) and gates on it ALONE;
# VAP+0x10 and the VAP pointer are printed as EVIDENCE ONLY and never enter a
# gate decision; the G15c self-heal re-stage re-reads the same 0x15F328
# word; G19c post-read gates on band+0xDB8 only; G18/G16/G17/single-post/
# the 0x0006 plan step stay unchanged; the helper's range check accepts
# 0x15F328 (no range fix needed - documented); no new module parameter (68
# stays, set identical to the beaconfix2 control); the TABLES T8 offsets and
# the F7 address arithmetic are pinned.  Device-free, read-only source
# analysis.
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


def sha256_file(path):
    out = subprocess.run(["sha256sum", path], capture_output=True, text=True)
    return out.stdout.split()[0] if out.returncode == 0 else ""


def main():
    tree = sys.argv[1] if len(sys.argv) > 1 else "/tmp/beaconfix3-build"
    art = sys.argv[2] if len(sys.argv) > 2 else "/tmp/beaconfix3-art"
    ctrl = sys.argv[3] if len(sys.argv) > 3 else "/tmp/beaconfix3-control-art"

    scan = read(os.path.join(tree, "hi5622_scan.c"))
    logic_c = read(os.path.join(tree, "hi5622_scan_logic.c"))
    logic_h = read(os.path.join(tree, "hi5622_scan_logic.h"))
    vsg_c = read(os.path.join(tree, "hi5622_vap_start_g0.c"))
    vsg_h = read(os.path.join(tree, "hi5622_vap_start_g0.h"))
    driver_h = read(os.path.join(tree, "hi5622_driver.h"))
    contract_h = read(os.path.join(tree, "hi5622_contract.h"))

    # --- the 0003 base: the pinned beaconfix (0001) + beaconfix2 (0002) -----
    base = "/tmp/beaconfix-tree"
    base_pins = {
        "hi5622_scan.c":
            "635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415",
        "hi5622_vap_start_g0.c":
            "d6a670ce7a64cdcb79d227969b830cc63aa149c5bc82d4b74168c7141abf2163",
        "hi5622_vap_start_g0.h":
            "83961f4f4ba764ecea3479ddc19cda9fe0efdb9187335d852be6d5da2b3a580b",
    }
    if os.path.isdir(base):
        for name, sha in base_pins.items():
            got = sha256_file(os.path.join(base, name))
            check(got == sha, "0003 base %s == the beaconfix (0001) pin" % name)
    else:
        check(False, "0003 base tree %s absent" % base)
    base2 = "/tmp/beaconfix2-build"
    base2_pins = {
        "hi5622_scan.c":
            "2aacb6f33c4d919db1f0bb41968c066810d1983428ccdced7ca21428b5ae2bf1",
        "hi5622_vap_start_g0.c":
            "92b3efd5600dab7fb5e57a2dc31feacb8b0c52c5fdc9a9da8455bbb3feb0df01",
        "hi5622_vap_start_g0.h":
            "0339e7342342e28a7a3753d9d20bf982e6866b2c185580d3de317d254fd12dc6",
    }
    if os.path.isdir(base2):
        for name, sha in base2_pins.items():
            got = sha256_file(os.path.join(base2, name))
            check(got == sha, "0003 base %s == the beaconfix2 (0002) pin" % name)
    else:
        check(False, "0003 base tree %s absent" % base2)

    # --- no new module parameter (68 stays; set identical to the control) ---
    check(scan.count("module_param_named(") == 23,
          "no new module_param in scan.c (%d == 23)"
          % scan.count("module_param_named("))
    for f in (vsg_c, vsg_h, logic_c, logic_h):
        check("module_param" not in f, "no module_param in the model files")

    # --- G18: unchanged by 0003 (between the AP config phase and G15c) ------
    i_apcfg_phase = scan.find("hi5622_scan_post_ap_seq_frames(c, ops, p, wire, 0u,")
    i_g18 = scan.find("hi5622_scan_g18_gate(c->ctx, wdev_dev)")
    i_g15c = scan.find("hi5622_scan_g15c_gate(c->ctx, wdev_dev, wire, p,")
    i_probe = scan.find("hi5622_scan_vap_start_g0_probe(c->ctx")
    check(-1 not in (i_apcfg_phase, i_g18, i_g15c, i_probe),
          "G18/G15c markers present")
    check(i_apcfg_phase < i_g18 < i_g15c < i_probe,
          "G18 sits between the AP config phase and the G15c gate, which "
          "precedes the 0x0065 probe")
    check("ap_cfg staged - G18 wait: D2H resp id=0x%04x seen after %u ms "
          "(out0=0x%08x)" in scan, "G18 seen line survives 0003")
    check("ap_cfg staged - G18 timeout after %u ms (out0=0x%08x)" in scan,
          "G18 timeout line survives 0003")
    check("hi5622_d2h_poll(ctx, rd, false)" in scan,
          "G18 still polls the existing direct D2H reader")
    check("readl(ctx->bar0 + hi5622_io_bar0(HI5622_CA_H2D_PENDING))" in scan,
          "G18 still reads the existing H2D pending mailbox word (out0)")

    # --- G15c: the corrected gate reads band+0xDB8 @ CPU 0x15F328 -----------
    check("static int hi5622_scan_g15c_gate(" in scan,
          "the corrected gate is named G15c")
    check("hi5622_scan_band_db8_read(ctx, mctx)" in scan,
          "the G15c poll reads through the band+0xDB8 helper")
    check("static u32 hi5622_scan_band_db8_read(" in scan,
          "the band+0xDB8 helper exists in the scan layer")
    check("HI5622_VAP_START_G0_MCTX_BAND_OBJ_OFF" in scan and
          "HI5622_VAP_START_G0_BANDOBJ_DB8_OFF" in scan,
          "the gate word resolves mctx+0x4B8 -> bandobj -> +0xDB8 = CPU "
          "0x15F328")
    check("ap_cfg staged - G15c poll: band+0xdb8=0x%08x == beacon_interval "
          "%u (CPU 0x%x) after %u ms (G15c pass" in scan,
          "G15c pass line prints the gate name + band value + CPU + time")
    check("G15c poll miss (band+0xdb8=0x%08x) - posting the vendor 0x0006 "
          "interval re-stage (body=%u) once; G15c re-poll next" in scan,
          "G15c miss line prints the value + the ONE re-stage")
    check("REFUSED (-EIO): G15c poll - band+0xdb8 = 0x%08x != beacon_interval "
          "%u after %u ms" in scan,
          "G15c refuse line prints the gate name + values (fail-closed)")
    check("hi5622_vap_start_g0_g15_check(db8, p->beacon_interval)" in scan,
          "the G15c decision feeds the band word into the pure check")
    check("hi5622_scan_post_bcn_interval(ctx, dev, wire, p)" in scan,
          "the G15c repair re-uses the G19c 0x0006 post (one frame, one "
          "path)")
    # the gate no longer dereferences the VAP record for a decision
    i_bandf = scan.find("static u32 hi5622_scan_band_db8_read(")
    i_evidencef = scan.find("static void hi5622_scan_vap_evidence(")
    i_g15cf = scan.find("static int hi5622_scan_g15c_gate(")
    i_nextf = scan.find("static void hi5622_scan_vap_start_g0_post_probe(")
    check(-1 not in (i_bandf, i_evidencef, i_g15cf, i_nextf) and
          i_bandf < i_evidencef < i_g15cf < i_nextf,
          "the read helpers sit before the G15c gate in the scan layer")
    g15c_body = scan[i_g15cf:i_nextf]
    check("vap + HI5622_VAP_START_G0_MCTX_VAP_P10_OFF" not in g15c_body,
          "the G15c gate body never dereferences VAP+0x10 itself")
    check("HI5622_VAP_START_G0_G15_POLL_MS" in g15c_body,
          "the G15c re-poll uses the same bounded poll stride")
    check("hi5622_scan_band_db8_read(ctx, mctx)" in g15c_body,
          "the G15c poll loop reads the band word through the helper")

    # --- the evidence-only VAP read (never a gate) --------------------------
    check("static void hi5622_scan_vap_evidence(" in scan,
          "the VAP evidence helper exists")
    check("HI5622_VAP_START_G0_MCTX_VAP_OFF" in scan and
          "HI5622_VAP_START_G0_MCTX_VAP_P10_OFF" in scan,
          "the evidence helper reads u32[mctx+0x190] (bench CPU 0x1198E8) "
          "and u32[VAP+0x10]")
    for s in ("VAP ptr=0x%08x VAP+0x10=0x%08x (evidence-only - the VAP "
              "record 0x0101xxxx is outside the host firmware-RAM window)",
              "VAP ptr=0x%08x VAP+0x10=0x%08x evidence-only"):
        check(s in scan, "the VAP evidence line prints ptr + word: %s" % s[:30])
    check("NEVER a gate" in scan and "EVIDENCE ONLY" in scan,
          "the evidence-only property is documented at the helper")
    check(scan.count("hi5622_scan_vap_evidence(ctx, mctx, &vap, &p10)") >= 3,
          "the VAP evidence read runs at the G15c pass/miss and the G19c "
          "post-read")
    check("0x1198E8" in scan, "the evidence comment names the bench CPU "
          "0x1198E8")
    check("0x01010F18" in scan, "the evidence comment names the stable VAP "
          "pointer 0x01010F18")
    check("0xFFFFFFFF" in scan, "the evidence comment documents the expected "
          "unmapped-read artifact")

    # --- G19c: the post-read gates on band+0xDB8 ONLY -----------------------
    check("frame 'bcn_interval' posted (%zu B, g0 id1 key 0x0006, body {%u})"
          in scan, "G19c post line prints the frame size + key + body")
    check("re-stages band+0xDB8 (and VAP+0x10) on every AP ctx" in scan,
          "G19c post line names both worker stores")
    check("bcn_interval post: band+0xdb8=0x%08x (gate, expect %u) "
          "VAP+0x10=0x%08x (evidence-only) VAP ptr=0x%08x" in scan,
          "G19c post-read line: band word gates, VAP evidence-only")
    check("REFUSED (%d): G19c post-read - band+0xdb8=0x%08x != "
          "beacon_interval %u" in scan,
          "G19c post-read refusal prints the band word and fails closed")
    check("hi5622_vap_start_g0_g19c_check(db8, p->beacon_interval)" in scan,
          "the G19c decision feeds ONLY the band word into the pure check")
    check("bcn_interval post: band+0xdb8=0x%08x VAP+0x10=0x%08x (expect "
          "%u/%u)" not in scan,
          "the pre-correction VAP-gating post-read line is gone")
    check("g19_check(db8, p10" not in scan,
          "the pre-correction 3-word check call is gone")
    check('hi5622_frame_post(ctx, wire, len, "bcn_interval", NULL)' in scan,
          "the 0x0006 still goes through hi5622_frame_post (the only wire "
          "path)")
    check("hi5622_vap_start_g0_bcn_interval_build(wire," in scan,
          "the scan layer still builds the 0x0006 with the pure builder")
    check("if (!bcn_restaged)" in scan,
          "the regular G19c step is skipped when the repair already posted "
          "the 0x0006 (exactly one per boot)")

    # --- the plan keeps the bcn_interval step between ap_cfg and 0x0065 ----
    i_step_cfg = logic_c.find("out[n++] = HI5622_BEACON_STEP_AP_CFG;")
    i_step_bcn = logic_c.find("out[n++] = HI5622_BEACON_STEP_BCN_INTERVAL;")
    i_step_g0 = logic_c.find("out[n++] = HI5622_BEACON_STEP_VAP_START_G0;")
    check(-1 not in (i_step_cfg, i_step_bcn, i_step_g0),
          "plan emit markers present")
    check(i_step_cfg < i_step_bcn < i_step_g0,
          "plan order: ap_cfg -> bcn_interval -> vap_start_g0 (unchanged)")
    check("HI5622_BEACON_STEP_BCN_INTERVAL = 10" in logic_h and
          "HI5622_BEACON_STEP_MAX = 11" in logic_h,
          "the plan enum keeps BCN_INTERVAL = 10 / MAX = 11")

    # --- the fix constants equal the intervalstore TABLES + F7 --------------
    for ph, val in (("HI5622_VAP_START_G0_D2H_RESP_ID_0127\t0x0152u",
                     "G18 response id 0x0152 (TABLES T1)"),
                    ("HI5622_VAP_START_G0_KEY_BCN_INTERVAL\t0x0006u",
                     "G19 key 0x0006 (TABLES T1 row 48)"),
                    ("HI5622_VAP_START_G0_BCN_INTERVAL_BODY_LEN 4u",
                     "G19 body length 4"),
                    ("HI5622_VAP_START_G0_BCN_INTERVAL_WIRE_LEN 32u",
                     "G19 wire length 32 (pad-inclusive family rule)"),
                    ("HI5622_VAP_START_G0_BCN_INTERVAL_TOTAL_FIELD 0x0020u",
                     "G19 total field 0x0020"),
                    ("HI5622_VAP_START_G0_BANDOBJ_DB8_OFF\t0x0db8u",
                     "G19 band mirror +0xDB8 (TABLES T8)"),
                    ("HI5622_VAP_START_G0_BANDOBJ_DB8_CPU\t0x15f328u",
                     "F7 gate word CPU 0x15F328"),
                    ("HI5622_VAP_START_G0_VAP_RECORD_CPU\t0x01010f18u",
                     "F7 VAP record CPU 0x01010F18")):
        check(ph in vsg_h, "offset/constant %s" % val)
    check("0x15E570 + 0x0DB8 = 0x15F328" in vsg_h,
          "the header documents the 0x15E570 + 0xDB8 = 0x15F328 arithmetic")
    check("0x8558D" in vsg_c, "the model documents the 0x0006 worker")
    check("0x5F450" in vsg_c and "0x0242" in vsg_c,
          "the model keeps the G15 consumers documented")

    # --- the helper's range check ACCEPTS 0x15F328 (no fix needed) ----------
    check("cpu > (HI5622_FW_RAM_CPU_HI - HI5622_FW_RAM_CPU_LO)" in driver_h,
          "the helper range check is cpu <= HI - LO in hi5622_fw_ram_bar0")
    m_lo = re.search(r"#define HI5622_FW_RAM_CPU_LO\s+0x([0-9a-fA-F]+)u",
                     contract_h)
    m_hi = re.search(r"#define HI5622_FW_RAM_CPU_HI\s+0x([0-9a-fA-F]+)u",
                      contract_h)
    check(m_lo is not None and m_hi is not None,
          "the CPU range constants exist in hi5622_contract.h")
    if m_lo and m_hi:
        lo = int(m_lo.group(1), 16)
        hi = int(m_hi.group(1), 16)
        check(0x15f328 <= hi - lo,
              "0x15F328 <= HI - LO = 0x%x (the range check accepts the gate "
              "word - no range fix needed)" % (hi - lo))
        check(0x01010f28 <= hi - lo,
              "0x01010F28 <= HI - LO = 0x%x (the stale acceptance that made "
              "the old read hit the dead zone - documented, the gate no "
              "longer reads there)" % (hi - lo))
    check("0x16C8F28" in vsg_h or "0x16C8F28" in scan,
          "the dead-zone BAR0 offset 0x16C8F28 is documented")

    # --- the pure model implementations --------------------------------------
    check("return id == HI5622_VAP_START_G0_D2H_RESP_ID_0127;" in vsg_c,
          "G18 predicate compares to the 0x0152 constant")
    check("int hi5622_vap_start_g0_g19c_check(u32 band_db8, u16 "
          "beacon_interval)" in vsg_c,
          "G19c check takes ONLY the band word + interval")
    check("if (band_db8 == (u32)beacon_interval)\n\t\treturn 0;" in vsg_c,
          "G19c check passes on the band word alone")
    check("g19_check" not in vsg_h and "g19_check" not in vsg_c,
          "the pre-correction 3-word G19 check is gone from the model")
    check("first_db8 == (u32)beacon_interval" in vsg_c and
          "repoll_db8 == (u32)beacon_interval" in vsg_c,
          "G15c repair check accepts a direct pass or a repaired re-poll on "
          "the band word")
    check("return -EIO;" in vsg_c, "the model refuses with -EIO")

    # --- the beaconfix (0001) + beaconfix2 contract survives -----------------
    for s in ("trailing ap_vap_start SKIPPED (vap_start_g0 already posted the "
              "0x0065 - single-post",
              "vap_start_g0 G16 post: perlink=0x%08x b6b8=0x%08x b6c0=0x%08x "
              "b6c4=%u b6c6=%u",
              "vap_start_g0 G17: p4a0=0x%08x p49c=0x%08x p4a6=%u p4f7=%u",
              "AP config posted BEFORE the 0x0065 VAP start / 0x0242 band "
              "start (R5)"):
        check(s in scan, "0001 witness survives: " + s[:44] + "...")

    # --- the built module: 68 params, witness strings inside the .ko --------
    ko = os.path.join(art, "hi5622_wifi.ko")
    if os.path.isfile(ko):
        out = subprocess.run(["modinfo", "-p", ko], capture_output=True,
                             text=True).stdout
        check(out.count(":") == 68,
              "module parameter count = 68 (no new param); got %d"
              % out.count(":"))
        # parameter-set equality vs the beaconfix2 control (99b6677a)
        a = subprocess.run(["modinfo", "-p", ko], capture_output=True,
                           text=True).stdout
        b = subprocess.run(["modinfo", "-p",
                            os.path.join(ctrl, "hi5622_wifi.ko")],
                           capture_output=True, text=True).stdout
        sa = sorted(x.split(":")[0] for x in a.splitlines() if x)
        sb = sorted(x.split(":")[0] for x in b.splitlines() if x)
        check(sa == sb,
              "parameter set == the beaconfix2 control (no new param)")
        strings = subprocess.run(["strings", "-a", ko], capture_output=True,
                                 text=True).stdout
        for w in ("ap_cfg staged - G15c poll: band+0xdb8=0x%08x == "
                  "beacon_interval %u (CPU 0x%x) after %u ms (G15c pass",
                  "G15c poll miss (band+0xdb8=0x%08x) - posting the vendor "
                  "0x0006 interval re-stage (body=%u) once; G15c re-poll "
                  "next",
                  "REFUSED (-EIO): G15c poll - band+0xdb8 = 0x%08x != "
                  "beacon_interval %u after %u ms",
                  "VAP ptr=0x%08x VAP+0x10=0x%08x (evidence-only - the VAP "
                  "record 0x0101xxxx is outside the host firmware-RAM "
                  "window)",
                  "bcn_interval post: band+0xdb8=0x%08x (gate, expect %u) "
                  "VAP+0x10=0x%08x (evidence-only) VAP ptr=0x%08x",
                  "REFUSED (%d): G19c post-read - band+0xdb8=0x%08x != "
                  "beacon_interval %u",
                  "frame 'bcn_interval' posted (%zu B, g0 id1 key 0x0006, "
                  "body {%u})"):
            check(w in strings, "module witness string: " + w[:48] + "...")
    else:
        check(False, "built module %s absent" % ko)

    print("beaconfix3_source_test: %d checks, %d failures" % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
