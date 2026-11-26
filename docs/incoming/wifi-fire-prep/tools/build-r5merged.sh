#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-r5merged.sh - lane wifi-fire-prep (TASK 2) reproducible host
# build of the R5 band1 lineage PORTED onto the IMAGE #3 merged module tree.
#
# HOST-ONLY: no device access, no firmware write, no flash.  Applies the four
# committed port patches (the band1 lineage's final R5 state, byte-identical
# to the /tmp/r5-build tree of wifi-band1-start-send-5) onto the pinned
# IMAGE #3 merged module tree, builds the clean-room 6.18.60 module with the
# app-ie-image3 lane's toolchain/env, strips it to the OpenWrt installed form
# and records the artefact pins.  The .ko is LOCAL EVIDENCE ONLY (/tmp).
#
# The port (see README.md sec. "R5-on-merged port" for the assessment):
#   base    /tmp/wifi-image-3-module (a717c86d source, 97-file manifest)
#   + 0001-r5merged-new-files     hi5622_vap_start_g0.{c,h} + hi5622_band_start.{c,h}
#                                 (the gate-inverted R5 state, from /tmp/r5-build)
#   + 0002-r5merged-scan          hi5622_scan.c: includes, extern vap_add index,
#                                 vap_start_g0/band_start/band_start_fallback
#                                 params + outcome statics, read-state snapshot
#                                 helpers, the R5 phase-A/B plan + post sites,
#                                 the post_ap_seq_frames refactor, status lines
#   + 0003-r5merged-scan-logic    plan enum (VAP_START_G0/BAND_START steps, R5
#                                 order), plan signature, plan fill, step names
#   + 0004-r5merged-kbuild        + hi5622_band_start.o + hi5622_vap_start_g0.o
#   The result is byte-identical to the R5 lineage's hi5622_scan.c /
#   hi5622_scan_logic.{c,h} / the four band1 files; the merged tree keeps its
#   he_caps/BA files and parameters.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
[ -n "${TREE_SRC}" ] || TREE_SRC=/tmp/wifi-image-3-module
[ -n "${WORK}" ] || WORK=/tmp/fireprep-r5merged-build
[ -n "${ART}" ] || ART=/tmp/fireprep-r5merged-art
[ -n "${BASECHK}" ] || BASECHK=/tmp/fireprep-edca-basecheck
set -u

die() { echo "build-r5merged: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
expect_sha() { # file expected label
	got=$(sha "$1")
	[ "$got" = "$2" ] || die "$3 drifted: $got != $2"
}

[ -f "$TREE_SRC/hi5622_scan.c" ] || {
	echo "build-r5merged: base tree $TREE_SRC absent" >&2
	exit 2; }
[ -f "$LANE/patches/0001-r5merged-new-files.patch" ] || die "port patches absent"

# ---- source pins: the IMAGE #3 merged module tree (a717c86d source) -------
( cd "$TREE_SRC" && sha256sum -c "$LANE/../app-ie-image3/evidence/base-tree.sha256" >/dev/null 2>&1 ) ||
	die "the base tree manifest does not verify (wrong/changed IMAGE #3 tree)"

# ---- source pins: the four committed port patches --------------------------
expect_sha "$LANE/patches/0001-r5merged-new-files.patch" f75619d4dd4c31f9f49791e8eacc77619c80633732f25d0ec2191e3d936b32a2 "patches/0001-r5merged-new-files.patch"
expect_sha "$LANE/patches/0002-r5merged-scan.patch" 5b62b6c44989cfe7d0de2978f7ac75cb4839dd1f38a709e50a736073b3663ba3 "patches/0002-r5merged-scan.patch"
expect_sha "$LANE/patches/0003-r5merged-scan-logic.patch" d86c3082057deee0e513ccfe50fb74c0d33a949a3159839615fd4bdb212059e7 "patches/0003-r5merged-scan-logic.patch"
expect_sha "$LANE/patches/0004-r5merged-kbuild.patch" c75416c64332dcee3f7423c1ef14d17f1aae82aedaaa867adcad25e73aa3ee02 "patches/0004-r5merged-kbuild.patch"
expect_sha "$LANE/patches/0005-r5merged-vap-add-index.patch" cbf74b5247f057edb294d85e233e84c18e10b428dc07885cd9eca2c73cfe8e43 "patches/0005-r5merged-vap-add-index.patch"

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
export STAGING_DIR
CROSS=$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
[ -x "${CROSS}gcc" ] || die "the OpenWrt cross gcc is missing"
export CROSS

# ---- 0. base control build (reuse the verified cached control if present) --
if [ -f "$BASECHK/hi5622_wifi.installed.ko" ] &&
   [ "$(sha "$BASECHK/hi5622_wifi.installed.ko")" = a717c86db2b974cfa4c5560648508cbb589f67b47393a48993ee8eb939321fed ]; then
	echo "base control: cached a717c86d control build re-verified (same toolchain/env)"
else
	rm -rf "$BASECHK"; mkdir -p "$BASECHK"
	rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
		--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
		--exclude Module.symvers --exclude build.log "$TREE_SRC/" "$BASECHK/"
	make -s -j4 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$BASECHK" modules \
		> "$BASECHK/build.log" 2>&1 || die "base control build failed"
	STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
	cp "$BASECHK/hi5622_wifi.ko" "$BASECHK/hi5622_wifi.installed.ko"
	NO_RENAME=1 sh "$STRIP" "$BASECHK/hi5622_wifi.installed.ko" || die "base strip failed"
	[ "$(sha "$BASECHK/hi5622_wifi.installed.ko")" = a717c86db2b974cfa4c5560648508cbb589f67b47393a48993ee8eb939321fed ] ||
		die "base control build drifted (toolchain/tree changed)"
	echo "base control: a717c86d reproduced"
fi

# ---- 1. clean copy of the pinned base + the four port patches -------------
rm -rf "$WORK" "$ART"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$TREE_SRC/" "$WORK/"
for p in 0001-r5merged-new-files 0002-r5merged-scan 0003-r5merged-scan-logic 0004-r5merged-kbuild 0005-r5merged-vap-add-index; do
	( cd "$WORK" && patch -p1 -s < "$LANE/patches/$p.patch" ) ||
		die "port patch $p does not apply to the pinned IMAGE #3 base"
done
# the ported state must be byte-identical to the R5 lineage's files
expect_sha "$WORK/hi5622_scan.c" 86d6c57ecc98d80906af1eeee1e5d6641c21a7ed5c1b2b53c70b85236b5b9373 "ported hi5622_scan.c"
expect_sha "$WORK/hi5622_scan_logic.c" 15c50d34fa7ed0f9bd5262e5b317c13a97228207dcc599673b72788e2b9bcfea "ported hi5622_scan_logic.c"
expect_sha "$WORK/hi5622_scan_logic.h" 6af774ef76b730c8f45d621bf338d12b041b96a3792be985df59ac5092a603e8 "ported hi5622_scan_logic.h"
expect_sha "$WORK/hi5622_vap_start_g0.c" 346b5441af3aef8b02f968733e54009039c542ee4175ce08a386f99a347bb52e "ported hi5622_vap_start_g0.c"
expect_sha "$WORK/hi5622_vap_start_g0.h" 81533d9ce2e1c984486d6ad8e44a4a09dc33ba97830a94861651f805dee70330 "ported hi5622_vap_start_g0.h"
expect_sha "$WORK/hi5622_band_start.c" 71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c "ported hi5622_band_start.c"
expect_sha "$WORK/hi5622_band_start.h" e2f059cfeab14478facd1cabd7f5642bfa060201c11da9e0407ad66e60266139 "ported hi5622_band_start.h"
expect_sha "$WORK/Kbuild" 9dd539ecf212cb84f55daf5e9b1d6e5798e1f4be5c745cf92639da07a9267a29 "ported Kbuild"
expect_sha "$WORK/hi5622_vapscan_provider.c" b66da889342e35fb868c154c49c467dd7a0e1b85df6599b5574ca85513a7b764 "ported hi5622_vapscan_provider.c"

# ---- 2. build ------------------------------------------------------------
make -j4 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$ART/build.log" 2>&1 || { tail -40 "$ART/build.log" >&2; die "the module build failed (see $ART/build.log)"; }
warn=$(grep -c 'warning:' "$ART/build.log" || true)
err=$(grep -c 'error:' "$ART/build.log" || true)
[ "$err" = 0 ] || die "the module build reported errors"
[ "$warn" = 0 ] || die "the module build reported $warn warning(s)"

# ---- 3. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) -----------
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.ko" || die "strip-kmod.sh failed"

# ---- 4. artefact identity (the pins the fire recipe checks) -----------
size=$(stat -c %s "$ART/hi5622_wifi.ko")
parms=$(modinfo "$ART/hi5622_wifi.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.ko")
[ "$parms" = 68 ] || die "parameter count drifted: $parms != 68 (64 merged + vap_add_index + vap_start_g0 + band_start + band_start_fallback)"
modinfo -p "$ART/hi5622_wifi.ko" | grep -q '^vap_start_g0: ' || die "vap_start_g0 parameter missing"
modinfo -p "$ART/hi5622_wifi.ko" | grep -q '^band_start: ' || die "band_start parameter missing"
modinfo -p "$ART/hi5622_wifi.ko" | grep -q '^band_start_fallback: ' || die "band_start_fallback parameter missing"
modinfo -p "$ART/hi5622_wifi.ko" | grep -q '^vap_add_index: ' || die "vap_add_index parameter missing"
modinfo -p "$ART/hi5622_wifi.ko" | grep -q '^he_caps: ' || die "he_caps parameter missing (merged set must remain)"
${CROSS}objcopy -O binary --only-section=.text "$ART/hi5622_wifi.ko" "$ART/.text.bin"

# ---- 5. summary ----------------------------------------------------------
{
	echo "# build-r5merged.sh summary ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "KDIR=$KDIR"
	echo "CROSS=$CROSS"
	echo "base control : a717c86d (the shipped IMAGE #3 module reproduced)"
	echo "installed    : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
	echo "  vermagic   : $vm"
	echo "  .text      : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
	echo "unstripped   : $(sha "$ART/hi5622_wifi.unstripped.ko")  $(stat -c %s "$ART/hi5622_wifi.unstripped.ko") B"
	echo "warnings     : $warn   errors: $err"
} | tee "$ART/build-summary.txt"

echo "build-r5merged: PASS"
echo "  base      : IMAGE #3 merged module tree (a717c86d source)"
echo "  port      : R5 band1 lineage state (byte-identical scan/band1 files)"
echo "  installed : $(sha "$ART/hi5622_wifi.ko")  $size B  $parms params"
echo "  .text     : $(sha "$ART/.text.bin")  $(stat -c %s "$ART/.text.bin") B"
