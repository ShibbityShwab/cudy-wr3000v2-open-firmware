#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# beaconfix3_merged_extra_test.py - the beaconfix r5merged_extra_test ADAPTED
# to the beaconfix3 tree: the three 0003-patched files carry the new
# intervalstore2 (F7) state pins, the two 0002 plan files keep the
# beaconfix2 pins, everything else keeps the beaconfix/R5-merged identity
# (band_start/vapscan/Kbuild byte-identical, merged he_caps/BA surface
# untouched, 68 params - no new parameter).  No device, no build.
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
    tree = sys.argv[1] if len(sys.argv) > 1 else "/tmp/beaconfix3-build"
    art = sys.argv[2] if len(sys.argv) > 2 else "/tmp/beaconfix3-art"

    # --- ported-file identity: beaconfix3 pins for the 0003 files, the
    # beaconfix2 pins for the 0002 plan files, the beaconfix/R5 lineage pins
    # for everything 0003 does not touch ------------------------------------
    want = {
        "hi5622_scan.c":
            "6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b",
        "hi5622_scan_logic.c":
            "d24aca248476d051e021f15700e4def09b49c1cf20b10732cbc5f39569630603",
        "hi5622_scan_logic.h":
            "ce7789a693ab442b8974959108190ba264e3e6254930d730f3a9932e41a83e76",
        "hi5622_vap_start_g0.c":
            "a4165e7aa0be97821ada1bb32949f67a467bc7d587afd4531faf0b42c63bb011",
        "hi5622_vap_start_g0.h":
            "ecb22567a7026a4d87cb9c26d039e27fb4893c5386dde8bd8c579030aa614dd3",
        "hi5622_band_start.c":
            "71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c",
        "hi5622_band_start.h":
            "e2f059cfeab14478facd1cabd7f5642bfa060201c11da9e0407ad66e60266139",
        "hi5622_vapscan_provider.c":
            "b66da889342e35fb868c154c49c467dd7a0e1b85df6599b5574ca85513a7b764",
        "Kbuild":
            "9dd539ecf212cb84f55daf5e9b1d6e5798e1f4be5c745cf92639da07a9267a29",
    }
    for name, sha in want.items():
        got = sha256_file(os.path.join(tree, name))
        check(got == sha, "ported %s == its lane pin" % name)

    kbuild = read(os.path.join(tree, "Kbuild"))
    check("hi5622_he_caps.o" in kbuild, "Kbuild keeps the merged he_caps object")
    check("hi5622_ba.o" in kbuild, "Kbuild keeps the merged BA object")
    check("hi5622_vap_start_g0.o" in kbuild, "Kbuild keeps the 0x0065 object")
    check("hi5622_band_start.o" in kbuild, "Kbuild keeps the 0x0242 object")

    # --- the merged tree's he_caps/BA files are untouched by 0003 -----------
    for f in ("hi5622_he_caps.c", "hi5622_he_caps.h", "hi5622_ba.c", "hi5622_ba.h",
              "hi5622_cfg80211.c", "hi5622_desc_table.c", "hi5622_dfs_mode.c",
              "hi5622_band5g.c", "hi5622_beacon5g.c"):
        got = sha256_file(os.path.join(tree, f))
        base = sha256_file(os.path.join("/tmp/wifi-image-3-module", f))
        check(got == base, "merged file %s untouched by 0003" % f)

    # --- the built module: 68 params, merged knobs + band1 knobs present ----
    ko = os.path.join(art, "hi5622_wifi.ko")
    if os.path.isfile(ko):
        out = subprocess.run(["modinfo", "-p", ko], capture_output=True,
                             text=True).stdout
        n = out.count(":")
        check(n == 68, "module parameter count = 68 (no new param); got %d" % n)
        for p in ("vap_add_index", "vap_start_g0", "band_start",
                  "band_start_fallback", "he_caps", "ba_enable", "band5g",
                  "vap5g", "ap_chan_wait_ms", "desc_table", "dfs_mode",
                  "h2d_send_budget", "beacon_static", "rx_enable"):
            check(("%s:" % p) in ("\n" + out + "\n"),
                  "module keeps parameter %s" % p)
    else:
        check(False, "built module %s absent" % ko)

    print("beaconfix3_merged_extra_test: %d checks, %d failures"
          % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
