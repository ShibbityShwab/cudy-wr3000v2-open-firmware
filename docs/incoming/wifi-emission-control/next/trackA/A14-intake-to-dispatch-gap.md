# A14 - the intake-to-dispatch gap: what decides that a received mgmt frame reaches FUN_914CC, and why the unicast 30-B auth misses it on most boots

> **AUDIT CORRECTION (2026-12-03):** the Phase-5 conclusion "the RX log filter is OFF / store unavailable" used the wrong address (`0x407C4120`). The correct filter-enable byte is `0x407C40F0` and it reads `0x01` (enabled); the store was read only post-hoc and an in-window poll during the auth burst was never tried. The log-store witness may still exist (see lane REPORT section 283).

STATUS: host-only Phase-5 decode, 2026-12-03. Lane wifi-emission-control, TrackA. HOST-ONLY: no
router/SSH/bench/fire contact; no device read or write.

**BENCH UPDATE 2026-12-03 (appended as section 11): R2 is REFUTED** - a live read on a no-entry
boot gave `rx_attrib` authgate = 0x02 while lastauth stayed ZERO. The local-report counter
accounting is confirmed correct end-to-end, but item[20]/[21] = 0 does **not** exclude R1 (five
report conditions); the W1-W4 witness statement and the remaining probe additions are in section 11.

Scope: decode the path from the MAC RX
completion (the producer the P8 probe reads) to the host-route dispatch FUN_914CC -> FUN_8F77C, name
every gate with its exact predicate and the rxinfo field it tests, separate frame-content predicates
from runtime/boot-state predicates, enumerate every branch that can take the client's 30-B FC 0xB0
auth away from the dispatch, reconcile that with the rounds 259-274 bench record, and design the
decisive read-only probe / instrument.

Inputs: the pinned image /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
(928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b, re-verified this
session; CA = file offset + 0x40000), the Ghidra 12.2 whole-image dump (/tmp/ghfw/dump.c, generated
from the same sha256), the committed lane records (cited per claim), and the local wave evidence of
rounds 259-274 (build/linux-kbuild/waves/round*-*, read-only, not re-fired).

Grades: [V] verified by my own forced-Thumb objdump / decompile of the pinned image this session;
[V*] committed lane/bench datum cited, not re-assumed; [I] inference; [U] needs a device read.

Nothing outside opensource/docs/incoming/wifi-emission-control/next/trackA/ (this file) and /tmp was
written. REPORT / EVIDENCE-INDEX / STATUS / ledger are untouched; the Lead integrates.

---

## 0. TL;DR - the answer, before the evidence

> The intake chain is: MAC RX completion -> SMAC producer 0xB53A4 (g2/id3 post) -> g2/id3 consumer
> 0xBBC9C -> per-descriptor decoder 0xBA1C8 -> CRX builder FUN_B9780 (0xB9780) -> host-route dispatch
> FUN_914CC (two call sites: 0xBA092 ordinary / 0xB9F92 mgmt fan-out) -> FUN_8F77C. The bench
> counters that move on no-entry boots (+0xCC0 producer / +0xCC1 decoder, 17-23) prove the frame
> reaches the decoder, i.e. the first three stages, on every boot; they say nothing about anything
> after the decoder's 0xBA48A bl 0xB9780.
>
> Inside FUN_B9780 the frame must pass, in order: chip resolve (0xB97AE), RX-context publish
> u32[chip+0x1A00]!=0 (0xB97EE), the forward-flag/class pre-read (0xB980E-0xB9832), Gclass (0xB9864:
> class nibble {0,3} -> log 0xA6A drop-all), the 48-byte normalization + route/length
> (0xB98F8-0xB9A56), G4 (0xB9A84), the S4/G6 window family (0xB9A8E-0xB9B98) and S5 window record
> lookup (0xB9B9E), class-object resolve (0xB9B7A -> 0x961AE), the probe-report bypass
> (0xB9C12-0xB9CE8, FC 0x40 only), Gmgmt#1 (0xB9CFE: class nibble must be exactly 1, else log 0x984),
> the SPLIT (0xB9D16: rxinfo[0x15]&0xC == 8 -> the firmware-local g1 id0x14/0x15 report path, never
> the dispatcher; else -> host route), and on the host route the fan-out list u8[chip+0x12]/u8[chip+i]
> (empty -> log 0x84E; per-class resolve -> log 0x85C), then FUN_914CC (which itself early-returns on
> band==0||class==0, log 0x7D7).
>
> The decisive deduction from the bench record: g1 id13 has exactly one build site (0xBA150/0xBA17A)
> and it is reached only via the two FUN_914CC call sites - so every g1 id13 the driver counts on a
> no-entry boot (round274: id13_events=7, delivered=6, 410-413 B; round270/273 similar) proves that
> Gclass, Gmgmt#1, the SPLIT!=8 branch and the fan-out all pass on those boots for those frames, and
> that the host list/post path is alive. Therefore the boot-constant candidates Gclass and Gmgmt#1
> are refuted as the auth-specific no-entry mechanism (they would silence those delivered frames
> too), and so are "empty fan-out list" and "class band==0".
>
> What is left is exactly what is frame-specific or boot-state-specific: (i) the SPLIT route nibble
> rxinfo[0x15]&0xC (a MAC-stamped descriptor word, raw u16[slotbase+0x2A]; ==8 sends the frame to the
> local g1 id0x14/0x15 report path, so the dispatcher/0x8F77C is never entered); (ii) the auth-block
> entry-witness gate chip+0x501 bit1 (inside FUN_8F77C: if 0 the function is entered but the snapshot
> write is skipped - A8 round261 proved exactly the no-entry signature with this bit cleared);
> (iii) the residual frame-specific pre-class gates (G4/S4/S5/Gsel) whose inputs are MAC descriptor
> fields.
>
> The single biggest hole in the bench record: rounds 269-274 (the six no-entry boots) never captured
> chip+0x501 - in the whole 259-274 series the only saved capture with an authgate line is round268
> (an entry boot, value 0x02), and round270's rx-attrib capture is a single lastauth line - and no
> boot ever read the g1 id0x14 (20) / id0x15 (21) accepted-post counters that would prove the
> local-report route. Both are already-built
> read-only probe surfaces. The decisive next bench read is named in section 5; the decisive next
> technique (if the read is inconclusive) is a PD9/PD11-style per-gate counter cave (section 6).
>
> Ranked no-entry mechanisms (section 4): R1 SPLIT route==8 local report (fits all four bench
> conditions without any class/boot contradiction; discriminant = g1 item[20]/[21] delta + the D2
> reject log 0x6FC); R2 auth-block witness gate chip+0x501 bit1==0 (fits (a),(b),(c),(d) and is
> proven by A8 round261; discriminant = the existing authgate line, never captured on a no-entry
> boot); R3 per-frame S4/S5/G4/Gsel reject (no counter, needs the cave/log store); everything else is
> refuted or low-prior.

---

## 1. Q1 - the intake path, per instruction (CA / instruction / meaning / grade)

### 1.1 The stage map (who calls whom, and where the bench counters live)

| stage | CA | what it is | bench witness | grade |
| --- | ---: | --- | --- | --- |
| 0 MAC RX completion | - | the MAC hands a received descriptor to the CPU0 RX machinery (the P8 producer's input) | - | [V*] prior lanes |
| 1 SMAC producer | 0xB53A4 (g2/id3 post; group/id at 0xB5462-0xB5470, dest nibble = u8[band] 0xB5472-0xB5476, post 0x102760 0xB5492, post-fail band+0xCCE++ 0xB5442) | builds the g2/id3 "frame chain" message per PPDU | band0+0xCC0 moves (producer entries) | [V*] rxdisp2 T1 |
| 2 g2/id3 consumer | 0xBBC9C (handler table g2 id3 = 0xBBC9D; band=hdr[0x14] 0xBBCB8, chip=0xA4FC8 0xBBCC0, splice hdr[0xC] chain 0xBBCCE-0xBBCF0, call decoder at 0xBBD0C, 0x8B2D re-arm 0xBBD40) | per-band descriptor-callback executor | - | [V*] + [V] call site |
| 3 per-descriptor decoder | 0xBA1C8; band+0xCC1++ at 0xBA240-0xBA248; 0xB2C5C forward prep (fail band+0xCCC++); g2/id2 report alloc (fail band+0xCCD++); calls the builder at 0xBA48A, frees the wrapper at 0x102820 | per-descriptor frame forward into the CRX builder | band0+0xCC1 moves 17-23 on no-entry boots; +0xCC5/+0xCCC/+0xCCD/+0xCCE stay 0 | [V] (objdump 0xBA48A) + [V*] bench |
| 4 CRX builder gates | FUN_B9780 0xB9780-0xBA1C7 | the whole class/route decision (1.2) | no counter on any of its drops (only the log store, section 3.3/6.1) | [V] |
| 5 host-route dispatch | FUN_914CC 0x914CC, two call sites only: 0xB9F92 (mgmt fan-out, per class; clone for non-last) and 0xBA092 (ordinary route) | resolves class/band, calls FUN_8F77C, appends on flag==1 | none | [V] |
| 6 the auth block | FUN_8F77C 0x8F77C; entry-witness snapshot write at 0x8F90E-0x8F954 into band+0x1AC4.. (ts/seq/SA/algo) | band0 lastauth ts/seq/SA = the entry witness | [V] code; [V*] bench |
| 7 host report | g1/id13 header build 0xBA144-0xBA17A (id 13 at 0xBA150; only build site in the image), post 0x102760 | g1 item[13].stats (CA 0x179290 / phys 0x40831290) and the driver's id13 census | [V] uniqueness census |

Decoder -> builder call, verified (objdump 0xBA470-0xBA4A0):

    ba470: 9b04       ldr    r3, [sp, #16]
    ba472: 70c2       strb   r2, [r0, #3]
    ba474: 7743       strb   r3, [r0, #29]
    ba47c: 6183       str    r3, [r0, #24]
    ba484: 60c7       str    r7, [r0, #12]
    ba486: 83c3       strh   r3, [r0, #30]
    ba488: 980a       ldr    r0, [sp, #40]     ; 0x28  <- the wrapper message
    ba48a: f7ff f979  bl     0xb9780           ; THE CALL INTO THE CRX BUILDER
    ba48e: 4602       mov    r2, r0
    ba490: b120       cbz    r0, 0xba49c       ; 0 -> drop/no log; otherwise log 0x761
    ba49c: 980a       ldr    r0, [sp, #40]
    ba49e: f048 ...   bl     0x102820          ; free the wrapper

Consumer -> decoder call, verified (objdump 0xBBCF6-0xBBD14):

    bbcf6: b130       cbz    r0, 0xbbd06
    bbcf8: f640 1155  movw   r1, #2389   ; 0x955  (TLSF alloc fail)
    bbd06: 4620       mov    r0, r4      ; chip
    bbd08: 466a       mov    r2, sp      ; frame-list head
    bbd0a: 4629       mov    r1, r5      ; per-PPDU record
    bbd0c: f7fe fa5c  bl     0xba1c8     ; THE DECODER
    bbd10: f648 332d  movw   r3, #35629  ; 0x8b2d
    bbd14: 4298       cmp    r0, r3
    bbd16: 4604       mov    r4, r0
    bbd18: d115       bne.n  0xbbd46

So the chain is a straight line - there is no alternate producer of the frame into the builder. The
frame-path intake is single-threaded: one decoder call per received PPDU chain, one builder call per
chain, and the builder loops the chain's frames itself.

### 1.2 FUN_B9780 gate by gate (the heart of Q1)

Frame/field names: slotbase = 0x409EA(msg); rxinfo = 0x40CBA(msg) = slotbase+0xC; FCptr =
0x40CCE(msg) = slotbase+0x3C. The raw RX descriptor occupies slotbase+0x1C..0x3B and is normalized
into the 48-byte rxinfo block; the SPLIT's rxinfo[0x15] is the normalized copy of the raw
u16[slotbase+0x2A] (read at 0xB9A04, stored at 0xB9A26, copied by the memcpy at 0xB9A56).

| # | CA | instruction (objdump) | predicate | tests | on failure |
| --- | ---: | --- | --- | --- | --- |
| G0 | 0xB9786 | cbnz r0, 0xB979C | arg != NULL | - | log 0xA89, return 100 |
| G2 | 0xB97AE | bl 0xA4FC8 | chip = A4FC8(u8[banddesc[0]],u8[banddesc[1]]) != 0; banddesc = u32[slotbase+0x14]; requires u8[banddesc[0]]==0, u8[banddesc[1]]<=1 | frame band descriptor | log 0xA94, return 100 (0xB97B6 -> 0xB978C; the caller treats nonzero as error: log 0x761) |
| G1 | 0xB97EE | add.w r3,r6,#0x1A00 / ldr r8,[r3] / cmp.w r8,#0 | RX context published: u32[chip+0x1A00] != 0 | chip runtime state (set by the RX-ctx installer 0x48A68 at host AP-start) | log 0xA4E, return 0x8B2D |
| Gsel | 0xB980E-0xB9832 | ldr r5,[sl,#12] ; ldr r4,[r5,#-4] ; bl 0x40cce ; ldrb r7,[r0,#-0x1f] ; ldrb r4,[r0,#-0x1d] ; ubfx r7,r7,#6,#1 ; lsrs r4,r4,#4 | forward flag = raw u8[slotbase+0x1D] bit6; class = raw u8[slotbase+0x1F]>>4 | raw MAC descriptor bytes | fwd set: prep via 0xB2CF4, fail -> log 0xA5D, 0x8B2D; fwd clear: append the frame to the per-frame list (0x102662) |
| Gclass | 0xB9864-0xB9868 | cmp r4,#3 / beq 0xB989A ; cbz r4,0xB989A | class nibble not in {0,3} | raw u8[slotbase+0x1F]>>4 (same field as Gmgmt#1 after normalization) | log 0xA6A, free the whole list (0xC510A), return 0x8B2D - drops every frame of the descriptor, no counter |
| G3 | 0xB98F8-0xB9A56 | 40+ loads from FCptr-0x20..-0x05, then bl 0xC1E44(rxinfo,0x30,sp+0x30,0x30) | the 48-byte normalize + route/length arithmetic | raw descriptor -> rxinfo | log 0x5AC if memcpy fails; route 4/0xC adds log 0x599/0x5A2 |
| G4 | 0xB9A84-0xB9A8C | ldrb r2,[r5,#2] / ldrh r3,[r5,#0x11] / cmp r2,r3 / bhi 0xB9AE0 | rxinfo[2] <= rxinfo[0x11] (MAC header length <= frame length) | rxinfo[2] u8, rxinfo[0x11] u16 | log 0x9A4 (+ frame byte dump 0x9AF), drop that frame (0x8B2D), free it and continue the frame loop (0xB9B04 -> 0xB98C8) |
| G5 | 0xB9A8E-0xB9A98 | ldrb.w r3,[r6,#0x5e] / cmp r3,#0 | chip+0x5E selects the S4 window family | chip runtime/config state | picks G6 family |
| G6/S4 | 0xB9A9A-0xB9B98 | ldrb r8,[r5,#4] (rxinfo[4]); sub.w r3,r8,#0x1c; cmp r3,#0xe2; bhi 0xB9B6C; family B: sub #0x4d/cmp #0xb1, sub #0x4c/cmp #0xb2, sub #0x40/cmp #0x0b | accepted rxinfo[4]: family A (chip+0x5E==0) = [0,0x1B] else default; family B = [0,0x1B] U [0x40,0x4B] else default | rxinfo[4] u8 (raw descriptor byte +0x2E) | log 0x9F5 / 0x9EE / 0x3B7+0x9FF, drop |
| S5 | 0xB9B9E-0xB9BC6 | movs r3,#0 / str r3,[sp,#0x30] / ldr r0,[r6,#0x1A00] (rxctx) / bl 0xF4B58(rxctx, rxinfo[4], &rec); rec!=0 -> ldrb r9,[rec,#5] = class index else class=0x12; bl 0x961AE(class) | rxctx window record lookup; rec==0 -> log 0x36F drop; class_obj==0 -> log 0x384 drop | rxinfo[4] into rxctx table; class index | logs 0x36F / 0x384, drop |
| H-mod | 0xB9BDA | ldrb r3,[r0,#0] / strb r3,[r5,#6] | rxinfo[6] := class_obj[0] (the dispatched class index) | class object | - |
| J-link | 0xB9BEA-0xB9C16 | ldr r5,[r9,#0xE20] (band+0xE20) ; cbz ; ldrb r3,[r5,#0x70] | per-link object present; probe gate | band/VAP runtime object | log 0x1AC/0xA28/0x1B3, drop |
| J-probe | 0xB9C18-0xB9CE8 | bl 0x40cce ; ldrb r2,[r0,#0] ; and #0xfc ; cmp #0x40 | FC 0x40 only: builds and posts the probe report message (hdr[3]=0x12, hdr[6]=0x27) - a different host message, not g1 id13, and it does not dispatch | FC byte, u8[link+0x70] | (falls through) |
| Gmgmt#1 | 0xB9CFE-0xB9D06 | ldrb r2,[r5,#8] / and.w r3,r2,#0xf0 / cmp r3,#0x10 / beq 0xB9D16 | the normalized class nibble (rxinfo[8]>>4) must equal 1 | rxinfo[8] bits 7:4 = raw u8[slotbase+0x1F]>>4 preserved by 0xB99CC | log 0x984, free node, return 0x8B2D, no counter |
| SPLIT | 0xB9D16-0xB9D20 | ldrh.w r3,[r5,#0x15] / and.w r3,r3,#0xc / cmp r3,#8 / bne.w 0xB9EAA | route nibble rxinfo[0x15]&0xC == 8 -> firmware-local report path (fall-through 0xB9D24); != 8 -> host route (0xB9EAA) | rxinfo[0x15] = normalized raw u16[slotbase+0x2A] bits 2-3 (MAC-written RX descriptor word) | local path: Gmgmt#2 log 0x6ED, D2 log 0x6FC, then a g1 id0x14/0x15 report or drop |
| LOCAL | 0xB9D24-0xB9E9C | ldrb r2,[r0,#8] / and #0xf0 / cmp #0x10 (0xB9D3C); ldrh r2,[r0,#0x15] / and #0x70 / cmp #0x40 (0xB9D4E); bl 0xBD738(...,7) (0xB9E5A) / bl 0xBD738(...,6) (0xB9E7E) | D2 field rxinfo[0x15]&0x70==0x40; then report | rxinfo[0x15] bits 4-6 | posts g1 id0x14 (20) / id0x15 (21) address/type reports; the node is freed - never the dispatcher |
| H-mod18 | 0xB9EAA-0xB9EB0 | ldrb r1,[r5,#6] / cmp r1,#0x12 / bne.w 0xBA07E | rxinfo[6]==0x12 -> mgmt fan-out, else ordinary route | rxinfo[6] (class index) | - |
| F-list | 0xB9EB4-0xB9EDC | bl 0x581C8 ; ldrb r3,[r6,#0x12] ; cbnz r3,0xB9EE2 | fan-out list count u8[chip+0x12] != 0 (list bytes u8[chip+0..count-1]) | chip runtime list (the band-VAP list at 0x15CA08/+0x12) | log 0x84E, free, no dispatch |
| F-loop | 0xB9EE2-0xB9F92 | per i: ldrb r1,[r6,r8] / bl 0xFE578(0,class) (fail log 0x85C); probe-only filters (FC 0x40 only: class[4]==2 && class[0x10]!=rxinfo[7] -> skip; class[0xE]==0 -> skip; class[4]==1 && (class[0x534]==0 || chip+0x51C!=1 || chip+0x4F2 bit4 clear) -> skip); last -> strb class_obj[0],rxinfo[6] + bl 0x914CC(frame,class_obj,host_list) (0xB9F92); non-last -> clone (0xBEE68) + copy 0x30+MPDU + call | per-class resolve + dispatch | - | clone alloc fail log 0x86E; dispatch fail log 0x882 |
| H-ord | 0xBA07E-0xBA092 | bl 0xFE578(0,rxinfo[6]) ; cbnz r0,0xBA08E ; bl 0x914CC(frame,class,host_list) | ordinary-route class resolve + dispatch | rxinfo[6] | log 0x8A5 / 0x822, no dispatch |
| D-early | inside 0x914CC (A12 section 3) | band = u32[class_obj+0x4B8]; class = 0x961AE(u8[class_obj]); if band==0 or class==0 | dispatch precondition | class-object runtime fields | log 0x7D7, return 100 - before FUN_8F77C |
| W-gate | inside FUN_8F77C 0x8F7FE-0x8F806 | ldrb.w r3,[r3,#0x501] / lsls r2,r3,#30 / bpl.n 0x8f82e | chip+0x501 bit1: 1 -> auth block runs (snapshot write), 0 -> general path (no witness) | chip runtime bit (boot init sets 1; H2D config-event worker 0x84A44 RMWs it; see 3.4) | no snapshot write; frame continues on the general path |
| POST | 0xBA0A0-0xBA186 | tail: pop host list; ldrb r0,[r0,#6] -> bl 0xBC524; G8 cmp #0x680 -> band+0xCC5++; G7 dest==0 -> log 0x49F; build id13 (0xBA150) + MPDU copy 0x4BDCE + bl 0x102760 (0xBA17A) | - | - | logs 0x48C/0x497/0x49F/0x4B3 |

### 1.3 Frame-content vs runtime/boot-state predicates (the Q1 answer)

| predicate | input | kind | per-boot mutable? |
| --- | --- | --- | --- |
| G1 u32[chip+0x1A00]!=0 | RX context publish (installer 0x48A68) | runtime, host-set at AP start | yes (a host message / its delivery) |
| Gsel forward flag / class | raw MAC descriptor +0x1D bit6, +0x1F>>4 | MAC-stamped | only if the MAC stamps per boot |
| Gclass class nibble | same class nibble | MAC-stamped (same field as Gmgmt#1) | - |
| G4 header-len<=len | rxinfo[2], rxinfo[0x11] | frame content | no |
| G5 chip+0x5E | chip object | runtime/config | possible |
| G6 rxinfo[4] window | raw descriptor +0x2E | MAC-stamped / RX-ring derived | possible |
| S5 rxctx window record | rxctx table (built at init) | runtime | possible |
| J-link band+0xE20 / link+0x70 | band/VAP objects | runtime, host-config | possible |
| J-probe FC==0x40 | MPDU FC byte | frame content | no |
| Gmgmt#1 class==1 | normalized class nibble | MAC-stamped (boot-constant per RX template) | only if the template/MAC config differs per boot |
| SPLIT route==8 | rxinfo[0x15]=raw u16[slotbase+0x2A] bits 2-3 | MAC-stamped descriptor route | yes, if the MAC classification/attribution differs per boot |
| F-list count | chip+0x12 | runtime, host-config (VAP create/bind) | possible |
| F-loop per-class filters | class objects (chip+0x51C, +0x4F2, class+0x534) - probe frames only | runtime | possible |
| D-early band/class | class_obj+0x4B8, class_obj[0] | runtime (VAP bind) | possible |
| W-gate chip+0x501 bit1 | chip byte, boot init + H2D RMW | runtime, host-settable | yes |
| everything after POST | hcc/D2H | runtime | (A12 scope) |

The only predicate that is a routing decision (as opposed to a failure test) is the SPLIT. Gclass and
Gmgmt#1 are drops; G1/G4/G5/G6/S5/J-link/F-list/D-early are failure tests; the W-gate is a witness
gate inside the destination function. That distinction is what makes the SPLIT the prime intake
suspect for "the frame is received but the 0x8F77C block never sees it".

### 1.4 What the bench counters actually prove (stage bounds)

* band0 +0xCC0 (producer) and +0xCC1 (per-descriptor decoder) move 17-23 on every boot (rounds
  259/261/262/263/268/269-274) -> stage 3 is reached; the frame is a real MAC-delivered frame, not a
  MAC drop. [V*]
* +0xCC5/+0xCCC/+0xCCD/+0xCCE stay 0 on those boots -> the decoder's forward-prep, the g2/id2 report
  alloc and the producer's post did not fail -> the builder call at 0xBA48A is reached. [V*]
* No counter exists anywhere between 0xBA48A and the g1 id13 build - Gclass, G4, S4, S5, Gmgmt#1, the
  SPLIT, the fan-out and the dispatcher are all log-only or silent. This is the structural reason the
  six no-entry boots could not be attributed by counters.

---

## 2. Q2 - every branch that can take the received 30-B FC 0xB0 auth away from the 0x8F77C dispatch

The frame is unicast (addr1 = 02:00:68:69:35:01), FC byte0 = 0xB0, len = 0x1E (30 B).

| id | branch | CA | requires | consistent with (a) lastauth 0, (b) intake counters move, (c) probes delivered, (d) auth on air? |
| --- | --- | ---: | --- | --- |
| A | Gclass drop (class nibble 0/3 -> log 0xA6A) | 0xB9864 | the boot-constant class stamp is 0 or 3 | (a)(b) yes; (c) NO - it drops every frame of the descriptor, so no g1 id13 at all; contradicted by the delivered id13 frames on the same boots |
| B | Gsel forward-prep fail (log 0xA5D) | 0xB983E | fwd flag set and 0xB2CF4 fails | possible but frame-class independent; no evidence |
| C | G4 header-len > frame-len (log 0x9A4) | 0xB9A84 | malformed descriptor | no for a well-formed 30-B auth (24 <= 30) - refuted |
| D | S4 window reject (log 0x9F5/0x9EE/0x3B7/0x9FF) | 0xB9A9A-0xB9B98 | rxinfo[4] in a rejected range (family A: 0x1C-0xFE; family B: 0x4C-0xFE) | possible only if the auth's window index differs from delivered frames'; no counter |
| E | S5 window-record miss (log 0x36F) | 0xB9B9E | rxinfo[4] accepted but the rxctx record is NULL | possible; runtime table; no counter |
| F | class-object resolve NULL (log 0x384) | 0xB9B7A | 0x961AE(class) == 0 | contradicted: the class table is fully populated and identical on entry/no-entry boots [V*] |
| G | probe-report bypass | 0xB9C12 | FC 0x40 | not the auth (FC 0xB0 skips it) |
| H | Gmgmt#1 class != 1 (log 0x984) | 0xB9CFE | boot-constant class stamp != 1 | (a)(b) yes; (c) NO - same argument as A; the delivered id13 frames prove the live stamp is 1 |
| I | SPLIT route==8 -> local report path | 0xB9D16-0xB9D20 | the MAC stamps raw u16[slotbase+0x2A] bits2-3 = 8 for this frame | (a)(b)(c)(d) ALL YES - the auth is a unicast mgmt frame to the AP, broadcast probe/beacon frames get a different MAC route; the dispatcher is never entered, the local path reports (g1 id20/21) or logs 0x6FC, the intake counters still move, probes still deliver |
| J | fan-out list empty (log 0x84E) | 0xB9EBA-0xB9ED0 | u8[chip+0x12] == 0 | (c) NO - probes/beacons use the same fan-out; zero count silences everything |
| K | ordinary-route class resolve NULL (log 0x8A5) | 0xBA07E | 0xFE578(0,rxinfo[6]) == 0 | same as F - refuted by the populated class table; note this is only taken when rxinfo[6]!=0x12 |
| L | FUN_914CC early return (log 0x7D7) | inside 0x914CC | u32[class_obj+0x4B8] == 0 or 0x961AE(u8[class_obj]) == 0 | contradicted: class00 band = 0x15CA08 on every recent boot (round268 and rounds 269-274 all print band=0x0015ca08) [V*] |
| M | auth-block witness gate off (inside 0x8F77C) | 0x8F7FE-0x8F806 | chip+0x501 bit1 == 0 | (a)(b)(c)(d) ALL YES and this is the A8 round261 proven signature (bit cleared -> lastauth ZERO, id13_events=4, auth30=0) - but **REFUTED as the no-entry mechanism 2026-12-03**: a live no-entry boot read chip+0x501 = 0x02 (section 11.1). Kept only as the deliberate A8 round261 variant |
| N | the forward-flag clears inside FUN_8F77C before the append | 0x8F996/0x8FA18/0x8FEF8/0x8FB1C/0x91246 | duplicate/rate/attack exits or the A9 tail gate | A9/A12 territory (post-dispatch); A11 falsified the tail gate for round268; the A8 authuser probe excluded the attack/rate exits (user record byte-identical); the dup exit needs retransmits only |

Q2 answer: the only branches that are consistent with all four bench facts and that route/drop this
frame rather than the whole boot's frames are I (SPLIT==8 local report) and M (auth-block witness gate
bit == 0); D/E/B are possible but low-prior and frame-specific; A/H/F/J/K/L are refuted by the same
boots' delivered id13 frames or by the live class table; G is not applicable; N is post-dispatch
(already decoded as A9/A12 and, for round268, exonerated).

---

## 3. Q3 - per-boot state hypotheses, reconciled with the bench record

Bench record used (all [V*], local waves, no new fire):

* Entry boots 259/262/268: lastauth snapshot = client SA (round268: ts=0x00cfad40, seq=1,
  sa=[client-mac-redacted]); round268 authgate=0x02; class00 type=2 state=1 bmp=0x3c15 band=0x15CA08;
  cc0/cc1=17/17; id13_events=1 (one 410-B frame), auth30=0.
* No-entry boots 264-267, 269-274: lastauth ZERO; class00 identical (type=2 state=1 bmp=0x3c15
  band=0x15CA08) on all of 264-274; cc0/cc1=17..23; probes/beacons delivered (round274:
  id13_events=7 delivered=6 b160_511=6); round274 class words: 0x403B82C4=0x7298, 0x403B82CC=0x4f2e,
  0x403B82D0=0x00000524, 0x403B82B0=0x00007187; chip+0x501 was NOT captured on any of the six
  no-entry boots (only round268, an entry boot, has the authgate line; round270's rx-attrib capture is
  the single lastauth line).
* A8 round261 (deliberate AUTHGATE=1, i.e. bit1 cleared): lastauth ZERO, id13_events=4 (4x action),
  auth30=0 - the exact no-entry signature produced on demand.

| H | hypothesis | status vs the data | needs a new instrument? |
| --- | --- | --- | --- |
| H1 | class-object state (A9's type==2 && state==0 tail gate) | REFUTED - A11 round268 read type=2/state=1 with the witness present; every no-entry boot's class table is identical | no |
| H2 | boot class / off-time / cycle type | REFUTED - 269-274 are six consecutive no-entry boots across classes A and C, including after ~8 h off; round268 (entry) was class C | no |
| H3 | class stamp (Gclass/Gmgmt#1) boot-constant | REFUTED for the auth-specific gap - delivered id13 frames on the same no-entry boots traverse the same two gates | no (unless the delivered frames' provenance changes; see uncertainty 9.2) |
| H4 | empty fan-out list / class band==0 / class resolve NULL | REFUTED - the same boots' g1 id13 frames pass the fan-out; class00 band=0x15CA08 on every read | no |
| H5 | RX-context publish (G1) | REFUTED for the builder-level intake - G1 is before Gclass; a zero rxctx would drop all frames at 0xA4E, and the g1 id13 frames exist | no |
| H6 | auth-block witness gate chip+0x501 bit1 == 0 on no-entry boots | NOT EXCLUDED, cheap and untested on no-entry boots. The bit has a boot-init default of 1 (0x48628-0x48646 sets bit0:=0, bit1:=1) and is host-RMW-able afterwards (worker 0x84A44 writes bit1 := body[0]&1); a boot where a start-sequence config event cleared it, or where the chip-init sweep did not complete, reads 0. A8 round261 proves bit=0 produces exactly the observed signature | no new instrument - the existing rx_attrib authgate line (u8 at CA 0x171329 / phys 0x40829329) was simply never captured on 269-274 |
| H7 | SPLIT route nibble == 8 (MAC-stamped unicast-mgmt route) | NOT EXCLUDED, best fits the auth-vs-probe asymmetry. The route word is MAC-written (no CPU writer in the RX path census; the normalization reads it at 0xB9A04 before overwriting it) and is a routing decision. The PD5B/PD8 lane ranked the split #1 on the same reasoning; the id20/21 catalogue that would decide it was never read (the PD5B readout "missed" it per FIRE-NOTE-PD8B) | no new instrument for the read - g1 item[20]/[21] stats are in the same group1 item array the poststate probe already dereferences; a boot-state explanation for the route stamp (why the same auth frame would read 0 on one boot and 8 on another) still needs the full rx_attrib pack (rxmode table/chain pairs) captured on both kinds of boot |
| H8 | pre-class frame-specific gate G4/S4/S5/Gsel | not excluded, low prior (a well-formed 30-B auth should pass G4; S4/S5 depend on the MAC window field) | yes - no counter and no stable log surface; needs the section 6 cave or a validated log store |
| H9 | wrong band object (snapshot written into band1) | low prior, cheaply checkable: the rx_attrib band1 lastauth row is already printed (informational) and reads zero on entry boots; it was never examined on a no-entry boot | no - one existing line |
| H10 | the append did not run although the block was entered (flag clear / duplicate) | A8 authuser probe excluded the user-record writes; the dup exit needs retransmits (~1 s apart vs the 4999-unit window); the A9/A12 census has no reachable clear for a first 0xB0 | no (A9/A12 territory; excluded for round268) |
| H11 | a run-time race in the RX-ctx publish / VAP bind (e.g. u32[chip+0x1A00] or class+0x4B8 not yet published when the auth arrives, later published) | not excluded for the timing variance; but both are publish-only-once-at-AP-start and the AP is up before the client auth burst | maybe (the same rx_attrib lines read them: rxctx@+0x1a00=0x00174bf0 was correct on round268) |

Q3 answer: the existing data supports a destination-side or witness-side mechanism, not a
class-object or boot-class mechanism. The two state variables that can differ per boot and that the
bench has never read are chip+0x501 bit1 (H6) and the MAC RX classification/route state (H7: the SPLIT
input plus, if H7 is about boot state, the rxmode table/chain pairs that the rx_attrib probe prints).
Either way, the next read is one boot, read-only, no patch.

### 3.4 The witness gate, decoded (why H6 is a real mechanism, not a guess)

Band0/1 auth-block entry witness (FUN_8F77C, objdump 0x8F7FE-0x8F958, abridged - full command in 7.1):

    8f7fe: 9b06       ldr    r3, [sp, #24]        ; chip
    8f800: f893 3501  ldrb.w r3, [r3, #1281]     ; chip+0x501
    8f804: 079a       lsls   r2, r3, #30
    8f806: d512       bpl.n  0x8f82e             ; bit1 == 0 -> SKIP the auth block (no witness)
    8f808: 4628       mov    r0, r5
    8f80a: f7b1 fa60  bl     0x40cce             ; FCptr
    8f80e: 4607       mov    r7, r0
    8f810: 4628       mov    r0, r5
    8f812: f7b1 fa52  bl     0x40cba             ; rxinfo
    8f816: 4682       mov    sl, r0
    8f818: f8b0 0013  ldrh.w r0, [r0, #19]       ; u16[rxinfo+0x13] = user id
    8f81c: f047 f8ff  bl     0xd6a1e             ; user lookup
    8f820: 4606       mov    r6, r0
    8f822: bb3f       cbnz   r7, 0x8f874
    8f824: ...        log 0x728 -> 0x8f82e
    8f874: 783b       ldrb   r3, [r7, #0]        ; MPDU FC byte0
    8f876: f003 03f0  and.w  r3, r3, #0xf0
    8f87a: 2bb0       cmp    r3, #0xb0           ; auth only
    8f87c: d1d7       bne.n  0x8f82e
    8f87e: f8ba 3011  ldrh.w r3, [sl, #17]       ; u16[rxinfo+0x11] = frame length
    8f882: 2b1d       cmp    r3, #29
    8f884: f240 8097  bls.w  0x8f9b6             ; len <= 0x1D -> no witness
    ...
    8f90e: f84b 0001  str.w  r0, [fp, r1]        ; band+0x1AC4 = now (ts)
    8f91a: f80b 1000  strb.w r1, [fp, r0]        ; band+0x1ACA..+0x1ACF = MPDU+0xA.. (SA)
    8f948: f82b 1002  strh.w r1, [fp, r2]        ; band+0x1AC8 = MPDU[26]<<8|MPDU[27] (seq)
    8f954: f82b 1003  strh.w r1, [fp, r3]        ; band+0x1AD0 = MPDU[24]|MPDU[25]<<8 (algo)
    8f95e: f241 3187  movw   r1, #4999    ; 0x1387 ; the dup window, AFTER the write

So the snapshot write is unconditional on block entry except for: chip+0x501 bit1, FC==0xB0,
len>0x1D, FCptr!=NULL. It is independent of the user record (the A8 authuser probe's byte-identical
user record does not mean the block was skipped - it means the attack/rate exits did not run).
Consequently "lastauth ZERO" has exactly two code-level meanings: (1) FUN_8F77C was not entered with
a 0xB0/len>29 frame, or (2) chip+0x501 bit1 was 0. The bench currently cannot distinguish them on a
no-entry boot because it never read the bit there.

The bit's writers, verified in the pinned image:

    ; boot init: chip+0x501 bit0 := 0, bit1 := 1   (0x48628-0x48646)
      48628: f895 3501  ldrb.w r3, [r5, #1281]
      4862c: f885 451d  strb.w r4, [r5, #1309]     ; chip+0x51D = r4 (0)
      48630: f364 0300  bfi    r3, r4, #0, #1      ; bit0 := 0
      48636: f043 0302  orr.w  r3, r3, #2
      48646: f885 3501  strb.w r3, [r5, #1281]     ; bit1 := 1  -> 0x02

    ; H2D config-event worker 0x84A44: chip+0x501 bit1 := body[0]&1  (host-settable)
      84a54: f7d3 fbb3  bl     0x581c8             ; chip = FUN_581C8(0)
      84a76: 782a       ldrb   r2, [r5, #0]        ; body[0]
      84a78: f890 3501  ldrb.w r3, [r0, #1281]     ; chip+0x501
      84a7c: f002 0201  and.w  r2, r2, #1
      84a80: f362 0341  bfi    r3, r2, #1, #1
      84a84: f880 3501  strb.w r3, [r0, #1281]

The key identity (FIRE-QUEUE Q5, verifier): the H2D key is 0x0FDC (hmac_config_set_auth_attack_en),
not 0x02C2 as the older B2 lane had it. The boot default is 0x02, so a no-entry boot with the bit at 0
requires either a host config event with body[0]&1==0 or a boot where the chip-init sweep did not
reach 0x48628-0x48646. Both are testable read-only.

---

## 4. Ranked no-entry mechanisms and the discriminating check for each

Rank by (fits all four bench conditions) x (no contradiction with the recorded boots) x (cost of the
deciding read). The first two need no new instrument, no patch, one boot.

### R1 - the SPLIT route nibble is 8 (firmware-local report route) for the auth on no-entry boots

Mechanism: the MAC stamps the received descriptor's route word (raw u16[slotbase+0x2A]); if bits 2-3
read 8 the builder takes 0xB9D24, posts a g1 id0x14 (20) / g1 id0x15 (21) address/type report
(0xBD738), frees the node, and never calls 0x914CC or 0x8F77C. If D2 (bits 4-6) != 0x40 the local path
instead logs 0x6FC and drops. Probes/beacons (broadcast, or a different MAC route class) keep the host
route -> delivered; the intake counters still move; the auth is on air; lastauth stays zero. Exactly
the observed signature.

Discriminating check (read-only, existing surfaces): the g1 item[20].stats / item[21].stats delta
across the auth burst. The group1 item array is 0x001191B8 (live; the poststate probe already reads
the pointer and the bounds), so item[20] = item_array + 20*16 + 8 = 0x119300 and item[21] =
item_array + 21*16 + 8 = 0x119310 (see 5.2 for the phys). A pre/post delta > 0 on a no-entry boot
means a frame took the local-report route. Attribute it to the auth by the on-air precondition
(subtype 0x0b) + the usual KEEPALIVE_MS=0/isolated stimulus. If item[20]/[21] do not move, R1 is only
excluded for the D2-accepted case; the D2-rejected case needs the log id 0x6FC (section 6) - or the
same read on a boot where the auth-entry witness is present for comparison.

Confidence: [I] mechanism (code [V]), rank 1 because it is the only routing branch and because the
PD5B/PD8 lane independently ranked it #1 (its own readout missed the id20/21 catalogue, so the test
has literally never been run).

### R2 - REFUTED 2026-12-03 by live bench: the auth-block witness gate chip+0x501 bit1 was 1 on a no-entry boot

**REFUTATION (2026-12-03, live read on the no-entry boot still up from the round274 fire, ~5 h
uptime): `rx_attrib` authgate = 0x02 (armed) while band0 lastauth stayed ZERO.** So the zero entry
witness is NOT a witness-gate artifact; with gate=0x02, FC 0xB0 and len=30>0x1D all satisfied (the
on-air precondition), a ZERO snapshot means the frame was **not dispatched to FUN_8F77C** on that
boot. R2 is kept below only as the deliberate A8 round261 variant (bit cleared -> the same
signature); it is not the no-entry mechanism. The ranking after the refutation: R1 conditional (only
if the local-report conditions exclude a report), R3 (pre-class drop) up, and W1 (never
decoded/received) now open - section 11.

Historical mechanism (for the record): the frame does reach FUN_8F77C (dispatch happens, the append
may or may not run), but the auth block is bypassed, so no snapshot -> the boot is scored "no
entry". A8 round261 produced this signature on demand; the bit is host-settable (worker 0x84A44,
key 0x0FDC) and boot-defaults to 1.

Discriminating check: the authgate chip+0x501 cpu 0x171329=0x%02x line of the existing rx_attrib probe
(u8 at CA 0x171329 / phys 0x40829329; the driver already defines HI5622_RX_ATTRIB_AUTHGATE_CPU
0x171328 and reads byte1). Never captured on 269-274. If a no-entry boot reads 0x00, R2 is confirmed
and the fix is host-side: force the bit (the AUTHGATE RMW instrument already writes this word; use it
to set bit1 rather than clear it) and re-run the same boot - the witness should appear on every boot,
which then unblocks the Phase-4 read. If every no-entry boot reads 0x02, R2 is dead and R1 is the lead.

Confidence: [I] mechanism (code [V], precedent [V*]).

### R3 - a frame-specific pre-class gate (G4/S4/S5/Gsel) rejects the auth

Mechanism: one of 0xB9A84 (log 0x9A4), 0xB9A9A-0xB9B98 (0x9F5/0x9EE/0x3B7/0x9FF) or 0xB9B9E (0x36F)
drops the auth on its descriptor fields while the 410-B frames pass. No counter anywhere.

Discriminating check: none read-only; needs the log store (section 6.1, correcting the ring CAs) or
the per-gate counter cave (section 6.2). Lowest prior (a well-formed auth should pass G4; the window
field is MAC-stamped) but cannot be excluded without one of those.

### R4 - the snapshot lands in band1 (wrong band object)

Mechanism: the class object that the fan-out/ordinary route selects carries a band pointer to
0x15E570 (band1); the witness writes band1+0x1AC4. Band0 stays zero. Cheap to exclude: the rx_attrib
band1 lastauth row is already printed ("informational"); read it on a no-entry boot. Class00's band is
0x15CA08 on all recent boots, and class04 (type 1, band 0x15E570) is probe-filtered on the fan-out
only for FC 0x40, not for auth, so the fan-out could in principle dispatch band1 for some list
content - but the list content per boot is unread (u8[0x15CA1A] = count; fw-admit T5-7 expects 1).

### Refuted / not the mechanism (do not spend a fire on these)

* class-object state (type==2 && state==0) - A11 falsified with the witness present; identical tables
  on no-entry boots.
* boot class, cycle type, off-time - round274.
* Gclass / Gmgmt#1 / empty fan-out / class band==0 / class resolve NULL - the same boots deliver g1
  id13 frames through all of them.
* the RX-context publish (G1) - it precedes Gclass; all-frames drop only.
* the A9 tail gate / append for round268 - A11/A12.

---

## 5. Q4 - the observable: what exists read-only, and the probe design

### 5.1 Is there a per-frame read-only stash of "this frame was classified host-route"?

No. The evidence:

* The builder's drops are log-only: Gclass 0xA6A, G4 0x9A4, S4 0x9F5/0x9EE/0x3B7/0x9FF, S5 0x36F,
  Gmgmt#1 0x984, Gmgmt#2 0x6ED, D2 0x6FC, fan-out 0x84E/0x85C, ordinary 0x8A5, early 0x7D7. None of
  them increments any counter (the only counter in the whole post path is band+0xCC5 for the G8
  length cap, which is after the dispatch).
* The received-frame node is freed by the builder (0xC510A / 0x1024E6 / 0x102820) and its bytes are
  reused - no persistent "last mgmt frame" record exists in the RX path (the only persistent
  per-frame records are the auth snapshot (auth frames only) and the g1 reports).
* The g1 report messages themselves carry the route/class/fc of the delivered frame in their header /
  payload (the driver's rx_parse line prints route=0x%04x class=%u fc=... for delivered frames), but
  that line is only produced for frames that were delivered and only with rx_parse=1/2.
* The firmware's log store: see 6.1 - the 25-byte log records do not go to the ring the earlier lanes
  assumed.

So the answer to Q4 is: no stable per-frame read-only stash exists; the closest thing is the pair of
firmware-side per-id accepted-post counters, which classify the outcome into host-route delivered (g1
id13), firmware-local reported (g1 id0x14/0x15) or neither (dropped pre-report), plus the auth-entry
witness for the dispatch.

### 5.2 The probe: extend the existing poststate attribute (one read, zero risk)

Same machinery and style as poststate/authclass (read-only; hi5622_fw_ram_read() on fixed CAs; every
indirect object bounds-checked before any dereference; aligned u32 reads only; fail-closed
windows_programmed guard; no writes/posts/locks; no /dev/mem; no new module parameter; rows that are
zero/out-of-range print SKIPPED and are never dereferenced). It adds only fixed-CA reads and two more
ids from the already-bounds-checked item array:

| row | CA (cpu) | phys | width | expected / meaning |
| --- | ---: | ---: | ---: | --- |
| g1id13_stats | [group1+4] + 13*16 + 8 = 0x119290 (live item_array 0x001191b8) | 0x407D1290 | u32 | host-route delivery count (already in poststate) |
| g1id20_stats | item_array + 20*16 + 8 = 0x119300 | 0x407D1300 | u32 | the split-8 local-report count (g1 id0x14) - NEW |
| g1id21_stats | item_array + 21*16 + 8 = 0x119310 | 0x407D1310 | u32 | the split-8 local-report count (g1 id0x15) - NEW |
| g1id3_stats | item_array + 3*16 + 8 = 0x1191F0 | 0x407D11F0 | u32 | liveness control (config_syn) |
| authgate | CA 0x171329 (byte1 of 0x171328) | 0x40829329 | u8 | 0x02 = auth block armed (boot default); 0x00 = witness suppressed - NEW in this rung (already exists in rx_attrib) |
| vaplist | u8 count CA 0x15CA1A (chip band0 +0x12) + list bytes CA 0x15CA08.. | 0x40814A1A.. | u8 | fan-out list count/content; expect count=1 [V*] and a class index; count 0 would log 0x84E |
| band1 lastauth | CA 0x15E570+0x1AC4/0x1AC8/0x1ACA (ts/seq/SA) | 0x4082... | u32/u16/6B | the wrong-band check (R4); the same offsets as band0 with base 0x15E570 |
| chip+0x51C, +0x4F2, class00 type/state/bmp/band | (already in authclass/poststate) | - | - | the per-boot config comparison |

Address note: item_array must be taken from the live group1 record ([group1+4]); on the bench it read
0x001191B8, so the item addresses above are 0x1191B8 + id*16 + 8 (phys = CA + 0x406B8000 + 0x40000000
= the same identity window the poststate probe already uses). The wifi-rx-class-gate lane's table
lists the same counter as CA 0x179290 / phys 0x40831290 (a +0x60000 view of the module-ctx pool
region). The two cannot both be the live counter: the poststate probe's g1id3 read moves with the
liveness counter at the 0x119xxx view, which is the view consistent with [group1+4]=0x001191B8. The
probe must compute from the live pointer and print the pointer it used; if the pointer is not
0x001191B8, do not use the 0x119xxx addresses - record the value and re-derive. This ambiguity is
pre-existing (not introduced here) and is called out in section 9.

Guard rails to state in the patch (copy the poststate comment block verbatim where possible):
* fail-closed on !ctx->windows_programmed (no device read at all);
* only fixed CAs except the item array (obtained from [group1+4] after the group base is verified
  0x171F54), each dereference guarded by 0x00100000 <= ptr <= 0x0217FD0 (the A11 bounds constants);
* id arithmetic bounded by max_id (40) before any item read; never compute past the array;
* one header + at most 10 lines, well inside PAGE_SIZE; no new parameter (keeps the 93-param pin);
* if the group/item base is not the expected value print SKIPPED and do not dereference.

### 5.3 The discriminating fire (read-only; the same Phase-4 line, one extra cat)

Stimulus: the standard stock-identity line (SET_MAC_TWICE=0 STOCK_SETMAC_ONCE=0 STOCK_PARITY=1
VAP_TWO_CYCLE=0 CLIENT=1 CLIENT_EARLY=1 KEEPALIVE_MS=0 D2H_KICK_S=2), on-air auth precondition
satisfied. Reads: cat .../rx_attrib and cat .../poststate before the client window and after it (the
readout is idle-safe; two reads give the delta). One fresh boot per row.

| snapshot (band0 lastauth) | g1id13 delta | g1id20/21 delta | authgate | verdict |
| --- | --- | --- | --- | --- |
| 0 | 0 | >0 | 0x02 | R1 CONFIRMED: the auth took the SPLIT==8 local report route; the dispatcher was never entered. Next: the MAC route stamp's boot-state (why this boot's unicast mgmt reads 8) - read the rxmode table/chain pairs from the same capture; the firmware side is closed |
| 0 | 0 | 0 | 0x00 | (dead row: R2 refuted 2026-12-03 - the gate read 0x02 on a no-entry boot; see 11.1/11.5) |
| 0 | 0 | 0 | 0x02 | R1-D2-rejected or R3 (pre-class gate): no read-only witness left. Go to 6.1 (log store) then 6.2 (counter cave) |
| 0 | >0 | 0 | any | anomaly: a host-route report was posted but the auth block did not run - check the g1 id13 frame's subtype on air (it was not the auth) and the gate bit |
| >0 | 0 | 0 | 0x02 | entry + no delivery: the A12 post-append decision (R1/R2/R3 of A12); read queue0/latch as designed |
| band1 lastauth >0 | any | any | any | R4: the witness went to band1; record and re-open the class/VAP band binding |

---

## 6. If the read-only set is inconclusive: the decisive next techniques

### 6.1 The log store - a correction, and why the earlier "log ring" plan would not have worked

The committed lanes (wifi-rx-post-class TABLES T4, wifi-fw-admit T5-11) plan to decode the gates from
the ring at CA 0x1181CE (cap 0x650, write offset CA 0x11881E, count CA 0x118820, record magic 0x17E,
id at +0xE). That ring is real but it does not receive the 25-byte gate records. Verified
(0x41B28-0x41C4E, 0x413AC-0x4141E, 0x41F90-0x41FF0):

    ; the log wrapper 0x41F90 builds a 0x19-byte record and calls the store
      41fca: 9901       ldr    r1, [sp, #4]
      41fcc: a804       add    r0, sp, #16
      41fce: 4632       mov    r2, r6          ; r2 = the log id
      41fd0: f7ff f9ec  bl     0x413ac         ; record: magic 0x17E @+0, id @+0xE, ...
      41fda: f8ad 1014  strh.w r1, [sp, #20]   ; +4 = 0x19 record length
      41fde: 9509       str    r5, [sp, #36]   ; +0x14 = the argument
      41fe0: 930a       str    r3, [sp, #40]   ; +0x18 = level 0x7E
      41fe2: f7ff fda1  bl     0x41b28         ; STORE(record, 0x19)

    ; the store 0x41B28: len > 0x80 -> the RING at 0x1181CE; len <= 0x80 -> a chunk queue
      41b30: 460d       mov    r5, r1          ; len
      41b32: 4c48       ldr    r4, [pc, #288]  ; (0x41c54) = 0x00117C00   (the OBJECT base)
      41b5c: 2d80       cmp    r5, #128        ; 0x80
      41b5e: 4680       mov    r8, r0
      41b60: d937       bls.n  0x41bd2         ; len <= 0x80 -> the chunk-queue path
      ...        (ring path, len > 0x80: 0x41B62-0x41BCE, offset/count at base+0xC1E/+0xC20)
      41bd2: f8d4 35bc  ldr.w  r3, [r4, #1468]  ; 0x5BC = the current chunk record
      41bd6: b953       cbnz   r3, 0x41bee
      41bd8: f7ff ff40  bl     0x41a5c         ; alloc the first chunk (0x102822(588,7))
      41c20: f8d4 75bc  ldr.w  r7, [r4, #1468]  ; chunk
      41c42: 895a       ldrh   r2, [r3, #10]   ; +0x0A = write offset
      41c44: 4415       adds   r5, r2
      41c4a: 815d       strh   r5, [r3, #10]   ; advance

* base literal = 0x117C00 (0x41C54; also 0x4141C, 0x41B20). Fields: +0x5B8 (1464) tail/linked-list,
  +0x5BC (1468) current chunk record, +0x5CC (1484) last record seq, +0x5D4 (1492) spare. A chunk
  record: +0 = message handle (whose FUN_409EA(chunk[0])+offset is the byte buffer), +8 = capacity,
  +0xA = write offset; chunk capacity 588 = 0x24C (0x41A62).
* Every gate record in the RX path is 0x19 = 25 bytes <= 0x80, so the gate log ids (0xA6A, 0x984,
  0x9A4, 0x9F5, 0x6FC, 0x84E, 0x8A5, 0x7D7, ...) live in the chunk queue at 0x117C00+0x5BC, not in
  the 0x1181CE ring; the ring only receives records > 128 bytes. This is a complete explanation of
  A8's "the L-ring did not decode on this image (no 0x17E magic; L-cnt read 0x02)": the ring was
  being read for records that were never written there, and the 0x02 count was some unrelated
  >128-byte record.
* Consequence for the campaign: the "decode the ring to name the gate" plan should be re-aimed at the
  chunk queue (or dropped; the chunk may be posted/drained as a D2H log message - the host's
  "d2h oam-log" read 0 frames on round274, and the per-record level byte comes from
  u8[0x1100044C] (PKTRAM), both [U]). The queue is a possible read-only gate witness but its drain
  state is unverified; grade [I]/[U] and do not plan a fire on it without a pre-read that shows
  records.

### 6.2 The decisive technique: a PD9/PD11-style per-gate counter cave (diagnostic image, one boot)

If the section 5.3 read is inconclusive (snapshot 0, id13 0, id20/21 0, gate 0x02), the only
remaining discriminators are the no-counter gates. The proven template is PD9/PD11: 4-byte
register-preserving trampolines on the gate sites into a code cave, per-site counters in the PD4 zero
static-data gap, behaviour byte-identical (no BL in the cave; push {r0,r1} / counter RMW / pop / bx
callee). Proposed sites and counters (cave base 0x1083C0+, free in PD4; verify the gap before
building):

| site | CA | trampoline purpose | counter semantics |
| --- | ---: | --- | --- |
| Gclass | 0xB9864 (or the log site 0xB98A2) | class nibble read + branch | Gclass pass/drop, keyed by MPDU FC byte0 high nibble if a frame pointer is live |
| G4 | 0xB9A84 | len compare | G4 pass/drop |
| S4 reject | 0xB9AA6 (log 0x9F5) / 0xB9AE8 (0x9A4) | log sites (always executed on the reject) | S4/G4 rejects |
| S5 miss | 0xB9B8C (log 0x384) / 0xB9BC6 | | S5/class-resolve drops |
| Gmgmt#1 | 0xB9CFE / branch at 0xB9D06 | class compare | Gmgmt#1 pass/drop |
| SPLIT | 0xB9D16-0xB9D20 (compare/branch) | route nibble | route==8 vs !=8, keyed by the MPDU FC byte (auth 0xB0 vs probe 0x40) - the single most valuable datum |
| delivery entry | 0xB9EAA | | host-route entered |
| enqueue | 0xBA07E / 0xBA092 | | class resolve / dispatch ok |
| post | 0xBA17A | | g1 id13 posted |

The FC byte is available at each site: at 0xB9D16 r5 = rxinfo, so FCptr = r5+0x30; at 0xB9CFE the
same; at 0xB9EAA r5 = rxinfo. A cave can load ldrb ip,[r5,#0x30] (FC byte0) and increment one of a
small counter matrix (auth B0 / probe 40 / other). That yields, in ONE boot, the exact gate the auth
dies at and the route the MAC stamped - no log store, no D2H, no host timing. The image is a
diagnostic (retire after the boot; rollback PD4), exactly the PD9/PD11 discipline: no re-routing, no
new branch targets outside the cave, counters in the zero gap, KAT-asserted byte-identical elsewhere.

---

## 7. Evidence

### 7.1 Commands (all host-only; toolchain and image pins)

    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin   # 928,920 B sha256 7fc87e20...c3ef311b
    OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    # main windows used this session (CA = file offset + 0x40000; objdump may exit 139 on some starts - retry +-4 bytes)
    $OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xB9780 --stop-address=0xB98C0 $FW   # builder entry + G2/G1/Gsel/Gclass
    $OD ... --start-address=0xB98C0 --stop-address=0xB9A60 $FW   # normalize + G3 + G4
    $OD ... --start-address=0xB9A60 --stop-address=0xB9BD0 $FW   # S4/S5
    $OD ... --start-address=0xB9BD0 --stop-address=0xB9D80 $FW   # probe bypass + Gmgmt#1 + SPLIT
    $OD ... --start-address=0xB9E20 --stop-address=0xB9FD0 $FW   # local-report tail + fan-out + 0x914CC call
    $OD ... --start-address=0xBA040 --stop-address=0xBA1E0 $FW   # ordinary route + host list + g1 id13 build/post
    $OD ... --start-address=0xBA470 --stop-address=0xBA4A0 $FW   # decoder -> builder call 0xBA48A
    $OD ... --start-address=0xBBCC0 --stop-address=0xBBD20 $FW   # consumer -> decoder call 0xBBD0C
    $OD ... --start-address=0xBA230 --stop-address=0xBA250 $FW   # band+0xCC1++ (decoder)
    $OD ... --start-address=0x8F7C0 --stop-address=0x8F9A0 $FW   # auth block: gate, FC/len checks, snapshot write
    $OD ... --start-address=0x48610 --stop-address=0x48660 $FW   # chip+0x501 boot init (bit1:=1)
    $OD ... --start-address=0x84A44 --stop-address=0x84AA0 $FW   # chip+0x501 H2D RMW worker
    $OD ... --start-address=0x41380 --stop-address=0x41420 $FW   # log record format 0x413AC
    $OD ... --start-address=0x41B00 --stop-address=0x41C20 $FW   # log store 0x41B28 (ring vs chunk queue)
    $OD ... --start-address=0x41F70 --stop-address=0x42010 $FW   # log wrapper 0x41F90
    $OD ... --start-address=0x41A40 --stop-address=0x41B00 $FW   # chunk alloc 0x41A5C
    # decompiler cross-check (Ghidra 12.2 headless, whole image, ~36 s; dump exists at /tmp/ghfw/dump.c, same sha256)
    /usr/local/bin/ghidra-headless /tmp/ghfw proj -import $FW -processor ARM:LE:32:v7 \
      -loader BinaryLoader -loader-baseAddr 0x40000 -scriptPath "$PWD/tools/ghidra" \
      -postScript DumpFuncs.java /tmp/ghfw/dump.c -deleteProject
    grep -n 'FUN_000b9780\|FUN_000914cc' /tmp/ghfw/dump.c   # lines 65023 / 40729

### 7.2 Key objdump quotes (builder + dispatch)

Builder entry / G2 / G1 / Gsel / Gclass (0xB9780-0xB98B2):

    b9780: e92d 4ff0  stmdb sp!, {r4, r5, r6, r7, r8, r9, sl, fp, lr}
    b9784: b0b9       sub   sp, #228 ; 0xe4
    b9786: b948       cbnz  r0, 0xb979c
    b9788: f640 2189  movw  r1, #2697 ; 0xa89        ; NULL message -> log 0xA89, return 100
    b979c: f787 f925  bl    0x409ea                 ; slotbase
    b97a0: 6943       ldr   r3, [r0, #20]           ; u32[slotbase+0x14] = band descriptor
    b97a8: 7859       ldrb  r1, [r3, #1]
    b97aa: 7818       ldrb  r0, [r3, #0]
    b97ae: f7eb fc0b  bl    0xa4fc8                 ; chip = A4FC8(u8[band],u8[band+1])
    b97b4: b910       cbnz  r0, 0xb97bc ; else 0xA94, return 0x8B2D
    b97ee: f506 53d0  add.w r3, r6, #6656 ; 0x1a00
    b97f2: f8d3 8000  ldr.w r8, [r3]               ; r8 = u32[chip+0x1A00] = RX context
    b97f6: f1b8 0f00  cmp.w r8, #0
    b97fa: d105       bne.n 0xb9808 ; else log 0xA4E, return 0x8B2D
    b980e: f8da 500c  ldr.w r5, [sl, #12]
    b9812: f855 4c04  ldr.w r4, [r5, #-4]          ; the first frame message
    b981a: 4620       mov   r0, r4
    b981c: f787 fa57  bl    0x40cce                 ; FCptr
    b9820: f810 7c1f  ldrb.w r7, [r0, #-31]        ; raw u8[slotbase+0x1D]  (forward flag byte)
    b982a: f810 4c1d  ldrb.w r4, [r0, #-29]        ; raw u8[slotbase+0x1F]  (class byte)
    b982e: f3c7 1780  ubfx  r7, r7, #6, #1         ; fwd flag = bit6
    b9832: 0924       lsrs  r4, r4, #4             ; class nibble
    b9834: b187       cbz   r7, 0xb9858            ; fwd clear -> single-frame list
    b9836..b983e      (fwd set) r2=[sl+12]; r1=r8; r0=sp+0xA0; bl 0xB2CF4  ; fail -> 0xA5D, 0x8B2D
    b9858: f855 0c04  ldr.w r0, [r5, #-4]
    b985c: b1a0       cbz   r0, 0xb9888            ; NULL frame -> log 0xA65
    b9860: f048 feff  bl    0x102662                ; append the frame to the per-frame list
    b9864: 2c03       cmp   r4, #3
    b9866: d018       beq.n 0xb989a                 ; class == 3 -> DROP-ALL
    b9868: b1bc       cbz   r4, 0xb989a             ; class == 0 -> DROP-ALL
    b989a: 4622       mov   r2, r4
    b989c: f640 216a  movw  r1, #2666 ; 0xa6a
    b98a0: 488b       ldr   r0, [pc, #556]          ; log(0xA6A, class)
    b98a2: f788 fb75  bl    0x41f90
    b98ac: f00b fc2d  bl    0xc510a                 ; free the descriptor list

G4 / G5 / S4 / S5 (0xB9A84-0xB9B9E):

    b9a84: 78aa       ldrb  r2, [r5, #2]            ; rxinfo[2]  = MAC header length
    b9a86: f8b5 3011  ldrh.w r3, [r5, #17]          ; rxinfo[0x11] = frame length
    b9a8a: 429a       cmp   r2, r3
    b9a8c: d828       bhi.n 0xb9ae0                 ; hdr > len -> log 0x9A4, return 0x8B2D
    b9a8e: f896 305e  ldrb.w r3, [r6, #94]          ; chip+0x5E = S4 family selector
    b9a92: f895 8004  ldrb.w r8, [r5, #4]           ; rxinfo[4]  = window index
    b9a96: 2b00       cmp   r3, #0
    b9a98: d14a       bne.n 0xb9b30                 ; family B
    b9a9a: f1a8 031c  sub.w r3, r8, #28
    b9a9e: b2db       uxtb  r3, r3
    b9aa0: 2be2       cmp   r3, #226 ; 0xe2
    b9aa2: d863       bhi.n 0xb9b6c                 ; family A: [0x1C,0xFE] rejected...
    b9aa6: f640 11f5  movw  r1, #2549 ; 0x9f5        ; ...log 0x9F5, drop
    b9b30: f1a8 034d  sub.w r3, r8, #77  ; 0x4d
    b9b34: b2db       uxtb  r3, r3
    b9b36: 2bb1       cmp   r3, #177 ; 0xb1
    b9b38: d807       bhi.n 0xb9b4a                 ; family B rejects [0x4D,0xFE] -> 0x9EE
    b9b4a: f1a8 034c  sub.w r3, r8, #76  ; 0x4c
    b9b4e: b2db       uxtb  r3, r3
    b9b50: 2bb2       cmp   r3, #178 ; 0xb2
    b9b52: d821       bhi.n 0xb9b98                 ; [0x4C,0xFE] -> 0x3B7/0x9FF
    b9b6c: f1b8 0f1b  cmp.w r8, #27 ; 0x1b
    b9b70: d915       bls.n 0xb9b9e                 ; <=0x1B -> S5 lookup
    b9b72: 2300       movs  r3, #0
    b9b74: f04f 0912  mov.w r9, #18  ; 0x12         ; else default class = 0x12 (mgmt)
    b9b9e: 2300       movs  r3, #0
    b9ba0: 930c       str   r3, [sp, #48]
    b9ba2: f506 53d0  add.w r3, r6, #6656 ; 0x1a00
    b9ba6: 6818       ldr   r0, [r3, #0]            ; rxctx
    b9ba8: aa0c       add   r2, sp, #48
    b9baa: 4641       mov   r1, r8
    b9bac: f03a ffd4  bl    0xf4b58                 ; rxctx window record lookup
    b9bb0: 9b0c       ldr   r3, [sp, #48]
    b9bb2: b96b       cbnz  r3, 0xb9bd0            ; record -> class index = u8[rec+5]
    b9bb4: ...        log 0x36F (window record missing) -> drop
    b9bd0: f893 9005  ldrb.w r9, [r3, #5]           ; class index
    b9b7a: 4648       mov   r0, r9
    b9b7c: f7dc fb17  bl    0x961ae                 ; class object
    b9b80: bb48       cbnz  r0, 0xb9bd6 ; else log 0x384 (class object missing) -> drop
    b9bd6: 7803       ldrb  r3, [r0, #0]
    b9bda: 71ab       strb  r3, [r5, #6]             ; rxinfo[6] := class index

Gmgmt#1 + SPLIT (0xB9CFE-0xB9D24):

    b9cfe: 7a2a       ldrb  r2, [r5, #8]            ; rxinfo[8] = class nibble|flags
    b9d00: f002 03f0  and.w r3, r2, #240 ; 0xf0
    b9d04: 2b10       cmp   r3, #16 ; 0x10          ; class nibble == 1 ?
    b9d06: d006       beq.n 0xb9d16                 ; PASS -> the split
    b9d08: f640 1184  movw  r1, #2436 ; 0x984        ; FAIL -> log 0x984, free, 0x8B2D
    b9d0c: 0912       lsrs  r2, r2, #4
    b9d16: f8b5 3015  ldrh.w r3, [r5, #21]          ; rxinfo[0x15] = the route/D2 word
    b9d1a: f003 030c  and.w r3, r3, #12  ; 0xc        ; route selector bits 2-3
    b9d1e: 2b08       cmp   r3, #8
    b9d20: f040 80c3  bne.w 0xb9eaa                 ; != 8 -> HOST ROUTE (delivery)
    b9d24: 4620       mov   r0, r4                    ; == 8 -> the FIRMWARE-LOCAL report path

Local path's D2 + report posts (0xB9D3C-0xB9E7E), and the host delivery entry (0xB9EAA-0xB9F96):

    b9d3c: 7a02       ldrb  r2, [r0, #8]
    b9d3e: f002 01f0  and.w r1, r2, #240 ; 0xf0
    b9d42: 2910       cmp   r1, #16 ; 0x10          ; Gmgmt#2 (class == 1) else log 0x6ED
    b9d4e: f003 0370  and.w r3, r3, #112 ; 0x70       ; D2 field
    b9d52: 2b40       cmp   r3, #64 ; 0x40          ; D2 == 0x40 ? else log 0x6FC
    b9d54: f040 80a3  bne.w 0xb9e9e
    b9d64: 4620       mov   r0, r4
    b9d66: f786 ffa8  bl    0x40cba
    b9d72: f8b0 8013  ldrh.w r8, [r0, #19]          ; u16[rxinfo+0x13] = user id
    b9d76: 7980       ldrb  r0, [r0, #6]
    b9d78: f7dc fa19  bl    0x961ae
    b9d8e: ...        (user/chip-record path)
    b9e36: 792b       ldrb  r3, [r5, #4]            ; class_obj[4]
    b9e38: 2b02       cmp   r3, #2
    b9e3a: f47f ad4a  bne.w 0xb98d2                 ; not type 2 -> free only
    b9e3e: f898 303d  ldrb.w r3, [r8, #61]          ; user+0x3D
    b9e42: 2b03       cmp   r3, #3
    b9e44: f43f ad45  beq.w 0xb98d2
    b9e48: a90c       add   r1, sp, #48
    b9e4a: 4620       mov   r0, r4
    b9e4c: f003 fc34  bl    0xbd6b8
    b9e54: a90c       add   r1, sp, #48
    b9e56: 4628       mov   r0, r5
    b9e58: 2207       movs  r2, #7
    b9e5a: f003 fc6d  bl    0xbd738                 ; -> g1 id0x14 (20) report
    b9e7e: ...        bl    0xbd738 (arg 6)          ; -> g1 id0x15 (21) report (other branch)
    b9e9e: ...        log 0x6FC, drop
    b9eaa: 79a9       ldrb  r1, [r5, #6]            ; rxinfo[6] = class/module index
    b9eac: 2000       movs  r0, #0
    b9eae: 2912       cmp   r1, #18 ; 0x12          ; mgmt module?
    b9eb0: f040 80e5  bne.w 0xba07e                 ; no -> the ordinary host route
    b9eb4: f79e f988  bl    0x581c8                 ; chip
    b9ec8: 7cb3       ldrb  r3, [r6, #18]          ; u8[chip+0x12] = fan-out list count
    b9eca: b953       cbnz  r3, 0xb9ee2             ; 0 -> log 0x84E, free
    b9f0e: f816 1008  ldrb.w r1, [r6, r8]          ; class = u8[chip+i]
    b9f12: 2000       movs  r0, #0
    b9f14: f044 fb30  bl    0xfe578                 ; class object; NULL -> log 0x85C
    b9f6e: 7cb3       ldrb  r3, [r6, #18]
    b9f70: 3b01       subs  r3, #1
    b9f72: 4598       cmp   r8, r3                 ; last class?
    b9f76: ...        (last) r0=r4; bl 0x40cba; ... info[6]=class_obj[0]
    b9f8c: 7193       strb  r3, [r2, #6]            ; rxinfo[6] := class_obj[0]
    b9f8e: 4640       mov   r0, r8
    b9f90: aa18       add   r2, sp, #96 ; 0x60       ; the host-delivery list
    b9f92: f7d7 fa9b  bl    0x914cc                 ; <-- THE MGMT-FANOUT DISPATCH
    b9f98: 2800       cmp   r0, #0
    b9f9a: d0c6       beq.n 0xb9f2a ; else log 0x882, free clone
    ba07e: f044 fa7b  bl    0xfe578                 ; ordinary route: 0xFE578(0, rxinfo[6])
    ba082: 4601       mov   r1, r0
    ba084: b918       cbnz  r0, 0xba08e
    ba086: 79aa       ldrb  r2, [r5, #6]
    ba088: f640 01a5  movw  r1, #2213 ; 0x8a5        ; class missing -> log 0x8A5
    ba08e: aa18       add   r2, sp, #96 ; 0x60
    ba090: 4620       mov   r0, r4
    ba092: f7d7 fa1b  bl    0x914cc                 ; <-- THE ORDINARY-ROUTE DISPATCH
    ba096: 4602       mov   r2, r0
    ba098: 2800       cmp   r0, #0
    ba09a: f43f abe7  beq.w 0xb986c               ; success -> next item; fail -> log 0x822

Host list -> g1 id13 build/post (0xBA0A0-0xBA18C):

    ba0a0: 2106       movs  r1, #6
    ba0a2: f896 0d6d  ldrb.w r0, [r6, #3437]       ; chip+0xD6D (channel)
    ba0a6: f792 fc85  bl    0x4c9b4                 ; channel/queue kick
    ba0a8: f04f 0901  mov.w r9, #1                  ; hdr[0] low nibble = 1 (group 1)
    ba0b6: 9b18       ldr   r3, [sp, #96] ; 0x60     ; host list head
    ba0b8: 42bb       cmp   r3, r7
    ba0ba: f43f abe0  beq.w 0xb987e                 ; empty -> finish
    ba0c0: f048 fa13  bl    0x1024ea                ; pop
    ba0c6: f786 fc90  bl    0x409ea
    ba0ca: 4604       mov   r4, r0
    ba0ce: f786 fdf4  bl    0x40cba                 ; rxinfo (NULL -> log 0x48C, free)
    ba0f8: f8b0 b011  ldrh.w fp, [r0, #17]          ; frame_len
    ba0fc: 7980       ldrb  r0, [r0, #6]             ; rxinfo[6]
    ba108: f002 fa0c  bl    0xbc524                 ; dest resolver
    ba110: f102 010c  add.w r1, r2, #12
    ba114: f5b1 6fd0  cmp.w r1, #1664 ; 0x680        ; G8 cap
    ba11a: f240 4197  movw  r1, #1175 ; 0x497        ; fail -> log 0x497 + band+0xCC5++
    ba124: 9b02       ldr   r3, [sp, #8]
    ba128: f893 3cc5  ldrb.w r3, [r3, #3269] ; 0xcc5
    ba12c: 3301       adds  r3, #1
    ba12e: f882 3cc5  strb.w r3, [r2, #3269]         ; the ONLY counter in the post path
    ba134: b930       cbnz  r0, 0xba144
    ba136: 799a       ldrb  r2, [r3, #6]
    ba138: f240 419f  movw  r1, #1183 ; 0x49f        ; G7 dest NULL -> log 0x49F
    ba144: 7823       ldrb  r3, [r4, #0]
    ba14a: f369 0303  bfi   r3, r9, #0, #4           ; hdr[0] = (x&0xF0)|1
    ba150: 230d       movs  r3, #13                   ; hdr[6] = 13  <- THE g1/id13 ID (unique site)
    ba152: 71a3       strb  r3, [r4, #6]
    ba15c: ...        hdr[1..3] = dest bytes; bl 0x4bdce (MPDU copy)
    ba17a: f048 faf1  bl    0x102760                 ; post; fail -> log 0x4B3

### 7.3 Key objdump quotes (auth block + witness gate)

See section 3.4 for the abridged quote; the full command is in 7.1. The three properties that matter:
the witness write is unconditional on block entry (after chip+0x501 bit1 / FC 0xB0 / len>0x1D), the
user record is not part of the witness, and the dup/rate checks run after the write (0x8F95E onward).

### 7.4 Lane-doc citations (the claims above that are not my own re-derivation)

* wifi-emission-control/next/trackA/A9-post-snapshot-decode.md - the caller append contract
  (0x918E2-0x9196A), the FUN_8F77C flag census, the class-object accessor and band pointer, the
  "entered but not appended" framing (cited, not re-derived).
* .../A12-post-snapshot-lost-path.md - the peer-lookup continuation and the post-append (hcc/D2H)
  loss ranking; the "caller appends, loss downstream" conclusion for round268; the FUN_914CC early
  return (band==0||class==0).
* .../A11-class-state-probe.md and the round268 authclass-postfire.txt - the live class table (class00
  type=2 state=1 bmp=0x3c15 band=0x15CA08; no type==2/state==0 object; identical on no-entry boots)
  -> the H1/H3/H4 refutations.
* wifi-rx-post-class/TABLES.md + REPORT.md - the post-class gate map, the split is a routing decision
  not a sink, the g1 id0x14/0x15 reports from 0xBD738, the "PD5B fire was negative" datum, the
  recommendation of the PD5B/PD4 + id20/21 catalogue pass, and the (now corrected) log-ring
  assumption.
* wifi-rx-frame-filter/TABLES.md - the split site bytes 0xB9CFE/0xB9D16-0xB9D20, the D2 field, the
  alternate-route formatter callers, the client route nibble 8 [V* PD9] datum.
* rxdisp2/TABLES.md - the producer/consumer/decoder/counter wiring (+0xCC0/+0xCC1/+0xCCC/+0xCCD/
  +0xCC5/+0xCCE), the CRX builder gate matrix, the chip+0x1A00 RX-ctx installer.
* wifi-rx-class-gate/TABLES.md + REPORT.md (and the classgate3 corrections) - Gclass/Gmgmt#1, the
  class-byte provenance (template 0x16FBB8+0x1F from u32[0x400002CC] bits 9-12 on chip-type 3), the
  config-word host-unwritable datum.
* wifi-fw-admit/TABLES.md - the band-VAP list (CA 0x15CA08, count +0x12 = CA 0x15CA1A, expect 1 [V*]),
  the create/bind worker.
* wifi-macrx-admit/PROBES.md - the P8 producer read (0x4082D8B0 = band+0xCC0/0xCC1) and the P10 pair-B
  write context.
* wifi-emission-control/next/FIRE-QUEUE.md - the six no-entry boots, the longer-off-time refutation,
  "no writes, no firmware patch" for phase 4, the key-0x0FDC auth-gate correction (Q5), and the
  id13-size census interpretation.
* .../next/DECODE-PLAN.md - "the SAME firmware (PD4) works with the VENDOR driver" and the
  MAC-stamps-the-descriptor-route framing (Track B).
* .../trackB/B2-rx-classify.md section 5 - the chip+0x501 bit1 block decode and the boot-default/writer
  analysis (reader 0x8F800; worker 0x84A44).
* Driver tree /home/shibbityshwab/stockparity/tree: hi5622_cfg80211.c (rx_attrib: the authgate line,
  HI5622_RX_ATTRIB_AUTHGATE_CPU 0x171328; poststate: g1 item-array + item[13] access, bounds/guard
  style), hi5622_mgmt.c (hi5622_mgmt_id13_census: (hdr[0]&0xf)==1 && u16[hdr+6]==13 - the g1 id13
  definition), hi5622_rx_parse.c (rx_parse prints route/class/fc for delivered frames). Read-only;
  nothing in the tree was modified.

### 7.5 Bench evidence cited (local waves; no device contact this session)

| datum | value | source |
| --- | --- | --- |
| entry boot witness | round268 lastauth ts=0x00cfad40 seq=1 sa=[client-mac-redacted]; authgate=0x02 | build/linux-kbuild/waves/round268-authclass/rx-attrib-postfire.txt |
| entry vs no-entry class tables identical | class00 type=2 state=1 bmp=0x3c15 band=0x15CA08 on 264-274 | round264-authclass ... round274-poststate (authclass-postfire.txt / box-out.log) |
| no-entry intake | round274: cc0=17 cc1=17 cc5=0 cce=0; g1id13_stats=17; g1id3_stats=35; id13_events=7 delivered=6 | round274-poststate/poststate-postfire.txt, P4-RESULT.md |
| no-entry class words | 0x403B82C4=0x7298, 0x403B82CC=0x4f2e, 0x403B82D0=0x00000524, 0x403B82B0=0x00007187; the rung now reads them post-start (sha ab68d79a) | round274-poststate/P4-RESULT.md |
| no authgate read on any no-entry boot | only round268 has the line; round270's rx-attrib capture is one lastauth line | grep of all round2{64..74}-* wave dirs |
| AUTHGATE=1 (bit cleared) signature | RMW 0x01000201->0x01000001; lastauth ZERO; id13_events=4 (action); auth30=0 | A8-bench-session.md section 2 / round261-authgate |
| round259/262 entry | lastauth = client SA (round259); snapshot still updated on round262 | A8-bench-session.md section 2 |

---

## 8. Citation block (for the lane REPORT; Lead integrates - not edited here)

> A14 - the intake-to-dispatch gap (2026-12-03, host-only). The received-frame path from the MAC RX
> completion to the host-route dispatcher is a single line - SMAC producer 0xB53A4 (g2/id3) ->
> consumer 0xBBC9C -> per-descriptor decoder 0xBA1C8 (band+0xCC1, the counter the bench reads) -> CRX
> builder FUN_B9780 (0xB9780, called at 0xBA48A) - and inside the builder the frame must pass, in
> order: chip resolve (0xB97AE), RX-context publish u32[chip+0x1A00] (0xB97EE), Gsel forward-flag/
> class pre-read (0xB980E-0xB9832), Gclass {0,3} drop (0xB9864, log 0xA6A), the 48-byte normalization
> + route/length (0xB98F8-0xB9A56), G4 (0xB9A84, log 0x9A4), the S4 window family (0xB9A8E-0xB9B98,
> logs 0x9F5/0x9EE/0x3B7/0x9FF), S5 window-record lookup (0xB9B9E, log 0x36F), class-object resolve
> (0xB9B7A, log 0x384), the FC-0x40 probe-report bypass (0xB9C12-0xB9CE8), Gmgmt#1 class==1 (0xB9CFE,
> log 0x984), the SPLIT (0xB9D16-0xB9D20: route nibble rxinfo[0x15]&0xC==8 -> the firmware-local
> g1 id0x14/0x15 report path, never the dispatcher; else the host route), the fan-out list
> u8[chip+0x12]/u8[chip+i] (0xB9EBA, log 0x84E), and only then FUN_914CC (call sites 0xB9F92 fan-out /
> 0xBA092 ordinary; early return band==0||class==0, log 0x7D7) -> FUN_8F77C. What decides host route:
> the MAC-stamped route word (raw u16[slotbase+0x2A], bits 2-3; 8 = local report, 0/4/0xC =
> host/alternate) - the only routing decision in the intake, and the only structurally plausible
> "received but never dispatched" branch. The witness has a second gate: the auth-block snapshot write
> inside FUN_8F77C is conditional on chip+0x501 bit1 (0x8F7FE-0x8F806); A8 round261 proved bit=0
> yields exactly the no-entry signature, and the bit is host-RMW-able (worker 0x84A44, H2D key
> 0x0FDC) with a boot default of 1 (0x48628-0x48646). Bench consequence: every g1 id13 frame a
> no-entry boot delivers (round274: id13_events=7 delivered=6) proves Gclass/Gmgmt#1/SPLIT!=8/fan-out
> all pass on that boot, so the class-object, boot-class, class-stamp, empty-fan-out and class-band
> hypotheses are refuted as the auth-specific mechanism; the surviving candidates are the SPLIT route
> stamp (R1) and the witness gate (R2), and neither was ever read on a no-entry boot: the phase-4 rung
> never captured chip+0x501, and no boot ever read the g1 id0x14/0x15 counters. The decisive read is a
> two-cat pass (rx_attrib + poststate extended with item[20]/[21] and the gate/vaplist rows); the
> decisive fallback is a PD9/PD11-style per-gate counter cave keyed by the MPDU FC byte. Also
> corrected: the firmware log store's 25-byte gate records do not go to the 0x1181CE ring (that takes
> records >0x80); they go to the chunk queue at object base 0x117C00 (+0x5BC current chunk, +0x5B8
> linkage), which explains A8's failed L-ring decode and invalidates the "name the gate from the ring"
> plan as written.

Proposed EVIDENCE-INDEX row (EV-456, section 6.23; Lead integrates):

| EV-456 | 6.23 | THE INTAKE-TO-DISPATCH GAP (2026-12-03, host-only): the received-frame path from the MAC RX completion to the host-route dispatcher is decoded end to end, and the six no-entry boots are localised to two never-read state bits. Chain: SMAC producer 0xB53A4 (g2/id3) -> consumer 0xBBC9C -> per-descriptor decoder 0xBA1C8 (band+0xCC1, the P8 counter) -> CRX builder FUN_B9780 (call at 0xBA48A) -> FUN_914CC (call sites 0xB9F92 mgmt fan-out / 0xBA092 ordinary) -> FUN_8F77C. Builder gates (CA/predicate/failure): G2 0xB97AE chip resolve (0xA94), G1 0xB97EE u32[chip+0x1A00]!=0 (0xA4E), Gsel 0xB980E-0xB9832 fwd flag raw u8[slotbase+0x1D] bit6 / class raw u8[slotbase+0x1F]>>4 (0xA5D), Gclass 0xB9864 class nibble in {0,3} -> log 0xA6A drop-all, G4 0xB9A84 rxinfo[2]<=rxinfo[0x11] (0x9A4), S4 0xB9A8E-0xB9B98 window rxinfo[4] per chip+0x5E family (0x9F5/0x9EE/0x3B7/0x9FF), S5 0xB9B9E rxctx F4B58 record -> class index (0x36F), class resolve 0xB9B7A -> 0x961AE (0x384), FC-0x40 probe-report bypass 0xB9C12-0xB9CE8, Gmgmt#1 0xB9CFE class nibble == 1 (0x984), SPLIT 0xB9D16-0xB9D20 rxinfo[0x15]&0xC == 8 -> the firmware-local g1 id0x14(20)/id0x15(21) report path (0xBD738), else the host route, fan-out list u8[chip+0x12]/u8[chip+i] (0x84E/0x85C), FUN_914CC early return band==0||class==0 (0x7D7). Every gate record is 25 B (log wrapper 0x41F90 -> store 0x41B28): the store sends len>0x80 to the 0x1181CE ring and len<=0x80 to the chunk queue at object base 0x117C00 (+0x5BC/-+0x5B8) - so the earlier "decode the 0x1181CE ring to name the gate" plan cannot work (A8's failed L-ring read explained). Bench reconciliation: the g1 id13 frames delivered on the no-entry boots (round274 id13_events=7 delivered=6; round270/273 similar) prove the class/SPLIT!=8/fan-out gates pass there, refuting the class-object (A11), boot-class/off-time (round274), class-stamp, empty-list and class-band hypotheses as the auth-specific mechanism; the two surviving candidates are (R1) the MAC-stamped SPLIT route nibble ==8 for the unicast auth and (R2) the auth-block witness gate chip+0x501 bit1==0 (A8 round261's proven signature; boot default 1 per 0x48628-0x48646, host-RMW via worker 0x84A44 / H2D key 0x0FDC). Neither was ever read on a no-entry boot: rounds 269-274 captured no authgate line (only round268, an entry boot, 0x02) and no g1 item[20]/[21] counter. Decisive read (zero risk, one boot): rx_attrib pre/post + poststate extended with g1 item[20]/[21] stats (item_array+0x148/+0x158, same bounded array), chip+0x501, the band-VAP list count u8[0x15CA1A], and the band1 lastauth row; decision matrix: snapshot 0 + id20/21 delta>0 -> R1; snapshot 0 + gate 0x00 -> R2 (force bit1 and re-run to unblock Phase 4); all zero + gate 0x02 -> the pre-class gates and the PD9/PD11-style per-gate FC-keyed counter cave is the decisive technique | [V] code / [V*] bench | next/trackA/A14-intake-to-dispatch-gap.md (this doc: per-gate table, branch/consistency table, per-boot hypotheses, probe design, verbatim objdump, honest uncertainties) | sed -n '/## 1/,/## 2/p' opensource/docs/incoming/wifi-emission-control/next/trackA/A14-intake-to-dispatch-gap.md; sed -n '/## 4/,/## 5/p' ...A14...; disassembly: OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump; $OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xB9780 --stop-address=0xB98C0 /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin (and --start-address=0xB9CFE --stop-address=0xB9D28, --start-address=0xB9EAA --stop-address=0xB9F98, --start-address=0x8F7C0 --stop-address=0x8F9A0) |

---

## 9. Honest uncertainties and falsifiers

1. The SPLIT route stamp's provenance is not fully pinned. The raw u16 is DMA-written by the MAC; no
   CPU writer was found in the RX path (the normalization reads it at 0xB9A04 and then overwrites the
   byte with the normalized block at 0xB9A56), but I did not run a whole-image writer census for
   slotbase+0x2A. If a boot-time CPU writer exists (e.g. the RX-descriptor template), the route could
   be boot-constant, and R1 would then be unable to explain the entry/no-entry variance (it would
   predict always-local or always-host). Falsifier: a live read of a delivered frame's route (the
   driver's rx_parse line prints it, with rx_parse=1) showing 8 for a frame that was nevertheless
   delivered as g1 id13 - impossible by code; or the section 5.3 matrix showing id20/21 moving on
   no-entry boots while the gate reads 0x02 (would move R1 up, not down).
2. The received-frame class nibble's live value is contested between lanes. wifi-rx-post-class REPORT
   section 3.2 says the init-template route is falsified by PD5 (the PD5 fire read the template stamp
   0x01 yet delivery stayed 0; the config word 0x4F2E -> nibble 7, and no CPU reader of the
   template's +0x1F exists); wifi-rx-class-gate says the stamp is the config nibble. My deduction that
   the live class is 1 rests on the delivered g1 id13 frames (they must pass Gmgmt#1). If those
   delivered frames came through a path I have not found (I found exactly two FUN_914CC call sites and
   one id-13 build site), the deduction weakens. Falsifier: the section 5.3 probe on a no-entry boot
   showing g1 id13 delta 0 while the driver's census still reports id13 events (would mean the
   counters are not the same object) - then re-open with the counter cave.
3. chip+0x501 on no-entry boots is [U]. The bit has a boot-init write of 1 and a host RMW worker;
   whether any boot's sequence clears it (our driver does not post key 0x0FDC in the current tree -
   grep found no reference - but the stock-parity rung posts captured vendor messages, and the H2D
   post-boot processing is the PD4 poll loop) is exactly what the read decides.
4. g1id13_stats read a boot-fixed 17 on the phase-4 boots, so the id13 delta has never been
   demonstrated across the auth window (EV-455). The item[20]/[21] extension inherits the same
   caveat: read pre and post, never a single sample; normalise with g1 id3.
5. The log-store correction is code-verified but its drain/readability is not. The 0x117C00 chunk
   queue is written by every <=0x80-byte log record, but whether the chunk is drained (posted as a
   D2H log message / flushed) before a host read, and whether the per-record level byte (from PKTRAM
   CA 0x100044C) filters the RX-path records, are [U]. Do not plan a fire on the queue without a
   pre-read that shows records.
6. A9 vs A8 conflict on the gate-cleared path. A9 concludes the general path (gate cleared) still
   appends (flag=1), but A8 round261 measured auth30=0 with the gate cleared and the g1 channel
   otherwise alive. If the gate-cleared path really does append and deliver, R2 would be insufficient
   to explain auth30=0 on no-entry boots (a second, A12-class loss would be needed). The section 5.3
   read resolves this operationally: if gate=0x00 and the snapshot stays 0 but the id13 delta is 1,
   the append ran (A9 right, delivery loss); if id13 delta 0, the gate-cleared path does not deliver
   (A8 right).
7. I did not re-fire or read the device. Every bench number above is a committed local wave datum;
   the six no-entry boots were not re-analysed for lines beyond the ones cited.
8. The g1 item-stats address view is ambiguous between lanes (0x119290/phys 0x407D1290 from the live
   [group1+4]=0x001191B8, versus CA 0x179290/phys 0x40831290 in wifi-rx-class-gate T5). The probe must
   derive the address from the live pointer and print it; do not hard-code either view. The
   round274 g1id13_stats=17 and the moving g1id3 value are consistent with the 0x119xxx view.

## 10. Reproducibility checklist (host-only)

1. sha256sum the firmware (= 7fc87e20...c3ef311b) and run the section 7.1 objdump windows; confirm
   0xB9864/0xB9CFE/0xB9D16/0xB9EAA/0xBA092/0xBA48A/0x8F800 bytes.
2. grep -n 'FUN_000b9780\|FUN_000914cc' /tmp/ghfw/dump.c -> lines 65023/40729 (the decompile used).
3. Confirm the g1 id13 uniqueness: grep -n 'pbVar12\[6\] = 0xd' /tmp/ghfw/dump.c -> exactly one hit
   (line 65475, inside FUN_000b9780).
4. Re-read the wave data with the exact greps in section 7.5; the entry/no-entry class-table identity
   and the delivery counters are the load-bearing bench facts.
5. For the probe: diff the patch against the poststate block (hi5622_cfg80211.c lines ~1521-1769) and
   keep the fail-closed guard, the bounds constants (HI5622_RX_ATTRIB_CLASS_OBJ_LO/HI), the
   aligned-read-only style, and the 93-param pin (no new parameter).

---

## 11. BENCH UPDATE 2026-12-03 (Lead's live reads; R2 refuted; the local-report accounting and the W1-W4 witness)

This section appends the 2026-12-03 bench facts to the A14 decode. Same constraints: host-only, no
device contact in this session; the live numbers are the Lead's, read on the still-up round274-line
box via the existing read-only bar0 read path.

### 11.1 The two new bench facts

* Boot: the no-entry boot still up from the round274 fire (uptime ~5 h).
* FACT 1 (R2 refutation): `rx_attrib` authgate **chip+0x501 = 0x02 (armed)** while band0 lastauth
  stayed **ZERO**. R2 is dead for this boot (and the zero witness is therefore a *dispatch* fact, not
  a witness-gate artifact).
* FACT 2 (R1's discriminator): item_array CA 0x1191B8; **item13 CA 0x119290 = 0x11 (17)** - exactly
  the poststate g1id13_stats=17, so the stride formula (item_array + id*16 + 8) is bench-confirmed;
  **item20 CA 0x119300 = 0, item21 CA 0x119310 = 0**; band-VAP count u8[0x40814A1A] = 1 (band0 word
  0x15CA18 byte2).

Consequences recorded in the doc:

* Section 4's R2 row is marked refuted; section 2's row M likewise (kept only as the deliberate A8
  round261 variant); the section 5.3 "gate 0x00" row is dead.
* With gate=0x02, FC 0xB0 and len=30 > 0x1D (on-air precondition satisfied), a ZERO snapshot means
  the auth was **not dispatched to FUN_8F77C** on that boot: W4 is excluded, and the loss is at the
  intake, not in the forwarder.
* item20/21 = 0 is NOT (by itself) a refutation of R1 - see 11.2: the local report is conditional.
* The absolute band counters after ~5 h uptime are meaningless (u8 wrap) - see 11.3.

### 11.2 (a) Does the 0xBD738 local-report path increment g1 item 20/21? YES - verified end-to-end

The chain is verified instruction by instruction; the Lead's counter CAs are exactly the ones the
post core increments, so the accounting hypothesis "different group/item" is falsified.

1. The report builder **0xBD738(class_obj, addr_payload, arg)** selects the host id from its third
   argument (objdump 0xBD7DE-0xBD7EC + 0xBD81A):

        bd7de: 2f06       cmp    r7, #6
        bd7e0: bf17       itett  ne
        bd7e2: 2307       movne  r3, #7
        bd7e4: 2315       moveq  r3, #21
        bd7e6: f88d 3004  strbne.w r3, [sp, #4]    ; arg != 6: payload[0] = 7
        bd7ea: 2314       movne  r3, #20
        bd7ec: f8ad 3006  strh.w r3, [sp, #6]      ; (unconditional) u16[sp+6] = 20 or 21
        ...
        bd7f0..bd820      payload[4..9] filled / logged (log 0x270)
        bd828: f8bd 7006  ldrh.w r7, [sp, #6]      ; r7 = the chosen id
        ...
        bd854: 2201       movs   r2, #1
        bd856: 7803       ldrb   r3, [r0, #0]
        bd858: 80c7       strh   r7, [r0, #6]      ; hdr[6] = 20 (arg 7) / 21 (arg 6)
        bd85a: f362 0303  bfi    r3, r2, #0, #4
        bd85e: 7003       strb   r3, [r0, #0]      ; hdr[0] group nibble = 1
        bd860..bd87a      hdr[1].7:4 / hdr[2] / hdr[3] = resolved_class[2]/[1]/[0]  (dest bytes)
        bd8a4: 4628       mov    r0, r5
        bd8a6: f044 ff5b  bl     0x102760          ; THE SAME POST CORE AS THE g1/id13 REPORT

   The arg-7 call is the *live-user* branch (0xB9E5A, after class_obj[4]==2 && u8[user+0x3D]!=3);
   the arg-6 call is the *peer-lookup-miss* branch (0xB9E7E). For the client's auth the user lookup
   succeeds (only user id 0 is allocated, A8), so the auth would post **id 0x14 (20) / item[20]**.

2. The post core **0x102760** increments the same per-id counter for every post:

        102782: 7843       ldrb   r3, [r0, #1]
        102784: f3c3 1303  ubfx   r3, r3, #4, #4
        102788: 7243       strb   r3, [r0, #9]      ; hdr[9] = hdr[1]>>4 = the DEST nibble
        1027a8: 7801       ldrb   r1, [r0, #0]
        1027ac: f001 010f  and.w  r1, r1, #15      ; GROUP = hdr[0] & 0xF  (=1 for both reports)
        1027b2: f7ff ffc7  bl     0x102744         ; group record (group < n_groups=7)
        1027ba: 88e1       ldrh   r1, [r4, #6]      ; ID = u16[hdr+6]  (=13 / 20 / 21)
        1027bc: 6803       ldr    r3, [r0, #0]      ; max_id
        1027be: 4299       cmp    r1, r3
        1027c0: d205       bcs.n  0x1027ce         ; id >= max_id -> no item read/increment
        1027c2: 6843       ldr    r3, [r0, #4]      ; item array
        1027c4: eb03 1301  add.w  r3, r3, r1, lsl #4
        1027c8: 6899       ldr    r1, [r3, #8]      ; item[id].stats
        1027ca: 3101       adds   r1, #1
        1027cc: 6099       str    r1, [r3, #8]      ; ++

   So **group1 item[20] / item[21] are the right counters**, and the Lead's CAs (0x119300 / 0x119310
   with item_array 0x001191B8 and max_id 40) are exactly the post core's arithmetic. There is no
   "different group/item accounting" for these reports.

3. BUT the report runs only after five conditions (all in the local branch), so a ZERO item[20] is
   *inconclusive* against R1:

   | # | CA | condition | on failure |
   | --- | ---: | --- | --- |
   | route | 0xB9D16-0xB9D20 | rxinfo[0x15]&0xC == 8 | host route (dispatch; would write the snapshot) |
   | Gmgmt#2 | 0xB9D3C-0xB9D44 | rxinfo[8]&0xF0 == 0x10 | log 0x6ED, drop |
   | D2 | 0xB9D4E-0xB9D54 | rxinfo[0x15]&0x70 == 0x40 | log 0x6FC, drop - **no report** |
   | class type | 0xB9E36-0xB9E3A | class_obj[4] == 2 | free only (live class00 = type 2, OK) |
   | user state | 0xB9E3E-0xB9E44 | u8[user+0x3D] != 3 | free only - **no report** (live value [U]) |
   | formatter alloc | 0xB9E48-0xB9E4C | 0xBD6B8(frame,&payload) == 0 | free only |
   | rate limiter | 0xBD79E-0xBD7C2 | (0x41844-now/0x9C40) - u32[0x171FFC] >= 300 | log 0x260, return - **no report** |

   The formatter also writes its rate-limit stamp **CA 0x171FFC (phys 0x40829FFC)** = now/0x9C40
   (0xBD7C2) *before* the alloc/post, so a changed stamp proves the formatter actually ran even if
   the message alloc/post then failed. Note the units: the snapshot ts is the same 0x41844 clock
   divided by 40, so report_stamp ~= snapshot_ts / 1000; a stamp of 0 means the formatter has not run
   since the object was initialised.

   Verdict for the round274-line boot: with class00 type=2 (live), the two unknowns that can make
   item[20]=0 while still route==8 are **u8[user+0x3D] == 3** (silent) and the **D2 reject** (log
   0x6FC). Both are decidable read-only: the first by one u32 read (below), the second only by the
   log store / cave (the D2 field is per-frame, never stashed).

### 11.3 (b) Is there a per-frame-family RX counter (a "decoded at all" witness)? NO - full census

Census method: Thumb forced-16 sweep of the whole image (capstone, skipdata) for every memory operand
with displacement 0xCC0-0xCCF, then each hit resolved to its object by objdump context. The complete
band-context counter block (band0 object CA 0x174BF0, counters at 0x1758B0..; band1 mirror +0xE28 =
0x1766D8..):

| CA | phys | site | semantics | family |
| --- | ---: | --- | --- | --- |
| band+0xCC0 = 0x1758B0 | 0x4082D8B0 | 0xB53BE/0xB53C4 (SMAC producer 0xB53A4) | PPDU posted to the firmware RX queue | ALL |
| band+0xCC1 = 0x1758B1 | 0x4082D8B1 | 0xBA240/0xBA248 (decoder 0xBA1C8) | descriptor-set processed into the CRX builder | ALL |
| band+0xCC5 = 0x1758B5 | 0x4082D8B5 | 0xBA128/0xBA12E (builder G8) | frame length cap drop | ALL (post-dispatch) |
| band+0xCC6 = 0x1758B6 | 0x4082D8B6 | 0xB2D2C/0xB2D36 (0xB2CF4 forward prep) | forward-prep limiter trip | fwd-flag frames only |
| band+0xCCC = 0x1758BC | 0x4082D8BC | 0xBA3FC/0xBA402 (decoder) | forward-prep failure | fwd-flag frames only |
| band+0xCCD = 0x1758BD | 0x4082D8BD | 0xBA41E/0xBA426 (decoder) | g2/id2 wrapper-alloc failure | ALL |
| band+0xCCE = 0x1758BE | 0x4082D8BE | 0xB543C/0xB5442 (producer) | g2/id3 post failure | ALL |
| band+0xCC7/+0xCC8 | 0x1758B7/B8 | 0x8791x..0x87A08, cleared by 0xBFDC0 (FUN_BFD4C) | state/flag fields, not counters | - |
| band+0xCC2/CC3/CC4/CC9..CCF | - | no RX-path references (the 0xC0554/0xC055E +0xCC2 hit is a different object: it dereferences +0x2BC/+0x2C0) | - | - |

**Conclusion: the decoded image has no per-frame-family RX counter.** A unicast 30-B FC 0xB0 frame
that is decoded but dies at any pre-SPLIT gate increments **only cc0 and cc1**, exactly like a beacon
or a probe. The family-specific artifacts are all post-decision: g1 id13 (host route), g1 id20/21
(local report), g1 id39 / group-12-type-39 (the FC-0x40 probe-report bypass, 0xB9C18-0xB9CE8), and
the band0/band1 lastauth snapshot (post-dispatch). A true "was this unicast frame received by the
MAC" witness would be a **MAC-side RX filter/address-match counter in the SMAC RX status block** -
no lane has decoded that block; it is a named future decode target (the bench already reads the
band0 MAC window at 0x4005xxxx for RX_DP_STATUS, but only the pointer/status fields are mapped).

The best read-only decode proxy is therefore the **cc0/cc1 delta across a narrow window** (same
poststate read taken twice, seconds apart, with the client as the only active stimulus):

* delta(cc0) == 0 and delta(cc1) == 0 across the auth window -> **W1 evidence** (the MAC handed no
  PPDU to the firmware; strong only if the window is short and the air is otherwise quiet);
* delta(cc0) > 0 / delta(cc1) > 0 -> the MAC delivered at least one PPDU and the decoder ran; that
  excludes a total MAC-level drop but does not attribute the increment to the auth (background
  frames from the 2.4 GHz environment can be in the same window).

**Caveat that must go into the fire recipe:** the counters are u8 and wrap; on a ~5 h-uptime box the
absolute values (cc0=cc1=17) are meaningless. On both the round268 entry boot and the six no-entry
boots the post-fire value was cc0=cc1=17, so the auth's contribution was **never isolated** - all
future interpretations must use a pre/post pair around the auth burst, never a single sample.

### 11.4 (c) The pre-SPLIT gates a unicast mgmt frame can take (predicates, in order)

| # | gate | CA | predicate | on failure | frame-specific for a 30-B unicast auth? |
| --- | --- | ---: | --- | --- | --- |
| 1 | G2 chip resolve | 0xB97AE | chip = A4FC8(u8[banddesc[0]],u8[banddesc[1]]) != 0; requires u8[banddesc[0]]==0, u8[banddesc[1]]<=1 | log 0xA94, return 100 | no (boot config) |
| 2 | G1 RX ctx | 0xB97EE | u32[chip+0x1A00] != 0 | log 0xA4E, 0x8B2D | no (published at AP start) |
| 3 | Gsel | 0xB980E-0xB9860 | forward flag = raw u8[slotbase+0x1D] bit6; bit6==0 -> single-frame list; bit6==1 -> 0xB2CF4 split (fail log 0xA5D) | log 0xA5D / 0x8B2D | MAC flag; a single 30-B mgmt frame should have bit6==0 |
| 4 | Gclass | 0xB9864-0xB9868 | class nibble (raw u8[slotbase+0x1F]>>4) not in {0,3} | log 0xA6A, drop ALL frames of the descriptor | boot-constant; the delivered g1 id13 frames prove it is 1 |
| 5 | G3 normalize | 0xB98F8-0xB9A56 | 48-byte rebuild + route/length arithmetic; memcpy_s | log 0x5AC; route 4/0xC logs 0x599/0x5A2 | no (frame content) |
| 6 | G4 | 0xB9A84-0xB9A8C | rxinfo[2] <= rxinfo[0x11] | log 0x9A4, drop that frame | frame (24 <= 30 for the auth - passes) |
| 7 | G5/S4 | 0xB9A8E-0xB9B98 | chip+0x5E selects the window family; rxinfo[4] must be in [0,0x1B] (family A) or [0,0x1B] U [0x40,0x4B] (family B), else default class 0x12 | log 0x9F5 / 0x9EE / 0x3B7+0x9FF, drop | rxinfo[4] is a MAC descriptor field; chip+0x5E is boot config (not read on any recent boot) |
| 8 | S5 | 0xB9B9E-0xB9BC6 | rxctx window record 0xF4B58(rxctx, rxinfo[4]) != 0 -> class index; class object 0x961AE(class) != 0 | log 0x36F / 0x384, drop | rxctx table is runtime state |
| 9 | J-link | 0xB9BEA-0xB9C16 | u32[band+0xE20] != 0 (link/VAP object) and rxinfo != 0 | log 0x1AC / 0xA28 / 0x1B3, drop | boot config (VAP bind) |
| 10 | J-probe bypass | 0xB9C18-0xB9CE8 | FC 0x40 only (probe report) | - | **not the auth** (FC 0xB0 skips it) |
| 11 | Gmgmt#1 | 0xB9CFE-0xB9D06 | rxinfo[8]&0xF0 == 0x10 (class nibble == 1) | log 0x984, drop | boot-constant; delivered g1 id13 frames prove it is 1 |
| 12 | **SPLIT** (the routing decision) | 0xB9D16-0xB9D20 | rxinfo[0x15]&0xC == 8 -> local report path; != 8 -> host route | local path gates (0x6ED/0x6FC) or report | **the per-frame MAC route stamp** - the R1 input |

Everything after the SPLIT (fan-out list 0xB9EBA log 0x84E, per-class resolve 0xB9F14 log 0x85C,
ordinary-route resolve 0xBA07E log 0x8A5, FUN_914CC early return 0x7D7) is on the host-route and is
not "pre-SPLIT". Note that #1/#2/#4/#9/#11 are boot-config (identical evidence on entry and no-entry
boots), #3/#6/#7's rxinfo[4] are per-frame MAC fields, and #8 is runtime - the only plausible W3
candidates for the auth are therefore S4/S5 (window family) or a MAC flag anomaly, none of which has
a counter.

### 11.5 The W1/W2/W3/W4 witness statement

| state | meaning | cleanest read-only witness | does the existing read set decide it? |
| --- | --- | --- | --- |
| **W4** received and dispatched to FUN_8F77C | the forwarder sees the auth | **band0 lastauth ts/seq/SA updates** (now with chip+0x501 = 0x02 confirmed; the only non-content conditions are FC 0xB0/len>0x1D, covered by the on-air precondition) | **YES** - rx_attrib (existing) |
| **W2** received and routed local (SPLIT route==8) | dispatcher never entered | **positive-only**: g1 item[20] delta > 0 (or item[21] on the peer-miss branch), or the 0xBD738 formatter stamp CA 0x171FFC changing. Absence does NOT exclude W2: D2-reject (log 0x6FC), u8[user+0x3D]==3 and alloc failure all suppress the report | **partly** - positive needs the item20/stamp reads (stamp NOT yet read); the negative needs u8[user+0x3D] (NOT yet read) - then only the D2-reject case remains open |
| **W3** received but dropped at a pre-SPLIT gate (#3-#11) | died before the routing decision | **none** - every gate is log-only; no counter exists (11.3) | **NO** - needs the log store (0x117C00 chunk queue, unvalidated) or the FC-keyed counter cave (11.7) |
| **W1** never received/decoded | MAC-level drop (address filter, RX mode, FCS, off-channel) | no family-specific counter (11.3); the cc0/cc1 **delta** over a narrow pre/post window is the only read-only proxy (zero delta => W1, nonzero => at least one PPDU was delivered, auth not attributable); a true W1 witness needs the undecoded SMAC RX filter counters | **NO** - and the current single post-fire values (17/17) cannot be used at all (u8 wrap, 5 h uptime) |

Net: the existing reads decide **W4 only**. The round274-line facts (gate 0x02 + lastauth ZERO)
already prove **not-W4** on that boot. W2 is now *positive-testable* with three extra read-only reads
(stamp, user+0x3D, item20/21); W1/W3 need the cave or the log store.

### 11.6 Probe additions (fold into the poststate extension already in the working tree)

The tree already carries the A14 additions: HI5622_POSTSTATE_G1ID20/G1ID21 (items 20/21),
AUTHGATE_CPU (0x171328/0x171329), BAND0_VAPLIST_CPU (0x15CA18), BAND1_OBJ_CPU + band1 lastauth. The
rows still missing:

| row | CA | phys | width | expected / meaning |
| --- | ---: | ---: | ---: | --- |
| **fmt_stamp** | 0x171FFC (0x171F00 + 0xFC) | 0x40829FFC | u32 | the 0xBD738 local-report rate-limit stamp = 0x41844-clock/0x9C40. 0 = the local-report formatter has not run since init; **changed across the auth window = W2-positive**; compare with band0 lastauth_ts/1000 (same clock/40) for recency |
| **user0_3d** | resolve the user table as the authuser probe does (chip+0x6E8 table, chip+0x6F0 allocator; A8 read count 0x92, stride 0x388, base 0x00126D18); read u32 at user0+0x3C and take byte1 | e.g. 0x407DED54 if base is 0x126D18 (u32 at CA 0x126D54) | u8 | =3 disables the id20 report silently (0xB9E3E); !=3 keeps the item20 witness valid. Read it on the next boot before interpreting item20/21 |
| **cc block (pre/post)** | band0 0x1758B0 / 0x1758B4 / 0x1758BC (print all 12 bytes cc0..ccf); band1 mirror 0x1766D8 / 0x1766DC / 0x1766E4 | 0x4082D8B0 / B4 / BC; 0x4082E6D8.. | 3 x u32 per band | **read twice, seconds apart, around the auth burst**; deltas are the only usable W1 proxy (u8 wrap) |
| (have) item13/3/20/21 | item_array + id*16 + 8 | 0x407D1290 / 1268 / 1300 / 1310 | u32 | host-route / liveness / local-report (id20) / peer-miss (id21) accepted-post counters |
| (have) authgate, band0/1 lastauth, band-VAP counts, class00 type/state/bmp/dest_nibble | - | - | - | as built |

Style/guards unchanged: fail-closed on !windows_programmed; fixed CAs except the item array and the
user object, both bounds-checked (0x00100000..0x0217FD0) before any dereference; aligned u32 reads
only; every unexpected/SKIPPED row prints and is never dereferenced; no writes/posts/locks; no new
module parameter. All five new rows are fixed-CA or one indirect object, so they fold into the
existing poststate block with no new pointer class.

**Immediate reads on the still-up box (no rebuild needed, 2 words):** phys **0x40829FFC** (u32,
fmt_stamp) and phys **0x407DED54** (u32; byte1 = user+0x3D if the user base is still 0x126D18) - plus
a second read of that boot's poststate for the *pre/post* discipline on the next boot. Interpretation:
stamp 0 + user+0x3D != 3 + item20 = 0 -> the route-8-D2-accept report is excluded and only the D2
reject, W3 or W1 remain; stamp != 0 -> a local report was actually attempted recently (W2-positive);
user+0x3D == 3 -> the item20 witness is disabled and W2 must be tested with the stamp or the cave.

### 11.7 If still inconclusive: the FC-keyed counter cave (refined for W1/W2/W3)

The decisive instrument is unchanged (PD9/PD11 discipline: 4-byte register-preserving trampolines into
a cave in the PD4 zero gap, counters in the gap, no re-routing, image retired after the boot), but it
must be **keyed by the MPDU FC byte** so one boot yields the whole ladder for the auth:

| counter | site | what it proves |
| --- | ---: | --- |
| builder entry, FC nibble 0xB0 | 0xBA48A call site (or the builder head 0xB9812-0xB982A where r4 = first frame message; FCptr = 0x40CCE(r4)) | the auth was **decoded into the builder at all** (W1/W3 boundary; zero here with cc1 delta > 0 = W1) |
| Gclass / G4 / S4 / S5 / Gmgmt#1 drops, FC 0xB0 | 0xB9864 / 0xB9A84 / 0xB9AA6 / 0xB9B8C / 0xB9CFE | names the W3 gate |
| SPLIT route, FC 0xB0 | 0xB9D16-0xB9D20 | route==8 -> W2; !=8 -> host-route dispatch |
| dispatch return, FC 0xB0 | after 0x914CC returns (0xB9F98 / 0xBA096) | W4 cross-check (must agree with the snapshot) |

This is the only technique that separates W1/W2/W3 deterministically; the read-only set can only
make W2 positive and W1 weakly negative.

### 11.8 Corrections to the A14 body recorded by this update

1. Section 4 R2 is REFUTED (2026-12-03 live read: authgate 0x02 on a no-entry boot). The A8 round261
   mechanism remains valid only as a deliberate variant.
2. Section 2 row M is refuted for the no-entry mechanism; section 5.3's "gate 0x00" row is dead.
3. Section 5.3's all-zero row "R1-D2-rejected or R3" is now split three ways (route!=8/not-decoded;
   route==8 + D2 reject; route==8 + user+0x3D==3) - only the first would mean W3/W1.
4. Section 4 R1's confidence drops: its discriminator read 0 on the one boot it was measured, which
   is consistent with R1 only under the D2-reject or user+0x3D==3 conditions. R1 is no longer
   "rank 1 by default"; R1/W2 and R3/W3 are now comparably open with W1.
5. The chapter-0 claim "the only wave in the 259-274 series with a captured authgate line is round268"
   is superseded: the 2026-12-03 live read adds a no-entry-boot authgate = 0x02.

---

## 12. 2026-12-03: the log store / chunk queue (read-only post-hoc gate witness)

Scope: decode the CPU0 firmware log store so the Lead can read, post-hoc and read-only, the gate
records the RX path wrote during a fire. Host-only decode of the pinned image; no device access from
this session. The Lead's live values on the no-entry boot (fmt_stamp = 0, user0+0x3D = 4, pair A+B
both correct) are folded in at 12.10.

Read this first (the honest shape of the answer):

* the store object is at CA 0x117C00 (live fw RAM; the file bytes at that CA are init code, so never
  infer the object from the image - read live through the identity window, phys = 0x406B8000 + CA);
* small records (all the RX gate logs) go to a chunk queue, not to the 0x1181CE ring; the ring only
  takes records > 0x80 bytes (the gate records are 0x19/0x21/0x25 = 25/33/37 B);
* the queue is a streaming transport: a full chunk is linked to a transport list and a periodic
  D2H/OAM service (FUN_C6A08 -> FUN_419E8) posts chunks through 0x102760 (group 4, id 0) and clears
  them on success. So a post-hoc read sees only the unflushed tail (current chunk + chunks still in
  the transport list). On a 5 h-live box the fire-era records are only there if the log transport is
  stuck - which the fire's "d2h oam-log: 0 frame(s)" may indicate. If the current chunk and the list
  are both empty, the store cannot be a post-hoc witness and the cave (A14 6.2) or an in-window read
  on a future fire is the fallback.

### 12.1 The store object (CA 0x117C00 = L; phys = 0x407CFC00)

All fields are byte-addressable live fw RAM. Widths below are the widths the code uses.

| field | CA | phys | width | meaning |
| --- | ---: | ---: | ---: | --- |
| L+0x000 | 0x117C00 | 0x407CFC00 | u8 | flush mode: 0 = a full chunk triggers an immediate flush (FUN_419E8); nonzero = the full chunk is linked into the transport list |
| L+0x3D0 | 0x117FD0 | 0x407CFFD0 | u8 | the global log-level byte copied into every record at +0x0A |
| L+0x4EC + 0x14*(idx-1) | 0x1180EC+ | 0x407D00EC+ | 0x14 | the chunk-pool records (see 12.2); idx = 1..N |
| L+0x58C | 0x11818C | 0x407D018C | - | chunk-slot allocator header (FUN_FE5C0 waits on it) |
| L+0x5B4 | 0x1181B4 | 0x407D01B4 | u32 | transport-list head: first node CA (the sentinel value is L+0x5B4 itself = 0x001181B4 = empty) |
| L+0x5B8 | 0x1181B8 | 0x407D01B8 | u32 | transport-list tail node CA (last chunk+0xC) |
| L+0x5BC | 0x1181BC | 0x407D01BC | u32 | CA of the current (open) chunk record, 0 when none |
| L+0x5C0 / L+0x5C4 | 0x1181C0/4 | 0x407D01C0/4 | u32/u32 | the allocator's flood-control time pair |
| L+0x5C8 | 0x1181C8 | 0x407D01C8 | u32 | chunk no-free-slot / fallback counter |
| L+0x5CC | 0x1181CC | 0x407D01CC | u16 | last record seq (dedupe/notify: the store compares rec+6 with it) |
| L+0x5D4 | 0x1181D4 | 0x407D01D4 | u16 | ring-reset notify argument |
| L+0x5CE | 0x1181CE | 0x407D01CE | 0x650 | the big-record ring (records > 0x80 only; NOT the gate logs) |
| L+0xC1E | 0x11881E | 0x407D081E | u16 | ring write offset (valid <= 0x650) |
| L+0xC20 | 0x118820 | 0x407D0820 | u8 | ring record count |

Note: L+0x5B4 (list head next) and L+0x5B8 (tail) and L+0x5BC (current chunk) are the three words
that answer "is there anything in the store".

### 12.2 The chunk record (0x14 bytes; CA = u32[L+0x5BC] or a list node - 0xC)

| field | offset | width | meaning |
| --- | ---: | ---: | --- |
| msg | +0x00 | u32 | CA of the chunk message (a PKTRAM object) - needed for the payload formula (12.3) |
| idx | +0x04 | u32 | 1-based slot index (freed via FUN_419B0 on successful flush) |
| cap | +0x08 | u16 | payload capacity = 600 (0x258) |
| woff | +0x0A | u16 | write offset: where the next record starts; initialised 12 (0x0C) by the normal allocator (so the first record is at payload+12) |
| link1 | +0x0C | u32 | transport-list node: next node CA, or the sentinel 0x001181B4 at the end |
| link2 | +0x10 | u32 | transport-list node: previous tail node CA |

Transport list: append at tail; walk from u32[L+0x5B4] following link1 until the value 0x001181B4.
Chunks are in append (oldest to newest) order; the current chunk (L+0x5BC) is the newest. A record
is valid from payload+woff_initial to payload+woff-1.

### 12.3 The chunk payload (PKTRAM) and the record area

The message data base is FUN_409EA(msg); its formula is decoded from FUN_409EA/FUN_408F8/FUN_40858/
FUN_4088C (0x409EA, 0x408F8, 0x40858, 0x4088C):

    FUN_40858(type)        = type*0x90 + 0x117C28 - 0x360      (type 6..8; DAT_00040870 = 0x00117C28)
    FUN_4088C(type,class)  = FUN_40858(type) + 0x40 + class*0x14
    log message: type 7 (alloc 0x24C = 588 B), class 0
      descriptor = 0x117C28 + 0x90*7 - 0x360 + 0x40 = 0x117CF8
      stride     = 0x25C (DAT_000409B4 = pool base = 0x010030B0, PKTRAM)
      blockidx   = (u8[msg+7]<<4) | (u8[msg+6]>>4)      (FUN_409EA's v4)
      baseidx    = u16[0x117CF8+4] = u16[0x117CFC]      (LIVE read: 0x407CFCFC)
      payload_CA = 0x010030B0 + 0x25C*(blockidx - baseidx)
      payload_phys = 0x401DB0B0 + 0x25C*(blockidx - baseidx)

Header (12 bytes, written at flush time by FUN_40C48): payload+0 = 4 (group nibble 4), payload+1 =
(x&0xF), payload+3 = 0, u16[payload+4] = total length W, payload+6/7 = 0 (so the transport sees a
group 4, id 0 message = the "OAM log"). Records occupy payload+woff_initial .. payload+W-1; their
own lengths are at record+4, so the parser must step by that length (do not assume 25).

### 12.4 The record format

All log wrappers build the same header through FUN_413AC then append their own argument block and
length (verified): 1-arg wrapper FUN_41F90 -> len 0x19 (25 B, arg at +0x14, 0x7E at +0x18);
3-arg FUN_41CDE -> len 0x21 (33 B, args at +0x14/+0x18/+0x1C, 0x7E at +0x20); 4-arg FUN_41C70 ->
len 0x25 (37 B). Fields:

| offset | width | meaning |
| ---: | ---: | --- |
| +0x00 | u16 | magic 0x017E |
| +0x02 | u8 | 1 |
| +0x03 | u8 | 0 |
| +0x04 | u16 | record length (0x19 / 0x21 / 0x25, up to 0x80) |
| +0x06 | u16 | stream seq (from u16[0x171B68]; increments per record) |
| +0x08 | u8 | descriptor byte3 = level byte (e.g. 0x20) |
| +0x09 | u8 | descriptor byte2 = module id (0x38 for the RX-path logs) |
| +0x0A | u8 | the global level byte u8[0x117FD0] |
| +0x0C | u16 | descriptor low 16 bits (packed tag, e.g. 0x0CF8) |
| +0x0E | u16 | LOG ID (e.g. 0xA6A, 0x984, 0x6FC, ...) |
| +0x10 | u32 | timestamp = ~FUN_40DEC() (relative only; same clock for all records in a boot) |
| +0x14 | u32 | ARG 1 (the single argument for the 0x41F90 wrapper) |
| +0x18 | u32 | ARG 2 (multi-arg wrappers) / 0x7E for the 1-arg form |
| +0x1C | u32 | ARG 3 (multi-arg) |
| +0x20 | u32 | ARG 4 / 0x7E for the 3-arg form |

### 12.5 Are the RX gate logs enabled at all? (filter FUN_401A4 - read before trusting a null result)

The wrapper filters every record through FUN_401A4(module, level): log_enabled =
(u8[0x10C0C0+0x30] != 0) && (u8[0x172001] != 0) && (u8[0x172000] != 0) &&
(u8[0x172003+module] >= level). The RX-path gate calls pass a packed descriptor whose byte2 = 0x38
(module 56) and byte3>>4 = 2 (level), e.g. 0x20380CF8. So the four bytes to check live are:

| what | CA | phys | expected |
| --- | ---: | ---: | --- |
| global enable object +0x30 | 0x10C0F0 | 0x407C40F0 | != 0 |
| master enable | 0x172000 | 0x4082A000 | != 0 |
| master arm | 0x172001 | 0x4082A001 | != 0 |
| module 0x38 threshold | 0x17203B | 0x4082A03B | >= 2 |

If any of the first three is 0, or the threshold < 2, the RX gate records are not stored and a null
store read proves nothing (fall back to the cave / a future in-window read).

### 12.6 Parse recipe (python; read(phys,width) = the bench bar0read helper)

    FW = 0x406B8000                    # phys = 0x40000000 + 0x6B8000 + CA                     (fw RAM)
    PK = 0x401D8000                    # phys = 0x40000000 + 0x1D8000 + (CA - 0x01000000)     (PKTRAM)
    L, SENT, POOL, STRIDE, DESCBASE = 0x117C00, 0x001181B4, 0x010030B0, 0x25C, 0x117CF8

    def u8(p):  return read(p,1)
    def u16(p): return read(p,2)
    def u32(p): return read(p,4)
    def fw(off): return FW + L + off                    # a field of the store object
    def pkw(ca): return PK + (ca - 0x01000000)          # PKTRAM CA -> phys

    def payload_ca(msg):
        b6 = u8(pkw(msg) + 6); b7 = u8(pkw(msg) + 7)
        v4 = (b7 << 4) | (b6 >> 4)
        return POOL + STRIDE * (v4 - u16(FW + DESCBASE + 4))   # 0x407CFCFC

    def records(chunk_ca):
        msg = u32(FW + chunk_ca)
        W   = u16(FW + chunk_ca + 0xA)
        pc  = payload_ca(msg)
        data = bytes(read(pkw(pc) + i, 1) for i in range(W))   # or a block read
        out, off = [], 0
        while off + 0x19 <= W:
            if (data[off] | (data[off+1] << 8)) != 0x017E:
                off += 1; continue
            ln = data[off+4] | (data[off+5] << 8)
            if not (0x19 <= ln <= 0x80) or off + ln > W:
                off += 1; continue
            out.append({"ca": pc + off, "len": ln,
                        "seq": data[off+6] | (data[off+7] << 8),
                        "logid": data[off+0x0E] | (data[off+0x0F] << 8),
                        "arg": int.from_bytes(data[off+0x14:off+0x18], "little"),
                        "raw": data[off:off+ln]})
            off += ln
        return out

    # 1) triage words
    head = u32(fw(0x5B4)); tail = u32(fw(0x5B8)); cur = u32(fw(0x5BC))
    print(hex(head), hex(tail), hex(cur), u32(fw(0x5C8)), u16(fw(0x5CC)))
    # empty store: head == SENT (0x001181B4) and cur == 0
    # 2) walk the transport list (oldest -> newest) then the current chunk
    node = head
    while node != SENT:
        print("queued", records(node - 0xC)); node = u32(FW + node)
    if cur: print("current", records(cur))

Sanity checks: cur should be a CA in 0x1180EC..0x1182xx (the chunk pool inside L); the first record
in a chunk should have seq = u16[L+0x5CC] (or one less) and magic 0x017E; a chunk with woff == 12
and no magic is an empty chunk. If payload_ca looks wrong (baseidx not plausible), the fallback is
to scan the PKTRAM log pool: read u16[0x117CFA] (count) and u16[0x117CFC] (baseidx), then read each
block 0x401DB0B0 + 0x25C*(i-baseidx) (600 B) for the magic and parse with the same scanner.

### 12.7 Ordering, wrap and lifetime

* Records append in time order inside a chunk (offset increases); chunks are appended to the
  transport list tail, so walking head -> tail -> current gives oldest -> newest.
* The chunk pool is fixed (idx from the FUN_FE5C0 allocator); on a successful flush the chunk's slot
  is freed (FUN_419B0) and the current-chunk cell is zeroed. So the store is a bounded streaming
  buffer, not a ring of history: the last flush clears everything delivered.
* The >0x80-byte ring at L+0x5CE is a separate path (records > 128 B, e.g. big dumps) and does not
  carry the gate ids. Its offset/count CAs are 0x11881E/0x118820 (exactly the addresses the earlier
  lanes called "L-off/L-cnt" - they were right about the address and wrong about which records go
  there).
* If the D2H log transport is stuck (post 0x102760 keeps failing), chunks stay in the list and the
  list can hold the oldest unflushed records - the best case for a post-hoc read.

### 12.8 Expected log IDs for the auth intake (what a hit would mean)

| id | gate | site | arg (record +0x14) | reading |
| ---: | --- | ---: | --- | --- |
| 0xA94 | G2 chip resolve | 0xB97B6 | - | band descriptor/chip missing |
| 0xA4E | G1 RX context | 0xB97FC | - | u32[chip+0x1A00] == 0 |
| 0xA65 | first frame message NULL | 0xB9888 | - | - |
| 0xA5D | Gsel forward-prep fail | 0xB9844 | - | fwd-flag frame prep failed |
| 0xA6A | Gclass drop-all | 0xB98A2 | class nibble | class 0/3 - drops every frame of the descriptor |
| 0x5AC / 0x599 / 0x5A2 | G3 normalize / route 4,0xC | 0xB9A5E / 0xBA1AC / 0xBA1B8 | - | length/route form anomalies |
| 0x9A4 | G4 header-len > frame-len | 0xB9AE8 | rxinfo[2], rxinfo[0x11], class | frame-content reject |
| 0x9F5 / 0x9EE / 0x3B7 / 0x9FF | S4 window family reject | 0xB9AA6 / 0xB9B3E / 0xB9B5E / 0xB9B66 | rxinfo[4] | MAC window-field reject - a W3 candidate |
| 0x36F | S5 window record missing | 0xB9B8C | band, rxinfo[4] | rxctx table miss - a W3 candidate |
| 0x384 | S5 class object missing | 0xB9B86 | class index | class table anomaly |
| 0x1AC / 0xA28 / 0x1B3 | J-link VAP/link object | 0xB9BF6 / 0xB9C04 / 0xB9C0C | - | band+0xE20 / rxinfo NULL |
| 0x984 | Gmgmt#1 class != 1 | 0xB9D10 | class nibble | would drop every mgmt frame (not expected: id13 frames exist) |
| 0x6E5 / 0x686 | local path rxinfo NULL | 0xB9D2C / 0xB9D6C | - | route-8 path |
| 0x6ED | local Gmgmt#2 | 0xB9D14 | class | route-8 class check |
| 0x6FC | local D2 reject | 0xB9EA2 | rxinfo[0x15]>>4 | route==8 but D2 != 0x40 - the surviving "R1 without report" case |
| 0x68E | local class NULL | 0xB9D86 | - | - |
| 0x629 / 0x62F / 0x63A / 0x660 | local formatter/consumption | 0xB9DEE / 0xB9E2E / 0xB9E8E / 0xB9E6C | - | report path ran |
| 0x249 / 0x251 / 0x260 / 0x270 | 0xBD738 internals (payload odd / class NULL / rate-limited / logged) | 0xBD74A-0xBD824 | - | report formatter diagnostics |
| 0x84E | fan-out list empty | 0xB9ED0 | band | would silence all frames |
| 0x85C | fan-out class resolve NULL | 0xB9F18 | class index | - |
| 0x8A5 | ordinary-route class NULL | 0xBA088 | rxinfo[6] | - |
| 0x822 | dispatch (0x914CC) failed | 0xBA078 / 0xB9FA2 | err | - |
| 0x761 | builder returned nonzero | 0xBA492 | err | builder top-level failure |
| 0x48C / 0x497 / 0x49F / 0x4B3 | tail post gates | 0xBA0DC / 0xBA11A / 0xBA138 / 0xBA18C | - | post-dispatch (A12 territory) |

For the auth-drop question the high-value hits are 0x9F5/0x9EE/0x36F/0x9A4 (W3, pre-SPLIT), 0x6FC
(route-8 + D2 reject = R1's surviving form), 0x984/0xA6A (class - should be absent because the same
boots deliver g1 id13 frames), and the absence of any of them in the auth window while records do
exist = the frame never reached the builder (W1) or the store was flushed.

### 12.9 What this read can and cannot prove

* A hit names a gate and its frame-specific argument -> that is a W3 (or R1-D2) separator on the spot.
* A null store (empty list, empty current chunk, or the filter disabled) proves nothing: the store is
  streaming and filtered, so absence is not evidence.
* The records are global, not per-frame: attribute by the auth window (timestamp/order) and the
  on-air precondition, not by frame content.

### 12.10 The Lead's 2026-12-03 live values folded in

* fmt_stamp (CA 0x171FFC) = 0: the 0xBD738 local-report formatter has not run since init on that
  boot -> W2 in its report-producing form is excluded for the whole boot.
* user0+0x3D = 4 (not 3): the id20 report was not disabled by the user-state condition, so the
  item20/21 = 0 reading is a real "no local report", not a disabled witness.
* Combined with item20 = item21 = 0: no split-8 local report was generated. R1/W2 therefore survives
  only as the D2-reject form (route==8, rxinfo[0x15]&0x70 != 0x40 -> log 0x6FC, no report) - which
  the log store, if it holds the fire records, would name directly.
* pair A + pair B both = 0x00000200/0x68693501: the MAC address-filter/chain-programming hypothesis
  for the no-entry variance is refuted; the intake failure is not a missing address entry.
* b0 mode+0x50 = 0xf3bd027b (no-entry) vs 0xf3bf037b (entry, round259): the words differ in byte1
  (0x02 vs 0x03, bit0) and byte2 (0xbd vs 0xbf, bit1). This is a MAC chain/pipeline mode word; its
  bits are not decoded ([U]) and it is a candidate per-boot state byte - record it on every future
  boot (rx_attrib prints it) and correlate entry vs no-entry before giving it meaning.
* After these: the surviving classes are W1 (never decoded), W3 (pre-SPLIT gate), and W2-D2-reject.
  The log store read (12.8) is the cheapest read-only separator for all three; the cave (A14 6.2) is
  the decisive one.

### 12.11 Corrections to the earlier A14 text

1. A14 section 6.1 said the 25-byte gate records go to "the chunk queue at object base 0x117C00
   (+0x5BC current chunk, +0x5B8 linkage)". That is right, and this section fixes the exact
   semantics: +0x5B4 is the list head, +0x5B8 the tail, +0x5BC the current chunk (a CA, not an
   offset), chunk = L+0x4EC+0x14*(idx-1), records in a PKTRAM message payload, payload =
   0x010030B0 + 0x25C*(blockidx - u16[0x117CFC]).
2. The earlier lanes' "L-off 0x407D081E / L-cnt 0x407D0820 / ring 0x407D01CE" are the big-record
   ring, correctly addressed but not the gate-record store; A8's failed ring decode is fully
   explained.
3. The store's records are filtered (12.5) and streamed (12.7): a null read must be interpreted with
   those two checks first.
