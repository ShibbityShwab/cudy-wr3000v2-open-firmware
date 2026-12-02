# C1 - the info[+6] forward-flag writer, the CRX gate, and the SMAC RX ISR path end-to-end

**Agent:** c1-flag-writer (Track C-1, task-5). **Date:** 2026-12-02. **Mode: HOST-ONLY static decode.**
No router contact, no fire, no git, no edits outside this directory.

**Inputs (pins):**
- pinned vendor firmware /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
  (928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b;
  **CA = file offset + 0x40000**; CPU0 image = file 0x0..0xD7BC3, SMAC ITCM = file
  0xD7BC4..0xE252B, SMAC DTCM = file 0xE252C..0xE2C97).
- pre-built decompile dump /home/shibbityshwab/fwruntime/dump.c (122,708 lines); the vendor
  module dump was not needed for this track's answer.
- independent disassembly: rizin (Thumb/ARM, -m 0x40000), binutils
  arm-none-linux-gnueabihf-objdump on a sliced CPU0 image, capstone 5.0.7
  (.provision-venv/bin/python) for the SMAC image at base 0.
- prior lanes re-read and re-derived where possible: [wifi-smac-rev](../../../wifi-smac-rev/),
  [rxdisp2](../../../rxdisp2/), [wifi-rx-crx-gating](../../../wifi-rx-crx-gating/),
  [wifi-rx-mac-delivery](../../../wifi-rx-mac-delivery/), [wifi-rx-smac-complete](../../../wifi-rx-smac-complete/).

Grades: **[V]** re-derived here from the pinned image with a named command; **[V*]** committed
prior-lane datum (cited, not re-assumed silently); **[I]** inference; **[U]** needs a device
read / unresolved. No vendor bytes are reproduced below: addresses, offsets, mnemonics, small
instruction windows and derived values only.

---

## 0. THE ANSWER (one paragraph)

**There is no per-frame forward flag produced by the SMAC or by any hardware descriptor that
the CRX builder copies into info[+6]: the writer is the CPU0 firmware's own CRX builder
(0xB9780) at exactly two byte stores - 0xB9BDA (class default, info[6] = *FUN_000961ae(class))
and 0xB9F8C (management-frame per-VAP override, info[6] = *FUN_000fe578(0, chip[2+idx])),
executed immediately before the delivery function FUN_000914CC is called. The G7 gate at
0xBA0FC/0xBA134 only validates that this software-written value is a resolvable destination
index (0..0x12 into the table at CA 0x170E08 via 0xBC524); a node reaches that loop only if
FUN_000914CC already decided to append it to the forward list (append site 0x91966/0x9196A,
gated on the stack flag at sp+0x19). Therefore info[+6] is *downstream* of the host-delivery
decision and cannot be what is clear for auth but set for probes; a frame that is dropped
upstream never reaches the gate at all.** The SMAC's own RX-complete path
(smac_rx_complete_2g/5g_isr ITCM+0x2A98/+0x2980 -> per-user ring DTCM 0x129A8 -> callback
table DTCM 0x13674 slot 0 -> FUN_00004DA0) is **SMAC-private**: CPU0's image never names the
ring (0x4129A8), the slot pointer (0x41366C) or the callback table (0x413674), and the path
terminates in the SMAC's response/ACK TX builder. Its decisive gate
(u8[per-link+0x115]==1 -> spin 5000 -> return; u32[per-link+0x40]==0 -> return) is therefore
**not on the host-delivery path**: +0x115 is written to 1 once at boot (CPU0 CA 0xD3BF2
stores u16 0x0100 at per-link entry+0x114), no writer of 0 exists in either image, and
+0x40 has **no writer in either image**, so the SMAC can never ACK a received unicast frame -
which explains the client's auth timeouts, but not the missing host delivery. The Mode-B
asymmetry must be decided either upstream (MAC RX address admission, and/or the RX descriptor
fields the builder reads at Gclass 0xB9864 / Gsel 0xB9816 before any software byte is written)
or inside the management-frame forwarding chain FUN_000914CC -> 0x8F77C (which has an
auth-specific block at 0x8F874), never at info[+6] itself.

---

## 1. Re-verified: the CRX builder gate G7 ([V])

Function FUN_000b9780 (Thumb entry 0xB9781) is the per-frame CRX builder. The gate that the
mission brief calls info[+6] is the *second* loop of the builder (the one that builds and posts
the group-1/id-13 D2H management-RX message). Exact instructions, re-derived from the pinned
image:

| CA | instruction | reading |
| ---: | --- | --- |
| 0xBA0B6 | ldr r3,[sp,#0x60] ; add r7,sp,#0x60 ; cmp r3,r7 | loop head over the forward list L2 at sp+0x60 |
| 0xBA0C0 | bl 0x1024ea | pop a frame message node from L2 |
| 0xBA0C6 / 0xBA0CE | bl 0x409ea / bl 0x40cba | node payload resolver (12-byte header) / info = payload+0xC |
| 0xBA0F8 | ldrh.w fp,[r0,#0x11] | frame_len = u16[info+0x11] |
| **0xBA0FC** | **ldrb r0,[r0,#6]** | **idx = u8[info+6]** |
| 0xBA0FE-0xBA104 | add r2,fp,#0x30 ; uxth ; str r2,[sp,#0x10] | total = frame_len+0x30 (+0xC header later) |
| 0xBA108 | bl 0xbc524 | dest record = 0xBC524(idx) |
| 0xBA110-0xBA118 | add r1,r2,#0xC ; cmp r1,#0x680 ; bls | G8 cap; failure logs 0x497 and bumps dev+0xCC5 (0xBA128-0xBA12E) |
| **0xBA134** | **cbnz r0,0xba144** | **if the dest record is NULL -> 0xBA136-0xBA13E log 0x49F, free the node** |
| 0xBA144-0xBA172 | header writes | group nibble 1, id 13, total=frame_len+0x3C, dest bytes from the record |
| 0xBA174 | bl 0x4bdce | copy the MPDU |
| 0xBA17A | bl 0x102760 | firmware hcc_msg_tx -> D2H |

Dest resolver FUN_000bc524 ([V], re-derived): bound idx <= 0x12 (0xBC53E/0xBC540);
base = CA 0x170E08 (literal at 0xBC564); dest = u16[base+0x6FC] + u32[base+0x650+4*idx]
(0xBC54A-0xBC558). idx==0 passes the bound but the table lookup can still return NULL -> the
0x49F drop. This part of rxdisp2 G7 is confirmed exactly.

**Important naming distinction.** The builder contains a *second*, earlier per-frame bit that
rxdisp2 also called a forward flag: at 0xB981A-0xB9832 it reads u8[0x40CCE(first_node)-0x1F]
(= node payload+0x1D; the byte 0x1F before the frame data) bit6 into r7, and the high nibble of
u8[frame_data-0x1D] (payload+0x1F) into the class nibble. The bit6 selects the *list-preparation
route* (0xB9834: set -> 0xB2CF4 forwarded-chain prep, fail log 0xA5D; clear -> append the single
node [chain-4], log 0xA65 if NULL) and the class nibble must be 1 or 2 or the whole list is
dropped at 0xB9864 with log 0xA6A and **no counter**. These two descriptor bytes are upstream,
hardware/descriptor-authored fields; they are read *before* the builder rewrites the node's
48-byte info block. They are distinct from the software-written info[+6] that G7 consumes.

---

## 2. The writer of info[+6] - two CPU0 firmware store sites ([V])

The builder rewrites each frame node's descriptor area before the G7 loop: 0xB98EA zeroes a
48-byte block at sp+0x30; 0xB98F8-0xB9A56 fills it from the node's descriptor; **0xB9A56
FUN_000c1e44(info, 0x30, sp+0x30) copies it over info** (signature verified on 0x40C70:
(dst, len, src)); 0xB9A80 calls the normaliser FUN_00101d56(info,node). Only *after* that does
the builder write info[+6]:

**Site A - class default (all surviving frames), CA 0xB9B7C / 0xB9BDA:**
0xB9B7C bl 0x961ae (class in r9; default class 0x12 = management, or the class remapped by
FUN_000f4b58(chip_rxctx, frame_type_byte, &obj) from u8[info+4]); 0xB9BD6 ldrb r3,[r0] ;
**0xB9BDA strb r3,[r5,#6]** with r5 = info = FUN_00040cba(node).

**Site B - management per-VAP override, CA 0xB9F84-0xB9F8C (and the clone twin before the
second 0x914CC call site at 0xBA092):**
0xB9F76 FUN_00040cba(node) -> info in [sp,#0x14] ; 0xB9F86 ldrb r3,[sb] ;
**0xB9F8C strb r3,[r2,#6]** with r2 = info, sb = FUN_000fe578(0, u8[chip+2+idx]) = the per-VAP
object ; 0xB9F90 add r2,sp,#0x60 ; 0xB9F92 bl 0x914cc(node, vap, &L2).
The multi-VAP clone route (0xB9FE8-0xBA07C) first copies the original 0x30-byte info
(0xBA022-0xBA02A) and the MPDU (0xBA058-0xBA062) into a clone node, then jumps to the same
0xB9F84 site-B write before 0xBA092 bl 0x914cc. **Both calls of FUN_000914CC in the image are
inside 0xB9780 (rizin axt: 0xB9F92 and 0xBA092) and both are immediately preceded by the
site-B store.**

**Lookup helpers ([V]):**
- FUN_000961ae(class) is a two-instruction tail call: mov r1,r0 ; movs r0,0 ; b 0xfe578.
- FUN_000fe578(0,class) returns u32[obj + 4*(class+0x18C)] + u16[obj+0x6DC]
  (0xFE59C-0xFE5B4; the same field arithmetic is the Ghidra dump line 115267 site). So the
  first byte of that object is the RX user / class index that becomes info[+6].
- The management branch is entered only when the class-default byte equals 0x12 (0xB9EE2
  region: ldrb r3,[r5,#7] (channel was stored at info+7 earlier at 0xB9A7A) then the class
  compare in the decompiled block if (*(char *)(info+6) == 0x12)). For an AP/mgmt frame the
  site-B per-VAP value overwrites the site-A class value.

**Consequence.** info[+6] is a destination-module index (0..0x12), not a boolean and not a
copy of a received-frame field. The gate can only fail if FUN_000bc524 cannot resolve the
index (out of range or table hole); it is not the drop decision.

---

## 3. What actually decides host delivery (the layer info[+6] sits under) ([V] + [I])

Per management frame node (mgmt class 0x12), inside 0xB9780:

1. **Per-VAP eligibility loop** 0xB9EE2-0xB9F6C: iterate idx < u8[chip+0x12] (VAP count);
   FUN_000fe578(0, u8[chip+2+idx]) gives the VAP object.
   - *Probe requests* are special-cased: frame[0] & 0xFC == 0x40 (0xB9F32) requires
     vap[4]==2 with vap[0x10]==channel (0xB9F38-0xB9F44) **and** vap[0x0E]!=0 (0xB9F46), or
     the STA-role variant checks (0xB9F4E-0xB9F6C); otherwise this VAP is skipped.
   - *Every other management frame* (including auth 0xB0) is eligible unconditionally.
2. **Site-B write + FUN_000914CC** (0xB9F84-0xB9F92). FUN_000914CC is the per-frame delivery
   decision: it resolves FUN_000961ae(u8[vap]) and [vap+0x4B8] and drops (return 100, log
   0x7D7) if either is NULL (0x91506-0x9150E). For management frames it takes the 0x918E2
   branch, tests the VAP subtype mask u16[vap+0x188] against frame[0]>>4 (0x918EC-0x91904;
   sets info[5] |= 0x20 when the subtype bit is set), optionally calls the per-frame callbacks
   at [0x1747C4 + k*4 + 0x320] (0x9190C-0x91928), then calls
   **FUN_0008f77c([vap+0x4B8], vap, node, &forward_flag)** at 0x91938-0x91942.
3. **The forward flag is a stack byte at sp+0x19**: initialised 1 at 0x914EE/0x914F0, cleared
   at 0x91568 and by the callee, set 1 again at 0x91802.
4. **Append to the host list L2 at sp+0x60** only at 0x9195E-0x9196A:
   ldrb r3,[sp,#0x19] ; cmp r3,#1 ; ldr r1,[sp,#0x14] ; mov r0,r6 ; bl 0x102662.
   If FUN_0008F77C returns non-zero the node is freed and logged 0x7F8.
5. Back in 0xB9780: after L1 (sp+0xA0) is drained the builder checks L2 (sp+0x60) non-empty
   (0xB9874-0xB987A), calls FUN_0004c9b4(channel,6), then runs the **G7 loop** 0xBA0A0+.
   So the 0x49F gate can only fire for nodes FUN_000914CC already selected.

FUN_0008f77c is the management-frame processor (a large function, CA 0x8F77C). Its
frame-type-specific content matters for the bench question because it can consume a frame and
clear the forward flag:
- entry-condition: u8[FUN_000581c8()+0x501] bit1 must be set (0x8F7FE-0x8F806) for the
  **auth-specific block** to be considered;
- auth block 0x8F874: requires frame[0]&0xF0==0xB0 (0x8F874-0x8F87C) and
  u16[info+0x11] > 0x1D (0x8F87E-0x8F884); it caches the SA (frame+0xA..+0xF) and sequence
  words in the per-band context at +0x1AC4/+0x1ACA..+0x1ACF/+0x1AC8/+0x1AD0
  (0x8F888-0x8F954), and if the same SA arrives within a 0x1387 window with matching sequence
  it **clears the forward flag, frees the node and returns** (0x8F994-0x8F9B8);
- otherwise if no peer entry exists for u16[info+0x13] the frame falls into the generic path
  0x8F82E; unicast addr1/addr3 (0x8F82E-0x8F832), broadcast ff:.. (0x8F836-0x8F856) and
  probe (frame[0]&0xF0==0x40, 0x8F85A-0x8F864) route to 0x8FAC8; other multicast routes to
  0x8F0CC.

So the *frame-type-specific* drop opportunities are in FUN_0008F77C (auth block + VAP/peer
state) and in the VAP eligibility loop; probes and auth differ there, but **neither has
anything to do with info[+6]**.

---

## 4. The SMAC RX-complete ISR path - decoded end-to-end, and it is not the host path ([V])

### 4.1 The ISR and the per-user ring

smac_rx_complete_2g_isr = ITCM+0x2A98 (event slot 0x24), smac_rx_complete_5g_isr = ITCM+0x2980
(slot 0x30). 2G body (re-derived, /tmp/smac_itcm.bin base 0):

| ITCM | instruction | reading |
| ---: | --- | --- |
| 0x2A98-0x2AB8 | movw r4,0x18B0 / movt r4,1 ; movw r5,0x29A8 / movt r5,1 | band ctx 0x118B0, ring object 0x129A8 |
| 0x2AB8 | ldrb.w r2,[r4,#0xED] | per-band callback/user index |
| 0x2ABC | ldrb.w r1,[r5,#0x8F0] | ring cursor |
| 0x2AC0-0x2AE6 | cursor scan (cursor+1)&7, slot r3 = r5 + 0x6C*k, status ldrb [r3+0x525], loop while !=1 | find a completed per-user slot in the 8-slot ring at 0x129A8 (stride 0x6C) |
| 0x2AE8-0x2B22 | fallback slot, fill status words and str r6,[r5,#0xCC4] (0x2B18) | publish the per-band current slot pointer at 0x1366C+4*band |
| 0x2B26 | add r3,r5,r2,lsl #2 ; ldr.w r3,[r3,#0xCCC] | callback = u32 at 0x13674+4*index (= ring object +0xCCC) |
| 0x2B30-0x2B32 | ldr r0,=0x1199C ; blx r3 | call the per-band RX callback with the band frame/response context |

Init fills callback slot 0 with 0x4DA1 (movw r0,0x4DA1 at 0x9D2C, str.w r0,[r2,#0xCCC] at
0x9DA6; the surrounding stores at 0x9D5A-0x9DA2 fill other SMAC-private tables). So the ISR's
only meaningful action is **calling FUN_00004DA0(band_ctx)**.

### 4.2 FUN_00004DA0, the response/ACK builder ([V])

| ITCM | instruction | reading |
| ---: | --- | --- |
| 0x4DA0-0x4DB4 | prologue ; r8=0x129A8 ; r7=u8[r0] (band) ; ip=u32[0x1366C+4*band] | per-band slot from 4.1 |
| 0x4DB8/0x4DBA | cmp r1,0 ; bne 0x4FAE | r1 != 0 -> bare return |
| 0x4DD4-0x4DFE | read MAC base from [ctx+0x7AC], ldr r5,[mac+0x14] (RX status word), split into ctx+0x228..0x22C | status decode; ctx+0x22A = (status>>1)&0x1F = frame-type code |
| 0x4E02-0x4E0C | mark slot [ip+0xD]=1 ; bl 0x102C(ip+0x10,8) | slot in use |
| 0x4E10-0x4E30 | type code 7 -> 0x4924 ; 8 -> 0x4E54 ; 2 -> log 0x860 ; other -> log 0x865 | **the unicast response path is type code 8** |
| **0x4E62-0x4E66** | ldr.w r7,[r8,#0xCC4] ; ldr.w r3,[r3,#0x980] | **per-link entry = u32[0x12230+4*band] = 0x16480 / 0x16598** |
| **0x4E6A-0x4E78** | ldrb.w r5,[r3,#0x115] ; adds r6,1 ; cmp r6,0x1387 ; it ls; cmpls r5,1 ; beq 0x4E6A | **spin up to 5000 (0x1387) polls while u8[entry+0x115]==1** |
| **0x4E7A-0x4E7C** | cmp r5,0 ; bne.w 0x4FAE | still blocked -> bare return (no transmit) |
| **0x4E80-0x4E82** | movs r2,1 ; **strb.w r2,[r3,#0x114]** | SMAC-busy = 1 |
| **0x4E86-0x4E88** | **ldr r0,[r3,#0x40]** ; str r0,[r4,#0x10] | **staged TX descriptor device address from per-link +0x40** |
| **0x4E8A-0x4E8C** | cmp r0,0 ; beq.w 0x4FAE | NULL +0x40 -> bare return |
| 0x4E90-0x4EAC | [band MAC +0x20] set, [ip+8]=1, bl 0x43EC | stage TX: MAC-enable word; fetcher FUN_000043EC converts the 92-byte device descriptor at [ctx+0x10] into the SMAC TX descriptor |
| 0x4EB4-0x4F26 | descriptor field build, str [band MAC +8] | response descriptor metadata |
| 0x4F72-0x4F76 | ldr r1,[r4,#0x10] ; str r1,[r4,#0x14] | hand the staged descriptor to the MAC object |
| 0x4F78-0x4FAA | bl 0x102C x2 (ctx+0x48 len 0x28 ; ip+0x44 len 0x28) | commit response context (0x102C is the same block copy used elsewhere) |

Type code 7 goes to 0x4924 (which reads [entry+0x44] at 0x4ACE - the aggregate/BA analogue),
type 8 is the plain unicast response path. **The gate is exactly as wifi-smac-rev said:
u8[entry+0x115]==1 -> 5000-poll block -> return; u32[entry+0x40]==0 -> return; when it does
proceed it sets u8[entry+0x114]=1 and consumes u32[entry+0x40].**

### 4.3 The per-link field writers - census ([V])

Both images were scanned for stores whose destination is a mainline per-link field (SMAC:
capstone 5.0.7 linear Thumb sweep of the ITCM slice, 14,487 insns incl. skipdata; CPU0: every
use of the SMAC-DTCM constants enumerated by exact 32-bit value search, then objdump of each
use; neighborhood scan of all 8 SMAC [ctx+0x980] entry-pointer loads).

| field | writers found | evidence |
| --- | --- | --- |
| u8[entry+0x115] (block) | **exactly one, at boot: =1** | CPU0 0xD3BE6 block: r2 = 0x118*band + 0x416480; mov.w r3,0x100 ; **strh.w r3,[r2,0x114] at 0xD3BF2** -> +0x114=0, +0x115=1. SMAC image: **zero** stores with displacement 0x115 in the whole sweep. CPU0 image: no other reference to the per-link base stores it, and the published pointer dev+0x698 = &entry+0x115 (0xD3C02-0xD3C0A) is never loaded by CPU0 code (objdump: offset 0x698 appears only as log-id immediates at 0x42876/0x814EE/0xA81C6 and as a ldrh on an unrelated object at 0xC4C0A). -> **no writer of 0 in either image; the SMAC response path is permanently blocked** |
| u8[entry+0x114] (busy) | boot writes 0 (same u16 0x0100 store); SMAC writes 1 at 0x4E82 (FUN_4DA0) and writes **0** at 0x3FF2 (teardown function at ITCM 0x3FC4, the if u8[+4]!=1 && u8[+5]!=1 clear path); CPU0 publishes &entry+0x114 into dev+0x694 (0xD3BFE-0xD3C06) | refinement of wifi-smac-rev 0.1, which named only the two =1 sites: site 0x3FF2 is a 0-writer |
| u32[entry+0x40] (staged TX descriptor) | **NO writer in either image** | CPU0: only publishes &entry+0x40 into dev+0x688 at 0xD3BFA; dev+0x688 is never loaded by CPU0 code (same objdump census) and the four 0x416480 literal users are the SMAC image-load path (0x46DE0/0x46DE4), the per-user-slot clear (0x5E98C-0x5E99A, stores 0 at entry+4*idx, idx<=0xF), the +0x116 interval write (0xA3B9E-0xA3BA8), and the boot init 0xD3C5C. SMAC: 8 [ctx+0x980] entry loads (0x23BE,0x3CCE,0x3FEE,0x4ACA,0x4E66,0x534E,0x5956,0x6304); the only entry-derived stores in those windows are strb [entry+0x114] at 0x3FF2/0x4E82; global store census to displacement 0x40 has 4 sites (0x1292, 0x37B4, 0x5302, 0x6872), none of which has a per-link-entry base (0x534E/0x6304 loads occur after them). -> **our boot leaves +0x40 = 0, and even a fire that clears +0x115 only reaches the second abort** |
| u8[entry+0x116] (interval) | CPU0 writes it at 0xA3BA8 (from a SMAC H2D/beacon path byte); SMAC only reads it (FUN_00002234) | cross-check of wifi-smac-rev; not re-derived beyond the writer site |

### 4.4 CPU0 never touches the SMAC-private RX path ([V])

Exact 32-bit value search over the CPU0 image (0x40000..0x117BC3):
0x4129A8 (ring) 0 hits, 0x413674 (callback table) 0, 0x412ECC 0, 0x41366C (per-band slot
pointer) 0, 0x41322C 0, 0x417800/0x417C00 (SMAC stacks) 0. The only SMAC-DTCM constants CPU0
actually names are the shared contract block **0x416400 (2 sites), 0x416404 (1), 0x416480 (4),
0x4166B0 (1), 0x416800 (1)** plus the SMAC boot window base 0x410000 (3 sites in the
image-load/init path). The wifi-smac-rev list of CPU0 DTCM literals is therefore right in
substance but incomplete: 0x416404 is a fifth named constant, and the statement that the
per-user ring is SMAC-private is now backed by an exact-value census, not an inference.

**Conclusion:** the SMAC RX-complete ISR path is a closed SMAC-local loop (hardware RX status
-> per-user slot -> FUN_4DA0 -> response/ACK TX). It does not hand frames to CPU0 and cannot
be the source of the host-delivery asymmetry.

---

## 5. The actual host-delivery intake on the CPU0 side (what to read next) ([V] + [U])

The CRX builder's input is a group-2/id-3 firmware message built by the per-band producer
FUN_000b53a4 (re-derived here; Ghidra merged it into the 0xB52F0 body, so disassemble 0xB53A4
directly):

- 0xB53A4-0xB53B4: ldr r3,[r0,#0x2A0] ; ldr r3,[r3,#0xE8] ; lsls r3,0x1D ; bmi return -
  per-chip state gate.
- 0xB53B6-0xB53C4: clear a stack word, **ldrb r3,[r0,#0xCC0] ; adds 1 ; strb [r0,#0xCC0]**
  (the band0 +0xCC0 producer-entries counter that the rxdisp2 counter ladder reads at phys
  0x4082D8B0).
- 0xB53CC-0xB53D8: bl 0xB084C(dev+0x348, &desc, 3) - pull a completed RX descriptor from the
  per-band ring at dev+0x348.
- 0xB5402-0xB5414: translate the descriptor address (0xB0C88), r7 = desc-8, unlink the 8-byte
  list header from the per-band PPDU list (0xB2BD8(dev+0x66C, r7)).
- 0xB5418-0xB5424: [dev+0x2A0]->+0xE4 = 4 (status handshake), bl 0x102822(0x14,6) alloc the
  g2/id3 message; on alloc failure logs 0x257/0x2C1 and bumps **dev+0xCCE** (0xB543A-0xB5442).
- 0xB545E-0xB5492: fill the message: u8[hdr]=2 (group), u8[hdr+6]=3 (id), u8[hdr+7]=band,
  u8[hdr+1] high nibble = u8[dev] (dest), u8[hdr+2]=u8[dev+2], u8[hdr+3]=0x12,
  **u32[payload+0x14]=dev**, u8[payload+0x13]=1, **u32[payload+0xC]=frame chain**,
  u8[payload+0x1D]=band; bl 0x102760 post (failure logs 0x275, bumps dev+0xCCE).
- Two per-band entry stubs tail-call the producer: **0xB54BC** ldr r3,=0x180814 ;
  ldr r0,[r3,#0x1C] ; b 0xB53A4 (band 0) and **0xB54C8** ... ldr r0,[r3,#8] ; b 0xB53A4
  (band 1). CA 0x180814 is a global per-band device-object table (the same table is read by
  the other per-band halve stubs at 0xAE480/0xAE48C and 0xB0C38/0xB0C44).

**What is still unknown here [U]:** how those two tiny stubs are invoked. A full 32-bit search
of the entire firmware file (both halves) finds **no stored pointer** equal to 0xB53A4/
0xB53A5/0xB54C2/0xB54C3/0xB54CC/0xB54CD (and none with the +0x40000 load-base variant), and no
movw/movt construction of them either. The RX-completion handler is therefore registered by a
computed/relative mechanism (or is reached through a jump table of relative offsets) - the open
item the DECODE-PLAN Track-C called the vector-table registration code. Track C-2 owns the
intc/vector registration; the exact stub addresses and the device table above are the entry
points it needs.

---

## 6. What this changes for Mode B (mechanism ranking)

| layer | decoded fact | grade | relation to the auth-drop |
| --- | --- | --- | --- |
| info[+6] (G7) | firmware-written destination index, written at 0xB9BDA/0xB9F8C, gate at 0xBA134 only rejects unresolvable indices; nodes arrive only from the already-selected forward list (append 0x91966) | [V] | **not the discriminator**; cannot be clear for auth, set for probes |
| SMAC response gate (+0x115/+0x40/+0x114) | FIFO: +0x115=1 from boot, no 0-writer; +0x40 never written; FUN_4DA0 always returns at 0x4FAE | [V] | explains **no over-the-air ACK** (client auth retries/timeouts); not host delivery |
| SMAC RX ISR path | SMAC-private ring/callback; CPU0 never names 0x4129A8/0x413674 | [V] | cannot carry frames to the host |
| descriptor Gsel/Gclass (0xB9816/0xB9864) | bit6 of payload+0x1D selects forward-list prep; high nibble of payload+0x1F must be 1 or 2 else whole list dropped (log 0xA6A, no counter) - descriptor/hardware-authored bytes | [V] instruction / [I] origin | an upstream, frame-type-dependent drop candidate **before** any software flag |
| mgmt forwarding chain | per-VAP eligibility (probes special-cased) -> FUN_000914CC (drop if [vap+0x4B8] or class object NULL, log 0x7D7) -> 0x8F77C (auth block 0x8F874 with SA/time duplicate suppression, flag clear at 0x8F994/0x8FA16) -> append at 0x91966 | [V] code / [I] runtime | the only *decoded* per-subtype host-forward drop logic; auth is treated differently from probes here |
| MAC RX address admission | Track B; unicast auth needs the MAC address-filter match, broadcast probes bypass it | [V*] prior lanes | the leading upstream candidate if no frame record is produced |

**The one-sentence position:** info[+6] and the SMAC +0x115 gate are provably *not* why the
unicast auth is missing from the host; if the frame record is produced the firmware forwarding
chain has an auth-specific consumption path (0x8F77C/0x8F874) that probes do not take, and if
it is not produced the break is upstream at MAC admission or the RX descriptor fields feeding
Gclass/Gsel.

---

## 7. Decisive next technique (read-only, host-visible; no fire of a message)

Two independent handles exist without touching a device write:

1. **Differential counter pass (best first step).** On one boot with the pinned client, do two
   separated bursts - (a) probe-only burst, (b) unicast-auth burst - and read the band-0
   device object counters at their host-visible phys addresses (firmware-RAM window
   phys = 0x40000000 + 0x6B8000 + CA; band0 dev = CA 0x174BF0 -> phys 0x4082CBF0):

   | counter | CA | phys | meaning |
   | --- | ---: | ---: | --- |
   | dev+0xCC0 | 0x1758B0 | 0x4082D8B0 | producer invocations (0xB53C4) |
   | dev+0xCC1 | 0x1758B1 | 0x4082D8B1 | CRX descriptor decoding started (0xBA240-0xBA248) |
   | dev+0xCCC | 0x1758BC | 0x4082D8BC | forward-prep failure (0xBA3FC) |
   | dev+0xCCD | 0x1758BD | 0x4082D8BD | report-message alloc failure (0xBA41E) |
   | dev+0xCC5 | 0x1758B5 | 0x4082D8B5 | G8 length-cap drop (0xBA12E) |
   | dev+0xCCE | 0x1758BE | 0x4082D8BE | producer post failure (0xB5442) |

   Decision table: auth burst moves +0xCC0 but not +0xCC1 -> the frame record/descriptor never
   reaches 0xBA1C8 (upstream: MAC admission / descriptor class fields); +0xCC1 moves with
   +0xCC5/+0xCCC/+0xCCD zero -> the builder/forwarding chain decided (look at the per-VAP
   eligibility and 0x8F77C); +0xCCE moves -> producer post failure. This is exactly the rxdisp2
   ladder, now with the probe/auth differential to localise the Mode-B asymmetry.
2. **Firmware log-code capture for the specific gates** (codes already decoded, so the log
   decoder can be reused): 0x49F (G7), 0xA6A (Gclass), 0xA5D (Gsel forward-prep), 0x9CB
   (empty L2 node), 0xA65 (empty chain), 0x7D7 (FUN_000914CC early drop), 0x746/0x6E7 (auth
   block duplicate/time checks in 0x8F77C), 0x7F8 (0x8F77C returned error), 0x4A6 (0xBA1C8
   descriptor null), 0x7C2 (per-VAP descriptor missing). If the log transport is not reachable,
   the same list tells which static path to emulate.

If neither is possible, the third technique (Track C-2) is a **qemu/Ghidra trace of the RX
producer registration**: start from the two stub addresses 0xB54BC/0xB54C8, find what writes
the per-band device table at CA 0x180814 (+8, +0x1C), and trace the CPU0 vector/event
registration - that pins the RX-completion entry and lets the whole intake be instrumented.

---

## 8. Prior-claim reconciliation (what failed / what changed)

1. rxdisp2 / wifi-rx-crx-gating G7 (0xBA0FC/0xBA134 -> log 0x49F) - **confirmed exactly**
   ([V] here). rxdisp2's label forward flag for the *Gsel* bit (bit6 of u8[0x40CCE(frame)-0x1F])
   is a different bit from the per-frame info[+6]; both exist.
2. wifi-smac-rev 0.1: the only writers of +0x115 set it to 1 (CPU0 CA 0x5308A, CA 0xD478A) -
   **not re-derivable**. Those two CPU0 sites write 1 through *([dev+0x6D8]), and the object
   field dev+0x6D8 is **never initialised/loaded as a pointer** by any comparable instruction
   in the CPU0 image (objdump census: only load/restore pairs on other objects and log-id
   immediates). The boot +0x115=1 is instead established directly at **CA 0xD3BF2**
   (strh 0x0100 at 0x118*band + 0x416480 + 0x114). The no-writer-of-0 negative **does
   re-derive** (SMAC: zero stores to displacement 0x115; CPU0: boot store only).
3. wifi-smac-rev 0.1: +0x114 writers set 1 (CA 0x5308A, 0xD478A) - the SMAC site 0x3FF2
   writes **0** (teardown); FUN_4DA0 0x4E82 writes 1. The CPU0 0x5308A/0xD478A sites are the
   same unidentified dev+0x6D8 pointers as in (2).
4. wifi-smac-rev 2.1: CPU0's only DTCM literals are 0x416400/0x416480/0x4166B0/0x416800 -
   accurate in substance, incomplete: **0x416404** is a fifth (one site at 0x47DB8), and the
   0x410000 window base appears at 3 sites in the SMAC image-load path.
5. wifi-rx-frame-filter: rxinfo[6] re-set by 0x101D56 - not reproduced: FUN_00101d56 only
   stores u16 at info[0] (0x101F54/0x101F5A) plus address/length normalisation; it does not
   write info[6]. The re-setter is 0xB9BDA (class default) / 0xB9F8C (per-VAP), as decoded
   above.
6. rxdisp2 / wifi-rx-mac-delivery: SMAC producer entry is [U] / the ISR name table is not
   referenced - the producer's CPU0 side is now located (0xB53A4 with the 0xB54BC/0xB54C8
   band stubs); only its *registration* remains [U].

---

## 9. Limits

- Every claim above is static decode of the pinned image; no device or emulator was run and no
  runtime value (counter, log, descriptor) is claimed. Runtime states are marked [I]/[U].
- The +0x40 no-writer negative is a census of both images' code (linear Thumb sweeps and
  exact-constant/objdump references); a writer through a fully computed pointer that never
  names 0x416480/0x16480 cannot be excluded at the single-instruction level, but no call-graph
  path to one was found: the field address is published once (dev+0x688) and never loaded.
- The class/VAP objects returned by FUN_000961ae/FUN_000fe578 are runtime RAM; their first byte
  is decoded as the index by the code path only (the mgmt branch fires only when the byte is
  0x12; the dest bound is <= 0x12).
- The claim that the SMAC per-user ring path is ACK-only rests on: the callback table has a
  single non-zero slot (0x4DA1), FUN_4DA0's observable effect is a response/ACK TX
  (MAC +0x20 enable, 92-byte TX descriptor, 0x43EC fetch), and CPU0 never names the ring or
  callback table. A hidden hardware path from the same slots to CPU0 cannot be excluded without
  a device read, but there is no software path to it.

---

## 10. Regeneration (exact commands, from the repo root)

All commands read the pinned image in place; no build artifacts are required.

1. CPU0 image slice (for objdump/capstone):

       dd if=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin of=/tmp/cpu0.bin bs=1 count=$((0xD7BC4)) status=none

2. SMAC ITCM slice (base 0, Thumb):

       dd if=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin of=/tmp/smac_itcm.bin bs=1 skip=$((0xD7BC4)) count=$((0xA968)) status=none

3. CRX gate + writer sites (rizin, Thumb, CA base):

       rizin -q -b 16 -a arm -m 0x40000 -c 'e io.va=true; s 0xba0a0; pd 60; s 0xb9b70; pd 40; s 0xb9f70; pd 24' FIRMWARE.bin

4. SMAC FUN_4DA0 gate + ISR:

       rizin -q -b 16 -a arm -c 'e io.va=true; s 0x4da0; pd 120; s 0x2a98; pd 70' /tmp/smac_itcm.bin

5. Callers of the delivery decision (must print 0xB9F92 and 0xBA092):

       rizin -q -b 16 -a arm -m 0x40000 -c 'e io.va=true; e anal.hasnext=true; aaa; s 0x914cc; axt' FIRMWARE.bin

6. Exact value census (the loops behind 4.4): .provision-venv/bin/python with
   struct.unpack_from('<I', data, off) over /tmp/cpu0.bin and /tmp/smac_itcm.bin - search
   0x416400/0x416404/0x416480/0x4166B0/0x416800/0x410000 and 0x4129A8/0x413674/0x412ECC/
   0x41366C; expect the counts in 4.4.
7. Full-image stub-pointer search: same loop over the whole FIRMWARE.bin for 0xB53A4/
   0xB53A5/0xB54C2/0xB54C3/0xB54CC/0xB54CD and the +0x40000 variants -> 0 hits each.
8. smacrev cross-check: .provision-venv/bin/python
   opensource/docs/incoming/wifi-smac-rev/tools/smacrev.py selftest (31/31 PASS) and
   ... smacrev.py rx (independently prints the 0x4DA0 sites and the callback fill).

## 11. Claims file

Machine-readable claims: claims.json in this directory (copied to C1-claims.json so a sibling
track that also writes claims.json cannot silently replace the C1 set).

---

## 12. Evidence grades table (summary)

| # | claim | grade |
| --- | --- | --- |
| C1-01 | G7 gate at 0xBA0FC/0xBA134; log 0x49F; applies to the L2 forward list only | [V] |
| C1-02 | dest resolver 0xBC524: index bound 0x12, table CA 0x170E08 (+0x6FC, +0x650) | [V] |
| C1-03 | info[+6] write site A: 0xB9B7C/0xB9BDA = first byte of class object | [V] |
| C1-04 | FUN_000961ae = FUN_000fe578(0,class); object = u32[base+4*(class+0x18C)]+u16[base+0x6DC] | [V] |
| C1-05 | info[+6] write site B: 0xB9F86/0xB9F8C = first byte of per-VAP object, immediately before 0x914CC | [V] |
| C1-06 | forward flag is stack byte sp+0x19; append at 0x91966/0x9196A into L2 sp+0x60; G7 loop pops the same list | [V] |
| C1-07 | mgmt per-VAP loop 0xB9EE2+; probe special-case 0xB9F32 (role 2/channel/enabled); auth unconditional | [V] |
| C1-08 | FUN_000914CC early drop 0x7D7 on missing class object or [vap+0x4B8]; subtype mask vap+0x188; calls 0x8F77C with &flag | [V] |
| C1-09 | 0x8F77C auth block 0x8F874 (FC 0xB0, len>0x1D, SA cache +0x1AC4.., duplicate clears flag at 0x8F994/0x8FA16) | [V] code |
| C1-10 | SMAC RX ISR 0x2A98/0x2980 -> ring 0x129A8 (8 slots x 0x6C) -> slot ptr 0x1366C -> callback 0x13674 slot 0 = 0x4DA1 | [V] |
| C1-11 | FUN_4DA0 spin 0x1387 on +0x115==1, return 0x4FAE; +0x114=1; +0x40!=0 required; 92-B TX desc via 0x43EC | [V] |
| C1-12 | +0x115 writers: boot u16 0x0100 at 0xD3BF2 only; zero 0-writers in both images | [V] |
| C1-13 | +0x114 writers: boot 0; FUN_4DA0 0x4E82=1; teardown 0x3FF2=0 | [V] |
| C1-14 | +0x40 writers: none in either image (dev+0x688 published, never loaded) | [V] |
| C1-15 | CPU0 never names SMAC-private DTCM (ring/slot/callback absent by exact value); only shared block constants | [V] |
| C1-16 | CPU0 producer 0xB53A4 + band stubs 0xB54BC/0xB54C8 + dev table 0x180814; g2/id3 build and +0xCC0 counter | [V] |
| C1-17 | producer/stub addresses stored nowhere in the file (registration is computed) | [V] negative, [U] registration |
| C1-18 | info[+6] and SMAC +0x115 gate are not the Mode-B discriminator; candidates are MAC admission / descriptor Gsel-Gclass / 0x914CC-0x8F77C | [I] |
| C1-19 | decisive read-only differential counter pass + log-code list | [I] proposal |
