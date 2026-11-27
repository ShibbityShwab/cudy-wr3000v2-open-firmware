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
ckeq "artifact size 411568" 411568 "$(stat -c %s "$KO")"
ckeq "artifact sha256" \
  cba8b73cb9e92c5d58b05a7e07743e55e551cbe76e3b7026587ff47893096dbf \
  "$(sha256sum "$KO" | cut -d' ' -f1)"
ckeq "params 76" 76 "$(modinfo "$KO" | grep -c '^parm:')"
ckeq "vermagic" "6.18.60 SMP mod_unload ARMv7 p2v8 " "$(modinfo -F vermagic "$KO")"
ckeq "mgmt_tx param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*mgmt_tx:')"
ckeq "mgmt_rx param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*mgmt_rx:')"
ckeq "mgmt_filter param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*mgmt_filter:')"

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
ckeq "defines hi5622_mgmt_op_update_regs" 1 \
  "$(nm "$ART/hi5622_wifi.unstripped.ko" | grep -c ' T hi5622_mgmt_op_update_regs')"
ckeq "defines himg_build_mgmt_filter" 1 \
  "$(nm "$ART/hi5622_wifi.unstripped.ko" | grep -c ' T himg_build_mgmt_filter')"

# 3. the diagnostic strings a fire reads (the post/status/lenient contract)
for s in \
	"corrected g0 id6 carrier" \
	"mgmt TX completion event observed" \
	"mgmt RX delivered by the lenient transport-length decode" \
	"mgmt: tx=%u rx=%u filter=%u" \
	"mgmt RX filter programmed (g0 id1 key 0x02EA"; do
	ckeq "string: $s" 1 "$(strings -a "$KO" | grep -cF "$s")"
done

# 4. source pins of the built tree (post-patch)
ckeq "tree hi5622_mgmt.c" \
  81e9332667c96a92bd9a8273983e9b366b93607b5ad3b4553daf12f3ec84ed35 \
  "$(sha256sum "$TREE/hi5622_mgmt.c" | cut -d' ' -f1)"
ckeq "tree hi5622_mgmt_logic.c" \
  409f307ddf4d16d3fd9e65d20ee3d2d839c2c152fed407c0362534d5e96a06bc \
  "$(sha256sum "$TREE/hi5622_mgmt_logic.c" | cut -d' ' -f1)"
ckeq "tree hi5622_mgmt_logic.h" \
  86c70d96e830b27eeb3a875e7a23b587719c62140028465b6c96998ac748b418 \
  "$(sha256sum "$TREE/hi5622_mgmt_logic.h" | cut -d' ' -f1)"
ckeq "tree hi5622_cfg80211.c" \
  65a87ead0befabccc144fe8cd3a398e8f5692446612fe281d34bb9d5871bdbc7 \
  "$(sha256sum "$TREE/hi5622_cfg80211.c" | cut -d' ' -f1)"
ckeq "tree hi5622_cfg80211_ops.c" \
  04a284f2c2e3a65cf627894bd2e4393eeaf443bbd0992c07e94d0678428e2645 \
  "$(sha256sum "$TREE/hi5622_cfg80211_ops.c" | cut -d' ' -f1)"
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
  e720b7598d5db53997af64058dcb41f231300b8b6e0f9cc8a0518b412f97ee06 \
  "$(sha256sum "$TREE/hi5622_mgmt.h" | cut -d' ' -f1)"

# 5. provenance: this lane's patch is the only delta from the F1-closed source
ckeq "lane patch sha256" \
  1a7d4a4d15bc408c1346f770dbc4ec5cbb04493b422559a3a8f0152b8b7011cb \
  "$(sha256sum "$LANE/patches/0001-mgmt-carrier-association.patch" | cut -d' ' -f1)"
ckeq "patch touches 9 files" 9 \
  "$(grep -c '^--- a/' "$LANE/patches/0001-mgmt-carrier-association.patch")"
ckeq "patch hunk count" 26 \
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
	ckeq "gates check count 174" 174 \
	  "$(printf '%s' "$out" | sed -n 's/.*: \([0-9]*\) checks.*/\1/p')"
else
	fail=$((fail + 1))
	echo "FAIL: gates selftest did not compile (see $BV/evidence/gates-build.log)" >&2
fi

echo "== KAT: $pass pass, $fail fail =="
[ "$fail" = 0 ]
