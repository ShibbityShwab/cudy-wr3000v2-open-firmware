#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/run-beaconfix-host-tests.sh - lane wifi-beacon-fix-0065 host test
# suite: the fireprep R5 suite ADAPTED to the beaconfix tree (L1-L3) plus
# the NEW device-free model tests for the G15/G16/G17 gate decisions and
# the single-post rule (L4-L5).  No kernel, no device, no firmware.
#
# Layers:
#   L1  the R5 C selftest (295 checks) - the send-4 selftest + gates 0002 +
#       R5 0002 patches, compiled against THIS lane's patched tree (the
#       extended probe struct must not disturb the R5 gate model).
#   L2  the R5 Python order test (110 checks) - r5_order_frame_test.py
#       against the beaconfix tree (the R5 order markers must survive).
#   L3  beaconfix_merged_extra_test.py (37 checks) - the fireprep
#       r5merged_extra_test adapted: beaconfix pins, merged surface
#       untouched, 68 params, no new parameter.
#   L4  beaconfix_gates_selftest.c (43 checks) - the NEW device-free gate
#       model: every G15/G16/G17 refuse/pass outcome + the single-post rule.
#   L5  beaconfix_source_test.py (75 checks) - the NEW source contract:
#       gate placement, dmesg gate-name/value lines, TABLES T9 offsets, the
#       single-post wiring, no new module parameter.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
S4=$DOCS/wifi-band1-start-send-4
S5=$DOCS/wifi-band1-start-send-5
GATES=$DOCS/wifi-vap-start-gates
WORK=${WORK:-/tmp/beaconfix-build}
ART=${ART:-/tmp/beaconfix-art}
TESTCOPY=${TESTCOPY:-/tmp/beaconfix-testcopy}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
[ -x "$PY" ] || PY=python3

[ -f "$WORK/hi5622_scan.c" ] || {
	echo "run-beaconfix-host-tests: patched tree $WORK absent (run tools/build-beaconfix.sh)" >&2
	exit 2; }
[ -f "$S4/src/vap_start_g0_selftest.c" ] || { echo "send-4 selftest source absent" >&2; exit 2; }

OUT=${OUT:-/tmp/beaconfix-host-tests.txt}
: > "$OUT"

echo "== L1. R5 C selftest (295 checks, beaconfix tree) ==" | tee -a "$OUT"
rm -rf "$TESTCOPY"
mkdir -p "$TESTCOPY/src"
cp "$S4/src/vap_start_g0_selftest.c" "$TESTCOPY/src/"
( cd "$TESTCOPY" && patch -p1 -s --no-backup-if-mismatch < "$GATES/patches/0002-gate-selftest-update.patch" )
( cd "$TESTCOPY" && patch -p1 -s --no-backup-if-mismatch < "$S5/patches/0002-r5-selftest-update.patch" )
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$WORK" -I"$TESTCOPY/src" \
	-I"$DOCS/wifi-vap-start/src" -I"$DOCS/wifi-band1-start-send/src" \
	-o "$ART/vap_start_g0_selftest" \
	"$WORK/hi5622_vap_start_g0.c" "$WORK/hi5622_scan_logic.c" \
	"$TESTCOPY/src/vap_start_g0_selftest.c" \
	"$DOCS/wifi-vap-start/src/vapstart_frames.c" \
	"$DOCS/wifi-band1-start-send/src/hi5622_band_start.c" || exit 1
"$ART/vap_start_g0_selftest" | tee -a "$OUT" || exit 1

echo
echo "== L2. R5 Python order test (110 checks, beaconfix tree) ==" | tee -a "$OUT"
"$PY" "$S5/tools/r5_order_frame_test.py" "$WORK" | tee -a "$OUT" || exit 1

echo
echo "== L3. merged-lineage extras, adapted (37 checks) ==" | tee -a "$OUT"
"$PY" "$LANE/tools/beaconfix_merged_extra_test.py" "$WORK" "$ART" | tee -a "$OUT" || exit 1

echo
echo "== L4. NEW gate-model selftest (43 checks) ==" | tee -a "$OUT"
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$WORK" \
	-o "$ART/beaconfix_gates_selftest" \
	"$LANE/tools/beaconfix_gates_selftest.c" \
	"$WORK/hi5622_vap_start_g0.c" || exit 1
"$ART/beaconfix_gates_selftest" | tee -a "$OUT" || exit 1

echo
echo "== L5. NEW source-contract test ==" | tee -a "$OUT"
"$PY" "$LANE/tools/beaconfix_source_test.py" "$WORK" "$ART" | tee -a "$OUT" || exit 1

echo
echo "run-beaconfix-host-tests: ALL LAYERS PASS" | tee -a "$OUT"
