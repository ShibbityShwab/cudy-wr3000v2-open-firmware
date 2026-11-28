# FSM.md — the vendor vap state machine: tables, states, transitions, HCC messages

Source: pinned vendor module `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`
(3,564,728 B, sha256 `de78ec07…c5fd9521`). **Module addresses are section-relative
offsets** (ET_REL); Ghidra address = module address + 0x10000 for `.text`.
Grade tags: **[V]** re-derived here, **[V\*]** prior lane, **[I]** inference.

---

## 1. Where the state machine lives

| object | address | what |
| --- | ---: | --- |
| `hmac_fsm_init` | `0x968a4` | fills both tables with `hmac_fsm_null_fn`, then installs the handlers |
| `hmac_fsm_change_state(vap, new)` | `0x966d8` | the only state writer (via `mac_vap_state_change`); also sends `0x0073` |
| `hmac_fsm_call_func_ap(vap, type, arg)` | `0x96a7c` | AP dispatcher: `AP_TABLE[state*5+type]` |
| `hmac_fsm_call_func_sta(vap, type, arg)` | `0x96b68` | STA dispatcher: `STA_TABLE[state*13+type]` |
| `hmac_fsm_null_fn` | `0x966d0` | `return 0` |
| `mac_vap_state_change(vap, state)` | `0x2a32c` | 13-line setter: `vap->state = state` (byte at `vap+0xfb6` when the caller holds a `mac_vap`) |
| AP table (`.bss`) | Ghidra data `0x290da8` | 4 rows × 5 event fn-ptrs (0x50 B) |
| STA table (`.bss`) | Ghidra data `0x290df8` | 16 rows × 13 event fn-ptrs (0x340 B) = AP base + 0x50 |

`hmac_fsm_init` writes exactly 5 non-NULL AP entries and 20 STA entries; nothing else
ever writes these tables [V — the only relocation writers are in `hmac_fsm_init`].
Ghidra data addresses above are the store targets the decompiler resolved; the first
4-row loop NULLs `[AP_BASE, AP_BASE+0x50)` and the five stores are consistent with
`AP_BASE = 0x290da8` (5 independent deltas) [V]. Table contents are reproduced in
`evidence/fsm-tables.txt`.

## 2. The AP table (4 states × 5 events)

Event types: **0 = mgmt RX** (the only frame entry point), **4 = misc/DFS event**.
Types 1, 2, 3 are NULL and have no caller in this build.

| state | 0 mgmt RX | 1 | 2 | 3 | 4 misc |
| ---: | --- | --- | --- | --- | --- |
| **0** | NULL | NULL | NULL | NULL | NULL |
| **1 AP-UP** | `hmac_ap_up_rx_mgmt` `0x4e790` | NULL | NULL | NULL | `hmac_ap_up_misc` `0x4ce4c` |
| **2** (duplicate row) | `hmac_ap_up_rx_mgmt` | NULL | NULL | NULL | `hmac_ap_up_misc` |
| **3 AP-WAIT-START** | NULL | NULL | NULL | NULL | `hmac_ap_wait_start_misc` `0x4cdd0` |
| ≥4 | dispatch rejects (`0x65`, "over limit") | | | | |
| 0x10 (`STATE_BUTT`) | dispatch returns 0, "the vap has been deleted" | | | | |

* `hmac_ap_up_misc` and `hmac_ap_wait_start_misc` are 3-branch wrappers: `if (event
  subtype == 2) hmac_dfs_{ap_up,ap_wait_start}_radar_handler(vap)`; nothing else.
* No caller sets state 2: `mac_vap_state_change` writers are `mac_vap_init`(0),
  `mac_vap_exit`(0x10), `hmac_config_add_user`(1), `hmac_vap_init`(0),
  `hmac_fsm_change_state`(new), `hmac_scan_proc_scan_req_event`(a byte copied from a
  scan object), `wal_wait_for_scan_timeout_fn`(6). Values passed to
  `hmac_fsm_change_state` in the whole module: **0, 1, 3, 4, 5, 6, 7, 8, 9, 10, 0xb**
  (STA-only for ≥4) [V]. State 2 is therefore a duplicate/reserved "up" row.

## 3. The STA table (16 states × 13 events) — for contrast

Only the rows the code actually installs (all other entries NULL):
state 1 = `hmac_sta_up_rx_mgmt` (type 0); state 4/6 type 7 = `hmac_sta_wait_join`;
state 5/6 type 0 = `hmac_sta_not_up_rx_mgmt`; state 7 type 8 = `hmac_sta_wait_auth`;
state 8 type 0 = `hmac_sta_wait_auth_seq2_rx` (+ type 3 = `hmac_sta_auth_timeout`);
state 9 type 0 = `hmac_sta_wait_auth_seq4_rx`; state 10 type 9 = `hmac_sta_wait_asoc`;
state 11 type 0 = `hmac_sta_wait_asoc_rx` (+ type 3 = `hmac_sta_wait_asoc_timeout`);
plus type 6 = `hmac_scan_proc_scan_req_event_exception`, type 12 = sched-scan handler in
several rows [V]. STA event types used by callers: 0 (rx mgmt), 3 (timeout), 4 (TBTT),
6 (scan), 7 (join), 8 (auth), 9 (asoc), 0xa (remain-on-channel), 0xc (sched scan) [V].

## 4. Transition sources (who calls `hmac_fsm_change_state`)

| caller | new states | context |
| --- | --- | --- |
| `hmac_config_start_vap_ap` `0x16d8c0` | **3**, then **1** (on protocol/scan ok) | AP start (`cfg80211.start_ap` path) |
| `hmac_config_change_vap_state` `0x16ce48` | 1 | userspace/WAL forced restart |
| `hmac_config_down_vap` `0x16decc` | 0 | AP down / stop_ap |
| `hmac_start_bss_in_available_channel` `0x58214` | 1, on `0x0065` failure 0 | band/BSS start |
| `hmac_config_check_potocol_status` `0x16cca4` | 0 | protocol-state check failed |
| `hmac_sta_*` / `hmac_scan_*` / `hmac_psta_*` / `hmac_handle_*` | 4,5,6,7,8,9,10,0xb,3 | STA-mode only — **not AP** |
| `hmac_del_user_post_proc` `0x9d928` | 4 | STA user teardown |

[V — full caller census in `evidence/callgraph.txt`]

## 5. What each AP transition sends (HCC message list)

`hmac_fsm_change_state(vap, new)` body [V]:

```
if (new == 1 && vap->mode == 2)                     // AP UP edge only
    err = hmac_chan_follow_reset_channel(vap);      // sends g0 id1 key 0x0124, len 4
    // (on err != 0: log only; state change still skipped? no -- see note)
mac_vap_state_change(vap, new)                      // vap+0xfb6 = new
hmac_config_vap_state_syn(vap, 1, &new)             // g0 id1 key 0x0073, len 1
if (new == 1 && vap->mode != 1)   ... // AP: nothing more (STA: 20 s ip-addr timer)
if (new == 4 && vap->mode == 1)   hmac_config_sta_update_rates(...)
```

Note on the AP-UP branch: when `hmac_chan_follow_reset_channel` returns non-zero the
decompiler shows the error log only; when it returns 0 the `else` branch (state change +
`0x0073`) runs. So a *successful* channel-follow is a precondition for the AP-UP state
sync [V decompile; [I] on exact control flow].

`hmac_chan_follow_reset_channel` `0x86f64`: `hmac_check_ap_channel_follow_sta` decides
`{new_chan, new_bw}`; if different: `hmac_band_set_channel_and_bandwith`,
`hmac_multiap_report_chn_switch`, **`g0 id1 key 0x0124` len 4
`{chan, band, bandwidth, 0}`**, then `hmac_40M_intol_sync_data` + `hmac_vap_sync_update` [V].

`hmac_config_start_vap_event(vap, 1)` `0x16b7fc`: **`g0 id1 key 0x0065` len 12**
`{start=1, vap->mode, vap->band, vap->bandwidth, cookie = *(u32*)(vap+0x414)}` [V].

`hmac_chan_start_bss` `0x58368` (the band start worker, reached from
`hmac_start_all_bss_of_band` `0x1403b0`): `hmac_chan_tx_cali_sync` →
**`g0 id1 key 0x07E8` len 1 `{band}`**, `hmac_sta_sync_vap`, then
`hmac_start_bss_in_available_channel` `0x58214`:
`mac_vap_init_rates` → `(vap,1)` → `hmac_config_start_vap_event(vap,1)` →
`hmac_vap_set_bssid` → `hmac_send_rsp_to_sme_ap` (**no-op stub!** `0xa8d74`) →
`hmac_vap_sync_update` → up; failure → `(vap,0)` [V].

## 6. Full AP lifecycle diagram (messages on the arrows)

```
 [cfg80211.start_ap: wal_cfg80211_start_ap]
   g0 id1 0x0124 {chan,band,bw,0}        (per-band channel)
   g0 id1 0x0005 {ssid}
   g0 id1 0x006D {auth-mode}             (WAL-only carrier; no g0 table row)
   g0 id1 0x0127 {AP config, 156B}
   g0 id1 0x0065 {1,...,cookie}
        |
        v
  +-- 0 INIT ---------------------------------------------------------------+
  |        | hmac_config_start_vap_ap                                       |
  |        |   g0 id1 0x0073 {3}                                           |
  |        v                                                               |
  |   3 AP-WAIT-START ----------------(type 4, event=radar)----------------+--> hmac_ap_wait_start_misc
  |        | protocol + scan + channel checks ok                            |
  |        |   hmac_chan_follow_reset_channel: g0 id1 0x0124 {ch,band,bw,0}|
  |        |   mac_vap_state_change(1);  g0 id1 0x0073 {1}                 |
  |        v                                                               |
  |   1 AP-UP  ..........................................................   |
  |     | type 0: hmac_ap_up_rx_mgmt        | type 4: hmac_ap_up_misc      |
  |     |   auth rx  -> auth handler (0x4dc50)                             |
  |     |       -> EXISTS-node add                                        |
  |     |       -> auth rsp encap (0xa03dc) + mgmt TX                      |
  |     |   assoc rx -> user_add (g0 id7) + cap/config family              |
  |     |       -> assoc rsp encap (0x9f148) + mgmt TX (0x4d11c)          |
  |     |       -> asoc_state 0x07D2, user_info 0x07D1, keys 0x07D4        |
  |     |       -> rates 0x07D5, alg g0 id8, connect notify g0 id5        |
  |     |   disassoc/deauth rx -> user_del                                 |
  |     |                                                                  |
  |     | hmac_chan_start_bss: g0 id1 0x07E8 {band}                        |
  |     | hmac_start_bss_in_available_channel:                              |
  |     |   (vap,1) -> 0x0073 {1};  g0 id1 0x0065 {1,mode,band,bw,cookie}  |
  |     v                                                                  |
  |   AP-UP steady (beacons, assoc/auth served)                            |
  |        | hmac_config_down_vap / wal_cfg80211_stop_ap                   |
  +--------+-> g0 id1 0x0073 {0} -> 0 INIT                                 +
```

## 7. The exact state-sync message (decoded header) [V]

`hmac_config_send_event(vap, key, len, body)` → `hmac_config_alloc_event` (module `0x5714c`, Ghidra `FUN_0006714c`)
→ `hcc_msg_alloc(len+0x10, 0)`; all multi-byte fields are native-endian u16:

```
offset  field
  0     (msg ver << 4) | flags (low nibble preserved)
  1     (chip_id << 4) | (dest/resource low nibble)
  2     vap id byte 1 (vap[1])
  3     vap id byte 0 (vap[0])
  6..7  u16 message key           (0x0073 for vap state)
  8..9  u16 payload length        (1 for vap state)
 10..11 pad
 12..   payload                  ({state} for 0x0073)
```

Carrier = **HCC group 0, message id 1**. The firmware's `0x0073` worker
(`CA 0x84920`, [V\*] `../wifi-vendor-assoc` §2.2) writes the VAP FSM state and, for
state 4, runs the per-VAP start `CA 0x971D8` (+band start `CA 0xB1E60`). **On the AP
path the vendor sends states 1 and 3** (never 4): the AP-UP value for the firmware is
**1**, reached after 3 [V].

## 8. Stock send counts (why the state byte matters)

`../wifi-vendor-cmds` T3 measured, on a 104 s stock capture, `0x0073` n=4 with the state
values observed 1/4/7 (a mix of the AP VAP's up/down and the two STA VAPs' states) and
`0x0069` n=7, `0x0000` n=2 [V\*]. Our ladder's single fixed state byte cannot reproduce
that sequence; it must be driven from a state machine (or hard-coded per event) exactly
as above.
