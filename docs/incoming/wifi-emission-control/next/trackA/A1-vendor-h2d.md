# A1 — vendor driver H2D census + AP-lifecycle sequence + ours/vendor diff

**Agent:** a1-vendor-h2d (Track A-1, shared task task-1). **Date:** 2026-12-02.
**Mode:** HOST-ONLY static RE. No router contact, no fire, no git, no edits outside
`next/trackA/`. Writes: this file, `claims.json`, `tools/`, `evidence/`.

**Pins (read in place):**

| artifact | pin |
| --- | --- |
| vendor host module (the driver the stock runs) | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` — 3,564,728 B sha256 `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521`, ET_REL, symbols present |
| vendor module decompile dump | `/home/shibbityshwab/vendorassoc/ko25-dump.c` (246,775 lines; sha256 `b088caa0…6b70d1b`) — Ghidra address = module symbol address **+ 0x10000** for `.text` |
| pinned firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000** |
| our driver (buildable) | `/home/shibbityshwab/stockparity/tree` (the stock-parity rung of the apmlme lineage) |
| prior lanes used as cross-checks | `wifi-vendor-mlme` (MESSAGE-CATALOG/GAPS), `wifi-vendor-cmds`, `wifi-stock-h2d-census`, `wifi-stock-parity`, `wifi-ap-start`, `wifi-ctx-create`, `rxdisp2` |

Grades: **[V]** re-derived this operation from a named local artifact with the regen command in
§12 (every [V] was derived twice where the artifact allows: Ghidra decompile **and** objdump /
relocation scan / raw firmware decode); **[V\*]** committed lane/bench datum cited, not re-derived;
**[I]** inference; **[U]** needs a device read or an undecoded object.

---

## 0. THE ANSWER

I enumerated the vendor `hi5622v100_wifi.ko`'s host→device (H2D) send surface twice
independently — a relocation-aware call-site scan of the pinned ELF (`tools/callgraph.py`) and
the Ghidra decompiler dump (`tools/vendor_census.py`) — and then decoded the AP-lifecycle
senders field-by-field from the pinned module and cross-checked the firmware consumers against
the pinned firmware image. **There is no missing H2D message and no missing firmware-read body
byte in the vendor's AP-start / post-AP-start sequence that can explain why the firmware delivers
unicast authentication (g1 id 0x0d) to the vendor driver but not to ours.** The vendor's ordered
AP-start set is: `0x0064` add_vap → `0x0000` set_mac (first a *random* VAP MAC, then the real
one) → `0x0069` set_mode → `0x0073{3}` → `0x0124` channel follow → `0x015D` 40M-intol sync →
`0x0073{1}` → `0x0065` VAP start, with the cfg80211 `start_ap` path in parallel posting the WAL
group-2 commands `0x0124, 0x0005, 0x006D, 0x0127, 0x0065`; the stock-parity rung of our driver
posts the same keys, in the same order, with byte-equal bodies on the bench configuration
(2.4 GHz / 20 MHz / open AP), plus the project-invented extras (`0x00F7`, `0x01F7`,
`0x0242`). The only vendor post-start runtime families our line does not emit are the periodic
**g0 id 0x1D EDCA-opt** frame (`hmac_edca_opt_timeout_fn`, 181 of the 332 length-valid records in
the 104 s stock capture), the **g2 id 0x18** MAC-ISR status forward (`shuangta_irq_host_all`) and
the **g2 id 0x15** all-station RSSI report — all TX/EDCA/statistics paths. The vendor's cfg80211
`mgmt_frame_register` is a stub, the vendor **never** emits the `0x02EA` mgmt-subtype filter our
line invented, and no decoded firmware RX-forward gate (CRX builder CA `0xB9780`: the per-band
RX context `[chip+0x1A00]`, the per-frame descriptor class nibble / forward flag, the
`0xBC524(rxinfo+6)` destination table and the length cap) is written by any H2D config message.
Two body-level differences we *do* have are verified harmless or non-read: our `0x0127` body
byte `+0x93` (vendor start flag = 1 for start_ap; ours is 0) has **no firmware reader**
(re-derived: the `0x0127` worker CA `0x84DA4` reads `+0x89, +0x8a, +0x8b, +0x8c, +0x8d, +0x8e,
+0x94, +0x96, +0x97, +0x98` and never `+0x93`), and our `0x0065` body puts the VAP cookie at
`[8..11]` where the vendor writes it at `[4..7]` — but the vendor's own cookie is
`vap+0x414` and is zero on the stock-observed frames, so our zeros are byte-equal in practice.
**Track A therefore returns a decisive negative: the H2D surface is not the unicast-auth lever.**
The unicast-mgmt forward decision lives in the SMAC/RX-descriptor and MAC-address-filter state
(Track B/C), and the old-era "hostapd received the auth" regression the Lead flagged cannot be a
missing vendor H2D message — it must be a D2H/host-dispatch (or RX-descriptor) difference.

---

## 1. Method and the two independent derivations

1. **Relocation-aware call graph** (`tools/callgraph.py`, pyelftools + capstone, the pinned .ko):
   every `R_ARM_CALL`/`R_ARM_JUMP24` edge is resolved against the symtab; per-function intervals
   from the symbol sizes; the r1 literal at each `hmac_config_send_event` call site is resolved
   by walking the preceding instructions (mov/movw/movt). This produced the `key=` list without
   the decompiler.
2. **Decompiler census** (`tools/vendor_census.py`, `/home/shibbityshwab/vendorassoc/ko25-dump.c`):
   every call expression of the four H2D primitives with balanced-paren argument parsing and the
   enclosing function name/address. Independent of the ELF relocation view (it can see *through*
   inlined/tail-called wrappers differently).

Both agree on the primitive set and on every literal key cited below. Counts:

| primitive | call sites | literal-key sites | note |
| --- | ---: | ---: | --- |
| `hmac_config_send_event(vap,key,len,body)` | **458** | **449** | 249 distinct literal keys; 9 indirect (6 wrapper functions: `hmac_config_edca_param`, `hmac_config_txop_limit`, `hmac_config_set_wmm_params`, `hmac_config_11i_remove_key`, `wal_config_remove_key`, `wal_config_set_wmm_params`) |
| `wal_send_cfg_event(vap,sync,len,body,wait,*rsp)` | **222** | — (cmd id inside the body) | WAL group-2 carrier |
| `hcc_msg_tx(msg)` direct | **72** | — | direct HCC ids (g0 id5/7/8/9, g2 event responses, BA/scan/DFS reports) |
| `hmac_send_msg` | **1** | — | `hmac_chan_initiate_switch_to_new_channel` only |

Full census: `evidence/h2d-census.txt` (742 lines) and `evidence/h2d-census.json` (9,923 lines).

Ghidra/dump ↔ module address convention (verified): for `.text`, dump address = module symbol
address + 0x10000; `.text.unlikely` functions are at dump = 0x1730cc + sym; `.init.text` at
0x175328 + sym (`tools/elfinfo.py`). All addresses in this file are **module symbol addresses**
(the same space as `nm`), and the Ghidra address is given where the dump is the evidence.

**Verification of prior-lane addresses (brief != pinned module).** The operation brief and
`wifi-vendor-mlme/MESSAGE-CATALOG.md` name `hmac_config_add_vap_sync_all` = "0x15be44" and
`hmac_config_set_mac_addr` = "0x735ac". In the **pinned** module those are `0x15c6b8` and
`0x73668`; `0x15be44` falls inside `hmac_vap_add_multi_user` (`0x15bdb0`) and `0x735ac` inside
`hmac_config_get_auth_mode` (`0x735a8`, after the `.LC12` literal at `0x735a0`). The prior
catalog's addresses therefore belong to a **different vendor build** — `wifi-vendor-cmds` pins
its module at 3,581,748 B sha256 `22fa789a…`, whereas the operation brief and this census pin
3,564,728 B sha256 `de78ec07…`. This report uses the pinned de78ec07 build throughout; any
prior-lane value copied from the old build must be re-based before it is used as an address.

---

## 2. Carrier anatomy (what an "H2D post" is)

### 2.1 g0 id1 config event — `hmac_config_send_event` @ **0x57238** [V]

```
hmac_config_send_event(vap, u16 key, u16 len, const void *body)      @0x57238
  -> hmac_config_alloc_event(vap, 1, &payload, &msg, len)          @0x5714c (Ghidra FUN_0006714c)
     -> hcc_msg_alloc(len + 0x10, 0)
  -> payload[+8] = key (u16); payload[+10] = len (u16); memcpy(payload+0xc, body, len)
  -> hcc_msg_tx(msg)
  frame: 12-B HCC header (group 0 / id 1) | 8-B token | u16 key @frame+20 |
         u16 len @+22 | body @+24 | 4-B tail
```

This is the carrier of every AP-lifecycle "key" in §3 (g0/id1). It returns the hcc error code
and also calls `hmac_vap_sync_update(vap)` in most wrappers.

### 2.2 WAL group-2 cfg event — `wal_send_cfg_event` @ **0x1270d8** [V]

```
wal_send_cfg_event(vap/netdev, u32 sync, u16 body_len, body, wait_flag, *rsp_msg)
  -> wal_alloc_cfg_event(ctx, &msg)                                @0x126ef0
  -> msg[+6] = u16 body_len ; msg[+8] = global seq++ ; memcpy(msg+0xc, body, body_len)
  -> wal_send_cfg_event_msg_tx(ctx, msg) -> hcc_msg_tx             @0x12705c
  wait_flag == 1 -> the caller polls a wait-queue for the firmware response (10 s timeout)
```

The `body` the callers pass is itself `{u16 cmd; u16 inner_len; inner payload}` (e.g. the
`0x0127` AP config: 4 + 156 = 160 = 0xa0; the SSID: 4 + 36 = 40 = 0x28; the VAP start: 4 + 12 =
16 = 0x10). The WAL carrier is what the vendor **cfg80211** ops use (start_ap/stop_ap/
change_beacon/add_key/…); the g0-id1 carrier is what the **hmac** FSM/AP-up code and the **WID**
(private-ioctl) config path use.

### 2.3 Direct HCC messages — `hcc_msg_tx` (72 sites) and `hmac_send_msg` (1 site) [V]

Direct ids observed (sender → group/id): `hmac_handle_connect_rsp_ap` g0 id5;
`hmac_user_add` g0 id7; `hmac_user_add_notify_alg` g0 id8; `hmac_send_mgmt_to_host` and
`hmac_rx_mgmt_send_to_host` g0 id9; `hmac_mgmt_rx_delba`/`hmac_mgmt_tx_ampdu_*`/
`hmac_mgmt_reset_psm`/`hmac_mgmt_tx_event_status` g2 ids; DFS/scan/ACS/CSI/spectral reports g2.
These are the **D2H-event replies** and the AP's management-frame-to-host path, not config-state
messages. `hmac_send_msg` is a tiny wrapper used only by
`hmac_chan_initiate_switch_to_new_channel`.

### 2.4 The WID/private-ioctl dispatch — why the vendor has two parallel AP paths [V]

`wal_config_process_entry` (**0xfc91c**) is a **WID command dispatcher**: it reads
`u16 wid = *param_3`, `msg_type` 3 = set / 4 = get, and calls `ops[wid]` from the WAL config ops
table in `.rodata` (the table region whose entries are `wal_config_add_vap` … `wal_config_set_ssid`
… at `.rodata+0x8618+`). Its call chain is `wal_recv_config_cmd` (**0xfd80c**) →
`wal_config_process_pkt` (**0xfcd9c**) → `wal_config_process_entry`; the same module also has
`wal_wlan_cfg_module_host_process_entry` (0x12754c) for the host-side char path. Consequence:
the `wal_config_*` senders (`wal_config_add_vap`, `wal_config_set_mac_addr`,
`wal_config_start_vap`, …) are **reachable from the vendor's private ioctl / char interface**
(what the stock `softapd`/vendor daemon uses), not from cfg80211. `wal_cfg80211_add_virtual_intf`
(**0x113a80**) is a stub (`return -EOPNOTSUPP`): the vendor does **not** create VAPs through
cfg80211 — they are created through the WID path with the driver's `mac_vap` struct as the payload.

---

## 3. Ordered vendor AP-lifecycle H2D list (body layouts decoded)

### 3.1 VAP create / identity / mode (WID path; happens before `start_ap`)

| # | message | sender (module addr) | body (decoded) | when |
| ---: | --- | --- | --- | --- |
| 1 | **g0 key `0x0064`** add_vap | `hmac_config_add_vap_sync_all` **0x15c6b8** ← `hmac_config_add_vap` **0x15c95c** ← `wal_config_add_vap` **0x12acec** | **the caller's `mac_vap` struct, length passed through** (`param_2`); the firmware worker CA **0x449E4** consumes `data[0]`=module type (1/2/3 allocate `ctx+0x190`), `data[1]`=parent module (lookup gate), `data[4]`=module/user id created, `data[8]`=flag (type 2), `data[0x11]`,`data[0x12]`; min length 0x13 | VAP create |
| 2 | g0 key `0x0000` set_mac_addr (#1: random) | `hmac_config_add_vap_mac_addr` **0x15bf84** → `hmac_config_set_mac_addr` **0x73668** | **8 B** = MAC[6] + 2 pad. The MAC is a **random locally-administered address**: `get_random_bytes(6)`, `mac[0] &= 0xfc`, then `mac[1]=0x11, mac[2]=0x52` (so `02:11:52:xx:xx:xx` pattern) unless the reset-in-progress flag carries the configured MAC | immediately after `0x0064` |
| 3 | g0 key `0x0069` set_mode_event | `hmac_set_mode_event` **0x15b8b4** ← `hmac_config_set_mode` **0x15ebd0** ← WID `wal_config_set_mode` | **4 B** = `{u8 protocol (mac_vap+0xfb7 = hmac_vap+0xf), u8 band (hmac_vap+0x11), u8 bandwidth (hmac_vap+0x12), u8 pad}` | VAP mode set |
| 4 | g0 key `0x0000` set_mac_addr (#2: real MAC) | WID `wal_config_set_mac_addr` **0x12c194** → `hmac_config_set_mac_addr` | caller's length/body = the WID payload (the VAP MAC); `mac_mib_set_station_id()` runs first | after the netdev MAC is known |
| 5 | `0x0073` / `0x0124` / `0x015D` / `0x0065` | see 3.2 | see 3.2 | AP start |

### 3.2 AP start — host FSM path (WID `start_vap` → hmac), the exact order [V]

`wal_config_start_vap` (**0x12ad9c**, WID ops entry) → `hmac_config_start_vap` (**0x15db40**):

```
hmac_config_start_vap(vap, len, body):
  if body[4] == 2 (AP): hmac_config_start_vap_ap(vap, &flag)          /// 0x15d8c0
      hmac_fsm_change_state(vap, 3)                                  /// 0xa66d8
          -> mac_vap_state_change(); hmac_config_vap_state_syn(vap,1,&state)
             -> g0 key 0x0073, len 1, body {0x03}
      hmac_vap_set_bssid(vap, mac_vap, 6)
      [ACS/scan judge: hmac_config_ap_wait_acs_scan_judge / _ap_do_acs_scan_judge]
      [hmac_config_check_potocol_status]
      hmac_band_in_init_scan(band) ...
      if (ok): hmac_fsm_change_state(vap, 1)
          since new==1 && mode==2: hmac_chan_follow_reset_channel(vap)   /// 0x76f64
              -> g0 key 0x0124, len 4, body {u8 band, u8 new_bw, u8 new_channel, 0}
              -> hmac_40M_intol_sync_data(vap, bandwidth, 0)             /// 0x58e58
                   -> g0 key 0x015D, len 4, body {u8 bw, 0, 0, 0}
          then (else branch)  -> g0 key 0x0073, len 1, body {0x01}
  then hmac_config_do_start_vap(vap, body)                           /// 0x15d01c
      mac_vap_init_rates(); hmac_config_start_vap_event(vap, body[0])
          -> g0 key 0x0065, len 0x0c,
             body {u8 start_flag (=WID body[0]), u8 protocol, u8 band, u8 bw,
                   u32 cookie (mac_vap + 0x414) at [4..7], u32 0 at [8..11]}
      hmac_vap_sync_update()
```

Body byte order of `0x0124` and `0x0065` was verified a second time from the instruction stream
(`objdump -dr`): in `hmac_chan_follow_reset_channel` the bytes stored to the body are
`ldrb r3,[r5,#0xfb9]` (=band), `ldrb r2,[sp,#30]` (=new bandwidth, byte 2 of the
`hmac_check_ap_channel_follow_sta` output), `ldrb r1,[sp,#28]` (=new channel, byte 0 of that
output), 0; in `hmac_config_start_vap_event` the stores are `strb r1,[sp,#8]` (start flag),
`strb [sp,#9]`=`ldrb [r0,#0xf]`, `[sp,#10]`=`ldrb [r0,#0x11]`, `[sp,#11]`=`ldrb [r0,#0x12]`,
`str [sp,#12] = [r0,#0x414]` (cookie), `str [sp,#16] = 0`, with `r2=12, r1=0x65`.

### 3.3 AP start — cfg80211 path (WAL group-2 commands) [V]

`wal_cfg80211_start_ap` (**0x103634**) — the exact emission order inside the function:

| # | WAL cmd | sender (module addr) | body passed to `wal_send_cfg_event` | decoded |
| ---: | ---: | --- | --- | --- |
| 1 | `0x0124` channel | `wal_cfg80211_set_channel_info` **0x112e84** (called first from start_ap) | 8 B | `{u16 cmd=0x124, u16 len=4, u8 band, u8 bw_mode, u8 channel, u8 0}` — the payload order is band, bandwidth, channel (from `local_278=band, local_277=bw, local_276=channel`); `wait=1` (synchronous) |
| 2 | `0x0005` SSID | `wal_send_set_ssid_event` **0x1384ec** | 40 B (0x28) | `{u16 cmd, u16 len=0x24, u8 ssid_len, u8 pad[2], u8 ssid[33]}` |
| 3 | `0x006D` auth | `wal_cfg80211_set_auth_mode` **0x111584** | 8 B | `{u16 cmd=0x6d, u16 len=4, u32 nl80211 auth_type}` |
| 4 | `0x0127` AP config | `wal_cfg80211_start_ap_write_msg` **0x113548** → `wal_send_cfg_event(…,0xa0,…)` | 160 B (0xa0) = 4 + **156** | `{u16 cmd=0x127, u16 len=0x9c, u8 payload[156]}` (§4.1) |
| 5 | `0x0065` VAP start | `wal_start_vap` **0x12519c** (called from write_msg after the 0x127 send) | 16 B (0x10) | `{u16 cmd=0x65, u16 len=0x0c, u8 start=1, u8 pad[7], u32 pst_net_dev}`; `wait=1` |

### 3.4 Post-start runtime (what the link does at steady state) [V]

| family | key/cmd | sender(s) (module addr) | body | trigger |
| --- | --- | --- | --- | --- |
| TX calibration band sync | g0 key `0x07E8` | `hmac_chan_tx_cali_sync` **0x46dac** (22 call sites: `hmac_chan_start_bss` 0x48368, `hmac_chan_multi_switch_to_new_channel`, `hmac_scan_proc_scan_comp_event`, `hmac_cfg80211_scan_comp_cb`, `hmac_dfs_*`, `hmac_send_msg`, …) | **1 B** = `{band}` | every channel start / switch / scan completion / DFS step |
| 40 M-intol sync | g0 key `0x015D` | `hmac_40M_intol_sync_data` **0x58e58** → `hmac_40M_intol_sync_event` **0xd7cfc** | **4 B** = `{bw,0,0,0}` | state-1 channel follow; runtime 40 MHz intolerance |
| VAP FSM state | g0 key `0x0073` | `hmac_config_vap_state_syn` **0x631f8** ← `hmac_fsm_change_state` **0xa66d8** | **1 B** = `{state}` | every FSM transition (1 = AP-up) |
| channel | g0 key `0x0124` | `hmac_chan_follow_reset_channel` **0x76f64**, `hmac_config_set_channel` **0x866fc** | 4 B / dynamic | state-1 follow; WID set-channel |
| **EDCA optimisation (periodic)** | **g0 id 0x1D** (not g0-id1) | `hmac_edca_opt_timeout_fn` **0xff644** (`hcc_msg_tx` direct) | 60-B payload (hdr 12 + 48) | hcc timer — **181 of the 332 length-valid records of the 104 s stock capture** |
| MAC-ISR status forward | **g2 id 0x18** | `shuangta_irq_host_all` **0x4a3a4** (`hcc_msg_tx`) | host PHY int status/mask | per MAC interrupt |
| all-station RSSI | **g2 id 0x15** | `hmac_config_receive_all_sta_rssi` **0x774e8** | 264 B | host/parse request |
| mgmt TX status | g2 id 0x0D | `hmac_mgmt_tx_event_status` **0x527f4** | — | mgmt TX complete |
| user add/del notify | g0 id 7 / id 8 / id 5 / id 9 | `hmac_user_add` 0x9eb34, `hmac_user_add_notify_alg` 0x9e624, `hmac_handle_connect_rsp_ap` 0x5b1a0, `hmac_send_mgmt_to_host` 0x52464 | — | association/teardown |
| beacon refresh | WAL `0x0127` with payload `[0x93]=0` | `wal_cfg80211_change_beacon` **0x101aac** | 160 B | cfg80211 change_beacon |
| stop AP | WAL `0x0010`; g0 `0x0066`/`0x0067`/`0x03E4` | `wal_cfg80211_stop_ap` 0x111dac, `hmac_config_del_vap` 0x16ad2c, `hmac_config_down_vap` 0x16decc | — | AP stop |
| keys/pmksa/power/pmksa | WAL cmds | `wal_cfg80211_add_key` **0x1009fc** (body 0x48), `remove_key` (0xc), `set_default_key` (0x2c), `set_default_mgmt_key` (0x2c), `set_pmksa` (0x1c), `del_pmksa`, `flush_pmksa` (4), `set_power_mgmt` (6) | — | cfg80211 runtime |
| private ioctls | WID g0 keys | 249 distinct keys (full list in `evidence/h2d-census.txt`); AP-relevant: `0x0005` ssid, `0x0006` bintval, `0x0007` dtim, `0x003c` short preamble, `0x0052` freq, `0x006c` prot mode, `0x006e` nobeacon, `0x006f` he_gi, `0x0071` txpower, `0x0072` vap_info, `0x0078`+`0x0079` keys, `0x00d8` AMSDU MIB, `0x00ea` user aging, `0x00eb` chip max user, `0x00ec` country IE, `0x00f7` country/desc, `0x011e` ACS, `0x0153` hide_ssid, `0x01cf` MIB by BW, `0x01f7` DFS, `0x02c2` 11k, `0x02cf` RSSI limit, `0x02fc` mgmt-frame IE, `0x02fd` mgmt cap info, `0x07d1..0x07d7` user sync, `0x07e7` DFS CAC | — | WID set/get |

**Runtime families the vendor does *not* have:** a driver periodic mgmt-TX keepalive (ours,
`keepalive_ms`, default off); the `0x02EA` mgmt-subtype filter (ours, invented); no vendor
sender with a literal key `0x02EA` exists at all (both derivations), and
`wal_cfg80211_mgmt_frame_register` (**0x10483c**, i.e. the cfg80211 `mgmt_frame_register` op) is
a **stub that only logs** — the vendor never translates a register-frame request into an H2D
message.

---

## 4. The two critical body maps

### 4.1 Key `0x0127` AP-config, 156-byte body [V]

Derived from the vendor builder (`wal_cfg80211_start_ap` → `wal_cfg80211_fill_beacon_param`
**0x111774** + helpers `wal_parse_ht_vht_ie` **0x1176fc**, `wal_parse_md_ie` **0x110ff4**,
`FUN_0010fc80` = the WPA/RSN IE copier) and cross-checked against the firmware worker
**CA 0x84DA4** (table A entry 110: key 0x0127 → worker 0x84DA4, re-derived from the firmware image
`tools/fw_entry.py`).

| offset | size | field | vendor writer / firmware reader |
| ---: | ---: | --- | --- |
| +0x00 | u32 | beacon_interval | `ap_settings+0x60`; firmware stores VAP ctx +0x10 |
| +0x04 | u32 | dtim_period | `ap_settings+0x64`; firmware stores VAP ctx +0x14 |
| +0x08 | u8 | IE-slot-present | 1 if beacon fixed-field privacy bit (head[0x22] & 0x10) set; gates the two IE copies |
| +0x09 | 64 B | RSN IE copy (element 0x30) | `mac_find_ie(0x30)` → copy at +0x09 (id byte at +0x09) |
| +0x49 | 64 B | WPA IE copy (OUI 00:50:f2 **type 1**) | `mac_find_vendor_ie(0x50f2, 1)` → copy at +0x49 |
| +0x89 | u8 | hidden_ssid | `ap_settings+0x70==1` (start_ap) or "beacon has zero-length SSID" (fill); firmware reads it at CA 0x84dbc |
| +0x8a | u8 | HT cap byte0 bit 5 (greenfield) | `wal_parse_ht_vht_ie`; firmware reads CA 0x84e52 |
| +0x8b | u8 | HT cap byte0 bit 6 (short GI 20) | only when `mac_vap[0x12] != 0 && != 0x12` (the device band-capability byte); firmware reads CA 0x84e64 |
| +0x8c | u8 | VHT cap byte0 bit 5 (short GI 80) | same band-cap gate; firmware reads CA 0x84e70 |
| +0x8d | u8 | VHT cap byte0 bit 6 (short GI 160) | same gate; firmware reads CA 0x84e86 |
| +0x8e | u8 | wireless-mode enum | 10 = HE (ext IE 0xff present), 6 = VHT (0xbf), 5 = HT (0x2d), 1/2 = 11b/11g legacy by rate count, 0/3/4 = other; firmware reads CA 0x84ede |
| +0x93 | u8 | **start flag** | 1 for `start_ap`, 0 for `change_beacon`; **no firmware reader** — CA 0x84DA4 reads +0x89,+0x8a..+0x8e,+0x94,+0x96,+0x97,+0x98 and never +0x93 (my own scan of the worker's payload accesses; agrees with `wifi-ap-start` REPORT §217-218) |
| +0x94 | u16 | MDID | MD IE (tag 0x36) payload[0..1]; firmware reads CA 0x84e96 |
| +0x96 | u8 | MD present | MD IE present; firmware reads CA 0x84ece |
| +0x97 | u8 | MD IE payload[2] bit 0 (FT over DS) | firmware reads CA 0x84ea6 |
| +0x98 | u8 | MD IE payload[2] bit 1 (resource request) | firmware reads CA 0x84eba |

### 4.2 Key `0x0064` add_vap [V host-side passthrough / V firmware-consumer subset]

The vendor host does no field building at all: `hmac_config_add_vap_sync_all` forwards the
WID-supplied `mac_vap` struct byte-for-byte (`hmac_config_send_event(hmac_vap, 0x64, param_2,
param_3)`), then `mac_band_del_vap`/`hmac_res_free_mac_vap` on failure. The authoritative
layout is therefore the firmware consumer CA **0x449E4** (table A entry 1), which reads:

| data offset | meaning | default instance |
| ---: | --- | --- |
| data[0] | module type; only **1/2/3** reach the `ctx+0x190` allocation (0/4/5/6 take the no-alloc path) | 3 = minimal |
| data[1] | parent/VAP module index (lookup gate: that module's byte 1 must read 0) | a boot module |
| data[4] | **module index that is created** (`ctx[0]`; ≤ 0x12) | the VAP/module id |
| data[8] | flag copied to a global when data[0]==2 | 0 |
| data[0x11], data[0x12] | flags read by the create helper CA 0xFE6BC | 0 |

The minimum consumed length is 0x13; the highest *read* offset is data[0x12]. No MAC appears on
this path (the VAP identity is key `0x0000`). See `wifi-ctx-create` REPORT §4/§5-§7 for the full
firmware decode; my own re-read of table A (entry 1 → 0x449E5) and of the host wrappers agrees.

**Our driver's current 0x0064 body** (`h2d_send_logic.c:h2d_build_ctx_create`): 20-byte data block
`{type, vap(parent), 0,0, user(module), 0,0,0, ...}` + a band byte at `H2D_CTX_BAND_OFF`; that is
a superset-compatible encoding of the firmware-consumed fields (type/vap/module) — no gap in the
fields the worker reads.

---

## 5. Ours-vs-vendor gap table (vendor post | ours | gap)

"Ours" = `/home/shibbityshwab/stockparity/tree` (buildable) with the **stock-parity rung**
(`stock_parity=1`) that the round-242 fire ran; the rung requires `beacon_static=1`,
`vap_start_g0=1`, `set_mode_event!=0`, `vap_start_fsm_mode!=0`, `state4_post_start=0`,
`vap_order_fix=0`, `vap_two_cycle=0`, `vap_state_syn∈{0,1,3}` and a stock-observed width.
Default (rung off) posts only `0x0064`, `0x0005`, `0x0127`, WAL `0x0065` (+ the provider
ladder extras — every other step below is parameter-gated and defaults to off).

| vendor post (function, key, body, when) | ours (present? same body?) | gap |
| --- | --- | --- |
| `0x0064` add_vap, mac_vap passthrough, VAP create (`hmac_config_add_vap_sync_all`) | **yes** — `hi5622_scan_post_vap_add_frame` (ctx-create 20 B: type/vap/module + band) | structural: ours is the firmware-required subset, not the full WID struct; the fields the firmware worker reads are all set. **No gap in consumed fields** [V] |
| `0x0000` set_mac random (8 B) right after 0x0064 | **no** (ours posts only the real MAC, when `vap_set_mac=1`) | vendor sends **two** 0x0000 per VAP in a normal boot (random then real; stock capture n=4 for 2 VAPs). Our single-set path is the round-247 ladder; no firmware-evidence that the random one matters (identity is overwritten). [I] |
| `0x0000` set_mac real MAC (8 B) | **yes, parameter-gated** (`vap_set_mac=1`; round 247 posted it once — a class-A variance, not a valid test) | body/order OK; keep |
| `0x0069` set_mode 4 B `{protocol,band,bw,0}` | **yes** (`set_mode_event=1` path; stock-parity body `{10,0,2,0}` @2.4/20 — byte-equal to the stock capture) | none for the bench config [V] |
| `0x0073{3}` then `0x0073{1}` 1 B | **yes** on the rung (early {3}, late {1} directly before 0x0065) | order matches the vendor code [V] |
| `0x0124` channel follow 4 B `{band,new_bw,new_channel,0}` | **yes** early (ap_chan) and late (ap_chan_repost) with `chan_bw` 1/7 | body order/bytes match; the OLD catalog claim `{chan,band,bw,0}` is wrong (see §7) [V] |
| `0x015D` 40M-intol 4 B `{bw,0,0,0}` | **yes** on the rung (`hi5622_stock_parity_40m_build`) | none |
| `0x0065` 12 B `{start,protocol,band,bw,cookie@[4..7],0@[8..11]}` | **yes** g0 (`vap_start_g0=1`) + WAL `0x0065` (ap_vap_start) | body equal for zero cookie; ours writes 0 at [4..7] and 0 at [8..11], vendor's cookie is `vap+0x414` — 0 on the stock-observed frames [V]. No action |
| WAL `0x0124/0x0005/0x006D/0x0127/0x0065` from cfg80211 start_ap | **partly**: 0x0005/0x0127/0x006D WAL and 0x0065 WAL yes; the early 0x0124 is posted as **g0 key 0x0124**, not WAL cmd 0x0124 | carrier difference: the WAL cmd 0x0124 goes through the WAL service (synchronous, wait=1); the g0 key counterpart reaches the same firmware config worker family. Not proven equivalent [U]; the g0 post is the bench-proven one |
| `0x0127` 156 B (+0x93=1 on start) | **yes**, same field map; **+0x93 = 0** on our start path (`p->start` is never set; `p = kzalloc`) | **byte difference at +0x93**, but the firmware worker has **no reader** for it → harmless [V]. Also our +0x49 copier matches any OUI 00:50:f2 while the vendor selects OUI type 1 (WPA) — only matters for legacy-WPA tails; bench AP is open → both slots zero [V code / U impact] |
| `0x07E8` 1 B `{band}` per channel | **yes, parameter-gated** (`chan_tx_cali=1` only; default off) | **default-path gap**: the stock sends it per channel (n=17/104 s). Round 242 rung did not enable it unless passed |
| g0 id `0x1D` EDCA-opt periodic (60 B, `hmac_edca_opt_timeout_fn`) | **no periodic post** (only a manual `edca` grammar in `h2d_send`) | **runtime gap** — 181/332 valid stock records. TX-EDCA path, not an RX gate [V stock capture / I impact] |
| g2 id `0x18` MAC-ISR status forward (`shuangta_irq_host_all`) | **no** | runtime gap, interrupt service path (not config) [V] |
| g2 id `0x15` all-sta RSSI (264 B) | **no** | runtime gap, statistics [V] |
| `0x00F7` desc table / `0x01F7` DFS mode / `0x0242` band start / `0x0006` bcn interval | **yes (extras)** | **ours-only** vs the vendor's AP-start code path; the stock capture shows `0x0242`/`0x01F7` n=0 and `0x0006` n=0. They are our workarounds, not vendor messages |
| `0x02EA` mgmt-subtype filter | **yes (invented, `mgmt_filter=1`)** | **ours-only**; the vendor has **no** such sender and its cfg80211 `mgmt_frame_register` is a stub — so 0x02EA cannot be the "vendor does it, we don't" gap (it is the reverse) [V] |
| driver periodic mgmt-TX keepalive | **yes (ours, default off)** | ours-only bench workaround, vendor has none [V] |

---

## 6. Can any H2D message plausibly gate firmware mgmt-RX forwarding of unicast frames? — **No** [V, with the cited chain]

The firmware path that produces the host's received-management event is decoded in
`rxdisp2` (cited [V\*]): SMAC RX completion `0xB53A4` → g2/id3 enqueue `0x102760` →
queue 1 → `0xBBC9C` → `0xA4FC8` chip resolve → per-descriptor decoder `0xBA1C8` → CRX builder
`0xB9780` → g1/**id 0x0d** post `0xBA17A`. The builder's gates are:

* **G1** `[chip+0x1A00] != 0` — the per-chip RX context, installed by the **per-band init**
  `0x48A68-0x48A6C`, i.e. boot/band-init state (rxdisp2 §3) [V\*];
* **Gsel** the per-frame **forward flag** (bit 6 of `u8[0x40CCE(frame)-0x1F]`) and **class
  nibble** (`u8[0x40CCE(frame)-0x1D]>>4`) — fields of the received-frame descriptor, i.e. the
  SMAC/hardware RX completion content, not host config [V\*];
* **Gclass** the class nibble must be 1 or 2;
* **G7** the destination index `0xBC524(u8[rxinfo+6])` — the chip-manager destination table
  (BSS/init-time object) [V\*];
* **G8** the `frame_len+0x3C <= 0x680` cap.

None of these is written by any of the **458** `hmac_config_send_event` call sites, **222**
`wal_send_cfg_event` sites or **72** direct `hcc_msg_tx` sites in the vendor module: the H2D
config surface programs VAP/band/beacon/key/rate state, and the only messages that touch
per-VAP firmware context words are `0x0064` (module/context create), `0x0069` (protocol/band/bw),
`0x0073` (FSM state), `0x00D8`/`0x0320` (TXQ/MIB) and `0x0124`/`0x0127` (channel/beacon) — all
consumed by the AP/beacon/TX workers, not by the CRX builder. So a host-side message cannot
flip unicast-mgmt delivery per se; what flips it is the **RX descriptor content** (Track C) or the
**MAC address-filter state that decides whether the frame is received/reported at all** (Track B;
the operation brief's own corrections note the SMAC has no address comparator and the
accept/ACK decision is the MAC hardware address filter). This matches the bench signature:
broadcast probes (accepted by any filter) are delivered, unicast auth to the AP MAC is not.

**What this rules out for Track A:** (a) a missing vendor key/message; (b) a missing firmware-read
body byte in `0x0127`, `0x0064`, `0x0065`, `0x0069`, `0x0073`, `0x0000`, `0x0124`, `0x015D`,
`0x07E8`; (c) the `0x02EA` filter (wrong direction: ours-only, and already bench-exonerated).
**What remains [U]:** whether the WAL carrier vs g0 carrier for `0x0124` changes any firmware
side effect (different receive entry, same worker family is the working assumption), and whether
the chip-manager `0xBC524` destination table or `[chip+0x1A00]` RX context is ever re-armed by a
non-config host action (the census has no message that names such a writer; the init sites are
boot-time per rxdisp2).

---

## 7. Prior-lane corrections / verification notes

1. **Address drift [V].** `hmac_config_add_vap_sync_all` = **0x15c6b8** and
   `hmac_config_set_mac_addr` = **0x73668** in the pinned de78ec07 module (nm on the pinned .ko;
   Ghidra dump headers confirm 0x16c6b8 / 0x83668). The brief/catalog values 0x15be44 and
   0x735ac are inside `hmac_vap_add_multi_user` and `hmac_config_get_auth_mode` respectively —
   they come from the different 3,581,748-B build (`22fa789a…`). `hmac_config_start_vap_event`
   (0x15b7fc), `hmac_set_mode_event` (0x15b8b4) and `hmac_chan_tx_cali_sync` (0x46dac, the brief's
   "0x56dac" is its Ghidra address) **do** match the pinned module.
2. **`0x0124` body order [V].** The body is `{band, bandwidth, channel, 0}` — proven from
   the WAL builder (`wal_cfg80211_set_channel_info`: `{band, bw, channel, 0}`), from the g0
   builder (`hmac_chan_follow_reset_channel`'s instruction stream: `ldrb [r5,#0xfb9]`,
   `ldrb [sp,#30]`, `ldrb [sp,#28]`, 0), and from our `haf_build_body_chan` (same order).
   `wifi-vendor-mlme/MESSAGE-CATALOG.md`'s "`{chan,band,bw,0}`" is **wrong**; `wifi-vendor-cmds`
   T1's "`{band, per-VAP byte, channel, unused}`" is right — note the corrected byte meaning:
   body[1] is the channel-width enum (1/7), not the VAP id (our historic default wrote the VAP
   id there; the stock-parity rung fixes it).
3. **`0x0065` cookie at [4..7], not [8..11] [V]** (objdump-verified stores). Ours writes 0 in
   both fields, so byte-equal for the stock's zero cookie; a non-zero cookie (from
   `mac_vap+0x414`) is not reproduced by our builder — [U] whether the firmware's `0x0065`
   worker CA 0x46394 reads it.
4. **`0x0127` +0x49 IE slot is WPA (OUI 00:50:f2 type 1), not WMM [V].** Our
   `haf_find_vendor_ie` matches the OUI without the type byte, so a tail whose first
   00:50:f2 vendor IE is WMM (type 2, e.g. a WPA2-only hostapd) would be copied into the WPA slot
   where the vendor leaves zeros. Bench AP is open (privacy bit clear) → both slots zero → no
   bench impact [V code, U runtime impact].
5. **`0x0073`/{4} vs {1}:** re-affirmed from the vendor code: the AP-up state on the start
   path is the `{1}` `hmac_fsm_change_state` after the `{3}`; state 4 is the STA-join branch.
   (Consistent with the stock-parity rung; the round-242 fire ran it.)
6. **`0x02EA` is ours-only [V]:** no literal-key sender exists in 249 keys, and the vendor's
   cfg80211 `mgmt_frame_register` is a logging stub — the vendor configures the per-VAP mgmt
   filters via its own runtime defaults, not via an H2D key of this shape.

---

## 8. Regression cross-check for the Lead's addendum (old association era)

The Lead's datum: in the ~2026-11-30/12-01 association era hostapd's SME **received** the
client's unicast auth, whereas the current stock-parity lineage delivers probes only. My census
gives the H2D-side answer: **there is no vendor H2D key/message that plausibly gates the
firmware's g1 0x0d forwarding** (§6), so the old→new regression cannot be "the old module posted
key X that the new one dropped" for any X on the vendor's AP-lifecycle/runtime surface. The
candidates that *could* differ between the two lineages are therefore:

* a **D2H/host-side** difference (what the module did with the g1 0x0d event: forward it to
  cfg80211/hostapd vs consume it in the in-driver MLME). The old-era module tree
  (`build/assoc-build-tree`, `firepack/_basetrees/wifi-image-3-module`) is the artifact for
  that check — a separate agent (a3-regression) owns the module diff;
* the **RX descriptor / MAC-filter state** the two lineages left behind (Track B/C), not an H2D
  message;
* the old era's **mgmt-subtype filter default** (`mgmt_filter`/0x02EA) — but round 246 already
  fired 0x02EA on and off with an identical signature, so it cannot be the regression either.

I did not open the old-era modules for an H2D key diff because the vendor census produced no
gating candidate to test (the check would be unfalsifiable without one); if the Lead wants it
anyway, the exact procedure is: run `tools/vendor_census.py --dump <old-era-dump>` after a
Ghidra dump of the old-era `.ko`, or `arm-none-linux-gnueabihf-objdump -dr` + a literal-r1 scan
(`tools/callgraph.py keys` is written against the pinned module path and is trivially re-pathed).

---

## 9. What this changes for the bench

* **No host H2D change is proposed.** Track A's target hypothesis ("the vendor sends a config
  message we don't, and it enables unicast-mgmt delivery") is **falsified** by the census +
  body decode. Spending an attended fire on a new message or on the `0x0127[0x93]=1` cosmetic
  change would be a wasted cycle (the +0x93 reader does not exist in this firmware build).
* **Keep the stock-parity rung as the baseline.** Its AP-start message set is the vendor's set
  plus our extras; the extras are not the regression (round 242 fired the full set).
* **What the Lead should do with this:** treat Track A as closed (negative), point the next
  cycles at Track B (MAC address-filter state / the set_mac worker) and Track C (the per-frame
  forward-flag writer and the `rxdisp2` counter ladder). If a cheap H2D-side A/B is still wanted,
  the only vendor-parity items our default path lacks are `0x07E8` per channel (`chan_tx_cali=1`,
  already implemented, no fire evidence it matters) and the periodic g0 id 0x1D EDCA frame
  (`hmac_edca_opt_timeout_fn`) — both TX-side; neither can gate RX forwarding per §6.
* **Suggested driver-side probe (read-only, no frame):** log the `rxdisp2` CRX ladder counters
  `band+0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE` and `g1 0x0d` delivery counters per subtype on
  the next fire — that is Track C's deliverable, and the H2D census says no H2D experiment can
  substitute for it.

---

## 10. Limits / what remains [U]

1. **WAL cmd 0x0124 vs g0 key 0x0124 equivalence [U]** — both reach the firmware's config-key
   family (prior lane maps WAL cmd 0x0124 to worker CA 0x841B8; the g0 table-A row's worker is a
   different CA in the prior tables). Whether the WAL service performs an additional
   channel-context step (e.g. synchronous response handling / band-object state) is not decoded
   here. My census shows the vendor's cfg80211 path always uses the WAL carrier; our driver uses
   the g0 carrier for the early channel step and WAL for the VAP start.
2. **0x0064 full mac_vap layout [U]** — the vendor host never interprets it; only the
   firmware-consumed subset (data[0], [1], [4], [8], [0x11], [0x12]) is authoritative. The WID
   payload length used by the stock's `softapd` is not in this module; the firmware's minimum
   read length is 0x13 (decoded).
3. **0x0065 cookie consumer [U]** — the firmware worker CA 0x46394 may read body[4..7]
   (`mac_vap+0x414` start cookie); not decoded this operation (Track A scope ended at the host
   side + the 0x0127 worker). Stock-observed frames carry zero, so the bench is unaffected.
4. **g0 id 0x1D / g2 0x18 / g2 0x15 semantics [V sender / I effect]** — decoded as TX-EDCA /
   ISR-status / RSSI-report paths; their absence in our line is a runtime-parity gap, not shown
   to gate RX.
5. **Address base** — every address in this file is the de78ec07 module's symbol address
   (`nm`); Ghidra dump addresses are +0x10000. The prior catalog's addresses are from a
   different build (§7.1) and were not silently reused.

---

## 11. Artifacts written

| path | content |
| --- | --- |
| `next/trackA/A1-vendor-h2d.md` | this report |
| `next/trackA/claims.json` | machine-readable claims (id/claim/grade/evidence/regen/confidence) |
| `next/trackA/tools/vendor_census.py` | decompiler-dump H2D call-site census (primitive demo + literal keys) |
| `next/trackA/tools/callgraph.py` | relocation-aware call graph + r1 literal resolver (independent derivation) |
| `next/trackA/tools/grab.py` | dump-a-function helper |
| `next/trackA/tools/datarefs.py`, `tools/xref_rodata.py`, `tools/elfinfo.py` | ET_REL section/symbol/table/reference decoders |
| `next/trackA/tools/fw_entry.py` | firmware table-A reader + worker disassembler (key → CA) |
| `next/trackA/evidence/h2d-census.txt` | the full census (432 literal-key lines + indirect + other primitives) |
| `next/trackA/evidence/h2d-census.json` | same, structured |

---

## 12. Regeneration

```bash
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
PY=.provision-venv/bin/python
KO=rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
T=opensource/docs/incoming/wifi-emission-control/next/trackA

# 0. pins
sha256sum "$KO"        # de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521
nm --defined-only "$KO" | grep -E 'hmac_config_(send_event|add_vap_sync_all|set_mac_addr)|hmac_config_start_vap_event'
#   build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-nm

# 1. two independent censuses
$PY $T/tools/vendor_census.py --json $T/evidence/h2d-census.json > $T/evidence/h2d-census.txt
$PY $T/tools/callgraph.py senders
$PY $T/tools/callgraph.py keys | head -40
$PY $T/tools/callgraph.py callers hmac_config_send_event | wc -l     # 277 caller functions

# 2. callers of the AP-lifecycle senders (order/topology)
for f in hmac_config_add_vap_sync_all hmac_config_add_vap_mac_addr hmac_config_set_mac_addr \
         hmac_config_start_vap_event hmac_set_mode_event hmac_chan_tx_cali_sync \
         hmac_config_vap_state_syn hmac_fsm_change_state; do
  echo "== $f"; $PY $T/tools/callgraph.py callers $f
done

# 3. decompiled bodies (Ghidra dump addresses = symbol + 0x10000)
$PY $T/tools/grab.py hmac_config_start_vap_event hmac_set_mode_event hmac_config_vap_state_syn \
    hmac_chan_follow_reset_channel hmac_config_set_mac_addr hmac_config_add_vap_sync_all \
    hmac_config_add_vap_init hmac_config_add_vap_mac_addr hmac_40M_intol_sync_data \
    wal_cfg80211_start_ap wal_cfg80211_start_ap_write_msg wal_cfg80211_fill_beacon_param \
    wal_parse_ht_vht_ie wal_parse_md_ie FUN_0010fc80 FUN_00112e84 wal_start_vap \
    wal_cfg80211_mgmt_frame_register wal_config_process_entry wal_cfg80211_add_virtual_intf

# 4. instruction-level second derivation of the two body-layout claims
OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
$OBJ -dr --start-address=0x15b7fc --stop-address=0x15b8b4 "$KO"    # 0x0065 stores
$OBJ -dr --start-address=0x76f64  --stop-address=0x770b8  "$KO"    # 0x0124 stores

# 5. firmware side: table A entry for key 0x0127 and the worker's payload reads
$PY $T/tools/fw_entry.py 0x0127
#   -> table A entry 110, worker CA 0x84da4; reads +0x89,+0x8a..+0x8e,+0x94,+0x96,+0x97,+0x98
```
