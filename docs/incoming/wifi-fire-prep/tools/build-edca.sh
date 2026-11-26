#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-edca.sh - lane wifi-fire-prep (TASK 1) reproducible host build
# of the EDCA payload fix on the IMAGE #3 merged module lineage.
#
# HOST-ONLY: no device access, no firmware write, no flash.  Applies the
# committed EDCA payload-tail patch to the pinned IMAGE #3 merged module tree
# (/tmp/wifi-image-3-module, the a717c86d source), builds the clean-room
# 6.18.60 module with the same toolchain/env as the app-ie-image3 lane,
# strips it to the OpenWrt installed form and records the artefact pins.
# The .ko is LOCAL EVIDENCE ONLY (/tmp, never committed).
#
# The patch is the wifi-f1-from-capture/FIRE-RECIPE.md sec. 1 delta:
# in h2d_frames.c h2d_build_g0_id1d_edca_opt(), after the payload zeroing,
#   memset(f->payload + 20u, 0xff, 40u);  /* payload_len stays 0x3c, frame total 72 */
# (the stock hmac_edca_opt_timeout_fn payload is 20 x 00 then 40 x ff).
# No other change.
#
# Base tree: ${TREE_SRC:-/tmp/wifi-image-3-module} (the IMAGE #3 merged module
# source tree, 97-file manifest opensource/docs/incoming/app-ie-image3/
# evidence/base-tree.sha256).  The base control build reproduces the shipped
# IMAGE #3 module exactly (installed 358,544 B sha256 a717c86d...,
# .text 494ccd42..., 64 params).
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
[ -n "${TREE_SRC}" ] || TREE_SRC=/tmp/wifi-image-3-module
[ -n "${WORK}" ] || WORK=/tmp/fireprep-edca-build
[ -n "${ART}" ] || ART=/tmp/fireprep-edca-art
[ -n "${BASECHK}" ] || BASECHK=/tmp/fireprep-edca-basecheck
set -u

die() { echo "build-edca: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
expect_sha() { # file expected label
	got=$(sha "$1")
	[ "$got" = "$2" ] || die "$3 drifted: $got != $2"
}

[ -f "$TREE_SRC/hi5622_scan.c" ] || {
	echo "build-edca: base tree $TREE_SRC absent" >&2
	echo "  the IMAGE #3 module tree is /tmp/wifi-image-3-module (scratch, not committed)" >&2
	exit 2; }
[ -f "$LANE/patches/0001-edca-payload-tail.patch" ] || die "the EDCA patch is absent"

# ---- source pins: the IMAGE #3 merged module tree (a717c86d source) -------
expect_sha "$TREE_SRC/Kbuild" b4f98773547d0d7643be7c401d7d25cd40eae896b6ac49383647177f1731087e "base Kbuild"
expect_sha "$TREE_SRC/h2d_frames.c" f6b6da912445c8827cf5202263b581831b8e3389acf5c72d7df2e0c3db748b49 "base h2d_frames.c"
( cd "$TREE_SRC" && sha256sum -c "$LANE/../app-ie-image3/evidence/base-tree.sha256" >/dev/null 2>&1 ) ||
	die "the base tree manifest does not verify (wrong/changed IMAGE #3 tree)"

# ---- source pins: the committed EDCA patch --------------------------------
expect_sha "$LANE/patches/0001-edca-payload-tail.patch" 802b0604ec180f72d18e43afb05fc20c2531b579cc1611f78e4569411ac99a84 "patches/0001-edca-payload-tail.patch"
# the patched h2d_frames.c (the ONLY file the patch touches)
expect_sha "/tmp/fireprep-edca/h2d_frames.c" c23c043bc41fbe3a836f1a37584906fe34f6f37246c24a9bc2d2b96afa647678 "patched h2d_frames.c (prerequisite: cp -a base + patch)"

# ---- kernel tree / cross toolchain (the app-ie-image3 lane's env) ---------
KDIR=
STAGING_DIR=
for root in /home/shibbityshwab/openwrt-lab-upstream-target \
	    /home/shibbityshwab/openwrt-lab-selectorfix-img \
	    /home/shibbityshwab/openwrt-lab-verify \
	    /home/shibbityshwab/openwrt-lab-selectorfix-k \
	    /home/shibbityshwab/openwrt-lab; do
	c=$root/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60
	if [ -d "$c" ] && [ -f "$c/include/generated/autoconf.h" ]; then
		KDIR=$c; STAGING_DIR=$root/staging_dir; break
	fi
done
[ -d "${KDIR:-}" ] || die "the 6.18.60 kernel tree was not found"
[ -n "${STAGING_DIR:-}" ] || die "staging dir not found"
export STAGING_DIR
CROSS=$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
[ -x "${CROSS}gcc" ] || die "the OpenWrt cross gcc is missing"
export CROSS

# ---- 0. base control build (re-proves the shipped module identity) --------
rm -rf "$BASECHK"
mkdir -p "$BASECHK"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$TREE_SRC/" "$BASECHK/"
make -s -j4 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$BASECHK" modules \
	> "$BASECHK/build.log" 2>&1 || die "base control build failed (see $BASECHK/build.log)"
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
cp "$BASECHK/hi5622_wifi.ko" "$BASECHK/hi5622_wifi.installed.ko"
NO_RENAME=1 sh "$STRIP" "$BASECHK/hi5622_wifi.installed.ko" || die "base strip failed"
BASE_PARAMS=$(modinfo "$BASECHK/hi5622_wifi.installed.ko" | grep -c '^parm:')
BASE_SHA=$(sha "$BASECHK/hi5622_wifi.installed.ko")
BASE_WARN=$(grep -c 'warning:' "$BASECHK/build.log" || true)
[ "$BASE_SHA" = a717c86db2b974cfa4c5560648508cbb589f67b47393a48993ee8eb939321fed ] ||
	die "base control build drifted: $BASE_SHA != a717c86d (toolchain/tree changed)"
echo "base control: installed $BASE_SHA ${BASE_PARAMS} params (shipped a717c86d reproduced)"

# ---- 1. clean copy of the pinned IMAGE #3 base + the EDCA patch -----------
rm -rf "$WORK" "$ART"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$TREE_SRC/" "$WORK/"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0001-edca-payload-tail.patch" ) ||
	die "the EDCA patch does not apply to the pinned IMAGE #3 base"
expect_sha "$WORK/h2d_frames.c" c23c043bc41fbe3a836f1a37584906fe34f6f37246c24a9bc2d2b96afa647678 "patched h2d_frames.c in WORK"
# the patch must touch exactly one file: compare source manifests
# (base vs WORK), expect exactly h2d_frames.c to differ
( cd "$TREE_SRC" && sha256sum $(find . \( -name '*.c' -o -name '*.h' -o -name '*.inc' -o -name 'Kbuild' -o -name 'Makefile' -o -name '*.symvers' \) | sort) | sort -k2 ) > "$ART/base-src-manifest.txt"
( cd "$WORK" && sha256sum $(find . \( -name '*.c' -o -name '*.h' -o -name '*.inc' -o -name 'Kbuild' -o -name 'Makefile' -o -name '*.symvers' \) | sort) | sort -k2 ) > "$ART/work-src-manifest.txt"
diff "$ART/base-src-manifest.txt" "$ART/work-src-manifest.txt" > "$ART/src-delta.txt" || true
delta_lines=$(grep -c '^[<>]' "$ART/src-delta.txt" || true)
[ "$delta_lines" = 2 ] || { cat "$ART/src-delta.txt" >&2; die "unexpected source deltas in WORK ($delta_lines lines)"; }
grep -q '^>.*h2d_frames.c$' "$ART/src-delta.txt" || { cat "$ART/src-delta.txt" >&2; die "the differing source is not h2d_frames.c"; }

# ---- 2. build ------------------------------------------------------------
make -j4 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$ART/build.log" 2>&1 || die "the module build failed (see $ART/build.log)"
warn=$(grep -c 'warning:' "$ART/build.log" || true)
err=$(grep -c 'error:' "$ART/build.log" || true)
[ "$err" = 0 ] || die "the module build reported errors"
[ "$warn" = 0 ] || die "the module build reported $warn warning(s)"

# ---- 3. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) -----------
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.ko" || die "strip-kmod.sh failed"

# ---- 4. artefact identity (the pins the fire recipe checks) -----------
size=$(stat -c %s "$ART/hi5622_wifi.ko")
parms=$(modinfo "$ART/hi5622_wifi.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.ko")
[ "$parms" = "$BASE_PARAMS" ] || die "parameter count drifted: $parms != base $BASE_PARAMS"
${CROSS}objcopy -O binary --only-section=.text "$ART/hi5622_wifi.ko" "$ART/.text.bin"

# ---- 5. summary ----------------------------------------------------------
{
	echo "# build-edca.sh summary ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "KDIR=$KDIR"
	echo "CROSS=$CROSS"
	echo "base control : installed $(sha "$BASECHK/hi5622_wifi.installed.ko") ($(stat -c %s "$BASECHK/hi5622_wifi.installed.ko") B) $BASE_PARAMS params, warnings=$BASE_WARN"
	echo "installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
	echo "  vermagic   : $vm"
	echo "  .text      : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
	echo "unstripped   : $(sha "$ART/hi5622_wifi.unstripped.ko")  $(stat -c %s "$ART/hi5622_wifi.unstripped.ko") B"
	echo "warnings     : $warn   errors: $err"
	echo "patch        : $(sha "$LANE/patches/0001-edca-payload-tail.patch")"
} | tee "$ART/build-summary.txt"

echo "build-edca: PASS"
echo "  base      : IMAGE #3 merged module tree (a717c86d source), control build MATCH"
echo "  installed : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
echo "  .text     : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
echo "  work tree : $WORK  (installed sha is pinned for WORK=$WORK: module"
echo "  strings embed the build path; another WORK gives another file hash but"
echo "  the same .text hash.)"
