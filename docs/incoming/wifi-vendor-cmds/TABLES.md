# TABLES - vendor AP-bring-up H2D sequence, diff data, VAP-MAC consumers, frame geometry, probe pack

Lane: wifi-vendor-cmds. Firmware 928,920 B sha256 `7fc87e20...c3ef311b`, **CA = file offset +
0x40000**. Vendor host module 2.5.24, 3,581,748 B, sha256 `22fa789a...`, `.text` offsets are
section-relative (symbol offsets). Everything [V] is re-derived in
[evidence/DECODE-LOG.md](evidence/DECODE-LOG.md) with `tools/vendor_graph.py` (4,243 functions /
63,513 relocs parsed). [V\*] = committed lane/bench. [I] = inference. [U] = needs a device read.

---

## T1 - the vendor's AP-bring-up sequence (ordered, with the message geometry)

| phase | # | message | carrier | body | vendor emitter / call site | firmware consumer |
| --- | ---: | --- | --- | --- | --- | --- |
| init | - | *(nothing)* | - | - | init chain has no H2D sends [V] | - |
| init/post-ready | 0a | `g0 id1 key 0x00D8` AMSDU/AMPDU MIB | g0 id1 | 20 B | `hmac_txq_table_init` path | CA `0x81038` |
| init/post-ready | 0b | `g0 id1 key 0x0320` TXQ addr sync | g0 id1 | 4 B | `hmac_txq_table_addr_sync` | CA `0x81444` |
| VAP add | 1 | `g0 id1 key 0x0064` VAP create | g0 id1 | mac_vap struct (dyn) | `hmac_config_add_vap_sync_all` @0x15be44, call @0x15becc | CA `0x449E4` |
| VAP add | 2 | **`g0 id1 key 0x0000` set_mac_addr** | g0 id1 | **8 B = MAC[6]+2** | `hmac_config_add_vap_mac_addr` @0x15b710 -> `hmac_config_set_mac_addr` @0x735ac (send @0x735e4) | CA `0x840B4` |
| VAP add | 3 | *(no H2D)* `hmac_vap_sync_add` | - | - | @0x15bf38 | - |
| VAP mode | 4 | `g0 id1 key 0x0069` set_mode_event | g0 id1 | 4 B `{vap+0x0F, vap+0x11, vap+0x12}` | `hmac_set_mode_event` @0x15b040 | CA `0x839B4` |
| VAP state | 5 | `g0 id1 key 0x0073` vap_state_syn | g0 id1 | 1 B state | `hmac_config_vap_state_syn` @0x6313c <- `hmac_fsm_change_state` @0x96498 | CA `0x84920` |
| AP start | 6 | WAL cmd `0x0124` channel config | WAL g2 | 4 B `{band, per-VAP byte, channel, unused}` | helper @0x102c7c (called FIRST from `wal_cfg80211_start_ap` @0x103484), send @0x102f38 | CA `0x841B8` |
| AP start | 7 | WAL cmd `0x0005` set SSID | WAL g2 | 36 B `{len, pad[2], ssid[33]}` | `wal_send_set_ssid_event` @0x1280ac (call @0x1034e4) | CA `0x82878` (g0 key 0x0005) |
| AP start | 8 | WAL cmd `0x006D` auth | WAL g2 only | 4 B auth-type allowlist | `wal_cfg80211_set_auth_mode` @0x10137c (call @0x10350c) | **no table-A g0 row** (WAL-only) |
| AP start | 9 | WAL cmd `0x0127` AP config | WAL g2 | 156 B | `wal_cfg80211_start_ap_write_msg` @0x103340 -> `wal_send_cfg_event` @0x10338c | CA `0x84DA4` (g0 key 0x0127) |
| AP start | 10 | WAL cmd `0x0065` VAP start | WAL g2 | 12 B `{1, ..., cookie}` | `wal_start_vap` @0x114e10 (call @0x10339c) | CA `0x46394` (g0 key 0x0065) |
| steady | 11 | `g0 id1 key 0x07E8` chan_tx_cali_sync | g0 id1 | 1 B band | `hmac_chan_tx_cali_sync` @0x46d9c (n=17 stock) | CA `0x429B0` |
| steady | 12+ | `0x0078/0x0079` keys, `0x02BD/0x02C2` 11v/11k, `0x07E7` DFS CAC, `0x011E` ACS, `0x07D9/0x01CF/0x015D` chan/BW/MIB, `0x000B/0x003C/0x006F`, `0x00F7` descriptor/band blob (fw-desc-pool; emitter symbol named `hmac_config_set_country` - label [U]), `0x00EC` country IE | g0 id1 | - | per family (see `../wifi-rx-init-msg/TABLES-config-senders.md`) | - |
| RX service | 13 | `g2 id 0x18` MAC-ISR status forward | g2 | host PHY int status/mask | `shuangta_irq_host_all` @0x3a394 | group-0 id 0x18 slot CA `0x5F8BD` (group-2 has no 0x18 slot - the committed join anomaly) |
| RX enable | - | **no host message** | - | - | register program only (`../wifi-rx-vendor-diff`) | - |

## T2 - our start_ap plan vs the vendor, message-ID diff (compact)

Ours (R5/beacon-variance lineage): `vap_add(0x0064) desc_table(0x00F7) dfs_mode(0x01F7)
ap_chan(0x0124) ap_ssid(0x0005) ap_cfg(0x0127) bcn_interval(0x0006) vap_start_g0(0x0065)
band_start(0x0242) ap_vap_start(0x0065)` + C2 create(0x0064) + W1/W2 + init txq(0x00D8)/addr(0x0320).

| key/id | vendor | ours | class |
| --- | --- | --- | --- |
| 0x0064 | yes (per VAP) | yes (C2 + plan) | payload short, double create |
| **0x0000** | **yes (per VAP)** | **no** | **MISSING (primary)** |
| 0x0069 | yes (per VAP mode) | no | MISSING (secondary) |
| 0x0073 | yes (per FSM state) | no | MISSING (secondary) |
| 0x006D | yes (WAL only) | no | carrier-impossible on g0; not an RX gate |
| 0x0124 | yes (first) | yes (but later in order) | order |
| 0x0005 | yes | yes | ok |
| 0x0127 | yes | yes | ok |
| 0x0065 | yes (once, after 0x0127) | yes (twice: early + final) | extra early one |
| 0x00D8 / 0x0320 | yes (init) | yes | ok |
| 0x07E8 | yes (per channel) | no | missing, TX calibration |
| 0x00F7 | yes (steady: country/desc) | yes (desc_table) | ok |
| 0x0006 | no | yes | EXTRA |
| 0x0242 | not in the stock AP-start capture | yes | EXTRA (needed in our flow) |
| 0x01F7 | not in the stock AP-start capture | yes | EXTRA |
| g2 id 0x18 | yes (per MAC IRQ) | no | runtime RX service gap |

## T3 - stock send counts for the relevant keys (104 s vendor capture)

`../wifi-f1-from-capture/evidence/FAMILY-TABLE.txt` via `../wifi-5g-smac-keys` T7 [V\*]:

| key | n | key | n | key | n |
| --- | ---: | --- | ---: | --- | ---: |
| **0x0000** | **2** | **0x0069** | **7** | **0x0073** | **4** |
| 0x07E8 | 17 | 0x07D9 | 7 | 0x0005 | 5 |
| 0x0052 | 5 | 0x015D | 3 | 0x01CF | 3 |
| 0x07E7 | 3 | 0x0006 | **0** | 0x0242 | **0** |
| 0x01F7 | 0 | 0x006D | 0 (WAL carrier not in the g0 census) | | |

The 104 s capture is the length-valid subset (70% of ring reads are torn), so a 0 is
"not observed", not "never sent"; the [V] static emitters above are the authority for the
sequence, the counts are the "the stock really sends it" witness.

## T4 - the VAP MAC: writer, consumers, and what each is used for

| # | site | CA | instruction / effect | grade |
| ---: | --- | ---: | --- | --- |
| 1 | key-0x0000 worker | `0x840B4` | `ldr r3,[r0,#0x190]; strb r2,[r3+0..5]` = VAP MAC = body[0..5]; `ldrb r3,[r5,#0x3e9]; cmp #2` -> second branch | [V] |
| 2 | MAC-on-chip path | `0xF4744`, `0xBD038`, `0xBC830` | 22-B per-chip message + SMAC device-chain-A per-chain MAC regs (`[obj+672]+idx*0x80+0xEC/0xF0/0xF4/0xF8`) when `[ctx+0x3e9]==2` | [V] (`../wifi-5g-smac-keys` T2/T4/T6) |
| 3 | beacon BSSID/SA | `0xA3A9C` | `ldr r3,[r5,#0x190]` then 6 x `ldrb [r3+0..5]` -> `strb [beacon_hdr+4..9]` (the 0xC4 mgmt header DA/BSSID/SA field) | [V] |
| 4 | SMAC VAP record | `0xBD114` | `movs r3,#6; addw r0,r0,#0x494; mov r1,r3; bl 0xC1E44` - copies the VAP-body MAC into `ctx+0x494`; called from the key-0x0065 VAP-start worker @0x4640E (`ldr r1,[r4,#0x190]`) | [V] |
| 5 | MAC-MIB shadow | `0x735ac` -> `0x2b628` | `mac_mib_set_station_id(desc, data, 8)` before the send (host-side shadow) | [V] |

Consequence: with key 0x0000 never posted, sites 3 and 4 consume an unwritten/stale VAP MAC.
The stock sends the key once per VAP (T3); our plan/source contains no such message (report
section 4 + the provider's message-ref table: ctx_create/txq_sync/user_add/scan/sta/edca only).

## T5 - the exact 36-B frame geometry for key 0x0000

`g0 id1` config event, same carrier as the fired ladder frames (`HCC header 12 B | inherited
preamble 8 B | key u16 | len u16 | body | tail 4x ff`, total = 28 + body_len):

| off | size | value | note |
| ---: | ---: | --- | --- |
| 0 | 1 | `0x00` | group 0 |
| 1 | 1 | `0x01` | dst nibble 0 << 4 \| alloc 1 |
| 2 | 1 | `0x00` | field A (per-message; 0 on the proven create/txq frames) |
| 3 | 1 | `0x00` | field B -> `ctx(0, hdr[3])`; must select the AP VAP module (same as the `0x0064` frame; current plan uses 0) |
| 4 | 2 | `0x0024` | total = 36 |
| 6 | 2 | `0x0001` | id 1 = config event |
| 8 | 1 | `0x00` | |
| 9 | 1 | `0x00` | retry/resource nibble (resource group derived from hdr[1] high nibble = 0) |
| 10 | 2 | `0x5a5a` | transport tag |
| 12 | 8 | `00 00 00 00 01 00 00 00` | inherited preamble (same as ctx_create / txq frames) |
| 20 | 2 | `0x0000` | **config key** |
| 22 | 2 | `0x0008` | body length 8 |
| 24 | 6 | AP MAC | the VAP MAC (the AP netdev address) |
| 30 | 2 | `00 00` | pad (vendor's two bytes are uninitialised; the worker reads 6) |
| 32 | 4 | `ff ff ff ff` | inherited tail |

Post it once, after the `0x0064` create is consumed, before `desc_table`/`ap_chan`. Same SR-node +
mailbox-3 announce carrier as the existing frames; one frame per boot; the existing
`h2d_send_budget` rule applies.

## T6 - the read-only probe pack (precondition + PASS evidence)

| # | object | CA / phys | width | PASS expectation |
| ---: | --- | --- | ---: | --- |
| N1 | VAP-body MAC, 6 B at the `vap` pointer (ctx0+0x190; the pointer is already printed by the `vap_start_g0 pre` line) | fwram: `phys = 0x40000000 + CA + 0x6B8000`; pktram: `phys = 0x01D8000 + (CA-0x01000000)` | 6 B | zero/stale != the AP netdev MAC |
| N2 | `ctx + 0x494` MAC copy (site 4, T4) | same conversion on the ctx pointer | 6 B | zero/stale |
| N3 | SMAC chain-A per-chain MAC idx0, band0: `0x400420EC`, `0x400420F4` | device IO `phys = CA + 0x3B8000` -> `0x403DA0EC`, `0x403DA0F4` | u32 | 0 = the key never landed |
| N3b | same, band1: `0x400620EC`, `0x400620F4` | -> `0x403FA0EC`, `0x403FA0F4` | u32 | 0 |
| N4 | host AP netdev MAC | host `ip link show <ap-if>` | 6 B | the value the frame must carry |
| N5 | beacon BSSID/SA (post-write proof) | the host scan's BSSID for the SSID; or the firmware beacon buffer's +4..+9 if the template is published | 6 B | the AP MAC after the write |

All reads are read-only, use the existing bar0read conventions, never touch the RC misc window,
and need page golden / mask 0 first. PASS for the *write* rung = N1/N2/N3 change to the AP MAC
and the auth stimulus moves `g1 id13` (or the PD9 counters) above 0 with the page still golden.

## T7 - the vendor call chains (fresh, from evidence/DECODE-LOG.md)

```
VAP add      hmac_config_add_vap @0x15c0e8
             -> hmac_config_add_vap_sync_all @0x15be44
                -> hmac_config_send_event(desc, key 0x64, len dyn, data) @0x15becc
                -> hmac_config_add_vap_mac_addr @0x15b710            (only on the sync path)
                   -> hmac_config_set_mac_addr @0x735ac
                      -> hmac_config_send_event(desc, key 0x0000, len 8, MAC) @0x735e4
                -> hmac_vap_sync_add @0x15bf38
VAP mode     hmac_set_mode_event @0x15b040 -> send key 0x0069 len 4
VAP state    hmac_fsm_change_state @0x96498 -> hmac_config_vap_state_syn @0x6313c -> send key 0x0073 len 1
AP start     wal_cfg80211_start_ap @0x10342c
             -> helper @0x102c7c (channel, WAL cmd 0x0124, body 4) @0x103484
             -> wal_send_set_ssid_event @0x1280ac (WAL 0x0005) @0x1034e4
             -> wal_cfg80211_set_auth_mode @0x10137c (WAL 0x006D) @0x10350c
             -> wal_cfg80211_start_ap_write_msg @0x103340
                -> wal_send_cfg_event(0x0127, 156) @0x10338c
                -> wal_start_vap @0x114e10 (WAL 0x0065) @0x10339c
```

The MAC-ISR forward sender (`shuangta_irq_host_all`, `g2 id 0x18`) sits outside these chains,
called from the host ISR; it is a service message, not an AP-bring-up step.
