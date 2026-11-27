#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-beaconfix3.sh - lane wifi-beacon-fix-0065 known-answer test for
# the delivered 0003 module (beaconfix + beaconfix2 + the intervalstore2
# read-address correction: G15c/G19c on firmware-CPU 0x15F328).
#
# Read-only KAT: verifies the delivered artifact (/tmp/beaconfix3-art/
# hi5622_wifi.ko) against its pins, the beaconfix3 source pins, the gate
# witness strings inside the module, the parameter set (68 - IDENTICAL to
# the beaconfix2 control 99b6677a: no new parameter), vermagic, the base
# control reproduction and re-runs the host suite.  No device, no firmware,
# no vendor binary.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
ART=${ART:-/tmp/beaconfix3-art}
CTRL_ART=${CTRL_ART:-/tmp/beaconfix3-control-art}
TREE_SRC=${TREE_SRC:-/tmp/beaconfix-tree}
WORK=${WORK:-/tmp/beaconfix3-build}
KO=$ART/hi5622_wifi.ko
TEXT=$ART/.text.bin
fails=0
checks=0
ok() { checks=$((checks+1)); echo "ok   $*"; }
bad() { checks=$((checks+1)); fails=$((fails+1)); echo "FAIL $*" >&2; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$KO" ] || { echo "KAT3 FAIL: $KO absent (run tools/build-beaconfix3.sh)" >&2; exit 1; }
[ -f "$TEXT" ] && ok "the .text extract is present" || bad "the .text extract is absent"

# 1. artefact pins (the runbook H0 checks - recorded here for the Lead)
KO_SHA=$(sha "$KO")
KO_SIZE=$(stat -c %s "$KO")
TEXT_SHA=$(sha "$TEXT")
echo "  installed sha256 : $KO_SHA"
echo "  installed size   : $KO_SIZE B"
echo "  .text sha256     : $TEXT_SHA"
[ "$KO_SIZE" -gt 0 ] && ok "installed artifact exists (size $KO_SIZE B)" || bad "installed artifact is empty"
[ "$(modinfo "$KO" | grep -c '^parm:')" = 68 ] && ok "parameter count = 68" || bad "parameter count differs (want 68)"
# the parameter SET must equal the beaconfix2 control's exactly (no new param)
if [ -f "$CTRL_ART/hi5622_wifi.ko" ]; then
	modinfo -p "$KO" | cut -d: -f1 | sort > "$ART/parms.new"
	modinfo -p "$CTRL_ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.ctrl"
	cmp -s "$ART/parms.new" "$ART/parms.ctrl" && ok "parameter set == the beaconfix2 control (no new param)" || bad "parameter set drifted vs the control"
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
[ -f "$CTRL_ART/hi5622_wifi.ko" ] || { echo "KAT3 FAIL: control artifact absent" >&2; exit 1; }
[ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = 99b6677ac8460b77963e1be0e16c75d662e6e53532ba4f69ef3be2724bf7e00a ] && ok "base control = 99b6677a (385,484 B, 68 params)" || bad "base control drifted"
[ "$(stat -c %s "$CTRL_ART/hi5622_wifi.ko")" = 385484 ] && ok "base control size = 385484 B" || bad "base control size differs"

# 3. integration witnesses inside the module (0003 gates + the surviving set)
for s in "ap_cfg staged - G15c poll: band+0xdb8=0x%08x == beacon_interval %u (CPU 0x%x) after %u ms (G15c pass" \
         "G15c poll miss (band+0xdb8=0x%08x) - posting the vendor 0x0006 interval re-stage (body=%u) once; G15c re-poll next" \
         "REFUSED (-EIO): G15c poll - band+0xdb8 = 0x%08x != beacon_interval %u after %u ms" \
         "VAP ptr=0x%08x VAP+0x10=0x%08x (evidence-only - the VAP record 0x0101xxxx is outside the host firmware-RAM window)" \
         "bcn_interval post: band+0xdb8=0x%08x (gate, expect %u) VAP+0x10=0x%08x (evidence-only) VAP ptr=0x%08x" \
         "REFUSED (%d): G19c post-read - band+0xdb8=0x%08x != beacon_interval %u" \
         "frame 'bcn_interval' posted (%zu B, g0 id1 key 0x0006, body {%u})" \
         "ap_cfg staged - G18 wait: D2H resp id=0x%04x seen after %u ms (out0=0x%08x)" \
         "trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post" \
         "vap_start_g0 G16 post: perlink=0x%08x b6b8=0x%08x b6c0=0x%08x b6c4=%u b6c6=%u" \
         "AP config posted BEFORE the 0x0065 VAP start / 0x0242 band start (R5)"; do
	strings -a "$KO" | grep -qF "$s" && ok "witness string: $(echo "$s" | cut -c1-48)..." || bad "missing witness string: $s"
done
# the pre-correction VAP-gating strings must be gone
for s in "bcn_interval post: band+0xdb8=0x%08x VAP+0x10=0x%08x (expect %u/%u)" \
         "G15 poll miss (VAP+0x10=0x%08x) - posting the vendor 0x0006 interval re-stage" \
         "ap_cfg staged - G15 poll: VAP+0x10 = 0x%08x == beacon_interval %u after %u ms"; do
	if strings -a "$KO" | grep -qF "$s"; then bad "stale pre-correction string survived: $(echo "$s" | cut -c1-40)..."; else ok "stale pre-correction string gone: $(echo "$s" | cut -c1-32)..."; fi
done

# 4. beaconfix3 source pins + the base tree identity
for f in hi5622_scan.c:6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b \
	 hi5622_scan_logic.c:d24aca248476d051e021f15700e4def09b49c1cf20b10732cbc5f39569630603 \
	 hi5622_scan_logic.h:ce7789a693ab442b8974959108190ba264e3e6254930d730f3a9932e41a83e76 \
	 hi5622_vap_start_g0.c:a4165e7aa0be97821ada1bb32949f67a467bc7d587afd4531faf0b42c63bb011 \
	 hi5622_vap_start_g0.h:ecb22567a7026a4d87cb9c26d039e27fb4893c5386dde8bd8c579030aa614dd3; do
	name=${f%%:*}; want=${f#*:}
	got=$(sha "$WORK/$name" 2>/dev/null)
	[ "$got" = "$want" ] && ok "patched $name = beaconfix3 pin" || bad "patched $name differs"
done
if [ -d "$TREE_SRC" ]; then
	[ "$(sha "$TREE_SRC/hi5622_scan.c")" = 635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415 ] &&
		ok "base tree identity (the beaconfix scan.c pin)" || bad "base tree drifted"
else
	echo "note: base tree $TREE_SRC absent - base pin skipped" >&2
fi
[ "$(sha "$LANE/patches/0003-beaconfix-015f328-gate.patch")" = 4b025a485d7806dbdee8186801501dd844f1f3bfc79613c2402a585b88bda270 ] &&
	ok "0003 patch pin" || bad "0003 patch drifted"

# 5. the host suite (L1/L2/L3''/L4 verbatim-or-adapted + the NEW 0003 layers)
out=$("$LANE/tools/run-beaconfix3-host-tests.sh" 2>&1) || bad "host suite failed to run"
echo "$out" | grep -q 'vap_start_g0_selftest: 297 checks, 0 failures' && ok "host L1: 297 C checks, 0 failures" || bad "host L1 result differs"
echo "$out" | grep -q 'r5_order_frame_test: 110 checks, 0 failures' && ok "host L2: 110 Python checks, 0 failures" || bad "host L2 result differs"
echo "$out" | grep -q 'beaconfix3_merged_extra_test: 37 checks, 0 failures' && ok "host L3'': 37 merged-extras checks, 0 failures" || bad "host L3'' result differs"
echo "$out" | grep -q 'beaconfix_gates_selftest: 43 checks, 0 failures' && ok "host L4: 43 0001 gate-model checks, 0 failures" || bad "host L4 result differs"
echo "$out" | grep -q 'beaconfix3_source_test: [0-9]* checks, 0 failures' && ok "host L5'': 0003 source-contract checks, 0 failures" || bad "host L5'' result differs"
echo "$out" | grep -q 'beaconfix3_gates_selftest: [0-9]* checks, 0 failures' && ok "host L6': 0003 corrected-gate model checks, 0 failures" || bad "host L6' result differs"

echo "KAT3: $((checks-fails))/$checks PASS"
echo "KAT3-ARTIFACT sha256=$KO_SHA size=${KO_SIZE}B .text=$TEXT_SHA"
[ "$fails" = 0 ] || { echo "KAT3: FAIL" >&2; exit 1; }
echo "KAT3: PASS"
