#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-rxchanfix.sh - reproducible host build of the wifi-rx-chan-fix
# module: the wifi-h2-role ("h2role") tree + the corrected g1 id13 RX parse
# (rx_chan_check).  HOST-ONLY: no device, no network, no flash.
#
#   base tree : /home/shibbityshwab/h2role/build/tree-h2role
#               (the H2 + doublemac/D1 build tree, artifact d27174c7...
#                427,528 B / 81 params; re-derived BYTE-EXACTLY below BEFORE
#                this lane's delta)
#   delta     : patches/0001-rx-chan-check.patch - the 4 g1-id13 parse files
#               (hi5622_rx_parse{,_logic}.{c,h}); no other source changes.
#               Fixes the 2026-11-29 "reason=bad-channel" delivery bug: the
#               RX-info channel byte +0x07 is 0 (the firmware's unset cache)
#               on a frame received on ch 6, and the old strict gate refused
#               it.  The channel is now optional metadata; the new
#               rx_chan_check param (0=off, 1=strict) is the explicit bypass.
#   build env : the OpenWrt 6.18.60 kernel tree + gcc-14.4.0 musl-eabi cross
#   outputs   : /home/shibbityshwab/rxchanfix/  (never /tmp)
#
# Nothing here touches the router or the firmware.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/h2role/build/tree-h2role}
BV=${BV:-/home/shibbityshwab/rxchanfix}
WORK=${WORK:-$BV/build/tree-rxchanfix}
ART=${ART:-$BV/artifacts}
LOG=${LOG:-$BV/evidence}
PATCH=$LANE/patches/0001-rx-chan-check.patch
set -u

die() { echo "build-rxchanfix: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

[ -f "$BASE/hi5622_scan.c" ] || die "the h2role tree is absent: $BASE"
[ -f "$PATCH" ] || die "the lane patch is absent: $PATCH"

# ---- base tree pins (the h2role tree; its own artifact re-derived below) --
[ "$(sha "$BASE/hi5622_scan.c")" = ae689da1028cb3c709ac5ca0edc126b796d5ef13be70196b098ebbc5fd2da356 ] || \
	die "base hi5622_scan.c drifted (the H2 patch is not applied)"
[ "$(sha "$BASE/Kbuild")" = 6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6 ] || \
	die "base Kbuild drifted"
[ "$(sha "$BASE/hcc.c")" = 3df68b47d557ea6d6cfe9a4dc5ae805c3ce8e50be71a5f1cb2c1ac3965c92089 ] || \
	die "base hcc.c drifted (the rx_parse call site)"
[ "$(sha "$BASE/hi5622_rx_parse.c")" = 7a8aa9b6489c9a076c4f09c77e42aa489030b338de34acef61bab3a48c294df4 ] || \
	die "base hi5622_rx_parse.c drifted (expected the pre-fix 2026-11-27 file)"
[ "$(sha "$BASE/hi5622_rx_parse.h")" = 3ae1b235a5350419d0265ae9947c18ee1dd87a31615b4068cd61637622fa2aa9 ] || \
	die "base hi5622_rx_parse.h drifted"
[ "$(sha "$BASE/hi5622_rx_parse_logic.c")" = a1030d61bf072f8c50a3df0df247400416f527e6c83e3b4bd807648156312f41 ] || \
	die "base hi5622_rx_parse_logic.c drifted (expected the pre-fix file)"
[ "$(sha "$BASE/hi5622_rx_parse_logic.h")" = 940d6c79135d253e36d6a93a830693d41887cf186174bbdf94ecf66ab5ae1988 ] || \
	die "base hi5622_rx_parse_logic.h drifted"
[ "$(sha "$PATCH")" = cba01c722400d2e7acea46e34ac9b3be887b73381f8c43debc76f2a85fd9200a ] || \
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

# ---- 1. clean copy of the pinned h2role tree ----------------------------
rm -rf "$WORK"
mkdir -p "$WORK" "$ART" "$LOG"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' \
	--exclude '*.mod.c' --exclude '.*.cmd' --exclude modules.order \
	--exclude Module.symvers --exclude build.log \
	--exclude MANIFEST.sha256 --exclude '.t1' --exclude '.t2' \
	"$BASE/" "$WORK/"

# ---- 2. baseline identity of the copied tree (BEFORE the delta) ---------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$LOG/00-baseline-build.log" 2>&1 || { tail -40 "$LOG/00-baseline-build.log" >&2; die "the baseline build failed"; }
[ "$(grep -c 'warning:' "$LOG/00-baseline-build.log" || true)" = 0 ] || die "the baseline build warned"
[ "$(grep -c 'error:' "$LOG/00-baseline-build.log" || true)" = 0 ] || die "the baseline build errored"
cp "$WORK/hi5622_wifi.ko" "$ART/base.repro.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/base.repro.ko"
NO_RENAME=1 sh "$STRIP" "$ART/base.repro.ko" || die "strip-kmod.sh failed (baseline)"
[ "$(sha "$ART/base.repro.ko")" = d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c ] || \
	die "the copied h2role tree does not reproduce the h2role artifact d27174c7 (wrong base tree or env)"
[ "$(stat -c %s "$ART/base.repro.ko")" = 427528 ] || die "baseline size drifted"
[ "$(modinfo "$ART/base.repro.ko" | grep -c '^parm:')" = 81 ] || die "baseline param count drifted"
echo "baseline: d27174c7 (427528 B, 81 params) reproduced byte-exactly from the copied h2role tree"

# ---- 3. apply the delta and verify the patched-file pins ----------------
( cd "$WORK" && patch -p1 -s -i "$PATCH" ) || die "the lane patch did not apply to the h2role tree"
for f in hi5622_rx_parse.c hi5622_rx_parse.h hi5622_rx_parse_logic.c hi5622_rx_parse_logic.h; do
	cmp -s "$WORK/$f" "$LANE/src/$f" || die "the patched $f is not the lane's src/$f"
done
# the delta must not touch any other source file
n=0
for f in "$WORK"/*.c "$WORK"/*.h "$WORK"/Kbuild; do
	[ -f "$f" ] || continue
	b="$BASE/$(basename "$f")"
	[ -f "$b" ] || continue
	case "$(basename "$f")" in
	hi5622_rx_parse.c|hi5622_rx_parse.h|hi5622_rx_parse_logic.c|hi5622_rx_parse_logic.h) continue ;;
	esac
	cmp -s "$f" "$b" || die "the delta changed $(basename "$f")"
	n=$((n + 1))
done
echo "delta: the 4 g1-id13 parse files only ($n other source files byte-identical)"

# ---- 4. build ------------------------------------------------------------
make -j8 ARCH=arm CROSS_COMPILE="${CROSS}" -C "$KDIR" M="$WORK" modules \
	> "$LOG/01-rxchanfix-build.log" 2>&1 || { tail -40 "$LOG/01-rxchanfix-build.log" >&2; die "the module build failed"; }
[ "$(grep -c 'warning:' "$LOG/01-rxchanfix-build.log" || true)" = 0 ] || die "the build warned"
[ "$(grep -c 'error:' "$LOG/01-rxchanfix-build.log" || true)" = 0 ] || die "the build errored"
echo "build: 0 warnings, 0 errors"

# ---- 5. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) --------------
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.rxchanfix.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.rxchanfix.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.rxchanfix.ko" || die "strip-kmod.sh failed (lane artifact)"

# ---- 6. artifact identity (the pins the fire recipe checks) -------------
size=$(stat -c %s "$ART/hi5622_wifi.rxchanfix.ko")
parms=$(modinfo "$ART/hi5622_wifi.rxchanfix.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.rxchanfix.ko")
[ "$parms" = 82 ] || die "parameter count drifted: $parms != 82 (the h2role 81 + rx_chan_check)"
[ "$size" = 427868 ] || die "size drifted: $size != 427868"
[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ] || die "vermagic drifted: $vm"
[ "$(sha "$ART/hi5622_wifi.rxchanfix.ko")" = 641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707 ] || \
	die "whole-file sha drifted (the source pins above are exact; this gate is the final environment identity)"
[ "$(sha "$ART/hi5622_wifi.rxchanfix.unstripped.ko")" = d6877574f9958063715c6709cf1d057ee49a3cec399eb73e04181b8b0906f4c1 ] || \
	die "unstripped sha drifted"
echo "artifact: $ART/hi5622_wifi.rxchanfix.ko"
echo "  size    : $size"
echo "  sha256  : $(sha "$ART/hi5622_wifi.rxchanfix.ko")"
echo "  params  : $parms"
echo "  vermagic: $vm"

# ---- 7. device-free KAT (the portable decoder) --------------------------
sh "$LANE/tools/build-rx-chan-fix-host.sh" > "$LOG/kat.txt" 2>&1 || { tail -20 "$LOG/kat.txt" >&2; die "the host KAT failed"; }
tail -2 "$LOG/kat.txt"
echo "build-rxchanfix: ALL GATES PASS"
