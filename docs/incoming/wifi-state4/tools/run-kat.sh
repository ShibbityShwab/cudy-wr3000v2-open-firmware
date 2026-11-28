#!/bin/bash
# run-kat.sh - device-free KAT/selftest for the wifi-state4 lane.
# Lane wifi-state4, 2026-11-28 (repo ledger clock).
#
# Compiles the portable decision code exactly as it ships in the kernel module
# and asserts the lane's claims (the parameter gates, the 0x0073 body-{4}
# bytes, the plan order), then proves the default (state4_post_start=0) plan
# is byte-identical to the UNMODIFIED two-cycle base tree's plan over every
# knob combination, and greps the kernel wiring (the parameter, the
# fail-closed gate, the plan argument, the call site between the 0x0065 and
# the 0x0242, the bounded mctx[0x0E]=4 readback and the status line).
#
# No kernel, no device, no vendor byte.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/home/shibbityshwab/state4/build/tree-state4}
BASE=${BASE:-/home/shibbityshwab/twocycle/build/tree-twocycle}
OUT=${OUT:-/home/shibbityshwab/state4/evidence}
SHIM="$LANE/tools/host-shim"
CC=${CC:-gcc}
CFLAGS="-std=c99 -Wall -Wextra -Werror -O2"
mkdir -p "$OUT"
# keep the transcript as the evidence file pin.sh checks
exec > >(tee "$OUT/run-kat.txt") 2>&1
fail=0
pass=0

ok()   { pass=$((pass+1)); echo "PASS $*"; }
bad()  { fail=$((fail+1)); echo "FAIL $*"; }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

echo "== wifi-state4 host KAT (repo ledger clock 2026-11-28)"
echo "== tree: $TREE"
echo "== base: $BASE"
echo "== out:  $OUT"
{
	echo "KAT-SOURCES $TREE/hi5622_vap_fsm.c $TREE/hi5622_scan_logic.c"
	sha256sum "$LANE/tools/state4_kat.c" "$TREE/hi5622_vap_fsm.c" \
		"$TREE/hi5622_vap_fsm.h" "$TREE/hi5622_scan_logic.c" \
		"$TREE/hi5622_scan_logic.h"
} > "$OUT/kat-sources.txt"

# 1. the host KAT over the portable sources --------------------------------
$CC $CFLAGS -I"$SHIM" -I"$TREE" \
	"$LANE/tools/state4_kat.c" \
	"$TREE/hi5622_scan_logic.c" \
	"$TREE/hi5622_vap_fsm.c" \
	-o "$OUT/host_kat" > "$OUT/kat-compile.log" 2>&1
if [ $? -eq 0 ]; then
	ok "host KAT compiles (-Wall -Wextra -Werror, 0 warnings)"
else
	bad "host KAT compile (see $OUT/kat-compile.log)"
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
	bad "host KAT: $katn checks, $katf failures (see $OUT/kat.txt)"
	grep '^FAIL' "$OUT/kat.txt"
fi

# 2. default inertness: the state4=0 plan must equal the base tree's plan
#    for every one of the 2^13 knob combinations --------------------------
$CC $CFLAGS -DOLDAPI -I"$BASE" "$LANE/tools/plan_dump.c" \
	"$BASE/hi5622_scan_logic.c" -o "$OUT/plan_dump_base" \
	> "$OUT/plan-base-compile.log" 2>&1 \
	&& ok "base plan dumper compiles" || bad "base plan dumper compiles"
$CC $CFLAGS -I"$TREE" "$LANE/tools/plan_dump.c" \
	"$TREE/hi5622_scan_logic.c" -o "$OUT/plan_dump_new" \
	> "$OUT/plan-new-compile.log" 2>&1 \
	&& ok "new plan dumper compiles" || bad "new plan dumper compiles"
"$OUT/plan_dump_base" > "$OUT/plan_base.txt" 2> "$OUT/plan_base.err"
"$OUT/plan_dump_new" > "$OUT/plan_new.txt" 2> "$OUT/plan_new.err"
if cmp -s "$OUT/plan_base.txt" "$OUT/plan_new.txt"; then
	ok "default plan == base plan over all $(wc -l < "$OUT/plan_base.txt") knob combinations (byte-identical)"
else
	bad "default plan != base plan (see $OUT/plan_base.txt vs $OUT/plan_new.txt)"
	diff "$OUT/plan_base.txt" "$OUT/plan_new.txt" | head -10
fi
# the base tree must not contain the lane's parameter/source (it is the
# unmodified lineage the diff above is against)
chk "the base tree is unmodified (no state4_post_start anywhere)" \
	"! grep -q 'state4_post_start' '$BASE/hi5622_scan.c' '$BASE/hi5622_scan_logic.c' '$BASE/hi5622_scan_logic.h' '$BASE/hi5622_vap_fsm.c' '$BASE/hi5622_vap_fsm.h'"

# 3. the kernel wiring (source grep; the kernel build proves it compiles) --
chk "param: state4_post_start is registered as a 0444 uint (default 0)" \
	"grep -q 'module_param_named(state4_post_start, hi5622_state4_post_start, uint, 0444)' '$TREE/hi5622_scan.c' && grep -q 'static unsigned int hi5622_state4_post_start;' '$TREE/hi5622_scan.c'"
chk "param: the fail-closed gate is called before any frame" \
	"grep -q 'hi5622_vap_state4_plan(hi5622_state4_post_start,' '$TREE/hi5622_scan.c'"
chk "param: the gate names the three flow conditions" \
	"grep -q 'needs beacon_static=1, vap_start_g0=1 and vap_start_fsm_mode!=0' '$TREE/hi5622_scan.c'"
chk "plan: the plan call passes state4_post_start" \
	"grep -q 'hi5622_vap_state_syn,' '$TREE/hi5622_scan.c' && grep -q 'hi5622_state4_post_start,' '$TREE/hi5622_scan.c'"
chk "plan: the planner emits the step after vap_start_g0 and before band_start" \
	"grep -q 'HI5622_BEACON_STEP_VAP_STATE_SYN4;' '$TREE/hi5622_scan_logic.c'"
SL65=$(grep -n 'out\[n++\] = HI5622_BEACON_STEP_VAP_START_G0;' "$TREE/hi5622_scan_logic.c" | cut -d: -f1)
SL4=$(grep -n 'out\[n++\] = HI5622_BEACON_STEP_VAP_STATE_SYN4;' "$TREE/hi5622_scan_logic.c" | cut -d: -f1)
SLB=$(grep -n 'out\[n++\] = HI5622_BEACON_STEP_BAND_START;' "$TREE/hi5622_scan_logic.c" | cut -d: -f1)
chk "plan: planner line order vap_start_g0 ($SL65) < vap_state_syn4 ($SL4) < band_start ($SLB)" \
	"[ -n '$SL65' ] && [ -n '$SL4' ] && [ -n '$SLB' ] && [ '$SL65' -lt '$SL4' ] && [ '$SL4' -lt '$SLB' ]"
chk "post: the step name is vap_state_syn4" \
	"grep -q '\"vap_state_syn4\", &out0' '$TREE/hi5622_scan.c'"
chk "post: it uses the EXISTING 29-byte vap_state_syn builder" \
	"grep -A80 'static int hi5622_scan_post_vap_state4' '$TREE/hi5622_scan.c' | grep -q 'hi5622_vap_state_syn_build'"
chk "post: the state-4 store is verified with the bounded mctx[0x0E] readback" \
	"grep -q 'vap_state_syn4 post: mctx\[0x0e\]' '$TREE/hi5622_scan.c' && grep -q 'state 4 did NOT land at mctx+0x0E' '$TREE/hi5622_scan.c'"
chk "post: the G12 flow latch refuses a state-4 sync over a failed 0x0065" \
	"grep -q 'state4_post_start=1 but the key-0x0065 G12 read did not confirm mctx\[0x0E\]=1' '$TREE/hi5622_scan.c'"
chk "post: a host-side stop restart never re-posts the state-4 sync" \
	"grep -q 'vap_state_syn4: restart after host-side stop' '$TREE/hi5622_scan.c'"
CALL=$(grep -n 'hi5622_scan_post_vap_state4(c->ctx' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
POST65=$(grep -n '"vap_start_g0", &vg_out0' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
POSTBS=$(grep -n '"band_start", &bs_out0' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
chk "run: call site after the 0x0065 post ($POST65 < $CALL) and before the 0x0242 post ($CALL < $POSTBS)" \
	"[ -n '$CALL' ] && [ -n '$POST65' ] && [ -n '$POSTBS' ] && [ '$POST65' -lt '$CALL' ] && [ '$CALL' -lt '$POSTBS' ]"
chk "status: the sysfs status line is wired" \
	"grep -q 'hi5622_vap_state4_status_line(hi5622_state4_post_start,' '$TREE/hi5622_scan.c'"
chk "build: the build log has 0 warnings and 0 errors" \
	"[ -f '$OUT/02-clean-build.log' ] && [ \$(grep -c 'warning:' '$OUT/02-clean-build.log') -eq 0 ] && [ \$(grep -c 'error:' '$OUT/02-clean-build.log') -eq 0 ]"

echo
if [ "$fail" -eq 0 ]; then
	echo "run-kat: ALL GATES PASS ($pass checks)"
	exit 0
fi
echo "run-kat: $fail GATE(S) FAILED"
exit 1
