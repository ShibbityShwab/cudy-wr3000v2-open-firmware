# A18 - the SMAC mode-word state machine: normal vs alternate, the bit meanings, host leverage, and the corrected saved-state probe

> **AUDIT CORRECTION (2026-12-03):** the claim in this doc that entry boots read the IDLE signature `0xF3BF037B` and no-entry boots the WORK-type2 signature `0xF3BD027B` is WRONG. Both entry boots (round259, round268) read `0xF3BD027B`; `0xF3BF037B` is the not-started value (invalid round258 boot and band1). The mode word is a "band started" indicator, not an entry/no-entry discriminator; the staged mode-word RMW is withdrawn. Also: the PD18 pair-B write safety citation is false (both PAIRB fires logged PAIRB=SKIP). See lane REPORT section 283.

STATUS: host-only Phase-6 addendum to A17, 2026-12-03 (decoder6). Lane wifi-emission-control,
TrackA. HOST-ONLY: no router/SSH/bench/fire contact. Wrote only this file and the A17 address
corrections under `opensource/docs/incoming/wifi-emission-control/next/trackA/` + /tmp/a17 scratch.
The Lead's live reads are cited as [V*]; every code claim below is re-derived from the pinned image
(sha256 7fc87e20...c3ef311b; CA = file offset + 0x40000; fw-RAM phys = CA + 0x406B8000; device-IO
phys = CA + 0x3B8000).

Lead's live reads on the still-up no-entry boot (round274 line, read-only bar0read) that this doc
explains: band0 mode+0x50 phys 0x403FA050 = **0xf3bd027b**, +0x54 = **0x00000002**; band1
mode+0x50 phys 0x4041A050 = **0xf3bf037b** (normal); band0 mask +0xE8 phys 0x403FA0E8 =
**0xc6000002** (bit2=0, RX-complete unmasked); +0xE4 = 0x08; +0xE0 = 0x4e20; band1 mask =
0xc6000002; the saved-state reads at 0x4081F12C/0x4081F138/0x4081F13C returned 0 because **those
addresses were wrong by 0x20000** (corrected below).

---

## 0. TL;DR - the answers

1. **Which path is normal / alternate, and what selects it.** The mode word is a *per-state
   signature* written on entry to one of three band-task states by handlers registered in a
   state table at CA **0x114EDC** (3 records of 0x14 bytes: {id, name, h1, h2, h3}; names
   **IDLE/WORK/SCAN**, strings at CA 0x106D3D/0x106D42/0x106D47):
   * state 0 **IDLE** -> handler CA **0xAE970** writes **0xF3BF037B** (normal/entry signature);
   * state 1 **WORK** -> handler CA **0xAEEC4** calls CA **0xAEE18**, which scans the 12-byte
     work-list block at `[rxctx+0x1EC]` and writes **0xF3BF027B** (no type-2 entry) or
     **0xF3BD027B** (a work entry with `u8[entry+3]==2`) - the "alternate" the Lead read;
   * state 2 **SCAN** -> handler CA **0xAE8FC** writes a THIRD signature, **0xF3B5037B**.
   The selector is the **band task state byte `u8[rxctx+0x1C8]`** (CA 0x174DB8) at the last
   state entry, plus, inside WORK, the work-list content at `[rxctx+0x1EC]`. The entry boot's
   band0 read the IDLE signature; the no-entry boot's band0 read the WORK+type-2 signature, while
   **band1 read IDLE on that same no-entry boot** (an entry-boot band1 value was not recorded).
   **So the boot difference is a different band-task state-machine state, not two modifier bits.**
2. **Bit meanings.** The Lead's XOR 0x00020000|0x00000200 is a slip: the two recorded values
   differ in **bit17 (0x20000) and bit8 (0x100) = XOR 0x00020100**. That is because the entry
   value is the *IDLE* constant and the no-entry value is the *WORK+type-2* constant. Comparing
   the same-path WORK alternatives, WORK-normal 0xF3BF027B vs WORK-type2 0xF3BD027B differ only
   in **bit17**. The four known words and their unique bits: IDLE 0xF3BF037B (bit8=1, bit17=1,
   bit19=1); WORK-normal 0xF3BF027B (bit8=0, bit17=1, bit19=1); WORK-type2 0xF3BD027B (bit8=0,
   bit17=0, bit19=1); SCAN 0xF3B5037B (bit8=1, bit17=0, bit19=0). Bit16 (0x10000) is set in all
   four. These are state/mode flags, **not error codes**; no CPU code in the image tests bits 8/
   16/17/19 of the word (the only CPU readers are the band-start save and the user-message RMWs),
   and the word lives in SMAC **device-IO** register space - the consumer is hardware [U].
3. **Is the alternate an error/recovery/timeout path?** No. It is the normal WORK-state entry
   handler's result-dependent branch: alternate = "a type-2 work item was queued when WORK was
   entered". No timeout/error handler writes +0x50; the third state (SCAN) has its own value.
   What a type-2 work item *is* remains [U] (work-list producer not decoded); the branch condition
   itself is [V].
4. **Host leverage.** `mode_words` (driver attr) is **refuted** - it writes 0xFFFFFFFF before the
   band start and the band start/state handlers overwrite it. The only decoded *message* that
   touches the word is the Table-B user/station family key **0x0F (user connect)** worker CA
   **0x62EC0**: when `body[0x1C]==1` it ORs 0x20000 then 0x10000 into +0x50 (and other body
   branches OR bit31/bit30) - a host-settable **bit17**, but with user-programming side effects
   (pair B / vap+0x494 / +0x52E) and it cannot restore bit8. **A post-start one-word RMW is
   plausible and is the staged experiment:** write `+0x50 |= 0x00020100` (or the IDLE constant
   0xF3BF037B) at device-IO phys **0x403FA050** after AP-ENABLED, readback-verify, then the client
   auth; PASS discriminator = the band0 lastauth snapshot updates. Safety: same chain block and
   same writer class as the bench-accepted pair-B write (0x403FA0F4/F8) and the driver's own
   mode_words write to the same widget; RAM/register-only, reverted by reboot; one write per
   boot; attended fire with the recovery door armed. **STAGED / NOT AUTHORIZED.**
5. **Corrected saved-state addresses** (A17 had +0x20000 errors): save table base literal =
   0x001470A8 (read at CA 0x4E170). Band0 saved mask CA **0x14712C -> phys 0x407FF12C**; saved
   +0x50/+0x54 CA **0x147138/0x14713C -> phys 0x407FF138/0x407FF13C**; band1 saved mask CA
   0x1471A8 -> 0x407FF1A8; band1 saved mode CA 0x1471B4/0x1471B8 -> 0x407FF1B4/0x407FF1B8.
   Probe rows are updated in section 5 (also corrects A17's `smacother` CA 0x1757A8 ->
   **0x1758A8 / phys 0x4082D8A8**).

---

## 1. The state table and its three handlers (per-instruction)

Table CA 0x114EDC, 3 records of 0x14 bytes {u32 id; char *name; u32 h1; u32 h2; u32 h3} [V]:

| rec | CA | id | name ptr | name | h1 (entry) | h2 | h3 |
| ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 0 | 0x114EDC | 0 | 0x106D3D | "IDLE" | **0x000AE971 -> 0xAE970** | 0xAE6BB | 0xAF265 |
| 1 | 0x114EF0 | 1 | 0x106D42 | "WORK" | **0x000AEEC5 -> 0xAEEC4** | 0xAE6B9 | 0xAF15D |
| 2 | 0x114F04 | 2 | 0x106D47 | "SCAN" | **0x000AE8FD -> 0xAE8FC** | 0xAE6BD | 0xAF055 |

(raw words at 0x114EDC..0x114F14: 0,0x106D3D,0xAE971,0xAE6BB,0xAF265, 1,0x106D42,0xAEEC5,
0xAE6B9,0xAF15D, 2,0x106D47,0xAE8FD,0xAE6BD,0xAF055 [V]; the names are the ASCII strings
"IDLE"/"WORK"/"SCAN" at 0x106D3D/0x106D42/0x106D47 [V].) The table is referenced from boot data:
CA **0x1099B0** contains 0x00114EDC (the state-machine task/definition), and CA 0x109AD0 contains
0x00114E78 (a second entry point into the same descriptor/state blob) [V]. The three state entry
handlers are leaf functions with the same shape: ldr rX,[r0,#12] (the band record), read
u8[record+0x1C8] (the state byte) for logging, then write SMAC+0x50.

**IDLE entry - CA 0xAE970 -> 0xF3BF037B** [V] (literal at CA 0xAE9C4):

```
 ae970: b570       push {r4,r5,r6,lr}
 ae972: 68c5       ldr  r5,[r0,#12]      ; band/rxctx record
 ae986: f895 31c8  ldrb.w r3,[r5,#456]  ; the state byte u8[record+0x1C8] (for the log)
 ae98c: ...        log 0x131 with the state
 ae996: f8d5 32a0  ldr.w r3,[r5,#672]   ; [record+0x2A0] = SMAC base
 ae99a: 4a0a       ldr  r2,[pc,#40]     ; literal at CA 0xAE9C4 = 0xF3BF037B
 ae99e: 651a       str  r2,[r3,#80]     ; SMAC+0x50 := 0xF3BF037B
```

**WORK entry - CA 0xAEEC4 -> CA 0xAEE18 -> 0xF3BF027B or 0xF3BD027B** [V]. The record's h1 is
0xAEEC5 (thumb) and calls B at 0xAEEDC:

```
 aeec4: b570       push {r4,r5,r6,lr}
 aeec6: 68c5       ldr  r5,[r0,#12]      ; band record
 aeeda: 4628       mov  r0,r5
 aeedc: f7ff ff9c  bl   0xaee18          ; B: scan the work list, choose the signature
 aeee0: ...        log 0x245
// B (CA 0xAEE18):
 aee18: e92d 41ff  stmdb sp!,{r0-r3,r4-r8,lr}
 aee2c: f013 f80a  bl   0xc1e44          ; copy 12 B from [r5+0x1EC] to the stack
 aee30: a801       add  r0,sp,#4
 aee32: f010 ff1d  bl   0xbfc70          ; count = checksum over the 3-word block
 aee3a: b2c7       uxtb r7,r0
 aee3c: b2e3       uxtb r3,r4
 aee3e: 429f       cmp  r7,r3
 aee40: d90b       bls  0xaee5a          ; loop done -> r4 = 0x38 (no type-2 found)
 aee42: a801       add  r0,sp,#4
 aee44: f00d fbb2  bl   0xbc5ac          ; next pending entry index/value
 aee48: 281b       cmp  r0,#27
 aee84: ...        bl   0xbc568          ; fetch entry pointer
 aeea8: 78db       ldrb r3,[r3,#3]      ; entry byte +3
 aeeaa: 2b02       cmp  r3,#2
 aeeac: d1fa       bne  0xaeea4          ; not type 2 -> next
 aeeae: 2430       movs r4,#0x30         ; type 2 found -> alternate selector
 aeeb0: e7d4       b.n  0xaee5c
 aee5a: 2438       movs r4,#0x38         ; normal selector
 aee5c: f895 31c8  ldrb.w r3,[r5,#456]  ; state byte (log 0x148)
 aee6c: 4a13       ldr  r2,[pc,#76]     ; literal at CA 0xAEEBC = 0xF3BD027B (alternate)
 aee6e: f014 0f08  tst.w r4,#8
 aee72: 4b13       ldr  r3,[pc,#76]     ; literal at CA 0xAEEC0 = 0xF3BF027B (normal)
 aee74: bf08       it   eq
 aee76: 4613       moveq r3,r2           ; r4&8 == 0 (r4=0x30) -> 0xF3BD027B
 aee78: f8d5 22a0  ldr.w r2,[r5,#672]
 aee7c: 6513       str  r3,[r2,#80]      ; SMAC+0x50 := the chosen signature
```

**SCAN entry - CA 0xAE8FC -> 0xF3B5037B** [V] (literal at CA 0xAE968):

```
 ae8fc: b570       push {r4,r5,r6,lr}
 ae8fe: 68c4       ldr  r4,[r0,#12]
 ae91e: ...        clear r4+0x102/+0x107/+0x104
 ae92c: f894 31c8  ldrb.w r3,[r4,#456]  ; state byte (log 0x15B)
 ae93a: f8d4 32a0  ldr.w r3,[r4,#672]
 ae93e: 4a0a       ldr  r2,[pc,#40]     ; literal at CA 0xAE968 = 0xF3B5037B
 ae942: 651a       str  r2,[r3,#80]     ; SMAC+0x50 := 0xF3B5037B  (the THIRD signature)
```

Callers of B besides the WORK handler: handler CA 0xAEF08 tail-calls B at 0xAF046 when
u8[r5+0x1C8] != 2 (i.e. not SCAN) [V]; B is therefore reachable from more than one state-machine
path, but every path writes one of the three signatures.

**The selector:** the state byte u8[rxctx+0x1C8] (CA 0x174DB8 for the expected band0 rxctx
0x174BF0). It is written by the state machine, not by the host directly: writers in the image
include CA **0xD4132** (strb r1,[r3,#0x1C8] with r1=0), CA **0xD4158** (r3=0), CA **0xD4196**
(r3=1), and the boot init CA 0x455C8 [V]. The 0xD41xx writer is a message-driven transition
function: it derives the new state from a message byte (body[1] values 5/6/8/10 select state
0/1/1) and sets [record+0x196]/[record+0x1C8] [V code; [I] which message]. The state byte's
per-boot value is therefore a *state-machine history* fact, not a static config bit.

---

## 2. The four known mode-word values (the signature dictionary)

| word | writer | path | unique bits (vs the other three) |
| --- | --- | --- | --- |
| **0xF3BF037B** | IDLE entry CA 0xAE970 (also initial value in the init table at CA 0xD26D0) | IDLE | bit8=1, bit17=1, bit19=1 |
| **0xF3BF027B** | WORK entry CA 0xAEE18 (loop completed, no type-2 entry) | WORK-normal | bit8=0, bit17=1, bit19=1 |
| **0xF3BD027B** | WORK entry CA 0xAEE18 (found a work entry with u8[+3]==2) - the Lead's live band0 value | WORK+type2 | bit8=0, bit17=0, bit19=1 |
| **0xF3B5037B** | SCAN entry CA 0xAE8FC | SCAN | bit8=1, bit17=0, bit19=0 |

All four have bit16 (0x10000) set. The differing bits are only bit8 (0x100), bit17 (0x20000) and
bit19 (0x80000). **The Lead's two recorded values differ in bit8 and bit17 (XOR 0x00020100), not
bit9; the 0x200 in the brief is a typo for 0x100** - and the reason is that the entry boot read the
IDLE constant while the no-entry boot read the WORK+type2 constant (different states), not two
variants of the same state. Same-state comparison: WORK-normal vs WORK+type2 differ only in
bit17; WORK vs IDLE differ in bit8; SCAN vs the rest differs in bit19 (plus bit17).

---

## 3. Q3 - error/recovery path or alternative normal mode?

It is **an alternative normal mode**, specifically a state-entry signature:
* no timeout/error/recovery code writes +0x50; the three writers are the three state *entry*
  handlers, and the branch inside WORK is a *work-list content test*, not a status/errno test [V];
* the alternate is not "failure": WORK+type2 means "a type-2 work item was pending when the state
  machine entered WORK"; the same handler writes WORK-normal otherwise [V code, [U] meaning of
  type 2];
* a third normal state (SCAN) has its own value - the word is best read as a **state signature**,
  and its consumer (hardware) is [U]: no CPU instruction tests bits 8/16/17/19 (the only CPU
  readers of +0x50 are: the band start save at 0x4DE88, and the user-message RMWs at
  0x62FCE/0x62FDA/0x6319E/0x631FC - all read-modify-write, none tests the bits);
* inputs that decide the per-boot value: which state the band task last entered (IDLE/WORK/SCAN;
  event/message ordering - the state byte) and, if WORK, whether the work list at
  [rxctx+0x1EC] held a type-2 entry at that moment. Timing/boot order influence this through the
  state machine; it is not a one-bit config choice. The [U] items are the work-list producer and
  the meaning of entry type 2.

Note the consistency with the mask read: the same boot read mask=0xC6000002 (bit2=0, unmasked),
so the mode-word state difference is not accompanied by a masked RX source on that boot; the word
remains a *state witness* (and possible causal mode input to the MAC) rather than proof of a gate.

---

## 4. Q4 - host leverage and the staged RMW

**Refuted levers:**
* driver mode_words attr (hi5622_cfg80211.c:2226-2247): writes 0xFFFFFFFF to +0x50/+0x54
  *before* the band start; the start saves the pair and writes -1, the state handlers then write
  the signature. The write is overwritten; it cannot force a signature (and FFFFFFFF is not one).
* H2D posts already made by the rung (band start 0x0242, set_mode 0x0069, vap_state_syn 0x0073,
  set_mac 0x0000, VAP start 0x0065, etc.): none is decoded as writing +0x50 except the user
  family below; the state machine reaches its state through them only indirectly.

**Host-settable bits (decoded):** Table B (CA 0x10CD34, stride 12, {0,key,handler|1}, 24 keys
0x07..0x22) is the user/station message family; key **0x000F -> worker CA 0x62EC0** (cite:
wifi-macadmit-final REPORT sec. 2.1/3). In that worker:
```
 62fc0: 69eb       ldr  r3,[r5,#28]     ; message body[0x1C]
 62fc2: 2b01       cmp  r3,#1
 62fc4: d10d       bne  0x62fe2
 62fc6: f8d4 24b0  ldr.w r2,[r4,#1200]  ; [vap+0x4B0] = band/rxctx
 62fca: f8d2 12a0  ldr.w r1,[r2,#672]   ; SMAC base
 62fce: 6d0b       ldr  r3,[r1,#80]     ; read +0x50
 62fd0: f443 3300  orr.w r3,r3,#131072  ; |= 0x20000 (bit17)
 62fd4: 650b       str  r3,[r1,#80]
 62fd6: f8d2 22a0  ldr.w r2,[r2,#672]
 62fda: 6d13       ldr  r3,[r2,#80]
 62fdc: f443 3380  orr.w r3,r3,#65536   ; |= 0x10000 (bit16)
 62fe0: 6513       str  r3,[r2,#80]
```
and other body branches of the same family OR bit31 (0x6319A-0x631A4) and bit30 (0x631F8-0x63202)
[V]. So the host *can* OR bit17 into the word, but (a) this message programs a user/link
(0xBD114 pairs the MAC into vap+0x494, 0xBC830 pair B, sets [vap+0x52E]=1), (b) it cannot restore
bit8, so it cannot produce the IDLE signature from WORK+type2 (it turns 0xF3BD027B into
0xF3BF027B - WORK-normal, not IDLE), (c) the state handlers may rewrite the word at the next
state entry. Verdict: **partial bit lever, not a clean signature lever; needs the driver to post
a new user-connect frame (invasive) - rank below the direct RMW.**

**Staged direct RMW (STAGED / NOT AUTHORIZED; needs an explicit human go-ahead, attended fire,
recovery door armed):**
1. Preconditions: the accepted AP rung up, AP-ENABLED, on-air beacon confirmed (host scan sees the
   BSSID), page golden, status mask 0. Read (read-only): bar0read3 0x403FA050 (mode),
   0x403FA054, 0x403FA0E8 (mask), 0x403FA0E0, 0x403FA0E4, 0x4041A050 (band1), 0x4082CDB8
   (state byte), 0x4082CDDC/DE0/DE4 (work list), plus cat rx_attrib / cat poststate (authgate,
   lastauth, g1 items) and dmesg rx_parse.
2. Write once (after AP-ENABLED, before the client stimulus):
   ```
   W=$(/root/bar0read3 0x403FA050)          # current word (expect 0xf3bd027b on the no-entry boot)
   /root/bar0write4 0x403FA050 0xF3BF037B  # the IDLE signature; minimal equivalent: W | 0x00020100
   /root/bar0read3 0x403FA050               # readback must be 0xF3BF037B (stop if not)
   ```
   Write class precedent: the accepted PD18 pair-B write used /root/bar0write4 0x403FA0F4/F8
   (same SMAC chain block, same device-IO window; bar0read3 readback); the driver's own mode_words
   attr writes the same +0x50/+0x54 widget. RAM/register-only: **no flash, reverted by reboot**.
3. Stimulus: standard client auth burst (KEEPALIVE_MS=0, isolated); wait 5-10 s.
4. Readout: band0 lastauth (rx_attrib) must update (ts/seq/SA = client) for PASS; also g1 item13
   delta > 0, authgate 0x02, and re-read 0x403FA050 to see whether the firmware state machine
   overwrote the word (if it changed back, the causal test is confounded - record both).
   | mode word after write | lastauth | verdict |
   | --- | --- | --- |
   | 0xF3BF037B persisted | updates | the mode word (or bit8/17) is on the causal path to the auth dispatch |
   | 0xF3BF037B persisted | zero | mode word is a state marker; the state-machine difference (or admission) is elsewhere |
   | overwritten back to 0xF3BD027B | any | a state entry re-wrote it; the last state wins - the test is inconclusive (do not retry this boot) |
   | page/mask anomaly or AP/beacon lost | - | STOP: power-cycle, recovery card, no further writes |
5. Safety: one write per boot, no retries/other values; save/readback; never touch other +0x50 bits
   beyond the RMW mask; if the AP/wedge degrades, reboot restores; do not combine with AUTHGATE or
   pair-B writes in the same boot (one variable at a time); retire after the boot.
   Residual risk: the word is a MAC mode/status register (user messages OR mode bits into it), so a
   wrong value could change RX/TX mode; the RMW writes a value the firmware itself produces, which
   bounds but does not eliminate that risk.

---

## 5. Q5 - corrected and extended read-only probe rows (supersedes A17's section 6 rows)

| row | read | width | expected / meaning |
| --- | --- | --- | --- |
| smacptr | band0 CA 0x174E90, band1 CA 0x175CB8 | u32 | 0x40042000 / 0x40062000; exact-match before following |
| **mode0** | device CA 0x40042050 -> phys **0x403FA050** | u32 | the state signature: **0xF3BF037B IDLE / 0xF3BF027B WORK-normal / 0xF3BD027B WORK+type2 (Lead live) / 0xF3B5037B SCAN**; record verbatim + compare across boots |
| **mode0_54** | device CA 0x40042054 -> phys **0x403FA054** | u32 | Lead live = 0x00000002; band-start save/restore word; record |
| **mode1** | device CA 0x40062050 -> phys **0x4041A050** | u32 | Lead live = 0xF3BF037B (IDLE) on the same boot where band0 was WORK+type2 - the per-band state difference |
| **mode1_54** | device CA 0x40062054 -> phys **0x4041A054** | u32 | informational; read for the band1 comparison |
| **smacmask** | CA 0x400420E8 -> phys **0x403FA0E8** (band1 0x4041A0E8) | u32 | boot init 0xC6000002 (Lead live; bit2=0 = RX-complete UNMASKED); the band-start transient value is 0x3B; either expected, bit2 must be 0; bit2=1 = whole-band gate shut |
| **smace0** | CA 0x400420E0 -> phys **0x403FA0E0** | u32 | Lead live = 0x00004E20 (20000); semantics [U] (candidate timing/status word); record on both boot classes |
| **smacack** | CA 0x400420E4 -> phys **0x403FA0E4** | u32 | Lead live = 0x08; producer acks 4/timer ISR 0x80; read-only, never write |
| smac8fc | CA 0x400428FC -> phys **0x403FA8FC** | u32 | bit2 expected 0 (start completion 0x4B6FE-0x4B70A) |
| **savedmask** | CA **0x14712C -> phys 0x407FF12C** (band1 CA 0x1471A8 -> 0x407FF1A8) | u32 | the pre-start mask copy; equals the boot-init 0xC6000002 if the restore ran; live==saved==bit2-clear excludes a persistent mask. **A17's 0x4081F12C was wrong (+0x20000); the Lead's 0 read was at the wrong address** |
| **savedmode50 / savedmode54** | band0 CA **0x147138 / 0x14713C -> phys 0x407FF138 / 0x407FF13C** (band1 CA 0x1471B4/0x1471B8 -> 0x407FF1B4/B8) | u32 pair | the pre-start +0x50/+0x54 copies. On the lineA rung the driver's mode_words wrote 0xFFFFFFFF before the start, so these are expected **0xFFFFFFFF/0xFFFFFFFF**; anything else means the attr did not run or the table base moved. The live word differs because the state handlers write it after the save |
| **state** | fw CA 0x174DB8 (rxctx 0x174BF0 + 0x1C8) -> phys **0x4082CDB8** | u32, take byte0 | the band task state: 0=IDLE, 1=WORK, 2=SCAN; on the Lead's boot band0 is expected 1 (WORK) and band1 0 (IDLE) - this read converts the mode-word correlation into a named state |
| **worklist** | fw CA 0x174DDC/0x174DE0/0x174DE4 -> phys **0x4082CDDC / DE0 / DE4** | 3 x u32 | the 12-byte work-list block that 0xAEE18 scans; the type-2 test is on fetched entries, not on these words - record verbatim, compare entry vs no-entry |
| **smacother** | fw CA **0x1758A8** (rxctx+0xCB8/0xCB9) -> phys **0x4082D8A8** | u32 bytes | CB9 common-timer ISR fire counter; movement while +0xCC0 static = other SMAC sources serviced. **A17's CA 0x1757A8/phys 0x4082D7A8 was wrong (+0x100)** |
| template | CA 0x16FBD7 -> phys 0x40827BD7 (aligned read 0x40827BD4 byte3) | u8 | boot template class byte; expected 0x07 if the packer ran with RC word 0x4f2e (unchanged from A17) |
| existing rows | authgate 0x40829329, lastauths, g1 items, fmt_stamp, user0 b3d, cc block | - | unchanged (A13/A15/A16) |

The probe patch (suggested 0009-rx-attrib-smac-state.patch, Lead integrates): add mode0/mode0_54/
mode1/mode1_54/smace0/savedmask/savedmode/state/worklist/smacother rows to the existing rx_attrib
block, same style/guards (fail-closed windows_programmed, exact-match smacptr before following,
aligned u32 reads only, SKIPPED rows never dereferenced, no new module parameter, 93-param pin).
Discriminating interpretation: state==IDLE + mode==0xF3BF037B + savedmode==0xFFFFFFFF = the
state machine last entered IDLE; state==WORK + mode==0xF3BF027B = last WORK entry had no type-2
pending; state==WORK + mode==0xF3BD027B = last WORK entry had a type-2 pending (the no-entry
signature); mode==0xF3B5037B = SCAN (would be a new discovery); savedmask/savedmode document
whether the start/stop save/restore ran.

---

## 6. Evidence

### 6.1 Commands (host-only; same pins as A17)

```
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin     # 928,920 B 7fc87e20...c3ef311b
OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
$OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xAE8A0 --stop-address=0xAEA00 $FW  # 0xAE8FC / 0xAE970 handlers
$OD ... --start-address=0xAEE00 --stop-address=0xAEF60 $FW   # WORK handler 0xAEEC4 + B 0xAEE18 + caller 0xAEF08
$OD ... --start-address=0x62F80 --stop-address=0x63240 $FW   # user-connect key 0x0F worker 0x62EC0 (+0x50 RMWs)
$OD ... --start-address=0xD40E0 --stop-address=0xD41C0 $FW   # state-byte write 0xD4132/158/196
$OD ... --start-address=0x4DE60 --stop-address=0x4DFC4 $FW   # band start save/restore of +0x50/+0x54/+0xE8
$OD ... --start-address=0xBC560 --stop-address=0xBC5E0 $FW   # 0xBC568 fetch / 0xBC5AC next entry
$OD ... --start-address=0xBFC40 --stop-address=0xBFCC0 $FW   # 0xBFC70 count over the 3-word work list
# address literals / data tables (python, .provision-venv): state table at 0x114EDC-0x114F18; table
# refs at CA 0x1099B0 (->0x114EDC) and 0x109AD0 (->0x114E78); name strings at 0x106D3D/42/47;
# +0x50 literals 0xF3BF037B @0xAE9C4/0xD26D0, 0xF3BF027B @0xAEEC0, 0xF3BD027B @0xAEEBC,
# 0xF3B5037B @0xAE968; save-table base literal 0x001470A8 @0x4E170
sha256sum $FW      # 7fc87e20...c3ef311b
```

### 6.2 Key quotes

* state table (words at 0x114EDC): 0, 0x106D3D, 0xAE971, 0xAE6BB, 0xAF265, 1, 0x106D42,
  0xAEEC5, 0xAE6B9, 0xAF15D, 2, 0x106D47, 0xAE8FD, 0xAE6BD, 0xAF055 [V].
* IDLE writer: 0xAE99A ldr r2,[pc,#40]; 0xAE99E str r2,[r3,#80], literal CA 0xAE9C4 = 0xF3BF037B [V].
* WORK writer: 0xAEE6C ldr r2,[pc,#76] (0xF3BD027B); 0xAEE72 ldr r3,[pc,#76] (0xF3BF027B);
  0xAEE74 it eq; 0xAEE76 moveq r3,r2; 0xAEE7C str r3,[r2,#80] [V].
* SCAN writer: 0xAE93E ldr r2,[pc,#40]; 0xAE942 str r2,[r3,#80], literal CA 0xAE968 = 0xF3B5037B [V].
* B's scan: 0xAEE30 bl 0xBFC70 (count); 0xAEE44 bl 0xBC5AC; 0xAEEA8 ldrb r3,[r3,#3]; 0xAEEAA cmp r3,#2 [V].
* user-connect +0x50 RMWs: 0x62FCE/0x62FD4 (bit17), 0x62FDA/0x62FE0 (bit16), 0x6319E/0x631A4
  (bit31), 0x631FC/0x63202 (bit30) [V].
* band start save/restore: 0x4DE88-0x4DE98 (save +0x50/+0x54 to table+0x90/0x94), 0x4DEA0/0x4DEA6
  (-1), 0x4DF12/0x4DF1A/0x4DF1E/0x4DF20 (save mask, set 0x3B), 0x4DF68/0x4DF72 (restore mode),
  0x4DFAE/0x4DFBA (ack/restore mask); save-table base literal 0x001470A8 at 0x4E170 [V].

### 6.3 Lane citations

* wifi-macadmit-final/REPORT.md **sec. 2.1** (the mode/status pair +0x50/+0x54 ownership table -
  band start/stop, key 0x017D, user connect key 0x0F ORing 0x20000 then 0x10000 gated on
  body[0x1C]==1, worker CA 0xAE8A5) and **sec. 3** (Table B CA 0x10CD34, stride 12, keys
  0x0F/0x10/0x11 -> 0x62EC0/0x5E28C/0x62E1C; the user/station family is not the AP path).
* wifi-vap-start/TABLES.md row 0x000F | 0x62EC0 (user key family); wifi-h2d-catalog/REPORT.md
  (id 0x0f fn 0x62EC1 field list); wifi-re-report/TABLES.md row 0x0F -> 0x62EC1.
* wifi-macrx-admit/TABLES.md / PROBES.md (chain base u32[ctx+0x2A0], pair writer encoders
  0xBD038/0xBC830, the PD18 pair-B write at 0x403FA0F4/F8); wifi-class-route/REPORT.md sec. 2a
  (pair A/B identity).
* wifi-rx-smac-complete/TABLES.md + PROBES.md (mask/ack semantics, IRQ bodies, P7 counters
  at 0x1758A8); wifi-beacon-driver-id/TABLES.md T1/T5 (+0xE8 boot value 0xC6000002, chain block).
* wifi-emission-control/next/trackA/A17-route-stamp-and-cave.md sec. 1.4/4a (the mode-word/mask
  rows - A17's saved-state and smacother addresses are corrected here; the A17 mechanism and cave
  design are unchanged).
* Driver tree (read-only): hi5622_cfg80211.c mode_words (2226-2247) and rx_attrib block;
  hi5622_ap_mlme.c / hi5622_cfg80211_logic.c for the g0/user message ids (user_add g0 id7 etc.);
  nothing modified.

### 6.4 Lead bench data cited

* band0 +0x50 = 0xF3BD027B, +0x54 = 0x00000002; band1 +0x50 = 0xF3BF037B; mask = 0xC6000002
  (bit2=0); +0xE4=0x08; +0xE0=0x4E20; band1 mask 0xC6000002 [V*, no-entry boot, read-only].
* entry boot round259 band0 +0x50 = 0xF3BF037B [V*].
* saved-state read at 0x4081F12C/0x4081F138/0x4081F13C = 0 -> wrong address, corrected to
  0x407FF12C/0x407FF138/0x407FF13C (the +0x20000 offset was an A17 arithmetic error) [V* + V].

---

## 7. Honest uncertainties

1. The *dispatch engine* that calls the state-table h1 handlers is not fully decoded: the state
   table is referenced from boot data CA 0x1099B0/0x109AD0, and the handlers read
   u8[record+0x1C8], but the engine that owns the record and calls h1 on transitions is [U].
2. The work-list block at [rxctx+0x1EC] (3 words scanned by 0xAEE18 via 0xBFC70/0xBC5AC/0xBC568)
   is not decoded at producer level; the meaning of "entry byte+3 == 2" is [U].
3. The hardware consumer/meaning of bits 8/16/17/19/30/31 in SMAC+0x50 is [U] (device-IO register;
   no CPU bit tester found; the user/station family ORs mode bits into it).
4. The state byte's writers at 0xD4132/0xD4158/0xD4196 are a message-driven transition function
   whose message is not identified here; the map state 0/1/2 -> IDLE/WORK/SCAN is [I] from the
   name strings and the handlers (the enum order matches: id 0=IDLE, 1=WORK, 2=SCAN).
5. The saved-state expected values assume the lineA rung's mode_words write ran (then savedmode
   = 0xFFFFFFFF); if the rung variant did not write, savedmode is the boot value - record it.
6. The staged RMW is a device-IO write to a MAC mode/status register: the state-handler rewrite
   hazard and the hardware-consumer semantics are real risks; hence STAGED/NOT AUTHORIZED, one
   word, attended, recovery door armed, revert by reboot.
7. No device contact this session; every live number above is the Lead's read-only datum.

---

## 8. Citation block (for the lane REPORT; Lead integrates - not edited here)

> **A18 - the SMAC mode-word state machine (2026-12-03, host-only addendum to A17).** The
> boot-varying SMAC+0x50 word is a per-band *state-machine state signature*, not a class/config
> value. A 3-record state table at CA 0x114EDC ({id, name, h1, h2, h3}; names IDLE/WORK/SCAN at
> CA 0x106D3D/42/47; referenced from boot data CA 0x1099B0/0x109AD0) registers entry handlers:
> IDLE CA 0xAE970 writes 0xF3BF037B; WORK CA 0xAEEC4 -> CA 0xAEE18 scans the 12-byte work list
> at [rxctx+0x1EC] and writes 0xF3BF027B (normal) or 0xF3BD027B (a work entry with u8[+3]==2;
> the no-entry boot's band0 value); SCAN CA 0xAE8FC writes 0xF3B5037B (new third signature). The
> selector is the band task state byte u8[rxctx+0x1C8] plus the work list, not a config bit; the
> alternate is a normal WORK-state branch, not a timeout/error path. The Lead's two values differ
> in bit8 (0x100) and bit17 (0x20000) - XOR 0x00020100, not 0x00020200; same-path WORK-normal vs
> WORK+type2 differ only in bit17. Bit16 is always set; the user/station message family (Table B
> CA 0x10CD34, key 0x0F -> CA 0x62EC0) ORs bit17/bit16 (and bit31/bit30) into the word, so bit17
> is host-message-settable but with user-programming side effects and no bit8 restore; driver
> mode_words is refuted (overwritten by the band start/state handlers). Staged host lever: a
> single post-start RMW of device-IO phys 0x403FA050 (band0) to the IDLE signature
> (w | 0x00020100), same write class as the accepted pair-B write (0x403FA0F4/F8) and the
> driver's own mode_words widget, readback-verified, one write per boot, reverted by reboot,
> attended with the recovery door armed; PASS = band0 lastauth updates. Corrected read-only probe
> rows: saved mask/mode at phys 0x407FF12C/0x407FF138/0x407FF13C (A17's 0x4081F12x was +0x20000
> off), smacother at CA 0x1758A8/phys 0x4082D8A8, plus new mode0/mode1 (+0x54), +0xE0 (live
> 0x4E20), state byte 0x4082CDB8 and work-list block 0x4082CDDC/DE0/DE4 rows in the attribution
> family (no new module parameter). STAGED / NOT AUTHORIZED.

Proposed EVIDENCE-INDEX row (Lead renumbers; current latest is EV-460 / section 6.27):

| EV-462 | 6.29 | **THE SMAC MODE WORD IS A STATE-MACHINE SIGNATURE (2026-12-03, host-only addendum to A17).** A 3-record state table at CA 0x114EDC {id,name,h1,h2,h3} with names IDLE/WORK/SCAN (CA 0x106D3D/42/47, referenced from boot data CA 0x1099B0/0x109AD0 and 0x114E78) registers entry handlers that write SMAC+0x50: IDLE 0xAE970 -> 0xF3BF037B; WORK 0xAEEC4 -> 0xAEE18, which scans the 12-byte work list at [rxctx+0x1EC] and writes 0xF3BF027B (no type-2 entry) or 0xF3BD027B (entry u8[+3]==2; the no-entry boot's band0 value); SCAN 0xAE8FC -> 0xF3B5037B (third signature). The selector is the band task state byte u8[rxctx+0x1C8] (CA 0x174DB8) plus the work list - a state-machine history fact, not a config bit; the alternate is a normal WORK branch, not an error/timeout path. The Lead's two recorded values differ in bit8 (0x100) and bit17 (0x20000) (XOR 0x00020100; same-path WORK-normal vs WORK+type2 differ only in bit17; bit16 always set; SCAN clears bit17/bit19). The user/station message family (Table B CA 0x10CD34, key 0x0F -> 0x62EC0) ORs bit17/bit16 (and bit31/30) into the word when body[0x1C]==1 [wifi-macadmit-final sec. 2.1/3], so bit17 is host-message-settable but with user-programming side effects and no bit8 restore; driver mode_words is refuted (band start overwrites). Staged host lever: single post-start RMW of phys 0x403FA050 (band0) to 0xF3BF037B / w|0x00020100, same device-IO write class as the accepted pair-B write (0x403FA0F4/F8) and the driver's mode_words widget, readback-verified, one write per boot, reverted by reboot, attended with recovery door; PASS = band0 lastauth updates. Probe corrections: saved mask/mode phys 0x407FF12C/0x407FF138/0x407FF13C (A17 was +0x20000 off), smacother CA 0x1758A8/phys 0x4082D8A8, new mode0/mode1 (+0x54), smace0 (live 0x4E20), state byte 0x4082CDB8 and work list 0x4082CDDC/DE0/DE4 rows. STAGED/NOT AUTHORIZED. | next/trackA/A18-mode-word-state-machine.md | this doc + cited lanes | Lead integrates |
