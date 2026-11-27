#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# beaconfix_merged_extra_test.py - the fireprep r5merged_extra_test.py
# ADAPTED to the beaconfix tree: the three beaconfix files carry the new
# lane pins, everything else keeps the R5-merged identity (R5 ported files
# byte-identical, merged he_caps/BA surface untouched, 68 params).
# No device, no build.
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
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

    # --- ported-file identity: beaconfix pins + the R5 lineage for the rest -
    want = {
        "hi5622_scan.c":
            "635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415",
        "hi5622_scan_logic.c":
            "15c50d34fa7ed0f9bd5262e5b317c13a97228207dcc599673b72788e2b9bcfea",
        "hi5622_scan_logic.h":
            "6af774ef76b730c8f45d621bf338d12b041b96a3792be985df59ac5092a603e8",
        "hi5622_vap_start_g0.c":
            "d6a670ce7a64cdcb79d227969b830cc63aa149c5bc82d4b74168c7141abf2163",
        "hi5622_vap_start_g0.h":
            "83961f4f4ba764ecea3479ddc19cda9fe0efdb9187335d852be6d5da2b3a580b",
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

    # --- the merged tree's he_caps/BA files are untouched by the fix ---------
    for f in ("hi5622_he_caps.c", "hi5622_he_caps.h", "hi5622_ba.c", "hi5622_ba.h",
              "hi5622_cfg80211.c", "hi5622_desc_table.c", "hi5622_dfs_mode.c",
              "hi5622_band5g.c", "hi5622_beacon5g.c"):
        got = sha256_file(os.path.join(tree, f))
        base = sha256_file(os.path.join("/tmp/wifi-image-3-module", f))
        check(got == base, "merged file %s untouched by the fix" % f)

    # --- the built module: 68 params, merged knobs + band1 knobs all present -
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

    print("beaconfix_merged_extra_test: %d checks, %d failures"
          % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
