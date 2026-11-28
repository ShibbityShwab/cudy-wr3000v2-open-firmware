#!/bin/bash
# build-state4.sh - the clean OpenWrt 6.18.60 build of the wifi-state4 tree.
# Lane wifi-state4, 2026-11-28.  Host-only: compiles the module, no device.
#
# The tree is a copy of the unmodified 84-param two-cycle fire tree
# (/home/shibbityshwab/twocycle/build/tree-twocycle) plus the lane delta in
# four files (hi5622_scan.c, hi5622_scan_logic.c, hi5622_scan_logic.h,
# hi5622_vap_fsm.c, hi5622_vap_fsm.h - five files, see pin.sh).  The base tree
# is never modified.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/home/shibbityshwab/state4/build/tree-state4}
OUT=${OUT:-/home/shibbityshwab/state4/evidence}
WORK=${WORK:-/home/shibbityshwab/state4}
KDIR=${KDIR:-/home/shibbityshwab/openwrt-lab-upstream-target/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60}
STAGING_DIR=${STAGING_DIR:-/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir}
CROSS=$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
CC=${CC:-gcc}

mkdir -p "$OUT" "$WORK/tmp"
# never write under /tmp: the compiler/make temporary files stay in the lane
export TMPDIR="$WORK/tmp"
LOG="$OUT/02-clean-build.log"
ERR="$OUT/02-clean-build.err"

fail=0
ok()  { echo "PASS $*"; }
bad() { echo "FAIL $*"; fail=$((fail+1)); }

echo "== wifi-state4 clean build ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
echo "== tree:  $TREE"
echo "== KDIR:  $KDIR"
echo "== cross: ${CROSS}gcc"

[ -d "$KDIR" ] || { bad "KDIR missing"; exit 1; }
[ -x "${CROSS}gcc" ] || { bad "cross toolchain missing"; exit 1; }

# a genuinely clean tree: no build products are carried in.  NOTE: the
# module's modpost provider declarations (cfg80211-provider.symvers) are a
# SOURCE/evidence file, not a build product - never delete it.
[ -f "$TREE/cfg80211-provider.symvers" ] || {
	bad "cfg80211-provider.symvers missing from the tree (modpost provider declarations)"; exit 1; }
find "$TREE" -maxdepth 1 \( -name '*.o' -o -name '*.ko' -o -name '*.mod' \
	-o -name '*.mod.c' \) -delete 2>/dev/null
rm -rf "$TREE/.tmp_versions" "$TREE/modules.order" "$TREE/Module.symvers"

{
	echo "== clean build, wifi-state4 tree"
	echo "== KDIR=$KDIR"
	echo "== STAGING_DIR=$STAGING_DIR"
	echo "== make ARCH=arm CROSS_COMPILE=... -C \$KDIR M=$TREE modules"
} > "$LOG"

export STAGING_DIR
make ARCH=arm CROSS_COMPILE="$CROSS" -C "$KDIR" M="$TREE" modules \
	>>"$LOG" 2>"$ERR"
rc=$?
cat "$ERR" >> "$LOG"
if [ "$rc" -eq 0 ]; then
	ok "build exits 0"
else
	bad "build exits $rc (see $LOG)"
fi

cc_n=$(grep -c 'CC \[M\]' "$LOG")
warn_n=$(grep -c 'warning:' "$LOG")
err_n=$(grep -c 'error:' "$LOG")
[ "$cc_n" -eq 58 ] && ok "clean build compiled all 58 objects (58 CC [M])" \
	|| bad "expected 58 CC [M], found $cc_n"
[ "$warn_n" -eq 0 ] && ok "clean build has 0 warnings" \
	|| bad "clean build has $warn_n warning(s)"
[ "$err_n" -eq 0 ] && ok "clean build has 0 errors" \
	|| bad "clean build has $err_n error(s)"

ART="$TREE/hi5622_wifi.ko"
if [ -f "$ART" ]; then
	ok "unstripped artifact: $(stat -c%s "$ART") B sha256 $(sha256sum "$ART" | cut -d' ' -f1)"
	cp -f "$ART" "$WORK/artifacts/hi5622_wifi.state4.unstripped.ko"
	# the prior lane's slim convention: strip --strip-unneeded, then drop the
	# comment / build-id / GNU-stack notes
	cp -f "$ART" "$WORK/artifacts/hi5622_wifi.state4.ko"
	"${CROSS}strip" --strip-unneeded "$WORK/artifacts/hi5622_wifi.state4.ko" \
		&& "${CROSS}objcopy" -R .comment -R .note.gnu.build-id \
		   -R .note.GNU-stack "$WORK/artifacts/hi5622_wifi.state4.ko"
	ok "slim artifact: $(stat -c%s "$WORK/artifacts/hi5622_wifi.state4.ko") B sha256 $(sha256sum "$WORK/artifacts/hi5622_wifi.state4.ko" | cut -d' ' -f1)"
else
	bad "no hi5622_wifi.ko produced"
fi

echo
if [ "$fail" -eq 0 ]; then
	echo "build-state4: ALL GATES PASS"
	exit 0
fi
echo "build-state4: $fail GATE(S) FAILED"
exit 1
