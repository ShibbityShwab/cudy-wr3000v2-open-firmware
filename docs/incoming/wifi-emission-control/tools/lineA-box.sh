#!/bin/sh
# lineA-box.sh - LINE A: the emission-era reproduction rung.  Runs ON THE BOX on a fresh boot.
#
# ROUND 211 FIX (2026-12-01 host clock).  Rounds 183-210 shipped this rung with a reduced insmod
# parameter set that set vap_two_cycle=1 but OMITTED vap_start_g0=1.  The deployed stockparity
# module's two-cycle validator (hi5622_bind_cycle_check: vap_two_cycle=1 requires beacon_static=1
# AND vap_start_g0=1, else -EINVAL) therefore REFUSED every start_ap:
#   cfg80211: start_ap REFUSED - vap_two_cycle=1 is not a valid two-cycle parameter ...
#   (needs beacon_static=1 and vap_start_g0=1); no frame sent
# so hostapd failed ("Failed to set beacon parameters", rc=1, AP-DISABLED), NO AP ever existed,
# and the A/B's "the complete emission-era configuration is silent on both firmware images"
# result was a FALSE NEGATIVE (a config with no AP cannot emit).  Evidence + the live
# reproduction: build/linux-kbuild/waves/round210-lineA-aprefused/, lane
# wifi-emission-control REPORT.md section 235.
#
# THE FIX: the insmod line below is now the FULL emission-proven 89-param line (the line in
# build/apmlme-box.sh that produced the rounds 63-65 / round-89 on-air proof), which includes
# vap_start_g0=1 and band_start=1.  All 67 names exist on the stockparity module (verified with
# modinfo; the 22 unset stockparity params keep their emission-era defaults).  The rung also
# asserts the AP start and prints AP_START=OK/FAILED so a no-AP run can never again be recorded
# as "silent", and it records the boot class with the read-only devmem classifier (the
# stockparity module has no mac_word attr; CA->PA for the region-3 IO block is +0x3B8000).
P=/sys/bus/pci/devices/0000:00:00.0
MOD=/lib/modules/6.18.60/hi5622_wifi.ko
FW=${1:-FIRMWARE.PD4.bin}
READER=${BAR0_READER:-/root/bar0read3}
# ROUND 213 sustain arm (the round-211/212 rung kept these at their stock-parity values):
#   KEEPALIVE_MS : driver TX keep-alive interval (0 = off = the round-212 baseline; the
#                  sustain arm uses 5000 - the firmware's MAC-start/arm supervisor is
#                  TX-event driven, so a benign mgmt frame every 5 s should keep the burst alive)
#   ALLOW_FRAMES : the frame_post budget (round-212 used 64; the keepalive needs headroom)
KA_MS=${KEEPALIVE_MS:-0}
ALLOW=${ALLOW_FRAMES:-4096}
GAP=${FRAME_GAP_MS:-100}
# ROUND 215: the g0-id6 handler VAP-array fix (the association line's hardware-verified fix,
# ported): without it the in-driver auth/assoc responses and the keepalive frames are dropped by
# the handler's NULL id-0 entry.  1 = on (default), 0 = off (the pre-round-215 behavior).
VAP_FIX=${VAP_FIX_AUTO:-1}

modprobe cfg80211 2>/dev/null
AP_MLME=${AP_MLME:-1}   # ROUND 228: 1 = the in-driver ap_mlme SME (current); 0 = hostapd handles auth/assoc.
# CORRECTION 2026-12-02: the earlier association era did NOT deliver the client's unicast auth (R1 record;
# the 86-B mgmt_tx post is a 26-B deauth) - see next/trackA/A3-regression.md.
# ROUND 239: the STOCK-PARITY plan (lane wifi-stock-parity, RUNG S1): stock_parity=1 posts the
# stock's own AP-setup order - the five vendor band-config messages (0x01CF mib_by_bw / 0x03E4
# chan_follow / 0x000B uapsd / 0x0052 set_freq / 0x003C sync), the forced 0x0073 {3} FSM state
# + the key-0x0124 re-post + key-0x015D, and the real-width threading - the stock's ONLY known
# remaining host-side difference from our rung.  The plan's fail-closed gate REFUSES with
# vap_two_cycle=1, so a stock-parity fire sets VAP_TWO_CYCLE=0 (the 20 MHz HT20 fixture already
# satisfies the chandef requirement).
STOCK_PARITY=${STOCK_PARITY:-0}
VAP_TWO_CYCLE=${VAP_TWO_CYCLE:-1}
MGMT_FILTER=${MGMT_FILTER:-1}   # ROUND 245: 0 = do not post the 0x02EA filter (the stock's capture had no such message -> test the firmware's default filter)
SET_MAC_TWICE=${SET_MAC_TWICE:-1}   # ROUND 253: 0 = the vendor-parity single set_mac (mode 0, the chain-A branch)
# TRACKA-5 (2026-12-02): the stock identity path - exactly ONE key-0x0000 set_mac after the VAP
# create, create-mode 0 (the SMAC chain-A branch), no firmware-RAM u8[mctx+0x3E9] write, no second
# post, no admission-record wait.  The module requires STOCK_PARITY-shaped flow (VAP_TWO_CYCLE=0,
# SET_MAC_TWICE=0); its read-only pre-post probe refuses the start when the create-mode/role byte
# is dirty.  0 (default) = the accepted line's behaviour (the insmod line only gains param 0).
STOCK_SETMAC_ONCE=${STOCK_SETMAC_ONCE:-0}
KA_SHAPE=${KEEPALIVE_SHAPE:-0}   # ROUND 250: 0=auth resp (historic), 1=probe resp, 2=beacon
insmod "$MOD" fw_path=hi_wifi/$FW wifi_block_path=hi_wifi/wifi_block.bin allow_frames=$ALLOW frame_gap_ms=$GAP keepalive_ms=$KA_MS keepalive_shape=$KA_SHAPE vap_fix_auto=$VAP_FIX h2d_send_budget=10 vap_start_first=1 vap_start_mode=1 vap_start_module=0 vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=1 mgmt_tx=1 mgmt_rx=1 rx_parse=2 mgmt_filter=$MGMT_FILTER sta_ops=1 eapol_rx=1 sta_user_del=0 data_tx=1 data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 vap_add_body6=0 vap_wait_valid=0 set_mac_twice=$SET_MAC_TWICE rx_chan_check=0 state4_post_start=0 ap_mlme=$AP_MLME ap_mlme_user_cfg=0 ap_mlme_verbose=1 vap_two_cycle=$VAP_TWO_CYCLE stock_parity=$STOCK_PARITY stock_setmac_once=$STOCK_SETMAC_ONCE 2>&1
echo H2=$?
# ROUND 211: the param proof.  vap_start_g0=0 here is the round-210 defect; it must read 1.
for p in vap_two_cycle beacon_static vap_start_g0 band_start keepalive_ms vap_fix_auto allow_frames stock_setmac_once; do
  printf "  param %s=" $p; cat /sys/module/hi5622_wifi/parameters/$p 2>/dev/null; echo
done
# LINE A lever order (rounds 194-201): D2 before the ladder; the wheel AFTER the prepare
# (windows_programmed must be true), on the 0000 function (the probe's ctx/bar0 live there).
echo 1 > $P/mode_words 2>/dev/null; echo "D2=$?"
echo 1 > $P/prepare; echo 1 > $P/upload; echo 1 > $P/verify; echo 1 > $P/seed
echo 1 > $P/wheel_arm 2>/dev/null; echo "F2c=$?"
echo "== wheel rc:"; dmesg | grep -iE "wheel_arm.*refused|wheel_arm.*F2c" | tail -2
echo 1 > $P/hcc_arm; echo 1 > $P/hcc_loop; echo 0x5A5A > $P/release
sleep 3
echo "status: $(cat $P/status 2>/dev/null | head -1)"
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
echo "wiphys: $(ls /sys/class/ieee80211/ 2>/dev/null | tr '\n' ' ')"
# the C2 pair: interface add BEFORE the ctx create, then txq_sync72 (the proven order)
iw reg set US 2>/dev/null
iw phy phy0 interface add wlan0 type __ap 2>&1; echo "ifadd=$?"
echo 1 > $P/h2d_ctx_create; echo "C2=$? $(cat $P/h2d_status 2>/dev/null | head -1)"
echo 1 > $P/h2d_txq_sync72; echo "TXQ=$?"
# the per-unit RF calibration (round 77 path; the stockparity module has no cali_send attr -
# the attr failure is reported, not hidden, and the emission-era line never needed it)
echo 1 > $P/cali_send 2>/dev/null; echo "CALI=$?"
ip link set wlan0 up
# the complete-config DP phase (round 188): the minimal phase opener, no RX/TXQ block
echo 1 > $P/dp_probe 2>/dev/null; echo "DP_PROBE=$?"
echo 1 > $P/dp_setup 2>/dev/null; echo "DP_SETUP=$?"
echo 1 > $P/dp_mac_tail_init 2>/dev/null; echo "MAC_TAIL=$?"
# ROUND 235: the RX-drain write gate needs dp_setup + dp_txq_sync in the same load (the
# round-236 fire's dp_rx_drain was refused: "gate 'phase_or_ctx_or_txq_gate'").  dp_txq_sync
# publishes the DP TXQ table (the gate's other half); it is independent of h2d_txq_sync72.
echo 1 > $P/dp_txq_sync 2>/dev/null; echo "DP_TXQ_SYNC=$?"
echo "== rings before AP:"; cat $P/dp_rings 2>/dev/null | grep -iE "host rings" | head -1
# THE AP START.  hostapd's rc is the definitive evidence: a refused start_ap makes it fail
# (round 210: rc=1, "Failed to set beacon parameters") and the driver logs a start_ap REFUSED /
# sequence-aborted line instead of the vendor-order-complete line.
/usr/sbin/hostapd -B -t -P /var/run/hi5622-hostapd.pid /etc/hi5622/hostapd-wpa2.conf 2>&1; HAPD=$?
echo "hostapd=$HAPD"
# 2026-12-02 BENCH INSTRUMENT (AUTHGATE=1; default 0 = no write): clear chip+0x501 bit1, the gate
# of the CPU0 auth-attack block (0x8F77C/0x8F874).  On the round-259 VALID boot the client's
# unicast auth entered that block (last-auth snapshot SA=client MAC, seq=1) but was not delivered
# (T2 id13 auth30=0); with bit1=0 the frame bypasses the block to the general mgmt delivery path.
# One u32 RMW at host phys 0x40829328 (CPU CA 0x171328) with the musl-static /root/bw4m writer;
# readback-verified; the boot init (CA 0x48636) restores 0x02 on the next boot.
if [ "${AUTHGATE:-0}" -gt 0 ] 2>/dev/null; then
  AG_W=$($READER 0x40829328 2>/dev/null)
  case "$AG_W" in
    0x*)
      AG_NEW=$(printf '0x%08x' $(( (AG_W & 0xFFFFFDFF) )) 2>/dev/null)
      if [ -x /root/bw4m ]; then
        echo "AUTHGATE: before=$AG_W -> writing $AG_NEW (clear chip+0x501 bit1)"
        /root/bw4m 0x40829328 "$AG_NEW"; echo "AUTHGATE: write_rc=$?"
        echo "AUTHGATE: after=$($READER 0x40829328) (byte+0x501 bit1 expect 0 = auth block bypassed)"
      else
        echo "AUTHGATE=SKIP (no /root/bw4m writer on the box)"
      fi;;
    *) echo "AUTHGATE=SKIP (gate read failed: '$AG_W')";;
  esac
fi
sleep 2
echo "== AP start evidence:"
dmesg | grep -aE "start_ap|AP-ENABLED|provider gate|ap_vap_start|two-cycle|stock_setmac_once" | tail -14
# TRACKA-5: the stock identity rung's own evidence block (read-only dmesg snapshot): the two probe
# lines (entry + pre-post) and the one-post line, or the fail-closed refusal.
echo "== stock_setmac_once evidence (param=$(cat /sys/module/hi5622_wifi/parameters/stock_setmac_once 2>/dev/null)):"
dmesg | grep -a "stock_setmac_once" | tail -6
if [ "$STOCK_SETMAC_ONCE" != "0" ]; then
  # READ-ONLY admission-record readback: the MAC admission table at CA 0x01067260
  # (host phys 0x4023F260, 12-B records) and its 16-B allocator bitmap at CA 0x001ADA40
  # (host phys 0x40865A40).  The stock ONE-post chain-A path must leave BOTH at zero:
  # any non-zero row here means the set_mac took the admission-record branch.
  echo "== stock_setmac_once admission readback (READ-ONLY devmem; expect bitmap=0 and table rows 0 = NO admission record):"
  echo "   admission bitmap 0x40865A40 = $($READER 0x40865A40 2>/dev/null)"
  printf "   admission table 0x4023F260 slots 0..3 = %s %s %s %s\n" \
    "$($READER 0x4023F260 2>/dev/null)" "$($READER 0x4023F26C 2>/dev/null)" \
    "$($READER 0x4023F278 2>/dev/null)" "$($READER 0x4023F284 2>/dev/null)"
fi
if [ "$HAPD" = "0" ] && ! dmesg | grep -aqE "start_ap REFUSED|sequence aborted"; then
  echo "AP_START=OK - the AP exists; a zero-sighting scan on this run IS an emission negative"
else
  echo "AP_START=FAILED - RUN INVALID: no AP exists, so a zero-sighting scan is NOT an emission negative"
fi
echo "== authuser probe (post-start, pre-client; read-only):"
cat $P/rx_attrib 2>/dev/null | grep -a 'authuser'
echo "== authclass probe (post-start, pre-client; read-only; A9 R1 class-state):"
cat $P/authclass 2>/dev/null
echo "== poststate probe (post-start, pre-client; read-only; Phase-4 enqueue decision):"
cat $P/poststate 2>/dev/null
echo "== mac class words (read-only; classgate3 P-class CAs; entry-vs-no-entry comparison):"
echo "   pool 0x403B82C4=$($READER 0x403B82C4 2>/dev/null) class 0x403B82CC=$($READER 0x403B82CC 2>/dev/null) d0 0x403B82D0=$($READER 0x403B82D0 2>/dev/null) b0 0x403B82B0=$($READER 0x403B82B0 2>/dev/null)"
# ROUND 224: the D2H WAKE-KICK (env D2H_KICK_S seconds; default 0 = off).  The round-224 fire
# (2026-12-02) showed the D2H mgmt-RX stream stopping at EXACTLY 64 nodes (~t=52.7 s: the D2H
# node histogram g1 28 + g3 4 + g4 32 = 64, the known EV-367 stall), so the host client's auth
# request (sent ~t=55 s, after the self-arm) was never delivered and the client's authentication
# timed out.  The module already carries the two host-side consumer obligations from the ETE/DR
# decode: ete_intr_ack (the vendor ISR's transfer-done ack: write-1-to-clear the status word at
# intr CA 0x40039508+4) and hcc_dr_republish (re-publish the DR host free index +0x38 on all DR
# channels).  Kick both on a bounded cadence across the emission window; every call is logged in
# dmesg so the fire records whether the obligations were accepted.
D2H_KICK_PID=
if [ "${D2H_KICK_S:-0}" -gt 0 ] 2>/dev/null; then
  echo "D2H_KICK=on every ${D2H_KICK_S}s (ete_intr_ack + hcc_dr_republish, 90 iterations ~ $((${D2H_KICK_S} * 90))s)"
  ( i=0; while [ "$i" -lt 90 ]; do
      [ -e "$P/ete_intr_ack" ] && echo 1 > "$P/ete_intr_ack" 2>/dev/null
      [ -e "$P/hcc_dr_republish" ] && echo 1 > "$P/hcc_dr_republish" 2>/dev/null
      # ROUND 226: the ETE availability ANNOUNCE (the host->firmware SR handshake).  The
      # round-224/225 fires showed the two documented completion obligations do not move the
      # 64-node D2H stall; the announce is the remaining host-side handshake the vendor posts
      # once at start (H2D_MSG_ETE_ANNOUNCE).  Re-posting it periodically tests whether the
      # firmware's D2H producer needs a fresh announce (credit) to continue.
      [ -e "$P/hcc_sr_announce" ] && echo 1 > "$P/hcc_sr_announce" 2>/dev/null
      i=$((i+1)); sleep "$D2H_KICK_S"
    done ) &
  D2H_KICK_PID=$!
fi
# ROUND 211: the boot class, read AFTER the AP start with the read-only devmem classifier
# (the variance lane's probe; run it on ANY module, it never writes).
if [ -f /root/beaconvar-2g-probe.sh ]; then
  echo "== snapshot uptime: $(cut -d. -f1 /proc/uptime)s (AP-start)"
  echo "== boot classifier (READ-ONLY devmem probe):"
  BV2G_READER=${BV2G_READER:-$READER} sh /root/beaconvar-2g-probe.sh 2>&1 | sed -n '/A. module ctx/,$p'
else
  echo "== boot classifier: probe not deployed (expected /root/beaconvar-2g-probe.sh)"
fi
# the arm words via the devmem reader (region-3 IO CA -> PA = CA + 0x3B8000)
echo "== arm words (CA=value):"
printf "  0x40108214=%s 0x4010820C=%s 0x4011080C=%s 0x40101220=%s 0x40101208=%s\n" \
  "$($READER 0x404C0214 2>/dev/null)" "$($READER 0x404C020C 2>/dev/null)" \
  "$($READER 0x404C880C 2>/dev/null)" "$($READER 0x404B9220 2>/dev/null)" \
  "$($READER 0x404B9208 2>/dev/null)"
# the TX keep-alive (only on modules that carry mgmt_probe; the stockparity module does not).
# The sleep keeps the run open so the host scan window covers the whole emission window.
if [ -e $P/mgmt_probe ]; then
  for i in $(seq 1 12); do
    echo 1 > $P/mgmt_probe 2>/dev/null || break
    sleep 15
  done
  echo "KEEPALIVE_LOOP_DONE"
else
  echo "KEEPALIVE_LOOP=skipped (no mgmt_probe attr on this module)"
  # ROUND 219: the MAC-start/arm machine TIMELINE SAMPLER (read-only).  The supervisor decode
  # (lane §54/§55) has the firmware machine writing a 40000-unit deadline to the band object's
  # +0x1544 and the arm state at +0x14D0/+0x14D4; it re-runs on every frame TX submission.  The
  # sampler reads those words + the counter (+0x64) and interval mirror (+0xDB8) every ~1.5 s
  # across the emission window, so the next fire shows whether the keepalive TX events REFRESH
  # the deadline (F1 density would extend the window) or the deadline is FIXED (the ~57 s bound
  # IS the deadline).  band0 object CA 0x0015CA08 (boot-constant per the classifier A7) -> host
  # phys 0x406B8000+CA = 0x40814A08; the addresses were verified read-only on the post-fire boot
  # (state 0x219, counter 0xF1=241, mirror 0x64, deadline word readable).
  # ROUND 233 (lane wifi-emission-control §86.2): the RX-bank experiment.  The round-228/231
  # fires showed the client's unicast auth never reaches the host while probe requests do.  The
  # sibling RX audit (§86) found the RX rings have no autonomous consumer and management frames
  # captured in them are never escalated to cfg80211.  Arm the read-only RX bank, then run a
  # bounded drain loop across the client window (dp_rx_drain is the only pointer-moving action)
  # and dump dp_rx_capture/dp_status/dp_rings at the end: if the client's auth MPDU appears in
  # the capture, the RX ring path is proven and the residual fix is the driver's escalation.
  RXARM=skipped
  if [ -e "$P/dp_rx_arm" ] && [ -e "$P/dp_rx_drain" ]; then
    echo 1 > "$P/dp_rx_arm" 2>/dev/null; RXARM=$?
    echo "RX_ARM: rc=$RXARM (see dmesg DP rx_arm)"
    # ROUND 237: the P8 producer readout (lane wifi-macrx-admit H4): byte0 of CA 0x174BF0+0xCC0 is
    # the MAC's receive producer; it must move across the client's auth iff the MAC accepted it.
    echo "P8_START=$($READER 0x4082D8B0 2>/dev/null)"

  # ROUND 238: the mac-delivery P-pack (lane wifi-rx-mac-delivery P1-P11, read-only): the
  # counters that say whether the MAC/firmware RX intake produced ANY node for the client's
  # frames - P1-P4 the PPDU list precondition, P5/P6 the CRX cap + negative-status counters,
  # P7/P8 the per-frame flags, P9/P10 the MAC live-bank status/mask, P11 the list tail.
  echo "PACK_START: P1=$($READER 0x4082D26C 2>/dev/null) P2=$($READER 0x4082D25C 2>/dev/null) P3=$($READER 0x4082D264 2>/dev/null) P4=$($READER 0x4082E094 2>/dev/null) P5=$($READER 0x4082D8B4 2>/dev/null) P6=$($READER 0x4082E6C8 2>/dev/null) P7=$($READER 0x4082E6C4 2>/dev/null) P8=$($READER 0x4082F4EC 2>/dev/null) P9=$($READER 0x40408000 2>/dev/null) P10=$($READER 0x403F8048 2>/dev/null) P11=$($READER 0x4082D260 2>/dev/null)"

    ( i=0; while [ "$i" -lt 22 ]; do
        echo 1 > "$P/dp_rx_drain" 2>/dev/null
        i=$((i+1)); sleep 2
      done ) &
    RXDRAIN_PID=$!
    echo "RX_DRAIN: started (22 iterations over ~44 s, covering the client window)"
  fi
  MACH=0x40814A08
  echo "== machine sampler (READ-ONLY, band object 0x0015ca08): state s4 ctr mir deadline p1540"
  for i in $(seq 1 55); do
    printf "  smp %02d up=%ss state=%s s4=%s ctr=%s mir=%s dead=%s p1540=%s\n" "$i" \
      "$(cut -d. -f1 /proc/uptime)" \
      "$($READER 0x40815ED8 2>/dev/null)" "$($READER 0x40815EDC 2>/dev/null)" \
      "$($READER 0x40814A6C 2>/dev/null)" "$($READER 0x408157C0 2>/dev/null)" \
      "$($READER 0x40815F4C 2>/dev/null)" "$($READER 0x40815F48 2>/dev/null)"
    sleep 2
  done
fi
dmesg | grep -aE "mgmt.TX relay|frame post" | tail -4
# ROUND 216: the POST-WINDOW firmware snapshot.  The same read-only devmem classifier, taken
# after the emission window - a diff against the AP-start snapshot above shows what changed in
# the firmware when the air stopped (band state, interval mirror, SMAC timers B11/B12, arm
# words, per-link state).  Read-only; never writes.
if [ -f /root/beaconvar-2g-probe.sh ]; then
  echo "== snapshot uptime: $(cut -d. -f1 /proc/uptime)s (post-window)"
  echo "== post-window classifier (READ-ONLY devmem probe, after the emission window):"
  BV2G_READER=${BV2G_READER:-$READER} sh /root/beaconvar-2g-probe.sh 2>&1 | sed -n '/A. module ctx/,$p'
fi
# ROUND 232: THE PAIR-B COMPLETION (lane wifi-macrx-admit, the case-C wall).  The hard MAC's
# per-chain address entry keeps TWO 6-byte pairs: pair A at +0xEC/+0xF0 (the create path writes
# it) and pair B at +0xF4/+0xF8 - the one the MAC matches a received unicast RA/BSSID against.
# Our flow never writes pair B at the AP's slot, so the client's UNICAST auth is silently
# dropped (no ACK, no g1 id13) while BROADCAST probe requests flood through - exactly the
# measured bench asymmetry.  PAIRB=1 completes pair B at the slot that already holds pair A
# (band0 idx0, the 0x403FA000 chain base + 0xEC/0xF0), with a per-write readback.  Gated:
# only a class-C boot with the golden handshake page (class-A boots have no pair A and
# golden:0 - no write, PAIRB=SKIP).
if [ "${PAIRB:-0}" -gt 0 ] 2>/dev/null; then
  # ROUND 243: a class-A boot SELF-ARMS into class C ~8-10 s after the AP start (the bench's
  # observed lottery), so wait up to 20 s for the class-C+golden state before deciding to skip -
  # the pair-B write must land while the MAC is armed to matter.
  PB_BOOT=""; PB_CLS=""
  for pb_i in $(seq 1 10); do
    PB_BOOT=$(cat /sys/bus/pci/devices/0000:00:00.0/boot 2>/dev/null | head -1)
    PB_CLS=$(BV2G_READER=$READER sh /root/beaconvar-2g-probe.sh 2>/dev/null | grep -a "=> CLASS" | head -1)
    case "$PB_CLS $PB_BOOT" in *"CLASS C"*"golden:1"*) break;; esac
    sleep 2
  done
  echo "PAIRB: class=[$PB_CLS]"
  echo "PAIRB: page=[$PB_BOOT]"
  case "$PB_CLS $PB_BOOT" in
    *"CLASS C"*"golden:1"*)
      PB_A0=$($READER 0x403FA0EC 2>/dev/null); PB_A1=$($READER 0x403FA0F0 2>/dev/null)
      echo "PAIRB: idx0 pair A = $PB_A0/$PB_A1 (expect 0x00000200/0x68693501)"
      if [ "$PB_A0" = "0x00000200" ] && [ "$PB_A1" = "0x68693501" ]; then
        /root/bar0write4 0x403FA0F4 0x00000200
        /root/bar0write4 0x403FA0F8 0x68693501
        PB_B0=$($READER 0x403FA0F4 2>/dev/null); PB_B1=$($READER 0x403FA0F8 2>/dev/null)
        echo "PAIRB: pair B readback = $PB_B0/$PB_B1"
        echo "PAIRB: page after=[$(cat /sys/bus/pci/devices/0000:00:00.0/boot 2>/dev/null | head -1)]"
        if [ "$PB_B0" = "0x00000200" ] && [ "$PB_B1" = "0x68693501" ]; then echo "PAIRB=OK"; else echo "PAIRB=MISMATCH"; fi
      else
        echo "PAIRB=SKIP (no pair A at idx0)"
      fi;;
    *) echo "PAIRB=SKIP (not a class-C golden boot)";;
  esac
fi
echo "== dp_rx_capture:"; cat $P/dp_rx_capture 2>/dev/null | tail -12
echo "== dp_status:"; cat $P/dp_status 2>/dev/null | tail -6
echo "== dp_rings:"; cat $P/dp_rings 2>/dev/null | tail -6
sleep 4
echo "== iw: $(iw dev wlan0 info 2>/dev/null | grep -E 'type|ssid' | tr '\n' ' ')"
echo "== keepalive witness: param=$(cat /sys/module/hi5622_wifi/parameters/keepalive_ms 2>/dev/null) posts=$(dmesg | grep -ac "frame post 'keepalive'") (the sustain arm posts every keepalive_ms; round-212 baseline = 0)"
echo "== vap-array fix: $(cat /sys/module/hi5622_wifi/parameters/vap_fix_auto 2>/dev/null) $(dmesg | grep -a 'start_ap vap-array fix' | tail -1)"
dmesg | grep -a "frame post 'keepalive'" | tail -3
echo "== frame posts: total=$(dmesg | grep -ac 'frame post') refused=$(dmesg | grep -ac 'frame post.*REFUSED')"
echo "== mgmt path: rx_delivered=$(dmesg | grep -ac 'mgmt RX delivered') tx_posted=$(dmesg | grep -ac 'mgmt TX posted') probe_resp=$(dmesg | grep -ac 'subtype 0x05')"
# ROUND 234: the mgmt-escalation evidence (the RX-drain fix's readout).
echo "== rx escalation: drain actions=$(dmesg | grep -ac 'DP rx_drain') escalated=$(dmesg | grep -a 'DP rx_drain' | grep -aoE 'escalated=[0-9]+' | tail -1 | cut -d= -f2)"
echo "== ap_mlme status: $(cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status 2>/dev/null | grep -a 'ap-mlme' | head -3 | tr '\n' ' ')"
dmesg | grep -aE "ap_mlme: (AUTH|ASSOC|PROBE|DEAUTH|.*dropped)|DP rx_drain:.*(escalated|drained)" | tail -10
echo "== AP-ENABLED dmesg verdict: $(dmesg | grep -acE 'start_ap REFUSED|sequence aborted') refusal/aborted line(s)"
echo "== dmesg AP: $(dmesg | grep -iE 'AP VAP|AP-ENABLED|start_ap|band_start|wiphy registered' | tail -6 | tr '\n' ' ')"
# ROUND 257: the D2H decode snapshot (the firmware's own log lines, the g4 id0 oam-log family;
# rd_poll = a driver-side decode, no device write).  The wrapper reads this again after the client
# phase; this pre-client snapshot captures the frames of the rung's own win.
P=/sys/bus/pci/devices/0000:00:00.0
echo 1 > $P/rd_poll 2>/dev/null; sleep 1
echo "== D2H DECODE: $(cat $P/rd_decode 2>/dev/null | head -1)"
cat $P/rd_decode 2>/dev/null | head -40
[ -n "${D2H_KICK_PID:-}" ] && kill "$D2H_KICK_PID" 2>/dev/null
echo "D2H_KICK=done"
# ROUND 233: the RX evidence dump (the §86.2 readout).
[ -n "${RXDRAIN_PID:-}" ] && kill "$RXDRAIN_PID" 2>/dev/null
echo "P8_END=$($READER 0x4082D8B0 2>/dev/null)"

  # ROUND 238: the mac-delivery P-pack (lane wifi-rx-mac-delivery P1-P11, read-only): the
  # counters that say whether the MAC/firmware RX intake produced ANY node for the client's
  # frames - P1-P4 the PPDU list precondition, P5/P6 the CRX cap + negative-status counters,
  # P7/P8 the per-frame flags, P9/P10 the MAC live-bank status/mask, P11 the list tail.
  echo "PACK_END: P1=$($READER 0x4082D26C 2>/dev/null) P2=$($READER 0x4082D25C 2>/dev/null) P3=$($READER 0x4082D264 2>/dev/null) P4=$($READER 0x4082E094 2>/dev/null) P5=$($READER 0x4082D8B4 2>/dev/null) P6=$($READER 0x4082E6C8 2>/dev/null) P7=$($READER 0x4082E6C4 2>/dev/null) P8=$($READER 0x4082F4EC 2>/dev/null) P9=$($READER 0x40408000 2>/dev/null) P10=$($READER 0x403F8048 2>/dev/null) P11=$($READER 0x4082D260 2>/dev/null)"

if [ -e "$P/dp_rx_capture" ]; then
  echo "== RX_CAPTURE:"; cat "$P/dp_rx_capture" 2>/dev/null
  echo "== RX_DP_STATUS:"; cat "$P/dp_status" 2>/dev/null | head -6
  echo "== RX_DP_RINGS:"; cat "$P/dp_rings" 2>/dev/null | grep -iE "rx" | head -8
fi
echo "RX_EXPERIMENT=done"
