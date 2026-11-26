#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-edca.sh - lane wifi-fire-prep (TASK 1) known-answer test for the
# delivered EDCA-payload module on the IMAGE #3 merged module lineage.
#
# Read-only KAT: verifies the delivered artefact (/tmp/fireprep-edca-art/
# hi5622_wifi.ko) against the committed pins, the IMAGE #3 base-tree manifest,
# the integration witness strings inside the module, the module parameters and
# vermagic, and re-runs the host test suite.  No device, no firmware, no
# vendor binary.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
ART=${ART:-/tmp/fireprep-edca-art}
TREE_SRC=${TREE_SRC:-/tmp/wifi-image-3-module}
TREE=${TREE:-/tmp/fireprep-edca}
KO=$ART/hi5622_wifi.ko
TEXT=$ART/.text.bin
fails=0
checks=0
ok() { checks=$((checks+1)); echo "ok   $*"; }
bad() { checks=$((checks+1)); fails=$((fails+1)); echo "FAIL $*" >&2; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$KO" ] || { echo "KAT FAIL: $KO absent (run tools/build-edca.sh)" >&2; exit 1; }
[ -f "$TEXT" ] && ok "the .text extract is present" || bad "the .text extract is absent (rebuild with the build script)"

# 1. artefact pins (the fire recipe H0 checks)
[ "$(sha "$KO")" = fc674e57d2c5d2d365c1ab534998560eabdbc90f1fb65496f35f775f230293f7 ] && ok "installed sha256 = fc674e57" || bad "installed sha256 differs"
[ "$(stat -c %s "$KO")" = 358568 ] && ok "installed size = 358568 B" || bad "installed size differs (want 358568)"
[ "$(modinfo "$KO" | grep -c '^parm:')" = 64 ] && ok "parameter count = 64 (the IMAGE #3 base count, unchanged)" || bad "parameter count differs (want 64)"
modinfo -p "$KO" | grep -q '^h2d_send_budget: ' && ok "h2d_send_budget parameter present" || bad "h2d_send_budget parameter missing"
[ "$(modinfo -F vermagic "$KO")" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] && ok "vermagic 6.18.60 SMP mod_unload ARMv7 p2v8" || bad "vermagic differs: $(modinfo -F vermagic "$KO")"
[ "$(sha "$TEXT")" = b1bb89a08ba057d6a376b1c2b9680a908e9cfe9882da9f8f02c6cd530b81878e ] && ok ".text sha256 = b1bb89a0" || bad ".text sha256 differs"

# 2. integration witnesses inside the module (the EDCA send path's dmesg/sysfs)
for s in "H2D %s: frame %u B in a %u B node committed on SR0 slot" \
         "'edca [dst=N]'" \
         "real_msg=%s" \
         "H2D send path (real post-ready messages, one frame per idea)"; do
	strings "$KO" | grep -qF "$s" && ok "witness string: $(echo "$s" | cut -c1-48)..." || bad "missing witness string: $s"
done
# the EDCA payload-tail delta is compile-time only; the module must NOT
# advertise any new parameter (the change is inside the exact builder)
modinfo -p "$KO" | grep -q '^edca' && bad "unexpected edca parameter added" || ok "no new parameter added by the delta"

# 3. source / patch pins (the built integration is the committed one)
[ "$(sha "$LANE/patches/0001-edca-payload-tail.patch")" = 802b0604ec180f72d18e43afb05fc20c2531b579cc1611f78e4569411ac99a84 ] && ok "EDCA patch sha256 = 802b0604" || bad "EDCA patch sha differs"
[ "$(sha "$TREE/h2d_frames.c")" = c23c043bc41fbe3a836f1a37584906fe34f6f37246c24a9bc2d2b96afa647678 ] && ok "patched h2d_frames.c = c23c043b" || bad "patched h2d_frames.c differs"

# 4. the IMAGE #3 base tree (optional: scratch /tmp tree may be absent)
if [ -d "$TREE_SRC" ]; then
	( cd "$TREE_SRC" && sha256sum -c "$LANE/../app-ie-image3/evidence/base-tree.sha256" >/dev/null 2>&1 ) &&
		ok "IMAGE #3 base-tree manifest (97 files)" || bad "IMAGE #3 base-tree manifest does not verify"
else
	echo "note: base tree $TREE_SRC absent - base manifest check skipped" >&2
fi

# 5. host test suite (L1-L4)
out=$("$LANE/tools/run-host-tests.sh" 2>&1) || bad "host test suite failed to run"
echo "$out" | grep -q 'edca payload selftest: 16 checks, 0 failures' && ok "host L1: EDCA payload 16 checks, 0 failures" || bad "host L1 result differs"
echo "$out" | grep -q 'merged edca logic selftest: 17 checks, 0 failures' && ok "host L2: merged EDCA logic 17 checks, 0 failures" || bad "host L2 result differs"
echo "$out" | grep -q 'h2d_send_logic selftest: 301/301 checks PASS' && ok "host L3: h2d logic selftest 301/301" || bad "host L3 result differs"
echo "$out" | grep -q 'wifi-driver-clean selftest: 251/251 checks PASS' && ok "host L3: driver selftest 251/251" || bad "host L3 selftest.py result differs"
echo "$out" | grep -q 'app_ie selftest: 55 checks, 0 failures' && ok "host L4: app-ie KAT 55 checks, 0 failures" || bad "host L4 result differs"

echo "KAT: $((checks-fails))/$checks PASS"
[ "$fails" = 0 ] || { echo "KAT: FAIL" >&2; exit 1; }
echo "KAT: PASS"
