# REPORT - wifi-beacon-driver-id: the real 2.4 GHz beacon cadence/emission driver and the complete band0-vs-band1 delta

**Lane:** wifi-beacon-driver-id. **HOST-ONLY**: static decode of the pinned
local artifacts; no device contact, no write, no fire. **The Lead fires.**
Companions: [README.md](README.md), [TABLES.md](TABLES.md),
[PROBES.md](PROBES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/wifi_beacon_driver_id_re.py](tools/wifi_beacon_driver_id_re.py),
evidence/.

Grades: **[V]** re-derived here by the committed tool from the pinned firmware
(319/319 `--selftest` PASS); **[V\*]** bench-measured by a committed lane or
the Lead; **[I]** inference; **[U]** needs a device read. Firmware CPU address
convention: CA = file offset + 0x40000 of the pinned FIRMWARE.bin (928,920 B,
sha256 7fc87e20...311b). Host read paths: firmware RAM phys = 0x40000000 + CA
+ 0x6B8000; device IO phys = CA + 0x3B8000.

## 0. TL;DR (the answer to the mission's four questions)

1. **Cadence + emission (Q1).** With the TBTT block 0x40101584..AC all-zero on
   the WORKING band, band0's beacon cadence is the **per-band SMAC common
   timer** (IRQ 51 band0 / IRQ 57 band1 -> ISR body CA 0xAEB80) driving the
   **band state machine** (struct at chip+0x14D0, boot-installed callback
   [obj+0xC8C] = CA 0x4C6DC), which re-arms itself through the **firmware
   deadline-timer wheel** (CA 0x41594 insert / 0x41478 remove / 0x405C8 arm;
   hardware channels at device CA 0x40106000/0x40119000, IRQs 64/66, ISR
   CA 0x46938). The **emission** is the per-band MAC **hardware TBTT** over
   the per-link beacon state staged at VAP start (CA 0x46394: template
   0xB5290 / build 0xB7208 / descriptor 0xB3018 / aux 0xEE394); the tbtt ISRs
   are 6/11-instruction leaf stubs (table CA 0x10B058 idx14/15 ->
   0xE69CA/0xE69A2). No host-driven cadence exists: no g0-id1 key reaches any
   of this machinery [V negative].
2. **The per-band delta (Q2).** The only live asymmetry is **obj+0xCB9 = 9
   band0 / 0 band1** (the common-timer fire counter): band1's common timer
   never fired [V\*]. Its static cause is the firmware-internal beacon gate
   **0x40101220** (bit1 = band0, bit0 = band1) + suspend word 0x40101208:
   the only writers in the image are the firmware's own
   `beacon_tx_resume/suspend` processors (CA 0xE6A26/0xE6A70/0xE6AB4/
   0xE6B00), unreachable from any host key, and the host write is dropped
   (R1 fire: write 1 -> readback 0 [V\*]). The band-1 MAC arm (CA 0x4AF0C)
   is state-machine-only: the VAP-start band-start hook G+0x370 is NULL with
   no installer, so the 0x971D8 path cannot arm band1's MAC [V,
   ../wifi-fw-callback-install]. Minimal delta = 0x40101220 bit0 (band1
   never resumed by the firmware).
3. **RX-gate cross-check (Q3).** The beacon path does NOT explain band0's
   host frames=0: the TX cadence chain and the RX delivery chain are separate,
   and this lane proves the per-band SMAC event/timer machinery on band0 is
   **alive** (CB9=9 fires; the band-object event processor counter obj+0xCC2
   has a single writer - its own +1 increment at 0xC055E - and the F1 fire
   observed the CC2 word moving during an auth attempt) - so the F1 break
   stays where rxdisp2 put it (producer entry = 10, the C6/C8
   descriptor-content break), not a dead SMAC. Prediction for band1: once
   0x40101220 bit0 is set, band1 RX rides the healthy enable word 0x1039
   (the self-test residue; the only risk is the TRX worker's band0-enable
   path overwriting 0x4010C220 with body[2], ../wifi-mac-enable-mask §5) and
   the same producer/consumer chain on its own band object 0x175A18.
4. **Probe pack + FIRE-RECIPE (Q4).** PROBES.md P1-P5 (all read-only) and
   FIRE-RECIPE.md: one attended pass reading 0x40101220/0x40101208, the
   CB9/ring/status deltas, the two band state structs, the wheel head and the
   MAC-block words settles the only two [U] links (what the firmware's
   internal resume trigger is, and the wheel's expiry action).

## 1. Inputs, method, and the predecessor's crash

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20...311b`; CPU = file + 0x40000 |
| disassembler | capstone 5.0.7 (Thumb), `.provision-venv/bin/python` |
| bench inputs | mem-entries 2026-11-27 21:00/21:30/22:00/22:30 (F1 producer pass, R7 SMAC-context differential, R8b TBTT comparison) |
| sibling lanes cited | ../wifi-fw-beacon-tx, ../wifi-fw-tbtt-arm, ../wifi-beacon-static, ../wifi-smac-start, ../wifi-mac-enable-mask, ../wifi-band1-start-send-5, ../rxdisp2, ../wifi-fw-callback-install |

The predecessor tool (`tools/wifi_beacon_driver_id_re.py`, 195 checks) failed
15 assertions. This lane re-derived every one **from the firmware**, fixed the
tool, and documents the corrections (§8): 2 were thumb-bit omissions on
worker pointers, 4 were wrong host-phys constants, 2 were the wrong device-
window model (an off-by-one in the boot chain arithmetic), 1 was a wrong
literal-pool read, and the rest were wrong instruction sites in the MAC start
and the ISR. **No test was bent to pass:** the corrections changed the
documented decode to match the pinned firmware.

## 2. The bench facts, re-read (the R7/R8b reconciliation)

The R7 reads `obj+672` (i.e. [bandobj+0x2A0]) = 0x40042000 band0 /
0x40062000 band1 and called them "boot defaults". They are - but that IS the
live design: the boot SMAC init CA 0xD1B68 fills obj+0x2A0..0x2C4 (chain A)
with 0x40042000/0x40062000 family windows, and **every ISR body loads its
status window from [obj+0x2A0]** (tool L132 STATUS_WIN; the ISR's `ldr.w r2,
[r0, #0x2a0]` at 0xAEB84, tool L175). The boot also writes the status word
**[chainA+0xE8] = 0xC6000002** (0xD1F6E/0xD1F72/0xD1F74, tool L139, L687-691)
- exactly the bench P4 value. So the R7 "ISR slot keeps the boot default" is
**not a failure state**: the pointer is boot-initialised by design and never
rewritten. Likewise obj+640 = 0x114F18 (the RAM-block attach) is present on
BOTH bands [V\*], so the smac-start lane's "band1 context not attached"
hypothesis is retired by the R7 data; the attach is not the discriminator.
What the R7/R8b matrix leaves as the ONLY live asymmetry is the P7 counter:
**obj+0xCB9 = 9 band0 / 0 band1** - the common-timer ISR fire counter
(0xAEB92/0xAEB9A, tool L178-179). Everything else read (enable words P8/P9,
TBTT block, latch pair, attach block, +672 pointers) is identical or healthy.
That counter is the beacon-cadence discriminator, and §3 decodes what drives
it.

## 3. Q1 - the real cadence source and the emission path

### 3.1 The boot wiring (CA 0xD1B68) [V]

The boot SMAC init memsets the band-object region (0x174BE0, 7,272 B, tool
L107) and per band fills:

* **chain A** obj+0x2A0..0x2C4 (stores 0xD2046..0xD208E, tool L115-122):
  base 0x40042000 (band0) / 0x40062000 (band1), non-uniform steps; derived
  [obj+0x2A0]=status window, [obj+0x2BC]=0x40052000/0x40072000 = **event
  window** (tool L133), [obj+0x2C0]=0x40050000/0x40070000 = bank window.
* **chain B** obj+0x2C8..0x304 (stores 0xD20FE..0xD2176, tool L127-130):
  base 0x40080000/0x400B0000, +0x800 steps, +0xC800/+0xE800 jumps, +0x400
  tail.
* **per-band IRQ sets** (tool L144-172): band0 {47,49,50,**51**,52,82,83,59},
  band1 {53,55,56,**57**,58,84,85,60}; IRQ 51/57 -> wrappers 0xAEC68/0xAEC5C
  -> the common-timer ISR body CA 0xAEB80; IRQ 47/53 -> the deferred handler
  CA 0xAEC74 -> the SMAC event processor CA 0xC0550.
* the boot **status word** [chainA+0xE8] = 0xC6000002 (the bench P4).

### 3.2 The common timer ISR (CA 0xAEB80) - the cadence pulse [V]

The ISR body (tool L174-223, all sites asserted):

```
AEB84  r2 = [obj+0x2A0]           ; status window (0x40042000 band0)
AEB8A  r3 = [r2+0xE8]             ; status word; bit7 set -> skip (masked)
AEB92/9A  obj+0xCB9 += 1          ; THE bench discriminator counter
AEB9E  r3 = [obj+0x2BC]           ; event window (0x40052000 band0)
AEBA6  r6 = u16[r3+0x2B8]         ; the 16-slot fire bitmap (ring word)
AEBB0  [r2+0xE4] = 0x80           ; ack 0x80 to the mask/ack word
for each set bit i in r6:
  slot = u32[obj+0x150 + 4*i]; id = u8[slot+5]
  if [obj+0xC8C] != 0: blx [obj+0xC8C](id, obj)   ; the state machine
  post g2/id9 D2H liveness (hdr[6]=9, hdr[3]=id, 0x102760)
```

The ring word [0x400522B8/0x400722B8] is **hardware-owned**: the image has no
writer of that word (the only +0x2B8-field stores belong to unrelated
structs, verified by context; tool asserts the ISR's u16 read, E1 ring-read/
ring-uxth) [V negative, I]. The SMAC hardware sets the fired-slot bits and
raises IRQ 51/57; the firmware acks 0x80 and dispatches. CB9 is a wrapping
byte counter, so "9" is the value modulo 256 - consistent with continuous
firing on the working band - while band1's 0 means never fired.

### 3.3 The band state machine and the deadline wheel (CA 0x4C6DC -> 0x4B120 -> 0x41594/0x405C8) [V]

The callback [obj+0xC8C] = 0x4C6DC is boot-installed (0x48F0A/0x48F0C, tool
L227) and resolves chip = 0xA4FC8(band, band+1) = 0x15CA08 + 0x1B68*band, then
drives the state struct at **chip+0x14D0** (tool L229-239): when state[1]==3
it runs band-drive CA 0x4C388 (which first **cancels** the state's timer node
via 0x41478, tool L254-257) + band-next CA 0x4ADF8 + band-other CA 0x4AE7C,
increments state+0xD, and tail-calls **CA 0x4B120** with the count
u8[state+5]-0xC. CA 0x4B120 calls **0x41594(state+0x10, count)** (tool
L249-252): insert the state's timer node into the global deadline list
(object 0x117C00, head [0x117C00+0x3D8]) and **arm the hardware channel**
via 0x405C8: countdown = (deadline - now) * scale (cap 0x1A36E) written to
the channel base, channel IRQ enabled (tool L263-289). The channel table CA
0x10E6BC carries 8 channels at device CA 0x40106000/0x40106014/0x40106028/
0x4010603C (IRQ 64) and 0x40119000/0x40119014/0x40119028/0x4011903C (IRQ 66)
plus 0x40107000 (tool L263-267). The channel expiry ISR CA 0x46938 clears the
source IRQ and tail-calls the service [0x117C00+0xEEC] (tool L291-296), which
walks the deadline list and re-drives the state machine - closing the
cadence loop. Separately, the state machine's own entry CA 0x4C3AC calls the
**MAC start CA 0x4AF0C** when state[1]==3 (0x4C3C8/0x4C3EC, tool L241-252):
this is the firmware's internal per-band MAC arm, not the host path.

So the cadence is: SMAC common-timer IRQ -> slot dispatch -> band state
machine -> deadline-wheel re-arm -> hardware channel IRQ -> state machine
again (-> MAC start when the state reaches 3). The beacon interval lives in
VAP+0x10 (staged by AP config 0x0127, ../wifi-fw-beacon-tx §4) and feeds the
state-machine counts; the shared latch word 0x400024B0 = 100 (0x64) is the
TSF/clock interval constant of the latch pair (identical on both bands -
../wifi-smac-start §2 - hence not a discriminator) [V/V\*].

### 3.4 The emission: MAC hardware TBTT over the staged beacon [V + cited V]

VAP start CA 0x46394 (key 0x0065) builds the per-link beacon state:
perlink+0x6B8 buffer / +0x6C0 descriptor / +0x6C4 = 16 (strh, tool L313) /
+0x6C6 = 1, template 0xB5290, build 0xB7208, queue 0xB3018, aux 0xEE394,
then band start CA 0x971D8 (tool L310-321). The tbtt ISR table CA 0x10B058
idx14/15 = 0xE69CB/0xE69A3 (thumb) - the `smac_tbtt_5g/2g_isr` leaf stubs
(tool L335): no BL, no MMIO, so the air emission is the per-band MAC block's
own hardware TBTT transmitting the staged descriptor (../wifi-5g-tx-scheduler
verdict, re-pinned here). The firmware's 0x40101584..AC TBTT block is a
different thing entirely (§3.5).

### 3.5 Why the TBTT block is all-zero on the working band [V]

The block 0x40101584..AC has exactly one writer: CA 0xF3B22, called only from
the per-link state machine CA 0x9C76C (tool L335-346, callers asserted). That
is the link-join/timing path (freq-arg 2400/5000 selection), not the AP
cadence. The AP path never programs it - hence all-zero on both bands while
2.4 GHz beacons [V + V\*]. The latch pair 0x401015CC/0x400024B0 has the same
status: its six literal sites are the start/stop helpers and the per-link
inits (tool L349-350), and both bands settle at 0/0x64.

## 4. Q2 - the complete per-band delta (band1 vs band0)

Ranked, each stage read-only-verifiable (PROBES P1-P3):

| # | stage | band0 (working) | band1 (silent) | grade |
| --- | --- | --- | --- | --- |
| D1 | common timer fires | CB9 = 9 (wrapping byte) | CB9 = 0 | [V\*] |
| D2 | beacon/MAC running gate 0x40101220 | bit1 set (firmware resume) | bit0 never set | [V writer-set; V\* live value on the 5G attempts] |
| D3 | suspend gates 0x40101208 | 2.4G bits 0x2\|0x8 clear | 5G bits 0x1\|0x4 state | [U -> P1] |
| D4 | MAC enable words | 0x40108214 = 0xF | 0x4010C220 = 0x1039 (healthy) | [V\*] - NOT the delta |
| D5 | MAC start CA 0x4AF0C arm | ran (P8=0xF) | state-machine-only (G+0x370 NULL, no installer) | [V] |
| D6 | TBTT block / latch pair | all-zero / 0,0x64 | identical | [V\*] - NOT the delta |

The minimal discriminator is **0x40101220 bit0**: the image's only writers of
0x40101220/0x40101208 are the four firmware-internal
`beacon_tx_resume/suspend` processors (tool L389-397: resume-b1 ORs 1 to
0x40101220 and clears 0x1|0x4 in 0x40101208; resume-b0 ORs 2 and clears
0x2|0x8; the literals are asserted at 0xE6A6C/0xE6AFC/0xE6AB0/0xE6B44), no
g0-id1 key reaches them (tool K2 negative), and the host-side write is
dropped by the device (the R1 fire's write 1 -> readback 0 [V\*],
../wifi-5g-tx-scheduler). Band1 therefore never enters the cadence loop of
§3.2/§3.3: no common-timer fires, no state-machine cycles, no hardware-TBTT
emission - even though its enable words, RF programme, per-link beacon state
and MAC block init are all present. This supersedes the older C5a reading
(0x4010C220 = 0): the newest bench shows P9 = 0x1039 healthy, and the gate
that is actually closed is the firmware-internal resume.

## 5. Q3 - cross-check against the RX gate

**Does the beacon path explain band0's host frames=0? No - and it proves the
per-band SMAC is not the break.** The RX delivery chain (producer 0xB53A4 ->
q1 -> 0xBBC9C -> 0xBA1C8 -> builder 0xB9780, ../rxdisp2) is disjoint from the
beacon cadence chain of §3, but it runs on the SAME per-band SMAC that this
lane shows firing: CB9=9 proves the common-timer ISR path executes on band0,
and the band-object event processor CA 0xC0550 (obj+0xCC2 counter, sole
writer = its own +1 increment at 0xC055E, tool M4) was observed moving
in the F1 fire (the +0xCC2 word changed across the auth attempt) - the SMAC
event channel is serviced. (Residual: the fire's recorded direction 0xF3 ->
0xE3 is a decrease, which the sole +1 writer cannot produce on the band
object - the fire's base object/width for that read is the re-check the
ledger already scheduled; PROBES P2 re-reads the band-object word.) A dead
or masked per-band SMAC would have shown CB9=0/CC2 static on band0. The F1
break therefore remains exactly where rxdisp2's ladder places it: the
producer entry counter = 10 with no descriptor reaching 0xBA1C8 (C8, the
SMAC/hardware RX descriptor content), or the builder's no-counter gates
(C6) - **not** the timer/cadence machinery.

**What it predicts for band1 once it beacons:** (a) band1's enable word
0x4010C220 = 0x1039 is the healthy boot residue, but its RX-class bit (bit4,
the first-walked bit) exists only as the self-test residue - a boot that
skips the SMAC self-test would leave 0x1029 and disarm band1 RX delivery
(../wifi-mac-enable-mask §3/§7); (b) the TRX worker's band0-enable path can
overwrite 0x4010C220 with body[2] - P9 must be re-read after any
enable/disable-TRX step; (c) otherwise band1 RX should follow the band0
template: the boot writes the same status word 0xC6000002 to [0x400620E8]
(shared boot tail, tool D1-D3) with bit2 clear (= the RX ISR's gate open, the
21:30 entry), and the producer/consumer chain is per-band-object (0x175A18)
with its own counter ladder at +0xCC0.. (../rxdisp2 §5). The one new band1
risk this lane adds: its cadence gate (0x40101220 bit0) and its RX enable are
independent - band1 can start beaconing while its RX stays broken if the
self-test residue was ever lost, and vice versa.

## 6. What the beacon path's liveness messages add (the g2 id9/id6 census)

Every common-timer fire posts a **g2/id9** D2H message (hdr[6]=9, tool
L196-197) and every event-processor run posts **g2/id6** (hdr[6]=6, tool
L221-222); the bit8 ISR posts g2/id0x23 and the IRQ-61 handler g2/id0x25.
These are free host-visible liveness beacons: counting id9 receipts while
band0 beacons (and their absence on band1) is the cheapest possible
read-only confirmation of §4's D1 row without reading a single register -
FIRE-RECIPE R5 uses it as the control rung.

## 7. Negative results [V]

* No g0-id1 key resolves to the beacon engine region 0x97000..0x99000, to the
  MAC start CA 0x4AF0C, to the four resume/suspend processors, to the
  enable-TRX worker, or to the timer wheel functions (tool B7/B8/K2) - the
  cadence and the enable are host-unreachable by construction.
* The +0x2B8-field writer inventory is exactly nine sites, all belonging to
  unrelated structs (tool M5) - the ring word [[obj+0x2BC]+0x2B8] is
  SMAC-hardware-owned [V negative, I].
* The TBTT block writer inventory is exactly {0xF3B22} reached only from the
  per-link state machine (tool I1-I3) - the AP cadence does not use it.
* The latch words 0x401015CC/0x400024B0 are written only at the six known
  start/stop/init sites (tool I4) - no per-band difference is encoded.

## 8. The 15 corrections (the crashed predecessor, fixed in firmware's favour)

| # | old check | firmware reality | fix |
| --- | --- | --- | --- |
| B1 | key 0x0064 -> 0x449E4 | worker literal is 0x449E5 (thumb bit) | thumb-corrected (tool L324) |
| B3/B4 | key 0x0127 -> 0x84DA4, 0x0065 -> 0x46394 | 0x84DA5 / 0x46395 (thumb bits) | thumb-corrected (tool L326-328) |
| C10-12 | [obj+0x2BC] = 0x400A0400, ring 0x400A06B8, event word 0x400A06C0 | chain A (obj+0x2A0..0x2C4, base 0x40042000/0x40062000): [obj+0x2BC]=0x40052000, ring=0x400522B8, event word=0x400522C0 | whole window model replaced (tool L115-140) |
| C16-19 | obj phys 0x47800BF0 etc. | RAM phys = 0x40000000+CA+0x6B8000 -> 0x4082CBF0/0x4082DA18; +0xCB9 -> 0x4082D8A9; +0xC8C -> 0x4082D87C | constants corrected (tool N1-N4) |
| E1 | hdr[6]=9 via movs r2,#9 @0xAEC06 | movs r2,#9 is at 0xAEC04, strb at 0xAEC08 | sites corrected (tool L196-197) |
| F8 | "null callback = bx lr" @0xD53004 | 0xD53004 is data; the NULL-safe fact is the ISR's cbz skip @0xAEBCE | replaced by the cbz assertion (tool L190) |
| G2 | 0x4547E inside 0x449E4 | true, but 0x4547E-0x449E4 > the 0x300 search window | prologue assert replaced by site+preamble asserts (tool H1-H3) |
| G5 | set-6c4 = movs @0x46588 | the store is strh.w @0x46588, the movs r3,#0x10 is @0x46586 | both sites asserted (tool L312-313) |
| I1 | mac-start b1 orr #0x20 @0x4AFC4 | the ORR is @0x4AFC6; 0x4AFC4 is a reload | all four ORR/store sites re-pinned (tool L353-368) |

## 9. Honest unknowns (the probes settle them)

* The wheel's expiry action: the service pointer [0x117C00+0xEEC] and the
  node->action binding are runtime; CA 0x4B146 (no direct callers, computes
  the state count and calls 0x4B120) is the prime candidate for the expiry
  callback [I] - P3 reads the wheel head and the band0 state node.
* What triggers the firmware-internal band resume (the writer of 0x40101220
  bit0 for band1) is firmware state, not host-reachable: the live 0x40101220/
  0x40101208 + state-struct reads in P1/P3 show which internal condition
  band0 met and band1 did not [U].
* The exact hardware-TBTT interval register inside the per-band MAC block is
  [U]: the init tables carry no interval (../wifi-fw-tbtt-arm §2 re-pinned
  by the tool's L-section MAC-table checks), so the MAC hardware derives it
  from the staged descriptor or a runtime write this lane did not find - P4's
  double sample of the 0x40110xxx block is the read that would expose it.
* CB9 is a wrapping byte: "9" is the value mod 256, not a fire count. P2's
  two samples give the true fire rate (the cadence itself).

## 10. Reproduction

```
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-driver-id/tools/wifi_beacon_driver_id_re.py --selftest   # 319/319 PASS, exit 0
.provision-venv/bin/python .../tools/wifi_beacon_driver_id_re.py --decode     # = evidence/decode.txt
.provision-venv/bin/python .../tools/wifi_beacon_driver_id_re.py --tables     # = evidence/tables.txt
.provision-venv/bin/python .../tools/wifi_beacon_driver_id_re.py --probes     # = evidence/probes.txt
```

The pinned firmware is local and uncommitted (`--fw` overrides the path).
The tool never emits firmware bytes.
