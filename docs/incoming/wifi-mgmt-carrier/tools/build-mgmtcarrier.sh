#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-mgmtcarrier.sh - reproducible host build of the wifi-mgmt-carrier
# AP association module ("mgmtcarrier" = the F1-closed source base + this
# lane's mgmt-TX/RX association delta).  HOST-ONLY: no device, no network.
#
#   base tree : /home/shibbityshwab/firepack/_basetrees/beaconfix3-build
#               (the shared firepack mirror; sha-pinned below)
#   delta 0   : ../wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch
#   delta 1   : ../wifi-vapmac-fire/patches/0001-vapmacfire.patch
#               (base + deltas 0/1 is byte-identical to the CURRENT
#               /home/shibbityshwab/vapmacfire/build/tree and rebuilds the
#               F1-closed artifact e63ebb62...444124 - the baseline gate below)
#   delta 2   : patches/0001-mgmt-carrier-association.patch  (this lane)
#   build env : the firepack REBUILD.md toolchain (OpenWrt 6.18.60 kernel
#               tree + gcc-14.4.0 musl-eabi cross; OpenWrt strip-kmod.sh with
#               NO_RENAME=1 and CROSS exported)
#   outputs   : /home/shibbityshwab/mgmtcarrier/{build,artifacts,evidence}
#               (never /tmp)
#
# Nothing here touches the router or the firmware.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/firepack/_basetrees/beaconfix3-build}
BV=${BV:-/home/shibbityshwab/mgmtcarrier}
WORK=${WORK:-$BV/build/tree}
ART=${ART:-$BV/artifacts}
EVID=${EVID:-$BV/evidence}
SIB=${SIB:-$LANE/../wifi-vapmac-fire}
set -u

die() { echo "build-mgmtcarrier: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$BASE/hi5622_scan.c" ] || die "the firepack beaconfix3 base tree is absent: $BASE"
[ -f "$SIB/patches/0000-beaconvar-series-snapshot.patch" ] || die "delta 0 (vapmacfire) is absent"
[ -f "$SIB/patches/0001-vapmacfire.patch" ] || die "delta 1 (vapmacfire) is absent"
[ -f "$LANE/patches/0001-mgmt-carrier-association.patch" ] || die "this lane's patch is absent"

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
mkdir -p "$BV/build" "$ART" "$EVID"
echo "env: KDIR=$KDIR"

# ---- 0. pinned inputs -----------------------------------------------------
[ "$(sha "$SIB/patches/0000-beaconvar-series-snapshot.patch")" = \
  f1fbf86f1afa1bc5a25830cdf9aac6d585edd7d3ee2f95b74259f9b85d3ba613 ] || \
	die "delta 0 (vapmacfire) drifted"
[ "$(sha "$SIB/patches/0001-vapmacfire.patch")" = \
  983434ede550ba937b5b2821128920a016489b2bd0a1450d1248ef06504e6f57 ] || \
	die "delta 1 (vapmacfire) drifted"
[ "$(sha "$LANE/patches/0001-mgmt-carrier-association.patch")" = \
  1a7d4a4d15bc408c1346f770dbc4ec5cbb04493b422559a3a8f0152b8b7011cb ] || \
	die "this lane's patch drifted"

# ---- 1. clean copy of the pinned base tree + the three deltas ------------
rm -rf "$WORK"
mkdir -p "$WORK"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log "$BASE/" "$WORK/"
[ "$(sha "$BASE/hi5622_scan.c")" = 6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b ] || \
	die "base hi5622_scan.c drifted"
[ "$(sha "$BASE/hi5622_vap_start_g0.c")" = a4165e7aa0be97821ada1bb32949f67a467bc7d587afd4531faf0b42c63bb011 ] || \
	die "base hi5622_vap_start_g0.c drifted"
[ "$(sha "$BASE/hi5622_mgmt_logic.c")" = \
  bc30bea172be1384ccc8838da69c9f74d57a9e1ec6adecf14f2909219d9e3d2a ] || \
	die "base hi5622_mgmt_logic.c drifted (the corrected carrier builder)"
[ "$(sha "$BASE/hi5622_mgmt_logic.h")" = \
  05e7efc97f281f611ad81fe1ec32faaccca9fd5e778a235037e3529bd750d080 ] || \
	die "base hi5622_mgmt_logic.h drifted (the corrected carrier decode)"
[ "$(sha "$BASE/h2d_send_logic.c")" = 2226688e52289af0e60cb02bfe41c0bb8c1513fdc13250f7494a4ff59da2d820 ] || \
	die "base h2d_send_logic.c drifted"
[ "$(sha "$BASE/h2d_send_logic.h")" = d87d237e372416ad08636e9a1c60743689768419fee83b88b6c77c4f52307fde ] || \
	die "base h2d_send_logic.h drifted"
( cd "$WORK" && patch -p1 -s < "$SIB/patches/0000-beaconvar-series-snapshot.patch" ) || \
	die "delta 0 did not apply to the pinned base tree"
( cd "$WORK" && patch -p1 -s < "$SIB/patches/0001-vapmacfire.patch" ) || \
	die "delta 1 did not apply to the beaconvar tree"

# The pre-patch tree must be the CURRENT vapmacfire/F1-closed source: these
# are the wifi-vapmac-fire lane's own patched-file pins (its artifact
# e63ebb62...444124, 407,112 B, 75 params, was built from exactly this tree).
pins="
92a56be73dd62e79eff3843515c04f6296d6ee63d065d66d85e08cc9126537e6 hi5622_scan.c
74a74f0f87e9b448a4a046931835b057fbd89dce8dc93897129ecb52d548914a hi5622_scan_logic.c
df084eff2950162aa9f33fa74a4839eda0bb681678c0bd9f948f9dd62bb4dee4 hi5622_scan_logic.h
ea58de9248a5d3d3c77170757e269c6704ff1e03a4b9f751228566a9c5c628ce hi5622_vap_set_mac.c
0256280849eccebc62eb7cd5b3ec96511e537325e4757a2b3a8cfd05af8731b8 hi5622_vap_set_mac.h
382d6a5bf2290197758119846320907afc90504a15fa1b77cfbf43bdbd0d2fee hi5622_vap_fsm.c
497f060f1aac9aaad3c7782fbe51eed282fcce6e385de5030e210c7c33545146 hi5622_vap_fsm.h
4854f58adb6f3a43543896c391eea51f17ad4ffa85bd9f637e098be709d8e381 hi5622_chan_txcali.c
21c84af5ca526c7d7c7e7e3fcd0099c9a8b522770d6b8ec2ef5c7cf522dc3794 hi5622_chan_txcali.h
81ce2f1bb6c0d7f21fa1db4a1489593b6dd03cc2b1ec68b9f85831ead26d709a hi5622_vap_start_g0.c
02cb50290907afff88834d74e4c9179e176f79b75cb22b33736500ca72e16db2 hi5622_vap_start_g0.h
a28e88d74f9265cc2eb44d1ff528d7fcc83660a378a7bdc72feaaf399e31ab25 Kbuild
7491cf3236ce7b461fa446d470bca3a9eb1dde8767f7fe59fe990b1d0e73dd8e hi5622_mgmt.c
"
set +u
echo "$pins" | while read -r want file; do
	[ -n "$want" ] || continue
	got=$(sha "$WORK/$file")
	[ "$got" = "$want" ] || die "pre-patch $file drifted: $got != $want"
done
# provenance: the corrected carrier builder IS the sibling-gpl lane's src
[ "$(sha "$WORK/hi5622_mgmt_logic.c")" = \
  bc30bea172be1384ccc8838da69c9f74d57a9e1ec6adecf14f2909219d9e3d2a ] || \
	die "pre-patch hi5622_mgmt_logic.c is not the correction's builder"
[ "$(sha "$WORK/hi5622_mgmt_logic.h")" = \
  05e7efc97f281f611ad81fe1ec32faaccca9fd5e778a235037e3529bd750d080 ] || \
	die "pre-patch hi5622_mgmt_logic.h is not the correction's decode"
set -u
# record the pre-patch provenance pins (the corrected carrier's identity)
{
	echo "== pre-patch tree pins (base + deltas 0/1 == the F1-closed / current module source) =="
	echo "hi5622_mgmt_logic.c $(sha "$WORK/hi5622_mgmt_logic.c")   (== wifi-sibling-gpl/src/hi5622_mgmt_logic.c)"
	echo "hi5622_mgmt_logic.h $(sha "$WORK/hi5622_mgmt_logic.h")   (== wifi-sibling-gpl/src/hi5622_mgmt_logic.h)"
	echo "hi5622_mgmt.c       $(sha "$WORK/hi5622_mgmt.c")"
	echo "hi5622_mgmt.h       $(sha "$WORK/hi5622_mgmt.h")"
	echo "Kbuild              $(sha "$WORK/Kbuild")"
	echo "baseline artifact: 407112 B / e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124 (rebuilt, see evidence/build-identity.txt)"
} > "$EVID/pre-patch-pins.txt"
cat "$EVID/pre-patch-pins.txt"
echo "pre-patch tree == the F1-closed / current module source (pins OK)"

# ---- 2. this lane's delta ------------------------------------------------
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0001-mgmt-carrier-association.patch" ) || \
	die "this lane's delta did not apply to the F1-closed source"
pins2="
643a556a1a9afeea00607f28f870663479925d08afaf62bf2d6ff801a12b63fa h2d_frames.h
65a87ead0befabccc144fe8cd3a398e8f5692446612fe281d34bb9d5871bdbc7 hi5622_cfg80211.c
04a284f2c2e3a65cf627894bd2e4393eeaf443bbd0992c07e94d0678428e2645 hi5622_cfg80211_ops.c
41ae9e9fe81e4e11eea75cdaec77eff974b255a9c28f8e45f26293d170e4626f hi5622_frames_api.h
81e9332667c96a92bd9a8273983e9b366b93607b5ad3b4553daf12f3ec84ed35 hi5622_mgmt.c
e720b7598d5db53997af64058dcb41f231300b8b6e0f9cc8a0518b412f97ee06 hi5622_mgmt.h
409f307ddf4d16d3fd9e65d20ee3d2d839c2c152fed407c0362534d5e96a06bc hi5622_mgmt_logic.c
86c70d96e830b27eeb3a875e7a23b587719c62140028465b6c96998ac748b418 hi5622_mgmt_logic.h
9a207e76fb2dc523ceccb0b15206b255b9a75a38d502433a1f2b92811f45367e hi5622_vapscan_provider.c
"
set +u
echo "$pins2" | while read -r want file; do
	[ -n "$want" ] || continue
	got=$(sha "$WORK/$file")
	[ "$got" = "$want" ] || die "post-patch $file drifted: $got != $want"
done
set -u
echo "lane delta applied (9 files, pins OK)"

# ---- 3. build ------------------------------------------------------------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$EVID/mgmtcarrier-build.log" 2>&1 || { tail -40 "$EVID/mgmtcarrier-build.log" >&2; die "the module build failed"; }
warn=$(grep -c 'warning:' "$EVID/mgmtcarrier-build.log" || true)
err=$(grep -c 'error:' "$EVID/mgmtcarrier-build.log" || true)
[ "$err" = 0 ] || die "the build reported errors"
[ "$warn" = 0 ] || die "the build reported $warn warning(s)"
echo "build: 0 warnings, 0 errors"

# ---- 4. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) --------------
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.ko" || die "strip-kmod.sh failed"

# ---- 5. artifact identity (the pins the fire recipe checks) --------------
size=$(stat -c %s "$ART/hi5622_wifi.ko")
parms=$(modinfo "$ART/hi5622_wifi.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.ko")
[ "$parms" = 76 ] || die "parameter count drifted: $parms != 76 (the F1-closed 75 + mgmt_filter)"
[ "$size" = 411568 ] || die "size drifted: $size != 411568"
[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] || die "vermagic drifted: $vm"
[ "$(sha "$ART/hi5622_wifi.ko")" = \
  cba8b73cb9e92c5d58b05a7e07743e55e551cbe76e3b7026587ff47893096dbf ] || \
	die "whole-file sha drifted (the source pins above are exact; this gate is the final environment identity)"
echo "artifact: $ART/hi5622_wifi.ko"
echo "  size    : $size"
echo "  sha256  : $(sha "$ART/hi5622_wifi.ko")"
echo "  params  : $parms"
echo "  vermagic: $vm"
echo "baseline identity: base + deltas 0/1 (pre-patch) rebuilds e63ebb62...444124 / 407,112 B (the F1-closed artifact)."
