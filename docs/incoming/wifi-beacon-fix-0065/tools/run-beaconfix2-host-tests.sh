#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/run-beaconfix2-host-tests.sh - lane wifi-beacon-fix-0065 host test
# suite for the 0002 patch (the wifi-0127-interval-store fix: G18/G19/G15
# self-heal).  No kernel, no device, no firmware.
#
# Layers (all against the 0002-patched tree, default /tmp/beaconfix2-build):
#   L1  the R5 C selftest ADAPTED to the 10-step plan (297 checks) - the
#       send-4 selftest + the gates 0002 + R5 0002 + THIS lane's
#       0002b-beaconfix2-selftest-update.patch (the bcn_interval step),
#       compiled against the real 0002-patched models.
#   L2  the R5 Python order test (110 checks) - r5_order_frame_test.py,
#       verbatim, against the 0002 tree (the R5 order markers survive the
#       new step).
#   L3' beaconfix2_merged_extra_test.py (37 checks) - the fireprep
#       r5merged_extra_test adapted to the beaconfix2 pins: merged surface
#       untouched, 68 params, no new parameter.
#   L4  beaconfix_gates_selftest.c (43 checks) - the EXISTING 0001 gate
#       model (G15/G16/G17 + single-post), verbatim against the 0002 tree.
#   L5' beaconfix2_source_test.py (61 checks) - the 0002 source contract:
#       G18/G19/G15-repair placement + dmesg lines, the bcn_interval plan
#       step, TABLES T8 offsets, the 32-byte pad-inclusive frame geometry,
#       the existing direct D2H reader, no new module parameter, the 0001
#       contract surviving, witness strings inside the module.
#   L6  beaconfix2_gates_selftest.c (37 checks) - the NEW device-free gate
#       model: every G18/G19/G15-self-heal pass/refuse/re-stage outcome +
#       the 32-byte key-0x0006 frame byte-for-byte KAT.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
S4=$DOCS/wifi-band1-start-send-4
S5=$DOCS/wifi-band1-start-send-5
GATES=$DOCS/wifi-vap-start-gates
WORK=${WORK:-/tmp/beaconfix2-build}
ART=${ART:-/tmp/beaconfix2-art}
TESTCOPY=${TESTCOPY:-/tmp/beaconfix2-testcopy}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
[ -x "$PY" ] || PY=python3

[ -f "$WORK/hi5622_scan.c" ] || {
	echo "run-beaconfix2-host-tests: 0002-patched tree $WORK absent (run tools/build-beaconfix2.sh)" >&2
	exit 2; }
[ -f "$S4/src/vap_start_g0_selftest.c" ] || { echo "send-4 selftest source absent" >&2; exit 2; }

OUT=${OUT:-/tmp/beaconfix2-host-tests.txt}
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
echo "== L2. R5 Python order test (110 checks, 0002 tree, verbatim) ==" | tee -a "$OUT"
"$PY" "$S5/tools/r5_order_frame_test.py" "$WORK" | tee -a "$OUT" || exit 1

echo
echo "== L3'. merged-lineage extras, adapted to the beaconfix2 pins (37 checks) ==" | tee -a "$OUT"
"$PY" "$LANE/tools/beaconfix2_merged_extra_test.py" "$WORK" "$ART" | tee -a "$OUT" || exit 1

echo
echo "== L4. the EXISTING 0001 gate-model selftest, verbatim (43 checks) ==" | tee -a "$OUT"
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$WORK" \
	-o "$ART/beaconfix_gates_selftest" \
	"$LANE/tools/beaconfix_gates_selftest.c" \
	"$WORK/hi5622_vap_start_g0.c" || exit 1
"$ART/beaconfix_gates_selftest" | tee -a "$OUT" || exit 1

echo
echo "== L5'. the 0002 source-contract test (61 checks) ==" | tee -a "$OUT"
"$PY" "$LANE/tools/beaconfix2_source_test.py" "$WORK" "$ART" \
	/tmp/beaconfix2-control-art | tee -a "$OUT" || exit 1

echo
echo "== L6. NEW G18/G19/G15-self-heal gate-model selftest (37 checks) ==" | tee -a "$OUT"
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$WORK" \
	-o "$ART/beaconfix2_gates_selftest" \
	"$LANE/tools/beaconfix2_gates_selftest.c" \
	"$WORK/hi5622_vap_start_g0.c" || exit 1
"$ART/beaconfix2_gates_selftest" | tee -a "$OUT" || exit 1

echo
echo "run-beaconfix2-host-tests: ALL LAYERS PASS" | tee -a "$OUT"
