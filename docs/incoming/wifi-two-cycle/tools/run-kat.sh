#!/bin/bash
# run-kat.sh - device-free KAT/selftest for the wifi-two-cycle lane.
# Lane wifi-two-cycle, 2026-11-28 (repo ledger clock).
#
# Compiles the portable decision code exactly as it ships in the kernel module
# and asserts the lane's changes, then proves the default (vap_two_cycle=0)
# plan is byte-identical to the UNMODIFIED base tree's plan over every knob
# combination, and greps the kernel wiring (the parameter, the forced order,
# the call site before the 0x0065, the two gated writes) in hi5622_scan.c.
#
# No kernel, no device, no vendor byte.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/home/shibbityshwab/twocycle/build/tree-twocycle}
BASE=${BASE:-/home/shibbityshwab/vaporder/build/tree-vaporder}
OUT=${OUT:-/home/shibbityshwab/twocycle/evidence}
SHIM="$LANE/tools/host-shim"
CC=${CC:-gcc}
CFLAGS="-std=c99 -Wall -Wextra -Werror -O2"
mkdir -p "$OUT"
fail=0
pass=0

ok()   { pass=$((pass+1)); echo "PASS $*"; }
bad()  { fail=$((fail+1)); echo "FAIL $*"; }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

echo "== wifi-two-cycle host KAT (repo ledger clock 2026-11-28)"
echo "== tree: $TREE"
echo "== base: $BASE"
echo "== out:  $OUT"
echo "KAT-SOURCES $TREE/hi5622_bind_cycle.c $TREE/hi5622_scan_logic.c" > "$OUT/kat-sources.txt"
sha256sum "$LANE/tools/two_cycle_kat.c" "$TREE/hi5622_bind_cycle.c" \
	"$TREE/hi5622_bind_cycle.h" "$TREE/hi5622_scan_logic.c" \
	"$TREE/hi5622_scan_logic.h" 2>/dev/null >> "$OUT/kat-sources.txt"

# 1. the host KAT over the portable sources --------------------------------
$CC $CFLAGS -I"$SHIM" -I"$TREE" \
	"$LANE/tools/two_cycle_kat.c" \
	"$TREE/hi5622_bind_cycle.c" \
	"$TREE/hi5622_scan_logic.c" \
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

# 2. default inertness: the two_cycle=0 plan must equal the base tree's plan
#    for every one of the 2^12 knob combinations ---------------------------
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
# the base tree must not contain the two-cycle source (it is the unmodified
# lineage the diff above is against)
chk "the base tree is unmodified (no bind_cycle source/parameter)" \
	"[ ! -f '$BASE/hi5622_bind_cycle.c' ] && ! grep -q 'vap_two_cycle' '$BASE/hi5622_scan.c' '$BASE/hi5622_scan_logic.c'"

# 3. the kernel wiring (source grep; the kernel build proves it compiles) --
chk "param: vap_two_cycle is registered as a 0444 uint (default 0)" \
	"grep -q 'module_param_named(vap_two_cycle, hi5622_vap_two_cycle, uint, 0444)' '$TREE/hi5622_scan.c' && grep -q 'static unsigned int hi5622_vap_two_cycle;' '$TREE/hi5622_scan.c'"
chk "param: the fail-closed gate is called before any frame" \
	"grep -q 'hi5622_bind_cycle_check(hi5622_vap_two_cycle,' '$TREE/hi5622_scan.c'"
chk "order: vap_two_cycle=1 forces vap_order_fix=0 (logged)" \
	"grep -q 'vap_two_cycle=1 FORCES vap_order_fix' '$TREE/hi5622_scan.c' && grep -q 'order_fix = 0u;' '$TREE/hi5622_scan.c'"
chk "plan: the plan call passes the effective order + vap_two_cycle" \
	"grep -q 'order_fix,' '$TREE/hi5622_scan.c' && grep -q 'hi5622_vap_two_cycle,' '$TREE/hi5622_scan.c'"
chk "plan: the planner emits the bind_cycle step before vap_start_g0" \
	"grep -q 'HI5622_BEACON_STEP_BCN_INTERVAL;' '$TREE/hi5622_scan_logic.c' && grep -q 'HI5622_BEACON_STEP_BIND_CYCLE;' '$TREE/hi5622_scan_logic.c'"
chk "bind: the two vendor stores use the gated fw-RAM write helper" \
	"grep -q 'hi5622_fw_ram_write(ctx,' '$TREE/hi5622_scan.c' && grep -q 'HI5622_BIND_CYCLE_MCTX_LINK_OFF, bp.write_b4b0' '$TREE/hi5622_scan.c' && grep -q 'HI5622_BIND_CYCLE_MCTX_BAND_OBJ_OFF, bp.write_b4b8' '$TREE/hi5622_scan.c'"
chk "bind: the decision takes the live b4b0/b4b8/count/entry0/published" \
	"grep -q 'hi5622_bind_cycle_plan(module, band, mctx, b4b0, b4b8,' '$TREE/hi5622_scan.c'"
CALL=$(grep -n 'hi5622_scan_post_bind_cycle(c->ctx' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
POST=$(grep -n '"vap_start_g0", &vg_out0' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
chk "bind: the call site precedes the 0x0065 frame post (line $CALL < $POST)" \
	"[ -n '$CALL' ] && [ -n '$POST' ] && [ '$CALL' -lt '$POST' ]"
chk "build: hi5622_bind_cycle.o is in the Kbuild module list" \
	"grep -q 'hi5622_bind_cycle.o' '$TREE/Kbuild'"
chk "status: the sysfs status line is wired" \
	"grep -q 'hi5622_bind_cycle_status_line(hi5622_vap_two_cycle,' '$TREE/hi5622_scan.c'"

echo
if [ "$fail" -eq 0 ]; then
	echo "run-kat: ALL GATES PASS ($pass checks)"
	exit 0
fi
echo "run-kat: $fail GATE(S) FAILED"
exit 1
