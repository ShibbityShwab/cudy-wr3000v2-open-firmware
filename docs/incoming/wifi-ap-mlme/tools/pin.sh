#!/usr/bin/env bash
# wifi-ap-mlme lane - pin gate (host-only; re-derives every pinned value).
set -u
LANE=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-ap-mlme
TREE=/home/shibbityshwab/apmlme/tree
ART=/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko
UNS=/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.unstripped.ko
REPRO=/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.repro.ko
PATCH=$LANE/patches/0001-wifi-ap-mlme.patch
EXPECT_SHA=7bd9efa247c3e1078aca12a461ca18a5ecbc9b760c74dbc530b9d348a521aacb
EXPECT_SIZE=332540
EXPECT_UNS_SHA=d771e3a2ab111d09423b628d304769364fbc412d3eb381a00abac9c33c20128e
EXPECT_PARAMS=88
EXPECT_PATCH_SHA=a6e2e438a1843b096dd5e485b540c1a660b57b150b2bb24b5797525a0aaadd6a
CROSS=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
TMP=/home/shibbityshwab/apmlme/tmp/pin-text.bin
pass=0; fail=0
ok()   { echo "PASS: $*"; pass=$((pass+1)); }
bad()  { echo "FAIL: $*"; fail=$((fail+1)); }
[ -f "$ART" ] || { echo "FAIL: artifact missing"; exit 1; }

got=$(sha256sum "$ART" | cut -d' ' -f1)
[ "$got" = "$EXPECT_SHA" ] && ok "artifact sha256 $got" || bad "artifact sha256 $got != $EXPECT_SHA (STOP)"
got=$(stat -c %s "$ART")
[ "$got" = "$EXPECT_SIZE" ] && ok "artifact size $got B" || bad "artifact size $got != $EXPECT_SIZE"
got=$(modinfo "$ART" | grep -c '^parm:')
[ "$got" = "$EXPECT_PARAMS" ] && ok "parameter count $got" || bad "parameter count $got != $EXPECT_PARAMS"
modinfo -F vermagic "$ART" | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8' && ok "vermagic" || bad "vermagic"
modinfo -F depends "$ART" | grep -q '^cfg80211$' && ok "depends cfg80211" || bad "depends"
for p in ap_mlme ap_mlme_user_cfg ap_mlme_verbose; do
	modinfo "$ART" | grep -q "^parm: *$p:" && ok "new param $p present" || bad "new param $p missing"
done
[ -f "$UNS" ] && [ "$(sha256sum "$UNS" | cut -d' ' -f1)" = "$EXPECT_UNS_SHA" ] \
	&& ok "unstripped artifact sha256" || bad "unstripped artifact sha256 (not deploy-critical)"
if [ -f "$UNS" ]; then
	"${CROSS}objcopy" -O binary --only-section=.text "$UNS" "$TMP" 2>/dev/null
	[ "$(sha256sum "$TMP" | cut -d' ' -f1)" = "87055ecf079d69a32379db1100ab69527345ea3fbe3a08d494a4e9b4cd79c676" ] \
		&& ok ".text sha256" || bad ".text sha256"
	rm -f "$TMP"
fi
[ "$(sha256sum "$PATCH" | cut -d' ' -f1)" = "$EXPECT_PATCH_SHA" ] \
	&& ok "patch sha256" || bad "patch sha256"
[ "$(grep -c '^--- ' "$PATCH")" -eq 10 ] && ok "patch touches 10 files" || bad "patch file count"
if [ -f "$REPRO" ]; then
	[ "$(sha256sum "$REPRO" | cut -d' ' -f1)" = "$EXPECT_SHA" ] \
		&& ok "reproduction artifact identical to the fire artifact" \
		|| bad "reproduction artifact differs"
else
	echo "note: no repro artifact present (run the patch reproduction to re-derive)"
fi
# fire line: every parameter must exist in the built module
FL=/home/shibbityshwab/apmlme/evidence/fire-line.txt
if [ -f "$FL" ]; then
	modinfo "$ART" | sed -n 's/^parm:[[:space:]]*\([a-z0-9_]*\):.*/\1/p' | sort > /home/shibbityshwab/apmlme/evidence/params-new.txt
	miss=0
	for kv in $(cat "$FL"); do
		n=${kv%%=*}
		grep -qx "$n" /home/shibbityshwab/apmlme/evidence/params-new.txt || { echo "  missing param: $n"; miss=$((miss+1)); }
	done
	[ "$miss" -eq 0 ] && ok "fire-line parameters all exist" || bad "$miss fire-line parameter(s) missing"
fi
# the host KAT (re-runs the byte-layout checks)
if bash "$LANE/tools/run-kat.sh" >/home/shibbityshwab/apmlme/evidence/pin-kat.log 2>&1; then
	ok "host KAT ($(grep -o '[0-9]* passed, [0-9]* failed' /home/shibbityshwab/apmlme/evidence/pin-kat.log | head -1))"
else
	bad "host KAT (see /home/shibbityshwab/apmlme/evidence/pin-kat.log)"
fi

echo
echo "pin: $pass PASS / $fail FAIL"
[ "$fail" -eq 0 ] && echo "ALL PINS PASS" || { echo "PINS FAILED - STOP"; exit 1; }
