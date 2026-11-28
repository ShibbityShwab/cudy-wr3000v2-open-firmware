# REPORT — the vendor MLME/AP state machine: the AP-UP FSM, the auth/assoc termination, the station admission record, and the EAPOL path

**Lane:** `wifi-vendor-mlme` (host-only, bounded). **Written:** 2026-11-28 (repo clock).
**Host-only:** no router contact, no network, no build, no git, no bench. Nothing is written
outside `opensource/docs/incoming/wifi-vendor-mlme/` and `/home/shibbityshwab/vendormlme/`.
**No vendor bytes are reproduced**: only CAs/section-relative symbol addresses, symbol names,
message ids, structure offsets and derived values. No session transcripts.

Inputs (read in place, never copied):

| artifact | value |
| --- | --- |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` — **3,564,728 B**, sha256 `de78ec07…c5fd9521`, md5 `4737fcb2…78ad8b35`, ELF32 ARM EABI5 relocatable, not stripped |
| module function census | 21,495 symtab entries, **3,847 `STT_FUNC`**; Ghidra discovers/decompiles **4,564** functions (the difference is symbol-less `static` bodies — see §1.2) |
| decompiler | Ghidra 12.2 + JDK 25 headless, ELF import with symbols, full dump → `evidence/` via `tools/gen_evidence.py`; **Ghidra address = module symbol address + 0x10000 for `.text`** (module is ET_REL: every section has `sh_addr = 0`, so a "symbol address" is a section-relative offset) |
| dispatch tables | re-derived from the module's `.data` arrays with relocation resolution (`tools/gen_evidence.py`; output `evidence/d2h-tables.txt`) |
| prior lanes folded in (not re-derived) | `../wifi-vendor-ap` (the auth-in-driver finding, the `g0 id1` carrier, the admission-table writer census), `../wifi-vendor-assoc` (`0x0069`/`0x0073` firmware workers, the RX-condition census), `../wifi-vendor-cmds` (H2D key catalogue / stock send counts), `../wifi-ap-mgmt`, `../wifi-fw-admit`, `../wifi-macadmit-final` |

Grades: **[V]** re-derived here from the pinned module (Ghidra/reloc/objdump);
**[V\*]** committed earlier lane/bench datum; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (then the map)

The vendor is a **full-offload AP with an in-driver MLME**: the hostapd-facing
`cfg80211` AP-side station API is *stubbed out*, and the driver/firmware pair own the
whole admission path.

1. **The AP-UP FSM is a 2-D function-pointer table in `.bss`, not a `switch`.**
   `hmac_fsm_call_func_ap(vap, event, arg)` indexes `[state*5 + event]` over a
   **4-state × 5-event** table; `hmac_fsm_call_func_sta` indexes `[state*13 + event]`
   over a **16-state × 13-event** table immediately after it (the two tables are
   contiguous: STA base = AP base + 0x50). The AP rows are:
   `state 0` = all NULL; **`state 1` = AP-UP** (`hmac_ap_up_rx_mgmt` on event 0,
   `hmac_ap_up_misc` on event 4); `state 2` = identical handlers (no in-driver
   transition writes 2); `state 3` = AP-WAIT-START (`hmac_ap_wait_start_misc` on event 4).
   `vap->mode` (`vap+0xfac`) selects AP (2) vs STA (1); the state byte is `vap+0xfb6`.
2. **Every FSM transition posts one HCC message**: `hmac_fsm_change_state` →
   `mac_vap_state_change` + `hmac_config_vap_state_syn` → **`g0 id1 key 0x0073`, 1-byte
   body = new state**. For an AP (`mode==2`) going *up* (state 1) it first runs
   `hmac_chan_follow_reset_channel` → **`g0 id1 key 0x0124`, 4 B channel**. The vendor's
   AP bring-up walks **3 → 1** (`hmac_config_start_vap_ap`), and the AP-UP *action* at
   state 1 is `hmac_config_start_vap_event` → **`g0 id1 key 0x0065`, 12 B** (start flag,
   mode, band, bandwidth, cookie).
3. **Auth is answered in the driver** (confirmed on this exact module): the mgmt event
   `g1 id 0x0d` → `hmac_rx_process_mgmt_event` → `hmac_fsm_call_func_ap(vap, 0, netbuf)` →
   `hmac_ap_up_rx_mgmt` → subtype `0xb0` → the symbol-less auth-request handler at
   module `0x4dc50` (Ghidra `FUN_0005dc50`). It validates RSSI/CAC/PMF, handles
   open/shared/SAE/FT algorithms, builds the response with `hmac_encap_auth_rsp`
   (module `0xa03dc`), records a **pre-association auth node** via
   `hmac_ap_auth_chip_exist_user_proc` → `hmac_ap_add_exist_user_auth_node`, and transmits
   the auth response with `hmac_tx_mgmt_send_event`. No `cfg80211_rx_mgmt` round-trip.
4. **Assoc is answered in the driver too.** Subtypes `0x00`/`0x20` →
   `hmac_ap_assoc_check_chip_exist_user_proc` (**creates the real station record** with
   `hmac_user_add`, but *only* if the auth node exists with result 1) →
   `hmac_ap_up_update_sta_user` (capability negotiation) → the symbol-less assoc-response
   sender at module `0x4d11c` (Ghidra `FUN_0005d11c`) which calls
   **`hmac_mgmt_encap_asoc_rsp_ap`** (module `0x9f148`; 40+ IE setters) and TXes it, and
   on success sets asoc state 3 → then `hmac_init_security` +
   `hmac_init_user_security_port` (`0x07D4`) + `hmac_config_user_info_syn` (`0x07D1`) +
   `hmac_config_user_rate_info_syn` (`0x07D5`) + `hmac_user_add_notify_alg` (`g0 id 8`) +
   `hmac_ap_save_user_assoc_req` + `hmac_handle_connect_rsp_ap` (**`g0 id 5`**, the
   association notification to host userspace).
   The stock `cfg80211` ops `add_station`/`change_station`/`change_bss` are **8-byte
   `return 0` stubs**; the only non-RX add-station entry is the private ioctl
   `wal_ioctl_add_sta_node` → `wal_config_add_sta_node` → `hmac_config_add_sta_node`.
5. **The station record** is the `hmac_user` object created by `hmac_user_add`
   (module `0x8eb34`): `hmac_add_user_init` allocates it (`hmac_user_alloc` +
   `mac_user_init`), then the driver sends **`g0 id 7`** (0xa8 B: `u16 user_id @0xc`,
   chip/vap ids, **`MAC @0xe..0x13`**, mode `@0x9a`, rssi `@0xb0`), then
   `hmac_add_user_post_proc` links it into the vap's user list and bumps the counts.
   Everything else the firmware learns about that station is the per-user config family
   `0x07D1`/`0x07D2`/`0x07D3`/`0x07D4`/`0x07D5`/`0x07D7` (+ `0x0072`/`0x0140`),
   and the DP-side `g0 id 8`.
6. **EAPOL has no AP-side state machine in the driver.** There is no `eapol_rx`
   function. EAPOL is a *data* frame (ethertype `0x888e`), classified by
   `mac_get_data_type_from_8023` → `data_type == 1`, logged
   (`hmac_rx_vip_frame_log_print` → `RX_EAPOL`), posted to the VIP event queue, and
   delivered up the data path to hostapd/hostapd's netdev. The only 4-way coupling is
   (a) **TX-side 4/4 detection** `hmac_is_eapol_key_ptk_4_4` in the TX-completion
   `hmac_tx_msdu_dscr_free`, which sets a per-user `bit_eapol_key_4_4_tx_succ` flag, and
   (b) that flag **gates the installation of the pairwise key in STA mode** in
   `hmac_user_add_key` (vendor-as-client); for the AP the key install arrives from
   hostapd through `cfg80211 add_key` → `wal_config_add_key` → `hmac_config_11i_add_key`.
   Frame classification is also used to (i) never forward EAPOL STA→STA
   (`hmac_rx_ucast_wlan_to_wlan_proc`) and (ii) allow unencrypted EAPOL through the
   crypto filter (`hmac_rx_filter_frame_encrypt`).

**The one-line state machine:** `init(0) → [start_ap] → wait_start(3) → [chan follow +
0x0073{1}] → AP_UP(1) → [auth rx → auth rsp + auth node] → [assoc rx → user add(g0 id7) →
cap sync → assoc rsp → security/user config] → [disassoc/deauth rx → user del] → 0`.

**Ranked "what this means for us" (details §8, full table `GAPS.md`):**

| # | vendor behaviour | ours | action |
| ---: | --- | --- | --- |
| 1 | `cfg80211.add_station/change_station/change_bss` are **stubs**; admission is RX-driven in the driver | we assumed a hostapd↔cfg80211 add_station flow | stop expecting hostapd to add stations; the AP MLME must be ours (or keep vendor's driver) |
| 2 | FSM + per-state messages (`0x0073` on every transition, `0x0124` on AP-UP, `0x0065` start) | no FSM in the clean-room driver at all; our ladder posts a fixed message list once | the ladder is a subset of one FSM edge; the state byte the firmware expects is `1` (AP-UP), reached **via 3** |
| 3 | assoc response encap = 40+ IEs (`hmac_mgmt_encap_asoc_rsp_ap`) | nothing | this is the largest single missing block |
| 4 | station record = `g0 id 7` + user config family `0x07D1..0x07D7` | nothing (our ladder has no per-station messages) | needed only once auth/assoc legal |
| 5 | EAPOL is data-plane + 4/4 TX flag; no MLME | nothing | low priority; hostapd does the 4-way once frames flow |

---

## 1. Method, artifacts and the one trap

### 1.1 Tooling actually used

* **Ghidra 12.2 headless** (TOOLING.md's mandatory first stop): ELF import of the module
  (`ghidra-headless <proj> proj -import hi5622v100_wifi.ko -scriptPath tools -postScript DumpFuncs.java dump.c`),
  4,564 decompiled functions, ~40 s. Confirmed against the pinned 3,564,728 B / md5
  `4737fcb2…` module (the older `../wifi-vendor-cmds` lane used a *different build*,
  3,581,748 B — **never mix their addresses with ours**; the key catalogue there is
  still usable because message ids are stable across builds).
* **Relocation census** over the ET_REL module (`tools/ko_rel.py`): every `BL` is an
  `R_ARM_CALL` against a symbol, so caller→callee and callee→caller graphs are exact
  without any disassembly heuristics. This is how the FSM's event-type→caller map and
  the "who sends this message" tables were built.
* **`objdump -dr`** to resolve the `.bss` table anchors and the literal pools (an ET_REL
  module has no link-time addresses; `.LANCHOR0` + `R_ARM_ABS32 .bss+addend` is what
  actually tells you where a table lives).
* `tools/dumpfn.py` (extract decompiled C by name), `tools/summ.py` (per-function
  call/tag summary), `tools/gen_evidence.py` (regenerates `evidence/*.txt`).

### 1.2 The symbol-less-static trap (important for anyone re-running this)

`3,847` functions have a `STT_FUNC` symbol; Ghidra finds `4,564`. The ~717 extra are
mostly *stripped-body* static functions: the module retains a `$a` (ARM mapping) symbol
at their entry but no name. Three of the most load-bearing AP functions are in that
class **and are called with plain `bl` from a named function, with no relocation**:

| Ghidra name | module addr | identity (from its own vendor log tags) | called from |
| --- | ---: | --- | --- |
| `FUN_0005cfcc` | `0x4cfcc` | `hmac_ap_rx_deauth_or_disassoc_filter` (PMF/DA filter) | disassoc/deauth case of `hmac_ap_up_rx_mgmt` |
| `FUN_0005d11c` | `0x4d11c` | `hmac_send_assoc_rsp` (`TX_ASSOC_RESP` log tag; calls `hmac_mgmt_encap_asoc_rsp_ap`) | two `bl` sites in `hmac_ap_up_rx_mgmt` |
| `FUN_0005dc50` | `0x4dc50` | auth-request handler (`hmac_ap_rx_auth_req*` log tags; calls `hmac_encap_auth_rsp`) | `hmac_ap_up_rx_mgmt` subtype `0xb0` |

If a lane greps only the symbol table it will conclude "no assoc-response function and no
auth handler exist" — the trap that produced the wrong "auth path = ?" in the mission
brief. All three were confirmed by disassembling the call site and reading the callee.

### 1.3 The decompile-order trap

The Ghidra C for `hmac_ap_up_rx_mgmt` is 1,216 lines of a jump-table flattened into
`if`/`else` chains; **its line order is not execution order**. Where this report states
an order it is derived from the **call-site address order** in the disassembly (all
calls in one linear basic-block region appear in address order). Section §4.3 lists the
two places where the decompile is genuinely ambiguous and that need a bench read.

---

## 2. Ingress: how an AP mgmt frame reaches the FSM

Re-derived dispatch (`.data` tables + relocation resolution, `evidence/d2h-tables.txt`):

```
firmware MAC RX -> HCC D2H group 1, id 0x0D
  -> hmac_rx_process_mgmt_event                module 0x49fe0   [V]
       hmac_rx_event_pre_process()             strip 0x3C event prefix
       vap = g_st_mac_res[vap_id*4 + 0x5a0]    (the u8 at netbuf+0x1E is the VAP id)
       hmac_rx_mgmt_hsan_rpt(vap, netbuf)
       if (netbuf+0x1D & 0x20)                 hmac_rx_mgmt_frame_notify(vap, netbuf, fc>>4)
                                               (WEXT IWEVCUSTOM "Manage.auth ...", observability only)
       if (netbuf+0x1D & 0x40) return          (host-only frame; AP FSM skipped)
       hmac_rx_process_mgmt_event_proc(netbuf, vap)      module 0x59f30
            if (vap->mode == 2)  hmac_fsm_call_func_ap(vap, 0, netbuf)     [V]
            else if (mode == 1)  hmac_fsm_call_func_sta(vap, 0, netbuf)
```

`hmac_rx_process_mgmt_event_proc` is the *only* AP FSM event-0 caller [V].
`vap->mode` is the byte at `vap+0xfac`: **1 = STA, 2 = AP** [V, `hmac_rx_process_mgmt_event_proc`
+ `hmac_fsm_change_state` + `hmac_config_connect_timeout`]. The state byte is `vap+0xfb6`
(`0x10` = `STATE_BUTT` = the vap has been deleted; `hmac_fsm_call_func_ap` refuses it) [V].

The firmware→host report for a *received* management frame is therefore **one D2H event
id (`g1 0x0d`) carrying the whole MPDU**; the host driver decides everything else.
`g1 0x0e` is the DELBA peer event; `g1 0x27`/`0x22`/`0x24` are FBT/CSI/etc. and are not
on the admission path [V, table].

---

## 3. (Q1) The AP-UP FSM

### 3.1 The tables (decoded)

`hmac_fsm_init` (module `0x968a4`) initialises two contiguous `.bss` tables
(`evidence/fsm-tables.txt`). The AP table base is the module-local `.LANCHOR0`
anchor; all five non-NULL stores are consistent with base = Ghidra `0x290da8`,
stride `5 dwords` (Ghidra data addresses are the store targets the decompiler
resolved; the first loop NULLs exactly `[base, base+0x50)` = 4 rows) [V]:

```
AP  FSM table  base = AP_BASE          index = state*5  + event   4 states  × 5 events
STA FSM table  base = AP_BASE + 0x50   index = state*13 + event  16 states × 13 events
```

AP rows (event 0 = "mgmt RX", event 4 = "misc/DFS event"; events 1,2,3 are NULL and have
no in-driver caller in this build) [V]:

| state | event 0 (mgmt RX) | event 4 (misc) |
| ---: | --- | --- |
| 0 | NULL | NULL |
| **1 = AP-UP** | `hmac_ap_up_rx_mgmt` (`0x4e790`) | `hmac_ap_up_misc` (`0x4ce4c`, radar only) |
| 2 (same handlers; no transition writes 2 [V]) | `hmac_ap_up_rx_mgmt` | `hmac_ap_up_misc` |
| 3 = AP-WAIT-START | NULL | `hmac_ap_wait_start_misc` (`0x4cdd0`, radar only) |

State semantics pinned from the transition sources [V]:
`hmac_config_start_vap_ap` (`0x16d8c0`) calls `hmac_fsm_change_state(vap, 3)` at entry and
`hmac_fsm_change_state(vap, 1)` once the protocol/scan state allows; on failure it calls
`(vap, 0)`. `hmac_start_bss_in_available_channel` (`0x58214`) calls `(vap, 1)` and on
`0x0065` failure `(vap, 0)`. `hmac_config_down_vap` → `(vap, 0)`.
`hmac_config_change_vap_state` (userspace path) → `(vap, 1)`. There is **no caller that
sets state 2** in this module; state 2 is a duplicate row (reserved / second "up"
flavour, identical handlers) [V].

STA rows (for contrast; only relevant to the AP question because the two tables are
adjacent) : 1 = STA-UP (`hmac_sta_up_rx_mgmt`), 4/6 = wait-join, 7 = wait-auth,
8 = wait-auth-seq2 (+auth timeout), 9 = wait-auth-seq4, 10 = wait-asoc,
11 = wait-asoc-rx (+asoc timeout) [V, `evidence/fsm-tables.txt`].

### 3.2 The dispatchers

```
hmac_fsm_call_func_ap(vap, type, param)      module 0x96a7c
  state = vap->state (vap+0xfb6);  if (state == 0x10) return 0   // deleted
  if (state > 3) return 0x65;                                    // "over limit"
  fn = AP_TABLE[state*5 + type];  if (!fn) return 0;
  return fn(vap, param);

hmac_fsm_call_func_sta(vap, type, param)     module 0x96b68
  fn = STA_TABLE[state*13 + type];  if (!fn) return 0;
  return fn(vap, param);
```

AP event-type callers in this build [V, `evidence/callgraph.txt`]:
type 0 ← `hmac_rx_process_mgmt_event_proc` (`0x49f64` site);
type 4 ← `hmac_dfs_radar_detect_event` (`0xacb10` site). No caller for 1/2/3
(they are NULL, so the dispatch returns 0 anyway).

### 3.3 Transitions and the HCC message each sends

`hmac_fsm_change_state(vap, new)` (module `0x966d8`) [V]:

```
if (new == 1 && vap->mode == 2 /*AP*/)              // AP going up
    hmac_chan_follow_reset_channel(vap)             // -> g0 id1 key 0x0124, 4B {chan,band,bw,0}
    (on reset failure only: log, skip the rest)
mac_vap_state_change(vap, new)                      // vap+0xfb6 = new
hmac_config_vap_state_syn(vap, 1, &new)             // -> g0 id1 key 0x0073, 1B {state}
if (new == 1 && vap->mode != 1) ... timer(s)        // AP: none; STA: 20 s ipaddr timer
if (new == 4 && vap->mode == 1) hmac_config_sta_update_rates(...)
```

`hmac_config_vap_state_syn` = `hmac_config_send_event(vap, 0x0073, len, &state)` — the
same 12-byte config header as every other H2D config message (`hmac_config_alloc_event`,
module `0x6714c`: `u16 key @+8`, `u16 len @+10`, body `@+12`, HCC **group 0, id 1**) [V].

The AP-UP path with all its messages (`hmac_config_start_vap_ap` → `hmac_chan_start_bss`
→ `hmac_start_bss_in_available_channel`, `hmac_start_all_bss_of_band` `0x1403b0` from the
band-start) [V for every call and id; [I] for the exact thread interleaving]:

| # | step (function) | HCC message | body |
| ---: | --- | --- | --- |
| 1 | `hmac_config_start_vap_ap` → `hmac_fsm_change_state(vap,3)` | `g0 id1 key 0x0073` | 1 B `{3}` |
| 2 | ... `hmac_band_in_init_scan`/protocol ok → `(vap,1)` | `g0 id1 key 0x0124` **then** `0x0073` | 4 B `{chan,band,bw,0}`, 1 B `{1}` |
| 3 | `hmac_start_bss_in_available_channel`: `mac_vap_init_rates` → `(vap,1)` (idempotent re-entry) → `hmac_config_start_vap_event(vap,1)` | `g0 id1 key 0x0065` | 12 B `{1, mode, band, bw, cookie(u32)}` |
| 4 | `hmac_chan_start_bss` → `hmac_chan_tx_cali_sync` | `g0 id1 key 0x07E8` | 1 B band |
| 5 | `hmac_vap_set_bssid`, `hmac_send_rsp_to_sme_ap` (a **no-op stub** [V]), `hmac_vap_sync_update` | — | — |
| 6 | failure of `0x0065` → `(vap,0)` | `g0 id1 key 0x0073` | 1 B `{0}` |
| 7 | down / stop_ap | `hmac_config_down_vap` → `(vap,0)`; `wal_cfg80211_stop_ap` also posts the AP-stop family | `0x0073 {0}` + stop messages |

There is **no AP-UP message beyond these** in the state machine itself: the AP-UP state's
own handlers only (a) dispatch received mgmt frames and (b) handle DFS radar events. All
station-level traffic is a consequence of (a) — §4.

### 3.4 State diagram (AP)

```
                    cfg80211.start_ap (wal_cfg80211_start_ap: 0x0124 chan, 0x0005 ssid,
                    0x006D auth-mode, 0x0127 AP-cfg, 0x0065 vap-start  -- [V* vendor-cmds])
                                        |
                                        v
  +------------------------------ 0 INIT --------------------------------+
  |                                    | start_ap                     |
  |              hmac_config_start_vap_ap: 0x0073{3}                  |
  |                                    v                              |
  |                            3 AP-WAIT-START ---- radar ---------> hmac_ap_wait_start_misc
  |                                    |  protocol/scan ok             |
  |              hmac_chan_follow_reset_channel: 0x0124{chan,band,bw}  |
  |              hmac_fsm_change_state(1):  0x0073{1}                 |
  |                                    v                              |
  |                            1  AP-UP  (state 2 identical, unreached) |
  |                     event0 |                | event4              |
  |               hmac_ap_up_rx_mgmt      hmac_ap_up_misc(radar)      |
  |                                    |                              |
  |               auth rx ---> auth rsp + auth node                   |
  |               assoc rx --> user add (g0 id7) + assoc rsp + cfg     |
  |               disassoc/deauth rx --> user del                      |
  |                                    |  start_bss: 0x0065{1,...}    |
  |                                    |  (+ 0x07E8 band cali)        |
  |                                    v                              |
  |                            AP-UP steady-state                     |
  |                                    | down_vap / stop_ap           |
  +----------------------------------> 0 INIT                          +
```

Event index map: **0 = mgmt RX, 4 = misc/DFS**; 1/2/3 unused/NULL.

---

## 4. (Q2) The management RX dispatch for an AP

### 4.1 The frame grammar used by `hmac_ap_up_rx_mgmt`

It reads the **first byte of the 802.11 header** (`fc0`) from the MPDU and dispatches on
`fc0 & 0xc` (type: 0 = mgmt) and `fc0 & 0xf0` (subtype); addresses are parsed with the
ToDS/FromDS bits of `fc1` (`fc1 & 2`, `fc1 & 3`), so `hdr_len` is 10/16/24 [V].
Msg length is the u32 at `netbuf+200`; it must be ≥ the header length [V].
This is a **subtype switch**, not a `cfg80211_rx_mgmt` forwarder.

### 4.2 Subtype → action table (`hmac_ap_up_rx_mgmt`, module `0x4e790`, 0x27e4 B) [V]

| subtype (`fc0&0xf0`) | frame | action |
| ---: | --- | --- |
| `0x80` (control type) | BlockAckReq | `hmac_up_rx_bar(vap, rx_ctrl, netbuf)` |
| type ≠ 0 | control/data | dropped (`caseD_7` = `return 0`) |
| `0x00` | Assoc Request | §4.3 assoc path |
| `0x20` | Reassoc Request | §4.3 (same handler; WPS IE scan differs; `fc0&0xfc==0x20` selects the reassoc header/IE offsets) |
| `0x40` | Probe Request | `hmac_send_probe_req_ie_to_host` + `hmac_send_mgmt_to_host(vap, netbuf, hdr_len, chan)` → **`g0 id 9`** to host userspace (cfg80211/WAL); optional ABPA dual-band silent-skip hook before it |
| `0xa0` | Disassoc | log `RX_DISASSOC`; `mac_vap_get_hmac_user_by_addr`; `hmac_multiap_handle_topo_change(...,1,reason)`; if user asoc_state == 3: `hmac_pmf_check_err_code` → `hmac_start_sa_query` **or** `FUN_0005cfcc` (PMF/DA filter) → `mac_user_set_asoc_state(user,1)` → `hmac_handle_disconnect_rsp_ap` → `hmac_user_del` (record destroyed) |
| `0xb0` | Auth | log `AUTH`; length check (`hdr+6`); **`FUN_0005dc50` = auth handler** (§4.4) |
| `0xc0` | Deauth | log `DEAUTH`; length check (`hdr+2`); `mac_get_reason_code_name`, `oam_nl_assoc_fail_send`, PMF check → SA-query / filter → `hmac_user_del` |
| `0xd0` | Action | `hmac_ap_up_rx_action*`: vendor-protected action (PW change), `hmac_mgmt_rx_action_ba`, MultiAP tunnel (`hmac_mulitap_tunnel_frame`), RRM neighbour req/rpt/meas rpt, FT action, SA-query req/rsp (`hmac_rx_sa_query_req/rsp`), then `hmac_rx_mgmt_send_to_host` for the ones userspace must see |
| `0x10`,`0x30`,`0x50`,`0x80`(mgmt beacon) | assoc/probe rsp, beacon | dropped |
| before the switch | all mgmt | `hmac_blacklist_filter_process`; if subtype `0xb0` and the blacklist verdict is "reject" → `hmac_multiap_handle_topo_change(...,3,0x6b)` + return; then the DFX operator log (`RX_*` frame-name table) |

Only two AP frames ever reach host userspace from this handler: **probe requests**
(`hmac_send_mgmt_to_host`, `g0 id 9`) and a subset of **action frames**
(`hmac_rx_mgmt_send_to_host`). Auth/assoc/deauth/disassoc are terminated in the driver.

### 4.3 The assoc path in detail (ordinal evidence = call-site address order) [V]

```
subtype 0x00 / 0x20
 1. hdr_len / msg_len check
 2. SA = hdr+10/16/24                                  (mac_addr local_6c)
 3. hmac_ap_assoc_check_chip_exist_user_proc(vap, SA, 6, &user_idx)   @0x4f05c
      a. mac_vap_find_user_by_macaddr -> if already present, handled by caller path (see 4.4)
      b. hmac_ap_find_exist_user_auth_node(vap, SA) -> REQUIRED, node+0xe == 1
         (i.e. the auth answer must have succeeded first)
      c. hmac_ap_rx_auth_chip_find_user_proc(vap, SA, 6, 1, &band?)
      d. hmac_user_add(vap, SA, &user_idx)             <-- THE STATION RECORD (§5.2)
      e. hmac_user_get_valid -> hmac_user_init_key + hmac_tid_clear
         mac_user_set_asoc_state(user, 1)              (asoc_state 1 = "associating")
      f. hmac_config_user_asoc_state_syn(vap, user)    -> g0 id1 key 0x07D2, 4B
      g. on failure of (d..f): hmac_ap_delete_exist_user_auth_node(SA) and drop
 4. hmac_multiap_is_reject_sta_assoc(vap, SA, 6) -> status 0x22 (multi-AP backhaul reject)
 5. hdpp_user_get_by_idx / hdpp_user_clear_defrag_res, hmac_pfm_rx_assoc_req (PFM/HIE)
 6. assoc-req IE scan: MD IE 0x36, vendor IEs 0x8cfdf0/1, 0x8cbebe/0x87, 0x1735/8
 7. hmac_ap_up_update_sta_user(vap, ...)                       @0x4fd24
      capability negotiation + writes the user record + config family:
      hmac_config_user_cap_syn(0x07D7), hmac_config_user_info_syn(0x07D1),
      hmac_update_sta_user_mode, hmac_user_set_avail_num_space_stream,
      hmac_smps_update_user_status, hmac_uapsd_update_user_para,
      hmac_mgmt_update_assoc_user_qos_table, hdpp_user_sync_write, hmac_pfm_hiex_rx_assoc_req,
      hmac_narrow_gain_update ... returns a status code (0 = accept)
 8. on 802.11r (FBT) capable users: hmac_ft_ap_up_rx_assoc_req @0x508b8 (early-exit branch)
 9. **response**: FUN_0005d11c = hmac_send_assoc_rsp                         @0x4fe34/0x50030
      hmac_mgmt_encap_asoc_rsp_ap(vap, &SA, status, aid, buf) -> 40+ IE setters
      hmac_tx_mgmt_frame_notify_func + hmac_tx_mgmt_send_event   (HCC mgmt TX)
      on success & status==0: hmac_pfm_add_user, hmac_config_user_mpdu_info_depth(0x07D3),
        hmac_user_set_asoc_state(user, 3)  -> g0 id1 key 0x07D2, 4B (asoc_state 3 = associated)
      on status!=0: deauth frame / SA-query / comeback-time (status 0x1e = "try later")
10. success path fixes up the rest:
      hmac_config_user_rate_info_syn(0x07D5)     @0x50914
      hmac_user_add_notify_alg                   @0x50928  -> g0 id 8 (HT/VHT/HE caps)
      hmac_ap_save_user_assoc_req                @0x5093c  (saves the raw assoc-req IEs on the user)
      hmac_handle_connect_rsp_ap                 @0x50948  -> g0 id 5 (assoc notification to host)
      hmac_multiap_handle_topo_change(...,2,...)
11. security/capability completion (same case, before/after response send per §1.3):
      hmac_init_security(vap, SA, 6)              @0x50290
      hmac_init_user_security_port(vap, user)     @0x502ac  -> g0 id1 key 0x07D4, 8B
      hmac_chan_sync, hmac_40M_intol_sync_data
      hmac_config_user_info_syn(vap, user)        @0x502f8  -> g0 id1 key 0x07D1, 16B
      hmac_config_vap_info(0x0072) / hmac_config_user_info(0x0140) @0x50074/0x50084
      hmac_user_sync_update
```

**Reject codes seen in the code (status_code written into the assoc response) [V]:**
`0x1e` = "come back later / SA-query in progress" (with the assoc-comeback-time IE),
`0x22` = MultiAP backhaul-station reject, `0x2b`, `0x68`, `0x7c`, `10` (assoc-comeback
10 = "try again"), plus `1` from a failed security init. The full reject taxonomy is in
`hmac_ap_up_rx_asoc_req_check_user_info` log strings; the numeric mapping to 802.11
status codes is 1:1 with the code passed to the response encap [V].

### 4.4 The auth path in detail (module `0x4dc50`, the symbol-less handler) [V]

```
hmac_ap_up_rx_mgmt sub 0xb0 -> FUN_0005dc50(vap, netbuf, hdr_len, msg_len)
 1. rssi_access_th check           hmac_ap_rx_auth_check_rssi
      if (vap->rssi_access_th != 0xff && rx_rssi < th-100) drop
 2. rx-ctrl null check             hmac_ap_re_rx_auth_protect_check
 3. existing-user / PMF check:     hmac_chip_find_user_by_macaddr + hmac_user_get_valid
      protected-auth against an existing user: compare seq/auth hdr fields;
      mismatch with PMF active -> drop (log "auth protect")
 4. CAC gate: (chip/band word +0xdc0 & 1) -> drop (log "cac state drop auth frame")
 5. algorithm dispatch (auth-alg byte from the auth body):
      0 = Open, 1 = Shared-Key (challenge: seq1 random challenge),
      2/3 = FT/SAE family, 0x60 = vendor auth,
      FT flag -> hmac_ft_ap_up_rx_auth_req(vap, netbuf)
 6. auth set: seq handling (seq1 -> random challenge for shared-key), then
      hmac_encap_auth_rsp(vap, netbuf, hdr_len, ..., &status, 0x80, &auth_result)
        -> builds the auth response (seq1/seq3 variants: hmac_encap_auth_rsp_seq1/seq3;
           hmac_encap_auth_rsp_get_user / _get_user_idx for existing users;
           alg 1 (WEP) -> hmac_config_11i_add_wep_entry; success -> hmac_user_init_key,
           60 s st_auth timer via hcc_timer_register_start(..., hmac_mgmt_timeout_ap, vap->auth_timeout))
      hmac_multiap_handle_rx_auth_req(vap, netbuf, status)
      hmac_mgmt_update_auth_mib(vap, netbuf)
 7. hmac_ap_auth_chip_exist_user_proc(vap, netbuf, auth_result)
      -> if status OK and (auth hdr field +0x1c == 0):
           hmac_ap_add_exist_user_auth_node(vap+0xfa8, SA, 6, auth_result=1)   <-- AUTH NODE
 8. hmac_tx_mgmt_frame_notify_func(vap, netbuf)
    hmac_tx_mgmt_send_event(vap, netbuf, len)     (HCC mgmt TX; the response goes on air)
 9. if (user index != 0xfff) hmac_mgmt_reset_psm(user)
```

### 4.5 The pre-association auth node ("exist user auth node") [V]

* Structure: **20 bytes** (`oal_mem_alloc(...,0x14,...)`): `+0` next, `+4` prev,
  `+8` MAC[6], `+0xe` **auth result / state**, `+0x10` jiffies timestamp.
* List: per-vap doubly-linked list, head `vap+0xbd8`, tail `vap+0xbdc`
  (`hmac_ap_add_exist_user_auth_node` inserts at tail; `hmac_ap_find_exist_user_auth_node`;
  `hmac_ap_delete_exist_user_auth_node` frees).
* Capacity: `*(u16 *)(vap_cfg + 0x46)` entries; overflow logs
  "can't store more mac_addr" and returns busy [V].
* Timer: `hmac_exist_node_auth_timeout_ap` (`0x4d31c`) — restart/unregister from
  `hcc_timer_restart/unregister`; expired nodes are deleted ("del mac_addr entry").
  The timeout value is the vap auth timeout (`vap_cfg+0xc`) [V].
* **This node is the admission ticket for assoc**: `hmac_ap_assoc_check_chip_exist_user_proc`
  refuses to create a user unless `find_exist_user_auth_node(SA)` exists **and**
  `node+0xe == 1`; otherwise it deletes the node and drops the assoc request [V].
  That is the vendor's in-driver "auth before assoc" policy — there is no other gate.

---

## 5. (Q3) The station admission record and its firmware writes

### 5.1 Three entry points, only one of them cfg80211

| # | entry | path | state |
| ---: | --- | --- | --- |
| A | `cfg80211_ops.add_station` | `wal_cfg80211_add_station` (`0x1048f0`) | **stub: 8-byte `return 0`** [V] |
| B | private ioctl (WAL) | `wal_witp_wifi_priv_cmd` → `wal_ioctl_add_sta_node` (`0x1188c8`) → `wal_config_add_sta_node` → `hmac_config_add_sta_node` (`0xa5aa4`) | real |
| C | **assoc RX** (AP full-offload) | `hmac_ap_up_rx_mgmt` → `hmac_ap_assoc_check_chip_exist_user_proc` → `hmac_user_add` | **the stock's actual path** [V] |

`cfg80211` stubs on this module (size / behaviour, all `mov r0,#0; bx lr` or a single
log) [V]: `add_station` 8 B, `change_station` 8 B, `change_bss` 8 B,
`mgmt_tx_cancel_wait` 8 B, `start_p2p_device` 8 B, `stop_p2p_device` 4 B.
`wal_config_add_sta_node` itself is a 20-line wrapper that logs `entry` and calls
`hmac_config_add_sta_node`. That is why hostapd on this box can run an AP whose
`nl80211` station API never sees a station: the driver adds them from the assoc frame.

### 5.2 The record: `hmac_user_add` (module `0x8eb34`) → HCC `g0 id 7` [V]

```
hmac_user_add(hmac_vap, mac, &user_idx)
  guards: chip/band user counts < max (band+0x16 < +0x18, vap+0x848 < cfg+0x46),
          MAC not all-zero, not already associated on the band
  hmac_add_user_init:
      hmac_user_alloc(chip, vap, 0)          -> the hmac_user object (per-chip pool)
      mac_user_init(user+0xa6c, mac, chip, band, vap)   -> MAC + per-user MAC state
      hmac_pfm_hiex_user_init(user)
  notify_dmac (direct HCC message, NOT hmac_config_send_event):
      hcc_msg_alloc(0xa8, 0)
      hdr: byte[6] = 7                      (HCC group 0, msg id 7)
           byte[1] = (chip id << 4) | low nibble
           byte[2] = vap_id >> 8? / byte[3] = vap_id   (vap id bytes, exact pack:
           [2]=vap[1], [3]=vap[0] as in every config message)
      body: u16 user_idx  @ 0xc
            u8  user mode @ 0x9a      (0 / 2; the 00:13:e9 OUI special case)
            u8  MAC[0..5] @ 0xe..0x13
            u8  rssi      @ 0xb0      (from the scan record of the assoc SA, else 100)
      hcc_msg_tx(msg)
  hmac_add_user_post_proc:
      mac_vap_add_assoc_user(vap, user_idx)   (list + count in the vap)
      vap_user_count++, mac_chip_inc_assoc_user(chip), mac_band_inc_assoc_user(band)
      hmac_user_init(user, vap)
      hslink_link_notify hook (registered callback) if present
      hmac_user_sync_add(user)               (hdpp DP shadow record)
      log "[CON][ADD_USER][USER_ID:%d]{...is_multi_user, MAC[%08X****]}"
```

The **user id is the kernel-side handle** used by every later message; the firmware side
accepts it because the record itself is created by `g0 id 7` (the vendor's user
alloc). Everything below then configures that user:

| message | sender | content (observable fields) |
| --- | --- | --- |
| `g0 id1 key 0x07D2` 4 B | `hmac_config_user_asoc_state_syn` (`0x63338`) | `u16 user_idx`, `u8 asoc_state` (+1 pad/band byte); states seen 1 = associating, 3 = associated (0 = idle on delete) |
| `g0 id1 key 0x07D1` 16 B | `hmac_config_user_info_syn` (`0x63580`) | `u16 user_idx` + state/hw-rate flags; built from `user+0x18/0x20/0x21/0x22/0x3a/0x3b/0x3c/0x3d/0x44/0x53/0x54/0x57` |
| `g0 id1 key 0x07D3` 4 B | `hmac_config_user_mpdu_info_depth` (`0x73688`) | per-user MPDU depth |
| `g0 id1 key 0x07D4` 8 B | `hmac_init_user_security_port` (`0x73938`) | security port open/close + key state |
| `g0 id1 key 0x07D5` 0x90 B | `hmac_config_user_rate_info_syn` (`0x634a4`) | per-user rate set |
| `g0 id1 key 0x07D7` 16 B | `hmac_config_user_cap_syn` (`0x73400`) | STA HT/VHT/HE capability record |
| `g0 id1 key 0x0072` 4 B | `hmac_config_vap_info` | vap-level info sync in the assoc path |
| `g0 id1 key 0x0140` 4 B | `hmac_config_user_info` | user-level info sync in the assoc path |
| `g0 id 8` 0xa8 B | `hmac_user_add_notify_alg` (`0x8e624`) | alg/HT/VHT/HE handles (DP record) |
| `g0 id 5` 0x10 B | `hmac_handle_connect_rsp_ap` (`0x4b1a0`) | association notification to host userspace (WAL → cfg80211 `connect`/event) |

The corresponding **firmware-side consumers** (from the earlier lanes, not re-derived
here) [V\*]: the `0x07D2`/`0x07D1` workers write the per-user table
`0x00416480 + 0x118*idx` (writer `CA 0xB524C`); the `g0 id7` user-alloc runs the MAC
user start (`CA 0xB524C`/user table); the admission/unlock record (`0x0000` set_mac
family) and the VAP-state worker (`0x0073` → `CA 0x84920`) are the same ones documented
in `../wifi-vendor-ap` R1/R2 and `../wifi-vendor-assoc` §2.

**Teardown is symmetric and can be firmware-initiated**: D2H `hmac/hdpp g2 id 0x23` →
`hmac_del_user_msg_process` (`0x513f8`) → `hmac_user_del`; `g2 id 0x1b` →
`hmac_mgmt_deauth_msg_process` (`0x53788`) sends a deauth from the host side;
`g1 0x14/0x15` → `hmac_mgmt_send_disasoc_deauth_event`; `g2 id 0x05/0x06` →
`wal_connect_new_sta_proc_ap` / `wal_disconnect_sta_proc_ap` (the userspace WAL events
that hostapd-like daemons consume) [V].

---

## 6. (Q4) The EAPOL / 4-way path

**There is no `eapol_rx` function and no AP-side 4-way state machine in the module** [V:
full `STT_FUNC` census + Ghidra function list contain exactly one EAPOL-specific function,
`hmac_is_eapol_key_ptk_4_4`].

### 6.1 RX: EAPOL is a data frame, classified in the data path

```
firmware -> RX data ring (host-shared memory; NOT an HCC D2H event)
  hmac_rx_process_data_event (0x219e8)   pops MPDU queue (hal_device_rx_mpdu_que_pop)
   -> hmac_rx_complete_ring_proc  (FUN_00020a68)  builds MSDU list from the ring
   -> hmac_rx_ring_entry_proc / hmac_rx_data_*    per-MPDU checks (PN, user state)
   -> the data-bridge step: unnamed body FUN_000211c0 (module 0x111c0,
      log tags 'hmac_send_data_to_bridge'; the named 64-B wrapper is 0x1175c)
        eth_type_trans, hmac_pn_check_to_bridge, wds/psta branches
        hmac_rx_vip_frame_type_report(vap, netbuf, skb)     <-- classification
             skb_push(14); mac_get_data_type_from_8023(eth hdr, 0)
                 0 = dhcp, 1 = EAPOL, 2 = arp_rsp, 3 = arp_req, 0x17 = ... 
             if (data_type == 1) log "[CON][RX_EAPOL]...key info"
             hmac_key_data_frame_notify_func(vap, skb, data_type) -> registered callback
                 (function pointer at DAT_0028e140, set by oal_data_frame_notify_reg 0x58ef0)
             hmac_vip_frame_event_post(vap, 1, data_type)     -> userspace VIP queue
             hmac_rx_vip_frame_log_print -> [CON][RX_EAPOL] log with key info
        -> netif_rx / bridge delivery  (the frame goes up to hostapd)
```

Special-cases that matter for a 4-way [V]:
* EAPOL is never forwarded STA→STA: `hmac_rx_ucast_wlan_to_wlan_proc`
  ("EAPOL data no need to forward").
* EAPOL (data_type 1) is exempt from the "must be encrypted" RX filter:
  `hmac_rx_filter_frame_encrypt` (`0x1f6ac`) logs "not eapol" and checks
  `mac_get_data_type_from_8023` first.
* The key-info byte the driver inspects is the EAPOL-Key key-info at
  `ether_header+0x13` (network-order swapped twice), only for the `RX_EAPOL` log [V].

### 6.2 The only 4-way state: TX-completion 4/4 detection (and it is for STA mode)

`mac_is_eapol_key_ptk(eapol_hdr)` (module `0x33094`): EAPOL type byte == 3 (EAPOL-Key),
key-info u16 (byte-swapped) > 0x5e, returns `(key_info[6] & 0xf) >> 3` = the **pairwise**
bit [V].

`hmac_is_eapol_key_ptk_4_4(skb)` (module `0x28750`): ethertype == `0x888e`, EAPOL type 3,
key-info ≥ 0x5f, pairwise bit set, and then the "message 4 of 4" discriminator
(`EAPOL-Key + 99 == 0` and `EAPOL-Key + 0x64 == 0`, i.e. no key data and zero nonce)
→ returns 1 for "this TX frame was the 4/4 Key message" [V].

`hmac_tx_msdu_dscr_free` (module `0x29d90`): on TX completion for each MSDU, if
`hmac_is_eapol_key_ptk_4_4() == 1` it sets **bit 2 of the per-user TX status byte**
(`user+8 |= 4`) — the `bit_eapol_key_4_4_tx_succ` flag [V].

`hmac_user_add_key` (module `0x11638`) consumes it: for **STA mode** (`vap mode == 1`)
with a pairwise key, if the 4/4 flag is not yet set the driver **delays** the PTK install
(log "delay to add ptk key"); when the flag is set it sends the key install
`hdpp_config_send_event(vap, 0x78, 0x44, key_param)` [V]. For **AP mode** this branch is
not taken: hostapd's `cfg80211 add_key` reaches the firmware via
`wal_config_add_key` → `hmac_config_11i_add_key` (module `0xa3910`, the 11i add-key message family) — i.e. the AP's 4-way is **hostapd's**, the driver only ships frames and
keys [V for the call chain; the exact AP key-message id is the 11i add-key family in
`evidence/h2d-keys.txt` / [V\*] `../wifi-ap-mgmt`].

Implication for the notebook: on the AP side the "EAPOL problem" is not an MLME problem —
if auth/assoc are admitted, EAPOL is a normal data frame and hostapd's 4-way should run.
If EAPOL frames vanish while data flows, look at the data-path classification
(`mac_get_data_type_from_8023`), not at the MLME.

---

## 7. Consolidated message / register list (derived)

* **H2D config carrier**: HCC **group 0, id 1**, 12-byte header then body; header fields
  written by `hmac_config_alloc_event` (module `0x5714c`): `[0]` = `(ver<<4)|stuff`,
  `[1]` = `(chip_id<<4)|low`, `[2]`=vap id hi, `[3]`=vap id lo, `[6..7]` = u16 **key**,
  `[8..9]` = u16 **len**, `[10..11]` = u16 pad, body at `[12]`. Total alloc = `len+0x10`.
* **H2D admission messages**: `g0 id1 key 0x0000` set_mac (8 B), `0x0065` start_vap (12 B),
  `0x0069` set_mode (4 B), `0x0072` vap_info (4 B), `0x0073` vap_state (1 B),
  `0x00B2` add_user (WAL path), `0x0124` channel (4 B), `0x0140` user_info (4 B),
  `0x07D1..0x07D7` per-user family (§5.2), `0x07E8` chan_tx_cali (1 B).
  Direct ids: `g0 id 5` connect_rsp_ap (0x10), `g0 id 7` user_add (0xa8),
  `g0 id 8` user_alg (0xa8), `g0 id 9` mgmt_to_host (0x1c).
* **D2H dispatch tables** (re-derived in `evidence/d2h-tables.txt`):
  group1 28 entries (0x0d = mgmt RX, 0x0e = DELBA, 0x14/0x15 = disassoc/deauth event,
  0x18 = TBTT, 0x10 = scan complete, 0x05 = syn_info, 0x09 = bandwidth …), group2 19
  entries (0x05/0x06 = connect/disconnect STA proc AP, 0x09 = send mgmt to host,
  0x15 = all-STA-RSSI, 0x1e = external auth), hmac/hdpp group2 12 entries
  (0x1b = deauth msg, 0x23 = del user msg, 0x21 = read error, 0x18/0x19/0x1a = phy/spectral).
* **Driver-side state fields on the hmac_vap** (offsets from the hmac_vap base, which is
  `vap+0xfa8` when the caller holds a `mac_vap`): `+0x0e`/`+0x11`/`+0x12` = mode/band/bw,
  `+0x3e9` = chip-resource mode, `+0x3ea` = vap id, `+0x414` = start cookie,
  `+0x4fd` = rssi_access_th, `+0x856..858` = rates, `+0xbd8/+0xbdc` = auth-node list
  head/tail, `+0xf68` = BSSID, `+0xfac` = **mode (1=STA, 2=AP)**, `+0xfb6` = **FSM state**,
  `+0xfb8` = channel, `+0xfb9` = bandwidth?, `+0xfba` = bandwidth, `+0xfbb` = ?? [V for
  read/write sites]. hmac_user: `+0xa6c` mac_user base, `+0xa7e` MAC[6], `+0xa84` user_idx,
  `+0xa86` AID, `+0xa89` debug/vap id, `+0xaa9` asoc_state, `+0xab0` flags (bit 3 PMF,
  bit 0x400800 FBT), `+0x8` TX status (bits: 2 = eapol 4/4 tx success).
* No MMIO register is written on this path: the vendor's MLME is **message-driven**; the
  register/BAR work is the transport (`../wifi-hcc-re`, `../wifi-rx-*` lanes) [V].

---

## 8. Comparison with our clean-room work (what we lack)

Detail table in `GAPS.md`; the short version:

| layer | vendor (this module) | our clean-room driver (`opensource/docs/incoming/wifi-driver-clean/src`, `wifi-driver-integration/driver/`) | gap |
| --- | --- | --- | --- |
| transport / boot / HCC / D2H | present | **present** (hcc_core, ete, d2h, service, transport; self-tested) | none — this is the part we do have |
| cfg80211 AP ops | present but **stubbed** (`add/change_station`, `change_bss`, `mgmt_tx_cancel_wait`, p2p = `return 0`) | not implemented | we assumed hostapd would drive AP admission; the vendor's own driver says no |
| vap FSM | 4-state AP / 16-state STA op tables + transitions + `0x0073` per transition | **absent** | FSM missing entirely |
| AP-UP action set | `0x0124`, `0x0073`, `0x0065`, `0x07E8` in the FSM order | our AP ladder posts a fixed 10-message list (prior lanes) with the state byte at best `1`, never via `3`, and no FSM | our ladder is a hand-built subset of one FSM edge |
| mgmt RX | `g1 0x0d` → FSM → per-subtype termination (auth/assoc in driver) | **absent** (no mgmt RX dispatch, no D2H g1 0x0d handler) | whole AP MLME missing |
| auth | `hmac_encap_auth_rsp` + auth node + TX | **absent** | — |
| assoc | `hmac_mgmt_encap_asoc_rsp_ap` (40+ IE setters) + full admission record | **absent** | largest single block |
| station record | `hmac_user` + `g0 id 7` + `0x07D1..0x07D7` family | **absent** (our ladder has no per-station messages) | needed after auth/assoc legal |
| EAPOL | data plane + TX 4/4 flag (STA-mode PTK delay) | data plane absent (no RX data path) | follows from data path, not MLME |

**The strategic conclusion**: we cannot "turn on" an AP with a partially implemented
clean-room MLME by sending the vendor's AP-start messages: the firmware's AP is only
usable if the *host* answers auth/assoc, and the vendor's path is
`hmac_ap_up_rx_mgmt` + `hmac_encap_auth_rsp` + `hmac_mgmt_encap_asoc_rsp_ap` +
`hmac_user_add` + the per-user config family. That is roughly **15 functions and one
FSM table** — a bounded, fully specified target now. Until then the hybrid image (our
kernel + vendor userspace + vendor Wi-Fi module) remains the only AP-capable path.

---

## 9. Grades, limits and what a bench read must settle

* Everything in §2–§7 marked [V] is re-derivable from the pinned module with the
  commands in `evidence/REPRO.md`; the three symbol-less functions are called out so
  nobody "re-derives" them as absent.
* **Not resolved on this lane (needs a bench/UART or the firmware lane)**:
  1. the exact numeric state enum *names* (`MAC_VAP_STATE_*` strings are not in the
     module's strings — only `STATE_BUTT`; the values are pinned by transitions and
     handlers, and every state-4 writer is gated on `vap->mode == 1` (STA), so AP-UP = 1
     is firm) [V values / U names];
  2. the bytes of the `0x0065` cookie and of the `0x07D1`/`0x07D5`/`0x07D7` bodies
     beyond the fields identified by offset (full field semantics need the firmware-side
     worker decompile) [U / firmware lane];
  3. whether the `0x07D2` asoc-state byte uses 1/2/3 as "associating/authorized/
     associated" (we see 1 then 3 around the assoc response and `1` on disassoc) [V for
     the values, [I] for the meaning];
  4. the exact interleaving of `hmac_send_assoc_rsp` vs `hmac_init_security` in the
     assoc case (decompile order is flat; call-site address order suggests
     caps → response → security) [I];
  5. `FUN_0005d11c`'s two call sites = assoc vs reassoc (or accept vs comeback) [I].
* Host-only: no router contact, no RF, no flash. This document contains no vendor bytes.
