#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# beaconfix_source_test.py - lane wifi-beacon-fix-0065 source-contract checks
# on TOP of the fireprep R5 suite (295 C + 110 Python + 37 merged extras).
#
# Asserts on the beaconfix-patched tree: the G15 gate sits between the AP
# config phase and the 0x0065 probe; the G16 pre/post and G17 dmesg lines
# carry the gate names AND values; the single-post rule skips the trailing
# ap_vap_start when the plan step posted; the new offsets equal the
# wifi-beacon-state-0065 TABLES T9 values; no new module parameter was added
# (68 stays); the merged-lineage files and the R5-only ported files are
# untouched.  Device-free, read-only source analysis.
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
DOCS = os.path.dirname(LANE)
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
    tree = sys.argv[1] if len(sys.argv) > 1 else "/tmp/beaconfix-build"
    art = sys.argv[2] if len(sys.argv) > 2 else "/tmp/beaconfix-art"
    base = "/tmp/fireprep-r5merged"

    scan = read(os.path.join(tree, "hi5622_scan.c"))
    vsg_c = read(os.path.join(tree, "hi5622_vap_start_g0.c"))
    vsg_h = read(os.path.join(tree, "hi5622_vap_start_g0.h"))

    # --- the beaconfix patched files carry the lane's new sha state ---------
    want = {
        "hi5622_scan.c":
            "635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415",
        "hi5622_vap_start_g0.h":
            "83961f4f4ba764ecea3479ddc19cda9fe0efdb9187335d852be6d5da2b3a580b",
        "hi5622_vap_start_g0.c":
            "d6a670ce7a64cdcb79d227969b830cc63aa149c5bc82d4b74168c7141abf2163",
    }
    for name, sha in want.items():
        got = sha256_file(os.path.join(tree, name))
        check(got == sha, "beaconfix %s == the lane pin" % name)

    # --- the R5-only ported files stay byte-identical to the R5 lineage -----
    r5_pins = {
        "hi5622_scan_logic.c":
            "15c50d34fa7ed0f9bd5262e5b317c13a97228207dcc599673b72788e2b9bcfea",
        "hi5622_scan_logic.h":
            "6af774ef76b730c8f45d621bf338d12b041b96a3792be985df59ac5092a603e8",
        "hi5622_band_start.c":
            "71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c",
        "hi5622_band_start.h":
            "e2f059cfeab14478facd1cabd7f5642bfa060201c11da9e0407ad66e60266139",
        "hi5622_vapscan_provider.c":
            "b66da889342e35fb868c154c49c467dd7a0e1b85df6599b5574ca85513a7b764",
        "Kbuild":
            "9dd539ecf212cb84f55daf5e9b1d6e5798e1f4be5c745cf92639da07a9267a29",
    }
    for name, sha in r5_pins.items():
        got = sha256_file(os.path.join(tree, name))
        check(got == sha, "%s untouched by the beaconfix (R5 lineage state)" % name)

    # --- the merged-lineage files stay untouched ----------------------------
    for f in ("hi5622_he_caps.c", "hi5622_he_caps.h", "hi5622_ba.c", "hi5622_ba.h",
              "hi5622_cfg80211.c", "hi5622_desc_table.c", "hi5622_dfs_mode.c",
              "hi5622_band5g.c", "hi5622_beacon5g.c"):
        got = sha256_file(os.path.join(tree, f))
        b = sha256_file(os.path.join("/tmp/wifi-image-3-module", f))
        check(got == b, "merged file %s untouched by the beaconfix" % f)

    # --- the beaconfix delta adds NO module parameter (68 stays) ------------
    if os.path.isdir(base):
        n_base = read(os.path.join(base, "hi5622_scan.c")).count(
            "module_param_named(")
        n_now = scan.count("module_param_named(")
        check(n_now == n_base == 23, "no new module_param in scan.c (%d == %d == 23)"
              % (n_now, n_base))
    for f in (vsg_c, vsg_h):
        check("module_param" not in f, "no module_param in the 0x0065 model files")

    # --- G15: after the AP config phase, before the 0x0065 probe ------------
    i_apcfg_phase = scan.find("hi5622_scan_post_ap_seq_frames(c, ops, p, wire, 0u,")
    i_g15 = scan.find("hi5622_scan_g15_gate(c->ctx, wdev_dev,")
    i_probe = scan.find("hi5622_scan_vap_start_g0_probe(c->ctx")
    check(-1 not in (i_apcfg_phase, i_g15, i_probe), "G15 markers present")
    check(i_apcfg_phase < i_g15 < i_probe,
          "G15 gate sits between the AP config phase and the 0x0065 probe")
    check("ap_cfg staged - G15 poll: VAP+0x10 = 0x%08x == beacon_interval %u "
          "after %u ms" in scan, "G15 pass line prints the gate name + values")
    check("G15 poll - VAP+0x10 = 0x%08x != beacon_interval %u after %u ms" in scan,
          "G15 refuse line prints the gate name + values")
    check("return -EIO;" in scan, "G15 refuses with -EIO in the kernel layer")
    check("HI5622_VAP_START_G0_WAIT_MS" in scan,
          "G15 poll is bounded by the 300 ms constant")

    # --- G16 pre/post dmesg lines carry names + values ----------------------
    check("perlink=0x%08x pub1=0x%08x plink6c6=%u (%s; G16 %s)" in scan,
          "G16 pre line prints perlink/pub1/6c6 + the G16 verdict")
    check("vap_start_g0 REFUSED (%d): G16 pre - perlink=0x%08x pub1=0x%08x "
          "plink6c6=%u" in scan, "G16 pre refusal prints the values")
    check("vap_start_g0 G16 post: perlink=0x%08x b6b8=0x%08x b6c0=0x%08x "
          "b6c4=%u b6c6=%u" in scan, "G16 post line prints the P14b values")
    check("P14c record: c6b8=0x%08x c6c0=0x%08x c6c4=%u c6c6=%u" in scan,
          "G16 post line prints the +0xC00 record comparison")
    check("vap_start_g0 G16 post REFUSED (%d)" in scan,
          "G16 post failure refuses before the 0x0242")
    check("vap_start_g0 G17: p4a0=0x%08x p49c=0x%08x p4a6=%u p4f7=%u" in scan,
          "G17 line prints the template-slot values")
    check("ap_vap_start G17: p4a0=0x%08x p49c=0x%08x p4a6=%u p4f7=%u" in scan,
          "G17 is read after each 0x0065 (the trailing post too)")
    check("HI5622_VAP_START_G0_PERLINK_STRIDE +" in scan,
          "the P14c read uses the +0xC00 record stride")

    # --- the single-post rule ----------------------------------------------
    check("trailing ap_vap_start SKIPPED (vap_start_g0 already posted the "
          "0x0065 - single-post" in scan, "the SKIPPED dmesg line exists")
    check("hi5622_vap_start_g0_trailing_skip(vgp.post)" in scan,
          "the trailing step consults the single-post decision")
    check("beacon_vap_start=%u is the equivalent load-line knob" in scan,
          "the SKIPPED line states the beacon_vap_start=0 equivalence")
    i_skip = scan.find("hi5622_vap_start_g0_trailing_skip(vgp.post)")
    i_trail_post = scan.find("hi5622_scan_post_vap_start_frame(", i_skip)
    check(-1 not in (i_skip, i_trail_post) and i_skip < i_trail_post,
          "the skip decision gates the trailing ap_vap_start post")

    # --- the new offsets equal the beaconstate TABLES T9 --------------------
    for ph, val in (("HI5622_VAP_START_G0_MCTX_P4A0_OFF\t0x4a0u", "ctx+0x4A0"),
                    ("HI5622_VAP_START_G0_MCTX_P49C_OFF\t0x49cu", "ctx+0x49C"),
                    ("HI5622_VAP_START_G0_MCTX_P4A6_OFF\t0x4a6u", "ctx+0x4A6"),
                    ("HI5622_VAP_START_G0_MCTX_P4F7_OFF\t0x4f7u", "ctx+0x4F7"),
                    ("HI5622_VAP_START_G0_PERLINK_6B8_OFF\t0x6b8u", "+0x6B8"),
                    ("HI5622_VAP_START_G0_PERLINK_6C0_OFF\t0x6c0u", "+0x6C0"),
                    ("HI5622_VAP_START_G0_PERLINK_6C4_OFF\t0x6c4u", "+0x6C4"),
                    ("HI5622_VAP_START_G0_PERLINK_STRIDE\t0xc00u", "+0xC00")):
        check(ph in vsg_h, "offset %s" % val)
    check("u32(0x15FF70)" in vsg_h, "the G16a publish-word reference is pinned")

    # --- the pure gate model in vsg_c ---------------------------------------
    check("vap_p10 == (u32)beacon_interval" in vsg_c, "G15 model compares "
          "VAP+0x10 to the staged interval")
    check("return -EIO;" in vsg_c, "the model refuses with -EIO")
    check("b4b0 != pub1" in vsg_c, "G16 pre model checks the bind identity")
    check("plink6c6 != 0u" in vsg_c, "G16 pre model checks the fresh 6c6")
    check("b6c4 != HI5622_VAP_START_G0_PLINK_6C4_EXPECT" in vsg_c,
          "G16 post model checks +0x6C4 == 16")
    check("b6c6 != HI5622_VAP_START_G0_PLINK_6C6_EXPECT" in vsg_c,
          "G16 post model checks +0x6C6 == 1")
    check("0x5E95C" in vsg_c, "the single-post rule documents the 0x5E95C "
          "teardown")
    check("hmac_config_start_vap_event" in vsg_c,
          "the single-post rule documents the vendor's once-only post")
    for s in ("0x5F450 success", "0x8B2D half-state", "0x5E95C teardown ran",
              "exceeds 0x398"):
        check(s in vsg_c, "G17 verdict labels the outcome: " + s)

    # --- the built module: still 68 params, all knobs present ---------------
    ko = os.path.join(art, "hi5622_wifi.ko")
    if os.path.isfile(ko):
        out = subprocess.run(["modinfo", "-p", ko], capture_output=True,
                             text=True).stdout
        n = out.count(":")
        check(n == 68, "module parameter count = 68 (no new param); got %d" % n)
        for p in ("vap_add_index", "vap_start_g0", "band_start",
                  "band_start_fallback", "he_caps", "ba_enable", "band5g",
                  "vap5g", "ap_chan_wait_ms", "desc_table", "dfs_mode",
                  "beacon_static", "beacon_vap_start", "ap_start_mode"):
            check(("%s:" % p) in ("\n" + out + "\n"),
                  "module keeps parameter %s" % p)
    else:
        check(False, "built module %s absent" % ko)

    print("beaconfix_source_test: %d checks, %d failures" % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
