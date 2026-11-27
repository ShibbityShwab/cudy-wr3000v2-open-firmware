#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/check-pins.sh - artifact-pin + doc-consistency check for
# wifi-rx-chan-fix.  HOST-ONLY: reads the local artifact and the lane text,
# no device, no network, no build.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
ART=${ART:-/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko}
BASE=${BASE:-/home/shibbityshwab/rxchanfix/artifacts/base.repro.ko}
n=0
ck() { n=$((n + 1)); if eval "$2"; then echo "PASS $1"; else echo "FAIL $1"; exit 1; fi; }

ck "artifact exists" '[ -f "$ART" ]'
ck "artifact is 427868 B" '[ "$(stat -c %s "$ART")" = 427868 ]'
ck "artifact sha256 641518c5..." '[ "$(sha256sum "$ART" | cut -d" " -f1)" = 641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707 ]'
ck "artifact has 82 params" '[ "$(modinfo "$ART" | grep -c "^parm:")" = 82 ]'
ck "artifact has rx_chan_check" 'modinfo -p "$ART" | grep -q "^rx_chan_check:"'
ck "artifact has rx_parse" 'modinfo -p "$ART" | grep -q "^rx_parse:"'
ck "vermagic is the 6.18.60 one" '[ "$(modinfo -F vermagic "$ART")" = "6.18.60 SMP mod_unload ARMv7 p2v8 " ]'
ck "base reproduction exists" '[ -f "$BASE" ]'
ck "base repro is d27174c7..." '[ "$(sha256sum "$BASE" | cut -d" " -f1)" = d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c ]'
ck "base repro is 427528 B / 81 params" '[ "$(stat -c %s "$BASE")" = 427528 ] && [ "$(modinfo "$BASE" | grep -c "^parm:")" = 81 ]'
ck "the patch is the pinned 4-file delta" '[ "$(sha256sum "$LANE/patches/0001-rx-chan-check.patch" | cut -d" " -f1)" = cba01c722400d2e7acea46e34ac9b3be887b73381f8c43debc76f2a85fd9200a ]'
ck "README pins the artifact sha" 'grep -q 641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707 "$LANE/README.md"'
ck "FIRE-RECIPE pins the artifact sha" 'grep -q 641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707 "$LANE/FIRE-RECIPE.md"'
ck "FIRE-RECIPE carries rx_chan_check=0 + rx_parse=2" 'grep -q "rx_chan_check=0" "$LANE/FIRE-RECIPE.md" && grep -q "rx_parse=2" "$LANE/FIRE-RECIPE.md"'
ck "FIRE-RECIPE PASS names subtype 0x0b delivered" 'grep -q "mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b" "$LANE/FIRE-RECIPE.md"'
ck "REPORT carries THE ANSWER" 'grep -q "## THE ANSWER" "$LANE/REPORT.md"'
ck "LAYOUT records the ch-6-absent scan" 'grep -q "does .*not.* live in it" "$LANE/LAYOUT.md" && grep -q "0x2437" "$LANE/LAYOUT.md"'
ck "host KAT source is present and 89 checks" 'grep -q "89 checks" "$LANE/evidence/kat.txt"'

echo "check-pins: $n/$n PASS"
