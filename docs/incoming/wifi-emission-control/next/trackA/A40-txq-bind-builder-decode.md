# A40 - post-A39 wall: the SMAC bind window (H5) and the HAL request builder (H12), decoded against the round293-a38/A39 fire

STATUS: host-only Phase-A40 decode of lane wifi-emission-control, TrackA. No router/SSH/fire/device
contact; no driver-tree, fire-script, patch or firmware edit; no commit. This is the only file
written. Inputs: pinned firmware FIRMWARE.bin sha256
7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b, vendor module
hi5622v100_wifi.ko md5 1745ef77e728c411cef1921af3dc8731, the accepted A37/A39 driver tree
/home/shibbityshwab/stockparity/tree, and the VALID fire pack
build/linux-kbuild/waves/round293-a38/ (fire.log; a28/{dmesg,h2d_status,data_tx_status,
dp_tx_status,dp_rings,dp_txq_table}.txt). CA convention throughout: CA = file offset + 0x40000
for the CPU0 image (file 0x0..0xD7BC3); the SMAC ITCM/DTCM halves start at file
0xD7BC4/0xE252C and are not used here (trackC C1-writer.md sec. 0).

Grades: [V] re-derived here from a named file/command; [V*] committed prior-lane datum cited,
not re-derived; [I] inference; [U] unresolved (needs a runtime read or SMAC-side decode).

---

## 0. THE ANSWER (one paragraph)

The fetch does not stop in the place the A38/A39 packets named. H12 is not opaque and is not a
missing RAM blob: CA 0xB80D8 is a 20-byte thunk in the pinned image that tail-calls
[CPU0 hal_ctx(0x001747C4)+0x150], and the boot init at CA 0x5B426 (called from CA 0x48442)
installs that slot with CA 0xEC8A8, which is inside FIRMWARE.bin and is fully decodable
(section 3). H5 is not a missing host write: the 0x564 + 0x40*user value is an operand of the
SMAC IPC command block built by FUN_0004986c - it is not a host-DRAM row, the vendor host
writes no such row, and no decoded firmware path reads host table+0x5A4 (section 2). The one
*measured* anomaly that the A39 fire read as 'vap+0xdf0=0x00' is an address error in the
witness: FUN_000A4FC8's literal is 0x0015CA08 (bytes 08 ca 15 00), not 0x001508CA, so the
VAP-0 schedule bytes are at CA 0x0015D7F8/9 - the driver read 0x001516B8 and printed unrelated
BSS (section 1). The fetch therefore stops at one of exactly two places, and both are now
decidable with read-only witnesses that do not need a new fire idea: (i) the firmware never ran
the id 0x23/0x22 handlers (H2D delivery/dispatch; corrected vap words stay 0 and the id 0x22
handler counter 0x001675B0 stays 0), or (ii) the handlers ran but FUN_0008F120's HAL builder gate
(req+0x22 & 0x3f80)==0 silently skipped submission because the class-1 data sub-builder (CA
0xEF2A8) could not fill the per-STA rate-context field from the firmware user/VAP rate tables -
the H2 residual. The A39 evidence proves only that two H2D frames were *sent*; it does not prove
the id 0x23 store happened, and it does not observe the request gate at all. Both possibilities
produce the identical external symptom (rptr 0), and the new witness set separates them
(sections 5 and 7).

---

## 1. Corrections to the A38/A39 decode that change the wall reading [V]

Three literal-pool values were transposed by reading objdump halfword columns as one 32-bit
value. Re-derived with xxd at the exact literal-pool file offsets:

| item | A38/A39 value | correct value | how proven | consequence |
| --- | --- | --- | --- | --- |
| VAP array base (FUN_000A4FC8 ldr r0,[pc,#12] @ CA 0xA4FE6, literal @ CA 0xA4FF4) | 0x001508CA (A39-readout.txt; h2d_send.c:77-78) | **0x0015CA08** (bytes 08 ca 15 00) | xxd -s 0x64FF4 -l 8 FIRMWARE.bin => 08ca 1500; FUN_000A4FC8 mla r0,r1=0x1b68,r3=idx,r0 | VAP0 +0xdf0/0xdf1 are at **CA 0x0015D7F8/0x0015D7F9**, not 0x1516B8/9. The A39 u32 at 0x1516B8 and its bytes[2:3] are unrelated BSS: **both A39 read values 0x00/0x00 are not evidence about the id 0x23 store** |
| per-VAP/per-band scheduler state table (id 0x22 handler literal 0x8F718; FUN_0008F120 literal 0x8F428) | 0x001A75AC (A38 sec. 3.5) | **0x001675AC** (bytes ac 75 16 00) | xxd -s 0x4F718 -l 8 => ac75 1600; same at 0x4F428 | the runtime state/counter block is 0x1675AC, readable, and it is the decisive witness (section 3.4) |
| direct-request flag (id 0x22 handler literal 0x8F714) | 0x001A8478 | unchanged 0x001A8478 | xxd -s 0x4F714 -l 8 => 7884 1a00 | the A39 read of CA 0x1A8478 = 0 is valid: the firmware direct (user,tid) path was OFF, so id 0x22 ran the FUN_0008F120 scheduler path |

The handler mapping, payload semantics and the (req+0x22 & 0x3f80) gate itself are correct and
were re-checked below.

---

## 2. H5 - the bind window, the host TXQ row, and the ring hand-off

### 2.1 The bind path does not touch host DRAM [V raw decode]

FUN_0008D19C (per-user SMAC bind, called by the id 0x22 handler; raw CA 0x8D19C-0x8D2B0) builds
the bind command and then calls the HAL callback:

* picks the highest set bit of the 4-word firmware authuser bitmap (base 0x00170E28+0x6F8),
  user index vs [+0x6E8] count;
* chip_obj = chip*0x252C + 0x00167954; TXQ devVA at chip_obj+0x2524 (the host table devVA
  handed over by H2D g0 id1 key 0x0320), translated by FUN_000BC14C;
* FUN_0004986C(TXQ_devva, 0, chip_obj, 0, (0x564 + 0x40*user) & 0xffff, 0);
* on success calls [hal_ctx(0x001747C4)+0x14c] = CA 0xECB58 (slot installed by the boot init,
  section 3.1).

FUN_0004986C (CA 0x4986C) re-derived: it translates both pointer args with FUN_000EE394, then
writes a **SMAC IPC command block**: cmd[0] = smac(TXQ_devva), cmd[4] = smac(chip_obj),
cmd[8] = (cmd[8] & ~0xffff) | value16 (0x498C6-0x498DA), rings the block doorbell bit
cmd_ctrl+4 |= 2 (0x498DC-0x498E6), then waits/handles completion. **The 0x564 + 0x40*user word
is the command operand in the SMAC address space; it is not a write into the host TXQ
allocation, and nothing in the CPU0 image reads a host 0x564 row.**

FUN_000ECB58 (the +0x14c callback body) is host-side bookkeeping for the bind result: it walks
the 146-entry firmware user table (base byte at CA 0x16EC0 area), compares an array passed in
r0+16 with firmware user ids, looks each up with FUN_000D6A1E, calls FUN_00052FB4 then
FUN_0006ADCC(user,bit) for the 8 bits. It also does not read a host 0x564 row.

### 2.2 Missing-words table (what the decoded bind/submit/fetch path reads vs what we write) [V]

| offset / word | meaning / who reads it | vendor host value/source | our A37/A39-line value (fire) | consequence |
| --- | --- | --- | --- | --- |
| host TXQ table devVA (firmware chip_obj+0x2524, global DAT_0008d198) | base of the 0x2524 B host TXQ table; reader FUN_0008D18C; count reader FUN_0008D338 | H2D g0 id1 key 0x0320 (hmac_txq_table_addr_sync @ 0x1AF00) | txq_addr_sync sent=1, txq_sent=1; table 0x84508000 | **written, hand-off complete** |
| 12-byte MSDU cell CA 0x01060850 + 12*(tid + 8*user) = {ring_devva, wptr, rptr} | ring-empty FUN_0008D2E6; the SMAC writes rptr on fetch | device RAM; host writes devVA+wptr | u0t0 {0x8450b000,0,0}; **u1t0 {0x841a5000,4,0}** (dp_tx_status.txt:7, dp_rings.txt:31) | ring+wptr published; **rptr frozen 0 = no fetch** |
| 8-byte ring entries {buf_devva, ctl} in the per-TID host ring | the SMAC ring walk after a request | host ring push | 4 entries user1/TID0 (posts=4; data_tx_status.txt:3) | **written** |
| TXQ row 0x524 + 0x40*user: u16 count @ +0x00+2*tid, u16 start-SN @ +0x10+2*tid, u32 bytes @ +0x20+4*tid; row timestamp u16 @ table+0; bitmap byte @ table+0x10+user | count: FUN_0008D338 (raw 0x8D3AC-0x8D3C0: +user*0x40, addw #0x524, ldrh [.., tid*2]); start-SN/bytes/bitmap: no decoded reader; timestamp: vendor parity only | hmac_update_user_tid_txq_table @ 0x1B294: one add-pair #0x520+#4 -> 0x524; stores count, sn, bytes, bitmap as above (A38 sec. 3.3 re-read) | dp_txrx_txq_publish() (dp_txrx.c:545; dp_txrx.h:283-291) writes the same; fire u1t0 count=4 (dp_tx_status.txt:9), start-SN/bytes 0, ts 0x7a2a | **written; the count the firmware count reader reads is correct (4). Not the stop.** |
| 0x564 + 0x40*user window | **only operand of the SMAC bind command** (FUN_0004986C value16); meaning in SMAC space [U]; no CPU0 reader; no vendor-host writer | vendor has no 0x564/0x520 immediate in any TXQ path (A38 sec. 3.3 re-verified: hmac_update_user_tid_txq_table only 0x524 stores) | n/a (host cannot express this operand) | **not a host-side missing word (H5 refuted as host gap). A shadow write at table+0x5A4 cannot reach the SMAC command operand and is not read by any decoded path.** |
| firmware RAM vap+0xdf0 / vap+0xdf1 | FUN_0008F120 precondition (must be 1) / loop bound (request count) | set only by H2D g0 id 0x23 handler CA 0x8D4BC | **A39 witness read the wrong CA**; corrected address 0x15D7F8/9 | **unmeasured until the corrected read; first decider** |
| CA 0x001A8478 firmware direct-request flag | id 0x22 handler: if byte==1 also issues FUN_0008DCD0(dst,vap,u16 payload[4..5],payload[3]) | host cannot write | fire read: **0x00000000** [V] | direct (user,tid) path OFF; id 0x22 used the scheduler path - consistent with our payload |
| HAL ctx 0x001747C4+0x150 (request builder fnptr) | thunk FUN_000B80D8 | firmware boot init, not host | installed at boot (section 3.1) | not host state |

**H5 verdict:** [V] no host word is missing for the 0x524 row, the bitmap, the timestamp or the
hand-off; [V] the 0x564 operand has no host writer in the vendor either and is a SMAC command
operand, not a host-table row; [U] what the SMAC does with it. H5 can only be tested SMAC-side
(decode the SMAC ITCM command handler, file 0xD7BC4.. at the SMAC-local handler address) or
with a runtime SMAC context dump - **not by shadow-publishing host DRAM.**

---

## 3. H12 - the HAL request builder is in the image: CA 0xEC8A8 [V]

### 3.1 Where the 'RAM-resident' builder really comes from

* CA 0xB80D8 is a **thunk in FIRMWARE.bin** (file 0x780D8): push {r4,lr}; ldr r4,=0x001747C4;
  ldr.w r4,[r4,#0x150]; cbz r4,err; bx r4 (raw 0xB80D8-0xB80F6). The slot is CPU0 BSS
  (firmware RAM), but the **body is installed by the firmware itself**:
* boot init **CA 0x5B426** (called from CA 0x48442; HAL ctx loaded with ldr r4,=0x001747C4 @
  0x5B43C) installs the HAL ops table. Installed slots (callee CA, Thumb bit stripped):
  +0x14c=0xECB58, **+0x150=0xEC8A8**, +0x154=0xED294, +0x410=0xED324, +0x260=0xEDCAC,
  +0x280=0xECA9C, +0x148=0x6ADCC, +0x158=0xFB492, +0x15c=0xF82AC, +0x16c=0xFA894,
  +0x174=0xFB734, +0x178=0xF9374, plus the log/lock/utility slots (+0x004, +0x044, +0x070,
  +0x0b8, +0x0d4, +0x0e4, +0x0e8, +0x190, +0x194, +0x198, +0x1e4, +0x1f4, +0x1f8, +0x1fc,
  +0x24c, +0x25c, +0x2c4, +0x2e0, +0x2f0, +0x300, +0x30c, +0x320, +0x3f8, +0x408, +0x414).
  The install is unconditional boot code.
* Consequence: **no vendor blob, no runtime RAM dump and no Ghidra seed is needed to read the**
  **builder**. H12 as worded ('body must be recovered from a vendor blob') is **refuted [V]**.
  Only live *values* (user/VAP/rate tables) need a runtime read, and those are covered by the
  read-only witnesses below.

### 3.2 The builder FUN_000EC8A8 - decoded (raw CA 0xEC8A8-0xECA2E)

Signature from both callers: builder(chip, band, req, &status) (r0..r3). Flow:

1. **arg validation**: ok only if chip == 0 && band <= 1; else log 0x15A, return 0x8B2D (100).
   Both callers pass r0 = u8[chip_ctx+2] / u8[vap+0xd6c] (chip 0) and r1 = band
   (chip_ctx[+0x4b0][1] in FUN_0008DB28; u8[vap+0xd6d] in FUN_0008F120).
2. req reset: u8[req+0xb]=0; u8[req+0xc]=band; then the **class select**: sel = req[+2] & 3;
   1/2/3 remapped (2->3, 3->2, 1->1); 0 takes the per-band default
   u8[0x001A6C18 + 4*band + 2]. The class sub-builder is looked up in the static table
   **CA 0x11674C** = 8 x {u32 selector, u32 Thumb fn}: {0->0xF0928, 1->0xEF2A8, 2->0xF07DC,
   4->0xEFBF0, 6->0xF063C, 3->0xF08B4, 5->0xF085C, 7->0xEC7BC}. The sub-builder is called
   (0, band, req, status).
3. **the gate input**: after the sub-builder the builder evaluates u16[req+0x22] & 0x3f80
   (0xEC96A-0xEC970), the same field both callers test after the builder returns. **The
   sub-builder owns bits 7..13**: selector 1 (CA 0xEF2A8, the data-rate filler) clears them
   on entry (bfc r3,#7,#7; 0xEF2D0-0xEF2D4) and fills them only after a per-rate-state walk:
   helper FUN_000EE4D4 writes bfi r3,r1,#7,#7; strh r3,[req,#0x22] (0xEE5DA-0xEE5E2). If no
   rate class matches, the bits stay **0**. Selector 7 (CA 0xEC7BC) also writes them
   (0xEC7D8-0xEC7DE, clears).
4. if the gate passes: per-band 12-bit sequence counter at RAM 0x001A6C18+4*band (increment
   bits[11:0] only), written into req dword0 bits[15:4] (0xEC978-0xEC994) and req[+0xb]; then
   user = u16[req+0x92] & 0xfff -> FUN_00094728 user-object; null -> log, return 100;
   user-object [+0x1d] -> FUN_000BC5D6 band-object check; if u8[user+0x22] == 10 sets req+0x27
   bits[2:1]; optional u16[req+0xe] = [r7] when CA 0x17011F byte is set; release; return 0.

### 3.3 The scheduler FUN_0008F120 and where a request can be lost silently (raw 0x8F120-0x8F434)

* entry guard: u8[vap+0xdf0] == 1 else log 0x394 and return 0 (no request at all);
* optional direct per-peer request when vap+0x1ad4 != 0 && vap+0x1ad6 == 1;
* allocates a 0x310 request (FUN_000BF128); failure sets bit 0x2 in the band-state word;
* loop bound = u8[vap+0xdf1]; per iteration: memset(req,0,0x310), builder(...), then:
  - builder returns nonzero -> band-state word |= 0x4 (log 0x375);
  - **gate (u16[req+0x22] & 0x3f80) == 0 -> skip to loop-continue: NO status bit is set**
    (0x8F2CE-0x8F2D6 -> 0x8F378). This is the silent path.
  - gate passes: FUN_000B7474(req) (HAL +0x154 thunk); optional flags from u8[vap+0x64];
    user=FUN_000D6A1E(req[0x92]&0xfff); peer=FUN_000961B6(vap,req[0x2d],user) (null -> |=0x8);
    submit FUN_000B89C4(vap,peer,user,req) (nonzero -> log 0x34F, no bit); submit 0 -> band
    counter ++ and band-state word |= 0x1 (0x8F3B2-0x8F3C8).
* **read-only state words** (runtime, CPU0 BSS, initialized by HAL init): base CA 0x001675AC,
  per-band block = base + 0x10*band: +0x00 = successful submit count; +0x04 = id 0x22-handler
  run count (handler does [0x1675AC+0x10*payload[0]+4]++ and [+8]=1, CA 0x8F6F8-0x8F70A);
  +0x08 = handler seen flag; +0x0C = scheduler state bits {0x1 submitted; 0x2 alloc fail;
  0x4 builder error; 0x8 user-object missing; 0x20 band/peer-list error}. A gate failure
  leaves this word **0**. This block is the decisive witness.

### 3.4 What host-side state the builder needs (the H2 residual, now precise)

The class-1 data sub-builder (CA 0xEF2A8) only fills the gate bits when **all** of the
following firmware-internal lookups succeed (raw 0xEF2A8-0xEF462):

1. FUN_000EF150 (band/tx object) returns nonzero - a failure returns 0 *silently* (sub-builder
   returns success with the gate bits still 0);
2. VAP object u8[vap+0x144c] in 1..3 (per-VAP rate-family state);
3. for one of the 8 rate classes in table CA 0x10B315 ({7,6,5,4,2,1,3,0}), FUN_000EE49C
   (user/rate lookup via FUN_0008D18C + FUN_00052DC8) returns nonzero and the per-(chip,band,
   rate) validity byte at approx CA 0x1A7D10 + 8*(0x70*chip + 0x38*band + rate) + 0x81E is 1;
4. VAP per-group byte u8[vap + 0xdfd + 0x14*group] <= 1 (group from the rate class);
   then FUN_000EE4D4 writes the gate bits from the user/rate context.

These tables are populated by the firmware per-STA user_cfg family the A37 line installs
(0x07D7/0x07D1/0x07D5/0x07D3/0x07D4; the fire A37 GATES line reads the nrates cell
b29=0x0c). [V offsets / I cause]: A37 proves *nrates* was written; it does not prove the
per-rate validity byte, the per-VAP +0x144c state or the +0xdfd group bytes were populated for
this peer, and the A39 fire cannot tell because it never observed the gate. This is now a
narrow, readable question - see the A40 witness set.

---

## 4. id 0x23 / id 0x22 payload and order analysis [V]

### 4.1 Handler payload reads (re-derived raw)

* id 0x23 handler CA 0x8D4BC: payload = FUN_000409EA(msg)+12; log payload[0..2];
  vap = FUN_000A4FC8(byte[msg+1]>>4, payload[2]) (requires dst==0 and payload[2]<2);
  vap[0xdf0]=payload[0] (CA 0x8D508), vap[0xdf1]=payload[1] (0x8D50C); calls FUN_000A5054
  and FUN_0008D400 (debug/log). payload[3] is not read. Our frame payload {01,01,00,00} is
  the vendor shape: vendor hmac_cfg_tx_sched_switch builds payload[0]=req[0] (schedule enable),
  payload[1]=req[1] (request count), payload[2]=tx_sched[6] (VAP index) - exact code at vendor
  0x1B8B0-0x1B9A0 (hcc_msg_alloc(4), memset, three stores). **[V vendor payload]**
* id 0x22 handler CA 0x8F668: dst=byte[msg+1]>>4; bind FUN_0008D19C(dst); flag
  u8[0x001A8478]: if ==1 -> FUN_0008DCD0(dst, payload[0], u16 payload[4..5], payload[3])
  (direct user/tid request); then vap = FUN_000A4FC8(dst,payload[0]); if payload[2]==1 it
  forces vap[0xdf0]=1 for the scheduler pass (saves/restores it); FUN_0008F120(vap); per-VAP
  counter table 0x1675AC+16*payload[0]: [+4]++, [+8]=1. payload[1] is never read. Our payload
  {00,00,01,00,01,00,00,00}: [0]=VAP0, [1]=0, [2]=force=1, [3]=tid0, [4..5]=user1. With the
  fire 0x1A8478 read **0** the [3..5] bytes are ignored - harmless. Vendor notify payload (CA
  0x1ADC0): payload[0]=hmac[6] (chip), [1]=0, [2]=tx_sched[0x152], bytes [3..7] are
  **memset 0** - **the A39 residual note 'vendor payload[3..5]=0' is confirmed [V]**; for exact
  vendor shape set payload[3..5]=0 too (the direct path is unnecessary while 0x1A8478==0).

### 4.2 One-shot vs per-push [V vendor + U our effect]

The vendor does **not** send the notify once. hmac_tx_schedule_notify (0x1B4CC) gates on
u8[tx_sched+0x150]!=0 and the message is emitted by the helper at 0x1ADC0;
**hmac_check_tx_sched_notify (0x1B528) has six call sites** in the module (0x1B6EC, 0x1BA1C,
0x1BB5C, 0x1BCAC, 0x1C1AC, **0x1C5F8** - the TX-completion/ring-push path that also does
hmac_update_user_tid_txq_table, A38 sec. 3.5). So vendor semantics = switch once when the
schedule is enabled + notify **after every ring push/TX completion** (and on some state
re-checks). Our A39 line sends one notify after the *first* user-keyed post and one retry; the
fire shows the retry was refused by the announce-inflight gate (dmesg 66.172205) and the single
delivered notify is at 66.712882, ~0.56 s after the switch, i.e. after some but not all four
posts. **A single notify can only cover the entries present at its moment; it cannot be**
**sufficient once later posts arrive.** However, the first request would still fetch the entries
present then - rptr 0 means even that request never reached the SMAC, so per-push is a
*necessary-but-not-sufficient* fix, not the explanation of rptr=0 by itself.

---

## 5. Ranked hypotheses with refutations

| # | hypothesis | grade | evidence / refutation | the read that decides it |
| --- | --- | --- | --- | --- |
| **H2R** | the id 0x23/0x22 handshake WAS processed, but FUN_0008F120's HAL builder gate (req+0x22 & 0x3f80)==0 silently skipped submission because the class-1 data sub-builder could not fill the per-STA rate/context bits from the firmware user/VAP rate tables (A37 family installed only part of the state, or the notify raced it) | **LEADING [V decode / I cause]** | builder + sub-builder decoded (sec. 3.2-3.4); gate failure sets no status bit; A37 proves only the nrates byte; A39 never read the gate; corrected vap address not yet read | corrected CA 0x15D7F8/9 = 1/1, CA 0x1675B0 (handler counter) >= 1, CA 0x1675AC = 0, CA 0x1675B8 = 0 -> **H2R confirmed**; then decode the rate-input population vs the A37 0x07D5/0x07D1 bodies |
| **H4b** | the two H2D frames were *sent* but never *dispatched/processed* by the CPU0 firmware (carrier consumed != handler ran), so vap+0xdf0 is still 0 and FUN_0008F120 returns immediately | **OPEN, co-leading [V frames sent / U effect]** | fire proves host-side commit+consumption only (h2d_status frames_sent=5; dmesg CONSUMED); the A39 'vap+0xdf0=0x00' is the address error of section 1; our delivery path works for g0 id1 (A28/A30/A37) but that table/handler class differs from the g0 id23/id22 async dispatch | corrected vap words 0/0 and 0x1675B0=0 -> H4b confirmed; next decode is the CPU0 H2D dispatch path for group 0 + the announce handshake (does the ETE announce reach the CPU0 dispatcher for async messages?) |
| **H3N** | notify cadence/one-shot is the sole cause | **REFUTED as sole cause [V/I]** | vendor sends notify per push/completion (sec. 4.2), so more notifies are needed *in addition*; but a delivered first notify should have produced at least one request; rptr=0 means the first request never reached the SMAC | - (still a required fix, not the explanation) |
| **H5H** | the 0x564+0x40*user SMAC bind window is a host missing write / a host-table row gating the fetch | **REFUTED as host gap [V]** | sec. 2.1-2.2: operand of FUN_0004986C's SMAC IPC command; vendor host has no such writer; no CPU0 reader; the builder/scheduler never read a 0x564 host row | only relevant if H2R/H4b are cleared and the submit count >0; then it needs a SMAC-side decode of the command handler in ITCM (file 0xD7BC4..), not a host shadow write |
| **H12O** | the HAL builder body is missing/outside the pinned image and rejects the request | **REFUTED [V]** | the body is CA 0xEC8A8, installed at boot by CA 0x5B426, entirely inside FIRMWARE.bin; decode complete (sec. 3.2) | - (only live *values* remain unknown) |
| **H12E** | builder error: sub-builder hard error | LOW [I] | would set state bit 0x4; builder only hard-errors on arg validation (chip!=0/band>1) or user-object null after the gate; the class-1 pre-check failure returns *silently*, which lands in H2R not H12E | CA 0x1675B8 & 0x4 |
| **H6** | submit/HAL+0x154/SMAC request-walk failure after a valid gate | LOW [U] | submit path decoded (FUN_000B89C4 result 0 -> counter++); a nonzero submit only logs (no bit) | CA 0x1675B8 & 0x1 and CA 0x1675AC > 0 but rptr unchanged -> then SMAC-side |
| **H13/H3** | mgmt/4-way class encoding, 11-28 datum | NOT IN PATH until a request exists | nothing to say | - |

---

## 6. Minimal fix specification (driver-only, default-safe)

**P0 - witness correction (read-only, REQUIRED for round294; no functional change):** in
h2d_send.c / hi5622_hcc.h / hi5622_data_tx.c:
* H2D_TX_SCHED_VAP_DF_WORD_CPU 0x001516b8 -> **0x0015d7f8**; decode df0 = dfw & 0xff,
  df1 = (dfw >> 8) & 0xff (not bytes 2/3);
* add H2D_TX_SCHED_STATE_CPU = 0x001675ac and print the four u32: submit=.., handler_runs=..,
  handler_flag=.., state=0x%08x;
* keep the existing SKIPPED behaviour when the windows are not ready (do not guess);
* keep CA 0x001A8478 (its read is valid and important).
P0 makes the A40 fire classification exact without touching the accepted line (read-only).

**P1 - the functional lever (only under data_tx_kick=1; accepted line unchanged at 0):**
replace the A39 one-shot kick with vendor-parity cadence:
* after association/ctx+TXQ hand-off: send the g0 id 0x23 switch **once per association**
  (payload {01,01,00,00}; exact vendor shape);
* after **every** user-keyed DP-ring post + TXQ publish: send g0 id 0x22 (payload
  {00,00,01,00,00,00,00,00} - bytes 3..5 zero for vendor parity, or
  {00,00,01,00,01,00,00,00} only if CA 0x1A8478 is read as 1; both are decoded-safe);
* stop notifying once the user-1 cell rptr > 0 or 8 notifies were sent this load; keep all
  existing gates/budget (h2d_send_budget=8); default data_tx_kick=0 inert.
New parameter data_tx_notify_mode: 0 = A39 one-shot (default), 1 = per-push; params 102 ->
103, build gate EXPECT_PARAMS 103. This is the only change that can fix the *race* (notify
before the user/VAP/rate context is complete) without guessing H2R fields.
**Not recommended in this fire:** H5 shadow publish (table+0x5A4) - refuted as a host gap
(sec. 2.2); keep it only as a documented fallback if a submit-count >0 with rptr 0 is measured.

**P2 - only if the A40 fire confirms H2R:** next decode target is the class-1 rate-input
population (user_cfg bodies vs the fields read at CA 0xEF2A8: vap+0x144c, the per-rate validity
byte near CA 0x1A7D10..+0x81E, vap+0xdfd+0x14*group, and FUN_000EE4D4's user/rate lookup), a
targeted re-read of the A37 0x07D5 rate body and 0x07D1 protocol bytes against the vendor
builder structure - not a new H2D message hunt.

---

## 7. Fire plan round294-a40 (owner-side; this report does not fire)

**Line:** the A39 line exactly (F1b image, rung lineage round293-a38, module params 103 deploy)
+ data_tx_kick=1 data_tx_notify_mode=1 data_tx_user=1 ap_mlme_user_cfg=1 h2d_send_budget=8.
One attended cold boot, one module load, no rmmod, recovery door armed, UART read-only, bench
link PASS. Keep the A28/A30/A33/A35/A37/A39 gates and verdict blocks; no fire-script edit is
proposed here (owner applies the wrapper/rung pins for the new module).

**New read-only witnesses (all via hi5622_fw_ram_read, print SKIPPED on failure):**

| witness | CA | expected if the handshake took effect | meaning |
| --- | --- | --- | --- |
| vap0 schedule enable / request count | 0x0015D7F8 (u32; byte0/1) | 1 / 1 | id 0x23 handler ran and wrote |
| direct-request flag | 0x001A8478 | recorded (0 expected) | which id 0x22 path ran |
| per-band scheduler block | 0x001675AC | submit>=1, handler_runs>=1, handler_flag=1, state&1 | the scheduler submitted a request |
| (same block, failure decode) | 0x001675B8 | 0x0 = silent gate skip; 0x4 builder error; 0x8 user lookup; 0x2 alloc; 0x20 peer/band | exact failing stage |
| id0x22 handler counter | 0x001675B0 | >=1 | trigger handler dispatched at all |
| user-1 MSDU cell | 0x010608B0 | {ring,4,>0} | fetch / rptr advance |
| A37 nrates cell | user+0x29 (existing A37 witness) | 0x0C | context install still visible |

**Entry witness (mandatory):** user-1 cell ring != 0 and wptr >= 1; switch_sent=1; the
corrected vap0 words read (not SKIPPED); notify_sent >= 2 (proves per-push mode is active;
< 2 -> INVALID); h2d_status frames_sent = baseline + switch + notifies; dmesg has the tx_kick
lines. No on-air capture is required (PASS-STEP uses the client's own witness).

**Expected deltas vs A39:**
* frames_sent 5 -> 5 + (notifies-1); notify_sent 1 -> >=2; retry refusals may still appear
  (announce_inflight) - if so, one notify was coalesced and the next post retries it.
* corrected vap+0xdf0=1 vap+0xdf1=1 (A39's 0x00/0x00 was the wrong address).
* 0x1675B0 >= 1 (A39 never read it), 0x1675AC >= 1 and 0x1675B8 & 1 if the gate passes.
* u1t0 rptr > 0, data_tx completed >= 1, eapol tx/msg1 >= 1, client EAPOL-Key RX lines.

**PASS-STEP:** corrected vap words 1/1 AND 0x1675B0>=1 AND 0x1675AC>=1 AND state&1 AND u1t0
rptr>0 AND completed>=1 AND eapol tx>=1 AND msg1>=1 AND the client log shows an EAPOL-Key RX
witness in the same window.
**PASS-FULL:** CTRL-EVENT-CONNECTED (4-way completes).
**PARTIAL-TX:** rptr/completed advance but no client EAPOL-Key RX -> next wall is on-air/rate/RX,
not the fetch (record, no retry in the same boot).

**FAIL classification (this is the deliverable of the fire, not a pass/fail guess):**
* corrected vap0 0/0 AND 0x1675B0==0 -> **H4b**: the H2D id 0x23/0x22 frames are not reaching
  the CPU0 handlers; next decode = CPU0 H2D dispatch/announce for group-0 async messages (and
  why g0 id1 works while g0 id22/23 does not), not H5/H12.
* vap0 1/1 AND 0x1675B0==0 -> **H4b on id 0x22 only** (switch handler ran, trigger did not):
  decode the id 0x22 dispatch/announce and the bind call graph.
* vap0 1/1 AND 0x1675B0>=1 AND 0x1675AC==0 AND 0x1675B8==0 -> **H2R confirmed** (silent gate
  skip): P2 decode of the rate-context population; do not burn a fire on H5.
* 0x1675B8 & 0x4 -> builder error (re-check chip/band args from vap+0xd6c/0xd6d); &0x8 -> user
  object lookup (A37 user_add); &0x2 -> request pool; &0x20 -> peer/band list.
* 0x1675AC>=1 (submitted) but rptr stays 0 -> **H5/SMAC side** becomes the lead: decode the SMAC
  ITCM command handler for the FUN_0004986C command block (0x564 operand) or plan a runtime
  ITCM/RAM dump; only then consider a host-side shim.

**INVALID:** any standard A28/A30/A33/A35/A37 gate failure; module pin/sha/params mismatch;
entry witness missing; any decisive witness SKIPPED (do not substitute a guess); class-control
verdict used as evidence.
**STOP:** unchanged from A33/A35/A37/A39 (no reload; failed table read-back closes the lane;
page/mask drift, SError/panic, H2D refusals beyond the liveness stub -> stop; one completion
poll per load).

---

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| FUN_000B80D8's body is CA 0xEC8A8, installed by boot init CA 0x5B426 (caller 0x48442) into hal_ctx 0x001747C4+0x150 | [V] | raw 0xB80D8 thunk + 0x5B426 install stores (+0x150=0xEC8A9) + 0x48442 call; would be overturned by a runtime dump showing a different pointer |
| the builder gate input is req+0x22 bits7..13, filled by the class sub-builder; class-1 (0xEF2A8) fills it from per-STA rate tables and a class precheck failure skips silently | [V raw decode / I live population] | raw 0xEC8A8-0xECA2E, 0x11674C table, 0xEF2A8-0xEF462, 0xEE4D4 writes; live values are [U] until the A40 read |
| the A38/A39 'vap+0xdf0=0x00' is an address error; correct CA is 0x0015D7F8/9 | [V] | literal bytes at CA 0xA4FF4 = 08 ca 15 00 + FUN_000A4FC8 mla; overturned only if the VAP array were relocated at runtime (no writer of the base literal found) |
| the scheduler state/counter block is CA 0x001675AC (not 0x001A75AC) | [V] | literals at CA 0x8F718 and 0x8F428 = ac 75 16 00 |
| the 0x564+0x40*user window is a SMAC IPC command operand with no host writer in the vendor and no CPU0 reader | [V offsets / U SMAC semantics] | FUN_0004986C writes cmd[8]; vendor 0x1B294 has no 0x564 store; no CPU0 reader; SMAC behaviour remains [U] |
| the host-written words the decoded bind/submit/fetch path reads are complete (TXQ base, 0x524 row, 12-byte cells, ring entries, timestamp, bitmap; hand-off done) | [V] | sec. 2.2 table + fire capture; overturned by a decoded reader of another host word in these paths |
| the HAL builder accepts the A37 context and the scheduler submits | [U] | this is exactly what round294-a40's corrected witnesses decide |
| the vendor notify is per ring-push/TX-completion, not one-shot | [V module] | 6 call sites of hmac_check_tx_sched_notify incl. 0x1C5F8 (completion/publish path) + 0x1ADC0 payload builder |
| the vendor id 0x22 payload[3..5] is zero | [V module] | memset(8) + only payload[0]/[2] stores in 0x1ADC0 |
| the id 0x23/0x22 frames were dispatched/processed in the A39 fire | [U] | host-side commit+consumption only; corrected read + 0x1675B0 decide |
| no device contact / no write outside this report | [V] | this session ran only host-side reads and one decompile dump under /tmp |

---

## 9. Regeneration commands (all host-only, read-only)

    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    OBJ=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    KO=/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko

    # literals that were transposed (section 1)
    xxd -s 0x64FF4 -l 8  $FW    # 08ca 1500 -> VAP base 0x0015CA08
    xxd -s 0x4F714 -l 8  $FW    # 7884 1a00 -> flag 0x001A8478
    xxd -s 0x4F718 -l 8  $FW    # ac75 1600 -> state block 0x001675AC
    xxd -s 0x4F428 -l 8  $FW    # same

    # H12 thunk + install
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xb80d8 --stop-address=0xb8100 $FW
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x5b426 --stop-address=0x5b620 $FW  # HAL ops install
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xec8a8 --stop-address=0xeca30 $FW  # builder
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xef2a8 --stop-address=0xef462 $FW  # class-1 data sub-builder
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8f120 --stop-address=0x8f434 $FW  # scheduler

    # H5 bind path
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8d19c --stop-address=0x8d2b0 $FW  # bind
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x4986c --stop-address=0x49950 $FW  # SMAC command primitive
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xecb58 --stop-address=0xecc20 $FW  # hal+0x14c callback

    # vendor payload/order
    $OBJ -d --start-address=0x1adc0 --stop-address=0x1af00 $KO   # id 0x22 notify payload
    $OBJ -d --start-address=0x1b8b0 --stop-address=0x1ba30 $KO   # id 0x23 switch payload
    grep -n 'bl.*1b528' /tmp/wifi.dis                                # 6 check_tx_sched_notify call sites
    $OBJ -d --start-address=0x1b294 --stop-address=0x1b3c0 $KO   # 0x524 row writer

    # fire evidence re-read (no new fire)
    sed -n '/A38 GATES/,/A33 RESULT/p' build/linux-kbuild/waves/round293-a38/fire.log
    grep -n 'tx_kick\|ASSOCIATED' build/linux-kbuild/waves/round293-a38/a28/dmesg.txt
    cat build/linux-kbuild/waves/round293-a38/a28/{h2d_status,data_tx_status,dp_tx_status}.txt

---

## 10. Evidence map

* A38/A39 decode this report corrects/extends:
  opensource/docs/incoming/wifi-emission-control/next/trackA/A38-tx-pump-decode.md (sec. 3.3-3.6),
  .../A39-tx-kick-fix.md, .../evidence/A39-readout.txt.
* A36 (gate family): .../A36-data-class-fetch-decode.md.
* A37 (context family fire witness): .../A37-user-cfg-fix.md, fire.log A37 GATES.
* Fire pack: build/linux-kbuild/waves/round293-a38/ (fire.log; a28/dmesg.txt:21,23,26,61;
  a28/h2d_status.txt:2-7; a28/data_tx_status.txt:3-6; a28/dp_tx_status.txt:3-9;
  a28/dp_rings.txt:31; a28/dp_txq_table.txt).
* Firmware: pinned /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
  (sha256 as above; CPU0 image = file 0x0..0xD7BC3, CA = offset+0x40000).
* Vendor module: /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
  (md5 as above; symbols hmac_cfg_tx_sched_switch 0x1B8B0, hmac_check_tx_sched_notify 0x1B528,
  hmac_tx_schedule_notify 0x1B4CC, notify helper 0x1ADC0, hmac_update_user_tid_txq_table 0x1B294).
* Decompile cross-check (regenerable): /tmp/ghfw/dump.c (Ghidra 12.2 headless, base 0x40000;
  the bodies above were re-derived from binutils raw disassembly, not from the dump, because the
  dump is missing the entry/boot functions per V-C2 sec. 6).

END.