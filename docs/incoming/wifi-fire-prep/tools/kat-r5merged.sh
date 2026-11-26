#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-r5merged.sh - lane wifi-fire-prep (TASK 2) known-answer test for
# the delivered R5-on-merged module (the band1 lineage ported onto the
# IMAGE #3 merged module tree).
#
# Read-only KAT: verifies the delivered artefact (/tmp/fireprep-r5merged-art/
# hi5622_wifi.ko) against the committed pins, the ported-file byte identity,
# the integration witness strings inside the module, the module parameters
# (68: the merged 64 + vap_add_index/vap_start_g0/band_start/band_start_
# fallback) and vermagic, and re-runs the adapted R5 host suite.  No device,
# no firmware, no vendor binary.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
ART=${ART:-/tmp/fireprep-r5merged-art}
TREE_SRC=${TREE_SRC:-/tmp/wifi-image-3-module}
WORK=${WORK:-/tmp/fireprep-r5merged-build}
KO=$ART/hi5622_wifi.ko
TEXT=$ART/.text.bin
fails=0
checks=0
ok() { checks=$((checks+1)); echo "ok   $*"; }
bad() { checks=$((checks+1)); fails=$((fails+1)); echo "FAIL $*" >&2; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$KO" ] || { echo "KAT FAIL: $KO absent (run tools/build-r5merged.sh)" >&2; exit 1; }
[ -f "$TEXT" ] && ok "the .text extract is present" || bad "the .text extract is absent"

# 1. artefact pins (the fire recipe H0 checks)
[ "$(sha "$KO")" = e0f3a2dfce96bd9974bf0f4f962eec9196adf8730dba435fba3b1e686c7a450a ] && ok "installed sha256 = e0f3a2df" || bad "installed sha256 differs"
[ "$(stat -c %s "$KO")" = 376556 ] && ok "installed size = 376556 B" || bad "installed size differs (want 376556)"
[ "$(modinfo "$KO" | grep -c '^parm:')" = 68 ] && ok "parameter count = 68 (64 merged + 4 band1)" || bad "parameter count differs (want 68)"
for p in vap_add_index vap_start_g0 band_start band_start_fallback he_caps ba_enable band5g vap5g ap_chan_wait_ms desc_table dfs_mode h2d_send_budget; do
	modinfo -p "$KO" | grep -q "^$p: " && ok "parameter $p present" || bad "parameter $p missing"
done
[ "$(modinfo -F vermagic "$KO")" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] && ok "vermagic 6.18.60 SMP mod_unload ARMv7 p2v8" || bad "vermagic differs: $(modinfo -F vermagic "$KO")"
[ "$(sha "$TEXT")" = 289a94b6c2681232d36ba2ca4fbaa240689c538a05ac1bc1e95cfd7ec364ff66 ] && ok ".text sha256 = 289a94b6" || bad ".text sha256 differs"

# 2. integration witnesses inside the module (the R5 order + the merged set)
for s in "AP config posted BEFORE the 0x0065 VAP start / 0x0242 band start (R5)" \
         "the firmware beacon template is in place for the TBTT" \
         "G9: mctx[0x440] RF-enable flag is ZERO" \
         "G11: bandobj+0xEC8 band-up flag is ZERO" \
         "HE (802.11ax) caps advertised" \
         "band_start REFUSED - vap_start_g0=1 but the G12 read"; do
	strings -a "$KO" | grep -qF "$s" && ok "witness string: $(echo "$s" | cut -c1-48)..." || bad "missing witness string: $s"
done

# 3. ported-file byte identity (the port is the committed one)
for f in hi5622_scan.c:86d6c57ecc98d80906af1eeee1e5d6641c21a7ed5c1b2b53c70b85236b5b9373 \
	 hi5622_scan_logic.c:15c50d34fa7ed0f9bd5262e5b317c13a97228207dcc599673b72788e2b9bcfea \
	 hi5622_scan_logic.h:6af774ef76b730c8f45d621bf338d12b041b96a3792be985df59ac5092a603e8 \
	 hi5622_vap_start_g0.c:346b5441af3aef8b02f968733e54009039c542ee4175ce08a386f99a347bb52e \
	 hi5622_vap_start_g0.h:81533d9ce2e1c984486d6ad8e44a4a09dc33ba97830a94861651f805dee70330 \
	 hi5622_band_start.c:71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c \
	 hi5622_band_start.h:e2f059cfeab14478facd1cabd7f5642bfa060201c11da9e0407ad66e60266139 \
	 hi5622_vapscan_provider.c:b66da889342e35fb868c154c49c467dd7a0e1b85df6599b5574ca85513a7b764 \
	 Kbuild:9dd539ecf212cb84f55daf5e9b1d6e5798e1f4be5c745cf92639da07a9267a29; do
	name=${f%%:*}; want=${f#*:}
	got=$(sha "$WORK/$name" 2>/dev/null)
	[ "$got" = "$want" ] && ok "ported $name = R5 lineage state" || bad "ported $name differs"
done

# 4. the IMAGE #3 base tree (optional: scratch /tmp tree may be absent)
if [ -d "$TREE_SRC" ]; then
	( cd "$TREE_SRC" && sha256sum -c "$LANE/../app-ie-image3/evidence/base-tree.sha256" >/dev/null 2>&1 ) &&
		ok "IMAGE #3 base-tree manifest (97 files)" || bad "IMAGE #3 base-tree manifest does not verify"
else
	echo "note: base tree $TREE_SRC absent - base manifest check skipped" >&2
fi

# 5. adapted R5 host suite
out=$("$LANE/tools/run-r5-host-tests.sh" 2>&1) || bad "R5 host suite failed to run"
echo "$out" | grep -q 'vap_start_g0_selftest: 295 checks, 0 failures' && ok "host L1: 295 C checks, 0 failures" || bad "host L1 result differs"
echo "$out" | grep -q 'r5_order_frame_test: 110 checks, 0 failures' && ok "host L2: 110 Python checks, 0 failures" || bad "host L2 result differs"
echo "$out" | grep -q 'r5merged_extra_test: 37 checks, 0 failures' && ok "host L3: 37 merged-extras checks, 0 failures" || bad "host L3 result differs"

echo "KAT: $((checks-fails))/$checks PASS"
[ "$fails" = 0 ] || { echo "KAT: FAIL" >&2; exit 1; }
echo "KAT: PASS"
