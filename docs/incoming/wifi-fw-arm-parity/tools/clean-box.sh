#!/bin/sh
# armparity-box.sh - runs ON THE BOX (scp'd by build/bench-armparity-fire.sh).
# The last fire line (see build/f2m-box.sh) with ONE change: fw_path=PD20-ARMKEEP
# (PD4 + the two nops that stop the sub-2 MAC-start from disarming the staged beacon).
# Plus the arm/enable sampler running BEFORE the AP start, so the whole wheel window
# is captured with timestamps.  Read-only sampling: bar0read3 only, no writes beyond
# the standard levers of the line.
P=/sys/bus/pci/devices/0000:00:00.0
MOD=/lib/modules/6.18.60/hi5622_wifi_mask.ko
FW=${1:-FIRMWARE.PD10.bin}   # round 153: default to the WHEEL-PATCHED PD10 base

modprobe cfg80211 2>/dev/null
insmod "$MOD" fw_path=hi_wifi/$FW wifi_block_path=hi_wifi/wifi_block.bin \
  allow_frames=64 frame_gap_ms=100 h2d_send_budget=10 vap_start_first=1 vap_start_mode=1 \
  vap_start_module=0 vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 hcc_poll_ms=5 \
  hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 rx_refill_wm=75 beacon_static=1 \
  beacon_vap_start=1 wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 \
  band_vendor=0 scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 \
  dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=0 mgmt_tx=1 \
  mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0 eapol_rx=1 sta_user_del=0 data_tx=1 \
  data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 \
  ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 ctx_create_band=1 \
  vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 \
  vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0 state4_post_start=0 \
  ap_mlme=1 ap_mlme_user_cfg=0 ap_mlme_verbose=1 vap_two_cycle=1 2>&1
echo H2=$?
sleep 1

# the sampler starts BEFORE the boot ladder: it must cover the AP start and the wheel
sh /root/arm-sample.sh 80 > /root/arm-sample.csv 2>/root/arm-sample.err &
SAMP=$!

echo 1 > $P/prepare; echo 1 > $P/upload; echo 1 > $P/verify; echo 1 > $P/seed
echo 1 > $P/hcc_arm; echo 1 > $P/hcc_loop; echo 0x5A5A > $P/release
sleep 3
cat $P/boot | head -1
iw phy phy0 interface add wlan0 type __ap 2>/dev/null
echo 1 > $P/h2d_ctx_create; echo C2=$?
sh /root/apstart-guard.sh start /etc/hi5622/hostapd-open-ax.conf 2>&1 | tail -1
# round 165: the SMAC-DTCM beacon-gate levers (bar0write3, capped to 0x401C0000..0x401D7FFF)
if [ "${2:-}" = "levers" ]; then
  echo "== SMAC-DTCM levers (wifi-smac-rev F1/F2, band 0)"
  /root/bar0write3min 0x401D6595 0   --byte
  /root/bar0write3min 0x401D6596 0x64 --byte
  /root/bar0write3min 0x401D199E 1   --byte
  # round 169: the frame-context selbox: entry+0x29 (the FUN_00006148 gate) - staged for the next fire
  if [ "${3:-}" = "ctx29" ]; then
    /root/bar0write3min 0x401D64A9 1 --byte
    echo "ctx29 readback: $(/root/bar0read3 0x401D64A8 2>/dev/null)"
  fi
  echo "readback: $(/root/bar0read3 0x401D6594 0x401D199C 2>/dev/null | tr '\n' ' ')"
fi
echo 1 > $P/dp_probe; echo 1 > $P/dp_setup; echo 1 > $P/dp_txq_sync; echo "dp: $(cat $P/dp_status | head -1)"
# the per-AC TX queue sampler (the CA 0xA6F14 submit tail's 10-queue flush probe)
BO=$(cat $P/smac_gate 2>/dev/null | sed -n 's/.*bandobj=0x\([0-9a-fA-F]*\).*/\1/p' | head -1)
echo "bandobj=$BO"
[ -n "$BO" ] && sh /root/q-sample.sh "0x$BO" 55 > /root/q-sample.csv 2>/root/q-sample.err &
# CLEAN LINE: host register lever removed (no D2/F2r/F2c) - the stock firmware manages these
# CLEAN LINE: host register lever removed (no D2/F2r/F2c) - the stock firmware manages these
# CLEAN LINE: host register lever removed (no D2/F2r/F2c) - the stock firmware manages these
# CLEAN LINE: host register lever removed (no D2/F2r/F2c) - the stock firmware manages these
sleep 45
echo "s60=$(/root/bar0read3 0x40815F38)"
for a in "$@"; do case "$a" in ack1) ACK1=1;; esac; done
if [ "${ACK1:-0}" = "1" ]; then
  echo "== clean line + the stock ACK state: SMAC entry +0x115 = 1"
  /root/bar0write3min 0x401D6594 0x00010100
  echo "ack1 readback: $(/root/bar0read3 0x401D6594 2>/dev/null)"
fi

echo "arm_now=$(/root/bar0read3 0x4004C014) enable_now=$(/root/bar0read3 0x404C0214) start_now=$(/root/bar0read3 0x404C880C)"
wait $SAMP 2>/dev/null
echo "samples=$(wc -l < /root/arm-sample.csv)"
echo DONE
