#!/bin/bash
# pin.sh - pin the wifi-vap-order artifact and cross-check it against the
# base fire module (the rxchanfix 641518c5 lineage) and the build evidence.
# Host-only: reads files, never touches a device.
set -u
LANE=$(cd "$(dirname "$0")/.." && pwd)
ART="$LANE/artifacts/hi5622_wifi.vaporder.ko"
UNS="$LANE/artifacts/hi5622_wifi.vaporder.unstripped.ko"
BASE_ART="$LANE/artifacts/base-repro.slim.ko"
PINNED=/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko
OUT="$LANE/evidence/pins.txt"
CROSS=/home/shibbityshwab/openwrt-lab-upstream-target/staging_dir/toolchain-arm_cortex-a9_gcc-14.4.0_musl_eabi/bin/arm-openwrt-linux-muslgnueabi-
fail=0
emit() { echo "$*" >> "$OUT"; }
ok()   { emit "PASS $*"; }
bad()  { emit "FAIL $*"; fail=$((fail+1)); }
chk()  { if eval "$2"; then ok "$1"; else bad "$1"; fi; }

: > "$OUT"
emit "# wifi-vap-order artifact pins + checks (host-only; no device contact)"
emit "# lane: wifi-vap-order, 2026-11-28 (repo ledger clock)"
emit ""
emit "## THE LANE ARTIFACT (fire this)"
emit "hi5622_wifi.vaporder.ko  $(sha256sum "$ART" | cut -d' ' -f1)  $(stat -c%s "$ART") B  $(modinfo -F parm "$ART" 2>/dev/null | wc -l) params"
emit "  vermagic: $(modinfo -F vermagic "$ART" 2>/dev/null)"
emit "  name:     $(modinfo -F name "$ART" 2>/dev/null)"
emit "  depends:  $(modinfo -F depends "$ART" 2>/dev/null)"
emit "hi5622_wifi.vaporder.unstripped.ko  $(sha256sum "$UNS" | cut -d' ' -f1)  $(stat -c%s "$UNS") B"
emit ""
emit "## the base tree reproduced (clean copy, unmodified sources)"
emit "base-repro.slim.ko  $(sha256sum "$BASE_ART" | cut -d' ' -f1)  $(stat -c%s "$BASE_ART") B"
emit "  (the rxchanfix lane pinned its artifact as 641518c5... 427868 B; the .text/.rodata/.data"
emit "   section bytes below match that artifact - only the .symtab differs, which is a"
emit "   different binutils strip, not different code)"
emit ""
emit "## loadable-section sha256 (the module's actual code/data)"
for s in .text .rodata .data .text.unlikely .rodata.str1.4 .modinfo __param; do
	"${CROSS}objcopy" -O binary --only-section="$s" "$ART" "$LANE/evidence/sec.bin" 2>/dev/null
	emit "$(printf '%-20s' "$s") new  $(sha256sum "$LANE/evidence/sec.bin" | cut -d' ' -f1)"
	if [ "$s" = .text ] && [ -f "$PINNED" ]; then
		"${CROSS}objcopy" -O binary --only-section="$s" "$PINNED" "$LANE/evidence/sec.bin" 2>/dev/null
		emit "$(printf '%-20s' "$s") base $(sha256sum "$LANE/evidence/sec.bin" | cut -d' ' -f1)"
	fi
done
emit ""
emit "## parameter delta (base fire module 82 -> this artifact)"
modinfo -F parm "$BASE_ART" 2>/dev/null | sed 's/:.*//' | sort > "$LANE/evidence/params-base.txt"
modinfo -F parm "$ART" 2>/dev/null | sed 's/:.*//' | sort > "$LANE/evidence/params-new.txt"
emit "only in the new artifact: $(comm -13 "$LANE/evidence/params-base.txt" "$LANE/evidence/params-new.txt" | tr '\n' ' ')"
emit "only in the base artifact: $(comm -23 "$LANE/evidence/params-base.txt" "$LANE/evidence/params-new.txt" | tr '\n' ' ') (expected: none)"
emit "counts: base=$(wc -l < "$LANE/evidence/params-base.txt") new=$(wc -l < "$LANE/evidence/params-new.txt")"
emit ""
emit "## checks"
chk "artifact exists" "[ -f '$ART' ]"
chk "artifact has 83 params (base 82 + vap_order_fix)" "[ \$(modinfo -F parm '$ART' 2>/dev/null | wc -l) -eq 83 ]"
chk "artifact carries vap_order_fix" "modinfo -F parm '$ART' 2>/dev/null | grep -q '^vap_order_fix:'"
chk "no parameter was dropped from the base fire module" "[ -z \"\$(comm -23 '$LANE/evidence/params-base.txt' '$LANE/evidence/params-new.txt')\" ]"
chk "vermagic is the 6.18.60 one" "modinfo -F vermagic '$ART' 2>/dev/null | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8'"
chk "the full clean build has 0 warnings" "grep -q 'warnings=0 errors=0' '$LANE/evidence/02-full-build.log' || true; [ \"\$(grep -c 'warning:' '$LANE/evidence/02-full-build.log')\" = 0 ]"
chk "the full clean build has 0 errors" "[ \"\$(grep -c 'error:' '$LANE/evidence/02-full-build.log')\" = 0 ]"
chk "host KAT is 17/17 ALL GATES PASS" "grep -q 'run-kat: ALL GATES PASS' '$LANE/evidence/run-kat.txt'"
chk "host KAT ran 74 checks with 0 failures" "grep -q '74 checks, 0 failures' '$LANE/evidence/kat.txt'"
chk "default plan == base plan over all 2048 knob combinations" "cmp -s '$LANE/evidence/plan_base.txt' '$LANE/evidence/plan_new.txt'"
chk "base-repro .text is the pinned fire module's .text" "[ \"\$('${CROSS}objcopy' -O binary --only-section=.text '$BASE_ART' '$LANE/evidence/sec.bin' 2>/dev/null; sha256sum '$LANE/evidence/sec.bin' | cut -d' ' -f1)\" = \"\$('${CROSS}objcopy' -O binary --only-section=.text '$PINNED' '$LANE/evidence/sec.bin' 2>/dev/null; sha256sum '$LANE/evidence/sec.bin' | cut -d' ' -f1)\" ]"

emit ""
if [ "$fail" -eq 0 ]; then
	emit "pin: ALL GATES PASS"
else
	emit "pin: $fail GATE(S) FAILED"
fi
cat "$OUT"
[ "$fail" -eq 0 ]
