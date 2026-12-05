# A32 - the WPA2 4-way / EAPOL wall: the AP data-TX lane closes itself before hostapd's EAPOL-Key msg1 (decode + minimal fix + fire plan)

STATUS: host-only Phase-A32 deliverable of lane wifi-emission-control, TrackA. Read-only: no
router/SSH/fire/device contact, no driver-tree or fire-script edits, no commit. The only artifact
written is this report. Evidence: the round289-a30 capture (`build/linux-kbuild/waves/round289-a30/`,
fire 2026-12-05 14:07-14:12), the driver tree at `/home/shibbityshwab/stockparity/tree` (module
sha 45958989..., 97 params, the fired A30 module), and the local hostapd source snapshot
(`/home/shibbityshwab/openwrt-lab-selectorfix-img/build_dir/target-arm_cortex-a9_musl_eabi/hostapd-mini/hostapd-2026.08.07~831364bf/src/`;
the box runs the OpenWrt-22.03-era hostapd 2.10 from `rootfs-2.5.24/usr/sbin/hostapd`, whose
device-AP-SME path is the same code shape - [I] version caveat).

**One-paragraph answer.** The 4-way stops on the AP's **host -> air data TX link at the very first
EAPOL-Key msg1**: hostapd did run the WPA authenticator (the driver log shows `wpa_remove_ptk()`'s
pairwise `key_del` posts 112 ms after the station notification, and hostapd's PTKSTART retry limit
produced a deauth reason 15 exactly 4.62 s later), and it transmitted msg1 through
`l2_packet`/AF_PACKET -> `wlan0` -> `ndo_start_xmit`, but **the driver's data-TX lane had
already closed itself for the rest of the module load**. The lane's first two frames were the box's
own IPv6 MLD/DAD frames emitted at `ip link set wlan0 up` - protected FromDS multicast to
`33:33:*`, posted before the AP's MAC/band was armed (`start_ap`'s band-start/arm posts land
3.5 s later); `hi5622_data_tx.c`'s bounded 200 ms completion timeout fired on the first post, set
`stalled`, and `hdtx_send()` then refuses **every later frame with -EIO without incrementing
any counter**. Every hostapd msg1/retry was dropped in the kernel before the ring; the client never
saw an EAPOL frame, its 10 s "wait for the first EAPOL packet" timer expired and it deauthenticated
locally (reason 3), while hostapd independently gave up 4.6 s after association (reason 15 =
4WAY_HANDSHAKE_TIMEOUT). The client's deauth and hostapd's deauth are both symptoms of that ~10-line
lane defect, not of a client problem. The immediate missing link is therefore **(b) hostapd's
EAPOL-Key TX never goes on air**, with the true root cause host-side (lane self-close before the AP
is up), not "hostapd never emitted". Hidden behind it is the RX direction: EAPOL msg2/msg4 from the
client would ride the **data ring** (project decode: management frames never ride it), and the
current line has never delivered a single data-ring completion (`dp_rx_capture captures=0`,
`RX static drained=0`, `sta-ops rx frames=0`), so the AP-side EAPOL RX path is unproven and is
the next link.

---

## 1. Evidence class, capture manifest, and the wall-clock mapping

The run is **client-RX-observed + box-counter-observed** (single-radio host; the client is the
receiver and its own kernel/supplicant log is the receive witness - it is not a box-side-silence
claim). No on-air monitor frame capture exists for this fire; the client's `RX AssocResp` line is
the positive on-air witness that the AP's mgmt TX radiated, and the client's complete absence of
EAPOL-Key RX is the negative witness that msg1 never arrived.

| file (under `build/linux-kbuild/waves/round289-a30/`) | what it is | used for |
| --- | --- | --- |
| `a28/client-kernel.log` | client `journalctl -k` over the client window (14:10:13.31-14:10:30.04) | auth/assoc/deauth timeline [V] |
| `supplicant.log` (170,981 B, 3,103 lines, wpa_supplicant v2.12, `-dd`) | client supplicant full debug | EAPOL state, 10 s timer, PAE CONNECTING, no EAPOL-Key RX [V] |
| `client.log` (60 polls), `fire.log` | host wrapper client poll + fire record | client never "connected" in polls; gates/params [V] |
| `a28/dmesg.txt` (789 lines; retained window starts t=46.318) | AP driver dmesg | every AP-side event [V] |
| `a28/cfg80211_status.txt` | AP cfg80211/sta-ops/ap-mlme/data-tx counters | the decisive counters [V] |
| `a28/h2d_status.txt`, `hcc_status.txt`, `rx_attrib.txt`, `smac_gate.txt`, `rd_status.txt`, `rd_dep.txt`, `identity.txt` | F1b post-run read pack | lane health, entry witness, identity gates [V] |
| `box-out.log` (496 lines) | box rung stdout: params/gates/AP-start evidence/pre-poststate | rung order, hostapd startup lines, dp/RX counters [V] |

**Clock mapping [V/I].** The client received the AP's association response at wall
`14:10:13.567` (`a28/client-kernel.log:6`); the AP posted that response at box uptime
`47.392827` (`a28/dmesg.txt:60`). Thus `box_uptime = wall + 33.83 s` (offset derived from that
single event, +/- a few ms). Every box timestamp below is converted with it; treat the conversion as
[I] at the +/-0.1 s level. The two clocks agree to the millisecond on the deauth-vs-4-way-timeout
arithmetic in section 3.

**Why the AP's own data-TX dmesg lines are missing from the capture [V].** The box dmesg ring
retained only ~789 lines, starting at uptime 46.318 s; at the fire's log density (1 keepalive post/s
+ D2H event lines) that is a ~140 s window. The data-TX lane events happened at `ip link set wlan0
up` / the dp phase (box t ~38-41, wall ~4-7), i.e. **before the retained window**, so the driver's
`data_tx: bounded completion timeout` line was evicted. The lane's post-hoc counters
(`cfg80211_status` -> data-tx lines) are the surviving evidence. This is itself a capture gap to
fix in the next fire (section 9.2).

---

## 2. The measured sequence (all [V] unless noted; times = box uptime / wall)

| box t | wall | event | evidence |
| --- | --- | --- | --- |
| 40.7-44.0 | 6.9-10.2 | hostapd starts; `start_ap` sequence posted; **band0 arm evidence at t=43.788**; `start_ap committed` at t=44.02; AP-ENABLED immediately after (hostapd epoch line) | `box-out.log:42-44,56,60` |
| ~38-41 | ~4-7 | **the data-TX lane's two posts**: box IPv6 stack frames on wlan0 at netdev-up -> `hdtx_send()`; both **Protected FromDS multicast** (`fc=0x4208`, `da=33:33:...`); bounded completion timeout at +200 ms; lane closed (`stalled=1`); the stall line is outside the retained dmesg window | `a28/cfg80211_status.txt` data-tx lines: `posts=2 completed=0 protected=2 ... timeouts=1 stalled=1`; `data-tx last: mpdu=128 B fc=0x4208 seq=2 da=33:33:00:00:00:16 eapol_msg=0 rptr=0x0000 wptr=0x0002`; rung order `build/lineA-box.sh:112-131`; [I] for the exact post time |
| 47.255608 | 13.421 | `ap_mlme: AUTH 14:ac:60:46:83:9d alg 0 seq 1 -> open 30 B posted` | `a28/dmesg.txt:51` |
| 47.370534 | 13.537 | `ap_mlme: ASSOC req ... mpdu=174 ies_len=146` (request IEs captured) | `a28/dmesg.txt:59` |
| 47.392827 | 13.559 | `ap_mlme_assoc_rsp` 218 B posted (response-first + RSNE, the A30 fix); the gated path's `cfg80211_new_sta()` ran just before this post (P-AS4) | `a28/dmesg.txt` frame-post line; `hi5622_ap_mlme.c:816-821` |
| 47.402907 | 13.569 | hostapd's first `sta_ops: CHANGE_STATION` (reaction to `NEW_STATION`) | `a28/dmesg.txt:61` |
| 47.515 / 47.608 | 13.682 / 13.775 | **two `key_del` posts, `pairwise=1`** = hostapd `wpa_remove_ptk()` (`src/ap/wpa_auth.c:2472/2477`) -> hostapd has started the WPA PTK state machine | `a28/dmesg.txt:69-74` |
| 47.515-47.946 | 13.682-14.113 | driver's firmware context for the station: `ap_mlme_user_add` (g0 id7, 180 B) at 47.515; `0x07D2` asoc state 1 at 47.633; GTK `key_add` idx2 at 47.695; `set_default_key` at 47.946; **asoc state 3 at 47.946** | `a28/dmesg.txt:68-95` |
| 47.966710 | 14.134 | `ap_mlme: STA ... ASSOCIATED (AID 1, ... stations=1 ...)` | `a28/dmesg.txt:95` |
| **~47.4-47.6** | **~13.6-13.8** | **hostapd PTKSTART sends EAPOL-Key msg1** (4 sends total: initial + 3 retries under `wpa_pairwise_update_count=4`); each send is `sendto(AF_PACKET, ETH_P_PAE)` -> `ndo_start_xmit` -> `hdtx_send()` -> **-EIO on the stalled branch, no counter, frame freed** | [V] hostapd state-machine evidence above; [V code] `hi5622_data_tx.c:296-300,544-549`; [I] exact send times |
| 48.023560 | 14.191 | a second ASSOC req processed (client's racing retry) and answered (`assoc_rsp_tx=2`); a second `CHANGE_STATION` at 47.645 preceded it; driver station count printed 2 | `a28/dmesg.txt:76,96,114`; anomaly section 7.2 |
| 48.302941 | 14.471 | second `STA ... ASSOCIATED (re-assoc)` log | `a28/dmesg.txt:114` |
| **52.020112** | **18.188** | **`sta_ops: DEL_STATION 14:ac:60:46:83:9d (AID 1, subtype 12, reason 15)`** = hostapd wpa_auth PTKSTART retry limit (`wpa_pairwise_update_count=4`, `WLAN_REASON_4WAY_HANDSHAKE_TIMEOUT`) -> hostapd gave up **4.62 s after association** | `a28/dmesg.txt:246`; hostapd `src/ap/wpa_auth.c:5655-5672`, `src/ap/ap_config.c:73`; cfg80211 `sta_ops deleted=1` |
| 52.033 | 18.201 | `key_del` pairwise=1 (hostapd removing the PTK on teardown) | `a28/dmesg.txt:247-248` |
| 23.612 (client) | | client `deauthenticating ... by local choice (Reason: 3=DEAUTH_LEAVING)` = its 10 s timer for "the first EAPOL packet" expired | `a28/client-kernel.log:10`; supplicant `events.c:4955` + `wpa_supplicant.c:231-247`; [V] |

Client-side EAPOL state: after association the supplicant logs
`EAPOL: SUPP_PAE entering state CONNECTING`, arms `Setting authentication timeout: 10 sec 0
usec` (`supplicant.log:1297-1301`), then at +10 s `Authentication with ... timed out.` ->
`Request to deauthenticate ... reason=3` -> `CTRL-EVENT-DISCONNECTED ... locally_generated=1`
(`supplicant.log:1505-1519`). **There is not one EAPOL-Key / "4-Way Handshake" /
key-negotiation line in the whole 3,103-line client log [V]** (a grep for `EAPOL-Key|4-Way|WPA:
Key` returns nothing): the client never received msg1, never sent msg2. It never sent EAPOL-Start
either - WPA2-PSK is AP-initiated and the client correctly drops it: `WPA: drop TX EAPOL in
non-IEEE 802.1X mode (type=1 len=0)` (`supplicant.log:1470`) [V].

---

## 3. Where the 4-way stops - answering the (a)/(b)/(c)/(d) question

* **(b) is the immediate truth, with a corrected cause.** hostapd *does* receive the association
  (device_ap_sme mode: `WIPHY_FLAG_HAVE_AP_SME` advertised at `hi5622_cfg80211.c:798-814`;
  `cfg80211_new_sta()` called from `hap_host_station_add()`, `hi5622_ap_mlme.c:530-567`) and
  it *does* start the WPA PTK state machine (`wpa_remove_ptk`'s pairwise key_del posts; PTKSTART
  retry-limit deauth reason 15). Its EAPOL-Key msg1 **leaves hostapd but is dropped inside the AP
  driver** because the data-TX lane is already `stalled`. It is not "the data TX path is not
  wired": `data_tx=1` is wired (`ndo_start_xmit` -> 802.3->802.11 FromDS builder -> MSDU ring ->
  TXQ publish) and the counters prove the path ran for two frames; it is that the lane
  **self-closes permanently after the first 200 ms timeout**, before the 4-way begins.
* **(a) is false for this leg** - the client sends no EAPOL in WPA2-PSK (AP initiates), so "client
  EAPOL never reaches hostapd" cannot be the reason the handshake does not start; it is, however,
  the shape of the *next* wall (msg2 RX, section 5).
* **(c) "both" is true only in the forward-looking sense**: TX is the wall that stopped this fire;
  the RX direction (EAPOL msg2/msg4 over the data ring) is unproven and expected to be the next
  wall. It did not cause the 10 s deauth - the client had nothing to reply to.
* **(d) is not supported**: the MAC/doorbell state is fine for the working mgmt path (mgmt TX
  completions `0x01f3`, mgmt RX via D2H g1 id13, `h2d pub/done=192/192`, page golden/mask 0 in
  `a28/hcc_status.txt`), and the dp setup gates all pass (`dp_status setup_done=1 txq_sent=1
  probe_ok=1`, 14 MAC regs verified - `box-out.log` DP status block). The failure is host
  bookkeeping above the ring, not a hardware/doorbell state.

The client's deauth is therefore a **symptom**: `events.c:4955` arms a 10 s timer "for receiving
the first EAPOL packet" on association and `wpa_supplicant.c:231-247` deauthenticates with reason 3
on expiry. hostapd's reason-15 deauth at +4.62 s is the second, independent witness that msg1 was
never answered - it fired from `wpa_auth.c`'s PTKSTART retry limit, i.e. hostapd had sent msg1 4 times
(initial + 3 retries; `wpa_pairwise_update_count=4`) and got nothing back.

---

## 4. AP-side data-TX decode (/home/shibbityshwab/stockparity/tree, module sha 45958989...)

### 4.1 The path as built (all clean-room, `data_tx=1` param)

1. hostapd's `wpa_driver_nl80211_hapd_send_eapol()` -> `nl80211_send_eapol_data()` (AF_PACKET
   `sendto`, `sll_protocol=ETH_P_PAE`, `sll_ifindex=wlan0`) - hostapd source
   `src/drivers/driver_nl80211.c:7225-7268`. **Not** the control-port-over-nl80211 path: that
   requires `drv->capa.flags & WPA_DRIVER_FLAGS_CONTROL_PORT`, which hostapd only sets when the
   wiphy advertises `NL80211_EXT_FEATURE_CONTROL_PORT_OVER_NL80211`
   (`src/drivers/driver_nl80211_capa.c:660-690`); the driver's wiphy setup
   (`hi5622_cfg80211.c:763-815`) does not advertise it, so the AF_PACKET/netdev path is used
   [I code].
2. `hi5622_vap_xmit()` (`hi5622_cfg80211_ops.c:92-99`) -> `hi5622_data_tx_xmit()`
   (`hi5622_data_tx.c:508-550`) -> `hdtx_send()` (`:223-364`).
3. `hdtx_send`: parses the 802.3 frame, classifies EAPOL (`hdtx_classify_eapol`,
   `hi5622_data_tx_logic.c:161-210`), peer-aware decision (`hdtx_decide_tx`, `:212-266`; for a
   non-authorized peer only EAPOL is allowed, unprotected), builds the FromDS 802.11 data MPDU
   (`hdtx_build_data_mpdu`, `:82-125`; `fc=0x0208`, addr1=DA, addr2=BSSID/TA, addr3=SA,
   LLC/SNAP), writes `[owner][16 B DMA header][MPDU]` into its coherent slot
   (`hdtx_frame_write`, `:127-140`), posts it via `hi5622_dp_tx_data_post()`
   (`hi5622_dp_txrx.c:1760-1838`): TXE entry at the per-TID MSDU ring -> read-back -> packed wptr
   into the device-RAM table (user0/tid0, CA 0x01060850) -> vendor enqueue-tail **TXQ-table
   queue-state publish** (`dp_txrx_txq_publish`, the step the v5 lane proved to be the MAC's
   consumption trigger [V*]).
4. Completion: 5 ms delayed-work poll reads the table's device rptr
   (`hi5622_dp_tx_data_poll`, `:1840-1870`); on advance it frees the oldest slot and, for EAPOL,
   logs `data_tx: EAPOL-Key msg1/4 TX COMPLETED ...` (`:484-495`).
5. Failure policy: if the oldest in-flight slot is older than `data_tx_timeout_ms` (200 ms shipped,
   `:93-96`), `hdtx_poll_work` sets `d->stalled = true`, `d->timeouts++`, drops the skbs and
   **stops the lane for the module load** (`:453-476`). From then on `hdtx_send` hits
   `if (d->failed || d->stalled) { rc = -EIO; goto out_unlock; }` (`:296-300`) **silently** - no
   counter, no log - and `hi5622_data_tx_xmit` frees the skb and returns `NETDEV_TX_OK`
   (`:544-549`).

### 4.2 What the counters prove [V]

`a28/cfg80211_status.txt` data-tx block:

    data-tx: data_tx=1 peer_required=1 protect=0 timeout_ms=200 stalled=1 failed=0 pool=16 in_flight=0 free=16
    data-tx tx: posts=2 completed=0 protected=2 unprotected=0 dropped(off=0 gate=1 peer=0 unauth=0 ...) timeouts=1 ...
    data-tx eapol: tx=0 msg1=0 msg3=0 4_4_like=0
    data-tx last: mpdu=128 B fc=0x4208 seq=2 da=33:33:00:00:00:16 eapol_msg=0 rptr=0x0000 wptr=0x0002 last_err=0

Read this as: the lane was enabled; **two** frames were posted (both Protected FromDS multicast;
one is the IPv6 all-MLDv2-routers group `33:33:00:00:00:16`; the round288 version was
`33:33:ff:69:35:01`, the DAD solicited-node group of `02:00:68:69:35:01` -> these are the box's
own IPv6 link-local/MLD frames at wlan0 up, not hostapd traffic); neither completed; the 200 ms
timeout fired once and **closed the lane** (`stalled=1`, `timeouts=1`); `dropped gate=1` is the
first IPv6 attempt refused before `dp_setup` bound the rings (`hi5622_dp_tx_data_post` returns
-ENODEV, counted as `dropped_gate`); `eapol tx=0` **cannot** prove hostapd never sent msg1,
because the stalled branch is silent and uncounted. The reproductions are identical across three
fires: A28 `posts=1 completed=0 stalled=1` (`round287-a28/a28/cfg80211_status.txt`), A29
`posts=1 completed=0 stalled=1` (`round288-a29/...`), A30 `posts=2 completed=0 stalled=1` [V].

### 4.3 The decisive counter contradiction [V]

If the lane had still been open at hostapd's msg1 (~13.6), the EAPOL frame would either have been
posted (`posts` -> 3, `last_eapol_msg` -> 1) or refused by a *counted* gate
(`dropped_peer=0`, `dropped_unauth=0`, `dropped_off=0` are all 0; the peer exists in the driver
station table since `hap_host_station_add()` ran at association). It is neither: `posts` stays at
2 and every EAPOL counter is 0. The only code path that eats a frame without a counter is the
`failed || stalled` branch. **The lane was already closed before the 4-way started.** That is the
wall, stated as a counter contradiction rather than an absence claim.

### 4.4 Why the two posts happen before the AP is on (rung order) [V/I]

The rung's order (`build/lineA-box.sh:112-131`) is: `iw ... interface add wlan0 type __ap` ->
`h2d_ctx_create` -> `h2d_txq_sync72` -> **`ip link set wlan0 up`** -> `dp_probe` ->
`dp_setup` -> `dp_mac_tail_init` -> `dp_txq_sync` -> **hostapd**. The netdev is brought up
**before** the data plane is bound and before hostapd runs, so the kernel's IPv6 stack immediately
emits MLD reports and a DAD neighbour solicitation on wlan0. The first attempt is refused by the dp
write gate (`h2d_txq_addr_sent` not yet set / rings unbound: `dropped_gate=1`); the next two are
posted once `dp_setup`/`dp_txq_sync` have run - but the AP's MAC is still not started: hostapd's
`start_ap` sequence does not reach the band-start/arm posts until box t=43.73-44.02, i.e.
**seconds later** (`box-out.log:56` band arm evidence; `box-out.log:60` `start_ap
committed`). The MAC/TXQ consumer cannot service a data-MSDU entry before the band is armed, so the
posted frames cannot complete within 200 ms; the lane closes. This ordering is the same in all three
AP fires, which is why the failure is 100% reproducible. The exact post timestamps are [I] (the
lane's post-time dmesg line was evicted); the safe [V] statement is: posts <= 2, no completions,
`stalled=1` before any hostapd EAPOL could be posted, from counters alone.

**Secondary defect found on the same path [V code]:** `hdtx_send()` derives "group key installed"
from a module parameter (`group_keys = hi5622_wpa_keys != 0`, `hi5622_data_tx.c:257-260`), not
from actual key state, and `hdtx_decide_tx()` then sets the 802.11 Protected bit on multicast
(`hi5622_data_tx_logic.c:230-236`). That is why both IPv6 posts are `protected=2`: the GTK was
only installed later (`key_add idx2` at box t=47.695). Whether the MAC/firmware drops or stalls a
Protected frame with no installed GTK is [U], but it is a plausible second reason the seeded frames
never completed; the fix below removes the frames entirely rather than guessing.

### 4.5 Hostapd's retry cadence matches the driver's log exactly [V/I]

`wpa_pairwise_update_count` defaults to 4 (`src/ap/ap_config.c:73`); the PTKSTART state entry
increments `TimeoutCtr` and sends only while it is <= 4 (`src/ap/wpa_auth.c:2963-2968`), with
`eapol_key_timeout_subseq = 1000 ms` between attempts (`src/ap/wpa_auth.c:79-80`); the next state
event deauthenticates with `WLAN_REASON_4WAY_HANDSHAKE_TIMEOUT` (`src/ap/wpa_auth.c:5655-5672`).
So the model is **4 msg1 sends at ~1 s intervals, disconnect at ~4 s**; observed: station
notification at 13.57, DEL_STATION reason 15 at 18.19 -> **4.62 s** (4 s of retry windows + the
driver's key/frame-post scheduling overhead). That is the second independent proof that hostapd
emitted msg1 into the AP stack (it cannot retry a frame it never attempted) and that nothing came
back.

---

## 5. AP-side data-RX decode - the link behind the wall (EAPOL msg2/msg4)

* **What EAPOL RX needs:** project decode: management/control frames travel as D2H event family
  **g1 id13**; **data (incl. EAPOL after association) rides the MAC data rings**
  (`dp_rx_arm` -> `dp_rx_drain` -> `hi5622_sta_ops_rx_deliver()` -> `netif_rx()` on the AP
  netdev, `hi5622_dp_txrx.c:1514-1520`, `hi5622_sta_ops.c:481-551`; references: wifi-re-report
  T41/T42 "management frames never ride the data ring; the data ring carries EAPOL/ARP/DHCP/ping
  after association" [V], mirrored by the vendor/classifier decode). The `eapol_rx=1` gate
  explicitly allows EAPOL before the station is authorized (`hi5622_sta_ops_logic.c:513`
  `hsop_rx_deliverable`: EAPOL -> deliver, other data -> only authorized) [V code], so the
  host-side plumbing for msg2 is in place.
* **What this fire shows:** `RX static: rx_enable=1 armed=1 ... actions=0 drained=0` + live bank
  `status=0x00000400 norm_rptr=0x0020 small_rptr=0x0020 cmp_wptr=0x0000 prod{0x8000,0x8000}`;
  `dp_rx_capture captures=0`; the rung ran 22 drain iterations over ~44 s covering the client
  window, every one `DP rx_drain: no new completion ... no pointer moved`; `sta-ops wire: rx
  frames=0 eapol=0 delivered=0 dropped=0` [V `box-out.log` RX_CAPTURE/RX_DP_STATUS blocks,
  `a28/cfg80211_status.txt`, `a28/dmesg.txt` drain lines]. No data frame has ever traversed the
  AP data rings in this line.
* **Honest status:** this is *unproven*, not proven broken. The v7 RX-hunt negative ("MAC receives,
  writes nothing to host memory, `frames=0`", wifi-re-report sections 6.26-6.29/T46-T49 [V*]) was
  measured with **management** traffic, and the same report's decode says management frames never
  ride the data ring; that negative therefore does not exercise the data-ring write path. In this
  fire the mgmt D2H path demonstrably delivered 8 g1 id13 frames (probes/auth/assoc) [V], while zero
  data frames existed to test (the client had nothing to send - it never got msg1). The data-ring RX
  link must be tested by the next fire (msg2 will be the first data frame this line ever receives).
  Risk to watch: the v7 "receive path intermittently faults the device (page golden-loss) when the
  RX rings are armed" class did **not** occur here (`hcc_status page_lost=0`, golden latched) [V],
  but it is the reason the fire must keep the stop rules.

The next wall, if the TX fix lands, is thus: client sends msg2 -> MAC/firmware writes norm/small
completion -> drain -> hostapd. If `dp_rx_capture captures=0`/`drained=0` while the client log
proves msg2 was sent, the data-ring RX write is the wall and the staged technique is named in
section 10.5.

---

## 6. The paths that do work (delimiting the wall)

* **Mgmt TX:** g0 id6 carrier; auth/assoc responses posted and accepted (client `RX AssocResp`,
  `ASSOC RESULT: PASS`), 12 mgmt TX completions `0x01f3` [V].
* **Mgmt RX:** D2H g1 id13: 8 deliveries in the retained window (probes, client AUTH at 47.218,
  ASSOC req at 47.338/47.453, more probes) -> `hi5622_ap_mlme` -> responses. This is the path that
  made A28/A30 possible [V].
* **D2H deposit / F1b firmware:** `h2d pub=192 done=192`, DIRECT poll `frames=268 overruns=0`,
  `rd_dep` dr0/dr3 `in=deposited=notify` (232/36) with `trigger=0` (the DIRECT poll path is the
  working one), no page loss, `excp_info=1` in the decode log; `rd_status consumed=232/36` [V].
  The dirty node word1 reported by `rd_dep` ("emit copy never released") is the known F1b
  emit-copy quirk [U] and did not prevent any of the delivered frames.
* **Control-plane / AP start:** `start_ap committed`, AP-ENABLED, hostapd rc=0, beacons on air
  (client sees the BSS) [V].
* **Firmware:** the F1b image (`bac39a19...`) patch is the bounded D2H deposit cap only; it does
  not touch the data-path rings. The EAPOL-Key 4-way is not implemented in firmware in either
  world: EAPOL is a data frame and the only EAPOL-specific vendor code found is host-side (the
  TX-completion shape detector `hmac_is_eapol_key_ptk_4_4` 0x18750 / `mac_is_eapol_key_ptk`
  0x23094 used for accounting, mirrored in `hi5622_data_tx_logic.c`). No firmware EAPOL
  classification gate is expected on this path [V decode refs / I inference]. The data-plane
  firmware hooks that do matter: TXQ-table address sync worker **CA 0x81445** storing the table VA
  at fw RAM `+0x2524` (wifi-re-report T37 [V*]), and the TXQ-table queue-state publish as the MAC
  consumption trigger (v5 T31/T37 [V*]). See section 10.4 for the staged decode if the data-class
  TX itself is the remaining gap.

---

## 7. Two secondary observations from the capture (not the wall, but next-fire material)

1. **The AP stopped answering the client after the teardown.** The client's later SME retries
   (auth at wall 14:10:26.5/14:10:29.9, `a28/client-kernel.log:11,16`; supplicant
   `Authentication request sent successfully` x2) produced **no** new `ap_mlme: AUTH` line and
   no g1 id13 delivery (last g1 id13 at box t=51.53, before the client's deauth at wall 23.6 = box
   ~57.5) [V capture, U cause]. The client's own deauth frame was likewise not delivered
   (`ap-mlme wire teardown=0/0`) [V]. Candidate causes: the firmware filters mgmt from a
   known-but-removed user, or the D2H mgmt delivery path is state-dependent after the kick; this
   needs its own decode and is *not* part of the A32 wall (the first association already failed the
   4-way). Capture in the next fire: count `ap_mlme: AUTH` lines and g1 id13 nodes in the
   post-deauth window.
2. **The second ASSOC request produced a second associate/notify path** (`assoc_rsp_tx=2`,
   `stations=2` in the log at `a28/dmesg.txt:114`, second `CHANGE_STATION` at 47.645) even
   though the client had already accepted the first response [V]. Harmless here (the client keeps
   the first response) but it means the next fire's hostapd may see two NEW_STATION/CHANGE cycles;
   keep the notify-late fix (section 9.1 P3) on the existing `s->host_notified` guard
   (`hi5622_ap_mlme.c:816-821,903-906`).
3. `sta-ops refused=2` in `cfg80211_status` could not be attributed to the two logged
   `CHANGE_STATION` successes; [U], low priority (probably hostapd's station-flag calls racing the
   MLME-created table entry). No effect on the 4-way evidence.

---

## 8. Ranked hypotheses, with refutations and the exact evidence

| rank | hypothesis | verdict | evidence |
| --- | --- | --- | --- |
| **H1** | **The AP data-TX lane self-closed before the 4-way, so hostapd's EAPOL-Key msg1 is dropped inside `hdtx_send()`'s silent `stalled` branch; the client's 10 s timeout and hostapd's reason-15 deauth are symptoms.** | **ACCEPTED** | counters: `stalled=1 posts<=2 completed=0 eapol tx=0` + all *counted* drop buckets 0 (only the silent branch explains the missing msg1 post); hostapd state-machine evidence (pairwise key_del from `wpa_remove_ptk`, DEL_STATION reason 15 at +4.62 s vs the 4-send/3-retry model); client has zero EAPOL-Key lines; `hi5622_data_tx.c:296-300` [V code] |
| H2 | hostapd never learned of the association / never started the 4-way. | **REFUTED** | `ap-mlme wire ... host=1`, `sta_ops added=1`, `CHANGE_STATION` x2 at 47.402/47.645, pairwise `key_del` x2 at 47.515/47.608 (=`wpa_remove_ptk`), `DEL_STATION subtype=12 reason=15` at 52.020 (=PTKSTART retry limit) [V] |
| H3 | hostapd's EAPOL went over control-port-over-nl80211 and failed because the driver has no `.tx_control_port` op. | **REFUTED (code)** | hostapd uses `nl80211_tx_control_port()` only when `drv->capa.flags & WPA_DRIVER_FLAGS_CONTROL_PORT`, set only from `NL80211_EXT_FEATURE_CONTROL_PORT_OVER_NL80211`; driver wiphy advertises none (`hi5622_cfg80211.c:763-815`); fallback is `nl80211_send_eapol_data()` = AF_PACKET -> ndo_start_xmit [I code]/[V code absence] |
| H4 | the client should have sent EAPOL-Start / client-side WPA config is wrong. | **REFUTED** | WPA2-PSK is AP-initiated; supplicant correctly drops EAPOL-Start (`drop TX EAPOL in non-IEEE 802.1X mode (type=1 len=0)`, `supplicant.log:1470`); RSN IE selected (pairwise CCMP, PSK), association accepted [V] |
| H5 | the client's 10 s deauth is the cause (client bug). | **REFUTED as cause, accepted as symptom** | `events.c:4955` arms exactly 10 s for the first EAPOL after assoc; client deauth = 10.004 s after `associated`; reason 3 = local choice; `sme-connect` radio work done in 10.398869 s (`supplicant.log:1519`) [V] |
| H6 | the AP's data RX (msg2/msg4) is broken and that is why the 4-way fails. | **NOT THE CAUSE HERE; UNPROVEN NEXT WALL** | no data frame was ever received because msg1 never arrived; data-ring counters all zero (`captures=0 drained=0 rx frames=0`); the v7 negative was mgmt traffic, which by project decode never rides the data ring -> data-RX is unexercised, not proven broken [V counters, U status] |
| H7 | RF/2.4 GHz data TX is broken (AP cannot radiate data frames). | **REFUTED** | the same MAC/PHY radiated probe/auth/assoc mgmt frames in this fire (client `RX AssocResp`), and ndo never handed it a data frame after the stall; the failure is above the MAC [V] |
| H8 | hostapd's first msg1 is emitted before the driver's firmware per-STA context (user_add g0 id7 at 47.515, asoc state 3 at 47.946) and would be dropped/rejected by the firmware even on a healthy lane. | **OPEN [U], must be neutralised by the fix** | ordering: first CHANGE_STATION 47.402 -> hostapd PTKSTART ~47.4-47.5; user_add 47.515; asoc state 3 47.946 [V ordering; firmware dependence U]. Mitigation: `ap_mlme_notify_late=1` (notify after the context posts) + hostapd's own 1 s retries naturally test both orders |
| H9 | firmware-side EAPOL/data classification drops the frames. | **REFUTED for this fire / not implicated** | no EAPOL frame ever reached the MAC (dropped in the kernel), so firmware classification was never exercised; project decode has no firmware EAPOL classifier (EAPOL is data; the vendor EAPOL-aware code is host-side) [V code/decode, I] |

---

## 9. Recommended minimal fix (driver-only, default-off params) + rung/capture changes

The goal is to make the **first host-originated data frame after the AP is up be hostapd's msg1**
with a clean ring and a complete firmware per-STA context, and to make a timeout non-fatal and
visible. All new params default to 0 = the accepted line's behaviour, byte-for-byte. Nothing in the
firmware, the F1b image, or the mgmt carriers is touched; no new device writes are introduced (the
device sees the same MSDU/TXQ posts as before, just after the AP is up).

### 9.1 Patch proposal (proposal only - to be built, KAT'd, pinned and independently audited before firing)

**P1 `data_tx_ap_gate` (uint, default 0; new param 98) - `hi5622_data_tx.c`.**
Add `unsigned int hi5622_data_tx_ap_gate;` and a global `bool hi5622_ap_started;` (defined in
`hi5622_scan.c` next to the `start_ap committed` success point, ~line 6389, set there; cleared in
`stop_ap`/chandef change). In `hdtx_send()`, immediately after the 802.3 parse:

    if (hi5622_data_tx_ap_gate && !hi5622_ap_started) {
            d->dropped_preattach++;      /* new counter */
            return -EAGAIN;              /* nothing is written to the ring */
    }

At gate=0 the branch is inert (module param). This keeps the data MSDU ring empty until the AP's
band is armed, so the pre-AP IPv6 frames can never seed the ring or start the timeout. (Optional
belt, recommended only if the rung cannot disable IPv6: also drop non-EAPOL frames until the first
station exists - `hsop_sta_count(&c->sta_table) != 0` - and do not count those in the timeout path.)

**P2 `data_tx_recover` (uint, default 0; new param 99) - `hi5622_data_tx.c`.**
Add `bool quarantined[HDTX_POOL_DEPTH]`, `u32 recovered`, `u32 dropped_stalled`. In
`hdtx_poll_work()`'s timeout branch (`:453-476`): when `hi5622_data_tx_recover` is 1, instead of
`d->stalled = true` mark each in-flight slot `quarantined=true` (their DMA buffers are **never**
reused nor freed for the load - parity), `d->recovered++`, log one `dev_info` that names each
quarantined slot's `eapol_msg`/`da`/`mpdu_len` (so a later capture can tell a multicast frame
from an EAPOL frame), then `d->in_flight = 0; d->head = 0;` and rearm nothing. Slot selection in
`hdtx_send()` skips quarantined slots; `dropped_full` covers exhaustion (14 of 16 slots remain).
`hdtx_ring_advance`'s existing `adv > in_flight` clamp already tolerates late rptr movement for
quarantined entries; the existing "refresh the completion baseline while the ring is idle" block
(`:313-322`) gives the next post a correct baseline. Keep the default path exactly as shipped
(`stalled=true`), but **always** count the stalled-branch refusals:

    if (d->failed || d->stalled) { d->dropped_stalled++; rc = -EIO; goto out_unlock; }
    /* the count is unconditional - this is the diagnostic that was missing */

and report `dropped_preattach`, `dropped_stalled`, `recovered`, `quarantined` in
`hi5622_data_tx_status()` (and its `cfg80211_status` inclusion).

**P3 `ap_mlme_notify_late` (uint, default 0; new param 100) - `hi5622_ap_mlme.c`.**
In `hap_handle_assoc()`'s `hap_assoc_rsp_fix` path (`:799-911`): when the new param is 1, move
the existing `hap_host_station_add()` call (`:816-820`) from "before the response post" to
**after** `hap_post_user_add()` + `hap_post_asoc_syn(1)` + `hap_post_asoc_syn(3)` (i.e. just
before the `ASSOCIATED` log at `:907`), setting `s->host_notified` as before. The association
response stays first (A29 P-AS1 preserved); only hostapd's WPA start moves ~0.5 s later, still far
inside the client's 10 s window. This neutralises H8: hostapd's msg1 can then never be built before
the firmware user context/asoc-state posts have been consumed. Keep the existing failure-path
rollbacks for the window where notify has already happened.

Build-side: `EXPECT_PARAMS 97 -> 100` in `stockparity/tools/build.sh`; two clean builds; KATs
unchanged (116/87/85); patch numbered 0015; independent read-only audit of the final probe before
firing (lane process rule). Do **not** fold the P4 hint fix into this fire (one idea per lane).

**P4 (hardening, not in this fire) - honest group-key state.** Replace
`group_keys = hi5622_wpa_keys != 0` (`hi5622_data_tx.c:257-260`) with a flag set when the cfg80211
`set_default_key(multicast=1)` worker post in `hi5622_keys.c` (`hi5622_keys_op_set_default`,
~:364) succeeds, and cleared on `del_key(KEY_DEL)`; only then protect multicast. This removes the
"Protected without a GTK" possibility (the two A30 posts) and is the right long-term fix, but with
P1/P2 and the IPv6 suppression below it is not needed to unblock the fire.

### 9.2 Rung / wrapper / capture changes (owner applies; this report does not edit them)

1. **Rung, before `ip link set wlan0 up`** (`build/lineA-box.sh:118`): after the interface add,
   `echo 1 > /proc/sys/net/ipv6/conf/wlan0/disable_ipv6` (belt: also `accept_ra=0`). This removes
   the box's own IPv6 MLD/DAD data frames entirely, so even at gate=0 the ring stays clean; combined
   with P1 the msg1 is the first ring entry. Harmless for the bench (hostapd/4-way need no IPv6).
2. **Rung insmod line** (`build/lineA-box.sh:65`): make the data-tx knobs variables and set
   `data_tx=1 data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=$DATA_TX_TIMEOUT_MS
   data_tx_ap_gate=$DATA_TX_AP_GATE data_tx_recover=$DATA_TX_RECOVER
   ap_mlme_notify_late=$AP_MLME_NOTIFY_LATE` with the fire values `2000/1/1/1`. (The current line
   hardcodes `data_tx_timeout_ms=200`.)
3. **Early dmesg/status snapshots (critical).** The wrapper captures dmesg once at the end
   (`build/assoc-final-fire-lineA.sh:369`), by which time the lane events are evicted. Add two
   read-only snapshots: (a) right after `AP_START=OK` / `start_ap committed` detection in the
   client-EARLY block: `dmesg | grep -aE "data_tx|DP rx_drain|DP rx_arm"`, `cat
   data_tx_status`, `cat dp_tx_status`; (b) ~15 s after the client phase starts (covers assoc +
   hostapd's ~4.6 s retry window + client deauth): full `dmesg` into `a28/dmesg-early.txt`, plus
   `cat data_tx_status dp_tx_status cfg80211_status`. Keep the end-of-run pack for the A28 gates.
   `dp_tx_status` is the new instrument that settles the post-run question: its live
   `MSDU table entry {wptr, rptr}` shows whether the MAC consumed an EAPOL entry *after* the
   driver's poll window.
4. **Client harness: remove the control-command noise from the handshake window.** The current
   CLIENT_EARLY block issues `wpa_cli scan/reassociate` three times over ~15 s
   (`build/assoc-final-fire-lineA.sh:299-318`), and the A30 capture shows those commands landing
   while the client was waiting for msg1 (`supplicant.log:1461-1504`: SCAN ignored/queued,
   REASSOCIATE rejected, extra scan) - not the cause of the timeout, but a confounder for a fix test.
   Change to one scan + one reassociate, then poll `iw dev wlan0 link` every 0.5 s (40 times) and
   do not send further control commands during the EAPOL window.
5. **Keep the client-kernel window capture** (`journalctl since CLIENT_START`) - it is the EAPOL
   receive witness and already works (the A30 run correctly captured the assoc/deauth window).

### 9.3 What the fix deliberately does not do

No firmware change, no new H2D messages, no MAC register writes, no change to the mgmt carriers, no
change to the assoc-response ordering/bytes, no key-material access, no change to the accepted line
when the new params are 0. The only on-air effect when enabled is that the AP tries one unprotected
EAPOL data MPDU per hostapd msg1 attempt (msg1/msg3 are unprotected by protocol), plus whatever
normal IP data the box would have sent anyway.

---

## 10. Fire plan - one attended entry-witness F1b fire

**Line (same accepted A30 line + the fix):**

    W=<fresh wave dir> FW_ARG=FIRMWARE.F1b.bin MGMT_CTL_PARITY=1 FRAME_GAP_MS=20 \
      AP_MLME=1 AP_MLME_ASSOC_FIX=1 ASSOC_TX_AID=0 KEEPALIVE_MS=1000 KEEPALIVE_SHAPE=0 \
      MGMT_FILTER=1 ALLOW_FRAMES=4096 EMISSION=1 STOCK_PARITY=1 VAP_TWO_CYCLE=0 \
      SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=0 PAIRB=0 AUTHGATE=0 D2H_KICK_S=2 \
      CLIENT=1 CLIENT_EARLY=1 \
      DATA_TX_TIMEOUT_MS=2000 DATA_TX_AP_GATE=1 DATA_TX_RECOVER=1 AP_MLME_NOTIFY_LATE=1 \
      build/assoc-final-fire-lineA.sh

Module: the P1+P2+P3 build (new pins; 100 params; tested module to be built/pinned/audited - this
report proposes, it does not build). Gates unchanged: F1b image `bac39a19...`, module sha match,
golden handshake `86807fef/7/2/abcd`, page_lost=0, mask CA 0x400008=0, H2D lane open, effective
params as gated (including the three new ones), **entry witness present** (client auth reaches the
AP: `rx_attrib band0 lastauth ts != 0`, `ap_mlme: AUTH` line; the A30 run had
`ts=0x00bcedd4` [V]). If the entry witness is absent the boot is INVALID for this test - do not
read a FAIL from it; power-cycle and re-fire (the entry-witness lottery is the standard risk;
WHERE-WE-ARE: ~3/4 earlier, the two boots before A30 missed, A30 hit).

### 10.1 PASS / PARTIAL / FAIL / INVALID / STOP

* **PASS-STEP (the graded A32 PASS):** the client's supplicant log gains an **EAPOL-Key RX** event
  (msg1) after association (any of: EAPOL state machine key receive / "received EAPOL-Key 1/4"
  class debug line / WPA key-handshake lines), and/or the client kernel log shows no lone 10 s
  deauth before a reply. On the box the same event must be visible as
  `data_tx: EAPOL-Key msg1/4 TX COMPLETED ...` and `data-tx eapol: tx>=1 msg1>=1` with
  `completed>=1`. **This is the expected result: the TX wall is down.** The full WPA2 connection
  additionally needs the RX direction (below).
* **PASS-FULL:** client `CTRL-EVENT-CONNECTED` / hostapd PTKINITDONE (pairwise `key_add` after
  the 4-way) - would mean both directions work and the last wall is gone.
* **PARTIAL (new wall named):** hostapd's msg1 is posted after the AP is up (`posts` increments
  after start_ap, `last_eapol_msg=1`, `dropped_preattach>0`, `stalled=0`) but **never
  completes** (`completed=0`, `timeouts/recovered` increments for that slot, no client
  EAPOL-Key RX) -> the FromDS data-class TX completion itself is the wall (H1c): the MSDU ring/TXQ
  consumer does not service AP data-class entries even when seeded after the AP is up. Next:
  section 10.4.
* **PARTIAL-RX (new wall named):** client logs EAPOL-Key RX and (from its own log) sends msg2, but
  the box shows `data-tx eapol msg1>=1` while `dp_rx_capture captures=0` and `sta-ops rx
  eapol=0`, and hostapd retries msg1 until reason-15 -> the data-ring RX write is the wall; the
  client then deauths on its own timer. Next: section 10.5.
* **FAIL:** unchanged 10 s deauth **and** no post after start_ap (all frames refused by
  `dropped_preattach`/gate) -> the gate flag is wrong or notify-late starved hostapd; inspect
  effective params, `dropped_*`, and whether `hi5622_ap_started` was set at the right point.
  This is a fail-closed outcome, not a hardware event.
* **INVALID:** missing entry witness; no client-kernel window; effective params not as gated;
  module/F1b sha mismatch; client never reached ASSOCIATING/Associated (no evidence class); or the
  standard A28 INVALID set.
* **STOP:** any 0xffffffff firmware-RAM/register read, page golden loss / mask != 0, H2D refusals
  beyond the known liveness stub, heartbeat stop, SError/panic -> capture, power-cycle, do not
  retry.

### 10.2 Expected observations (before/after)

| instrument | A30 (this fire) | expected with the fix (success branch) |
| --- | --- | --- |
| `data-tx` status | `posts=2 completed=0 stalled=1 eapol tx=0` | `posts>=3 completed>=1 stalled=0 eapol tx>=1 msg1>=1 dropped_preattach=2-3 recovered>=0` |
| `dp_tx_status` | live table wptr=0x0002 (not captured in A30 - new) | table wptr==device rptr for the EAPOL entry; `completion_pending=0` |
| AP dmesg (early snapshot) | stall line evicted | `data_tx: dropped_preattach=N` at link-up; `data_tx: EAPOL-Key msg1/4 TX COMPLETED (peer 14:ac:60:46:83:9d, ~131 B MPDU, protected=0 ...)` at association; timeout/recovery lines only if the data path itself is broken |
| client supplicant | no EAPOL-Key lines at all | EAPOL-Key RX / key-handshake lines; if RX wall, repeated msg1 RX (up to 5) |
| client kernel | `associated` then deauth reason 3 at +10.004 s | either no deauth / `CTRL-EVENT-CONNECTED`, or (RX-wall branch) deauth after the AP's retries stop |
| hostapd (via driver counters) | `key_del` pairwise (PTK start) then `DEL_STATION reason 15` at +4.62 s | `key_add pairwise=1` (PTK install) on FULL pass; still `DEL_STATION reason 15` on PARTIAL-RX |

### 10.3 Risks and mitigations

* *New-gate flag never set -> everything dropped*: fail-closed, no device writes; diagnosed by
  `dropped_preattach` and the absence of the start_ap flag; fix the flag placement and re-fire.
* *Quarantine math*: a mistaken re-use of a device-owned buffer would corrupt DMA. The P2 design
  never reuses quarantined slots and never frees them; independent audit gate before firing. If
  unsure, fire with `data_tx_recover=0` first (the P1 gate alone removes the known trigger, and
  the IPv6 suppression removes the frames).
* *Notify-late delays hostapd*: ~0.5-0.6 s, client budget 10 s; no client EAPOL exists before
  msg1, so no race. If the assoc response timing were affected (it is not - it stays first), the
  client-kernel log would show it.
* *Data-class TX still does not complete*: a legitimate PARTIAL result, not a regression; the
  safety nets keep the AP alive and the run is still valid evidence.
* *Entry-witness lottery*: INVALID rule above; do not retry within the same boot.
* *The two anomalies of section 7*: capture them (AUTH counts/g1 id13 in the post-deauth window;
  the duplicate-assoc counters) without letting them change the PASS rule for this fire.
* Recovery door armed before the fire (`tools/fire-preflight.sh`, `tools/recovery-card.sh`),
  bench link PASS, one cold boot, one module load, no rmmod; UART read-only.

### 10.4 If PARTIAL (post-start data post does not complete) - staged decode

The V-vs-POST-ONLY question moves to the data-class TX consumer. Staged technique (no new device
writes until decoded): decode the vendor's AP data-TX enqueue tail from the unstripped vendor module
(`rootfs-2.5.24/lib/modules/.../hi5622_wifi.ko`, 17,059 symbols) - specifically
`hmac_tx_msdu_ring_post_proc` / `hmac_update_user_tid_txq_table` / any per-VAP TX-enable message
after the queue-state publish - and the firmware consumer side of the TXQ table (worker CA 0x81445
[V*]) around fw RAM `+0x2524`, using the pinned `FIRMWARE.bin` (CA = file offset + 0x40000,
`build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump`). If a missing H2D enqueue
message or MAC tail write is identified, stage it as a **default-off host-side step in the same
style as the accepted line** (not a firmware patch), one idea per fire, with the same gates. Only if
the firmware itself is proven to skip FromDS data-class entries is a bounded firmware patch
(F1b-style) justified.

### 10.5 If PARTIAL-RX (msg1/msg3 on air, EAPOL RX not delivered) - staged RX technique

1. First confirm msg2 was sent (client log) and check `dp_rx_capture`, `dp_rx_drain`,
   `sta-ops rx eapol` in the early snapshot; the data-ring RX consumer hardening proposals
   already host-tested in v6 (completion-entry validity wait / clear-after-read, stall
   classification IDLE/PREFETCH/PROGRESS/SPURIOUS_WPTR, wifi-re-report T42 P1/P3) are the first
   host-side step.
2. If completions still never appear, run the v7-style **data-ring-only** capture (read-only
   `dp_rx_capture` while a data frame is definitively on the air) - this time with data traffic,
   not mgmt traffic.
3. If the MAC receives and the firmware still writes nothing, the staged technique is the **vendor
   init-chain decode**: capture the stock vendor module's H2D init trace and decode the g0 id1
   config-event RX-init messages the vendor init chain sends (the v7 F1 hypothesis - "the remaining
   cause is the firmware-side RX configuration/init our minimal host message set never performs"),
   then add the missing host messages as a staged default-off driver step. This is a bigger lane;
   it should be its own decode/fire packet, not folded into the 4-way fire.

---

## 11. Honest limits ([U]/[I] list)

* **[U]** the exact wall time of the two data-TX posts (the post-time dmesg line was evicted); the
  conclusion "lane closed before the 4-way" is [V] from the counter contradiction; the *reason*
  (pre-MAC-arm posting vs protected-without-key) is [I]/[U] and the fix removes both causes.
* **[U]** whether the MAC/firmware would have serviced the ring if the host had waited longer (the
  poll stopped at the first timeout by design); the next fire's `dp_tx_status` live table answers
  it.
* **[U]** whether the FromDS/data-class TX entry needs the firmware per-user context (H8). The
  notify-late change makes the experiment independent of the answer; hostapd's 1 s retries give a
  natural pre/post-context A/B if the first post still stalls.
* **[U]** whether hostapd's msg1 reached `ndo_start_xmit` on every retry (the packet-socket
  `sendto` has no TX-status in AP mode by design); the hostapd state-machine evidence makes the
  attempt certain, and the driver counter contradiction pins that at least one was refused by the
  stalled lane.
* **[I]** hostapd source behaviours were read from a 2026.08.07 snapshot; the box runs hostapd 2.10
  (rootfs string `wpa_supplicant v2.10`). The device_ap_sme / `nl80211_send_eapol_data` /
  `wpa_pairwise_update_count=4` / reason-15 logic is long-standing, and the observed 4.62 s and
  the two pairwise key_del posts match it to the millisecond; still marked [I] rather than [V].
* **[I]** the box clock is not comparable to wall (hostapd's `-B -t` epoch lines decode to a
  nonsensical year); only relative box timestamps are used, anchored on the assoc-response event.
* **No on-air capture**: the run's evidence class is client-RX + box counters; the client is the
  receiver and its kernel log supplies the positive (AssocResp) and negative (no EAPOL) receive
  witness. A monitor-radio capture is not available on this single-radio host.
* The two anomalies of section 7 (post-teardown AUTH not answered; double-assoc) are [V capture,
  U cause] and deliberately outside the A32 wall.

---

## 12. Evidence index / how to regenerate

Read for this report (all read-only):
`build/linux-kbuild/waves/round289-a30/{fire.log, box-out.log, supplicant.log, client.log, client-d2h-decode.txt}`,
`.../a28/{client-kernel.log, cfg80211_status.txt, dmesg.txt, hcc_status.txt, h2d_status.txt, rx_attrib.txt, smac_gate.txt, rd_status.txt, rd_dep.txt, identity.txt}`,
`build/lineA-box.sh`, `build/assoc-final-fire-lineA.sh`, `build/hostapd-fixtures/hostapd-wpa2-ht20.conf`,
`rootfs-2.5.24/usr/sbin/hostapd` (version string only),
`/home/shibbityshwab/stockparity/tree/{hi5622_data_tx.c, hi5622_data_tx_logic.c, hi5622_dp_txrx.c, hi5622_dp.c, hi5622_sta_ops.c, hi5622_sta_ops_logic.c, hi5622_ap_mlme.c, hi5622_ap_mlme_logic.c, hi5622_cfg80211.c, hi5622_cfg80211_ops.c, hi5622_keys.c, hi5622_scan.c, hi5622_rx_parse.c, dp_txrx.c, dp_txrx.h}`,
hostapd source snapshot under `/home/shibbityshwab/openwrt-lab-selectorfix-img/build_dir/target-arm_cortex-a9_musl_eabi/hostapd-mini/hostapd-2026.08.07~831364bf/src/{drivers/driver_nl80211.c, drivers/driver_nl80211_capa.c, drivers/driver_nl80211_event.c, ap/wpa_auth.c, ap/ap_config.c}`,
and the project's prior decodes `opensource/docs/incoming/wifi-re-report/{REPORT.md, TABLES.md, EVIDENCE-INDEX.md}` (T31/T37/T41/T42/§6.26-6.29),
`opensource/docs/incoming/wifi-dp-txrx/{REPORT.md, BENCH-LADDER.md, FRAME-SPECS.md}`.

Key commands used:

    # timeline / counters
    grep -n -E 'ap_mlme:|sta_ops:|data_tx|cfg80211:' build/linux-kbuild/waves/round289-a30/a28/dmesg.txt
    grep -a -E 'data-tx' build/linux-kbuild/waves/round289-a30/a28/cfg80211_status.txt
    grep -a -E 'EAPOL|4-Way|Associated|Authentication|reason=' build/linux-kbuild/waves/round289-a30/supplicant.log
    # rung order
    sed -n '100,140p' build/lineA-box.sh
    # driver code (line numbers cited in this report)
    grep -n -A40 'int hdtx_send' /home/shibbityshwab/stockparity/tree/hi5622_data_tx.c
    grep -n -A40 'hdtx_poll_work' /home/shibbityshwab/stockparity/tree/hi5622_data_tx.c
    grep -n -A80 'int hdtx_decide_tx' /home/shibbityshwab/stockparity/tree/hi5622_data_tx_logic.c
    grep -n -A40 'int hi5622_dp_tx_data_post' /home/shibbityshwab/stockparity/tree/hi5622_dp_txrx.c
    grep -n -A40 'hap_handle_assoc' /home/shibbityshwab/stockparity/tree/hi5622_ap_mlme.c
    # hostapd semantics ([I] version caveat)
    grep -n -A8 'nl80211_send_eapol_data' /home/shibbityshwab/openwrt-lab-selectorfix-img/build_dir/target-arm_cortex-a9_musl_eabi/hostapd-mini/hostapd-2026.08.07~831364bf/src/drivers/driver_nl80211.c
    grep -n -A6 'nl80211_new_station_event' /home/shibbityshwab/openwrt-lab-selectorfix-img/build_dir/target-arm_cortex-a9_musl_eabi/hostapd-mini/hostapd-2026.08.07~831364bf/src/drivers/driver_nl80211_event.c