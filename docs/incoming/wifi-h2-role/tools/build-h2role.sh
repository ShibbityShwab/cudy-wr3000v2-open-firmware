#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-h2role.sh - reproducible host build of the wifi-h2-role module
# ("h2role" = the wifi-double-setmac module + this lane's temporary per-link
# role-byte window: save u8[per-link+1], set it to 1, post the second
# key-0x0000 set_mac (the record's role bits become the full 0x000B), restore
# the saved 0 before the AP start/beacon build).  HOST-ONLY: no device, no
# network, no flash.
#
#   base tree : /home/shibbityshwab/doublemac/build/tree-doublemac
#               (the wifi-double-setmac build tree = the D1 tree + the
#               set_mac_twice delta + the gated hi5622_fw_ram_write helper;
#               sha-pinned below and its artifact re-derived byte-exactly as
#               the f2d277e9 baseline BEFORE this lane's delta)
#   delta     : patches/0001-h2-role-temp-write.patch - additions only,
#               1 file (hi5622_scan.c: the role_temp_write param + the
#               save/write/restore window inside the existing twice step)
#   build env : the OpenWrt 6.18.60 kernel tree + gcc-14.4.0 musl-eabi cross
#               (the first lab root that has BOTH the kernel autoconf.h and the
#               cross gcc is used; the lab roots are shared with other lanes
#               and have been observed to disappear/reappear while an OpenWrt
#               build runs)
#   outputs   : /home/shibbityshwab/h2role/ (never /tmp)
#
# Nothing here touches the router or the firmware.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/doublemac/build/tree-doublemac}
BV=${BV:-/home/shibbityshwab/h2role}
WORK=${WORK:-$BV/build/tree-h2role}
ART=${ART:-$BV/artifacts}
LOG=${LOG:-$BV/evidence}
PATCH=$LANE/patches/0001-h2-role-temp-write.patch
set -u

die() { echo "build-h2role: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$BASE/hi5622_scan.c" ] || die "the doublemac base tree is absent: $BASE"
[ -f "$PATCH" ] || die "the lane patch is absent: $PATCH"

# ---- base tree pins (the wifi-double-setmac build tree) ------------------
[ "$(sha "$BASE/hi5622_scan.c")" = d299371bf4c343bde37d5aa0b28f7f860244ff9137966cd0e45d59cfb9492915 ] || \
	die "base hi5622_scan.c drifted"
[ "$(sha "$BASE/transport.c")" = d578137c2e30482c9b5bd8c5fcdf146e057176d9604e9069dfc5eab72f8abf70 ] || \
	die "base transport.c drifted"
[ "$(sha "$BASE/hi5622_driver.h")" = f9fde7ee488f29bdf645d98359fef665cff2749d179041d6ba788e7728773ac2 ] || \
	die "base hi5622_driver.h drifted"
[ "$(sha "$BASE/hi5622_beacon5g.h")" = e150e0250270198e4d010fb90b8770fa6e9ba6cf280cd6e37a00f11e0d0fee47 ] || \
	die "base hi5622_beacon5g.h drifted"
[ "$(sha "$BASE/vapstart_frames.c")" = 11aa3950ee49aa9b893faaea76932719b47247cf31fe21d3cfcd7469e6cd2664 ] || \
	die "base vapstart_frames.c drifted"
[ "$(sha "$BASE/Kbuild")" = 6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6 ] || \
	die "base Kbuild drifted"
[ "$(sha "$PATCH")" = e8dd32b66de699f184371ea7f59ecc8f7eaab2d89751a6f78234b17df365ee84 ] || \
	die "the lane patch drifted"

# ---- kernel tree / cross toolchain (the shared lab env) ------------------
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
[ -d "${KDIR:-}" ] || die "no 6.18.60 kernel tree with a matching cross toolchain was found"
export STAGING_DIR
CROSS=$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
[ -x "${CROSS}gcc" ] || die "the OpenWrt cross gcc is missing"
export CROSS
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
echo "env: KDIR=$KDIR"

# ---- 1. clean copy of the pinned doublemac base tree ---------------------
rm -rf "$WORK"
mkdir -p "$WORK" "$ART" "$LOG"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log \
	--exclude MANIFEST.sha256 --exclude '.t1' --exclude '.t2' \
	"$BASE/" "$WORK/"

# ---- 2. baseline identity of the copied tree (BEFORE the delta) ----------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$LOG/00-baseline-build.log" 2>&1 || { tail -40 "$LOG/00-baseline-build.log" >&2; die "the baseline build failed"; }
[ "$(grep -c 'warning:' "$LOG/00-baseline-build.log" || true)" = 0 ] || die "the baseline build warned"
[ "$(grep -c 'error:' "$LOG/00-baseline-build.log" || true)" = 0 ] || die "the baseline build errored"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.doublemac.repro.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.doublemac.repro.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.doublemac.repro.ko" || die "strip-kmod.sh failed (baseline)"
[ "$(sha "$ART/hi5622_wifi.doublemac.repro.ko")" = f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b ] || \
	die "the copied tree does not reproduce the doublemac artifact f2d277e9 (wrong base tree or env)"
[ "$(stat -c %s "$ART/hi5622_wifi.doublemac.repro.ko")" = 423896 ] || die "baseline size drifted"
[ "$(modinfo "$ART/hi5622_wifi.doublemac.repro.ko" | grep -c '^parm:')" = 80 ] || die "baseline param count drifted"
echo "baseline: f2d277e9 (423896 B, 80 params) reproduced from the copied doublemac tree"

# ---- 3. apply the delta and verify the patched-file pin ------------------
( cd "$WORK" && patch -p1 -s -i "$PATCH" ) || die "the lane patch did not apply to the doublemac base tree"
[ "$(sha "$WORK/hi5622_scan.c")" = ae689da1028cb3c709ac5ca0edc126b796d5ef13be70196b098ebbc5fd2da356 ] || \
	die "patched hi5622_scan.c drifted"
# the delta must not touch any other source file
n=0
for f in "$WORK"/*.c "$WORK"/*.h "$WORK"/Kbuild; do
	[ -f "$f" ] || continue
	b="$BASE/$(basename "$f")"
	case "$(basename "$f")" in
	hi5622_scan.c) continue ;;
	esac
	[ -f "$b" ] || continue
	cmp -s "$f" "$b" || die "the delta changed $(basename "$f")"
	n=$((n + 1))
done
echo "delta: hi5622_scan.c only ($n other source files byte-identical)"

# ---- 4. build ------------------------------------------------------------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$LOG/01-h2role-build.log" 2>&1 || { tail -40 "$LOG/01-h2role-build.log" >&2; die "the module build failed"; }
[ "$(grep -c 'warning:' "$LOG/01-h2role-build.log" || true)" = 0 ] || die "the build warned"
[ "$(grep -c 'error:' "$LOG/01-h2role-build.log" || true)" = 0 ] || die "the build errored"
echo "build: 0 warnings, 0 errors"

# ---- 5. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) --------------
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.h2role.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.h2role.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.h2role.ko" || die "strip-kmod.sh failed"

# ---- 6. artifact identity (the pins the fire recipe checks) --------------
size=$(stat -c %s "$ART/hi5622_wifi.h2role.ko")
parms=$(modinfo "$ART/hi5622_wifi.h2role.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.h2role.ko")
[ "$parms" = 81 ] || die "parameter count drifted: $parms != 81 (the doublemac 80 + role_temp_write)"
[ "$size" = 427528 ] || die "size drifted: $size != 427528"
[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] || die "vermagic drifted: $vm"
[ "$(sha "$ART/hi5622_wifi.h2role.ko")" = d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c ] || \
	die "whole-file sha drifted (the source pins above are exact; this gate is the final environment identity)"
[ "$(sha "$ART/hi5622_wifi.h2role.unstripped.ko")" = 8d0dd35fa187d6b43d17a1b5bb4bfcddbe2ce587348c034d0c5a99abcc53e38b ] || \
	die "unstripped sha drifted"
echo "artifact: $ART/hi5622_wifi.h2role.ko"
echo "  size    : $size"
echo "  sha256  : $(sha "$ART/hi5622_wifi.h2role.ko")"
echo "  params  : $parms"
echo "  vermagic: $vm"
