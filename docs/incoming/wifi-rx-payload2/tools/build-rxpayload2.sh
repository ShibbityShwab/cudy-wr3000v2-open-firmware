#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/build-rxpayload2.sh - reproducible host build of the lane's module
# delta on the CURRENT base: the vapmacfire build tree (patches 0000+0001 on
# the firepack beaconfix3 tree, artifact e63ebb62...), plus
# patches/0002-rx-parse.patch (the g1 id13 delivered-frame parse).
#
# HOST-ONLY: no device, no network, no flash.  Every product lands under
# /home/shibbityshwab/rxpayload2/ (never /tmp); no other lane's directory is
# written.
#
# The base step deliberately delegates to the sibling lane's own reproducible
# builder (../wifi-vapmac-fire/tools/build-vapmacfire.sh) with BV overridden:
# that reproduces the F1-closed artifact byte-exactly (its own size/sha/params
# gates) into THIS lane's build tree.  The lane's own delta is then applied
# and pinned.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
VAPMAC=$LANE/../wifi-vapmac-fire
BV=${BV:-/home/shibbityshwab/rxpayload2}
WORK=${WORK:-$BV/build/tree}
ART=${ART:-$BV/artifacts}
EV=${EV:-$BV/evidence}
set -u

die() { echo "build-rxpayload2: $*" >&2; exit 1; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
ck() { if eval "$2"; then pass=$((pass+1)); printf 'PASS %s\n' "$1"; else fail=$((fail+1)); printf 'FAIL %s\n' "$1"; fi; }
pass=0; fail=0

mkdir -p "$BV/build" "$ART" "$EV"

# ---- 1. reproduce the pinned base (the vapmacfire builder gates it) ------
echo "== 1. base reproduction: vapmacfire (firepack beaconfix3 + 0000 + 0001) =="
BV="$BV" WORK="$WORK" ART="$ART" sh "$VAPMAC/tools/build-vapmacfire.sh" \
	> "$EV/base-build.log" 2>&1 || { tail -20 "$EV/base-build.log" >&2; die "base build failed"; }
cp "$ART/hi5622_wifi.ko" "$EV/base-hi5622_wifi.ko"
cp "$ART/hi5622_wifi.unstripped.ko" "$EV/base-hi5622_wifi.unstripped.ko"
ck "base artifact 407112 B sha e63ebb62..." \
	'[ "$(stat -c %s "$EV/base-hi5622_wifi.ko")" = 407112 ] && [ "$(sha "$EV/base-hi5622_wifi.ko")" = e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124 ]'
ck "base params 75" '[ "$(modinfo "$EV/base-hi5622_wifi.ko" | grep -c "^parm:")" = 75 ]'

# ---- 2. the lane delta ---------------------------------------------------
echo "== 2. the lane delta: patches/0002-rx-parse.patch =="
[ "$(sha "$LANE/patches/0002-rx-parse.patch")" = 84d0b48bf82fd7e13f924adcb022e3bb464bd014c315d8fcc03d98e50b0a887d ] || \
	die "the lane patch drifted"
rm -rf "$BV/build/tree-base"
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' --exclude '*.mod.c' \
	--exclude '.*.cmd' --exclude modules.order --exclude Module.symvers \
	--exclude '*.cmd' --exclude build.log "$WORK/" "$BV/build/tree-base/"
( cd "$WORK" && patch -p1 -s < "$LANE/patches/0002-rx-parse.patch" ) || die "the lane patch did not apply"
ck "patched hcc.c"  '[ "$(sha "$WORK/hcc.c")" = 3df68b47d557ea6d6cfe9a4dc5ae805c3ce8e50be71a5f1cb2c1ac3965c92089 ]'
ck "patched Kbuild" '[ "$(sha "$WORK/Kbuild")" = 6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6 ]'
ck "new hi5622_rx_parse.c" '[ "$(sha "$WORK/hi5622_rx_parse.c")" = 7a8aa9b6489c9a076c4f09c77e42aa489030b338de34acef61bab3a48c294df4 ]'
ck "new hi5622_rx_parse.h" '[ "$(sha "$WORK/hi5622_rx_parse.h")" = 3ae1b235a5350419d0265ae9947c18ee1dd87a31615b4068cd61637622fa2aa9 ]'
ck "new hi5622_rx_parse_logic.c" '[ "$(sha "$WORK/hi5622_rx_parse_logic.c")" = a1030d61bf072f8c50a3df0df247400416f527e6c83e3b4bd807648156312f41 ]'
ck "new hi5622_rx_parse_logic.h" '[ "$(sha "$WORK/hi5622_rx_parse_logic.h")" = 940d6c79135d253e36d6a93a830693d41887cf186174bbdf94ecf66ab5ae1988 ]'

# ---- 3. build ------------------------------------------------------------
echo "== 3. build =="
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
export CROSS
[ -x "${CROSS}gcc" ] || die "the OpenWrt cross gcc is missing"
make -j8 ARCH=arm CROSS_COMPILE="$CROSS" -C "$KDIR" M="$WORK" modules \
	> "$EV/build.log" 2>&1 || { tail -40 "$EV/build.log" >&2; die "the module build failed"; }
warn=$(grep -c 'warning:' "$EV/build.log" || true)
err=$(grep -c 'error:' "$EV/build.log" || true)
[ "$err" = 0 ] || die "the build reported errors"
[ "$warn" = 0 ] || die "the build reported $warn warning(s)"
ck "build 0 warnings 0 errors" 'true'

# ---- 4. installed form (OpenWrt strip-kmod.sh, NO_RENAME=1) --------------
STRIP=$(dirname "$STAGING_DIR")/scripts/strip-kmod.sh
[ -f "$STRIP" ] || die "OpenWrt strip-kmod.sh not found at $STRIP"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.unstripped.ko"
cp "$WORK/hi5622_wifi.ko" "$ART/hi5622_wifi.ko"
NO_RENAME=1 sh "$STRIP" "$ART/hi5622_wifi.ko" || die "strip-kmod.sh failed"

# ---- 5. artifact identity ------------------------------------------------
echo "== 4. artifact pins =="
size=$(stat -c %s "$ART/hi5622_wifi.ko")
parms=$(modinfo "$ART/hi5622_wifi.ko" | grep -c '^parm:')
vm=$(modinfo -F vermagic "$ART/hi5622_wifi.ko")
ck "artifact size 411536" '[ "$size" = 411536 ]'
ck "artifact sha256 6ad59118...b7ead" '[ "$(sha "$ART/hi5622_wifi.ko")" = 6ad591187fe53c3796352829635e1ebfd13abe6195a24f23f991fdbfb72b7ead ]'
ck "params 76 (= 75 base + rx_parse)" '[ "$parms" = 76 ]'
ck "vermagic 6.18.60" '[ "$vm" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ]'
ck "unstripped 1587468 B sha c19f2429..." \
	'[ "$(stat -c %s "$ART/hi5622_wifi.unstripped.ko")" = 1587468 ] && [ "$(sha "$ART/hi5622_wifi.unstripped.ko")" = c19f2429d6bd36e9a15957d171148896df8fc2655e0c3334364c6c037dd8c6a7 ]'

# ---- 6. the defaults are unchanged (the base knobs stay identical) -------
modinfo -p "$EV/base-hi5622_wifi.ko" | sort > "$EV/params-base.txt"
modinfo -p "$ART/hi5622_wifi.ko"     | sort > "$EV/params-new.txt"
comm -23 "$EV/params-base.txt" "$EV/params-new.txt" > "$EV/params-removed.txt"
comm -13 "$EV/params-base.txt" "$EV/params-new.txt" > "$EV/params-added.txt"
ck "no base parameter changed/removed" '[ ! -s "$EV/params-removed.txt" ]'
ck "exactly rx_parse added" '[ "$(wc -l < "$EV/params-added.txt")" = 1 ] && grep -q "^rx_parse: (uint)$" "$EV/params-added.txt"'

# The minimal-hook proof at the object level: among the GLOBAL function/object
# symbols, only hi5622_hcc_deliver may change size (the one call site) and the
# only new symbols are this lane's parse unit.
readelf -sW "$EV/base-hi5622_wifi.unstripped.ko" | \
	awk '$5=="GLOBAL" && ($4=="FUNC"||$4=="OBJECT"){print $3, $8}' | sort -k2 > "$EV/syms-base.txt"
readelf -sW "$ART/hi5622_wifi.unstripped.ko" | \
	awk '$5=="GLOBAL" && ($4=="FUNC"||$4=="OBJECT"){print $3, $8}' | sort -k2 > "$EV/syms-new.txt"
join -j2 -o 0,1.1,2.1 "$EV/syms-base.txt" "$EV/syms-new.txt" | \
	awk '$2!=$3{print $1, $2, "->", $3}' > "$EV/syms-changed.txt"
cut -d' ' -f2 "$EV/syms-base.txt" | sort > "$EV/syms-base-names.txt"
cut -d' ' -f2 "$EV/syms-new.txt"  | sort > "$EV/syms-new-names.txt"
comm -13 "$EV/syms-base-names.txt" "$EV/syms-new-names.txt" > "$EV/syms-added.txt"
comm -23 "$EV/syms-base-names.txt" "$EV/syms-new-names.txt" > "$EV/syms-removed.txt"
ck "the only changed pre-existing global symbol is hi5622_hcc_deliver" \
	'[ "$(wc -l < "$EV/syms-changed.txt")" = 1 ] && grep -q "^hi5622_hcc_deliver " "$EV/syms-changed.txt"'
ck "no global symbol removed" '[ ! -s "$EV/syms-removed.txt" ]'
ck "the four new globals are exactly this lane's parse unit" \
	'[ "$(wc -l < "$EV/syms-added.txt")" = 4 ] && grep -qx hi5622_rx_parse_deliver "$EV/syms-added.txt" && grep -qx himg2_rx_parse "$EV/syms-added.txt" && grep -qx himg2_chan_to_freq "$EV/syms-added.txt" && grep -qx himg2_rx_reason "$EV/syms-added.txt"'

# ---- 7. witness strings --------------------------------------------------
strings "$ART/hi5622_wifi.ko" > "$EV/strings.txt"
ck "witness: the dmesg evidence line" 'grep -q "hi5622: rx_parse g1 id13 frame total=%u" "$EV/strings.txt"'
ck "witness: the refusal line" 'grep -q "hi5622: rx_parse g1 id13 refused reason=%s" "$EV/strings.txt"'
ck "witness: the cfg80211 delivery line" 'grep -q "hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt)" "$EV/strings.txt"'
ck "witness: the data netif_rx hand-off line" 'grep -q "rx_parse data frame handed to the sta-ops netif_rx path" "$EV/strings.txt"'
ck "witness: rx_parse is a module parameter" 'modinfo -p "$ART/hi5622_wifi.ko" | grep -q "^rx_parse: (uint)$"'
ck "witness: the .modinfo parmtype" 'readelf -p .modinfo "$ART/hi5622_wifi.ko" | grep -q "parmtype=rx_parse:uint"'

# ---- 8. device-free gates against the REAL patched sources ---------------
echo "== 5. device-free gates =="
PORTABLE=$BV/build/host
mkdir -p "$PORTABLE"
cc -std=c99 -Wall -Wextra -Werror -pedantic -O2 \
	-o "$PORTABLE/rx_parse_selftest" \
	"$LANE/src/hi5622_rx_parse_logic.c" "$LANE/tools/rx_parse_selftest.c" \
	|| die "RxParse selftest compile failed"
"$PORTABLE/rx_parse_selftest" > "$EV/rx-parse-selftest.txt" || die "RxParse selftest failed"
ck "RxParse selftest 68 checks 0 failures" 'grep -q "68 checks, 0 failures" "$EV/rx-parse-selftest.txt"'

SIB=$LANE/../wifi-beacon-variance
cc -std=c99 -Wall -Wextra -I"$WORK" \
	"$VAPMAC/tools/vapmacfire_gates_selftest.c" \
	"$WORK/hi5622_vap_set_mac.c" "$WORK/hi5622_vap_fsm.c" \
	"$WORK/hi5622_chan_txcali.c" \
	"$WORK/hi5622_vap_start_g0.c" "$WORK/hi5622_scan_logic.c" \
	-o "$PORTABLE/vapmacfire_gates_selftest" || die "vapmacfire gates compile failed"
"$PORTABLE/vapmacfire_gates_selftest" > "$EV/vapmacfire-gates.txt" || die "vapmacfire gates failed"
ck "vapmacfire gates 177 checks 0 failures on the patched tree" 'grep -q "177 checks, 0 failures" "$EV/vapmacfire-gates.txt"'

cc -std=c99 -Wall -Wextra -I"$WORK" \
	"$SIB/tools/beaconvar2g_gates_selftest.c" \
	"$WORK/hi5622_vap_start_g0.c" "$WORK/hi5622_band_start.c" \
	"$WORK/h2d_send_logic.c" "$WORK/h2d_frames.c" \
	-o "$PORTABLE/beaconvar2g_gates_selftest" || die "beaconvar2g gates compile failed"
"$PORTABLE/beaconvar2g_gates_selftest" > "$EV/beaconvar2g-gates.txt" || die "beaconvar2g gates failed"
ck "beaconvar2g gates 76 checks 0 failures on the patched tree" 'grep -q "76 checks, 0 failures" "$EV/beaconvar2g-gates.txt"'

# ---- 9. pins file --------------------------------------------------------
{
	printf 'artifact   %s\n' "$ART/hi5622_wifi.ko"
	printf 'size       %s\n' "$size"
	printf 'sha256     %s\n' "$(sha "$ART/hi5622_wifi.ko")"
	printf 'unstripped %s B sha256 %s\n' "$(stat -c %s "$ART/hi5622_wifi.unstripped.ko")" "$(sha "$ART/hi5622_wifi.unstripped.ko")"
	printf 'params     %s\n' "$parms"
	printf 'vermagic   %s\n' "$vm"
	printf 'base       %s B sha256 %s (vapmacfire e63ebb62...)\n' "$(stat -c %s "$EV/base-hi5622_wifi.ko")" "$(sha "$EV/base-hi5622_wifi.ko")"
	printf 'patch      sha256 %s\n' "$(sha "$LANE/patches/0002-rx-parse.patch")"
} > "$EV/PINS.txt"

echo "== gates: $pass PASS, $fail FAIL =="
cat "$EV/PINS.txt"
[ "$fail" = 0 ]
