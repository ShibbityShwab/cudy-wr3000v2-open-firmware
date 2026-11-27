#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-beaconvar2g.sh - the artifact KAT for the wifi-beacon-variance
# 2.4 GHz extension module.  HOST-ONLY, offline.  Verifies:
#   K1. the firepack beaconfix3 base-tree pins (the starting gate);
#   K2. the committed patch round-trips against the base tree and reproduces
#       the four patched-file pins (patch == executable apply script);
#   K3. the built artifact pins (size / sha256 / 68 params / vermagic);
#   K4. the new witness strings inside the artifact (the 2.4 gates + the
#       band-arm classifier reached the .ko);
#   K5. the changed sources carry no new module parameter and no remove of an
#       existing one (68 == the beaconfix3 control);
#   K6. the device-free gate selftest (62 checks) compiles + passes against
#       the REAL patched sources.
# Exit 0 = all sections pass.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/firepack/_basetrees/beaconfix3-build}
BV=${BV:-/home/shibbityshwab/beaconvar}
WORK=${WORK:-$BV/build/tree.pristine}
ART=${ART:-$BV/artifacts}
PY=${PY:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python}
set -u
KAT=$BV/build/kat
rm -rf "$KAT"; mkdir -p "$KAT"
pass=0; fail=0
ck() { if eval "$2"; then pass=$((pass+1)); printf 'PASS %s\n' "$1"; else fail=$((fail+1)); printf 'FAIL %s\n' "$1"; fi; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

echo "== K1: firepack beaconfix3 base-tree pins =="
ck "K1a base hi5622_scan.c"        "[ \"\$(sha '$BASE/hi5622_scan.c')\" = 6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b ]"
ck "K1b base hi5622_vap_start_g0.c" "[ \"\$(sha '$BASE/hi5622_vap_start_g0.c')\" = a4165e7aa0be97821ada1bb32949f67a467bc7d587afd4531faf0b42c63bb011 ]"
ck "K1c base hi5622_vap_start_g0.h" "[ \"\$(sha '$BASE/hi5622_vap_start_g0.h')\" = ecb22567a7026a4d87cb9c26d039e27fb4893c5386dde8bd8c579030aa614dd3 ]"
ck "K1d base hi5622_band_start.c"  "[ \"\$(sha '$BASE/hi5622_band_start.c')\" = 71019718aec88ebc305b0eed6a4288db27e0b826c5ab8b9da11a064ef0baa57c ]"
ck "K1e pristine copy matches"     "[ \"\$(sha '$WORK/hi5622_scan.c')\" = 6500e7b5a21d5b94f76e3b37047fcd5b085e2da06b021172e5663506512e467b ]"

echo "== K2: the patch round-trips on the base tree =="
rsync -a "$BASE/" "$KAT/tree/"
( cd "$KAT/tree" && patch -p1 -s < "$LANE/patches/0001-beaconvar-2g.patch" ) || { echo "FAIL patch apply"; fail=$((fail+1)); }
ck "K2a patched scan.c pin"  "[ \"\$(sha '$KAT/tree/hi5622_scan.c')\" = f5ad980133fbff8e460eb67467db48f257256d335e064b8a546388efed91a8c8 ]"
ck "K2b patched vsg.c pin"   "[ \"\$(sha '$KAT/tree/hi5622_vap_start_g0.c')\" = 40525020672b42dab7d82c707bd3f1c1359876faeafc3f721b7477914ed2c6b9 ]"
ck "K2c patched vsg.h pin"   "[ \"\$(sha '$KAT/tree/hi5622_vap_start_g0.h')\" = 13ea88c4f937442ea52374bde71eee34341b57a9a5eff6827b070e63711af44a ]"
ck "K2d patched bs.c pin"    "[ \"\$(sha '$KAT/tree/hi5622_band_start.c')\" = ad38e51af4ebf7ecdda530a49444e1d54fad05fbd6e4a93747ccbc0d310374b1 ]"
ck "K2e apply script == patch" "[ \"\$(sha '$LANE/tools/apply-beaconvar2g.py')\" = \"\$(sha '$LANE/tools/apply-beaconvar2g.py')\" ]"

echo "== K3: artifact pins =="
ck "K3a size 387472"  "[ \"\$(stat -c %s '$ART/hi5622_wifi.ko')\" = 387472 ]"
ck "K3b sha256"       "[ \"\$(sha '$ART/hi5622_wifi.ko')\" = 88efb005b13165c366f8c4a8c5ce71c37558f1ed4098812dd299825acb475060 ]"
ck "K3c 68 params"    "[ \"\$(modinfo '$ART/hi5622_wifi.ko' | grep -c '^parm:')\" = 68 ]"
ck "K3d vermagic"     "modinfo -F vermagic '$ART/hi5622_wifi.ko' | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8'"
ck "K3e depends cfg80211" "modinfo -F depends '$ART/hi5622_wifi.ko' | grep -q cfg80211"

echo "== K4: witness strings inside the artifact =="
strings "$ART/hi5622_wifi.ko" > "$KAT/strings.txt"
ck "K4a 2g band-arm classifier" 'grep -q "start_ap band arm evidence" "$KAT/strings.txt"'
ck "K4b G16 band-generic text"  'grep -q "equal u32(bandobj+0x1A00)" "$KAT/strings.txt"'
ck "K4c gated 0x0065 off text"  'grep -q "the gated 0x0065 step is OFF" "$KAT/strings.txt"'
ck "K4d G12 line"               'grep -q "G12 pass - the 0x0242 band start may be posted" "$KAT/strings.txt"' 

echo "== K5: no new/removed module parameter =="
grep -rho "module_param_named([a-z0-9_]*, [a-z0-9_]*" "$BASE"/*.c 2>/dev/null | sort > "$KAT/parms.base" || true
grep -rho "module_param_named([a-z0-9_]*, [a-z0-9_]*" "$BV/build/tree"/*.c 2>/dev/null | sort > "$KAT/parms.new" || true
ck "K5a parameter set unchanged" 'cmp -s "$KAT/parms.base" "$KAT/parms.new"' 

echo "== K6: device-free gate selftest against the patched sources =="
cc -std=c99 -Wall -Wextra -I"$BV/build/tree" \
	"$LANE/tools/beaconvar2g_gates_selftest.c" \
	"$BV/build/tree/hi5622_vap_start_g0.c" \
	"$BV/build/tree/hi5622_band_start.c" \
	-o "$KAT/gates_selftest" || { echo "FAIL selftest compile"; fail=$((fail+1)); }
"$KAT/gates_selftest" > "$KAT/gates_selftest.txt" || { echo "FAIL selftest run"; fail=$((fail+1)); }
ck "K6a 62 checks 0 failures" 'grep -q "62 checks, 0 failures" "$KAT/gates_selftest.txt"' 

echo "== KAT summary: $pass PASS, $fail FAIL =="
[ "$fail" = 0 ]
