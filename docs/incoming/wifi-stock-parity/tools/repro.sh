#!/usr/bin/env bash
# wifi-stock-parity lane - the patch-reproduction proof.  HOST-ONLY.
# Copies the accepted wifi-ap-mlme base tree, applies this lane's patch to a
# FRESH copy and rebuilds: the resulting .text must be identical to the lane
# tree's build (the patch is complete and deterministic; the debug-info bytes
# differ only by the checkout path, exactly like the base pin).
set -u
LANE=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-stock-parity
BASE=${BASE:-/home/shibbityshwab/apmlme/tree}
NEW=${NEW:-/home/shibbityshwab/stockparity/tree}
REPRO=/home/shibbityshwab/stockparity/repro
EV=/home/shibbityshwab/stockparity/evidence
PATCH=$LANE/patches/0001-wifi-stock-parity.patch
CROSS=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
mkdir -p "$EV"
bad() { echo "FAIL: $*"; exit 1; }

[ -f "$PATCH" ] || bad "patch missing: $PATCH"
[ -d "$BASE" ] || bad "base tree missing: $BASE"

# fresh text-only copy of the base
rm -rf "$REPRO"
mkdir -p "$REPRO"
( cd "$BASE" && for f in *.c *.h Kbuild Makefile h2d_catalogue.inc \
	cfg80211-provider.symvers .gitignore; do
	[ -f "$f" ] && cp -a "$f" "$REPRO/"
  done ) || bad "base copy failed"

# apply the lane patch
( cd "$REPRO" && patch -p1 --no-backup-if-mismatch < "$PATCH" ) \
	> "$EV/repro-patch.log" 2>&1 || { cat "$EV/repro-patch.log"; bad "patch apply failed"; }

# the patched copy must equal the lane tree for every TEXT source
diff -rq --exclude='*.o' --exclude='.*.cmd' --exclude='*.ko' \
	--exclude='*.mod' --exclude='*.mod.c' --exclude='*.mod.o' \
	--exclude='modules.order' --exclude='Module.symvers' \
	--exclude='.tmp_versions' "$REPRO" "$NEW" > "$EV/repro-diff.log" 2>&1
[ $? -eq 0 ] || { cat "$EV/repro-diff.log"; bad "the patched copy differs from the lane tree"; }
echo "repro: the patch applied to a fresh base copy is text-identical to the lane tree"

# rebuild the patched copy (clean build, the same gates as the lane build)
TREE="$REPRO" OUT=/home/shibbityshwab/stockparity/evidence-repro \
	ART=/home/shibbityshwab/stockparity/artifacts-repro \
	bash "$LANE/tools/build.sh" > "$EV/repro-build.log" 2>&1 \
	|| { cat "$EV/repro-build.log"; bad "repro build failed"; }
grep -q 'ALL GATES PASS' "$EV/repro-build.log" || bad "repro build gates"
REPRO_KO=/home/shibbityshwab/stockparity/artifacts-repro/hi5622_wifi.stockparity.ko

# .text identity: the code is byte-for-byte the same
"${CROSS}objcopy" -O binary --only-section=.text "$REPRO_KO" "$EV/repro.text" 2>/dev/null
"${CROSS}objcopy" -O binary --only-section=.text "$NEW/hi5622_wifi.ko" "$EV/lane.text" 2>/dev/null
a=$(sha256sum "$EV/repro.text" | cut -d' ' -f1)
b=$(sha256sum "$EV/lane.text" | cut -d' ' -f1)
echo "repro .text sha256 = $a"
echo "lane  .text sha256 = $b"
[ "$a" = "$b" ] || bad "repro .text differs from the lane .text"
rm -f "$EV/repro.text" "$EV/lane.text"
{
	echo "== wifi-stock-parity patch reproduction ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "base:   $BASE"
	echo "new:    $NEW"
	echo "repro:  $REPRO"
	echo "patch:  $PATCH sha256=$(sha256sum "$PATCH" | cut -d' ' -f1)"
	echo "repro module: $(sha256sum "$REPRO_KO" | head -c 64) size=$(stat -c %s "$REPRO_KO")"
	echo "lane  module: $(sha256sum "$NEW/hi5622_wifi.ko" | head -c 64) size=$(stat -c %s "$NEW/hi5622_wifi.ko")"
	echo ".text sha256 (repro) = $a"
	echo ".text sha256 (lane)  = $b"
	echo "REPRO: PASS (text-identical patch application + build)"
} > "$EV/repro.txt"
cat "$EV/repro.txt"
