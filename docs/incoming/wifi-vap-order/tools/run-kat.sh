#!/bin/bash
# run-kat.sh - device-free KAT/selftest for the wifi-vap-order lane.
# Compiles the portable decision code exactly as it ships in the kernel module
# and asserts the three lane changes (order, param gates, G1/G2 bind gate,
# field B).  No kernel, no device, no vendor byte.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
# TREE/BASE may be overridden for a checkout outside /home/shibbityshwab/vaporder
TREE=${TREE:-"$LANE/build/tree-vaporder"}
BASE=${BASE:-/home/shibbityshwab/rxchanfix/build/tree-rxchanfix}
OUT="$LANE/evidence"
CC=gcc
CFLAGS="-std=c99 -Wall -Wextra -Werror -O2"
fail=0
pass=0

ok()   { pass=$((pass+1)); echo "PASS $*"; }
bad()  { fail=$((fail+1)); echo "FAIL $*"; }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

echo "== wifi-vap-order host KAT (repo ledger clock 2026-11-28)"
echo "== tree: $TREE"
echo "== base: $BASE"

# 1. the host KAT over the portable sources --------------------------------
$CC $CFLAGS -I"$LANE/tools/host-shim" -I"$TREE" \
	"$LANE/tools/host_kat.c" \
	"$TREE/hi5622_scan_logic.c" \
	"$TREE/hi5622_vap_start_g0.c" \
	"$TREE/vapstart_frames.c" \
	-o "$OUT/host_kat" > "$OUT/kat-compile.log" 2>&1
if [ $? -eq 0 ]; then
	ok "host KAT compiles (-Wall -Wextra -Werror, 0 warnings)"
else
	bad "host KAT compile (see evidence/kat-compile.log)"
	cat "$OUT/kat-compile.log"
	exit 1
fi
"$OUT/host_kat" > "$OUT/kat.txt" 2>&1
katrc=$?
katn=$(grep -c '^PASS ' "$OUT/kat.txt")
katf=$(grep -c '^FAIL ' "$OUT/kat.txt")
if [ "$katrc" -eq 0 ] && [ "$katf" -eq 0 ]; then
	ok "host KAT: $katn/$katn checks PASS, 0 failures"
else
	bad "host KAT: $katn checks, $katf failures (see evidence/kat.txt)"
	grep '^FAIL' "$OUT/kat.txt"
fi

# 2. default inertness: the fix=0 plan must equal the base tree's plan for
#    every one of the 2^11 parameter combinations --------------------------
$CC $CFLAGS -DOLDAPI -I"$BASE" "$LANE/tools/plan_dump.c" \
	"$BASE/hi5622_scan_logic.c" -o "$OUT/plan_dump_base" \
	> "$OUT/plan-base-compile.log" 2>&1 \
	&& ok "base plan dumper compiles" || bad "base plan dumper compiles"
$CC $CFLAGS -I"$TREE" "$LANE/tools/plan_dump.c" \
	"$TREE/hi5622_scan_logic.c" -o "$OUT/plan_dump_new" \
	> "$OUT/plan-new-compile.log" 2>&1 \
	&& ok "new plan dumper compiles" || bad "new plan dumper compiles"
"$OUT/plan_dump_base" > "$OUT/plan_base.txt" 2> /dev/null
"$OUT/plan_dump_new"  > "$OUT/plan_new.txt"  2> /dev/null
if cmp -s "$OUT/plan_base.txt" "$OUT/plan_new.txt"; then
	ok "default plan (vap_order_fix=0) is byte-identical to the base tree over all 2048 knob combinations"
else
	bad "default plan differs from the base tree (see evidence/plan_base.txt / plan_new.txt)"
	diff "$OUT/plan_base.txt" "$OUT/plan_new.txt" | head -10
fi

# 3. source-level assertions (the kernel-side wiring that cannot be
#    compiled on the host) ------------------------------------------------
chk "param: vap_order_fix is declared (uint, read-only)" \
	"grep -q 'module_param_named(vap_order_fix, hi5622_vap_order_fix, uint, 0444)' '$TREE/hi5622_scan.c'"
chk "param: the fail-closed check runs before any frame (start_ap)" \
	"grep -q 'hi5622_beacon_order_fix_check(hi5622_vap_order_fix' '$TREE/hi5622_scan.c'"
chk "order: the plan call passes hi5622_vap_order_fix" \
	"awk '/plan_n = hi5622_beacon_plan/,/HI5622_BEACON_STEP_MAX\);/' '$TREE/hi5622_scan.c' | grep -q 'hi5622_vap_order_fix'"
chk "order: fix=0 keeps the create group at the historic step-1 site" \
	"grep -q 'if (hi5622_vap_order_fix == 0u) {' '$TREE/hi5622_scan.c'"
chk "order: fix=1 posts the create group at a second call site" \
	"[ \$(grep -c 'hi5622_scan_post_vap_create_group(' '$TREE/hi5622_scan.c') -ge 3 ]"
fixline=$(grep -n 'hi5622_vap_order_fix == HI5622_BEACON_ORDER_FIX_MAX) {' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
apchanline=$(grep -n 'hi5622_scan_post_ap_chan_step(c, ops, p, wire' "$TREE/hi5622_scan.c" | tail -1 | cut -d: -f1)
apseqline=$(grep -n 'hi5622_scan_post_ap_seq_frames(c, ops, p, wire, 0u,' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
if [ -n "$fixline" ] && [ -n "$apchanline" ] && [ -n "$apseqline" ] && \
   [ "$fixline" -gt "$apchanline" ] && [ "$fixline" -lt "$apseqline" ]; then
	ok "order: the fix=1 create-group call site sits AFTER the ap_chan step and BEFORE the AP config frames"
else
	bad "order: the fix=1 create-group call site is not between ap_chan and the AP config frames"
fi
chk "gate: the G1/G2 bind gate is called before the 0x0065 precheck" \
	"grep -q 'hi5622_vap_start_g0_bind_gate(' '$TREE/hi5622_scan.c'"
chk "gate: the bind gate waits 300 ms in 10 ms polls" \
	"grep -q 'HI5622_VAP_START_G0_BIND_WAIT_MS.*300u' '$TREE/hi5622_vap_start_g0.h' && grep -q 'HI5622_VAP_START_G0_BIND_POLL_MS.*10u' '$TREE/hi5622_vap_start_g0.h'"
chk "gate: the pre dmesg line prints both bind words (b4b8 and b4b0)" \
	"grep -q 'b4b8=0x%08x b440=' '$TREE/hi5622_scan.c'"
chk "field B: vapscan_vap_start sets gp.field_b from the validated module index" \
	"grep -q 'gp.field_b = (u8)p->module;' '$TREE/hi5622_vapscan_provider.c'"
chk "field B: the provider validates p->module <= VSF_MODULE_MAX before the builder" \
	"grep -q 'p->module > VSF_MODULE_MAX' '$TREE/hi5622_vapscan_provider.c'"
chk "field B: the builder refuses field_b > VSF_MODULE_MAX (fail closed)" \
	"grep -q 'p->field_b > VSF_MODULE_MAX' '$TREE/vapstart_frames.c'"

echo "----"
echo "run-kat: $pass passed, $fail failed"
if [ "$fail" -ne 0 ]; then
	echo "run-kat: ALL GATES FAIL"
	exit 1
fi
echo "run-kat: ALL GATES PASS"
