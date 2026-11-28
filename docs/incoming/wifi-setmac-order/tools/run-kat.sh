#!/bin/bash
# run-kat.sh - device-free KAT/selftest for the wifi-setmac-order lane.
# Lane wifi-setmac-order, 2026-11-28 (repo ledger clock).
#
# Compiles the portable decision code exactly as it ships in the kernel
# module and asserts the lane's claims (the post-bind parameter gates, the
# plan ordering, the CA 0xF4744 gate values and the admission-row encoding),
# proves the default (set_mac_post_bind=0) plan is byte-identical to the
# UNMODIFIED wifi-two-cycle tree's plan over every knob combination, and
# greps the kernel wiring in hi5622_scan.c / hi5622_scan_logic.c.
#
# No kernel, no device, no vendor byte.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/home/shibbityshwab/setmacorder/build/tree-setmacorder}
BASE=${BASE:-/home/shibbityshwab/twocycle/build/tree-twocycle}
OUT=${OUT:-/home/shibbityshwab/setmacorder/evidence}
SHIM="$LANE/tools/host-shim"
CC=${CC:-gcc}
CFLAGS="-std=c99 -Wall -Wextra -Werror -O2"
mkdir -p "$OUT"
fail=0
pass=0

ok()   { pass=$((pass+1)); echo "PASS $*"; }
bad()  { fail=$((fail+1)); echo "FAIL $*"; }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

echo "== wifi-setmac-order host KAT (repo ledger clock 2026-11-28)"
echo "== tree: $TREE"
echo "== base: $BASE"
echo "== out:  $OUT"
{
	echo "KAT-SOURCES $TREE/hi5622_vap_set_mac.c $TREE/hi5622_scan_logic.c $TREE/hi5622_bind_cycle.c"
	sha256sum "$LANE/tools/setmac_order_kat.c" "$TREE/hi5622_vap_set_mac.c" \
		"$TREE/hi5622_vap_set_mac.h" "$TREE/hi5622_scan_logic.c" \
		"$TREE/hi5622_scan_logic.h" "$TREE/hi5622_bind_cycle.c" \
		"$TREE/hi5622_bind_cycle.h" 2>/dev/null
} > "$OUT/kat-sources.txt"

# 1. the host KAT over the portable sources --------------------------------
$CC $CFLAGS -I"$SHIM" -I"$TREE" \
	"$LANE/tools/setmac_order_kat.c" \
	"$TREE/hi5622_vap_set_mac.c" \
	"$TREE/hi5622_scan_logic.c" \
	"$TREE/hi5622_bind_cycle.c" \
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

# 2. default inertness: the set_mac_post_bind=0 plan must equal the
#    unmodified wifi-two-cycle tree's plan for every knob combination ------
$CC $CFLAGS -DOLDAPI -I"$BASE" "$LANE/tools/plan_dump.c" \
	"$BASE/hi5622_scan_logic.c" -o "$OUT/plan_dump_base" \
	> "$OUT/plan-base-compile.log" 2>&1 \
	&& ok "base (wifi-two-cycle) plan dumper compiles" \
	|| bad "base plan dumper compiles"
$CC $CFLAGS -I"$TREE" "$LANE/tools/plan_dump.c" \
	"$TREE/hi5622_scan_logic.c" -o "$OUT/plan_dump_new" \
	> "$OUT/plan-new-compile.log" 2>&1 \
	&& ok "new plan dumper compiles" || bad "new plan dumper compiles"
$CC $CFLAGS -DSET_TWO_CYCLE=1u -DSET_MAC_POST_BIND=1u -I"$TREE" "$LANE/tools/plan_dump.c" \
	"$TREE/hi5622_scan_logic.c" -o "$OUT/plan_dump_postbind" \
	> "$OUT/plan-postbind-compile.log" 2>&1 \
	&& ok "post-bind plan dumper compiles" || bad "post-bind plan dumper compiles"
"$OUT/plan_dump_base" > "$OUT/plan_base.txt" 2> "$OUT/plan_base.err"
"$OUT/plan_dump_new" > "$OUT/plan_new.txt" 2> "$OUT/plan_new.err"
"$OUT/plan_dump_postbind" > "$OUT/plan_postbind.txt" 2> "$OUT/plan_postbind.err"
if cmp -s "$OUT/plan_base.txt" "$OUT/plan_new.txt"; then
	ok "default plan (set_mac_post_bind=0) == the wifi-two-cycle plan over all $(wc -l < "$OUT/plan_base.txt") knob combinations (byte-identical)"
else
	bad "default plan != the wifi-two-cycle plan (see plan_base.txt vs plan_new.txt)"
	diff "$OUT/plan_base.txt" "$OUT/plan_new.txt" | head -10
fi
chk "the post-bind matrix emits vap_set_mac_bind (the new step is reachable in the plan dump)" \
	"grep -q 'bind_cycle vap_set_mac_bind' '$OUT/plan_postbind.txt'"
# the base tree must not know the parameter (it is the unmodified lineage)
chk "the base tree is unmodified (no set_mac_post_bind source/parameter)" \
	"! grep -q 'set_mac_post_bind' '$BASE/hi5622_scan.c' '$BASE/hi5622_scan_logic.c' '$BASE/hi5622_scan_logic.h' '$BASE/hi5622_vap_set_mac.c' '$BASE/hi5622_vap_set_mac.h'"

# 3. the kernel wiring (source grep; the kernel build proves it compiles) --
chk "param: set_mac_post_bind is registered as a 0444 uint (default 0)" \
	"grep -q 'module_param_named(set_mac_post_bind, hi5622_set_mac_post_bind, uint, 0444)' '$TREE/hi5622_scan.c' && grep -q 'static unsigned int hi5622_set_mac_post_bind;' '$TREE/hi5622_scan.c'"
chk "param: the fail-closed gate is called before any frame" \
	"grep -q 'hi5622_vap_set_mac_post_bind_check(hi5622_set_mac_post_bind,' '$TREE/hi5622_scan.c'"
chk "param: the rung warns when armed (the bench reads the intent from dmesg)" \
	"grep -q 'set_mac_post_bind=1 - the key-0x0000 set_mac is re-posted AFTER the bind_cycle' '$TREE/hi5622_scan.c'"
chk "plan: the plan call passes the new parameter" \
	"grep -q 'hi5622_set_mac_post_bind,' '$TREE/hi5622_scan.c'"
chk "plan: the planner emits vap_set_mac_bind after bind_cycle under the fail-closed condition" \
	"grep -q 'set_mac_post_bind == HI5622_BEACON_SET_MAC_POST_BIND_MAX' '$TREE/hi5622_scan_logic.c' && grep -q 'HI5622_BEACON_STEP_VAP_SET_MAC_POST_BIND;' '$TREE/hi5622_scan_logic.c'"
chk "gate: the decision takes the live mode byte and both bind words" \
	"grep -q 'hi5622_vap_set_mac_post_bind_plan(mctx, bandobj, vap_object,' '$TREE/hi5622_scan.c' && grep -q 'HI5622_VAP_SET_MAC_MCTX_LINK_OFF' '$TREE/hi5622_scan.c' && grep -q 'HI5622_VAP_SET_MAC_MCTX_BAND_OBJ_OFF' '$TREE/hi5622_scan.c'"
chk "gate: the temporary mode-2 window goes through the gated firmware-RAM write and is verified" \
	"grep -q 'HI5622_VAP_SET_MAC_MODE_RECORD <<' '$TREE/hi5622_scan.c' && grep -q 'hi5622_fw_ram_write(ctx,' '$TREE/hi5622_scan.c'"
chk "gate: the mode byte is restored before the 0x0065 (a failed restore aborts)" \
	"grep -q 'pbp.restore_mode' '$TREE/hi5622_scan.c' && grep -q 'create-mode byte RESTORED to gate3e9' '$TREE/hi5622_scan.c'"
chk "frame: the post-bind post reuses the single wire path with its own label" \
	"grep -q '\"vap_set_mac_bind\", &out0' '$TREE/hi5622_scan.c'"
chk "readback: the admission row + the bucket link are read and compared" \
	"grep -q 'hi5622_vap_set_mac_admission_bucket_ca(mac)' '$TREE/hi5622_scan.c' && grep -q 'link_ok' '$TREE/hi5622_scan.c'"
chk "status: the sysfs status line is wired" \
	"grep -q 'hi5622_vap_set_mac_post_bind_status_line(' '$TREE/hi5622_scan.c'"
chk "build: no new object (Kbuild unchanged vs the wifi-two-cycle tree)" \
	"cmp -s '$TREE/Kbuild' '$BASE/Kbuild'"
chk "h: the body6 accessor is used by the gate check (the persistent mode 2 is refused)" \
	"grep -q 'hi5622_vap_add_body6_get()' '$TREE/hi5622_scan.c'"
CALL_BIND=$(grep -n 'hi5622_scan_post_bind_cycle(c->ctx' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
CALL_NEW=$(grep -n 'hi5622_scan_post_set_mac_post_bind(' "$TREE/hi5622_scan.c" | tail -1 | cut -d: -f1)
POST0065=$(grep -n '"vap_start_g0", &vg_out0' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
chk "order: bind_cycle call < post-bind set_mac call < the 0x0065 frame post (lines $CALL_BIND < $CALL_NEW < $POST0065)" \
	"[ -n '$CALL_BIND' ] && [ -n '$CALL_NEW' ] && [ -n '$POST0065' ] && [ '$CALL_BIND' -lt '$CALL_NEW' ] && [ '$CALL_NEW' -lt '$POST0065' ]"
CHECKLN=$(grep -n 'hi5622_vap_set_mac_post_bind_check(hi5622_set_mac_post_bind,' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
PLANLN=$(grep -n 'hi5622_beacon_plan(1u, hi5622_beacon_vap_start' "$TREE/hi5622_scan.c" | head -1 | cut -d: -f1)
chk "order: the fail-closed gate runs before the plan/frames (lines $CHECKLN < $PLANLN)" \
	"[ -n '$CHECKLN' ] && [ -n '$PLANLN' ] && [ '$CHECKLN' -lt '$PLANLN' ]"

echo
if [ "$fail" -eq 0 ]; then
	echo "run-kat: ALL GATES PASS ($pass checks)"
	exit 0
fi
echo "run-kat: $fail GATE(S) FAILED"
exit 1
