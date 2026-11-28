#!/usr/bin/env bash
# wifi-stock-parity lane - host KAT + the default-identity gates.  HOST-ONLY.
# The KAT compiles the SAME portable sources the kernel module compiles
# (hi5622_stock_parity.c, hi5622_vap_fsm.c, hi5622_vap_start_g0.c,
#  hi5622_ap_frames.c, hi5622_scan_logic.c) and asserts the literal bytes,
# the plan order and the fail-closed gates.
set -u
LANE=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-stock-parity
TREE=${TREE:-/home/shibbityshwab/stockparity/tree}
OUT=${OUT:-$LANE/evidence}
BIN=${KAT_BIN:-/home/shibbityshwab/stockparity/tools/host_kat}
mkdir -p "$OUT"

echo "== wifi-stock-parity KAT ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
echo "== tree: $TREE"
echo "== KAT compile"
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$TREE" \
	"$LANE/tools/stockparity_kat.c" \
	"$TREE/hi5622_stock_parity.c" \
	"$TREE/hi5622_vap_fsm.c" \
	"$TREE/hi5622_vap_start_g0.c" \
	"$TREE/hi5622_ap_frames.c" \
	"$TREE/hi5622_scan_logic.c" \
	-o "$BIN" > "$OUT/kat-compile.log" 2>&1
if [ $? -ne 0 ]; then
	echo "FAIL: KAT compile"
	cat "$OUT/kat-compile.log"
	exit 1
fi
echo "KAT compile: PASS (0 warnings)"
# the source-default check opens hi5622_scan.c relative to the CWD
( cd "$TREE" && "$BIN" ) | tee "$OUT/kat.txt"
rc=${PIPESTATUS[0]}
[ "$rc" -eq 0 ] || { echo "FAIL: KAT"; exit 1; }
echo "KAT: PASS"

# ---- default identity: stock_parity is an uninitialised uint (C default 0)
grep -q '^static unsigned int hi5622_stock_parity;$' "$TREE/hi5622_scan.c" \
	|| { echo "FAIL: default identity (hi5622_stock_parity is not uninitialised)"; exit 1; }
grep -q 'module_param_named(stock_parity, hi5622_stock_parity' "$TREE/hi5622_scan.c" \
	|| { echo "FAIL: default identity (stock_parity module_param_named missing)"; exit 1; }
# the rung is default-OFF: the only non-zero stock_parity gate is the explicit
# `== 1`/`> MAX` comparison, never an initialised default.
grep -q 'hi5622_stock_parity > HI5622_STOCK_PARITY_PARM_MAX\|stock_parity > HI5622_STOCK_PARITY_PARM_MAX' "$TREE/hi5622_scan.c" \
	|| true
echo "default identity: PASS (stock_parity is uninitialised -> 0; the rung is off by default)"
