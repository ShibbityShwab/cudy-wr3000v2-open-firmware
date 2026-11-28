# REPORT — the clean-room AP MLME: in-driver auth/assoc termination, station record, EAPOL as data

**Lane:** `wifi-ap-mlme` (HOST-ONLY build lane, 2026-11-28/29). No router contact, no
network, no git, no bench. Writes only under
`opensource/docs/incoming/wifi-ap-mlme/` and `/home/shibbityshwab/apmlme/`. No vendor
bytes are reproduced: addresses, symbol names, message ids and derived values only.

**Inputs** (read in place): the `wifi-vendor-mlme` decode
[`../wifi-vendor-mlme/`](../wifi-vendor-mlme/) (`REPORT.md`, `FSM.md`, `FUNCTION-MAP.md`,
`MESSAGE-CATALOG.md`, `GAPS.md`), the `wifi-sta-ops` wire builders already in the tree
(`hi5622_sta_ops_logic.h`), the `wifi-mgmt-carrier` g0 id6 management-TX carrier
(`hi5622_mgmt_logic.h`), the `wifi-rx-chan-fix` delivered-frame decode
(`hi5622_rx_parse_logic.h`), and the `wifi-state4` 85-param tree as the base.

Grades: **[V]** re-derived from the named artifact the project already pinned; **[V\*]**
bench/lane datum quoted from the project's own reports; **[I]** inference; **[U]** needs a
device read.

---

## 0. THE ANSWER

The vendor's AP is a **full-offload AP whose MLME runs in the host driver** [V]:
firmware delivers a received AP management MPDU as D2H HCC `g1 id 0x0d`, and the driver
(1) runs a 4×5 AP FSM (state 1 = AP-UP) whose mgmt-RX event is
`hmac_ap_up_rx_mgmt`, (2) answers the **auth** itself (`hmac_encap_auth_rsp`, open/shared),
(3) answers the **assoc** itself (`hmac_mgmt_encap_asoc_rsp_ap`), gated on a
pre-association auth node, and (4) creates the station record (`hmac_user_add` → `g0 id 7`
+ the per-user `0x07D2` family). EAPOL is **not** an MLME problem: it is a data frame
(ethertype `0x888e`) delivered to hostapd [V].

This lane implements that MLME in the clean-room driver behind **one parameter**:

```
ap_mlme=0  (compiled default) - the deliver hook returns on its first branch; the
                                start_ap/stop_ap hooks touch nothing; the wiphy bits are
                                not changed; no frame builder is reachable. The module is
                                behaviour-identical to the base tree.
ap_mlme=1  - the driver owns the AP management RX: it answers the client's auth and assoc
             in-driver, creates the station record, notifies cfg80211 (so hostapd runs the
             4-way), and forwards the non-terminated subtypes (probe req/action) to
             cfg80211.
```

The client's path after the fix:
`auth req → (driver) 30-byte auth rsp → assoc req → (driver) g0 id7 + 0x07D2{1} +
assoc rsp + 0x07D2{3} → cfg80211_new_sta(with the assoc IEs) → hostapd WPA 4-way
(EAPOL via the existing data path) → hostapd .change_station(AUTHORIZED) → DHCP`.

New files (all in the tree copy; the tracked delta is the patch):

| file | role |
| --- | --- |
| `hi5622_ap_mlme_logic.{h,c}` | portable, host-KATed logic: AP FSM table, auth-request parse + auth-response plan/builder (the exact 30-byte open response), assoc-request parse + assoc-response builder, the beacon→assoc-response IE pick, rates fallback, state helpers |
| `hi5622_ap_mlme.{h,c}` | kernel glue: the 3 params, the g1 id0d RX queue + work item, the FSM dispatch, the auth/assoc/teardown handlers, the station-record postings, `cfg80211_new_sta/del_sta_sinfo`, the g0 id1 key 0x02EA mgmt-filter post, AP up/down, status |
| modified | `Kbuild` (2 objects), `hcc.c` (deliver hook + fallback gate), `hi5622_scan.c` (ap_up/ap_down on start_ap/stop_ap), `hi5622_sta_ops.c` (relaxed `.change_station`/`.del_station`/get/dump gates when `ap_mlme=1`), `hi5622_cfg80211.c` (device-AP-SME wiphy bits at `ap_mlme=1`, remove hook, status line), `cfg80211-provider.symvers` (`cfg80211_new_sta`, `cfg80211_del_sta_sinfo`) |

---

## 1. The vendor mapping (GAPS.md §2 build list → what is implemented)

| GAPS item | implementation here | state |
| --- | --- | --- |
| 1. D2H `g1 0x0d` handler (`hmac_rx_process_mgmt_event`) | `hi5622_ap_mlme_deliver()`: validates group/id, copies the frame to a bounded ring, schedules the work. The VAP is the AP netdev armed by `start_ap`; single-VAP line (vap id 0) [V] | implemented |
| 2. FSM tables + dispatcher (`hmac_fsm_call_func_ap`, `0x0073`/`0x0124` transitions) | the exact 4×5 table in `hap_fsm_ap_event()`; host-side state 0→3→1 on `start_ap` (state 1 = AP-UP gates the mgmt handler). The **wire** `0x0073/0x0124` frames are still posted by the accepted start_ap ladder (`vap_state_syn`/`ap_chan`); the FSM does not double-post - see §6 | implemented (bookkeeping) |
| 3. `hmac_ap_up_rx_mgmt` lite (subtype switch) | `hap_process_entry()`: auth `0xb0`; assoc/reassoc `0x00/0x20`; disassoc/deauth `0xa0/0xc0`; probe req `0x40` + action `0xd0` forwarded to `cfg80211_rx_mgmt`; everything else dropped (vendor parity) | implemented |
| 4. Auth (`hmac_encap_auth_rsp`), auth node, TX | `hap_handle_auth()` + `hap_build_auth_rsp()`: **30-byte** open-system response (`alg=0 seq=2 status=0`), retransmits answered idempotently; shared-key seq1 → 128-byte challenge, seq3 → status 1 (no WEP engine); FT/SAE/vendor → status 13. Pre-association auth-node list (MAC + result + 60 s expiry). TX on the g0 id6 carrier | implemented |
| 5. Assoc (`hmac_mgmt_encap_asoc_rsp_ap`), gated on the auth node, TX, `0x07D2{3}` | `hap_handle_assoc()`: auth-node gate (vendor's admission ticket), AID allocation, g0 id7 user_add, `0x07D2{1}`, assoc response (the AP's beacon IE set: rates/ext-rates/HT cap+op/VHT cap+op/HE cap+op/ext caps/vendor; RSN/DS/SSID excluded), TX, `0x07D2{3}` | implemented |
| 6. Station record (`hmac_user_add` effect: `g0 id 7` + `0x07D1..0x07D7`) | `g0 id 7` (180 B, from the already-decoded `hsop_build_user_add`) + `0x07D2` (from `hsop_build_asoc_syn`). The rest of the family is only partly decoded ([U] beyond the leading user id) → built and **gated behind `ap_mlme_user_cfg=1`** (default 0) | implemented, family gated off |
| 7. Host notifications (`g0 id 9`, `g0 id 5`, `g2 0x05/0x06`) | the cfg80211-native equivalent: `cfg80211_new_sta()` with the assoc-request IEs + `cfg80211_del_sta_sinfo()`; cfg80211 emits NL80211 multicast that hostapd consumes (the full-MAC convention). No vendor userspace exists here to feed g0 id5/g2 events | implemented as cfg80211 events |
| 8. Teardown (disassoc/deauth, `hmac_user_del`) | disassoc/deauth → `0x07D2{1}` + host table delete + `cfg80211_del_sta_sinfo`; the firmware user record is intentionally **kept** (re-assoc reuses the AID) because `hmac_user_del`'s g0 id9 has the documented double-delete crash class (E2) [V\*] | implemented host-side |
| EAPOL/4-way (REPORT.md §6) | no MLME: the existing `rx_parse=2` → `hi5622_sta_ops_rx_deliver()` netif path delivers EAPOL/data to hostapd (`eapol_rx=1`), and `data_tx=1` sends hostapd's EAPOL out the proven dp TX ring; the MLME sets `c->sta_ops_ap_dev` at AP-up so the path is live before the first assoc | reused (no new code) |

---

## 2. The four findings that decide whether this works at all

These are the parts that are not obvious from `GAPS.md` and that the KAT cannot catch;
they are the reason the fire recipe is what it is.

### 2.1 The transport lock: the deliver hook must not post frames

`hi5622_hcc_deliver()` is called by the HCC service thread **while it holds `h->lock`**
(`service.c`: `mutex_lock(&h->lock); hi5622_d2h_poll(…); mutex_unlock(&h->lock)`), and
`hi5622_frame_post()` takes the same mutex. Posting the auth response directly from the
deliver hook would **deadlock the service thread** on its own mutex. The MLME therefore
copies the management MPDU into a bounded 8-entry ring under a spinlock and posts the
responses from a `work_struct` outside the transport lock. Ordering is preserved (one
work item, FIFO drain), latency is one workqueue wake-up, and the ring is never touched
from atomic context.

### 2.2 hostapd must be told this is a **device-AP-SME** driver

With no device AP SME capability, hostapd runs the AP SME in **userspace**: it subscribes
to auth/assoc frames and expects to answer them itself via `.mgmt_tx` (the pre-lane
architecture, which never answered a client's auth). A full-MAC driver that answers
auth/assoc in-driver must advertise:

* `wiphy->flags |= WIPHY_FLAG_HAVE_AP_SME` → cfg80211 emits
  `NL80211_ATTR_DEVICE_AP_SME` → hostapd `device_ap_sme=1`; and
* `wiphy->features |= NL80211_FEATURE_FULL_AP_CLIENT_STATE` (hostapd may set
  AUTHENTICATED/ASSOCIATED on `.change_station`, and the semantics match "the driver
  handles the full client state").

Verified in the shipped hostapd source (OpenWrt build tree,
`src/drivers/driver_nl80211_event.c`): `nl80211_new_station_event()` **only acts on the
NEW_STATION notification when `drv->device_ap_sme` is set** (otherwise the event is
ignored for AP mode). Without these two bits the driver's `cfg80211_new_sta()` would be
silently ignored and the 4-way would never start. The bits are set **only at
`ap_mlme=1`** during wiphy setup; at the default the wiphy is exactly the base tree's.

### 2.3 `cfg80211_new_sta()` must carry the assoc-request IEs

hostapd's `hostapd_notif_assoc()` parses the (Re)AssocReq IEs from the event
(`ieee802_11_parse_elems(req_ies, …)`), finds the client's RSN/WPA IE and runs the WPA
authenticator with it. `station_info.assoc_req_ies`/`_len` are what cfg80211 puts into
`NL80211_ATTR_IE`; the MLME passes the parsed request IEs straight from the RX buffer
(alive during the call). Without them the association notification is useless to
hostapd.

### 2.4 The firmware's management-subtype filter must pass **assoc**

The firmware's per-VAP host delivery for management frames is a 16-bit
`(filter >> subtype) & 1` bitmap programmed with `g0 id1 key 0x02EA` [V\*]. In
`device_ap_sme` mode hostapd's own registration bitmap carries auth (+action) but **not
assoc**, so the firmware could keep dropping the assoc request before it ever reaches the
MLME. At AP-up (`ap_mlme=1`) the driver posts the observed working bitmap **0x3c15**
(assoc 0, reassoc 2, probe-req 4, disassoc 10, auth 11, deauth 12, action 13) as an
additional OR into the VAP filter. This is the "programmed 0x1c15 → 0x3c15 incl. the auth
bit" datum the bench lanes already saw [V\*].

---

## 3. The auth path in bytes

Open-system request (24-byte header + `alg/seq/status`):

```
b0 00 00 00 | addr1=AP | addr2=STA | addr3=BSSID | seq | 00 00 01 00 00 00
```

The driver's response (exactly 30 B, KAT-asserted byte-for-byte):

```
b0 00 00 00 | addr1=STA | addr2=BSSID | addr3=BSSID | our seq | 00 00 02 00 00 00
                                                                    ^alg 0 ^seq 2 ^status 0
```

Shared key: seq1 → the same 30 B header + `alg=1 seq=2 status=0` + a 128-byte challenge;
seq3 → `alg=1 seq=4 status=1` (there is no WEP key engine in this driver); FT/SAE/vendor
algorithms → `status=13` (algorithm not supported). A successful auth adds a 60 s
pre-association auth node keyed by MAC (the vendor's admission ticket). The response is
posted on the **existing g0 id6 management control carrier** (`himg_build_hcc_mgmt_tx`:
12-byte HCC header + 48-byte TX control + the frame inline; `user_id=0x0fff`, the
vendor's no-user-context value [V builder]).

## 4. The assoc path in bytes

Request parse: 24-byte header + `cap u16` + `listen u16` + IEs. The driver:
1. requires an auth node with `result=1` (vendor policy, `REPORT.md` §4.5);
2. allocates an AID (1..4095) from a per-AP table;
3. posts `g0 id7` user_add (180 B: AID, MAC, type=2, RSSI from the RX info) and
   `g0 id1 key 0x07D2` `{u16 aid; u8 state=1}` (associating) — both from the
   `wifi-sta-ops` builders already in the tree;
4. builds the assoc response `10 00 00 00 | addr1=STA | addr2/3=BSSID | seq |
   cap u16 | status=0 | AID|0xc000 | IEs` where the IE blob is the **AP's own beacon IE
   run** filtered to the elements an assoc response may echo:
   supported rates (1), extended rates (50), HT cap (45), HT op (61), VHT cap (191),
   VHT op (192), ext caps (127), vendor (221), HE cap/op (255 + ext 35/36); RSN (48),
   DS (3), TIM (5), SSID (0) and unknown extensions are dropped. When the beacon has no
   rates element, the canonical rates pair (1/2/5.5/11 basic + 6/9/12/18 in the rates IE,
   24/36/48/54 in the extended IE) is prepended — an assoc response without rates is
   invalid;
5. posts it, then `0x07D2 {aid, state=3}` (associated);
6. adds the station to the sta-ops host table and calls `cfg80211_new_sta()` (with the
   assoc IEs), which is what makes hostapd start the 4-way.

Re-association of a known MAC reuses the AID and does **not** re-post `g0 id7` (the
firmware user record is kept on a host-side teardown).

---

## 5. Default identity, KAT, build, reproduction

**Default identity.** `ap_mlme` is declared without an initialiser (0), the module has
three new parameters (88 total), and every new code path begins with
`hap_mlme_gate(hi5622_ap_mlme)`; the `hcc.c` hook is
`if (!hi5622_ap_mlme_deliver(…)) { legacy hooks; }`, so at 0 the legacy `mgmt_rx`/
`rx_parse` delivery runs exactly as before. The only added cost at the default is one
branch per delivered frame and no new state.

**Host KAT** (`tools/apmlme_kat.c` + `run-kat.sh`; 111 checks, 0 failed) compiles the
same portable sources the kernel compiles and asserts:

* the gate (0/2/99 = off; 1 = on) and the **compiled default** (uninitialised param,
  `module_param_named`, first-branch gate);
* the FSM table entry by entry (five non-NULL entries; state 4 rejected; 0x10 deleted;
  event types 1–3 NULL) and the action names;
* the auth request parse (SA/BSSID/alg/seq), the open plan (seq 2, status 0), the
  **literal 30-byte response bytes**, the retransmit plan, shared-key challenge/refusal,
  SAE status 13, malformed-frame refusals;
* the assoc request parse (SA/cap/listen/IE offset) and the **literal assoc-response
  header/body/AID bytes** with an IE blob;
* the assoc-response IE pick: 9 elements kept in order, DS/RSN/unknown/SSID excluded,
  truncated chains handled safely, the rates pair prepended when absent;
* the reassembled station-record frames through the reused builders (`g0 id7` == 180 B
  with the AID/MAC/type/RSSI at the decoded offsets; `0x07D2` == 32 B with the
  `0x07d2` key and the AID/state);
* the g0 id6 carrier carrying the 30-byte auth response inline (total 12+48+30, ctl
  fields mpdu_len 6 / hdr 24 / flags 3 / cookie / user 0x0fff / frame at offset 60).

**Build** (`tools/build.sh`): clean OpenWrt 6.18.60 kernel tree, **60 `CC [M]`**, **0
warnings / 0 errors**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, depends `cfg80211`.
The fire artifact is the vendor-lane slim convention with the build-id note removed
(`strip --strip-unneeded`, `-R .comment -R .note.GNU-stack -R .note.gnu.build-id`) so the
reproduction is path-independent: **a fresh copy of the base tree + the tracked patch
rebuilds identical slim bytes** (`7bd9efa2…`, see `evidence/pins.txt`).

---

## 6. What is deliberately NOT in this build (limits, and the next rungs)

1. **The FSM wire messages are not re-posted.** The AP-UP edges (`0x0073{3}`,
   `0x0124`, `0x0073{1}`) remain the accepted start_ap ladder's frames; the MLME's FSM is
   the host-side state that gates the RX handler. The `wifi-vendor-mlme` correction
   stands: vendor-exact for an AP VAP is `{3}` then `{1}`, **not `{4}`** — the fire line
   keeps `state4_post_start=0`. If the primary rung shows the firmware not delivering
   mgmt frames to the host, the FSM-wire rung (`{3}`→`0x0124`→`{1}` from the FSM, with the
   ladder's `vap_state_syn`/`ap_chan` disabled) is the next build, not a guess in this one.
2. **The per-user config family is gated off** (`ap_mlme_user_cfg=0`). The bodies of
   `0x07D1/0x07D3/0x07D4/0x07D5/0x07D7` are only partly decoded ([U] beyond the leading
   user id in `MESSAGE-CATALOG.md`), so rung 1 sends only the two decoded state syncs
   (`0x07D2`). If auth+assoc are accepted but EAPOL/data do not flow, rung 2 sets
   `ap_mlme_user_cfg=1` (the known user id with zeros elsewhere — a bench experiment, not
   a decode claim). `g0 id 8` (user_add_notify_alg, 0xa8 B, DP handles) is not posted at
   all: its layout is [U].
3. **Auth user context:** the mgmt TX control block carries `user_id=0x0fff` (the
   no-user value the carrier decode documents for the auth/assoc responses) [I]; the
   vendor's exact per-response user field is [U]. If the firmware refuses the assoc
   response while the user record exists, the AID-in-ctl variant is the next experiment.
4. **PMF/SAE/FT/802.11r, WEP shared-key verification, deauth/disassoc TX from the AP
   side, MultiAP, blacklist, DFS/radar-misc FSM event** are out of scope (open/WPA2-PSK
   AP is the target). Shared-key auth answers the challenge but cannot verify seq3
   without the WEP engine.
5. **Firmware user lifetime:** a host-side disassoc/deauth keeps the firmware user record
   (the documented g0 id9 double-delete crash class forbids a blind delete) and the
   AP-restart path clears the MLME tables, so a *restarted* AP can re-post `g0 id7` for a
   MAC the firmware still knows. The primary fire is one AP start per module load (the
   accepted H1 line); a controlled user-delete rung is future work.
6. **`cfg80211_new_sta` flags:** only `STA_FLAGS` (empty) is sent; hostapd receives the
   assoc IEs and the MAC, which is what its authenticator needs. Capability-derived
   station flags are not mirrored.

## 7. Grading

| claim | grade |
| --- | --- |
| the vendor answers auth/assoc in-driver, EAPOL is data, station record is g0 id7 + 0x07D2 family | [V] `../wifi-vendor-mlme/` |
| `{4}` is not the vendor's AP-UP state; the fire line keeps `state4_post_start=0` | [V] vendor-mlme correction |
| the 30-byte open auth response and the assoc response layout are the 802.11 frames the vendor builders produce | [V] standard + `REPORT.md` §4.3/4.4; byte layout KAT-asserted |
| the delivered g1 id0d frame layout and the g0 id6 carrier | [V] `wifi-mgmt-carrier` / `wifi-rx-chan-fix` lanes |
| hostapd needs `device_ap_sme=1` + `FULL_AP_CLIENT_STATE` for the driver-answered flow | [V] the shipped hostapd source, cited in §2.2 |
| assoc IEs must ride `cfg80211_new_sta` | [V] hostapd `hostapd_notif_assoc()` source |
| the 0x02EA filter must include assoc | [V\*] bench lane datum + firmware worker decode |
| auth node/AID/gating semantics on the firmware side | [V] firmware-worker decode quoted in the reference docs |
| the mgmt TX ctl `user_id=0x0fff` for auth/assoc responses | [I] carrier decode comment |
| the per-user family bodies beyond the user id | [U] **not** guessed; gated off |
| the whole client chain (auth rsp → assoc → 4-way → DHCP) | **[U]** this lane never fires; the fire decides |
