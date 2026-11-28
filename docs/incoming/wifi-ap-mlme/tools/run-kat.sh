#!/usr/bin/env bash
# wifi-ap-mlme lane - host KAT + the build/pin gates.  HOST-ONLY.
# The KAT compiles the SAME portable sources the kernel module compiles.
set -u
LANE=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-ap-mlme
TREE=/home/shibbityshwab/apmlme/tree
OUT="$LANE/evidence"
BIN=/home/shibbityshwab/apmlme/tools/host_kat
mkdir -p "$OUT"

echo "== wifi-ap-mlme KAT ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
echo "== KAT compile"
cc_ok=0
gcc -std=c99 -Wall -Wextra -Werror -O2 -I"$TREE" \
	"$LANE/tools/apmlme_kat.c" \
	"$TREE/hi5622_ap_mlme_logic.c" \
	"$TREE/hi5622_sta_ops_logic.c" \
	"$TREE/hi5622_mgmt_logic.c" \
	-o "$BIN" > "$OUT/kat-compile.log" 2>&1 && cc_ok=1
if [ "$cc_ok" -ne 1 ]; then
	echo "FAIL: KAT compile"
	cat "$OUT/kat-compile.log"
	exit 1
fi
echo "KAT compile: PASS (0 warnings)"
"$BIN" | tee "$OUT/kat.txt"
rc=${PIPESTATUS[0]}
[ "$rc" -eq 0 ] || { echo "FAIL: KAT"; exit 1; }
echo "KAT: PASS"

# ---- default identity: ap_mlme=0 is the compiled default ----
src_gate=$(grep -c '^unsigned int hi5622_ap_mlme;$' "$TREE/hi5622_ap_mlme.c")
src_parm=$(grep -c 'module_param_named(ap_mlme, hi5622_ap_mlme' "$TREE/hi5622_ap_mlme.c")
first=$((0))
if grep -q 'if (!hap_mlme_gate(hi5622_ap_mlme))' "$TREE/hi5622_ap_mlme.c"; then
	first=1
fi
echo "default-identity: uninitialised variable=$src_gate (want 1), param=$src_parm (want 1), first-branch gate=$first (want 1)"
[ "$src_gate" -eq 1 ] && [ "$src_parm" -eq 1 ] && [ "$first" -eq 1 ] \
	|| { echo "FAIL: default identity"; exit 1; }
echo "default identity: PASS (ap_mlme defaults to 0; the deliver hook's first branch is the gate)"
