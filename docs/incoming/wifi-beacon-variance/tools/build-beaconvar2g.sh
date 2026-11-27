#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-beaconvar2g.sh - reproducible host build of the wifi-beacon-variance
# 2.4 GHz extension module ("beaconvar2g") from the pinned firepack beaconfix3
# base tree.  HOST-ONLY: no device, no network, no flash.
#
#   base tree : /home/shibbityshwab/firepack/_basetrees/beaconfix3-build
#               (the shipped beaconfix3 32b1655c source; 105 files, sha-pinned
#               below in KAT form)
#   delta     : this lane's single patch (patches/0001-beaconvar-2g.patch),
#               applied by tools/apply-beaconvar2g.py (both are equivalent;
#               the script is the executable form, the patch the review form)
#   build env : the firepack REBUILD.md toolchain (KDIR
#               openwrt-lab-upstream-target linux-6.18.60, OpenWrt
#               strip-kmod.sh NO_RENAME=1)
#   outputs   : /home/shibbityshwab/beaconvar/artifacts/ (never /tmp)
#
# Nothing here touches the router or the firmware.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/firepack/_basetrees/beaconfix3-build}
BV=${BV:-/home/shibbityshwab/beaconvar}
WORK=${WORK:-$BV/build/tree}
ART=${ART:-$BV/artifacts}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
set -u

die() { echo "build-beaconvar2g: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$BASE/hi5622_scan.c" ] || die "the firepack beaconfix3 base tree is absent: $BASE"
[ -f "$LANE/patches/0001-beaconvar-2g.patch" ] || die "the lane patch is absent"

# ---- kernel tree / cross toolchain (the firepack REBUILD.md env) ----------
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

# ---- 1. clean copy of the pinned base tree + the delta -------------------
rm -rf "$WORK"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$BASE/" "$WORK/"
"$PY" "$LANE/tools/apply-beaconvar2g.py" "$WORK" >/dev/null || \
	die "the delta did not apply to the pinned base tree"
# the base tree files must equal the firepack pins (byte-exact)
[ "$(sha "$BASE/hi5622_scan.c")" = 6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b ] || \
	die "base hi5622_scan.c drifted"
[ "$(sha "$BASE/hi5622_vap_start_g0.c")" = a4165e7aa0be97821ada1bb32949f67a467bc7d587afd4531faf0b42c63bb011 ] || \
	die "base hi5622_vap_start_g0.c drifted"
[ "$(sha "$BASE/hi5622_vap_start_g0.h")" = ecb22567a7026a4d87cb9c26d039e27fb4893c5386dde8bd8c579030aa614dd3 ] || \
	die "base hi5622_vap_start_g0.h drifted"
[ "$(sha "$BASE/hi5622_band_start.c")" = 71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c ] || \
	die "base hi5622_band_start.c drifted"
# the patched files must equal the lane pins (byte-exact)
[ "$(sha "$WORK/hi5622_scan.c")" = f5ad980133fbff8e460eb67467db48f257256d335e064b8a546388efed91a8c8 ] || \
	die "patched hi5622_scan.c drifted"
[ "$(sha "$WORK/hi5622_vap_start_g0.c")" = 40525020672b42dab7d82c707bd3f1c1359876faeafc3f721b7477914ed2c6b9 ] || \
	die "patched hi5622_vap_start_g0.c drifted"
[ "$(sha "$WORK/hi5622_vap_start_g0.h")" = 13ea88c4f937442ea52374bde71eee34341b57a9a5eff6827b070e63711af44a ] || \
	die "patched hi5622_vap_start_g0.h drifted"
[ "$(sha "$WORK/hi5622_band_start.c")" = ad38e51af4ebf7ecdda530a49444e1d54fad05fbd6e4a93747ccbc0d310374b1 ] || \
	die "patched hi5622_band_start.c drifted"
[ "$(sha "$WORK/h2d_send_logic.c")" = f4e36d503dc9aa33963126e85428314305437eab11f8c8fe106c2ea2f608c982 ] || \
	die "patched h2d_send_logic.c drifted"
[ "$(sha "$WORK/h2d_send_logic.h")" = ee9b209893d7618f094a3e7dbf1ea611d5da3e5f776587311d0402b5294d717d ] || \
	die "patched h2d_send_logic.h drifted"
[ "$(sha "$WORK/h2d_send.c")" = 3681df1a2d631e05cdfbe76bca883f5eda1133b5889e507edf8d32b53cd180ac ] || \
	die "patched h2d_send.c drifted"

# ---- 2. build ------------------------------------------------------------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$BV/build/build.log" 2>&1 || { tail -40 "$BV/build/build.log" >&2; die "the module build failed"; }
warn=$(grep -c 'warning:' "$BV/build/build.log" || true)
err=$(grep -c 'error:' "$BV/build/build.log" || true)
[ "$err" = 0 ] || die "the build reported errors"
[ "$warn" = 0 ] || die "the build reported $warn warning(s)"
echo "build: 0 warnings, 0 errors"

# ---- 3. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) --------------
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.ko" || die "strip-kmod.sh failed"

# ---- 4. artifact identity (the pins the fire recipe checks) --------------
size=$(stat -c %s "$ART/hi5622_wifi.ko")
parms=$(modinfo "$ART/hi5622_wifi.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.ko")
[ "$parms" = 69 ] || die "parameter count drifted: $parms != 69 (the lane adds exactly one: ctx_create_band)"
[ "$size" = 387980 ] || die "size drifted: $size != 387980"
[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] || die "vermagic drifted: $vm"
[ "$(sha "$ART/hi5622_wifi.ko")" = 1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59 ] || \
	die "whole-file sha drifted (build path/toolchain changed?)"
echo "artifact: $ART/hi5622_wifi.ko"
echo "  size   : $size"
echo "  sha256 : $(sha "$ART/hi5622_wifi.ko")"
echo "  params : $parms"
echo "  vermagic: $vm"
