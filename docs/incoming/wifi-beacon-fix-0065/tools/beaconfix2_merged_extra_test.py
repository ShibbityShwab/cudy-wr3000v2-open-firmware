#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# beaconfix2_merged_extra_test.py - the beaconfix r5merged_extra_test ADAPTED
# to the beaconfix2 tree: the five 0002-patched files carry the new
# wifi-0127-interval-store state pins, everything else keeps the beaconfix/
# R5-merged identity (band_start/vapscan/Kbuild byte-identical, merged
# he_caps/BA surface untouched, 68 params - the parameter set identical to
# the beaconfix control).  No device, no build.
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

    # --- ported-file identity: beaconfix2 pins for the 0002 files, the
    # beaconfix/R5 lineage pins for everything 0002 does not touch ----------
    want = {
        "hi5622_scan.c":
            "2aacb6f33c4d919db1f0bb41968c066810d1983428ccdced7ca21428b5ae2bf1",
        "hi5622_scan_logic.c":
            "d24aca248476d051e021f15700e4def09b49c1cf20b10732cbc5f39569630603",
        "hi5622_scan_logic.h":
            "ce7789a693ab442b8974959108190ba264e3e6254930d730f3a9932e41a83e76",
        "hi5622_vap_start_g0.c":
            "92b3efd5600dab7fb5e57a2dc31feacb8b0c52c5fdc9a9da8455bbb3feb0df01",
        "hi5622_vap_start_g0.h":
            "0339e7342342e28a7a3753d9d20bf982e6866b2c185580d3de317d254fd12dc6",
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

    # --- the merged tree's he_caps/BA files are untouched by 0002 -----------
    for f in ("hi5622_he_caps.c", "hi5622_he_caps.h", "hi5622_ba.c", "hi5622_ba.h",
              "hi5622_cfg80211.c", "hi5622_desc_table.c", "hi5622_dfs_mode.c",
              "hi5622_band5g.c", "hi5622_beacon5g.c"):
        got = sha256_file(os.path.join(tree, f))
        base = sha256_file(os.path.join("/tmp/wifi-image-3-module", f))
        check(got == base, "merged file %s untouched by 0002" % f)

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

    print("beaconfix2_merged_extra_test: %d checks, %d failures"
          % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
