#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-vapmacfire.sh - reproducible host build of the wifi-vapmac-fire
# module ("vapmacfire" = the wifi-beacon-variance series + this lane's
# key-0x0000 set_mac_addr step) from the pinned firepack beaconfix3 base tree
# and the two pinned deltas.  HOST-ONLY: no device, no network, no flash.
#
#   base tree : /home/shibbityshwab/firepack/_basetrees/beaconfix3-build
#               (the shipped beaconfix3 source; sha-pinned below)
#   delta 0   : patches/0000-beaconvar-series-snapshot.patch - the committed
#               wifi-beacon-variance series (22 hunks / 7 files: the band-
#               generic 2.4 extension + the C2 ctx_create_band fix), AS IT WAS
#               when that lane's own artifact 1bcf0758...6f7f59 (387,980 B,
#               69 params) was built (2026-11-27 ~17:12, host clock).  A
#               lane-local snapshot is used because the sibling lane revised
#               its patch/apply script while this lane was running (see
#               REPORT.md "concurrency"); every output pin below is the
#               sibling build script's own pin, so the content is that series,
#               not a variant.  Its own patch sha256 was a4f8f9ee...3258.
#   delta 1   : patches/0001-vapmacfire.patch - this lane's steps: the
#               key-0x0000 set_mac_addr identity post, the Rung 2/3
#               key-0x0069 set_mode_event and key-0x0073 vap_state_syn posts,
#               the key-0x0065 body[1] FSM-mode override, and (turn 3) the
#               key-0x07E8 chan_tx_cali_sync post plus the plan_chan_first
#               order change (the stock's channel message FIRST).
#   build env : the firepack REBUILD.md toolchain (OpenWrt 6.18.60 kernel
#               tree + gcc-14.4.0 musl-eabi cross; OpenWrt strip-kmod.sh with
#               NO_RENAME=1 and CROSS exported; the first root that has BOTH
#               the kernel autoconf.h and the cross gcc is used - the lab
#               toolchain dirs are shared with other lanes and were observed
#               to disappear/reappear while an OpenWrt build ran)
#   outputs   : /home/shibbityshwab/vapmacfire/artifacts/ (never /tmp)
#
# Nothing here touches the router or the firmware.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/firepack/_basetrees/beaconfix3-build}
BV=${BV:-/home/shibbityshwab/vapmacfire}
WORK=${WORK:-$BV/build/tree}
ART=${ART:-$BV/artifacts}
set -u

die() { echo "build-vapmacfire: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$BASE/hi5622_scan.c" ] || die "the firepack beaconfix3 base tree is absent: $BASE"
[ -f "$LANE/patches/0000-beaconvar-series-snapshot.patch" ] || die "the beaconvar-series snapshot patch is absent"
[ -f "$LANE/patches/0001-vapmacfire.patch" ] || die "the lane patch is absent"

# ---- kernel tree / cross toolchain (the firepack REBUILD.md env) ----------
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
echo "env: KDIR=$KDIR"

# ---- 1. clean copy of the pinned base tree + the two deltas ---------------
rm -rf "$WORK"
mkdir -p "$WORK" "$ART"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$BASE/" "$WORK/"
# the base tree files must equal the firepack pins (byte-exact)
[ "$(sha "$BASE/hi5622_scan.c")" = 6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b ] || \
	die "base hi5622_scan.c drifted"
[ "$(sha "$BASE/hi5622_vap_start_g0.c")" = a4165e7aa0be97821ada1bb32949f67a467bc7d587afd4531faf0b42c63bb011 ] || \
	die "base hi5622_vap_start_g0.c drifted"
[ "$(sha "$BASE/hi5622_vap_start_g0.h")" = ecb22567a7026a4d87cb9c26d039e27fb4893c5386dde8bd8c579030aa614dd3 ] || \
	die "base hi5622_vap_start_g0.h drifted"
[ "$(sha "$BASE/hi5622_band_start.c")" = 71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c ] || \
	die "base hi5622_band_start.c drifted"
[ "$(sha "$BASE/h2d_send_logic.c")" = 2226688e52289af0e60cb02bfe41c0bb8c1513fdc13250f7494a4ff59da2d820 ] || \
	die "base h2d_send_logic.c drifted"
[ "$(sha "$BASE/h2d_send_logic.h")" = d87d237e372416ad08636e9a1c60743689768419fee83b88b6c77c4f52307fde ] || \
	die "base h2d_send_logic.h drifted"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0000-beaconvar-series-snapshot.patch" ) || \
	die "the beaconvar-series snapshot delta did not apply to the pinned base tree"
# delta 0 must reproduce the sibling build script's patched-file pins
[ "$(sha "$WORK/hi5622_scan.c")" = f5ad980133fbff8e460eb67467db48f257256d335e064b8a546388efed91a8c8 ] || \
	die "delta 0 hi5622_scan.c drifted"
[ "$(sha "$WORK/hi5622_vap_start_g0.c")" = 40525020672b42dab7d82c707bd3f1c1359876faeafc3f721b7477914ed2c6b9 ] || \
	die "delta 0 hi5622_vap_start_g0.c drifted"
[ "$(sha "$WORK/hi5622_vap_start_g0.h")" = 13ea88c4f937442ea52374bde71eee34341b57a9a5eff6827b070e63711af44a ] || \
	die "delta 0 hi5622_vap_start_g0.h drifted"
[ "$(sha "$WORK/hi5622_band_start.c")" = ad38e51af4ebf7ecdda530a49444e1d54fad05fbd6e4a93747ccbc0d310374b1 ] || \
	die "delta 0 hi5622_band_start.c drifted"
[ "$(sha "$WORK/h2d_send.c")" = 3681df1a2d631e05cdfbe76bca883f5eda1133b5889e507edf8d32b53cd180ac ] || \
	die "delta 0 h2d_send.c drifted"
[ "$(sha "$WORK/h2d_send_logic.c")" = f4e36d503dc9aa33963126e85428314305437eab11f8c8fe106c2ea2f608c982 ] || \
	die "delta 0 h2d_send_logic.c drifted"
[ "$(sha "$WORK/h2d_send_logic.h")" = ee9b209893d7618f094a3e7dbf1ea611d5da3e5f776587311d0402b5294d717d ] || \
	die "delta 0 h2d_send_logic.h drifted"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0001-vapmacfire.patch" ) || \
	die "the lane delta did not apply to the beaconvar tree"
# delta 1 must reproduce this lane's patched-file pins (byte-exact)
[ "$(sha "$WORK/hi5622_scan.c")" = 92a56be73dd62e79eff3843515c04f6296d6ee63d065d66d85e08cc9126537e6 ] || \
	die "patched hi5622_scan.c drifted"
[ "$(sha "$WORK/hi5622_scan_logic.c")" = 74a74f0f87e9b448a4a046931835b057fbd89dce8dc93897129ecb52d548914a ] || \
	die "patched hi5622_scan_logic.c drifted"
[ "$(sha "$WORK/hi5622_scan_logic.h")" = df084eff2950162aa9f33fa74a4839eda0bb681678c0bd9f948f9dd62bb4dee4 ] || \
	die "patched hi5622_scan_logic.h drifted"
[ "$(sha "$WORK/hi5622_vap_set_mac.c")" = ea58de9248a5d3d3c77170757e269c6704ff1e03a4b9f751228566a9c5c628ce ] || \
	die "new hi5622_vap_set_mac.c drifted"
[ "$(sha "$WORK/hi5622_vap_set_mac.h")" = 0256280849eccebc62eb7cd5b3ec96511e537325e4757a2b3a8cfd05af8731b8 ] || \
	die "new hi5622_vap_set_mac.h drifted"
[ "$(sha "$WORK/hi5622_vap_fsm.c")" = 382d6a5bf2290197758119846320907afc90504a15fa1b77cfbf43bdbd0d2fee ] || \
	die "new hi5622_vap_fsm.c drifted"
[ "$(sha "$WORK/hi5622_vap_fsm.h")" = 497f060f1aac9aaad3c7782fbe51eed282fcce6e385de5030e210c7c33545146 ] || \
	die "new hi5622_vap_fsm.h drifted"
[ "$(sha "$WORK/hi5622_chan_txcali.c")" = 4854f58adb6f3a43543896c391eea51f17ad4ffa85bd9f637e098be709d8e381 ] || \
	die "new hi5622_chan_txcali.c drifted"
[ "$(sha "$WORK/hi5622_chan_txcali.h")" = 21c84af5ca526c7d7c7e7e3fcd0099c9a8b522770d6b8ec2ef5c7cf522dc3794 ] || \
	die "new hi5622_chan_txcali.h drifted"
[ "$(sha "$WORK/hi5622_vap_start_g0.c")" = 81ce2f1bb6c0d7f21fa1db4a1489593b6dd03cc2b1ec68b9f85831ead26d709a ] || \
	die "patched hi5622_vap_start_g0.c drifted (the 0x0065 body[1] state field)"
[ "$(sha "$WORK/hi5622_vap_start_g0.h")" = 02cb50290907afff88834d74e4c9179e176f79b75cb22b33736500ca72e16db2 ] || \
	die "patched hi5622_vap_start_g0.h drifted (the 0x0065 plan state field)"
[ "$(sha "$WORK/Kbuild")" = a28e88d74f9265cc2eb44d1ff528d7fcc83660a378a7bdc72feaaf399e31ab25 ] || \
	die "patched Kbuild drifted"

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
[ "$parms" = 75 ] || die "parameter count drifted: $parms != 75 (68 beaconfix3 + the seven lane knobs)"
[ "$size" = 407112 ] || die "size drifted: $size != 407112"
[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] || die "vermagic drifted: $vm"
[ "$(sha "$ART/hi5622_wifi.ko")" = e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124 ] || \
	die "whole-file sha drifted (the source pins above are exact; this gate is the final environment identity)"
echo "artifact: $ART/hi5622_wifi.ko"
echo "  size    : $size"
echo "  sha256  : $(sha "$ART/hi5622_wifi.ko")"
echo "  params  : $parms"
echo "  vermagic: $vm"
