# REPORT - the per-band MAC enable words: bit map, the 0x1039-vs-0x1029 asymmetry, and the MAC-mask closure

**Lane:** wifi-mac-enable-mask (task-221 follow-up), 2026-11-28.
**HOST-ONLY**: static decode of the pinned local artifacts; no device contact,
no write, no fire. **The Lead fires.** Companions: [README.md](README.md),
[TABLES.md](TABLES.md), [PROBES.md](PROBES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/fw_mac_enable_mask_re.py](tools/fw_mac_enable_mask_re.py), evidence/.

Grades: **[V]** re-derived here by the committed tool from the pinned artifacts
(83/83 `--selftest` PASS); **[V\*]** bench-measured by a committed lane/Lead;
**[I]** inference; **[U]** needs a device read. Firmware CPU address convention:
CA = file offset + 0x40000 of the pinned FIRMWARE.bin (928,920 B, sha256
7fc87e20...311b). Host read paths: firmware RAM phys = 0x40000000 + CA +
0x6B8000; device IO phys = CA + 0x3B8000.

## 0. TL;DR (the answer to the mission's four questions)

1. **What are the MAC enable words?** They are the per-band MAC-core
   **interrupt-enable (mask) words**: band0 `0x40108214` (MAC0 core, start
   arms bits 0..3 = 0x0F), band1 `0x4010C220` (SMAC core, start arms bits
   0|3|5|12 = 0x1029). They are write-only for the firmware; each core has a
   **write-through readback mirror** used only by the boot self-test: band0
   `0x40108228/0x4010822C` (mask appears shifted left 8 -> 0xF00), band1
   `0x4010C238` (mask -> 0x1039) / `0x4010C23C` (mask & 0x3F -> 0x39) [V].
   They are not the SoC INTC (that is 0x4016xxxx, host-unreadable) and not
   status latches.
2. **Who writes 0x1029 vs 0x1039?** 0x1029 = the band-1 MAC start CA 0x4AF0C
   (0x4AFB2/BC/C6/D0), cleared by the stop CA 0xBE294. 0x1039 = the **SMAC
   self-test CA 0xD9604**'s final cumulative pattern (walk
   0x10→0x18→0x38→0x1038→0x1039), called on **every healthy boot** from the
   boot per-band init 0xD1B68 (0xD1CA4) and again from the TRX-enable worker
   0xE8520's band-1-enable path (0xE85B4). Live P9 = 0x1039 | 0x1029 =
   0x1039 - exactly the bench read. **Bit4 is set by the self-test, not by
   the start path, and it is not a sticky status/exception bit** [V code;
   V\* bench match].
3. **The MAC-mask hypothesis.** The band0 self-test walks exactly bits 0..3
   (4,5,7,0xF) - the whole band0 start mask - so **no fifth band0 bit
   exists**: the band0 host-frames=0 RX failure is NOT a missing enable bit
   (hypothesis refuted by construction; consistent with the producer entry
   counter = 10 and the 2026-11-27 21:00 "upstream of the producer"
   decision). The band1 self-test walks {4,3,5,12,0}: band1 never touches
   bit2 and band0 never touches bit4. The band1 start omits exactly the
   walk's first bit (bit4); the live 0x1039 covers the omission because the
   self-test ran. Under the reading "first-walked bit = the band's RX-class
   source" (positional evidence: the band0 RX-complete ISR gate reads
   chain-A status bit2, and bit2 is band0's first-walked bit) [I], band1's
   RX-class enable is bit4 and is armed **only** by the self-test residue: a
   boot that skips/fails the self-test (firmware log lines 0x2FE/0x305)
   would leave 0x1029 and kill band1 RX delivery. The literal
   enable-bit -> INTC-id map is hardware and stays [U]; PROBES settles it.
4. **Corrected expected values:** P8 = 0x0F (unchanged), **P9 = 0x1039**
   (the recorded "expected 0x1029" was wrong). Probe pack + FIRE-RECIPE
   below.

## 1. Inputs and method

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20...311b`; CPU = file + 0x40000 |
| disassembler | capstone 5.0.7 (Thumb), `.provision-venv/bin/python`; skipdata scan for the image-wide inventory |
| bench facts | mem-entries 2026-11-27 21:30: P8 (band0 enable) = 0x0F, P9 (band1) = 0x1039 "vs expected 0x1029"; 22:30: "bit4 = the ONLY MAC-start difference" |
| sibling lanes cited | ../wifi-fw-tbtt-arm (start/stop, check constants), ../wifi-rx-smac-complete (INTC ids, producer 0xB53A4, G0 [U]), ../wifi-smac-start (boot init 0xD1B68), ../wifi-5g-smac-keys (dispatcher) |

Method: full-image pc-relative literal scan for the eight
enable/status/mirror registers -> complete writer/reader inventory; bounded
capstone decode of start/stop, the two self-test helpers, the boot init's
IRQ block programming, the TRX worker, and the both-band IRQ config function;
walk-set arithmetic on the self-test patterns. Everything below is asserted
by `tools/fw_mac_enable_mask_re.py --selftest`.

## 2. The register map (what P8 and P9 actually are)

Per-band MAC cores and their IRQ blocks [V]:

| role | band0 (MAC0 @ 0x40108000) | band1 (SMAC @ 0x4010C000) |
| --- | --- | --- |
| **enable (P8/P9)** | `0x40108214`, start bits 0..3 | `0x4010C220`, start bits 0,3,5,12 |
| config words | `0x4010820C` (field[5..8]) | `0x4010C200/204/208/20C/210` (fields, see §6) |
| readback mirrors (self-test only) | `0x40108228/0x4010822C` = mask << 8 | `0x4010C238` = mask, `0x4010C23C` = mask & 0x3F |
| route A (boot-zeroed) | `0x401082A0` | `0x4010C2AC` |
| route B (boot checks bit0 = 0) | `0x401082E8` | `0x4010C2F4` |
| event cfg (boot: 3 / 1 / 1) | `0x40108600/0x4010860C/0x40108610` | `0x4010C600/0x4010C60C/0x4010C610` |

Correction to prior naming: ../wifi-rx-smac-complete and ../wifi-fw-tbtt-arm
called 0x4010C200/0x4010820C the "status" words. This lane finds they are
**field-written config words** (the both-band init 0x9F2C4 writes them via
the field writer 0xD986C) and are never read by any ISR body at runtime; the
only readback/status mirrors are the 0x238/0x23C and 0x228/0x22C pairs, and
only the self-test reads those [V].

## 3. The two self-tests: the enable-word bit map

### 3.1 SMAC self-test CA 0xD9604 (band1) [V]

Exact sequence (asserted instruction-by-instruction):

~~~
D9606  r3 = 0x10    ; D960E  [0x4010C220] = 0x10 ; D9610  read back ; D9612 delay
D9616  r3 = 0x18    ; D961C  [0x4010C220] = 0x18 ; read back ; delay
D9624  r3 = 0x38    ; D962A  [0x4010C220] = 0x38 ; read back ; delay
D9632  r3 = 0x1038  ; D963A  [0x4010C220] = 0x1038 ; read back ; delay
D9636  r5 = 0x1039  ; D9646  [0x4010C220] = 0x1039 ; read back ; delay
D9652  r3 = 0x4010C238 ; D9658  u16 == 0x1039 ? else log err line 0x2FE
D966A  r3 = 0x4010C23C ; D9670  u16 == 0x39   ? else log err line 0x305
~~~

The walk 0x10 → 0x18 → 0x38 → 0x1038 → 0x1039 adds bits in the order
**4, 3, 5, 12, 0** and leaves **0x1039** in the enable register. The two
verified mirrors prove the register's write-through layout: 0x4010C238
mirrors the full 13-bit mask, 0x4010C23C mirrors the low 6 bits (0x39 =
bits 0,3,4,5).

### 3.2 MAC0 self-test CA 0xD973C (band0) [V]

~~~
D973C  r3 = 4   ; D9746  [0x40108214] = 4 ; read back ; delay
D974E  r3 = 5   ; D9754  [0x40108214] = 5 ; read back ; delay
D975C  r3 = 7   ; D9762  [0x40108214] = 7 ; read back ; delay
D976A  r3 = 0xF ; D9770  [0x40108214] = 0xF ; read back ; delay
D9778  r3 = 0x40108228 ; D9780  bits[0:12] == 0xF00 ? else log err 0x28F
D9794  r3 = 0x4010822C ; D979C  bits[0:12] == 0xF00 ? else log err 0x296
~~~

The walk adds bits in the order **2, 0, 1, 3** and leaves **0xF**. The
band0 mirrors return the mask shifted left 8 (0xF00 = 0xF << 8) - the two
cores have different status layouts (band0: mask at bits 8..11; band1: mask
at bits 0..5 plus bit 12). This is the register-level counterpart of the
+0xC offset difference between the two cores (0x401082A0 vs 0x4010C2AC).

### 3.3 The walk orders are the per-band source inventories [V arithmetic]

* band0 sources (all armed by the start): **{0,1,2,3}**, first-tested = bit2.
* band1 sources (self-test set): **{0,3,4,5,12}**, first-tested = bit4;
  the start arms {0,3,5,12} and **never touches bit4**; bit2 is never
  touched by anything on band1.

## 4. Who writes 0x1029 vs 0x1039 - the complete writer inventory

Image-wide pc-relative literal scan: each enable word has **exactly four
firmware load sites**, all accounted for [V]:

| register | site | function | effect |
| --- | --- | --- | --- |
| 0x4010C220 | 0x4AFAE | start CA 0x4AF0C (band1) | `|= 1`, `|= 8`, `|= 0x20`, `|= 0x1000` -> **0x1029** |
| 0x4010C220 | 0xBE2B2 | stop CA 0xBE294 | clears the same four bits |
| 0x4010C220 | 0xD9608 | SMAC self-test CA 0xD9604 | walk, final **0x1039** left in place |
| 0x4010C220 | 0xE85CC | TRX worker CA 0xE8520 | band0-enable path writes `body[2]` (see §5) |
| 0x40108214 | 0x4B0C4 | start CA 0x4AF0C (band0) | `|= 1`, `|= 2`, `|= 4`, `|= 8` -> **0x0F** |
| 0x40108214 | 0xBE308 | stop CA 0xBE294 | clears the same four bits |
| 0x40108214 | 0xD9740 | MAC0 self-test CA 0xD973C | walk, final **0xF** left in place |
| 0x40108214 | 0xE856C | TRX worker CA 0xE8520 | band0-disable path writes 0 |

**The boot runs both self-tests every healthy boot [V].** Boot init 0xD1B68,
after zeroing 0x401082A0/0x4010C2AC, checking 0x401082E8/0x4010C2F4 bit0,
and writing 3/1/1 to the event-cfg words, calls 0xD97BC (band0 reset),
0xD973C (MAC0 check -> 0x40108214 = 0xF), 0xD968C (band1 reset), 0xD9604
(SMAC check -> 0x4010C220 = 0x1039) at 0xD1C98-0xD1CA4 - **before the
per-band loop, on the healthy init path regardless of the chip-type check**.

Consequence (the asymmetry resolved): on any healthy boot
`P8 = 0xF | 0xF = 0x0F` and `P9 = 0x1039 | 0x1029 = 0x1039`, because the
start ORs its bits on top of the self-test residue and the stop only clears
the start bits. The bench's P8/P9 are exactly the guaranteed boot values.
**Bit4 is written only by the self-test**: the start never ORs 0x10, the
stop never clears it, and no other firmware site touches it [V]. It is a
plain writable mask bit (the self-test verifies it through the 0x4010C23C
mirror), not a hardware-sticky status latch - a latch would not need a
firmware write to appear, but the write exists and the mirrors are verified
after it [I, strong].

Failure-mode prediction: a boot where the SMAC self-test is skipped or fails
(log lines 0x2FE/0x305) leaves 0x4010C220 = 0x1029. So a live P9 = 0x1029
would be the real anomaly (self-test did not run), not P9 = 0x1039.

## 5. The TRX worker CA 0xE8520 - the two cross-band quirks [V]

The enable/disable-TRX message processor (name blob
`smac_msg_proc_enable_trx_req`) has crossed band addressing:

* band1-enable path (body[+0xA]==1, on-flag != 0): band1 reset 0xD968C +
  **SMAC self-test 0xD9604** (0xE85B0/0xE85B4), then SoC INTC
  0x40002268 = 0x3F / 0x40002264 = 0x30 with a 0x4000226C read-back check.
* band1-disable path: calls the **band0** reset+MAC0 self-test pair
  0xD97BC/0xD973C (0xE854C/0xE8550), then INTC 0x3F/0xC.
* band0-enable path: writes `body[2]` to the **band1** registers
  0x40114500, 0x4010C200 and **0x4010C220** (0xE85C2/0xE85C8/0xE85CE) -
  the only runtime path that can *overwrite* the band1 enable word (a
  body[2]=0 would clear it; the observed 0x1039 says this either never ran
  with body[2]=0 or ran before the band1 start/self-test).
* band0-disable path: zeroes 0x40110500/0x4010820C/0x40108214.

Read-only consequence for the bench: P9 must be re-read **after** any host
step that sends an enable/disable-TRX message for band0; a drop from 0x1039
to body[2] identifies the clobber (FIRE-RECIPE R2b).

## 6. The enable-bit -> INTC-id mapping: what the image says and what it cannot

Known [V, ../wifi-rx-smac-complete re-derived]:

* Registered sources: band0 IRQs {47,49,50,51,52,82,83,59}, band1
  {53,55,56,57,58,84,85,60}; W1S enable at 0x40161100 + (irq>>5)*4; the
  firmware dispatcher reads the pending word 0x4016010C and dispatches
  through [0x17D398 + 0x98 + 4*id].
* RX-complete = IRQ 49 (band0) / 55 (band1), body 0xB53A4, whose entry gate
  reads **chain-A status** `[[band_obj+0x2A0]]+0xE8` bit2 (0x400420E8 /
  0x400620E8) - a different register from the MAC enable words.

New here [V]:

* The boot init programs the MAC cores' IRQ routing: 0x4011080C/0x4011480C
  = 5, 0x401082A0/0x4010C2AC = 0, 0x401082E8/0x4010C2F4 bit0 = 0,
  0x40108600/0x4010C600 = 3, 0x4010860C/0x40108610/0x4010C60C/0x4010C610
  = 1, plus SoC INTC 0x40002218 = 1 and the id checks 0x40002260 == 0x1F8 /
  0x4000221C == 0x78.
* The both-band IRQ-config function CA 0x9F2C4 distributes **24 config
  bytes from a runtime RAM table at 0x16EC48 + 0xF73..0xF9B** into the MAC
  blocks (0x40110524/2C/34/38 band0, 0x40114530/34/40 band1), the config
  words (0x4010820C field[5..8]; 0x4010C210 field[5..8], 0x4010C208/C
  field[4..7], 0x4010C204 field[0..4]) and the wifi-glue INTC
  (0x40003274 field[4..7], 0x4000327C field[0..4], 0x40003418 field[7..11])
  through the RMW field writer 0xD986C(reg, pos, width, value). The table
  content is runtime RAM, not an image constant - it is the new live probe
  that can name the sources (PROBES R3).

Honest verdict: the enable-bit -> INTC-id map itself is not encoded in the
image (it is hardware + the runtime table) and stays [U] offline - exactly
the task-221 G0 open item, now bounded by the source inventories of §3.3.

## 7. Predictions (closing the task-221 row)

* **Band0 (host frames=0):** the self-test walks exactly the start's bits
  {0,1,2,3}, so 0x0F is the complete band0 mask - there is no missing band0
  bit. The MAC-mask hypothesis is refuted for band0 [V walk + I
  conclusion]; the producer counter = 10 shows the RX-complete ISR has run
  on band0, and the 21:00 decision (F1 upstream of the producer, PPDU side)
  is now the only consistent place for the break.
* **Band1:** live 0x1039 is a **superset** of the intended 0x1029 (one
  extra bit, bit4); nothing the start wanted is missing. If bit4 is band1's
  RX-class enable (the first-walked-bit reading, supported by band0's
  first-walked bit2 matching the band0 RX ISR gate bit) [I], then band1 RX
  delivery currently works only because the self-test residue is present -
  a boot without the self-test, or any host step that writes body[2]=0
  through the TRX worker's band0 path, would silently disarm band1 RX.
  Under the alternative reading (bit2 = RX on both bands), band1 RX is
  disarmed by construction and the 5G RX gap is expected. Both readings
  agree that 0x1029 as-written omits one RX-relevant bit; the probes settle
  which.

## 8. Corrected expected values (the bench table to use)

| probe | register | old expectation | corrected |
| --- | --- | --- | --- |
| P8 | 0x40108214 (band0) | 0x0F | **0x0F** (unchanged) |
| P9 | 0x4010C220 (band1) | 0x1029 | **0x1039** (healthy boot, self-test ran) |
| P9a | 0x4010C238 | - | u16 == 0x1039 |
| P9b | 0x4010C23C | - | u16 == 0x39 |
| P8a/P8b | 0x40108228/0x4010822C | - | bits[0:12] == 0xF00 |

## 9. Limits / honest unknowns

* The per-source identity of bit4 (and of bits 0-3 on band0) is [U]: the
  walk order + the RX ISR gate bit give a positional reading, not a proof.
* The 41-byte RAM table 0x16EC48+0xF73..+0xF9B content is runtime: it must
  be read live (PROBES R3); nothing in the image fills it with constants.
* The writer inventory covers all pc-relative literal writers; the device
  base table at 0x116100 (rows 0x40108000/0x4010C000) has no pc-relative
  reference found, so a computed-offset writer cannot be 100% excluded
  offline (the observed live values bound it).
* Nothing here authorises a write. The probe pack is read-only; any
  follow-up that writes the enable words is an unvalidated MMIO poke and
  needs its own attended lane.

## 10. Reproduction

~~~
./tools/fw_mac_enable_mask_re.py --selftest   # 83/83 PASS, exit 0
./tools/fw_mac_enable_mask_re.py --decode     # = evidence/decode.txt
./tools/fw_mac_enable_mask_re.py --tables     # = evidence/tables.txt
./tools/fw_mac_enable_mask_re.py --probes     # = evidence/probes.txt
~~~

The pinned artifact is local and uncommitted (`--fw` / `$BW_FIRMWARE`
override the path). The tool never emits firmware bytes.
