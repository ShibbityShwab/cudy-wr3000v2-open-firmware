#!/bin/bash
# pin.sh - pin the wifi-state4 artifact and cross-check it against the fired
# 84-param two-cycle module, the source delta, the build log, the KAT and the
# tracked patch.  Lane wifi-state4, 2026-11-28.  Host-only: reads files, never
# touches a device.  No vendor byte is copied into this output.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
TREE=${TREE:-/home/shibbityshwab/state4/build/tree-state4}
BASE=${BASE:-/home/shibbityshwab/twocycle/build/tree-twocycle}
WORK=${WORK:-/home/shibbityshwab/state4}
OUT=${OUT:-$WORK/evidence}
ART="$WORK/artifacts/hi5622_wifi.state4.ko"
UNS="$WORK/artifacts/hi5622_wifi.state4.unstripped.ko"
REPRO="$WORK/artifacts/hi5622_wifi.state4.repro.ko"
PRIOR=/home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko
PRIOR_UNS=/home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.unstripped.ko
PATCH="$LANE/patches/0001-wifi-state4.patch"
CROSS=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
mkdir -p "$OUT"
fail=0
emit() { echo "$*" >> "$OUT/pins.txt"; }
ok()   { emit "PASS $*"; }
bad()  { emit "FAIL $*"; fail=$((fail+1)); }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

: > "$OUT/pins.txt"
emit "# wifi-state4 artifact pins + checks (host-only; no device contact)"
emit "# lane: wifi-state4, 2026-11-28 (repo ledger clock)"
emit ""
emit "## THE LANE ARTIFACT (fire this)"
emit "hi5622_wifi.state4.ko  $(sha256sum "$ART" | cut -d' ' -f1)  $(stat -c%s "$ART") B  $(modinfo -F parm "$ART" 2>/dev/null | wc -l) params"
emit "  vermagic: $(modinfo -F vermagic "$ART" 2>/dev/null)"
emit "  name:     $(modinfo -F name "$ART" 2>/dev/null)"
emit "  depends:  $(modinfo -F depends "$ART" 2>/dev/null)"
emit "hi5622_wifi.state4.unstripped.ko  $(sha256sum "$UNS" | cut -d' ' -f1)  $(stat -c%s "$UNS") B"
emit "  strip convention: ${CROSS}strip --strip-unneeded, then objcopy -R .comment -R .note.gnu.build-id -R .note.GNU-stack (the prior lane's slim shape)"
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
emit "## source delta (tree vs the unmodified two-cycle base tree)"
SRC="hi5622_scan.c hi5622_scan_logic.c hi5622_scan_logic.h hi5622_vap_fsm.c hi5622_vap_fsm.h"
changed=0
for f in $SRC; do
	if ! cmp -s "$BASE/$f" "$TREE/$f"; then
		changed=$((changed+1))
		emit "changed: $f ($( [ -f "$BASE/$f" ] && echo modified || echo NEW ))"
	fi
done
emit "changed/new source files: $changed (expected 5)"
other=0
for f in "$TREE"/*.c "$TREE"/*.h "$TREE"/Kbuild "$TREE"/Makefile "$TREE"/cfg80211-provider.symvers; do
	case " $SRC Kbuild Makefile cfg80211-provider.symvers " in *" $(basename "$f") "*) continue ;; esac
	cmp -s "$BASE/$(basename "$f")" "$f" || other=$((other+1))
done
emit "other source diffs: $other (expected 0)"
emit ""
emit "## the tracked patch"
emit "patch: $(sha256sum "$PATCH" | cut -d' ' -f1)  $(stat -c%s "$PATCH") B  $(grep -c '^--- a/' "$PATCH") files"
emit ""
emit "## build + KAT gates"
chk "artifact exists" "[ -f '$ART' ]"
chk "artifact has 85 params (prior 84 + state4_post_start)" "[ \$(modinfo -F parm '$ART' 2>/dev/null | wc -l) -eq 85 ]"
chk "artifact carries state4_post_start" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^state4_post_start:'"
chk "artifact carries the prior vap_two_cycle (the two-cycle rung stays available)" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^vap_two_cycle:'"
chk "artifact carries the prior vap_state_syn (state 1 step stays available)" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^vap_state_syn:'"
chk "no parameter was dropped from the prior module" "[ -z \"\$(comm -23 '$OUT/params-prior.txt' '$OUT/params-new.txt')\" ]"
chk "vermagic is the 6.18.60 one" "modinfo -F vermagic '$ART' 2>/dev/null | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8'"
chk "the full clean build has 0 warnings" "[ \"\$(grep -c 'warning:' '$OUT/02-clean-build.log')\" = 0 ]"
chk "the full clean build has 0 errors" "[ \"\$(grep -c 'error:' '$OUT/02-clean-build.log')\" = 0 ]"
chk "the clean build built every object (58 CC lines)" "[ \"\$(grep -c 'CC \[M\]' '$OUT/02-clean-build.log')\" -eq 58 ]"
chk "the tree build is the pinned unstripped artifact" "cmp -s '$UNS' '$TREE/hi5622_wifi.ko'"
chk "host KAT is ALL PASS" "grep -q 'KAT: ALL PASS' '$OUT/kat.txt'"
chk "host KAT ran 54 checks with 0 failures" "grep -q '54 checks, 0 failures' '$OUT/kat.txt'"
chk "run-kat: ALL GATES PASS" "grep -q 'run-kat: ALL GATES PASS' '$OUT/run-kat.txt'"
chk "default plan == base plan over all 8192 knob combinations" "cmp -s '$OUT/plan_base.txt' '$OUT/plan_new.txt'"
chk "the source delta is exactly the 5 expected files" "[ '$changed' -eq 5 ] && [ '$other' -eq 0 ]"
chk "the patch rebuilds the SAME slim artifact from a fresh base copy (reproducibility)" "cmp -s '$REPRO' '$ART' && grep -q 'REPRODUCED' '$OUT/09-reproduce.txt'"
chk "the reproducibility build had 0 warnings / 0 errors / 58 CC" "grep -q 'CC=58 warn=0 err=0' '$OUT/09-reproduce.txt'"

emit ""
if [ "$fail" -eq 0 ]; then
	emit "pin: ALL GATES PASS"
else
	emit "pin: $fail GATE(S) FAILED"
fi
cat "$OUT/pins.txt"
[ "$fail" -eq 0 ]
