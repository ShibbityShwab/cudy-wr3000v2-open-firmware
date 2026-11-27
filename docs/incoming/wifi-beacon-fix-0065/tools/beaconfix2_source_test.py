#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# beaconfix2_source_test.py - lane wifi-beacon-fix-0065 source-contract checks
# for the 0002 patch (the wifi-0127-interval-store fix: G18 / G19 / the G15
# self-heal), ON TOP of the adapted fireprep/beaconfix suite layers.
#
# Asserts on the beaconfix2 tree: the 0002 base is the pinned beaconfix state
# (the 0001 patch applied to the R5-merged tree); the G18 wait-for-ack gate
# sits between the AP config phase and the G15 gate and uses the driver's
# existing direct D2H reader + mailbox read (no new firmware reads); G19
# posts the vendor's key-0x0006 frame after ap_cfg / before the 0x0065 with
# a fail-closed post-read; the G15 gate is the bounded self-healing verifier
# (miss -> ONE 0x0006 re-stage -> re-poll -> -EIO); the plan gains the
# bcn_interval step between ap_cfg and vap_start_g0; every gate prints its
# name AND the values; no new module parameter (68 stays, set identical to
# the beaconfix control); the TABLES T8 offsets and the frame geometry are
# pinned.  Device-free, read-only source analysis.
import os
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
    tree = sys.argv[1] if len(sys.argv) > 1 else "/tmp/beaconfix2-build"
    art = sys.argv[2] if len(sys.argv) > 2 else "/tmp/beaconfix2-art"
    ctrl = sys.argv[3] if len(sys.argv) > 3 else "/tmp/beaconfix2-control-art"

    scan = read(os.path.join(tree, "hi5622_scan.c"))
    logic_c = read(os.path.join(tree, "hi5622_scan_logic.c"))
    logic_h = read(os.path.join(tree, "hi5622_scan_logic.h"))
    vsg_c = read(os.path.join(tree, "hi5622_vap_start_g0.c"))
    vsg_h = read(os.path.join(tree, "hi5622_vap_start_g0.h"))

    # --- the 0002 base: the pinned beaconfix (0001) state -------------------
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
            check(got == sha, "0002 base %s == the beaconfix (0001) pin" % name)
    else:
        check(False, "0002 base tree %s absent" % base)

    # --- no new module parameter (68 stays; set identical to the control) ---
    check(scan.count("module_param_named(") == 23,
          "no new module_param in scan.c (%d == 23)"
          % scan.count("module_param_named("))
    for f in (vsg_c, vsg_h, logic_c, logic_h):
        check("module_param" not in f, "no module_param in the model files")

    # --- G18: after the AP config phase, before the G15 gate ---------------
    i_apcfg_phase = scan.find("hi5622_scan_post_ap_seq_frames(c, ops, p, wire, 0u,")
    i_g18 = scan.find("hi5622_scan_g18_gate(c->ctx, wdev_dev)")
    i_g15 = scan.find("hi5622_scan_g15_gate(c->ctx, wdev_dev, wire, p,")
    i_probe = scan.find("hi5622_scan_vap_start_g0_probe(c->ctx")
    check(-1 not in (i_apcfg_phase, i_g18, i_g15, i_probe),
          "G18/G15 markers present")
    check(i_apcfg_phase < i_g18 < i_g15 < i_probe,
          "G18 sits between the AP config phase and the G15 gate, which "
          "precedes the 0x0065 probe")
    check("ap_cfg staged - G18 wait: D2H resp id=0x%04x seen after %u ms "
          "(out0=0x%08x) - the 0x0127 chain settled; G15 poll next" in scan,
          "G18 seen line prints the gate name + id + time + out0")
    check("ap_cfg staged - G18 timeout after %u ms (out0=0x%08x); G15 poll "
          "next" in scan, "G18 timeout line prints the mailbox state")
    check("HI5622_VAP_START_G0_WAIT_MS" in scan and "hi5622_scan_g18_gate"
          in scan, "G18 is bounded by the 300 ms constant")
    check("hi5622_d2h_poll(ctx, rd, false)" in scan,
          "G18 polls the driver's existing direct D2H reader (no new "
          "firmware reads)")
    check("hi5622_scan_d2h_id_count(rd," in scan,
          "G18 compares the direct reader's seen catalogue counts")
    check("readl(ctx->bar0 + hi5622_io_bar0(HI5622_CA_H2D_PENDING))" in scan,
          "G18 reads the existing H2D pending mailbox word (out0)")

    # --- G15 self-heal: the bounded one-shot repair --------------------------
    check("G15 poll miss (VAP+0x10=0x%08x) - posting the vendor 0x0006 "
          "interval re-stage (body=%u) once; G15 re-poll next" in scan,
          "G15 miss line prints the value + the ONE re-stage")
    check("ap_cfg staged - G15 poll: VAP+0x10 = 0x%08x == beacon_interval %u "
          "after %u ms" in scan,
          "G15 pass line unchanged (prints gate name + values)")
    check("G15 poll - VAP+0x10 = 0x%08x != beacon_interval %u after %u ms"
          in scan, "G15 refuse line unchanged (prints gate name + values)")
    check("hi5622_scan_post_bcn_interval(ctx, dev, wire, p)" in scan,
          "the G15 repair re-uses the G19 0x0006 post (one frame, one path)")
    i_g15f = scan.find("static int hi5622_scan_g15_gate(")
    i_g18f = scan.find("static void hi5622_scan_g18_gate(")
    i_postf = scan.find("static int hi5622_scan_post_bcn_interval(")
    check(-1 not in (i_g15f, i_g18f, i_postf) and i_g18f < i_postf < i_g15f,
          "the gate helpers live in the scan kernel layer")
    check("if (!bcn_restaged)" in scan,
          "the regular G19 step is skipped when the repair already posted "
          "the 0x0006 (exactly one per boot)")
    check("HI5622_VAP_START_G0_G15_POLL_MS" in scan,
          "the G15 re-poll uses the same bounded poll stride")

    # --- G19: the vendor's 0x0006 at the vendor's position -------------------
    check("frame 'bcn_interval' posted (%zu B, g0 id1 key 0x0006, body {%u})"
          in scan, "G19 post line prints the frame size + key + body")
    check("the vendor's interval message re-stages VAP+0x10 on every AP ctx "
          "(worker 0x8558D)" in scan,
          "G19 post line names the worker 0x8558D")
    check("bcn_interval post: band+0xdb8=0x%08x VAP+0x10=0x%08x (expect "
          "%u/%u)" in scan, "G19 post-read line prints both stores")
    check("G19 post-read - band+0xdb8=0x%08x VAP+0x10=0x%08x != "
          "beacon_interval %u" in scan,
          "G19 post-read refusal prints the values and fails closed")
    check('hi5622_frame_post(ctx, wire, len, "bcn_interval", NULL)' in scan,
          "the 0x0006 goes through hi5622_frame_post (the only wire path)")
    check("hi5622_vap_start_g0_bcn_interval_build(wire," in scan,
          "the scan layer builds the 0x0006 with the pure builder")

    # --- the plan gains the bcn_interval step between ap_cfg and 0x0065 ------
    i_step_cfg = logic_c.find("out[n++] = HI5622_BEACON_STEP_AP_CFG;")
    i_step_bcn = logic_c.find("out[n++] = HI5622_BEACON_STEP_BCN_INTERVAL;")
    i_step_g0 = logic_c.find("out[n++] = HI5622_BEACON_STEP_VAP_START_G0;")
    check(-1 not in (i_step_cfg, i_step_bcn, i_step_g0),
          "plan emit markers present")
    check(i_step_cfg < i_step_bcn < i_step_g0,
          "plan order: ap_cfg -> bcn_interval -> vap_start_g0 (the "
          "intervalstore position)")
    check("if (vap_start_g0 == 1u && n < max)" in logic_c,
          "the bcn_interval step follows the vap_start_g0 condition")
    check('case HI5622_BEACON_STEP_BCN_INTERVAL:	return "bcn_interval";'
          in logic_c, "step name bcn_interval")
    check("HI5622_BEACON_STEP_BCN_INTERVAL = 10" in logic_h,
          "the enum appends BCN_INTERVAL = 10 (the R5 enum values 1..9 stay)")
    check("HI5622_BEACON_STEP_MAX = 11" in logic_h,
          "the plan capacity grows to 11")
    check("HI5622_BEACON_STEP_VAP_START_G0 = 7" in logic_h and
          "HI5622_BEACON_STEP_BAND_START = 8" in logic_h and
          "HI5622_BEACON_STEP_VAP_START = 9" in logic_h,
          "the R5 enum values 7/8/9 are unchanged")

    # --- the fix constants equal the intervalstore TABLES --------------------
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
                     "G19 band mirror +0xDB8 (TABLES T8)")):
        check(ph in vsg_h, "offset/constant %s" % val)
    check("band+0xDB8 = interval" in vsg_c or "band mirror" in vsg_c,
          "the model documents the band+0xDB8 store")
    check("0x8558D" in vsg_c, "the model documents the 0x0006 worker")
    check("0x5F450" in vsg_c and "0x0242" in vsg_c,
          "the model keeps the G15 consumers documented")

    # --- the pure model implementations --------------------------------------
    check("return id == HI5622_VAP_START_G0_D2H_RESP_ID_0127;" in vsg_c,
          "G18 predicate compares to the 0x0152 constant")
    check("band_db8 == (u32)beacon_interval &&" in vsg_c and
          "vap_p10 == (u32)beacon_interval" in vsg_c,
          "G19 check requires BOTH stores to match")
    check("first_p10 == (u32)beacon_interval" in vsg_c and
          "repoll_p10 == (u32)beacon_interval" in vsg_c,
          "G15 repair check accepts a direct pass or a repaired re-poll")
    check("return -EIO;" in vsg_c, "the model refuses with -EIO")

    # --- the beaconfix (0001) contract survives ------------------------------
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
        # parameter-set equality vs the beaconfix control (e23b4fd9)
        a = subprocess.run(["modinfo", "-p", ko], capture_output=True,
                           text=True).stdout
        b = subprocess.run(["modinfo", "-p",
                            os.path.join(ctrl, "hi5622_wifi.ko")],
                           capture_output=True, text=True).stdout
        sa = sorted(x.split(":")[0] for x in a.splitlines() if x)
        sb = sorted(x.split(":")[0] for x in b.splitlines() if x)
        check(sa == sb, "parameter set == the beaconfix control (no new param)")
        strings = subprocess.run(["strings", "-a", ko], capture_output=True,
                                 text=True).stdout
        for w in ("G18 wait: D2H resp id=0x%04x seen after %u ms (out0=0x%08x)",
                  "G18 timeout after %u ms (out0=0x%08x); G15 poll next",
                  "G15 poll miss (VAP+0x10=0x%08x) - posting the vendor 0x0006 "
                  "interval re-stage (body=%u) once; G15 re-poll next",
                  "frame 'bcn_interval' posted (%zu B, g0 id1 key 0x0006, "
                  "body {%u})",
                  "bcn_interval post: band+0xdb8=0x%08x VAP+0x10=0x%08x "
                  "(expect %u/%u)",
                  "G19 post-read - band+0xdb8=0x%08x VAP+0x10=0x%08x != "
                  "beacon_interval %u"):
            check(w in strings, "module witness string: " + w[:48] + "...")
    else:
        check(False, "built module %s absent" % ko)

    print("beaconfix2_source_test: %d checks, %d failures" % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
