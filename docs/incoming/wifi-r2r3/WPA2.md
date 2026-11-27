# WPA2 variant - `eapol_rx=1` + the hostapd `wpa=2` fixture (the 4-way on the same R3 line)

**Rung:** `sh tools/fireline.sh wpa2` - **the R3 line verbatim** (`wpa_keys=1` is
already in it, now `eapol_rx=1 data_tx=1` too) - **plus the hostapd `wpa=2`
fixture**. One fresh power-cycled boot; no new module, no firmware patch.

**Why it is the R3 line and not a new one:** the WPA2 4-way is exactly the data
path the R3 rung enables - the AP must transmit EAPOL-Key msg1/msg3 (the `data_tx`
knob) and receive msg2/msg4 (the `eapol_rx` knob -> `netif_rx` -> hostapd). The
GTK half already rides `wpa_keys=1` in every h2role line.

---

## 1. What the driver already has (all merged; pins in [TABLES.md](TABLES.md))

| piece | provenance | proof in the artifact |
| --- | --- | --- |
| `.add_key / .del_key / .set_default_key` (WAL g0 id1 cmds **0x0078 / 0x007A / 0x0079**; 96 B key_add, 68 B default, cipher class CCMP) | `wifi-wpa-static` (task-139) | params `wpa_keys=1 wpa_key_module=0`; the `add_key posted` / `set_default_key posted` dmesg strings |
| the EAPOL/data RX delivery to `netif_rx` (EAPOL is delivered **before** authorization - `hsop_rx_deliverable`: `is_eapol -> 1`) | `wifi-sta-ops` (task-149) | `hi5622_sta_ops_rx_deliver` (`T`), `netif_rx` import |
| the host -> AP data TX for msg1/msg3 (EAPOL shapes detected; `data_tx_protect=0` keeps them unprotected) | `wifi-data-tx` (task-150) | `hi5622_data_tx_xmit` (`T`) |
| the per-STA firmware context + the authorized flag mirror | `wifi-sta-ops` | `hi5622_sta_ops_add/change` (`T`) |

The GTK install happens **at AP start** (hostapd `wpa_init_keys()` after
NEW_BEACON), so the first half of the WPA2 gate needs **no client** (the
`wifi-wpa-static` ladder R2 shape): with `wpa_keys=1` the start posts one
`0x0078` and one `0x0079`.

## 2. The fixture (box-side)

The image carries a hardened WPA2-PSK/CCMP fixture at
`/etc/hi5622/hostapd-wpa2.conf` (SSID `cudy-ap-test`). This lane ships an
aligned copy - same security profile, SSID aligned to the rung's
`cudy-ap-test-he` - as **[fixtures/hostapd-wpa2.conf](../fixtures/hostapd-wpa2.conf)**:

    driver=nl80211
    interface=wlan0
    ssid=cudy-ap-test-he
    hw_mode=g
    channel=6
    beacon_int=100
    dtim_period=2
    max_num_sta=4
    auth_algs=1
    wmm_enabled=1
    ignore_broadcast_ssid=0
    ieee80211n=1
    ht_capab=[HT20][SHORT-GI-20]
    wpa=2
    wpa_key_mgmt=WPA-PSK
    rsn_pairwise=CCMP
    wpa_passphrase=CHANGEME-lab-only
    wpa_group_rekey=600

**Credential policy:** `CHANGEME-lab-only` is a placeholder, never a secret.
Substitute a throwaway PSK **on the box only**, never in tracked text:

    sed -i 's/^wpa_passphrase=.*/wpa_passphrase=bench-throwaway-PSK/' \
        /etc/hi5622/hostapd-wpa2.conf
    grep -c '^wpa_passphrase=bench-throwaway-PSK' /etc/hi5622/hostapd-wpa2.conf   # 1

Do **not** enable PMF (`ieee80211w=`) - it needs the management-key path that is
deliberately not registered (see `wifi-wpa-static` limits).

Push/verify and start (the guard takes the conf as `$2`, does the wpad stop,
the wlan0 recreate and the C2 pair, and starts ONE hostapd):

    tools/rscp.sh opensource/docs/incoming/wifi-r2r3/fixtures/hostapd-wpa2.conf \
        root@192.168.1.1:/etc/hi5622/hostapd-wpa2-r2r3.conf
    ssh root@192.168.1.1 'sed -i "s/^wpa_passphrase=.*/wpa_passphrase=bench-throwaway-PSK/" \
        /etc/hi5622/hostapd-wpa2-r2r3.conf'
    sh /root/apstart-guard.sh start /etc/hi5622/hostapd-wpa2-r2r3.conf
    grep -E 'AP-ENABLED|Failed to set key|Unable' /var/log/hostapd-ap.log

## 3. The expected sequence (WPA2, one fresh boot)

    1. load the R3/WPA2 line; boot ladder; golden gate; slot zero; the read-only checks
    2. guard AP with the wpa=2 fixture:
         cfg80211: add_key posted (g0 id1 cmd 0x0078 'key_add', 96 B, module=0 idx=1
                                   pairwise=0 cipher=0x000fac04 class=data key_len=16 ...)
         cfg80211: set_default_key posted (g0 id1 cmd 0x0079 'key_default', 68 B,
                                           module=0 idx=1 uni=0 multi=1)
         wlan0: AP-ENABLED
       (hostapd has the GTK; no client needed for this half)
    3. the dp chain (dp_probe -> dp_setup -> h2d_txq_addr_sync -> dp_rx_arm),
       dnsmasq on wlan0, the drain driver - exactly R3-DATA.md sec 3-4
    4. the client connects with the throwaway PSK:
         nmcli device wifi connect cudy-ap-test-he password bench-throwaway-PSK
    5. the 4-way:
         hostapd: STA <mac> IEEE 802.11: authenticated
         hostapd: STA <mac> WPA: received EAPOL-Key msg 1/4 (ANonce ...)   [hostapd log]
         dmesg:   data_tx: EAPOL-Key msg1/4 TX COMPLETED (...)             [data_tx=1]
         dmesg:   sta-ops wire: ... rx eapol>=1 delivered>=1               [msg2/4 via eapol_rx]
         hostapd: STA <mac> WPA: received EAPOL-Key msg 2/4
         dmesg:   data_tx: EAPOL-Key msg3/4 TX COMPLETED (...)
         dmesg:   sta-ops wire: ... rx eapol>=2 delivered>=2               [msg4]
         hostapd: STA <mac> WPA: pairwise key handshake completed (RSN)
         hostapd: STA <mac> IEEE 802.11: associated (aid <n>) / AP-STA-CONNECTED
         cfg80211_status sta-ops: ... stations=1 ... authorized=1  (the .change_station mirror)
    6. the DHCP half (same dnsmasq contract as R3): DISCOVER/OFFER/REQUEST/ACK,
       the client lease 10.77.0.x

## 4. PASS / decision

**PASS-WPA2** = (1) the GTK lines (one `0x0078` + one `0x0079`, no refusal) at
AP start; (2) all four EAPOL-Key messages appear as TX-completed (1/4, 3/4) and
RX-delivered (2/4, 4/4); (3) hostapd `pairwise key handshake completed` +
`AP-STA-CONNECTED`; (4) the DHCP half as R3 (RX PASS; TX PASS or POST-ONLY); (5)
safety: page `0x86807FEF`/state 1/mask 0, no exception.

| observation | meaning | next |
| --- | --- | --- |
| `add_key refused` / hostapd `Failed to set key` | `wpa_keys=0` (wrong line) or the post gate refused | check the knob readback; the GTK half needs `wpa_keys=1` (already in the line) |
| GTK ok, client authenticated, msg1/4 not TX-completed | the data TX half (the POST-ONLY gap) - msg1 cannot leave | record `data_tx_status`; the handshake cannot complete; this is the R3 TX gap, not a WPA2 config issue |
| msg1/4 TX-completed, no msg2/4 RX | the client's EAPOL is not reaching the host: the drain not run, the station not in the table, or the MAC RX drop | run/verify the drain; check `sta-ops wire` counters; the RX half |
| msg2/4 delivered, no msg3/4 / no PTKINITDONE | hostapd did not install/derive the PTK (check its log's RSN errors) | record the hostapd log; do not fake the keys |
| handshake done, no DHCP | the R3 half | R3-DATA.md sec 5 |
| any page/mask anomaly | not a rung datum | power-cycle, record, no retry |

**Honest limit:** the 4-way additionally depends on the data TX (the same
POST-ONLY MAC TXQ consumer as R3) and on the RX delivery of the client's EAPOL
(the drain). It is documented here in full but is expected to stop at msg1
today unless the TXQ consumer is solved - that is a recorded result, not a
failure of this preparation.

## 5. Rollback

Power-cycle; reload the base h2role line (or the R2 line) with the open fixture
(`/etc/hi5622/hostapd-open-ax.conf` - the guard's default). The WPA2 conf push is
file-only; the next boot's wpad/hostapd service is unaffected. The throwaway PSK
lives only on the box. No flash, no rmmod.
