# A27 - The AUTH-RESPONSE TX/completion decode: why the two round285 auth responses never completed while probe responses did - and the host-side fix + fire plan

**Lane:** wifi-emission-control, Phase-8 decoder (TrackA). **Decoder:** decoder10. **Date:** 2026-12-04 (host clock, Asia/Bangkok). **Scope:** HOST-ONLY, READ-ONLY static RE of the pinned firmware + the driver tree + the saved fire evidence. **No device, no SSH, no fire, no UART, no commit.** Edits in this session: this file only. The driver tree (/home/shibbityshwab/stockparity/tree), the pinned firmware and every other repo file are untouched.

**Grade convention.** **[V]** re-derived this session from a named artifact/CLI (file + address/line quoted). **[V-lead]** a measured datum supplied by the session Lead whose source artifact is **not** in the repo (quoted, flagged). **[V*]** a committed lane/bench datum cited, not re-derived here. **[I]** inference from [V] facts. **[U]** unknown / needs a device read.

**Read first (not repeated here):** REPORT 78-85 (the g0-id6 handler + the mgmt_probe carrier era that produced the first mgmt-TX status events), REPORT 87/89 (the TX-event MAC keep-alive proof), REPORT 308 (round285-f1b3, the auth-answered run), A22/A26 (the D2H deposit task and F1b), A25 (ETE arm parity), hi5622_mgmt_logic.h sections 1b/2b (the CB and the completion event), BENCH-LOG rows 12-14.

**Pins (re-verified this session).** Vendor stock /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin sha256 **7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b** (928,920 B); PD4 base /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin sha256 **cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1**; F1b fired image build/fw-staged/FIRMWARE.F1b.bin sha256 **bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4** (manifest agreement [V]); proven driver module /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko sha256 **7abdb3f82f17bd079e97d652907a1433d4b19da9215b5b348c37ad6bb3296ab9** (563,572 B, 94 params; the module fired in round283-286 [V]); objdump build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump; **CA = file offset + 0x40000**, firmware code is **Thumb-2** (-M force-thumb; a plain ARM decode is garbage).

---

## 0. Verdict (read this first)

### 0.1 Why the two auth responses did not complete (four sentences)

The round285 auth responses are the **same carrier and the same control-block fill** as the probe responses that completed: hap_tx_mgmt -> himg_build_hcc_mgmt_tx -> hi5622_frame_post -> g0 id6, and the current builder writes ctl[4]=0 and ctl[5]=0 (the two bytes the vendor fill sets, section 5), so a probe response (202 B) and an auth response (90 B) differ only in frame length/subtype and the 30-byte payload. In the pinned firmware the g0-id6 handler (CA 0x601FC) sends **both** of them down the same ctl[4] != 1 fallback path (CA 0x60860): force ctl[7] = class 5, optional auth-only user lookup (a harmless miss for user 0x0fff), then the queue manager CA 0xBFE54, which class-5-**enqueues** the frame into the per-class TX queue (band+0xD78) and drains it; the round286 capture proves that leg delivers and completes probe-class frames (7 mgmt posts -> 7 g1 id3 syn 0x01f3 completions, 66-430 ms latency). The only firmware state that can silently lose an enqueued frame without a completion is the **TX fetch/response handshake** around the per-link window byte [perlink+0x115] and the staged descriptor [perlink+0x40] (SMAC response builder CA 0x11C964 waits <=4999 polls for +0x115==0 and then requires +0x40 != 0; the CPU0 submit CA 0x52FB4 sets the window busy during staging and clears it only on its **success** exit), or the per-class credit byte [band+class*20+0xDFD] that the drain refuses to cross - and the round285 timeline (last probe completion 65.81 s, auth posts 66.65/66.78 s, no completion for them, client times out) is consistent with the auth messages being posted into a cache of that handshake that did not re-arm. The decode **does not** find any subtype discriminator in the g0-id6 handler that would reject 0x0B while accepting 0x05 ([V], section 3.8), so "auth is special-cased and dropped" is not the mechanism; the wall is TX-path state/timing (ranked hypotheses, section 4).

**Minimal host-side fix (recommended):** restore the two lost control-block bytes (ctl[4]=0x01, ctl[5]=(frame[0]>>4)&0x0f - the vendor-validated fill the current tree dropped, section 5.2), **prime/keep hot the TX-event window** with the existing driver keep-alive across the client's auth window (KEEPALIVE_MS=1000, shape 0 = the historic 30-B auth frame, same carrier, already compiled in, section 6.1), and **capture the readout this decode was missing** (the cfg80211_status "mgmt:" line with tx_status_0x1f3, the smac_gate window words and the class-5 queue/credit devmem reads after the client window, plus a full dmesg capture). Fire plan: **one entry-witness F1b boot** (section 6.4); PASS = the client moves past authentication (supplicant logs the received auth response / association begins) or >=1 g1 id3 syn 0x01f3 completion whose timestamp pairs the auth posts; FAIL = unchanged (2 auth posts, zero matching completions, client AUTH_TIMED_OUT); INVALID = AP/H2D/page/lane gates fail or no entry witness.

### 0.2 What this changes, and what it does not

* It **does not** close the wall host-side by proof. It closes the *decode*: the two real defects/levers are named with per-instruction evidence and the fire now has a readout that can distinguish "queued but never fetched" from "submit rejected" (the missing discriminator).
* It **settles the CB question**: the current artifact (7abdb3f8) really does leave ctl[4]=ctl[5]=0 - reconfirmed from the .ko machine code, not only from source (section 5.1) - and the vendor-validated fill exists in the older tree build/assoc-build-tree/hi5622_mgmt_logic.c and was dropped from stockparity/tree in the Dec-2 rewrite. This is a regression against the campaign's own validated carrier.
* It **corrects the mechanism claim**: with ctl[4]=0 the firmware does **not** hard-drop the frame (the REPORT-78 "dropped at the first gate" wording does not match the pinned handler; the pinned handler routes ctl[4]!=1 to the CA 0x60860 fallback). The round286 completions are the disproof, and they were produced by the same module/CB.
* It **explains the ambiguity** in the evidence: the rung never saved full dmesg and its status read greps only "ap-mlme", so tx_status_0x1f3 - the one counter that answers "did the firmware report the TX?" - was never captured. That gap is part of the fix (section 6.1 P3).

---

## 1. The measured facts (round285-f1b3 and round286-f1b4)

### 1.1 round285-f1b3 (the auth-answered run), saved artifacts + the Lead's live read

Saved: build/linux-kbuild/waves/round285-f1b3/ (fire.log, box-out.log 438 lines, supplicant.log, client.log, client-d2h-decode.txt = "0 frame(s) kept"). The box-out keeps only the **last 4 dmesg lines** of the rung tail (box-out.log:316-319); full dmesg was never saved. Relevant saved lines [V]:

| time (s) | event | wire |
| --- | --- | --- |
| 63.09 | start_ap vap-array fix: obj=0x00170e28 vap=0x01010f18 entry 0x0 -> 0x01010f18 | the g0-id6 handler's VAP lookup entry (id 0) now non-NULL |
| 63.17 | ap_mlme: AP VAP 'wlan0' UP ... FSM 3 -> 1 | AP MLME up |
| 64.24-65.37 | 4 x ap_mlme: PROBE 14:ac:60:46:83:9d -> probe response 142 B posted (TX 1..4) - THE TX PRIME | 202 B g0 id6 posts; 8 mgmt posts by 66 s (SR0 producer 0x408) |
| 65.35 / 65.72 | frame post 'ap_mlme_probe_rsp': g0 id6 total 202 B slot 6 devva 0x83742000 / frame post 'mgmt_tx': g0 id6 total 238 B slot 7 devva 0x83741000 | the last two pre-auth probe responses |
| 66.65 / 66.78 | frame post 'ap_mlme_auth_rsp': g0 id6 total 90 B slot 8 devva 0x83740000 producer 0x408 -> 0x409 and slot 9 -> 0x40A | **the two auth responses** |
| - | ap_mlme wire: auth_rsp_tx=2 auth_refused=0 tx_refused=0; rx queued=15 parsed=15 dropped=0 fwd=13 | MLME received and built/answered |
| - | client: 4 x SME: Authentication timed out; scan saw 02:00:68:69:35:01 cudy-ap-test at -33 dBm | client was on-channel and authenticating |

Lead's live dmesg read [V-lead]: **10** "hi5622: mgmt TX completion event observed (D2H g1 id3 syn_id 0x01f3, bodyprefix 00 00 00 00 00 00 00 00 f3 01 08 00 02 00 00 00)" lines, first at 64.727695 s, last at **65.808447 s** (also 65.071629, 65.116299, 65.283327, 65.654524); **none at/after the 66.65/66.78 auth posts**. No saved artifact contains these lines (the box has been rebooted; the wrapper does not save dmesg).

### 1.2 round286-f1b4 (no-entry control boot) - the decisive [V] completion evidence

New saved artifact (Lead): build/linux-kbuild/waves/round286-f1b4/dmesg-capture.txt. It is a **no-entry** boot (lastauth 0, auth_rsp_tx=0, no auth responses), so the only mgmt TX traffic is probe responses. Counted this session:

| # | post time (s) | frame-post line | completion time (s) |
| --- | --- | --- | --- |
| 1 | 40.223654 | ap_mlme: PROBE c0:f8:53:98:7c:eb -> ... posted (TX 1) (202 B, slot 0 by inference) | 40.653202 |
| 2 | 40.743936 | ap_mlme: PROBE ... (TX 2) | 40.889624 |
| 3 | 41.153087 | ap_mlme: PROBE ... (TX 3) | 41.321062 |
| 4 | 41.656544 | frame post 'ap_mlme_probe_rsp' ... slot 1 devva 0x83747000 | 41.746658 |
| 5 | 41.677499/41.791437/41.812323 | ap_mlme: PROBE ... (TX 4/5) + slot 2 | 41.867679 / 41.977697 |
| 6 | 41.912407 | frame post 'mgmt_tx': g0 id6 total 238 B slot 3 | 42.112624 |
| 7 | 42.022490 | frame post 'mgmt_tx': g0 id6 total 238 B slot 4 | (7th completion line = 42.112624; counts: 7 posts / 7 completion lines) |

Counts re-derived this session: grep -c 'mgmt TX completion' dmesg-capture.txt = 7 lines + 1 section header; posts = 5 ap_mlme probe responses (202 B) + 2 hostapd mgmt_tx probe responses (238 B) = **7**; the completion bodyprefix is byte-identical to round285's. Latency between a post and a completion: **66-430 ms**. **Both the ap_mlme (202 B) and the hostapd (238 B) probe responses complete through the current, unfixed control block** -> the CA 0x60860 fallback queue leg (sections 3-4) delivers and reports probe-class frames today.

### 1.3 The two fires compared (why round286 matters)

| | round285-f1b3 | round286-f1b4 |
| --- | --- | --- |
| boot class / entry witness | class C / **entry witness present** | class C / no entry witness |
| auth responses built/posted | **2** (auth_rsp_tx=2) | 0 |
| mgmt posts before/around the client window | 8 pre-auth (probes) + 2 auth | 7 (probes only) |
| g1 id3 0x01f3 completions | 10, last 65.81 s; **0 for the 66.65/66.78 auth posts** [V-lead] | 7 for 7 posts [V] |
| client | 4 AUTH_TIMED_OUT | not authenticating |

The control boot proves the wire path and the completion path work for probe responses with the same module; the auth boot isolates the failure to the two auth messages (or their timing/state). It also **refutes** "the auth answer uses a different carrier" and "the fallback queue leg cannot transmit".

---

## 2. Probe response vs auth response - the exact wire and metadata comparison

Both frames are built by the same function with the same arguments except the 802.11 frame bytes: hap_handle_probe_req()/hap_handle_auth() -> hap_tx_mgmt() -> himg_build_hcc_mgmt_tx(). hap_tx_mgmt (hi5622_ap_mlme.c:209-237) sets band=hap.band, hdr2=0, vap_id=hap.vap_id, dst=0, cookie=hap.tx_cookie%16, user_id=0. The table is the builder output [V: hi5622_mgmt_logic.c:158-210 + the artifact disassembly at 0x2d568-0x2d690]:

| field (wire offset) | probe response (202 B total) | auth response (90 B total) | same? |
| --- | --- | --- | --- |
| hdr[0] group | 0 | 0 | yes |
| hdr[1] alloc or band<<4 | 0x01 | 0x01 | yes |
| hdr[2]/hdr[3] | 0 / vap_id (0) | 0 / vap_id (0) | yes |
| hdr[4..5] total | 202 | 90 | **no (length only)** |
| hdr[6..7] id | 6 | 6 | yes |
| hdr[8]/hdr[9] dst | 0 / 0 | 0 / 0 | yes |
| hdr[10..11] tag | 0x5a5a | 0x5a5a | yes |
| ctl[0..1] mpdu_len = frame_len-24 | 118 | **6** | **no** |
| ctl[2] hdr len | 24 | 24 | yes |
| ctl[4] (vendor mpdu_num/netbuf byte) | **0** (not written) | **0** (not written) | **yes (both zero)** |
| ctl[5] (vendor frame class) | **0** (not written) | **0** (not written) | **yes (both zero)** |
| ctl[6] flags | 3 | 3 | yes |
| ctl[8] cookie<<4 | rolling 0..15 | rolling 0..15 | yes (run-order only) |
| ctl[9..10] user | 0x0fff | 0x0fff | yes |
| ctl[11..47] | 0 | 0 | yes |
| frame[0] fc/subtype | 0x50 (probe rsp, subtype 5) | **0xB0 (auth, subtype 0x0B)** | **no** |
| frame length | 142 | **30** | **no** |
| SR0 slot/devva | slots 0..7 (e.g. slot 6 devva 0x83742000) | slots 8/9 (devva 0x83740000 / 0x8373f000) | no (ring position) |
| post call | hi5622_frame_post + what="ap_mlme_probe_rsp" | hi5622_frame_post + what="ap_mlme_auth_rsp" | yes |
| post-time side effect | then hap_forward_to_host(f) (probe req to cfg80211/hostapd) | none (auth not forwarded) | **no (host side only, no wire)** |
| pre-post gate | allow_frames/gap/armed/ACTIVE/validator | identical | yes |

Conclusion [V]: **the only wire differences are the frame length, the 802.11 subtype byte, and the two CB bytes the vendor fill would derive from the subtype (ctl[0] length by definition, ctl[5] class).** Everything the host controls is otherwise identical. The "TX PRIME" wording in the probe log (hi5622_ap_mlme.c:693) is a label for "this submission is the first host TX in the vendor order"; the probe path performs **no extra wire/register action** that the auth path lacks (the only asymmetry is hap_forward_to_host, which is a host-side cfg80211 delivery, not a TX prime) [V].

---

## 3. The pinned firmware's g0-id6 receive path (per-instruction)

The HCC group-0 / id-6 handler is table entry {0, 0x06, CA 0x000601fd} (h2d_catalogue.inc:89; the odd CA = Thumb entry at CA 0x601FC). All addresses below are CA; bytes/disassembly from the pinned FIRMWARE.bin, objdump -D -b binary -m arm -M force-thumb --adjust-vma=0x40000.

### 3.1 Function entry and message/VAP gates

| CA | instruction | meaning |
| --- | --- | --- |
| 0x601FC | e92d 4ff0 stmdb sp!,{r4..r11,lr} | Thumb function entry |
| 0x6021A | bl 0x409EA | msg -> data buffer (HCC header start) |
| 0x60226 | bl 0xBEE68 | msg/queue lookup (result r7) |
| 0x6025C-0x6026A | bl 0x409EA / str r0,[sp,#24] / bl 0x40CBA | data = wire; sl = data+12 (**the 48-byte TX control block**) |
| 0x6026E-0x60270 | ldrb r0,[r3,#3]; bl 0x961AE | VAP lookup by **wire[3] = hdr[3] = VAP id** |
| 0x60276-0x6027E | cbz r0 / ldr r3,[r0,#0x4b8] / cbz r3 | VAP non-NULL and u32[VAP+0x4B8] (band object) non-zero, else log **0x972** and drop (return 0x8b2d) |
| 0x602A2-0x602AE | cmp sl,#0 / log **0x913** | missing payload drop |

Round285's rung wrote the id-0 VAP array entry (start_ap vap-array fix, section 1.1) exactly so this lookup succeeds - it did.

### 3.2 The ctl[4] gate and the 0x0B special case

| CA | instruction | meaning |
| --- | --- | --- |
| 0x602B0 | f89a 3004 ldrb.w r3,[sl,#4] | r3 = **ctl[4]** |
| 0x602B4-0x602B6 | cmp r3,#1 / bne.w 0x60860 | **ctl[4] != 1 -> CA 0x60860 fallback** (not a drop) |
| 0x602BA | f89a 3005 ldrb.w r3,[sl,#5] | r3 = **ctl[5]** (frame class) |
| 0x602BE | f8ba 5000 ldrh.w r5,[sl] | r5 = u16 **ctl[0]** (mpdu length) |
| 0x602C2-0x602C4 | cmp r3,#11 / bne 0x602D4 | class == 0x0B (auth) fast-path |
| 0x602C6-0x602C8 | cmp r5,#2 / bhi.w 0x60860 | **auth with ctl[0] > 2 -> CA 0x60860 fallback** |
| 0x602CC-0x602D2 | log **0x8b7**, free, return 0x8b2d | auth with ctl[0] <= 2 -> drop |
| 0x602D4-0x602D6 | cmp r5,#31 / bhi 0x60308 | non-auth: ctl[0] >= 32 -> class dispatch |
| 0x602D8-0x60306 | log **0x8de** + **0x924**, free, return 0x8b2d | non-auth short frame (<32) -> drop |
| 0x60308-0x6031A | bl 0x40CCE / ldrb r4,[sl,#2] / add r4,r5 / sub #32 / add r0 | frame = data+60; r4 = frame + ctl[2] + ctl[0] - 32 |
| 0x6031C-0x6031E | cmp r3,#5 / bhi.w 0x60860 | class > 5 -> CA 0x60860 |
| 0x60322 | e8df f013 tbh [pc,r3,lsl#1] | class dispatch, table at 0x60326 |

tbh targets (re-derived): **class 0 -> 0x60332**, class 1 -> 0x604E8, class 2 -> 0x60774, classes 3/4 -> 0x60860, **class 5 -> 0x60332**. Classes 0 and 5 share the direct per-class TX-descriptor path at 0x60332-0x603F0 (it stages a TX descriptor into an object at [r8+r9*32+0xFC..0x104], reads the frame's user/rate fields, and for class 5 returns after the staging/free); classes 1/2 have their own per-class bodies at 0x604E8/0x60774.

**The measured CB maps to:** probe response -> ctl[4]=0 -> 0x602B6 -> **0x60860**; auth response -> ctl[4]=0 -> 0x602B6 -> **0x60860**. Both bypass the class dispatch entirely. (If the CB were the vendor fill: probe ctl[4]=1, ctl[5]=5 -> 0x602D4/0x60308 -> tbh -> **0x60332 direct path**; auth ctl[4]=1, ctl[5]=0xB -> 0x602C6 (ctl[0]=6>2) -> **0x60860 fallback** - i.e. the vendor fill only changes the *probe* route.)

### 3.3 The CA 0x60860 fallback (the path both current-CB frames take)

| CA | instruction | meaning |
| --- | --- | --- |
| 0x60860 | f89a 3020 ldrb.w r3,[sl,#32] | bit0 of **ctl[32]**: if 0, the fallback overrides the class |
| 0x60866-0x60872 | itttt pl / movpl r2,#5 / ldrbpl r3,[sl,#7] / bfipl r3,r2,#4,#4 / strbpl r3,[sl,#7] | **forces ctl[7] high nibble = 5** (the class the queue manager reads) |
| 0x60876-0x6087E | ldrb.w r3,[sl,#48] / and r3,#0xFC / cmp r3,#0xB0 | **auth-only test**: byte at ctl+48 = first 802.11 frame byte; frame[0]&0xFC == 0xB0 <=> subtype 0x0B |
| 0x60882-0x60892 | ldrh r1,[sl,#9] / bl 0x94728 / cbz / bl 0x9488C | if auth: user lookup by u16 ctl[9] (our 0x0FFF -> **NULL -> skipped**; 0x9488C loops user sub-records, a user-state sync, not a TX call) |
| 0x60896-0x608A4 | mov r2,r7 / mov r1,r6 / ldr r0,[sp,#8] / bl 0xBFE54 / cmp r0,#0 | call the **queue manager** CA 0xBFE54(band object, r6, msg); return 0 = accepted |
| 0x608A8-0x608B0 | log **0x941** | queue manager refused |

So the fallback = "force class 5, do the auth user pre-sync, then queue". There is **no subtype rejection** here for 0x0B; the auth-only work is a no-op when ctl[9]=0x0fff [V].

### 3.4 Queue manager CA 0xBFE54 - class read, class-5 queue, class!=5 submit

| CA | instruction | meaning |
| --- | --- | --- |
| 0xBFE8C-0xBFE92 | bl 0x40CBA / ldrb r7,[r0,#7] / lsrs r7,r7,#4 | **class = ctl[7] >> 4** (the byte the fallback forced to 5) |
| 0xBFE94-0xBFEA4 | ldrb r3,[r0,#6] / ldrb r2,[r8] / bfi r3,r2,#2,#6 / strb r3,[r0,#6] | writes band-derived bits into **ctl[6]** (overwrites bits[7:2] of the flags byte; see 3.7) |
| 0xBFEA0-0xBFEA6 | cmp r7,#5 / bne 0xBFF88 (via 0xBFE8C path) | class != 5 -> 0xBFF88 |
| 0xBFEA8-0xBFEB6 | frame = 0x40CCE(msg); frame[0]&0xFC == 0xD0? | class-5 action-frame guard |
| 0xBFED6-0xBFF04 | timestamp; walk band+0xD78; [band+0xD80] > 31? | class-5 queue list + count + aging loop |
| 0xBFF04-0xBFF0A | ldr [band+0xD80]; cmp #31; bls 0xBFF88 | if queue not full -> 0xBFF88 |
| 0xBFF88-0xC0032 | build an 8-byte event from the frame bytes | per-frame queue record |
| 0xC0034-0xC004E | frame[0]&0xFC == 0x50/0xC0/0xA0? -> 0xC00A4 | probe-rsp/deauth/disassoc take the duplicate scan |
| 0xC0050-0xC005C | u16[ctl] <= 2? -> 0xC005E | (short frames) |
| 0xC005E-0xC0086 | timestamp to ctl+20; bl 0x102662 (list add); bl 0xB889E (**drain**) | **class-5 enqueue + immediate drain** |
| 0xC008A-0xC00A2 | if ctl[4]==1 and ctl[5]==0x0B and frame[24]==5 -> dup scan, else enqueue | (only reachable with the vendor fill) |
| 0xC013A-0xC0146 | u16[ctl]+ctl[2] -> r2; bl 0xB8528 | **class != 5 -> direct submit path** |

### 3.5 The drain CA 0xB889E and publish CA 0xB8820

| CA | instruction | meaning |
| --- | --- | --- |
| 0xB88E4-0xB88F4 | band + class*20; ldrb r5,[r1,#0xDFD]; cmp r5,#1; bhi 0xB89B8 | **per-class credit/state byte [band+class*20+0xDFD] > 1 -> drain skipped** (frames stay queued) |
| 0xB88FC-0xB890A | first node of band+0xD78; bl 0x1024EA | queue head |
| 0xB8920-0xB8946 | bl 0x40CBA (CB); user lookup via 0x961AE | per-node user/context |
| 0xB8960-0xB8984 | frame = 0x40CCE(node); u16[ctl+9] lookup; [ctl+18]&6; frame[0]&0xFC == 0x40 | node filter (probe-request class skips) |
| 0xB8986-0xB898E | bl 0xB8820(band, node, payload) | **publish one node** |
| 0xB8820-0xB882C | r2 = u16[ctl] + ctl[2]; bl 0xB8528 | per-node submission wrapper |
| 0xB8832-0xB8842 | failure -> log **0x6B9**, free node | node dropped |

So the class-5 leg is: enqueue (0xBFE54) -> drain (0xB889E) -> publish (0xB8820) -> submit wrapper (0xB8528). The round286 completions prove this leg runs end-to-end for probe-class nodes **with the current CB** [V].

### 3.6 Submit wrapper CA 0xB8528, per-VAP gate CA 0xB8440, CPU0 submit CA 0x52FB4, and the SMAC response builder CA 0x11C964 (the "TX prime/response handshake")

| CA | instruction | meaning |
| --- | --- | --- |
| 0xB8528 | entry (args: r0=VAP, r1=msg, r2=frame_len) | submission wrapper |
| 0xB854E/0xB8552 | ldr r9,[r0,#0x4B8]; cmp #0 | band object required |
| 0xB856E-0xB85B8 | payload; ldrb r1,[r0,#2] (ctl[2]); ldrh r3,[r0] (ctl[0]); check ctl[0]+ctl[2] == frame_len | **CB length consistency gate** (log 0x8dd if it fails) |
| 0xB85F4-0xB8600 | ctl[18] & 8 -> special call 0x9198C | flags bit3 path |
| 0xB8604-0xB8610 | frame[0]>>4 = **subtype**; bl 0xB8440(band, VAP, ctx, subtype); if returns 1 -> log 0x98c + free (drop) | **per-VAP/state gate** |
| 0xB8440 | band state u16[band+0x14D0] & ~1 == 0x301; special-case arg2==1 && subtype==12; band call 0xB7284; VAP bytes +16/+14 and [state+0x51C] | gates are per-VAP/state, **not per-subtype except the state-0x301 special case** |
| 0x52FB4 | ldrb [r1+28]; cmp #1 early-out; ldrb [r0+4]; cmp #1; ldr r7,[r0+0x4B0] (per-link); bl 0x8D18C; ldrh r4,[r9+24]; cmp #0x91; bhi -> log 0x805 + drop | **CPU0 frame-submit**: entry 0x52FB4; rejects lengths > 0x91 (145) |
| 0x53050-0x5305C | ldr fp,[r7,#0x6D8] (= pointer to the handshake byte); ldr r3,[r7,#0x6D4] | per-link handshake state |
| 0x5307E-0x5308A | ldrb r3,[r3]; cmp #1; beq (early return); mov r8,#1; strb r8,[fp] | **window = BUSY(1) while staging** |
| 0x530A6-0x5312C | build descriptor; bl 0x509AC, bl 0x50668 (register writes) | stage the TX descriptor |
| 0x531A2-0x531B4 | success exit: strb r0,[fp] with r0=0 | **window = CLEAR(0) only on the success path**; a failed path can leave it BUSY |
| 0x11C9D4-0x11CA18 | ldrb r2,[r4+0x22A]; cmp #7 / cmp #8 -> 0x11CA18 | SMAC response builder: the case-8 path |
| 0x11CA18-0x11CA3C | movw r2,#0x1387 (4999); loop ldrb r5,[r3,#0x115]; cmpls r5,#1; beq | **bounded wait while u8[per-link+0x115] == 1** |
| 0x11CA3E-0x11CA50 | cmp r5,#0; bne 0x11CB72; strb r2,[r3,#0x114] (=1); ldr r0,[r3,#0x40]; cmp #0; beq 0x11CB72 | after the wait: requires **+0x115 == 0** and **u32[per-link+0x40] != 0** (the staged descriptor device address); otherwise the silent error path 0x11CB72 |
| 0x11CA54-0x11CB0E | build the response TX descriptor; MAC register writes | the frame is actually fetched/launched here |

This is the "response handshake / TX prime" the probe log names: a host submission primes +0x40 (staged descriptor) and toggles the window byte; the SMAC builder consumes them under a bounded wait. **The decode's key point:** the window is cleared on the CPU0 submit **success** path, and the SMAC builder fails silently (0x11CB72) if +0x40 is 0 or +0x115 is not 0 after 4999 polls - i.e., a submission that did not stage correctly or a window left dirty loses the frame **without any host-visible counter** (a host-invisible failure mode; the class-5 queue drain at 3.5 is a second host-invisible gate).

### 3.7 What increments the D2H g1-id3 completion counter (the host's tx_status_0x1f3)

The host's observer is hi5622_mgmt.c:367-391 (hi5622_mgmt_cfg_syn()): D2H HCC group 1 / id 3, u16[payload+8] == 0x01f3 -> mgmt_state.tx_status_events++ and the dmesg line (printed by hi5622_mgmt_deliver, hi5622_mgmt.c:481-482; the counter is exposed in the cfg80211_status "mgmt:" line as tx_status_0x1f3, hi5622_mgmt.c:563-580). The firmware side (CA 0x91BB4, the per-descriptor TX-completion processor) [V]:

| CA | instruction | meaning |
| --- | --- | --- |
| 0x91C30-0x91C6E | ldrb r2,[fp+14] (class); band + class*20; ldrb r3,[r2,#0xDFD]; max(1)-1; store | **completion decrements the same per-class credit/state byte** the drain checks at 0xB88E4 |
| 0x91C72-0x91C86 | ldrh.w r9,[fp,#0xBE] & 0xFFF; user lookup | completed descriptor's user id |
| 0x91CC6-0x91CD2 | ldr r0,[sp,#12] (msg); bl 0x40CBA; ldrb r3,[r0,#6]; lsls r5,r3,#30; bpl 0x91D0E | **only if (CB+6) bit1 is set does the 0x01F3 event get emitted** |
| 0x91CD6-0x91D0A | ldrb r5,[r0,#8] (cookie>>4); ldrh r6,[r0,#9] (user); memset 8; str r7,[sp,#40]; strb r5,[sp,#44]; strh r6,[sp,#46]; movw r1,#0x1F3; movs r2,#8; bl 0x85914 | **build+send the D2H g1-id3 config-syn 0x01F3 with an 8-byte body** |

This exactly matches the Lead's captured line: payload layout is [u32 0][u32 0][u16 syn=0x01f3][u16 len=8][body], body = frame_id (4 B), cookie (1 B), user_idx (2 B) - the captured bodyprefix "... f3 01 08 00 02 00 00 00" = syn 0x01f3, len 8, body[0]=0x02 (frame id) and 0 elsewhere [V, and the [V-lead] line matches the decode].

**Caveat (important for interpretation):** at enqueue the queue manager **overwrites bits[7:2] of CB+6** with band-object bytes (0xBFE94-0xBFEA4), so the "is this a mgmt-TX completion report" bit that the DMAC tests at 0x91CCE is derived from firmware state, not from our ctl[6]=3. In round286 it was 1 for all 7 probe completions; if it were 0 at another time, a transmitted frame would complete **silently** (no 0x01F3). Therefore "no completion line" alone does not prove "no TX" - but in round285 the client also never got the auth answer, so the stronger reading (frame never transmitted) fits both observations.

### 3.8 What the firmware does NOT contain

* **No subtype-based rejection of 0x0B** on the current-CB path: the only auth-sensitive code is the 0x0B special-case at 0x602C2 (reached only with the vendor CB fill) and the auth user pre-sync + frame[0]&0xFC==0xB0 test in the fallback (0x60876-0x60892); both are no-ops for user 0x0fff [V].
* **No second receiver/handler for g0 id6** (one table entry) [V: catalogue + objdump].
* The class-5 queue leg is a real transmit leg, not a dead end: round286's 7/7 completions and REPORT 83-85's relay events came through it [V].

---

## 4. Why the two auth responses did not complete - ranked hypotheses

### 4.1 H1 (rank 1, [I]) - the post-prime TX-handshake/queue state, not a per-frame classifier

All [V] facts fit H1: identical CB and carrier; both classes take the CA 0x60860 fallback queue leg; the queue leg demonstrably completes probe-class frames in round286; the auth posts came **0.84 s after the last probe completion** and after the last probe post; no completion for them; the client was on-channel and authenticating. The host-invisible stop points in the chain are precisely the two state gates named in 3.5/3.6: (a) the per-class credit [band+class*20+0xDFD] > 1 -> the drain skips the queue (frames remain queued, no submit, no completion); (b) the SMAC response-builder wait on [per-link+0x115] and the [per-link+0x40] staged descriptor -> a stale window state gives the silent 0x11CB72 path. Also (c) the CPU0 submit can leave the window BUSY if it exits non-success (0x531B0 is only on the success path). Which of (a)/(b)/(c) applied in round285 is **not determinable from the saved artifacts** - the discriminating reads are read-only and cheap (section 6.1 P3). If H1 is right, the host-side lever is to keep the TX-event/window cadence hot (the proven keep-alive, REPORT 89.1) so the auth answer is posted into an active window.

### 4.2 H2 (rank 2, [V]) - the control-block regression is real but is NOT the auth discriminator

The current module's builder leaves ctl[4]=ctl[5]=0; the vendor-validated fill (ctl[4]=1, ctl[5]=subtype) exists in build/assoc-build-tree/hi5622_mgmt_logic.c:211-212 and is missing from stockparity/tree/hi5622_mgmt_logic.c. Per the pinned handler, the vendor fill moves **probe responses** to the direct per-class dispatch (0x60332) and leaves **auth responses** on the same CA 0x60860 fallback (via 0x602C6/0x602C8). Therefore the regression cannot by itself explain a probe/auth asymmetry under current-CB routing, and the round286 completions prove the fallback leg works. **It must still be fixed** (vendor parity; it is the campaign's own previously validated carrier; it removes reliance on the queue leg for probes), but it is not the minimal auth fix on its own.

### 4.3 H3 (rank 3, [I]/[U]) - completion reporting suppressed while the TX happened

The 0x01F3 event is gated on (CB+6) bit1 at DMAC completion, which the queue manager overwrote from band state. A silent completion (TX on air, no host event) would look exactly like round285's "no completion" - but the client did not receive/answer the auth response, so a silent completion alone cannot explain the client timeout. Keep as a secondary trap: **do not interpret "no completion line" as "no TX" in future fires**; cross-check with the queue/credit state and the client.

### 4.4 Refuted / kept as [U]

* **Emission window/arm deadline (refuted [I]):** the MAC-start/arm supervisor is TX-event driven (~40000-unit window) and the probe submissions/completions at 65.7-65.8 s keep it alive far past 66.65 s (REPORT 89.1's keep-alive proof); also a no-ACK TX still emits 0x01F3 (REPORT 83/84, status=24). Not the mechanism.
* **Client-side / off-channel (refuted [V]):** zero completions + the supplicant's own 4 attempts on-channel; a transmitted frame would at least produce a no-ACK status report.
* **The firmware auth user path 0x9488C (refuted for user 0x0fff [V]):** lookup by ctl+9 u16 = 0x0fff fails, the call is skipped; no rejection.
* **A different carrier/TX ring for auth (refuted [V]):** identical builder/post; one handler.
* **The F1b firmware patch affecting TX (refuted [V]):** section 4.6.

### 4.5 The honest bottom line

The decode cannot name a host-side change that **provably** fixes the auth TX because the discriminator is likely firmware state (queue/window) that the host cannot read in the current readout. The report therefore recommends (i) the real CB restoration, (ii) the proven TX-event keep-alive as the window primer, (iii) the readout that turns the next fire into a decisive experiment, and (iv) names the firmware-side next technique if the readout shows the frames queued and never fetched (section 8).

### 4.6 F1b image identity and the TX-path exclusion [V]

Re-derived byte diff this session (stock vs PD4 vs F1b, independent of the manifest):

| pair | changed bytes | sites (CA) | function |
| --- | --- | --- | --- |
| stock -> PD4 | 59 | 0x04916A..0x04916D (4 B: boot-epilogue redirect to CA 0x108240) + CA 0x108240..0x10827D (55 nonzero B: the guarded post-boot out[0] mailbox poll stub) | boot/mailbox, not TX |
| PD4 -> F1b | 30 | CA 0x0C66B4..0x0C66B7 (28bf1f46 -> 41f074be, b.w cave), CA 0x0C676E..0x0C676F (b0d1 -> 00bf, nop), CA 0x1083A0..0x1083B7 (24 B cave) | **D2H deposit task only** (A26: CA 0xC63C0 DR branch; cave keeps the original clamp until record+0x33C >= 32, then movs r7,#8) |
| stock -> F1b | 89 | the 59 + the 30 above | as above |

None of the 89 changed bytes lies in the g0-id6 handler (CA 0x601FC-0x608B8), the queue manager/drain/publish (CA 0xBFE54-0xC016C), the submit wrapper/gate (CA 0xB8440-0xB8630), the CPU0 submit (CA 0x52FB4-0x531F0), the SMAC response builder (CA 0x11C964-0x11CBF0) or the DMAC completion emitter (CA 0x91BB4-0x91E30) [V: full-image diff + objdump]. The F1b cave code at CA 0x1083A0 decodes to: ldr.w r1,[r4,#0x33C]; cmp r1,#32; bcc 0x1083AE; movs r7,#8; b.w 0xC66B8; 0x1083AE: cmp r7,r3; it cs; movcs r7,r3; b.w 0xC66B8 - i.e. exactly the A26 bounded-deposit logic. **The F1b image's TX path is the stock TX path.** (Note: the task brief named "CA 0xC66D0" as an F1b site; the measured sites are 0xC66B4 and 0xC676E - the manifest and this byte diff agree [V].)

---

## 5. The control-block regression (separate defect, fix regardless)

### 5.1 Source and binary evidence [V]

* Current source stockparity/tree/hi5622_mgmt_logic.c:194-210: writes ctl[0..1], ctl[2], ctl[6], ctl[8], ctl[9..10], frame at ctl+48; **no writes to ctl[4]/ctl[5]**.
* Current artifact .ko (sha 7abdb3f8): himg_build_hcc_mgmt_tx at .text 0x2D4F8 (ARM mode), body 0x2D568-0x2D66C: writes wire[0],[1],[2],[3],[4],[5],[6],[7],[8],[9],[10],[11],[12],[13],[14],[18],[20],[21],[22], memset zero, then memcpy(wire+60, frame, frame_len). **wire[16]/wire[17] (ctl[4]/ctl[5]) are never written -> 0 at runtime.**
* The older association-era tree build/assoc-build-tree/hi5622_mgmt_logic.c:211-212 has the fill with the "Round 60 correction" comment; diff shows the current file lost exactly those two lines during the Dec-2 rewrite that added the mgmt-filter builder. stockparity/repro, tree.leadbase, tree.phase2base share the current (fix-less) file; build/assoc-build-tree is the only copy with the fix [V].
* Consequence per the pinned handler: current-CB *probe* responses take the fallback queue leg instead of the direct class-5 dispatch (0x60332); auth responses take the fallback either way. The round286 fire shows the fallback leg completes probe responses, so this defect is not currently causing a functional loss of probe answers - but it means the campaign is running a non-vendor CB and the direct dispatch path is unexercised.

### 5.2 The fix design (P1)

File/function/lines: stockparity/tree/hi5622_mgmt_logic.c, himg_build_hcc_mgmt_tx(), after the ctl[HIMG_CTL_COOKIE] line (currently line 203), add [the exact validated lines from build/assoc-build-tree]:

    /* vendor CB: ctl[4] = mpdu_num:7|netbuf_num:1 = 0x01 (one netbuf);
     * ctl[5] = the frame class = the 802.11 subtype (firmware g0-id6
     * handler CA 0x601FC gates on ctl[4]==1 and reads ctl[5]); restoring
     * the fill the Dec-2 rewrite dropped. */
    ctl[4] = 0x01u;
    ctl[5] = (himg_u8)((p->frame[0] >> 4) & 0x0fu);

Add to hi5622_mgmt_logic.h (after HIMG_CTL_USER, line 115): #define HIMG_CTL_TYPE_CLASS 0x04u and #define HIMG_CTL_FRAME_CLASS 0x05u (names only; values are the reference layout). Before/after intent: before = non-vendor CB, all mgmt posts on the CA 0x60860 fallback; after = vendor CB, probe responses on the direct class dispatch (and auth on the same fallback but with the vendor class byte, which the queue manager's 0xC008A branch can special-case).

Expected observable: (1) probe responses still post+complete; (2) the firmware's first-gate/short-frame logs (0x8de/0x972) do not appear for mgmt posts; (3) after a probe post, the smac_gate words entry0+0x40 become non-zero (staged descriptor) and +0x115 returns to 0 - direct evidence the direct path armed the handshake; (4) the tx_status_0x1f3 counter keeps incrementing. Risk: LOW - two derived bytes; no new device write; no change to the fail-closed gates; build is host-side only.

---

## 6. The recommended minimal host-side fix and the fire proof plan

### 6.1 The three-part minimal change (one fire)

**P1 (source, must):** restore ctl[4]/ctl[5] (section 5.2). Rebuild the module exactly as the accepted line does (the 94-param artifact pipeline), record the new sha; the artifact is currently built from /home/shibbityshwab/stockparity/tree (artifacts/hi5622_wifi.stockparity.strip-debug.ko).

**P2 (rung parameters, must):** keep the TX-event/window hot across the client's auth window with the **existing** driver keep-alive: KEEPALIVE_MS=1000, KA_SHAPE=0 (the historic 30-byte auth-shaped frame to DA 02:00:00:00:00:01 through the same g0-id6 builder; hi5622_keepalive.c:44-102). This is the host-side lever REPORT 89.1 proved (the MAC-start/arm supervisor stays alive while TX events arrive) and it posts on the same carrier/leg as the auth answer - if an auth-shaped keep-alive frame completes while the auth answer does not, the difference is the destination/user/state of the answer, not the carrier. Constraints: keepalive interval must exceed frame_gap_ms (default 100); allow_frames=4096 has headroom; the keepalive frames are benign and on-air only while the AP is up.

**P3 (readout, must):** the fire must capture what this decode could not: (a) **full dmesg** to the wave dir (dmesg > $W/dmesg-capture.txt after the client window) - round285's failure to save it is why the central datum is [V-lead]; (b) the complete cfg80211_status "mgmt:" line (grep -a 'mgmt:', not only ap-mlme) giving tx_status_0x1f3; (c) after the client window, the read-only state reads: smac_gate (entry0 +0x40/+0x44/+0x48/+0x114/+0x115/+0x116), the class-5 queue at the band object ([band+0xD78] list, [band+0xD80] count) and the per-class credit byte at [band+class*20+0xDFD] (class 5 -> [band+0xE61]), plus rd_status/rd_dep/hcc_status/h2d_status/ete_dump as in the accepted read pack. All read-only (devmem/bar0 reader); no writes.

### 6.2 What each outcome means

* **Auth 0x01F3 completion appears and the client answers/associates** -> the window/keep-alive hypothesis (H1) is confirmed; the campaign proceeds to association.
* **Auth posts still have no 0x01F3, but the class-5 queue count is >0 and/or the credit byte >1** -> the frames are queued and never fetched (H1(a)); next technique = firmware-side state patch or a second submission/callback (section 8).
* **Auth posts still have no 0x01F3 and the window words are dirty (+0x115 != 0 or +0x40 == 0 after the posts)** -> the CPU0 submit/SMAC handshake did not re-arm (H1(b)/(c)); next technique = firmware-side patch or a host-side re-submit after the probe prime.
* **Auth posts have a 0x01F3 (maybe with a no-ACK status) but the client still times out** -> the frame is on air but the client does not consume it (802.11 header/BSSID/rate issue); next technique = frame-byte audit vs a stock on-air auth response.

### 6.3 Do-not-do / infeasible notes

* Do not try to force the 30-B auth frame into the direct per-class dispatch by inflating ctl[0]: the submit wrapper's consistency gate (0xB85B8, ctl[0]+ctl[2] == frame_len) would drop it (log 0x8dd), and the dispatch's ctl[0] >= 32 gate cannot be satisfied by a real 30-B frame [V].
* Do not add a blind retry of the auth response in the first fire: a duplicate auth response while the first may be in the MAC retry state adds a confound; if needed it is P4 in a later fire (bounded, single re-post after 1 s with no completion) [I].
* Do not read "no completion line" as "no TX": the 0x01F3 report is gated on a firmware-written CB bit (3.7). Always cross-check the class-5 queue/window reads and the client.

### 6.4 Fire proof plan (one attended entry-witness F1b boot)

Preconditions: F1b image identity (box sha **bac39a19544c4d5c**... [V] manifest; the module's own verify only compares RAM against the same file, so the box-side sha read is the image-identity gate); new module with P1; rung parameters AP_MLME=1 MGMT_FILTER=1 KEEPALIVE_MS=1000 KA_SHAPE=0 ALLOW_FRAMES=4096 D2H_KICK_S=2 CLIENT=1 CLIENT_EARLY=1; the client pre-started early (the round285 recipe); full dmesg + cfg80211_status + smac_gate + post-window devmem reads saved under build/linux-kbuild/waves/<round>-a27/; recovery card armed before the cold cycle (hard rule); one cold boot, no retries.

* **PASS (direct-path/prime proven):** >=1 "mgmt TX completion event observed ... syn_id 0x01f3" whose timestamp pairs the two "ap_mlme: AUTH" posts (within ~1 s), **or** the supplicant logs the received authentication response / moves to association ("Trying to authenticate" -> "associated"/EAPOL), and the AP remains in AP-UP state; INVALID gates all pass.
* **PARTIAL:** completions continue for keepalive/probe frames but not for the auth posts; the client still times out; the post-window queue/window reads then decide H1(a) vs H1(b)/(c) (section 6.2).
* **FAIL:** identical to round285 (2 auth posts, no matching completion, client AUTH_TIMED_OUT) with all INVALID gates passing and the keep-alive completions present -> the wall is not the window priming; next technique = firmware-side.
* **INVALID:** AP_START != OK; golden handshake != 0x86807fef/7/2/0xabcd; page_lost > 0; mask != 0x00000000; H2D lane_closed or any refusal; F1b/box sha mismatch; **no entry witness** (lastauth ts == 0 - then nothing about auth can be concluded); no client auth frame delivered to the MLME (auth_rsp_tx == 0); the client off-channel/no scan.

The rung's existing preflight already fails closed on missing params; add a preflight assertion that the "mgmt:" status line and a full-dmesg capture exist before the run is declared VALID.

---

## 7. Honest status: [V] / [I] / [U] and what would overturn the conclusion

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| probe/auth wire differ only in frame len/subtype (CB identical, current module) | [V] | source + artifact disassembly; overturn = a different module than 7abdb3f8 was loaded (box sha check) |
| current module writes ctl[4]=ctl[5]=0 | [V] | artifact code at .text 0x2D4F8-0x2D690; source; diff vs assoc-build-tree |
| pinned g0-id6 handler gates/routing as in section 3 | [V] | FIRMWARE.bin objdump at the quoted CAs; overturn = non-stock/more-patched image than F1b (sha check) |
| probe responses complete today through the fallback queue leg | [V] | round286 dmesg-capture.txt 7/7; overturn = the 7 completions are not for those 7 posts (timing/bodyprefix say they are) |
| the two round285 auth posts produced no completion | [V-lead] | only the Lead's live dmesg read; not in any saved artifact (box rebooted) - overturn = a saved full dmesg surfaces with auth-post 0x01F3 lines |
| no subtype rejection of 0x0B in the handler | [V] | section 3 decode; overturn = an unexamined branch/another CPU handles 0x0B (the decode covers the whole handler body 0x601FC-0x608B8) |
| the failure is TX-window/queue state (H1) | [I] | inference from the timing + the two host-invisible gates; the fire readout decides |
| the CB regression is not the auth discriminator | [V] for code, [I] for effect | handler routing decode; overturn = a saved fire where the unfixed CB yields no completions (not observed) |
| keep-alive priming should keep the handshake hot | [I] | REPORT 89.1 keep-alive proof for the MAC supervisor; the auth-specific window is not directly evidenced |
| F1b TX path untouched | [V] | 89-byte diff + address exclusion + cave decode |

**Residual [U]:** what state the per-class credit [band+0xE61] and the per-link +0x115/+0x40 held at 66.65 s in round285 (no saved read); whether the DMAC completion-report bit (CB+6 bit1) was set for those descriptors; whether the queue manager's class-5 drain even ran for the two auth posts (the frame-post line only proves the H2D announce was consumed, not that the g0-id6 handler reached 0xBFE54). These are exactly the P3 reads.

---

## 8. If the fire shows firmware-side (the staged next technique)

If the P3 readout shows the auth messages were enqueued (class-5 queue count > 0 / credit > 1) but the window words are clean, the wall is the firmware's TX fetch/scheduler state, not the host. Then the staged technique is the **next firmware-side bounded patch** in the same discipline as F1b (PD4 base, fail-closed builder, manifest, independent verify, INVALID set, attended fire):

1. **Candidate patch site A (preferred):** the class-5 queue-drain early-out CA 0xB88E4-0xB88F4 ([band+class*20+0xDFD] > 1 -> skip). A bounded variant that, when a class-5 mgmt node has waited > N drain ticks, forces one drain pass (equivalent to temporarily clearing the credit) would make the auth frame fetchable. Risk is bounded (the queue is 32-deep and ages frames at 39 ticks; the A26-style cap applies).
2. **Candidate patch site B:** the SMAC response-builder wait CA 0x11CA2E-0x11CA50 - e.g. clear a stale +0x115 after the bounded wait instead of erroring out, or re-stage +0x40 from the queued node. Higher risk (it edits the fetch handshake itself).
3. **Candidate patch site C (host-assisted, no firmware patch):** use the keep-alive to submit a dummy frame of the same shape immediately after the auth response, so the auth frame rides the window refreshed by the dummy submission. This is P4 as a rung-only experiment (no rebuild), lowest cost, but it is a correlation-level fix.

The decision between A/B/C is exactly what the P3 readout answers, so no firmware patch should be staged before that fire.

---

## 9. Evidence index / regeneration commands

* Firmware pins: sha256sum /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin build/fw-staged/FIRMWARE.F1b.bin.
* Module pin/artifact: sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko; builder disassembly objdump -d --start-address=0x2d4f8 --stop-address=0x2d694 <ko>.
* Handler/queue/completion disassembly: objdump -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=<CA> --stop-address=<CA> FIRMWARE.bin (e.g. 0x601FC-0x60900; 0xBFE54-0xC016C; 0x52FB4-0x53220; 0x11C964-0x11CC00; 0x91BB4-0x91E40).
* Full-image diff (stock/PD4/F1b): a short python diffs() over the three files; the measured 59/30/89-byte table is section 4.6.
* The [V] completion evidence: build/linux-kbuild/waves/round286-f1b4/dmesg-capture.txt (7 lines), box-out.log (frame-post lines at 41.656/41.791/41.912/42.022 s).
* The [V-lead] round285 datum: the Lead's live-dmesg quote in this session (not saved); the saved build/linux-kbuild/waves/round285-f1b3/box-out.log holds only the last 4 dmesg lines.
* The regression: diff -u /home/shibbityshwab/stockparity/tree/hi5622_mgmt_logic.c build/assoc-build-tree/hi5622_mgmt_logic.c (the 2-line hunk).
* Driver source refs: hi5622_ap_mlme.c:209-237 (hap_tx_mgmt), :594-649 (auth handler), :651-695 (probe handler + "TX PRIME" label), :920-952 (dispatch); hi5622_mgmt_logic.c:158-210 (builder); hi5622_mgmt.c:367-391 (0x01F3 observer), :563-580 (status line); hi5622_keepalive.c:44-116; hcc.c:97-140 (delivery dispatch).

**One-line status.** Decode complete: the auth response is the same g0-id6 carrier/CB as the probes, the firmware pins the current CB to the CA 0x60860 fallback queue leg for both, and the auth-only loss is TX-window/queue state ([I]) whose discriminating reads are now part of the fire; host-side minimal fix = restore the vendor CB fill + keep-alive priming + full readout; one entry-witness F1b fire decides.
