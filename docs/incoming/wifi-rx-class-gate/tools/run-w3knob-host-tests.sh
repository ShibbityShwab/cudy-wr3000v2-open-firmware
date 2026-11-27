#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/run-w3knob-host-tests.sh - lane wifi-rx-class-gate host test suite
# for the 0004 knob, ON TOP of the beaconfix3 suite.  No kernel, no device,
# no firmware - every check is a device-free source/model assertion.
#
# Layers (all against the 0004-patched tree, default /tmp/w3knob-build):
#   L1..L6' the EXISTING beaconfix3 suite, verbatim (623 checks) - the
#          knob touches only transport.c / hi5622_driver.h /
#          hi5622_contract.h, so every beaconfix3 gate survives unchanged.
#   L7  NEW tools/w3knob_model_test.py - the device-free knob model: the
#          RMW computation (live 0x4F2E -> 0x432E, nibble/fwd arithmetic,
#          the 16-nibble + random sweeps, the mask algebra, the BAR0 window
#          arithmetic) + the refuse-rule ladder (input gate, windows gate,
#          once-per-load gate, zero-read gate, mapping gate, exactly one
#          driver window write, the after-view warning) + the source
#          contract (WO attr, constants, BUILD_BUG_ON family, struct latch,
#          gate order, never-/dev/mem, 68 params, module witness strings).
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
DOCS=$(cd "$LANE/.." && pwd)
WORK=${WORK:-/tmp/w3knob-build}
ART=${ART:-/tmp/w3knob-art}
CTRL_ART=${CTRL_ART:-/tmp/beaconfix3-control-art}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
[ -x "$PY" ] || PY=python3

[ -f "$WORK/transport.c" ] || {
	echo "run-w3knob-host-tests: 0004-patched tree $WORK absent (run tools/build-w3knob.sh)" >&2
	exit 2; }

OUT=${OUT:-/tmp/w3knob-art/host-tests.txt}
: > "$OUT"

echo "== L1-L6'. the EXISTING beaconfix3 suite (623 checks) on the knob tree ==" | tee -a "$OUT"
WORK="$WORK" ART="$ART" OUT="$ART/host-tests-623.txt" \
	sh "$DOCS/wifi-beacon-fix-0065/tools/run-beaconfix3-host-tests.sh" | tee -a "$OUT"

echo
echo "== L7. NEW w3knob model + source-contract test ==" | tee -a "$OUT"
"$PY" "$LANE/tools/w3knob_model_test.py" "$WORK" "$ART" "$CTRL_ART" | tee -a "$OUT"

echo
echo "run-w3knob-host-tests: ALL LAYERS PASS" | tee -a "$OUT"
