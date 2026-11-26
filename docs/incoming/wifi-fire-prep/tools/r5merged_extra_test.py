#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
# r5merged_extra_test.py - lane wifi-fire-prep (TASK 2) merged-lineage-specific
# checks on TOP of the wifi-band1-start-send-5 110-check Python suite.
#
# The R5 port keeps the merged IMAGE #3 lineage's extra surface: the HE caps
# and BA files/params, the 5 GHz chain params, the he_caps/ba Kbuild objects
# and the ported-file byte identity vs the R5 lineage.  No device, no build.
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
    tree = sys.argv[1] if len(sys.argv) > 1 else "/tmp/fireprep-r5merged-build"
    art = sys.argv[2] if len(sys.argv) > 2 else "/tmp/fireprep-r5merged-art"

    # --- ported-file byte identity vs the R5 lineage (the honest port) -----
    want = {
        "hi5622_scan.c": "86d6c57ecc98d80906af1eeee1e5d6641c21a7ed5c1b2b53c70b85236b5b9373",
        "hi5622_scan_logic.c": "15c50d34fa7ed0f9bd5262e5b317c13a97228207dcc599673b72788e2b9bcfea",
        "hi5622_scan_logic.h": "6af774ef76b730c8f45d621bf338d12b041b96a3792be985df59ac5092a603e8",
        "hi5622_vap_start_g0.c": "346b5441af3aef8b02f968733e54009039c542ee4175ce08a386f99a347bb52e",
        "hi5622_vap_start_g0.h": "81533d9ce2e1c984486d6ad8e44a4a09dc33ba97830a94861651f805dee70330",
        "hi5622_band_start.c": "71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c",
        "hi5622_band_start.h": "e2f059cfeab14478facd1cabd7f5642bfa060201c11da9e0407ad66e60266139",
        "hi5622_vapscan_provider.c": "b66da889342e35fb868c154c49c467dd7a0e1b85df6599b5574ca85513a7b764",
        "Kbuild": "9dd539ecf212cb84f55daf5e9b1d6e5798e1f4be5c745cf92639da07a9267a29",
    }
    for name, sha in want.items():
        got = sha256_file(os.path.join(tree, name))
        check(got == sha, "ported %s == the R5 lineage byte state" % name)

    kbuild = read(os.path.join(tree, "Kbuild"))
    check("hi5622_he_caps.o" in kbuild, "Kbuild keeps the merged he_caps object")
    check("hi5622_ba.o" in kbuild, "Kbuild keeps the merged BA object")
    check("hi5622_vap_start_g0.o" in kbuild, "Kbuild gained the 0x0065 object")
    check("hi5622_band_start.o" in kbuild, "Kbuild gained the 0x0242 object")

    # --- the merged tree's he_caps/BA files are untouched by the port -------
    for f in ("hi5622_he_caps.c", "hi5622_he_caps.h", "hi5622_ba.c", "hi5622_ba.h",
              "hi5622_cfg80211.c", "hi5622_desc_table.c", "hi5622_dfs_mode.c",
              "hi5622_band5g.c", "hi5622_beacon5g.c"):
        got = sha256_file(os.path.join(tree, f))
        base = sha256_file(os.path.join("/tmp/wifi-image-3-module", f))
        check(got == base, "merged file %s untouched by the port" % f)

    # --- the built module: 68 params, merged knobs + band1 knobs all present -
    ko = os.path.join(art, "hi5622_wifi.ko")
    if os.path.isfile(ko):
        out = subprocess.run(["modinfo", "-p", ko], capture_output=True,
                             text=True).stdout
        n = out.count(":")
        check(n == 68, "module parameter count = 68 (64 merged + 4 band1); got %d" % n)
        for p in ("vap_add_index", "vap_start_g0", "band_start",
                  "band_start_fallback", "he_caps", "ba_enable", "band5g",
                  "vap5g", "ap_chan_wait_ms", "desc_table", "dfs_mode",
                  "h2d_send_budget", "beacon_static", "rx_enable"):
            check(("^%s: " % p) in ("\n" + out) or out.startswith(p + ": ") or
                  ("\n%s:" % p) in ("\n" + out),
                  "module keeps parameter %s" % p)
    else:
        check(False, "built module %s absent" % ko)

    print("r5merged_extra_test: %d checks, %d failures" % (checks, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
