#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/run-r5-host-tests.sh - lane wifi-fire-prep (TASK 2) R5 host test
# suite adapted to the merged lineage.  Device-free: host C compiler + the
# project Python only; no kernel, no device, no firmware, no vendor artifact.
#
# Layers:
#   L1  the R5 C selftest (295 checks): the send-4 vap_start_g0_selftest.c +
#       gates 0002 + R5 0002 patches on a throwaway test copy, compiled
#       against THIS lane's ported tree (hi5622_vap_start_g0.c +
#       hi5622_scan_logic.c) + the wifi-vap-start/wifi-band1-start-send
#       sources (the R5 lane's own recipe, unchanged - the ported files are
#       byte-identical to the R5 lineage's).
#   L2  the R5 Python order test (110 checks): wifi-band1-start-send-5/
#       tools/r5_order_frame_test.py against the ported tree.
#   L3  r5merged_extra_test.py (the merged-specific checks: he_caps/BA
#       surface must remain, the merged files untouched, 68 params).
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
S4=$DOCS/wifi-band1-start-send-4
S5=$DOCS/wifi-band1-start-send-5
GATES=$DOCS/wifi-vap-start-gates
WORK=${WORK:-/tmp/fireprep-r5merged-build}
ART=${ART:-/tmp/fireprep-r5merged-art}
TESTCOPY=${TESTCOPY:-/tmp/fireprep-r5-testcopy}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
[ -x "$PY" ] || PY=python3

[ -f "$WORK/hi5622_scan.c" ] || {
	echo "run-r5-host-tests: ported tree $WORK absent (run tools/build-r5merged.sh)" >&2
	exit 2; }
[ -f "$S4/src/vap_start_g0_selftest.c" ] || { echo "send-4 selftest source absent" >&2; exit 2; }

echo "== L1. R5 C selftest (295 checks, adapted tree) =="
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
"$ART/vap_start_g0_selftest" || exit 1

echo
echo "== L2. R5 Python order test (110 checks, adapted tree) =="
"$PY" "$S5/tools/r5_order_frame_test.py" "$WORK" || exit 1

echo
echo "== L3. merged-lineage extras (he_caps/BA surface + 68 params) =="
"$PY" "$LANE/tools/r5merged_extra_test.py" "$WORK" "$ART" || exit 1

echo
echo "run-r5-host-tests: ALL LAYERS PASS"
