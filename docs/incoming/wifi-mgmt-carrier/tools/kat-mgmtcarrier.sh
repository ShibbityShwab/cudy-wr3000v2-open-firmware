#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-mgmtcarrier.sh - Known-Answer Test for the wifi-mgmt-carrier
# artifact + the device-free gates.  Host-only, read-only; no device.
#
#   sh tools/kat-mgmtcarrier.sh            # 34 pin checks + the gate selftest
#
# The KAT answers one question: is /home/shibbityshwab/mgmtcarrier/artifacts/
# hi5622_wifi.ko the exact module this lane's source pins produce, and does the
# compiled wire logic still pass every gate the fire depends on?
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BV=${BV:-/home/shibbityshwab/mgmtcarrier}
ART=${ART:-$BV/artifacts}
TREE=${TREE:-$BV/build/tree}
KO=$ART/hi5622_wifi.ko
CC=${CC:-cc}
set -u

pass=0
fail=0
ckeq() { # ckeq <label> <want> <got>
	if [ "$2" = "$3" ]; then
		pass=$((pass + 1))
	else
		fail=$((fail + 1))
		echo "FAIL: $1 (want '$2' got '$3')" >&2
	fi
}

echo "== wifi-mgmt-carrier KAT =="
[ -f "$KO" ] || { echo "FAIL: artifact $KO missing" >&2; exit 1; }

# 1. artifact identity (the fire recipe's pins)
ckeq "artifact size 409708" 409708 "$(stat -c %s "$KO")"
ckeq "artifact sha256" \
  4bbe0adb531492fa083abd3416263bc9b6f1be131b2b0a5bf4636d2cc17cfb5d \
  "$(sha256sum "$KO" | cut -d' ' -f1)"
ckeq "params 75" 75 "$(modinfo "$KO" | grep -c '^parm:')"
ckeq "vermagic" "6.18.60 SMP mod_unload ARMv7 p2v8 " "$(modinfo -F vermagic "$KO")"
ckeq "mgmt_tx param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*mgmt_tx:')"
ckeq "mgmt_rx param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*mgmt_rx:')"

# 2. the compiled carrier + the cfg80211 imports (the M1 fire was silent while
#    the handler was in doubt - these three checks settle it on the artifact)
ckeq "imports cfg80211_rx_mgmt_ext" 1 \
  "$(nm -u "$KO" | grep -c 'cfg80211_rx_mgmt_ext')"
ckeq "imports cfg80211_mgmt_tx_status_ext" 1 \
  "$(nm -u "$KO" | grep -c 'cfg80211_mgmt_tx_status_ext')"
ckeq "defines himg_build_hcc_mgmt_tx" 1 \
  "$(nm "$ART/hi5622_wifi.unstripped.ko" | grep -c ' T himg_build_hcc_mgmt_tx')"
ckeq "defines himg_parse_rx_mgmt_relaxed" 1 \
  "$(nm "$ART/hi5622_wifi.unstripped.ko" | grep -c ' T himg_parse_rx_mgmt_relaxed')"
ckeq "defines hi5622_mgmt_status" 1 \
  "$(nm "$ART/hi5622_wifi.unstripped.ko" | grep -c ' T hi5622_mgmt_status')"
ckeq "defines hi5622_mgmt_op_tx" 1 \
  "$(nm "$ART/hi5622_wifi.unstripped.ko" | grep -c ' T hi5622_mgmt_op_tx')"

# 3. the diagnostic strings a fire reads (the post/status/lenient contract)
for s in \
	"corrected g0 id6 carrier" \
	"mgmt TX completion event observed" \
	"mgmt RX delivered by the lenient transport-length decode" \
	"mgmt: tx=%u rx=%u posts=%u"; do
	ckeq "string: $s" 1 "$(strings -a "$KO" | grep -cF "$s")"
done

# 4. source pins of the built tree (post-patch)
ckeq "tree hi5622_mgmt.c" \
  54ef8c94c3fa45614c703210c01676d25cb26c5bc8d254dd61adfa51afb0f2fa \
  "$(sha256sum "$TREE/hi5622_mgmt.c" | cut -d' ' -f1)"
ckeq "tree hi5622_mgmt_logic.c" \
  e997434e9de8b984749e95597af84581372d8a5b3a73bb173fc64bb7be4e2fa5 \
  "$(sha256sum "$TREE/hi5622_mgmt_logic.c" | cut -d' ' -f1)"
ckeq "tree hi5622_mgmt_logic.h" \
  636e49c12bbbfa93c49187cc0f719277ad1c320f990549e7eeb3d6426ed3847d \
  "$(sha256sum "$TREE/hi5622_mgmt_logic.h" | cut -d' ' -f1)"
ckeq "tree hi5622_cfg80211.c" \
  65a87ead0befabccc144fe8cd3a398e8f5692446612fe281d34bb9d5871bdbc7 \
  "$(sha256sum "$TREE/hi5622_cfg80211.c" | cut -d' ' -f1)"
ckeq "tree hi5622_frames_api.h" \
  41ae9e9fe81e4e11eea75cdaec77eff974b255a9c28f8e45f26293d170e4626f \
  "$(sha256sum "$TREE/hi5622_frames_api.h" | cut -d' ' -f1)"
ckeq "tree hi5622_vapscan_provider.c" \
  9a207e76fb2dc523ceccb0b15206b255b9a75a38d502433a1f2b92811f45367e \
  "$(sha256sum "$TREE/hi5622_vapscan_provider.c" | cut -d' ' -f1)"
ckeq "tree h2d_frames.h" \
  643a556a1a9afeea00607f28f870663479925d08afaf62bf2d6ff801a12b63fa \
  "$(sha256sum "$TREE/h2d_frames.h" | cut -d' ' -f1)"
ckeq "tree hi5622_mgmt.h" \
  4d512ad047b98691ac7ab0b229d4b8377d2875b4001c0bf99869059a9e6da75e \
  "$(sha256sum "$TREE/hi5622_mgmt.h" | cut -d' ' -f1)"

# 5. provenance: this lane's patch is the only delta from the F1-closed source
ckeq "lane patch sha256" \
  d68756e530ab9c39beb7366015367a0cf413cddd27425562875b2454e888c9cd \
  "$(sha256sum "$LANE/patches/0001-mgmt-carrier-association.patch" | cut -d' ' -f1)"
ckeq "patch touches 8 files" 8 \
  "$(grep -c '^--- a/' "$LANE/patches/0001-mgmt-carrier-association.patch")"
ckeq "patch hunk count" 23 \
  "$(grep -c '^@@' "$LANE/patches/0001-mgmt-carrier-association.patch")"

# 6. the device-free gate selftest against the REAL built sources
echo "-- gates selftest (real hi5622_mgmt_logic.c + h2d_frames.c) --"
if $CC -std=c99 -Wall -Wextra -O2 -I"$TREE" \
	-o "$BV/build/mgmtcarrier_gates_selftest" \
	"$LANE/tools/mgmtcarrier_gates_selftest.c" \
	"$TREE/hi5622_mgmt_logic.c" "$TREE/h2d_frames.c" \
	> "$BV/evidence/gates-build.log" 2>&1; then
	out=$("$BV/build/mgmtcarrier_gates_selftest")
	echo "$out"
	case "$out" in
	*"0 failure(s)"*) pass=$((pass + 1)) ;;
	*) fail=$((fail + 1)); echo "FAIL: gates selftest reported failures" >&2 ;;
	esac
	ckeq "gates check count 147" 147 \
	  "$(printf '%s' "$out" | sed -n 's/.*: \([0-9]*\) checks.*/\1/p')"
else
	fail=$((fail + 1))
	echo "FAIL: gates selftest did not compile (see $BV/evidence/gates-build.log)" >&2
fi

echo "== KAT: $pass pass, $fail fail =="
[ "$fail" = 0 ]
