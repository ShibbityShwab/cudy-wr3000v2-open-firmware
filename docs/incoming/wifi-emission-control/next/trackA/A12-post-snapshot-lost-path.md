# A12 - post-snapshot lost path: the peer-lookup continuation, the rescue/free block, the caller append gate, and the hcc/D2H enqueue

STATUS: host-only Phase-4 decode, 2026-12-02. Lane wifi-emission-control, TrackA. **HOST-ONLY**: no
router/SSH/bench/fire contact. Scope: answer the five Phase-4 questions about what happens to the
unicast 30-B authentication frame *after* the CPU0 auth-block snapshot update, i.e. the
0x908E4 peer-lookup continuation, the 0x911F6-0x91246 rescue/free block, the caller
FUN_914CC gates at 0x918E2-0x9196A, the append helper 0x102662, and the downstream
hcc/D2H enqueue (0x102760) and transport drain. Inputs: the pinned image
/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin (928,920 B, sha256
7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b; **CA = file offset + 0x40000**),
the round268 wave evidence, and the lane records A7/A8/A9/A11 and the prior lane
wifi-rx-d2h-post (cited where used). Grades: **[V]** re-derived by my own forced-Thumb
objdump/decompile of the pinned image; **[V\*]** committed lane/bench datum cited, not re-assumed;
**[I]** inference; **[U]** needs a device read.

Nothing outside opensource/docs/incoming/wifi-emission-control/next/trackA/ and /tmp was written.
REPORT / EVIDENCE-INDEX / STATUS / ledger are untouched; the Lead integrates them.

---

## 0. TL;DR - the answer, before the evidence

> **The peer-lookup-failure continuation does not drop the frame.** At 0x908E4 the class object's
> station-table lookup (FUN_1028F4, args class / SA / 6 / &out) returns 0x8B2D for the
> unassociated SA [client-mac-redacted]; the code then branches at 0x908F4 straight to **0x911FC**,
> which is a *flag re-evaluation* block, not a drop: with the forward flag still 1 (it was set to
> class_obj[0xE] at 0x906C8 for FC 0xB0, and the auth-block clears were excluded by A8/A11) the
> code goes 0x911FC -> 0x914A0 -> 0x9148C and, because no live class object satisfies
> type==2 && state==0 (A11 round268: class 00 = type 2 state 1; class 04 = type 1 state 0;
> class 18 = type 0 state 0; all others type 0 state 0), the tail gate takes bne.w 0x8F9B6 ->
> **return 0 with flag == 1**. The caller's append at 0x91966/0x9196A therefore **runs** for the
> round268 auth. [V code / V\* live class table]
>
> **The 0x911F6-0x91246 block is not reachable from the auth path.** 0x911F6 is a provisional
> flag = 0 store followed by the two "rescue" restores at 0x91220 (class+0x470/0x472 bitmap)
> and 0x9122E (info[+5] bit5, the driver 0x02EA marker); 0x91246 frees the node only when the
> flag is still 0 after both rescues. Its entry points are all action/control/beacon branches; the
> only path from 0x914A0 into it is the falsified tail gate. So the **forwarder is exonerated on
> round268**, and the loss must be downstream of the append: in the CRX builder's L2 drain
> (0xBA0A0-0xBA17A, which builds g1 id13 and posts it through 0x102760), in the hcc
> transport queue (queue0) / its "HCC TX Thread" drainer, or in the D2H deposit/notify/host-read
> stage. The round268 datum itself is **confounded**: the same boot also logged a G18
> **config_syn timeout** (no g1 id3 response) and a D2H DIRECT decode of id1_seen=1 id2_seen=1
> only - i.e. the host-bound g1 channel was already (nearly) dead during AP start, before the
> client. [V\* bench]
>
> **Ranked conclusion:** 1) **ENQUEUED-BUT-NOT-DELIVERED** (the frame is appended, the g1 id13 is
> built and posted, but the hcc/D2H delivery side is stalled in that boot, the known H4/64-node
> family); 2) enqueued into hcc queue0 but never drained (TX-thread credit / notifier);
> 3) g1 id13 post rejected at 0xBA17A (dest/group/queue resolution) - technically
> "never-enqueued"; 4) append skipped by a pre-append flag clear - code-excluded. The
> discriminating read-only observables are the **g1 id13 item-stats counter** (did 0x102760
> accept the post?), the **hcc queue0 list count/notifier**, the **band counters
> +0xCC5/+0xCCE**, and the **D2H notify latch/shadow + out[1] bitmap**; section 7 gives the
> concrete probe.

---

## 1. Q1 - the 0x908E4 peer-lookup-failure continuation, instruction by instruction

### 1.1 The call and its arguments [V]

0x908E4 is reached from 0x9086A (ldrb r3,[r4,#4]; cmp r3,#1; bne.n 0x908E4) for a class
object whose type byte +4 is not 1 - the live dispatch class (type 2 per A11) takes this
branch. Exact window (objdump; recipe in section 8):

    908e4:  9904       ldr    r1, [sp, #16]        ; r1 = FCptr = FUN_40CCE(msg)
    908e6:  ab1b       add    r3, sp, #108         ; r3 = &out (short at sp+0x6C)
    908e8:  2206       movs   r2, #6               ; len = 6
    908ea:  310a       adds   r1, #10              ; r1 = FCptr+0xA = addr2 = SA
    908ec:  4620       mov    r0, r4               ; r0 = class object
    908ee:  f072 f801  bl     0x1028f4             ; station-table lookup by SA
    908f2:  2800       cmp    r0, #0
    908f4:  f040 8482  bne.w  0x911fc              ; MISS -> 0x911FC (flag re-evaluation)
    908f8:  f8bd 106c  ldrh.w r1, [sp, #108]       ; hit: peer id from *out (sp+0x6C)
    908fc:  f003 ff14  bl     0x94728              ; user object by peer id
    90900:  4607       mov    r7, r0
    90902:  2800       cmp    r0, #0
    90904:  f000 847a  beq.w  0x911fc              ; no user -> 0x911FC

There is **no flag clear, no early return and no branch to 0x911F6** on the miss path: the only
target of the failure is 0x911FC. [V]

### 1.2 FUN_1028F4 contract - what decides "is there a peer record for this SA" [V]

Disassembly (0x1028F4-0x102A06, excerpt; recipe section 8):

    1028f4: e92d 4ff8  stmdb sp!, {r3,r4,r5,r6,r7,r8,r9,sl,fp,lr}
    1028f8: 460d       mov    r5, r1         ; r5 = SA
    1028fa: 4617       mov    r7, r2         ; r7 = len
    1028fc: 461e       mov    r6, r3         ; r6 = &out
    1028fe: 4682       mov    sl, r0         ; sl = class object
    ...
    102916: 7903       ldrb   r3, [r0, #4]   ; class type byte
    102918: 2b01       cmp    r3, #1
    10291a: f640 73ff  movw   r3, #4095      ; 0xFFF = "not found" sentinel
    10291e: 8033       strh   r3, [r6, #0]   ; *out = 0xFFF
    102920: d119       bne.n  0x102956       ; type != 1 -> hash-table path
    ; type == 1: per-user identity lookup
    102922: f8b0 13e2  ldrh.w r1, [r0, #994]   ; u16[class+0x3E2]
    102926: 7880       ldrb   r0, [r0, #2]    ; class[2] (module id)
    102928: f791 fefe  bl     0x94728         ; user object by (module, id)
    ...
    102938: 4629       mov    r1, r5
    10293a: 3012       adds   r0, #18         ; user+0x12 = SA copy
    10293c: f7d1 fb4e  bl     0xd3fdc         ; memcmp(user+0x12, SA)
    102940: b910       cbnz   r0, 0x102948
    102942: f8ba 33e2  ldrh.w r3, [sl, #994]   ; hit -> *out = u16[class+0x3E2]
    102946: 8033       strh   r3, [r6, #0]
    102948: f640 73ff  movw   r3, #4095
    10294c: 8832       ldrh   r2, [r6, #0]
    10294e: 429a       cmp    r2, r3
    102950: d0ed       beq.n  0x10292e        ; *out == 0xFFF -> return 0x8B2D
    102952: 2000       movs   r0, #0
    102954: e7dd       b.n    0x102912
    10292e: f648 302d  movw   r0, #35629      ; return 0x8B2D
    ; type != 1: hash table of station links INSIDE the class object
    102956: f500 6880  add.w  r8, r0, #1024    ; r8 = class+0x400 (lock)
    102982: 786a       ldrb   r2, [r5, #1]
    102984: 782b       ldrb   r3, [r5, #0]
    ... sum of the six SA bytes ...
    102998: f003 030f  and.w  r3, r3, #15
    10299c: 331f       adds   r3, #31
    10299e: 00db       lsls   r3, r3, #3       ; bucket = ((sum&0xF)+0x1F)*8
    1029a0: eb0a 0203  add.w  r2, sl, r3
    1029a4: f8d2 b004  ldr.w  fp, [r2, #4]     ; list head = class+4+bucket
    1029a8: 3304       adds   r3, #4
    1029aa: eb0a 0403  add.w  r4, sl, r3       ; sentinel address
    ...
    1029b8: 3012       adds   r0, #18           ; (pair) + 0xA  => SA of entry
    1029bc: f7d1 fb0e  bl     0xd3fdc          ; memcmp(entry+0xA, SA)
    1029c2: f8bb 3010  ldrh.w r3, [fp, #16]     ; hit -> *out = u16[entry+0x10]
    1029c6: 8033       strh   r3, [r6, #0]
    ...
    102a00: e7ba       b.n    0x102978

So the predicate is: FUN_1028F4(class_obj, SA, 6, &out) = **0 iff the class object contains a
station/link record whose 6-byte address equals the frame's addr2 (SA)**, via the class+0xF1 cache
shortcut or the per-hash-bucket list embedded in the class object. Miss -> *out = 0xFFF,
return **0x8B2D**. The unassociated client's SA exists nowhere in the AP's class-object station
table (the client never authenticated/associated, and the auth block only updates the
band+0x1AC4 snapshot, not the station table), so the lookup misses. [V code / V\* live user-table
state: only user id 0 allocated, A8]

### 1.3 The branch taken, and the targets [V]

| site | instruction | taken for the auth? | target / meaning |
| --- | --- | --- | --- |
| 0x908F2/0x908F4 | cmp r0,#0 / bne.w 0x911FC | **yes (r0 = 0x8B2D)** | miss -> 0x911FC |
| 0x908F8-0x90904 | hit path: ldrh r1,[sp,#108]; bl 0x94728; user==0 -> 0x911FC | n/a | even a hit continues to the action block below |
| 0x90952-0x90962 | cmp r2,#2; bls 0x911FC; ldrb r3,[r8]; and #0xFC; cmp #0xD0; bne.w 0x911FC | n/a (auth is not 0xD0) | a hit on an **auth** frame also ends at 0x911FC |
| 0x9096E-0x90978 | body[1] switch: cmp #0x0B; beq.w 0x911F6 etc. | no | 0xD0 action only |

**Key consequence:** for an FC 0xB0 frame the peer-lookup result is **irrelevant** - both the miss
branch and the hit branch converge on 0x911FC (the hit branch dies at the FC&0xFC == 0xD0
test at 0x90960). The miss continuation is therefore not a drop candidate at all. [V]

0x911FC is the flag re-evaluation: ldr r3,[sp,#12]; ldrb r3,[r3]; cmp r3,#0; bne.w 0x914A0
(all quoted in section 2.1). With flag == 1 -> **0x914A0**, not the rescue/free block.

---

## 2. Q2 - the 0x911F6-0x91246 rescue/free block: who sets flag 0, who reaches it, can our frame?

### 2.1 The block, exactly [V]

    911f6:  2300       movs   r3, #0             ; provisional flag = 0
    911f8:  9a03       ldr    r2, [sp, #12]      ; r2 = &flag
    911fa:  7013       strb   r3, [r2, #0]       ; *flag = 0
    911fc:  9b03       ldr    r3, [sp, #12]      ; ---- re-evaluation entry ----
    911fe:  781b       ldrb   r3, [r3, #0]
    91200:  2b00       cmp    r3, #0
    91202:  f040 814d  bne.w  0x914a0             ; flag != 0 -> tail gate (append candidate)
    91206:  f894 1470  ldrb.w r1, [r4, #1136]     ; class+0x470 (fallback filter enable)
    9120a:  2901       cmp    r1, #1
    9120c:  d109       bne.n  0x91222
    9120e:  9a04       ldr    r2, [sp, #16]      ; FCptr
    91210:  f8b4 3472  ldrh.w r3, [r4, #1138]     ; class+0x472 bitmap
    91214:  7812       ldrb   r2, [r2, #0]
    91216:  0912       lsrs   r2, r2, #4          ; subtype
    91218:  4113       asrs   r3, r2
    9121a:  07da       lsls   r2, r3, #31
    9121c:  bf44       itt    mi
    9121e:  9b03       ldrmi  r3, [sp, #12]
    91220:  7019       strbmi r1, [r3, #0]        ; RESCUE 1: *flag = 1
    91222:  9b05       ldr    r3, [sp, #20]      ; info
    91224:  795b       ldrb   r3, [r3, #5]
    91226:  069b       lsls   r3, r3, #26
    91228:  d508       bpl.n  0x9123c
    9122a:  2301       movs   r3, #1
    9122c:  9a03       ldr    r2, [sp, #12]
    9122e:  7013       strb   r3, [r2, #0]        ; RESCUE 2: *flag = 1 (driver marker bit5)
    91230:  9b05       ldr    r3, [sp, #20]
    91232:  9a05       ldr    r2, [sp, #20]
    91234:  795b       ldrb   r3, [r3, #5]
    91236:  f043 0340  orr.w  r3, r3, #64        ; info[+5] |= 0x40
    9123a:  7153       strb   r3, [r2, #5]
    9123c:  9b03       ldr    r3, [sp, #12]
    9123e:  781f       ldrb   r7, [r3, #0]        ; final flag
    91240:  2f00       cmp    r7, #0
    91242:  f040 812d  bne.w  0x914a0             ; rescued -> tail gate
    91246:  4628       mov    r0, r5              ; NOT rescued: free the frame node
    91248:  f071 f94d  bl     0x1024e6            ; free (intrusive node free)
    9124c:  f7fe bbb3  b.w    0x8f9b6             ; return 0 (flag stays 0 -> no append)

So the "rescue/free block" is: **provisional flag=0 at 0x911FA -> two rescue stores
(0x91220 class fallback bitmap, 0x9122E driver marker) -> either 0x914A0 (flag restored) or
free at 0x91246.** Nothing in the block itself clears the flag permanently; 0x91246 only frees
and returns. [V]

### 2.2 Every entry point into 0x911F6 [V]

| caller CA | instruction | context |
| --- | --- | --- |
| 0x90978 | f000 8441 beq.w 0x911f6 | peer-found, FC 0xD0 action, body[1] == 0x0B |
| 0x9099C | f000 bc2b b.w 0x911f6 | after log 0x391 (0xD0 action body[1]==6, len 0x14) |
| 0x911D6 | d50e bpl.n 0x911f6 | control/action block, (r0>>1)&7 == 0 and r0 bit0 clear |
| 0x911E4 | e007 b.n 0x911f6 | after FUN_4D2FC in the same block |
| 0x9144E | f43f aed2 beq.w 0x911f6 | after FUN_86B78(...) == 0 (0xD0 vendor/action path) |
| 0x9148A | e6b4 b.n 0x911f6 | after FUN_4CD2C(...) |

None of these is on the FC 0xB0 unicast path: the auth frame never executes the 0xD0/control/
beacon sub-machines that own the entries. (Correction to the Lead's hint: the cited 0x9114A is
f7ff bba4 b.w 0x90896 - it branches to the **other** provisional flag=0 store at
0x9089A, the class-type-1 + FC 0xD0 + peer-lookup-miss path, not to 0x911F6.) [V]

### 2.3 Reachability from 0x908E4 and from 0x914A0 [V]

* **From 0x908E4:** miss -> 0x911FC; hit -> action sub-block -> for an auth frame also
  0x911FC. There is no edge to 0x911F6 or 0x91246. [V]
* **From 0x914A0:** only two exits - bne 0x9148C (r5 = msg != 0) or the log + return 0 path
  (r5 == 0). From 0x9148C the only two exits are bne.w 0x8F9B6 (tail predicate false: return 0
  flag=1) and b.w 0x8FA16 -> 0x8FA18 strb r7,[flag] (flag=0) -> b.w 0x91246 (free). So the
  **only** route from 0x914A0 into the free block is the tail predicate
  class_obj[+4]==2 && class_obj[+0xE]==0. [V]
* **Round268:** the live class table has **no** object with type==2 && state==0 (class 00 =
  type 2 state 1; class 04 = type 1 state 0; class 18 = type 0 state 0; all other classes type 0
  state 0 - authclass-postfire.txt), and the dispatched class (00) is the one whose
  +0x188 == 0x3c15 carries the driver mgmt bitmap. The tail predicate is therefore false for
  **every** class object that could have been dispatched, so our frame cannot reach 0x91246,
  independently of which class index the CRX builder selected. [V code / V\* live table]

---

## 3. Q3 - the caller gating: FUN_914CC registers and the 0x914E0-0x91540 / 0x918E2-0x91946 windows

### 3.1 The prologue and register meanings [V]

    914cc: e92d 4ff0  stmdb sp!, {r4,r5,r6,r7,r8,r9,sl,fp,lr}
    914d0: 4606       mov    r6, r0              ; r6 = node/msg (arg0)
    914d2: b08b       sub    sp, #44             ; 0x2c frame
    914d4: 7808       ldrb   r0, [r1, #0]        ; class index byte of arg1
    914d6: 468b       mov    fp, r1              ; fp = arg1 = per-VAP/class object
    914d8: 9205       str    r2, [sp, #20]       ; [sp+0x14] = arg2 = host list head L2
    914da: f004 fe68  bl     0x961ae             ; class object by index
    914de: 4605       mov    r5, r0              ; r5 = resolved class object
    914e0: 4630       mov    r0, r6
    914e2: f7af fbea  bl     0x40cba             ; info = FUN_40CBA(msg)
    914e6: 9002       str    r0, [sp, #8]
    914e8: 4630       mov    r0, r6
    914ea: f7af fbf0  bl     0x40cce             ; FCptr = FUN_40CCE(msg)
    914ee: 2301       movs   r3, #1
    914f0: f88d 3019  strb.w r3, [sp, #25]        ; forward flag = 1 (sp+0x19)
    914f4: 9b02       ldr    r3, [sp, #8]
    914f6: 9004       str    r0, [sp, #16]        ; [sp+0x10] = FCptr
    914f8: f8b3 0013  ldrh.w r0, [r3, #19]        ; u16[info+0x13] = RX user id
    914fc: f045 fa8f  bl     0xd6a1e             ; user object by id
    91500: f8db 94b8  ldr.w  r9, [fp, #1208]      ; r9 = u32[fp+0x4B8] = band object
    91504: 4682       mov    sl, r0              ; sl = user object
    91506: f1b9 0f00  cmp.w  r9, #0
    9150a: d000       beq.n  0x9150e
    9150c: b97d       cbnz   r5, 0x9152e          ; band != 0 && class != 0 -> continue
    9150e: ...                                     ; else log 0x7D7 and return 100

So: **r6 = frame/node; fp = the per-VAP/class object passed by the CRX builder (arg1);
r5 = FUN_961AE(fp[0]) = the resolved class object (arg1 to FUN_8F77C); r9 = u32[fp+0x4B8] = the
band object (arg0 to FUN_8F77C); sl = FUN_D6A1E(u16[info+0x13]) = the per-user object (may be
NULL); [sp+0x14] = the L2 host list head (appended to at the end).** The 0x91506/0x9150C gate
is the only early return before the dispatch: band==0 or class==0 -> log 0x7D7 -> return 100
(impossible on a live AP; both are non-NULL in every round268 read). [V]

### 3.2 The management branch and the append [V]

    9152e: 9b04       ldr    r3, [sp, #16]
    91530: 781b       ldrb   r3, [r3, #0]        ; FC byte0
    91532: f003 030c  and.w  r3, r3, #12
    91536: 2b04       cmp    r3, #4
    91538: f040 81d3  bne.w  0x918e2             ; NOT data -> management dispatch
    ...
    918e2: 9b04       ldr    r3, [sp, #16]
    918e4: 781b       ldrb   r3, [r3, #0]
    918e6: f013 0f0c  tst.w  r3, #12
    918ea: d138       bne.n  0x9195e             ; (data only; mgmt falls through)
    918ec: f8bb 2188  ldrh.w r2, [fp, #392]      ; u16[fp+0x188] driver mgmt bitmap
    918f0: 091b       lsrs   r3, r3, #4          ; subtype
    918f2: fa42 f303  asr.w  r3, r2, r3
    918f6: 07db       lsls   r3, r3, #31
    918f8: d505       bpl.n  0x91906             ; bit clear -> no marker
    918fa: 9b02       ldr    r3, [sp, #8]
    918fc: 9a02       ldr    r2, [sp, #8]
    918fe: 795b       ldrb   r3, [r3, #5]
    91900: f043 0320  orr.w  r3, r3, #32         ; info[+5] |= 0x20 (marker only)
    91904: 7153       strb   r3, [r2, #5]
    91906: f1ba 0f00  cmp.w  sl, #0
    9190a: d015       beq.n  0x91938             ; no user object -> skip 7-slot callback loop
    9190c: b16e       cbz    r6, 0x9192a         ; frame NULL -> log 0xD32 (still calls)
    9190e: 2400       movs   r4, #0
    91910: 4f1c       ldr    r7, [pc, #112]      ; (0x91984) = 0x001747c4 (hook table base)
    91912: 19e3       adds   r3, r4, r7
    91914: f8d3 3320  ldr.w  r3, [r3, #800]     ; hook[k] at 0x1747C4+0x320+4k
    91918: b11b       cbz    r3, 0x91922
    9191a: 4632       mov    r2, r6
    9191c: 4651       mov    r1, sl
    9191e: 4628       mov    r0, r5
    91920: 4798       blx    r3                   ; hook(class, user, msg)
    91922: 3404       adds   r4, #4
    91924: 2c1c       cmp    r4, #28              ; 7 slots
    91926: d1f4       bne.n  0x91912
    91928: e006       b.n    0x91938
    9192a: 4633       mov    r3, r6
    9192c: 462a       mov    r2, r5
    9192e: f640 5132  movw   r1, #3378           ; log 0xD32
    91932: 4815       ldr    r0, [pc, #84]       ; (0x91988)
    91934: f7b0 fa5e  bl     0x41df4
    91938: f10d 0319  add.w  r3, sp, #25          ; r3 = &flag
    9193c: 4632       mov    r2, r6              ; r2 = frame
    9193e: 4629       mov    r1, r5              ; r1 = class object
    91940: 4648       mov    r0, r9              ; r0 = band object
    91942: f7fd ff1b  bl     0x8f77c             ; THE management forwarder
    91946: 4604       mov    r4, r0
    91948: b148       cbz    r0, 0x9195e          ; nonzero -> error path (log 0x7F8), NO append
    9194a: f89b 3000  ldrb.w r3, [fp]
    9194e: 4602       mov    r2, r0
    91950: 061b       lsls   r3, r3, #24
    91952: f003 6370  and.w  r3, r3, #251658240  ; 0xf000000
    91956: f44f 61ff  mov.w  r1, #2040           ; log 0x7F8
    9195a: 4807       ldr    r0, [pc, #28]       ; (0x91978)
    9195c: e680       b.n    0x91660             ; return 100 -> builder frees the node
    9195e: f89d 3019  ldrb.w r3, [sp, #25]        ; flag
    91962: 2b01       cmp    r3, #1
    91964: d103       bne.n  0x9196e             ; flag != 1 -> NO append
    91966: 9905       ldr    r1, [sp, #20]        ; r1 = L2 host list
    91968: 4630       mov    r0, r6               ; r0 = frame node
    9196a: f070 fe7a  bl     0x102662             ; append node to L2
    9196e: 2400       movs   r4, #0
    91970: e5d9       b.n    0x91526             ; return 0

### 3.3 Is there any condition that skips the 0x8F77C call or the append? [V]

For a management frame that already **reached the auth block** (i.e. FUN_8F77C ran, so the call
happened):

1. **The call cannot be skipped.** Once FUN_914CC is entered with non-NULL band/class
   (0x91506/0x9150C, always true on the live AP), the mgmt branch 0x91538 -> 0x918E2 and the
   0x91938-0x91942 call are unconditional. The sl == 0 branch only skips the 7 per-frame hook
   callbacks (0x9190C-0x91928), and r6 == 0 only logs 0xD32 (it still reaches the call). The
   hooks are called *before* the forwarder and do not receive &flag.
2. **The append is gated on exactly two things:** FUN_8F77C's **return value** (must be 0;
   nonzero -> log 0x7F8 -> return 100, builder frees the node, no append) and the **stack flag**
   (byte at sp+0x19; must be 1). The flag is initialised 1 at 0x914EE/0x914F0 and, on the
   management branch, is only ever cleared **inside** FUN_8F77C (the data/!user path's
   strb r3,[sp,#25] at 0x91568 is not reachable for a mgmt frame because 0x91538 branches away
   first). So for a frame whose forwarder ran, the remaining question is purely the callee's
   (return == 0, flag == 1) pair.
3. For the round268 auth, the callee returns 0 with flag 1 (section 1/2): the append at
   0x91966/0x9196A runs. [V code / V\* class table]

---

## 4. Q4 - the append helper 0x102662, the list, its drainer, and the D2H producer

### 4.1 0x102662 is an intrusive doubly-linked-list append, not a queue/credit object [V]

    102662: 684b       ldr    r3, [r1, #4]     ; list->prev (r1 = list sentinel)
    102664: 6001       str    r1, [r0, #0]     ; node->next = list
    102666: 6048       str    r0, [r1, #4]     ; list->prev = node
    102668: 6018       str    r0, [r3, #0]     ; old_prev->next = node
    10266a: 688b       ldr    r3, [r1, #8]     ; list->count
    10266c: 3301       adds   r3, #1
    10266e: 608b       str    r3, [r1, #8]     ; list->count++
    102670: 4770       bx     lr

List sentinel layout: +0 next, +4 prev, +8 count (initialised by FUN_102514:
[0]=self; [4]=self; [8]=0 plus a lock at +0xC). No capacity check, no failure return: the append
can never reject a node. [V]

In the CRX builder the list is **L2, a stack-local list in FUN_B9780** (sp+0x60), initialised by
FUN_102514 at 0xB978D and drained at the end of the same invocation; it is not a fixed-CA
structure. The host-visible state lives one level down, in the hcc message queue selected by
0x102760 (section 4.3). [V]

### 4.2 The CRX builder drain: g1 id13 build + post [V]

After the per-frame loop, FUN_B9780 checks L2 non-empty and drains it:

    ba0a0: 2106       movs   r1, #6
    ba0a2: f896 0d6d  ldrb.w r0, [r6, #3437]    ; channel
    ba0a6: f792 fc85  bl     0x4c9b4             ; per-channel prep
    ba0aa: f04f 0901  mov.w  r9, #1              ; group = 1
    ...
    ba0b6: 9b18       ldr    r3, [sp, #96]        ; = L2 head (sp+0x60)
    ba0b8: 42bb       cmp    r3, r7              ; r7 = &L2 sentinel
    ba0ba: f43f abe0  beq.w  0xb987e             ; empty -> done
    ba0be: 4638       mov    r0, r7
    ba0c0: f048 fa13  bl     0x1024ea             ; pop frame node from L2
    ba0c4: 4605       mov    r5, r0
    ...
    ba0f8: f8b0 b011  ldrh.w fp, [r0, #17]       ; frame_len = u16[info+0x11]
    ba0fc: 7980       ldrb   r0, [r0, #6]         ; dest index = u8[info+6]
    ...
    ba108: f002 fa0c  bl     0xbc524             ; destination/stamp record
    ba110: f102 010c  add.w  r1, r2, #12
    ba114: f5b1 6fd0  cmp.w  r1, #1664           ; frame_len+0x30+0xC <= 0x680 (G8)
    ba118: d90c       bls.n  0xba134
    ...                                          ; G8 fail: log 0x497, band+0xCC5++, free
    ba134: b930       cbnz   r0, 0xba144          ; G7 fail (dest rec NULL): log 0x49F, free
    ba144: 7823       ldrb   r3, [r4, #0]
    ba146: f10b 0b3c  add.w  fp, fp, #60          ; total = frame_len+0x3C
    ba14a: f369 0303  bfi    r3, r9, #0, #4       ; group nibble := 1
    ba14e: 7023       strb   r3, [r4, #0]
    ba150: 230d       movs   r3, #13
    ba152: 71a3       strb   r3, [r4, #6]          ; id := 13  (group1 / id13)
    ba154: 2300       movs   r3, #0
    ba156: f8a4 b004  strh.w fp, [r4, #4]          ; total length
    ba15a: 71e3       strb   r3, [r4, #7]
    ba15c: 7882       ldrb   r2, [r0, #2]          ; dest nibble = u8[dest_rec+2]
    ba15e: 7863       ldrb   r3, [r4, #1]
    ba160: 2102       movs   r1, #2
    ba162: f362 1307  bfi    r3, r2, #4, #4
    ba166: 7063       strb   r3, [r4, #1]          ; hdr[1] high = dest nibble
    ba168: 7843       ldrb   r3, [r0, #1]
    ba16a: 462a       mov    r2, r5
    ba16c: 70a3       strb   r3, [r4, #2]          ; hdr[2] = dest_rec[1]
    ba16e: 7803       ldrb   r3, [r0, #0]
    ba170: 4630       mov    r0, r6
    ba172: 70e3       strb   r3, [r4, #3]          ; hdr[3] = dest_rec[0]
    ba174: f791 fe2b  bl     0x4bdce              ; copy the MPDU into the message
    ba178: 4628       mov    r0, r5
    ba17a: f048 faf1  bl     0x102760             ; POST: hcc queue enqueue
    ba17e: 4604       mov    r4, r0
    ba180: 2800       cmp    r0, #0
    ba182: d098       beq.n  0xba0b6             ; accepted -> next L2 node
    ba184: 4628       mov    r0, r5
    ba186: f048 f9ae  bl     0x1024e6             ; REJECTED: free the node
    ba18a: 4622       mov    r2, r4
    ba18c: f240 41b3  movw   r1, #1203            ; log 0x4B3
    ba190: 4640       mov    r0, r8
    ba192: f787 fefd  bl     0x41f90
    ba196: e78e       b.n    0xba0b6

So the g1 id13 message carries **group 1 (hdr[0] nibble), id 13 (hdr[6]), destination nibble =
u8[FUN_BC524(info[6])+2]** (for the auth frame info[6] = the VAP/class index written at 0xB9F8C,
so the dest nibble is a **class/module-object byte at +2, a runtime value [U]**), then the MPDU is
copied and the message is posted through 0x102760. A nonzero post return frees the node and logs
0x4B3 - that is the "never reached the hcc queue" observable. [V]

### 4.3 0x102760 - the hcc queue enqueue, and the fixed-CA queue state [V]

    102760: b570       push   {r4,r5,r6,lr}
    102762: 4605       mov    r5, r0               ; msg
    102776: f73e f938  bl     0x409ea              ; header resolver
    102782: 7843       ldrb   r3, [r0, #1]
    102784: f3c3 1303  ubfx   r3, r3, #4, #4       ; dest = hdr[1]>>4
    102788: 7243       strb   r3, [r0, #9]         ; hdr[9] = dest
    10279a: f44f 6389  mov.w  r3, #1096            ; 0x448 = dest-record base offset
    10279e: 2218       movs   r2, #24               ; 0x18 stride
    1027a0: 7a41       ldrb   r1, [r0, #9]
    1027a2: fb12 3201  smlabb r2, r2, r1, r3
    1027a6: 4b1d       ldr    r3, [pc, #116]       ; (0x10281c) = 0x00171B6C (hcc instance)
    1027a8: 7801       ldrb   r1, [r0, #0]
    1027aa: 441a       add    r2, r3                ; dest_record = 0x171B6C+0x448+0x18*dest
    1027ac: f001 010f  and.w  r1, r1, #15          ; group = hdr[0] & 0xF
    1027b0: 4610       mov    r0, r2
    1027b2: f7ff ffc7  bl     0x102744             ; group record resolver
    1027b6: 2800       cmp    r0, #0
    1027b8: d0ec       beq.n  0x102794             ; unresolved -> log 0x189, return 0x8B2D
    1027ba: 88e1       ldrh   r1, [r4, #6]         ; id = u16[hdr+6]
    1027bc: 6803       ldr    r3, [r0, #0]         ; group_rec[0] = max_id
    1027be: 4299       cmp    r1, r3
    1027c0: d205       bcs.n  0x1027ce
    1027c2: 6843       ldr    r3, [r0, #4]         ; group_rec[4] = item array
    1027c4: eb03 1301  add.w  r3, r3, r1, lsl #4   ; item = item_array + id*16
    1027c8: 6899       ldr    r1, [r3, #8]         ; item[+8] = STATS counter
    1027ca: 3101       adds   r1, #1
    1027cc: 6099       str    r1, [r3, #8]         ; stats++  <-- per-id accepted-post counter
    1027ce: 6881       ldr    r1, [r0, #8]         ; qidx = u16[group_rec+8]
    1027d0: 4610       mov    r0, r2
    1027d2: f7ff fe7c  bl     0x1024ce             ; queue = queue_array + qidx*0xE4
    1027d6: 4604       mov    r4, r0
    1027d8: 2800       cmp    r0, #0
    1027da: d0db       beq.n  0x102794             ; queue unresolved -> 0x8B2D
    1027dc: f100 060c  add.w  r6, r0, #12         ; &queue->lock
    1027e0: 4630       mov    r0, r6
    1027e2: f7fb fbd4  bl     0xfdf8e              ; lock
    1027e6: f104 0140  add.w  r1, r4, #64          ; &queue->list (queue+0x40)
    1027ea: 4602       mov    r2, r0
    1027ec: 4628       mov    r0, r5               ; msg
    1027ee: f7ff ff38  bl     0x102662             ; list_add_tail(queue+0x40, msg)
    1027f2: 4630       mov    r0, r6
    1027f4: 4611       mov    r1, r2
    1027f6: f7fb fbab  bl     0xfdf50              ; unlock
    1027fa: f8d4 40c0  ldr.w  r4, [r4, #192]       ; notifier = queue+0xC0
    1027fe: b14c       cbz    r4, 0x102814         ; NULL notifier: queued, silently undrained
    102800: 2101       movs   r1, #1
    102802: f104 0048  add.w  r0, r4, #72           ; notifier+0x48 = event word
    102806: f7ff fe59  bl     0x1024bc             ; event word := 1
    10280a: 1d20       adds   r0, r4, #4
    10280c: f7c0 f922  bl     0xc2a54              ; wake/schedule the consumer thread

Supporting resolvers [V]: 0x102744(dest_rec, group) = map=[dr+4]; groups=[map+0x10];
group_rec = [dr+0x10] + 0xC*group; valid only when group < u16[map+0x10];
0x1024CE(dest_rec, qidx) = queue = [dr+8] + qidx*0xE4 valid only when
qidx < u16[[dr+4]+8].

**Fixed CAs (firmware RAM, phys = CA + 0x406B8000):**

| what | CA | how pinned |
| --- | --- | --- |
| hcc instance | 0x171B6C | literal at CA 0x10281C (1b6c 0017) [V] |
| destination record 0 | 0x171FB4 | hcc+0x448 [V] |
| dest_record+8 = queue-array pointer (runtime) | 0x171FBC | expected 0x171B70 (hcc+4), lane P14 [V code / V\*] |
| queue 0 (group 1/3) | [0x171FBC] + 0 | stride 0xE4; q1 = +0xE4, q2 = +0x1C8 [V] |
| queue0 list head | queue0+0x40 | list next/prev/count at +0x40/+0x44/+0x48 [V] |
| queue0 list count | queue0+0x48 | the "pending messages" count [V] |
| queue0 notifier | queue0+0xC0 | installed by hcc init; NULL = never drained [V] |
| dest_record+0x10 = group-array pointer | 0x171FC4 | expected 0x171F54 (hcc+0x3E8) [V code / V\*] |
| group 1 record | [0x171FC4] + 0xC | {u32 max_id=40; u32 item_array; u16 qidx=0} [V code / static table below] |
| group1 item_array | [group1+4] | static template value 0x1191B8 [V] |
| **g1 id13 stats** | item_array + 13*16 + 8 | increments once per accepted 0x102760 post of g1/id13 [V] |

The static template tables were re-read byte-for-byte from the image (section 8.2): the hcc map at
CA 0x103FB8 (+8=3 queues, +0x10=7 groups, +0x18=queue-config 0x1040C0, +0x1C=0x10CFC8
thread-spec table, +0x24=group table 0x10CF74, +0x28=queue records 0x1040A8), and the group table
0x10CF74 whose group-1 record is 01 00 | 00 00 | b8 91 11 00 | 28 00 00 00 = group 1, **qidx 0**,
item_array 0x1191B8, max_id 40. Group 1 therefore lands in **queue 0** (the host/transport queue),
via the group-1 record staged into RAM. [V]

### 4.4 Who drains queue0, and under what credit/ring conditions [V]

* The hcc init creates three consumer threads from the thread-spec table CA 0x10CFC8 (stride 0x30):
  record 0 = **"HCC TX Thread"**, entry **0xC515E**; record 1 = "HCC RX Thread", entry 0x102552;
  record 2 = "HCC OAM Thread", entry 0xC515F (read from the image: names + +0x28 entry words).
  Queue k is attached to consumer k (queue-config byte +3; q0 = 0; init code at
  0x4809E-0x48102 inserts the queue into the consumer list and stores queue+0xC0 = consumer) [V].
* The HCC TX Thread drain (0xC515E) processes a queue as follows:

      C51E0: ... ldr r6,[r3, r2, lsl #2]     ; per-type record from [consumer->chip+0x14]
      C520A: ... blx r3                       ; chip-ops callback [table+0x1C](r0=type rec, r1=&out4)
              -> out4.u16@+2 = per-round CREDIT/LIMIT
      C5220: ldr r9,[r3,#4]                   ; u16[queue_config+4] = batch cap (q0 = 0x64 = 100)
      C522A: cmp r9,r2 / movcs r9,r2          ; r9 = min(batch cap, credit)
      C5236: lock queue+0xC
      C5248: FUN_102530(queue+0x40 -> queue+0x80) ; splice pending msgs to processing list
      C5256: unlock
      C526A: FUN_C510A(local_list, queue+0x80, r9) ; move up to r9 msgs to a local list
      C5280: ... blx r3                       ; chip-ops callback [table+0x18](ctx, {0,rec,list})
                                              ;   = the D2H send/deposit callback

  So the **credit/ring condition** on the firmware side is: if the chip-ops credit callback returns
  0 (or fewer than the pending count), the TX thread moves fewer/zero messages this round and they
  stay in queue+0x40 (the list count grows). The callback pointers are *(0x17081E)/*(0x170822)
  (the chip-ops table and its context; the ops-table install site is boot-time and not pinned here
  [U]); the deposit itself is the ETE op (below). [V drain code / V\* ops-table interpretation]
* The deposit chain (cited wifi-rx-d2h-post, re-derived here byte-wise):
  ETE ops table CA 0x10CEDC +0x10 = **0xC61E0** deposit; 0xC61E0: node = {buf_dev_va,
  (len<<16) | flags | 0x0D2B}, 0xC192A ring commit (base=[rec], idx=[rec+0xC]&0x3FF, node at
  base+8*idx), then d2h_notify(chip 0, 6) = **0xC6170**, then [rec+0x340]++ deposit counter.
  0xC6170: id<=0xA, chip==0; g = *(0x172130); lock g+0xC0; if (g+0xB8 >> id) & 1 already
  set -> 0x8B2D; else set g+0xB8 |= 1<<id; if in-flight latch g+0xB4 != 0 -> deferred (return 0
  with the bit left in g+0xB8); else g+0xB4 = mask; *(g+0x9C) = mask (writes the **out[1]**
  bitmap register); g+0xB8 = 0; *(g+0xA4) |= 1 (doorbell). The deferred shadow is flushed by
  0xC6108 (*g+0xB0 = 1, poll out[1] until 0, publish g+0xB8). [V]
* **No per-message-type test exists in the deposit/notify half**: the notify id is a mailbox bitmap
  bit (6), not the hcc group/id; the ring wraps silently at depth 32 (no occupancy check). So
  "g1 id13 vs g1 id3" cannot be discriminated downstream of 0x102760; the discriminator is the
  class-dependent **destination nibble** (u8[dest_rec+2]) chosen at 0xBA15C. [V code / V\* prior lane]

---

## 5. Q5 - is there a stable read-only observable of "queued but undelivered"? (yes)

The firmware-side host-bound pipeline exposes **a set of independent read-only counters/words**, all in
the firmware-RAM window that the A7/A8/A11 probes already read (phys = CA + 0x406B8000):

| # | observable | CA (follow pointers) | width | steady state | a queued/undelivered auth shows |
| --- | --- | --- | --- | --- | --- |
| O1 | **g1 id13 item-stats** (accepted 0x102760 posts for group1/id13) | [0x171FC4] + 0xC = group1 rec; [g1+4]+13*16 -> +8 | u32 | grows only with RX mgmt; 0 delta on a quiet boot | **+1 per auth that was built/posted**; 0 delta while the snapshot updated = post rejected (never reached hcc) |
| O2 | **queue0 list count** (pending, not yet moved by the TX thread) | q0=[0x171FBC]; count @q0+0x48 | u32 | 0 after each TX round (may transiently be >0) | stays >0 across the client window = TX thread/credit not draining |
| O3 | **queue0 notifier** (consumer registered?) | q0+0xC0 | u32 | nonzero (points into the consumer array at hcc+0x454) | 0 = no transport customer at all (permanent pend) |
| O4 | **D2H notify in-flight latch / deferred shadow** | g=*(0x172130); g+0xB4 (latch), g+0xB8 (shadow) | u32 | both 0 | latch != 0 for long / shadow != 0 = notify back-pressure (deposit done, host not acked) |
| O5 | out[1] mailbox bitmap (device IO) | CA 0x40039014 (u32; read-only; NOT the RC misc window) | u32 | 0 when idle | 0x40 (bit6 = D2H data staged) stuck = host not draining the mailbox |
| O6 | band/device counters | band0 dev object 0x174BF0 +0xCC0/+0xCC1/+0xCC5/+0xCCE (CAs 0x1758B0/...B1/...B5/...BE) | u8 | static at rest | +0xCC5 = CRX-builder G8 drop; +0xCCE = 0x102760 post failure; +0xCC0/+0xCC1 = RX producer/decoder progress |
| O7 | class-object R1 bytes and dest stamp | class table 0x171458+4i, base 0x171504; class00 = 0x119758 (live) | u8 | type=2, state=1, bmp=0x188; +0/a/b/c = dest stamp | +4/+0xE changed = tail gate; +2 (dest nibble) != 0 = post routed off dest 0 (see O1) |
| O8 | 0x8F77C return/flag outcome | not in RAM; the auth snapshot proves entry | - | - | snapshot update + O1 delta 0 + O6 counters 0 = drop after snapshot but before post (only if post fails) |

Host-side confirmations already exist (T2 census id13_events/auth30, ap-mlme wire rx
queued/delivered, and the G18 config_syn wait). **No single stable CA holds the L2 (it is a stack
list in FUN_B9780), so the enqueue proof must use O1 (the item-stats counter), not a list head.**
[V for the counters' existence and update sites; U for their values on any particular boot]

---

## 6. CONCLUSION - where the auth is actually lost

### 6.1 What the code decode establishes for the round268 frame [V]

1. The frame enters the CPU0 auth block (snapshot band0+0x1AC4 ts/seq/SA updated - A8/A11,
   rx-attrib-postfire.txt).
2. The auth block's duplicate/rate/attack exits did not run (user record byte-identical; user 0's
   +0x204 bit0 == 0; A8/A11), so the flag is untouched by the block.
3. chip+0x51C = 0x00 that boot, so the only other flag-clearing sub-block (0x90042-0x900E6) is
   skipped; the FC 0xB0 path then sets **flag = class[0xE] = 1** at 0x906C8.
4. 0x9086A -> 0x908E4; peer lookup misses for the unassociated SA -> **0x911FC -> 0x914A0 ->
   0x9148C**; tail predicate false for every live class object -> **bne.w 0x8F9B6 = return 0,
   flag 1**.
5. The caller appends the frame to the builder's L2 at 0x9196A (no gate can skip it).
6. The builder drains L2 at 0xBA0A0-0xBA17A, builds **g1 id13** and posts it via 0x102760
   into hcc **queue0** (group 1 -> qidx 0).

Therefore the A9/Phase-3 "forwarder drop" premise is **dead for round268**, and the A9 fallback
"peer-lookup failure is the drop" is also **dead** (Q1/Q2). The loss is downstream of the append.

### 6.2 Ranked candidates and the discriminating check

| rank | candidate | firmware evidence for/against | discriminating check |
| --- | --- | --- | --- |
| **R1** | **ENQUEUED-BUT-NOT-DELIVERED via the hcc/D2H delivery stall** (the H4/64-node family): the g1 id13 is built and posted, but queue0/TX-thread/deposit/notify/host-read does not deliver it | the same round268 boot already logged a G18 **config_syn timeout** (g1 id3, also queue0) and the D2H DIRECT decode saw only id1_seen=1 id2_seen=1; id13 events for the whole boot = 1 (a 410-B non-auth frame) - the host-bound g1 stream was nearly dead during AP start, **before** the client | O1 +1, O2 returns to 0, O4/O5 show latch/shadow or out[1] stuck, O6 static, host census auth30 still 0 -> R1 confirmed (loss = transport/deposit/host read) |
| **R2** | **enqueued into hcc queue0 but never drained** (TX thread not scheduled / credit callback 0 / notifier NULL) | queue drain is credit-gated (4.4); a NULL notifier queues silently (0x1027FA) | O1 +1 and **O2 stays elevated** across the burst; O3 == 0 is the hard form |
| **R3** | **never reached the hcc queue**: 0x102760 rejected the g1 id13 at 0xBA17A (group/queue resolution or dest record invalid, e.g. dest nibble != 0) | possible only if the destination nibble u8[FUN_BC524(info[6])+2] != 0; the dest stamp byte is runtime [U]; rejected node is freed and only log 0x4B3 is emitted | **O1 delta 0** while O7 shows the snapshot updated and O6 counters 0; read the dest nibble (O7+2) and dest/group pointers |
| **R4** | append skipped by a pre-append flag clear | code-excluded: no auth-path flag clear except the tail gate (falsified) and the auth-block exits (bench-excluded); chip51C=0 skips the 0x9004x block | O7 +4/+0xE and the tail-gate bytes; a return/flag drop would need class type2&state0 - absent from the live table |

The round268 bench datum cannot rank R1 vs R2 vs R3 because its delivery channel was itself
stalled; the probe in section 7 settles it in one boot.

---

## 7. Read-only driver probe design ("poststate")

Extend the A11 authclass attribute family with one new read-only sysfs attribute poststate
(same file hi5622_cfg80211.c, same guards: fail-closed !ctx || !ctx->windows_programmed, no
writes, no locks, no /dev/mem, no module params). **None of the reads below is a write; the probe
never posts a frame.**

### 7.1 Reads (fixed CA + documented indirections; all aligned u32; extraction by shifts)

| row | what | CA to read | extraction | expected / interpretation |
| --- | --- | --- | --- | --- |
| H0 | hcc instance sanity | 0x171B6C | u32 | optional cross-check only |
| H1 | dest0 record: queue-array ptr | 0x171FBC | u32 | expect 0x171B70 (else skip rows that deref) |
| H2 | dest0 record: group-array ptr | 0x171FC4 | u32 | expect 0x171F54 |
| Q1 | queue0 state | H1+0x08 | u32 | expect 1 |
| Q2 | **queue0 list count** (pending) | H1+0x48 | u32 | steady 0; >0 = undrained |
| Q3 | **queue0 notifier** | H1+0xC0 | u32 | nonzero = transport customer registered; 0 = never drained |
| Q4 | queue0 notifier flag | H1+0xC4 | u32 | informational |
| G1 | group1 rec max_id | H2+0xC | u32 | expect 40 |
| G2 | group1 item_array | H2+0xC+4 | u32 | expect 0x1191B8 (follow) |
| G3 | group1 qidx | H2+0xC+8 | u16 | expect 0 (= queue0) |
| **I1** | **g1 id13 item stats** | G2 + 13*16 + 8 | u32 | the accepted-post counter |
| I2 | g1 id3 item stats (control, config_syn) | G2 + 3*16 + 8 | u32 | delivery-channel liveness control |
| C0 | class00 object ptr | 0x171458 + 0 | u32 | expect 0x119758 (live, A11) |
| C1 | class00 dest stamp bytes | C0+0 | u32 | bytes [0]=idx [1]=hdr[2] source [2]=**dest nibble** [3]=- |
| C2 | class00 type / state / bmp | C0+4 / C0+0xC (byte2) / C0+0x188 | u8/u8/u16 | expect 2 / 1 / 0x3c15 |
| B0 | band0 dev object | 0x174BF0 + 0xCC0/+0xCC1/+0xCC5/+0xCCE (0x1758B0/B1/B5/BE) | u8 each | counters O6 |
| D1 | D2H notify object ptr | 0x172130 | u32 | g; skip deref rows if 0/out of window |
| D2 | **notify in-flight latch** | g+0xB4 | u32 | expect 0 |
| D3 | **notify deferred shadow** | g+0xB8 | u32 | expect 0 |
| A1 | auth-block entry witness (existing rx_attrib) | band0 0x15CA08 +0x1AC4 (ts), +0x1AD0 (seq) | u32/u16 | ts jumps, seq=1, SA=client |
| R1 | host census (existing) | T2 line | - | id13_events auth30 |

Read budget: ~30 aligned words + at most 3 pointer dereferences, each bounds-checked against the
driver's firmware-RAM CPU window before use (same rule as A11: zero/out-of-range -> SKIPPED, no
deref). If the window is not programmed the attribute prints one line and reads nothing. [read-only
proof: only hi5622_fw_ram_read() on fixed offsets/derived pointers; zero write/post/register paths
in poststate_show()]

### 7.2 Output format (one header + one line per row, ~2 KB max)

    poststate: READ-ONLY CPU0 host-forward/queue probe (no writes, no posts)
    hcc: dest0=0x171fb4 qbase=0x171b70(expect 0x171b70) gbase=0x171f54(expect 0x171f54)
    queue0: state=%u count=%u notifier=0x%08x flag=%u
    group1: max_id=%u item_array=0x%08x qidx=%u | g1id13_stats=%u g1id3_stats=%u
    class00: ptr=0x%08x idx=%u dest_nibble=%u f1=%u f2=%u type=%u state=%u bmp=0x%04x
    d2h: notify=0x%08x latch=0x%08x shadow=0x%08x
    band0: cc0=%u cc1=%u cc5=%u cce=%u | lastauth ts=0x%08x seq=%u

(If any deref target is zero/out-of-window print SKIPPED and stop that row only.)

### 7.3 One-boot decision matrix (read pre-burst and post-burst, same boot)

| I1 delta | Q2 | D2/D3 or out[1] | host census auth30 | verdict | next |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | any | 0 | **R3** - the g1 id13 was built but 0x102760 rejected it (or it was never built): read C1 dest_nibble; if != 0 the dest record is off dest0 -> the routing byte is the gate | if dest_nibble == 0, the only remaining R3 form is a NULL FUN_BC524 record (log 0x49F) or G8 (B0 +0xCC5) |
| >=1 | returns to 0 | latch/shadow != 0, out[1] bit6 stuck | 0 | **R1** - enqueued and drained, delivery stalled in the transport/notify/host stage | instrument the ring producer/host reader; the auth is not an RX-path drop |
| >=1 | stays >=1 | any | 0 | **R2** - enqueued but queue0 not drained: inspect Q3 (notifier 0 = no customer) and the TX-thread credit | the credit callback ([table+0x1C]) / consumer registration is the gate |
| >=1 | 0 | 0 | auth30>=1 | path works; the earlier no-delivery was the station's host-side state | close |

**Liveness normalization (mandatory):** read I2 (g1 id3) and/or D2/D3 and out[1] in the same boot.
If the g1/id3 control counter or the D2H notify path is dead, the boot cannot convict the auth path
(round268 was such a boot: G18 config_syn timeout + D2H DIRECT id1_seen=1 id2_seen=1).

If the host cannot be fired: the decisive alternative is a **one-byte firmware cause test** at the
g1 id13 post site - not a forwarder patch. E.g. change the L2 drain's post-failure path to bump a
dedicated counter at a fixed CA (still needs a fire), or patch 0xBA15C to force dest nibble 0
(7882 ldrb r2,[r0,#2] -> 2200 movs r2,#0, 2 bytes) - if the auth then reaches the host, R3 is
confirmed; if not, R1/R2 stands. This is the only way to separate "posted" from "delivered" without
the RAM probe.

---

## 8. Evidence

### 8.1 Tools / environment (host-only)

    OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    sha256sum $FW   # 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b

Working recipe (CA = file offset + 0x40000): $OD -D -b binary -m arm -M force-thumb
--adjust-vma=0x40000 --start-address=CA --stop-address=CA2 $FW. objdump SIGSEGVs on some start
addresses; retry a few bytes later (e.g. 0x90BC0 failed, 0x90BC4 worked). Ghidra dump used for
cross-check: /tmp/ghfw/dump.c (functions FUN_0008f77c, FUN_000914cc, FUN_001028f4,
FUN_00102760, FUN_00102662, FUN_000b9780, FUN_000c515e-adjacent helpers). Capstone linear
sweep 0x8F77C..0x914CC used for the corrected flag-store census (section 10.1).

Windows reproduced in this document:

    $OD ... --start-address=0x908E4 --stop-address=0x90900 $FW    # peer lookup call + miss branch
    $OD ... --start-address=0x1028F4 --stop-address=0x102A08 $FW  # FUN_1028F4 contract
    $OD ... --start-address=0x911F0 --stop-address=0x91250 $FW    # rescue/free block
    $OD ... --start-address=0x914A0 --stop-address=0x914D0 $FW    # tail gate
    $OD ... --start-address=0x914CC --stop-address=0x91540 $FW    # caller prologue / data-vs-mgmt
    $OD ... --start-address=0x918E0 --stop-address=0x91972 $FW    # marker, hooks, call, append
    $OD ... --start-address=0x102660 --stop-address=0x102672 $FW  # list append
    $OD ... --start-address=0xBA090 --stop-address=0xBA1A0 $FW    # L2 drain, g1 id13 build, post
    $OD ... --start-address=0x102750 --stop-address=0x102820 $FW  # 0x102760 queue enqueue
    $OD ... --start-address=0xC5150 --stop-address=0xC52A8 $FW    # HCC TX thread drain + credit
    $OD ... --start-address=0xC6170 --stop-address=0xC6260 $FW    # d2h_notify + deposit op
    $OD ... --start-address=0xC1920 --stop-address=0xC1970 $FW    # ring commit
    $OD ... --start-address=0x47EE0 --stop-address=0x48140 $FW    # hcc init: queue/consumer objects
    $OD ... --start-address=0x8F820 --stop-address=0x8F880 $FW    # auth-block entry + probe/host-filter split
    $OD ... --start-address=0x8FA90 --stop-address=0x8FBC8 $FW    # class gates (auth path)
    $OD ... --start-address=0x8FEB0 --stop-address=0x8FF10 $FW    # subtype split + 0xD0 branches
    $OD ... --start-address=0x8FF60 --stop-address=0x90060 $FW    # memcmp, 0x51C gate

### 8.2 Static tables quoted from the image (file reads)

CA 0x103FB8 (hcc map): +0x08 = 03 (queues), +0x10 = 07 (groups), +0x18 -> 0x1040C0,
+0x1C -> 0x10CFC8, +0x24 -> 0x10CF74, +0x28 -> 0x1040A8.

CA 0x10CF74 (12-byte group records): g0 {0,1,0x119438,50}, **g1 {1,0,0x1191B8,40}**,
g2 {2,1,0x118F08,43}, g3 {3,0,0x118DB8,21}, g4 {4,2,0x10CF24,5}, g5 {5,1,0,0},
g6 {6,0,0,0}.

CA 0x10CFC8 (thread specs, 0x30 stride): "HCC TX Thread" entry word at +0x28 = 0x000C515F;
"HCC RX Thread" entry = 0x00102553; "HCC OAM Thread" entry = 0x000C515F.

CA 0x10CF24 (g4 item array, 5*16 B) confirms the item layout {u32 id, u32 handler, u32 x,
u32 x}: id0..id4 = 0..4 with handler 0 (host-bound groups have no local handler), and the
array ends exactly at 0x10CF74 = the group table. 0x102760 increments item+8 (stats).

CA 0x10281C literal = 0x00171B6C (hcc instance); CA 0x102818 = log line pointer; CA 0x172130
= D2H notify object pointer; CA 0x10281C/0x10CEDC/0x10CF74 verified byte-wise in section 8.2's
hexdumps (not reproduced as vendor bytes).

### 8.3 Round268 bench pins (cited, not re-derived)

build/linux-kbuild/waves/round268-authclass/:
rx-attrib-postfire.txt (lastauth ts=0x00cfad40 seq=1 SA=[client-mac-redacted]),
authclass-postfire.txt (class00 ptr=0x00119758 idx=0 type=2 state=1 bmp=0x3c15 band=0x0015ca08;
class04 type=1 state=0; class18 type=0 state=0; chip51C=0x00 chip6DC=0x0000),
census-postfire.txt (id13_events=1 auth30=0 probe191=0 b160_511=1 min_wire=max_wire=410),
box-out.log (G18 no config_syn response, mgmt path rx_delivered=1, D2H DIRECT
id1_seen=1 id2_seen=1 excp_info=1), fire.log (client pre-started 22:12:07, AP committed
22:12:20), client.log (4 auth timeouts), L1-RESULT.md.

---

## 9. Citation block (for lane REPORT section and an EVIDENCE-INDEX row)

REPORT section draft:

> **A12 (host-only, 2026-12-02) - the post-snapshot lost path is not in the forwarder.** The
> unicast 0xB0 auth that entered the CPU0 auth block in round268 was not dropped by the peer-lookup
> continuation, the rescue/free block, or the caller gates. At 0x908E4 the class object's
> station-table lookup FUN_1028F4(class, SA=addr2, 6, &out) misses for the unassociated SA
> (returns 0x8B2D; miss value 0xFFF) and the code branches at 0x908F4 **directly to 0x911FC**, the
> flag re-evaluation; with the forward flag at 1 (set for 0xB0 at 0x906C8, auth-block exits
> bench-excluded) it goes 0x911FC -> 0x914A0 -> 0x9148C, and because no live class object satisfies
> class_obj[+4]==2 && class_obj[+0xE]==0 the tail gate takes bne.w 0x8F9B6 = return 0 with
> flag 1 -> the caller's append at 0x91966/0x9196A **runs**. The 0x911F6-0x91246 provisional
> flag=0/rescue/free block is reachable only from action/control/beacon branches; the only route
> from 0x914A0 into it is the falsified tail gate. The caller (FUN_914CC(frame, vap_class,
> host_list): r6=frame, fp=vap object, r5=class object, r9=band, sl=user object) cannot skip the
> FUN_8F77C call for a management frame; the append is skipped only by a nonzero return (log 0x7F8)
> or flag != 1. The frame is then built into a **group1/id13** hcc message by the CRX builder's L2
> drain (0xBA0A0-0xBA17A: pop, G8 cap 0x680, G7 FUN_BC524 dest record, hdr[0]=1, hdr[6]=0xD,
> dest nibble u8[dest_rec+2], post 0x102760 at 0xBA17A, failure -> free + log 0x4B3) and queued to
> hcc **queue0** (group-1 static record: qidx 0, item_array 0x1191B8, max_id 40; hcc instance
> 0x171B6C, dest record 0 0x171FB4, queue array ptr 0x171FBC, group array ptr 0x171FC4; drained by
> the "HCC TX Thread" entry 0xC515E with a per-round credit = min(u16[queue_cfg+4], chip-ops
> credit callback) before the ETE deposit 0xC61E0 -> 0xC192A -> d2h_notify 0xC6170). **Conclusion:**
> ENQUEUED-BUT-NOT-DELIVERED is the leading class for round268; the boot was confounded by the
> known D2H delivery stall (G18 config_syn timeout in the same boot; D2H DIRECT saw only id1/id2;
> id13 total = 1 non-auth 410-B frame), so never-enqueued is not excluded only for the
> post-rejection form (0x102760 returning 0x8B2D, e.g. a nonzero destination-nibble byte
> u8[class_obj+2]). Read-only discriminator: the g1 id13 item-stats counter (item_array+13*16+8),
> queue0 list count/notifier (+0x48/+0xC0), band +0xCC5/+0xCCE, and the D2H notify latch/shadow
> (*(0x172130)+0xB4/+0xB8) plus out[1] 0x40039014 - one pre/post pair per boot after a proven-live
> delivery channel. A12 gives the probe design and the corrected flag-store census (A9's 20-row
> census missed 5 stores: 0x90644, 0x9089A, 0x908C2, 0x90BEC, 0x90FA6 - all non-auth).

EVIDENCE-INDEX row:

| claim | artifact | regeneration |
| --- | --- | --- |
| The auth path after the snapshot ends at 0x911FC -> 0x914A0 -> 0x9148C and returns 0 with flag 1 (append runs); the 0x911F6/0x91246 rescue/free block is unreachable from the auth path; the g1 id13 is built at 0xBA0A0-0xBA17A and queued via 0x102760 to hcc queue0 (hcc 0x171B6C / dest0 0x171FB4 / queue-array 0x171FBC / group-array 0x171FC4); round268 is confounded by the D2H stall | this doc sections 1-7/8; pinned FIRMWARE.bin sha256 7fc87e20...c3ef311b; round268 wave dir | $OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x908E4 --stop-address=0x90900 $FW (miss -> 0x911FC); --start-address=0x911F0 --stop-address=0x91250 (rescue/free); --start-address=0x918E0 --stop-address=0x91972 (call+append); --start-address=0xBA090 --stop-address=0xBA1A0 (g1 id13 build/post); --start-address=0x102750 --stop-address=0x102820 (queue enqueue + stats). Cross-check Ghidra FUN_0008f77c, FUN_000914cc, FUN_001028f4, FUN_00102760, FUN_000b9780 |

---

## 10. Corrections to prior lanes and honest uncertainties

### 10.1 Corrected flag-store census in FUN_8F77C (A9 section 4 missed 5) [V]

Capstone sweep over CA 0x8F77C-0x914CC for stores through the [sp,#12] (or [sp,#0xc]) pointer
found A9's 20 rows **plus five more**:

| store CA | value | predicate / reachability | on the auth path? |
| --- | --- | --- | --- |
| 0x90644 | r9 (context) | 0xE0-action block after FUN_102476(0x50F2,...) found a body TLV | no (probe/action sub-block reached from the 0x907F8 0xD0 tree) |
| 0x9089A | 0 | class type 1 + FC 0xD0 + peer lookup miss (0x90892 beq 0x90F52 else 0x90896 movs r3,#0) | no (class type 1) |
| 0x908C2 | r7 (=0) | class type 1 + 0x50 probe-response with BSSID == class+0x494 (memcmp at 0x908A4) | no |
| 0x90BEC | r9 (=0) | beacon 0x80 / probe-resp 0x50 block, class[0xE] == 3 (0x90BE0) | no |
| 0x90FA6 | r7 (=0) | peer-found path 0x90F52 (0x9098A class-1 0x0B action path) | no |

Also note A9 row #9 places 0x9015C in the chip+0x51C sub-block; it is actually in the **0x40
probe-subtype block** after 0x90136 bne.w 0x906C2 (reached from the class type==2 & state==1 gate
at 0x9010C-0x90120), i.e. it is *not* skipped by chip+0x51C=0. It remains irrelevant to 0xB0 (the
probe branch is FC&0xF0==0x40, auth is 0xB0 -> 0x906C2). The net finding (only the tail gate can
drop a 0xB0 frame on this path) is unchanged.

### 10.2 The 0x8F0CC host-filter path is the probe/multicast delivery route, not the auth route [V]

FUN_8F0CC (0x8F0CC-0x8F11E) sets *flag = 1 only if (a) info[+5] bit5 (the caller's driver
0x02EA marker) is set, or (b) class_obj[+0x470]==1 and the class+0x472 bitmap bit for the frame
subtype is set; otherwise it sets *flag = 0 and frees the node at 0x1024E6. It is called from
0x8F86E (the non-broadcast-multicast/non-probe branch of the addr1 test) and from the addr3==0
branch at 0x8FF74; that is why round263 (MGMT_FILTER=0, no marker) killed *all* delivery while the
auth block entry also stopped. This does **not** give the auth frame a drop: the auth takes
0x8F82E -> 0x8FAC8 -> ... -> the tail gate, and its marker is not needed because the flag is set
explicitly at 0x906C8. [V]

### 10.3 Uncertainties [U]

1. **Destination nibble of the g1 id13** = u8[FUN_BC524(info[6])+2], where FUN_BC524(idx) =
   u16[chip+0x6DC] + u32[chip+0x630+4*idx] (the same class table A11 read; live class00 pointer
   0x119758). The byte class00[+2] is runtime; if it is 0 the message goes to dest record 0 /
   queue0; if nonzero the group/queue resolution may fail and 0x102760 returns 0x8B2D (R3). [U -
   probe row C1]
2. **Which class index the CRX builder dispatches for the auth** (band-object VAP-list bytes at
   band+0..+count) is not read by any probe yet; both candidate live classes (00 type2/state1 and
   18 type0/state0) pass the tail gate, so this does not change the append verdict, but for O1/O7
   bookkeeping the probe should read u8[band0+0]/u8[band0+0x12] (band0 = 0x15CA08). [U]
3. **The hcc TX-thread credit callback** ([*(0x17081E)]+0x1C, ctx *(0x170822)) is installed at
   boot; its function CA is not pinned in this pass (the ops-table install site is boot-time). The
   drain code (min(batch cap, credit)) is verified; the callback body is [U].
4. **Round268 delivery-channel liveness**: the same boot logged G18 config_syn timeout (g1 id3,
   queue0) and a D2H DIRECT decode of only id1/id2. That is decisive that the auth loss in that
   boot cannot be attributed to the per-frame forwarder, but it also means the round268 datum
   cannot distinguish R1/R2/R3 - the probe must run on a boot whose delivery channel is proven live
   (section 7.3 normalization).
5. The A9 L3 one-byte tail-gate patch is **not** the right next causal test (the tail gate is
   falsified); the correct cause test is the g1 id13 post/delivery site (section 7.3).

---

## 11. Pins

| item | pin |
| --- | --- |
| vendor firmware | /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin, 928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b (re-verified with sha256sum this session) |
| CA convention | CA = file offset + 0x40000; firmware-RAM phys = CA + 0x406B8000; device IO phys = CA + 0x3B8000 (CA range 0x40000000-0x4011FFFF) |
| tools | binutils arm-none-linux-gnueabihf-objdump (pinned toolchain); Ghidra 12.2 dump /tmp/ghfw/dump.c; capstone 5.0.7 (.provision-venv/bin/python) |
| round268 wave | build/linux-kbuild/waves/round268-authclass/ (box-out.log, rx-attrib-postfire.txt, authclass-postfire.txt, census-postfire.txt, fire.log, client.log, L1-RESULT.md) |
| this doc | opensource/docs/incoming/wifi-emission-control/next/trackA/A12-post-snapshot-lost-path.md |
| host-only | no router/SSH/fire/bench contact; no REPORT/EVIDENCE-INDEX/STATUS/ledger edits; no commit/push |
