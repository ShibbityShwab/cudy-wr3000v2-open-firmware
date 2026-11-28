# GAPS.md — vendor AP admission vs our clean-room work (what we lack, what to build, what to re-check)

Companion to `REPORT.md` §8. Grades: **[V]** re-derived here from the pinned module,
**[V\*]** prior lane/bench datum, **[I]** inference, **[U]** needs a device read.

---

## 1. Layer-by-layer comparison

| layer | vendor (`hi5622v100_wifi.ko` 2.5.24) | ours | net |
| --- | --- | --- | --- |
| PCIe / BAR / ETE / SR0-DR0 rings / firmware upload / HCC boot | kernel module, closed | **implemented & bench-proven** — `opensource/docs/incoming/wifi-driver-clean/src` (hcc_core, transport, ete, d2h, service), `wifi-driver-integration/driver/` (earlier iteration), transport lane `../wifi-transport-port` | **we have this** |
| D2H dispatch tables | 28+19+12+8 entries (`evidence/d2h-tables.txt`) | partially: the clean driver decodes D2H but installs no hmac/hdpp handler tables | missing: the AP handlers |
| hmac vap object + FSM | 2-D op tables + transitions (`FSM.md`) | **absent** | missing |
| AP start message set | `0x0124`, `0x0005`, `0x006D`, `0x0127`, `0x0065` from `wal_cfg80211_start_ap`; then FSM `0x0073{3}`→`0x0124`→`0x0073{1}`→`0x0065{1,...}`→`0x07E8` | our AP ladder posts a **fixed 10-step list** from prior lanes: `vap_add 0x0064`, `desc_table 0x00F7`, `dfs_mode 0x01F7`, `ap_chan 0x0124`, `ap_ssid 0x0005`, `ap_cfg 0x0127`, `bcn_interval 0x0006`, `vap_start 0x0065`, `band_start 0x0242`, `ap_vap_start 0x0065` (+`0x00D8`/`0x0320` init, `0x0000` set_mac via patch, `0x0069` via patch) | **ladder ≈ one FSM edge, hand-ordered**; no FSM, no `0x0073{3}`-then-`{1}` sequencing |
| mgmt RX (`g1 id0x0d`) → AP FSM | `hmac_rx_process_mgmt_event` + `hmac_ap_up_rx_mgmt` (12 KB dispatcher) | **absent** | missing (this is the whole AP MLME) |
| auth termination | `hmac_encap_auth_rsp` + auth node + TX | **absent** — our design assumed hostapd answers via `cfg80211_rx_mgmt` | missing; architecture divergence |
| assoc termination | `hmac_mgmt_encap_asoc_rsp_ap` (40+ IE setters) + `hmac_send_assoc_rsp` + status/deauth/SA-query paths | **absent** | missing |
| cfg80211 AP ops | `add_station`/`change_station`/`change_bss`/`mgmt_tx_cancel_wait`/p2p = `return 0` stubs; `start_ap`/`stop_ap` real | not implemented | **we cannot "just use hostapd"**: the stock itself does not |
| station record | `hmac_user` + `g0 id7` + `0x07D1..0x07D7` + `g0 id8` | **absent** | missing (blocked on auth/assoc anyway) |
| station teardown | `hmac_user_del`, D2H `g2 0x1b`/`0x23`, `g1 0x14/0x15` | **absent** | missing |
| EAPOL / 4-way | data-plane classification + TX 4/4 flag; no AP MLME | data path absent | follows the data path |
| WAL userspace events | `g2 0x05` connect / `0x06` disconnect / `0x09` mgmt-to-host / `0x15` rssi | absent | needed for hostapd-equivalent daemons |

## 2. Ordered build list for the clean-room AP (smallest viable, in dependency order)

1. **D2H `g1 0x0d` handler** → `hmac_rx_process_mgmt_event` equivalent: strip the 0x3C event
   prefix, resolve the VAP by the id byte at `netbuf+0x1e`, check the two flags at
   `netbuf+0x1d` (0x20 notify-only, 0x40 host-only), then hand the MPDU to the FSM.
2. **FSM tables + dispatcher**: AP table (4 states × 5 events) exactly as `FSM.md`;
   `hmac_fsm_change_state` equivalent that posts `0x0073` and, for state 1 on an AP,
   `0x0124` first.
3. **`hmac_ap_up_rx_mgmt` lite**: at minimum the subtype switch for `0xb0` auth,
   `0x00/0x20` assoc, `0xa0` disassoc, `0xc0` deauth; everything else return/drop.
   (12 KB in the vendor; the admission subset is maybe 2–3 KB.)
4. **Auth**: build the auth response (open system first: seq 1 and seq 2 for the same
   transaction; the vendor builds both from `hmac_encap_auth_rsp`), TX it via the mgmt TX
   service, and keep the pre-association auth-node list keyed by MAC.
5. **Assoc**: build the assoc response (`hmac_mgmt_encap_asoc_rsp_ap` is the big one —
   AID/status/cap-info/rates/HT/VHT/HE/WMM IEs minimum), gate on the auth node, send it,
   then set `0x07D2{3}`.
6. **Station record**: implement `hmac_user_add`'s message effect — `g0 id 7` with the
   user id + MAC (+ the config family once fields are understood), and the
   `0x07D1/0x07D2/0x07D3/0x07D4/0x07D5/0x07D7` configs as the fields become known.
7. **Host notifications**: `g0 id 9` (mgmt to host) for probe requests/actions,
   `g0 id 5` (connect rsp) and `g2 0x05/0x06` events for userspace.
8. **Teardown**: disassoc/deauth handler + `hmac_user_del` equivalent, and the D2H
   `g2 0x1b`/`0x23` handlers.

**Estimated size**: the vendor's AP admission subset is ~15 functions / ~25 KB of C
(`hmac_ap_up_rx_mgmt` 10.2 KB + auth handler ~2.3 KB + assoc rsp encap 2.6 KB + user
record ~2.5 KB + config senders ~2 KB + FSM ~1 KB + support). It is a *bounded* target
now, not a mystery.

## 3. Cross-lane correction to resolve first: the `0x0073` body `{4}` premise

Several committed lanes (`../wifi-vendor-ap` R2, `../wifi-vendor-assoc` §2.2,
`../wifi-state4`) state that **`{4}` is the AP-UP state** in `key 0x0073`, and our fired
lineage now re-posts `0x0073` with body `{4}` after `0x0065` (`wifi-state4`,
`state4_post_start=1`). This lane's host-side decode says **the AP-UP value is `1`**:

| evidence | reading |
| --- | --- |
| `hmac_config_start_vap_ap` (`0x16d8c0`) calls `hmac_fsm_change_state(vap, 3)` then `(vap, 1)` | AP start goes **3 → 1** [V] |
| `hmac_fsm_change_state` special-cases `new == 1 && vap->mode == 2` with `hmac_chan_follow_reset_channel` | state **1** = "AP goes up" (channel-follow is the AP-up action) [V] |
| AP FSM table has exactly 4 rows and `hmac_fsm_call_func_ap` rejects state > 3 | AP states are 0..3 only; AP-UP ∈ {1, 2} [V] |
| state 1 row = `hmac_ap_up_rx_mgmt` (+misc); state 3 row = `hmac_ap_wait_start_misc` | 1 = UP, 3 = WAIT-START [V] |
| state **4** is an STA row (`hmac_sta_wait_join`) and is set only by STA-mode code (`hmac_config_connect` → `(vap,4)`) | 4 is a STA state in the host enum [V] |
| the firmware worker for `0x0073` (`CA 0x84920`) runs the per-VAP start `CA 0x971D8` + band start `CA 0xB1E60` for **state 4** | compatible with "STA join needs the VAP and band started", i.e. **not** proof that 4 = AP-UP [V\* / I] |
| **every** state-4 writer is gated on `vap->mode == 1`: `hmac_config_start_vap` (mode 2 → `hmac_config_start_vap_ap`, mode 1 → state 4), `hmac_config_kick_user` (`if (param_1[4]==1)`), `hmac_del_user_post_proc` (`if (param_2[4]==1)`) | no AP vap ever gets state 4 from the host [V] |
| stock capture: `0x0073` bodies observed 1/4/7, n=4 | 1 = the AP VAP up/down; 4/7 = STA-mode VAP transitions (the capture did not attribute bodies to vap ids) [V\*] |

**Consequence:** for an AP VAP the vendor-exact state word is **`{1}`** (after `{3}`), and
a `{4}` on an AP VAP may drive the firmware's STA-join branch on that VAP instead of the
AP-up branch. Two readings are possible and only a device read decides:

* **H-A (this lane's reading)**: firmware state enum = host enum; `{4}` on an AP VAP is
  wrong. Fix: fire `{1}` after `{3}` (and keep the `0x0065` start).
* **H-B (state4 lane's reading)**: the firmware maps `{4}` to its own "AP up" (different
  enum); our `{4}` is right and `{1}` only covers the host bookkeeping.

**Discriminating test (needs the bench, one attended fire each):**
1. capture the stock's `0x0073` frames with the **vap-id bytes** (header `+2/+3`) and the
   VAP's mode/band, so each body is attributed (a 60 s stock capture with the existing
   ring reader is enough) — this alone settles H-A vs H-B without a fire;
2. or fire `{3}` then `{1}` on the AP VAP and read `mctx[0x0E]` / the AP-up counters the
   state4 lane already uses; a `{4}`-then-`{1}` A/B is the same read.
3. read `mctx[0x0E]` after the `0x0065` start with **no** `0x0073`: the `0x0065` worker
   writes `mctx[0x0E] = 1` in its AP branch [V\*], so a subsequent `{1}` is a no-op at the
   state word but still runs the state-1 firmware branch (which is the point).
   This is the cheapest test: if `{1}` after `0x0065` changes nothing and `{4}` does,
   H-B holds.

Until settled, the notebook should not call `{4}` "vendor-exact"; the vendor host code
never emits `{4}` for an AP VAP [V].

## 4. Other gaps that are *not* MLME but gate the same bench result

* **`0x0000` set_mac** (VAP MAC) — our ladder got this only via the `wifi-vapmac-fire`
  patch knob; the vendor sends it unconditionally per VAP [V\* R1]. Keep.
* **`0x0069` set_mode_event** — implemented by us (patch); keep [V\* R3].
* **`0x02EA` mgmt-subtype filter** — vendor's cfg80211 hook is a stub; our driver posts it
  from `update_mgmt_frame_registrations`; the vendor *does* configure the per-VAP filter
  through `wal_cfg80211_set_mgmt_frame_filter` (private WAL) instead [V\* R5]. Not the
  admission gate, but for AP-side auth/assoc RX the firmware must route `0x0b`/`0x00`
  subtypes to the host — the vendor's stock filter value should be replicated (it is a
  4-byte bitmap, `bit N = subtype N`).
* **RX class/route** — the frames must be admitted by the MAC before any of this matters;
  the vendor's per-VAP RX mode program is the `0x0069`/`0x0073` pair (see `../wifi-vendor-assoc`
  §1–§2) [V\*]. Our Gclass finding still applies.

## 5. What we can reuse from this module in the clean-room driver

* The **message geometries** in `MESSAGE-CATALOG.md` are directly implementable (they are
  a wire format, not code): `0x0073`, `0x0124`, `0x0065`, `0x07D1..0x07D7`, `g0 id 5/7/8/9`.
* The **FSM shape** (`FSM.md`) is small enough to re-implement from the tables.
* The **auth/assoc response IE sets** are enumerable from `hmac_mgmt_encap_asoc_rsp_ap`'s
  `mac_set_*_ie` call list (`FUNCTION-MAP.md` §4) — each callee is a separate function
  that can be decoded one at a time when we implement the response builder.
* The **D2H tables** tell us exactly which handlers a complete driver needs.

## 6. Bottom line

We are missing **the AP MLME itself** (FSM + mgmt RX + auth/assoc termination + station
records). The transport — the part that took the longest bench effort — is done. The AP
admission block is ~15 functions, fully specified in this lane's docs, with one
cross-lane state-number contradiction (`{1}` vs `{4}`) that a 60 s stock capture settles.
