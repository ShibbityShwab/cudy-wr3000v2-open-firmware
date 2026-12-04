# A29 - The ASSOCIATION-RESPONSE wall: why the client SME logs "Association timed out" although the AP posted 3 assoc responses - client-side evidence, frame decode, TX-path analysis, ranked hypotheses, fix + fire plan

**Lane:** wifi-emission-control, Phase-8 decoder (TrackA). **Decoder:** decoder11. **Date:** 2026-12-04 (host clock, Asia/Bangkok). **Scope:** HOST-ONLY, READ-ONLY static RE of the saved capture + the driver tree + the pinned firmware + the repo's vendor-module disassembly. **No device, no SSH, no fire, no UART, no commit.** Edits in this session: this file only. The driver tree (/home/shibbityshwab/stockparity/tree), the pinned firmware, the fire scripts and every other repo file are untouched.

**Grade convention.** **[V]** re-derived this session from a named artifact/CLI (file + line/address quoted). **[V-lead]** a measured datum supplied by the session Lead whose artifact is not in the repo. **[V*]** a committed lane/bench datum cited, not re-derived here. **[I]** inference from [V] facts. **[U]** unknown / needs a device read.

**Pins (re-used, not re-derived):** F1b fired image sha256 bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4; running module sha256 6d0e9001ee38328c11a78cf3f9a9ecc1b78c024b7dee7bb17fca09415dcef901 (564,392 B, 95 params; A28 identity.txt [V]); effective params in the A28 run: mgmt_ctl_parity=1 keepalive_ms=1000 keepalive_shape=0 [V]. Firmware CAs = file offset + 0x40000, firmware is Thumb-2 (objdump -M force-thumb); the vendor module reference is opensource/docs/incoming/wifi-shim-port/raw/hi5622v100_wifi.dis (ARM, symbolised) [V]. Capture: build/linux-kbuild/waves/round287-a28/ (a28/dmesg.txt 790 lines, a28/cfg80211_status.txt, a28/smac_gate.txt, a28/rx_attrib.txt, a28/identity.txt, supplicant.log 133 KB, client.log, box-out.log, fire.log) [V].

**Read first (not repeated):** A27 (auth-response TX decode: the g0-id6 carrier, the CA 0x60860 fallback, the 0x01F3 status event, the ctl[4] regression) and A28 (the mgmt_ctl_parity parameter and the A28 fire line/gates). This report assumes their decoded facts and only re-derives what the assoc-response question needs.

---

## 0. Verdict (read this first)

### 0.1 Why the client SME times out on the association response (four sentences)

**The client never received an association response inside the window in which mac80211 is willing to accept one.** The client kernel log (the client is the bench host itself, so its journalctl was recoverable this session - the decisive new evidence class) shows the whole association attempt: three assoc requests at 50.245943 / 50.364732 / 50.469723 s host time, and "association with 02:00:68:69:35:01 timed out" at 50.581845 s - a **335.9 ms** window - with **no "RX AssocResp" line anywhere** (only the auth response, hexdumped, was processed). The AP's first assoc response was posted at box-uptime 49.073280 s, which clock-correlates to **~0.77-0.85 s after the client's first assoc request and ~0.43-0.49 s after the client's final timeout** (alignment in sec. 3); the second and third responses are 1.7 s and 3.4 s later. Two further defects would still bite after the racing is fixed: A28's mgmt_ctl_parity=1 is **not** the vendor control-block parity for AP responses (the vendor's assoc-response sender leaves ctl[4]/ctl[5]=0, i.e. the CA 0x60860 fallback; parity=1 routes the assoc subtype 1 to the class-1 direct-TX-descriptor body at CA 0x604E8, which reads frame bytes as a 32-byte TX descriptor) and the built association response carries **no RSNE** (hap_ie_keep() has no case for EID 48) although 802.11 requires the RSNE in a (Re)Association Response from an RSN AP.

### 0.2 What this changes, and what it does not

* It **corrects the premise** of the wall description: the 0x01F3 "TX completion" events are **not per-frame ACK/TX proofs** (12 events in the whole run while the same 1,000 ms keepalive posted 127 auth-shaped g0-id6 frames; emitter gated on a firmware CB bit; body layout still [U]). The assoc posts did not "TX-complete" in any attributable sense; that phrasing must not be repeated as fact.
* It **adds a client-side truth stream to the campaign's evidence pack**: the client's kernel log is available on this bench (the client is the host, wlan0 mt7921e, MAC 14:ac:60:46:83:9d) and it pins the association window at ~336 ms. That is now a **capture requirement**, not an optional extra.
* It **re-ranks the wall**: the dominant, sufficient cause of the observed timeout is **latency** (response arrives after the client has already torn the association down), not frame bytes. The A28 parity mis-route and the missing RSNE are real defects that must be fixed in the same fire because they would block the *next* attempt, but they do not explain the observed ASSOC_TIMED_OUT on their own.
* It **does not** claim the assoc response is spec-clean or that it was put on air correctly: the frame bytes were never captured (the box logs length/IE-count only), the parity mis-route can drop or mangle the frame host-invisibly, and the firmware-side SMAC response window was left BUSY at the post-window read (+0x115=1, +0x40=0; [U] for the assoc moment).

### 0.3 Minimal fix (one fire, one line)

Run the next entry-witness F1b fire with the A28 PASS line changed to **MGMT_CTL_PARITY=0 FRAME_GAP_MS=20** (rung-only, no rebuild: this restores the vendor AP-response CB and cuts the per-post gap), **plus one small driver patch** that (a) posts the association response *first* in hap_handle_assoc(), (b) adds EID 48 (RSN) to the assoc-response IE keep list, (c) passes the station user id (AID) in the TX control instead of 0x0fff, and (d) moves the cfg80211 station notify before the wire posts so hostapd is ready for EAPOL. Add the client-kernel-log capture to the wrapper. **PASS = the client kernel logs "RX AssocResp from 02:00:68:69:35:01 (capab=... status=0 aid=1)" followed by "associated" and the supplicant starts the WPA 4-way; FAIL = unchanged ASSOC_TIMED_OUT; INVALID = the standard A28 gates or the new client-log/effective-param gates.**

---

## 1. The client-side evidence (new this session; the decode's decisive class)

### 1.1 The client is the bench host, so its kernel log is recoverable [V]

/sys/class/net/wlan0/device/driver -> mt7921e; ip -br link -> wlan0 14:ac:60:46:83:9d (the MAC the AP's MLME logs as the associating STA). The A28 wrapper started wpa_supplicant -dd -i wlan0 on this host (build/assoc-final-fire-lineA.sh:259-271), so the client kernel's mac80211 messages are still in the host journal and were read with microseconds precision:

    journalctl -o short-precise -k --since '2026-12-04 15:57:48' --until '2026-12-04 16:01:30'

No other artifact in the wave dir carries this stream (supplicant.log and client.log only). The fire plan (sec. 7.5) makes saving it mandatory.

### 1.2 The exact client timeline [V]

| host time (s) | client kernel event | note |
| --- | --- | --- |
| 15:57:49.985814 | wlan0: authenticate with 02:00:68:69:35:01 (local address=14:ac:60:46:83:9d) | first connect |
| 15:57:50.000781 | send auth to 02:00:68:69:35:01 (try 1/3) | |
| 15:57:50.110747 | send auth ... (try 2/3) | +110 ms |
| 15:57:50.213976 | send auth ... (try 3/3) | +103 ms |
| 15:57:50.245832 | wlan0: authenticated | auth response processed; timing fits response #2 [I] - see 3.2 |
| **15:57:50.245943** | wlan0: associate with 02:00:68:69:35:01 (try 1/3) | **window start** |
| 15:57:50.364732 | associate ... (try 2/3) | +118.8 ms |
| 15:57:50.469723 | associate ... (try 3/3) | +104.9 ms |
| **15:57:50.581845** | wlan0: association with 02:00:68:69:35:01 timed out | **window end: 335.902 ms after try 1** |
| - | **no RX AssocResp line, ever** | the frame was never processed by mac80211 |

The supplicant's own "Radio work 'sme-connect' done in 0.670326 seconds" (supplicant.log:459) covers the same combined auth+assoc attempt; the kernel timestamps are the precise form.

### 1.3 Supplicant evidence [V]

* SME: Association Request IEs - hexdump(len=71): 30 14 01 00 00 0f ac 04 01 00 00 0f ac 04 01 00 00 0f ac 02 0c 00 7f 0a 04 00 0a 02 01 40 00 40 00 01 46 05 70 00 00 00 00 3b 1c 54 51 53 54 73 74 75 76 77 78 79 7a 7b 7c 7d 7e 7f 80 81 83 84 85 86 00 82 80 87 85 (supplicant.log:429) - RSN(48), Extended Capabilities(127), RM Enabled Capabilities(70), Supported Operating Classes(59). The kernel adds the rates/ext-rates/HT-capability IEs on air (supplicant.log:446-449 shows the htcaps the client passes to nl80211).
* "WPA: set AP RSN IE - hexdump(len=22): 30 14 01 00 00 0f ac 04 01 00 00 0f ac 04 01 00 00 0f ac 02 0c 00" (supplicant.log:376) - the client read this RSNE from the AP's beacon; it is byte-identical to the client's own RSNE at :389. **There is no RSN mismatch to blame.**
* "nl80211: Association request sent successfully" (:450) then only "nl80211: MLME event 38; timeout" (:456), "wlan0: Event ASSOC_TIMED_OUT (14)" (:457) - **no association-response event with IEs, no Associated with, no EAPOL.**
* The client's scan result for the AP (supplicant.log:355): 02:00:68:69:35:01 ssid='cudy-ap-test' wpa_ie_len=0 rsn_ie_len=20 caps=0x1431 level=-32 freq=2437 - on-channel (ch 6/2437), RSN present in the beacon, -32 dBm.

### 1.4 What the client did after the failure [V], and the one comparison that proves the PASS line [V]

After ASSOC_TIMED_OUT the client ignored the BSSID for 10 s and its next three connect attempts died **at authentication** - "authenticate with ..." at 15:57:53.537794 then "authentication with ... timed out" only 93 ms later, likewise at 15:57:56.99 and 15:58:00.06; the AP MLME logged **no AUTH after box-uptime 48.707408**, i.e. those retries never reached our MLME at all. That is a separate (post-failure client-state / mgmt-RX) issue, not the assoc-response wall, but it matters operationally: the fire gets **one real association burst** per connect - the fix has to win that burst, not a later retry.

The same kernel journal shows what a successful association looks like on this client (its later reconnect to the phone at 16:00:13): "wlan0: RX AssocResp from 6e:05:c3:50:85:7b (capab=0x1531 status=0 aid=1)" then "wlan0: associated". That exact line pair is the A29 PASS witness.

---

## 2. The box-side evidence (round287-a28) [V]

### 2.1 The assoc posts and the STA state

| box time (s) | event (a28/dmesg.txt line) |
| --- | --- |
| 47.996077 | PROBE 54:f1:5f:73:bf:74 -> probe response 142 B posted (TX 5) - the TX prime |
| 48.073319 / 48.188343 / 48.686613 | frame post 'ap_mlme_auth_rsp': g0 id6 total 90 B (auth responses 1/2/3); AUTH logs 48.094130/48.209159/48.707408 |
| 48.827715 | frame post 'ap_mlme_user_add': g0 id7 total 180 B (SR0 slot 16) |
| 48.998239 | frame post 'ap_mlme_asoc_syn': g0 id1 total 32 B (state 1, slot 17) |
| **49.073280** | frame post 'ap_mlme_assoc_rsp': g0 id6 total 196 B (SR0 slot 18; 196 = 12 HCC + 48 ctl + 136 frame = 24 hdr + 6 fixed + 106 IE bytes) |
| 49.143354 | first 0x01F3 event after the assoc post (see 2.3) |
| 49.202901 / 49.302331 | ap_mlme_asoc_syn (state 3, then a second state-1 for the retransmitted request) |
| 49.223717 | ap_mlme: STA 14:ac:60:46:83:9d ASSOCIATED (AID 1, 106 IE bytes, new admission) (rx auth/assoc 3/1) |
| 50.014040 | 2nd ap_mlme_assoc_rsp 196 B (slot 22); ASSOCIATED (re-assoc, 3/2) at 50.964260 |
| 51.623286 | 3rd ap_mlme_assoc_rsp 196 B (slot 30); ASSOCIATED (re-assoc, 3/3) at 51.768832 |

The AP received **three** association requests (rx auth/assoc 3/1, 3/2, 3/3 in the ASSOCIATED lines) - exactly mac80211's three retries - and answered all three. **There is no "ASSOC request received" dmesg line** (unlike the AUTH/PROBE handlers, hap_handle_assoc() only logs the ASSOCIATED summary), so the assoc RX arrival times had to be recovered from the g1-id13 D2H events (sec. 3.1); P2e adds the missing per-request timestamp. cfg80211_new_sta() ran once (first admission) and the sta_ops CHANGE_STATION lines (authorized=0 authenticated=0 associated=0) show the host flag mirror is not the client's state.

### 2.2 cfg80211_status: read the counters correctly [V]

build/linux-kbuild/waves/round287-a28/a28/cfg80211_status.txt:

    ap-mlme: ap_mlme=1 user_cfg=0 verbose=1 up=1 fsm=1 band=0 ch=6 bssid=02:00:68:69:35:01 ie_bytes=106
    ap-mlme wire: auth_rsp_tx=3 auth_refused=0 tx_refused=0; assoc_rsp_tx=3 noauth=0 user_add=0 asoc_syn=0 user_cfg=0 host=1
    mgmt: ... tx_status_0x1f3=14 ...
    ap-mlme deliver-gates: gate=0 group=125 id=128 up=3 type=0 | last hdr0=0x04 hdr67=4 avail=10 type=0

user_add=0 and asoc_syn=0 are **failure** counters, not post counters - the source increments hap.assoc_user_add / hap.assoc_asoc_syn only when the corresponding hi5622_frame_post() fails (hi5622_ap_mlme.c:756-758, 769-774). Zero means "no post was refused", consistent with the posts in 2.1. assoc_host=1 because cfg80211_new_sta() is only sent on the first admission (guarded by s->host_notified, :814-817). ie_bytes=106 is the assoc-response IE length, and 196-60-24-6=106 confirms the frame length arithmetic.

### 2.3 The 0x01F3 "TX completion" events do not prove assoc TX [V]

The run logged **12** "hi5622: mgmt TX completion event observed (D2H g1 id3 syn_id 0x01f3 ...)" lines (48.143720, 48.294320, 48.762804, 48.888426, 49.143354, 50.463413, 50.815209, 51.566986, 51.703343, 52.603521, 53.653386, 54.701816), while the same boot posted **127** keepalive frames through the same g0-id6 builder (keepalive_ms=1000 keepalive_shape=0; fire.log "KEEPALIVE POSTS: 128") plus 3 auth + 3 assoc + 2 probe + 5 asoc_syn + 1 user_add posts. The events are therefore **not one per post**, and the A27 decode already established (a) the emitter is the DMAC per-descriptor completion processor CA 0x91BB4, (b) it only emits when a firmware-written CB bit is set, and (c) the body/envelope split is [U]. The three events near the assoc posts (49.143, 50.463, 51.703) are the ones that could pair with them, but the keepalive cadence (1 s) and the 28-80 ms completion latency of keepalives make the pairing unprovable. **"TX-completed" is not established for the assoc responses; no cfg80211 ACK status was ever reported for them (the driver reports mgmt TX status from post consumption, hi5622_mgmt.c status line 577).**

### 2.4 The post-window SMAC response-window read [V]

a28/smac_gate.txt: entry0 +0x40=0x00000000 +0x44=0x00000000 +0x48=0x0201d1a8 +0x114=0x00 +0x115=0x01 +0x116=0x19; entry1 ... +0x115=0x01 ...; tx-q5: band+0xD78(head)=0x0015d780 band+0xD80(count)=0 band+0xE61(credit8/class5)=0x00. Per A27 sec. 3.6 the SMAC response builder waits (bounded, 4999 polls) for +0x115==0 and requires the staged descriptor +0x40!=0; at the end of the captured run the window byte is **BUSY=1** and no descriptor is staged, so a later handshake would take the silent error path CA 0x11CB72. **This is a post-window state, not measured at 49 s [U]** - but it is consistent with host-invisible drops and is a read that must be taken *during/just after* the client window in the next fire.

### 2.5 rx_attrib: entry witness + the user table that the class-1 body would search [V]

a28/rx_attrib.txt: band0 lastauth ... ts=0x00d2cb59 seq=0x0001 sa=14:ac:60:46:83:9d (entry witness: the client's auth reached the CPU0 auth block); authuser table cpu 0x171510: count=0x0092 stride=0x00000388 base=0x00126d18 | bitmap[0]=0x00000003 (bit set = id allocated) - user ids **0 and 1 are allocated** (id 1 is the AID-1 station the MLME created). The relevance is sec. 5.3: the class-1 body's user lookup could accidentally pass if the bytes it reads as a user id happen to be 0 or 1.

---

## 3. Clock correlation and the latency budget [V]

### 3.1 The alignment

The box logs uptime, the client logs host wall time. The D2H g1-id13 mgmt-RX events are the same frames the client transmitted, so pairing a client send/try timestamp with the corresponding id13 event gives the offset. Unambiguous pair (30-byte auth frames): a28/dmesg.txt id13 nodes at 48.044014 and 48.127926 (wire 90 = 60 + 30) vs client auth submissions 49.985814 / 50.110747 - the client's first two auth frames. For the assoc requests the id13 nodes are the three wire-234 (174-byte MGF) events at 48.248123 / 48.347657 / 48.432146; their ~100 ms spacing matches mac80211's assoc retry spacing, so they are the three assoc requests [I, strongly constrained by size + spacing].

| pair | client wall (s) | box uptime (s) | implied box boot (wall - uptime) |
| --- | --- | --- | --- |
| auth req 1 | 49.985814 | 48.044014 | 15:57:01.9418 |
| auth req 2 | 50.110747 | 48.127926 | 15:57:01.9828 |
| assoc req 1 | 50.245943 | 48.248123 | 15:57:01.9978 |
| assoc req 2 | 50.364732 | 48.347657 | 15:57:02.0171 |
| assoc req 3 | 50.469723 | 48.432146 | 15:57:02.0376 |

The spread (42 ms auth-only, 40 ms assoc-only) is the frame submission/air latency; the consensus offset is **box boot = 15:57:02.0 s host time, uncertainty +/-0.06 s**. The conclusion below is insensitive to a +/-0.15 s error.

### 3.2 The numbers

| quantity | box time (s) | host time (s) | delay from client's assoc req 1 |
| --- | --- | --- | --- |
| client assoc request 1 (try 1/3) | 48.246 | 15:57:50.245943 | 0 (window opens) |
| client assoc request 2 / 3 | 48.365 / 48.470 | .364732 / .469723 | +0.119 / +0.224 s |
| **client ASSOC_TIMED_OUT (window ends)** | **48.582** | **15:57:50.581845** | **+0.336 s** |
| AP frame post 'ap_mlme_assoc_rsp' #1 | **49.073** | ~15:57:51.073 | **+0.827 s** |
| first 0x01F3 event after #1 | 49.143 | ~15:57:51.143 | +0.897 s |
| AP assoc rsp #2 | 50.014 | ~15:57:52.014 | +1.768 s |
| AP assoc rsp #3 | 51.623 | ~15:57:53.623 | +3.377 s |

Cross-check on the authentication response: response #2 (post 48.188 = host ~50.19) is the one whose arrival brackets the client's authenticated at 50.245832; response #1 (48.073 = ~50.08) apparently did not reach mac80211 in time (the client still retried at 50.110747), and response #3 (48.686 = ~50.69) is after the transition [I]. That asymmetry (3 auth posts, 3 auth retries, but only the middle/last one processed) is the same fallback-leg timing behaviour that the assoc response loses outright.

With the alternate auth-only alignment (boot 15:57:01.94 s) the first response is +0.767 s after the request and +0.431 s after the client's timeout. Either way: **the first association response is submitted to the wire roughly half a second after the client has already given up, and the client's total association window (335.9 ms) is smaller than the AP's worst-case single frame-post gap chain.** Even a byte-perfect MPDU transmitted at 49.07-49.14 s could not be accepted.

### 3.3 Where the latency comes from (measured components)

The first assoc request's host-side processing chain:

* **RX/D2H delivery: prompt.** The id13 event for assoc req 1 is at 48.248123, ~0-25 ms after the client's submission (table 3.1).
* **MLME work-item start: the dominant term.** The handler's first post (ap_mlme_user_add) is at 48.827715 - **+579 ms** after the RX event. The work item had just been answering the third (redundant) auth request, whose response was posted at 48.686613. Between 48.47 and 48.72 the service side was also processing a burst of large D2H config-syn nodes (a28/dmesg.txt: 466-byte at 48.472, 174-byte at 48.497, 612-byte at 48.522/48.547/48.572/48.597 and more) - the mgmt-RX delivery and the work-item scheduling share the same transport/service path, and the flood delays the MLME handler.
* **Handler-internal post chain: 170 ms + 75 ms.** user_add 48.8277 -> asoc_syn 48.9982 (+170.5 ms, frame_gap_ms=100 plus wire-ready wait) -> assoc_rsp 49.0733 (+75.1 ms) -> asoc_syn(3) 49.2029 (+129.6 ms). Each hi5622_frame_post() enforces the 100 ms inter-frame gap (hi5622_frame_gap_ms) and waits for the previous coalesced announce to clear; the assoc response is the **third** post of its handler, behind the user record and the asoc-syn.
* **Other lanes interleave on the same wire.** Between the assoc handlers, cfg80211 key posts from hostapd (key_del at 49.616/50.035, key_add 50.973, key_default 51.098 - hostapd reacted to the driver's premature cfg80211_new_sta()) take 100 ms gap slots too, which is why the 2nd/3rd responses land 1.7 s / 3.4 s out.

So the latency is **structural and large**, not a measurement artefact: the response is queued behind firmware/service backlog and behind its own handler's earlier posts, on a wire with a 100 ms minimum gap shared by every lane.

---

## 4. The association-response frame decode

### 4.1 Construction path [V]

hap_handle_assoc() (hi5622_ap_mlme.c:697-822):

1. hap_parse_assoc_req() (logic.c:247-271) - 24-byte header + cap/listen + IEs; SA = addr2, BSSID = addr3.
2. auth-node gate (hap_auth_ok(req.sa), :721) - passed (the client's auth node exists).
3. AID 1 (hap_aid_alloc(), :356-381, HAP_AID_MIN).
4. hap_build_ap_ies() (:728-733) - assoc-response IE blob built from hap.beacon_ies (the AP's own beacon set, filtered by hap_ie_keep(), with the canonical rates pair prepended if the source had no rates IE; logic.c:362-483).
5. hap_build_assoc_rsp(frame, ..., req.sa, hap.bssid, hap.seq++, aid=1, HAP_STATUS_SUCCESS, hap_assoc_cap_info(hap.privacy, hap.band), ies, 106) (:777-780, logic.c:289-322).
6. hap_tx_mgmt() (:209-237) -> himg_build_hcc_mgmt_tx() (mgmt_logic.c:167-230) -> hi5622_frame_post() (frame_post.c:116-335).

### 4.2 Field-by-field table: built frame vs 802.11-2016 vs the client's request [V structure / I exact IE bytes]

The wire bytes of the built frame were **not captured** (no hexdump in the A28 artifacts), so the table is derived from the builder + the reported frame length (136 B) and IE length (106 B). Fields marked [V] are fixed by the builder and the dmesg length arithmetic; the IE *contents* are [I] (the beacon IE set is not in the artifacts).

| byte offset | field | built value | 802.11-2016 requirement (Association Response) | vs client's assoc request | grade |
| --- | --- | --- | --- | --- | --- |
| 0-1 | Frame Control | 10 00 (proto 0, type mgmt 0, subtype 1 = assoc rsp) | same | request subtype 0, response 1 - correct | [V] logic.c:306 |
| 2-3 | Duration | 0 in builder; firmware overwrites on air | filled by MAC | proven: the client received our auth frame with e2 00 despite the builder writing 0 (supplicant.log:424) | [V] |
| 4-9 | Addr1 = DA | 14 ac 60 46 83 9d | the requesting STA | = request SA | [V] logic.c:308 |
| 10-15 | Addr2 = SA | 02 00 68 69 35 01 (hap.bssid) | AP BSSID | = request addr3/BSSID | [V] logic.c:309 |
| 16-21 | Addr3 = BSSID | 02 00 68 69 35 01 | AP BSSID | = request BSSID | [V] logic.c:310 |
| 22-23 | Sequence Control | (hap.seq % 4096) << 4, fragmented 0 | valid 12-bit seq | independent per response | [V] logic.c:311 |
| 24-25 | Capability Information | 0x0431 = ESS(0x1) : Privacy(0x10) : Short Preamble(0x20) : Short Slot(0x400) | ESS + Privacy set; short-slot/short-preamble are 2.4 GHz bits; the beacon advertises 0x1431 (same plus RM) - an assoc response need not repeat RM | request cap not echoed (legal); client accepted the same ESS/Privacy on the beacon | [V] logic.c:273-282 |
| 26-27 | Status Code | 0x0000 (success) | 0 = success | - | [V] |
| 28-29 | AID | 0xC001 = bits15:14=1, AID=1 | AID bits 0-13, bits 14-15 = 1 (802.11-2016 9.4.1.8) | AID 1 is the first AID | [V] logic.c:284-287 |
| 30-... | Supported Rates (EID 1) | 8 rates 82 84 8b 96 0c 12 18 24 (1,2,5.5,11 basic; 6,9,12,18) | required | the client's on-air request also carries rates; the AP's set is legal and overlaps | [V code: hap_build_rates_ies]; [I] that this pair is present (the beacon source had a rates IE? length arithmetic: 106 B total includes it) |
| next | Extended Supported Rates (EID 50) | 30 48 60 6c (24,36,48,54) | required when >8 rates | legal | [V code] / [I] presence |
| rest | HT Capabilities (45), HT Operation (61), Extended Capabilities (127), Vendor (221), optional HE ext (255/35,36) | echoed from the AP's beacon set by hap_ie_keep() | HT caps allowed; HT op allowed | the client requested HT20 (htcaps 63 00 ... supplicant.log:446) and the AP echoes its own HT caps/op | [I] exact bytes; [V] the keep-list |
| **missing** | **RSNE (EID 48)** | **absent** | **required in (Re)Association Response from an RSN AP** (802.11-2016 12.3.2 / Table 9-33) | the client's request carries its RSNE; the AP's beacon carries 30 14 ... 0c 00 (rsn_ie_len=20) | **[V] hap_ie_keep() (logic.c:386-406) has no case for EID 48, so the beacon picker drops it and the stored hap.beacon_ies never contains it** |
| 106 total IE bytes | - | no SSID/DS/TIM (correctly filtered: not legal in assoc rsp) | - | - | [V code] |

The **length arithmetic is self-consistent**: 24 + 6 + 106 = 136 frame bytes; hi5622_frame_post() reports 196 = 136 + 48 ctl + 12 HCC header; ie_bytes=106 in the status line; the dmesg ASSOCIATED line prints 106 IE bytes. Whatever the IE contents are, the frame as built is a structurally valid 136-byte assoc response - its wire problem is not the header/body encoding.

### 4.3 The IE-set defects [V code; client effect [U]/[I]]

1. **RSNE missing** (above). This is a standards defect for a WPA2 AP and it makes the built response inconsistent with the AP's own beacon, which the client did parse (rsn_ie_len=20). Whether the client's mac80211/wpa_supplicant would reject it after delivery is [U] (the client never got a frame, so no experiment exists); 802.11 says it must be there, and the vendor's hmac_mgmt_encap_asoc_rsp_ap builds a full RSN-capable IE set (vendor-mlme GAPS.md:117: "the auth/assoc response IE sets are enumerable from hmac_mgmt_encap_asoc_rsp_ap").
2. **User id 0x0fff instead of the station user id.** hap_tx_mgmt() always passes p.user_id = 0 (:230) so ctl[9..10] = 0x0fff (mgmt_logic.c:224-225). The vendor's assoc-response sender writes the station's hmac user index into ctl[9..10] (sec. 5.4). This is vendor parity and matters more under the fallback queue leg (the drain does a per-user lookup via ctl[9] - A27 sec. 3.5).
3. **Capability information does not repeat the beacon's RM bit** (0x0431 vs 0x1431). Legal - the assoc response capability is the AP's configured capability for the STA, and RM/measurement capability is per-STA - but worth recording since the client logged caps=0x1431 from the beacon.
4. The assoc response does **not** echo the client's request IEs (the vendor builds its own IE set rather than echoing; both are legal). The client's RSNE and ext caps are therefore not echoed; the AP's own RSNE must be present instead - and is not (defect 1).

### 4.4 The vendor reference builder [V, on hi5622v100_wifi.dis]

For the "what should this frame be" question the repo's vendor module disassembly is authoritative:

* hmac_mgmt_encap_asoc_rsp_ap @0x9eef8: writes the 802.11 header (DA=STA at +4, BSSID from vap+0x18c at +10/+16), then capability via mac_set_cap_info_ap, status via mac_set_status_code_ie, AID via mac_set_aid_ie(user->aid?), then Supported Rates, Extended Supported Rates, **WMM Parameters IE**, **Timeout Interval IE**, and continues with the remaining AP IEs (RSN/HT/ext-cap region follows; the function is 0xa44 bytes).
* The sender at **0x4d10c** (the function that calls hmac_mgmt_encap_asoc_rsp_ap for the AP): memset_s(skb+24, 48, 0) (0x4d13c) zeroes the **whole 48-byte TX control block**; after the encap it writes ctl[0] = frame_len-24 (0x4d1d8), ctl[2] = 24 (0x4d1e0), and **ctl[9..10] = the station hmac user id** from [user+0xa84] (0x4d1d4); then it calls hmac_tx_mgmt_send_event (0x4d250).
* hmac_tx_mgmt_send_event @0x40384 tail-calls the same helper @0x3fe68 the hostapd hmac_wpas_mgmt_tx path uses: hcc_msg_alloc(frame_len+48), copy the (33-byte-populated) control block to msg+12, copy the 802.11 frame to **msg+60** - i.e. exactly the clean-room carrier layout. There is **no host-appended 32-byte TX descriptor**.

**Conclusion [V]:** the vendor's association response is sent through the same g0-id6 carrier with **ctl[4]=0, ctl[5]=0** and the station user id in ctl[9..10]. The A28 mgmt_ctl_parity=1 fill (ctl[4]=1, ctl[5]=subtype - the "Round 60 correction" carried in build/assoc-build-tree/hi5622_mgmt_logic.c) is **not** the vendor AP-response parity; it is the data-path CB convention. (The vendor module in wifi-shim-port/raw is an older 2.4.x artifact than the 2.5.24 module quoted elsewhere [V*]; the *pinned firmware's* handler decode in sec. 5 is what makes the routing consequence robust regardless of vendor version.)

### 4.5 Evidence gap: the frame bytes were never captured [V/U]

No artifact in round287-a28 contains an assoc-response hexdump (or a beacon/probe IE hexdump). The 106-byte IE blob is therefore reconstructed only by construction. This is a **capture gap to close in the A29 fire** (sec. 7.2 P2e): a verbose hexdump of the built assoc response (and of the client's assoc request as received) makes the next decode byte-exact.

---

## 5. The TX path: carrier, firmware routing, and why parity=1 is a new defect

### 5.1 Host chain and what a "post" means [V]

hap_tx_mgmt() (hi5622_ap_mlme.c:209-237) sets band 0 / vap 0 / dst 0 / cookie / user 0, builds the g0-id6 wire, and calls hi5622_frame_post(). The post path (frame_post.c:116-335) validates, waits for the previous coalesced announce and the 100 ms gap, writes the node into SR0, commits the producer, and then observes the mailbox out[0] clear within 200 polls of 5 ms. The dmesg "coalesced announce consumed after N polls" therefore proves **the firmware read the H2D announce**, not that a frame was queued, fetched, or transmitted. The three assoc responses were all posted successfully (196 B each; posted 48/4096, 52/4096, 60/4096).

### 5.2 The F1b g0-id6 handler routing (re-derived from the F1b bytes) [V]

objdump -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x601fc --stop-address=0x60900 build/fw-staged/FIRMWARE.F1b.bin (entry is the odd Thumb CA 0x601FD); the decompiler cross-check is a Ghidra forced function at 0x601FC on the same image.

| CA | instruction, effect |
| --- | --- |
| 0x602B0 | ldrb r3,[sl,#4] (ctl[4]); cmp #1; bne.w 0x60860 - **ctl[4]!=1 -> CA 0x60860 fallback** |
| 0x602BA | ctl[5] = class candidate; cmp #11 (auth) -> 0x602C6: cmp ctl[0],#2; bhi 0x60860 (auth response ctl[0]=6 -> fallback), else log 0x8b7 + drop |
| 0x602D4 | non-auth: cmp ctl[0],#31; bhi 0x60308, else log 0x8de/0x924 + drop (short frame) |
| 0x60308-0x6031A | r4 = wire+0x3c = frame start; r4 += ctl[2] + ctl[0] - 32 -> **a pointer to the last 32 bytes of the submitted payload** |
| 0x6031C-0x60330 | cmp class,#5; bhi 0x60860; tbh [pc,class]; table at 0x60326 = 0006 00e1 0227 029d 029d 0006 -> class 0 -> **0x60332**, class 1 -> **0x604E8**, class 2 -> **0x60774**, class 3/4 -> **0x60860**, class 5 -> **0x60332** |
| 0x60332 (class 0/5 direct) | reads u16[descriptor+2] (user id), u8[descriptor+7] (TID), u8[descriptor+9]; user lookup FUN 0x94728; logs 0x89/0x8d on miss; stages a per-TID TX descriptor and (for class 5) returns |
| 0x604E8 (class 1 direct) | the same 32-byte-descriptor path: u16[descriptor+2] user id, u8[descriptor+7] TID, u8[descriptor+9] flag; user lookup 0xD6A1E -> 0x94728; **on miss logs firmware OAM id 0x144 and frees the message (host-invisible)**; on hit it re-stamps ctl[0] from u16[descriptor+4] and calls the queue manager 0xBFE54 |
| 0x60860 (fallback) | forces ctl[7] high nibble = 5, does the auth-only user pre-sync, and calls the queue manager 0xBFE54 -> class-5 enqueue/drain -> submit wrapper 0x8528 -> CPU0 submit 0x52FB4 -> SMAC response builder 0x11C964 |

The submit wrapper checks ctl[0] + ctl[2] == frame_len; the CPU0 submit rejects ctl[0] > 0x91 (frame > 169 B) - our 136-B assoc response is inside the gate (and even a 158-B response with the RSNE added would be).

**What class 1 means:** the direct class dispatch is the **data-frame TX descriptor path**; the firmware expects the last 32 bytes of the payload to be the per-frame TX vector (user id at +2, TID at +7, length at +4, rate/seq fields). The clean-room mgmt builder never appends such a descriptor - the whole 136-byte payload is the 802.11 frame plus its IEs. So for our assoc response the class-1 body reads bytes 104..135 of the 802.11 frame (the IE blob's tail) as a descriptor: user id from frame[106..107], TID from frame[111]... Those bytes are IE payload (e.g. vendor/HT-op fields), not a user id. With the authuser table of 146 entries and ids 0/1 allocated (sec. 2.5), the lookup can only pass if the garbage u16 happens to be 0 or 1; if it does not (the likely case) the frame is **freed in the handler** with a firmware OAM log the host never sees. If it does pass, the body re-derives ctl[0] from u16[frame+108] and submits a frame with a garbage length to the queue - malformed on air. Either way the client's MAC never sees a valid assoc response (matches "no RX AssocResp").

**The auth response is unaffected by parity.** With ctl[4]=1, ctl[5]=0xB (auth), the handler's auth fast path requires ctl[0] <= 2 - ours is 6 - so it takes the same CA 0x60860 fallback (bhi 0x60860 at 0x602C8). That is exactly why the A28 run delivered the auth response but not the assoc response: **the A28 PASS is real, and it sits on the fallback leg; the assoc response, with the same parity=1, is routed to a class body that was never designed to carry a mgmt frame.** The probe response (subtype 5) takes the class-5 direct path under parity=1 and is exposed to the same descriptor mismatch - i.e. the A28 parity setting plausibly also broke the AP's own probe responses; that must be gated in the next fire (a probe-response post alone is not proof of delivery).

### 5.3 The 0x01F3 completion event [V]

hi5622_mgmt_cfg_syn() (hi5622_mgmt.c:367-400) counts D2H g1 id3 payload u16[+8]==0x01F3 and prints the "counted only, cfg80211 status stays on the post consumption" line; the status line exposes tx_status_0x1f3=14 (hi5622_mgmt.c:577-583). A27 decoded the firmware emitter (CA 0x91BB4/0x91CCE): it is the DMAC per-descriptor completion processor and it only emits when a firmware-written CB bit is set; the body layout is [U]. There is no host-side mapping from an event to a frame or to ACK/no-ACK. The A28 run's 12 events vs 127 keepalive posts make the metric a counter of *some* mgmt TX completions, not a per-post ACK. It neither proves the assoc responses were transmitted nor that they were not.

---

## 6. Why the client SME times out - ranked hypotheses

### H1 (rank 1, [V]) - the association response misses the client's ~336 ms association window

The client kernel log pins the window (335.902 ms from try 1 to ASSOC_TIMED_OUT) and the box/client clock correlation puts the first assoc-response submission at **+0.77-0.85 s after try 1** and **+0.43-0.49 s after the final timeout** (sec. 3). The response is not merely late for one retry - it is late for the whole 3-try sequence. **This alone is sufficient to produce SME: Association timed out with zero client-side log of the response**, which is exactly what the client shows. The latency sources are measured: ~0.58 s of MLME-work-item backlog behind the redundant third auth response and the D2H config-syn flood, then ~0.25 s of 100 ms-gated frame posts before the response. **Refutation would require the client to have had a valid assoc response inside its window; it did not (no RX AssocResp line at any time).**

### H2 (rank 2, [V code] + [I] consequence) - A28 mgmt_ctl_parity=1 routes the assoc response to the class-1 data-descriptor body

ctl[4]=1/ctl[5]=1 makes the pinned handler take the class-1 direct path (CA 0x604E8), which expects a 32-byte TX descriptor appended to the payload; the driver sends a plain 802.11 frame, so the body either frees the frame (user lookup miss, OAM 0x144) or submits it with a garbage length. The vendor's assoc-response sender zeroes ctl[4]/ctl[5] and uses the fallback. This is a **real, sufficient second cause** for the response never reaching the air; it is not needed to explain the observed timeout (H1 already does) but it *must* be fixed or the next fire will fail again even with perfect timing. Note it also predicts the A28 probes were mis-routed (class 5), so "probe posts/completions present" is not evidence against it.

### H3 (rank 3, [V code] / [U] client effect) - the association response has no RSNE and a 0x0fff user id

hap_ie_keep() drops EID 48, so the built response violates the 802.11 requirement for an RSN AP and disagrees with the AP's own beacon (the client parsed rsn_ie_len=20). The TX control also carries the invalid-user 0x0fff even though the station user exists (AID 1). These defects would not prevent the *frame* from being received, but they are the most likely next failure (wpa_supplicant 4-way or AP-side user/rate lookup) once H1/H2 are fixed. Grade the client effect **[U]**: no experiment exists because the client never received a frame.

### H4 (rank 4, [U]) - the firmware SMAC response handshake window was dirty

The post-window smac_gate read (sec. 2.4) shows +0x115=1 (window BUSY) and +0x40=0 (nothing staged) with the class-5 queue empty; if that state held at 49 s, the SMAC builder's silent CA 0x11CB72 path would drop frames. [U] because no in-window read exists; the A29 fire must take the read right after the client phase and before any teardown (and the A27 P3 rows are exactly for this).

### H5 (refuted [V]) - wrong DA/BSSID/sequence/status/AID/capability

All decoded fields are spec-correct (sec. 4.2); the DA/BSSID match the client's request; the client's own successful auth (same carrier/builder/address logic) proves the header path. Not the cause.

### H6 (refuted [V]) - RSN IE mismatch between beacon and client

The client's "set AP RSN IE" hexdump equals the client's own RSNE byte-for-byte (supplicant.log:376 vs :389); the AP's RSNE was correctly read from the beacon. Not the cause.

### H7 (refuted [V]) - the client was on the wrong channel or in the wrong state

The client was on 2437 MHz, in ASSOCIATING, and received the auth response on the same channel seconds earlier (client kernel log). Not the cause.

### H8 (refuted [V]) - "the response was posted and TX-completed, so the client must have received a malformed frame"

The post proves announce consumption; the 0x01F3 events are not per-frame and cannot be paired (sec. 2.3/5.3). The strongest statement the artifacts support is "the frame was posted; whether it was ever fetched/transmitted is [U]". This is why the fix must be validated client-side.

### H9 (kept [U]) - post-failure client state

The client's three later authentication attempts (15:57:53/56/58) never reached the AP MLME (no AUTH after 48.707), while its probes did (PROBE 14:ac: at 51.868/52.070). This is a separate post-timeout client/MLME-RX stall, not the assoc-response wall, but it means the fire gets one association burst per connect and the client log capture must cover the whole window.

---

## 7. The recommended minimal fix (compound; one fire)

### 7.1 P1 - rung parameters, no rebuild (immediate, vendor-correct CB)

Change the A28 PASS line to:

    W=<fresh wave dir> FW_ARG=FIRMWARE.F1b.bin MGMT_CTL_PARITY=0 KEEPALIVE_MS=1000 KEEPALIVE_SHAPE=0 \
    FRAME_GAP_MS=20 CLIENT=1 CLIENT_EARLY=1 AP_MLME=1 MGMT_FILTER=1 ALLOW_FRAMES=4096 D2H_KICK_S=2 \
    STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0 PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 EMISSION=1 \
    bash build/assoc-final-fire-lineA.sh

* MGMT_CTL_PARITY=0: restores the vendor AP-response CB (ctl[4]=ctl[5]=0 -> CA 0x60860 fallback for auth, assoc and probe responses). Auth routing is byte-for-byte unchanged by this parameter (the auth fast path lands on the same fallback either way - sec. 5.2), so the A28 auth PASS is preserved; it only removes the class-1/class-5 mis-route. MGMT_CTL_PARITY is a wrapper env (build/assoc-final-fire-lineA.sh:72, default 0) and the module parameter is per-load; **no rebuild and no new driver bytes**.
* FRAME_GAP_MS=20 (wrapper env, :42; module param frame_gap_ms, hi5622_frame_post.c:46-49): cuts the per-post gap by 80 ms. In the measured chain the assoc response sits behind 2 posts (+245 ms); at gap 20 the whole handler's post chain saves ~160+ ms. The post path still waits for the announce to clear, so the wire gate is not bypassed; a refusal would be logged as "frame post ... REFUSED" and counted, so the fire can detect it.
* Keep KEEPALIVE_MS=1000 (A28's auth lever), CLIENT_EARLY=1, D2H_KICK_S=2.

### 7.2 P2 - driver patch (small, tracked; needed because P1 alone leaves the latency too high)

File/function/lines are the current tree (/home/shibbityshwab/stockparity/tree); before/after intent per item.

**P2a - post the assoc response first (the single biggest handler-internal win).**
hi5622_ap_mlme.c, hap_handle_assoc() (currently :754-804). Before: post user_add (g0 id7) -> post asoc_syn(state 1) -> build+post assoc_rsp -> post asoc_syn(state 3). After: build the assoc response immediately after the AID/IE/build steps and **post it first**, then post user_add, asoc_syn(1), asoc_syn(3). Intent: remove the two 100 ms-gated posts (and their wire-ready waits) from in front of the response; the frame that the client is racing for is the first thing on the wire. The response is still built on the same carrier with the same u16/user fields; the A28 auth response proves a mgmt response does not need a pre-existing firmware user record to be delivered. Keep the s->associated = true and counters after the post.

**P2b - carry the RSNE (802.11 correctness).**
hi5622_ap_mlme_logic.h: add #define HAP_IE_RSN 48u next to HAP_IE_DS (line 160). hi5622_ap_mlme_logic.c, hap_ie_keep() (:386-406): add case HAP_IE_RSN: to the keep list. Effect: the AP's RSNE (22 B from the beacon IE set) is echoed and the frame grows 136 -> 158 B (still inside the CPU0 ctl[0] <= 0x91 gate: 134 <= 145). The picker preserves source order, so the IE order stays rates -> ext rates -> RSN -> HT caps/op -> ext caps -> vendor.

**P2c - send the station user id in the TX control (vendor parity).**
hi5622_mgmt_logic.h struct himg_tx_params (already has user_id, :218): no struct change needed. hi5622_ap_mlme.c hap_tx_mgmt() (:209-237): add a u16 user_id argument (0 = none) and pass it to p.user_id; hap_handle_assoc() passes the AID for the assoc response. The vendor sender uses the station's hmac user index (dis 0x4d1d4); with the queue-leg drain doing a per-user lookup via ctl[9] (A27 sec. 3.5) this is the vendor-parity form. Risk: if the firmware's user table indexes differ from the AID, the drain lookup could miss - keep it behind a **new uint module param ap_mlme_tx_userid default 0** (0 = keep 0x0fff, 1 = AID) so the fire can A/B it; this adds one param (build gate EXPECT_PARAMS 95 -> 96, as A28 did 94 -> 95).

**P2d - hostapd station notify before the wire posts.**
hap_handle_assoc() (:814-817): move hap_host_station_add() (and s->host_notified) to immediately after the response is built and before any post, so hostapd/cfg80211 knows the station and can accept the client's EAPOL the instant the assoc response lands. Host-side only; no wire change.

**P2e - capture instrumentation (verbose-only, no behavior change).**
hap_handle_assoc() entry: one dev_info with jiffies_to_msecs(jiffies) and the request length; after the build: dev_info(... "%*phN", min(len, 64), frame) hexdump of the assoc response (first 64 B) under hi5622_ap_mlme_verbose. Also record the response's post time and its what label. This closes the sec. 4.5 evidence gap and lets the next fire measure RX->post latency directly from one dmesg (no clock correlation needed).

**P2f (optional, only if the fire shows handler start latency still >150 ms) - dedicated high-priority workqueue.**
hap_mlme_lazy_init() (:163-173) creates e.g. hap.wq = alloc_workqueue("hi5622-apmlme", WQ_HIGHPRI|WQ_UNBOUND, 1) and INIT_WORK; hap_work scheduling at :1052 changes from schedule_work(&hap.work) to queue_work(hap.wq, &hap.work); teardown destroy_workqueue in hi5622_ap_mlme_remove(). Intent: remove the workqueue scheduling latency under the D2H flood. Keep it out of the first A29 patch if minimality matters - P2a+P1 should already show the effect, and the P2e timestamps will say whether it is needed.

### 7.3 Expected observables (what the fire should show if the fix is right)

* cfg80211_status: assoc_rsp_tx=3 (unchanged), user_add=0 asoc_syn=0 (no refusals); with P2e the dmesg shows assoc-req rx -> frame post 'ap_mlme_assoc_rsp' within ~100-200 ms of the client's assoc request (versus 827 ms in A28), and the first response before the first ASSOCIATED log.
* Client kernel log: "wlan0: RX AssocResp from 02:00:68:69:35:01 (capab=0x... status=0 aid=1)" then "wlan0: associated"; supplicant CTRL-EVENT-CONNECTED or the WPA 4-way begins (EAPOL logs / data-tx eapol msg1 counter). The box's data-tx: line is the next wall indicator (A28 showed stalled=1 ... posts=1 completed=0).
* Box: AP stays up=1, no last_err non-zero, no H2D refusals; tx_status_0x1f3 is supporting only (never the PASS criterion).
* With P2b the client's supplicant should log the assoc-response IE parse ("SME: Association response IEs", or the WPA RSN IE in Assoc Response line) - the presence of the RSNE in that hexdump is the direct [V] check of P2b.

### 7.4 Risks

1. **Reordering (P2a)** changes the vendor order (user_add before response). The response is still built identically and the A28 auth response proves a response can be transmitted with no firmware user context; the first fire's client log will show immediately whether the response is accepted. Risk: LOW-MEDIUM.
2. **RSNE addition (P2b)** grows the frame to 158 B - inside the 169-B CPU0 gate; if the firmware's class-5 queue/descriptor has an unexpected size limit the post will still succeed (the gate is the firmware's, host-invisible) but the client log would show no assoc response; the P2e hexdump records the bytes. Risk: LOW.
3. **FRAME_GAP_MS=20** could cause "frame post ... REFUSED" under wire pressure; refusals are logged/counted and the response would be missing from dmesg - visible, not silent. Fallback: 50. Risk: LOW.
4. **P2c (user id)** can mis-index the firmware user table if AID != user index; ship it default-off (ap_mlme_tx_userid=0) so the fire's first attempt is byte-minimal and the A/B is explicit. Risk: LOW (default off), MEDIUM if enabled.
5. **Workqueue change (P2f)** is timing-behavioral; keep it out unless the timestamps demand it. Risk: MEDIUM.
6. **Hostapd interleaving**: hostapd's key_add/key_default posts still compete for the gap-20 wire slots once our driver notifies the station (movable to before the posts by P2d, but hostapd's GTK install happens after cfg80211_new_sta anyway). The timing budget is tight; the P2e timestamps will show if hostapd slots land in the window.

### 7.5 Fire plan: one attended ENTRY-WITNESS F1b boot

Preconditions (fail-closed, in addition to the standard A28 gates): recovery card armed; F1b image identity read on the box (sha bac39a19...); the rebuilt module deployed with its new sha/size/param count pinned; the wrapper gates effective mgmt_ctl_parity=0, keepalive_ms=1000, frame_gap_ms=20, ap_mlme=1, ap_mlme_tx_userid=<chosen>; entry witness (rx_attrib band0 lastauth ts != 0) captured AFTER the client window.

**Capture pack (must be saved into the wave dir):** full dmesg (a28/dmesg.txt equivalent), cfg80211_status (full mgmt: line), smac_gate (entry0/1 +0x40/+0x44/+0x48/+0x114/+0x115/+0x116 and the tx-q5 row), tx-q5/credit read, rd_status/rd_dep/hcc_status/h2d_status/rx_attrib/identity, supplicant.log, client.log, and **the client kernel log**:

    journalctl -o short-precise -k --since "$CLIENT_START" --until "$(date '+%Y-%m-%d %H:%M:%S')" > "$W/client-kernel.log"

(the client is the host; the wrapper already runs the supplicant with sudo and can capture this at the end of the client phase; if the wrapper cannot be edited, the operator captures it manually after the rung - host-only, no device contact).

**PASS:** the client kernel log contains "RX AssocResp from 02:00:68:69:35:01" and "wlan0: associated" (and the supplicant proceeds to the WPA 4-way / CTRL-EVENT-CONNECTED); the AP remains AP-UP; the A28 client-past-auth primary is satisfied; all INVALID gates pass.

**PARTIAL:** the client is still past authentication (as in A28) but the assoc response is again late/missing; the dmesg P2e timestamps then split H1 (response still > window) from H2 (response posted in time but the client logs no RX) - if the response is posted <300 ms after the request and the client still never logs RX AssocResp, the residual is the class-1/air path (H2/H4) and the next step is the in-window smac_gate read + firmware-side route check.

**FAIL:** unchanged (ASSOC_TIMED_OUT, no RX AssocResp) with the INVALID gates passing and the response still posted > window -> the latency fix did not take (inspect FRAME_GAP_MS effective value, post refusals, workqueue backlog); do not fire again without changing the timing patch.

**INVALID:** the standard A28 INVALID set (AP_START != OK, golden handshake mismatch, page_lost, H2D lane closed/refusal, F1b/box sha mismatch, no entry witness, client off-channel/no auth frame) **plus**: missing client-kernel-log capture; effective mgmt_ctl_parity/frame_gap_ms/ap_mlme_tx_userid not as gated; no assoc response post in the window; no RX AssocResp-capable client run (the supplicant must reach ASSOCIATING at least once).

**STOP:** any 0xFFFFFFFF firmware-RAM/reg read, PCIe AER/fatal, SError, heartbeat stop, panic -> capture, power-cycle, do not retry.

### 7.6 What the fire decides

| outcome | reading |
| --- | --- |
| client logs RX AssocResp in time, WPA begins | H1+H2+H3 fixed; the wall is down; next wall is the 4-way/data path |
| response posted in time but client never logs RX | H1 fixed; residual is H2 (class-1/air) or H4 (SMAC window) -> in-window smac_gate + P2e frame bytes decide |
| client logs RX but no associated / WPA stalls | H3 (RSNE/user id) is the next blocker -> check the client's assoc-response IE parse |
| unchanged timeout with the response still late | the timing patch did not take -> do not rebuild the frame again; fix the MLME queue/backlog (P2f) |

---

## 8. Honest status: [V] / [I] / [U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the client never processed an association response | [V] | journalctl short-precise: 3 assoc tries + ASSOC_TIMED_OUT, no RX AssocResp line in the whole boot; supplicant.log has no ASSOC event |
| the client's association window is 335.902 ms | [V] | 50.245943 -> 50.581845 s host time (kernel log) |
| AP assoc responses posted 3x, 196 B (136-B frame, 106 IE B) | [V] | a28/dmesg.txt 49.073280/50.014040/51.623286 + status assoc_rsp_tx=3 + ASSOCIATED lines |
| clock offset box->host = 15:57:02.0 +/-0.06 s | [I] | 5 frame pairs; the assoc pairs are the 234-B id13 events (size+spacing constrained). Overturned by a client-side packet capture with absolute timestamps |
| first assoc response submitted +0.77-0.85 s after try 1, +0.43-0.49 s after the client timeout | [I] | from the offset above; robust to +/-0.15 s |
| the client's timeout is fully explained by latency alone | [V/I] | the window/response-time facts; the causal chain (client waits 336 ms, response comes later) is direct |
| A28 parity=1 routes the assoc subtype to the class-1 data-descriptor body | [V] | F1b handler bytes (ctl[4] gate, tbh table at 0x60326, class-1 body 0x604E8) + builder source (ctl[5]=subtype) |
| the vendor's AP assoc response uses ctl[4]=0 (fallback) and the station user id | [V] | vendor disassembly 0x4d10c-0x4d250 (48-byte CB memset, ctl[0]/[2]/[9] fills, hmac_tx_mgmt_send_event); module-version caveat [V*] |
| the class-1 body would drop or mangle our frame | [I] | the body reads a 32-byte descriptor from the last 32 payload bytes; the driver appends none; whether the garbage user id passes (ids 0/1 are allocated) is [U] |
| the built assoc response has no RSNE | [V] | hap_ie_keep() (logic.c:386-406) has no EID 48 case; the beacon picker therefore drops it |
| the client would reject a no-RSNE assoc response | [U] | no experiment; 802.11 requires the RSNE but the client never parsed one |
| 0x01F3 events prove assoc TX | refuted [V] | 12 events vs 127 keepalive posts; emitter is the per-descriptor DMAC completion with a firmware CB-bit gate (A27 sec. 3.7); body [U] |
| the frame's header/body encoding is spec-correct | [V] | builder source + length arithmetic; the exact IE bytes are [U] (no hexdump) |
| the SMAC window was dirty at the assoc moment | [U] | only a post-window read exists (+0x115=1, +0x40=0) |
| the client's post-timeout auth attempts never reached the MLME | [V] | no AUTH posts after 48.707 in dmesg while the client sent 3 attempts; separate wall |
| P2a/P2b/P2c fix the wall | [I] | mechanism-level design; the fire decides |

**Residual [U] to close in the A29 fire:** the built-assoc-response bytes (P2e hexdump); the in-window +0x115/+0x40/tx-q5 state; the exact IE set of the AP beacon and therefore the class-1 descriptor bytes; whether mt7921/mac80211 would accept an assoc response without RSNE; the D2H service-thread backlog at the assoc moment (P2e timestamps).

---

## 9. Evidence index / regeneration commands

* Client kernel log (new): journalctl -o short-precise -k --since '2026-12-04 15:57:48' --until '2026-12-04 16:01:30' (this host is the client, wlan0 mt7921e 14:ac:60:46:83:9d).
* Supplicant/client: build/linux-kbuild/waves/round287-a28/supplicant.log (:376/:389/:403/:424/:429/:446/:450/:455-459/:517-522), client.log, fire.log.
* Box: build/linux-kbuild/waves/round287-a28/a28/{dmesg.txt,cfg80211_status.txt,smac_gate.txt,rx_attrib.txt,identity.txt,rd_status.txt,rd_dep.txt,hcc_status.txt,h2d_status.txt}; box-out.log.
* Firmware decode: build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x601fc --stop-address=0x60900 build/fw-staged/FIRMWARE.F1b.bin; Ghidra forced function at 0x601fc (tools/ghidra/ForceFunc.java, project rebuilt for F1b) for the decompiler cross-check; user lookup FUN_00094728 in /tmp/ghfw/dump.c (146-entry authuser table, range check, record = base + stride*id).
* Vendor reference: opensource/docs/incoming/wifi-shim-port/raw/hi5622v100_wifi.dis - hmac_wpas_mgmt_tx 0x4050c, helper 0x3fe68, hmac_tx_mgmt_send_event 0x40384, AP assoc sender 0x4d10c, AP auth sender inside hmac_ap_auth_chip_exist_user_proc (0x4dfe4-0x4e0f8), hmac_mgmt_encap_asoc_rsp_ap 0x9eef8.
* Driver source: /home/shibbityshwab/stockparity/tree/hi5622_ap_mlme.c (:163-173, :209-237, :386-493, :697-822, :986-1054), hi5622_ap_mlme_logic.c (:247-322, :362-483, :386-406), hi5622_ap_mlme_logic.h (:110-190), hi5622_mgmt_logic.c (:167-230, :213-223), hi5622_mgmt_logic.h (:77-128), hi5622_frame_post.c (:38-114, :116-335), hi5622_mgmt.c (:367-400, :577-583).
* A27 (fallback/handshake/0x01F3 decode) and A28 (mgmt_ctl_parity + fire line/gates) are the basis documents; this report only adds the assoc-response decode and the client-side timing.
* Fire line/param plumbing: build/assoc-final-fire-lineA.sh (:42 FRAME_GAP_MS, :72 MGMT_CTL_PARITY, :259-271 client pre-start, :285-286 client phase).

**One-line status.** The association response is *posted* but arrives after the client's 336 ms association window (first response +0.77-0.85 s after the first assoc request, +0.43-0.49 s after ASSOC_TIMED_OUT; client kernel log + box dmesg alignment), and the A28 mgmt_ctl_parity=1 fill - not the vendor's AP-response parity - routes that subtype to the class-1 TX-descriptor body the driver never feeds, so even a timely frame would not be a valid MPDU; the frame also lacks the RSNE. Minimal fix: rung MGMT_CTL_PARITY=0 FRAME_GAP_MS=20 plus a small driver patch (assoc response posted first, RSN IE kept, user id in the TX control, station notify early, verbose hexdump/timestamps) and mandatory client-kernel-log capture; one attended entry-witness F1b fire decides client-side.

## 7.6 Rung-only retest - outcome matrix and scope (added 2026-12-04 after the a28-verify delta audit B5)

The client-side deciders for the rung-only retest are BSSID-specific and windowed (the host journal
contains phone-AP RX AssocResp lines; a generic grep false-PASSes):

* PASS (unlikely on the rung-only line): the fresh supplicant reaches association AND the client
  kernel log (windowed since CLIENT_START) shows `RX AssocResp from 02:00:68:69:35:01` with
  `wlan0: associated`/CTRL-EVENT-CONNECTED (or a fresh supplicant CTRL-EVENT-CONNECTED/WPA key
  negotiation).
* FAIL-on-latency (the EXPECTED rung-only outcome, A29 section 7.2): assoc response posted
  (assoc_rsp_tx >= 1) but the BSSID-specific RX AssocResp is absent and the client logs
  SME Association timed out - the late/retry timing points to the A30 driver fix (P-AS1 response-
  first / P-AS2 RSNE / P-AS4 notify-before-posts), not to a parity regression.
* INVALID: the A28 validity chain fails (effective ctl parity/frame_gap_ms/rung identity gate/
  keepalive/prime/probes/completions/entry witness), the client log was not captured, the client
  never reached association, or assoc_rsp_tx == 0.

Scope note (B5): the `ap_mlme_tx_userid`/AID user-id precondition in section 7.5 applies to the A30
patch (`assoc_tx_aid`), not to the rung-only retest; the rung-only line keeps A28 ctl parity at 0 and
changes only `FRAME_GAP_MS` + the client-kernel capture.

Fire-side implementation (a28-verify B1-B5): client-start walltime + windowed journal capture;
BSSID-specific witness; frame_gap_ms captured and gated in both the rung identity gate and the
wrapper validity chain; ASSOC RESULT subordinate to the A28 validity chain, assoc_rsp_tx>=1 and the
supplicant reaching association; A28 RESULT relabelled A28 AUTH RES (auth wall only). Pins: wrapper
`c8fb6532...`, rung `c64862ff...`; the A28 deploy artifact (`6d0e9001...`, 564,392 B, 95 params) was
restored to the artifacts path after the A30 build overwrote it.
