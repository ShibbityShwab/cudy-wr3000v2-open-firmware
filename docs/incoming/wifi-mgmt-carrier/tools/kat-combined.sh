#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-combined.sh - Known-Answer Test for the COMBINED association
# artifact (this lane's mgmt-TX/RX delta + the sibling wifi-rx-payload2
# g1 id13 parse) + both lanes' device-free gates.  Host-only, read-only.
#
#   sh tools/kat-combined.sh        # 40 pin checks + gates 147/147 + 68/68
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BV=${BV:-/home/shibbityshwab/mgmtcarrier}
ART=${ART:-$BV/artifacts}
TREE=${TREE:-$BV/build/tree-combined}
RXL=${RXL:-$LANE/../wifi-rx-payload2}
KO=$ART/hi5622_wifi.combined.ko
KO1=$ART/hi5622_wifi.ko
UNS=$ART/hi5622_wifi.combined.unstripped.ko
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

echo "== wifi-mgmt-carrier / wifi-rx-payload2 COMBINED KAT =="
[ -f "$KO" ] || { echo "FAIL: combined artifact $KO missing" >&2; exit 1; }
[ -f "$KO1" ] || { echo "FAIL: single-lane artifact $KO1 missing (build-mgmtcarrier.sh)" >&2; exit 1; }

# 1. combined artifact identity
ckeq "combined size 414136" 414136 "$(stat -c %s "$KO")"
ckeq "combined sha256" \
  bbe3e0914112f1d63c94af3da0d4281083535e1337a4c52e28837d3d74ebb1c0 \
  "$(sha256sum "$KO" | cut -d' ' -f1)"
ckeq "combined params 76" 76 "$(modinfo "$KO" | grep -c '^parm:')"
ckeq "vermagic" "6.18.60 SMP mod_unload ARMv7 p2v8 " "$(modinfo -F vermagic "$KO")"
ckeq "combined unstripped sha256" \
  fbdddd053e9e55dbc79e1a515fd906593668fa01736f15523885c1a0d1882d90 \
  "$(sha256sum "$UNS" | cut -d' ' -f1)"

# 2. exactly ONE parameter added vs the F1-closed single-lane artifact
tmp=$(mktemp -d "$BV/build/.katXXXXXX")
modinfo -p "$KO1" | sort > "$tmp/p1"
modinfo -p "$KO"  | sort > "$tmp/p2"
comm -23 "$tmp/p1" "$tmp/p2" > "$tmp/removed"
comm -13 "$tmp/p1" "$tmp/p2" > "$tmp/added"
ckeq "no base parameter removed/changed" 0 "$(wc -l < "$tmp/removed")"
ckeq "exactly one parameter added" 1 "$(wc -l < "$tmp/added")"
ckeq "the added parameter is rx_parse" "rx_parse: (uint)" "$(cat "$tmp/added")"
rm -rf "$tmp"

# 3. both lanes' symbols in the combined artifact
for s in hi5622_mgmt_op_tx hi5622_mgmt_deliver hi5622_mgmt_status \
	 himg_build_hcc_mgmt_tx himg_parse_rx_mgmt_relaxed \
	 hi5622_rx_parse_deliver himg2_rx_parse himg2_chan_to_freq himg2_rx_reason; do
	ckeq "symbol $s" 1 "$(nm "$UNS" | grep -c " T $s$")"
done
ckeq "imports cfg80211_mgmt_tx_status_ext" 1 \
  "$(nm -u "$KO" | grep -c cfg80211_mgmt_tx_status_ext)"
ckeq "imports cfg80211_rx_mgmt_ext" 1 \
  "$(nm -u "$KO" | grep -c cfg80211_rx_mgmt_ext)"

# 4. the two knobs are separate and both default off (no double delivery)
ckeq "mgmt_tx param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*mgmt_tx:')"
ckeq "mgmt_rx param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*mgmt_rx:')"
ckeq "rx_parse param present" 1 "$(modinfo "$KO" | grep -c '^parm:[[:space:]]*rx_parse:')"
# two gate points: the default count-only path (malformed frame) and the
# after-decode count-only return - both are the mgmt_rx OFF contract
ckeq "mgmt_rx delivery gates in hi5622_mgmt.c" 2 \
  "$(grep -c 'if (!hi5622_mgmt_rx)' "$TREE/hi5622_mgmt.c")"
ckeq "rx_parse delivery gate in hi5622_rx_parse.c" 1 \
  "$(grep -c 'if (!hi5622_rx_parse)' "$TREE/hi5622_rx_parse.c")"
ckeq "both hooks wired in hcc.c" 2 \
  "$(grep -cE 'hi5622_(mgmt|rx_parse)_deliver\(ctx' "$TREE/hcc.c")"

# 5. patch composition + combined-tree source pins (both lanes)
ckeq "this lane's patch sha256" \
  d68756e530ab9c39beb7366015367a0cf413cddd27425562875b2454e888c9cd \
  "$(sha256sum "$LANE/patches/0001-mgmt-carrier-association.patch" | cut -d' ' -f1)"
ckeq "sibling rx-parse patch sha256" \
  84d0b48bf82fd7e13f924adcb022e3bb464bd014c315d8fcc03d98e50b0a887d \
  "$(sha256sum "$RXL/patches/0002-rx-parse.patch" | cut -d' ' -f1)"
pins="
643a556a1a9afeea00607f28f870663479925d08afaf62bf2d6ff801a12b63fa h2d_frames.h
65a87ead0befabccc144fe8cd3a398e8f5692446612fe281d34bb9d5871bdbc7 hi5622_cfg80211.c
41ae9e9fe81e4e11eea75cdaec77eff974b255a9c28f8e45f26293d170e4626f hi5622_frames_api.h
54ef8c94c3fa45614c703210c01676d25cb26c5bc8d254dd61adfa51afb0f2fa hi5622_mgmt.c
4d512ad047b98691ac7ab0b229d4b8377d2875b4001c0bf99869059a9e6da75e hi5622_mgmt.h
e997434e9de8b984749e95597af84581372d8a5b3a73bb173fc64bb7be4e2fa5 hi5622_mgmt_logic.c
636e49c12bbbfa93c49187cc0f719277ad1c320f990549e7eeb3d6426ed3847d hi5622_mgmt_logic.h
9a207e76fb2dc523ceccb0b15206b255b9a75a38d502433a1f2b92811f45367e hi5622_vapscan_provider.c
3df68b47d557ea6d6cfe9a4dc5ae805c3ce8e50be71a5f1cb2c1ac3965c92089 hcc.c
6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6 Kbuild
7a8aa9b6489c9a076c4f09c77e42aa489030b338de34acef61bab3a48c294df4 hi5622_rx_parse.c
3ae1b235a5350419d0265ae9947c18ee1dd87a31615b4068cd61637622fa2aa9 hi5622_rx_parse.h
a1030d61bf072f8c50a3df0df247400416f527e6c83e3b4bd807648156312f41 hi5622_rx_parse_logic.c
940d6c79135d253e36d6a93a830693d41887cf186174bbdf94ecf66ab5ae1988 hi5622_rx_parse_logic.h
"
pinf=$(mktemp "$BV/build/.pinsXXXXXX")
printf '%s\n' "$pins" > "$pinf"
bad=0
while read -r want file; do
	[ -n "$want" ] || continue
	[ "$(sha256sum "$TREE/$file" | cut -d' ' -f1)" = "$want" ] || bad=1
done < "$pinf"
rm -f "$pinf"
ckeq "combined-tree 14 source pins" 0 "$bad"
# the integrated rx-parse files == the sibling lane's own src copies
eq=1
for f in hi5622_rx_parse.c hi5622_rx_parse.h hi5622_rx_parse_logic.c hi5622_rx_parse_logic.h; do
	[ "$(sha256sum "$TREE/$f" | cut -d' ' -f1)" = "$(sha256sum "$RXL/src/$f" | cut -d' ' -f1)" ] || eq=0
done
ckeq "integrated rx-parse files == wifi-rx-payload2/src" 1 "$eq"

# 6. this lane's gates against the combined tree (147 checks)
echo "-- this lane's gates (hi5622_mgmt_logic.c + h2d_frames.c) --"
if $CC -std=c99 -Wall -Wextra -O2 -I"$TREE" \
	-o "$BV/build/combined_gates_selftest" \
	"$LANE/tools/mgmtcarrier_gates_selftest.c" \
	"$TREE/hi5622_mgmt_logic.c" "$TREE/h2d_frames.c" \
	> "$BV/evidence/combined-gates-build.log" 2>&1; then
	out=$("$BV/build/combined_gates_selftest")
	echo "$out"
	case "$out" in
	*"0 failure(s)"*) pass=$((pass + 1)) ;;
	*) fail=$((fail + 1)); echo "FAIL: this lane's gates reported failures" >&2 ;;
	esac
	ckeq "this lane's gates check count 147" 147 \
	  "$(printf '%s' "$out" | sed -n 's/.*: \([0-9]*\) checks.*/\1/p')"
else
	fail=$((fail + 1)); echo "FAIL: gates did not compile" >&2
fi

# 7. the sibling lane's gates (68 checks) - its own host tool, output kept here
echo "-- sibling gates (wifi-rx-payload2/src/hi5622_rx_parse_logic.c) --"
if [ -x "$RXL/tools/build-rx-parse-host.sh" ] || [ -f "$RXL/tools/build-rx-parse-host.sh" ]; then
	OUT="$BV/build/host-rxparse" sh "$RXL/tools/build-rx-parse-host.sh" \
		> "$BV/evidence/combined-rxparse-selftest.txt" 2>&1 || true
	sib=$(tail -1 "$BV/evidence/combined-rxparse-selftest.txt")
	echo "$sib"
	case "$sib" in
	*"0 failures"*) pass=$((pass + 1)) ;;
	*) fail=$((fail + 1)); echo "FAIL: sibling gates reported failures" >&2 ;;
	esac
else
	fail=$((fail + 1)); echo "FAIL: sibling host-gate tool missing" >&2
fi
# integration sanity: the tree's portable decoder compiles standalone
if $CC -std=c99 -Wall -Wextra -Werror -pedantic -O2 -I"$TREE" \
	-c "$TREE/hi5622_rx_parse_logic.c" \
	-o "$BV/build/hi5622_rx_parse_logic.o" \
	> "$BV/evidence/combined-rxparse-compile.log" 2>&1; then
	pass=$((pass + 1))
else
	fail=$((fail + 1)); echo "FAIL: tree rx_parse_logic.c does not compile cleanly" >&2
fi

echo "== COMBINED KAT: $pass pass, $fail fail =="
[ "$fail" = 0 ]
