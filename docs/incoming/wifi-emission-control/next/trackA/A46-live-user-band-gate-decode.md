# A46 - the live-user band gate decoded: the walk's uid is the failing input, not the rate table

STATUS: host-only Phase-A46 deliverable of lane wifi-emission-control, TrackA.  Inputs: the
round296-a44 VALID fire pack (build/linux-kbuild/waves/round296-a44/), the A42/A44/A45 decodes, the
pinned vendor firmware (FIRMWARE.bin sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b;
CA = file offset + 0x40000), /tmp/ghfw/dump.c (the prepped Ghidra dump of that image), and
read-only reads of the installed driver tree /home/shibbityshwab/stockparity/tree.  No router /
SSH / fire / device contact; no driver or fire-script writes; this is the only file written; no
commit.  Grades: [V] re-derived here from a named file/command, [V*] committed prior-lane datum
cited not re-derived, [I] inference, [U] needs a runtime read or a missing decode.

This report applies the a45-verify corrections: (1) the 0x0077 firmware effect is treated as [U]
(see 2.8); (2) the A45 "walkuser -> uid=1" is an [I] re-derivation - the witness read class+0xF8,
not the resolver output, and did not evaluate the FUN_000D3FDC MAC gate or the hash-list node path
(see 2.6/3); (3) no "0x0077 insufficient" conclusion is recorded - svi=2 was inert on this line and
the class user-id writer must be decoded before that lever can be used; (4) the log store is empty
(streaming transport, filter gates on) and is additional evidence only.

---

## 0. THE ANSWER (one paragraph)

The band stage fails at the **pass-2 per-user rate-context test**: FUN_000EE49C(walk_uid, class) != 0
(CA 0xEF3E8 -> 0xEF3EC; its pass-1 twin is CA 0xEF35E -> 0xEF366).  Both passes then fall through to
CA 0xEF43C-0xEF442, which writes status[0]=status[1]=2; the scheduler's band-failure branch
(CA 0x8F252-0x8F284) converts that into state |= 0x20 and does not submit.  Pass 1 is structurally
dead (all eight per-band validity bytes are 0 and vap+0x144c=0 removes the fallback), so pass 2 is
the only live path - and pass 2 needs only a nonzero FUN_000EE49C(uid,r).  The recorded user-1 row is
live (0x20c), so if the walk's uid really were 1 the filler would have set the gate bit at CA 0xEE5E2
and the builder would have submitted; it did not.  Therefore **the walk's uid is not 1** (the fire's
own state/submit evidence forces it, and the builder's 0x4 error bit is absent, so a user id was
resolved), and that is the decode.  The A45 "-> uid=1" printed class+0xF8 - the user_add cache value -
not the firmware resolver output.  The firmware's uid comes from FUN_00102A0C -> FUN_001028F4, whose
type-2 fast path is conditional on a 6-byte compare of class+0xF1..F6 against the **per-band block
CA 0x1A8480 + 0x380*chip + 0x1C0*band + 0xA4** (CA 0x001A8524 for chip0/band0) and whose slow path is
a MAC-keyed hash search over the class's user objects.  The A45 witness never read CA 0x001A8524,
never executed that compare and never walked the hash list, so the resolved-uid branch is UNMEASURED
[I]/[U].  The only writer of CA 0x001A8524 in the CPU image is the firmware's internal per-band
rate-context handler CA 0x66920 (event ids 0x320-0x329) - and our host installs nothing into that
block (all validity bytes 0; no host key).  The minimal correct next action is a witness for that
block, class+0xF1..F6 and the user-object MACs; the minimal functional lever (params 104 -> 105) is a
vendor-parity rate/IE body fill, and only if the witness confirms the per-band context is the stop.

---

## 1. WHERE THE BAND STAGE SITS (re-verified against the pinned image)

Chain: id 0x22 handler CA 0x8F668 -> bind CA 0x8D19C -> **scheduler FUN_0008F120** (CA 0x8F120) ->
per-loop request builder CA 0xEC8A8 (installed thunk CA 0xB80D8) -> class sub-builder table
CA 0x11674C -> **class-1 data sub-builder FUN_000EF2A8 CA 0xEF2A8** -> walk passes -> filler
FUN_000EE4D4 CA 0xEE4D4 -> gate bit req+0x22[7..13] -> back to the builder -> submit chain
(FUN_000D6A1E/FUN_000961B6/FUN_000B89C4) in the scheduler.

| object / table | CA | what it is |
| --- | --- | --- |
| scheduler state word | 0x001675AC + 0x10*band + 0xC (band0 = 0x001675B8) | cleared on entry to FUN_0008F120; bit0x1=submit, bit0x4=builder error, bit0x8=user error, **bit0x20=band-failure** |
| band object (HAL VAP) | 0x0015CA08 + 0x1B68*band | FUN_000A4FC8(chip,band); band0 = 0x0015CA08 (literal 0x0015CA08 at CA 0xA4FF4, stride 0x1B68) |
| class/interface table | 19 entries: u32[0x00170E28+0x630+4*i] + u16[0x00170E28+0x6DC] | FUN_000961AE(i) = FUN_000FE578(0,i); class0 = 0x00119758 |
| class selector (per-band default) | u8[0x001A6C18 + 4*band + 2] | builder class when req[+2]&3 == 0 |
| uid resolver | FUN_00102A0C CA 0x102A0C -> FUN_001028F4 CA 0x1028F4 | walk uid (see 2.6) |
| per-band rate/TX block | 0x001A8480 + 0x380*chip + 0x1C0*band | +0xA4 = 6-byte MAC, +0xAA flag, +0xAC+8*r rate entries, validity at +0xAE+8*r |
| per-user firmware row | 0x00167954 + 0x524 + 0x40*user | class word at row+(class+8)*4 = row+0x20+4*class |
| user table | meta 0x00171510 (count u16 @+0, stride u32 @+4, base u32 @+0x14); pool 0x00171518 (count u32 @+0, bitmap ptr @+8) | user object = stride*uid + base; uid valid iff bitmap bit set |
| class+user hash lists | class+0xFC + 8*bucket (bucket 0..15), nodes = user objects | MAC at user+0x12, uid at user+0x18 |

---

## 2. THE BAND STAGE, INSTRUCTION BY INSTRUCTION [V]

### 2.1 The scheduler's band-failure branch (CA 0x8F120; raw 0x8F252-0x8F286)

After the per-request loop the scheduler reads the sub-builder's status byte and compares it to 2:

    f8f252: f89d 300c   ldrb.w  r3,[sp,#12]        ; status[0] written by the sub-builder
    f8f256: 2b02        cmp     r3,#2
    f8f258: f47f af73   bne.w   0x8f142             ; normal return
    f8f25c: f894 0d6f   ldrb.w  r0,[r4,#0xd6f]     ; band-failure class index (witness 0x12)
    f8f260: f006 ffa5   bl      0x961ae            ; FUN_000FE578(0,0x12) -> class 18
    f8f264: ...         cmp     r0,#0              ; NULL -> 0x25d path
    f8f27a: eb06 1603   add.w   r6,r6,r3,lsl#4     ; r6 = state base + band*0x10
    f8f27e: 68f3        ldr     r3,[r6,#12]        ; state word (0x001675B8 for band0)
    f8f280: f043 0320   orr.w   r3,r3,#0x20        ; <-- the observed bit
    f8f284: 60f3        str     r3,[r6,#12]

The message path at 0x8F3D0-0x8F4xx also ends in an OR #0x20; both require status[0] == 2.
handler_runs / notify_sent are downstream bookkeeping; bit 0x20 is a one-to-one marker of "the class-1
sub-builder wrote the explicit both-passes-failed marker", and carries no other meaning.

### 2.2 The request builder (CA 0xEC8A8) - why the walk's failure reaches state 0x20 without 0x4

    ec8dc: strb r3,[r4,#11]; strb r5,[r4,#12]        ; req reset, req+0xc = band
    ec8e0: ldrb r3,[r4,#2]; and #3; ...              ; class select
    ec94a: ldr r3,[pc] = 0x001A6C18; ldrb r3,[r3,r5,lsl#2 + 2]   ; per-band default selector
    ec8fe..ec920: table 0x0011674C (u8 class, pad, u32 handler), call handler(0, band, req, status)
    ec924: bl 0xd674c                                ; unlock
    ec928: cmp r8,#8; beq 0xec930                    ; no class match -> error
    ec92e: cbz r6, 0xec96a                           ; handler return 0 -> continue
    ec930: log 0x179; ... movw r6,#0x8b2d; return    ; error -> scheduler sets 0x4
    ec96a: ldrh r3,[r4,#34]; and #0x3f80; cmp #0    ; gate = req+0x22 bits 7..13
    ec972: beq 0xeca26                               ; gate 0 -> cleanup, return handler's r6 (=0)
    ...

So: handler returns 0 with gate 0 -> builder returns 0 -> the scheduler's "if (r6 != 0) state|=4"
does not fire; the loop moves on; the scheduler then reads status[0] == 2 and ORs 0x20.  That is the
A38 signature exactly (state = 0x00000020, no 0x4/0x8 bits, submit = 0).  Any hard sub-builder error
(including a failed uid resolution: logs 0x1135/0x113D then 0x179) would have added 0x4 - it is absent.

### 2.3 The class-1 data sub-builder FUN_000EF2A8 (CA 0xEF2A8) - both passes

Setup:

    ef2a8: push {r4-r11,lr}; sub sp,#36            ; frame: sp+22 = out uid, sp+24..31 = class order
    ef2b6: bl 0xef150                              ; FUN_000EF150 band/TX pre-build; !=0 -> 0x8B2D
    ef2c0: ldr r2,[pc] 0xef47c -> 0x0010B315       ; class order literal pointer
    ef2c4: ldr r0,[r2]; ldr r1,[r2,#4]; stmia sp+24 ; class order = 07 06 05 04 02 01 03 00
    ef2cc: ldrh r3,[r6,#0x22]; bfc r3,#7,#7; strh ; CLEAR gate bits 7..13
    ef2d6: ldr r3,[sp,#0]; strb r5(=0),[r3,#0]     ; status[0] = 0
    ef2dc: req+0x98 bits[5:0] = 0x20
    ef2e8: bl 0xa4fc8                              ; vap = FUN_000A4FC8(chip,band); NULL -> log 0x1135/0x8B2D
    ef312: r2 = 0x1c0*band + 0xa4; mla r2,0x380,chip,r2; add r2,DAT(0x001A8480)
    ef326: r3 = sp+22; bl 0x102a0c                 ; uid = FUN_00102A0C(0, vap, CA 0x001A8480+0x380*chip+0x1C0*band+0xA4, &u16)
    ef338: cbz r0 -> ok; else log 0x113D/0x8B2D    ; resolution failure sets 0x4 downstream
    ef34e: ldrh fp,[sp,#22]                        ; fp = resolved uid (used by BOTH passes)
    ef356: r3=sp+24; loop index r4=0

Pass 1 (CA 0xEF340-0xEF458), for idx 0..7, class r = class_order[idx]:

    ef358: ldrb r5,[sp+24+idx]                     ; class r
    ef35e: bl 0xee49c (fp, r5)                     ; FUN_000EE49C(uid, r)
    ef366: cbnz r0 -> 0xef376                      ; lookup nonzero -> validity test
    ef368: ldrb r1,[vap+0x144c]; subs #1; cmp #2   ; fallback only if 144c in 1..3
    ef374: bhi.n 0xef44e                           ; next class
    ef376: idx = chip*0x70 + band*0x38 + r
    ef376: ldrb r1,[0x1A7D10 + idx*8 + 0x81E]      ; == u8[0x001A852E + 8*r] = rate-entry valid byte
    ef386: cmp r1,#1; bne 0xef44e                  ; NOT 1 -> next class
    ef38a..ef3a0: group map: r {0,3}->0, {1,2}->1, {4,5}->2, {6,7}->3
    ef3a4..ef3ae: ldrb r4,[vap+0xdfd+0x14*group]; cmp #1; bhi 0xef3d2 (EXIT loop to gate test)
    ef3b0..ef3ce: r2 = 0x1A8480 + (chip*0x70+band*0x38+0x15+r)*8 + 4 ; r3=req ; bl 0xee4d4
    ef3d2: gate test...

Pass 2 (CA 0xEF3DA-0xEF46A), only when the gate is still 0:

    ef3d2: ldrh r3,[req,#0x22]; and #0x3f80; bne 0xef434     ; gate already set -> skip pass 2
    ef3dc: ldrh fp,[sp,#22]                                  ; uid again
    ef3e0: ldrb r5,[sp+24+idx]                               ; class r
    ef3e8: bl 0xee49c (fp,r5)                                ; FUN_000EE49C(uid,r)
    ef3ec: cbz r0, 0xef462                                   ; *** ZERO -> next class ***  <-- THE GATE
    ef3ee..ef402: group map
    ef40a: ldrb r4,[vap+0xdfd+0x14*group]                    ; per-AC queued-request count
    ef40e: cmp r4,#1; bhi 0xef434                            ; >=2 -> exit to gate test
    ef412..ef430: entry = 0x1A8480 + (chip*0x70+band*0x38+0x15+r)*8 + 4; bl 0xee4d4
    ef434: ldrh r3,[req,#0x22]; tst 0x3f80; bne 0xef46c       ; gate test
    ef43c: movs r3,#2; ldr r2,[sp,#0]; strb r3,[r2,#0]; strb r3,[r2,#1]   ; status[0]=status[1]=2
    ef444: b 0xef30a; return r7 (= 0)
    ef46c: cmp r4,#0; bne 0xef30a                            ; gate set, group byte !=0 -> status[0] stays 0
    ef472: movs r3,#1; strb r3,[status]                      ; gate set, group byte 0 -> status[0]=1

Two exact asymmetries: pass 1 tests "FUN_000EE49C != 0 OR 144c in 1..3" AND the validity byte; pass 2
tests only FUN_000EE49C != 0 (no validity byte), then the group byte, then the filler.  With the
captured inputs pass 1 can never accept any class; pass 2 fails iff the uid has no nonzero class word.

### 2.4 The filler FUN_000EE4D4 (CA 0xEE4D4) - what is before the gate write

    ee4e2..ee4fa: group map (same as the walk)
    ee4fc: r0=fp(uid); bl 0xd6a1e                 ; (a) FUN_000D6A1E(uid) = FUN_00094728(0,uid)
    ee504: cbnz r0 -> ee522; else log 0x1099; return 100   ; (a) FAIL
    ee522: r6 = class*0x20; ldrb r8,[user + r6 + 0xf0]
    ee52c: cmp r8,#0; beq ee54a; else log 0x109d; return 0  ; (b) busy byte FAIL
    ee54a: ldrb r0,[user+0x1d]; bl 0x961ae        ; (c) class = FUN_000961AE(u8[user+0x1d])
    ee552: cbnz r0 -> ee55c; else log 0x10a3; return 100    ; (c) FAIL
    ee55c: ldr r3,[class+0x4b8]; add #0x1440; add #0xC
    ee568: cbnz r3 -> ee57e; else log 0x10aa; return 100    ; (d) band-ptr sentinel FAIL
    ee57e..ee5d8: request field fill
    ee5da: ldrh r3,[req,#0x22]; bfi r3,#1,#7,#7; strh r3,[req,#0x22]   ; *** GATE WRITE, UNCONDITIONAL ***
    ee5e4..: data path: class/band halves, u8[user+0x40] bit7, user+0xEC rate index,
             FUN_000E5820/0x1016/0x105A, user+0xF1==2, FUN_000E3904, FUN_000ED5C0,
             FUN_000EE49C or entry word, FUN_000AE1A8 (fail -> log 0x1077, return 0x8B2D),
             FUN_000ED394 (fail -> log 0x1080, return 0x8B2D), u8[vap+0x144c] tweak -> return 0

Critical: (a)-(d) are the only gates; the gate bit is written at 0xEE5E2 and every later failure
(0x1016/0x105A/0x1077/0x1080) leaves it set, so the walk's gate test would still pass.  The filler's
return value is ignored by the walk.  Therefore: if the filler is reached at all with a valid
user/class/band, the walk succeeds - no data field can stop the submit between the filler and the
builder's gate read.

### 2.5 FUN_000EE49C(uid,class) - exactly what it reads

    ee49c: push; r5=class; r6=uid; r0=0; bl 0x8d18c     ; FUN_0008D18C(0) = 0x00167954 (baked literal at CA 0x8D198)
    ee4a8: cmp r5,#7; bhi -> log 0xec; return 0         ; class must be 0..7
    ee4ba: r1=uid; bl 0x52dc8                            ; row = 0x00167954 + 0x524 + 0x40*uid (uid < 0x80)
    ee4c0: if row == 0 -> log 0xf2; return 0
    ee4c8: r5 += 8; ldr r0,[row, r5, lsl#2]              ; return u32[row + 0x20 + 4*class]

For uid=1/class0 this is CA 0x00167ED8.  FUN_00052DC8 (CA 0x52DC8) rejects uid > 0x91 and uses a
second block for uid >= 0x80.  Nonzero iff the firmware per-user row's class word is nonzero.

### 2.6 The walk's uid resolution - where the live row is actually decided

FUN_00102A0C (CA 0x102A0C):

    r7=chip, r8=block(6B), r9=&out, r5=vap
    r6 = FUN_000FDDD8()                                  ; device object; NULL -> log 0x44D/100
    r4 = 0
    loop: while r4 < u8[vap+0x12]:
        if u8[r6+0] == u8[vap+r4] -> next                  ; device compare byte (witness 0x12)
        class = FUN_000FE578(chip, u8[vap+r4])             ; 19-entry class table
        if class && FUN_001028F4(class, block, 6, &out) == 0 -> return 0
        next
    return 0x8B2D (100)                                    ; walk -> log 0x113D -> builder 0x179 -> state 0x4

FUN_001028F4 (CA 0x1028F4), the decisive branch:

    *out = 0x0FFF;   type = u8[class+4]
    if type == 1:
        user = FUN_00094728(u8[class+2], u16[class+0x3E2])
        if user && len>5 && memcmp(user+0x12, block, 6)==0: *out = u16[class+0x3E2]
    else:                                                  ; our class0 type = 2
        if len>5 && memcmp(class+0xF1, block, 6)==0:       ; *** FAST PATH ***  (0x102966-0x102976)
            *out = u16[class+0xF8]
        else:                                              ; *** HASH PATH *** (0x102982-0x102A06)
            bucket = (sum(block[0..5]) & 0xF)
            head = *(u32*)(class + 0xFC + 8*bucket)
            for node in list: if memcmp(node+0x12, block, 6)==0:
                *out = u16[node+0x18]; class+0xF1..F6 = node+0x12..17; class+0xF8 = uid; break
    if *out == 0xFFF -> return 0x8B2D else return 0

So the walk uid is (i) class+0xF8 only when memcmp(class+0xF1, block6, 6)==0, or (ii) a user-object uid
from the MAC hash list.  class+0xF1..F6 / class+0xF8 are the "last user" cache: the g0 id7 user_add
handler CA 0x9832C (dispatch id 7 in the g0 message table at CA 0x10CCFC/0x10CD38) copies body[2..7]
(MAC) into user+0x12..17 and into class+0xF1..F6, body[0..1] (uid) into class+0xF8, and inserts the
user object into the class lists; for class type==1 it also writes class+0x3E2.  The A45 witness
printed only class+0xF8, which is why its uid=1 is the conditional fast-path value, not a measurement
of what the firmware resolved on that fire.  [V decode / I for the fire]

### 2.7 The per-band block CA 0x1A8480 - the source of block6, and its only writer

block6 is CA 0x001A8480 + 0x380*chip + 0x1C0*band + 0xA4 = **CA 0x001A8524** for chip0/band0.
The only code in the image that references 0x1A8480 as a base (capstone literal scan) is the walk
itself (literal at CA 0xEF488) and the internal band/rate-context handler **CA 0x66920** (literal at
CA 0x66B88):

    66920: switch (u16[event+0] - 0x321), 8 cases (u16[event+0] in 0x321..0x328)
    case 0 (0x321) at 0x66972:
        chip = u8[event_owner+2]; band = u8[vap+0xd6d]
        dst = 0x1A8480 + 0x380*chip + 0x1c0*band + 0xA4
        0x66988: src = event+0xA; len=6; bl 0xc1e44  ; memcpy(block+0xA4, event+0xA, 6)  <-- MAC
    case 1 (0x322) at 0x66998:
        0x1A8480[...]+0xAA = 1
        entry = 0x1A8480 + (0x70*chip+0x38*band+class+0x15)*8
        strh 1 -> entry+2 (validity byte = 1, byte3 = 0)
        u32[event+0xE] -> entry+4; u16[event+0x12] -> entry+0
    case 2 (0x323) at 0x669D6: block+0xAA = 2; validity from event+0xA/+0xB
    case 3 (0x324) at 0x66A12: clears full rate entries (0) for classes 0..n
    ...
The handler is reached from the internal range dispatch table CA 0x106D64 (record 2: keys 0x320..0x329
-> handler 0x66920), itself a handler of the parent id-0x101 table at CA 0x106EFC, whose caller and
event producer were not enumerated here ([U]).  This is the block whose 6-byte MAC decides the resolver
fast path and whose validity bytes decide pass 1.  No host message in the g0-id1 config table
(CA 0x10C23C) is keyed to keys 0x321-0x327; the host-side trigger is [U].

### 2.8 The 0x0077 (svi) worker - why svi=2 was inert, and why its effect is [U]

Worker CA 0x83E70, static order:
0x83E78 re-resolve class via FUN_000961AE(u8[class+0]); 0x83E96 uid = u16[class+0x3E2] ->
FUN_000D6A1E; 0x83E9E if 0 -> log 0xBD4 and return 100; only then 0x83EB2 strh AID -> class+0x3E0,
0x83EB6-0x83EC4 BFI the raw AID into the AID row CA 0x01064260 + 0x50*uid + 8, 0x83EC6-0x83ED6
class+0x3E4 / class+0x18C bit1.  The live svi row reads class0 3E0/3E2 = 0x0000/0x0FFF, 3E4/18C =
0x00/0x1D, so the captured state is consistent with the worker bailing at the uid lookup - but the
same reading also follows if the frame was never dispatched, so **the 0x0077 firmware effect remains
UNMEASURED [U]**.  The AID-row bits=0x0002 is not proof; the class user-id binding (class+0x3E2 for a
type-1 class / whatever binds class0) is the writer that must be decoded before the svi lever can be
used.  No "0x0077 insufficient" claim is recorded.

---

## 3. CHECK-BY-CHECK AGAINST THE WITNESS VALUES

Witness set: round296-a44/a28/h2d_status.txt (VALID fire; the fire.log "A45 GATES ... missing" line
is a rung-parser snapshot artifact - the values are in a28/h2d_status.txt and in box-out.log), plus
a28/dp_tx_status.txt and the box-out authuser/authclass probes.

| # | gate | code | witnessed input | verdict |
| --- | --- | --- | --- | --- |
| 0 | builder class select / handler return | 0xEC8A8, 0xEC928-0xEC948 | state has no 0x4; builder returned 0 | selector matched, no hard error - [V] indirect |
| 1 | walk pre-build FUN_000EF150 | 0xEF2B6 | no 0x4 | passed - [V] indirect |
| 2 | vap = FUN_000A4FC8(chip,band) | 0xEF2E8 | band0 vap = 0x0015CA08 | passed - [V] |
| 3 | uid = FUN_00102A0C | 0xEF330 | **not witnessed** (only class+0xF8 cache read) | UNMEASURED - the failing input |
| 4 | pass-1 fallback u8[vap+0x144C] in 1..3 | 0xEF368 | vap144c = 0x00 | fails; fallback dead - [V] |
| 5 | pass-1 validity byte u8[0x1A852E+8r] == 1 | 0xEF376-0xEF38A | r0..r7 entries all {0,0} -> 8/8 validity 0 | pass 1 impossible - [V] |
| 6 | pass-1 per-user lookup FUN_000EE49C(uid,r) | 0xEF35E | uid not witnessed | moot (5 kills pass 1) |
| 7 | pass-1 per-AC queued count < 2 | 0xEF3A4 | grp = 0/0/0/0 | passes - [V] |
| 8 | pass-2 per-user lookup FUN_000EE49C(uid,r) | 0xEF3E8/0xEF3EC | uid not witnessed; for uid=1/class0 row word = 0x20C (live) | **THE FAILING GATE** (returns 0 for every class for the actual uid) - [I] forced by the fire |
| 9 | pass-2 per-AC queued count < 2 | 0xEF40E | grp all 0 | passes - [V] |
| 10 | filler (a) FUN_000D6A1E(uid) != 0 | 0xEE4FC | authuser probe: table count=0x92, pool count=0x92, bitmap[0]=0x3 (bits 0 and 1 set) | non-gating for uid=1 - [V] |
| 11 | filler (b) busy u8[user+class*0x20+0xf0] == 0 | 0xEE522 | user cls r0..r7 word1 = 0 -> +0xF0 = 0 | passes for every class - [V] |
| 12 | filler (c) class = FUN_000961AE(u8[user+0x1d]) != 0 | 0xEE54A | u1c word = 0 -> +0x1D = 0 -> class0 0x00119758 exists | passes - [V] |
| 13 | filler (d) class+0x4B8 + 0x144C != 0 | 0xEE55C | class0+0x4B8 = 0x0015CA08 | passes - [V] |
| 14 | gate write req+0x22[7..13] | 0xEE5E2 | not reached for the actual uid (else status[0]=1 and submit) | consequence, not cause |
| 15 | scheduler status==2 -> state |= 0x20 | 0x8F252/0x8F280 | state = 0x00000020, submit = 0 | observed - [V] |

Candidates raised in the task, tested one by one:

* **FUN_000EE49C / per-user rows.**  It reads one u32: 0x00167954 + 0x524 + 0x40*user + 0x20 +
  4*class (class 0..7, user 0..0x91; logs 0xEC/0xF2 and returns 0 outside).  Nonzero only if that word
  is nonzero.  User 1 class 0 = 0x0000020C = 131 B x 4 EAPOL posts; user 0 row = all zero.  The
  function itself is not the failure: with uid=1 it returns 0x20C.
* **Band entries CA 0x001A852C+8r and validity bytes.**  They gate **pass 1 only**.  All eight entries
  are {0,0} and the validity byte is entry+2, so pass 1 is dead twice over (144C=0 kills the
  fallback).  Pass 2 never reads them.  Not the cause of the pass-2 failure.
* **HT/VHT/HE handle blocks.**  Not read anywhere in the walk or in the filler pre-gate.  The filler
  reads u8[user+0x40] bit7 and u8[user+0x54] only after the gate write (0xEE5E2 -> 0xEE620+), and the
  walk ignores the filler return.  The blocks are zero because the host 0x07D5 body is zero (handler
  0x83F4C feeds body+2 / body+0x3C / body+0x54 into user+0x50.. blocks via
  FUN_000FE504/FE48C/FE450) - a real host gap, but not this gate.
* **svi class state (class0=0x00119758, ty=2, st=0x0501, f8=0x0001, 3e2=0x0FFF).**  Class0 is
  initialised and valid (type 2 -> resolver uses the f8/hash branch, never 3e2).  Not a gate.
* **f1=0x14.**  user_add cache: class+0xF1 = user object +0x12 = client MAC byte 0
  (14:ac:60:46:83:9d).  It is an input to the resolver fast-path compare (against CA 0x001A8524),
  not a gate; the compare result is unmeasured.
* **n10=0x0006 (class+0x10).**  Not used by the resolver (the hash bucket comes from the 6-byte block,
  the list head from class+0xFC+8*bucket).  The A45 witness used it only as a fallback when class+0xF8
  > 0x7F; here f8 = 1.
* **Per-class rate words (user cls r0..r7).**  All zero except the index word; the class-0 rate index
  the filler would use is u8[user+0xEC] = 0.  Not a gate (the rate-type branch is post-gate).
* **0x0077 / svi=2.**  Effect [U] (2.8); inert on this captured line (3e0 not written, 3e2=0x0FFF, HT
  blocks still zero).  Not usable as a conclusion or as a fix lever.

---

## 4. WHY status[0]=status[1]=2 IN BOTH PASSES

Pass 1: dead by construction.  For every class r the walk needs
(FUN_000EE49C(uid,r) != 0 OR 144c-1<3) AND validity(r)==1.  Witnessed: 144c=0 (fallback dead) and
validity 0 for all r.  So pass 1 exits without calling the filler (0xEF44E -> 0xEF456 -> 0xEF3D2).

Pass 2: needs only FUN_000EE49C(uid,r) != 0, then group<2, then the filler.  Group bytes are all 0.
The recorded user-1 row is live, so if the walk's uid were 1 the class-0 iteration would reach
FUN_000EE4D4(1,0,...), pass (a)-(d) (all witnessed good), write the gate at CA 0xEE5E2, the walk
would take 0xEF434 -> 0xEF46C -> 0xEF472 with status[0]=1, the builder's gate read 0xEC96C would go
nonzero, and the submit chain would run (submit counter, state bit 0x1).  None of that happened:
state = 0x20 only and submit = 0.  Since the builder did not take the error path (no 0x4) the walk did
resolve a user id; therefore **the resolved id has no nonzero class word, i.e. it is not 1** (its row
is empty; user 0's row is the only witnessed empty one, and user 0 is allocated - bitmap[0]=0x3).
The A45 witness cannot see this: it printed class+0xF8 (the user_add cache value 1), not the resolver
output.  The fast path that would make class+0xF8 authoritative requires
memcmp(class+0xF1, CA 0x001A8524, 6)==0, and CA 0x001A8524 was never read by any fire; the hash path
would return the uid stored in the matched user object (+0x18) - also unmeasured.  So the 0x20
signature is the lookup failing for the uid the firmware actually resolved, and the missing host input
is the per-band rate-context block that the resolver and the pass-1 validity both depend on [I, high].

The alternative "uid is 1 but the filler failed" is excluded by the same-run authuser probe
(count 0x92, bitmap bit 1 set), by c0f0=0, by class0 existing and by class0+0x4B8=0x15CA08 - the one
check the A45 witness did not test (the pool count u32[0x171518] used by FUN_000C1FBA) is read by the
box-out authuser probe as 0x00000092.  [V]

---

## 5. VENDOR-PARITY INPUT LIST (what the 2.4.15 host does that our line does not)

Vendor 2.4.15 module md5 1745ef77...; H2D primitive census (evidence/h2d-census.txt) plus the
firmware workers decoded here:

| input | vendor host source | firmware consumer | our line | verdict |
| --- | --- | --- | --- | --- |
| g0 id7 user_add: uid u16@0, MAC@2..7, type@0x8E, rssi@0xA4 | hmac/wal user_add builder | handler CA 0x9832C: user+0x12..17=MAC, user+0x18=uid, class+0xF1..F6/+0xF8 cache, hash-list insert | posted; MAC/uid present | [V] present |
| 0x07D1 user_info_syn: [0..1]AID, [2]/[3] bw, [4..6] protocol modes, [7] assoc state, [10] PMF, [11] state | hmac_process_assoc_rsp_user_sync | handler CA 0x87C54: user+0x20=body[5] protocol mode, +0x21/+0x22=body[6], +0x3A=body[7], +0x3D=body[0xB], FE4B4/FE412/FE450 with body[2]/[3] | posted; bw/modes 0 except svi>=2 bw=1; witness user+0x20=0 (legacy) | gap: vendor fills the real modes/bw from the assoc IEs |
| 0x07D5 user_rate_info_syn 0x90 B: [0..1]AID, HE/VHT/HT handles, [0x80] nrates, [0x81..0x8C] rates, [0x8D] protocol mode | hmac_process_assoc_rsp_user_sync / hmac_config_send_event(0x07D5) | handler CA 0x83F4C: user+0x20=body[0x8D], user+0x2A=body[0x81..], FE450(user,body+0x54)/FE48C(user,body+0x3C)/FE504(user,body+2) -> user HT/VHT/HE blocks | posted with handles zero, mode 0; witness user blocks all zero | gap (real host gap; not the walk gate but feeds the rate-context installer) |
| 0x07D3 / 0x07D7 / 0x07D4 | family | user depth / cap blob / security port (0x07D4 body = STA MAC) | posted, zero-filled except AID/MAC | [V] present |
| 0x0077 sta_vap_info_syn {AID,uapsd,txopps} | family (vendor posts after 0x07D5) | worker CA 0x83E70 (see 2.8) | posted; captured class0 3E0/3E2=0/0x0FFF, HT blocks zero; worker static path bails on 0x0FFF | posted [V] / effect [U] |
| **per-band rate/TX context** (block CA 0x1A8480: +0xA4 MAC, +0xAA flag, 8 rate entries + validity) | not in the g0-id1 key table (keys 0x321-0x327 absent from CA 0x10C23C); the internal producer is [U]; plausibly downstream of the vendor's rate/IE install (0x07D1/0x07D5 body content) | internal handler CA 0x66920 via range table CA 0x106D64 record 2 | all eight validity bytes 0; CA 0x1A8524 unread by any fire | the missing install; prime suspect for the uid-resolution failure [I] |

What the firmware expects that we cannot currently give it (ranked by confidence):
1. a real per-band rate context (MAC at +0xA4 + valid rate entries) so that the resolver fast path
   matches and/or pass 1 can accept - [I, leading];
2. real protocol modes / HT-VHT-HE handles in 0x07D1/0x07D5 (vendor parity; needed if the rate-context
   install is gated on the user protocol mode or on the handles) - [I];
3. the class user-id writer (class+0x3E2 binding for type-1 classes, class0 has 0x0FFF) before the
   0x0077/svi lever can do anything - [V decode / U effect].

---

## 6. RANKED HYPOTHESES

* **H1 [leading, [I] high]: the walk resolves a uid other than 1 (leading user 0) because the per-band
  context CA 0x001A8524 is stale/unset; its row is empty, so pass 2's FUN_000EE49C is 0 for all
  classes.**  Evidence: the fire's own contradiction (S4) + the empty per-band block (S2.7) + the
  unread resolver input.  Falsified by a fire that reads CA 0x001A8524..A9 and shows it equal to the
  client MAC (then the fast path returns class+0xF8=1 and the failure must be elsewhere).
* **H2 [[V] refuted]: uid=1 and the filler fails (a)-(d).**  Refuted by the same-run authuser probe
  (count 0x92, bitmap[0]=0x3), c0f0=0, class0 existence and class0+0x4B8=0x15CA08.
* **H3 [[V] refuted]: the filler writes the gate but the builder's gate read fails.**  Refuted by
  instruction order: gate write 0xEE5E2 is unconditional after (d); nothing in the filler clears
  req+0x22 afterwards; the builder reads the same request.
* **H4 [[V] refuted]: pass 2 stops at the group flow-control byte (>=2).**  Refuted: grp = 0/0/0/0.
* **H5 [[U] low]: the failing sub-builder is the sibling walk CA 0xCC7xx (also writes status=2) and
  not CA 0xEF2A8.**  The per-band selector u8[0x001A6C18+4*band+2] was never witnessed; A42's marker
  argument points at class 1, but the byte itself is unmeasured.  One read of that byte + the class
  table entry settles it.
* **H6 [[V] refuted]: wrong chip/band.**  The builder always passes chip 0 (0xEC91E) and the scheduler
  state slot is the band0 slot 0x001675B8; FUN_000A4FC8(0,0)=0x0015CA08.

---

## 7. MINIMAL FIX SPEC + FIRE PLAN

Two stages, because the decode forces one more witness before any functional guess (process rules 1
and 3), and because the a45-verify corrections make the 0x0077/svi lever unusable as a fix path.  No
device contact here.

### Stage 1 (REQUIRED, witness-only, params stay 104) - patch 0022 "A46-walk-uid-deciders"

One tree file (h2d_send.c), pure append inside the existing SKIPPED-gated h2d_status block; all reads
via hi5622_fw_ram_read / hi5622_reg_read_ca; no writes; PAGE_SIZE budget re-checked (A45 text 3,608 B
worst case; the new block adds <= ~600 B - keep <= 4,096 B by trimming the A43 u0/u1 row printers if
needed).

New rows (chip0/band0; CA = pinned image):
1. "bandstage bctx" - read **CA 0x001A8524..A9** (6-byte per-band MAC), CA 0x001A852A (flag),
   validity bytes CA 0x001A852E+8r for r=0..7 and the full entry words CA 0x001A852C+8r.  This is the
   resolver fast-path input and the pass-1 input.
2. "bandstage umac u0/u1" - user object +0x12..0x17 MAC and +0x18 uid for the two allocated users
   (objects 0x00126D18 / 0x001270A0 via the A37 table, guarded); a hash match must pick one of these.
3. "bandstage cf1" - full class0+0xF1..0xF6 (today only f1 is printed); compare with (1)/(2) in the
   capture.
4. "bandstage sel" - u8[0x001A6C18+4*band+0..3] including the selector byte +2 (settles H5).
5. optional if the budget allows: class0 hash-bucket heads CA 0x00119758+0xFC+8*b and the first two
   nodes' (+0x12 MAC, +0x18 uid) for b = (sum(CA 0x1A8524 bytes) & 0xF).

Decider table (one capture; this is the A45 walkuser completion):
* block MAC == client MAC (14:ac:60:46:83:9d) or == class+0xF1..F6 with class+0xF8=1 -> H1 falsified:
  the resolved uid must be 1; then the walk itself (stack out-param/selector) is the defect - do not
  fire a functional lever, re-decode 0xEF2A0-0xEF340 with the observed block bytes.
* block MAC == user0's MAC (or a MAC matching no user object) -> H1 confirmed (hash path; matched
  user0, or the resolution would have errored with 0x4); go to Stage 2.
* block MAC all zero / stale and class+0xF1 != all-zero -> H1 confirmed (fast path cannot match).
* selector byte != 1 -> H5: the failing walk is not 0xEF2A8; stop and re-decode the selector path.

ENV: the A45 line exactly (FIRMWARE.F1b.bin, one attended cold boot, one module load, no rmmod,
recovery door armed, bench link PASS, verified UART capture), AP_MLME_STA_VAP_INFO=2 kept only to
keep the line byte-identical (its effect is [U]/inert; do not rely on it), W=build/linux-kbuild/
waves/round297-a46.  Module pin 104 params, two clean builds, KATs, patch verification and read-only
guard disassembly as A45 section 6.

### Stage 2 (conditional, functional lever, params 104 -> 105) - patch 0023 "A46-user-rate-ie"

Only if Stage 1's decider confirms the per-band context is unset (H1).  New default-off param
ap_mlme_user_rate_ie (0=off default; 1=on) added to hi5622_ap_mlme.c; params 104 -> 105.  At
ap_mlme_user_cfg=1 and flag=1, the existing hap_post_user_cfg() fills the zeros it currently posts
with vendor-parity values from the association IEs:
* 0x07D1 body[4..6] = protocol modes derived from the assoc request IEs (0x2D HT, 0xBF VHT, HE
  capability 0xFF/0x03) and body[2]/[3] = bw (keep the svi>=2 rule);
* 0x07D5 body: protocol mode at [0x8D] (0=legacy/1=HT/2=VHT/3=HE from the same IEs), legacy rate set
  unchanged at [0x81..0x8C], and the HT/VHT/HE handle blocks at [2..]/[0x3C..]/[0x54..] filled only if
  the parsers can produce them from the assoc IEs (do not invent handles);
* keep the existing 0x07D2/0x07D3/0x07D4 order; no other lever touched.
Also decode the class user-id writer (class+0x3E2 binding; how a class0-type user id gets bound) as
host-only work before any future svi experiment - the 0x0077 lever cannot be judged until then.

### Stage 3 fire (only after Stage 1 confirms): round297-a46 = the A45 line + patch 0022 + patch 0023
with AP_MLME_USER_RATE_IE=1.  PASS/FAIL/INVALID/STOP as the A45 plan, with these deciders:
ENTRY: A28 valid; switch_sent=1; notify_sent>=2; handler_runs>=1; cfg_posts%6==0 && refused=0; no
SKIPPED decider; no read fault; working UART capture.  PASS-STEP: submit>=1 AND u1t0 rptr>0 AND eapol
msg1>=1 AND a client EAPOL-Key RX.  PASS-FULL: CTRL-EVENT-CONNECTED.  FAIL-INTERPRETABLE: submit=0,
state=0x20 and the Stage-1 deciders captured: (i) block MAC now == user1 MAC but still state 0x20 ->
the defect is in the walk execution, re-decode, no more fires; (ii) block MAC still zero/stale -> the
rate-context install is not host-keyed; next decode = the internal event producer (range table
CA 0x106D64 / parent CA 0x106EFC), no fire; (iii) state==0 or a 0x4/0x8 bit -> the builder/selector
path (H5), stop.  INVALID: standard gate failure or a SKIPPED decider.  STOP: unchanged from
A33/A35/A37/A39/A41/A43/A45 (no reload, page/mask drift, SError, H2D refusals).
What NOT to do: do not fire a blind "write the firmware rate table" patch (no host write path, and
the block is firmware-owned); do not use the 0x0077/svi lever as a fix or as a conclusion while its
effect is [U] and class0+0x3E2=0x0FFF; do not call the A45 uid=1 a measurement.

---

## 8. HONEST STATUS [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| state 0x20 is written only by the scheduler status==2 branch, and status==2 only at CA 0xEF43C-0xEF442 (or its 0xCC8BE sibling) | [V] | raw 0x8F252-0x8F286 + 0xEF43C-0xEF444; refuted by another OR #0x20 writer |
| pass 1 cannot accept any class: 8/8 validity bytes 0 and vap+0x144c=0 | [V] | a28/h2d_status.txt + box-out bandstage rows; raw 0xEF368-0xEF38A |
| pass 2 needs only FUN_000EE49C(uid,r)!=0, then grp<2, then the filler | [V] | raw 0xEF3DA-0xEF434 |
| the filler writes the gate bit at CA 0xEE5E2 unconditionally after (a)-(d); the walk ignores the filler return | [V] | raw 0xEE4FC-0xEE5E2 and 0xEE61A+ |
| FUN_000EE49C returns u32[0x00167954+0x524+0x40*user+0x20+4*class]; user 1 class 0 = 0x20C, user 0 row 0 | [V] | raw 0xEE49C-0xEE4D2 + walkrow witness |
| for uid=1/class0 every filler pre-gate check passes on the captured state (counts 0x92, bitmap bit1, busy 0, class0, band ptr 0x15CA08) | [V] | authuser/authclass box-out probes + witness rows |
| therefore the walk's uid is not 1 (a non-1 uid with an empty row), else the gate and submit would have happened | [I, high] | forced by the fire's state/submit + the above; refuted if CA 0x001A8524 == client MAC or class+0xF1..F6 == block6 |
| FUN_001028F4's type-2 uid is class+0xF8 only when memcmp(class+0xF1, block6, 6)==0, else a MAC-keyed hash-list lookup returning user+0x18 | [V] | raw 0x102856-0x102A06 |
| the A45 "walkuser -> uid=1" is the class+0xF8 cache value (user_add handler CA 0x9832C), not the resolver output; the MAC gate and hash node path were not evaluated | [V] decode / [I] for that fire | raw 0x9832C + A45 h2d_send.c witness code |
| CA 0x001A8524 is written only by the internal handler CA 0x66920 case 0; the 8 rate entries by its cases 1-3 | [V] | capstone literal scan (only 0x669xx + 0xEF488 reference 0x1A8480) + raw 0x66972-0x66A42 |
| the host never installs that block: all validity bytes 0, no host key maps to it | [V] values / [U] mechanism | a28/h2d_status.txt, bandstage band row; keys 0x321-0x327 absent from CA 0x10C23C |
| the 0x0077 firmware effect is unmeasured; the captured 3E0=0/3E2=0x0FFF is consistent with the worker bailing at FUN_00094728(u16[class+0x3E2]) but does not prove the frame's effect either way | [U] | this report 2.8 + a28/h2d_status.txt; decided by a later witness or by decoding the class user-id writer |
| the HT/VHT/HE blocks are zero and are a real host gap, but not this gate | [V] zero / [I] non-causal | witness blocks all zero + raw 0x83F4C consumer; the walk/filler-pre-gate never reads them |
| the resolved uid and CA 0x001A8524 are unmeasured and are the missing deciders | [V] absence | A45 h2d_send.c:877-981 only reads class+0xF8 |
| the functional lever (Stage 2) fixes the walk | [U] | exactly what round297-a46 measures |
| the log store is empty and is additional evidence only | [V] | a28/h2d_status.txt logstore row |
| no device contact / only this report / no commit | [V] | this session read host files and the pinned firmware only |

---

## 9. REGENERATION COMMANDS

    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    OBJ=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    # the walk (both passes + status 2)
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xef2a8 --stop-address=0xef480 $FW
    # the filler (pre-gate (a)-(d) + gate write at 0xEE5E2)
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xee4d4 --stop-address=0xee680 $FW
    # FUN_000EE49C + FUN_00052DC8 row math
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xee49c --stop-address=0xee4d4 $FW
    # the uid resolver (FUN_00102A0C / FUN_001028F4): fast-path memcmp at 0x102966, hash path 0x102982
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x1028f4 --stop-address=0x102a74 $FW
    # the class-select builder + error/gate handling
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xec8a8 --stop-address=0xeca40 $FW
    # the scheduler status==2 branch and the OR #0x20
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8f240 --stop-address=0x8f2a0 $FW
    # the per-band block writer (MAC at +0xA4, rate entries + validity)
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x66920 --stop-address=0x66a50 $FW
    # the g0 id7 user_add handler that fills class+0xF1..F8 and the user MAC
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x9832c --stop-address=0x98570 $FW
    # the 0x07D5 / 0x07D7 / 0x0077 family workers
    $OBJ -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x83e70 --stop-address=0x84070 $FW
    # decompiler cross-checks
    sed -n '/FUN_000ef2a8 @/,/FUN_000ef7b8 @/p' /tmp/ghfw/dump.c
    sed -n '/FUN_000ee4d4 @/,/FUN_000ee854 @/p' /tmp/ghfw/dump.c
    sed -n '/FUN_001028f4 @/,/FUN_00102a74 @/p' /tmp/ghfw/dump.c
    sed -n '/FUN_0008f120 @/,/FUN_0008f200 @/p' /tmp/ghfw/dump.c
    # 6-byte compare is memcmp: FUN_000D3FDC = movs r2,#6; b.w 0x103B58 -> ARM 0x1035A8
    # class-order literal: literal at CA 0xEF47C = 0x0010B315; bytes at CA 0x10B315 = 07 06 05 04 02 01 03 00
    # user table: authuser probe (CA 0x171510/0x171518) printed by lineA-box.sh in the fire pack
    # fire evidence: build/linux-kbuild/waves/round296-a44/{a28/h2d_status.txt,box-out.log,fire.log,
    #   a28/dp_tx_status.txt,a28/dmesg.txt}

## 10. EVIDENCE MAP

* round296-a44/a28/h2d_status.txt - the walkuser/walkrow/svi/band/user rows this report decodes
  (the fire.log A45 GATES "missing" line is a parser snapshot artifact; the values are in the pack).
* round296-a44/box-out.log - authuser probe (table count 0x92, stride 0x388, base 0x126D18, pool
  count 0x92, bitmap[0]=0x3), authclass probe (class type/state/band), A38 state=0x20, submit=0.
* round296-a44/a28/dp_tx_status.txt - u1t0 row and TXQ cells (context for the 0x20C row word).
* A42 band-stage decode (walk/filler/scheduler raw), A44 bandstage-values decode (witness meaning,
  0x0077 re-addressing), A45 walk-user witness (the witness code this report corrects).
* Driver tree (read-only): h2d_send.c:588-981 (witness constants + walkuser/walkrow implementation),
  hi5622_ap_mlme.c:500-700 (the 0x07D1/0x07D5/0x07D7/0x0077 bodies).
* Firmware: FIRMWARE.bin sha256 7fc87e20..., CA = file offset + 0x40000; /tmp/ghfw/dump.c; objdump
  at build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump; 0x103B58 is the Thumb->ARM
  veneer to the memcmp at 0x1035A8 (decoded to confirm the 6-byte compare semantics).
