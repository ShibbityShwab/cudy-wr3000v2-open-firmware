# TABLES — the stock's AP setup, our ladder, the diff, the pins

All tables are derived from the local artifacts pinned in T1. Grades: **[V]** re-derived
by this lane from the named artifact; **[V\*]** a prior lane's committed decode;
**[I]** inference; **[U]** needs a device read. Addresses are firmware CAs
(CA = file offset + 0x40000) or vendor-module section-relative addresses.

---

## T1. Pins (read in place; nothing copied)

| item | pin |
| --- | --- |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`, 3,564,728 B, sha256 `de78ec07…c5fd9521` (ET_REL, not stripped) |
| vendor firmware | `recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…311b`, CA = file offset + `0x40000` |
| **stock H2D capture** | `<repo>/build/wifi-stock-h2d-census/h2d-stock.log` (the pair-A sampler log: 1129 records, 86.5 s span, 332 length-valid frames + 4 stale-head aliases; sha256 in `../wifi-stock-h2d-census/evidence/LOG-SHA256.txt`) **[V]** |
| our tree (census) | `/home/shibbityshwab/apmlme/tree` (the `wifi-ap-mlme` build tree); module `/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko` 332,540 B, 88 params **[V]** |
| our fire line | [`../wifi-ap-mlme/FIRE-RECIPE.md`](../wifi-ap-mlme/FIRE-RECIPE.md) H2 load line **[V\*]** |
| prior decodes reused | `../wifi-vendor-mlme/` (MLME/FSM/assoc), `../wifi-stock-h2d-census/` (capture validity rules), `../wifi-beacon-state-0065/` (0x0065 worker instruction map), `../wifi-5g-smac-keys/` (per-key handler effects), `../wifi-fw-rf-programme/` (0x0065 field map), `../wifi-vendor-cmds/`, `../wifi-vendor-order/` |
| stock userspace | `rootfs-2.5.24/etc/config/wireless` (AP ifaces `wlan00` open encryption/none, `wlan02`, `wlan03` psk2 on `radio0`; `wlan10` on `radio1`; STA `vap1`/`vap9`) and `rootfs-2.5.24/etc/init.d/wpad` → `/usr/sbin/hostapd -s -g /var/run/hostapd/global` (procd) **[V]**; the VAP netdevs are created by the vendor daemon path, not by cfg80211 |
| local scratch | `/home/shibbityshwab/stockdiff/` — `tools/stock_timeline.py`, `tools/frame*_by_family.py`, `evidence/STOCK-TIMELINE.txt` and the raw per-key field maps |

Validity rule used for the capture (from the census lane): a record is a real host send
only when the ring node length word equals the frame's own total field; torn/aliased
records are excluded. The ordered timeline below is the sampler's ring order — real send
order, but re-walk duplication and 10 ms sampling make exact inter-message ordering
within one burst uncertain [V].

---

## T2. The vendor's 2.4 GHz AP bring-up — complete ordered census

User-space trigger → host message → firmware worker. "stock 2.4" is the exact field
value observed in the stock capture (2.4 AP VAPs = capture chip 7/8) or derived from the
vendor module when the capture does not contain it. The carrier is the g0 static-key
config event (`HCC group 0, id 1`) unless stated.

### Phase 0 — driver/firmware init (no AP-path H2D)

| what | detail | grade |
| --- | --- | --- |
| H2D at init | **no AP-path message**; the first post-ready sends are key `0x00D8` (48 B: 20-B body = `{01,0×19}`) from `hmac_txq_table_init` and key `0x0320` (4-B body) from the TXQ address sync — both replicated by our ladder | [V\*] |
| RX enable | **registers only** — the free/completion-ring 12-write + full ring fill + interrupt mask (replicated field-for-field by our driver `rx_enable=1`) | [V\*] |
| chip/PHY init | `wifi_block.bin` (0x9A8 B) + the HAL chip init register program; no H2D message on the AP path | [V\*] |

### Phase 1 — VAP add (interface creation): create, then MAC

| # | message | trigger (userspace) | body (exact) | firmware worker |
| ---: | --- | --- | --- | --- |
| 1 | `g0 id1` key **`0x0064`** VAP create | WAL cmd `0x0064` (hipriv `vap add`, 24-B body) → `hmac_config_add_vap_sync_all` → send | **24 B**: `[0]=2` (AP), `[1]=parent module`, `[4]=module/VAP index`, `[6]=0` (**the mode byte** → `u8[mctx+0x3E9]`), `[12..]=band/type fields [I]`, tail = the WAL cookie | CA `0x449E4` |
| 2 | `g0 id1` key **`0x0000`** set_mac_addr | same function, immediately after the create: `hmac_config_add_vap_mac_addr` → `hmac_config_set_mac_addr` | **8 B**: `MAC[0..5]` + 2 pad. Stock MACs are *generated*: `{rand&0xFC, 0x11, 0x52, rand, rand, rand}` (locally-administered), unless a configured MAC overrides | CA `0x840B4` |
| 3 | (no H2D) `hmac_vap_sync_add` | same function | - | - |

Key `0x0000`'s worker always copies the 6 B into the VAP identity `[mctx+0x190]+0..5`
(the field the beacon builder CA `0xA3A9C` copies into the beacon BSSID/SA); then,
because `u8[mctx+0x3E9]==0` (stock), it takes the **SMAC chain-A branch**
(CA `0xBD038` + CA `0xBC830`) and writes the per-chain MAC registers — pair A and pair B
— and builds **no** admission record. That branch is the ACK/admission path [V\*].

### Carrier note — two userspace paths, one firmware worker set

The vendor driver has **two** host→firmware AP-start paths that end in the same
firmware workers: (a) the **cfg80211 ops** used by hostapd's `.start_ap`
(`wal_cfg80211_start_ap` → `wal_send_cfg_event`, the WAL `g2 id0` envelope), and
(b) the **private WAL/hipriv receive path** (`wal_config_process_pkt` → the
`hmac_config_*` functions → the `g0 id1` static-key carrier). The stock capture's
length-valid AP frames are **all g0 id1 static keys** (T3), so the stock's visible
bring-up is the g0-key path — the carrier our ladder mirrors. The capture's 12 torn
`g2 id0` records are the only WAL-envelope candidates and cannot be attributed from the
valid-record census [U]. The emitters' bodies are the same for both paths (the WAL
receive handler forwards the userspace body to the same `hmac_config_send_event`).

### T2c. The cfg80211 ops on the AP path (what userspace calls)

hostapd (stock `wpad` = `/usr/sbin/hostapd -s -g /var/run/hostapd/global`, procd) reaches
the firmware only through these `cfg80211_ops`; the VAP lifecycle itself is **not**
cfg80211 (the driver's `.add_virtual_intf` is a stub; the stock's
`/etc/init.d/wpad` starts the hostapd binary, and the rootfs also ships
`/sbin/wpad`/`/sbin/wpa_supplicant` which that script does not start).

| op | driver function | what it does to the firmware | grade |
| --- | --- | --- | --- |
| `.add_virtual_intf` | `wal_cfg80211_add_virtual_intf` (CA `0x113A80`, `mvn r0,#10`) | **stub, -EOPNOTSUPP** — VAPs are created by the vendor daemon's WAL/hipriv path (`wal_config_add_vap` → `hmac_config_add_vap` → `0x0064` + `0x0000`) | [V] |
| `.start_ap` | `wal_cfg80211_start_ap` (CA `0x113634`) | channel `0x0124` → SSID `0x0005` → auth `0x006D` → AP config `0x0127` → `wal_start_vap` (`0x0065`); the driver-internal VAP-up path then runs `0x0073{3}`, the FSM state-1 transition (`0x0124` + `0x015D` + `0x0073{1}`) and `0x0065` | [V] |
| `.change_beacon` | `wal_cfg80211_change_beacon` (CA `0x111AAC`) | re-posts the 156-B `0x0127` body with interval/DTIM = 0 (the stock capture's zero-interval variants) | [V] |
| `.stop_ap` | `wal_cfg80211_stop_ap` (CA `0x111DAC`) | WAL cmd `0x0067` (VAP down, 12-B body `{cmd, len 0xC, netdev cookie}`) — not part of bring-up | [V] |
| `.add_key` (4-way) | `wal_cfg80211_add_key` (CA `0x1109FC`) | WAL key install (`0x0078`/`0x0079` family; the stock capture has one of each) | [V] |
| `.add_station` / `.change_station` | stubs | the driver adds the station from the received assoc frame (`g0 id 7`) | [V\* `wifi-vendor-mlme`] |
| `.mgmt_frame_register` | `wal_cfg80211_mgmt_frame_register` (CA `0x11483C`) | stub; the per-VAP `0x02EA` filter is reachable only through a **private WAL ioctl**, not this op — the stock never sends it | [V] |

Conditional: if ACS is configured, `hmac_config_start_vap_ap` runs
`hmac_config_ap_do_acs_scan_judge` → `hmac_init_scan_try` **before** the FSM state 1,
which posts the scan-request family (`g0 id 12`, `hmac_enc_scan_send_req`) and delays
the VAP start until the scan completes. The stock capture contains one 520-B `g0 id 12`
request (5G channel list), so ACS is at least configured for that radio. Our ladder does
not send it.

### Phase 2 — VAP mode and FSM state

| # | message | trigger | body (exact) | worker / effect |
| ---: | --- | --- | --- | --- |
| 4 | `g0 id1` key **`0x0069`** set_mode_event | WAL cmd `0x0069` (`wal_config_priv_set_mode`, per VAP) → `hmac_set_mode_event` | **4 B**: `[0]=vap[0x0F]` protocol/mode, `[1]=vap[0x11]` band, `[2]=vap[0x12]` bandwidth, `[3]=uninit`. **Stock 2.4 = `{0x0A, 0x00, 0x02, 0xc3}`** (10=HE, band 0, bw 2) | CA `0x839B4`: `payload → mctx[0x0F], mctx[0x11], mctx[0x12], mctx[0x1D]`, then calls the VAP FSM CA `0xD4048` |
| 5 | `g0 id1` key **`0x0073`** vap_state_syn | **first** from `hmac_config_start_vap_ap` (state 3) | **1 B**: `{state}`. Stock sends **`{3}`** here; the capture also holds `{0}`, `{1}`, `{4}` for other VAP roles/transitions | CA `0x84920`: stores `ctx[0x0E]=state`; posts the per-chip message CA `0xB1E60`; state-1 branch runs `0x4F214`/`0x4E4DC` |

### Phase 2b — the AP-UP transition (inside `hmac_fsm_change_state(1)`)

`hmac_config_start_vap_ap` calls `hmac_fsm_change_state(vap, 1)` after the ACS/protocol
checks; for an AP VAP the state-1 path first calls `hmac_chan_follow_reset_channel`,
which posts the channel and then the 40 M-intolerance sync, and **only if that call
succeeded** continues to the state sync [V].

| # | message | trigger | body (exact) | worker / effect |
| ---: | --- | --- | --- | --- |
| 5a | `g0 id1` key **`0x0124`** channel | `hmac_chan_follow_reset_channel` from the state-1 transition | **4 B** `{band, bandwidth enum, channel, pad}`; stock 2.4 `{0x00,0x01,0x06,0x00}` | CA `0x841B8`: `body[0]→mctx[0x11]`, `body[2]→mctx[0x10]`, `body[3]→mctx[0x13]`; the mapping of `body[1]` is not decoded (it is the stock's bandwidth enum `1`; ours is 0) [U] |
| 5b | `g0 id1` key **`0x015D`** 40M-intol sync | `hmac_40M_intol_sync_data(vap, vap[0xFBA], 0)` right after 5a (the sender is `hmac_40M_intol_sync_event`) [I] | **4 B** `{bandwidth,0,0,0}`; stock 2.4 `{0x01,0,0,0}` | CA `0xB2410`: `ctx+1324`, band object +564 |
| 5c | `g0 id1` key **`0x0073`** vap_state_syn | after 5a/5b succeed | **1 B** `{1}` — the AP-UP state | CA `0x84920`: `ctx[0x0E]=1`; state-1 branch `0x4F214`/`0x4E4DC`; per-chip message CA `0xB1E60` |

### Phase 3 — the AP start (hostapd `cfg80211 .start_ap` path)

| # | message | trigger | body (exact) | worker / effect |
| ---: | --- | --- | --- | --- |
| 6 | `g0 id1` key **`0x0124`** channel | `start_ap` first step (`wal_cfg80211_set_channel_info`) | **4 B**: `[0]=band`, `[1]=bandwidth enum` (stock 2.4 20 MHz = **`1`**; 5G 80 MHz = `7`), `[2]=channel`, `[3]=pad`. **Stock 2.4 ch6 = `{0x00,0x01,0x06,0x00}`** | CA `0x841B8`: `mctx[0x11]=body[0]`, `mctx[0x10]=body[2]`, `mctx[0x13]=body[3]`, PHY channel programme |
| 7 | `g0 id1` key **`0x0005`** set SSID | `wal_send_set_ssid_event` | **36 B**: `[0]=ssid_len`, `[1..2]=pad`, `[3..]=ssid[33]` | CA `0x82878`: SSID store |
| 8 | WAL (`g2 id0`) cmd **`0x006D`** set auth mode | `wal_cfg80211_set_auth_mode` | **4 B** `{auth_type u32}` — **WAL envelope only; no g0 table-A row ⇒ not representable on our carrier** [V] | host-side MIB store (`vap->mib+0x50`), no g0 worker |
| 9 | `g0 id1` key **`0x0127`** AP config | `wal_cfg80211_start_ap_write_msg` (156-B body) | **156 B** (see T4) — interval `u32`, DTIM `u32`, privacy/RSN/WMM IE slots, hidden, HT/VHT bits, mode, start flag, MDID | CA `0x84DA4`: stages interval/template on the VAP; the mode byte `[0x8E]` also sets `mctx[0x0F]` |
| 10 | `g0 id1` key **`0x0065`** VAP start | `hmac_config_start_vap` → `hmac_config_do_start_vap` → `hmac_config_start_vap_event` | **12 B**: `[0]=arg` (0/1), `[1]=vap[0x0F]` protocol/mode, `[2]=vap[0x11]` band, `[3]=vap[0x12]` bandwidth, `[4..7]=vap[0x414]` cookie, `[8..11]=0`. **Stock 2.4 = `{0x01,0x0A,0x00,0x02, cookie, 0x00000000}`** | CA `0x46394`: `body[2]→mctx[0x11]`, `body[3]→mctx[0x12]`, `body[4..7]→mctx[0x444]`, then CA `0xD4048(ctx, body[1])` **→ `mctx[0x0F] = body[1]`**; AP branch: CA `0xBD114(ctx, mctx[0x190])`, `mctx[0x0E]=1`, per-link beacon state build |
| 11 | `g0 id1` key **`0x07E8`** chan_tx_cali_sync | `hmac_chan_tx_cali_sync` per channel/switch | **1 B**: tx-cali status (stock 2.4 `0x00`; 5G `0x03`/`0x02`) | CA `0x429B0`: `bandobj+0x1D = body[0]`, TX-calibration call CA `0xBCDC4` |

Order note: the state machine inside the driver's AP-up path is 4 (`0x0069`) → 5
(`0x0073{3}`) → 5a/5b/5c (the state-1 transition: channel + 40M sync + `{1}`) → 10
(`0x0065`, with 6–9 being the hostapd start_ap messages that can arrive on either side
of the transition because userspace drives them). The stock capture's inter-VAP order is
not monotonic (two AP managers post into one VAP lifecycle), so the *causal* order above
is the driver code's, not the capture's wall-clock order [V]. The stock capture shows
the resulting per-VAP sequence as `0x0069` → `0x0073{1}` → `0x0065` (with `0x0124` in
the same burst) and the `0x0127` separately.

### Phase 4 — steady-state and per-channel keys the stock sends (2.4 included)

All observed in the stock capture; none is an AP-start prerequisite, but they are part
of the stock's setup and our ladder lacks most of them.

| key | body length | body shape (stock value) | worker / effect |
| ---: | ---: | --- | --- |
| `0x00D8` | 20 B | `{01,0×19}` (n=39, both bands) | AMSDU/AMPDU MIB |
| `0x0052` | 1 B | `{channel}` (2.4 `0x07`; 5G `0x24`) | set_freq: `mctx[0x10]/[0x13]` |
| `0x01CF` | 2 B | `{band, bw}` (2.4 `{00,01}`; 5G `{01,07}`) | MIB by bandwidth |
| `0x015D` | 4 B | `{bw,0,0,0}` (2.4 `{01,0,0,0}`; 5G `{07,0,0,0}`) | 40 M-intolerance sync (posted from the FSM state-1 path) |
| `0x003C` | 4 B | `{01,0,0,0}` | short-preamble flag |
| `0x006F` | 4 B | `{01,0,0,0}` | HE guard interval |
| `0x000B` | 1 B | `{01}` | U-APSD enable |
| `0x00EC` | 4 B | `{01,0,0,0}` | country IE |
| `0x02BD` / `0x02C2` | 1 B | `{01}` | 802.11v BSS-transition / 11k |
| `0x00E8` | 2 B | `{00,00}` | 5G VAP only |
| `0x011E` | 13 B | ASCII `idle_scan 0` | ACS idle-scan trigger |
| `0x07E7` | 1 B | `{00}`/`{01}` | DFS CAC start/stop (5G) |
| `0x07D9` | 116 B | 29 × u32 status map | channel-status sync |
| `0x00F7` | **136 B** | country/descriptor blob (`US` + band records) — **both bands** | country/descriptor install (CA `0x45A30`), `ctx+3776` |
| `0x0078` / `0x0079` | 68 B / 40 B | key-install blobs | WPA key add |
| `0x03E4` | 4 B | `{band,bw,channel,0}` (2.4 `{00,01,06,00}`) | down-VAP / channel-follow |

Non-key families in the same capture: `g0 id 2` (alg config; key/syn id `0x0101` at
payload+8, 39-B frame, 4 sends) [V], `g0 id 12` (scan request, 520 B, 5G channel list)
[V\*], `g0 id 22` (`hmac_chan_do_sync`, 52-B frame, 5G ch36 context) [V],
`g0 id 32` (app IE, 23 B, dlen 0) [V], `g0 id 36` (BSS-color bitmap, 20 B) [V],
`g0 id 29` (`hmac_edca_opt_timeout_fn`, 72-B steady frame, n=181) [V\*].

---

## T3. The stock capture's send census (what it actually put on the ring)

Length-valid frames only (332 canonical; the counts below are 336 raw = 332 + 4 stale-head
aliases `g12 id1 → 0x00D8/0x0127`). "2.4 value" is the value seen on the 2.4 AP VAPs.

| family | n | total | per-frame body | 2.4 value |
| --- | ---: | ---: | ---: | --- |
| `g0 id1` key `0x00D8` | 39 | 48 | 20 | `{01,0×19}` |
| `g0 id1` key `0x0073` | 11 | 29 | 1 | `{03}` pre-up, `{01}` at up |
| `g0 id1` key `0x0069` | 9 | 32 | 4 | `{0A,00,02,–}` |
| `g0 id1` key `0x07E8` | 9 | 29 | 1 | `0x00` |
| `g0 id1` key `0x0127` | 8 | 184 | 156 | interval 100, DTIM 2, RSN+WMM, mode `0x0A` |
| `g0 id1` key `0x01CF` | 6 | 30 | 2 | `{00,01}` |
| `g0 id1` key `0x0052` | 6 | 29 | 1 | `0x07` |
| `g0 id1` key `0x07D9` | 5 | 144 | 116 | status map |
| `g0 id1` key `0x0124` | 5 | 32 | 4 | `{00,01,06,00}` |
| `g0 id1` key `0x000B` | 5 | 29 | 1 | `01` |
| `g0 id1` key `0x0000` | 4 | 36 | 8 | random MAC (`? 11 52 …`) |
| `g0 id1` key `0x0005` | 4 | 64 | 36 | SSID |
| `g0 id1` key `0x015D` | 4 | 32 | 4 | `{01,0,0,0}` |
| `g0 id1` key `0x0065` | 4 | 40 | 12 | `{01,0A,00,02,cookie,0}` |
| `g0 id1` key `0x003C` | 4 | 32 | 4 | `{01,0,0,0}` |
| `g0 id1` key `0x07E7` | 3 | 29 | 1 | 5G |
| `g0 id1` key `0x03E4` | 3 | 32 | 4 | `{00,01,06,00}` |
| `g0 id1` key `0x00F7` | 3 | 164 | 136 | country blob (both bands) |
| `g0 id1` key `0x011E` | 2 | 41 | 13 | `idle_scan 0` |
| `g0 id1` key `0x0078` | 2 | 96 | 68 | key blob |
| `g0 id1` key `0x0079` | 1 | 68 | 40 | key blob |
| `g0 id1` key `0x02BD` | 1 | 29 | 1 | `01` |
| `g0 id1` key `0x02C2` | 1 | 29 | 1 | `01` |
| `g0 id1` key `0x00EC` | 1 | 32 | 4 | `{01,0,0,0}` |
| `g0 id1` key `0x006F` | 1 | 32 | 4 | `{01,0,0,0}` |
| `g0 id1` key `0x00E8` | 1 | 30 | 2 | 5G |
| `g0 id2` (alg) | 4 | 39 | 27 | syn id `0x0101` |
| `g0 id12` (scan) | 1 | 520 | - | 5G list |
| `g0 id22` (chan sync) | 1 | 52 | 40 | 5G ch36 |
| `g0 id29` (EDCA) | 181 | 72 | - | steady |
| `g0 id32` (app IE) | 2 | 23 | 11 | - |
| `g0 id36` (BSS color) | 1 | 20 | 8 | - |

Absent from the capture (verified by family): `0x0064` (VAPs created before the capture
window), `0x006D` (WAL only), `0x02EA`, `0x00EB`, `0x0006`, `0x0242`, `0x01F7`,
`g2 id 0x18`, and every per-user key `0x07D1…0x07D7`/`g0 id 5`/`g0 id 7`/`g0 id 8`
(no client associated during the capture).

---

## T4. The AP-config body (key `0x0127`, 156 B) — stock field map

Derived from the vendor emitter (`wal_cfg80211_fill_beacon_param` + the
`start_ap_write_msg` copy) and confirmed against the five distinct stock bodies [V].

| offset | size | stock 2.4 value | meaning |
| ---: | ---: | --- | --- |
| `0x00` | 4 | `100` (`start_ap`), `0` (`change_beacon` re-post) | beacon interval u32 |
| `0x04` | 4 | `2` / `0` | DTIM period u32 |
| `0x08` | 1 | `1` | privacy/RSN-present flag |
| `0x09` | ≤64 | RSN IE (`0x30 0x14 …` = RSN/CCMP/PSK) | RSN IE slot |
| `0x49` | ≤64 | vendor/WMM IE (`0xDD 0x16 …`) | vendor IE slot |
| `0x89` | 1 | `1` / `0` | hidden-SSID flag |
| `0x8A` | 1 | `1` | HT cap bit5 (short-GI-20) |
| `0x8B` | 1 | `1` (2.4 too) | HT cap bit6 — gated on the **bandwidth** field, not the band |
| `0x8C` | 1 | `1` (5G) / `0` (2.4) | VHT cap bit5 |
| `0x8D` | 1 | `1` (5G) / `0` (2.4) | VHT cap bit6 |
| `0x8E` | 1 | `0x0A` (HE) | wireless-mode enum (1/2/3/4/5/6/10/13) |
| `0x93` | 1 | `1` on the `start_ap` frame, `0` on re-posts | start flag; the stock bodies differ only here and at `0x89`/`0x8B`/`0x8C`/`0x8D`, so a real flag vs an uninitialised stack byte is [U] |
| `0x94` | 2 | `0` | MDID (MD IE absent in the stock beacon set) |

The mode byte `0x8E` also reaches `mctx[0x0F]` in the AP-config worker, *before* the
`0x0065` worker overwrites it with its own `body[1]` [V\*].

---

## T5. The vendor's client-association path — ordered messages and exact bodies

Auth is answered **in the host driver** (no H2D message; the 30-byte auth response goes
out on the mgmt-TX carrier, `g0 id 6`). The association path then sends, in order [V]:

| # | message | body (exact) | effect |
| ---: | --- | --- | --- |
| 1 | `g0 id 7` user_add | 180-B wire, 168-B body: `+0x00 u16 user_idx`, `+0x02 MAC[6]`, `+0x8E u8 user mode` (**2** for AP), `+0xA4 s8 rssi` (scan-record byte, else 100). Header: `[1]=(chip<<4)|1`, `[2]=vap[1]`, `[3]=vap[0]`, `[6]=7` | CA-side user alloc; the firmware creates the user record |
| 2 | `g0 id1` key `0x07D2` | 4 B: `+0 u16 user_idx`, `+2 u8 asoc_state` = **1** (associating), `+3 pad` | per-user table `0x00416480 + 0x118*idx` |
| 3 | `g0 id1` key `0x07D7` | 16 B: `+0..11` = user `+0x44..+0x4F` (STA HT/VHT/HE capability record), `+12..13 u16 user_idx`, `+14..15` pad | user capability sync |
| 4 | `g0 id1` key `0x07D1` | 16 B: `+0 u16 user_idx`, `+2 user[0x53]`, `+3 user[0x54]`, `+4 user[0x22]`, `+5 user[0x20]`, `+6 user[0x21]`, `+7 user[0x3A]`, `+8 user[0x3B]`, `+9 user[0x3C]`, `+10 (user[0x44]&0x1f)>>4`, `+11 user[0x3D]`, `+12 bit0=(user[0x57]&0x7f)>>6`, `+13..15` pad | user info sync |
| 5 | (assoc response TX) | mgmt frame on the `g0 id 6` mgmt-TX carrier | on air |
| 6 | `g0 id1` key `0x07D3` | 4 B: `+0 u16 user_idx`, `+2` byte from the valid user's `+0x7BC`, `+3` pad | per-user MPDU depth |
| 7 | `g0 id1` key `0x07D2` | 4 B: `+0 u16 user_idx`, `+2 u8 asoc_state` = **3** (associated) | user table |
| 8 | `g0 id1` key `0x07D5` | 144 B: `+0 u16 user_idx`, `+2..0x3B` HE handle (58 B), `+0x3C..0x53` VHT handle (24 B), `+0x54..0x7F` HT handle (44 B), `+0x80 user[0x29]`, `+0x81..0x8C user[0x2A..0x35]`, `+0x8D user[0x20]`, `+0x8E..8F` pad | rate set |
| 9 | `g0 id 8` user_add_notify_alg | 180-B wire, 168-B body: `+0 u16 user_idx`, `+8 u16 vap[0x3E0]`, `+0x10` VHT handle (24 B), `+0x28` HT handle (44 B), `+0x54` HE handle (58 B), `+0xA5` user[0xAA6] (the other explicit store; the pfm helper fills the leading fields) | alg/DP record |
| 10 | `g0 id 5` connect_rsp_ap | 16-B body: `+0 u32 user[0x5E0]`, `+4 u32 user[0x5E4]`, `+8 MAC[6]` | association notification to userspace |
| 11 | `g0 id1` key `0x07D4` | 8 B: `user[0x12..0x17]` + 2 pad | security port open |
| 12 | `g0 id1` key `0x07D1` | as #4 | info sync |
| 13 | `g0 id1` keys `0x0072` / `0x0140` | 4 B, caller-supplied; the senders are the debug/diag dump functions (`hmac_config_vap_info` / `hmac_config_user_info`), not fixed AP-bring-up messages | [U] |

Other assoc-path messages: `g0 id 9` (mgmt-to-host) carries **probe requests and
actions only**, never auth/assoc responses [V\*]. Teardown: `0x07D2` on the state change,
no fixed user-family burst.

---

## T6. Our ladder — the census from the accepted 2.4 fire line

Source: `hi5622_scan_logic.c: hi5622_beacon_plan()` (plan order for the shipped knob
values) + the builders in `hi5622_ap_frames.c`, `hi5622_vap_fsm.c`,
`hi5622_vap_start_g0.c`, `hi5622_scan.c`; the load line is
`../wifi-ap-mlme/FIRE-RECIPE.md` H2 (88 params, no `vap_start_fsm_mode`).

| # | step (plan name) | message | body we send (2.4 ch6) |
| ---: | --- | --- | --- |
| 1 | `vap_add` | `g0 id1` `0x0064` | **20 B**: `[0]=2`, `[1]=parent`, `[4]=module 0`, `[6]=0` (`vap_add_body6=0`), `[0x12]=band`, rest 0 |
| 2 | `vap_set_mac` | `g0 id1` `0x0000` | 8 B: the AP netdev MAC + `00 00`; posted **twice** (`set_mac_twice=1`, the second after a temporary `mctx[0x3E9]=2` poke to force the admission record) |
| 3 | `vap_set_mode` | `g0 id1` `0x0069` | **4 B**: `{mode=10 (derived HE), band=0, cfg=0, 0}` |
| 4 | `vap_state_syn` | `g0 id1` `0x0073` | **1 B**: `{1}` — early, before desc/chan/SSID/AP config |
| 5 | (skipped on 2.4) | `0x00F7` / `0x01F7` | band-1 only |
| 6 | `ap_chan` | `g0 id1` `0x0124` | **4 B**: `{band=0, vap_id=0, channel=6, 0}` |
| 7 | `chan_tx_cali` | `g0 id1` `0x07E8` | **1 B**: `{band=0}` |
| 8 | `ap_ssid` | `g0 id1` `0x0005` | 36 B: `{len, 0,0, ssid[33]}` |
| 9 | `ap_cfg` | `g0 id1` `0x0127` | 156 B (same layout as T4; `[0x8B]=0` for band 0; `[0x93]=1`) |
| 10 | `bcn_interval` | `g0 id1` `0x0006` | 4 B `{interval}` — **not a stock message** |
| 11 | `vap_start_g0` | `g0 id1` `0x0065` | **12 B**: `{arg=0, mode=10 (derived, `vap_start_fsm_mode=1`), band=0, field=0, word=0, 0}` — the trailing `ap_vap_start` is skipped (single-post rule) |
| 12 | `band_start` | `g0 id1` `0x0242` | 5 B — **not a stock message** |
| 13 | (AP-up) | `g0 id1` `0x02EA` | 4 B `{0x3C15}` — **not a stock message** (`mgmt_filter=1`/ap_mlme) |
| 14 | (assoc) | `g0 id 7` | 180-B wire / 168-B body, field offsets identical to T5 #1 (mode=2, rssi) |
| 15 | (assoc) | `g0 id1` `0x07D2` | 4 B `{user_idx, 1}` then `{user_idx, 3}` |
| 16 | (assoc) | assoc rsp TX | mgmt carrier |

Not sent by us on the AP/assoc path: `0x0073{3}`, the second `0x0124`, `0x015D`, `0x0052`,
`0x01CF`, `0x003C`, `0x000B`, `0x006F`, `0x00EC`, `0x02BD`, `0x02C2`, `0x00E8`,
`0x011E`, `0x07E7`, `0x07D9`, `0x00F7` (on 2.4), the `g0 id2` alg family, `g0 id12`,
`g0 id22`, `g0 id32`, `g0 id36`, and the whole per-user family beyond `0x07D2`
(`0x07D1/0x07D3/0x07D4/0x07D5/0x07D7`, `g0 id 8`, `g0 id 5`) — the last group is gated
off by `ap_mlme_user_cfg=0`.

---

## T7. THE DIFF — vendor vs ours (ranked for the unicast-auth drop)

Verdict codes: **M** MISSING (the stock sends, we do not), **D** DIFFERENT (body/order/
carrier differs), **S** SAME. Rank = likelihood of contributing to the unicast-auth drop
(the client's auth is never ACKed/delivered while probe requests are).

| rank | message | vendor (stock 2.4) | ours | verdict | why it ranks here |
| ---: | --- | --- | --- | --- | --- |
| 1 | **the bandwidth byte** in `0x0069[2]` and `0x0065[3]` | `2` (both frames; 2.4 GHz 20 MHz) | `0` (both; both hard-coded) | **D** | both write `mctx[0x12]`; the VAP start is the last writer, so our final per-VAP context is 0 where the stock's own setup is 2 — the only remaining body delta in the per-VAP context |
| 2 | `0x0073` sequence/timing | `{3}` early, then the state-1 transition posts `0x0124` + `0x015D` and `{1}` immediately before the `0x0065` | one `{1}` early, before the channel/SSID/AP config | **D** | the AP-UP side effects (`0x4F214`/`0x4E4DC`, per-chip message CA `0xB1E60`) run against an unconfigured VAP and are never repeated; an enable-like action at the wrong point of the VAP lifecycle |
| 3 | `0x0124` at AP-UP | posted again from the state-1 transition, `body[1]` = bandwidth enum `1` (2.4 20 MHz) / `7` (5G 80 MHz) | one post, `body[1]` = VAP index `0` | **D** | the stock re-programs the channel context at AP-UP; `body[0]/[2]/[3]` consumers are decoded, `body[1]`'s is not [U] |
| 4 | `0x0127` field rules | `[0x8B]` gated on the bandwidth field (1 @ 2.4); `[0x93]` = 1 on the start frame / 0 on re-posts [U]; interval only on the start frame | `[0x8B]=0` (band gate), `[0x93]` always 1 | **D** | beacon/HT IE content; not the admission gate |
| 5 | the assoc per-user family | `0x07D7`→`0x07D1`→assoc rsp→`0x07D3`→`0x07D2{3}`→`0x07D5`→`g0 id 8`→`g0 id 5`→`0x07D4` | only `0x07D2{1}`/`{3}` + assoc rsp; family gated off | **M** | required for the 4-way/DHCP after the auth is admitted; cannot cause the auth drop |
| 6 | `0x00F7` on 2.4 | 136-B country/descriptor, **both bands** | absent on band 0 (40-B body only on band 1) | **M/D** | regulatory/descriptor install; the bench's 2.4 RX runs without it |
| 7 | steady-state 2.4 keys (`0x0052`, `0x01CF`, `0x015D`, `0x003C`, `0x000B`, `0x006F`, `0x00EC`, `0x02BD`, `0x02C2`, `0x07D9`) | present | absent | **M** | PHY/MIB defaults; low causal proximity to a per-address admission |
| 8 | `g0 id 2` alg config (`0x0101`) | 4 sends at init/reconfig | absent | **M** | RF/algorithm parameters; our PHY is seeded from `wifi_block.bin` and RX counters move |
| 9 | `g0 id 22` chan sync / `id 12` scan / `id 32` app IE / `id 36` BSS color | present | partial/absent | **M** | channel context and HE BSS color; not admission |
| 10 | `0x0064` create body length | 24 B (the WAL body, `[6]=0` in both) | 20 B (`[6]=0`) | **D** | the create worker consumes `[0]/[1]/[4]/[6]` (same in both); the extra 4 B tail is the WAL cookie [I] |
| 11 | `0x0000` MAC value | generated locally-administered MAC | AP netdev MAC | **S (effect)** | the beacon BSSID and the firmware identity are self-consistent in both; not a delta |
| 12 | `g0 id 7` user_add | 168-B body, uid@0/MAC@2/mode@0x8E=2/rssi@0xA4 | identical layout | **S** | - |
| 13 | `0x07D2` | 4 B `{uid,state,pad}` | identical | **S** | - |
| 14 | `0x0065` `body[1]` / `body[2]` | mode 10 (HE), band 0 | mode 10 (derived; the accepted line sets `vap_start_fsm_mode=1`), band 0 | **S** | the protocol clobber is NOT live (checked against the accepted H2 line) |
| 15 | our **extra** messages | none | `0x0006`, `0x0242`, the C2 create (`0x0064` type 1), `0x02EA` | **D (ours extra)** | no vendor counterpart on this path; the ladder currently depends on `0x0242`/`0x0006` for the beacon arm; `0x02EA` is refuted (T8) |
| 16 | RX enable / transport registers | register-only program | replicated | **S** | [V\*] |

---

## T8. The previously suspected deltas — verdicts after checking the vendor code

| candidate | verdict | evidence |
| --- | --- | --- |
| `0x006D` auth mode | **WAL-only, cannot be sent on the g0 carrier**; firmware table A has no `0x006D` row. Our driver *does* have the WAL envelope builder (`ap_start_mode=1`, `HAF_FRAME_AUTH` cmd `0x006D`) if it is ever wanted | [V] vendor `wal_cfg80211_set_auth_mode` builds a WAL cfg event (8 B data: `{cmd, len 4, u32 auth_type}`) |
| `0x07E8` TX cali | **we do send it**; 2.4 body `0x00` matches the stock's 2.4 value. Only the 5G status values differ (`1` vs stock `2`/`3`) | [V] capture + `hi5622_chan_txcali.c` |
| `g2 id 0x18` MAC-ISR status forward | **not a setup message** and **not in the stock capture**; a runtime per-IRQ service frame. Not on the AP-bring-up path | [V] capture family census; [V\*] `wifi-vendor-cmds` |
| `0x0127` exact body | **we match the layout**; only the two field-rule deltas of T7 #4 | [V] T4 vs `hi5622_ap_frames.c` |
| `0x0101`/PSD | the stock's `g0 id 2` alg-config family (key/syn id `0x0101`), 4 sends — not an AP-start message, not a PSD register block. No vendor AP-path sender for PSD | [V] capture; [V\*] `wifi-vendor-cmds` |
| `0x00EB` | **REFUTED: no direct caller in the 2.5.24 module** (`hmac_config_set_chip_max_user` is defined but has no call site in the decompiled text; the AP-add path calls `hmac_config_set_max_user`, which is host-state only and sends nothing). Not on the AP path, absent from the stock capture | [V] module decompile + capture |
| `0x02EA` mgmt filter | **REFUTED as a stock path**: the stock never sends it (capture + the cfg80211 hook is a stub; reachable only through a private WAL ioctl). Our posting is a superset, not a missing delta | [V] capture; [V\*] `wifi-vendor-ap` §2.3 |
| `g0 id 7` 0xa8-B body | **we match**: 180-B wire, field offsets identical, AP user mode 2 | [V] T5 #1 vs `hi5622_sta_ops_logic.c` |
| per-user family bodies | **now fully decoded** (T5 #3/#4/#6/#8/#9/#11); ours sends only `0x07D2` and gates the rest off | [V] vendor senders `0x63580/0x63338/0x73688/0x73938/0x634a4/0x73400` |

---

## T9. Registers

* The vendor's AP-bring-up and MLME path is **message-driven**: the `hmac_config_*` /
  `wal_*` / `hmac_ap_up_*` / `hmac_fsm_*` functions end in `hcc_msg_tx` or host-memory
  writes; no MMIO register write exists on that path [V\* `wifi-vendor-mlme` RELOC
  census].
* The RX enable (free/completion rings, ring fill, interrupt mask), the ETE/HCC
  transport and the PCIe message mailbox are **registers only, no H2D message**, and our
  driver replicates them (`rx_enable=1`, `hcc_*`, `txq_publish=1`) [V\*].
* Host-writable AP-path registers we do **not** write: none identified that the stock
  writes on this path. The hard-MAC admission/ACK surface (SMAC chain pairs) is written
  by the firmware from the `0x0000` worker, not by the host [V\* `wifi-ack-path`].
* Never-write rules inherited: CA `0x400392F0`; never read the RC misc window
  `0x10161000` (`AGENTS.md`).

---

## T10. Reproduction (host-only)

```
# 1. the stock capture census/timeline (clean-room decoder in this lane;
#    output to local scratch, the raw log stays out of the repo)
python3 opensource/docs/incoming/wifi-stock-diff/tools/stock_timeline.py \
    build/wifi-stock-h2d-census/h2d-stock.log > /home/shibbityshwab/stockdiff/evidence/STOCK-TIMELINE.txt

# 2. per-key body field maps
python3 opensource/docs/incoming/wifi-stock-diff/tools/fieldmap.py \
    build/wifi-stock-h2d-census/h2d-stock.log 0x0127

# 3. the vendor module decodes (full decompile already at)
#    /home/shibbityshwab/vendormlme/evidence/ko-dump.c
#    symbols: /home/shibbityshwab/vendormlme/evidence/ko-text-syms.txt
#    the sender functions used here:
#      hmac_config_send_event / FUN_0006714c (alloc), hmac_config_set_mac_addr,
#      hmac_set_mode_event, hmac_config_vap_state_syn, hmac_fsm_change_state,
#      hmac_chan_follow_reset_channel, hmac_config_start_vap_event,
#      hmac_config_start_vap_ap, hmac_config_do_start_vap, wal_cfg80211_start_ap,
#      wal_cfg80211_fill_beacon_param, wal_start_vap, wal_send_set_ssid_event,
#      hmac_user_add, hmac_user_add_notify_alg, hmac_handle_connect_rsp_ap,
#      hmac_config_user_asoc_state_syn, hmac_config_user_info_syn,
#      hmac_config_user_cap_syn, hmac_config_user_mpdu_info_depth,
#      hmac_init_user_security_port, hmac_config_user_rate_info_syn

# 4. our census source
#    /home/shibbityshwab/apmlme/tree/{hi5622_scan_logic.c,hi5622_scan.c,
#        hi5622_ap_frames.c,hi5622_vap_fsm.c,hi5622_vap_start_g0.c,
#        hi5622_sta_ops_logic.c,hi5622_ap_mlme.c,hi5622_vapscan_provider.c,
#        vapstart_frames.c}
#    module params: modinfo /home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko
```
