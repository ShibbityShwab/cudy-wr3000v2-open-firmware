#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/kat-vapmacfire.sh - the artifact KAT for the wifi-vapmac-fire combined
# module (the wifi-beacon-variance series + the key-0x0000 set_mac_addr step).
# HOST-ONLY, offline.  Verifies:
#   K1. the firepack beaconfix3 base-tree pins (the starting gate);
#   K2. the two committed patches round-trip on the base tree and reproduce
#       every patched-file pin (delta 0 = the sibling series, delta 1 = this
#       lane's steps: the key-0x0000 identity post, the Rung 2/3 key-0x0069 /
#       key-0x0073 posts, the key-0x0065 FSM-mode override and the turn-3
#       key-0x07E8 chan_tx_cali post + plan_chan_first order change);
#   K3. the built artifact pins (size / sha256 / 70 params / vermagic);
#   K4. the parameter set is exactly the beaconfix3 68 + the seven lane knobs
#       (ctx_create_band, vap_set_mac, set_mode_event, vap_state_syn,
#       vap_start_fsm_mode, chan_tx_cali, plan_chan_first);
#   K5. the witness strings inside the artifact (the new bench lines, the
#       2.4 extension lines and the ctx_create_band knob reached the .ko);
#   K6. the device-free gate selftests: this lane's 177 checks + the sibling
#       lane's 76 checks, both compiled against the REAL combined sources.
# Exit 0 = all sections pass.
set -eu
set +u
LANE=$(cd "$(dirname "$0")/.." && pwd)
BASE=${BASE:-/home/shibbityshwab/firepack/_basetrees/beaconfix3-build}
BV=${BV:-/home/shibbityshwab/vapmacfire}
SIB=${SIB:-/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-beacon-variance}
WORK=${WORK:-$BV/build/tree}
ART=${ART:-$BV/artifacts}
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
ck "K1e base h2d_send.c"           "[ \"\$(sha '$BASE/h2d_send.c')\" = adb2bf18fbde070dcee250472dac3046014040842cb2dd77abfd277e7e1969fd ]"
ck "K1f base h2d_send_logic.c"     "[ \"\$(sha '$BASE/h2d_send_logic.c')\" = 2226688e52289af0e60cb02bfe41c0bb8c1513fdc13250f7494a4ff59da2d820 ]"
ck "K1g base h2d_send_logic.h"     "[ \"\$(sha '$BASE/h2d_send_logic.h')\" = d87d237e372416ad08636e9a1c60743689768419fee83b88b6c77c4f52307fde ]"

echo "== K2: the two patches round-trip on the base tree =="
rsync -a --exclude '*.o' --exclude '*.ko' --exclude '*.mod' --exclude '*.mod.c' \
	--exclude '.*.cmd' --exclude modules.order --exclude Module.symvers \
	--exclude build.log "$BASE/" "$KAT/tree/"
( cd "$KAT/tree" && patch -p1 -s < "$LANE/patches/0000-beaconvar-series-snapshot.patch" ) || { echo "FAIL delta 0 apply"; fail=$((fail+1)); }
ck "K2a delta0 hi5622_scan.c"        "[ \"\$(sha '$KAT/tree/hi5622_scan.c')\" = f5ad980133fbff8e460eb67467db48f257256d335e064b8a546388efed91a8c8 ]"
ck "K2b delta0 hi5622_vap_start_g0.c" "[ \"\$(sha '$KAT/tree/hi5622_vap_start_g0.c')\" = 40525020672b42dab7d82c707bd3f1c1359876faeafc3f721b7477914ed2c6b9 ]"
ck "K2c delta0 hi5622_vap_start_g0.h" "[ \"\$(sha '$KAT/tree/hi5622_vap_start_g0.h')\" = 13ea88c4f937442ea52374bde71eee34341b57a9a5eff6827b070e63711af44a ]"
ck "K2d delta0 hi5622_band_start.c"  "[ \"\$(sha '$KAT/tree/hi5622_band_start.c')\" = ad38e51af4ebf7ecdda530a49444e1d54fad05fbd6e4a93747ccbc0d310374b1 ]"
ck "K2e delta0 h2d_send.c"           "[ \"\$(sha '$KAT/tree/h2d_send.c')\" = 3681df1a2d631e05cdfbe76bca883f5eda1133b5889e507edf8d32b53cd180ac ]"
ck "K2f delta0 h2d_send_logic.c"     "[ \"\$(sha '$KAT/tree/h2d_send_logic.c')\" = f4e36d503dc9aa33963126e85428314305437eab11f8c8fe106c2ea2f608c982 ]"
ck "K2g delta0 h2d_send_logic.h"     "[ \"\$(sha '$KAT/tree/h2d_send_logic.h')\" = ee9b209893d7618f094a3e7dbf1ea611d5da3e5f776587311d0402b5294d717d ]"
( cd "$KAT/tree" && patch -p1 -s < "$LANE/patches/0001-vapmacfire.patch" ) || { echo "FAIL delta 1 apply"; fail=$((fail+1)); }
ck "K2h delta1 hi5622_scan.c"        "[ \"\$(sha '$KAT/tree/hi5622_scan.c')\" = 92a56be73dd62e79eff3843515c04f6296d6ee63d065d66d85e08cc9126537e6 ]"
ck "K2i delta1 hi5622_scan_logic.c"  "[ \"\$(sha '$KAT/tree/hi5622_scan_logic.c')\" = 74a74f0f87e9b448a4a046931835b057fbd89dce8dc93897129ecb52d548914a ]"
ck "K2j delta1 hi5622_scan_logic.h"  "[ \"\$(sha '$KAT/tree/hi5622_scan_logic.h')\" = df084eff2950162aa9f33fa74a4839eda0bb681678c0bd9f948f9dd62bb4dee4 ]"
ck "K2k delta1 hi5622_vap_set_mac.c" "[ \"\$(sha '$KAT/tree/hi5622_vap_set_mac.c')\" = ea58de9248a5d3d3c77170757e269c6704ff1e03a4b9f751228566a9c5c628ce ]"
ck "K2l delta1 hi5622_vap_set_mac.h" "[ \"\$(sha '$KAT/tree/hi5622_vap_set_mac.h')\" = 0256280849eccebc62eb7cd5b3ec96511e537325e4757a2b3a8cfd05af8731b8 ]"
ck "K2m delta1 hi5622_vap_fsm.c"     "[ \"\$(sha '$KAT/tree/hi5622_vap_fsm.c')\" = 382d6a5bf2290197758119846320907afc90504a15fa1b77cfbf43bdbd0d2fee ]"
ck "K2n delta1 hi5622_vap_fsm.h"     "[ \"\$(sha '$KAT/tree/hi5622_vap_fsm.h')\" = 497f060f1aac9aaad3c7782fbe51eed282fcce6e385de5030e210c7c33545146 ]"
ck "K2o delta1 hi5622_vap_start_g0.c" "[ \"\$(sha '$KAT/tree/hi5622_vap_start_g0.c')\" = 81ce2f1bb6c0d7f21fa1db4a1489593b6dd03cc2b1ec68b9f85831ead26d709a ]"
ck "K2p delta1 hi5622_vap_start_g0.h" "[ \"\$(sha '$KAT/tree/hi5622_vap_start_g0.h')\" = 02cb50290907afff88834d74e4c9179e176f79b75cb22b33736500ca72e16db2 ]"
ck "K2q delta1 hi5622_chan_txcali.c" "[ \"\$(sha '$KAT/tree/hi5622_chan_txcali.c')\" = 4854f58adb6f3a43543896c391eea51f17ad4ffa85bd9f637e098be709d8e381 ]"
ck "K2r delta1 hi5622_chan_txcali.h" "[ \"\$(sha '$KAT/tree/hi5622_chan_txcali.h')\" = 21c84af5ca526c7d7c7e7e3fcd0099c9a8b522770d6b8ec2ef5c7cf522dc3794 ]"
ck "K2s delta1 Kbuild"               "[ \"\$(sha '$KAT/tree/Kbuild')\" = a28e88d74f9265cc2eb44d1ff528d7fcc83660a378a7bdc72feaaf399e31ab25 ]"
ck "K2t the round-tripped tree == the build tree" \
	'[ "$(cd "$KAT/tree" && sha256sum hi5622_scan.c hi5622_scan_logic.c hi5622_scan_logic.h hi5622_vap_set_mac.c hi5622_vap_set_mac.h hi5622_vap_fsm.c hi5622_vap_fsm.h hi5622_chan_txcali.c hi5622_chan_txcali.h hi5622_vap_start_g0.c hi5622_vap_start_g0.h Kbuild h2d_send.c h2d_send_logic.c h2d_send_logic.h | sort)" = "$(cd "$WORK" && sha256sum hi5622_scan.c hi5622_scan_logic.c hi5622_scan_logic.h hi5622_vap_set_mac.c hi5622_vap_set_mac.h hi5622_vap_fsm.c hi5622_vap_fsm.h hi5622_chan_txcali.c hi5622_chan_txcali.h hi5622_vap_start_g0.c hi5622_vap_start_g0.h Kbuild h2d_send.c h2d_send_logic.c h2d_send_logic.h | sort)" ]'

echo "== K3: artifact pins =="
ck "K3a size 407112"  "[ \"\$(stat -c %s '$ART/hi5622_wifi.ko')\" = 407112 ]"
ck "K3b sha256"       "[ \"\$(sha '$ART/hi5622_wifi.ko')\" = e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124 ]"
ck "K3c 75 params"    "[ \"\$(modinfo '$ART/hi5622_wifi.ko' | grep -c '^parm:')\" = 75 ]"
ck "K3d vermagic"     "modinfo -F vermagic '$ART/hi5622_wifi.ko' | grep -q '^6.18.60 SMP mod_unload ARMv7 p2v8'"
ck "K3e depends cfg80211" "modinfo -F depends '$ART/hi5622_wifi.ko' | grep -q cfg80211"
ck "K3f all seven new parameters present" \
	'modinfo "$ART/hi5622_wifi.ko" | grep -q "^parm: *vap_set_mac:" && modinfo "$ART/hi5622_wifi.ko" | grep -q "^parm: *ctx_create_band:" && modinfo "$ART/hi5622_wifi.ko" | grep -q "^parm: *set_mode_event:" && modinfo "$ART/hi5622_wifi.ko" | grep -q "^parm: *vap_state_syn:" && modinfo "$ART/hi5622_wifi.ko" | grep -q "^parm: *vap_start_fsm_mode:" && modinfo "$ART/hi5622_wifi.ko" | grep -q "^parm: *chan_tx_cali:" && modinfo "$ART/hi5622_wifi.ko" | grep -q "^parm: *plan_chan_first:"'

echo "== K4: the parameter set is the base 68 + exactly the two new knobs =="
grep -rho "module_param_named([a-z0-9_]*, [a-z0-9_]*" "$BASE"/*.c | sed 's/.*, //' | sort > "$KAT/parms.base" || true
grep -rho "module_param_named([a-z0-9_]*, [a-z0-9_]*" "$WORK"/*.c | sed 's/.*, //' | sort > "$KAT/parms.new" || true
diff "$KAT/parms.base" "$KAT/parms.new" > "$KAT/parms.diff" || true
ck "K4a base 68 parameters" "[ \"\$(grep -c . '$KAT/parms.base')\" = 68 ]"
ck "K4b combined 75 parameters" "[ \"\$(grep -c . '$KAT/parms.new')\" = 75 ]"
ck "K4c exactly the seven new parameters" \
	'[ "$(grep -c "^> " "$KAT/parms.diff")" = 7 ] && grep -q "^> hi5622_h2d_ctx_band$" "$KAT/parms.diff" && grep -q "^> hi5622_vap_set_mac$" "$KAT/parms.diff" && grep -q "^> hi5622_vap_set_mode$" "$KAT/parms.diff" && grep -q "^> hi5622_vap_state_syn$" "$KAT/parms.diff" && grep -q "^> hi5622_vap_start_fsm_mode$" "$KAT/parms.diff" && grep -q "^> hi5622_chan_tx_cali$" "$KAT/parms.diff" && grep -q "^> hi5622_plan_chan_first$" "$KAT/parms.diff"'
ck "K4d no historic parameter removed or changed" "[ \"\$(grep -c '^< ' '$KAT/parms.diff')\" = 0 ]"

echo "== K5: witness strings inside the artifact =="
strings "$ART/hi5622_wifi.ko" > "$KAT/strings.txt"
ck "K5a the bench line"          'grep -q "vap_set_mac: posted g0 id1 key 0x0000 body" "$KAT/strings.txt"'
ck "K5b the post-read line"      'grep -q "vap_set_mac post: vap=" "$KAT/strings.txt"'
ck "K5c the refusal text"        'grep -q "vap_set_mac REFUSED" "$KAT/strings.txt"'
ck "K5d the plan step name"      'grep -q "^vap_set_mac$" "$KAT/strings.txt"'
ck "K5e the ctx_create_band knob" 'grep -q "ctx_create_band=%u is not 0/1" "$KAT/strings.txt"'
ck "K5f the 2.4 arm classifier"  'grep -q "start_ap band arm evidence" "$KAT/strings.txt"'
ck "K5g the Rung 2/3 bench lines" \
	'grep -q "vap_set_mode: posted g0 id1 key 0x0069 body" "$KAT/strings.txt" && grep -q "vap_state_syn: posted g0 id1 key 0x0073 body" "$KAT/strings.txt"'
ck "K5h the Rung 2/3 post-read + refusal lines" \
	'grep -q "vap_set_mode post: mctx" "$KAT/strings.txt" && grep -q "vap_state_syn post: mctx" "$KAT/strings.txt" && grep -q "vap_set_mode REFUSED" "$KAT/strings.txt" && grep -q "vap_state_syn REFUSED" "$KAT/strings.txt"'
ck "K5i the 0x0065 FSM-mode override line" 'grep -q "survives this VAP start instead of the historic byte 1" "$KAT/strings.txt"'
ck "K5j the turn-3 chan_tx_cali lines" \
	'grep -q "chan_tx_cali: posted g0 id1 key 0x07E8 body" "$KAT/strings.txt" && grep -q "chan_tx_cali post: bandobject=" "$KAT/strings.txt" && grep -q "chan_tx_cali frame (g0 id1 key 0x07E8) not posted" "$KAT/strings.txt"'
ck "K5k the turn-3 plan_chan_first refusal text" 'grep -q "plan_chan_first=%u is not a valid order parameter" "$KAT/strings.txt"'

echo "== K6: device-free gate selftests against the combined sources =="
cc -std=c99 -Wall -Wextra -I"$WORK" \
	"$LANE/tools/vapmacfire_gates_selftest.c" \
	"$WORK/hi5622_vap_set_mac.c" "$WORK/hi5622_vap_fsm.c" \
	"$WORK/hi5622_chan_txcali.c" \
	"$WORK/hi5622_vap_start_g0.c" "$WORK/hi5622_scan_logic.c" \
	-o "$KAT/vapmacfire_gates_selftest" || { echo "FAIL vapmac selftest compile"; fail=$((fail+1)); }
"$KAT/vapmacfire_gates_selftest" > "$KAT/vapmacfire_gates_selftest.txt" || { echo "FAIL vapmac selftest run"; fail=$((fail+1)); }
ck "K6a 177 checks 0 failures (this lane)" 'grep -q "177 checks, 0 failures" "$KAT/vapmacfire_gates_selftest.txt"'
cc -std=c99 -Wall -Wextra -I"$WORK" \
	"$SIB/tools/beaconvar2g_gates_selftest.c" \
	"$WORK/hi5622_vap_start_g0.c" "$WORK/hi5622_band_start.c" \
	"$WORK/h2d_send_logic.c" "$WORK/h2d_frames.c" \
	-o "$KAT/beaconvar2g_gates_selftest" || { echo "FAIL sibling selftest compile"; fail=$((fail+1)); }
"$KAT/beaconvar2g_gates_selftest" > "$KAT/beaconvar2g_gates_selftest.txt" || { echo "FAIL sibling selftest run"; fail=$((fail+1)); }
ck "K6b 76 checks 0 failures (the sibling 2.4 extension + ctx_create_band regression)" \
	'grep -q "76 checks, 0 failures" "$KAT/beaconvar2g_gates_selftest.txt"'

echo "== KAT summary: $pass PASS, $fail FAIL =="
[ "$fail" = 0 ]
