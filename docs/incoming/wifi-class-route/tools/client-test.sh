#!/bin/bash
# client-test.sh - the clean admission test with a KNOWN-GOOD 2.4 GHz client.
#
# The round-87/89/90 lesson: a client whose TX is unverified cannot judge the AP. This script
# makes the box prove the client chain in order, and stops at the first failure:
#
#   1. PROBE   the box must log the client's probe request  (rx_parse ... addr2=<CLIENT>)
#              -> the client's 2.4 GHz TX reaches the AP
#   2. AUTH    the box must log an AUTH from the client      (subtype 0x0b)
#              -> the hard MAC admitted the unicast (the campaign's last object)
#   3. ASSOC   the in-driver MLME answers; hostapd logs the association
#
# It reboots the box, fires the AP line, and watches the box log for the client MAC while the
# human/client tries to join the open `bench-ap` network. Every fire is attended; the caller
# must have the recovery door READY and the read-only UART capture running.
#
# Usage: client-test.sh <client-mac> [timeout-seconds]
#   client-test.sh [client-mac-redacted] 90
#
# Preconditions: human at the bench; client set to join `bench-ap` (open, ch 6); no other
# process uses the box's SSH link.
set -u
CLIENT="${1:?usage: client-test.sh <client-mac> [timeout-seconds]}"
WINDOW="${2:-90}"
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2 || exit 1
export ROUTER_HOST=root@192.168.1.1
LOW=$(printf '%s' "$CLIENT" | tr 'A-F' 'a-f')

echo "== reboot + fire the AP line ($(date +%H:%M:%S))"
timeout 15 tools/rsh.sh 'sync; sync; reboot -f' >/dev/null 2>&1
for i in $(seq 1 40); do
    if ping -c1 -W1 192.168.1.1 >/dev/null 2>&1 && timeout 5 tools/rsh.sh 'uptime' >/dev/null 2>&1; then
        break
    fi
    sleep 3
done
sleep 2
timeout 240 tools/rsh.sh 'P=/sys/bus/pci/devices/0000:00:00.0; insmod /lib/modules/6.18.60/cfg80211.ko 2>/dev/null; insmod /lib/modules/6.18.60/hi5622_wifi.ko fw_path=hi_wifi/FIRMWARE.PD13R.bin wifi_block_path=hi_wifi/wifi_block.bin allow_frames=64 frame_gap_ms=100 h2d_send_budget=10 vap_start_first=1 vap_start_mode=1 vap_start_module=0 vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=0 mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0 eapol_rx=1 sta_user_del=0 data_tx=1 data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0 state4_post_start=0 ap_mlme=1 ap_mlme_user_cfg=0 ap_mlme_verbose=1 vap_two_cycle=1 2>/dev/null; sleep 1; echo 1 > $P/prepare; echo 1 > $P/upload; echo 1 > $P/verify; echo 1 > $P/seed; echo 1 > $P/hcc_arm; echo 1 > $P/hcc_loop; echo 0x5A5A > $P/release; sleep 3; iw phy phy0 interface add wlan0 type __ap 2>/dev/null; echo 1 > $P/h2d_ctx_create; sh /root/apstart-guard.sh start /etc/hi5622/hostapd-open-ax.conf 2>&1 | tail -1; echo 1 > $P/wheel_arm; echo F2c=$?'

echo "== NOW: make $CLIENT try to join bench-ap (open, ch 6)"
probe=0; auth=0
for i in $(seq 1 "$WINDOW"); do
    line=$(timeout 6 tools/rsh.sh "dmesg | grep '$LOW' | head -1" 2>/dev/null)
    if [ -z "$line" ]; then
        sleep 1; continue
    fi
    echo "CLIENT SEEN: $line"
    probe=1
    if printf '%s' "$line" | grep -q "subtype=0x0b"; then auth=1; break; fi
    # keep polling for the auth after the first probe
    for j in $(seq 1 20); do
        sleep 1
        a=$(timeout 6 tools/rsh.sh "dmesg | grep '$LOW' | grep 'subtype=0x0b' | tail -1" 2>/dev/null)
        if [ -n "$a" ]; then echo "AUTH SEEN: $a"; auth=1; break 2; fi
    done
    break
done

if [ "$probe" = 0 ]; then
    echo "VERDICT: NO PROBE FROM $CLIENT - the client's 2.4 GHz TX never reached the AP."
    echo "         The client (not the AP) is the gap: do not judge the admission from this run."
elif [ "$auth" = 0 ]; then
    echo "VERDICT: PROBE SEEN, NO AUTH - the client reaches the AP, but the unicast AUTH is not"
    echo "         received: THIS is a real M2 datum (the hard MAC's unicast admission)."
else
    echo "VERDICT: AUTH RECEIVED - the unicast admission works with this client; continue to assoc."
fi
echo "== box summary"
timeout 10 tools/rsh.sh 'echo "rx=$(dmesg | grep -c rx_parse)"; dmesg | grep -E "subtype=0x0b|AP VAP" | tail -3'
