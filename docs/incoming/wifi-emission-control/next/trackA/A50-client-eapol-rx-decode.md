# A50 - the client-side EAPOL RX wall: why the client never answers msg1, and the capture fire that separates "not on air" from "delivered but ignored"

**Lane:** wifi-emission-control (bench reversal, track A), task A50 - **Phase-8 decoder for the
CLIENT-SIDE EAPOL RX wall** after the A49 breakthrough (A49 band context installed; data-class TX
completion = 3).
**Host-only, read-only:** no router/SSH/fire/device contact, no driver-tree or fire-script edits, no
commit. This file is the only write.
**Evidence:** round298-a48 VALID fire (2026-12-06), capture under
`build/linux-kbuild/waves/round298-a48/` plus the round-298 console capture
`build/uart-logs/20261206T061913Z-uart-fire-lineA.log`. One new decode was added this session from
the shipped vendor host module (read-only disassembly, section 5).
**Markers:** [V] = verified against a named file/command/byte decode this session; [I] = inference
from those facts; [U] = unknown (fail-closed, not guessed). [V*] = device-measured in an earlier
attended fire and cited from a project report.

---

## 0. Answer in one paragraph

The client associated, armed wpa_supplicant's post-association 10 s authentication/4-way timeout
(supplicant.log:1412) and logged **no EAPOL-Key receive of any kind** before deauthenticating with
reason 3 exactly 10.003 s later (client-kernel.log:10, supplicant.log:1603-1614). The AP did post
hostapd's msg1 four times and its data lane consumed three of them (ring rptr 0 -> 3; dmesg
"EAPOL-Key msg1/4 TX COMPLETED" x3 at box t=56.645/57.665/58.655, all inside the association
window; UART log:612/653/682), and for the first time the device-written **tx_ba_info** ring contains
valid data-TX completion records for (user 1, TID 0) (2 records read: 0x80000001,0x00000000 x2;
all-zero at boot; a28/dp_tx_status.txt:8 vs a33-early/dp_tx_status.txt:8). But that "COMPLETED"
means **firmware ring/DMA completion only** - the driver's completion is the device rptr
(hi5622_data_tx.c hdtx_poll_user) and the vendor tx_ba record carries only {user,tid,valid}
(vendor dscr_get 0x37ce8, this session). Nothing in the pack proves an MPDU on air, and the fire's own
on-air leg was empty (scan.log 0 B; fire.log:93 "BOX-SIDE EVIDENCE ONLY"). The remaining host-side
input gap is the data-class **rate/PHY context**: both A49 cells (0x2BD selector, 0x321 block MAC) are
now installed (sel byte+2 = 0x01, bmac = client MAC; h2d_status.txt:17-18), but the per-band rate
entries/validity bytes are still all zero (h2d_status.txt:8; no 0x322/0x323 was ever sent), the
per-user HT/VHT/HE handle blocks are all zero (h2d_status.txt:12), and the walk's pass-2 gate that
produced the submit does **not** test those fields (A46 section 2.3-2.4). The leading cause is
therefore: **the msg1 MPDUs are not radiated in a client-receivable form because the class-1 HAL
request is built with an unpopulated rate/PHY context** (either not radiated at all, or radiated with
an invalid PHY rate/format); the alternative - radiated correctly and dropped by the client - is not
supported by any datum and is contradicted by the correct addresses/format (section 6). The A50 fire
below decides it with a same-phy monitor capture plus client-stack witnesses.

---

## 1. Fire identity, pins and capture manifest

| item | value | evidence |
| --- | --- | --- |
| wave | `build/linux-kbuild/waves/round298-a48/` (box-out.log 53,386 B, fire.log 13,568 B, a28/ post-run pack, a33-early/ boot snapshots, supplicant.log 150,564 B/2908 lines) | file listing |
| module (fired, stripped deploy) | sha256 `7d989fd6f8effc94f5de0bd8199f5ceba373bf4259b80e63919823f976a81138`, 601,760 B, **105 params** | fire.log:3, identity.txt:2 |
| firmware | FIRMWARE.F1b.bin `bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4` | fire.log:20, identity.txt:1 |
| line | A47 line + `ap_mlme_band_ctx=1` (A49). intent: emission=1 client=1 early=1 ap_mlme=1 user_cfg=1 band_ctx=1 kick=1 notify_mode=1 sta_vap_info=2 data_tx=1 data_tx_user=1 recover=1 ap_gate=1 notify_late=1 allow_frames=4096 gap_ms=20 keepalive_ms=1000 dtm=2000 | fire.log:5, identity.txt:19-37 |
| console capture | **`build/uart-logs/20261206T061913Z-uart-fire-lineA.log`** (first line uptime 38.548 s, last 630.735 s; 1748 lines) - the round298-a48 boot | head/tail checked this session |
| on-air capture | **none**: scan.log is 0 B (CLIENT_EARLY sets SCAN_N=0 and the pre-started supplicant owns wlan0), fire.log:93 says ZERO SIGHTINGS / box-side only | `wc -c scan.log` |
| client | "slowlaptop", wlan0 = MT7922 PCIe (`mt7921e`), client MAC 14:ac:60:46:83:9d, STA on 2437 MHz/ch6 | lspci/iw phy (host probe this session), client-kernel.log |

**Evidence-artifact corrections (important for A50):**

1. The UART path named in the A50 task brief
   (`build/uart-logs/20261206T053233Z-uart-fire-lineA.log`) is **not this fire**: it starts at
   uptime 37879 s and is full of "keepalive REFUSED (per-load frame budget exhausted)" (the
   allow_frames=16 line of an earlier fire). The round298 console is the **06:19:13Z** file above
   [V: first/last lines checked]. Every pre-55.68 s fact in this report is cited from it.
2. The saved `a28/dmesg.txt` is a **782-line tail starting at t=55.683798** (head checked), so it
   misses the first association (54.1-54.95) and the first user-cfg family. The UART log covers them;
   A50 must save dmesg early (section 7.4).
3. The fire.log does not record the UART capture path the wrapper started (the A49 fire plan
   required a "working UART capture"); A50 must archive the path in fire.log and verify freshness
   (section 7.5 INVALID gate).

---

## 2. Measured timeline (box uptime <-> host wall clock, one anchor)

Anchor: the client's deauth frame is host **13:19:46.860610** (client-kernel.log:10); the AP logs the
DEAUTH at box **t=64.699899** (UART:809). Offset = **+17.8387 s** (box = host seconds-of-minute +
17.839 for the 13:19 minute; box boot ~13:18:42.16 local). Cross-checks: the auth response post at box
54.380 -> host 36.541 vs client "authenticated" 36.695 (+0.154 s); the assoc response post 54.503 ->
host 36.664 vs client RX AssocResp 36.819 (+0.155 s). The mapping is self-consistent to ~0.15 s
[I high].

| host wall (2026-12-06) | box t | event | evidence |
| --- | --- | --- | --- |
| 13:19:36.482-36.857 | 54.32-54.70 | client authenticate, assoc (try1/try2), RX AssocResp aid=1, **associated** | client-kernel.log:1-8; supplicant.log:1396-1412 |
| ~13:19:36.86 | ~54.70 | client arms "Setting authentication timeout: 10 sec" (the post-assoc EAPOL/4-way timer) | supplicant.log:1412 |
| 13:19:36.7-36.86 | 54.38-54.50 | AP: AUTH rsp posted; ASSOC req parsed; assoc_rsp posted | UART:466-474 |
| 13:19:36.9 | 54.52-54.95 | AP: user_add g0 id7 posted; **user-1 TX ring + queue key bound**; asoc_syn x2; user_cfg x5; sta_vap_info; **band_ctx 0x2BD + 0x321 posted**; STA ASSOCIATED (new admission, stations=1) | UART:475-499 |
| 13:19:37.1 | 54.97 | AP: a **second** ASSOC req (the client's mac80211 try2) is parsed - a second association exchange begins (assoc_rsp_tx becomes 2, stations=2 later) | UART:501,528,637; cfg80211_status.txt:27 |
| ~13:19:37.1 | ~55.0 | client poll1: `iw link` Connected, RX 32 pkts/4408 B, TX 3 pkts, signal -43 dBm | client.log:1 |
| 13:19:38.1 | 55.95 | hostapd key_add (idx2 pairwise=0) posted; key_default posted (GTK) | a28/dmesg.txt:28-34 |
| 13:19:38.61 | 56.45 | hostapd posts **msg1 #1**; the driver's TX-schedule kick is refused (-16, announce_inflight) | a28/dmesg.txt:61; UART:607-608 |
| **13:19:38.81** | **56.645** | **msg1 #1 "TX COMPLETED"** (131 B, FromDS data, da=client) | dmesg.txt:61, UART:612 |
| 13:19:39.31 | 57.14 | AP: STA ASSOCIATED "re-assoc" (second exchange completes, stations=2); second round re-posts band_ctx 0x2BD/0x321 at 57.015/57.105 | UART:632-637 |
| 13:19:39.67 | 57.505 | H2D tx_kick_switch committed (one switch frame; per-push notify never starts) | UART:652 |
| **13:19:39.83** | **57.665** | **msg1 #2 TX COMPLETED** | dmesg.txt:102, UART:653 |
| **13:19:40.82** | **58.655** | **msg1 #3 TX COMPLETED** | dmesg.txt:131, UART:682 |
| ~13:19:41.7 | ~59.5 | hostapd posts msg1 #4 (never consumed) | inferred from the quarantine at 61.505 |
| 13:19:43.67 | 61.505 | data_tx recover: 1 in-flight slot quarantined (slot 3, eapol_msg=1, 131 B) | dmesg.txt:188, UART:739 |
| **13:19:46.860** | **64.699** | client: "Authentication with 02:00:68:69:35:01 timed out" -> deauth reason 3 (DEAUTH_LEAVING); AP logs DEAUTH reason 3 | supplicant.log:1603-1614, client-kernel.log:10, UART:809 |
| 13:19:47.0-13:19:50.1 | 64.98-65.21 | AP answers the client's post-deauth probe requests (TX 11-13); **no AUTH line ever appears for the client again** | UART:817-829 |
| 13:20:01-13:21:10 | ~78.9-~148 | client re-auth attempts (3 tries each) all time out; SSID temp-disabled (CONN_FAILED) | client-kernel.log:11-35, supplicant.log:2337+ |

The three msg1 completions fall at **assoc+1.95 s, +2.97 s, +3.96 s** - inside the client's 10.003 s
association window, not after a disconnect [V from the anchor]. Hostapd's 1 s retry rhythm is visible
(56.645/57.665/58.655). The 4th post timed out at 2 s and was quarantined.

---

## 3. What the client did (the receiver-side fact)

* It **associated successfully** and stayed associated for exactly 10.003 s: authentication,
  association response (capab=0x431, status=0, aid=1), "associated", and two bandwidth notices parsed
  from the AP's assoc response/beacon; `iw link` at 13:19:40 showed Connected, signal -43 dBm,
  short-preamble/short-slot bss flags (a healthy link) [V client-kernel.log:1-9, client.log:1].
* It **received no EAPOL-Key frame at all**. The -dd supplicant log (2908 lines) contains no
  `RX EAPOL`, no `EAPOL-Key`, no `4-Way Handshake`, no `WPA: Key negotiation`,
  no `CTRL-EVENT-CONNECTED` line - the only EAPOL activity is the local state machine entering
  CONNECTING/IDLE and dropping its own TX EAPOL (`supplicant.log:1593-1602`) [V grep].
* At 13:19:46.860 the supplicant's post-association timer expired and it deauthenticated
  **locally with reason 3**; the client kernel log says "by local choice (Reason: 3=DEAUTH_LEAVING)"
  [V]. This is the upstream `wpa_supplicant_timeout()` handler of
  `wpa_supplicant_req_auth_timeout()` - the 10 s authentication/4-way bound armed right after
  association - which logs "Authentication with <BSSID> timed out." and deauthenticates with
  `WLAN_REASON_DEAUTH_LEAVING` (upstream wpa_supplicant.c, fetched 2026-12-06,
  https://git.w1.fi/cgit/hostap/plain/wpa_supplicant/wpa_supplicant.c) [V source + V log].
  **The deauth is a consequence of the missing msg1, not a cause.**
* After the deauth the client rescanned, then made five more authenticate attempts (13:19:49.8,
  13:20:01.0, 13:20:12.7, 13:20:25.4, 13:20:52.1; 3 tries each, all "timed out") and the SSID was
  temp-disabled after repeated CONN_FAILED [V client-kernel.log:11-35, supplicant.log:2337].
  The AP never logs an AUTH for the client after the deauth (the only AUTH line is UART:467), while
  it *does* answer the client's probe requests (UART:817-829). Cause [U]; not the A50 question, but it
  means **the client gets exactly one association window per boot** - A50 must capture that window.

**Conclusion:** the client-side evidence is exactly the "no msg1 delivered" witness; there is no
supplicant-state defect to fix. The question is entirely on the AP data-TX / air / client-RX side.

---

## 4. What the box saw (the transmitter-side fact)

* **4 EAPOL msg1 posts, 3 consumed, 1 quarantined.** `data-tx eapol: posts=4 tx=3 msg1=3 msg3=0`;
  `completed=3 timeouts=1 recovered=1 quarantined=1`; last posted frame `mpdu=131 B fc=0x0208
  seq=3 da=14:ac:60:46:83:9d eapol_msg=1` - exactly a WPA2 msg1 FromDS data MPDU with LLC/SNAP
  0x888e (24+6+101 = 131 B; hostapd's EAPOL-Key 4+95 B) [V a28/data_tx_status.txt:3-5].
* **The A49 band context was installed and precedes the msg1s.** g0 id2 bodies 0x2BD/0x321 posted at
  box 54.814/54.929 (first association round) and again at 57.015/57.105 (second round); the
  read-only decider shows sel byte+2 = 0x01 and bmac = 14:ac:60:46:83:9d, flag 0
  [V UART:491,498,632,635; a28/h2d_status.txt:17-18; box-out.log:247-248]. The A49 PASS was real.
* **The user-1 per-STA ring and queue key were live while the frames were posted.** "DP data_tx_user:
  station firmware user 1 bound to a second TX MSDU ring set", "unicast data queue key armed on the
  station firmware user 1" (54.545/54.583), u1t0 wptr=rptr=4, txq u1t0=4, unbound=0, peer_user=1
  bound=1 in the during-window read [V UART:477,479; a28/dp_tx_status.txt:7-9]. `peer_binds=1`
  = exactly one successful bind.
* **The walk/submit succeeded:** the read-only scheduler block shows `state=0x00000001`
  (submitted), `handler_runs=3`, `handler_flag=513` at the during-window read, later
  `submit=6194`/`runs=3` [V box-out.log:100,236; a28/h2d_status.txt:6]. No 0x4 builder-error,
  no 0x8 user-missing, no 0x20 rate-fill bit in this fire (contrast A41/A42's 0x20 wall).
* **The tx_ba_info device->host completion ring is non-zero for the first time.** The only read is
  the 4-dword dump: boot snapshot all zeros (a33-early/dp_tx_status.boot.txt:8) -> post-run
  `0x80000001,0x00000000,0x80000001,0x00000000` (a28/dp_tx_status.txt:8). Decoded against the
  vendor record format (section 5): two 8-byte records, each `{user=1, tid=0, valid-bit=1}`.
* **The TX-schedule kick/notify handshake did not run** (see section 10): switch refused -16 once,
  committed once at 57.505, **zero notifies**; the firmware nevertheless consumed 3 entries.
* **Rate-context gaps remain exactly as A46/A48 recorded:** all eight per-band rate entries/validity
  bytes are `{0x00000000,0x00000000}` (h2d_status.txt:8; also box-out.log:238); the user HT/VHT/HE
  blocks are all-zero (h2d_status.txt:12); only the 0x2BD/0x321 writes happened - no 0x322/0x323
  rate-context frames were ever built (A49 section 7.4/§9.4: deliberately excluded) [V].
* The AP's own mgmt TX is *on air* during the window: the client received the beacon (it logged a
  beacon bandwidth change at 13:19:36.967), the assoc response, and 32 RX packets by 13:19:40
  [V client-kernel.log:6,9; client.log:1]. So the 2.4 GHz link is bidirectional enough for mgmt and
  the client radio is alive; only the data-class msg1 is missing on the client side.

---

## 5. What "TX COMPLETED" actually proves - and the new tx_ba_info decode

The driver's data completion is **ring consumption**, not air delivery: `hdtx_poll_user()` counts a
posted slot complete when the device rptr in the 12-byte MSDU-table cell advances
(`hi5622_data_tx.c` hdtx_poll_user; `hi5622_dp_txrx.c` dp_tx_status "completion rule"); the
"EAPOL-Key msg1/4 TX COMPLETED" line is emitted from that counter [V source]. The UART line itself
says "vendor hmac_is_eapol_key_ptk_4_4 shape=1 (no key material logged)" - it is a *shape* detector.

The vendor's authoritative data-TX completion is the device->host **tx_ba_info ring** (A34 section
5.4; vendor `hmac_tx_complete_event_handle` CA 0x1c470, `hmac_tx_ba_info_data_get` 0x1c340,
`shuangta_tx_ba_info_dscr_get` 0x37ce8 in
`/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko`, 3,581,748 B, not
stripped). Disassembled read-only this session (arm-none-linux-gnueabihf-objdump -d
--start-address=0x37ce8): an 8-byte record is decoded as
`u16 word -> user = word[0..11], tid = word[12..15]; byte[3] bit7 -> valid`; the completion handler
accepts a record iff that valid bit is 1, then pops the MSDU ring / skb and calls
`hmac_check_tx_sched_notify` (the vendor per-push notify) [V disasm]. The record carries **no
rate/ACK field visible to the host path** - so a valid record proves the firmware's TX completion
path ran for that (user,tid), not that an MPDU was ACKed on air.

Consequence for this fire: the 2 valid `{user=1,tid=0}` records (out of the 4 posts, 3 of which
advanced the cell rptr) are the first device-authored data-TX completion evidence the lane has ever
produced (A34's fire had rptr frozen and txba zero). They **weaken** "the frame never left the
firmware", but they do not prove air. The 4-dword dump only reads records 0-1; a full-buffer read is
one of the A50 read-only witnesses (section 8).

---

## 6. Ranked causes (with the refutations the capture already allows)

### C1 (leading) [I high] - the msg1 MPDU is not radiated in a client-receivable form because the class-1 HAL request is built with an unpopulated rate/PHY context
The A49 patch installed only the two decider cells. The walk's *pass 2* accepts a class when
`FUN_000EE49C(uid,class) != 0` and does **not** test the per-band validity byte (A46 section
2.3/2.4), and the filler's later rate-fill failures return 0x8B2D but the gate bit is already set and
the walk returns success (A46 section 2.4 "no data field can stop the submit"). So a request can be
submitted (state&1, the 3 consumptions) while the inputs the HAL needs to pick a PHY rate/mode are
still absent: the per-band rate entries/validity are zero (h2d_status.txt:8), the vendor's
0x322/0x323 rate-context frames have never been sent (A49 §7.4), and the per-user HT/VHT/HE handle
blocks are zero (h2d_status.txt:12) because our 0x07D5 body leaves them 0 (hi5622_ap_mlme.c:578-590,
700-712). Two sub-cases the A50 monitor separates:
* **C1a not radiated at all** (MAC/HAL drops the request for lack of a valid rate), and
* **C1b radiated with an invalid/undecodable PHY rate or format** (client's PHY never locks, no ACK).
This is the natural continuation of the A49 PARTIAL-TX branch (A49 section 5: "rptr/completed advance
but no client EAPOL-Key RX -> next wall on-air/rate/RX").

### C2 [I low-medium] - radiated (correct addresses/format) but dropped inside the client's RX path
What is *verified*: DA/addr1 = the client (data_tx last line), addr2 = the AP netdev address =
**02:00:68:69:35:01** = the BSSID the client associated to and the BSSID in the client's assoc/beacon
reports [V UART:182 "VAP 'wlan0' added (type AP, addr 02:00:68:69:35:01)"; client-kernel.log:1-9],
addr3 = hostapd's EAPOL source (the AP interface MAC) [I high], fc=0x0208 (FromDS data, non-QoS),
protected=0 (correct for msg1), LLC/SNAP 0x888e, 131 B. There is no PMF/MFP (client RSN IE has no
MFP bits; supplicant.log:422), the sequence counter is fresh (seq 0..3), and no duplicate. What is
*not* witnessed: the actual posted MPDU bytes (no hexdump exists; section 8) - so a byte-level
format error cannot be excluded from the box side alone. The A50 monitor closes this completely.

### C3 [refuted] - client deauthenticated before/around the msg1s
Refuted by the timeline: the deauth is at assoc+10.003 s and is the local timeout consequence; the 3
msg1 completions are at assoc+1.95/+2.97/+3.96 s. The client was associated, idle, -43 dBm, and
poll1 (13:19:40) shows a live link [V sections 2-3].

### C4 [refuted for the queue; low for the band] - frames sent on a different VAP/queue than the associated link
The `peer_user=0 peer_bound=0` line in the post-run a28 status is **not** the association-time
state (section 10): during the window peer_user=1/bound=1, unbound=0, and all four posts are on the
user-1 ring (u1t0 wptr=4; per-STA ring bound at 54.545). Wrong-band routing is [U] (the request's
band comes from the firmware VAP object, which has no read witness in this line) but has no
supporting datum; a frame on another band would show up as "absent" in the ch6 monitor, i.e. folded
into C1a.

### C5 [refuted] - PMF/MFP/protected/dup/format choice by hostapd or the driver
No MFP; msg1 is correctly unprotected; 4-4 shape detector fired; key-data-len 0. No host-side policy
op in this line (data_tx_protect=0).

### C6 [refuted] - "the driver said COMPLETED, so the frames are on air"
Ring consumption and the vendor tx_ba record are firmware-internal completion (section 5); the whole
point of A50 is that the current evidence class cannot prove air. (fire.log:93 itself says box-side
only.)

**Also not the cause (but real secondary issues, section 10):** the A38 notify_sent=0 / kick err=-16
bookkeeping and the A34 peer_user=0 post-run read.

## 7. The A50 fire design - "not delivered" vs "delivered but ignored"

### 7.0 Scope and one-idea rule
A50 is **the same fire line and the same module pin as round298-a48** (deploy
`7d989fd6.../601,760 B/105 params`, F1b `bac39a19...`) plus **host-side capture** and **read-only
box witnesses**. No driver behavior change is required for the discrimination; the only optional
staging change is the read-only witness patch A50p (section 8), which must not alter any wire or
module parameter. One attended cold boot, one module load, no rmmod, recovery door armed, bench link
PASS, UART capture verified fresh.

### 7.1 Host capture capability (measured this session, host-only)
* Single radio: **phy0 = MEDIATEK MT7922 PCIe [14c3:0616]** (`lspci`), driver `mt7921e`; kernel
  7.3.1-1-cachyos. **No second Wi-Fi adapter exists** (`lsusb` shows only MT7922-BT 0e8d:e616, an
  FT232 UART, storage, camera, the HONOR phone, hubs, HID). The "USB adapter" in the task brief does
  not exist on this host [V host probe].
* `iw phy` lists **monitor** under "software interface modes (can always be added)" (cfg80211
  allows it alongside the managed STA; monitor is not part of any interface-combination slot). That
  is the primary route: a monitor vif `mon0` on phy0, channel 6/2437, during the client window.
  **Risk [U]:** mt7922 firmware may not deliver frames to a monitor vif while the STA is associated;
  the fire's capture-validity gate (7.5) decides, and the fallbacks in 7.2 exist.
* `tcpdump`/`tshark`/`dumpcap` are **not installed**; the fire will use a dependency-free
  python3 AF_PACKET sniffer (appendix A) - no package install on the host during a fire.
* The managed `wlan0` AF_PACKET capture (802.3 view) is always run in parallel: it proves
  "delivered to the client's network stack" independent of the monitor.

### 7.2 Capture routes (in order of preference)
* **A (primary): same-phy monitor `mon0`** - radiotap capture on ch6 2437 MHz for the whole client
  window. Proves presence/absence and the PHY rate/retry/format of the msg1 MPDU.
* **B (always): managed `wlan0` AF_PACKET capture** - any ethertype (0x888e expected); proves the
  client stack received the frame (and catches a wrong LLC/ethertype).
* **C (fallback, human-in-loop, only if A is not possible): monitor the host radio while a second STA
  (e.g. the bench phone, joined manually with the fire's test fixture SSID/PSK) is the client.** The
  AP data-TX path is the same; the phone's own supplicant logs are not available, but the on-air
  msg1/ACK/retry record is what A50 needs. Owner decision; not the default.
* **D (always): box-side read-only witnesses** - the existing a28 pack plus the during-window
  snapshots and the A50p read-only additions (section 8).
* **E (if A/B impossible): driver-side reads only** (section 8) - cannot prove air, but separates
  "MAC completion path ran" from "not even that".

### 7.3 Host wrapper additions (exact commands; owner-side, before the existing CLIENT_EARLY pre-start)

```sh
W=build/linux-kbuild/waves/round299-a50        # new wave dir (suggested)
A50="$W/a50"; mkdir -p "$A50"
# 0. environment evidence (read-only)
{ uname -r; iw dev; iw phy | sed -n '/software interface modes/,+3p;/valid interface combinations/,+7p'; lsusb; } > "$A50/host-env.txt" 2>&1
sudo -n ip link show wlan0 > "$A50/host-wlan0-before.txt" 2>&1
# 1. monitor vif on the same phy, ch6/2437 20 MHz
sudo -n iw dev mon0 del 2>/dev/null
sudo -n iw dev wlan0 interface add mon0 type monitor || echo "A50 MON CREATE FAILED" | tee -a "$LOG"
sudo -n ip link set mon0 up
sudo -n iw dev mon0 set channel 6 2437 HT20
sudo -n ip link show mon0 >> "$A50/host-env.txt" 2>&1
# 2. the two capture witnesses (no dependencies)
sudo -n python3 tools/a50-sniff.py --if mon0 --mode radiotap --client 14:ac:60:46:83:9d --secs 120 --pcap "$A50/mon0-2437.pcap" --log "$A50/mon0-2437.log" >"$A50/mon0.out" 2>&1 &
MON_PID=$!
sudo -n python3 tools/a50-sniff.py --if wlan0 --mode ethernet --all --secs 120 --pcap "$A50/wlan0-all.pcap" --log "$A50/wlan0-all.log" >"$A50/wlan0.out" 2>&1 &
WLAN_PID=$!
export A50 MON_PID WLAN_PID
# 3. client link sampler (rx counters; 1 Hz) - co-exists with the existing poll loop
( for i in $(seq 1 60); do echo "$(date +%H:%M:%S.%N) $(sudo -n iw dev wlan0 link 2>/dev/null | tr '\n' ' ')" ; sleep 1; done ) > "$A50/client-link-1hz.log" 2>&1 &
LINK_PID=$!
```

Then the existing fire proceeds unchanged (rung launch, pre-started supplicant, client window, A28/
A33/A37/A38/A43/A45/A49 gates). In the wrapper's client-phase section (right after
"client: ASSOCIATED at pollN"), add:

```sh
# 7.4 box-side during-window snapshots (read-only; the current pack only reads post-run, after the deauth)
timeout 25 tools/rsh.sh 'P=/sys/bus/pci/devices/0000:00:00.0; for i in 1 2 3 4; do echo "== SNAP $i $(date -u +%H:%M:%S)"; cat $P/data_tx_status; cat $P/dp_tx_status; cat $P/h2d_status; echo "-- wlan0 addr: $(cat /sys/class/net/wlan0/address)"; iw dev wlan0 station dump 2>&1 | head -30; dmesg | grep -E "EAPOL|data_tx|ap_mlme|deauth|DEAUTH" | tail -30; sleep 2; done' > "$A50/box-window.txt" 2>&1 &
BOX_PID=$!
# optional capture control C0 (see below): one data-class broadcast frame
timeout 10 tools/rsh.sh 'P=/sys/bus/pci/devices/0000:00:00.0; echo 4 > $P/dp_tx_frame; sleep 1; cat $P/dp_tx_status' > "$A50/control-dp-tx-frame4.txt" 2>&1 &
```

**Optional control C0 (recommended, owner/audit approval):** *before the client window* (after
AP_START=OK; the A34 section 9 control), `echo 4 > $P/dp_tx_frame` posts one data-class broadcast
ARP (vap type 2, hdr_flag 0, 60 B) on user 0/TID0. If mon0 sees *any* data-class MPDU from the AP,
the monitor's data leg is proven and the question sharpens to "user-1/rate context" vs "data class
wholesale". If it sees nothing, the data leg is unproven and no "not on air" negative may be read from
a silent mon0. C0 is a device write and obeys the one-idea rule: it is a *capture control*, not a
fix; if it disturbs the run (state/ring anomaly) the fire is INVALID, not retried.

After the client events section and before teardown:

```sh
kill $MON_PID $WLAN_PID $LINK_PID $BOX_PID 2>/dev/null; wait 2>/dev/null
# 7.5 capture-validity + verdict evidence
MON_BEACONS=$(grep -ac 'BEACON' "$A50/mon0-2437.log" 2>/dev/null || echo 0)
MON_DATA=$(grep -ac ' DATA ' "$A50/mon0-2437.log" 2>/dev/null || echo 0)
MON_EAPOL=$(grep -ac 'EAPOL' "$A50/mon0-2437.log" 2>/dev/null || echo 0)
WLAN_888E=$(grep -ac '0x888e' "$A50/wlan0-all.log" 2>/dev/null || echo 0)
WLAN_ANY=$(wc -l < "$A50/wlan0-all.log" 2>/dev/null || echo 0)
echo "A50 CAPTURE: mon_beacons=$MON_BEACONS mon_data=$MON_DATA mon_eapol=$MON_EAPOL wlan_888e=$WLAN_888E wlan_lines=$WLAN_ANY" | tee -a "$LOG"
# archive the UART path + freshness proof (the wrapper already printed it)
test -n "$UART_LOG" && echo "A50 UART: $UART_LOG" | tee -a "$LOG"
test -s "$UART_LOG" && grep -m1 -E 'Linux version|Booting Linux' "$UART_LOG" | tee -a "$LOG"
# full dmesg (the a48 tail missed 54.1-55.68); do this BEFORE the post-run teardown noise grows
timeout 20 tools/rsh.sh 'dmesg' > "$A50/dmesg-full.txt" 2>&1
```

### 7.6 Expected signatures (the discriminator table)

| case | mon0 (radiotap, ch6) | wlan0 AF_PACKET | client supplicant/kernel | box | verdict |
| --- | --- | --- | --- | --- | --- |
| **A - not radiated** | beacons + probes + auth/assoc exchange visible, but **zero FromDS unicast data MPDUs to 14:ac:60:46:83:9d** in [assoc, assoc+8 s]; C0 control also absent | no data frames at all | no EAPOL; timeout at +10.003 | 3 cell-rptr completions; 2+ valid txba records; state&1 | **data-class TX not radiated/receivable** -> C1a; next lever = rate-context family (section 9) |
| **B - radiated, client cannot decode** | msg1 MPDU(s) present (131 B FromDS, addr1=client, LLC 0x888e); **retry bit set / same seq repeated / no ACK**; radiotap rate not one of the client's supported {1,2,5.5,11,6,9,12,18,24,36,48,54} Mbps or a malformed/truncated PPDU/FCS | no data frames | no EAPOL; timeout | completions + records | **radiated but undecodable** -> C1b (rate/PHY format); capture the radiotap + frame hex as the artifact |
| **C - delivered to the client stack** | msg1 present, clean rate, no retries | **0x888e frame present** (and/or an unexpected ethertype with a ~117 B payload) | wlan0 RX packet count increases at the msg1 time; supplicant logs RX EAPOL-Key/CTRL-EVENT-CONNECTED (or, if not: "delivered but ignored", the client-side split) | completions + records | **delivered** -> if supplicant answers, A50 PASS-STEP; if stack got it but supplicant silent, the drop is client-stack/socket-level (unlikely; inspect the ethertype/format) |
| **D - radiated, dropped by mac80211** | msg1 present, clean | no 0x888e but RX counters/metrics do not move | no EAPOL | completions | decode the captured addr2/addr3/fc/LLC against the associated BSSID; if it differs -> C2 byte-level format defect, else STOP and re-decode |
| **E - capture route invalid** | **zero beacons** at all | n/a | normal failure | AP_START=OK | **INVALID for the discrimination** (mon0 broken/off-channel); do not read a negative; move to route B/E |

Additional client-side witness (both cases C/D): the 1 Hz `iw link` sampler's RX packet/byte
counters. The client received 32 pkts/4408 B at poll1 (13:19:40); a delivered msg1 adds 1 packet
(~117 B netdev payload). This is the cheapest "did the stack get it" datum and needs no packet
socket.

### 7.7 Analysis of the captured artifacts (post-fire, host-only)
* `grep -a 'EAPOL' $W/a50/mon0-2437.log` -> the msg1 lines (each logged with timestamp, radiotap
  rate/flags, fc, a1/a2/a3, seq, retry bit, EAPOL version/type/key-info), then
  `grep -a ' DATA ' $W/a50/mon0-2437.log | grep -c 14:ac:60:46:83:9d` for the absence/presence count.
* `grep -a '0x888e' $W/a50/wlan0-all.log` for the stack-delivery leg.
* If a monitor capture exists but no data frames are visible at all, check the C0 control result: if
  the control broadcast ARP is also absent, mark the data leg unproven (INVALID for a negative; route
  E/section 8).

### 7.8 A50 entry/INVALID/STOP gates
* **Entry:** unchanged A28/A30/A33/A47/A49 entry witnesses (client authenticated+associated,
  a28_valid=1, AP_START=OK, band_ctx=4/0, cfg_refused=0, decider sel=1/bmac=MAC read, module/F1b
  pins match 105 params); capture preflight PASS (mon0 exists; the wrapper records the UART path).
* **Capture-validity:** mon0 log has >=20 BEACON lines and shows the client's auth/assoc mgmt
  exchange (>=3 mgmt frames touching 14:ac:60:46:83:9d) during the fire window. If not -> INVALID for
  the discrimination (fire still yields the D witnesses).
* **RESULT:** the case A/B/C/D classification above; a "not on air" negative requires case A **and**
  a proven data leg (C0 frame or another captured data MPDU) - otherwise INVALID.
* **STOP:** unchanged (any 0xffffffff firmware/RAM read, page_lost, golden-loss, mask != 0, H2D
  refusal beyond the known liveness stub, crash/reset); plus any anomaly caused by the monitor vif
  (mt76 error in dmesg) -> treat the capture route as failed, not the run.

---

## 8. Driver-side reads if the capture is impossible (A50p read-only witness patch)

If route A cannot be validated (mt7922 monitor+STA concurrency fails) and no second/phone STA is
available, the discrimination cannot be completed on air; the following **read-only** additions are
the best available fallback and also strengthen the capture in any case. They change no wire, no
parameter, no device write; they must pass the host harness and be audited like every patch.

1. **Full tx_ba_info ring scan** (replaces the 4-dword dump in `hi5622_dp_tx_status_show` /
   `dptx_ba_dump_locked`, hi5622_dp_txrx.c:684/750): walk all 256 records (buffer bytes
   `t->txba`/`t->txba_bytes`), decode `user = word & 0xfff`, `tid = (word >> 12) & 0xf`,
   `valid = (byte[3] >> 7) & 1` (the vendor `shuangta_tx_ba_info_dscr_get` semantics verified in
   section 5), print the count of valid records per (user,tid), the indices of the first 8 valid
   records, and their raw 8 bytes in hex. Expected interpretation: 3 valid `{1,0}` records -> the
   MAC completion path ran for all three cell-rptr completions; 2 -> one consumed frame produced no
   completion record (partial firmware path). A full scan is the only way to see record 2+ (the
   current dump stops at 16 B).
2. **Last-posted MPDU header hexdump**: in `hdtx_send()` (hi5622_data_tx.c, after
   `hdtx_build_data_mpdu()`), copy the first 32 B of `mpdu` into the data_tx struct and print
   `data-tx last hdr: ...` in the status line. This makes addr2/addr3/seq/LLC bytes verifiable
   from the box for the first time (addr2 = dev->dev_addr = 02:00:68:69:35:01 is already [V] from the
   boot log, UART:182, but the actual posted bytes have never been printed).
3. **Rate-input witness**: extend the existing bandstage read (A43 path, h2d_status_show) with
   (a) the full per-band rate block bytes block+0xA4..0xC8 (currently only the 8 entry pairs),
   (b) the per-user rate-index/class-section bytes the A46 filler reads (`u8[user+0xEC]`,
   `+0xF0`/`+0xF1`, and the "entry word" branch of FUN_000EE4D4), and (c) the per-user
   protocol/nrates cells. Read-only. This is what makes the A51 rate-context hypothesis decidable
   instead of guessed.
4. Not sufficient alone: the authoritative air/ACK channel is the vendor D2H core-g0-id0
   tx-complete event (A34 section 5.4) which our driver does not consume, and even the tx_ba record
   as decoded carries only {user,tid,valid}. **A50p can never replace the monitor for "was it on
   air"; it can only say whether the firmware's completion path ran.**

The A50p staging phase must: build twice, params still 105 (read-only additions only), module/deploy
pins re-recorded, host harness/KAT unchanged, and the accepted line byte-identical.

---

## 9. Conditional minimal fix (A51) if A50 says "not on air" (case A or B)

**Only fire this if A50 is case A (or B) with a proven data-capture leg.** The rate-context family is
the only decoded host-side gap left on the data path. Do not fire it blind: one idea per fire.

### 9.1 Named minimal lever: `ap_mlme_band_rate` (params 105 -> 106, default off)
Extend `hap_post_user_cfg()` (hi5622_ap_mlme.c) after the two A49 posts: post the vendor HCC g0 id2
type-0x101 rate-context frames decoded in A48 section 2:

| frame | 16-B body shape (A48) | what it writes |
| --- | --- | --- |
| cfg-param **0x322** | [0..1]=0x0322, [2]=0 action set, [0xC]=class 0, [0xE..0x11]=rate word, [0x12..0x13]=word | block+0xAA flag=1, one class rate entry: entry+6 validity=1, entry+8 = rate word, entry+4 = word (base block+0xAC+8*class) |
| cfg-param **0x323** | same envelope, flag=2, validity from body[0xA]/[0xB], class [0xC] | block+0xAA flag=2, validity + rate word as above |

Envelope exactly as A49 (44 B g0 id2: hdr[12] + prefix 12 (type 0x0101, body_len 16) + body 16 +
pad 4), plus the fail-closed H2D structural allowlist extension for these two bodies
(`h2d_check_alg_cfg`): body[2] set-direction, class 0, exact expected bytes; anything else refused
with H2D_EALG. Default off; consulted only inside `hap_post_user_cfg()`; built-module guard branch;
params 106; accepted line byte-identical at 0 (same proof pattern as A49 section 3).

**Modes (default 0 = off):** 1 = **0x322 only, zero rate word** (validity=1, rate word 0 - the
smallest single write; the hypothesis is that this is the minimum the HAL needs for the legacy/20 MHz
context); 2 = 0x322 + 0x323 with the decoded shapes. Recommend mode 1 first (one idea).

### 9.2 Why this is a hypothesis lever, not a decoded parity fix [U]
The **rate word semantics are [U]** (A48 section 2: "0x322/0x323 set the flag and one rate entry ...
its rate-word semantics are still [U]"); A49 §7.4/§9.4 deliberately excluded them for that reason.
A zero rate word may mean "rate index 0 / 1 Mbps legacy" (client-decodable -> a useful experiment) or
"no rate / invalid" (no change). The safe sequence is therefore:
1. A50 capture (this deliverable) - settlement of not-on-air vs on-air;
2. **A50p** read-only rate-input + tx_ba + MPDU witnesses (section 8) - seen before any firmware-RAM
   write;
3. **A51a** = `ap_mlme_band_rate=1` mode 1 (params 106) - the minimal default-off lever;
4. A51b (only if A51a still no-on-air and the witness shows the rate word matters) = mode 2, or the
   **A46 Stage-2 IE parity** alternative (fill the 0x07D1/0x07D5 HE/VHT/HT handle and bw/mode bytes
   from a *read-back* of the firmware user object - no invented values; A48 section 4 lists the
   vendor sources), or the zero-code legacy-fixture A/B (hostapd with HT/VHT/HE disabled so the rate
   context needs only the legacy rates we already fill). One idea per fire.

**A51 expected evidence (decides PASS/FAIL):** dmesg gains the `ap_mlme_band_rate 0x322` post line;
the decider flag (block+0xAA) is nonzero (1, or 2 in mode 2 - A49's decider table said a nonzero
block+0xAA would be unexpected and means a rate frame landed); the per-band validity byte at
0x1A852E+8*0 reads 1; A38 state stays 0x1; **and the client shows the EAPOL-Key RX witness**
(PASS-STEP) - if the client still shows nothing while A50's monitor now shows the MPDU on air, the
rate word was wrong or the wall moved on air (decode the radiotap/frame from the same fire's capture).
PASS-FULL = CTRL-EVENT-CONNECTED. STOP on any unexpected block+0xAA value, H2D refusal/desync,
crash, or a framepost refusal.

### 9.3 Fire plan (A51, conditional)
Same wrapper/rung line as A50 (capture + witnesses included) + module with `ap_mlme_band_rate=1`
(105->106, new deploy pin re-recorded), mode 1, plus `ap_mlme_user_cfg=1`/band_ctx=1 as before. One
attended cold boot, one module load, no rmmod; entry gates as A49 plus the A50 capture-validity gate;
W = `build/linux-kbuild/waves/round299-a50` (same wave as A50 if A50 already captured the wall, or a
fresh wave if not). Verdict: PASS-STEP/PASS-FULL/PARTIAL-TX (same taxonomy as A49) with the A50
capture used as the arbiter.

---

## 10. The A38 notify_sent=0 / kick err=-16 and the A34 peer_user=0/bound=0 readings

### 10.1 A38: `switch_sent=1 notify_sent=0 ... state=0x1`, `kick{phase=3 frames=1 notifies=0 retries=0 err=-16}`
[V a28/data_tx_status.txt:6; box-out.log:100-101,236]
This is **benign bookkeeping plus one real cadence observation**, and it did not affect the EAPOL
frames:
* `err=-16` is one fail-closed refusal of the H2D g0 id0x23 switch by the existing announce gate:
  "H2D tx_kick_switch: refused by the gate 'announce_inflight' (... inflight=0x00000008 ...)" at
  UART:607-608, logged by the driver's kick work (hi5622_data_tx.c:1134-1175). It is -EBUSY from the
  H2D lane, not a data-path error, and the driver does not retry that frame by design.
* The switch later committed once (UART:652, 57.505). The per-push notify cadence then **stopped
  because the user-1 rptr had already advanced**: the kick work's stop condition
  (`if (d->peer_bound && poll_user(...) && r > 0) { kick_phase=3; notify_pending=0; return; }`,
  hi5622_data_tx.c:1174-1185) fired, so `notifies=0`. The firmware had already consumed entries
  without any notify (first completion at 56.645, before the switch at 57.505; 3 cell-rptr advances
  total) - the fetch did not depend on the notify in this fire.
* Why A38's rule shows INVALID: the A40/A41 gate required `notify_sent>=2` to prove the per-push
  cadence ran; it did not. That is an instrument verdict, not a data-path regression.
* **Real (secondary) observation:** the latch means a *later* post gets no notify for the rest of the
  association - the 4th msg1 post at ~59.5 s was the one that timed out/quarantined (UART:739). The
  vendor notifies after **every** TX completion (`hmac_check_tx_sched_notify` is called from
  `hmac_tx_complete_event_handle`, vendor disasm 0x1c5f8) - so "stop when rptr advances" is not
  vendor parity. If A50 shows the 4th fetch matters, fix the mode-1 stop condition (separate fire);
  it cannot explain the three frames that were fetched and still never reached the client.
* Nothing here can change the EAPOL MPDU bytes, rate or format: the kick frames are H2D control
  messages, and the EAPOL frames were posted and consumed irrespective.

### 10.2 A34: `peer_user=0 peer_bound=0 peer_binds=1` in the post-run status, yet the user-1 ring consumed
[V a28/data_tx_status.txt:6 vs a28/dp_tx_status.txt:7]
**Benign bookkeeping: the post-run read is after the client's DEAUTH teardown.**
`hi5622_data_tx_peer_set(ctx, 0)` clears `peer_user`/`peer_bound` on station removal
(hi5622_data_tx.c:437-440); the UART shows the teardown at 64.699 ("host station removed (reason 3)")
and the a28 pack is read after the run. **During the window** the parallel read shows
`peer_user=1 bound=1 binds=1 busy=0` (dp_tx_status.txt:7), `unbound=0` and `u1t0` wptr=rptr=4
(lines 7-9) - i.e. all four posts were queued on the bound user-1 ring, and `peer_binds=1` is exactly
one successful bind (source: peer_set increments it only on a successful `hi5622_dp_tx_data_user_bind`).
The bind was live at post time; the 0/0 is the later teardown, not a regression and not evidence of a
wrong queue. The only real implication: frames arriving between DEAUTH and a re-bind fall back to
user 0 (fail-closed, counted unbound) - not relevant to this fire.
**TX rate/format impact: none from either reading.** The rate/format risks are the separate
rate-context gaps of section 6/9; the A38/A34 lines are housekeeping.

---

## 11. Evidence gaps / process notes for A50

* No on-air capture in round298 (scan.log 0 B): the "msg1 TX COMPLETED 3x" must be cited as
  **firmware data-path completion**, never as "over the air" (fire.log:93 says box-side only).
* The round298 dmesg artifact is a late tail (starts 55.68 s); A50 saves dmesg early.
* The brief's UART artifact is from a different boot; the correct round298 console is
  `20261206T061913Z-uart-fire-lineA.log`.
* The client had exactly one association window (its post-deauth re-auths were never answered by the
  AP: UART has no AUTH after 54.4 while probes are answered) - a missed capture window cannot be
  redone in the same boot.
* The AP processed the client's assoc request twice in this fire (assoc_rsp_tx=2, "re-assoc",
  stations=2, UART:499/501/528/637). The duplicate NEW_STATION did not change the user-1 queue or the
  msg1 addresses, but A50 should record `iw dev wlan0 station dump` / the ap_mlme station counters;
  if A50's boxes show a stale duplicate station, treat it as a regression to fix (separate fire).
* The A50 task brief assumed "host wlan0 = USB adapter": it is a **PCIe MT7922** (single radio) -
  the capture route must be the same-phy software monitor vif (section 7.1), with the phone-STA
  fallback (7.2 C) if that is refused.

---

## 12. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| client associated at 13:19:36.857 and deauthenticated locally +10.003 s later | [V] | client-kernel.log:8,10; supplicant.log:1396-1414 |
| the deauth is wpa_supplicant's post-assoc 10 s auth/4-way timeout, a consequence of no msg1 | [V] | supplicant.log:1412/1603; upstream wpa_supplicant.c (fetched); A33 section 0 |
| the client received no EAPOL-Key frame (no RX witness anywhere) | [V] | 2908-line -dd supplicant log + windowed client journal (grep) |
| 3 msg1 frames completed the driver's data lane inside the association window (assoc+1.95/+2.97/+3.96 s) | [V] | a28/data_tx_status.txt:4; dmesg.txt:61/102/131; UART:612/653/682; timeline anchor section 2 |
| a 4th msg1 post was never consumed and was quarantined | [V] | dmesg.txt:188; UART:739; a28/data_tx_status.txt:3 |
| "TX COMPLETED" = device rptr consumption, not air | [V] | hi5622_data_tx.c hdtx_poll_user; dp_tx_status completion rule; A34 section 4.3 |
| the tx_ba_info ring has 2 valid device-written records for user 1/TID 0 (0 at boot) | [V bytes; V vendor decode] | a28/dp_tx_status.txt:8 vs a33-early/dp_tx_status.boot.txt:8; vendor dscr_get 0x37ce8/handler 0x1c470 disassembly (this session) |
| those records are the msg1 posts, and prove the vendor completion path ran | [I high] | user 1/TID0 carried only the 4 EAPOL posts (data_tx_user=1, unbound=0, u1t0 wptr=4) |
| the record does not prove air/ACK | [V] | record fields are only {user,tid,valid}; vendor handler pops ring/skb (0x1c474-0x1c5f8) |
| A49 band-context posts precede msg1 #1; decider reads sel=1/bmac=client/flag=0 | [V posts/read; I handler-commit time] | UART:491/498/632/635; h2d_status.txt:17-18; box-out.log:247-248 |
| per-band rate entries/validity and per-user HT/VHT/HE blocks are all zero | [V] | h2d_status.txt:8,12; driver 0x07D5 builder leaves handles 0 (hi5622_ap_mlme.c:578-590,700-712) |
| the walk's pass 2 (which submitted) does not test the per-band validity byte; filler failures are silent | [V] | A46 sections 2.3/2.4 raw decode |
| leading cause: msg1 not radiated in a client-receivable form due to the rate/PHY-context gap | [I high] | sections 4-6; exactly what the A50 capture decides |
| radiated-correctly-but-dropped-by-client is not supported | [I] | addr2=netdev=BSSID [V], fc/LLC/size [V source], no PMF [V]; actual MPDU bytes unwitnessed |
| the post-run peer_user=0/bound=0 is the DEAUTH teardown, not a regression | [V] | hi5622_data_tx.c:437-440 + UART:809 + dp_tx_status.txt:7 (during-window) |
| the A38 notify_sent=0/err=-16 is benign fail-closed housekeeping; the latch is a real but secondary vendor-parity gap | [V source/log; I consequence] | UART:607-608/652; hi5622_data_tx.c:1134-1185; vendor 0x1c5f8 |
| mt7922 can monitor and STA concurrently on this host | [U] | must be measured by the A50 capture-validity gate |
| the 0x322/0x323 rate-context frames are the minimal indicated A51 lever | [I low/medium; rate-word semantics U] | A48 section 2; A49 §7.4/§9.4; sections 9.1-9.2 |
| this fire's own on-air leg (scan.log) is empty; no on-air negative may be read from round298 | [V] | scan.log 0 B; fire.log:93 |

---

## 13. Evidence map and regeneration commands

Read-pack files used this session (all under the repo root):
`build/linux-kbuild/waves/round298-a48/{fire.log,box-out.log,supplicant.log,client.log,scan.log,client-d2h-decode.txt}`,
its `a28/` (dmesg.txt, data_tx_status.txt, dp_tx_status.txt, cfg80211_status.txt, h2d_status.txt,
dp_txq_table.txt, dp_mac_ext.txt, rx_attrib.txt, smac_gate.txt, hcc_status.txt, rd_*.txt,
client-kernel.log, identity.txt) and `a33-early/` (boot snapshots), and
`build/uart-logs/20261206T061913Z-uart-fire-lineA.log`.

Key commands (host-only, read-only):

```sh
cd build/linux-kbuild/waves/round298-a48
nl -ba a28/client-kernel.log | sed -n '1,35p'          # client assoc -> timeout -> deauth
grep -n -E 'Setting authentication timeout|Authentication with .* timed out|CTRL-EVENT-DISCONNECTED' supplicant.log
grep -n -E 'EAPOL-Key msg1/4 TX COMPLETED|re-assoc|recover:|DEAUTH' a28/dmesg.txt
grep -n -E 'ap_mlme: AUTH|ASSOC req|ASSOCIATED|user_add|band_ctx|tx_kick_switch|EAPOL-Key msg1/4|recover:|DEAUTH' build/uart-logs/20261206T061913Z-uart-fire-lineA.log
sed -n '96,101p;236,251p' box-out.log                    # A38 samples + post-run decider/rows
# vendor tx_ba_info record decode (read-only, module not stripped)
TC=build/linux-kbuild/toolchain/bin
$TC/arm-none-linux-gnueabihf-objdump -d --start-address=0x37ce8 --stop-address=0x37d18 /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
$TC/arm-none-linux-gnueabihf-objdump -d --start-address=0x1c470 --stop-address=0x1c850 /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
```

Regeneration of the two new reads for the A50 evidence pack: the A50 wrapper (section 7.3) writes
`$W/a50/{host-env.txt,mon0-2437.log,mon0-2437.pcap,wlan0-all.log,wlan0-all.pcap,client-link-1hz.log,box-window.txt,control-dp-tx-frame4.txt,dmesg-full.txt}`;
the A50p read-only patch (section 8) extends `dp_tx_status`/`data_tx_status` with the full txba
scan, the last-MPDU header and the rate-input witness.

---

## Appendix A - `tools/a50-sniff.py` (host-only, dependency-free AF_PACKET sniffer; staging artifact for A50)

```python
#!/usr/bin/env python3
# A50 capture witness. No dependencies. Writes pcap + decoded log.
# usage: a50-sniff.py --if mon0 --mode radiotap --client 14:ac:60:46:83:9d --secs 120 --pcap out.pcap --log out.log
#        a50-sniff.py --if wlan0 --mode ethernet --all --secs 120 --pcap out.pcap --log out.log
import argparse, socket, struct, time

DLT_EN10MB, DLT_RT = 1, 127
SNAP = bytes([0xaa, 0xaa, 0x03, 0x00, 0x00, 0x00])

def mac(b):
    return ':'.join('%02x' % x for x in b)

def eapol_msg(key_info):
    ack = (key_info >> 7) & 1
    mic = (key_info >> 8) & 1
    inst = (key_info >> 6) & 1
    sec = (key_info >> 9) & 1
    if ack and not mic and not inst and not sec: return 1
    if not ack and mic and not sec: return 2
    if ack and mic and inst and sec: return 3
    if not ack and mic and sec: return 4
    return 0

def rt_len(b):
    if len(b) < 4: return None
    n = struct.unpack_from('<H', b, 2)[0]
    return n if 8 <= n <= len(b) else None

def rt_rate(b):
    # best effort: Flags / Rate / MCS when present
    if len(b) < 8: return ('?', '?', '?')
    present = struct.unpack_from('<I', b, 4)[0]
    off = 8; rate = '?'; flags = '?'; mcs = '?'
    for bit in range(32):
        if not (present & (1 << bit)): break
        if bit == 0: off += 8
        elif bit == 1: flags = b[off]; off += 1
        elif bit == 2: rate = '%.1f' % (b[off] * 0.5); off += 1
        elif bit == 3: off += 4
        elif bit == 4: off += 2
        elif bit == 5: off += 1
        elif bit == 6: off += 1
        elif bit == 7: off += 2
        elif bit == 8: off += 2
        elif bit == 9: off += 2
        elif bit == 10: off += 1
        elif bit == 11: off += 1
        elif bit == 12: off += 1
        elif bit == 13: off += 1
        elif bit == 14: off += 2
        elif bit == 19: mcs = b[off]; off += 3
        else: break
    return (rate, flags, mcs)

def pcap_open(path, dlt):
    f = open(path, 'wb')
    f.write(struct.pack('<IHHiIII', 0xa1b2c3d4, 2, 4, 0, 0, 65535, dlt))
    return f

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--if', required=True)
    ap.add_argument('--mode', choices=['radiotap', 'ethernet'], required=True)
    ap.add_argument('--client', default='')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--secs', type=int, default=120)
    ap.add_argument('--pcap', required=True)
    ap.add_argument('--log', required=True)
    a = ap.parse_args()
    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3))
    s.bind((a.if, 0))
    s.settimeout(1.0)
    pf = pcap_open(a.pcap, DLT_RT if a.mode == 'radiotap' else DLT_EN10MB)
    lf = open(a.log, 'w')
    n = {'pkt': 0, 'beacon': 0, 'data': 0, 'eapol': 0}
    t0 = time.time()
    while time.time() - t0 < a.secs:
        try:
            frame, addr = s.recvfrom(65535)
        except socket.timeout:
            continue
        now = time.time(); n['pkt'] += 1
        pf.write(struct.pack('<IIII', int(now), 0, len(frame), len(frame)))
        pf.write(frame)
        tag = ''
        if a.mode == 'radiotap':
            rl = rt_len(frame)
            if rl is None: continue
            rate, flags, mcs = rt_rate(frame[:rl])
            off = rl
            if len(frame) < off + 24: continue
            fc = struct.unpack_from('<H', frame, off)[0]
            ftype = (fc >> 2) & 3; subtype = (fc >> 4) & 0xf
            a1 = frame[off+4:off+10]; a2 = frame[off+10:off+16]; a3 = frame[off+16:off+22]
            seq = struct.unpack_from('<H', frame, off+22)[0] >> 4
            retry = (fc >> 11) & 1
            if ftype == 0 and subtype == 8:
                n['beacon'] += 1
                continue
            if ftype == 2 and (a.client == '' or mac(a1) == a.client or mac(a2) == a.client or a.all):
                n['data'] += 1
                hlen = 26 if (subtype & 8) else 24
                ethtype = None; msg = None
                p = off + hlen
                if len(frame) >= p + 8 and frame[p:p+6] == SNAP:
                    ethtype = struct.unpack_from('>H', frame, p+6)[0]
                    if ethtype == 0x888e and len(frame) >= p + 12:
                        ki = struct.unpack_from('>H', frame, p+8+5)[0]
                        msg = eapol_msg(ki)
                tag = ' DATA fc=0x%04x a1=%s a2=%s a3=%s seq=%u retry=%u rt_rate=%s%s%s eth=0x%04x eapol_msg=%s' % (
                    fc, mac(a1), mac(a2), mac(a3), seq, retry, rate,
                    (' mcs=%u' % mcs) if mcs != '?' else '',
                    (' flags=0x%02x' % flags) if flags != '?' else '',
                    ethtype if ethtype is not None else 0, msg)
                if ethtype == 0x888e:
                    n['eapol'] += 1
        else:
            if len(frame) < 14: continue
            ethtype = struct.unpack_from('>H', frame, 12)[0]
            if ethtype == 0x888e or a.all:
                tag = ' ETH %s -> %s eth=0x%04x len=%u%s' % (mac(frame[6:12]), mac(frame[0:6]), ethtype, len(frame),
                    ' EAPOL' if ethtype == 0x888e else '')
                if ethtype == 0x888e:
                    n['eapol'] += 1
        if tag:
            lf.write('%.6f%s%s' % (now, tag, chr(10)))
            lf.flush()
    lf.write('# a50-sniff summary: pkt=%d beacon=%d data=%d eapol=%d secs=%d%s' % (n['pkt'], n['beacon'], n['data'], n['eapol'], a.secs, chr(10)))
    lf.close(); pf.close()

if __name__ == '__main__':
    main()
```

Note: the script logs every data frame touching the client MAC (plus a beacon counter) on mon0 and
every frame (or only 0x888e with `--all` off) on wlan0; the pcap is for forensic re-analysis with
Wireshark on another machine. The radiotap field walk is best-effort (mt76 fills Flags/Rate/MCS);
the frame hex and EAPOL key-info are the decisive fields for the A/B/C/D classification.

---

## Appendix B - the two conditional A51 frame shapes (staging detail; A48 section 2 has the full decode)

```
44-byte g0 id2 carrier (same as A49):
  hdr[0]=0 group 0 | hdr[1]=0x01 alloc nibble | hdr[2]=0 | hdr[3]=vap 0
  hdr[4..5]=44 | hdr[6..7]=2 | hdr[8..9]=0 | hdr[10..11]=0x5A5A
  prefix[0..7]=0 | prefix[8..9]=0x0101 | prefix[10..11]=16
  body[0..1]=0x0322 | body[2]=0 (set) | body[0xC]=class 0 | body[0xE..0x11]=rate word (mode)
  body[0x12..0x13]=word | pad[4]=0xFF
  (0x0323 identical envelope, flag=2 semantics)
```
Refusal of the family (H2D_EALG) or an unexpected block+0xAA value is a STOP (A49/A50 STOP set).
