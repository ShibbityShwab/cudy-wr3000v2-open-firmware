#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# build-r2r3-verify.sh - HOST-ONLY verification build for the wifi-r2r3 lane.
#
# What it does (no device, no network, no flash):
#   1. takes the CURRENT h2role module tree (the post-delta tree the h2role
#      artifact was built from: /home/shibbityshwab/h2role/build/tree-h2role),
#   2. re-builds it against the OpenWrt 6.18.60 kernel tree with the
#      gcc-14.4.0 musl-eabi cross compiler,
#   3. strips it exactly like the fire artifact (strip-kmod.sh NO_RENAME=1),
#   4. compares size / sha256 / params / vermagic / .text sha256 against the
#      pinned fire artifact /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko,
#   5. proves the R2/R3 paths are in the build: hi5622_sta_ops.o,
#      hi5622_data_tx.o, hi5622_rx_parse*.o are compiled; the sta_ops /
#      data_tx / rx_parse symbols and the module params exist.
#
# The build root is /home/shibbityshwab/r2r3 (never /tmp); the h2role lane
# directory is read only (the source pins are asserted, never written).
set -eu
set +u
KEEP=${KEEP:-/home/shibbityshwab/r2r3}
TREE=$KEEP/rebuild/tree
ART=$KEEP/artifacts
LOG=$KEEP/evidence
SRC=/home/shibbityshwab/h2role/build/tree-h2role
REF=/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko
REF_UNSTRIP=/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.unstripped.ko
set -u

die() { echo "build-r2r3-verify: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
size() { stat -c %s "$1"; }
npar() { modinfo "$1" 2>/dev/null | grep -c '^parm:' || true; }
textsha() {
	"$CROSS"objcopy -O binary --only-section=.text "$1" "$TREE/.text.$2"
	sha "$TREE/.text.$2"
}

[ -d "$SRC" ] || die "the h2role tree is absent: $SRC"
[ -f "$REF" ] || die "the reference artifact is absent: $REF"

# ---- the kernel tree + cross toolchain (same discovery as the lane) ------
KDIR=
STAGING_DIR=
for root in /home/shibbityshwab/openwrt-lab-upstream-target \
	    /home/shibbityshwab/openwrt-lab-selectorfix-img \
	    /home/shibbityshwab/openwrt-lab-verify \
	    /home/shibbityshwab/openwrt-lab-selectorfix-k \
	    /home/shibbityshwab/openwrt-lab; do
	c=$root/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60
	g=$root/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-gcc
	if [ -d "$c" ] && [ -f "$c/include/generated/autoconf.h" ] && [ -x "$g" ]; then
		KDIR=$c; STAGING_DIR=$root/staging_dir; break
	fi
done
[ -d "${KDIR:-}" ] || die "no 6.18.60 kernel tree with a matching cross toolchain"
export STAGING_DIR
CROSS=$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
[ -x "${CROSS}gcc" ] || die "the cross gcc is missing"
export CROSS
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "strip-kmod.sh not found at $STRIP"
echo "env: KDIR=$KDIR"

# ---- 1. clean source copy of the CURRENT h2role tree -----------------------
rm -rf "$TREE"
mkdir -p "$TREE" "$ART" "$LOG"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log --exclude MANIFEST.sha256 \
	--exclude '.t1' --exclude '.t2' "$SRC/" "$TREE/"

# ---- 2. source pins (the tree that is being compiled) ---------------------
{
	echo "# wifi-r2r3 - the CURRENT h2role module tree source pins (host-only)"
	echo "# tree copied from: $SRC"
	echo "# date: $(LC_ALL=C date -u +%Y-%m-%dT%H:%M:%SZ)"
	( cd "$TREE" && ls *.c *.h Kbuild 2>/dev/null | LC_ALL=C sort | while read -r f; do
		printf '%-40s %s\n' "$f" "$(sha "$TREE/$f")"
	done )
} > "$LOG/00-source-pins.txt"
echo "sources: $(grep -c '^[a-z]' "$LOG/00-source-pins.txt") files pinned"

# the two h2role delta gates (the tree must BE the h2role tree)
[ "$(sha "$TREE/hi5622_scan.c")" = ae689da1028cb3c709ac5ca0edc126b796d5ef13be70196b098ebbc5fd2da356 ] || \
	die "the tree is not the h2role tree (hi5622_scan.c pin differs)"
grep -q "module_param_named(role_temp_write, hi5622_role_temp_write, uint, 0444);" "$TREE/hi5622_scan.c" || \
	die "role_temp_write param absent"
grep -q "hi5622_sta_ops_add" "$TREE/hi5622_cfg80211_ops.c" || die "sta_ops path absent"
grep -q "hi5622_data_tx_xmit" "$TREE/hi5622_cfg80211_ops.c" || die "data_tx path absent"
grep -q "module_param_named(eapol_rx, hi5622_eapol_rx, uint, 0644);" "$TREE/hi5622_sta_ops.c" || \
	die "eapol_rx param absent"
grep -q "module_param_named(rx_parse, hi5622_rx_parse," "$TREE/hi5622_rx_parse.c" || \
	die "rx_parse param absent"
echo "delta: the h2role tree carries the sta_ops + eapol_rx + data_tx + rx_parse paths"

# ---- 3. build ------------------------------------------------------------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$TREE" modules \
	> "$LOG/01-build.log" 2>&1 || { tail -40 "$LOG/01-build.log" >&2; die "the build failed"; }
W=$(grep -c 'warning:' "$LOG/01-build.log" || true)
E=$(grep -c 'error:' "$LOG/01-build.log" || true)
[ "$W" = 0 ] || { grep 'warning:' "$LOG/01-build.log" | head -5 >&2; die "the build warned ($W)"; }
[ "$E" = 0 ] || { grep 'error:' "$LOG/01-build.log" | head -5 >&2; die "the build errored ($E)"; }
for o in hi5622_sta_ops.o hi5622_sta_ops_logic.o hi5622_data_tx.o hi5622_data_tx_logic.o \
         hi5622_rx_parse.o hi5622_rx_parse_logic.o hi5622_cfg80211_ops.o; do
	[ -f "$TREE/$o" ] || die "the R2/R3 object was not compiled: $o"
done
echo "build: 0 warnings, 0 errors; the R2/R3 objects compiled"

# ---- 4. installed form (the fire artifact's strip) ------------------------
cp "$TREE/hi5622_wifi.ko" "$ART/hi5622_wifi.h2role.repro.unstripped.ko"
cp "$TREE/hi5622_wifi.ko" "$ART/hi5622_wifi.h2role.repro.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.h2role.repro.ko" || die "strip-kmod.sh failed"

# ---- 5. identity vs the fire artifact ------------------------------------
G_SIZE=$(size "$ART/hi5622_wifi.h2role.repro.ko")
G_SHA=$(sha "$ART/hi5622_wifi.h2role.repro.ko")
G_PAR=$(npar "$ART/hi5622_wifi.h2role.repro.ko")
G_VM=$(modinfo -F vermagic "$ART/hi5622_wifi.h2role.repro.ko")
G_TEXT=$(textsha "$ART/hi5622_wifi.h2role.repro.ko" repro)
R_TEXT=$(textsha "$REF" ref)
R_SIZE=$(size "$REF"); R_SHA=$(sha "$REF"); R_PAR=$(npar "$REF")
U_SIZE=$(size "$ART/hi5622_wifi.h2role.repro.unstripped.ko")
U_SHA=$(sha "$ART/hi5622_wifi.h2role.repro.unstripped.ko")

{
	echo "# wifi-r2r3 - the h2role tree verification build (host-only; no device contact)"
	echo "# date: $(LC_ALL=C date -u +%Y-%m-%dT%H:%M:%SZ)"
	echo "tree        : $SRC (copied to $TREE)"
	echo "kernel      : $KDIR"
	echo "cross       : $CROSS"
	echo "build       : 0 warnings, 0 errors; R2/R3 objects compiled"
	echo "repro stub  : $G_SIZE B sha256 $G_SHA params=$G_PAR vermagic [$G_VM]"
	echo "repro unstrip: $U_SIZE B sha256 $U_SHA"
	echo "fire artifact: $R_SIZE B sha256 $R_SHA params=$R_PAR"
	echo "text repro  : $G_TEXT"
	echo "text fire   : $R_TEXT"
	echo "text match  : $([ "$G_TEXT" = "$R_TEXT" ] && echo YES || echo NO)"
	echo "whole match : $([ "$G_SHA" = "$R_SHA" ] && echo YES || echo NO)"
} | tee "$LOG/01-verify.txt"

[ "$G_TEXT" = "$R_TEXT" ] || die "the .text differs from the fire artifact (source drift?)"
[ "$G_PAR" = "$R_PAR" ] || die "param count differs"
[ "$G_SIZE" = "$R_SIZE" ] || die "stripped size differs"
[ "$G_SHA" = "$R_SHA" ] || die "whole-file sha differs from the fire artifact"
echo "PASS: the CURRENT h2role tree rebuilds byte-identically to the fire artifact"
