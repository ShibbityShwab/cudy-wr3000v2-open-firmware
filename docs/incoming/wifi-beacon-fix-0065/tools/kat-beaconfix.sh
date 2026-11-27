#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-beaconfix.sh - lane wifi-beacon-fix-0065 known-answer test for
# the delivered R5-merged + G15/G16/G17/single-post module.
#
# Read-only KAT: verifies the delivered artifact (/tmp/beaconfix-art/
# hi5622_wifi.ko) against its pins, the beaconfix source pins, the gate
# witness strings inside the module, the parameter set (68 - IDENTICAL to
# the R5-merged control: no new parameter), vermagic, the base control
# (e0f3a2df) and re-runs the adapted host suite.  No device, no firmware,
# no vendor binary.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
ART=${ART:-/tmp/beaconfix-art}
CTRL_ART=${CTRL_ART:-/tmp/beaconfix-control-art}
TREE_SRC=${TREE_SRC:-/tmp/fireprep-r5merged}
WORK=${WORK:-/tmp/beaconfix-build}
KO=$ART/hi5622_wifi.ko
TEXT=$ART/.text.bin
KO_SHA=""
KO_SIZE=""
TEXT_SHA=""
fails=0
checks=0
ok() { checks=$((checks+1)); echo "ok   $*"; }
bad() { checks=$((checks+1)); fails=$((fails+1)); echo "FAIL $*" >&2; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$KO" ] || { echo "KAT FAIL: $KO absent (run tools/build-beaconfix.sh)" >&2; exit 1; }
[ -f "$TEXT" ] && ok "the .text extract is present" || bad "the .text extract is absent"

# 1. artefact pins (the runbook H0 checks - recorded here for the Lead)
KO_SHA=$(sha "$KO")
KO_SIZE=$(stat -c %s "$KO")
TEXT_SHA=$(sha "$TEXT")
echo "  installed sha256 : $KO_SHA"
echo "  installed size   : $KO_SIZE B"
echo "  .text sha256     : $TEXT_SHA"
[ "$(modinfo "$KO" | grep -c '^parm:')" = 68 ] && ok "parameter count = 68" || bad "parameter count differs (want 68)"
# the parameter SET must equal the R5-merged control's exactly (no new param)
if [ -f "$CTRL_ART/hi5622_wifi.ko" ]; then
	modinfo -p "$KO" | cut -d: -f1 | sort > "$ART/parms.new"
	modinfo -p "$CTRL_ART/hi5622_wifi.ko" | cut -d: -f1 | sort > "$ART/parms.ctrl"
	cmp -s "$ART/parms.new" "$ART/parms.ctrl" && ok "parameter set == the R5-merged control (no new param)" || bad "parameter set drifted vs the control"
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

# 2. the control (starting gate) is still pinned
[ -f "$CTRL_ART/hi5622_wifi.ko" ] || { echo "KAT FAIL: control artifact absent" >&2; exit 1; }
[ "$(sha "$CTRL_ART/hi5622_wifi.ko")" = e0f3a2dfce96bd9974bf0f4f962eec9196adf8730dba435fba3b1e686c7a450a ] && ok "base control = e0f3a2df (376,556 B, 68 params)" || bad "base control drifted"
[ "$(stat -c %s "$CTRL_ART/hi5622_wifi.ko")" = 376556 ] && ok "base control size = 376556 B" || bad "base control size differs"

# 3. integration witnesses inside the module (the new gates + single-post)
for s in "ap_cfg staged - G15 poll: VAP+0x10 = 0x%08x == beacon_interval %u after %u ms" \
         "G15 poll - VAP+0x10 = 0x%08x != beacon_interval %u after %u ms" \
         "vap_start_g0 REFUSED (%d): G16 pre - perlink=0x%08x pub1=0x%08x plink6c6=%u" \
         "vap_start_g0 G16 post: perlink=0x%08x b6b8=0x%08x b6c0=0x%08x b6c4=%u b6c6=%u" \
         "vap_start_g0 G16 post REFUSED (%d)" \
         "vap_start_g0 G17: p4a0=0x%08x p49c=0x%08x p4a6=%u p4f7=%u" \
         "trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post" \
         "beacon_vap_start=%u is the equivalent load-line knob" \
         "AP config posted BEFORE the 0x0065 VAP start / 0x0242 band start (R5)" \
         "band_start REFUSED - vap_start_g0=1 but the G12 read"; do
	strings -a "$KO" | grep -qF "$s" && ok "witness string: $(echo "$s" | cut -c1-48)..." || bad "missing witness string: $s"
done

# 4. beaconfix source pins + the R5-merged base identity
for f in hi5622_scan.c:635b11e6f12e65b66a574b60e6be23f99078c47e9c0059af89958f1962d78415 \
	 hi5622_vap_start_g0.c:d6a670ce7a64cdcb79d227969b830cc63aa149c5bc82d4b74168c7141abf2163 \
	 hi5622_vap_start_g0.h:83961f4f4ba764ecea3479ddc19cda9fe0efdb9187335d852be6d5da2b3a580b; do
	name=${f%%:*}; want=${f#*:}
	got=$(sha "$WORK/$name" 2>/dev/null)
	[ "$got" = "$want" ] && ok "patched $name = beaconfix pin" || bad "patched $name differs"
done
if [ -d "$TREE_SRC" ]; then
	[ "$(sha "$TREE_SRC/hi5622_scan.c")" = 86d6c57ecc98d80906af1eeee1e5d6641c21a7ed5c1b2b53c70b85236b5b9373 ] &&
		ok "R5-merged base tree identity (scan.c pin)" || bad "R5-merged base tree drifted"
else
	echo "note: base tree $TREE_SRC absent - base pin skipped" >&2
fi
[ "$(sha "$LANE/patches/0001-beaconfix-0065-gates.patch")" = 09f7dc7349059ecbb1cc0655f45c05153a75060a5fcf8ae75511013a61c5fff8 ] &&
	ok "beaconfix patch pin" || bad "beaconfix patch drifted"

# 5. the adapted host suite (442 existing + NEW gate tests)
out=$("$LANE/tools/run-beaconfix-host-tests.sh" 2>&1) || bad "host suite failed to run"
echo "$out" | grep -q 'vap_start_g0_selftest: 295 checks, 0 failures' && ok "host L1: 295 C checks, 0 failures" || bad "host L1 result differs"
echo "$out" | grep -q 'r5_order_frame_test: 110 checks, 0 failures' && ok "host L2: 110 Python checks, 0 failures" || bad "host L2 result differs"
echo "$out" | grep -q 'beaconfix_merged_extra_test: 37 checks, 0 failures' && ok "host L3: 37 merged-extras checks, 0 failures" || bad "host L3 result differs"
echo "$out" | grep -q 'beaconfix_gates_selftest: 43 checks, 0 failures' && ok "host L4: 43 NEW gate-model checks, 0 failures" || bad "host L4 result differs"
echo "$out" | grep -q 'beaconfix_source_test: [0-9]* checks, 0 failures' && ok "host L5: NEW source-contract checks, 0 failures" || bad "host L5 result differs"

echo "KAT: $((checks-fails))/$checks PASS"
echo "KAT-ARTIFACT sha256=$KO_SHA size=${KO_SIZE}B .text=$TEXT_SHA"
[ "$fails" = 0 ] || { echo "KAT: FAIL" >&2; exit 1; }
echo "KAT: PASS"
