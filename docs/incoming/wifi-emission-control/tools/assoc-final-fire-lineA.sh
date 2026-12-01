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
# ROUND 215: the handler VAP-array fix (1=on default; ported from the association line)
VAP_FIX_AUTO=${VAP_FIX_AUTO:-1}
export KEEPALIVE_MS ALLOW_FRAMES FRAME_GAP_MS VAP_FIX_AUTO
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
echo "== preflight: keepalive_ms=$(modinfo "$MOD" 2>/dev/null | grep -c '^parm: *keepalive_ms:') vap_fix_auto=$(modinfo "$MOD" 2>/dev/null | grep -c '^parm: *vap_fix_auto:') param(s) present" | tee -a "$LOG"
echo "== emission=$EMISSION client=$CLIENT wave=$W keepalive_ms=$KEEPALIVE_MS allow_frames=$ALLOW_FRAMES gap_ms=$FRAME_GAP_MS vap_fix_auto=$VAP_FIX_AUTO" | tee -a "$LOG"
echo "== wait for a fresh cold boot (uptime < 300 s, module not loaded)" | tee -a "$LOG"
FRESH=0
for i in $(seq 1 240); do
  up=$(timeout 6 tools/rsh.sh 'cat /proc/uptime 2>/dev/null | cut -d" " -f1' 2>/dev/null | tr -d '[:space:]')
  upi=${up%%.*}
  mod=$(timeout 6 tools/rsh.sh 'grep -c hi5622_wifi /proc/modules 2>/dev/null' 2>/dev/null | tr -d '[:space:]')
  if [ -n "${upi:-}" ] && [ "${upi:-999}" -lt 300 ] 2>/dev/null && [ "${mod:-1}" = "0" ]; then
    echo "  fresh boot: uptime ${upi}s, module not loaded" | tee -a "$LOG"; FRESH=1; break
  fi
  sleep 5
done
[ "$FRESH" = 1 ] || { echo "  NO FRESH BOOT inside the wait window - aborting (nothing deployed/run)" | tee -a "$LOG"; exit 3; }
echo "== the timestamped scan loop (the emission window capture)" | tee -a "$LOG"
# ROUND 213: the burst-resolution scan loop.  A full scan takes ~2.8 s (8.8 s cadence);
# the filtered ch6 scan takes ~0.33 s, so this loop samples every ~1.5 s and can time the
# emission window to ~1 s instead of ~9 s (the phone hotspot 'slowphone' is co-channel ch6;
# only the cudy-ap-test SSID counts).  SCAN_N/SLEEP_S are overridable for a longer window.
# ROUND 218: with CLIENT=1 the scan phase is deliberately SHORT (the client must be up while
# the AP is still on air; the post-window phase in round 217 proved a long scan phase misses the
# ~57 s window).  A dedicated emission fire (CLIENT=0) keeps the long 120-scan window.
if [ "${CLIENT:-0}" = "1" ]; then SCAN_N=${SCAN_N:-14}; else SCAN_N=${SCAN_N:-120}; fi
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
tools/rscp.sh $EX/etc/hi5622/hostapd-wpa2.conf root@192.168.1.1:/etc/hi5622/hostapd-wpa2.conf >/dev/null 2>&1
tools/rscp.sh $EX/etc/hi5622/hostapd-open.proven.conf root@192.168.1.1:/etc/hi5622/hostapd-open.proven.conf >/dev/null 2>&1
[ -f /tmp/hi5622-uci.txt ] && tools/rscp.sh /tmp/hi5622-uci.txt root@192.168.1.1:/etc/config/hi5622 >/dev/null 2>&1
# ROUND 211: the boot classifier + the read-only devmem reader (CA->PA needs no module attr)
tools/rscp.sh "$PROBE" root@192.168.1.1:/root/beaconvar-2g-probe.sh >/dev/null 2>&1
tools/rscp.sh tftp/bar0read3 root@192.168.1.1:/root/hi5622-bar0read >/dev/null 2>&1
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
timeout 10 tools/rsh.sh 'chmod +x /usr/sbin/hi5622-load /root/hi5622-bar0read /root/beaconvar-2g-probe.sh; ls -l /usr/sbin/hi5622-load /etc/config/hi5622 /etc/hi5622/hostapd-wpa2.conf /root/beaconvar-2g-probe.sh; uci -q get hi5622.ap.enabled; uci -q get hi5622.ap.config' 2>/dev/null | tail -6 | tee -a "$LOG"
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
echo "== run the rung" | tee -a "$LOG"
timeout 380 tools/rsh.sh "RESP_MS=$RESP_MS BVS=$BVS KEEPALIVE_MS=$KEEPALIVE_MS ALLOW_FRAMES=$ALLOW_FRAMES FRAME_GAP_MS=$FRAME_GAP_MS VAP_FIX_AUTO=$VAP_FIX_AUTO sh /root/final-assoc-box.sh ${FW_ARG:-FIRMWARE.PD4.bin} 1 2>&1" > "$W/box-out.log" 2>&1 &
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
  wait $SCANPID 2>/dev/null
  echo "== phase 2: the host WPA2 client (scan loop finished, $(date +%H:%M:%S)) - the AP is still in its window" | tee -a "$LOG"
  printf 'disable_scan_offload=1\nnetwork={\n\tssid="cudy-ap-test"\n\tpsk="test-passphrase-121"\n}\n' > /tmp/wpa2-client.conf
  sudo wpa_supplicant -B -i wlan0 -c /tmp/wpa2-client.conf -f "$W/supplicant.log" -dd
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
wait $BOX 2>/dev/null
echo "== box rung output (tail):" | tee -a "$LOG"
tail -40 "$W/box-out.log" 2>/dev/null | tee -a "$LOG"
# ---------------------------------------------------------------- THE RUN VERDICT
APSTART=$(grep -aoE "AP_START=(OK|FAILED)" "$W/box-out.log" 2>/dev/null | tail -1)
CLASS=$(grep -aoE "=> CLASS [A-Za-z/]+" "$W/box-out.log" 2>/dev/null | sed 's/^=> //' | tail -1)
SIGHT=$(grep -ac "ap_sightings=" "$SCANLOG" 2>/dev/null)
SIGHTMAX=$(sed -n 's/.*ap_sightings=\([0-9]*\).*/\1/p' "$SCANLOG" 2>/dev/null | sort -n | tail -1)
VAPARRAY=$(grep -ao "start_ap vap-array fix: .*" "$W/box-out.log" 2>/dev/null | tail -1 | cut -c1-150)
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
  echo "   KEEPALIVE POSTS: ${KEEPALIVE_POSTS:-?} (param keepalive_ms=${KEEPALIVE_MS}; 0 = baseline)"
  echo "   VAP-ARRAY FIX : ${VAPARRAY:-unread} (VAP_FIX_AUTO=$VAP_FIX_AUTO; the g0-id6 handler lookup)"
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
