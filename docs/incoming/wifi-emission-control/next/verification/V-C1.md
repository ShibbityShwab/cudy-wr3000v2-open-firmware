# V-C1 - adversarial verification of Track C-1 (info[+6] writer / CRX gate / SMAC RX-ISR path)

**Verifier:** v-c1 (independent adversarial verifier, shared task task-12). **Date:** 2026-12-02.
**Mode:** HOST-ONLY static re-derivation. No device contact, no UART, no fire, no git; writes only under
next/verification/.

**Subject under test:** next/trackC/C1-writer.md (agent c1-flag-writer, task-5) and its six claims.

**Source-of-truth note on claims.json (process finding).** In the tree verified today,
next/trackC/claims.json contains the **C2** claim set (C2-01..C2-25, Track C-2's INTC report), not C1's.
C1's machine-readable set is next/trackC/C1-claims.json (C1-writer.md sec.11 says it kept a copy there for
exactly this reason). This verification therefore used the six claims in the task brief + C1-writer.md +
C1-claims.json. The Lead should fix the name collision before publishing the track.

**Artifact pin (re-checked, not trusted):**
/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
= **928,920 B**, sha256 **7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b** (size + hash re-computed).
CA = file offset + 0x40000. Slices used: CPU0 image file 0x0..0xD7BC3 (CA 0x40000..0x117BC3); SMAC ITCM
file 0xD7BC4..0xE252B (local base 0); SMAC DTCM init file 0xE252C..0xE2C97.

**Method (independent of C1's invocations).** Every instruction window cited by C1 was re-decoded with GNU
binutils arm-none-linux-gnueabihf-objdump (-D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000, or
SMAC-local addresses on the ITCM slice), cross-checked with rizin (-b 16 -a arm). All byte/value censuses are
my own Python + capstone 5.0.7 (.provision-venv), not a re-run of C1's scripts. The whole claim set is encoded
as 104 assertions in next/verification/tools/v_c1_verify.py (**104/104 PASS**; one command, sec. 8). C1's own
regen commands were used only to locate windows, never as the evidence itself. Implementation note:
binutils binary-mode objdump segfaults (exit 139) on the CPU0 window around CA 0xD3AE0; the rizin commands in
sec. 8 are the working fallback for that window.

---

## Verdict summary

| # | claim (short) | verdict |
|---|---|---|
| 1 | info[+6] writer stores 0xB9BDA / 0xB9F8C; info[+6] is downstream of the host-delivery decision (append 0x91966/0x9196A, flag sp+0x19, G7 0xBA0FC/0xBA134) | **CORRECTED** (core PASS; two stated details wrong) |
| 2 | SMAC RX ISR path: ISR 0x2A98/0x2980, ring 0x129A8, slot ptr 0x1366C, callback table 0x13674 slot0=FUN_4DA0, 5000-poll gate on +0x115/+0x40, per-link entry u32[0x12230+4*band] | **PASS** |
| 3 | census: CPU0 never names 0x4129A8/0x413674; +0x115=1 only at 0xD3BF2 and no 0-writer; +0x40 has no writer; dev+0x688 published 0xD3BFA never loaded | **PASS** (one qualifier added) |
| 4 | prior-claim corrections: 0x5308A/0xD478A are not re-derivable as +0x115 writers; 0x3FF2 = +0x114=0; 0x416404 fifth constant; FUN_101D56 does not write info[6] | **CORRECTED** (all four conclusions re-derive; two evidence sentences inaccurate) |
| 5 | auth host-forward block in FUN_8F77C, gated by bit1 of [FUN_581C8()+0x501]; only per-subtype drop; decode the getter and the bit's writer | **CORRECTED** (code PASS; C1 did not decode the +0x501 object/bit - supplied here; r1-arg label wrong) |
| 6 | CPU0 RX producer 0xB53A4 (dev+0x348 pull, +0xCC0 bump, g2/id3 build, 0x102760 post, stubs 0xB54BC/0xB54C8) | **PASS** (+ C1-17's [U] registration is superseded: the handler words ARE in the image) |

---

## 1. info[+6] writer stores and the downstream structure - CORRECTED

### 1.1 The two stores are real and are the only software writes into the per-frame info[+6] on the forwarding path [V]

| site | CA | re-decoded instruction window (capstone, Thumb) |
|---|---|---|
| A class default | 0xB9BD6-0xB9BDA | ldrb r3,[r0]; mov r0,r4; strb r3,[r5,#6] - r5 = info = FUN_40CBA(node) = FUN_409EA(node)+0xC (0x40CBA: push; bl #0x409EA; ...; adds r0,#0xC) |
| B per-VAP override | 0xB9F86-0xB9F92 | ldrb.w r3,[sb]; mov r1,sb; strb r3,[r2,#6]; mov r0,r8; add r2,sp,#0x60; bl #0x914CC - r2 = info saved at [sp,#0x14]; r8 = node; sb (r9) = per-VAP/class object from FUN_FE578(0,...) at 0xB9F0E-0xB9F18 |

Additional verified facts behind site A (C1 has these right): the class byte source is u8[info+4]
(0xB9A92: ldrb.w r8,[r5,#4]); for a frame-type byte <= 27 the class index is remapped by
FUN_F4B58(u32[linkbank+0x1A00], r8, &rec) (0xB9BA2-0xB9BAC) and then r9 = u8[rec+5] (0xB9BD0), while >27
uses the fixed class 0x12; FUN_961AE is mov r1,r0; movs r0,#0; b.w #0xFE578 (verified) and site A stores the
**first byte of the FUN_FE578(0,class) object**.

### 1.2 Corrections to C1 (two)

1. **C1-05's "both FUN_914CC call sites are immediately preceded by the site-B store" is FALSE.** The image
   has two calls to CA 0x914CC: **0xB9F92** (reached by both the ordinary management path and the multi-VAP
   clone path - the clone path's success branch at 0xBA06A jumps to 0xB9F84, i.e. to the same 0xB9F92 call)
   and **0xBA092** (the non-management path: at 0xB9EAA ldrb r1,[r5,#6], compare 0x12, bne.w 0xBA07E;
   0xBA07E bl #0xFE578 -> 0xBA092 bl #0x914CC). The 0xBA092 call is preceded by bl #0xFE578 and a null check,
   NOT by a site-B store; its info[6] value is the one written earlier by site A. The structural conclusion
   is unaffected (every 0x914CC call happens after the per-frame info[6] write on its path), but the delivered
   sentence is wrong and was carried into the claims file.
2. **The VAP-id source is not u8[chip+2+idx].** The loop base r6 is FUN_A4FC8(0, u8[dev+1]) =
   0x15CA08 + 0x1B68*band (0xB97A8-0xB97B2 calls it; 0xA4FE2 movw r1,#0x1B68; mla r0,r1,r3,r0; literal at
   CA 0xA4FF4 = 0x0015CA08). The VAP-count byte is u8[r6+0x12] (0xB9EC8) and the lookup argument is
   **u8[r6+idx]** (0xB9F0E ldrb.w r1,[r6,r8]), not u8[chip+2+idx]. The per-VAP object is then
   FUN_FE578(0, that byte) (0xB9F14), and its **first byte** is what site B stores at info[+6].

### 1.3 Structural claim (info[+6] downstream of host delivery) - re-derived exactly [V]

* Forward decision FUN_914CC(node, vap, &L2): prologue saves node in r6 and vap in fp, and stores &L2 (r2)
  at [sp,#0x14]; the per-frame forward flag is the stack byte **sp+0x19** (movs r3,#1; strb.w r3,[sp,#0x19]
  at 0x914EE-0x914F0; cleared at 0x91566-0x91568; set again at 0x91802-0x91804; passed as r3 to 0x8F77C at
  0x91938).
* Final append is at **0x9195E-0x9196A**: ldrb.w r3,[sp,#0x19]; cmp r3,#1; bne 0x9196E; ldr r1,[sp,#0x14];
  mov r0,r6; bl #0x102662.
* Builder drains list L1 (sp+0xA0) first, then checks L2 (sp+0x60) non-empty, and only then runs the G7 loop:
  0xB986C-0xB987A: ldr r3,[sp,#0xA0]; add r0,sp,#0xA0; cmp; bne; ldr r3,[sp,#0x60]; add r7,sp,#0x60; cmp;
  bne.w #0xBA0A0.
* G7 loop head 0xBA0B6 ldr r3,[sp,#0x60]; cmp r3,r7; beq.w #0xB987E; index gate 0xBA0FC ldrb r0,[r0,#6]
  (= u8[info+6]); dest resolver 0xBA108 bl #0xBC524; NULL-dest drop 0xBA134-0xBA13E cbnz r0,#0xBA144;
  movw r1,#0x49F + free. Resolver 0xBC524 verified (idx > 0x12 rejected at 0xBC53E; base literal at 0xBC564
  = 0x00170E08; return = u16[base+0x6FC] + u32[base+0x650+4*idx]).
* The earlier descriptor-derived fields (Gsel bit6 of payload+0x1D, Gclass nibble of payload+0x1F) are read
  before the info block rewrite / 0xB9BDA; they are upstream of info[+6] as C1 says.

**Conclusion of claim 1:** the two stores and the downstream structure are re-derived; two supporting details
in C1-05/C1-07 need the corrections above. Core hypothesis ("info[+6] cannot be the auth-vs-probe
discriminator") is sound.

---

## 2. SMAC RX-ISR path - PASS

All statements re-derived from the ITCM slice (base 0), independently of earlier lanes and of C1's tools.

| fact | evidence (re-decoded) |
|---|---|
| 2G RX-complete ISR = ITCM 0x2A98, 5G = 0x2980 | 0x2A98/0x2980 prologues: push {r4-r7,lr}; movw r4,#0x18B0; movw r5,#0x29A8; ... movt #1. Registration list at ITCM 0x9310-0x932C: movw r2,#0x2A99; movs r1,#6; movs r0,#0x24; bl 0x90 and movw r2,#0x2981; movs r1,#5; movs r0,#0x30; bl 0x90 (slot/event/handler). 2G name literal at ITCM 0x2BA0 = 0x10198. |
| per-user ring DTCM 0x129A8, stride 0x6C, status byte +0x525 | 0x2AB8 ldrb.w r2,[r4,#0xED]; 0x2ABC ldrb.w r1,[r5,#0x8F0]; loop 0x2AC0-0x2AE6 computing r5 + (idx*27)*4 (= 0x6C stride) and reading [r3,#0x525]. |
| per-band slot pointer DTCM 0x1366C (2G) / 0x13670 (5G) | 2G 0x2B18 str.w r6,[r5,#0xCC4] (0x129A8+0xCC4); 5G 0x2A00 str.w r6,[r5,#0xCC8] (0x129A8+0xCC8). C1 names only 0x1366C; the +4*band form is right. |
| callback table DTCM 0x13674, slot0 = FUN_4DA0 | 0x2B26-0x2B32: add.w r3,r5,r2,lsl #2; ldr.w r3,[r3,#0xCCC]; ldr r0,=0x1199C; blx r3 (0x129A8+0xCCC = 0x13674). Init: 0x9B1A-0x9B22 builds ring base 0x129A8; 0x9D2C movw r0,#0x4DA1; 0x9DA6 str.w r0,[r2,#0xCCC]. The 5G variant uses per-band byte u8[0x118B0+0x449] and passes bandctx 0x11CF8 (literal at 0x2A94); the 2G path passes 0x1199C (literal at 0x2BA8). |
| FUN_4DA0 gate: 5000-poll spin while u8[entry+0x115]==1, then u32[entry+0x40]!=0 | 0x4E54-0x4E8C exactly: movw r2,#0x1387; ldrb r1,[r4]; lsls r1,#2; add r8,r1; add.w r3,sb,r1; ldr.w r7,[r8,#0xCC4]; ldr.w r3,[r3,#0x980]; ldrb.w r5,[r3,#0x115]; adds r6,#1; uxtb r5; cmp r6,r2; it ls; cmpls r5,#1; beq #0x4E6A; cmp r5,#0; bne.w #0x4FAE; movs r2,#1; strb.w r2,[r3,#0x114]; ldr r0,[r3,#0x40]; str r0,[r4,#0x10]; cmp r0,#0. Bare return 0x4FAE = ldmia.w sp!,{r4,r5,r6,r7,r8,r9,sl,pc}. Entry-per-band indirection 0x4E66 = [sb+0x980], sb = 0x118B0+4*band, i.e. u32[0x12230+4*band]. |
| teardown 0x3FF2 is +0x114=0 | ITCM 0x3FDE-0x3FF2: movw r3,#0x18B0; ... ldr.w r3,[r3,#0x980]; strb.w r2,[r3,#0x114] with r2=0; reached when u8[+4]!=1 and u8[+5]!=1. |

Verdict: **PASS** (all C1 components re-derived; the two extra 5G details are refinements, not contradictions).

---

## 3. Exact-value census claims - PASS (with qualifiers)

My census (own capstone/struct code; CPU0 = file 0..0xD7BC3, ITCM = file 0xD7BC4..0xE252B):

| item | re-derived result |
|---|---|
| CPU0 exact words 0x4129A8 / 0x413674 / 0x412ECC / 0x41366C / 0x41322C / 0x417800 / 0x417C00 | **0 hits each** |
| CPU0 DTCM constants actually named | 0x416400: 2 (CA 0x46DE0, 0x47DA4); **0x416404: 1 (CA 0x47DB8)**; 0x416480: 4 (CA 0x46DE4, 0x5E9B8, 0xA3C44, 0xD3C5C); 0x4166B0: 1 (0x4792C); 0x416800: 1 (0x47DAC); 0x410000: 3 (CA 0x106198, 0x110A48, 0x112B9C) |
| u8[per-link+0x115]=1 writer | CPU0 CA **0xD3BE6-0xD3BF2**: mov.w r3,#0x118; mla r2,r3,r2,sb; mov.w r3,#0x100; strh.w r3,[r2,#0x114] with sb = literal @0xD3C5C = 0x00416480 -> +0x114=0x00, **+0x115=0x01**; then publishes &entry+0x40 at 0xD3BFA, &entry+0x114 at 0xD3C06, &entry+0x115 at 0xD3C0A |
| writer of 0 for +0x115 | **none found in either image.** SMAC ITCM: zero stores with displacement 0x115 (full linear Thumb sweep); only ldrb.w r5,[r3,#0x115] at 0x4E6A reads it. CPU0: the only per-link base (0x416480 literal, 4 sites) writes are 0x5E9B8 (i<=0xF slot clear, bytes 0..0x3F), 0xA3BA8 (writes +0x116 = interval), 0xD3BF2 (above) and the literal-pool word at 0x46DE4. No other per-link +0x114/+0x115 store exists. |
| u32[per-link+0x40] writer | **none from the per-link entry pointer.** SMAC stores to displacement 0x40 exist only on other objects: 0x1292 copies a record into the fixed DTCM destination 0x1076C; 0x37B4 stores into [u32[0x11994+4*band]]+0x40 (the per-band MAC/enable object, loaded via [...,#0xE4]); 0x5302 the same MAC object; 0x6872 a MAC register block reached via [r3,#0x91C]. In the 8 windows of the [ctx,#0x980] per-link-entry loads, the only entry-derived stores are +0x114 (0x3FF2, 0x4E82); the entry pointer is initialised at ITCM 0x9AA0 (str.w r1,[sb,#0x980]). CPU0: dev+0x688 is written once (0xD3BFA) and **never loaded** (2-byte-aligned sweep: exactly one hit, the store). |
| dev+0x688 / +0x694 / +0x698 | CPU0 hits: 0x688 = one store @0xD3BFA, no loads; 0x694 = one store @0xD3C06, no loads; 0x698 = store @0xD3C0A + unrelated u16 ldrh.w r3,[r3,#0x698] @0xC4C0A (the function treats 0x698/0x69A as a u16 pair, i.e. a different struct type) + one mid-instruction false positive at 0x98106. C1's .md already flags the 0xC4C0A read as an unrelated object. |

**Qualifier (new observation, does not change the verdict):** a store to +0x115 of a *different* struct
(clearly not a per-link entry; the same block also writes +0x114=0x63, +0x11B=1, +0x180=1, +0x78A=0) exists
in CPU0 at CA 0xEBE84 with value 4. The census claim is specifically about the per-link entry; that reading
stands.

---

## 4. Prior-claim corrections - CORRECTED

All four conclusions re-derive; two supporting sentences in the C1 text are inaccurate, and one citation is
off by one function.

1. **wifi-smac-rev's "0x5308A / 0xD478A write +0x115=1" - not re-derivable. PASS for C1.**
   0x53050 ldr.w fp,[r7,#0x6D8]; 0x5308A strb.w r8,[fp] with r8=1 - i.e. **byte 1 at offset 0** of the object
   pointed to by [obj+0x6D8]. 0xD4782 ldr.w r3,[r4,#0x6D8]; 0xD478A strb r2,[r3] with r2=1 - same thing.
   Neither is +0x115. C1's diagnosis is right.
   **Correction to C1's supporting sentence:** "dev+0x6D8 ... never initialised/loaded as a pointer by any
   comparable instruction; only load/restore pairs on other objects" is not accurate: [x+0x6D8] is loaded at
   0x53050, 0x60938, 0xD4782; loaded and later cleared at 0x4E5F4/0x4E608; and other objects increment it as
   a counter at 0xA7768-0xA776E, 0xB9124-0xB912A, 0xBB588-0xBB58E. The prior claim's refutation does not
   depend on that sentence (the write target is offset 0, not +0x115), so the correction stands.
2. **SMAC 0x3FF2 is a +0x114=0 writer. PASS.** ITCM 0x3FDE-0x3FF2 re-decoded; r2=0 stored
   (strb.w r2,[r3,#0x114] after ldr.w r3,[r3,#0x980]); the =1 writers are FUN_4DA0 0x4E82 and the CPU0 boot
   store.
3. **0x416404 is a fifth CPU0 DTCM constant. PASS.** Exactly one 32-bit LE occurrence in the CPU0 image, at
   CA 0x47DB8 (literal-pool word in the boot/init area). The earlier wifi-smac-rev list is incomplete as C1
   says.
4. **FUN_101D56 does not write info[6]. PASS on the conclusion, CORRECTED on the evidence.**
   FUN_101D56 = CA 0x101D56..0x101F0A; every store in its body targets its own stack frame (0x101D60,
   0x101D62, 0x101DF8, 0x101E56-0x101E72, 0x101E8E, 0x101E96, ...); no store through the info pointer (r6)
   exists. **But** the u16 stores at 0x101F54/0x101F5A that C1 cites belong to the next function
   (FUN_101F0C, entry push {r3-r7,lr} at 0x101F0C) - not to FUN_101D56. The re-setter of info[6] is indeed
   0xB9BDA/0xB9F8C (claim 1).

---

## 5. Auth-specific host-forward logic and the +0x501 gate - CORRECTED

### 5.1 Code path (all re-derived) [V]

FUN_914CC management path: subtype mask test on u16[vap+0x188] >> (frame[0]>>4) sets info[5]|=0x20
(0x918EC-0x91904), optional callbacks at [0x1747C4+4k+0x320] (0x9190C-0x91928), then 0x91938 add r3,sp,#0x19 /
0x9193C r2=node / 0x9193E r1=r5 / 0x91940 r0=sl / **0x91942 bl #0x8F77C**. Call arguments: r0 = [vap+0x4B8],
r1 = FUN_961AE(u8[vap]) = the per-class object (**not vap**), r2 = node, r3 = &flag. C1's claim text says
FUN_8F77C([vap+0x4B8], vap, node, &flag) - the r1 label is wrong. Return != 0 -> log 0x7F8 and the node is
freed (0x9194A-0x9195C).

Inside FUN_8F77C: fp = r0, r4 = r1 (class object), r5 = r2 (node), the flag pointer is [sp,#0xC].
* Gate 0x8F7FE-0x8F806: ldrb.w r3,[chip+0x501]; lsls r2,r3,#0x1E; bpl #0x8F82E (bit1 -> auth block, clear ->
  generic path). chip = FUN_581C8(0) loaded at 0x8F7AE-0x8F7B4.
* Auth block 0x8F874: ldrb r3,[r7]; and #0xF0; cmp #0xB0; bne #0x8F82E and 0x8F87E ldrh.w r3,[sl,#0x11];
  cmp #0x1D; bls #0x8F9B6 (len > 0x1D required). Snapshot in the fp object at fp+0x1AC4 (u32 ts), +0x1AC8
  (u16), +0x1ACA..0x1ACF (SA), +0x1AD0 (u16). Duplicate: window 0x1387 (movw r1,#0x1387 at 0x8F95E), SA
  memcmp via 0x1035A8 at 0x8F982; on match 0x8F994 strb r0,[flagptr] (r0=0), free node, log 0x746, return 0.
  The second (rate-limit) path clears the flag at 0x8FA16 (strb r7,[r3] with r7=0) after log 0x6E7 and jumps
  to 0x91246.
* "Only per-subtype host-forward drop logic": within the decoded 0x914CC -> 0x8F77C chain, the only branch
  keyed on the 802.11 subtype that drops a frame is the FC 0xB0 auth block; probe requests (FC&0xF0==0x40) are
  routed to the generic path, never dropped there; the rate limiter applies to non-probe management frames
  generically. Grade **[V code] / [I exhaustive]** - I did not prove a whole-image absence of another
  subtype-keyed drop outside this chain.

### 5.2 What C1 did not decode: the +0x501 gate object and its writers [V]

* FUN_581C8(r0) = FUN_943AC(r0) tail-call (0x581CC bl #0x943AC). FUN_943AC accepts only index 0 and returns
  the fixed literal at CA 0x943C8 = **0x00170E28** - the chip instance / RX arena (the same object as
  0x170E08+0x20, the G7 dest-table owner). Therefore the gate byte is **u8[CA 0x171329]** (host phys
  **0x40829329** under 0x40000000+0x6B8000+CA).
* Boot default **bit1 = 1**: the chip-init path takes r5 = FUN_FDDD8(0) (0x48566-0x4856C; FUN_FDDD8 is the
  same 0x943AC getter) and executes 0x48628 ldrb.w r3,[r5,#0x501], 0x48630 bfi r3,r4,#0,#1 (bit0 := r4),
  0x48636 orr r3,r3,#2 (**bit1 := 1**), 0x48646 strb.w r3,[r5,#0x501].
* **Host-settable:** the H2D config-event handler table (base CA 0x10C23C, 8-byte {handler,key} entries)
  contains {0x00084A45, 0x000002C2} at CA 0x10C8D8/0x10C8DC. Worker 0x84A44: 0x84A5C-0x84A62
  movs r0,#0; bl #0x581C8, then 0x84A76-0x84A84: ldrb r2,[body]; ldrb.w r3,[chip+0x501]; and r2,#1;
  bfi r3,r2,#1,#1; strb.w r3,[chip+0x501]. So H2D group0/id1 key **0x02C2** with body[0]&1 sets/clears the
  gate. (Track A2's stock capture posts 0x02C2 body {01} during 2.4 GHz AP bring-up; Track C-2/B2
  independently reached the same decode.)
* The other bit of the byte is written by the key **0x011F** worker: table entry {0x00043321, 0x0000011F} at
  CA 0x10C338/0x10C33C; 0x4335A-0x43364: ldrb.w r3,[chip+0x501]; ldrb r2,[body]; bfi r3,r2,#0,#1;
  strb.w r3,[chip+0x501]. No RX-path reader of bit0 was found in the delivery chain.

Verdict: **CORRECTED** - C1's instruction-level description of the block is accurate apart from the r1-arg
label, but the deliverable did not decode the requested FUN_581C8 return / +0x501 bit1 identity or its
writers; that decode is supplied above (corroborated by, but not copied from, the parallel Track B2 lane).

---

## 6. CPU0 RX producer 0xB53A4 - PASS (+ registration supersedes C1-17's [U])

Re-derived sequence (Thumb, CA):
* 0xB53A4 prologue; gate 0xB53A8-0xB53B4: ldr.w r3,[r0,#0x2A0]; ldr.w r3,[r3,#0xE8]; lsls r3,r3,#0x1D;
  bmi #0xB53FC.
* 0xB53B6-0xB53C4: movs r3,#0; add r5,sp,#0x10; str r3,[r5,#-4]!; ldrb.w r3,[r0,#0xCC0]; adds r3,#1;
  strb.w r3,[r0,#0xCC0].
* 0xB53CC-0xB53D4: mov r1,r5; movs r2,#3; add.w r0,r4,#0x348; bl #0xB084C (descriptor pull).
* 0xB5402-0xB5414: bl #0xB0C88; r7 = result-8; bl #0xB2BD8 on dev+0x66C (chain unlink).
* 0xB5418-0xB5424: [dev+0x2A0]+0xE4 = 4; bl #0x102822 alloc 0x14 bytes, kind 6; alloc failure at
  0xB542A-0xB544C logs 0x257/0x2C1 and bumps dev+0xCCE at 0xB543A-0xB5442.
* 0xB545E-0xB5492: bl #0x409EA; group nibble 2 (0xB5462/0xB5468/0xB546C), id 3 (movs r3,#3;
  strb r3,[r0,#6] at 0xB546E-70), str r4,[r0,#0x14] (**payload+0x14 = dev**, 0xB5488), str r6,[r0,#0xC]
  (**payload+0xC = frame chain**, 0xB548C), then bl #0x102760 (0xB5492); post failure logs 0x275 and frees.
  (r5 = the 0xB084C return byte also lands in hdr[7]/payload[0x1D]; C1's "= band" label for those two bytes
  is plausible but not re-derived here.)
* Entry stubs: 0xB54BC ldr r3,[pc,#4]; ldr r0,[r3,#0x1C]; b #0xB53A4 and 0xB54C8 ldr r3,[pc,#4];
  ldr r0,[r3,#8]; b #0xB53A4, both against literal 0x00180814 (words at 0xB54C4/0xB54D0).
* C1-17 full-file search for 0xB53A4/0xB53A5/0xB54C2/0xB54C3/0xB54CC/0xB54CD and +0x40000 variants: I
  confirm 0 hits. **However C1 searched the wrong stub values**: the stub entries are 0xB54BC/0xB54C8 and the
  *registered handler words* are **0x000B54C9** (once in the image, at CA **0xD20B8**) and **0x000B54BD**
  (once, at CA **0xD22FC**) - i.e. the per-band init CA 0xD1B68 -> INTC registrar CA 0xC6DA2 registration
  decode of Track C-2. So the registration is statically derivable, not "computed/relative [U]"; C1-17's
  negative is true only for the literal values it searched. This resolves the last [U] of the C1 report (it
  does not invalidate the producer decode).

---

## 7. Does this report change the Mode B frontier?

**It does not open a new host-side parameter proven to explain Mode B, but it closes the last-layer
hypothesis with high confidence and moves the frontier one layer up.** The two mechanisms the track was
created to test are now both eliminated as the auth-vs-probe discriminator: (a) info[+6] is a
firmware-authored destination-module index written by the CRX builder itself after the host-forward decision
- it cannot be "clear for auth, set for probes" because a node only reaches the G7 gate if 0x914CC already
appended it to L2; and (b) the SMAC per-link +0x115/+0x40 gate belongs to the SMAC's own response/ACK TX
builder (FUN_4DA0): it explains why the stock MAC never ACKs the client's unicast auth (client
retries/timeouts), not why the host never receives it; CPU0 never names the SMAC ring/callback table, and
neither image writes +0x115=0 or +0x40. What remains is exactly the fork the evidence now localises: either
the unicast auth never makes it past the **MAC RX address-admission / SPLIT** layer (Track B's address
filter/route bits - broadcasts bypass it, a unicast auth does not), or it reaches the **management forwarding
chain** and is consumed there; the only subtype-keyed consumer in that chain is the auth block at 0x8F874,
whose gate byte chip+0x501 bit1 is host-settable via H2D g0-id1 key 0x02C2 (and is 1 by default at boot, so
it can only be the cause of a *difference* if our driver clears it, or if the block's duplicate/rate state
consumes a retried auth). The block cannot explain the loss of a *first* auth with an empty snapshot, which
further tilts the frontier toward MAC admission unless a read proves otherwise.

**Single best next experiment (read-only, no fire):** one attended, read-only differential pass with the
pinned client - a probe-only burst, then a unicast-auth burst - reading three now-decoded locations through
the existing read-only probe path (BAR0 window phys = 0x40000000 + 0x6B8000 + CA):

1. **RX-producer/decoder ladder, band0 dev 0x174BF0:** dev+0xCC0 (CA 0x1758B0, phys 0x4082D8B0) and dev+0xCC1
   (0x4082D8B1), plus dev+0xCCC/0xCCD/0xCC5/0xCCE (0x4082D8BC/BD/B5/BE).
2. **Auth snapshot, band0 0x174BF0+0x1AC4 = CA 0x1766B4:** u32 timestamp at phys **0x4082E6B4**, u16 seq at
   0x4082E6B8, SA[6] at 0x4082E6BA, u16 duration at 0x4082E6C0 - this is written only by the 0x8F874 auth
   block, so it is a direct "the auth reached the host-route mgmt processor" flag.
3. **Gate byte:** chip+0x501 = CA 0x171329 = phys **0x40829329** (bit1; the readback also settles whether our
   driver context has the auth block enabled at all).

Decision table: auth burst does not move +0xCC0/+0xCC1 -> the auth never produced an RX descriptor for the
CPU0 producer -> **MAC address admission/SPLIT is the frontier** (continue Track B's filter work).
+0xCC0/+0xCC1 move but the snapshot is unchanged -> the frame record reached the builder but was dropped
before/in 0x8F77C (per-VAP eligibility or G-class/G7 path). Snapshot updated but still no g1-id13 host
message -> the drop is inside 0x8F77C; then the fail-closed intervention implied by this report is a driver
change that posts H2D g0-id1 key 0x02C2 with body {0x00} after AP start (clears chip+0x501 bit1) and reads
back 0x40829329==0 - one attended, fail-closed fire, only after the read pass (the boot default is already
bit1=1 and stock posts {01}, so there is currently no evidence our flow differs at that bit). The producer
registration being known (0xD20B8/0xD22FC handler words; per-band init 0xD1B68) also means the whole intake
can be emulated/replayed with the existing qemu pattern if a static trace is preferred.

---

## 8. Regeneration (exact commands, from the repo root)

All commands read the pinned image in place; no device.

    # 0) one-command KAT for every claim in this report (104 assertions; exits 0 on ALL PASS)
    .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_c1_verify.py

    # 1) slices
    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    sha256sum $FW; ls -l $FW     # 7fc87e20... and 928920 B
    dd if=$FW of=/tmp/cpu0.bin bs=1 count=$((0xD7BC4)) status=none
    dd if=$FW of=/tmp/smac_itcm.bin bs=1 skip=$((0xD7BC4)) count=$((0xE252C-0xD7BC4)) status=none

    # 2) CPU0 windows (binutils, independent of rizin/capstone)
    OBJDUMP=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0xB9B70 --stop-address=0xB9BE8 /tmp/cpu0.bin   # site A
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0xB9F60 --stop-address=0xB9FC0 /tmp/cpu0.bin   # site B + call 0x914cc
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0xBA090 --stop-address=0xBA190 /tmp/cpu0.bin   # G7 / 0x49F
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0x914C0 --stop-address=0x91590 /tmp/cpu0.bin   # flag init/early drop
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0x918C0 --stop-address=0x91980 /tmp/cpu0.bin   # call 0x8f77c + append 0x91966
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0x8F760 --stop-address=0x8F8A0 /tmp/cpu0.bin   # +0x501 gate / auth block
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0x8F8A0 --stop-address=0x8FA40 /tmp/cpu0.bin   # duplicate / flag clears
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --adjust-vma=0x40000 --start-address=0xB53A0 --stop-address=0xB54D8 /tmp/cpu0.bin   # RX producer + stubs
    # CPU0 +0x501 init/writers: 0x48566-0x48650, 0x84A44-0x84A90, 0x43320-0x43370; per-link init: 0xD3AE0-0xD3C60
    # (binutils can segfault on the 0xD3AE0 window; use the rizin line below)

    # 3) SMAC ITCM windows (local base 0)
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --start-address=0x2A98 --stop-address=0x2B60 /tmp/smac_itcm.bin
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --start-address=0x2980 --stop-address=0x2A40 /tmp/smac_itcm.bin
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --start-address=0x4DA0 --stop-address=0x4FB0 /tmp/smac_itcm.bin
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --start-address=0x3FC4 --stop-address=0x4000 /tmp/smac_itcm.bin
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --start-address=0x9D20 --stop-address=0x9DB0 /tmp/smac_itcm.bin
    $OBJDUMP -D -b binary -m armv7 -M force-thumb --start-address=0x9310 --stop-address=0x9330 /tmp/smac_itcm.bin

    # 4) rizin fallbacks (same slices)
    rizin -q -b 16 -a arm -m 0x40000 -c 'e io.va=true; s 0xd3ae0; pd 130' $FW     # per-link init
    rizin -q -b 16 -a arm -c 'e io.va=true; s 0x4da0; pd 150' /tmp/smac_itcm.bin    # FUN_4DA0

Machine-readable verdicts: next/verification/verdicts-C1.json.

---

## 9. Limits

* Static only, no runtime value was claimed; every runtime statement above is marked [I] or needs a device
  read. The [V] network has no runtime component.
* "No writer" censuses are exact-32-bit-word searches plus displacement-based store sweeps over both images
  (CPU0 and SMAC ITCM); a writer through a fully computed pointer that never names the per-link/DTCM
  constants cannot be excluded at the single-instruction level (same caveat C1 states). For +0x115 this is
  mitigated by the fact that the per-link entry is reachable in CPU0 only through the 0x416480 literal
  (4 sites, all inspected) and in SMAC only through the 8 [ctx,#0x980] loads (all window-checked).
* "Only per-subtype drop" is graded [V] within the decoded 0x914CC->0x8F77C chain, not as a whole-image
  absence proof.
* +0x6D8 initialization: of the direct accesses, none stores a fresh pointer (loads at 0x53050/0xD4782,
  load+clear at 0x4E5F4/0x4E608, counter increments on other objects); computed-base initialization was not
  excluded. This does not affect claim 4 because 0x5308A/0xD478A write at offset 0, not +0x115.
* 0xC4C0A reads u16 at [obj+0x698] and +0x69A; that object is not the band-dev type (where +0x698 holds the
  &entry+0x115 pointer), so C1's "never loaded by CPU0" remains defensible but is a dataflow inference
  rather than a literal-base proof.
* The +0x501 decode is C1-absent; it re-derives the same object/bit as the parallel Track B2 lane (this
  verifier did not read B2's code and used only the pinned image; the A2 0x02C2 capture claim is cited as
  [V*] from that lane, not re-derived here).

---

## LEAD RECONCILIATION (2026-12-02, after V-B2)

Two verifiers disagreed on the H2D config-table key/worker pairing and on the auth-block probe
base. The Lead re-derived both from the pinned image; **V-B2's version is correct and this
report's claim-5 pairing and probe base are corrected here**:

1. **Table layout.** The g0-id1 key table at CA `0x10C23C` is an array of **8-byte entries at
   CA `0x10C23C + i*8`**, each `{u32 key; u32 handler|1}` (key first). Known-entry check:
   `0x0069 -> 0x839B5`, `0x0127 -> 0x84DA5`, `0x0000 -> 0x840B5`, `0x0065 -> 0x46395`.
   The two disputed entries: index 211 = **key `0x0FDC` -> handler `0x84A45`** (the
   `chip+0x501` bit1 auth-gate worker `0x84A44`), index 212 = **key `0x02C2` -> handler
   `0x427D1`** (the 802.11k switch worker `0x427D0`, VAP `+0x59` bit0). Reading at
   `CA 0x10C8D8` is a **midpoint between the two entries** (0x10C8D8 - 0x10C23C = 1692, not a
   multiple of 8), which is why this report paired `0x02C2` with `0x84A44`; that pairing is
   wrong. V-B2's pairing stands.
2. **Auth-block probe base.** At the call site `0x91942` the first argument is `r9`, and
   `0x91500: ldr.w r9,[fp,#0x4B8]` where `fp` is the VAP argument - the create worker stores the
   **band object** at `[vap+0x4B8]` (`CA 0x15CA08`). The block's `fp` is that argument, so the
   snapshot is `bandobj+0x1AC4 = CA 0x15E4CC` = **host phys `0x408164CC`** (u32 ts), `0x408164D0`
   (u16 seq), `0x408164D2` (SA[6]), `0x408164D8` (u16 dur) - not the `0x4082E6B4` series in this
   report (that used the per-link `0x174BF0` base + 0x1AC4, out of that struct).
3. **Consequence for the frontier.** The corrected reading matches V-B2's: the `0x8F77C` block is
   a pass-through additive filter (duplicate within 5000 ms / per-user rate drop only; a short
   auth bypasses it), so it cannot consume a first auth delivered nowhere else - the SPLIT/MAC
   admission remains the leading hypothesis. The single best next experiment stays this report's
   read-only differential pass, with the corrected probe addresses above.

All other V-C1 verdicts (info[+6] core, SMAC path, exact-value census, prior-claim corrections,
CPU0 producer) stand and are incorporated in the lane REPORT §272.
