#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-combined-admit.sh - the MERGED association module's known-answer
# test (host-only, device-free): the artifact identity, the 79 parameters, the
# knobs, the symbols, the 17 source pins, the five delta shas, the lane's gates
# and the sibling gates.
#
#   sh tools/kat-combined-admit.sh
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BV=${BV:-/home/shibbityshwab/mgmtcarrier}
ART=${ART:-$BV/artifacts}
KO=${KO:-$ART/hi5622_wifi.combined-admit.ko}
UNS=${UNS:-$ART/hi5622_wifi.combined-admit.unstripped.ko}
TREE=${TREE:-$BV/build/tree-combined-admit}
SIB=${SIB:-$LANE/../wifi-vapmac-fire}
RXL=${RXL:-$LANE/../wifi-rx-payload2}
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
ck() { # ck <label> <condition ...>
	label=$1
	shift
	if "$@"; then pass=$((pass + 1)); else fail=$((fail + 1)); echo "FAIL: $label" >&2; fi
}
sha() { sha256sum "$1" | cut -d' ' -f1; }

echo "== wifi-mgmt-carrier MERGED (beaconvar2g + admission + mgmt/TX) KAT =="
[ -f "$KO" ] || { echo "FAIL: merged artifact $KO missing (build-combined-admit.sh)" >&2; exit 1; }

# 1. artifact identity
ckeq "merged size 418488" 418488 "$(stat -c %s "$KO")"
ckeq "merged sha256" \
  0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3 \
  "$(sha "$KO")"
ckeq "merged params 79" 79 "$(modinfo "$KO" | grep -c '^parm:')"
ckeq "merged vermagic" "6.18.60 SMP mod_unload ARMv7 p2v8" "$(modinfo -F vermagic "$KO" | sed 's/ *$//')"
ckeq "unstripped present" 1 "$(stat -c %s "$UNS" | awk '{print ($1>0)?1:0}')"

# 2. the knobs (the F1-closed base + this lane's + rx-parse + D1)
for p in mgmt_tx mgmt_rx mgmt_filter rx_parse vap_add_body6 vap_wait_valid \
	 ctx_create_band vap_set_mac vap_start_g0 band_start beacon_static; do
	ckeq "param $p present" 1 "$(modinfo "$KO" | grep -c "^parm:[[:space:]]*$p:")"
done

# 3. the symbols (this lane's + the D1 knobs' code paths)
for s in hi5622_mgmt_op_tx hi5622_mgmt_op_update_regs himg_build_mgmt_filter \
	 hi5622_mgmt_deliver himg_build_hcc_mgmt_tx himg_parse_rx_mgmt_relaxed; do
	ckeq "defines $s" 1 \
	  "$(nm "$UNS" | grep -c " T $s")"
done
ckeq "vap_add_body6 store path" 1 \
  "$(nm "$UNS" | grep -c ' T vsf_build_vap_add')"
ck "vap_wait_valid path" test "$(grep -c 'vap_wait_valid' "$TREE/hi5622_scan.c" 2>/dev/null || echo 0)" -gt 0
ck "body byte 6 write (data[6])" test "$(grep -c 'data\[6\]' "$TREE/vapstart_frames.c" 2>/dev/null || echo 0)" -gt 0

# 4. source pins (the 15 combined + the 2 D1 files)
bad=0
for pair in \
  "643a556a1a9afeea00607f28f870663479925d08afaf62bf2d6ff801a12b63fa h2d_frames.h" \
  "65a87ead0befabccc144fe8cd3a398e8f5692446612fe281d34bb9d5871bdbc7 hi5622_cfg80211.c" \
  "04a284f2c2e3a65cf627894bd2e4393eeaf443bbd0992c07e94d0678428e2645 hi5622_cfg80211_ops.c" \
  "41ae9e9fe81e4e11eea75cdaec77eff974b255a9c28f8e45f26293d170e4626f hi5622_frames_api.h" \
  "81e9332667c96a92bd9a8273983e9b366b93607b5ad3b4553daf12f3ec84ed35 hi5622_mgmt.c" \
  "e720b7598d5db53997af64058dcb41f231300b8b6e0f9cc8a0518b412f97ee06 hi5622_mgmt.h" \
  "409f307ddf4d16d3fd9e65d20ee3d2d839c2c152fed407c0362534d5e96a06bc hi5622_mgmt_logic.c" \
  "86c70d96e830b27eeb3a875e7a23b587719c62140028465b6c96998ac748b418 hi5622_mgmt_logic.h" \
  "9a207e76fb2dc523ceccb0b15206b255b9a75a38d502433a1f2b92811f45367e hi5622_vapscan_provider.c" \
  "3df68b47d557ea6d6cfe9a4dc5ae805c3ce8e50be71a5f1cb2c1ac3965c92089 hcc.c" \
  "6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6 Kbuild" \
  "7a8aa9b6489c9a076c4f09c77e42aa489030b338de34acef61bab3a48c294df4 hi5622_rx_parse.c" \
  "3ae1b235a5350419d0265ae9947c18ee1dd87a31615b4068cd61637622fa2aa9 hi5622_rx_parse.h" \
  "a1030d61bf072f8c50a3df0df247400416f527e6c83e3b4bd807648156312f41 hi5622_rx_parse_logic.c" \
  "940d6c79135d253e36d6a93a830693d41887cf186174bbdf94ecf66ab5ae1988 hi5622_rx_parse_logic.h" \
  "e8f8c53bdc1abfee20e263f1a52184158d38ce6fa9e79e716c27dc37cdb38db2 hi5622_scan.c" \
  "11aa3950ee49aa9b893faaea76932719b47247cf31fe21d3cfcd7469e6cd2664 vapstart_frames.c"; do
	set -- $pair
	[ "$(sha "$TREE/$2" 2>/dev/null)" = "$1" ] || bad=$((bad + 1))
done
ckeq "merged-tree 17 source pins" 0 "$bad"

# 5. the five delta patches (byte-exact composition)
for pair in \
  "f1fbf86f1afa1bc5a25830cdf9aac6d585edd7d3ee2f95b74259f9b85d3ba613 $SIB/patches/0000-beaconvar-series-snapshot.patch" \
  "983434ede550ba937b5b2821128920a016489b2bd0a1450d1248ef06504e6f57 $SIB/patches/0001-vapmacfire.patch" \
  "1a7d4a4d15bc408c1346f770dbc4ec5cbb04493b422559a3a8f0152b8b7011cb $LANE/patches/0001-mgmt-carrier-association.patch" \
  "84d0b48bf82fd7e13f924adcb022e3bb464bd014c315d8fcc03d98e50b0a887d $RXL/patches/0002-rx-parse.patch" \
  "3096452edae4d06afe0eb2e6762eda0a3ca396ba27d287029a65702cef0088da $LANE/patches/0003-d1-vapwait-delta.patch"; do
	set -- $pair
	ckeq "delta $(basename "$2")" "$1" "$(sha "$2")"
done

# 6. the beaconvar2g determinism series is INSIDE the composition: its
# functional additions are present (the reverse-apply cannot be used because
# the base carries later supersets of two of its files - the forward content is
# a strict superset).  Check the series' five distinctive markers.
bvar_marks=0
for m in 'band-symmetric' 'body {arg, state, band, field, word}' \
	 'for band 0 (the firmware' 'out->band = (u8)(band' 'BAND-1 ONLY'; do
	grep -q "$m" "$TREE/hi5622_vap_start_g0.c" && bvar_marks=$((bvar_marks + 1))
done
ckeq "beaconvar2g series markers in the tree" 5 "$bvar_marks"
ckeq "beaconvar2g lane patch present" 1 \
  "$([ -f "$LANE/../wifi-beacon-variance/patches/0001-beaconvar-2g.patch" ] && echo 1 || echo 0)"

# 7. device-free gates (this lane + the sibling)
GATES=$BV/build/mgmtcarrier_gates_selftest
if [ ! -x "$GATES" ]; then
	gcc -std=c99 -Wall -Wextra -O2 -I"$TREE" -o "$GATES" \
		"$LANE/tools/mgmtcarrier_gates_selftest.c" \
		"$TREE/hi5622_mgmt_logic.c" "$TREE/h2d_frames.c" 2>/dev/null || true
fi
if [ -x "$GATES" ]; then
	out=$("$GATES" 2>&1 | tail -1)
	case "$out" in
	*"174 checks, 0 failure"*) pass=$((pass + 1));;
	*) fail=$((fail + 1)); echo "FAIL: gates: $out" >&2;;
	esac
else
	fail=$((fail + 1)); echo "FAIL: gates selftest binary missing" >&2
fi
RXG=$LANE/../wifi-rx-payload2/tools/build-rx-parse-host.sh
if [ -x "$RXG" ]; then
	if sh "$RXG" >/dev/null 2>&1; then pass=$((pass + 1)); else
		fail=$((fail + 1)); echo "FAIL: sibling gates failed" >&2
	fi
fi

echo "== MERGED KAT: $pass pass, $fail fail =="
[ "$fail" = 0 ]
