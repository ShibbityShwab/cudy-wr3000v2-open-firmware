#!/usr/bin/env bash
# wifi-ap-mlme lane - regenerate patches/0001-wifi-ap-mlme.patch from the
# base tree (state4) and the lane tree.  Text sources only: build products
# (*.o, .*.cmd, *.ko, *.mod*, modules.order, Module.symvers) are excluded.
set -u
LANE=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-ap-mlme
BASE=/home/shibbityshwab/state4/build/tree-state4
NEW=/home/shibbityshwab/apmlme/tree
OUT="$LANE/patches/0001-wifi-ap-mlme.patch"
RAW=/home/shibbityshwab/apmlme/evidence/raw.patch

cd "$(dirname "$BASE")" || exit 1
diff -Nur "$(basename "$BASE")" "$NEW" \
	--exclude='*.o' --exclude='.*.cmd' --exclude='*.ko' --exclude='*.mod' \
	--exclude='*.mod.c' --exclude='*.mod.o' --exclude='modules.order' \
	--exclude='Module.symvers' --exclude='.tmp_versions' > "$RAW"
rc=$?
# diff rc 1 = differences (expected); 0 = no diff (bad); 2 = trouble
[ "$rc" -eq 1 ] || { echo "FAIL: diff rc=$rc"; exit 1; }
# normalise to the a/ b/ form the lane patches use; drop the raw diff
# command header lines (they carry local absolute paths and add no value).
sed -e 's|^--- tree-state4/|--- a/|' \
    -e 's|^+++ /home/shibbityshwab/apmlme/tree/|+++ b/|' \
    -e '/^diff -Nur /d' "$RAW" > "$OUT"
echo "patch: $OUT"
echo "files: $(grep -c '^--- ' "$OUT")  lines: $(wc -l < "$OUT")  sha256: $(sha256sum "$OUT" | cut -d' ' -f1)"
