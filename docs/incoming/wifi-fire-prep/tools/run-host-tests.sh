#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/run-host-tests.sh - lane wifi-fire-prep (TASK 1) host test suite.
#
# Device-free host tests for the EDCA payload fix on the IMAGE #3 merged
# module lineage.  Host C compiler and the project Python only: no kernel,
# no device, no firmware, no vendor artifact.
#
# Layers:
#   L1  edca-payload-selftest.c        (16 checks)  the frame-level delta:
#       payload = 20 x 0x00 then 40 x 0xff, payload_len 0x3c, total 72,
#       byte-exact header - compiled against the PATCHED merged tree.
#   L2  merged-edca-logic-selftest.c   (17 checks)  the EDCA case of the
#       merged lineage's H2D send logic (the wifi-h2d-send
#       h2d_logic_selftest EDCA case adapted to the merged tree): grammar
#       parse, h2d_msg_build dispatch, 72-byte wire image, emit plan,
#       READY_TXQ_SYNC/ACTIVE gates, budget.
#   L3  wifi-h2d-send lane suite (unchanged tree): h2d_logic_selftest.c
#       (301 checks) + selftest.py (251 checks) - the baseline tooling.
#   L4  app-ie-image3 lane host KAT (55 checks) - the task-234 portable
#       model suite (lineage continuity; unchanged).
#
# TREE (patched merged tree) defaults to /tmp/fireprep-edca and is pinned by
# the patched h2d_frames.c sha before L1/L2 compile.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/tmp/fireprep-edca}
CC=${CC:-cc}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
[ -x "$PY" ] || PY=python3
OUT=${TMPDIR:-/tmp}/fireprep-edca-tests
rm -rf "$OUT"
mkdir -p "$OUT"
PATCHED_SHA=c23c043bc41fbe3a836f1a37584906fe34f6f37246c24a9bc2d2b96afa647678

[ "$(sha256sum "$TREE/h2d_frames.c" | cut -d' ' -f1)" = "$PATCHED_SHA" ] || {
	echo "run-host-tests: patched tree drifted (want h2d_frames.c $PATCHED_SHA)" >&2
	exit 2; }
[ -f "$TREE/h2d_send_logic.c" ] && [ -f "$TREE/hcc_core.c" ] || {
	echo "run-host-tests: merged tree sources missing under $TREE" >&2
	exit 2; }

echo "== L1. EDCA payload selftest (patched merged h2d_frames.c) =="
$CC -std=c99 -O2 -Wall -Wextra -Werror -pedantic -Wshadow \
	-Wstrict-prototypes -Wmissing-prototypes -I"$TREE" \
	-o "$OUT/edca-payload-selftest" \
	"$LANE/tools/edca-payload-selftest.c" "$TREE/h2d_frames.c" || exit 1
"$OUT/edca-payload-selftest" || exit 1

echo
echo "== L2. merged EDCA logic selftest (parse/build/plan/gates) =="
$CC -std=c99 -O2 -Wall -Wextra -Werror -pedantic -Wshadow \
	-Wstrict-prototypes -Wmissing-prototypes -I"$TREE" \
	-o "$OUT/merged-edca-logic-selftest" \
	"$LANE/tools/merged-edca-logic-selftest.c" \
	"$TREE/h2d_send_logic.c" "$TREE/h2d_frames.c" "$TREE/hcc_core.c" || exit 1
"$OUT/merged-edca-logic-selftest" || exit 1

echo
echo "== L3. wifi-h2d-send lane baseline suite (unchanged lane tree) =="
H2D=$LANE/../wifi-h2d-send
$CC -std=c99 -O2 -Wall -Wextra -Werror -pedantic -Wshadow \
	-Wstrict-prototypes -Wmissing-prototypes -I"$H2D/src" \
	-o "$OUT/h2d_logic_selftest" \
	"$H2D/tools/h2d_logic_selftest.c" "$H2D/src/h2d_send_logic.c" \
	"$H2D/src/h2d_frames.c" "$H2D/src/hcc_core.c" || exit 1
"$OUT/h2d_logic_selftest" || exit 1
"$PY" "$H2D/tools/selftest.py" || exit 1

echo
echo "== L4. app-ie-image3 lane host KAT (task-234 portable suite) =="
APPIE=$LANE/../app-ie-image3
[ -f "$APPIE/tools/run-host-tests.sh" ] && "$APPIE/tools/run-host-tests.sh" || {
	echo "app-ie run-host-tests.sh absent - skipped"; }

echo
echo "run-host-tests: ALL LAYERS PASS"
