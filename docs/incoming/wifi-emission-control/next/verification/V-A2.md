# V-A2 - adversarial verification of AGENT A2's TrackA-2 capture census + set_mac-once finding

**Verifier:** v-a2 (independent; subagent of the Lead). **Date:** 2026-12-02.
**Scope:** re-derive A2's material claims from the pinned artifacts, never from A2's code or
its /tmp scripts; verdict on the proposed `stock_setmac_once` rung; flag what the implementer
(a5) must know. Host-only: no router contact, no UART, no git, no device write.
**Writes:** only this file, `verdicts-A2.json`, and `tools/v_a2_*.py` under `next/verification/`.

## Pins (verified in place, not copied)

| artifact | pin / check |
| --- | --- |
| stock H2D sampler log | `build/wifi-stock-h2d-census/h2d-stock.log` | sha256 `423ebf26434b926b95f3916753cb59bf2c56b2f10b85be7123a69894e83c186b` (matches census lane LOG-SHA256) |
| vendor host module | `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` | sha256 `de78ec07e46e70ce8befa788a2a5d11d17e80cdea7c2789b721b0be5dcfd9521` |
| vendor firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` | sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`; CA = file offset + 0x40000 |
| our driver tree | `/home/shibbityshwab/stockparity/tree` | 92-param stock-parity module; accepted line pinned in `wifi-stock-parity/evidence/fire-line.txt` |
| A2 deliverable | `next/trackA/A2-captures.md`, `next/trackA/A2-claims.json` | read; NOT trusted; every number below re-derived |

## Method (independent re-derivation)

I wrote my own parser from the log's record-grammar (no census-lane decoder, no A2 script):

* `next/verification/tools/v_a2_census.py` - records, own validity rule, families/keys, aliases,
  per-key bodies, all-0x0073 context, runtime stream, torn geometry, EDCA payloads, per-chip order.
* `next/verification/tools/v_a2_checks.py` - raw all-records key scan (catches hidden/duplicate
  posts), strict torn-config geometry, preamble census, full 0x00F7 body decode.
* vendor host module: `arm-none-linux-gnueabihf-objdump -d` on the pinned .ko (symbols present),
  plus a from-scratch scan of the 4,566 function blocks of `/home/shibbityshwab/vendorassoc/ko25-dump.c`
  for literal-key `hmac_config_send_event` senders.
* pinned firmware: decoded the dispatch tables myself (CA 0x10C23C 217 rows, CA 0x103BF8 88 rows,
  g0 CA 0x10CCFC 40 rows, g2 CA 0x10CC18 19 rows) and disassembled the workers directly with rizin
  (Thumb, CA binding, `-m 0x40000`); the committed Ghidra dump was only used to locate functions,
  never as the evidence.

**Re-derived census (identical to the lane's committed split, so the shared ground truth holds):**
1,129 M records; 332 length-valid + 4 stale-head aliases (g12 id1) + 793 torn; 7 valid families
(g0 id29 181, g0 id1 142, g0 id2 4, g0 id32 2, g0 id12/22/36 1 each); 26 config keys (counts match
A2-C03 exactly); alias content folds onto key 0x00D8 x1 + 0x0127 x3; valid g0 id29 payloads are
147 x (20 x 00 + 40 x ff) and 34 x (20 x 00 + 18 x ff + IEEE-1905 fragment) - A2-C12 holds.

## Claim-by-claim verdicts

| id | verdict | independent evidence + regeneration | comment |
| --- | --- | --- | --- |
| **V1** - key 0x0000 set_mac: once per captured VAP, 4 posts, body mode byte 0; accepted line's set_mac_twice=1 writes u8[mctx+0x3E9]=2 then re-posts | **PASS (wording CORRECTED)** | Capture: raw all-records scan (`v_a2_checks.py rawkeys`) finds exactly **4** complete key-0x0000 records - L76 ts74181 chip7, L77 ts74207 chip8, L165 ts78191 chip9, L167 ts78406 chip11 - one per chip, no hidden/duplicate post for any chip. Bodies: `e81152c5176b0000 / 2c1152180e230000 / 2811527ad7860000 / 181152adc43b0000` -> 6-byte vendor-generated LA MAC (`?? 11 52 ?? ?? ??`) + `00 00`. Vendor sender: `hmac_config_add_vap_mac_addr` (objdump @ko+0x15bf84) generates 6 random bytes, clears bit0-1 of byte0, forces byte1=0x11 byte2=0x52, then calls `hmac_config_set_mac_addr(vap+0xfa8, 8, sp+20)`; on the stack the 8-byte body is the 6 MAC bytes + **2 bytes that are never written**. Firmware worker CA 0x840B4 (table A[17] -> 0x840B5) copies body[0..5] -> [mctx+0x190]+0..5, then branches on `u8[mctx+0x3E9]` (==2 record branch CA 0xF4744, else chain-A CA 0xBD038/0xBC830); it never reads body[6]/[7]. Tree: accepted line `evidence/fire-line.txt` has `set_mac_twice=1`; `hi5622_scan.c hi5622_scan_post_vap_set_mac_twice()` does the RMW host write u32[mctx+0x3E8] byte1=2, reads it back, re-posts the SAME wire/len via `hi5622_frame_post(ctx, wire, len, "vap_set_mac_2")`, waits for the record, restores 0; first-post builder is `{MAC,00,00}` (`hi5622_vap_set_mac.c`). | The captured `body[6]=0` is **uninitialized stack padding**, not a mode/control byte: the branch is selected by the create-time gate `u8[mctx+0x3E9]` (written by the key-0x0064 continuation), not by the 0x0000 body. A2's "2 uninit bytes" is right; its "create-mode body[6]" label conflates two frames. "Exactly once per VAP" is proven for every captured VAP (7/8/9/11) and by the vendor path (one add-path sender, no second-post/gate-write route in the module); the log's 5th AP VAP chip 10 has no 0x0000 record (outside the captured window), so "4 posts" is a capture count, not proof of 4 VAPs. |
| **V2** - 0x0073: 2.4 AP VAPs post {1} directly before key-0x0065 and never {3}; {3} only once (chip 11); this CONTRADICTS the prior stock-parity lane | **PASS (A2 wins; capture-scoped) + count CORRECTED** | All **12** key-0x0073 records in the log (valid+torn; `v_a2_census.py states`): L30 ts69125 chip1 {0}; L35 ts69506 chip0 {0}; **L42 ts69962 chip1 {0} (torn over-read duplicate, len72/total29)**; L44 ts70002 chip1 {0}; L51 ts70380 chip3 {0}; L61 ts70600 chip5 {0}; **L125 ts75675 chip7 {1}**; **L131 ts75675 chip8 {1}**; L160 ts76678 chip8 {1}; **L239 ts81695 chip11 {3}**; L260 ts82843 chip9 {4}; L1298 ts144605 chip10 {1}. Order chip7: L123 0x00D8, L124 0x0069, L125 {1}, L126 0x0065 (same 10 ms sample, line order). Order chip8: L129 0x00D8, L130 0x0069, L131 {1}, L132 0x0065. No {3} exists for chips 7/8 in any valid or torn record. | **Contradiction resolution: the capture supports A2.** The prior lane (wifi-stock-diff REPORT section 0 line 30; TABLES T3 rows 5/5c; inherited by the stock-parity rung) states "{3} at the start and {1} at AP-UP", but its own method says "causal order = the vendor driver code, not the capture's wall clock". I independently confirmed the code path it read: `hmac_config_start_vap_ap` (ko+0x16d8c0) calls `hmac_fsm_change_state(vap,3)` then `(vap,1)`, and start_ap -> `hmac_config_start_vap` -> it. So the prior claim is a **code-derived expectation mislabelled as captured stock behaviour**, not a second measurement that disagrees. It must be relabelled [I]/[V*]. Limits (stated): this log starts at 68.391 s device uptime with the VAPs already created (no 0x0064 anywhere), so a cold-boot FSM 3->1 transition could still occur outside the window [U]; what is disproved is that the captured stock 2.4 bring-up does it, therefore forcing an early {3} on a 2.4 VAP is posting a message this capture never shows. Count correction: A2's C09/2.2 tally of 11 omits the torn duplicate L42; with it the tally is {0}x6, {1}x4, {3}x1, {4}x1 (material claims unchanged). |
| **V3** - 0x0065 body: body[0]=1 and non-zero body[4..7] in 3/4; worker CA 0x46394 stores body[2]->mctx[0x11], body[3]->mctx[0x12], body[4..7]->mctx[0x444], calls CA 0xD4048(ctx, body[1]) | **PASS** | Capture: L126 chip7 `010a0002740c06c000000000`, L132 chip8 `010a00028cda64c300000000`, L1299 chip10 `010a01072c1965c300000000`, L262 chip9 `000a01071700000000000000`. So body[0]=1 in 3/4 (chip9 arg 0); body[4..7] non-zero in 4/4 (0xc0060c74 / 0xc364da8c / 0xc365192c / 0x17). Vendor sender objdump `hmac_config_start_vap_event` @ko+0x15b7fc: 12-byte body from sp+8 = {[0]=arg, [1]=vap[0x0F], [2]=vap[0x11], [3]=vap[0x12], [4..7]=*(u32*)(vap+0x414), [8..11]=0}; arg 1 callers are the AP path (`hmac_start_bss_in_available_channel`), arg 0 the STA paths. Firmware worker (table A[2] -> CA 0x46395; rizin @0x46394): 0x463ec/0x463f0 `ldrb [r5,2]; strb [r4,0x11]`; 0x463f2/4 body[3]->ctx[0x12]; 0x463f6/8 `ldr [r5,4]; str [r4,0x444]`; 0x463fc `ldrb r1,[r5,1]`; 0x463fe `bl 0xD4048` (r0=ctx). | All four sub-claims reproduce exactly. "Host pointer" is right: vendor byte [4..7] is the 32-bit `vap+0x414` field passed by value, and the captured values are kernel addresses. A1's "-zero cookie" summary is wrong for this log (A2-C26 correct). |
| **V4** - 0x00F7: stock side 164-B wire / 136-B body, 8 x 16-B records on the 2.4 GHz VAP too; ours 68-B wire / 40-B body, 2 synthetic records, band-1 only | **PASS** | Capture (`v_a2_checks.py country0073`): 3 posts - L104 ts75450 chip8 (2.4 AP), L172 ts78508 chip10, L226 ts81664 chip11. Wire total 164, body 136. Body = `US` + [2]=0 + [3]=1 + [4]=8 (record count) + 8 x 16-B records at +8 (8+16*8 = 136). All three bodies byte-identical, including the 2.4 VAP's. HCC header byte 3 ("field B") = 8/10/11 = the VAP selector. Ours: `hi5622_desc_table.h` WIRE_LEN=68, BLOB_LEN=40, RECS=2; `hi5622_desc_table.c` plan sets `post = (desc_table==1 && band==1u)` -> band-1-only, 2 synthetic records 0x00800000 (2G) + 0x00800201 (5G); header field B hard-coded 0. | Capture quantity slightly narrower than A2's phrasing: only **chip 8** of the two 2.4 VAPs got a 0x00F7 (chip7 has none in this log), so "on the 2.4 GHz VAP too" holds for one of the two. Content deltas a5 needs if the stock-2.4 replay is implemented: stock count byte [4]=8 (not 2), stock body[3]=1 (ours 0), stock header field B = the posting VAP selector (ours 0), and the 8 records are a real regdomain/channel table - our 2-record synthetic blob is not a byte-subset of it. |
| **V5** - 0x0069 body[3]=0xC3 in all captured posts (stack padding) AND the firmware worker stores it into mctx[0x1D] | **CORRECTED - capture half PASS, worker-destination half FAIL** | Capture: 10 records decode as key 0x0069 (9 length-valid + L146 torn over-read); body[3]=0xC3 in **all 10** (2.4 `0a0002c3`; 5G `0a0107c3`; `0d0107c3`). Vendor sender objdump `hmac_set_mode_event` @ko+0x15b8b4: builds 4 bytes at sp+24, stores only sp+24/25/26 (vap[0x0F], [0x11], [0x12]); sp+27 is the unwritten padding byte before the canary at sp+28 -> body[3] is uninitialized stack (A2 right). Firmware worker (table A[5] -> CA 0x839B5; rizin @0x839B4): 0x839de body[0]->mctx[0x0F]; 0x839e2 body[1]->mctx[0x11]; 0x839e8 **body[2]->mctx[0x12]**; 0x839ec **body[2]->mctx[0x1D]**; the function never reads body[3] (only [r6]/[r6,1]/[r6,2] before r6 is reused as an sp pointer). | **The worker destination is body[2], not body[3].** mctx[0x1D] receives the bandwidth byte (stock 2.4 = 2, 5G = 7), not 0xC3. Our stock-parity rung already posts body[2]=2 on 20 MHz 2.4 (FIRE-RECIPE section 2 readback "body {10,0,2,0}"), so mctx[0x1D]=2 matches the stock 2.4 value; there is **no** body[3]/mctx[0x1D] delta and the proposed `set_mode_pad_c3=1` knob cannot change any firmware state (it changes a byte the worker never reads). The 9-frame count is valid-only; 10 with the torn duplicate. Prior lane wifi-stock-diff TABLES row 4 correctly listed "payload -> mctx[0x0F], mctx[0x11], mctx[0x12], mctx[0x1D]" without claiming a byte; mapping the fourth destination to body[3] is A2's own inference error. |
| **V6** - completeness: every captured (group,id,key) has a named vendor sender or a firmware key-table worker; the only torn-only real key is 0x01EE | **PASS with count correction** | Firmware: I decoded the tables myself - every one of the 26 valid keys and 7 valid families has a worker (e.g. 0x0000 A[17]->0x840B5, 0x0065 A[2]->0x46395, 0x0069 A[5]->0x839B5, 0x0073 A[20]->0x84921, 0x00F7 A[92]->0x45A31, 0x00EC B[10]->0x80FF5, 0x011E B[35]->0xA1A59; g0 id2->0xD6069, id12->0x6494D, id22->0x62D89, id29->0xB568D, id32->0x85631, id36->0xB55E1). Torn-only key 0x01EE -> A[121] 0x4213D. 0x006D absent from both tables; 0x02EA -> B[60] 0x49E55; g2 table (CA 0x10CC18, 19 rows) has no id 0x18 and no id 0x1D. Vendor: my own 4,566-function scan found 262 distinct literal keys sent via `hmac_config_send_event`; every captured key has a named sender (0x00E8/0x01EE via `hmac_config_sync_cmd_common` from `hmac_config_set_sta_pm_on/mode`; 0x07E7 has `hmac_dfs_cac_*`; families each have their named function). | Fuzzy records: torn g0/id1 = 101; with strict geometry (group nibble 0, id byte 1, tag, total==28+dlen, read covers body) **35** carry complete geometry (A2 says 40 - not reproducible, not material), and their keys duplicate the valid set **plus only 0x01EE**. A loose geometry test also yields 0x0054/0x02C1/0x04CE/0x3A27 from stale-head frames (head total=12 etc.) - none has a firmware worker, but they are not real g0-id1 sends. Additional content caveat: only 44/142 valid config-shaped records carry the canonical 8-B token; the rest hold pointer/string residue ("apd.vap3", "upgrade_", "HEARTBEA") - the token is uninitialized in vendor frames, so the lane's validity rule identifies sends but not content cleanliness (A2's section 2.1 "8-B preamble (byte +4=0x01)" is true for 44/142, not all). |
| **V7** - post-AP-start runtime stream is only g0 id29 EDCA + key 0x00D8 AMSDU-MIB + key 0x0127 re-posts (+ the single 5 GHz VAP restart at t=76.214) | **PASS** | `v_a2_census.py runtime` (ts>84391): 213 length-valid records = g0 id29 **175** + g0 id1 **38** (0x00D8 **22**, 0x0127 **5**) + the 11-record P4 cluster; stray list is exactly L1290-L1300 all at ts=144605 (t=76.214): 0x07E7 chip10, 0x07D9 x4 chip9, 0x07E8 x2 (chips 10/11), 0x0052{24}, 0x0069{0a0107c3}, 0x0073{1}, 0x0065 (chip10). No other valid family after t=16 s. | The runtime negative is solid for this capture: no RX-filter/admission/mgmt-subtype message post-start. 0x0127 count nuance: 5 re-posts after the start plus 3 earlier posts (L195/L212/L238, the chip-11 start form only; no 2.4 start form captured) = 8 total. |
| **V8** - soundness of the proposed `stock_setmac_once=1` rung: gate/conditions/refusal basis and whether it actually reproduces the captured stock identity path on the accepted line | **GROUNDED - implement as an interlock + probes, with fixes below** | The captured stock identity path is exactly "one key-0x0000 post with body {MAC[0..5], 00 00}, create gate u8[mctx+0x3E9]=0, no second post, no record". On the current accepted-line code that is **already** the behaviour of `set_mac_twice=0` + `vap_add_body6=0` (defaults are set_mac_twice=0 / vap_add_body6=0; the pinned fire line overrides set_mac_twice=1). The proposed rung therefore adds no wire/device behaviour of its own; its value is (a) failing closed on a contradictory parameter set, (b) an explicit pre-post readback gate, (c) a dmesg trail naming the stock path. That is a legitimate rung and it does reproduce the captured identity path, provided the fire line is changed to `set_mac_twice=0` and the gates below hold. | Conditions A2 lists are all real, existing knobs: `vap_set_mac` (hi5622_scan.c:280), `set_mac_twice` (:2290), `vap_add_body6` (vapstart_frames.c:37), `vap_two_cycle` (:430), `role_temp_write` (:2336). The identity first post builder is `hi5622_vap_set_mac_build()` = body {netdev MAC, 0, 0}. |
## V8 details - what a5 must know (fix list for the implementer)

1. **The rung must not change the default boot.** With `stock_setmac_once=0` (or absent) the
   module must stay wire- and device-access-identical: no new firmware-RAM read/write on the
   default path. The rung's checks belong inside the existing fail-closed set-mac step.
2. **The pin it replaces is the fire line, not the code.** The accepted line in
   `wifi-stock-parity/evidence/fire-line.txt` carries `set_mac_twice=1`; the rung is only
   meaningful when the same fire line carries `set_mac_twice=0`. Refuse (distinct -EINVAL
   message) whenever `stock_setmac_once=1` and `set_mac_twice!=0`, `vap_set_mac!=1`,
   `vap_add_body6!=0`, `vap_two_cycle!=0`, or `role_temp_write!=0`.
3. **"Refuse before any frame" is not achievable inside the set-mac step as written.** In
   `hi5622_scan.c` the key-0x0064 VAP-create frame is posted *before*
   `hi5622_scan_post_vap_set_mac()` is called (the create is what makes the gate readable).
   The parameter-combination refusals can be hoisted to start_ap entry (before 0x0064);
   the gate3e9 probe refusal is necessarily after the create and before the key-0x0000
   frame. Word the guarantee as "before the key-0x0000 frame and before any AP frame", and
   log which frame (if any) was already posted.
4. **Probe validity.** `hi5622_scan_vap_set_mac_probe()` leaves the struct zeroed when
   `!ctx->windows_programmed` or mctx is unresolved; a zeroed probe reads `gate3e9=0`, which
   would pass a naive gate. Require an observed mctx (and `have_object`, already enforced by
   `hi5622_vap_set_mac_precheck()`) before treating gate3e9 as a measurement, and log the raw
   mctx/gate3e9 word (the existing post-read line already prints mctx+gate3e9).
5. **The role-byte condition in A2's text is the wrong byte.** The per-link pointer is
   `u32[mctx+0x4B0]`; the role/beacon-suppressor byte is `u8[per-link+1]` (the
   `role_temp_write` path uses exactly that). If you gate it, test `perlink != 0 &&
   u8[perlink+1] == 0`; `u8[per-link]` (offset 0) is not the field.
6. **Do not write u8[mctx+0x3E9].** The rung is the no-write path. `vap_add_body6=0` is what
   keeps the create continuation's gate write at 0. The capture cannot see mctx[0x3E9); the
   chain-A-only premise is [V*] from the vendor add path (create body byte6=0), not this log.
7. **Do not implement `set_mode_pad_c3` at all** (V5): 0x0069 body[3] is never read by the
   firmware worker; mctx[0x1D] receives body[2], which the stock_parity rung already sets to 2.
   If byte-exact capture parity is still wanted as a cosmetic option, it must be documented as
   a wire-only no-op, never ranked as causal.
8. **stock_parity=1 keeps an unstocked extra in the same boot.** The rung's fire recipe
   (`stock_parity=1 set_mac_twice=0 stock_setmac_once=1`) still forces the early 0x0073{3}
   that V2 shows the captured 2.4 VAPs never post. That is a confound for the identity-path
   test; either accept and state it, or gate the {3} off in a separate rung - do not bundle it
   into stock_setmac_once.
9. **The MAC value is not the stock's.** The captured stock body is the vendor-generated
   locally-administered MAC (`?? 11 52 ?? ?? ??`, per-boot random from
   `hmac_config_add_vap_mac_addr`); our post carries the cfg80211 netdev MAC. The rung
   reproduces the count/mode path, not the stock MAC bytes - do not copy the captured LA MAC.
10. **PASS readback** should require, besides the client's unicast auth (hostapd
    `authenticated` and/or `g1 id 0x0d > 0`): the existing post-read line shows
    `gate3e9==0` and one chain-A pair programmed, and the dmesg must contain **no**
    `set_mac_twice`/second-post line and no firmware-RAM write line. The rung is a retest of
    round 247's invalidated single-post negative, so it needs a boot where the class-A
    condition is shown absent first (bench gate, human-attended).

## Prior-lane / A2 statements that fail re-derivation

1. **A2-C10 / C4 firmware destination**: 0x0069 body[3] is not stored anywhere. Worker CA
   0x839B4 stores body[2] into mctx[0x12] **and** mctx[0x1D] (instruction 0x839e8 and
   0x839ec); body[3] is never read. Consequence: no mctx[0x1D] delta exists on the
   stock_parity rung (both sides end at 2 for 2.4/20 MHz); `set_mode_pad_c3` is groundless.
2. **A2-C09 / section 2.2 count**: 11 vs my 12 key-0x0073 records (torn over-read L42
   omitted from A2's tally). Same class for 0x0069 (A2 9, log 10 with L146).
3. **A2 section 1.3 count**: "40 torn complete-geometry records" - independent strict rule
   gives 35; only the material part (torn-only key 0x01EE) reproduces.
4. **A2 section 2.1 token description**: "8-B preamble (byte +4 = 0x01)" is only true for
   44/142 valid config-shaped records; the token is uninitialized vendor memory in the rest.
   The validity rule still identifies real sends, but token content must not be interpreted.
5. **A2's 0x0073 count/destination wording** in the answer paragraph and C3 is otherwise
   correct, but "{3} never" must be read as "never in this 86.5 s capture": the prior lane's
   {3} is a real vendor code path (`hmac_config_start_vap_ap` -> change_state 3 -> 1);
   whether a cold boot posts it is [U]. The prior claim fails as a *captured* datum, not as a
   description of the vendor source.
6. **wifi-stock-diff TABLES row 4** lists the 0x0069 destination fields without naming the
   source bytes; A2 mapped the fourth destination to body[3]. The lane text itself is not
   wrong, A2's byte attribution is.
7. **V1 wording**: A2's "create-mode body[6]=0" for key 0x0000 conflates the 0x0000 body
   (6-byte MAC + 2 uninit pad bytes) with the key-0x0064 create body (whose byte6 is the
   create-mode gate source). The capture/experiment conclusion is unaffected.

## Limits of this verification

* The log is a 10 ms sampler with 70% torn reads and starts at 68.391 s device uptime; it
  contains no 0x0064 VAP-create and no client association. Valid counts are lower bounds;
  absence of a message in the window is not a proof about other boots (0x0073{3}).
* "chip" (HCC header field B) is the firmware VAP selector; the 7/8 = 2.4 GHz AP mapping is
  inherited from prior lanes (the bodies - 0x0124 {0,1,6,0}, 0x0052 0x07, SSID Cudy-1C73 -
  are consistent with it).
* Firmware worker semantics are instruction-level from the pinned FIRMWARE.bin; field
  consumers beyond the stores verified here remain [U].
* No device access of any kind; this report settles the host-side evidence only.

## Regeneration (host-only, read-only)

```
sha256sum build/wifi-stock-h2d-census/h2d-stock.log
# 423ebf26434b926b95f3916753cb59bf2c56b2f10b85be7123a69894e83c186b

VER=opensource/docs/incoming/wifi-emission-control/next/verification/tools
python3 $VER/v_a2_census.py header validity families aliases keys states runtime tornkeys edca
python3 $VER/v_a2_checks.py rawkeys torn preamble country0073
python3 $VER/v_a2_census.py timeline     # per-chip ordered bring-up

# vendor module (symbols present in the pinned ET_REL)
OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
$OBJ -d --disassemble=hmac_config_add_vap_mac_addr rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
$OBJ -d --disassemble=hmac_config_set_mac_addr     rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
$OBJ -d --disassemble=hmac_config_start_vap_event rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko
$OBJ -d --disassemble=hmac_set_mode_event         rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko

# pinned firmware: dispatch tables + workers (Thumb; CA = file offset + 0x40000)
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
rizin -q -b 32 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 \
      -c 's 0x46394; pd 120' $FW        # 0x0065 worker
rizin -q -b 32 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 \
      -c 's 0x839b4; pd 400' $FW        # 0x0069 worker
rizin -q -b 32 -a arm -e asm.arch=arm -e asm.bits=16 -e io.va=true -m 0x40000 \
      -c 's 0x840b4; pd 140' $FW        # 0x0000 worker
# table A/B row for a key (python struct, <HHI, 8-byte rows)
python3 -c "import struct;d=open('$FW','rb').read();B=0x40000;A=[struct.unpack('<HHI',d[0x10C23C-B+8*i:0x10C23C-B+8*i+8]) for i in range(217)];[print(hex(r[0]),hex(r[2])) for r in A if r[0]==0x69]"

# accepted line pin
cat opensource/docs/incoming/wifi-stock-parity/evidence/fire-line.txt
```

## Files

| file | content |
| --- | --- |
| `V-A2.md` | this verification |
| `verdicts-A2.json` | machine-readable verdicts (one per claim + rung) |
| `tools/v_a2_census.py` | independent census parser used above |
| `tools/v_a2_checks.py` | raw all-record key scan, strict torn geometry, preamble census, 0x00F7 decode |
