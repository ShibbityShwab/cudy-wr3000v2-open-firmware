#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-beaconfix2.sh - lane wifi-beacon-fix-0065 known-answer test for
# the delivered 0002 module (beaconfix + G18/G19/G15-self-heal).
#
# Read-only KAT: verifies the delivered artifact (/tmp/beaconfix2-art/
# hi5622_wifi.ko) against its pins, the beaconfix2 source pins, the gate
# witness strings inside the module, the parameter set (68 - IDENTICAL to
# the beaconfix control e23b4fd9: no new parameter), vermagic, the base
# control reproduction and re-runs the host suite.  No device, no firmware,
# no vendor binary.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
ART=${ART:-/tmp/beaconfix2-art}
CTRL_ART=${CTRL_ART:-/tmp/beaconfix2-control-art}
TREE_SRC=${TREE_SRC:-/tmp/beaconfix-tree}
WORK=${WORK:-/tmp/beaconfix2-build}
KO=$ART/hi5622_wifi.ko
TEXT=$ART/.text.bin
fails=0
checks=0
ok() { checks=$((checks+1)); echo "ok   $*"; }
bad() { checks=$((checks+1)); fails=$((fails+1)); echo "FAIL $*" >&2; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$KO" ] || { echo "KAT2 FAIL: $KO absent (run tools/build-beaconfix2.sh)" >&2; exit 1; }
[ -f "$TEXT" ] && ok "the .text extract is present" || bad "the .text extract is absent"

# 1. artefact pins (the runbook H0 checks - recorded here for the Lead)
KO_SHA=$(sha "$KO")
KO_SIZE=$(stat -c %s "$KO")
TEXT_SHA=$(sha "$TEXT")
echo "  installed sha256 : $KO_SHA"
echo "  installed size   : $KO_SIZE B"
echo "  .text sha256     : $TEXT_SHA"
[ "$KO_SHA" = 99b6677ac8460b77963e1be0e16c75d662e6e53532ba4f69ef3be2724bf7e00a ] && ok "installed artifact pin 99b6677a" || bad "installed artifact drifted: $KO_SHA"
[ "$KO_SIZE" = 385484 ] && ok "installed size = 385,484 B" || bad "installed size differs: $KO_SIZE"
[ "$TEXT_SHA" = 7db3e9a2bb12461ea15cc75945dc555b62a3135b9a599e8d9851be5d7f261ce9 ] && ok ".text pin 7db3e9a2" || bad ".text drifted: $TEXT_SHA"
[ "$(modinfo "$KO" | grep -c '^parm:')" = 68 ] && ok "parameter count = 68" || bad "parameter count differs (want 68)"
# the parameter SET must equal the beaconfix control's exactly (no new param)
if [ -f "$CTRL_ART/hi5622_wifi.ko" ]; then
	modinfo -p "$KO" | cut -d: -f1 | sort > "$ART/parms.new"
	modinfo -p "$CTRL_ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.ctrl"
	cmp -s "$ART/parms.new" "$ART/parms.ctrl" && ok "parameter set == the beaconfix control (no new param)" || bad "parameter set drifted vs the control"
else
	echo "note: control artifact absent - parameter-set equality skipped" >&2
fi
for p in vap_add_index vap_start_g0 band_start band_start_fallback he_caps ba_enable band5g vap5g ap_chan_wait_ms desc_table dfs_mode h2d_send_budget beacon_vap_start ap_start_mode; do
	modinfo -p "$KO" | grep -q "^$p: " && ok "parameter $p present" || bad "parameter $p missing"
done
[ "$(modinfo -F vermagic "$KO")" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] && ok "vermagic 6.18.60 SMP mod_unload ARMv7 p2v8" || bad "vermagic differs: $(modinfo -F vermagic "$KO")"
warn=$(grep -c 'warning:' "$ART/build.log" || true)
err=$(grep -c 'error:' "$ART/build.log" || true)
[ "$warn" = 0 ] && [ "$err" = 0 ] && ok "build log: 0 warnings, 0 errors" || bad "build log: $warn warnings, $err errors"

# 2. the base control (starting gate) is still pinned
[ -f "$CTRL_ART/hi5622_wifi.ko" ] || { echo "KAT2 FAIL: control artifact absent" >&2; exit 1; }
[ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47 ] && ok "base control = e23b4fd9 (381,972 B, 68 params)" || bad "base control drifted"
[ "$(stat -c %s "$CTRL_ART/hi5622_wifi.ko")" = 381972 ] && ok "base control size = 381972 B" || bad "base control size differs"

# 3. integration witnesses inside the module (0002 gates + the 0001 set)
for s in "ap_cfg staged - G18 wait: D2H resp id=0x%04x seen after %u ms (out0=0x%08x)" \
         "ap_cfg staged - G18 timeout after %u ms (out0=0x%08x); G15 poll next" \
         "G15 poll miss (VAP+0x10=0x%08x) - posting the vendor 0x0006 interval re-stage (body=%u) once; G15 re-poll next" \
         "frame 'bcn_interval' posted (%zu B, g0 id1 key 0x0006, body {%u})" \
         "bcn_interval post: band+0xdb8=0x%08x VAP+0x10=0x%08x (expect %u/%u)" \
         "G19 post-read - band+0xdb8=0x%08x VAP+0x10=0x%08x != beacon_interval %u" \
         "ap_cfg staged - G15 poll: VAP+0x10 = 0x%08x == beacon_interval %u after %u ms" \
         "trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post" \
         "vap_start_g0 G16 post: perlink=0x%08x b6b8=0x%08x b6c0=0x%08x b6c4=%u b6c6=%u" \
         "AP config posted BEFORE the 0x0065 VAP start / 0x0242 band start (R5)"; do
	strings -a "$KO" | grep -qF "$s" && ok "witness string: $(echo "$s" | cut -c1-48)..." || bad "missing witness string: $s"
done

# 4. beaconfix2 source pins + the base tree identity
for f in hi5622_scan.c:2aacb6f33c4d919db1f0bb41968c066810d1983428ccdced7ca21428b5ae2bf1 \
	 hi5622_scan_logic.c:d24aca248476d051e021f15700e4def09b49c1cf20b10732cbc5f39569630603 \
	 hi5622_scan_logic.h:ce7789a693ab442b8974959108190ba264e3e6254930d730f3a9932e41a83e76 \
	 hi5622_vap_start_g0.c:92b3efd5600dab7fb5e57a2dc31feacb8b0c52c5fdc9a9da8455bbb3feb0df01 \
	 hi5622_vap_start_g0.h:0339e7342342e28a7a3753d9d20bf982e6866b2c185580d3de317d254fd12dc6; do
	name=${f%%:*}; want=${f#*:}
	got=$(sha "$WORK/$name" 2>/dev/null)
	[ "$got" = "$want" ] && ok "patched $name = beaconfix2 pin" || bad "patched $name differs"
done
if [ -d "$TREE_SRC" ]; then
	[ "$(sha "$TREE_SRC/hi5622_scan.c")" = 635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415 ] &&
		ok "base tree identity (the beaconfix scan.c pin)" || bad "base tree drifted"
else
	echo "note: base tree $TREE_SRC absent - base pin skipped" >&2
fi
[ "$(sha "$LANE/patches/0002-beaconfix-018-g19.patch")" = 43a64726ff2c38cea07eed4a8dac622c081d4df6271d190d180b1d4e4628d2b7 ] &&
	ok "0002 patch pin" || bad "0002 patch drifted"

# 5. the host suite (585 checks: 297+110+37+43+61+37)
out=$("$LANE/tools/run-beaconfix2-host-tests.sh" 2>&1) || bad "host suite failed to run"
echo "$out" | grep -q 'vap_start_g0_selftest: 297 checks, 0 failures' && ok "host L1: 297 C checks, 0 failures" || bad "host L1 result differs"
echo "$out" | grep -q 'r5_order_frame_test: 110 checks, 0 failures' && ok "host L2: 110 Python checks, 0 failures" || bad "host L2 result differs"
echo "$out" | grep -q 'beaconfix2_merged_extra_test: 37 checks, 0 failures' && ok "host L3': 37 merged-extras checks, 0 failures" || bad "host L3' result differs"
echo "$out" | grep -q 'beaconfix_gates_selftest: 43 checks, 0 failures' && ok "host L4: 43 0001 gate-model checks, 0 failures" || bad "host L4 result differs"
echo "$out" | grep -q 'beaconfix2_source_test: 61 checks, 0 failures' && ok "host L5': 61 source-contract checks, 0 failures" || bad "host L5' result differs"
echo "$out" | grep -q 'beaconfix2_gates_selftest: 37 checks, 0 failures' && ok "host L6: 37 NEW G18/G19/G15-heal checks, 0 failures" || bad "host L6 result differs"

echo "KAT2: $((checks-fails))/$checks PASS"
echo "KAT2-ARTIFACT sha256=$KO_SHA size=${KO_SIZE}B .text=$TEXT_SHA"
[ "$fails" = 0 ] || { echo "KAT2: FAIL" >&2; exit 1; }
echo "KAT2: PASS"
