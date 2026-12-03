# A9 - post-snapshot decode of the CPU0 management-forward block (FUN_8F77C): the unicast 30-B auth is cleared at the function's last tail gate

STATUS: host-only decode, 2026-12-02. Scope: finish the post-snapshot path of the CPU0 mgmt-forward
block `FUN_8F77C` (CA 0x8F77C..0x914CB, the callee of `FUN_914CC` at CA 0x91942),
answer which predicate stops a unicast 30-B authentication frame from being appended at 0x9196A, and
name the next lever. Nothing was fired, no router contact, no SSH; the only inputs are the pinned
image `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B, CA = file
offset + 0x40000) and the lane records A7/A8. Grades: **[V]** verified by my own disassembly/decompile
of the pinned image; **[I]** inferred; **[U]** unknown runtime state.

## 0. TL;DR (the answer, before the evidence)

The caller's append contract is `FUN_8F77C(...)==0 && flag==1`, and `flag` is initialised to 1 at
0x914EE and is only ever changed inside `FUN_8F77C`. For a **unicast 30-B auth (FC byte0 = 0xB0)**
the whole general path is deterministic from entry to the function's final tail: every early
class/filter branch is either skipped for 0xB0 or cannot clear the flag, and the two "priority"
host-filter shortcuts are unreachable for 0xB0 (the helper `FUN_A4810` returns 0 for every
non-data, non-action-subtype frame). The **only** instruction on that path that can leave the flag
at 0 is the last gate:

```
0x9148C: 7923   ldrb  r3,[r4,#4]      ; class_obj[4]  (class/VAP type)
0x9148E: 2b02   cmp   r3,#2
0x91490: f47e aa91 bne.w 0x8f9b6      ; type != 2 -> return 0 with flag == 1  -> APPEND
0x91494: 7ba7   ldrb  r7,[r4,#14]     ; class_obj[0xE] (state: 0=never inited, 1=ready, 2=started)
0x91496: 2f00   cmp   r7,#0
0x91498: f47e aa8d bne.w 0x8f9b6      ; state != 0 -> return 0 with flag == 1  -> APPEND
0x9149C: f7fe babb b.w  0x8fa16       ; type==2 AND state==0 -> flag = 0, free node, return 0 -> SKIP APPEND
```

**The failing predicate is `class_obj[+4] == 2 && class_obj[+0xE] == 0`** on the class/interface
object that the CRX builder selected for this management frame (the object that carries the
driver-posted mgmt bitmap at `+0x188` and the band pointer at `+0x4B8`; **not** the band object
that holds the auth snapshot). In other words: the frame is accepted by the auth block and by all
per-frame gates, but the selected class object is an AP-type object in state "never
initialised/started" (0), so the block consumes the node at 0x8FA16/0x91246 instead of forwarding it.
[V] code / [U] runtime state - the state pair must be confirmed by the read-only probe in section 6.2.

The flag-store census (section 4) shows this is the **only** such store reachable from 0xB0 after
0x8FF92; the auth-block stores 0x8F994/0x8FA18 are excluded by the A8 bench evidence (user record
byte-identical, snapshot untouched after the fact), and 0x8FEF4/0x8FE9C/0x90816 are action/probe-only.

## 1. The caller and the append contract (verified)

`FUN_914CC` (r0 = node/msg, r1 = class_obj, r2 = host list head). Exact call site (objdump,
recipe in section 8.1):

```
91938: f10d 0319  add.w  r3, sp, #25          ; r3 = &flag  (sp+0x19)
9193c: 4632       mov    r2, r6               ; r2 = node/msg
9193e: 4629       mov    r1, r5               ; r1 = class object: FUN_961AE(u8[obj]) [V]
91940: 4648       mov    r0, r9               ; r0 = band object = u32[class_obj+0x4B8]
91942: f7fd ff1b  bl     0x8f77c
91946: 4604       mov    r4, r0
91948: b148       cbz    r0, 0x9195e          ; return != 0 -> error path (log 0x7F8), NO append
914ee/914f0:      movs r3,#1 ; strb r3,[sp,#0x19]   ; flag initialised to 1
9195e: f89d 3019  ldrb.w r3, [sp, #25]      ; load flag
91962: 2b01       cmp    r3, #1
91964: d103       bne.n  0x9196e             ; flag != 1 -> NO append
91966: 9905       ldr    r1, [sp, #20]
91968: 4630       mov    r0, r6
9196a: f070 fe7a  bl     0x102662            ; append node to host list (cannot fail [V])
```

Marker pre-set for management frames, immediately before the call (objdump):

```
918e2: 9b04       ldr    r3, [sp, #16]
918e4: 781b       ldrb   r3, [r3, #0]         ; FC byte0
918e6: f013 0f0c  tst.w  r3, #12             ; frame type (FC&0xC): 0 = management
918ea: d138       bne.n  0x9195e
918ec: f8bb 2188  ldrh.w r2, [fp, #392]      ; u16[class_obj+0x188] = driver mgmt bitmap (0x02EA)
918f0: 091b       lsrs   r3, r3, #4           ; subtype = FCbyte0>>4   (auth = 0xB = 11)
918f2: fa42 f303  asr.w  r3, r2, r3
918f6: 07db       lsls   r3, r3, #31
918f8: d505       bpl.n  0x91906              ; bit clear -> no marker
918fa/918fe:      ldr    r3,[sp,#8] ; ldrb r3,[r3,#5]
91900: f043 0320  orr.w  r3, r3, #32          ; info[+5] |= 0x20  (rxinfo marker bit5)
91904: 7153       strb   r3, [r2, #5]
91906: ...                                   ; note: class_obj[4]/[0xE] are NOT tested here
```

With the bench's driver bitmap **0x2810 = bits {4 (probe req), 11 (auth 0xB), 13 (action 0xD)}** the
auth bit is set, so `info[+5] bit5 = 1` for every auth frame. That marker is one of the two
late "rescue" inputs at 0x91222-0x9123A (section 3.4), but it is not needed for a 0xB0 frame because
the flag is still 1 when the tail is reached.

## 2. The deterministic path of a unicast 30-byte authentication frame

Frame layout used throughout: `FC[0-1]`, dur`[2-3]`, addr1`[4-9]`, addr2`[10-15]`,
addr3`[16-21]`, seq`[22-23]`, body`[24+]`; auth body = algorithm`[24-25]`,
transaction-seq`[26-27]`, status`[28-29]`. A 30-byte auth is 24 + 6, len = 0x1E. [V]

Register/stack meanings inside FUN_8F77C (function entry, objdump):

```
8f77c: e92d 4ff0  stmdb sp!, {r4,r5,r6,r7,r8,r9,sl,fp,lr}
8f780: 4683       mov   fp, r0          ; fp = band object (u32[class_obj+0x4B8]; live CA 0x15CA08)
8f782: b09f       sub   sp, #124        ; 0x7c frame
8f784: 4610       mov   r0, r2
8f786: 4615       mov   r5, r2          ; r5 = node/msg
8f788: 460c       mov   r4, r1          ; r4 = class_obj
8f78a: 9303       str   r3, [sp, #12]   ; [sp+0xC] = &flag
8f78c: f7b1 fa9f  bl    0x40cce
8f790: 9004       str   r0, [sp, #16]   ; [sp+0x10] = FCptr = FUN_40CCE(msg) (raw header, section 3.1)
8f792: 4628       mov   r0, r5
8f794: f7b1 fa91  bl    0x40cba
8f79c: 9005       str   r0, [sp, #20]   ; [sp+0x14] = info = FUN_40CBA(msg) (rxinfo, section 3.1)
8f7ae/8f7b0/8f7b4: mov r0,r6(=0) ; bl 0x581c8 ; str r0,[sp,#24]   ; [sp+0x18] = chip (live CA 0x170E28)
```

Step-by-step (CA / instruction / meaning), for 0xB0 + ToDS=0 + unicast + BSSID 02:00:68:69:35:01:

| CA | instruction (objdump) | meaning for our frame |
| --- | --- | --- |
| 0x8F7D6-0x8F7FC | `ldrb r3,[r3,#1]` / `tst.w r3,#1` / `ite eq` / `addeq r3,#4` / `addne r3,#16` | FC byte1 bit0 = ToDS. Mgmt auth has ToDS=0 -> base = FCptr+4 = addr1 (client->AP mgmt: addr1 = BSSID/DA = 02:00:68:69:35:01) |
| 0x8F7FE-0x8F806 | `ldrb.w r3,[r3,#1281]` (chip+0x501) / `lsls r2,r3,#30` / `bpl.n 0x8f82e` | gate: chip+0x501 bit1. =1 -> auth block; =0 -> 0x8F82E (the AUTHGATE run) |
| 0x8F808-0x8F874 | auth block: `bl 0x40cce`, `bl 0x40cba`, `ldrh.w r0,[r0,#19]` (u16[info+0x13] = user id), `bl 0xd6a1e` (user lookup), FC&0xF0==0xB0, len(u16[info+0x11])>0x1D | snapshot write 0x8F90E-0x8F954; then dup/rate/attack checks 0x8F95E-0x8FA14. Bench: user id 0 lookup succeeded but user`+0x204 bit0 = 0` -> 0x8F82E with the record never written [V bench A8] |
| 0x8F82E | `ldr r3,[sp,#28]` | r3 = addr1[0] (byte 0 of the 6-byte address staged at sp+0x1C) |
| 0x8F830 | `07de lsls r6,r3,#31` | test multicast bit (bit0 of addr1[0]) |
| 0x8F832 | `f140 8149 bpl.w 0x8fac8` | 02:.. -> bit0=0 -> **unicast -> 0x8FAC8** |
| 0x8FAC8-0x8FAD0 | `add r1,sp,#0x5c` ; `ldr r0,[sp,#16]` ; `bl 0xbdbd8` | sp+0x5C = FUN_BDBD8(FCptr) = **addr3** for ToDS=FromDS=0 = BSSID = 02:00:68:69:35:01 |
| 0x8FAD0-0x8FADA | `bl 0x40cce` ; `add r1,sp,#0x6c` ; `bl 0xbdbd8` | sp+0x6C = FUN_BDBD8(FCptr) = same BSSID; this overwrites the snapshot-SA staging copy (section 3.2) |
| 0x8FADE-0x8FAF6 | `ldrb r3,[r4,#14]` (class[0xE])/`cmp #1`/`bne 0x8fb6a`; `ldrb r3,[r4,#4]`/`cmp #1`/`bne 0x8fb88`; `ldrb r3,[r9]`/`and #0xF0`/`cmp #0x80` | 0x8x-only block. Auth (0xB0) always leaves it to 0x8FB88 (0x8FB6A also reaches 0x8FB88 for non-0x8x) |
| 0x8FB88-0x8FB9E | `bl 0x40cba` -> r7=info; `bl 0x40cce` -> r6=FCptr; `ldrb r3,[r0,#0]`/`and #0xfc`/`cmp #0xd0`/`bne.w 0x8febc` | 0xB0 & 0xFC = 0xB0 != 0xD0 -> **0x8FEBC** |
| 0x8FEBC-0x8FED4 | `ldr r3,[sp,#16]`/`ldrb r6,[r3,#0]`/`lsrs r6,r6,#4` ; `ldr r3,[sp,#20]`/`ldrh r2,[r3,#0]`/`cmp #1`/`bhi` | r6 = subtype 0xB; u16[info+0] > 1 else log 0x61D |
| 0x8FED6-0x8FEDE | `bl 0x40ce2` ; `cmp r6,#14`/`bne 0x8ff68` | 0xB != 0xE -> **0x8FF68** |
| 0x8FF68-0x8FF72 | `movs r2,#6` ; `add r1,sp,#0x54` ; `add r0,sp,#0x5c` ; `blx 0x1035a8` ; `b970 cbnz r0,0x8ff92` | memcmp(BSSID, zero, 6): nonzero -> **0x8FF92** (the BSSID==0 branch 0x8FF74 only logs 0x790 and calls the host filter) |
| 0x8FF92-0x8FFA0 | `bl 0x40cce` -> r6=FCptr; `bl 0x40cba` -> r3=info | |
| 0x8FFA2-0x8FFAE | `cbnz r0,0x8ffb0` | info != 0 -> 0x8FFB0 (info==0 would log 0x171 and go to the host filter 0x8F0CC) |
| 0x8FFB0-0x8FFC6 | `ldrb r2,[r3,#15]` (info[0xF]) ; `ldrh.w r0,[r0,#19]` (u16[info+0x13] = user id) ; `bl 0xd6a1e` = FUN_94728(0,id) ; `cmp r0,#0` | user lookup; bench: only user id 0 allocated, so any other id -> 0, and the non-null path is also harmless |
| 0x8FFC8-0x8FFDC | `beq 0x90038` ; `ldrb r3,[r0,#0x44]`/`lsls #27` (bit5)/`bpl 0x90038` ; `bl 0xa4810`/`cmp #1`/`bne 0x90038` | two shortcuts, both dead for 0xB0: FUN_A4810 returns 1 only on the 0xD action / 0xA/0xC data branches [V: dump.c FUN_000a4810] -> **always 0x90038** |
| 0x90038-0x90040 | `ldr r3,[sp,#24]` ; `ldrb.w r3,[r3,#1308]` (chip+0x51C) ; `cmp r3,#1` ; `d153 bne.n 0x900ea` | chip+0x51C != 1 -> skip the 0x90042..0x900E5 sub-block -> **0x900EA**; ==1 -> sub-block runs, ends at 0x900E6 (flag=r0) and still reaches 0x900EA (section 4.2) |
| 0x900EA-0x900F2 | `add r0,sp,#0x64` ; `bl 0xc1e0c` | memset(sp+0x64,0,6) |
| 0x900F6-0x90108 | `bl 0x40cba` -> [sp+0x18]=info; `bl 0x40cce` -> r6=FCptr; `bl 0xbdbd8` | sp+0x64 = BSSID |
| 0x9010C-0x90114 | `ldrb.w sl,[r4,#4]` ; `cmp.w sl,#2` ; `bne.w 0x9086a` | class_obj[4] != 2 -> 0x9086A (re-tests ==1, then funnels to 0x908E4) |
| 0x90118-0x90120 | `ldrb.w r9,[r4,#14]` ; `cmp.w r9,#1` ; `bne.w 0x90818` | class_obj[0xE] != 1 -> 0x90818 (probe form); 0xB0 falls through to 0x90178 |
| 0x90124-0x90136 | `strh.w r7,[sp,#0x4e]` ; `ldrb r3,[r6]` ; `and #0xF0` ; `cmp #0x40` ; `bne.w 0x906c2` | auth -> **0x906C2** |
| 0x906C2-0x906C8 | `cmp r3,#0xb0` / `d103 bne.n 0x906ce` ; `ldr r3,[sp,#12]` ; `f883 9000 strb.w r9,[r3]` | **flag := class_obj[0xE] = 1** (explicit flag=1 store), then 0x90178 |
| 0x90178-0x90184 | `ldrb r3,[r6]`/`and #0xF0`/`cmp #0x80`/`beq` ; `cmp #0x50`/`bne.w 0x9086a` | 0xB0 -> **0x9086A** |
| 0x9086A-0x9086E | `ldrb r3,[r4,#4]`/`cmp #1`/`bne.n 0x908e4` | class[4]==2 -> **0x908E4** |
| 0x908E4-0x908EE | `ldr r1,[sp,#16]`/`adds r1,#10` (SA = addr2) ; `bl 0x1028f4` | peer-table lookup by (class, SA); unassociated client -> no entry -> returns 0x8B2D (nonzero) [V: dump.c FUN_001028f4 sets *out=0xFFF and returns 0x8b2d on miss] |
| 0x908F2-0x908F4 | `cmp r0,#0` / `bne.w 0x911fc` | -> **0x911FC** |
| 0x911FC-0x91202 | `ldrb r3,[flag]`/`cmp #0`/`bne.w 0x914a0` | flag is 1 (0x906C8, or untouched initial 1) -> **0x914A0** (rescue block skipped) |
| 0x914A0-0x914A2 | `cmp r5,#0`/`bne 0x9148c` | msg != 0 -> **0x9148C** |
| 0x9148C-0x9149C | see TL;DR | class[4]==2 && class[0xE]==0 -> 0x8FA16: `movs r7,#0` ; `strb r7,[flag]` -> **flag=0**, `b.w 0x91246` -> `bl 0x1024e6` (free node) -> `b.w 0x8f9b6` -> return 0. Otherwise return 0 with flag=1 |
| 0x9195E | caller | flag==0 -> append at 0x9196A skipped; the node was already freed inside FUN_8F77C |

Net: **[V] for a 0xB0 frame, after 0x8FF92 the code reaches 0x9148C unconditionally, and the only
flag-clearing store on that path is 0x8FA18 (reached only from 0x9149C).**

## 3. The helpers: what sp+0x54 / sp+0x5C / info really are

### 3.1 FUN_40CBA / FUN_40CCE / FUN_40CE2 (objdump)

```
40cba: b908 cbnz r0 -> 40cc2 ; 2000 movs r0,#0 ; bd08 pop            ; NULL -> 0
40cc2: f7ff fe92 bl 0x409ea ; 2800 cmp r0,#0 ; d0f9 beq return 0
40cca: 300c adds r0,#12      ; info  = FUN_409EA(msg) + 12  (rxinfo / per-MSDU metadata)
40cce: ... 303c adds r0,#60  ; FCptr = FUN_409EA(msg) + 60  (raw 802.11 MAC header)
40ce2: bl 0x40cba ; bl 0x40cce ; if fc && info: return fc + u8[info+2]   ; frame body
```

Field map established by the code that uses them: info+2 = MAC header length, info+5 =
marker/flag byte (bit5 set by the caller, bit6 set by 0x8F0CC/0x91236, bit7 cleared at 0x906B4),
info+6 = class/VAP index (written by the CRX builder at 0x0B9F8C), info+0xF = priority nibble,
info+0x11 = u16 frame length, info+0x13 = u16 user id, info+0x15 = byte whose >>4 indexes the class
fallback bitmap. [V]

### 3.2 FUN_BDBD8 - "copy the BSSID/third-party address" (objdump 0xBDBD8-0xBDC2A)

```
bdbd8: 7843 ldrb r3,[r0,#1]      ; FC byte1 (DS bits)
bdbda: 079a lsls r2,r3,#30
bdbdc: d50c bpl.n 0xbdbf8        ; bit1 (FromDS) clear -> 0xbdbf8
bdbe0..: copies [r0+10..15] (addr2) when bit1 set
bdbf8: 07db lsls r3,r3,#31
bdbfa: d50b bpl.n 0xbdc14        ; bit0 (ToDS) clear -> 0xbdc14
bdc00..: copies [r0+4..9] (addr1) when bit0 set
bdc14: copies [r0+16..21] (addr3) when neither DS bit is set
```

For a management auth from the client (FC byte1 = 0x00, no DS bits) **both** calls (0x8FACC ->
sp+0x5C and 0x8FADA -> sp+0x6C) copy **addr3 = BSSID = 02:00:68:69:35:01**, a non-zero 6-byte value.
sp+0x54 is the 6-byte zero buffer created at entry:

```
8f79a: 2306 movs r3,#6
8f79e: 4632 mov  r2,r6     ; r6 = 0
8f7a2: a817 add  r0,sp,#92 ; sp+0x5C
8f7a4: 9615 str  r6,[sp,#84]        ; sp+0x54..0x57 = 0
8f7a6: f8ad 6058 strh.w r6,[sp,#88] ; sp+0x58..0x59 = 0
8f7aa: f032 fb2f bl 0xc1e0c        ; memset(sp+0x5C,0,6)
```

So the 0x8FF68 memcmp is exactly **"is addr3 (the BSSID) all zero?"** - for the bench frame it is
not, so 0x8FF92 is taken. (The skipped branch, 0x8FF74, would call the host filter 0x8F0CC and log
0x790; it is the one route that could deliver a 0xB0 frame without the tail gate, which is why the
discriminating probe in section 6.2 matters: it must confirm the frame is the one whose addr3 is the
bench BSSID, which it is by construction.)

### 3.3 FUN_D6A1E / FUN_94728 - the user lookup (objdump 0xD6A1E, 0x94728)

```
d6a1e: 4601 mov r1,r0 ; 2000 movs r0,#0 ; f7bd be81 b.w 0x94728   ; FUN_94728(module=0, id)
94728: push {r3,r4,r5,lr} ; bl 0x943ac ; if 0 -> log 0xCC, return 0
94742: add.w r5,r0,#1768 ; r0 = chip+0x6F0 ; bl 0xc1fba   ; id allocated?
94750: cmp r0,#1 ; bne return 0
94754: mov r0,chip+0x6E8 ; r1=id ; b 0xc1ff4              ; -> user object (stride 0x388)
```

Live values from the A8 authuser probe: chip CA 0x170E28, table count 0x92, stride 0x388, base
0x00126D18, only user id 0 allocated. For a frame whose rxinfo user id is 0 the lookup *does* return
the user-0 object, whose `+0x204 bit0 = 0` (probe: b204 = 0x32), so the auth block continues to
0x8F82E without writing the record - consistent with A8's byte-identical before/after read.
[V code / V bench]

### 3.4 The class/interface object and how it is selected

The object in r1 at the `bl 0x8F77C` is **not** the band object; it is the per-class object
`FUN_961AE(u8[obj])` (C1's decode, re-verified):

```
961ae: 4601 mov r1,r0 ; 2000 movs r0,#0 ; f068 b9e1 b.w 0xfe578
fe578: ... bl 0x943ac (base for module 0) ...
fe59c: 2c12 cmp r4,#18 ; bhi -> log and 0
fe5a8: f504 74c6 add.w r4,r4,#396 ; 0x18C
fe5ac: f8b0 36dc ldrh.w r3,[r0,#1756] ; 0x6DC        ; u16 base offset
fe5b0: f850 0024 ldr.w  r0,[r0,r4,lsl #2]           ; u32[chip + 0x630 + 4*class]
fe5b4: 4418 add r0,r3
```

so **class_obj(class) = u32[chip + 0x630 + 4*class] + u16[chip + 0x6DC]**, class 0..0x12, and
`class_obj[0]` = the class index. The CRX builder `FUN_B9780` (objdump 0xB9EAA..0xB9F96) does
this for management frames:

```
b9eaa: 79a9 ldrb r1,[r5,#6] ; 2000 movs r0,#0 ; 2912 cmp r1,#18 ; bne 0xba07e  ; info[6]==0x12 -> mgmt
b9eb4: bl 0x581c8 ; str r0,[sp,#16]                                           ; chip
b9ec8: ldrb r3,[r6,#18] ; cbz -> log 0x84E, free, exit                        ; rxctx+0x12 = class-list count
b9efa: ldrb r3,[r6,#18] ; ldrb.w r8,[sp,#12]                                  ; loop i = 0..count-1
b9f0e: ldrb.w r1,[r6,r8]                                                      ; class = rxctx[i] (list at rxctx+0)
b9f14: bl 0xfe578                                                             ; class_obj
b9f32..b9f6c: probe-only filters: (FC&0xFC)==0x40 skips a class if class[4]==2 && class[0x10]!=info[7],
               or class[0xE]==0, or class[4]==1 with class[0x534]==0 / chip+0x51C!=1 / chip+0x4F2 bit4 clear
b9f6e: ldrb r3,[r6,#18] ; subs r3,#1 ; cmp r8,r3 ; bne 0xb9fae                 ; not last -> clone node
b9f8c: 7193 strb r3,[r2,#6]        ; info[6] := class_obj[0]  (the class index)
b9f92: f7d7 fa9b bl 0x914cc        ; dispatch (clone for non-last classes, original for the last)
```

Consequences for the answer:
* for a 0xB0 frame the probe-only filters do **not** apply, so the frame is dispatched for **every**
  class in the rx context's management class list (fresh clone per entry, original for the last);
* the class object that decides is therefore a runtime object selected by the descriptor's rx
  context, and its state bytes `+4` and `+0xE` are exactly what the tail gate tests.
  [V code / U state]

The class state byte `+0xE` transitions 1 -> 2 on start (`FUN_961E0`: `if (param_1[0xe]==1) { param_1[0xe]=2; ... }`)
and 2 -> 1 on stop (0x4B9xx: `if (*(char*)(iVar4+0xe)==2) *(iVar4+0xe)=1;`), so 0 means
"never initialised". [V]

## 4. Every flag store in FUN_8F77C, with its predicate

The flag pointer is `[sp+0xC]`; every store is a `strb` through it. Complete census of the
function (objdump + capstone over CA 0x8F77C..0x914CB):

| # | store CA | instruction | value | predicate / reachable for a 0xB0 frame? |
| --- | --- | --- | --- | --- |
| 1 | 0x8F996 | `strb r0,[r3]` | 0 | auth-block duplicate exit (after memcmp(sp+0x6C,SA)=0 and seq/algo match). Only for a retransmit inside the 4999-unit window; the first auth has a zero snapshot. Excluded for frame #1 by the A8 snapshot (seq=1, SA=client); possible for retries 2/3 **[I]** |
| 2 | 0x8FA18 | `strb r7,[r3]` (r7=0 at 0x8FA14) | 0 | auth-block attack/rate exits (logs 0x6E7/0x6F5/0x70C). Requires a non-null user with info[6]==user[0x1D] and timing windows; the A8 probe read the user record byte-identical after 3 auths (b25f stayed 0, w240/w244 stayed 0) -> **excluded [V bench]** |
| 3 | 0x8FB22 | `strb r3,[r2]` | 0 | 0x8x/0xD0 family common exit (0x8FB1C). Not reachable from 0xFEBC/0xFF68 for 0xB0 **[V]** |
| 4 | 0x8FB86 | `strbne r3,[r2]` | 0 | 0x8x + class[0xE]!=1. Not reachable for 0xB0 (0x8FB70->0x8FB88 when FC&0xF0!=0x80) **[V]** |
| 5 | 0x8FE04 | `strb r3,[r2]` | 1 | class[4]==1 && class[0xE]==1 && 0xD0 with body 7f/00/e0/fc/81 and user+0x44 bit6 mismatch -> flag=1. Action-path only **[V]** |
| 6 | 0x8FE9C | `strb r3,[r2]` | 0 | 0xD0 vendor-body path (r3 = byte[FCptr+25] = 0). Action-path only **[V]** |
| 7 | 0x8FEF8 | `strb r3,[r2]` | 0 | 0xD0/0xE action categories 7/6, 15/0, 30/0. Action-path only **[V]** |
| 8 | 0x900E8 | `strb r0,[r3]` | 0 (0x90068/0x900DE) or 1 (0x900E0/0x90626) | inside the chip+0x51C==1 sub-block. The 0-value entries need band==0 \|\| msg==0 (impossible) or info==0 at 0x905EE (not our frame). 0x9062A (direct return after flag=0) needs r7!=0, and r7!=0 at 0x900A2 always jumps to 0x901BE instead -> **dead in this image [V]** |
| 9 | 0x9015C | `strb r7,[r3]` | 0 | chip+0x51C==1 sub-block, probe-subtype form (0x40) **[V]** |
| 10 | 0x9019A | `strb.w r9,[r3]` | 0 | chip+0x51C==1 sub-block, 0x50/0x80 form **[V]** |
| 11 | 0x9062E | `strb r0,[r3]` then `b.w 0x8f7d0` | 0 | the only direct "return 0 with flag=0"; reached only via 0x9062A -> dead per #8 **[V]** |
| 12 | 0x90698 | `strb r3,[r2]` | 0 (0x90816) or 1 (0x90694) | 0x40/0xD0 sub-cases of the 0x900EA block **[V]** |
| 13 | 0x906C8 | `strb.w r9,[r3]` | class[0xE] (==1 in this branch) | **0xB0 explicit flag=1 store**: 0x906C2 `cmp r3,#0xB0`; 0x906C6 `ldr r3,[sp,#12]`; 0x906C8 store; then 0x90178 **[V]** |
| 14 | 0x90746 | `strb r7,[r3]` | 0/1 | 0xD0 action branches **[V]** |
| 15 | 0x907BA | `strb r0,[r3]` | 0 | 0xD0 action sub-path **[V]** |
| 16 | 0x90816 (0x90814 `movs r3,#0`) | via 0x90696 | 0 | class[4]==2 && class[0xE]==2 && FC nibble 0x40 (probe form) **[V]** |
| 17 | 0x911FA | `strb r3,[r2]` | 0 | 0x911F6 common action/assoc fall-through: the auth path reaches 0x911FC from 0x908F4 directly, never via 0x911F6 **[V]** |
| 18 | 0x91220 | `strbmi r1,[r3]` | 1 | rescue: class+0x470==1 && (class+0x472 >> (FCbyte0>>4)) & 1. Only runs when flag==0 at 0x911FC; not our case **[V]** |
| 19 | 0x9122E | `strb r3,[r2]` | 1 | rescue: info[+5] bit5 (driver marker). Only when flag==0 at 0x911FC; would re-enable delivery after an earlier clear **[V]** |
| 20 | 0x9149C -> 0x8FA18 | `b.w 0x8fa16` -> `strb r7,[flag]` | 0 | **the tail gate: class_obj[4]==2 && class_obj[0xE]==0** **[V code / U state]** |

### 4.1 FUN_502E4 (called at 0x8FF3E) - what it is and why it cannot save the auth

Verified call site (in the 0xD0 vendor-action block, **not** on the auth path):

```
8fefc: f8d4 34b8 ldr.w r3,[r4,#0x4b8]   ; band
8ff00: b0db        beq 0x8febc
8ff04: f893 3064 ldrb.w r3,[r3,#100]    ; band+0x64 bit0
8ff08: 07da        lsls r2,r3,#31
8ff0a: bpl 0x8febc
8ff0c: bl 0x40ce2                        ; body
8ff16: 6803        ldr r3,[r0]            ; body[0..3] (logged)
8ff36: f106 021f   add.w r2,r6,#31        ; r2 = FCptr+0x1F = body[+7] (after the 7f/00/e0/fc/81 prefix)
8ff3a: 4639        mov r1,r7               ; r1 = user object (from 0xD6A1E at 0x8FE70)
8ff3c: 4620        mov r0,r4               ; r0 = class_obj
8ff3e: f7c0 f9d1   bl 0x502e4
8ff42: 2800        cmp r0,#0
8ff44: d0ba        beq.n 0x8febc          ; 0 -> generic tail (what actually happens)
8ff46: ...                              ; nonzero -> log 0x4DF then 0x8FB0 -> 0x42C28 -> 0x8F868 (host filter)
```

Note: the third argument is `FCptr+0x1F` (frame byte +31 = action body +7), not "subtype+0x1F";
it points at the vendor subcommand byte after the 7f/00/e0/fc/81 prefix.

`FUN_502E4` is the handler for the HiSilicon/Huawei **vendor-specific action** (category 127 +
OUI 00:e0:fc + type 0x81, 11k/11v/FT-style subcommands): it switches on `*param_3 = body[+7]` and
for cases 1..5 builds and sends a response management frame via `FUN_4BAF0` / `FUN_12822`+`FUN_12760` /
`FUN_4BDCE`, or updates band+0x1AAC (case 4). **Every path returns 0** [V: dump.c
FUN_000502e4, all exits]. Therefore the `cmp r0,#0 / beq 0x8febc` at 0x8FF42 always falls to
0x8FEBC, the "0x4DF + host filter" branch is dead in this image, and the vendor-action block cannot
produce a delivery by itself. Side effect relevant to section 10.5: for 0xD0 frames the block sets
flag=0 at 0x8FE9C and re-enters the generic path at 0x8FEBC, i.e. action frames that do not take the
0x8FE00/0x8F868 exits end up at the same tail gate as the auth.

### 4.2 The 0x90038..0x90130 continuation (chip+0x51C == 1 branch)

When `chip+0x51C == 1` the function runs a second, class-independent classification pass before
the class gate; its flag effects:
* 0x90042 `cmp.w fp,#0` / 0x90048 `cbnz r5`: band==0 or msg==0 -> log 0x5FC, r0=0 ->
  0x900E6 `strb r0,[flag]` (flag=0) -> continue at 0x900EA (not a return);
* 0x9006C `ldrb.w r3,[chip,#0x4F2]`: bit4 (0x10) clear -> r7=0 -> 0x900BE; bit0 clear ->
  0x90626 (r0=1) -> 0x900E0 `cmp r7,#0` -> r7==0 -> 0x900E6 `strb r0,[flag]` (flag=1) -> 0x900EA;
* bit4 set -> 0x9009C `bl 0xfd9dc`; **nonzero always jumps to 0x901BE** (WMM/BA/11k
  sub-machine), zero -> log 0x451 -> 0x900BE;
* bit0 set -> 0x900C6 info lookup; info==0 -> log 0x497 -> 0x900DE (r0=0) -> 0x900E0; info!=0 ->
  0x905EE (body/BA parsing) ending in 0x90626 (r0=1) or 0x9062A.

**For a 0xB0 frame all of these are either unreachable or end with flag=1 and fall through to
0x900EA**; per census #8/#11 the sole direct return with flag=0 (0x9062A/0x9062E) is dead because any
nonzero `FUN_fd9dc(0)` result jumps to 0x901BE instead of 0x900BE. So the chip+0x51C branch
only decides which classification runs first; the final decision remains the class gate at 0x9148C.
[V] Runtime caveat: the value of chip+0x51C itself is [U] - it has no writer anywhere in the CPU0
image (only readers at 0x13482, 0x39669, 0x41483, 0x43622, 0x44296, 0x44404, 0x63987, 0x65522,
0x70557), so it is set by a config/memcpy path or from the host side; section 6.2 reads it.

## 5. What the benches already exclude

* AUTHGATE (clear chip+0x501 bit1) removes the auth block but the general path is identical ->
  delivery still absent. This independently shows the loss is post-0x8F82E. [V bench A8]
* authuser probe: user record byte-identical after 3 auths -> the auth block's attack/rate/dup
  user-record-writing exits did not run -> census #2 (and the write side of #1) are excluded for the
  observed frames. [V bench A8]
* round263 MGMT_FILTER=0 (no 0x02EA post): no host events at all *and the last-auth snapshot stayed
  zero* -> the frame never reached the auth block, so the driver's mgmt-filter post is load-bearing
  somewhere upstream of 0x8F77C (section 10, anomaly 3). [V bench A8]

## 6. ANSWER, candidates, and the discriminating checks

### 6.1 The answer

> **The append is skipped because the block's final gate at CA 0x9148C-0x9149C evaluates
> `class_obj[+4]==2 && class_obj[+0xE]==0` on the class/interface object selected by the CRX
> builder for this management frame, and clears the forward flag at 0x8FA16 (then frees the node at
> 0x91246). All earlier gates are passed: the auth block runs (snapshot writes at
> 0x8F90E-0x8F954), the general path takes 0x8F82E -> 0x8FAC8 (unicast) -> 0x8FEBC (subtype 0xB) ->
> 0x8FF68 (addr3/BSSID != 0) -> 0x8FF92 -> 0x90038 -> 0x900EA, and every flag store between there
> and 0x9148C either does not execute for 0xB0 or writes 1 (0x906C8).**

Ranked candidates (all on the same decoded path, in decreasing confidence):

| rank | predicate | where | how to discriminate |
| --- | --- | --- | --- |
| **R1** | `class_obj[+4]==2 && class_obj[+0xE]==0` | 0x9148C-0x9149C -> 0x8FA16 -> 0x91246 | probe (6.2): dump the two bytes for every class object. Expect the class whose `+0x188 == 0x2810` to have `+4==2, +0xE==0`. If `+0xE` is 1 or 2 -> R1 false |
| R2 | the CRX builder never dispatches a usable class at all (`rxctx+0x12 == 0` -> log 0x84E, free) and the "snapshot updated" came from a different earlier dispatch | 0xB9EC8-0xB9EDA | contradicted in the single-class case: the snapshot requires the 0x8F77C auth block, which requires a 0x914CC dispatch. It can coexist only if the class list has >1 entries and *all* fail R1; probe the list too |
| R3 | an earlier flag clear on the auth path: dup 0x8F996 (retransmits only); 0x8FB86/0x8FB22/0x8FEF8 are not reachable for 0xB0 [V] | section 4 | all excluded by code except the dup exit; the dup exit leaves the user record untouched, so the A8 probe cannot exclude it for retries 2/3. Discriminator: the snapshot ts delta between the client's attempts (if 0x41844 is a microsecond counter, 4999 units = 125 ms; retries are ~1 s apart, so it should not fire) |
| R4 | `FUN_8F77C` returns non-zero (caller error path 0x7F8) | 0x8F7B6 / 0x8F868 | only chip==0 (impossible: AP running) or FUN_40CBA(msg)==0 in the host-filter path (not taken). Excluded [V] |

Shape of the result: *the frame is not dropped by a frame-content test at all*. It is dropped by a
**per-class-object state test** on the object the RX path happens to select for management frames.
That is consistent with everything A8 observed: the id13 host event is missing, while the auth block
ran and the user table is untouched.

### 6.2 The decisive read-only probe (same machinery as the A8 authuser probe)

Extend the authuser probe's read list (same driver read primitive, no writes) with
(physical = CA + 0x406B8000; chip from FUN_581C8(0), live CA 0x170E28 -> phys 0x40828E28):

| what | CA | phys | size | why |
| --- | --- | --- | --- | --- |
| chip+0x501 | 0x171329 | 0x40829329 | u8 | auth-block gate bit1 (already live-verified A8) |
| chip+0x51C | 0x171344 | 0x40829344 | u8 | the sub-mode selector at 0x9003A (R4 boundary) |
| chip+0x4F2 | 0x17131A | 0x4082931A | u8 | bits 4/0 drive the 0x9006C/0x900C0 paths |
| chip+0x6DC | 0x171504 | 0x40829504 | u16 | class-object base offset for FUN_FE578 |
| chip+0x630+4i | 0x171458+4i | 0x40829458+4i | u32 x19 (i=0..0x12) | per-class object pointer table (the FUN_FE578 table) |
| class_obj+0x00 | indirect | indirect | u8 | class index |
| class_obj+0x04 | indirect | indirect | u8 | **R1 type byte** |
| class_obj+0x0E | indirect | indirect | u8 | **R1 state byte** (0 = never initialised, 1 = ready, 2 = started) |
| class_obj+0x188 | indirect | indirect | u16 | driver mgmt bitmap (expect 0x2810 on exactly the mgmt class) |
| class_obj+0x470/0x472 | indirect | indirect | u8/u16 | fallback mgmt filter (bitmap bit FCbyte0>>4) |
| class_obj+0x832/0x833 | indirect | indirect | u8 | last-seen-auth / last-seen-assoc flags (0x908D0/0x908E0) |
| class_obj+0x4B8 | indirect | indirect | u32 | band pointer (must equal live band0 CA 0x15CA08) |

Expected observable under R1: the class object that carries `+0x188 = 0x2810` has `+4 = 2`,
`+0xE = 0`; class objects with `+0xE != 0` carry a different (or zero) bitmap. If instead the
0x2810-bearing class has `+0xE` in {1,2}, R1 is falsified and the next step is a flag-store
instrument rather than another static read.

## 7. Next levers

### 7.1 Driver-side (no fire, no image change; read-only)
* **L1 [V tooling / U result]** Build the section 6.2 probe as 0004-authcfg-probe (same shape as
  0003-authuser: bounded aligned reads, no writes, gated by a rung env var). Post: nothing new; boot
  the stock-cleanroom config and read after the client's auth burst (the A8 sequence). Read the
  table above. Expected: R1 confirmed (class[4]=2, class[+0xE]=0 on the 0x2810 class) or falsified.
* **L2 [I]** If R1 holds, the driver-side question becomes "which driver message moves that class
  object from state 0 to 1/2". Decoded state transitions are `FUN_961E0` (1 -> 2, start) and
  0x4B9xx (2 -> 1, stop); there is **no 0 -> 1 writer in the CPU0 image** for a class object, so the
  0 -> 1 step must come from the config message that creates/initialises the class (same driver
  message family as the 0x02EA mgmt bitmap, or the VAP-add message). Post that message with the mgmt
  class configured *and started*; observed target: **T2 id13 auth30 = 1** plus class_obj`+0xE != 0`.

### 7.2 Firmware patch (needs an attended fire; the decisive causal test of R1)
* **L3 [V bytes computed, I outcome]** One-byte patch that makes the tail gate never drop:
  file offset 0x51497 (CA 0x91497, inside `2f00 cmp r7,#0` at 0x91496) `0x00 -> 0xFF`:
  `cmp r7,#0` becomes `cmp r7,#0xFF`; class_obj[0xE] is a 3-valued byte, so the
  `bne.w 0x8F9B6` at 0x91498 is then always taken -> returns 0 with flag=1 -> caller appends.
  Equivalent alternative: file offset 0x5149C (CA 0x9149C) `f7fe babb` -> `f7fe aa8b` retargets the
  unconditional branch from 0x8FA16 to 0x8F9B6 (verified: my B.W T4 encoder reproduces `f7fe babb`
  for 0x9149C -> 0x8FA16, and gives `f7fe aa8b` for 0x9149C -> 0x8F9B6).
  Expected observable: **id13 auth30 = 1** on the next valid boot, with the client still timing out
  (the firmware still does not answer the auth - we only add the host copy). If the patch delivers
  the auth, R1 is proven; if not, R1 is dead and the remaining candidates are the pre-0x9148C clears
  (R3) or the multi-class dispatch (R2), and the next probe should be a flag-store instrument.
* **L4 [V bytes, I outcome]** Class-type patch instead of state patch: file offset 0x5148F
  (CA 0x9148F, inside `2b02 cmp r3,#2`) `0x02 -> 0xFF` -> the type test never equals 2 -> deliver.
  Same expected observable. Prefer whichever matches the section 6.2 probe: if the probe shows
  class[4]==2 but class[+0xE]!=0, the state compare is the one to patch (L3); if it shows
  class[4]!=2, no patch is needed and R1 is already false.

## 8. Evidence

### 8.1 Commands (all host-only)

Toolchain:
```
OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
```

Main disassembly windows used (CA = file offset + 0x40000; objdump sometimes exits 139 on some
start addresses - retry +2..+6 bytes later, or start the window earlier at a known-good address):
```
$OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x8F77C --stop-address=0x90A40 $FW
$OD ... --start-address=0x8F82E --stop-address=0x8F8B0 $FW    # unicast/class gates, auth block entry
$OD ... --start-address=0x8FAF0 --stop-address=0x8FB90 $FW    # class gates
$OD ... --start-address=0x8FEBC --stop-address=0x8FFB2 $FW    # body/subtype dispatch + memcmp
$OD ... --start-address=0x90038 --stop-address=0x90130 $FW    # chip+0x51C split
$OD ... --start-address=0x906B0 --stop-address=0x906D0 $FW    # 0xB0 flag=1 store
$OD ... --start-address=0x90860 --stop-address=0x90920 $FW    # tail funnel (peer lookup)
$OD ... --start-address=0x911F0 --stop-address=0x91250 $FW    # rescue block + free/return
$OD ... --start-address=0x91480 --stop-address=0x914B2 $FW    # FINAL GATE + exits
$OD ... --start-address=0x918C0 --stop-address=0x91980 $FW    # caller: bitmap, call, append
$OD ... --start-address=0xBE578 --stop-address=0xBE5C0 $FW    # class object accessor
$OD ... --start-address=0xBDBD8 --stop-address=0xBDC2C $FW    # address extractor
$OD ... --start-address=0xB9EAA --stop-address=0xBA080 $FW    # CRX mgmt class dispatch
```

Decompiler cross-check (Ghidra 12.2 headless, whole image, ~36 s):
```
mkdir -p /tmp/ghfw && cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2 && \
  /usr/local/bin/ghidra-headless /tmp/ghfw proj \
  -import $FW -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000 \
  -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java /tmp/ghfw/dump.c -deleteProject
grep -n '===== FUN_0008f77c\|===== FUN_000914cc\|===== FUN_000502e4\|===== FUN_000b9780' /tmp/ghfw/dump.c
```

Capstone cross-check (linear sweep 0x8F77C..0x91A80, CS_MODE_THUMB; covers the one objdump gap -
objdump crashes on starts 0x8FFBE/0x8FFC0, capstone decodes 0x8FFC0 as `ldrbls r7,[r3,#6]`):
```
/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python - <<'PY'
from capstone import *
FW="/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
d=open(FW,"rb").read(); md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_LITTLE_ENDIAN)
for i in md.disasm(d[0x8F77C-0x40000:0x91A80-0x40000],0x8F77C):
    print("%08x: %-8s %s"%(i.address,i.mnemonic,i.op_str))
PY
```

### 8.2 Key byte/instruction quotes (objdump)

The final gate and its exits:
```
00091480 <.data+0x51480>:
  91480: 4602       mov	r2, r0
  91482: 4639       mov	r1, r7
  91484: 4620       mov	r0, r4
  91486: f7bb fc51 	bl	0x4cd2c
  9148a: e6b4       b.n	0x911f6
  9148c: 7923      	ldrb	r3, [r4, #4]
  9148e: 2b02      	cmp	r3, #2
  91490: f47e aa91 	bne.w	0x8f9b6
  91494: 7ba7      	ldrb	r7, [r4, #14]
  91496: 2f00      	cmp	r7, #0
  91498: f47e aa8d 	bne.w	0x8f9b6
  9149c: f7fe babb 	b.w	0x8fa16
  914a0: 2d00      	cmp	r5, #0
  914a2: d1f3      	bne.n	0x9148c
```
```
0008fa14:
  8fa14: 2700      	movs	r7, #0
  8fa16: 9b03      	ldr	r3, [sp, #12]
  8fa18: 701f      	strb	r7, [r3, #0]      ; *flag = 0
  8fa1a: f001 bc14 	b.w	0x91246
00091246:
  91246: 4628      	mov	r0, r5
  91248: f071 f94d 	bl	0x1024e6          ; free node
  9124c: f7fe bbb3 	b.w	0x8f9b6
0008f9b6:
  8f9b6: 2000      	movs	r0, #0
  8f9b8: e70a      	b.n	0x8f7d0           ; return 0 (flag stays 0)
```

The rescue block (only when flag==0 at 0x911FC) - why the marker bitmap cannot save a 0xB0 frame that
already has flag=1, and how it *would* rescue after an earlier clear:
```
  911fc: 9b03      	ldr	r3, [sp, #12]
  911fe: 781b      	ldrb	r3, [r3, #0]
  91200: 2b00      	cmp	r3, #0
  91202: f040 814d 	bne.w	0x914a0
  91206: f894 1470 	ldrb.w	r1, [r4, #1136]	; 0x470
  9120a: 2901      	cmp	r1, #1
  9120c: d109      	bne.n	0x91222
  9120e: 9a04      	ldr	r2, [sp, #16]        ; FCptr
  91210: f8b4 3472 	ldrh.w	r3, [r4, #1138]	; 0x472
  91214: 7812      	ldrb	r2, [r2, #0]
  91216: 0912      	lsrs	r2, r2, #4
  91218: 4113      	asrs	r3, r2
  9121a: 07da      	lsls	r2, r3, #31
  9121c: bf44      	itt	mi
  9121e: 9b03      	ldrmi	r3, [sp, #12]
  91220: 7019      	strbmi	r1, [r3, #0]        ; *flag = 1 if class+0x472 bit subtype set
  91222: 9b05      	ldr	r3, [sp, #20]        ; info
  91224: 795b      	ldrb	r3, [r3, #5]
  91226: 069b      	lsls	r3, r3, #26
  91228: d508      	bpl.n	0x9123c
  9122a: 2301      	movs	r3, #1
  9122c: 9a03      	ldr	r2, [sp, #12]
  9122e: 7013      	strb	r3, [r2, #0]        ; *flag = 1 if info[+5] bit5 (driver marker)
```

The 0x8FF68 memcmp (BSSID-vs-zero) and the 0x8FF92 continuation:
```
  8ff68: 2206      	movs	r2, #6
  8ff6a: a915      	add	r1, sp, #84	; 0x54
  8ff6c: a817      	add	r0, sp, #92	; 0x5c
  8ff6e: f073 eb1c 	blx	0x1035a8
  8ff72: b970      	cbnz	r0, 0x8ff92
  ...
  8ff92: 4628      	mov	r0, r5
  8ff94: f7b0 fe9b 	bl	0x40cce
  8ffa2: b928      	cbnz	r0, 0x8ffb0
  ...
  90038: 9b06      	ldr	r3, [sp, #24]
  9003a: f893 351c 	ldrb.w	r3, [r3, #1308]	; 0x51c
  9003e: 2b01      	cmp	r3, #1
  90040: d153      	bne.n	0x900ea
```

The 0xB0 flag=1 store inside the class gate:
```
  906c2: 2bb0      	cmp	r3, #176	; 0xb0
  906c4: d103      	bne.n	0x906ce
  906c6: 9b03      	ldr	r3, [sp, #12]
  906c8: f883 9000 	strb.w	r9, [r3]        ; *flag = class_obj[0xE] (==1 in this branch)
  906cc: e554      	b.n	0x90178
```

### 8.3 Reproduction of the arithmetic used for the probe windows
`phys = CA + 0x406B8000` (established by A7/A8: band0+0x1AC4 CA 0x15E4CC -> phys 0x408164CC;
chip+0x501 CA 0x171329 -> phys 0x40829329). Cross-check: 0x15E4CC + 0x406B8000 = 0x408164CC [V].

## 9. What to cite (for a lane REPORT section and an EVIDENCE-INDEX row)

REPORT section draft:

> **A9 (host-only, 2026-12-02).** The CPU0 management-forward block FUN_8F77C (CA 0x8F77C-0x914CB,
> the callee of FUN_914CC at CA 0x91942) drops a unicast 30-byte authentication frame at its final
> gate, not at the auth snapshot block: for FC 0xB0 the path is deterministic to
> 0x8F82E -> 0x8FAC8 (addr3/BSSID via FUN_BDBD8) -> 0x8FEBC -> 0x8FF68 (memcmp BSSID vs zero,
> nonzero) -> 0x8FF92 -> 0x90038 -> 0x900EA -> 0x906C2 (flag=1 for 0xB0) -> 0x9086A -> 0x908E4
> (peer lookup by SA fails for an unassociated client) -> 0x911FC -> 0x914A0 -> **0x9148C/0x91496:
> if class_obj[+4]==2 and class_obj[+0xE]==0 the flag is cleared at 0x8FA18 and the node freed at
> 0x91246**, so the caller's append at 0x9196A (gated on return==0 && flag==1) is skipped. The
> "priority/host-filter" delivery shortcuts at 0x8FFD2/0x9001C are unreachable for 0xB0 because
> FUN_A4810 returns 0 for every non-data frame, and the flag=1 store at 0x906C8 proves the class
> gates are passed. The failing state is a per-class/interface object state (type 2, state 0 =
> never initialised/started) selected by the CRX builder's management class list
> (FUN_B9780 at 0xB9EAA-0xB9F96; class_obj = u32[chip+0x630+4*class] + u16[chip+0x6DC]). Next lever:
> a read-only probe of the class-object table (chip+0x630/0x6DC, then +4/+0xE/+0x188/+0x470/+0x472/
> +0x832/+0x833) on the same boot as an auth burst; if R1 holds, a one-byte firmware patch
> (file 0x51497: 0x00 -> 0xFF, cmp r7,#0 -> #0xFF at CA 0x91496) must make id13 auth30 = 1 on the
> next valid fire, which is the decisive causal test.

EVIDENCE-INDEX row:

| claim | artifact | regeneration |
| --- | --- | --- |
| FUN_8F77C drops a unicast 0xB0 auth at 0x9148C-0x9149C (`class_obj[+4]==2 && class_obj[+0xE]==0` -> flag=0 at 0x8FA18 -> free at 0x91246 -> caller append at 0x9196A skipped); all earlier flag stores unreachable for 0xB0 | this doc sections 2/4/8; pinned FIRMWARE.bin sha256 | `$OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0x91480 --stop-address=0x914B2 $FW` (must show `2b02 ... 2f00 ... b.w 0x8fa16`); cross-check Ghidra FUN_0008f77c tail |

## 10. Residual anomalies and honest uncertainties

1. **[U] The runtime values of class_obj[+4]/[+0xE] and the mgmt class list are not observable from
   the image.** R1 is a code-level answer with a runtime precondition; section 6.2 is the probe that
   settles it. If the 0x2810-bearing class object reads `+0xE != 0`, the answer moves to "the flag
   is cleared before 0x911FC" and the next instrument must be a flag-store probe, not a static read.
2. **[U] Multi-class dispatch.** FUN_B9780 dispatches a management frame to *every* class in the rx
   context's list (clones for all but the last, original for the last). For the bench's no-delivery
   result, *every* dispatched class must fail. If the probe shows the list has >1 entries and only
   one is type2/state0, the other entries' drops are unexplained by R1 and a flag-store instrument is
   needed. The list (rxctx+0x12 count, rxctx[i] class bytes) is part of the section 6.2 probe.
3. **[U] The round263 anomaly.** With MGMT_FILTER=0 (no 0x02EA post) the auth never reached the auth
   block (snapshot stayed zero), yet the CRX dispatch of non-probe mgmt frames is not gated by
   `class_obj+0x188` anywhere we could find (the only reader is the marker set at 0x918EC).
   Candidate mechanisms: (a) the driver's filter post is part of a config sequence that also enables
   mgmt RX upstream of CPU0's CRX builder; (b) the mgmt class list (rxctx+0x12) is populated by that
   same message and was 0 -> the builder logs 0x84E and frees the node (0xB9EC8-0xB9EDA). Probe: read
   rxctx+0x12/count and the class list in both states.
4. **[U] chip+0x51C has no writer in the CPU0 image** (only readers: 0x13482, 0x39669, 0x41483,
   0x43622, 0x44296, 0x44404, 0x63987, 0x65522, 0x70557). It must be set by a config copy or from the
   host side; it is read by the probe (section 6.2), so the chip+0x51C==1 branch can be ruled in/out
   independently of R1.
5. **Delivered 0xD0 frames are a tension under R1.** Under R1, any 0xD0 frame that takes the generic
   tail (0x8FEBC -> 0x9148C) would be dropped by the same gate. The 4 delivered action frames in
   round261 must therefore have taken a delivery exit that bypasses it - candidates are the 0x8FE00
   flag=1 store (0x8FE38-0x8FE64), the 0x8F868 host filter (marker / class+0x470/0x472), or the
   0x8E/0x8x exits. Worth one static follow-up on the exact bytes of those frames (subtype, body
   prefix, len) from the round259 box-out.log.

## 11. BENCH FALSIFICATION (2026-12-02 22:15, round268) - THE TAIL GATE IS NOT THE DROP

IMPORTANT, READ BEFORE CITING SECTION 6: the answer in 6.1 (the 0x9148C-0x9149C tail gate) was
put to the bench with the read-only `authclass` probe (A11). On round268 (after a longer
power-off) the `rx_attrib` last-auth snapshot read ts=0x00cfad40 seq=1 SA=[client-mac-redacted] - the
unicast auth DID enter the CPU0 auth block - while the live class-00 object (the module ctx) read
`type=2 state=1` (NOT state=0) and the auth was still not delivered (`auth30=0`, block user fields
unchanged). So the tail-gate predicate was false on a boot with the entry witness: R1 is
FALSIFIED as the operative drop, and the final tail gate is not what consumes the frame. The
ranked fallbacks in 6.1 (R2/R3/R4) and the remaining candidates in 279.5 now lead: the 0x908E4
peer-lookup-failure continuation, the caller sl/r6 gating at 0x91906-0x91938, and a post-enqueue
D2H stall. The path decode in section 2/4 remains valid evidence; only the 6.1 conclusion is
withdrawn.
