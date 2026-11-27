#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/run-beaconfix3-host-tests.sh - lane wifi-beacon-fix-0065 host test
# suite for the 0003 patch (the intervalstore2 read-address correction:
# G15c/G19c on firmware-CPU 0x15F328, VAP evidence-only).  No kernel, no
# device, no firmware.
#
# Layers (all against the 0003-patched tree, default /tmp/beaconfix3-build):
#   L1  the R5 C selftest ADAPTED to the 10-step plan (297 checks) - the
#       send-4 selftest + the gates 0002 + R5 0002 + THIS lane's
#       0002b-beaconfix2-selftest-update.patch (the bcn_interval step),
#       compiled against the real 0003-patched models (0003 does not touch
#       the plan/build surface).
#   L2  the R5 Python order test (110 checks) - r5_order_frame_test.py,
#       verbatim, against the 0003 tree (the order markers survive 0003).
#   L3'' beaconfix3_merged_extra_test.py (37 checks) - the fireprep
#       r5merged_extra_test adapted to the beaconfix3 pins: merged surface
#       untouched, 68 params, no new parameter.
#   L4  beaconfix_gates_selftest.c (43 checks) - the EXISTING 0001 gate
#       model (G15/G16/G17 + single-post), verbatim against the 0003 tree
#       (the pure g15_check semantics are unchanged; only the word fed to
#       it changed in the kernel layer).
#   L5'' beaconfix3_source_test.py - the 0003 source contract: the G15c/
#       G19c corrected gates (band+0xDB8 @ CPU 0x15F328 gates, VAP
#       evidence-only, never a gate), the helper range-check acceptance
#       proof, the F7 address arithmetic, G18/G16/G17/single-post/plan-step
#       survival, no new module parameter, the 0001/0002 contract
#       surviving, witness strings inside the module.
#   L6'  beaconfix3_gates_selftest.c - the NEW device-free corrected-gate
#       model: every G15c/G19c pass/refuse/re-stage outcome on the 0x15F328
#       word + the evidence-only VAP read (the F7 address arithmetic, the
#       band-only post-read, the self-heal) + the 32-byte key-0x0006 frame
#       byte-for-byte KAT.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
S4=$DOCS/wifi-band1-start-send-4
S5=$DOCS/wifi-band1-start-send-5
GATES=$DOCS/wifi-vap-start-gates
WORK=${WORK:-/tmp/beaconfix3-build}
ART=${ART:-/tmp/beaconfix3-art}
TESTCOPY=${TESTCOPY:-/tmp/beaconfix3-testcopy}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
[ -x "$PY" ] || PY=python3

[ -f "$WORK/hi5622_scan.c" ] || {
	echo "run-beaconfix3-host-tests: 0003-patched tree $WORK absent (run tools/build-beaconfix3.sh)" >&2
	exit 2; }
[ -f "$S4/src/vap_start_g0_selftest.c" ] || { echo "send-4 selftest source absent" >&2; exit 2; }

OUT=${OUT:-/tmp/beaconfix3-host-tests.txt}
: > "$OUT"

echo "== L1. R5 C selftest, ADAPTED to the 10-step plan (297 checks) ==" | tee -a "$OUT"
rm -rf "$TESTCOPY"
mkdir -p "$TESTCOPY/src"
cp "$S4/src/vap_start_g0_selftest.c" "$TESTCOPY/src/"
( cd "$TESTCOPY" && patch -p1 -s --no-backup-if-mismatch < "$GATES/patches/0002-gate-selftest-update.patch" )
( cd "$TESTCOPY" && patch -p1 -s --no-backup-if-mismatch < "$S5/patches/0002-r5-selftest-update.patch" )
( cd "$TESTCOPY" && patch -p1 -s --no-backup-if-mismatch < "$LANE/tools/0002b-beaconfix2-selftest-update.patch" )
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$WORK" -I"$TESTCOPY/src" \
	-I"$DOCS/wifi-vap-start/src" -I"$DOCS/wifi-band1-start-send/src" \
	-o "$ART/vap_start_g0_selftest" \
	"$WORK/hi5622_vap_start_g0.c" "$WORK/hi5622_scan_logic.c" \
	"$TESTCOPY/src/vap_start_g0_selftest.c" \
	"$DOCS/wifi-vap-start/src/vapstart_frames.c" \
	"$DOCS/wifi-band1-start-send/src/hi5622_band_start.c" || exit 1
"$ART/vap_start_g0_selftest" | tee -a "$OUT" || exit 1

echo
echo "== L2. R5 Python order test (110 checks, 0003 tree, verbatim) ==" | tee -a "$OUT"
"$PY" "$S5/tools/r5_order_frame_test.py" "$WORK" | tee -a "$OUT" || exit 1

echo
echo "== L3''. merged-lineage extras, adapted to the beaconfix3 pins (37 checks) ==" | tee -a "$OUT"
"$PY" "$LANE/tools/beaconfix3_merged_extra_test.py" "$WORK" "$ART" | tee -a "$OUT" || exit 1

echo
echo "== L4. the EXISTING 0001 gate-model selftest, verbatim (43 checks) ==" | tee -a "$OUT"
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$WORK" \
	-o "$ART/beaconfix_gates_selftest" \
	"$LANE/tools/beaconfix_gates_selftest.c" \
	"$WORK/hi5622_vap_start_g0.c" || exit 1
"$ART/beaconfix_gates_selftest" | tee -a "$OUT" || exit 1

echo
echo "== L5''. the 0003 source-contract test ==" | tee -a "$OUT"
"$PY" "$LANE/tools/beaconfix3_source_test.py" "$WORK" "$ART" \
	/tmp/beaconfix3-control-art | tee -a "$OUT" || exit 1

echo
echo "== L6'. NEW G15c/G19c corrected-gate model selftest ==" | tee -a "$OUT"
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$WORK" \
	-o "$ART/beaconfix3_gates_selftest" \
	"$LANE/tools/beaconfix3_gates_selftest.c" \
	"$WORK/hi5622_vap_start_g0.c" || exit 1
"$ART/beaconfix3_gates_selftest" | tee -a "$OUT" || exit 1

echo
echo "run-beaconfix3-host-tests: ALL LAYERS PASS" | tee -a "$OUT"
