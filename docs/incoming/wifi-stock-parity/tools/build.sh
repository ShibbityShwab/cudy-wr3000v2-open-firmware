#!/usr/bin/env bash
# wifi-stock-parity lane - CLEAN build of the stock-parity tree against the
# luofu 6.18.60 kernel (OpenWrt lab tree) + the DEPLOY-ARTIFACT strip fix.
# HOST-ONLY: no device contact, no flash.
#
# Usage: tools/build.sh [logdir]
# Writes the build log + the artifacts into <logdir> (default: this lane's
# evidence/ in the notebook).
#
# THE STRIP RULE (why this script exists)
# ---------------------------------------
# The accepted wifi-ap-mlme artifact (332,540 B, sha256 7bd9efa2...) was
# produced with a plain `strip`: that removes .symtab/.strtab, and a kernel
# module without a symbol table cannot be relocated at load time - the
# deploy was dead on arrival.  A module may be deployed either
#   (a) UNSTRIPPED (the raw kbuild output; what this script keeps as
#       hi5622_wifi.stockparity.ko), or
#   (b) stripped with `--strip-debug` ONLY, which drops the .debug_* sections
#       but keeps .symtab/.strtab (hi5622_wifi.stockparity.strip-debug.ko).
# This script NEVER runs a plain strip and verifies .symtab survives.
set -u
TREE=${TREE:-/home/shibbityshwab/stockparity/tree}
KDIR=/home/shibbityshwab/openwrt-lab-upstream-target/build_dir/target-arm_cortex-a9_musl_eabi/linux-hisilicon_luofu/linux-6.18.60
STAGING_DIR=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir
CROSS="$STAGING_DIR/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-"
OUT="${1:-${OUT:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-stock-parity/evidence}}"
ART="${ART:-/home/shibbityshwab/stockparity/artifacts}"
LOG="$OUT/02-clean-build.log"
ERR="$OUT/02-clean-build.err"
TMPDIR=/home/shibbityshwab/stockparity/tmp
EXPECT_CC=62		# the 60-file apmlme base + hi5622_stock_parity.o + hi5622_keepalive.o
EXPECT_PARAMS=91	# the 88-param apmlme lineage + stock_parity + keepalive_ms + vap_fix_auto
export TMPDIR STAGING_DIR
mkdir -p "$OUT" "$ART" "$TMPDIR"
bad() { echo "FAIL: $*"; exit 1; }

[ -d "$KDIR" ] || bad "KDIR missing: $KDIR"
[ -x "${CROSS}gcc" ] || bad "cross toolchain missing: ${CROSS}gcc"
[ -f "$TREE/cfg80211-provider.symvers" ] || bad "cfg80211-provider.symvers missing"
[ -f "$TREE/hi5622_stock_parity.c" ] || bad "the lane's new source is missing"

# genuinely clean tree (no build products carried in)
find "$TREE" -maxdepth 1 \( -name '*.o' -o -name '*.ko' -o -name '*.mod' \
	-o -name '*.mod.c' -o -name '*.mod.o' \) -delete 2>/dev/null
rm -rf "$TREE/.tmp_versions" "$TREE/modules.order" "$TREE/Module.symvers" \
       "$TREE/.hi5622_wifi.ko.cmd" "$TREE/.module-common.o.cmd"

{
	echo "== wifi-stock-parity CLEAN build ($(date -u +%Y-%m-%dT%H:%M:%SZ))"
	echo "== tree:  $TREE"
	echo "== KDIR:  $KDIR"
	echo "== cross: ${CROSS}gcc"
	echo "== make ARCH=arm CROSS_COMPILE=... -C \$KDIR M=\$TREE modules"
} > "$LOG"

make -j"$(nproc)" ARCH=arm CROSS_COMPILE="$CROSS" -C "$KDIR" M="$TREE" modules \
	>>"$LOG" 2>"$ERR"
rc=$?
cat "$ERR" >> "$LOG"
[ "$rc" -eq 0 ] || bad "build exits $rc (see $LOG)"

cc_n=$(grep -c 'CC \[M\]' "$LOG")
warn_n=$(grep -c 'warning:' "$LOG")
err_n=$(grep -c 'error:' "$LOG")
echo "CC=$cc_n warnings=$warn_n errors=$err_n"
[ "$cc_n" -eq "$EXPECT_CC" ] || bad "expected $EXPECT_CC CC [M], found $cc_n"
[ "$warn_n" -eq 0 ] || bad "build has $warn_n warning(s)"
[ "$err_n" -eq 0 ] || bad "build has $err_n error(s)"

KO="$TREE/hi5622_wifi.ko"
[ -f "$KO" ] || bad "no hi5622_wifi.ko"
params=$(modinfo "$KO" | grep -c '^parm:')
vermagic=$(modinfo -F vermagic "$KO")
[ "$params" -eq "$EXPECT_PARAMS" ] || bad "expected $EXPECT_PARAMS params, found $params"

# ---- (a) the UNSTRIPPED deploy form (always loadable) ------------------
UNS="$ART/hi5622_wifi.stockparity.ko"
cp -f "$KO" "$UNS"
# ---- (b) the --strip-debug deploy form (smaller, still loadable) -------
DBG="$ART/hi5622_wifi.stockparity.strip-debug.ko"
"${CROSS}strip" --strip-debug -o "$DBG" "$KO" || bad "strip --strip-debug failed"
# NEVER: ${CROSS}strip "$KO"  (no .symtab => the loader cannot relocate)

# ---- artifact gates -----------------------------------------------------
for f in "$UNS" "$DBG"; do
	[ -s "$f" ] || bad "missing artifact $f"
	readelf -S "$f" 2>/dev/null | grep -q '\.symtab' \
		|| bad "artifact $f has NO .symtab (fully stripped => cannot load)"
	readelf -S "$f" 2>/dev/null | grep -q '\.strtab' \
		|| bad "artifact $f has NO .strtab (cannot load)"
	modinfo "$f" >/dev/null 2>&1 || bad "modinfo fails on $f"
	nm_syms=$(nm "$f" 2>/dev/null | wc -l)
	[ "$nm_syms" -gt 0 ] || bad "artifact $f has no symbols"
	echo "artifact: $f"
	echo "  size=$(stat -c %s "$f") sha256=$(sha256sum "$f" | cut -d' ' -f1)"
	echo "  symtab_symbols=$nm_syms params=$(modinfo "$f" | grep -c '^parm:')"
done
# the debug-stripped form must have no .debug_* sections left
if readelf -S "$DBG" 2>/dev/null | grep -q '\.debug_'; then
	bad "the --strip-debug artifact still carries .debug_* sections"
fi
modinfo "$DBG" | grep -q '^parm: *stock_parity:' \
	|| bad "the new stock_parity parameter is missing from the artifact"
echo "ko=$KO"
echo "sha256=$(sha256sum "$KO" | cut -d' ' -f1) size=$(stat -c %s "$KO") params=$params vermagic=$vermagic"
echo "strip fix: --strip-debug ONLY (keeps .symtab); never a plain strip"
echo "ALL GATES PASS"
