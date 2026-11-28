# REPORT — the vendor stack's AP/association reference: the AUTH RX path, the AP-start H2D set, and who writes the station-admission table

**Lane:** `wifi-vendor-ap` (host-only, bounded). **Written:** 2026-11-28 (repo clock).
**Host-only:** no router contact, no network, no build, no git; nothing written outside
`opensource/docs/incoming/wifi-vendor-ap/` and `/home/shibbityshwab/vendorap/`. No vendor
binary/byte is reproduced — only CAs, symbol offsets, mnemonics and derived values.

Inputs (read in place, never copied):

| artifact | value |
| --- | --- |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko`, 3,564,728 B, ELF32 ARM EABI5 relocatable, not stripped (4,566 functions) |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, **CA = file offset + 0x40000** |
| decompiler (module) | Ghidra 12.2 full dump `/home/shibbityshwab/vendorassoc/ko25-dump.c`; **dump address = symbol address + 0x10000** |
| decompiler (firmware) | Ghidra 12.2 import `-processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000`; raw-Thumb capstone for the unanalysed regions |
| xrefs | rizin 0.9 (`-b 32 -a arm -m 0x40000`, `aaa`, `axtj`) on the raw firmware |
| stock kernel ABI | `build/linux-kbuild/linux-5.10.201` (the tree that exports `cfg80211_rx_mgmt_khz`; see §2.4) |

Grades: **[V]** re-derived here from the pinned artifacts by Ghidra/rizin/capstone;
**[V\*]** committed earlier lane/bench datum; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph, then the ranked list)

The vendor is a **full-offload AP**: for a STATION's AUTH arriving at the AP the vendor **host
driver itself terminates the auth** — it never forwards the auth request to hostapd and never
calls `cfg80211_rx_mgmt` for it. The firmware delivers management frames to the host as
**HCC group 1 id 0x0d**; the host's chip dispatch table routes id 0x0d to
**`hmac_rx_process_mgmt_event`**, whose AP-state FSM handler **`hmac_ap_up_rx_mgmt`** matches
subtype 0xb0 and calls **`FUN_0005dc50`**, which builds the auth response in the driver
(`hmac_encap_auth_rsp`), transmits it through `hmac_tx_mgmt_send_event`, and only records an
"exist user auth node"; the only frames the AP FSM forwards to `cfg80211_rx_mgmt` are probe
requests / some action frames, via the WAL internal event (group 2 id 9 →
`wal_send_mgmt_to_host`). The per-VAP RX controls are message-driven: **`0x0000` set_mac**
(the 12-byte unicast-address admission record in firmware), **`0x0069` set_mode_event**
(the per-band RX-context mode program), and **`0x0073` vap_state_syn** (state 4 runs the
per-VAP start); the management-subtype filter **`0x02EA`** exists but the vendor's standard
`cfg80211` registration hook is a log-only stub — it is only reachable through the vendor's
private WAL userspace ioctl, not through stock hostapd. The admission-table writer census says
**the vendor's only pre-association path into the 12-byte table is `0x0000` set_mac**; the
firmware has a *second* apply caller (the runtime user/station key-`0x0007` handler
CA `0x9832C` at call site `0x989F4`) but it belongs to the post-association user family and
the vendor never sends it before the first auth.

**Ranked vendor-only steps for the station's AUTH (most → least load-bearing):**

| # | vendor step | evidence | ours | replicate? |
| ---: | --- | --- | --- | --- |
| **R1** | `g0 id1 key 0x0000 set_mac` (8 B = AP MAC + 2 pad) right after `0x0064` vap-add; firmware worker CA `0x840B4` writes the VAP MAC + (when `[ctx+0x3E9]==2`) the SMAC chain-A pairs and the 12-B unicast admission record via CA `0xF4744` | §4.2, §2.5 | the plan historically had none; the `wifi-vapmac-fire` patch adds it (knob) | **YES — the pre-auth admission message; not substitutable** |
| **R2** | `g0 id1 key 0x0073 vap_state_syn`, **body {4}** after the VAP start (state 4 = AP-UP runs the per-VAP start CA `0x971D8` + band start CA `0xB1E60`); the vendor sends it on *every* FSM transition (stock n=4) | §3 | our line's state byte was `1` in the 14:00 lineage (wrong); a `{4}` fire was run later | **YES — cheap, vendor-exact** |
| **R3** | `g0 id1 key 0x0069 set_mode_event`, 4 B `{mode, band, bandwidth}` taken from the VAP object (`vap+0x0F/+0x11/+0x12`); the worker CA `0x839B4` **unconditionally** programs the RX mode (CA `0xF4EF4`: per-band control bit + the 16-entry `+0x54` mode field; CA `0xF4DEC` timing) | §2.6 | implemented (`vap_set_mode`); the 15:45 probe shows the field is set correctly — **not** the remaining gate | yes (done); keep |
| **R4** | the vendor **answers the auth in the driver** (no cfg80211/hostapd round-trip for auth); the auth response is a TX mgmt frame | §2.2 | our design expects hostapd to answer via cfg80211 mgmt RX | optional architecture change; only matters once the frame is admitted |
| **R5** | `g0 id1 key 0x02EA` per-VAP mgmt-subtype filter (4 B bitmap, `bit N = subtype N`; firmware worker CA `0x49E54`, consumer CA `0x918EC`) | §2.3 | our driver posts it from `update_mgmt_frame_registrations` | **NOT a stock path** (vendor's cfg80211 hook is a stub); the filter fire already showed it is not the unicast gate |
| — | WAL-only `0x006D` auth mode; `0x07E8` chan TX cali; `g2 id 0x18` MAC-ISR forward | §3 | absent | `0x006D` impossible on the g0 carrier; `0x07E8` TX; `g2 0x18` runtime service |

If R1+R2+R3 are all vendor-exact and the auth still does not arrive, the residue is **not a
missing host message**: it is the create-body bind/ordering (`[vap+0x4B0]`, the
`0x44BBC` store) and the SMAC-side comparator — the vendor reference here adds no further
message.

---

## 1. Method and evidence files

* Module decompile: the pinned 2.5.24 module `ko25-dump.c` (4,566 functions). Function
  identity is the module symbol address; dump address = symbol + 0x10000.
* Module D2H dispatch tables: decoded from the `.data` arrays the init code registers
  (`hcc_msg_register_tab_chip`) with pyelftools + relocation resolution
  ([tools/msg_tables.py](tools/msg_tables.py), output
  [evidence/ko-msg-tables.txt](evidence/ko-msg-tables.txt)). The three tables are
  `.data+0x584` (group 1, 28 entries, 12-B `{id,0,handler,0}`), `.data+0x1C74` (group 2,
  19 entries) and `.data+0x6D4`/`.data+0x764` (the main-init group 2/3).
* Firmware xrefs: rizin whole-image analysis (`aaa`) + `axtj`; the two `0xF4744` call sites
  and three `0xB073A` call sites were re-confirmed by hand-disassembly of the exact Thumb BL
  at the reported CAs.
* Target call chains and message senders are tabulated in
  [evidence/rx-chain.txt](evidence/rx-chain.txt) and
  [evidence/relevant-senders.txt](evidence/relevant-senders.txt).
* Everything below is host-only static decode; the vendor's *hostapd* behaviour (what the
  stock userspace does) is outside the artifacts and is only cited where a prior lane
  measured it **[V\*]**.

---

## 2. Q1 — the vendor's management RX path, HAL → cfg80211, and the per-VAP RX enabling

### 2.1 The D2H dispatch: firmware → host driver

The firmware reports a received management frame to the host on **HCC group 1, id 0x0D**
("g1 id13"). The host driver's group-1 chip table (28 entries at `.data+0x584`) maps it
exactly [V]:

```
entry[08]  id=0x000D  ->  hmac_rx_process_mgmt_event   (symbol 0x00049FE0)
entry[09]  id=0x000E  ->  hmac_mgmt_rx_delba_event
entry[00..]  0x0000 hmac_sdt_up_reg_val, 0x0001/0x0002 BA add/del, 0x0005 syn_info,
             0x0009 bandwidth_syn, 0x000B ch_status_syn, 0x0010 scan_complete,
             0x0011 chan_result, 0x0012 acs_response, 0x0014/0x0015 disasoc/deauth,
             0x0016 chan_switch_complete, 0x0018 tbtt, 0x0019 radar, ...
```

(evidence/ko-msg-tables.txt; the group-2 table there also names the host-internal
"mgmt to host" event: `entry[09] id=9 -> wal_send_mgmt_to_host (0x001365D4)`.)

### 2.2 The exact steps, HAL RX → cfg80211

```
firmware MAC RX                         [CA-side: the RX builder; see ../wifi-vendor-assoc §1]
  -> HCC D2H group1 id 0x0D
  -> hmac_rx_process_mgmt_event (0x49FE0)                          [V, table above]
       hmac_rx_event_pre_process (0x59C38): drop the 0x3C-byte event prefix,
         copy 0x30 bytes of RX info into the netbuf
       vap = g_st_mac_res[u8[netbuf+0x1E]]                        (the VAP id byte)
       hmac_rx_mgmt_hsan_rpt(vap, netbuf)
       if u8[netbuf+0x1D] & 0x20:  hmac_rx_mgmt_frame_notify(vap, netbuf, fc0>>4)
            -> per-subtype mask test on mac_vap+0x180 (see 2.3)
            -> hmac_rx_mgmt_frame_notify_check: WEXT IWEVCUSTOM "Manage.auth <len>"
               via wireless_send_event         (observability only, not cfg80211)
       if u8[netbuf+0x1D] & 0x40: return    (host-only frame; skip the AP FSM)
       hmac_rx_process_mgmt_event_proc -> hmac_fsm_call_func_ap(vap, 0, netbuf)
  -> AP state's RX handler = hmac_ap_up_rx_mgmt (0x5E790)          [V: hmac_fsm_init sets
       DAT_00290DBC = DAT_00290DD0 = hmac_ap_up_rx_mgmt for the AP states]
```

`hmac_ap_up_rx_mgmt` filters (blacklist, WPS IE, DFX log) and dispatches on subtype. The two
paths that matter:

* **AUTH (subtype 0xB0) — answered inside the driver, no cfg80211:**
  `FUN_0005DC50` (0x5DC50) does RSSI threshold / PMF-auth-protect checks, then for open /
  shared auth builds the response with `hmac_encap_auth_rsp` (0xB03DC), records the
  "exist user auth node" (`hmac_ap_auth_chip_exist_user_proc`), and **transmits the response
  itself** with `hmac_tx_mgmt_send_event` (0x50394). The FT/SAE algorithms (auth algo 2/3/
  0x60) go to `hmac_ft_ap_up_rx_auth_req` instead. **No `hmac_send_mgmt_to_host`, no
  `cfg80211_rx_mgmt`, no hostapd involvement on this path** [V, evidence/rx-chain.txt].
* **PROBE REQ (and a few action-class frames) — forwarded to the host:**
  `hmac_send_mgmt_to_host` (0x52464) copies the frame into an internal hcc event
  (`hcc_msg_alloc(0x1C)`, `pb[6]=9`, group-2 id 9, `pb+0x18` = VAP netdev name, `pb+0x10` =
  len, `pb+0x14` = freq, `pb+0xC` = frame) and posts it with `hcc_msg_tx`; the WAL table's
  group-2 entry 9 is `wal_send_mgmt_to_host` (0x1365D4), which finally calls:
  * AUTH frame with auth algorithm **not** 0x60 and **not** 3 → `wal_set_rx_auth_to_host`
    (0x133B9C) → workqueue → `oal_cfg80211_send_rx_auth` (0x107E0) → **`cfg80211_rx_mlme_mgmt`**
  * anything else → `oal_cfg80211_rx_mgmt` (0x1080C) → **`cfg80211_rx_mgmt_khz(wdev,
    freq_kHz, 0, frame, len, …)`**
  (this auth special-case is the *station-mode / forwarded-frame* branch; in AP mode the
  auth request never reaches it — see above [V].)

### 2.3 The per-VAP management-subtype filter (`0x02EA`) — the RX FILTER

* Sender: `hmac_config_set_mgmt_frame_filters` (0x67C48) ORs the requested bitmap into
  `mac_vap+0x180` and calls `hmac_config_send_event(vap, 0x02EA, 4, body)` [V].
* Firmware worker (prior lane, re-used): Table A key `0x02EA` → CA `0x49E54` ORs the body
  u32 into the VAP object `+0x188`; the host-list enqueue CA `0x918EC` computes
  `bit = (u16[vap+0x188] >> subtype) & 1` and marks the frame [V\*].
* The host-side mask is read in `hmac_rx_mgmt_frame_notify` as the VAP's subtype bitmap
  (`vap+0x1128` = `mac_vap+0x180`, i.e. the same word the sender ORs) [V].
* **The standard cfg80211 registration path is a stub.** The module's `cfg80211_ops` table
  is at `.data+0xEB0` (base fixed by `change_virtual_intf` at `.data+0xEC4` = field
  `0x14`); its **`update_mgmt_frame_registrations`** slot is `.data+0xFBC` — the only
  non-NULL entry in the six-field run `set_power_mgmt` (`.data+0xFAC`) … `sched_scan_start`
  (`.data+0xFC8`), i.e. field `0x10C`, exactly `update_mgmt_frame_registrations` in the
  5.10 `struct cfg80211_ops` order (the older `mgmt_frame_register` op does not exist in
  this kernel tree). That slot is `wal_cfg80211_mgmt_frame_register` (0x10483C), which only
  logs `enter.if_type` and returns [V]. The real sender is reached only from the vendor's
  private WAL ioctl: `wal_ioctl_set_mgmt_frame_filters` (0x10882C) →
  `wal_cfg80211_set_mgmt_frame_filter` (0x128480) →
  `wal_cfg80211_start_req(…, 4, 0x2EA, 1)` → WAL g2 id 0 command `0x02EA` [V].
  Consequence: **stock hostapd's `nl80211_register_mgmt` never programs the device filter**;
  the 0x02EA fire on the bench was our own superset, and it did not unblock unicast auth.

### 2.4 The kernel-side filter that *does* gate cfg80211 delivery

The stock-compatible kernel tree (`build/linux-kbuild/linux-5.10.201`) implements
`cfg80211_rx_mgmt` as a MHz→kHz inline wrapper around `cfg80211_rx_mgmt_khz`
(`include/net/cfg80211.h:7221`), and `cfg80211_rx_mgmt_khz`
(`net/wireless/mlme.c:758`) returns **false unless** (a) the wiphy's
`mgmt_stypes[wdev->iftype].rx` bitmap has the subtype bit, and (b) a matching
`wdev->mgmt_registrations` entry exists (frame-type match, plus optional match-data). The
vendor module imports exactly these two symbols (`U cfg80211_rx_mgmt_khz`,
`U cfg80211_rx_mlme_mgmt`). So for the frames the vendor *does* forward, cfg80211's own
userspace registration is the last gate; the driver-side 0x02EA filter is a second, earlier
gate that the stock path leaves at its firmware default.

### 2.5 The per-VAP RX mode / VAP state / admission messages (the "hmac_config_* around the VAP start")

| key | vendor sender | body | firmware consumer (prior lane + this lane) |
| --- | --- | --- | --- |
| `0x0000` | `hmac_config_add_vap_mac_addr` → `hmac_config_set_mac_addr` (0x83668) | 8 B = VAP MAC[6] + 2 pad; called by `hmac_config_add_vap_sync_all` right after the `0x64` create | worker CA `0x840B4`: VAP MAC → `[vap+0x190]`; `[ctx+0x3E9]==2` → chain-A encoders `0xBD038`/`0xBC830`; builds the 12-B record and calls CA `0xF4744` (admission table `0x01067260`) |
| `0x0069` | `hmac_config_set_mode` (0x16EBD0) → `hmac_set_mode_event` (0x16B8B4) | 4 B `{vap+0x0F mode, vap+0x11 band, vap+0x12 bandwidth}` | worker CA `0x839B4`: VAP mode fields, VAP FSM CA `0xD4048`, **RX-context mode program CA `0xF4EF4`** (band0: control bit0 clear + 16 words at `[rxctx+0x2A4]+i*0x40+0x54` bits 25:26=0b10; band1 mirror) + CA `0xF4DEC` channel timing |
| `0x0073` | `hmac_fsm_change_state` (0xA66D8) → `hmac_config_vap_state_syn` (0x731F8) | 1 B FSM state; sent on **every** transition | worker CA `0x84920`: state 4 (AP-UP) → per-VAP start CA `0x971D8` + band start CA `0xB1E60`; state 1/7 also handled |
| `0x02EA` | `hmac_config_set_mgmt_frame_filters` (see 2.3) | 4 B subtype bitmap | worker CA `0x49E54` → VAP `+0x188` |
| `0x00B2` | `hmac_config_add_user` (0x9F2F4), from `hmac_user_add` | the user body (station MAC/idx) | Table A key `0xB2` worker CA `0x83B7C` — the **per-station** registration, sent on association (not pre-auth) |

The vendor's add-vap path also **fills two body bytes from the band object before sending the
`0x0064` create**: `hmac_config_add_vap` (0x16C95C) writes `body[0x10] =
*(u8*)(band_ctx+4)` and `body[0x12] = *(u8*)(band_obj+0xD25)`, then calls
`hmac_config_add_vap_sync_all` (create `0x64` → set_mac `0x0000` → `hmac_vap_sync_add`) [V].
Our 20-B `vap_add` frame must therefore carry the same `body[0x10]`/`body[0x12]` values for
the create worker's bind (`[vap+0x4B0]`) to succeed — the precondition the set_mac worker
needs to write the admission record.

---

## 3. Q2 — the vendor AP-start H2D set vs our ladder (the vendorcmds diff, re-checked on the 2.5.24 module)

Our ladder (current R5 lineage, from `../wifi-vendor-cmds` T2): `vap_add 0x0064`,
`desc_table 0x00F7`, `dfs_mode 0x01F7`, `ap_chan 0x0124`, `ap_ssid 0x0005`, `ap_cfg 0x0127`,
`bcn_interval 0x0006`, `vap_start_g0 0x0065`, `band_start 0x0242`, `ap_vap_start 0x0065`,
plus the C2 create (`0x0064`) and init `0x00D8`/`0x0320`. Vendor senders re-verified in this
lane (module symbols): `hmac_config_add_vap_sync_all` (0x16C6B8 → key 100), 
`hmac_config_add_vap_mac_addr` (0x16BF84 → `hmac_config_set_mac_addr` 0x83668, key 0),
`hmac_set_mode_event` (0x16B8B4, key 0x69), `hmac_config_vap_state_syn` (0x731F8, key 0x73),
`hmac_config_start_vap_event` (0x16B7FC, key 0x65), `wal_cfg80211_start_ap` (0x113634 →
channel helper, `wal_send_set_ssid_event`, `wal_cfg80211_set_auth_mode`, `start_ap_write_msg`
→ WAL `0xA0`/`0x127` + `wal_start_vap` → WAL `0x65`).

| vendor AP-start / VAP-add message | emitter | ours | verdict |
| --- | --- | --- | --- |
| `0x0064` VAP create | `hmac_config_add_vap_sync_all` | yes (C2 + plan) | ok; **body must carry `body[0x10]`/`body[0x12]`** from the band object (§2.5) |
| **`0x0000` set_mac** | `hmac_config_add_vap_mac_addr` | no (until the vapmac-fire patch) | **MISSING — the pre-auth admission + VAP identity message** |
| **`0x0069` set_mode_event** | `hmac_config_set_mode` | yes (vap_set_mode) | MISSING historically; now sent vendor-exact |
| **`0x0073` vap_state_syn** | `hmac_fsm_change_state` | sent, but body was `1` in the 14:00 lineage | **state must be `4` for the AP-UP per-VAP start; vendor sends 3 then 4** |
| `0x0124` channel | `wal_cfg80211_start_ap` first call (helper) | yes, but ordered after desc/dfs | **order diff: channel FIRST** |
| `0x0005` SSID | `wal_send_set_ssid_event` | yes | ok |
| `0x0127` AP config | `wal_cfg80211_start_ap_write_msg` | yes | ok |
| `0x0065` VAP start | `wal_start_vap` (WAL), and `hmac_config_start_vap_event` (g0) | yes, **twice** (early + final) | vendor: one, after `0x0127`; drop the early one |
| `0x006D` auth mode | `wal_cfg80211_set_auth_mode` (WAL g2 only) | no | **not representable on g0** (no Table-A row); not an RX gate |
| `0x02EA` mgmt filter | private WAL ioctl only (cfg80211 hook = stub) | yes (`update_mgmt_frame_registrations`) | ours is a superset; **not on the stock path**, not the unicast gate |
| `0x07E8` chan TX cali | `hmac_chan_tx_cali_sync` (0x46D9C) | no | TX-side (stock n=17); not RX |
| `g2 id 0x18` MAC-ISR status forward | `shuangta_irq_host_all` (0x3A394) | no | runtime RX *service*, not enable |
| `0x00EB` max-user | `hmac_config_set_max_user` | — | **not H2D** — decoded as host-side only [V]; no message |
| extras ours only | — | `0x0006` bcn interval, `0x0242` band start, `0x01F7` dfs mode | stock does not send them in the AP-start capture |

**So the vendor-only, RX-relevant AP-start messages are exactly `0x0000`, `0x0069`, `0x0073`**
(plus `0x006D` WAL-only and the `0x0124`-first ordering), and the AP-start set we can make
byte-identical on the g0 carrier is `0x0064 → 0x0000 → 0x0124 → 0x0005 → 0x0127 → 0x0065`,
with `0x0073 {4}` after the start and `0x0069 {mode,band,bw}` on mode change. There is **no
other RX-enabling H2D message** in the vendor AP start: no SET_RX_FILTER message beyond
`0x02EA`, and the RX ring/register enable carries no host message at all (prior lane
`../wifi-rx-vendor-diff`).

---

## 4. Q3 — does the vendor write the 16-slot/12-byte station-admission table from a path other than the set_mac worker?

**Table:** firmware MAC admission table, base RAM CA `0x01067260` (= host phys `0x4023F260`),
12-byte records, 16-byte allocation bitmap, allocator CA `0xB073A` (prior lane
`../wifi-mgmt-carrier` §3d/§3e [V\*]).

### 4.1 The xref census (fresh, rizin + hand-decoded Thumb BL) [V]

```
callers of CA 0xF4744 (apply/add a record):
  0x084164  = inside the g0 id1 key 0x0000 set_mac worker (CA 0x0840B4)   <- known
  0x0989F4  = inside firmware function CA 0x09832C                        <- NEW
callers of CA 0xB073A (slot allocator):
  0xF475C   = inside CA 0xF4744 itself
  0x06063E  = another allocator user (not the admission table: no 0x01067260 ref nearby)
  0xB2A78   = the admission-table management routine near the 0x01067260 literal at 0xB2BD0
literal 0x01067260 in code: CA 0xB2BD0 and CA 0xF48AC (inside CA 0xF4744)
```

`CA 0x9832C` is **the runtime key `0x0007` handler**: firmware table B (the runtime
user/station family at CA `0x10CD34`, stride 12 `{0, key, handler|1}`) has
`entry[0] key=0x0007 handler=0x09832D`; the table word at CA `0x10CD3C` is `0x0009832D` [V,
re-read here]. The handler builds a user/MAC record and calls CA `0xF4744` at `0x989F4`; it
also requires `[vap+0x4B0] != 0` and `[vap+0x4B8] != 0` before the apply (same band-record
precondition as the set_mac worker), and it additionally programs a stride-0x50 per-user
record table (the loop after the apply) [V, capstone decode].

### 4.2 Which message reaches it?

* The **pre-association** AP path has only Table A (the `g0 id1` config-key table at
  CA `0x10C244`) keys. The set_mac worker is Table A key `0x0000`; **no other Table A key
  writes the admission table** (prior lane census + this lane's apply-caller census) [V].
* Table B is the **runtime user/station family** (`0x0007..0x0022`, the small-id WAL/user
  command space; label from the handlers' contents — user object from `body[3]`, MAC in the
  body, the SMAC pair encoders — [V\*] prior lane, carrier mapping [U]). The vendor's host
  stack reaches that family only through the user/station path: `hmac_user_add` →
  `hmac_config_add_user` → Table A key `0x00B2` (add user) and the user-sync keys
  (`0x7D1`/`0x7D2`/`0x7D5`/`0x7D7`/`0x7D3`), all sent **when a client associates**
  (AP FSM assoc handler `FUN_0005D11C` → `hmac_user_add`), i.e. *after* the first auth. The
  vendor never sends them before the client's auth (prior lane `../wifi-macadmit-final` §3
  [V\*]; consistent with the host sender census re-derived here).
* The set_mac worker also has the hard precondition `[vap+0x4B0] != 0`; `[vap+0x4B0]` is
  stored by the `0x0064` create worker CA `0x449E4` only when the band object is published
  (CA `0x44BBC` store, four-gate block) — hence the create-body `body[0x12]` band selector
  and the create ordering matter for the admission record.

**Answer: no — for a station's AUTH arriving at the AP, the vendor's only admission-table
writer is the `0x0000` set_mac worker.** The firmware does contain a second apply caller
(runtime user/station key `0x0007`, CA `0x9832C` → `0x989F4`), and the table has a
free/management routine near CA `0xB2A78`, but both belong to the post-association user
lifecycle; no vendor host message emits the key-`0x0007` family before the first auth. The
"vendor .ko's messages" check therefore **confirms** the set_mac worker as the sole
pre-auth path — it does not reveal a second pre-auth admission message.

---

## 5. Replicable fixes (ranked, exact messages + readbacks)

1. **R1 — post `g0 id1 key 0x0000` set_mac (8-byte body) immediately after the `0x0064`
   vap-add**, with the AP netdev MAC (the BSSID the client addresses), once per VAP.
   Preconditions: the `0x0064` create must have stored `[vap+0x4B0]` (the create body's
   `body[0x12]` band selector and the band-object publish), and the SMAC chain-A branch
   (`[ctx+0x3E9]==2`) is what additionally writes the chain pairs. If the record is needed
   with role 1 (`[[vap+0x4B0]+1]` is the role byte) and the beacon needs that byte 0, use
   the ledger's proven host-route (the role byte is the beacon suppressor; the
   `set_mac`-twice + FW-RAM byte write recipe is in `mem-entries` 13:45/15:40/16:30).
2. **R2 — post `g0 id1 key 0x0073` with body `{4}`** after the VAP start (and `{3}` if the
   flow drives the start state): the worker's state-4 branch runs the per-VAP start
   CA `0x971D8` + band start CA `0xB1E60`.
3. **R3 — keep `0x0069` vendor-exact**: 4 B `{mode, band, bandwidth}` from the VAP object
   (`vap+0x0F/+0x11/+0x12`); the worker's RX-mode program is unconditional, so the body is
   the only lever (the 15:45 bench probe shows the field set correctly at this point).
4. **Ordering:** `0x0124` channel **first** in the start_ap block, then `0x0005`, `0x0127`,
   and exactly **one** `0x0065`; drop `0x0006`/`0x0242`/`0x01F7` from the vendor-parity
   comparison (they are our additions).
5. **R4 (optional architecture) — driver-side auth response** as the vendor does it: since the
   vendor never delivers the auth request to hostapd, a full-parity implementation would
   answer auth in the driver (`hmac_encap_auth_rsp` equivalent + the mgmt TX carrier) and
   report the station to cfg80211 with `cfg80211_new_sta` after association. Do this only
   after R1/R2 stop the frame at the MAC; it changes the userspace contract and is not
   needed to make the vendor's *arrival* path work.
6. **Do not chase:** `0x02EA` (stub on the stock cfg80211 path; already fired, not the
   gate), `+0x50/+0x54` accept-all writes (masked; prior lane), the WAL-only `0x006D`, the
   per-user/chain pair writers of the user family (post-association).

Read-only probes that separate the remaining possibilities (from the prior lanes, in the
vendor's own terms): admission table `0x4023F260 + 12*n` for the record; `[vap+0x4B0]`
(non-0 = the create bind held); the SMAC chain-A pair words; the 16-entry RX-mode words at
`[rxctx+0x2A4]+i*0x40+0x54` (bits 25:26 per band); the per-VAP mgmt-subtype word
`mac_vap+0x180`.

---

## 6. Falsifiers / limits

* The firmware worker → host dispatch tables (groups 1/2) are **[V]**; the module function
  identities are **[V]**. The AP FSM auth branch is **[V]** from the decompile, and the
  absence of a cfg80211 call on that branch is explicit (no call site exists in
  `hmac_ap_up_rx_mgmt`/`FUN_0005DC50` for `hmac_send_mgmt_to_host`/`oal_cfg80211_*`).
* The "vendor never sends Table B before the first auth" statement is **[I]** — it rests on
  the handler contents + the prior lane's symbol-level user-path census, not on a fresh
  stock H2D capture with the small runtime ids. A capture showing a small-id WAL command
  before the first auth would refute it.
* The Table B carrier (which HCC channel/id selects the small-id runtime family) was **not**
  decoded: the table base `0x10CD34` is never loaded by an immediate in the analysed code
  (no literal, no movw/movt pair found in the whole-image scan), so the dispatcher likely
  computes it from another base — this is the one [U] left in Q3.
* The second `0xF4744` caller's enclosing function was established by capstone
  (Thumb `bl` at `0x989F4` inside the function whose entry CA `0x9832C` is the Table B
  key-`0x0007` handler); the exact end-of-function boundary is not asserted.
* The 0x02EA filter's firmware consumer is a prior-lane result [V\*]; this lane re-derived
  the host side and the cfg80211 stub only.
* No vendor byte is reproduced; the rizin `.ko`/firmware artifacts stay local
  (`/home/shibbityshwab/vendorassoc/`, `/home/shibbityshwab/vendorap/`).

---

## 7. Reproduce

```
# module D2H dispatch tables (needs the local .ko; pyelftools in .provision-venv)
.provision-venv/bin/python opensource/docs/incoming/wifi-vendor-ap/tools/msg_tables.py

# firmware xrefs (rizin; whole-image analysis)
rizin -q -b 32 -a arm -e asm.arch=arm -e asm.bits=32 \
  -m 0x40000 /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin \
  -c 'e io.va=true' -c 'e anal.hasnext=true' -c aaa -c 's 0xF4744' -c axtj
# (same for 0xB073A and the 0x989F4 caller)

# module decompile (full dump already at /home/shibbityshwab/vendorassoc/ko25-dump.c)
ghidra-headless /home/shibbityshwab/vendorassoc/ghko proj \
  -import <repo>/rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko \
  -scriptPath <repo>/tools/ghidra -postScript DumpFuncs.java /home/shibbityshwab/vendorassoc/ko25-dump.c
```

Evidence inventory (lane, derived only): [evidence/ko-msg-tables.txt](evidence/ko-msg-tables.txt)
(the three HCC dispatch tables), [evidence/rx-chain.txt](evidence/rx-chain.txt) (the RX
call-chain call sites), [evidence/relevant-senders.txt](evidence/relevant-senders.txt)
(the AP-start/ RX senders with their keys). Scratch (local, not committed):
`/home/shibbityshwab/vendorap/` (rizin outputs, refs.txt, msg_tables.py) and
`/home/shibbityshwab/vendorassoc/ko25-dump.c` + the Ghidra project `ghfw`.
