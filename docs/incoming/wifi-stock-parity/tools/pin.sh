#!/usr/bin/env bash
# wifi-stock-parity lane - pin gate (host-only; re-derives every pinned value).
# Every pin is a host-side fact: file sizes/sha256, ELF sections, module
# parameters, the .text hash, the patch hash, the KAT and the patch
# reproduction.  Nothing here needs (or touches) the router.
#
# THE STRIP PIN (the wifi-ap-mlme artifact's failure): the accepted apmlme
# module was deployed in a FULLY STRIPPED form (no .symtab/.strtab) and could
# not be load-time relocated.  This lane's deploy artifacts MUST keep
# .symtab; the strip-debug form is the only accepted stripped form.
set -u
LANE=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-stock-parity
TREE=${TREE:-/home/shibbityshwab/stockparity/tree}
KO=$TREE/hi5622_wifi.ko
UNS=/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.ko
DBG=/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
REPRO_KO=/home/shibbityshwab/stockparity/artifacts-repro/hi5622_wifi.stockparity.ko
PATCH=$LANE/patches/0001-wifi-stock-parity.patch
BASE=/home/shibbityshwab/apmlme/tree
CROSS=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
TMP=/home/shibbityshwab/stockparity/tmp/pin
EXPECT_SHA=52268834f3441cffb5285abc5cbafe90d26dd1d4aba618c6d97f498d0cccf8eb
EXPECT_SIZE=1761408
EXPECT_DBG_SHA=7e0b12094337b2845b8f6dde650153ff8a06afd95fe0dd007f06d21cb32bd3a7
EXPECT_DBG_SIZE=498464
EXPECT_TEXT=0b897abba51acb3c649ade2b4c01462e6105b1ca9516b377d4925771ba36143a
EXPECT_PATCH_SHA=428ddc30d40110733fdf22bae0a772a79f3c00659cc97391d34475a4097145cb
EXPECT_PATCH_FILES=14
EXPECT_PARAMS=89
EXPECT_KAT_PASS=116
BASE_TEXT=87055ecf079d69a32379db1100ab69527345ea3fbe3a08d494a4e9b4cd79c676
mkdir -p "$TMP"
pass=0; fail=0
ok()  { echo "PASS: $*"; pass=$((pass+1)); }
bad() { echo "FAIL: $*"; fail=$((fail+1)); }
need() { [ -f "$1" ] || { echo "FAIL: missing $1"; exit 1; }; }
need "$KO"; need "$UNS"; need "$DBG"; need "$PATCH"

# ---- the built module + the unstripped deploy form --------------------
got=$(sha256sum "$KO" | cut -d' ' -f1)
[ "$got" = "$EXPECT_SHA" ] && ok "lane build sha256 $got" || bad "lane build sha256 $got != $EXPECT_SHA (STOP)"
got=$(stat -c %s "$KO")
[ "$got" = "$EXPECT_SIZE" ] && ok "lane build size $got B" || bad "lane build size $got != $EXPECT_SIZE"
got=$(sha256sum "$UNS" | cut -d' ' -f1)
[ "$got" = "$EXPECT_SHA" ] && ok "unstripped deploy artifact sha256 (the kbuild output verbatim)" \
	|| bad "unstripped deploy artifact sha256 $got"
got=$(modinfo "$UNS" | grep -c '^parm:')
[ "$got" = "$EXPECT_PARAMS" ] && ok "parameter count $got (the 88-param apmlme lineage + stock_parity)" \
	|| bad "parameter count $got != $EXPECT_PARAMS"
modinfo -F vermagic "$UNS" | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8' && ok "vermagic" || bad "vermagic"
modinfo -F depends "$UNS" | grep -q '^cfg80211$' && ok "depends cfg80211" || bad "depends"
for p in stock_parity beacon_static vap_start_g0 set_mode_event vap_start_fsm_mode; do
	modinfo "$UNS" | grep -q "^parm: *$p:" && ok "param $p present" || bad "param $p missing"
done
# the strip-debug deploy form
got=$(sha256sum "$DBG" | cut -d' ' -f1)
[ "$got" = "$EXPECT_DBG_SHA" ] && ok "strip-debug deploy artifact sha256 $got" \
	|| bad "strip-debug deploy artifact sha256 $got != $EXPECT_DBG_SHA"
got=$(stat -c %s "$DBG")
[ "$got" = "$EXPECT_DBG_SIZE" ] && ok "strip-debug deploy artifact size $got B" || bad "strip-debug size $got"

# ---- THE STRIP GATE (the accepted apmlme artifact was dead on arrival) ----
for f in "$UNS" "$DBG"; do
	readelf -S "$f" 2>/dev/null | grep -q '\.symtab' \
		&& ok "$(basename "$f"): .symtab present (loadable)" \
		|| bad "$(basename "$f"): NO .symtab - the loader cannot relocate a module like this (the 7bd9efa2 failure mode)"
	nsym=$(nm "$f" 2>/dev/null | wc -l)
	[ "$nsym" -gt 0 ] && ok "$(basename "$f"): $nsym symbol table entries" \
		|| bad "$(basename "$f"): 0 symbols"
	nrel=$(readelf -r "$f" 2>/dev/null | grep -c 'R_ARM') || nrel=0
	[ "$nrel" -gt 0 ] && ok "$(basename "$f"): $nrel relocation records kept" \
		|| bad "$(basename "$f"): no relocation records"
done
if readelf -S "$DBG" 2>/dev/null | grep -q '\.debug_'; then
	bad "the strip-debug artifact still carries .debug_* sections"
else
	ok "strip-debug artifact has no .debug_* sections (the only accepted stripped form)"
fi
modinfo "$DBG" >/dev/null 2>&1 && ok "strip-debug artifact is a readable module" || bad "strip-debug modinfo"
# negative control: a FULL strip loses the symbol table (never deploy this)
"${CROSS}strip" -o "$TMP/fully-stripped.ko" "$KO" 2>/dev/null
if readelf -S "$TMP/fully-stripped.ko" 2>/dev/null | grep -q '\.symtab'; then
	bad "negative control: full strip kept a .symtab (unexpected)"
else
	ok "negative control: a full strip drops .symtab/.strtab ($(stat -c %s "$TMP/fully-stripped.ko") B) - exactly why the apmlme artifact 7bd9efa2 failed; never deploy this form"
fi
rm -f "$TMP/fully-stripped.ko"

# ---- the fire line: every parameter must exist in the built module ------
FL=$LANE/evidence/fire-line.txt
if [ -f "$FL" ]; then
	modinfo "$UNS" | sed -n 's/^parm:[[:space:]]*\([a-z0-9_]*\):.*/\1/p' | sort > "$TMP/params.txt"
	miss=0; nfl=0
	for kv in $(cat "$FL"); do
		n=${kv%%=*}; nfl=$((nfl+1))
		grep -qx "$n" "$TMP/params.txt" || { echo "  missing fire-line param: $n"; miss=$((miss+1)); }
	done
	[ "$miss" -eq 0 ] && ok "fire line: all $nfl parameters exist in the module" \
		|| bad "$miss fire-line parameter(s) missing"
	rm -f "$TMP/params.txt"
else
	echo "note: no evidence/fire-line.txt (fire-line parameter check skipped)"
fi

# ---- .text pin (the code the patch produces) ---------------------------
"${CROSS}objcopy" -O binary --only-section=.text "$UNS" "$TMP/text.bin" 2>/dev/null
got=$(sha256sum "$TMP/text.bin" | cut -d' ' -f1)
[ "$got" = "$EXPECT_TEXT" ] && ok ".text sha256 $got" || bad ".text sha256 $got != $EXPECT_TEXT"
rm -f "$TMP/text.bin"

# ---- patch pin + the patch touches only text sources -------------------
got=$(sha256sum "$PATCH" | cut -d' ' -f1)
[ "$got" = "$EXPECT_PATCH_SHA" ] && ok "patch sha256 $got" || bad "patch sha256 $got != $EXPECT_PATCH_SHA"
got=$(grep -c '^--- ' "$PATCH")
[ "$got" = "$EXPECT_PATCH_FILES" ] && ok "patch touches $got files" || bad "patch file count $got"
if grep -qE '^(Binary|GIT binary patch)' "$PATCH"; then
	bad "patch carries binary hunks (must be text only)"
else
	ok "patch is text-only (no vendor bytes)"
fi

# ---- the base lineage pin (the accepted apmlme artifact's .text) -------
if [ -f "$BASE/hi5622_wifi.ko" ]; then
	"${CROSS}objcopy" -O binary --only-section=.text "$BASE/hi5622_wifi.ko" "$TMP/base.text" 2>/dev/null
	got=$(sha256sum "$TMP/base.text" | cut -d' ' -f1)
	[ "$got" = "$BASE_TEXT" ] && ok "base lineage .text sha256 (the accepted apmlme 7bd9efa2 artifact's code)" \
		|| bad "base lineage .text $got != $BASE_TEXT"
	rm -f "$TMP/base.text"
else
	echo "note: base tree module absent - lineage .text not re-derived"
fi

# ---- the host KAT (the byte/order/default-identity vectors) -------------
if bash "$LANE/tools/run-kat.sh" > /home/shibbityshwab/stockparity/evidence/pin-kat.log 2>&1; then
	line=$(grep -o '[0-9]* passed, [0-9]* failed' /home/shibbityshwab/stockparity/evidence/pin-kat.log | head -1)
	got=$(grep -o '[0-9]* passed' /home/shibbityshwab/stockparity/evidence/pin-kat.log | head -1 | cut -d' ' -f1)
	[ "$got" = "$EXPECT_KAT_PASS" ] && ok "host KAT ($line)" || bad "host KAT passed $got != $EXPECT_KAT_PASS"
else
	bad "host KAT (see /home/shibbityshwab/stockparity/evidence/pin-kat.log)"
fi

# ---- the patch reproduction (text-identical rebuild) --------------------
if [ -f "$REPRO_KO" ] && [ -f "$KO" ]; then
	"${CROSS}objcopy" -O binary --only-section=.text "$REPRO_KO" "$TMP/r.text" 2>/dev/null
	"${CROSS}objcopy" -O binary --only-section=.text "$KO" "$TMP/l.text" 2>/dev/null
	a=$(sha256sum "$TMP/r.text" | cut -d' ' -f1); b=$(sha256sum "$TMP/l.text" | cut -d' ' -f1)
	[ "$a" = "$b" ] && ok "patch reproduction: .text identical to the lane build" \
		|| bad "patch reproduction: .text differs ($a vs $b)"
	rm -f "$TMP/r.text" "$TMP/l.text"
else
	echo "note: no repro artifact present (run tools/repro.sh to re-derive)"
fi

echo
echo "pin: $pass PASS / $fail FAIL"
[ "$fail" -eq 0 ] && echo "ALL PINS PASS" || { echo "PINS FAILED - STOP"; exit 1; }
