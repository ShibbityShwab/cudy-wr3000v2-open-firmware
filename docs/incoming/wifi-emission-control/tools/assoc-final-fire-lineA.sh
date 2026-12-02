#!/bin/bash
# assoc-final-fire-lineA.sh - the LINE A fire wrapper (the emission-era reproduction).
#
# ROUND 211 (2026-12-01 host clock) changes, after the AP-start defect was found:
#  * the rung build/lineA-box.sh now carries the FULL emission-proven 89-param insmod line
#    (vap_start_g0=1 included) and asserts AP_START=OK/FAILED - see the rung's header;
#  * the read-only boot-class classifier (variance lane's beaconvar-2g-probe) is deployed and
#    runs in the rung after the AP start (the stockparity module has no mac_word attr);
#  * the host scan loop is the PRIMARY instrument (EMISSION=1 default) and the host WPA2 client
#    is opt-in (CLIENT=1): a running supplicant cancels the raw `iw scan` loop - the round-230s
#    lesson - and the client test is a separate fire on a confirmed class-C boot;
#  * the wrapper reads the rung's AP_START marker and prints an explicit RUN VALID / RUN INVALID
#    verdict, so a refused AP start can never again be recorded as an emission negative;
#  * evidence goes to a fresh wave dir (the round-210 AP-refused evidence is preserved in
#    build/linux-kbuild/waves/round210-lineA-aprefused/).
#
# The operator cold power-cycles the box while this runs (the fresh-boot wait below); recovery
# card must be READY first (AGENTS.md hard rules: no fire without a human at the bench).
set -u
# HARD RULE GATE: no fire without the recovery door armed.  --arm is idempotent (starts the
# TFTP server on UDP 69 if it is not running); the human at the bench is still required for the
# physical RESET-hold step.  Fail closed before anything is captured/deployed/run.
if ! tools/recovery-card.sh --arm > build/fire-lineA-recovery-card.out 2>&1; then
  echo "== RECOVERY DOOR NOT READY - refusing to fire (nothing staged, nothing run):"
  sed 's/^/   /' build/fire-lineA-recovery-card.out
  exit 4
fi
echo "== recovery door armed: $(grep -aE '^STATUS:' build/fire-lineA-recovery-card.out | tail -1)"
# the firmware's own oam logs reach the read-only UART; capture for the duration of the fire
tools/uart-capture.sh start --label "fire-lineA" --timeout 420 2>/dev/null | tail -1
export ROUTER_HOST=root@192.168.1.1
W=${W:-build/linux-kbuild/waves/round213-sustain-arm-fire}
mkdir -p "$W"; LOG=$W/fire.log; : > "$LOG"
SCANLOG=$W/scan.log; : > "$SCANLOG"
EMISSION=${EMISSION:-1}
CLIENT=${CLIENT:-0}
RESP_MS=${RESP_MS:-0}; BVS=${BVS:-1}; export RESP_MS BVS
# ROUND 213 sustain arm (KEEPALIVE_MS=0 reproduces the round-212 baseline exactly)
KEEPALIVE_MS=${KEEPALIVE_MS:-5000}; ALLOW_FRAMES=${ALLOW_FRAMES:-4096}; FRAME_GAP_MS=${FRAME_GAP_MS:-100}
# ROUND 224: the D2H wake-kick cadence (seconds; 0 = off).  The round-224 fire's client reached
# authentication but the AP's D2H mgmt-RX stream had stopped at exactly 64 nodes (EV-367), so the
# auth request never reached the in-driver ap_mlme.  Non-zero runs the rung's bounded
# ete_intr_ack + hcc_dr_republish kick loop across the window.
D2H_KICK_S=${D2H_KICK_S:-0}
# ROUND 225: the EARLY CLIENT timing (CLIENT_EARLY=1 + CLIENT=1).  The round-224/225 fires showed
# the D2H mgmt-RX stream stops at exactly 64 nodes (~t=52.7 s), so the client's auth request
# (scanned+selected after the 14-scan phase, ~t=52-55) missed it.  With CLIENT_EARLY=1 the raw
# scan loop is skipped and the supplicant starts ~3 s after the rung is launched (the AP is up
# ~1-2 s later), so its scan+auth lands well BEFORE the 64th D2H node on a class-C boot.
CLIENT_EARLY=${CLIENT_EARLY:-0}
# ROUND 228: the AP SME selector (1 = the in-driver ap_mlme, the current path; 0 = hostapd
# handles auth/assoc - CORRECTION 2026-12-02: the earlier association era did NOT deliver the
# client's unicast auth (the R1 record build/evidence-bench-gates/2026-11-29-r1-mgmt.txt: only the
# probe 0x04 was delivered; the 86-B mgmt_tx post is a 26-B DEAUTH; REPORT 69.1's 'auth response'
# was a misread - see lane wifi-emission-control next/trackA/A3-regression.md and EV-433).
AP_MLME=${AP_MLME:-1}
# ROUND 232: the pair-B completion (lane wifi-macrx-admit): 1 = complete the AP slot's pair B
# after a class-C/golden AP start (the decisive unicast-auth experiment).  Needs build/bar0write4
# (ARM, deployed by this wrapper).
PAIRB=${PAIRB:-0}
# ROUND 239: the stock-parity plan selector (stock_parity=1 + vap_two_cycle=0 posts the stock's
# five vendor band-config messages + the forced FSM state; see the rung header).
# ROUND 250: the F2 keepalive frame-shape arm (0=auth resp, 1=probe resp, 2=beacon).
# ROUND 253: 0 = the vendor-parity single set_mac (mode 0, the chain-A branch that writes both
# address pairs itself - the stock's state per lane wifi-macrx-admit).
# ROUND 245: 0 = do not post the driver's 0x02EA mgmt-filter message (the stock's AP-start capture
# had no such message; the firmware's DEFAULT filter may be what delivers the client's auth).
MGMT_FILTER=${MGMT_FILTER:-1}
SET_MAC_TWICE=${SET_MAC_TWICE:-1}
# TRACKA-5 (2026-12-02): the stock identity path - STOCK_SETMAC_ONCE=1 arms exactly ONE
# key-0x0000 set_mac after the VAP create with create-mode 0 (the SMAC chain-A branch), no
# firmware-RAM u8[mctx+0x3E9] write, no second post and no admission-record wait; the module's
# pre-post read-only probe refuses the start on a dirty create-mode/role byte.  It requires
# STOCK_PARITY=1-shaped stock flow: VAP_TWO_CYCLE=0 and SET_MAC_TWICE=0.  0 (default) = the
# accepted line's behaviour byte-for-byte (the insmod line only gains the zero-valued param).
STOCK_SETMAC_ONCE=${STOCK_SETMAC_ONCE:-0}
# 2026-12-02 BENCH INSTRUMENT (default 0 = no write): AUTHGATE=1 clears chip+0x501 bit1 (the CPU0
# auth-attack block gate at CA 0x8F800) right after the AP start, via the musl-static /root/bw4m
# writer, so a received UNICAST auth frame bypasses the auth-specific block to the general mgmt
# delivery path.  Grounding: on the round-259 VALID boot the client's auth reached the block
# (last-auth snapshot SA=client MAC, seq=1) but the T2 census stayed auth30=0 (no host delivery).
# Bench instrument only; the boot init (CA 0x48636) restores 0x02 on the next boot.
AUTHGATE=${AUTHGATE:-0}
KEEPALIVE_SHAPE=${KEEPALIVE_SHAPE:-0}
STOCK_PARITY=${STOCK_PARITY:-0}
VAP_TWO_CYCLE=${VAP_TWO_CYCLE:-1}
# ROUND 215: the handler VAP-array fix (1=on default; ported from the association line)
VAP_FIX_AUTO=${VAP_FIX_AUTO:-1}
export KEEPALIVE_MS ALLOW_FRAMES FRAME_GAP_MS VAP_FIX_AUTO D2H_KICK_S CLIENT_EARLY AP_MLME PAIRB STOCK_PARITY VAP_TWO_CYCLE KEEPALIVE_SHAPE SET_MAC_TWICE MGMT_FILTER STOCK_SETMAC_ONCE AUTHGATE
EX=opensource/docs/incoming/wifi-final-image/build-evidence/work/verify/extract
MOD=/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko   # LINE A (the emission-proven stockparity module)
PROBE=opensource/docs/incoming/wifi-beacon-variance/tools/beaconvar-2g-probe.sh
echo "== proven module: $(sha256sum $MOD | cut -c1-64) $(stat -c %s $MOD) B ($(modinfo $MOD 2>/dev/null | sed -n 's/^parm:[[:space:]]*\([A-Za-z0-9_]*\).*/\1/p' | wc -l) params)" | tee -a "$LOG"
# ROUND 214 preflight: a non-zero KEEPALIVE_MS fire REQUIRES the sustain-arm module (the new
# keepalive_ms param).  Fail closed BEFORE the wait/deploy if a stale module is on disk.
if [ "${KEEPALIVE_MS:-0}" != "0" ] && ! modinfo "$MOD" 2>/dev/null | grep -q '^parm: *keepalive_ms:'; then
  echo "== SUSTAIN PREFLIGHT FAILED: KEEPALIVE_MS=$KEEPALIVE_MS but $MOD has no keepalive_ms param (stale artifact)" | tee -a "$LOG"
  exit 5
fi
if [ "${VAP_FIX_AUTO:-1}" != "0" ] && ! modinfo "$MOD" 2>/dev/null | grep -q '^parm: *vap_fix_auto:'; then
  echo "== VAP-FIX PREFLIGHT FAILED: VAP_FIX_AUTO=$VAP_FIX_AUTO but $MOD has no vap_fix_auto param (stale artifact)" | tee -a "$LOG"
  exit 6
fi
# ROUND 250: a non-zero KEEPALIVE_SHAPE fire REQUIRES the round-250 module (the keepalive_shape
# param); fail closed before the wait/deploy if a stale artifact is on disk.
if [ "${KEEPALIVE_SHAPE:-0}" != "0" ] && ! modinfo "$MOD" 2>/dev/null | grep -q '^parm: *keepalive_shape:'; then
  echo "== SHAPE PREFLIGHT FAILED: KEEPALIVE_SHAPE=$KEEPALIVE_SHAPE but $MOD has no keepalive_shape param (stale artifact)" | tee -a "$LOG"
  exit 9
fi
# TRACKA-5: a non-zero STOCK_SETMAC_ONCE fire REQUIRES the TrackA-5 module (the stock_setmac_once
# param).  Fail closed before the wait/deploy if a stale artifact is on disk.
if [ "${STOCK_SETMAC_ONCE:-0}" != "0" ] && ! modinfo "$MOD" 2>/dev/null | grep -q '^parm: *stock_setmac_once:'; then
  echo "== STOCK_SETMAC_ONCE PREFLIGHT FAILED: STOCK_SETMAC_ONCE=$STOCK_SETMAC_ONCE but $MOD has no stock_setmac_once param (stale artifact)" | tee -a "$LOG"
  exit 10
fi
# 2026-12-02 AUTHGATE: the writer is built here (musl-static; the historic glibc bar0write4
# SIGILLs on the bench kernel) and deployed with the rung.  Fail closed if it cannot be built.
if [ "${AUTHGATE:-0}" != "0" ]; then
  if [ ! -x /tmp/bw4m ]; then
    if bash tools/build-ramwrite4.sh /tmp/bw4m >/dev/null 2>&1; then :; else
      echo "== AUTHGATE PREFLIGHT FAILED: the musl-static writer build failed (tools/build-ramwrite4.sh)" | tee -a "$LOG"; exit 11
    fi
  fi
  echo "== AUTHGATE=1: chip+0x501 bit1 will be cleared after the AP start (bench instrument; /root/bw4m deployed)" | tee -a "$LOG"
fi
echo "== preflight: keepalive_ms=$(modinfo "$MOD" 2>/dev/null | grep -c '^parm: *keepalive_ms:') vap_fix_auto=$(modinfo "$MOD" 2>/dev/null | grep -c '^parm: *vap_fix_auto:') param(s) present" | tee -a "$LOG"
echo "== emission=$EMISSION client=$CLIENT early=$CLIENT_EARLY ap_mlme=$AP_MLME pairb=$PAIRB stock_parity=$STOCK_PARITY vap_two_cycle=$VAP_TWO_CYCLE ka_shape=$KEEPALIVE_SHAPE set_mac_twice=$SET_MAC_TWICE stock_setmac_once=$STOCK_SETMAC_ONCE authgate=$AUTHGATE mgmt_filter=$MGMT_FILTER wave=$W keepalive_ms=$KEEPALIVE_MS allow_frames=$ALLOW_FRAMES gap_ms=$FRAME_GAP_MS vap_fix_auto=$VAP_FIX_AUTO d2h_kick_s=$D2H_KICK_S" | tee -a "$LOG"
echo "== wait for a fresh cold boot (uptime < 300 s, module not loaded)" | tee -a "$LOG"
FRESH=0
# ROUND 249: the fresh-boot wait window length (minutes); the default 20 matches the historic
# behaviour, WAIT_MIN=60 keeps a fire armed for an hour of operator absence.
WAIT_MIN=${WAIT_MIN:-20}
for i in $(seq 1 $((WAIT_MIN * 12))); do
  up=$(timeout 6 tools/rsh.sh 'cat /proc/uptime 2>/dev/null | cut -d" " -f1' 2>/dev/null | tr -d '[:space:]')
  upi=${up%%.*}
  mod=$(timeout 6 tools/rsh.sh 'grep -c hi5622_wifi /proc/modules 2>/dev/null' 2>/dev/null | tr -d '[:space:]')
  if [ -n "${upi:-}" ] && [ "${upi:-999}" -lt 300 ] 2>/dev/null && [ "${mod:-1}" = "0" ]; then
    echo "  fresh boot: uptime ${upi}s, module not loaded" | tee -a "$LOG"; FRESH=1; break
  fi
  sleep 5
done
[ "$FRESH" = 1 ] || { echo "  NO FRESH BOOT inside the wait window - aborting (nothing deployed/run)" | tee -a "$LOG"; exit 3; }
# ROUND 233: the box filesystem preflight.  The round-232 fire's rung deploy silently failed with
# "No space left on device" (the overlay was 100% full from the accumulated firmware variants,
# module backups and scratch binaries) and the box ran a STALE rung - the fire was recorded as a
# pair-B fire but the PAIRB step never existed on the box.  Fail closed instead: require >= 2 MB
# free before any deploy, and verify the deployed rung's hash after the copy (below).
FREE_KB=$(timeout 10 tools/rsh.sh 'df -k /overlay 2>/dev/null | tail -1' 2>/dev/null | tr -dc 0-9 | awk '{print $NF}')
if [ -n "$FREE_KB" ] && [ "$FREE_KB" -lt 2048 ] 2>/dev/null; then
  echo "== BOX FS TOO FULL: /overlay has ${FREE_KB} KB free (< 2 MB) - clean it before the fire (nothing deployed/run)" | tee -a "$LOG"
  exit 8
fi
echo "  box /overlay free: ${FREE_KB:-?} KB"
echo "== the timestamped scan loop (the emission window capture)" | tee -a "$LOG"
# ROUND 213: the burst-resolution scan loop.  A full scan takes ~2.8 s (8.8 s cadence);
# the filtered ch6 scan takes ~0.33 s, so this loop samples every ~1.5 s and can time the
# emission window to ~1 s instead of ~9 s (the phone hotspot 'slowphone' is co-channel ch6;
# only the cudy-ap-test SSID counts).  SCAN_N/SLEEP_S are overridable for a longer window.
# ROUND 218: with CLIENT=1 the scan phase is deliberately SHORT (the client must be up while
# the AP is still on air; the post-window phase in round 217 proved a long scan phase misses the
# ~57 s window).  A dedicated emission fire (CLIENT=0) keeps the long 120-scan window.
if [ "${CLIENT:-0}" = "1" ]; then SCAN_N=${SCAN_N:-14}; else SCAN_N=${SCAN_N:-120}; fi
# ROUND 225: the early client takes wlan0 immediately - no raw scan loop to conflict with it.
if [ "${CLIENT_EARLY:-0}" = "1" ] && [ "${CLIENT:-0}" = "1" ]; then SCAN_N=0; fi
SLEEP_S=${SLEEP_S:-1.2}
( for i in $(seq 1 "$SCAN_N"); do
    out=$(sudo -n iw dev wlan0 scan freq 2437 2>/dev/null)
    [ -n "$out" ] || out=$(sudo -n iw dev wlan0 scan 2>/dev/null)
    n=$(printf '%s\n' "$out" | grep -acE "SSID: cudy-ap-test|SSID: bench-ap")
    rssi=$(printf '%s\n' "$out" | grep -A1 "SSID: cudy-ap-test" | grep -aoE "signal: [-0-9.]+ dBm" | head -1)
    nall=$(printf '%s\n' "$out" | grep -ac "SSID:")
    echo "== scan $i $(date +%s) ap_sightings=$n ${rssi:-signal: none} total_bss=$nall" >> "$SCANLOG"
    printf '%s\n' "$out" | grep -aE "SSID: cudy-ap-test|SSID: bench-ap" -B2 -A3 >> "$SCANLOG"
    sleep "$SLEEP_S"
  done ) &
SCANPID=$!
echo "  scan loop pid $SCANPID, log $SCANLOG" | tee -a "$LOG"
echo "== deploy: module + loader + uci + WPA2 fixture + classifier probe/reader" | tee -a "$LOG"
tools/rscp.sh "$MOD" root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko >/dev/null 2>&1
# ROUND 204: the PD13R firmware (the emission-era image); FW_ARG overrides
tools/rscp.sh /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin >/dev/null 2>&1
tools/rscp.sh $EX/usr/sbin/hi5622-load root@192.168.1.1:/usr/sbin/hi5622-load >/dev/null 2>&1
# ROUND 239: the stock-parity plan needs the stock's HT20 chandef; the vendor fixture is NOHT
# (no ieee80211n/ht_capab) and start_ap would refuse -EOPNOTSUPP before any frame.  Deploy the
# lane's HT20 research variant for a STOCK_PARITY=1 fire.
HAPD_CONF="$EX/etc/hi5622/hostapd-wpa2.conf"
if [ "${STOCK_PARITY:-0}" != "0" ]; then HAPD_CONF=build/hostapd-fixtures/hostapd-wpa2-ht20.conf; fi
tools/rscp.sh "$HAPD_CONF" root@192.168.1.1:/etc/hi5622/hostapd-wpa2.conf >/dev/null 2>&1
tools/rscp.sh $EX/etc/hi5622/hostapd-open.proven.conf root@192.168.1.1:/etc/hi5622/hostapd-open.proven.conf >/dev/null 2>&1
[ -f /tmp/hi5622-uci.txt ] && tools/rscp.sh /tmp/hi5622-uci.txt root@192.168.1.1:/etc/config/hi5622 >/dev/null 2>&1
# ROUND 211: the boot classifier + the read-only devmem reader (CA->PA needs no module attr)
tools/rscp.sh "$PROBE" root@192.168.1.1:/root/beaconvar-2g-probe.sh >/dev/null 2>&1
tools/rscp.sh build/bar0write4 root@192.168.1.1:/root/bar0write4 >/dev/null 2>&1
tools/rscp.sh tftp/bar0read3 root@192.168.1.1:/root/hi5622-bar0read >/dev/null 2>&1
[ "${AUTHGATE:-0}" != "0" ] && tools/rscp.sh /tmp/bw4m root@192.168.1.1:/root/bw4m >/dev/null 2>&1
# deploy the per-unit RF cali files (round 77; kept for completeness - the stockparity module
# has no cali_send attr, the rung reports CALI=1 and the emission-era line never needed it)
timeout 20 tools/rsh.sh 'mkdir -p /usr/local/factory' >/dev/null 2>&1
tools/rscp.sh build/stock-cali/wifi_cali_data.kv root@192.168.1.1:/usr/local/factory/wifi_cali_data.kv >/dev/null 2>&1
tools/rscp.sh build/stock-cali/wifi_cali_data.kv root@192.168.1.1:/lib/firmware/wifi_cali_data.kv >/dev/null 2>&1
tools/rscp.sh build/stock-cali/wifi_cali_data_2g.kv root@192.168.1.1:/lib/firmware/wifi_cali_data_2g.kv >/dev/null 2>&1
tools/rscp.sh build/stock-cali/wifi_cali_data_2g.kv root@192.168.1.1:/usr/local/factory/wifi_cali_data_2g.kv >/dev/null 2>&1
echo "  cali files deployed: $(timeout 10 tools/rsh.sh 'ls /usr/local/factory/*.kv 2>/dev/null | wc -l' 2>/dev/null)" | tee -a "$LOG"
tools/rscp.sh build/lineA-box.sh root@192.168.1.1:/root/final-assoc-box.sh >/dev/null 2>&1
echo "  box module: $(timeout 10 tools/rsh.sh 'sha256sum /lib/modules/6.18.60/hi5622_wifi.ko' 2>/dev/null | cut -c1-64)" | tee -a "$LOG"
timeout 10 tools/rsh.sh 'chmod +x /usr/sbin/hi5622-load /root/hi5622-bar0read /root/bar0write4 /root/beaconvar-2g-probe.sh; ls -l /usr/sbin/hi5622-load /etc/config/hi5622 /etc/hi5622/hostapd-wpa2.conf /root/beaconvar-2g-probe.sh; uci -q get hi5622.ap.enabled; uci -q get hi5622.ap.config' 2>/dev/null | tail -6 | tee -a "$LOG"
# ROUND 233: the deployed-rung hash gate (the round-232 stale-rung failure).  If the box's copy
# differs from what this wrapper built, abort BEFORE the rung runs (nothing staged).
RUNG_SHA=$(sha256sum build/lineA-box.sh | cut -d' ' -f1)
BOX_SHA=$(timeout 15 tools/rsh.sh 'sha256sum /root/final-assoc-box.sh 2>/dev/null' 2>/dev/null | cut -d' ' -f1)
if [ "$RUNG_SHA" != "$BOX_SHA" ]; then
  echo "== DEPLOY GATE FAILED: the box's rung hash ($BOX_SHA) != the built rung ($RUNG_SHA) - stale/dropped deploy; aborting (nothing run)" | tee -a "$LOG"
  exit 7
fi
echo "  rung deploy verified: $RUNG_SHA" | tee -a "$LOG"
# the observer interface: release wlan0 from NetworkManager for the whole fire so neither the
# raw scan loop nor the standalone client supplicant is preempted (restored at the end)
sudo nmcli dev set wlan0 managed no 2>/dev/null
sudo systemctl mask --runtime wpa_supplicant 2>/dev/null
sudo pkill -f "[w]pa_supplicant" 2>/dev/null
sudo iw dev wlan0 disconnect 2>/dev/null
sudo ip link set wlan0 down 2>/dev/null
sudo iw dev wlan0 set type managed 2>/dev/null
sudo ip link set wlan0 up
sleep 2
# ROUND 226 timing: with CLIENT_EARLY=1 the supplicant is PRE-STARTED here (before the rung),
# so its ~10 s init finishes as the AP comes up: its first scan+auth then lands ~t=56-59 (box
# time) - before the 64-node D2H stall (~t=65).  The round-224/225/226 fires started the
# supplicant AFTER the rung and its auth arrived at the stall instead.
if [ "${CLIENT_EARLY:-0}" = "1" ] && [ "${CLIENT:-0}" = "1" ]; then
  # ROUND 244: PIN the client's BSSID.  The client's scans see TWO beacons for the SSID - the
  # real one (02:00:68:69:35:01) AND a PHANTOM with BSSID 00:00:00:00:00:00 (the firmware's beacon
  # template with a zeroed BSSID field); wpa_supplicant sometimes selects the phantom and
  # authenticates into the void (the observed failure).  Pinning the bssid makes the selection
  # deterministic: the auth always goes to the real BSSID.
  CLIENT_BSSID=${CLIENT_BSSID:-02:00:68:69:35:01}
  printf 'ctrl_interface=/var/run/wpa_supplicant\ndisable_scan_offload=1\np2p_disabled=1\nnetwork={\n\tssid="cudy-ap-test"\n\tbssid=%s\n\tpsk="test-passphrase-121"\n}\n' "$CLIENT_BSSID" > /tmp/wpa2-client.conf
  sudo wpa_supplicant -B -i wlan0 -c /tmp/wpa2-client.conf -f "$W/supplicant.log" -dd
  echo "== phase 2 PRE: the host WPA2 client started BEFORE the rung ($(date +%H:%M:%S)) - its first scan finds the AP as it comes up" | tee -a "$LOG"
fi
echo "== run the rung" | tee -a "$LOG"
timeout 380 tools/rsh.sh "RESP_MS=$RESP_MS BVS=$BVS KEEPALIVE_MS=$KEEPALIVE_MS ALLOW_FRAMES=$ALLOW_FRAMES FRAME_GAP_MS=$FRAME_GAP_MS VAP_FIX_AUTO=$VAP_FIX_AUTO D2H_KICK_S=$D2H_KICK_S AP_MLME=$AP_MLME PAIRB=$PAIRB STOCK_PARITY=$STOCK_PARITY VAP_TWO_CYCLE=$VAP_TWO_CYCLE KEEPALIVE_SHAPE=$KEEPALIVE_SHAPE SET_MAC_TWICE=$SET_MAC_TWICE STOCK_SETMAC_ONCE=$STOCK_SETMAC_ONCE AUTHGATE=$AUTHGATE MGMT_FILTER=$MGMT_FILTER sh /root/final-assoc-box.sh ${FW_ARG:-FIRMWARE.PD4.bin} 1 2>&1" > "$W/box-out.log" 2>&1 &
BOX=$!
# ---------------------------------------------------------------- phase 2: the client
# ROUND 218 timing fix: the round-217 fire showed the emission window is ~57 s, and the old
# design started the client only after `wait $BOX` (the rung's ~150 s command) - i.e. after the
# air had stopped.  With CLIENT=1 the scan phase is bounded (SCAN_N=14) and the client phase now
# starts as soon as the scan loop ends, so the supplicant is up DURING the emission window.
CLIENT_RESULT='not-run'
CLIENT_EVENTS=''
CLIENT_SCANS=''
if [ "$CLIENT" = "1" ]; then
  if [ "${CLIENT_EARLY:-0}" = "1" ]; then
    echo "== phase 2 EARLY: polling the pre-started client ($(date +%H:%M:%S)) - the pre-start aimed the auth before the D2H 64-node stall" | tee -a "$LOG"
    # ROUND 230: the zero-BSSID early-scan race fix.  The pre-started client's first scan can
    # answer from the pre-start VAP state (BSSID 00:00:00:00:00:00) before the AP's VAP MAC is
    # programmed, and the supplicant then locks onto that bogus BSS.  Wait for the box's
    # "start_ap committed" line, then force a rescan + reassociate so the client only ever
    # selects the post-set_mac AP (the correct BSSID).
    APUP=0
    for i in $(seq 1 18); do
      if [ "$(timeout 5 tools/rsh.sh 'dmesg | grep -ac "start_ap committed"' 2>/dev/null | tr -dc 0-9)" -ge 1 ] 2>/dev/null; then APUP=1; break; fi
      sleep 1
    done
    echo "  client rescan: AP-committed=$APUP at $(date +%H:%M:%S)" | tee -a "$LOG"
    for k in 1 2 3; do
      sudo wpa_cli -i wlan0 scan >/dev/null 2>&1
      sleep 2
      sudo wpa_cli -i wlan0 reassociate >/dev/null 2>&1
      sleep 3
    done
  else
    wait $SCANPID 2>/dev/null
    echo "== phase 2: the host WPA2 client (scan loop finished, $(date +%H:%M:%S)) - the AP is still in its window" | tee -a "$LOG"
  fi
  if [ "${CLIENT_EARLY:-0}" != "1" ]; then
    printf 'disable_scan_offload=1\nnetwork={\n\tssid="cudy-ap-test"\n\tpsk="test-passphrase-121"\n}\n' > /tmp/wpa2-client.conf
    sudo wpa_supplicant -B -i wlan0 -c /tmp/wpa2-client.conf -f "$W/supplicant.log" -dd
  else
    echo "   (the supplicant was pre-started before the rung)" | tee -a "$LOG"
  fi
  sleep 2
  CLIENT_RESULT='no-assoc'
  for i in $(seq 1 60); do
    link=$(sudo iw dev wlan0 link 2>/dev/null | tr '\n' ' ')
    echo "$(date +%H:%M:%S) poll$i: $link" >> "$W/client.log"
    case "$link" in *"SSID: cudy-ap-test"*) CLIENT_RESULT="ASSOCIATED at poll$i"; echo "CLIENT ASSOCIATED TO cudy-ap-test at poll$i" >> "$W/client.log"; break;; esac
    sleep 2
  done
  echo "   client: $CLIENT_RESULT" | tee -a "$LOG"
  # ROUND 221 fix: wpa_supplicant runs as root and creates the log 0600 -> the extraction below
  # (as the normal user) silently saw nothing (the round-221 class-A fire). Make it readable first.
  sudo chmod 644 "$W/supplicant.log" 2>/dev/null
  # ROUND 218: extract the association evidence from the supplicant debug log (the poll loop only
  # reports the final link state; the supplicant log carries the auth/assoc/4-way timeline).
  CLIENT_EVENTS=$(grep -aE "CTRL-EVENT-CONNECTED|CTRL-EVENT-DISCONNECTED|Trying to associate|Associated with|4-Way Handshake|Authentication|Associating" "$W/supplicant.log" 2>/dev/null | tail -8 | tr '\n' ' ' | cut -c1-500)
  CLIENT_SCANS=$(grep -aoE "Received scan results \([0-9]+ BSSes\)" "$W/supplicant.log" 2>/dev/null | tail -1)
  {
    echo "== client events (supplicant log, last 8):"
    printf '%s\n' "$CLIENT_EVENTS"
    echo "== client scans: ${CLIENT_SCANS:-none}"
  } >> "$LOG" 2>/dev/null
fi
# ROUND 255: THE D2H OAM-LOG DIAGNOSTIC.  The firmware's own log output is the D2H type
# g4 id0 "oam dev log" (the driver's catalogue); its CRX builder drops mgmt frames with the log
# ids 0x49F (the forward flag clear), 0xA4E (no RX ctx) and 0x497 - the exact place the client's
# unicast auth would be dropped.  Pump the D2H ring once (rd_poll = a driver-side decode, no
# device write) and dump the decode log (rd_decode): the oam-log frames' payloads carry the
# firmware's log text (ascii field).
timeout 30 tools/rsh.sh 'P=/sys/bus/pci/devices/0000:00:00.0; echo 1 > $P/rd_poll 2>/dev/null; sleep 3; cat $P/rd_decode 2>/dev/null' > "$W/client-d2h-decode.txt" 2>&1
D2H_OAM=$(grep -ac 'g=4 id=0' "$W/client-d2h-decode.txt" 2>/dev/null)
D2H_OAM_PAYLOADS=$(grep -a 'g=4 id=0' "$W/client-d2h-decode.txt" 2>/dev/null | grep -ao 'ascii="[^"]*"' | head -6 | tr '
' ' ' | cut -c1-400)
echo "   d2h oam-log: ${D2H_OAM:-0} frame(s); payloads: ${D2H_OAM_PAYLOADS:-none}" | tee -a "$LOG"
wait $BOX 2>/dev/null
echo "== box rung output (tail):" | tee -a "$LOG"
tail -40 "$W/box-out.log" 2>/dev/null | tee -a "$LOG"
# ---------------------------------------------------------------- THE RUN VERDICT
APSTART=$(grep -aoE "AP_START=(OK|FAILED)" "$W/box-out.log" 2>/dev/null | tail -1)
CLASS=$(grep -aoE "=> CLASS [A-Za-z/]+" "$W/box-out.log" 2>/dev/null | sed 's/^=> //' | tail -1)
SIGHT=$(grep -ac "ap_sightings=" "$SCANLOG" 2>/dev/null)
SIGHTMAX=$(sed -n 's/.*ap_sightings=\([0-9]*\).*/\1/p' "$SCANLOG" 2>/dev/null | sort -n | tail -1)
VAPARRAY=$(grep -ao "start_ap vap-array fix: .*" "$W/box-out.log" 2>/dev/null | tail -1 | cut -c1-150)
# TRACKA-5: the stock identity rung's dmesg evidence (the rung prints the probe + the one post).
STOCK_ONCE=$(grep -a "stock_setmac_once" "$W/box-out.log" 2>/dev/null | tail -4 | tr '\n' ' ' | cut -c1-600)
TOTALSCANS=$(grep -ac "== scan" "$SCANLOG" 2>/dev/null)
SIGHTFIRST=$(grep -a "ap_sightings=[1-9]" "$SCANLOG" 2>/dev/null | head -1 | sed 's/^== scan \([0-9]*\) \([0-9]*\).*/scan\1@\2/')
SIGHTLAST=$(grep -a "ap_sightings=[1-9]" "$SCANLOG" 2>/dev/null | tail -1 | sed 's/^== scan \([0-9]*\) \([0-9]*\).*/scan\1@\2/')
# the keepalive witness: the full post count is read from the box after the run (the rung's own
# witness only covers its first ~90 s; the module keeps posting while hostapd is up)
KEEPALIVE_POSTS=$(timeout 15 tools/rsh.sh "dmesg | grep -ac \"frame post 'keepalive'\"" 2>/dev/null | tr -d '[:space:]')
[ -n "${KEEPALIVE_POSTS:-}" ] || KEEPALIVE_POSTS='?'
{
  echo "== keepalive post lines (box dmesg, last 3):"
  timeout 15 tools/rsh.sh "dmesg | grep -a \"frame post 'keepalive'\" | tail -3" 2>/dev/null | tee -a "$LOG"
} >> "$W/fire.log" 2>/dev/null
{
  echo "== RUN VERDICT:"
  echo "   AP_START      : ${APSTART:-MISSING}"
  echo "   BOOT CLASS    : ${CLASS:-UNCLASSIFIED}"
  echo "   SCANS RUN     : ${TOTALSCANS:-0}/${SCAN_N}"
  echo "   AP SIGHTINGS  : max ${SIGHTMAX:-0} per scan"
  echo "   SIGHT WINDOW  : first ${SIGHTFIRST:--} last ${SIGHTLAST:--} (round-212 baseline: the burst died at ~11 s)"
  echo "   KEEPALIVE POSTS: ${KEEPALIVE_POSTS:-?} (param keepalive_ms=${KEEPALIVE_MS}; 0 = baseline)
   P8 PRODUCER   : $(grep -a "P8_START=\|P8_END=" "$W/box-out.log" 2>/dev/null | tr "\n" " " | sed "s/  */ /g")  (the MAC receive producer; moves across the client auth iff the MAC accepted it)"
  echo "   VAP-ARRAY FIX : ${VAPARRAY:-unread} (VAP_FIX_AUTO=$VAP_FIX_AUTO; the g0-id6 handler lookup)"
  if [ "${STOCK_SETMAC_ONCE:-0}" != "0" ]; then
    echo "   STOCK_ONCE    : ${STOCK_ONCE:-none}"
    if printf '%s' "${STOCK_ONCE:-}" | grep -q "posted the stock's ONE"; then
      echo "   STOCK_ONCE GATE: POSTED ONCE (the stock identity path ran; PASS also needs hostapd authenticated, mgmt RX delivered subtype 0x0b, readback gate3e9=0, one chain-A pair, no admission record)"
    elif printf '%s' "${STOCK_ONCE:-}" | grep -q "REFUSED"; then
      echo "   STOCK_ONCE GATE: REFUSED (invalid flow or dirty pre-post probe - this run does NOT test the stock path)"
    else
      echo "   STOCK_ONCE GATE: NOT OBSERVED (check the rung dmesg for the probe/post lines)"
    fi
  fi
  if [ "$CLIENT" = "1" ]; then
    echo "   CLIENT        : ${CLIENT_RESULT:-not-run}"
    echo "   CLIENT SCANS  : ${CLIENT_SCANS:-none}"
    echo "   CLIENT EVENTS : ${CLIENT_EVENTS:-none}"
  fi
  if [ "${APSTART:-}" = "AP_START=OK" ]; then
    if [ "${SIGHTMAX:-0}" -gt 0 ] 2>/dev/null; then
      echo "   RESULT        : VALID RUN - AP EXISTS AND IS ON AIR (max ${SIGHTMAX} sightings/scan)"
    else
      echo "   RESULT        : VALID RUN - AP EXISTS, ZERO SIGHTINGS = a REAL emission negative"
    fi
  else
    echo "   RESULT        : RUN INVALID - the AP did not start; do NOT record this as a negative"
  fi
} | tee -a "$LOG"
sudo pkill -f "[w]pa_supplicant .*wpa2-client" 2>/dev/null
sudo systemctl unmask --runtime wpa_supplicant 2>/dev/null; sudo systemctl start wpa_supplicant 2>/dev/null
sudo nmcli dev set wlan0 managed yes >/dev/null 2>&1
echo "== done"
