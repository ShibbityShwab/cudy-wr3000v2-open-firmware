# MESSAGE-CATALOG.md — every HCC message and driver object the AP admission path uses

Pinned vendor module `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`
(3,564,728 B, sha256 `de78ec07…c5fd9521`). Addresses are **module section-relative**
(ET_REL); Ghidra address = module address + 0x10000 in `.text`.
Regenerate with `tools/gen_evidence.py` → `evidence/h2d-keys.txt`, `evidence/d2h-tables.txt`.
`[V]` = re-derived here, `[V*]` = prior lane, `[I]` = inference.

---

## 1. Carrier: how a config message is built [V]

`hmac_config_send_event(vap, key, len, body)` (module `0x57238`):

```
hmac_config_alloc_event(vap, 1, &payload, &msg, len)   (module 0x5714c; Ghidra FUN_0006714c)
   hcc_msg_alloc(len + 0x10, 0)
   hdr[0]  = (ver << 4) | low nibble
   hdr[1]  = (chip_id << 4) | low nibble
   hdr[2]  = vap id byte 1        hdr[3] = vap id byte 0
   hdr[6..7] = u16 KEY            hdr[8..9] = u16 LEN
   payload = hdr + 12
memcpy_s(hdr+12, len, body, len)
hcc_msg_tx(msg)
```

Everything below marked "`g0 id1`" uses this carrier: **HCC group 0, message id 1**.

---

## 2. H2D messages on the AP admission path

### 2.1 VAP bring-up / FSM

| key | name | body | sender (module addr) | when |
| ---: | --- | ---: | --- | --- |
| `0x0000` | `set_mac_addr` | 8 B MAC[6]+2 | `hmac_config_set_mac_addr` (`0x735ac`) ← `hmac_config_add_vap_mac_addr` (`0x15b710`) | after `0x0064` vap-add; writes the VAP MAC on the firmware side (pre-auth admission record, `[V*] ../wifi-vendor-ap` R1) |
| `0x0064` | `add_vap` | mac_vap struct | `hmac_config_add_vap_sync_all` (`0x15be44`) | VAP create |
| `0x0065` | `start_vap` | 12 B `{1,mode,band,bw,cookie32}` | `hmac_config_start_vap_event` (`0x16b7fc`) | AP-UP action |
| `0x0069` | `set_mode_event` | 4 B `{mode, band, bandwidth, 0}` | `hmac_set_mode_event` (`0x16b8b4`) | per-VAP mode |
| `0x0072` | `vap_info` | 4 B | `hmac_config_vap_info` (`0x5d930`) | assoc path |
| `0x0073` | `vap_state_syn` | 1 B `{state}` | `hmac_config_vap_state_syn` (`0x631f8`) ← `hmac_fsm_change_state` | **every FSM transition** |
| `0x0124` | `channel` | 4 B `{chan,band,bw,0}` | `hmac_chan_follow_reset_channel` (`0x86f64`) | AP-UP edge (chan follow) |
| `0x0127` | `ap_config` | 156 B | `wal_cfg80211_start_ap_write_msg` | AP start `[V*]` |
| `0x07E8` | `chan_tx_cali_sync` | 1 B `{band}` | `hmac_chan_tx_cali_sync` (`0x56dac`) | band/BSS start |
| `0x00B2` | `add_user` (WAL path) | variable | `hmac_config_add_user` (`0x8f2f4`) ← `wal_config_add_user` | private-ioctl add-station |
| `0x0140` | `user_info` | 4 B | `hmac_config_user_info` (`0x5fbfc`) | assoc path |

### 2.2 Per-station (per `hmac_user`) messages [V]

| key | name | body | sender (module addr) |
| ---: | --- | ---: | --- |
| `0x07D1` | `user_info_syn` | 16 B: u16 user_idx + state/rate/cap bytes (`user+0x18,0x20,0x21,0x22,0x3a,0x3b,0x3c,0x3d,0x44,0x53,0x54,0x57`) | `hmac_config_user_info_syn` (`0x63580`) |
| `0x07D2` | `user_asoc_state_syn` | 4 B: u16 user_idx + u8 asoc_state (+pad) | `hmac_config_user_asoc_state_syn` (`0x63338`) |
| `0x07D3` | `user_mpdu_info_depth` | 4 B | `hmac_config_user_mpdu_info_depth` (`0x73688`) |
| `0x07D4` | `init_user_security_port` | 8 B | `hmac_init_user_security_port` (`0x73938`) |
| `0x07D5` | `user_rate_info_syn` | 0x90 B | `hmac_config_user_rate_info_syn` (`0x634a4`) |
| `0x07D7` | `user_cap_syn` | 16 B | `hmac_config_user_cap_syn` (`0x73400`) |

Asoc-state values observed written into `0x07D2`: **1** (set immediately after
`hmac_user_add` and again on a disassoc/deauth teardown), **3** (set by the assoc-response
sender on success). `[V]` values, `[I]` semantics (1 = associating, 3 = associated).

### 2.3 Direct HCC messages (not `hmac_config_send_event`) [V]

| id | name | alloc | sender (module addr) | content |
| ---: | --- | ---: | --- | --- |
| `g0 id 5` | `connect_rsp_ap` | 0x10 | `hmac_handle_connect_rsp_ap` (`0x4b1a0`) | association notification to host userspace (group-2 `0x05/0x06` events consume it) |
| `g0 id 7` | `user_add / dmac-notify` | 0xa8 | `hmac_user_add` (`0x8eb34`) | u16 user_idx `@0xc`; chip/vap ids `@1..3`; **MAC `@0xe..0x13`**; mode `@0x9a`; rssi `@0xb0` |
| `g0 id 8` | `user_add_notify_alg` | 0xa8 | `hmac_user_add_notify_alg` (`0x8e624`) | HT/VHT/HE capability handles for the DP record |
| `g0 id 9` | `mgmt_to_host` | 0x1c | `hmac_send_mgmt_to_host` (`0x52464`) | a received mgmt frame (probe req / action) + rx info, for host userspace |

The `g0 id 9` path is the **only** way AP management frames reach host userspace from the
AP FSM (`hmac_send_mgmt_to_host` from the probe-req case, `hmac_rx_mgmt_send_to_host`
from the action case). Auth/assoc responses are NOT routed there.

### 2.4 Which message is sent at which admission step [V]

```
auth rx      : auth rsp TX (mgmt TX service)          ; auth node in host memory only
assoc rx     : g0 id 7  (user add: id + MAC)          [hmac_user_add]
               g0 id1 0x07D2 {1}                       [asoc state associating]
               g0 id1 0x07D7 {caps}, 0x07D1 {info}     [hmac_ap_up_update_sta_user]
             -> assoc rsp TX (mgmt TX service)
               g0 id1 0x07D2 {3}                       [asoc state associated]
               g0 id1 0x07D3, 0x07D4                   [mpdu depth, security port]
               g0 id1 0x07D1 {}, 0x0072, 0x0140        [info sync]
               g0 id1 0x07D5 {rates}                   [rate set]
               g0 id 8  {alg}                          [user_alg]
               g0 id 5  {connect rsp}                  [notify host]
disassoc/deauth rx : (no H2D message for the user state except 0x07D2 on teardown)
                     user record freed; g0 id1 0x07D2 {…} if the state went through 1
teardown by firmware: D2H g2 0x1b/0x23 -> host sends deauth / deletes the user
```

---

## 3. D2H dispatch (what the host can receive) [V]

Re-derived full tables in `evidence/d2h-tables.txt`; the entries relevant to admission:

| table | id | handler | meaning |
| --- | ---: | --- | --- |
| group1 (chip) | `0x0d` | `hmac_rx_process_mgmt_event` (`0x49fe0`) | **received management MPDU** (the AP FSM's only input) |
| group1 | `0x0e` | `hmac_mgmt_rx_delba_event` | DELBA |
| group1 | `0x14`,`0x15` | `hmac_mgmt_send_disasoc_deauth_event` (`0x4a5bc`) | firmware asks host to send disassoc/deauth |
| group1 | `0x18` | `hmac_mgmt_tbtt_event` (`0x4a3b4`) | TBTT |
| group1 | `0x05` | `hmac_syn_info_event` (`0x3e860`) | syn info (band/channel state) |
| group1 | `0x09` | `hmac_bandwidth_info_syn_event` | bandwidth |
| group1 | `0x0b` | `hmac_ch_status_info_syn_event` | channel status |
| group1 | `0x10` | `hmac_scan_proc_scan_comp_event` | scan complete |
| group2 (WAL) | `0x05` | `wal_connect_new_sta_proc_ap` | station connected (userspace event) |
| group2 | `0x06` | `wal_disconnect_sta_proc_ap` | station disconnected (userspace event) |
| group2 | `0x07` | `wal_mic_failure_proc` | MIC failure (WPA countermeasures) |
| group2 | `0x09` | `wal_send_mgmt_to_host` | deliver a mgmt frame to cfg80211/userspace |
| group2 | `0x15` | `wal_receive_all_sta_rssi_proc` | RSSI report |
| hmac/hdpp g2 | `0x18`,`0x19`,`0x1a` | `hmac_spectral_scan_complete` / `hmac_phy_event_complete` | PHY events |
| hmac/hdpp g2 | `0x1b` | `hmac_mgmt_deauth_msg_process` (`0x53788`) | firmware-initiated deauth (host sends the frame) |
| hmac/hdpp g2 | `0x21` | `hmac_mgmt_read_error_msg_process` | read error |
| hmac/hdpp g2 | `0x23` | `hmac_del_user_msg_process` (`0x513f8`) | firmware-initiated user delete (`hmac_user_del`) |

---

## 4. Registers

**None on this path.** The vendor MLME is entirely message-driven: no MMIO/BAR
register is touched by `hmac_fsm_*`, `hmac_ap_up_*`, `hmac_encap_*`, `hmac_user_*` or the
`hmac_config_*` senders — they all end in `hcc_msg_tx` or `mac_*` state writes [V: the
functions' reloc census contains no `writel`/`readl` and no register constants].
The transport registers (HCC ring/mailbox, ETE) belong to the transport lanes
(`../wifi-hcc-re`, `../wifi-hcc-link`); the RX-classification registers are documented in
`../wifi-vendor-assoc` §3 (`CA 0xF4EF4` / `CA 0xF4DEC`).

---

## 5. Driver object map used by the messages (offsets) [V]

`hmac_vap` (pointer held as `vap+0xfa8` when the caller has a `mac_vap`):
`+0x0e` mode-hi, `+0x11` band, `+0x12` bandwidth, `+0x3e9` chip resource mode,
`+0x3ea` vap id, `+0x414` start cookie, `+0x4fd` rssi_access_th, `+0x856..+0x858` rates,
`+0xbd8`/`+0xbdc` auth-node list head/tail, `+0xf68` BSSID, `+0xfac` **mode (1 STA / 2 AP)**,
`+0xfb6` **FSM state**, `+0xfb8` channel, `+0xfb9` bandwidth flag, `+0xfba` bandwidth.

`hmac_user`: `+0x8` TX status bits (bit 2 = EAPOL 4/4 TX success), `+0xa6c` `mac_user`
base, `+0xa7e` MAC[6], `+0xa84` user_idx (u16), `+0xa86` AID (u16), `+0xa89` debug/vap id,
`+0xaa9` asoc_state, `+0xab0` flags (bit 3 = PMF, bits 0x400800 = FBT), `+0xab1..+0xab3`
vendor-IE capability bits, `+0xafc` flag, `+0x540` timer bit.

`exist user auth node` (20 B): `+0` next, `+4` prev, `+8..0xd` MAC, `+0xe` auth result,
`+0x10` jiffies timestamp.
