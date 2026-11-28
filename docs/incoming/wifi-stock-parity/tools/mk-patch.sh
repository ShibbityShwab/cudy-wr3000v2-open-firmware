#!/usr/bin/env bash
# wifi-stock-parity lane - regenerate patches/0001-wifi-stock-parity.patch
# from the accepted wifi-ap-mlme base tree and this lane's tree.
# TEXT sources only: build products (*.o, .*.cmd, *.ko, *.mod*, modules.order,
# Module.symvers, .tmp_versions) are excluded; no vendor bytes are involved
# (the patch is our own clean-room driver source).
set -u
LANE=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-stock-parity
BASE=${BASE:-/home/shibbityshwab/apmlme/tree}
NEW=${NEW:-/home/shibbityshwab/stockparity/tree}
OUT="$LANE/patches/0001-wifi-stock-parity.patch"
RAW=/home/shibbityshwab/stockparity/evidence/raw.patch

[ -d "$BASE" ] || { echo "FAIL: base tree missing: $BASE"; exit 1; }
[ -d "$NEW" ] || { echo "FAIL: lane tree missing: $NEW"; exit 1; }
mkdir -p "$(dirname "$RAW")" "$(dirname "$OUT")"

cd "$(dirname "$BASE")" || exit 1
diff -Nur "$(basename "$BASE")" "$NEW" \
	--exclude='*.o' --exclude='.*.cmd' --exclude='*.ko' --exclude='*.mod' \
	--exclude='*.mod.c' --exclude='*.mod.o' --exclude='modules.order' \
	--exclude='Module.symvers' --exclude='.tmp_versions' > "$RAW"
rc=$?
# diff rc 1 = differences (expected); 0 = no diff (bad); 2 = trouble
[ "$rc" -eq 1 ] || { echo "FAIL: diff rc=$rc"; exit 1; }
# normalise to the a/ b/ form; drop the raw diff command header lines
# (they carry local absolute paths and add no value).
sed -e 's|^--- tree/|--- a/|' \
    -e 's|^+++ /home/shibbityshwab/stockparity/tree/|+++ b/|' \
    -e '/^diff -Nur /d' "$RAW" > "$OUT"
files=$(grep -c '^--- ' "$OUT")
echo "patch: $OUT"
echo "files: $files  lines: $(wc -l < "$OUT")  sha256: $(sha256sum "$OUT" | cut -d' ' -f1)"
echo "files touched:"
grep '^+++ ' "$OUT" | sed 's|^+++ b/|  |'
