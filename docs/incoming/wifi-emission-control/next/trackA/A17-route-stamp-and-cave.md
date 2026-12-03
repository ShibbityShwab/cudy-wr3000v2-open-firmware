# A17 - route/class/D2 stamping, the D2 verdict, the host levers, and the FC-keyed per-gate counter cave

> **AUDIT CORRECTION (2026-12-03):** the cave design in this doc is NOT implementation-ready (the S9/E5 hook destroys the route register before its comparison; it needs a BL-based trampoline fix and a lint/qualification boot, budget >=2 attended boots). Also: the per-boot mode-word lead discussed here was falsified - both entry boots read WORK-type2 (`0xF3BD027B`); IDLE `0xF3BF037B` is the not-started value. See lane REPORT section 283 and WHERE-WE-ARE.md section 11.

STATUS: host-only Phase-6 decode, 2026-12-03. Lane wifi-emission-control, TrackA (decoder6).
HOST-ONLY: no router/SSH/bench/fire contact; no device read or write. Wrote only this file under
`opensource/docs/incoming/wifi-emission-control/next/trackA/` and scratch under /tmp/a17/.
REPORT / EVIDENCE-INDEX / STATUS / ledger / driver tree untouched; the Lead integrates.

READ FIRST (this doc only extends these; it does not re-derive them): A14-intake-to-dispatch-gap.md
(the intake chain, the SPLIT 0xB9D16-0xB9D20, the pre-SPLIT gate map, the W1-W4 statement, the log
store, the proposed cave), A9-post-snapshot-decode.md, A12-post-snapshot-lost-path.md,
A15-poststate-items.md, A16-poststate-witnesses.md; and the class lanes:
wifi-class-route/REPORT.md, wifi-rx-post-class/TABLES.md + REPORT.md, wifi-rx-frame-filter/TABLES.md
(PD11 cave), wifi-rx-class-gate/TABLES.md + W3-KNOB.md, wifi-rx-smac-complete/TABLES.md + PROBES.md,
wifi-beacon-driver-id/TABLES.md, wifi-fw-admit/TABLES.md, wifi-macrx-admit/PROBES.md, rxdisp2/TABLES.md.

Inputs: the pinned image /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
(928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b, re-verified this
session) and the accepted base PD4 /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin (928,920 B,
sha256 cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1, re-verified).
Conventions: CA = file offset + 0x40000; fw-RAM phys = CA + 0x406B8000; device-IO phys = CA + 0x3B8000.
Grades: [V] re-derived from the pinned image this session; [V*] committed lane/bench datum cited;
[I] inference; [U] needs a device read.

Bench facts used (established, not re-litigated): no-entry boot round274 read-only = band0 lastauth
ZERO, authgate chip+0x501=0x02, g1 item13=17, item20=item21=0, fmt_stamp (0x171FFC)=0,
u8[user0+0x3D]=4, chain pair A and pair B both 0x00000200/0x68693501, class words
0x403B82C4=0x7298 / 0x403B82CC=0x00004f2e / 0x403B82D0=0x00000524 / 0x403B82B0=0x00007187,
mode word b0 `mode+0x50` = 0xf3bd027b (vs 0xf3bf037b on the round259 entry boot); the log store
was EMPTY and the RX log filter OFF (u8[0x407C4120]=0), so the pre-SPLIT gate records were never
stored; probes are delivered on the same boots (g1 id13). [V* lead bench]

CORRECTION 2026-12-03 (A18): the saved-state phys addresses in this doc carried a +0x20000 error - correct band0 values are 0x407FF12C (saved mask) / 0x407FF138 / 0x407FF13C (saved mode), band1 0x407FF1A8 / 0x407FF1B4 / 0x407FF1B8; the `smacother` CA is 0x1758A8 (phys 0x4082D8A8). The mode-word decode (sec. 1.4/4) is superseded by A18-mode-word-state-machine.md: the word is a per-band state-machine signature (IDLE 0xF3BF037B / WORK-normal 0xF3BF027B / WORK+type2 0xF3BD027B / SCAN 0xF3B5037B), selected by u8[rxctx+0x1C8] plus the work list at [rxctx+0x1EC].

---

## 0. TL;DR - the answers in one page

1. **The route/class/D2 word is MAC-owned.** The received-frame descriptor's class byte
   (raw `u8[slotbase+0x1F]`, high nibble) and route/D2 word (raw `u16[slotbase+0x2A]`) are
   written by the SMAC RX classification into the DMA'd completion record; the CPU0 builder only
   *reads* them (0xB981C/0xB9820/0xB982A class; 0xB9A04 route) and *copies* them into the 48-byte
   normalized rxinfo block (0xB9A26 store, 0xB9A56 memcpy). There is no CPU store to those two raw
   fields anywhere in the RX intake (whole-image census: no `strb #0x1F` / `strh #0x2A` in
   0xB9780-0xBA1C7, 0xB53A4, 0xBBC9C, 0xBA1C8, 0x102744-0x102818 or 0x914CC-0x91580). The
   "classgate3 class words" 0x403B82B0/C4/CC/D0 are RC-block **config** words read only by the
   boot-time descriptor/PPDU-template packer (0x46F84/0x4752C) - they are **not** the per-frame
   stamp (section 1.3). The measured per-frame stamp of *delivered* mgmt frames is class=1,
   route word 0x0040 (wifi-class-route REPORT sec. 1.3; section 4c).
2. **D2 is MAC-owned - there is no host lever.** D2 is bits 4-6 of that same MAC-written route word;
   the only CPU reference is the local-path test at 0xB9D4E (`and #0x70; cmp #0x40`). No decoded
   driver message/bit/register writes it, and the D2 gate only exists on the route==8 (local-report)
   branch - for a host-route stamped frame D2 is never tested. Plain statement: **if the MAC did not
   stamp D2=0x40, no host-settable input in this decode can put it there.** Host work can only
   influence whether the MAC stamps a route at all (per-address admission/start ordering:
   wifi-class-route M1/M2), not the field value.
3. **No new host lever was found.** Every candidate (set_mac/chain pairs, PKTRAM admission table,
   mode_words, the 0x02EA mgmt filter, the AP-start sequence, the AUTHGATE RMW, RX-mode programming)
   is either refuted, post-dispatch, or only an *indirect* MAC-state/ordering lever - table in
   section 3. The **new read-only observables** are the SMAC start-state words (+0xE8 mask, +0xE4 ack,
   the saved mask/mode copies, the template class byte) and the new discovery that the recorded
   boot-varying `mode+0x50` word is written by two SMAC completion-handler code paths (section 1.4):
   0xF3BF037B = normal/completed path, 0xF3BD027B = alternate path. **The entry boot read 0xF3BF037B,
   the no-entry boot read 0xF3BD027B - the no-entry boots took a different SMAC start/completion
   path.** This turns the RX-complete-mask/band-start candidate from a hypothesis into a code-backed
   correlation (section 4), and it is the strongest new result of this decode.
4. **The cave design (section 5, STAGED/NOT AUTHORIZED):** the PD9/PD11/PD5C counter-cave discipline,
   extended to be **FC-keyed**: 11 candidate 4-byte trampoline sites (5-hook CORE + 6-hook EXTENDED)
   into a cave in the PD4 zero gap at CA 0x108280 (file 0xC8280), counters at CA 0x1083C0..0x1083FF
   (host phys 0x407C03C0..0x407C03FF, identity window), built with the existing
   fw_patch_builder + the PD11 two-pass assembly procedure, deployed only as a new fw blob and read
   back with bar0read3. It answers W1 vs W2 vs W3 in one boot without touching the driver or the
   device beyond one firmware load.
5. **Probe addition (section 6):** add the SMAC start-state rows to the existing read-only
   attribution family (one patch, no new module parameter): smacptr (rxctx+0x2A0), mask (+0xE8),
   ack (+0xE4), +0x8FC bit2, saved mask/mode copies at CA 0x14712C/0x147138/0x14713C, and the
   template class byte at 0x40827BD7. Expected values and discriminating interpretation in section 6.

---

## 1. Q1 - where the raw descriptor route/class word is written, what each writer can produce,
## which configuration inputs feed it, and what the recorded no-entry values are

### 1.1 The field map (correcting the brief's shorthand)

The brief says "raw u16[slotbase+0x2A] bits 2-3; and rxinfo[0x15], whose bits 7:4 are the class
nibble and whose &0x70 the D2 field". The decode is:

| field | raw location (received descriptor) | normalized location (rxinfo = slotbase+0xC) | reader | grade |
| --- | --- | --- | --- | --- |
| forward flag | `u8[slotbase+0x1D]` bit6 | `rxinfo[9].0` (0xB9974-0xB9980) | Gsel 0xB982E | [V] |
| secondary flag | `u8[slotbase+0x1D]` bit7 | `rxinfo[9].1` (0xB9984-0xB9990) | - | [V] |
| **class nibble** | **`u8[slotbase+0x1F]` bits 7:4** | **`rxinfo[8]` bits 7:4 (0xB99CC-0xB99D6)** | Gclass 0xB9864 (pre-read 0xB982A/0xB9832) and Gmgmt#1 0xB9CFE | [V] |
| class-adjacent flag | `u8[slotbase+0x1F]` bit4 | `rxinfo[8]` low nibble (0xB99DA-0xB99E8) | - | [V] |
| **route + D2** | **`u16[slotbase+0x2A]` bits 2-3 = route, bits 4-6 = D2; bit7 and bits 8-9/15 feed the header-length arithmetic** | **`rxinfo[0x15]` (0xB9A04 read -> 0xB9A26 store -> memcpy 0xB9A56)** | early route dispatch 0xB9A20-0xB9A2A; SPLIT 0xB9D16-0xB9D20; D2 0xB9D4E | [V] |
| window family selector | `u8[slotbase+0x2E]` | `rxinfo[4]` (0xB99AC-0xB99B0) | S4 0xB9A8E-0xB9B98 | [V] |
| header length family | `u16[slotbase+0x1C]`, `+0x30`, `+0x32`, `+0x34` fields | `rxinfo[2]`/`rxinfo[0x11]`/... (0xB98F8-0xB9A00) | G4 0xB9A84 | [V] |

Note the correction: there is **no class nibble in rxinfo[0x15]**. The class nibble is
`rxinfo[8]` bits 7:4 (normalized from raw +0x1F); the route word's bits 7:4 are D2 (bits 4-6) plus a
header-length flag (bit7), and bits 8-9 select the 24/30-byte management-header adjustment (the code
at 0xB9A08-0xB9A1E: `ip>>8 & 3` -> 24 or 30; bit15 adds 4; bit7 adds 2 on the route==8 branch).
This matters for the cave keying: FC and class come from different words.

### 1.2 Per-instruction: who writes what, and what value each writer can produce

The only *producer* of the raw class/route/D2 bytes is the SMAC receive path (the MAC DMA writes the
received-frame completion record); the only CPU touches are reads and the normalization copy. The
instruction-level evidence [V], objdump 0xB9780-0xB9A80 (commands in sec. 8.1):

```
 b981a: 4620       mov   r0, r4
 b981c: f787 fa57  bl    0x40cce          ; FCptr = 0x40CCE(frame message) = slotbase+0x3C (MPDU start)
 b9820: f810 7c1f  ldrb.w r7, [r0, #-31]  ; RAW u8[slotbase+0x1D] = forward-flag byte
 b9824: 4620       mov   r0, r4
 b9826: f787 fa52  bl    0x40cce
 b982a: f810 4c1d  ldrb.w r4, [r0, #-29]  ; RAW u8[slotbase+0x1F] = class byte
 b982e: f3c7 1780  ubfx  r7, r7, #6, #1   ; forward flag = bit6
 b9832: 0924       lsrs  r4, r4, #4       ; class nibble = high nibble
 b9864: 2c03       cmp   r4, #3           ; Gclass: {0,3} drop-all
 b9866: d018       beq   0xb989a
 b9868: b1bc       cbz   r4, 0xb989a
 ...
 b98f8: 4620       mov   r0, r4
 b98fa: f787 f9e8  bl    0x40cce          ; FCptr (MPDU start) - now reading the raw fields
 b98fe: f830 3c0c  ldrh.w r3, [r0, #-12]  ; normalization reads raw +0x30 (u12)
 b99cc: f810 2c1d  ldrb.w r2, [r0, #-29]  ; RAW u8[slotbase+0x1F] again
 b99d0: 0912       lsrs  r2, r2, #4
 b99d2: f362 1107  bfi   r1, r2, #4, #4   ; -> normalized block n[8].7:4 (the class nibble)
 b99d6: f88d 1038  strb.w r1, [sp, #56]
 ...
 b9a04: f830 cc12  ldrh.w ip, [r0, #-18]  ; RAW u16[slotbase+0x2A] = route/D2 word
 b9a08: ea4f 221c  mov.w r2, ip, lsr #8
 b9a0c: f002 0103  and.w r1, r2, #3       ; bits 8-9 -> 24/30-byte header family
 b9a18: 0952       lsrs  r2, r2, #5
 b9a1a: f002 0204  and.w r2, r2, #4       ; bit15 -> +4
 b9a1e: 440a       add   r2, r1
 b9a20: f00c 010c  and.w r1, ip, #12      ; route = bits 2-3
 b9a24: 2908       cmp   r1, #8
 b9a26: f8ad c045  strh.w ip, [sp, #69]   ; n[0x15] := RAW route/D2 word (verbatim copy)
 b9a2a: f040 83b5  bne.w 0xba198          ; route != 8 -> alternate-header adjustment, then rejoin
 ...
 b9a56: f008 f9f5  bl    0xc1e44          ; memcpy(rxinfo, n, 0x30) - overwrites the old rxinfo block
```

Reading the word after the copy is the SPLIT input: `rxinfo[0x15]` equals the raw +0x2A value
bit-for-bit. Gmgmt#1 reads `rxinfo[8]` (the copied class nibble). The D2 test is on the local
branch only:

```
 b9cfe: 7a2a       ldrb  r2, [r5, #8]      ; rxinfo[8]
 b9d00: f002 03f0  and.w r3, r2, #240      ; class nibble
 b9d04: 2b10       cmp   r3, #16           ; Gmgmt#1: class == 1
 b9d06: d006       beq   0xb9d16
 b9d16: f8b5 3015  ldrh.w r3, [r5, #21]    ; rxinfo[0x15] = the route/D2 word
 b9d1a: f003 030c  and.w r3, r3, #12       ; route = bits 2-3
 b9d1e: 2b08       cmp   r3, #8
 b9d20: f040 80c3  bne.w 0xb9eaa           ; route != 8 -> HOST ROUTE (dispatcher)
 b9d24: 4620       mov   r0, r4            ; route == 8 -> the FIRMWARE-LOCAL report path
 ...
 b9d4e: f003 0370  and.w r3, r3, #112      ; D2 = bits 4-6
 b9d52: 2b40       cmp   r3, #64            ; D2 == 0x40 (vendor-consumed) ?
 b9d54: f040 80a3  bne.w 0xb9e9e           ; else log 0x6FC, drop
```

and the 0x6FC reject path (the "surviving R1 form"):

```
 b9d32: f8b0 2015  ldrh.w r2, [r0, #21]    ; local path re-reads rxinfo[0x15]
 b9d38: f8ad 202c  strh.w r2, [sp, #44]
 b9e9e: f89d 202c  ldrb.w r2, [sp, #44]
 b9ea2: f240 61fc  movw  r1, #0x6fc
 b9ea6: 0912       lsrs  r2, r2, #4
 b9ea8: e731       b.n   0xb9d0e           ; shared class/D2 log call
 b9d0e: 482f       ldr   r0, [pc, #188]
 b9d10: f788 f93e  bl    0x41f90           ; the ONE log call for 0x984 / 0x6ED / 0x6FC
```

**Writer census [V]:** (i) the raw class byte +0x1F and route/D2 word +0x2A are read at 0xB982A/0xB9A04
and only copied afterwards; (ii) a whole-image store census (objdump of the full file, section 8.1)
finds *no* `strb ...,#31` / `strh ...,#42` inside the RX frame path 0xB9780-0xBA1C7, the SMAC
producer 0xB52F0-0xB5500, the consumer 0xBBC9C-0xBBD80, the per-descriptor decoder 0xBA1C8-0xBA4A4,
the dest resolver 0xBC524, the post core 0x102744-0x102818 or the enqueue 0x914CC-0x91580; the
`strb #31` hits are the descriptor-template packers (0x47110/0x4758C), band/PPDU records
(0x45424/0x48A88/0x4B578/0x4F668) and unrelated structs, and the `strh #42` hits are all TX/scan/
format code (0x539DC, 0x5BF78, 0xAB44E, 0xB8BDA, 0xB8E98, 0xE3D66-E4950, 0xFB4B8) - none in the RX
intake. This confirms and extends the classgate3 T4 census and the A14 sec. 9.1 open item ("I did not
run a whole-image writer census for slotbase+0x2A"): now run, negative. Grade [V] code / [I] the
SMAC step (the hardware is what fills the DMA'd descriptor).

**What each writer can produce:**
- SMAC RX classification (the only producer): class nibble 0..15 (delivered broadcast mgmt observed
  as 1; 0/3 would drop-all at Gclass); route bits 2-3 in {0,4,8,0xC} (0 = host, 8 = firmware-local
  report, 4/0xC = alternate-header family - 0xBA198 adjusts the header length then rejoins, it is not
  a separate drop); D2 bits 4-6 in 0..7 (0x40 i.e. field value 4 = "vendor consumes locally");
  bits 7 and 8-9/15 = header-length codes (0xB9A08-0xB9A1E, 0xB9A2E-0xB9A36).
- CPU normalization (copy only): can produce exactly the raw value; it can add nothing.
- No host-writable register/message in the decoded image lands in these bytes.

### 1.3 The recorded no-entry "class word" values - what they actually are

The four words the rung reads post-start at 0x403B82B0/C4/CC/D0 are **device-IO RC-block configuration
words** (device CA 0x400002B0/C4/CC/D0, i.e. RC block base 0x40000280 + 0x30/0x44/0x4C/0x50). They
are read by exactly one firmware consumer: the boot-time descriptor/PPDU-template packer whose
type-3 (our chip) variant is at 0x4752C, writing the firmware-RAM template at CA 0x16FBB8 [V].
Objective-chain (packer2, objdump 0x47520-0x47600):

```
 4752c: 6d10       ldr   r0, [r2, #80]   ; RC+0x50 = CA 0x400002D0 (=0x00000524 live)
 4752e: 6cd3       ldr   r3, [r2, #76]   ; RC+0x4C = CA 0x400002CC (=0x00004f2e live)
 47530: f000 0001  and.w r0, r0, #1
 47534: f3c3 3342  ubfx  r3, r3, #13, #3
 47538: ea43 03c0  orr.w r3, r3, r0, lsl #3
 4753c: f881 3020  strb.w r3, [r1, #32]  ; template+0x20
 47540: 6d13       ldr   r3, [r2, #80]
 47542: f3c3 2343  ubfx  r3, r3, #9, #4
 47546: f881 3023  strb.w r3, [r1, #35]  ; template+0x23 = (0x524>>9)&0xF = 2
 ...
 47586: 6cd3       ldr   r3, [r2, #76]
 47588: f3c3 2343  ubfx  r3, r3, #9, #4  ; class-source nibble = (0x4f2e>>9)&0xF = 7
 4758c: 77cb       strb  r3, [r1, #31]   ; template 0x16FBB8+0x1F = byte 0x07
 ...
 475c4: 6cd3       ldr   r3, [r2, #76]
 475c6: f3c3 0343  ubfx  r3, r3, #1, #4  ; forward-flag source = (0x4f2e>>1)&0xF = 7
 475ca: 774b       strb  r3, [r1, #29]   ; template+0x1D
```

with the template base literal 0x0016FBB8 at CA 0x471A0 [V; also 0x723E4 = the health gate that reads
template byte 0 - classgate3 T9a]. The other two words map the same way: 0x400002C4 (0x7298) feeds
template+1 (bits0-3 = 8), +2 (bits4-7 = 9), +4 (bits8-11 = 2), and the "pool" byte +5 (bits12-15 = 7 =
{ class bit12 = 1, flavor bits13-14 = 3 } - classgate3 T9b); 0x400002B0 (0x7187) feeds template+0x2C
bits [packer1 0x46F9C-0x46FAC: RC+0x30 bits8-15 = 0x71 | RC+0x34 low-10 << 8]; 0x400002CC feeds
template+0x1D (bits1-4 = 7), +0x1E (bits5-8 = 9), +0x1F (bits9-12 = 7), +0x21 (bits1-4 = 2), +0x22
(bits5-8 = 9), +0x23 (bits9-12 = 2), +0x28 bit3/... (packer2).

**Why these are not the per-frame class stamp [V/I]:**
- the template byte at 0x16FBB8+0x1F receives the **value 0x07 as a byte**; if that byte were the RX
  descriptor's class field, the builder's `>>4` would read class nibble 0 and Gclass 0xB9864 would
  drop **every** frame of the descriptor (log 0xA6A). The bench delivers frames, so the template is
  not the RX descriptor;
- template+0x1F has exactly two literal references in the image (0x471A0 the packer, 0x723E4 the
  byte-0 health gate) - no CPU reader of +0x1F; the packer's product is used as a TX/PPDU descriptor
  template, not for received frames (classgate3 T4/T5, wifi-rx-post-class REPORT sec. 3.2);
- the only *measured* live per-frame stamp on our bench is class=1 / route word 0x0040 for delivered
  broadcast mgmt frames (wifi-class-route REPORT sec. 1.3; the driver's rx_parse decodes
  HIMG2_RX_INFO_CLASS=8 and HIMG2_RX_INFO_ROUTE=0x15 straight out of the delivered g1 id13 payload -
  hi5622_rx_parse_logic.h:73-74). That is the value to compare against, and it is not 7.
- the W3-KNOB host write to 0x403B82CC through the driver's own iATU window left the read view at
  0x00004f2e (W3-KNOB H4/H5) [V*], and the image has no writer of the RC block [V], so the recorded
  0x4f2e is a reset/strap default, not a host- or run-programmed per-frame value.

**What the recorded values therefore mean:** 0x403B82CC=0x00004f2e is the RC class/forward source
(config nibbles 7/7) that the boot packer would copy into the byte-template at 0x16FBB8+0x1F/+0x1D;
0x403B82C4=0x00007298 is the RC pool/slot-header source (template+1/+2/+4/+5, pool {1,3});
0x403B82D0=0x00000524 and 0x403B82B0=0x00007187 are the remaining template fields. They are expected
to be **boot-invariant**. If a future boot reads different values, that is a reset/strap/init-timing
anomaly (record it, do not infer a frame stamp from it).

### 1.4 The mode word `mode+0x50` - new decode: a firmware-written SMAC completion-path stamp

The second bench fact ("b0 mode+0x50 = 0xf3bd027b no-entry vs 0xf3bf037b entry") is not a class or
MAC config word. It is the SMAC chain-block word at device CA 0x40042050 / host phys 0x403FA050
(the word the band-start handler saves, and the driver's `mode_words` attr zeros - see Q3). New
decode [V]: **both observed values are firmware code constants written by SMAC handler paths**, not
host-set values:

```
; handler A (function CA 0xAE970, registered as a pointer 0x000AE971 at init-table CA 0x114EE4)
 ae996: f8d5 32a0  ldr.w r3, [r5, #672]  ; r5 = band/rxctx object; [obj+0x2A0] = SMAC base
 ae99a: 4a0a       ldr   r2, [pc, #40]   ; literal at CA 0xAE9C4 = 0xF3BF037B
 ae99e: 651a       str   r2, [r3, #80]   ; SMAC+0x50 := 0xF3BF037B
; handler B (function CA 0xAEE18)
 aee6c: 4a13       ldr   r2, [pc, #76]   ; literal at CA 0xAEEBC = 0xF3BD027B
 aee6e: f014 0f08  tst.w r4, #8
 aee72: 4b13       ldr   r3, [pc, #76]   ; literal at CA 0xAEEC0 = 0xF3BF037B
 aee74: bf08       it    eq
 aee76: 4613       moveq r3, r2
 aee78: f8d5 22a0  ldr.w r2, [r5, #672]
 aee7c: 6513       str   r3, [r2, #80]   ; SMAC+0x50 := 0xF3BD027B if r4 bit3 == 0, else 0xF3BF037B
```

In handler B the loop variable encodes the path: r4 becomes 0x38 on the normal/completed path and
0x30 on the alternate path (0x30 & 8 == 0 -> the moveq selects 0xF3BD027B; 0x38 & 8 != 0 -> keeps
0xF3BF037B). The alternate path is taken when the 12-byte per-band record at [obj+0x1EC] yields an
entry whose byte +3 == 2 (0xAEE8C-0xAEEAE); the exact event identity and the meaning of that record
are [U] (the caller/event id is not decoded here) - but the *value semantics* are now pinned:
**0xF3BF037B = the normal completion path, 0xF3BD027B = the alternate path** [I, from the code
above], and the round259 entry boot read the normal value while the round274 no-entry boot read the
alternate value [V* bench]. See section 4: it is the first direct evidence that the no-entry boot's
SMAC start/completion sequence differed.

### 1.5 What the next fire's class-word readout should correlate with (entry vs no-entry)

Do **not** expect the RC config words (0x403B82B0/C4/CC/D0) or the template bytes to correlate with
entry/no-entry - they are boot-invariant config unless a reset/strap anomaly exists. The next fire
should capture, in one boot and pre-client as well as post-stimulus:

1. the **live per-frame stamp of delivered frames**: keep `rx_parse=2` and grep the delivered g1 id13
   lines for `class=` / `route=0x`. On a working boot the expected values are class=1 and
   route=0x0040 (D2=0x40, route bits 0). This is the only ground truth for the live stamp; the auth's
   stamp is [U] until a delivered auth or the cave.
2. the **SMAC mode word pair** (rx_attrib's existing `mode+0x50`/`mode+0x54` row) and its saved
   copies at CA 0x147138/0x14713C (host phys 0x407FF138/0x407FF13C - corrected in A18). Prediction: 0xF3BF037B
   (entry) vs 0xF3BD027B (no-entry); if this holds across the next boots it is a read-only boot-class
   predictor and it *orders* the difference at the SMAC start/completion phase (read it pre-client).
3. the **RX-complete mask** +0xE8 (phys 0x403FA0E8) and the saved mask at CA 0x14712C (phys
   0x407FF12C); expected 0x0000003B or the boot-init 0xC6000002 (the Lead's live no-entry read is 0xC6000002) - **bit2 must be 0**. Bit2=1 is the
   whole-band RX gate (section 4).
4. the **template class byte** at CA 0x16FBD7 (phys 0x40827BD7, aligned read 0x40827BD4 byte3):
   expected 0x07 if the boot packer ran with the recorded RC value; 0x00/0xFF = packer did not run;
   0x01 = the PD5 lane's "stamp 0x01" datum reproduced (would mean a different RC value at pack time -
   record, do not infer a frame class).
5. the band0/1 SMAC-base pointers ([rxctx+0x2A0], CA 0x174E90 / 0x175CB8) so rows 2-3 are only
   interpreted when the base is the expected 0x40042000 / 0x40062000.

---

## 2. Q2 - the D2 gate: MAC-owned, no host lever

**Verdict: D2 is MAC-owned. Host-owned levers to force D2==0x40 for a received unicast auth do not
exist in this decode.** Supporting decode, in order:

1. D2 is bits 4-6 of the MAC-written raw `u16[slotbase+0x2A]`; the CPU copies the whole u16 verbatim to
   `rxinfo[0x15]` (0xB9A26 store, 0xB9A56 memcpy) and never modifies the bits [V].
2. The bug only matters on the route==8 branch: the D2 test (0xB9D4E-0xB9D54) is *after* the split
   `bne.w 0xB9EAA`; for a host-route frame (route bits != 8) D2 is never read. So "make D2==0x40"
   is only meaningful if the MAC already decided route==8 for the frame - another MAC-owned decision.
3. The log 0x6FC site (0xB9E9E-0xB9EA8) only logs; the drop is the local-path free/drop. No CPU code
   writes the field anywhere (sec. 1.2 census).
4. The D2 field is not in any H2D message body that the driver posts (the driver's messages write MAC
   mode/queue/start registers and the class_obj mgmt bitmap, not the received-descriptor word; A1/A2
   capture lanes; A9/A12 post-path decode). The 0x02EA mgmt filter is a *post-dispatch* delivery
   bitmap in class_obj+0x188 (A9 0x918EC, A12 0x9122E), not a descriptor stamp.
5. The host-settable MAC surfaces that could conceivably influence classification (set_mac/chain pairs,
   the PKTRAM per-address admission table, band start, RC block) are either refuted as sufficient
   (pair A+B programmed and the auth still vanished - wifi-class-route PD18 datum) or are config
   the MAC reads internally; none is decoded as a D2 source, and the only CPU view of D2 is the
   received descriptor itself. **If the MAC did not stamp D2=0x40, nothing the host can post or poke
   in this decode puts it there.**

The only host influence that remains is *indirect*: whether the MAC admits/stamps the unicast frame
at all (per-address admission - wifi-class-route M1/M2; start/message ordering). That is a W1/admission
question, not a D2 lever.

---

## 3. Q3 - host levers for the auth's entry: enumeration and verdicts

All levers the campaign has already posted or could post, with the decode verdict. "Refuted" means the
decode shows it cannot change the route/class/D2 outcome; "indirect" means it can only change MAC
admission/start state, not a stamp value.

| # | host-settable input (where) | what it does in the decode | supports as route/class/D2 lever? |
| --- | --- | --- | --- |
| 1 | **set_mac key 0x0000** (chain pair A +0xEC/+0xF0, pair B +0xF4/+0xF8 at the chain block) | writes the chain/identity words; PD18 set both pairs and the auth still vanished [V*]; class-route REPORT sec. 2a says the pair is chain/identity | **No** as a stamp lever. Still the leading W1 **admission** candidate only through the separate per-address table/ordering (M1/M2) |
| 2 | **PKTRAM per-address admission table** (0x4023F260 pool, hash heads 0x4023EA60, bitmap 0x40865A40; class-route sec. 3) | the only host-writable per-RA admission structure; host repair staged in class-route FIRE-RECIPE Phase 6-W1 | **No** stamp lever; a possible W1 admission lever, unproven (M2 ceiling if the table reads nominal) |
| 3 | **mode_words attr** (hi5622_cfg80211.c:2226-2247; writes BAR0 0x3FA050/0x3FA054 = SMAC +0x50/+0x54 to 0xFFFFFFFF) | runs before the band start; the band-start handler (0x4DEA0/0x4DEA6) saves and overwrites +0x50/+0x54, and the SMAC completion handlers (0xAE99E / 0xAEE7C) write the final values | **Refuted**: the write is overwritten; the live word is a firmware completion-path stamp (sec. 1.4), not the RX stamp |
| 4 | **class config word writes (W3-KNOB)** to device CA 0x400002CC | host write through the driver iATU did not stick (read view stayed 0x4f2e) [V*]; the image has no writer | **Refuted**; and even if written it feeds only the boot template (sec. 1.3), not the frame |
| 5 | **0x02EA mgmt-subtype filter** (host mgmt bitmap into class_obj+0x188) | post-dispatch marker used at 0x9122E/0x91246 and in FUN_8F77C (A9/A12); round246 MGMT_FILTER=0 control showed no change [V*]; A8 round263's "filter post load-bearing" is confounded with the no-entry boot class (that boot had lastauth ZERO, i.e. an intake loss already) | **Refuted** as an intake stamp lever; it can gate delivery after the dispatcher |
| 6 | **RX-complete mask (+0xE8)** - host-writable device-IO word in principle (BAR0 raw write; class-route Phase 6-W2) | start/stop save-restore masks; the producer returns before +0xCC0 if bit2 set; steady state 0x3B (bit2 clear) [V* code; U live] | **Conditional/indirect**: only if a boot reads bit2=1. It is a *whole-band* gate, so it cannot explain probe-yes/auth-no within one interval; unfired, needs the Lead's approval |
| 7 | **AUTHGATE RMW** chip+0x501 bit1 (key 0x0FDC) | witness gate inside FUN_8F77C, after dispatch | **Refuted** for no-entry: live read 0x02 [V* bench]; only the deliberate A8 round261 variant |
| 8 | **AP-start sequence / message ordering** (create -> band start -> set_mac; stock-parity line) | affects MAC admission/start completion ordering (class-route M2, fw-admit T8.4) | **Indirect only**: could affect whether the MAC stamps; no decoded mechanism writes the class/route/D2 fields |
| 9 | the other posted H2D config (0x01CF, 0x03E4, 0x000B, 0x0052, 0x003C, 0x0073, 0x0124, 0x015D, 0x0065, ctx-create, txq_sync72) | band/channel/VAP/queue config; none is decoded into the RX descriptor path (the RX gates read MAC-stamped bytes only) | **No** for class/route/D2 |

Net: the decode **refutes** every direct stamp lever and leaves exactly two indirect axes: (a) the MAC
per-address admission (W1, class-route M1/M2), and (b) the band-start/completion path - which the
mode word now shows differed on the no-entry boot (sec. 1.4 / section 4).

---

## 4. ADDENDUM (Lead) - the RX-complete mask as a per-boot candidate

### 4a. The registers: CA / phys / width, writers, and what can leave bit2 set

The producer's first gate is decoded in A14 sec. 11.3 and wifi-rx-smac-complete T2; re-verified this
session (objdump 0xB53A0-0xB53D8):

```
 b53a4: e92d 41ff  stmdb sp!, {r0-r8, lr}
 b53a8: f8d0 32a0  ldr.w r3, [r0, #672]  ; r3 = u32[band/rxctx object + 0x2A0] = SMAC block base
 b53ae: f8d3 30e8  ldr.w r3, [r3, #232]  ; r3 = u32[SMAC + 0xE8]  (the event/status MASK; 1 = masked)
 b53b2: 075b       lsls  r3, r3, #29      ; bit2 -> N
 b53b4: d422       bmi   0xb53fc          ; *** bit2 SET -> return BEFORE band+0xCC0++, no counter ***
 b53be: f890 3cc0  ldrb.w r3, [r0, #3264] ; only here does +0xCC0 (the P8 producer counter) move
```

| word | device CA | host phys (band0 / band1) | width | meaning / expected steady value |
| --- | ---: | --- | ---: | --- |
| SMAC base pointer `[rxctx+0x2A0]` | 0x174E90 / 0x175CB8 (fw CA; rxctx 0x174BF0 / 0x175A18) | 0x4082CE90 / 0x4082DCB8 | u32 | **0x40042000** band0 / **0x40062000** band1 (device CA of the SMAC block); guard before following |
| **+0xE8 event mask** (producer gate bit2 = RX-complete) | 0x400420E8 / 0x400620E8 | **0x403FA0E8 / 0x4041A0E8** | u32 | **0x0000003B** after a completed band start (bits 0,1,3,4,5 masked, **bit2 clear**); boot-init value 0xC6000002 (bit2 clear) [V* beacon-driver-id T1] |
| +0xE4 event ack / W1C | 0x400420E4 / 0x400620E4 | 0x403FA0E4 / 0x4041A0E4 | u32 | producer writes 4 on completion; timer ISR acks 0x80; mask-ack body 82/84 writes `(word0[obj+0x2BC] & 0x01000200) & ~status`; band start/stop write 0xFFFFFFFF. Read-only: a value that never changes across a stimulus = no SMAC activity; no side effects from reading |
| +0x8FC bit2 | 0x400428FC / 0x400628FC | 0x403FA8FC / 0x4041A8FC | u32 | cleared by the start-completion path 0x4B6FE-0x4B70A; expected bit2 = 0 |
| saved mask (pre-start copy) | 0x1470A8 + 0x7C*band + 0x84 | band0 0x14712C -> **0x407FF12C**; band1 0x1471A8 -> 0x407FF1A8 (corrected in A18) | u32 | equals the live mask when the save/restore completed cleanly; a mismatch = mid-flight or an extra writer |
| saved +0x50/+0x54 mode copies | 0x1470A8+0x7C*band+0x90/0x94 | band0 **0x407FF138 / 0x407FF13C**; band1 0x407FF1B4/B8 (corrected in A18) | u32 | the pre-start mode word pair; the live +0x50 is later overwritten by the completion handlers (sec. 1.4), so live != saved is expected |
| other SMAC-source ISR witnesses (related) | rxctx+0xCB8 / +0xCB9 / +0xCC2 | band0 0x4082D8A8 (CB8/CB9 bytes; corrected in A18) and the cc block 0x4082D8B0 (CC2) | u8 | CB9 = common-timer ISR fire counter (bench 9 vs 0 discriminator, beacon-driver-id T5); CC2 = event-processor run counter. Movement while +0xCC0 is still = other SMAC sources are serviced -> an RX-complete-source-only fault |
| MAC band interrupt-enable words (related) | 0x4010820C/0x40108214 (band0), 0x4010C200/0x4010C220 (band1) | 0x404C020C/0x404C0214, 0x404C4200/0x404C4220 | u32 | host-visible view of the MAC enables (smac-complete P8/P9: band0 0xF healthy, band1 0x1029/0x1039); not pending registers |
| INTC pending | CA 0x4016xxxx | **not host-mapped** | - | the interrupt-pending words cannot be read from the host (smac-complete PROBES note); the fw-RAM ISR counters above are the substitute |

**Who writes +0xE8 [V code]:** the SMAC event mask is *only* written by the band start/stop and the
start-completion save/restore: start saves it to the state table (`ldr [smac+0xE8]` at 0x4DF12, store at
0x4DF1A to [table+0x84]) and sets **0x3B** (0x4DF1E/0x4DF20); stop/restore writes +0xE4=0xFFFFFFFF and
writes the saved value back to +0xE8 (0x4DFA6-0x4DFBA); the start-completion path (0x4B6E6-0x4B6FA)
also acks +0xE4 all-ones and restores +0xE8 from [table+0x84], then clears +0x8FC bit2. The four IRQ
bodies only **read** the mask bits (body 47 bit0 at 0xAEC74, body 51 bit7 at 0xAEB80, body 52 bit8 at
0xAEA9C, producer bit2 at 0xB53B2) - and the producer is the only writer of +0xE4=4 on completion.
Boot init writes 0xC6000002 to +0xE8 [V* beacon-driver-id T1; the literal 0xC6000002 is present as init
table data at CA 0xD20D0 / 0x1134AF / 0x11478B].

**Which boot-time sequence can leave bit2 set, or clear it:** clear = any completed start (writes
0x3B bit2=0 at 0x4DF20; and the completion restore re-applies a saved value that is bit2-clear on the
benches so far: 0xC6000002). Set = (i) a stop path restoring a saved mask that has bit2 set, i.e. a
save made while the mask was masked (hardware reset default, or an interleaved stop) - the stop path
0x4DFA6-0x4DFBA / the completion 0x4B6EE-0x4B6FA is the only writer that can *re-introduce* a masked
value; (ii) a host raw write to device CA 0x400420E8 (no driver path does this). Important refinement
to the class-route lane's wording: a band start that merely *did not complete* leaves the transient
0x3B in place - **bit2 clear**, i.e. more permissive, not masked. The masking state can only come from
a restore of a masked saved value (or the reset default), not from an aborted start. That is testable
read-only: read live +0xE8 **and** the saved copy at [table+0x84]; live==saved==bit2-clear excludes a
persistent mask; a bit2-set saved copy explains a later masked interval even if a post-hoc live read
was taken after a restore.

### 4b. Read-only discrimination: masked/transient RX loss vs stamp-level loss

Three reads in the same boot, no writes: (1) post-AP-start, pre-client: smac ptr + mask + ack + saved
mask + saved mode (the rung's existing `cat rx_attrib` occurs at exactly this point - lineA-box.sh
lines 146-153); (2) post-stimulus: the same; (3) the A16/A15 poststate cc block (cc0/cc1) pre/post
around the auth window.

| observation | interpretation |
| --- | --- |
| mask bit2 = 1 at a read | the RX-complete source is masked **at that time**: the producer cannot have moved +0xCC0 in that interval. A whole-band W1; if bit2 is 1 pre-stimulus, the auth window was gated unless a later start cleared it |
| mask bit2 = 0 both reads, saved copy bit2 = 0 | no persistent mask; a *transient* mask during the auth window is not excluded read-only (only the save/restore paths can create one, so it would require a band cyclic event in that window). A stamp-level loss (W2/W3) is the natural reading only if cc1 moved; **the cave's mask-toggle counter is the decisive in-boot witness** (sec. 5, E6) |
| bit2 = 0 and live mask != saved copy | a start/stop or completion write happened between the save and the read: treat the boot as having taken a different SMAC start/completion path; correlate with the mode word (0xF3BD027B = alternate path) and with the band-state words |
| mode word = 0xF3BD027B pre-client | the alternate SMAC completion path ran (sec. 1.4): this *is* a start-phase difference, not a stamp difference; it makes the mask/start-completion candidate live for that boot |
| cc0 delta = 0 across the auth window, mask bit2=0, mode word normal | no PPDU completion at all: W1 at the MAC/INTC level with the SMAC mask rules out; escalate to the MAC admission/INTC decode (class-route M2) |
| cc0/cc1 delta > 0 and mask bit2=0 | the producer and decoder ran; the loss is downstream (stamp/route/gate) - W2/W3; the cave decides |

The mask row must be interpreted with the **whole-band** caveat the class-route lane already states:
bit2 gates every SMAC RX-complete event, so a persistent masked state cannot produce "probes
delivered, auth not" within one interval. Its value is proving/disproving a *window* blackout (and
explaining a no-entry boot where **nothing** was delivered); a transient is the only per-frame form,
and only the cave E6 counter (entries vs bit2-set returns) proves it in-boot.

### 4c. Sanity check: the measured stamp of delivered frames

The class-route lane's established datum: delivered broadcast/mgmt frames carry **class = 1**, route
word **0x0040** (route bits 2-3 = 0, D2 bits 4-6 = 0x40, i.e. "default management classification,
host route, D2 accepted") - wifi-class-route REPORT sec. 1.3; the driver's rx_parse decodes
`HIMG2_RX_INFO_CLASS=8` (bits 7:4) and `HIMG2_RX_INFO_ROUTE=0x15` (u16) from the delivered g1 id13
payload (hi5622_rx_parse_logic.h:73-74; the delivered-probe evidence line is round-86's
`rx_parse ... class=1 ... subtype=0x04`, V-B1). This matches this decode exactly: raw +0x1F high
nibble 1 -> rxinfo[8].7:4 = 1; raw +0x2A = 0x0040 -> rxinfo[0x15] = 0x0040; route!=8 -> host route,
D2 never tested. **Therefore the recorded 0x403B82CC=0x00004f2e / nibble-7 is NOT the per-frame class
stamp**: it is the RC-block class/forward source that the boot template packer copies into 0x16FBB8
bytes (sec. 1.3); the frame stamp is the MAC's own class nibble in the received descriptor (1 for
delivered mgmt on our bench), and the auth's stamp remains [U] until a delivered auth or the cave.

---

## 5. Q4 - THE CAVE DESIGN: FC-keyed per-gate counter cave (STAGED / NOT AUTHORIZED)

**Documentation-only design. NOT AUTHORIZED: no build, no deploy, no fire without an explicit human
go-ahead and the Lead's fire preflight (section 5.9).**

### 5.1 What it must answer, and why the read-only set cannot

The existing rung can prove W4 (lastauth snapshot) and can *positively* witness W2 only via
item20/21/fmt_stamp (A14 sec. 11.7 / A15 / A16). It cannot name a pre-SPLIT gate (W3), cannot prove
W2's D2-reject form, cannot separate W1 from W3, and the log store is empty/filtered on this image
(A16 sec. 1). The cave therefore counts, in one boot and keyed by the MPDU frame-control (FC) byte:

1. how many frames the **MAC/firmware actually decoded into the CRX builder**, split by FC class
   (auth 0xB0 vs probe-request 0x40 vs other mgmt vs non-mgmt) - the W1/W3 boundary;
2. which **pre-SPLIT gate dropped** the auth (Gclass, G4, S4, S5, class resolve) and which
   **class/D2 drop** consumed it (0x984 / 0x6ED / 0x6FC), FC-keyed - the W3 (and R1-D2) naming;
3. which **route the MAC stamped** for the auth: route==8 local (and within it D2 accepted vs
   rejected) vs route!=8 host - the W2/host-route decision;
4. whether the **RX-complete mask bit2** ever returned a PPDU completion on that boot (whole-band W1
   witness, section 4).

Discipline (proven by PD9/PD11/PD5C, extended here): behaviour-identical counter instrumentation:
only BL/branch trampolines to a cave in the PD4 zero gap, no re-routing, no new branch targets outside
the cave, no arm gate required for the CORE build (pure counters; the host only LOADS the image), all
patched windows byte-asserted, base = the accepted PD4 image. **Do not include the PD5B class-compare
patches (cmp #0x70) in this image** - they are a behaviour change and would confound the class-stamp
question. The A17 image must be vendor decision logic + counters only.

### 5.2 Candidate patch sites (exact CA / file / len / source hash / trampoline)

All source windows below were re-hashed this session from the **PD4 base** image and were byte-identical
to the vendor image (verified for every row); `source_sha16` = first 16 hex of sha256(window).
A14's candidate list is mapped column by column; "CORE" = build 1 (fits the 0x108280 cave),
"EXT" = optional build 2 (extra cave island; see 5.3/5.10).

| id | site CA (file) | len | role (A14 gate) | now (vendor/PD4 bytes) | patch | source_sha16 (PD4) | build |
| --- | ---: | ---: | --- | --- | --- | --- | --- |
| **S0** | 0xB9820 (0x79820) | 4 | builder-entry / first-frame FC (the W1/W3 boundary) | `ldrb.w r7,[r0,#-31]` | `bl E0`; E0 counts FC=[r0], then replays the ldrb | 2596fd283cc53cb5 | **CORE** |
| **S1** | 0xB9864 (0x79864) | 6 | Gclass 0xB9864 (drop class {0,3}) | `cmp r4,#3; beq 0xB989A; cbz r4,0xB989A` | `b.w E1` + nop; E1 counts the class histogram then replays the compare/branches | 27c33c94faac1fb0 | **CORE** |
| S2 | 0xB9A8A (0x79A8A) | 4 | G4 0xB9A84 (hdr-len > frame-len) | `cmp r2,r3; bhi 0xB9AE0` | `bl E2`; E2 counts pass/drop FC-keyed, replays cmp/bhi, branches 0xB9A8E / 0xB9AE0 | eba1fcebfa0bc716 | EXT |
| S3 | 0xB9AAC (0x79AAC) | 4 | S4 reject log 0x9F5 | `bl 0x41F90` | `bl E3a`; count then tail-call 0x41F90 | ac34fa0b2149114e | EXT |
| S4 | 0xB9B44 (0x79B44) | 4 | S4 reject logs 0x9EE / 0x9FF | `bl 0x41DF4` | `bl E3b`; count then tail-call 0x41DF4 | df07cc87f940a9ca | EXT |
| S5 | 0xB9B5E (0x79B5E) | 4 | S4 reject log 0x3B7 | `bl 0x41DF4` | `bl E3c`; count then tail-call 0x41DF4 | 40517a662e8b1123 | EXT |
| S6 | 0xB9B92 (0x79B92) | 4 | S5 class-object missing log 0x384 | `bl 0x41F90` | `bl E3d`; count then tail-call 0x41F90 | 4732f5be8c870d92 | EXT |
| S7 | 0xB9BC0 (0x79BC0) | 4 | S5 window-record missing log 0x36F | `bl 0x41DF4` | `bl E3e`; count then tail-call 0x41DF4 | ce1fdd2f8c2dab60 | EXT |
| **S8** | 0xB9D10 (0x79D10) | 4 | Gmgmt#1 (0x984) / Gmgmt#2 (0x6ED) / D2 (0x6FC) shared drop log | `bl 0x41F90` | `bl E4`; E4 counts by r1 (log id) x FC, then tail-calls 0x41F90 | 09984e2841f33a3b | **CORE** |
| **S9** | 0xB9D20 (0x79D20) | 4 | SPLIT 0xB9D16-0xB9D20 branch | `bne.w 0xB9EAA` | `bl E5`; E5 counts route/D2 by FC then replays the split (`bx lr` -> 0xB9D24 local, `b.w 0xB9EAA` host) | c2e5ed623f2b3cf3 | **CORE** |
| **S10** | 0xB53AE (0x753AE) | 4 | SMAC producer first gate: RX-complete mask bit2 (whole-band W1) | `ldr.w r3,[r3,#0xE8]` | `bl E6`; E6 counts producer entries and bit2-set returns, replays the ldr | 111ee307e2040513 | **CORE** |

Notes: S9 is the *exact same CA and source window* as the built PD11 split site (recipe
PD11-FILTER.recipe.json S3, source_sha16 c2e5ed623f2b3cf3, patched_hex 4ef0cefa for `bl 0x1082C0`);
the A17 site bytes differ only because the cave base/entry differ. A14's other candidates are covered
as follows: **builder call 0xBA48A** - not hooked; S0 at 0xB9820 gives the same "decoded into the
builder" FC histogram without a nested accessor call in the cave; **local-report path 0xBD738/0xBD7DE**
- not hooked; it is reachable only through S9 route==8 and is already witnessed read-only by
item20/21 + fmt_stamp (A15/A16) - the E5/E4 pair names the route and the D2 reject directly; **post
0x102760 / g1 id13** - not hooked; W4 is already read-only via the lastauth snapshot and item13. The
S4/S5 hook choice (log-call sites rather than the window compares) is deliberate: the log calls are
single 4-byte BL sites on the *always-executed* reject path, so one trampoline names a gate without
touching the multi-exit compare family (0xB9A8E-0xB9B98).

### 5.3 Cave layout, counter storage, and host read-back

Storage decision: a reserved **firmware-RAM byte array inside the PD4 zero static-data gap** (the
classic PD9/PD11 mechanism), **not** the log chunk queue - the log queue is filtered and streamed and
was empty on the bench (A16 sec. 1), so it cannot be a reliable counter store.

PD4 census this session: the contiguous zero gap is **CA 0x10827E..0x108413** (406 bytes; verified
all-zero in PD4 and the vendor image; the PD9/PD11/PD5C caves used 0x1082C0..0x10839F inside it). A17
uses:

| block | CA | host phys | size | content |
| --- | ---: | ---: | ---: | --- |
| cave code + literals | **0x108280** (file 0xC8280) | 0x407C0280+ | <= 0x140 (320 B) | E0..E6 entry code + `classify` routine + literals (counter base 0x001083C0, wrapper targets) |
| counters | **0x1083C0..0x1083FF** (file 0xC83C0) | **0x407C03C0..0x407C03FF** | 64 B | the counter matrix below; zero in the image, written only by the cave at runtime |
| spare | 0x1083C0+56..0x1083FF | - | - | optional arm cell (0x1083F8) / extended counters |

Counter matrix (all u8; key `fc` = 0 auth 0xB0, 1 probe-req 0x40, 2 other management, 3 non-management;
read as aligned u32 words via `bar0read3 0x407C03C0 + 4*k`; wrap-aware deltas per byte):

| CA | phys word | content |
| ---: | ---: | --- |
| 0x1083C0 | 0x407C03C0 | **E0 builder-entry FC histogram**: byte0 auth, byte1 probe-req, byte2 other mgmt, byte3 non-mgmt |
| 0x1083C4 | 0x407C03C4 | **E1 Gclass class-nibble histogram**, classes 0-3 |
| 0x1083C8 | 0x407C03C8 | E1 classes 4-7 |
| 0x1083CC | 0x407C03CC | E1 classes 8-11 |
| 0x1083D0 | 0x407C03D0 | E1 classes 12-15 |
| 0x1083D4 | 0x407C03D4 | E2 G4 pass[fc] |
| 0x1083D8 | 0x407C03D8 | E2 G4 drop[fc] |
| 0x1083DC | 0x407C03DC | E4 drop 0x984 (Gmgmt#1)[fc] |
| 0x1083E0 | 0x407C03E0 | E4 drop 0x6ED (Gmgmt#2, local path)[fc] |
| 0x1083E4 | 0x407C03E4 | E4 drop 0x6FC (D2 reject, local path)[fc] |
| 0x1083E8 | 0x407C03E8 | E5 split: route==8 AND D2==0x40 (local report)[fc] |
| 0x1083EC | 0x407C03EC | E5 split: route==8 AND D2!=0x40 (the 0x6FC drop set)[fc] |
| 0x1083F0 | 0x407C03F0 | E5 split: route!=8 (host route)[fc] |
| 0x1083F4 | 0x407C03F4 | E6 producer: byte0 entries, byte1 RX-complete-mask-bit2-set returns |
| 0x1083F8 | 0x407C03F8 | spare (optional arm cell at 0x1083F8 = 0x407C03F8, magic 0x5A, fail-closed: counters still count when unarmed unless the arm check is added) |
| 0x1083FC | 0x407C03FC | spare |

(EXTENDED build only: the S2 G4 pass/drop counters are already E2 (0x1083D4/D8); the S4/S5 reject
gates S3-S7 need 5 more byte counters, which do NOT fit next to E4 inside the 0x1083A0.. block - put
them in the second zero run **CA 0x108557..0x10855B** (the 157-byte run at 0x108557; use the S3-S7
entries' counter-base literals to point there). That second run is a *periodic zero run inside a
0xF0-stride data region* (0x108429/0x108467/0x108519/...); it has **never been used by a fired image**,
so a reference census (no code/literal addresses inside it) is a build precondition before using it.
Prefer the CORE build first.)

### 5.4 Cave code design (entry by entry; register discipline)

Common `classify` subroutine: input r2 = FC byte0, output r1 = fc index 0..3, clobbers r3:
```
classify:                      @ r2 = MPDU FC byte 0
    lsrs  r1, r2, #2
    and   r1, r1, #3           @ 802.11 type: 0 mgmt, 1 ctrl, 2 data
    cbz   r1, 1f
    movs  r1, #3
    bx    lr
1:  and   r3, r2, #0xf0        @ subtype nibble
    movs  r1, #2               @ other management
    cmp   r3, #0xb0            @ authentication
    bne   2f
    movs  r1, #0
    bx    lr
2:  cmp   r3, #0x40            @ probe request
    bne   3f
    movs  r1, #1
    bx    lr
3:  bx    lr
```
(~22 bytes. Every entry that calls it pushes lr; entries with no nested call never touch the stack -
S1/S2/S9 tail-branch only. Push groups are kept 8-byte aligned (4-register pushes) or contain only lr
where the callee uses no stack, so SP 8-alignment parity is preserved against the builder's own
prologue: builder `stmdb` of 8 regs + `sub sp,#228` leaves SP at 4 mod 8; a 4-register push keeps the
same parity, a single-register push flips it, therefore lr-only pushes are used only where no deeper
stack access happens.)

Per-entry contracts (the CORE set; addresses are symbolic, the build resolves them):

```
E0 (site S0 0xB9820; entry r0 = FCptr = slotbase+0x3C from 0x40CCE)
    push {r0, lr}              ; 8 B; r1-r3 caller-saved and dead here
    ldrb r2, [r0]              ; MPDU FC byte 0
    bl   classify              ; r1 = fc index
    ldr  r12, =0x001083C0      ; counter base
    ldrb r3, [r12, r1]
    adds r3, #1
    strb r3, [r12, r1]
    pop  {r0, lr}
    ldrb.w r7, [r0, #-31]      ; REPLAY the replaced instruction (forward-flag byte)
    bx   lr                    ; -> 0xB9824

E1 (site S1 0xB9864; branch target - no call, no lr; r4 = class nibble, r7 = log obj)
    ldr  r12, =0x001083C4
    ldrb r3, [r12, r4]         ; 16-byte class histogram indexed by the 0..15 nibble
    adds r3, #1
    strb r3, [r12, r4]
    cmp  r4, #3
    beq.w 0xB989A              ; REPLAY: vendor class==3 drop-all
    cmp  r4, #0
    beq.w 0xB989A              ; REPLAY: vendor class==0 drop-all
    b.w  0xB986A              ; REPLAY: vendor pass path

E2 (site S2 0xB9A8A; call; r2 = rxinfo[2], r3 = rxinfo[0x11], r5 = rxinfo)
    push {r2, r3, r4, lr}     ; 16 B (4-register push, parity kept) - save the compare inputs
    ldrb r2, [r5, #0x30]      ; MPDU FC byte 0
    bl   classify             ; r1 = fc index
    ldr  r2, [sp, #0]         ; restore rxinfo[2]
    ldr  r3, [sp, #4]         ; restore rxinfo[0x11]
    ldr  r12, =0x001083D4
    cmp  r2, r3
    bhi  .Ldrop
    ldrb r3, [r12, r1]        ; G4 pass[fc]++
    adds r3, #1
    strb r3, [r12, r1]
    pop  {r2, r3, r4, lr}
    b.w  0xB9A8E             ; REPLAY: pass
.Ldrop:
    ldr  r12, =0x001083D8
    ldrb r3, [r12, r1]        ; G4 drop[fc]++
    adds r3, #1
    strb r3, [r12, r1]
    pop  {r2, r3, r4, lr}
    b.w  0xB9AE0             ; REPLAY: vendor G4 drop (log 0x9A4)

E3a..E3e (sites S3/S4/S5/S6/S7; call; r5 = rxinfo; original args r0=log obj, r1=log id, r2=arg
  must reach the wrapper unchanged; the wrapper is tail-called with bx so its return goes to site+4)
    push {r0, r1, r2, r3, r12, lr}   ; 24 B (6 registers -> parity kept); saves args + lr
    ldrb r2, [r5, #0x30]
    bl   classify                    ; r1 = fc index
    ldr  r12, =0x00108557               ; EXT counters live in the second zero run (5.3):
                                       ; S3->0x108557, S4->0x108558, S5->0x108559,
                                       ; S6->0x10855A, S7->0x10855B (byte increments)
    ldrb r3, [r12, #<0..4>]
    adds r3, #1
    strb r3, [r12, #<0..4>]
    pop  {r0, r1, r2, r3, r12, lr}
    ldr  r12, =0x41F90               ; or 0x41DF4
    bx   r12                         ; tail call; wrapper returns to site+4

E4 (site S8 0xB9D10; tail-call; r5 = rxinfo; the log id is in r1, args in r0/r1/r2)
    push {r0, r1, r2, r3, r4, lr}    ; 24 B (even register count -> parity kept)
    ldrb r2, [r5, #0x30]
    bl   classify                     ; r1 = fc index
    ldr  r1, [sp, #4]                 ; original log id (saved copy)
    movw r3, #0x0984
    cmp  r1, r3
    beq  .L984
    movw r3, #0x06ED
    cmp  r1, r3
    beq  .L6ED
    movw r3, #0x06FC
    cmp  r1, r3
    beq  .L6FC
    b    .Ltail
.L984:  ldr r12, =0x001083DC ; (base + 1-byte fc index) ++
.L6ED:  ldr r12, =0x001083E0 ; ...
.L6FC:  ldr r12, =0x001083E4 ; ...
.Ltail: pop {r0, r1, r2, r3, r4, lr}
    ldr  r12, =0x41F90
    bx   r12

E5 (site S9 0xB9D20; branch entry - no lr from a BL; r3 = (rxinfo[0x15] & 0xC) already)
    push {r4, lr}                    ; 8 B; save lr only for the classify call; r4 scratch
    ldrb r2, [r5, #0x30]
    bl   classify                    ; r1 = fc index
    cmp  r3, #8
    beq  .Lroute8
    ldr  r12, =0x001083C0
    ldrb r4, [r12, #0x30]            ; (real .S: base 0x1083F0 + fc index, per the table)
    adds r4, #1
    strb r4, [r12, #0x30]
    pop  {r4, lr}
    b.w  0xB9EAA                    ; REPLAY: vendor delivery entry
.Lroute8:
    ldrh r0, [r5, #0x15]
    and.w r0, r0, #0x70
    cmp  r0, #0x40
    beq  .Ld2ok
    ldr  r12, =0x001083C0
    @ E5 D2-reject counter 0x1083EC + fc index ++
    pop  {r4, lr}
    bx   lr                         ; -> 0xB9D24 (vendor local path)
.Ld2ok:
    ldr  r12, =0x001083C0
    @ E5 D2-accepted counter 0x1083E8 + fc index ++
    pop  {r4, lr}
    bx   lr                         ; -> 0xB9D24 (vendor local path)

E6 (site S10 0xB53AE; call; r3 = SMAC base; r3 must carry the loaded mask on exit)
    push {r0, r1, r2, r12}          ; 16 B; r3 must survive as the loaded mask -> not pushed
    ldr  r3, [r3, #0xE8]            ; REPLAY the replaced ldr.w r3,[r3,#0xE8]
    ldr  r12, =0x001083F4
    ldrb r0, [r12, #0]
    adds r0, #1
    strb r0, [r12, #0]              ; E6 byte0: producer entries
    tst  r3, #4
    beq  .Lnomask
    ldrb r0, [r12, #1]
    adds r0, #1
    strb r0, [r12, #1]              ; E6 byte1: bit2-set returns (whole-band mask)
.Lnomask:
    pop  {r0, r1, r2, r12}
    bx   lr                         ; -> 0xB53B2 (lsls r3,#29) with r3 = the mask word
```

**The E2/E3/E5 register contracts are the build-time hazards called out here on purpose:** E2 must
preserve the original r2/r3 while counting and replay `cmp r2,r3`; E3 must preserve lr for the tail-called
log wrapper while calling classify; E5 must keep the vendor branch targets and restore lr. The future
build must include a register/stack lint (PD9/PD11 style: no BL inside a trampoline cave except the
common classify, push groups 8-byte-aligned, no r4-r11 clobber except E4's saved r4, every replay
instruction present) and a full disassembly of every entry before patching.

### 5.5 Patch mechanics (byte patch / trampoline / veneer)

- **BL trampolines (4 B)** at S0, S2, S3-S8, S10: the site's original instruction is replaced by
  `bl <entry>`; the entry replays the replaced instruction and either returns (`bx lr`, LR = site+4)
  or tail-calls the original callee (`bx` via a literal; the callee returns to the site's original
  return address) - exactly the PD9/PD11 discipline.
- **Branch + nop (6 B)** at S1 (Gclass is a 6-byte compare/branch sequence): `b.w <entry>` + `nop`; the
  entry replays the three compares and tail-branches to the vendor pass/drop targets. This is the
  PD5C site pattern (6-byte class cave), minus the behaviour change.
- **Branch trampoline (4 B)** at S9: replaces `bne.w 0xB9EAA` exactly as PD11's S3 does; the entry replays
  the split with `bx lr` for route==8 (falls through to 0xB9D24) and `b.w 0xB9EAA` for route!=8.
- **No veneers needed:** every BL/B.W target (sites 0xB5xxx/0xB9xxx -> cave 0x108280) is far inside
  the +/-16 MB Thumb BL/B.W range; the cave has no call to a target outside the image.
- **Register/stack rules:** the builder keeps r4-r11 callee-saved; every entry touches only
  r0-r3/r12 (except E4 which saves/uses r4). Push groups are 4-register (16 B) or 8 B with r4; entries
  with an lr-only push have no nested stack use. No entry writes outside its counters.
- **Counters are byte RMWs in one builder context**; the 2.4-only rung has one band active (no band1
  AP), so no cross-band race in practice. If both bands can run, increments can be lost - acceptable
  for presence/absence and named as an assumption.

### 5.6 Build / apply / verify procedure (host-only, offline)

Base: `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` (sha256 cfe24bfb...3037b1, 928,920 B).
Artifact: a NEW local file, e.g. `/home/shibbityshwab/fwpatch17/FIRMWARE.A17.bin`; never overwrite
`FIRMWARE.bin`/`FIRMWARE.PD4.bin` on the box; deploy it as an added file and keep PD4 as the rollback base.

1. **Cave assembly (repo toolchain, absolute link addresses; PD11 evidence/build.txt pattern):**
   ```
   TC=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-
   mkdir -p /tmp/a17/build && cd /tmp/a17/build
   $TC-as -mcpu=cortex-a9 -mthumb -o cave.o a17_cave.S
   $TC-ld -Ttext=0x108280 -e 0x108280 -o cave.elf cave.o
   $TC-objcopy -O binary --only-section=.text cave.elf cave.bin
   stat -c 'cave bytes=%s' cave.bin            # SIZE GATE: must be <= 320 (0x140); else rebuild without EXT entries
   $TC-nm cave.elf | sort                      # E0..E6 entry addresses for the site patches
   $TC-objdump -d cave.elf > cave.dis          # KAT: every entry's replay/branches, push/pop balance
   # per-site 4-byte (or 6-byte S1) trampolines, one .S each, e.g.:
   printf '.syntax unified\n.thumb\n.section .text\n.global site\nsite:\n  bl 0x1082XX\n' > site_S0.S
   $TC-as -mcpu=cortex-a9 -mthumb -o site_S0.o site_S0.S
   $TC-ld -Ttext=0xB9820 -e 0xB9820 -o site_S0.elf site_S0.o
   $TC-objcopy -O binary --only-section=.text site_S0.elf site_S0.bin   # 4 B
   ```
   (The lineA-box.sh fw argument is ${1:-FIRMWARE.PD4.bin}` in build/lineA-box.sh: the A17 blob is
   loaded by passing it as that argument - see 5.6.4.)
2. **Recipe JSON** (`hi5622-fw-patch-recipe/1`; PD11-FILTER.recipe.json is the schema/format
   template): one segment per site with `file = CA-0x40000`, `len`, `source_sha16` from the table in
   sec. 5.2, `patched_hex` from the site .bin, `isa: thumb`, `expect` = the entry symbol; one segment
   for the cave `file 0xC8280`, `len = cave.bin size`, `source_sha16 = 7b6436b0c98f6238` (the all-zero
   0x140 window sha16; recompute for the actual len), `patched_hex` = cave.bin hex. The counter block is
   NOT a segment: it is already zero in PD4 and is written only at runtime.
3. **Build / verify (generic builder):**
   ```
   PY=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python
   B=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
   $PY $B --build A17 --recipe-file a17.recipe.json \
       --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
   $PY $B --verify /home/shibbityshwab/fwpatch17/FIRMWARE.A17.bin --recipe-file a17.recipe.json
   $PY $B --verify-manifest /home/shibbityshwab/fwpatch17/manifest.json
   sha256sum /home/shibbityshwab/fwpatch17/FIRMWARE.A17.bin    # 928,920 B
   ```
   KAT gates: image length unchanged; image header file 0x00..0x4F identical to PD4; the diff census
   must contain ONLY the site windows + the cave window, every differing byte inside a recipe window;
   every source_sha16 matches; `objdump` of each patched site decodes to the intended bl/b.w.
4. **Deploy (attended fire only; see 5.9):** scp the blob to `/lib/firmware/hi_wifi/FIRMWARE.A17.bin`,
   sha256-verify on the box, fresh power cycle, load with the accepted R5 line **changed only in
   `fw_path=hi_wifi/FIRMWARE.A17.bin`** (the rung passes the fw name as argument 1 to build/lineA-box.sh,
   `fw_path=hi_wifi/$FW`; the tracked copy opensource/docs/incoming/wifi-emission-control/tools/lineA-box.sh
   is byte-identical). No driver change, no new parameter, no module rebuild.

### 5.7 Fire / read-back procedure (one boot, read-only stimulus)

1. H0 preconditions (RUNBOOK/fire-preflight): bench link PASS, recovery door READY, human present,
   `tools/fire-preflight.sh` PASS; record git rev, PD4/A17 shas, module sha.
2. Deploy (5.6.4); fresh power cycle; ONE load (no retry); wait AP-ENABLED; record
   `cat $P/boot $P/status` (page golden 0x86807FEF, state 1, mask 0).
3. **Pre-stimulus read (t0):** `bar0read3` the counter words 0x407C03C0..0x407C03FC (16 aligned
   u32 = 64 bytes); also read the section 6 start-state rows and the existing `rx_attrib`/`poststate`
   (pre-client rows already captured by the rung, lineA-box.sh lines 146-153); record dmesg `rx_parse`
   delivered-frame lines (class/route ground truth).
4. **Stimulus:** the standard on-air client auth burst (KEEPALIVE_MS=0, isolated stimulus), wait ~5-10 s;
   keep the window short (u8 counters wrap; the AP's own traffic also moves E1/E2).
5. **Post-stimulus read (t1):** the same counter words + rx_attrib/poststate + dmesg (g1 id13/id20/id21,
   auth30, lastauth snapshot).
6. Compute per-byte deltas `(t1-t0)&0xFF`; decode with the matrix in 5.8; record everything in the wave
   directory (evidence under build/linux-kbuild/waves/, local). Optional arm-cell variant: if the build
   added E6's arm check, reset/arm the counters at t0 by writing the arm byte (bar0write3 0x407C03F8
   = 0x5A after AP-ENABLED, PD11 precedent); the CORE build needs no host writes at all.
7. **Revert/retire:** reboot to the normal rung (fw_path=hi_wifi/FIRMWARE.PD4.bin); the A17 blob stays a
   file, nothing is flashed; remove the A17 file if desired; do not re-load the diagnostic image.

### 5.8 The one-boot decision matrix (counter deltas -> verdict)

Let `E0..E6` denote the byte deltas (auth fc=0 = 0xB0; probe fc=1 = 0x40).

| observation | verdict | next |
| --- | --- | --- |
| **E0 auth == 0** and E0 probe/other > 0 | the MAC/firmware decoded mgmt frames but **not the auth** -> **W1**. If E6 entries > 0 and E6 masked == 0, the RX-complete mask did not drop them -> MAC-level (admission/address filter; class-route M1/M2). If E6 entries == 0 -> the SMAC producer never entered (INTC/mask-level) | read the sec. 6 mask rows + saved mask; class-route admission probe pack; no further firmware instrument needed for the mask axis |
| E0 auth == 0 and E0 probe == 0 and E6 entries == 0 | nothing reached the SMAC producer: whole-band/INTC fault | check mask bit2 and MAC enables (sec. 6); STOP if page/mask anomaly |
| E0 auth > 0 and **E6 masked > 0** | the RX-complete mask bit2 was set for some completions on this boot: whole-band W1 window confirmed; correlate with the mask/saved-mask rows and the mode word (0xF3BD027B = alternate start path) | record; the mask/start-completion axis is live (section 4) |
| E0 auth > 0, E4 0x984[auth] > 0 | Gmgmt#1 class drop: the auth's **live class nibble != 1** -> W3 named (class stamp cause) | read E1 class histogram to see the auth's class value; cross-check the class-stamp question (sec. 1.3) |
| E0 auth > 0, E5 route8-D2ok[auth] > 0 | **W2**: the auth took the firmware-local report route and was D2-accepted; the dispatcher/FUN_8F77C was never entered. The report's suppression (user+0x3D==3 / formatter) is a separate read | read item20/21 + fmt_stamp (A15/A16): item20 delta > 0 or fmt_stamp change confirms the report actually ran |
| E0 auth > 0, E5 route8-D2rej[auth] > 0 | **W2-D2**: route==8 but D2 != 0x40 -> the vendor 0x6FC drop; the surviving R1 form | record; this is R1 confirmed in its drop form |
| E0 auth > 0, E5 hostroute[auth] > 0 | the auth was **host-routed** (route != 8): W2/W3 intake excluded; cross-check W4 (lastauth snapshot) - if the snapshot also updates, W4; if host-routed but no snapshot, the loss is post-dispatch (A9/A12) | read authgate + lastauth + item13; A12 post-append decision |
| E0 auth > 0, no 0x984, no split bucket, E1 class {0,3} count rose | **Gclass drop** (class 0 or 3): W3 named (class stamp cause) | record E1; the class-stamp axis |
| E0 auth > 0, no 0x984, no split bucket, no class {0,3} inc | died at G4 or S4/S5 (A14 sec. 11.4 stages #6-#8): the EXT build (S2/S3-S7) names it; CORE build leaves it as W3-by-elimination | decide whether EXT is worth a second boot |
| E0 probe == 0 but delivered probes exist in dmesg | the FC classifier/main harness mismatch (e.g. the stimulus window missing) - not a verdict; re-window | check timing |

### 5.9 Safety rules (STAGED; the fire requires an explicit human go-ahead)

- **STAGED / NOT AUTHORIZED**: this section is a procedure, not an authorization. No build/deploy/fire
  until the Lead's fire queue names this image and a human is at the bench with the recovery door
  READY (`tools/recovery-card.sh`).
- **Attended fire, fresh power cycle, ONE load attempt, no retries.** If the handshake page is not the
  golden value or the status mask is nonzero, record and STOP (the known boot variance): power-cycle,
  at most one retry later, no image/value retries.
- **Recovery door armed first**: physical power-off + RESET held through the counter + TFTP
  (`tools/recovery-card.sh`); UART capture is READ-ONLY (`tools/uart-capture.sh`); never type to the
  tty; never write CA 0x400392F0; never read the RC misc window 0x10161000; never rmmod vendor modules.
- **No flash writes.** The cave is a firmware *blob* loaded through the driver's fw_path; deploy as an
  added file in /lib/firmware/hi_wifi/, keep FIRMWARE.bin / .PD4.bin untouched; rollback = reboot to
  PD4 (the image lives in RAM only). Do not touch the kernel/slot/trailer.
- **Boot-failure plan:** if the boot degrades (no SSH, page/mask anomaly), power-cycle and recover
  with the recovery card; the image is retired after the boot (diagnostic only).
- **Why it should be behavior-identical:** the CORE image contains only behaviour-preserving counter
  trampolines + a cave in the PD4 zero gap (vendor decision logic untouched; no class-compare patch).
  The remaining execution risk is boot-time (code execution in the zero gap has never been fired
  before - PD9/PD11/PD5C were built, PD5B/PD8 fired without a cave). A **qualification boot** is
  recommended before the full CORE: build a single-hook variant (S9 + one counter only, ~48-byte cave)
  and fire it first; if it boots, the cave mechanism is proven live and CORE follows in a later boot.
- **Stop conditions:** page/mask anomaly; AP fails to start; repeated crashes; all-zero counters after
  an active AP (the cave did not run - STOP and inspect, do not re-fire).
- Retire: revert to PD4, record the wave, close the diagnostic line.

### 5.10 Effort, artifacts, and what a future session must do

- **Host build effort:** ~2-4 h for the cave .S + site scripts + recipe + KAT (the PD11 lane's
  evidence/build.txt is the template); no driver work; no new module parameter. CORE cave projected
  ~190 B (5 entries + classify + literals) - fits the 320-byte code window; EXT adds the S4/S5 hooks and
  needs either a tight rewrite or the second zero run (5.3).
- **Fire effort:** one attended boot ~10-15 min including recovery-door setup and readout.
- **Analysis:** ~30 min with this matrix (sec. 5.8) + the sec. 6 rows.
- **Artifacts a future session must produce:** `a17_cave.S` (+ optional `a17_ext_cave.S`), per-site `.S`,
  `a17.recipe.json`, build KAT output, the built `FIRMWARE.A17.bin` + manifest, and a completed fire wave.
  Nothing in this decode authorizes running them.

---

## 6. Q5 - new read-only observables and probe additions (and the lever answer)

**New read-only observables found by this decode:** the SMAC start-state words (sec. 4a) and the
template class byte; the mode-word path semantics (sec. 1.4) makes the existing `mode+0x50` row a
boot-class witness. **No new host lever** (sec. 3): the decode refutes all direct levers and leaves only
the indirect MAC-admission / start-completion axes, for which the driver messages already posted are
not the answer.

**Probe addition (one patch to hi5622_cfg80211.c, style/guards of the existing attribution family; no
new module parameter, 93-param pin kept; fail-closed on `!windows_programmed`; fixed CAs only, each
pointer exact-matched before following, aligned u32 reads only, no writes/locks):**

| row | read | extraction | expected / discriminating meaning |
| --- | --- | --- | --- |
| `smacptr` | band0 `u32[rxctx+0x2A0]` CA 0x174E90 -> phys **0x4082CE90**; band1 CA 0x175CB8 -> **0x4082DCB8** | u32 | **0x40042000 / 0x40062000**; SKIPPED if not exact (do not follow) |
| `smacmask` | base+0xE8 -> phys **0x403FA0E8** / **0x4041A0E8** | u32 | steady after a completed band start **0x0000003B** (bit2 = RX-complete **0**; masked bits 0,1,3,4,5); boot-init 0xC6000002; **bit2=1 -> whole-band RX-complete gate shut** (section 4b) |
| `smacack` | base+0xE4 -> phys **0x403FA0E4** / **0x4041A0E4** | u32 | informational: producer writes 4 per completion, timer ISR 0x80, mask-ack `(…0x01000200)&~status`; a value unchanged across the stimulus = no SMAC activity; reading has no side effect, **never write** |
| `smac8fc` | base+0x8FC -> phys **0x403FA8FC** / **0x4041A8FC** | u32 | bit2 expected 0 (cleared by the start-completion path 0x4B6FE-0x4B70A) |
| `savedmask` | CA 0x1470A8+0x7C*band+0x84 -> band0 **0x407FF12C**, band1 0x407FF1A8 (corrected in A18) | u32 | the pre-start mask copy; live==saved==bit2-clear excludes a persistent mask; a bit2-set saved copy explains a later masked interval |
| `savedmode` | CA 0x1470A8+0x7C*band+0x90/0x94 -> band0 **0x407FF138 / 0x407FF13C** (corrected in A18) | u32 pair | the pre-start mode word pair; live +0x50 differs because the SMAC completion handlers write it after the save (sec. 1.4) |
| `smacother` | rxctx+0xCB8/0xCB9 -> CA **0x1758A8** -> phys **0x4082D8A8** (corrected in A18) | u32 bytes | CB9 = common-timer ISR fire counter (beacon lane: bench 9 vs 0 = a top discriminator); movement while +0xCC0 does not = other SMAC sources serviced -> RX-source-only fault |
| `tmplclass` | CA 0x16FBD7 (identity **0x40827BD7**; read aligned u32 at 0x40827BD4, take byte3) | u8 | **0x07** if the boot template packer ran with the recorded RC word 0x4f2e; 0x00/0xFF = packer did not run; 0x01 = the PD5 lane's datum reproduced (record; do not infer a frame class) |

Keep the existing rows unchanged (authgate, g1items item13/20/21, band0/1 lastauth, vaps, fmt_stamp,
user0 b3d, cc block, D2H latch, out1). The SMAC rows use the same `hi5622_fw_ram_read` (fw-RAM CAs) and
`hi5622_reg_read_ca` (device-IO CAs) helpers the rx_attrib block already uses; the device-IO reads are the
same class as the existing pair A/B and mode+0x50 reads (live-pinned, safe). Output stays one header +
a bounded row set (~2.5 KB), well inside PAGE_SIZE. Patch name suggestion
`0009-rx-attrib-smac-start-state.patch` (Lead integrates; the driver tree is not touched here).

**Discriminating interpretation (one capture):** smac ptr correct + mask bit2=0 + saved mask bit2=0 +
mode word 0xF3BF037B + auth not delivered => the RX-complete mask/start path is *not* the loss at that
time (stamp-level W2/W3; cave decides which gate). Mask bit2=1 (or saved bit2=1) => whole-band masked
window; the loss is upstream of every gate and the cave E6 counter will show it. Mode word
0xF3BD027B pre-client => the alternate SMAC completion path ran: treat the boot as an abnormal
start-phase boot and correlate the mask/saved rows (section 4). cc0/cc1 zero delta while mask bit2=0
=> W1 at the MAC/INTC level (the SMAC mask does not explain it; class-route M2/admission axis).

---

## 7. The route/class/D2 summary table (writer / field / input / host-settable / boot-varying)

| field | writer | value it can produce | fed by | host-settable? | boot-varying? |
| --- | --- | --- | --- | --- | --- |
| class nibble `u8[slotbase+0x1F]>>4` | SMAC RX classification (DMA'd completion record) | 0..15 (delivered broadcast mgmt live = 1; 0/3 = Gclass drop-all) | the MAC's internal RX classification; the per-address admission/chain state (indirect) | **No** (no CPU writer; the RC template words do not feed the RX descriptor) | only if the MAC classification differs per boot [U]; the auth's value is [U] |
| route bits `u16[slotbase+0x2A]` bits 2-3 | SMAC RX classification | 0 host, 8 local report, 4/0xC alternate-header family | the MAC classification/admission | **No** | per-boot if the MAC decides differently (the R1/W2 question) [I/U] |
| D2 bits `u16[slotbase+0x2A]` bits 4-6 | SMAC RX classification | 0..7 (0x40 = local-consume accepted) | the MAC classification (same word) | **No** | per-boot with the word |
| header-length codes bits 7,8-9,15 | SMAC RX classification | 24/30 (+2/+4) header adjustment | the MAC | **No** | frame-dependent |
| rxinfo[8], rxinfo[0x15] | CPU normalization (copy) | identity of the raw fields | the raw descriptor | n/a | inherits |
| the four RC class words 0x400002B0/C4/CC/D0 | reset/strap default (no writer in image; host window write did not stick) | config nibbles (7/7 class/fwd; pool {1,3}; ...) | RC block reset state | write does not stick [V*] | expected boot-invariant |
| template 0x16FBB8+0x1F / +0x1D / +5 | boot packer 0x46F84/0x4752C (reads the RC words) | byte 0x07 / 0x07 / pool {1,3} | RC config words | no (write-only from CPU, no reader of +0x1F) | boot phase only; expected invariant |
| mode word `[SMAC+0x50]` | band start save/transient (0x4DF20 saves, 0x4DEA0 sets -1, 0x4DF68 restores); **SMAC completion handlers 0xAE99E (0xF3BF037B) / 0xAEE7C (0xF3BF037B or 0xF3BD027B)** | 0xFFFFFFFF transient, 0xF3BF037B normal path, 0xF3BD027B alternate path | firmware SMAC start/completion state; **host `mode_words` write is overwritten** | indirect only (the pre-start attr write is overwritten) | **YES - the one confirmed boot-varying word** (entry 0xF3BF037B vs no-entry 0xF3BD027B) [V code + V* bench] |
| RX-complete mask `[SMAC+0xE8]` bit2 | band start 0x4DF20 (0x3B), completion restore 0x4B6FA, stop restore 0x4DFBA; boot init table 0xC6000002; ISRs only read | 0x3B / 0xC6000002 (bit2 clear) or a restored masked value (bit2 set) | start/stop/save-restore sequence | raw device-IO write only (no driver path); not a legitimate lever | possible (candidate; section 4) [U] |
| SMAC +0xE4 ack | producer 4/completion; timer ISR 0x80; mask-ack body 82/84; start/stop 0xFFFFFFFF | activity/ack coding | ISR activity | no (read-only observation) | per-event |

---

## 8. Evidence

### 8.1 Commands (host-only; toolchain and image pins)

```
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin   # 928,920 B 7fc87e20...c3ef311b
PD4=/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin                     # 928,920 B cfe24bfb...3037b1
OD=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
# CA = file offset + 0x40000; objdump may exit 139 on some start addresses - retry +-2/4/8 bytes
$OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 --start-address=0xB9780 --stop-address=0xB98C0 $FW  # entry/G2/G1/Gsel/Gclass
$OD ... --start-address=0xB98C0 --stop-address=0xB9A80 $FW   # normalization: class +0x1F, route/D2 +0x2A, memcpy
$OD ... --start-address=0xB9A80 --stop-address=0xB9BD0 $FW   # G4 / S4 / S5 + the shared log calls
$OD ... --start-address=0xB9CF0 --stop-address=0xB9E90 $FW   # Gmgmt#1, SPLIT, local path/D2
$OD ... --start-address=0xB9E90 --stop-address=0xB9EB0 $FW   # 0x6FC reject -> 0xB9D0E
$OD ... --start-address=0xB53A0 --stop-address=0xB53D8 $FW   # SMAC producer first gate (mask bit2)
$OD ... --start-address=0x4DE60 --stop-address=0x4DFC4 $FW   # band start/stop: +0x50/+0x54/+0xE4/+0xE8 save/restore
$OD ... --start-address=0x4B660 --stop-address=0x4B840 $FW   # start-completion restore (+0xE8, +0x8FC bit2)
$OD ... --start-address=0xAE8F0 --stop-address=0xAEA00 $FW   # mode-word writer A (0xAE970: 0xF3BF037B -> +0x50)
$OD ... --start-address=0xAEE10 --stop-address=0xAEE90 $FW   # mode-word writer B (0xAEE18: 0xF3BD027B/0xF3BF037B)
$OD ... --start-address=0x409E0 --stop-address=0x40D10 $FW   # 0x409EA slotbase / 0x40CBA rxinfo / 0x40CCE FCptr
$OD ... --start-address=0x46F80 --stop-address=0x47130 $FW   # template packer (type-1 path)
$OD ... --start-address=0x47520 --stop-address=0x47600 $FW   # template packer (type-3, our chip: RC+0x4C/0x50)
# whole-image census (343,524 lines) and literal scans
$OD -D -b binary -m arm -M force-thumb --adjust-vma=0x40000 $FW > /tmp/a17/full.txt
grep -nE 'strb(\.w)?\s+r[0-9a-z]+,\s*\[r[0-9a-z]+,\s*#31\]' /tmp/a17/full.txt   # class-byte writer candidates
grep -nE 'strh(\.w)?\s+r[0-9a-z]+,\s*\[r[0-9a-z]+,\s*#42\]' /tmp/a17/full.txt   # route/D2 writer candidates
# binary literal scans (python; .provision-venv):
#   0x0016FBB8 -> CA 0x471A0 (packer), 0x723E4 (health gate); 0xF3BD027B -> CA 0xAEEBC;
#   0xF3BF037B -> CA 0xAE9C4, 0xAEEC0, 0xD26D0; 0xC6000002 -> CA 0xD20D0, 0x1134AF, 0x11478B (init tables)
#   0x400002CC/C4/D0/B0 as literals: none (RC block is read through the 0x40000280 base register)
sha256sum $FW $PD4                     # 7fc87e20... / cfe24bfb... (both re-verified this session)
```

### 8.2 Key quotes (full windows in /tmp/a17/, regenerable by 8.1)

Normalization (0xB98F8-0xB9A56) - the class nibble and the route/D2 word are read raw and copied:

```
 b98fa: f787 f9e8  bl    0x40cce          ; FCptr = MPDU start
 b99cc: f810 2c1d  ldrb.w r2, [r0, #-29] ; raw u8[slotbase+0x1F] (class byte)
 b99d0: 0912       lsrs  r2, r2, #4
 b99d2: f362 1107  bfi   r1, r2, #4, #4   ; n[8].7:4 := class nibble
 b9a04: f830 cc12  ldrh.w ip, [r0, #-18] ; raw u16[slotbase+0x2A] (route/D2 word)
 b9a20: f00c 010c  and.w r1, ip, #12     ; route bits 2-3
 b9a24: 2908       cmp   r1, #8
 b9a26: f8ad c045  strh.w ip, [sp, #69]  ; n[0x15] := raw route/D2 word
 b9a2a: f040 83b5  bne.w 0xba198         ; route!=8: header-length adjustment, then rejoin
 b9a56: f008 f9f5  bl    0xc1e44         ; memcpy(rxinfo, n, 0x30)
```

D2 gate on the local branch and the shared 0x6FC log call (0xB9D4E-0xB9EAA):

```
 b9d4e: f003 0370  and.w r3, r3, #112    ; D2 = bits 4-6
 b9d52: 2b40       cmp   r3, #64          ; 0x40 = vendor consumes locally
 b9d54: f040 80a3  bne.w 0xb9e9e
 b9e9e: f89d 202c  ldrb.w r2, [sp, #44]
 b9ea2: f240 61fc  movw  r1, #0x6fc
 b9ea6: 0912       lsrs  r2, r2, #4
 b9ea8: e731       b.n   0xb9d0e
 b9d0e: 482f       ldr   r0, [pc, #188]
 b9d10: f788 f93e  bl    0x41f90          ; Gmgmt#1 (0x984), Gmgmt#2 (0x6ED), D2 (0x6FC)
```

SMAC producer first gate / the RX-complete mask (0xB53A4-0xB53B4) and the band start/stop mask
writers (0x4DE80-0x4DF20 / 0x4DFA6-0x4DFBA / 0x4B6E6-0x4B70A) are quoted in sections 1.2 and 4a.
Mode-word writers (0xAE996-0xAE99E and 0xAEE6C-0xAEE7C) are quoted in section 1.4.

### 8.3 Lane-doc citations (claims above that are not my own re-derivation)

- `wifi-emission-control/next/trackA/A14-intake-to-dispatch-gap.md` - the intake chain, the gate map,
  the SPLIT, W1-W4, the log store, the cave proposal (sec. 6.2/11.7), the authoritative CA/phys notes.
- `.../A9-post-snapshot-decode.md` - the caller append contract / FUN_8F77C flag census (post-dispatch);
  `.../A12-post-snapshot-lost-path.md` - the caller append gate and the post-append hcc/D2H ranking
  (quoted only; not re-derived); `.../A15-poststate-items.md` and `.../A16-poststate-witnesses.md` - the
  item13/20/21, fmt_stamp, user0 b3d and cc-block witnesses used by the cave's verification matrix.
- `wifi-class-route/REPORT.md` sec. 1.2 (the SMAC mask +0xE8/+0xE4 decode, the band start transient),
  sec. 1.3 (delivered-frame stamp class=1 route=0x0040), sec. 2/3 (the pair and the PKTRAM admission
  table), FIRE-RECIPE P0/P8/P9/P11-P13 and Phase 6-W1/W2.
- `wifi-rx-post-class/TABLES.md` T1/T4/T5/T7-T9 (the split, the log-id vocabulary, the PD5B/PD8/PD9
  artifacts and the cave discipline); REPORT sec. 3.2 (the init-template route falsified; the config
  word host-unwritable) and sec. 4 corrections.
- `wifi-rx-frame-filter/TABLES.md` T2/T3 (the split site bytes, the descriptor byte map, the 0x6FC
  set) and T5/T6 + `tools/pd11_cave.S` + `tools/pd11_site.S` + `evidence/build.txt` (the proven cave build
  procedure and the PD11 cave layout - the A17 design's direct template).
- `wifi-rx-class-gate/TABLES.md` T4/T9a-T9d and `W3-KNOB.md` (the RC-block class-source provenance,
  the template packers/literals, the host-write non-stick) - cited, not re-derived.
- `wifi-rx-smac-complete/TABLES.md` T1/T2/T5 and `PROBES.md` P2/P4/P6/P7 (the producer gate, the IRQ
  bodies, +0xE4/+0xE8 semantics, the INTC not host-mapped); `wifi-beacon-driver-id/TABLES.md` T1/T5/T6
  (the +0xE8 boot init value 0xC6000002, the per-band chain block, the CB9 ISR counter).
- `wifi-fw-admit/TABLES.md` (the set_mac/create/ordering facts) and `wifi-macrx-admit/PROBES.md`
  (P8 producer read 0x4082D8B0, pair-B context) - cited in the lever table.
- `rxdisp2/TABLES.md` T1/T2/T4/T5 (the chain wiring, the band counters, the builder gate matrix,
  the probe conversions).
- Driver tree /home/shibbityshwab/stockparity/tree (read-only): `hi5622_cfg80211.c` rx_attrib block
  (lines ~1000-1384: address conventions, mask/mode reads, the authgate row) and mode_words
  (lines 2222-2248); `hi5622_rx_parse_logic.h` 69-77 (HIMG2_RX_INFO_CLASS=8, ROUTE=0x15);
  `hi5622_rx_parse.c` 78-89 (the class/route evidence line); `hi5622_mgmt_logic.h` 177
  (HIMG_CFG_ID_MGMT_FILTER 0x02EA). Nothing in the tree was modified.
- `wifi-bench-tooling/tools/fw_patch_builder.py` (the generic recipe builder/verifier used by
  the build procedure): schema `hi5622-fw-patch-recipe/1`, `--build/--verify/--verify-manifest`.

### 8.4 Bench data cited (local waves; no device contact this session)

| datum | value | source |
| --- | --- | --- |
| no-entry boot (round274) | lastauth ZERO; authgate 0x02; item13=17; item20=item21=0; fmt_stamp=0; user0 b3d=4; pair A/B 0x200/0x68693501; class words 0x403B82C4=0x7298 / 0x403B82CC=0x4f2e / 0x403B82D0=0x524 / 0x403B82B0=0x7187; mode+0x50=0xf3bd027b | round274-poststate/P4-RESULT.md; A14 sec. 12.10 [V*] |
| entry boot (round259) | mode+0x50=0xf3bf037b | A14 sec. 12.10 / round259 wave [V*] |
| delivered-frame stamp | class=1, route word 0x0040 (route bits 0, D2 0x40) | wifi-class-route REPORT sec. 1.3; round-86 rx_parse line (V-B1); [V*] |
| SMAC mask/ack | expected 0x3B after a working band start; boot init 0xC6000002 (bit2 clear) | class-route REPORT sec. 1.2; beacon-driver-id T1 [V*] |
| pair addresses / PD18 | pair A +0xEC/+0xF0 and pair B +0xF4/+0xF8 programmed and insufficient | wifi-class-route REPORT sec. 0/2a; round274 read [V*] |

---

## 9. Citation block for the lane REPORT + proposed EVIDENCE-INDEX row (Lead integrates)

> **A17 - route/class/D2 stamping and the FC-keyed per-gate counter cave (2026-12-03, host-only).**
> The raw received-descriptor class byte (`u8[slotbase+0x1F]` high nibble) and route/D2 word
> (`u16[slotbase+0x2A]`, bits 2-3 route, bits 4-6 D2, bits 7/8-9/15 header-length codes) are
> MAC-owned: the CPU0 builder reads them (0xB981C/0xB9820/0xB982A class; 0xB9A04 route) and copies
> them into the normalized rxinfo at 0xB9A26/0xB9A56; a whole-image store census finds no CPU store
> to either field in the RX intake (confirms and extends classgate3 T4; closes A14 sec. 9.1). The
> recorded 0x403B82CC=0x00004f2e / nibble-7 is **not** the per-frame class stamp: it is the RC-block
> class/forward source copied by the boot descriptor-template packer (0x4752C, type-3 chip) into
> firmware-RAM 0x16FBB8+0x1F/+0x1D (values 7/7), read by nothing in the RX path; the measured per-frame
> stamp of delivered mgmt frames is class=1 / route word 0x0040. **D2 is MAC-owned** - bits 4-6 of the
> same MAC-written word, tested only on the route==8 local branch (0xB9D4E), with no decoded CPU writer,
> no driver message and no host-writable bit that can force it; the D2==0x40 lever is refuted. **New
> decode:** the boot-varying `mode+0x50` word is a firmware SMAC completion-path stamp - handler
> 0xAE970 writes 0xF3BF037B (normal path), handler 0xAEE18 writes 0xF3BF037B or 0xF3BD027B (alternate
> path); the round259 entry boot read 0xF3BF037B, the round274 no-entry boot read 0xF3BD027B, evidence
> that the no-entry boot's SMAC start/completion sequence differed (ties the Lead's RX-complete-mask
> candidate to a code-backed correlation). Host-lever enumeration: every direct candidate
> (set_mac/chain pairs, PKTRAM admission, mode_words, 0x02EA, AUTHGATE, class words) is refuted or
> post-dispatch; only indirect MAC-admission/start-ordering axes remain. **Cave design (STAGED/NOT
> AUTHORIZED):** FC-keyed per-gate counter cave: 5-hook CORE (S0 builder entry 0xB9820, S1 Gclass
> 0xB9864, S8 the shared 0x984/0x6ED/0x6FC drop log 0xB9D10, S9 SPLIT branch 0xB9D20, S10 SMAC
> producer mask gate 0xB53AE) + 6-hook EXT (G4 0xB9A8A; S4 log 0xB9AAC/0xB9B44/0xB9B5E; S5 log
> 0xB9B92/0xB9BC0), 4/6-byte trampolines into CA 0x108280 (PD4 zero gap 0x10827E-0x108413), counters
> CA 0x1083C0..0x1083FF (phys 0x407C03C0..0x407C03FF), built with fw_patch_builder + the PD11
> two-pass assembly discipline, deployed only as a new fw blob (lineA-box.sh fw argument), read
> back with bar0read3, with a one-boot decision matrix that separates W1 (MAC/builder entry), W2
> (route==8 local, D2 accepted or rejected) and W3 (named pre-SPLIT gate). Read-only probe addition:
> SMAC start-state rows (smacptr 0x4082CE90, mask 0x403FA0E8 expected 0x3B bit2=0, ack 0x403FA0E4,
> +0x8FC bit2, saved mask 0x407FF12C, saved mode 0x407FF138/3C, template class byte 0x40827BD7) in the
> attribution family; no new module parameter.

Proposed EVIDENCE-INDEX row (the Lead renumbers if EV-461 is taken; the latest current entry is 6.27):

| EV-461 | 6.28 | **THE ROUTE/CLASS/D2 STAMP IS MAC-OWNED; THE MODE WORD IS A SMAC COMPLETION-PATH STAMP; THE FC-KEYED CAVE DESIGN (2026-12-03, host-only).** The received-frame class byte (raw slotbase+0x1F high nibble) and route/D2 word (raw u16 slotbase+0x2A; bits 2-3 route, 4-6 D2) are read by the CRX builder (0xB982A / 0xB9A04) and copied into rxinfo (0xB9A26, memcpy 0xB9A56); no CPU store to those fields exists anywhere in the RX intake (whole-image census) - the fields are the SMAC's classification verdict. The recorded 0x403B82CC=0x4f2e / nibble-7 is the RC-block class-source config copied by the boot descriptor-template packer (0x4752C) into fw-RAM 0x16FBB8+0x1F (byte 7, no RX-path reader), not the per-frame stamp; the measured delivered-frame stamp is class=1/route word 0x0040 (wifi-class-route sec. 1.3). D2 (rxinfo[0x15]&0x70) is MAC-owned; the only CPU reference is the local-branch test 0xB9D4E; no host lever. New: the boot-varying mode+0x50 word is written by SMAC completion handlers (0xAE99E -> 0xF3BF037B normal; 0xAEE7C -> 0xF3BD027B alternate, r4=0x30 vs 0x38), and the entry/no-entry boots read 0xF3BF037B / 0xF3BD027B respectively - a code-backed per-boot start-completion-path witness. Host levers refuted (set_mac/chain pairs, PKTRAM admission, mode_words, 0x02EA, AUTHGATE, class words) leaving indirect admission/ordering only. Cave design (STAGED/NOT AUTHORIZED): 11 candidate sites (CORE S0 0xB9820, S1 0xB9864, S8 0xB9D10, S9 0xB9D20, S10 0xB53AE; EXT G4 0xB9A8A, S4 0xB9AAC/0xB9B44/0xB9B5E, S5 0xB9B92/0xB9BC0) into cave CA 0x108280 (PD4 zero gap), FC-keyed byte counters CA 0x1083C0..0x1083FF (phys 0x407C03C0..), build via fw_patch_builder from PD4 cfe24bfb, deploy only as a new fw blob, read via bar0read3; decision matrix separates W1/W2/W3 in one boot. Read-only probe addition: SMAC mask/ack/saved-mask/saved-mode/template rows. | `next/trackA/A17-route-stamp-and-cave.md` | this doc + cited lanes | Lead integrates |

---

## 10. Honest uncertainties and falsifiers

1. **The SMAC step of the stamp is [I], not chip documentation.** The data-flow is [V] (MAC-DMA'd
   descriptor -> CPU read/copy; no CPU writer) but "the SMAC classification wrote exactly these bits" is
   the only consistent producer, not a silicon-proven one.
2. **The auth's own live class/route/D2 is [U].** The class-route lane's measured class=1/route=0x0040
   is for delivered *broadcast/mgmt* frames; a unicast auth could be stamped differently (or not
   stamped at all if admission fails - class-route M2). The cave's E0/E1/E4/E5 counters are the first
   instrument that can read the auth's own values.
3. **The mode-word path semantics are [I] from the two writer sites.** Handler B's r4=0x30/0x38 branch
   and the 12-byte per-band record at [obj+0x1EC] are decoded at instruction level [V], but the event
   identity, the record's meaning and whether the value leaves the alternate state before/after the
   client window are [U]. The entry/no-entry correlation is n=1 per class - it needs the next fire's
   pre-client read to become a working boot-class predictor.
4. **The RX-complete mask live value is [U].** Expected 0x3B (or 0xC6000002) with bit2=0; the writer
   census is strong but a full census of every +0xE8 writer (all base registers) was not exhaustive;
   the class-route lane's "aborted start leaves bit2 set" is refined here (an aborted start leaves the
   0x3B transient = bit2 clear; masking requires a restore of a masked saved value or the reset
   default) - the live read decides.
5. **The PD4 zero-gap code execution is build-proven but not fired.** PD9/PD11/PD5C caves were built and
   verified; PD5B/PD8 (no cave) were fired. The A17 CORE cave executing from CA 0x108280 is the first
   cave-execution on this device if fired; hence the qualification-boot recommendation (5.9) and the
   attended-fire/recovery rules.
6. **Cave counter races/wrap.** Byte RMW counters in the builder context; a second band's traffic
   could race the same counters (not expected on the 2.4-only rung). u8 wrap is real on a busy boot:
   use short windows and wrap-aware deltas; E1 (class histogram) is the fastest to wrap (beacons) - it
   is only used for presence/absence of class {0,3}.
7. **g1 item-stats address view** (0x119xxx vs 0x179xxx) is the pre-existing A14/A15 ambiguity; the
   cave design does not depend on it (it uses g1 id13 only for the W4 cross-check via the A15/A16 rows,
   where the live item_array pointer is printed).
8. **The 0x02EA filter's round263 "load-bearing" datum is confounded** with the no-entry boot class (that
   boot's lastauth was already ZERO, i.e. an intake loss before any delivery filter matters). The
   decode says 0x02EA is post-dispatch (A9/A12); the round263 interpretation should not be used to
   resurrect it as an intake lever.
9. **No device contact this session.** Every bench number above is the Lead's committed/read datum
   (cited); every code claim is re-derived from the pinned image/PD4 this session.

---

## 11. Reproducibility checklist (host-only)

1. `sha256sum` the two images (= 7fc87e20... / cfe24bfb...); run the 8.1 windows; confirm the
   section 1.2/1.3/1.4/4a bytes.
2. Re-run the writer census (8.1 greps) - expect no `strb #31` / `strh #42` in the RX intake ranges.
3. Re-run the literal scans (0x0016FBB8, 0xF3BD027B, 0xF3BF037B, 0xC6000002) and the PD4 zero-run census
   (0x10827E..0x108413 zero; hash 0x140 window = 7b6436b0c98f6238; counter window 0x40 = f5a5fd42d16a2030).
4. For the cave build: follow 5.6; the size gate (<=320 B), the register/stack lint and the PD11
   evidence/build.txt pattern are mandatory; KAT the recipe with fw_patch_builder.
5. For the probe patch: copy the A13/A15/A16 style (fail-closed `windows_programmed`, aligned u32 reads,
   exact-match guards before following pointers, SKIPPED rows never dereferenced, 93-param pin, no new
   parameter).
6. Do not edit REPORT/EVIDENCE-INDEX/STATUS/ledger here; the Lead integrates.
