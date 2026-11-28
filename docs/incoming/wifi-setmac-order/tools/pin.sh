#!/bin/bash
# pin.sh - pin the wifi-setmac-order artifact and cross-check it against the
# fired 84-param wifi-two-cycle module, the source delta, the build log and
# the host KAT.  Lane wifi-setmac-order, 2026-11-28.  Host-only: reads files,
# never touches a device.  No vendor byte is copied into this output.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/home/shibbityshwab/setmacorder/build/tree-setmacorder}
BASE=${BASE:-/home/shibbityshwab/twocycle/build/tree-twocycle}
WORK=${WORK:-/home/shibbityshwab/setmacorder}
OUT=${OUT:-$WORK/evidence}
ART="$WORK/artifacts/hi5622_wifi.setmacorder.ko"
UNS="$WORK/artifacts/hi5622_wifi.setmacorder.unstripped.ko"
PRIOR=/home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko
CROSS=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
mkdir -p "$OUT"
fail=0
emit() { echo "$*" >> "$OUT/pins.txt"; }
ok()   { emit "PASS $*"; }
bad()  { emit "FAIL $*"; fail=$((fail+1)); }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

: > "$OUT/pins.txt"
emit "# wifi-setmac-order artifact pins + checks (host-only; no device contact)"
emit "# lane: wifi-setmac-order, 2026-11-28 (repo ledger clock)"
emit ""
emit "## THE LANE ARTIFACT (fire this)"
emit "hi5622_wifi.setmacorder.ko  $(sha256sum "$ART" | cut -d' ' -f1)  $(stat -c%s "$ART") B  $(modinfo -F parm "$ART" 2>/dev/null | wc -l) params"
emit "  vermagic: $(modinfo -F vermagic "$ART" 2>/dev/null)"
emit "  name:     $(modinfo -F name "$ART" 2>/dev/null)"
emit "  depends:  $(modinfo -F depends "$ART" 2>/dev/null)"
emit "hi5622_wifi.setmacorder.unstripped.ko  $(sha256sum "$UNS" | cut -d' ' -f1)  $(stat -c%s "$UNS") B"
emit "  strip convention: ${CROSS}strip --strip-unneeded, then objcopy -R .comment -R .note.gnu.build-id -R .note.GNU-stack (the wifi-two-cycle slim shape)"
emit ""
emit "## the PRIOR fired module this rung extends"
emit "hi5622_wifi.twocycle.ko  $(sha256sum "$PRIOR" | cut -d' ' -f1)  $(stat -c%s "$PRIOR") B  $(modinfo -F parm "$PRIOR" 2>/dev/null | wc -l) params"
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
emit "## parameter delta (prior 84 -> this artifact)"
modinfo -F parm "$PRIOR" 2>/dev/null | sed 's/:.*//' | sort > "$OUT/params-prior.txt"
modinfo -F parm "$ART" 2>/dev/null | sed 's/:.*//' | sort > "$OUT/params-new.txt"
emit "only in the new artifact: $(comm -13 "$OUT/params-prior.txt" "$OUT/params-new.txt" | tr '\n' ' ')"
emit "only in the prior artifact: $(comm -23 "$OUT/params-prior.txt" "$OUT/params-new.txt" | tr '\n' ' ') (expected: none)"
emit "counts: prior=$(wc -l < "$OUT/params-prior.txt") new=$(wc -l < "$OUT/params-new.txt")"
emit ""
emit "## source delta (tree vs the unmodified wifi-two-cycle tree)"
SRC="hi5622_scan.c hi5622_scan_logic.c hi5622_scan_logic.h hi5622_vap_set_mac.c hi5622_vap_set_mac.h vapstart_frames.c vapstart_frames.h"
changed=0
for f in $SRC; do
	if ! cmp -s "$BASE/$f" "$TREE/$f"; then
		changed=$((changed+1))
		emit "changed: $f ($( [ -f "$BASE/$f" ] && echo modified || echo NEW ))"
	fi
done
emit "changed/new source files: $changed (expected 7)"
other=0
for f in "$TREE"/*.c "$TREE"/*.h "$TREE"/*.inc "$TREE"/Kbuild; do
	case " $SRC " in *" $(basename "$f") "*) continue ;; esac
	cmp -s "$BASE/$(basename "$f")" "$f" || other=$((other+1))
done
emit "other source diffs: $other (expected 0)"
emit ""
emit "## build + KAT gates"
chk "artifact exists" "[ -f '$ART' ]"
chk "artifact has 85 params (prior 84 + set_mac_post_bind)" "[ \$(modinfo -F parm '$ART' 2>/dev/null | wc -l) -eq 85 ]"
chk "artifact carries set_mac_post_bind" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^set_mac_post_bind:'"
chk "artifact carries the prior vap_two_cycle (the bind cycle the rung consumes)" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^vap_two_cycle:'"
chk "artifact carries the prior vap_order_fix (the reorder stays available)" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^vap_order_fix:'"
chk "no parameter was dropped from the prior module" "[ -z \"\$(comm -23 '$OUT/params-prior.txt' '$OUT/params-new.txt')\" ]"
chk "vermagic is the 6.18.60 one" "modinfo -F vermagic '$ART' 2>/dev/null | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8'"
chk "the full clean build has 0 warnings" "[ \"\$(grep -c 'warning:' '$OUT/01-clean-build.log')\" = 0 ]"
chk "the full clean build has 0 errors" "[ \"\$(grep -c 'error:' '$OUT/01-clean-build.log')\" = 0 ]"
chk "the clean build built every object (58 CC lines)" "[ \"\$(grep -c 'CC \[M\]' '$OUT/01-clean-build.log')\" -eq 58 ]"
chk "the rebuilt module is deterministic (unstripped == the tree build)" "cmp -s '$UNS' '$TREE/hi5622_wifi.ko'"
chk "host KAT is ALL GATES PASS" "grep -q 'run-kat: ALL GATES PASS' '$OUT/run-kat.txt'"
chk "host KAT ran 44 checks with 0 failures" "grep -q '44 checks, 0 failures' '$OUT/kat.txt'"
chk "default plan == the wifi-two-cycle plan over all 4096 knob combinations" "cmp -s '$OUT/plan_base.txt' '$OUT/plan_new.txt'"
chk "the post-bind step is present only in the armed plan dump" "grep -q 'bind_cycle vap_set_mac_bind' '$OUT/plan_postbind.txt' && ! grep -q 'vap_set_mac_bind' '$OUT/plan_new.txt'"
chk "the source delta is exactly the 7 expected files" "[ '$changed' -eq 7 ] && [ '$other' -eq 0 ]"
chk "Kbuild is unchanged (no new object; the rung reuses the existing files)" "cmp -s '$TREE/Kbuild' '$BASE/Kbuild'"
chk "artifact carries the new code (the post-bind step labels/dmesg strings are in the slim module)" \
	"for s in 'vap_set_mac_bind' 'set_mac_post_bind pre:' 'create-mode byte RESTORED' 'admission set_mac_post_bind'; do strings '$ART' | grep -qF \"\$s\" || exit 1; done"
chk "the prior artifact carries none of the new strings (the delta is real)" \
	"for s in 'vap_set_mac_bind' 'set_mac_post_bind'; do strings '$PRIOR' | grep -qF \"\$s\" && exit 1; done; true"

emit ""
if [ "$fail" -eq 0 ]; then
	emit "pin: ALL GATES PASS"
else
	emit "pin: $fail GATE(S) FAILED"
fi
cat "$OUT/pins.txt"
[ "$fail" -eq 0 ]
