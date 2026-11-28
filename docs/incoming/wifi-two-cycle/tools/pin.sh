#!/bin/bash
# pin.sh - pin the wifi-two-cycle artifact and cross-check it against the
# fired 83-param vap-order module, the source delta, the build log and the
# host KAT.  Lane wifi-two-cycle, 2026-11-28.  Host-only: reads files, never
# touches a device.  No vendor byte is copied into this output.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/home/shibbityshwab/twocycle/build/tree-twocycle}
BASE=${BASE:-/home/shibbityshwab/vaporder/build/tree-vaporder}
WORK=${WORK:-/home/shibbityshwab/twocycle}
OUT=${OUT:-$WORK/evidence}
ART="$WORK/artifacts/hi5622_wifi.twocycle.ko"
UNS="$WORK/artifacts/hi5622_wifi.twocycle.unstripped.ko"
PRIOR=/home/shibbityshwab/vaporder/artifacts/hi5622_wifi.vaporder.ko
PRIOR_UNS=/home/shibbityshwab/vaporder/artifacts/hi5622_wifi.vaporder.unstripped.ko
CROSS=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
mkdir -p "$OUT"
fail=0
emit() { echo "$*" >> "$OUT/pins.txt"; }
ok()   { emit "PASS $*"; }
bad()  { emit "FAIL $*"; fail=$((fail+1)); }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

: > "$OUT/pins.txt"
emit "# wifi-two-cycle artifact pins + checks (host-only; no device contact)"
emit "# lane: wifi-two-cycle, 2026-11-28 (repo ledger clock)"
emit ""
emit "## THE LANE ARTIFACT (fire this)"
emit "hi5622_wifi.twocycle.ko  $(sha256sum "$ART" | cut -d' ' -f1)  $(stat -c%s "$ART") B  $(modinfo -F parm "$ART" 2>/dev/null | wc -l) params"
emit "  vermagic: $(modinfo -F vermagic "$ART" 2>/dev/null)"
emit "  name:     $(modinfo -F name "$ART" 2>/dev/null)"
emit "  depends:  $(modinfo -F depends "$ART" 2>/dev/null)"
emit "hi5622_wifi.twocycle.unstripped.ko  $(sha256sum "$UNS" | cut -d' ' -f1)  $(stat -c%s "$UNS") B"
emit "  strip convention: ${CROSS}strip --strip-unneeded, then objcopy -R .comment -R .note.gnu.build-id -R .note.GNU-stack (the prior lane's slim shape)"
emit ""
emit "## the PRIOR fired module this rung extends"
emit "hi5622_wifi.vaporder.ko  $(sha256sum "$PRIOR" | cut -d' ' -f1)  $(stat -c%s "$PRIOR") B  $(modinfo -F parm "$PRIOR" 2>/dev/null | wc -l) params"
emit "  vermagic: $(modinfo -F vermagic "$PRIOR" 2>/dev/null)"
emit ""
emit "## loadable-section sha256 (the module's actual code/data)"
for s in .text .rodata .data .text.unlikely .rodata.str1.4 .modinfo __param; do
	"${CROSS}objcopy" -O binary --only-section="$s" "$ART" "$OUT/sec.bin" 2>/dev/null
	emit "$(printf '%-20s' "$s") new   $(sha256sum "$OUT/sec.bin" | cut -d' ' -f1)"
	"${CROSS}objcopy" -O binary --only-section="$s" "$PRIOR" "$OUT/sec.bin" 2>/dev/null
	emit "$(printf '%-20s' "$s") prior $(sha256sum "$OUT/sec.bin" | cut -d' ' -f1)"
done
emit ""
emit "## parameter delta (prior 83 -> this artifact)"
modinfo -F parm "$PRIOR" 2>/dev/null | sed 's/:.*//' | sort > "$OUT/params-prior.txt"
modinfo -F parm "$ART" 2>/dev/null | sed 's/:.*//' | sort > "$OUT/params-new.txt"
emit "only in the new artifact: $(comm -13 "$OUT/params-prior.txt" "$OUT/params-new.txt" | tr '\n' ' ')"
emit "only in the prior artifact: $(comm -23 "$OUT/params-prior.txt" "$OUT/params-new.txt" | tr '\n' ' ') (expected: none)"
emit "counts: prior=$(wc -l < "$OUT/params-prior.txt") new=$(wc -l < "$OUT/params-new.txt")"
emit ""
emit "## source delta (tree vs the unmodified base tree)"
SRC="Kbuild hi5622_bind_cycle.c hi5622_bind_cycle.h hi5622_scan.c hi5622_scan_logic.c hi5622_scan_logic.h"
changed=0
for f in $SRC; do
	if ! cmp -s "$BASE/$f" "$TREE/$f"; then
		changed=$((changed+1))
		emit "changed: $f ($( [ -f "$BASE/$f" ] && echo modified || echo NEW ))"
	fi
done
emit "changed/new source files: $changed (expected 6)"
other=0
for f in "$TREE"/*.c "$TREE"/*.h "$TREE"/Kbuild; do
	case " $SRC " in *" $(basename "$f") "*) continue ;; esac
	cmp -s "$BASE/$(basename "$f")" "$f" || other=$((other+1))
done
emit "other source diffs: $other (expected 0)"
emit ""
emit "## build + KAT gates"
chk "artifact exists" "[ -f '$ART' ]"
chk "artifact has 84 params (prior 83 + vap_two_cycle)" "[ \$(modinfo -F parm '$ART' 2>/dev/null | wc -l) -eq 84 ]"
chk "artifact carries vap_two_cycle" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^vap_two_cycle:'"
chk "artifact carries the prior vap_order_fix (the reorder stays available)" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^vap_order_fix:'"
chk "no parameter was dropped from the prior module" "[ -z \"\$(comm -23 '$OUT/params-prior.txt' '$OUT/params-new.txt')\" ]"
chk "vermagic is the 6.18.60 one" "modinfo -F vermagic '$ART' 2>/dev/null | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8'"
chk "the full clean build has 0 warnings" "[ \"\$(grep -c 'warning:' '$OUT/02-clean-build.log')\" = 0 ]"
chk "the full clean build has 0 errors" "[ \"\$(grep -c 'error:' '$OUT/02-clean-build.log')\" = 0 ]"
chk "the clean build built every object (58 CC lines)" "[ \"\$(grep -c 'CC \[M\]' '$OUT/02-clean-build.log')\" -eq 58 ]"
chk "the rebuilt module is deterministic (unstripped == the tree build)" "cmp -s '$UNS' '$TREE/hi5622_wifi.ko'"
chk "host KAT is ALL GATES PASS" "grep -q 'run-kat: ALL GATES PASS' '$OUT/run-kat.txt'"
chk "host KAT ran 50 checks with 0 failures" "grep -q '50 checks, 0 failures' '$OUT/kat.txt'"
chk "default plan == base plan over all 4096 knob combinations" "cmp -s '$OUT/plan_base.txt' '$OUT/plan_new.txt'"
chk "the source delta is exactly the 6 expected files" "[ '$changed' -eq 6 ] && [ '$other' -eq 0 ]"

emit ""
if [ "$fail" -eq 0 ]; then
	emit "pin: ALL GATES PASS"
else
	emit "pin: $fail GATE(S) FAILED"
fi
cat "$OUT/pins.txt"
[ "$fail" -eq 0 ]
