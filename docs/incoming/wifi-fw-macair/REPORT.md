# REPORT - the 5 GHz MAC on-air emission gate: where the submit goes, what makes air, and the one band-1 word no fire has read

**Lane:** wifi-fw-macair, 2026-11-28. **HOST-ONLY**: static decode, device-free
KAT, read-only probe pack. No device contact, no fire. The Lead fires with
[FIRE-RECIPE.md](FIRE-RECIPE.md). Companions: [README.md](README.md),
[TABLES.md](TABLES.md), [PROBE-PACK.json](PROBE-PACK.json),
[tools/wifi_fw_macair_re.py](tools/wifi_fw_macair_re.py), [evidence/](evidence/).

Grades: **[V]** re-derived here from the pinned firmware by the committed tool
(461/461 `--selftest` PASS; 476/476 with `--verify-artifact`); **[V\*]**
bench-measured by a committed fire (quoted, never re-assumed); **[I]**
inference; **[U]** needs a device read. Firmware CPU address convention:
**CA = file offset + 0x40000** of the pinned `FIRMWARE.bin` (928,920 B, sha256
`7fc87e20…311b`). Host RAM phys = `0x40000000 + CA + 0x6B8000`; device IO phys
= `0x40000000 + 0x3B8000 + (CA - 0x40000000)`. Base image PD4
(`cfe24bfb…037b1`); the current fire image PD10 (`b9642722…ee07`) - **this lane
builds no image**, it only verifies those pins.

## 0. TL;DR - the three mission answers

1. **Where the sub-3 "submit" (CA `0xA6F14`) puts the beacon.** It does **not**
   write a host TXQ or a MAC TX ring. The frame itself is built by CA `0xA3A00`
   (a 600-byte allocation, the `0xC4` management header, the 6-byte BSSID copy
   from the VAP object) and enqueued *inside the builder* at CA `0xA3B58` ->
   CA `0xBFE54` -> the firmware's per-band **TX scheduler** CA `0xB8528`
   (AC/queue resolve CA `0xB8440`, `0x310`-byte descriptor CA `0xBF128`, the
   descriptor fill CA `0xB7208`, the hardware hand-off CA `0xA7234`, the band
   state update CA `0x4BDCE`, the per-AC kick CA `0xB889E`). CA `0xA6F14` is the
   **beacon-state submit**: `0x7D718(perlink)` = CA `0xF5E74` builds a 16-byte
   record and posts the **SMAC beacon-update command** (32-byte message:
   `{type=1, len=4, payload: band byte, 100 TU, a firmware pointer, 0x201,
   4}`) through CA `0xBF3BC` -> the message builder CA `0x46824` -> the
   **firmware->SMAC mailbox doorbell CA `0xBBd54`** (registers `0x40036004`,
   `0x40036010`, `0x4003601C`, `0x40036024`, ring base `0x40036900`); then it
   runs the status/event check CA `0xB0C50`, the per-slot update CA `0xA3C4C`,
   the 10-queue flush CA `0xB9450`, and tail-calls CA `0xB20EC` (internal
   message id 9). The sub-3 handler then calls the per-band **MAC/TX disable**
   CA `0xBE294` and bumps `state[0x60]`. **What makes air** is not firmware
   code: the SMAC hard-MAC's TBTT transmits from the per-link beacon state that
   the VAP start staged in device memory (`perlink+0x6B8/+0x6BC/+0x6C0`,
   `+0x6C4 = 16`, `+0x6C6 = 1`), armed through the per-slot words
   `[slot+0x14] |= 0x20` / `[slot+0x8C4] = state[0x34]`, once the band MAC is
   re-armed by the sub-2 MAC start CA `0x4AF0C` (which **clears exactly those
   two slot fields** at CA `0x4B028`/`0x4B03A`) and the band's TRX is enabled.
2. **Band0 vs band1 at the same points - the one field.** The start/disable
   code is band-symmetric by construction: it selects the band by
   `u8(perlink+0x11D)` and touches band0 (`0x40110500`/`0x40108214`/
   `0x4011080C`/`0x4010820C`/`0x40108228`/`0x4010822C`) or band1
   (`0x40114500`/`0x4010C220`/`0x4011480C`/`0x4010C200`/
   `0x4010E150`/`0x4010E154`/`0x4010E158`) registers. The words the committed
   fires read are healthy on both sides (`0x4010C220 = 0x1039` is **exactly the
   band-1 self-test's final write**, the `0x40101220` resume word is `0x0b`,
   the MAC block mode `0x40114548 = 0x6101` is the vendor MAC-init-table value -
   it *is* the band-1 value, which is why fivererank's refutation stands). The
   remaining band-1 TX-enable state is the **TRX enable triplet
   `0x4010E150 = 0x33`, `0x4010E154 = 0xFF`, `0x4010E158 = 0xFF`**, written
   **only** by the firmware-internal **enable/disable-TRX SMAC message
   processor CA `0xE8520`** (its band-1-enable branch), and zeroed by the same
   processor's disable branch via `0x4010E1B8-0x68/-0x64/-0x60`. No committed
   fire has ever read those three words; they are the lane's decisive probe.
   Honest statement: this is the **last unprobed band-1 TX-enable state**, not a
   proven root cause - the probe decides.
3. **The next action: the read-only probe pack, no patch.** The mission's
   "otherwise" branch. [PROBE-PACK.json](PROBE-PACK.json) +
   [FIRE-RECIPE.md](FIRE-RECIPE.md): M1 the TRX triplet (`0x404C6150/54/58`)
   with the band-0 controls (`0x404C020C/228/22C`); M2 the self-test readbacks
   (`0x404C4238/23C`, the band MAC block status `0x404C851C/520` vs
   `0x404CC51C/520`); M3 the known gates (`0x404B9220/208`,
   `0x404C4220/214`); M4 the live per-link chain (published per-link pointer ->
   `+0x2B8` slot, `+0x6B8/+0x6BC/+0x6C0` device addresses, `+0x6C4/+0x6C6`);
   M5 the SMAC-message delivery proof (the mailbox ISR callbacks and the
   dispatcher table). If `0x404C6150 != 0x33` the gate is named and the
   approval-gated **W-M1** host write (`0x33`/`0xFF`/`0xFF`) is the cheap
   confirmation; if it reads `0x33` the residual is the SMAC hard-MAC's own
   TBTT/descriptor fetch and the next lane is the per-link device descriptor
   contents. A firmware patch is **not** justified yet (no provably wrong
   instruction; a forced enable would be the blind-write class).

## 1. Inputs, method, and what this lane adds

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…311b`; CA = file + 0x40000 |
| base image | PD4 `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, `cfe24bfb…037b1` |
| fire image | PD10 `/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin`, `b9642722…ee07` (verified: 8 bytes vs PD4 = S1 `0x1F556/57`, S2 `0xC750/51`, S5a `0xC77E/7F`, S5b `0xC784/85`) |
| disassembler | capstone 5.0.7 (Thumb) via `.provision-venv/bin/python` |
| bench inputs quoted | PD10 fire 2026-11-28 18:45 (`state[0xd]` 0x71->0x7B, `state[0x60]` 0xF5->0xFC, P1 `0x1039`, P16 `0x0b`, P9 `0x01000219`, band1 CB9 firing, P13 = 0); beaconfire3 2026-11-28 10:30 (G16/G17 template probe, band1 MAC block `0x6101`); 5G Fire A 2026-11-28 17:00 (slot0 `0x27100064`) |
| sibling lanes cited | `../wifi-fw-wheel` (PD10/the sub-3 handler), `../wifi-fw-beacon-tx` (per-link beacon state), `../wifi-beacon-driver-id` (cadence), `../wifi-5g-tx-scheduler` (SMAC processor table), `../wifi-beacon-state-0065` (VAP start / template) |

This lane re-derived every claim from the pinned bytes, not from the earlier
reports. Three prior readings are corrected or sharpened:

* **`state[0x60]` is not a build/submit proof.** The sub-3 handler increments
  it on the "already busy" skip path (CA `0x4C268..0x4C284`) *and* on the
  successful build+submit path (CA `0x4C332..0x4C33E` -> `0x4C276..0x4C282`),
  and it also runs on the build-failure path (CA `0x4C340..0x4C342` skips only
  the submit, not the tail). The PD10 fire's "+7/s" is therefore consistent
  with a persistent `ctx+0x5C0 == 2` busy state in which no frame is built; the
  probe pack adds the `ctx+0x5C0`/`+0x5C4` read (M4b) and the build-return log
  ids (0x370 = enqueue failed, 0x11c = submitting, 0x103 = busy skip).
* **The "submit" is a beacon-state command, not a queue push.** CA `0xA6F14`
  never touches a TX ring; the frame went to the TX scheduler *inside the
  builder* (CA `0xBFE54`), and CA `0xA6F14` posts the SMAC command and kicks
  the software queues.
* **The emission is SMAC hardware, and the per-band TRX enable is a distinct
  register set.** The fires read the MAC enable (`0x4010C220`) and the
  resume/suspend gate (`0x40101220/08`); neither is the TRX enable. The band-1
  TRX enable lives at `0x4010E150/54/58` and is written by exactly one function
  (CA `0xE8520`, asserted by literal census), reachable only through the
  firmware-internal SMAC message surface.

## 2. Q1 - the submit destination, instruction by instruction [V]

### 2.1 The sub-3 handler CA `0x4C246` (the drive block's stage/build/submit)

```
0x4C246  movs r3,#3; 0x4C248 mov r0,r7; 0x4C24A strb r3,[r5,#1]   state[1] = 3
0x4C24C  bl 0x961E0                       per-slot resolve (ctx = u8[state[4]])
0x4C252/58/5C  init a 4-byte stack object (fp)
0x4C260  ldrb.w r2,[r6,#0x5C0]; cmp #2; bne 0x4C286   build-state gate
  busy path: 0x4C268 log 0x103 -> 0x4C276 MAC disable -> 0x4C27E state[0x60]++
build path:
0x4C286  add.w sb,r6,#0x520; str.w sb,[r6,#0x5C4]     the build record
0x4C28E  [r6+0x524] = [vap+0x10]  (the interval)
0x4C296  [r6+0x520] = [vap+0x10]
0x4C29C  [r6+0x552] = u8[vap]                        the slot/band byte
0x4C2A4  [r6+0x554] = [vap+0x4B0] = perlink
0x4C2AC  [r6+0x558] = vap + 0x834
0x4C2B0/4  r3 = [vap+0x4B0]; r2 = [r3+0x2B8]         slot = u32(perlink+0x2B8)
0x4C2B8/BA/BE  [r2+0x14] |= 0x20                      arm the per-slot beacon
0x4C2C4  r1 = u16[state+0x34]                        the TBTT interval value
0x4C2CA/CE/D2  [r2+0x8C4] low16 = r1                 program the per-slot interval
0x4C2EC/2F6  ctx[0x5C0] = 2                          build state = busy
0x4C2FC  strd fp,sl,[sp]                             stack args: record, 1
0x4C300/04/06  r3 = state+0x28, r1 = vapctx, r0 = bandobj
0x4C308  bl 0xA3A00                                  BUILD the frame
0x4C30C/0E  if build == 0 -> 0x4C340 (skip submit)
0x4C326/28/2A/2C  r3 = 1, r2 = ctx+0x520, r1 = ctx+0x588, r0 = bandobj
0x4C32E  bl 0xA6F14                                  SUBMIT (beacon-state)
0x4C332/34/3A  ctx[0x5C0] = 1; ctx[0x5C4] = 0        build state = ready
0x4C33E  b 0x4C276                                   -> MAC disable + state[0x60]++
```

The **whole block is reached on every event-0x1F sub-3 tick** (the event
dispatch of the PD10 decode: the wheel action CA `0x4B148` -> publisher
CA `0x4ADF8` -> handler CA `0x4C082` -> the sub-3 branch at CA `0x4C0EA`).

### 2.2 The builder CA `0xA3A00` [V]

```
0xA3A00  push; r0=bandobj(sb), r1=vapctx(r5), r2=ctx+0x588(r7), r3=state+0x28(r6)
0xA3A3E  strb sl,[r2]                       zero the queue record tag
0xA3A44/48/4A  alloc(1, 0x258)              the 600-byte frame buffer (r8)
0xA3A70  zero the first 4 bytes; 0xA3A80  the TX descriptor header (0x40CCE)
0xA3A8C  memset the descriptor header (0xC1E0C)
0xA3A90  ldrb r3,[r6]; cmp #1; bne 0xA3BAE  u8[state+0x28] selects the variant
0xA3A98  movs r3,#0xC4; strh r3,[r4]        the 0xC4 management header word
0xA3A9C  ldr.w r3,[r5,#0x190]               the VAP object -> 6-byte BSSID copy
0xA3B58  bl 0xBFE54                         ENQUEUE into the per-band TX scheduler
0xA3B5C/5E  if enqueue != 0 -> log 0x370, free(r8) (0xB9510), return 0x8B2D
```

So the beacon frame is built and handed to the firmware TX scheduler **at build
time**; the later CA `0xA6F14` does not enqueue it again.

### 2.3 The enqueue and the per-band TX scheduler (CA `0xBFE54` -> CA `0xB8528`) [V]

```
0xBFE54(bandobj, vapctx, frame)
0xBFE8E  bl 0x40CBA                            the frame control block
0xBFE96/9C  bfi r3,r2,#2,#6                    the AC / queue selector from u8[vapctx]
0xBFEA0  cmp r7,#5                             queue 5 = the management queue
0xBFFA4  ...                                   per-queue housekeeping
0xC013A/40/44/46  len = u16[desc]+u8[desc+2]; bl 0xB8528(vapctx, frame, len)
0xB8528  the per-band TX scheduler submit:
0xB854E  sb = [vapctx+0x4B8]                   the band object
0xB860E  bl 0xB8440                            AC / queue resolve
0xB8648/656  alloc 0x310                        the TX descriptor (CA 0xBF128)
0xB8732  bl 0xB7208                            fill the TX descriptor
0xB8774  bl 0xA7234                            the hardware hand-off
0xB877E  bl 0x4BDCE                            band-state update
0xB889E  the per-AC queue kick (10 queues at bandobj+0xDF4, stride 0x14)
```

**Negative (asserted):** neither CA `0xBFE54..0xC0168` nor CA
`0xB8528..0xB8A00` holds a single `0x401xxxxx` literal - the firmware TX path
never programs a band MAC block directly; it hands frames to the SMAC hardware
through memory descriptors. The only MAC-block writer in that CA span is
CA `0xBE294` (the sub-3 tail disable), which is not part of the TX path.

### 2.4 The beacon-state submit CA `0xA6F14` -> the SMAC beacon-update command [V]

```
0xA6F14  validates r0/r1/r2 and [r2+0x34] (= ctx+0x554 = perlink)
0xA6F32/36  u8[r2+0x32] -> slot resolve (0x961AE); 0 = log 0xBC
0xA6F54/56  if mode==1: r5 = [r4+0x34] = perlink
0xA6F5C  bl 0x7D718(perlink)                   -> b.w 0xF5E74, the command:
            0xF5EA4  ldrb r3,[perlink+1]                   band byte -> [sp]
            0xF5EAC  movs r3,#0x64; str [sp,#4]            100 TU
            0xF5EB0  movw r3,#0x201; strh [sp,#0xC]        {0x01,0x02} (channel/flag)
            0xF5EBE  str.w sp,[sp,#8]                      a firmware pointer
            0xF5EC2  strb r3,[sp,#0xE] (=4)                class byte
            0xF5EC6  bl 0xBF3BC                            post the SMAC command
          0xBF3BC  the mailbox post:
            0xBF3C2  r7 = u8[desc+9] = 0x02                the mailbox index
            0xBF3CE  fp = u8[desc+0xA] = 4                 the class
            0xBF3D6  sb = u32[desc+4]                      the payload pointer
            0xBF408  bl 0x41420                            get a mailbox channel 0..7
            0xBF42C  the mailbox control object CA 0x171F00
            0xBF436  str.w r1,[r2,#0xB68]                  the per-channel slot
            0xBF442  bl 0x41594                            arm the mailbox timer
            0xBF46E  bl 0x46824                            build the 32-byte message
            0xBF480  bl 0xBBd54                            ring the SMAC doorbell
            0xBF4C0  bl 0xC23A8                            wait on the per-index lock
        0x46824  message builder: msg[0] = type (1), msg[1] = len (4), then a
                 30-byte payload copy (0xC1E44) from the firmware record
        0xBBd54  doorbell writes (asserted): ring base 0x40036900,
                 ack 0x40036004, channel enable 0x40036010,
                 channel mask 0x4003601C, payload window 0x40036024
0xA6F62  bl 0xB0C50                            status/event check
0xA6F6A  bl 0xA3C4C                            per-slot update
0xA6F72  bl 0xB9450                            flush the 10 per-AC queues
0xA6F7C  b.w 0xB20EC                           post internal message id 9
```

The command's payload is `{band, 100 TU, pointer, 0x201, class=4}` with the
32-byte envelope `{type=1, len=4, payload}`. That is the firmware telling the
SMAC hard-MAC "this band's beacon is {interval, template}". The class/index
bytes are constants of this call; the **band byte is the only per-band field**.

### 2.5 What turns a submitted frame into an on-air transmission [V + I]

There is **no firmware TX call** between the submit and the air. The emission
model consistent with every committed decode is:

```
host ladder (0x0064 VAP add -> ctx+0x4B0 perlink / +0x4B8 bandobj)
  0x0065 VAP start CA 0x46394:
      create the per-link beacon state in device memory
        perlink+0x6B8 frame buffer, +0x6BC aux, +0x6C0 descriptor (92 B),
        +0x6C4 = 16, +0x6C6 = 1
      build the beacon template (CA 0x5F450 -> CA 0xB524C) and publish it
      band start CA 0x971D8 -> hooks G+0x370/+0x374 (vendor runtime slots)
SMAC common timer -> callback CA 0x4C6DC -> ... -> wheel -> event 0x1F
  sub-3 CA 0x4C246: stage the per-slot words, build+enqueue the frame,
                    post the SMAC beacon-update command, then MAC/TX disable
  sub-2: MAC start CA 0x4AF0C: clear the two staged slot fields, reset-pulse
         the band MAC block, set the band MAC enable + the run bit 1/2
THE SMAC HARD-MAC (not firmware code): the per-band TBTT engine fetches the
per-link beacon descriptor and transmits it while
   - the band MAC enable word is armed (0x4010C220 for band1),
   - the band run bit is set (0x40101220 bit0 for band1) and the suspend
     latch is clear (0x40101208 bits 0x1|0x4),
   - the band TRX is enabled (0x4010E150=0x33 / 0x4010E154/8=0xFF for band1),
   - and the SMAC has consumed the beacon-update command.
```

The **stage/arm pair** is asserted: sub-3 sets `[slot+0x14]` bit5 and
`[slot+0x8C4]` low16 (CA `0x4C2BA`/`0x4C2CE`), and the sub-2 MAC start clears
exactly those fields (CA `0x4B028`/`0x4B03A`). The two functions read the same
`[perlink+0x2B8]` pointer. That is why forcing sub-3 forever (the rejected S6)
would leave the band MAC disabled - the arm only completes through the sub-2
start.

### 2.6 Why the PD10 fire could be "generation runs, no beacon" [V\* + V]

The PD10 fire's two positive instruments (`state[0xd]` and `state[0x60]`) prove
the callback tail and the sub-3 dispatch execute. They do **not** prove the
build succeeded (see section 1) and they say nothing about the SMAC side. The
chain above has four places where band 1 can still be silent *after* that
fire's observations:

* **B1 - the build never runs** (`ctx+0x5C0` stuck at 2): the counter advances
  on the busy path. Probe M4b.
* **B2 - the SMAC command is not delivered** (the mailbox ISR/dispatcher never
  runs for band 1, or the command is rejected): probe M5 + the UART log ids
  (0xF5ECE's 0x12d, 0xBF414's 0xF2, 0xBF4CE's 0xFF).
* **B3 - the band TRX is not enabled**: probe M1 (`0x4010E150`).
* **B4 - the SMAC hard-MAC does not fetch the per-link descriptor**: probe M4
  (the per-link chain: are the device addresses non-zero and equal to the VAP
  start's published ones?).

The lane's ranking puts **B3 first** because it is the only one of the four
that no committed fire has ever read *and* a single word discriminates it.

## 3. Q2 - the band0/band1 TX-path comparison and the named gate [V]

### 3.1 The same points, both bands (all asserted)

| stage | band0 (2.4 GHz, beacons) | band1 (5 GHz, silent) | code site |
| --- | --- | --- | --- |
| band selector | `u8(perlink+0x11D) == 0` | `u8(perlink+0x11D) == 1` | CA `0x4AF5C`, CA `0xBE298` |
| MAC block base + reset pulse | `0x40110500 <- 0x55, 0xFF` | `0x40114500 <- 0x55, 0xFF` | CA `0x4B07C..0x4B09E`, CA `0x4AF6A..0x4AF8C` |
| reset status (must read 0xFF) | `0x4011051C/20` | `0x4011451C/20` | CA `0x4B0A2..0x4B0BA`, CA `0x4AF90..0x4AF98` |
| MAC enable word | `0x40108214 |= 1|2|4|8` (0xF) | `0x4010C220 |= 1|8|0x20|0x1000` (0x1029) | CA `0x4B0C4..0x4B0EA`, CA `0x4AFAE..0x4AFD4` |
| MAC-start bit | `0x4011080C |= 1` | `0x4011480C |= 1` (`+0x4000` in the stage table) | CA `0x4AFE0/EFE6/0x4AFF8` |
| run bit `0x40101220` | `|= 2` | `|= 1` | CA `0x4B008/0x4B00A/0x4B012` |
| disable mirror | `0x40108214 &= ~(1|2|4|8)` | `0x4010C220 &= ~(1|8|0x20|0x1000)` | CA `0xBE30C..0xBE32A`, CA `0xBE2B2..0xBE2D8` |
| self-test / MAC-enable sequence | CA `0xD973C`: `0x40108214 <- 4,5,7,0xF`; readback `0x40108228/2C` low12 `== 0xF00` | CA `0xD9604`: `0x4010C220 <- 0x10,0x18,0x38,0x1038,0x1039`; readback `0x4010C238 == 0x1039`, `0x4010C23C == 0x39` | asserted |
| MAC block pulse | CA `0xD97BC`: `0x40110500 <- 4,0xc,0x4c,0xcc,0xcd,0xcf,0xdf,0xff`; readback `0x4011051C/20 == 0xFF` | CA `0xD968C`: same 8 values to `0x40114500`; readback `0x4011451C/20 == 0xFF` | asserted |
| **TRX enable** | `0x4010820C` (PHY config CA `0x9F628`); self-test readback `0x40108228/2C` | **`0x4010E150 <- 0x33`, `0x4010E154 <- 0xFF`, `0x4010E158 <- 0xFF`** | CA `0xE85E6..0xE85F2` |
| TRX disable | `0x40110500/0x4010820C/0x40108214 <- 0` | `0x40114500/0x4010C200/0x4010C220 <- 0`, then `0x4010E150/54/58 <- 0` | CA `0xE855C..0xE8572`, CA `0xE85BE..0xE85D4`, CA `0xE8608/0xE860C/0xE8610` |
| MAC init table (23 x {u16 off,u16 val}) | CA `0x105714`, 0x548/0x54C final `0x0101` | CA `0x105770`, 0x548/0x54C final `0x6101` (bit 0x6000) | 10 differing pairs, offsets {0x548,0x54C,0x588,0x594} |

**TX queue arbitration is per-band but band-symmetric.** The scheduler takes its
band object from `[vapctx+0x4B8]` and its 10 per-AC queues from
`bandobj+0xDF4` (stride 0x14, kicked by CA `0xB889E`), and the builder/enqueue
code reads **no** per-band selector (asserted: no `perlink+0x11D` access in CA
`0xB8528..0xB8A00` or CA `0xBFE54..0xC0168`). So the queue arbitration path is
the same code for both bands; the per-band difference cannot be in the queue
code. The BSS/beacon descriptor is the per-link state created by the VAP start
(`perlink+0x6B8/+0x6BC/+0x6C0`, `+0x6C4 = 16`, `+0x6C6 = 1`); the sub-3 handler
refreshes the per-slot arm words around it. The only band-conditional code in
the whole emission path is the start/disable pair (CA `0x4AF0C`/CA `0xBE294`),
the four pulse/self-test functions and the enable/disable-TRX worker.

### 3.2 The one field: the band-1 TRX enable triplet

`0x4010E150/0x4010E154/0x4010E158` are:

* **band-1 only** - the band-0 branch of the same worker never touches them
  (asserted: the literals occur exactly once each in the whole image, at the
  pool words CA `0xE8660/0xE8664/0xE8668`, loaded only by CA `0xE85E8/0xE85EE`;
  `0x4010E158` is written as `[0x4010E154 + 4]` and has no literal at all);
* **written by exactly one function** - the enable/disable-TRX SMAC message
  processor CA `0xE8520` (static processor table CA `0x10B0DC` entry 2 =
  `0x000E8521`);
* **the enable value at the same time as the band-1 MAC pulse and self-test**
  - so the boot's healthy `P1 = 0x1039` does not imply the TRX triplet is set:
  the triplet is only in the message handler, not in the boot init (the boot
  init CA `0xD1C98..0xD1CA4` calls the four pulse/self-test functions, never
  the worker);
* **never read by any committed fire** (the fires read `0x4010C220` (P1),
  `0x40101220` (P16), `0x40101208`, and the MAC block `0x40114548/54C`).

Semantics [I, strongly supported]: the worker's four branches are
`{band0,band1} x {enable,disable}` from `r5 = u8(msg[0xe])` and
`r6 = u8(msg[0xa])`; `enable` runs the per-band MAC pulse + self-test + the TRX
registers, `disable` zeroes the same set. The band-1 enable is the only path
that sets `0x4010E150 = 0x33`. If the SMAC never sends that message for band 1,
the band MAC can be "enabled" by the stand-alone CA `0x4AF0C` (which is why
`0x4010C220 = 0x1039` and `0x40114548 = 0x6101` look healthy) while the TRX
stays off - and the beacon never reaches the air.

### 3.3 Why the refuted candidates stay refuted (or stay where they are)

* **The MAC block mode `0x40114548/54C = 0x6101` is not THE discriminator**
  (fivererank): asserted - it is the *band-1* value of the vendor's own MAC
  init table CA `0x105770` (10 differing pairs; the band marker bit `0x6000` is
  present in `0x6101 = 0x6000|0x0101`). It is a correct per-band value, not a
  failure state.
* **The resume/suspend gate `0x40101220/08` is not the remaining gate**:
  asserted - the four beacon_tx resume/suspend processors are static table
  entries 3..6 (`0xE6B00/0xE6AB4/0xE6A70/0xE6A26`), and the live `P16 = 0x0b`
  already has both bands' run bits (`0x40101220` bit0/bit1) set. Note bit0 is
  also set by the MAC start CA `0x4AF0C` itself, so P16 alone does not prove the
  resume processor ran - the suspend word `0x40101208` is the better read (M3).
* **The TBTT window `0x40101584..AC` is not the AP-beacon arm** (driver-id
  lane): the beaconfire3 "0x40" in it is the link/timing path, not the AP
  beacon; the MAC start/disable pair never touches it (asserted implicitly by
  the two functions' complete MMIO footprint).

## 4. Q3 - the probe pack and the decision it drives

The full pack is [PROBE-PACK.json](PROBE-PACK.json) (machine-readable) and
[FIRE-RECIPE.md](FIRE-RECIPE.md) (box procedure). Summary:

| tier | probes | what they decide |
| --- | --- | --- |
| **M1** | `0x404C6150` `0x4010E150`, `0x404C6154`, `0x404C6158`; band-0 controls `0x404C020C`, `0x404C0228`, `0x404C022C` | **the named gate**: `0x33`/`0xFF`/`0xFF` = the band-1 TRX enable ran (go to M4/B4); anything else = the enable-TRX message never ran for band 1 (the gate is named; W-M1 is the cheap confirmation) |
| **M2** | `0x404C4238/0x404C423C` (band1 self-test readback), `0x404CC51C/520` vs `0x404C851C/520` (band MAC block status), `0x404CC548/54C` | did the band-1 MAC pulse/self-test complete (readback mismatch = the SMAC block never latched: a firmware-internal state, not a host fix) |
| **M3** | `0x404B9220` (P16), `0x404B9208` (the suspend latch), `0x404C4220` (P1), `0x404C0214` | the already-known gates, re-read as controls in the same boot |
| **M4** | per-link chain: `0x40816408`/`0x40817F70` (published per-link pointers) -> `+0x2B8` (slot), `+0x11D` (band), `+0x125` (submit flag), `+0x6B8/+0x6BC/+0x6C0` (device addresses), `+0x6C4` (16), `+0x6C6` (1); then `slot+0x14` bit5 and `slot+0x8C4` | is the beacon state staged and does the slot pointer resolve; compare band 0 vs band 1 at the same points |
| **M4b** | `ctx+0x5C0`/`+0x5C4` of the sub-3 build record (found from the UART's ctx value) and the build-return log ids (`0x370`, `0x11c`, `0x103`) | did the build actually run, or is the "busy" path spinning (the `state[0x60]` trap) |
| **M5** | `0x407D0AE4/0x407D0AE8` (wheel+0xEE4/0xEE8 = the completion/dispatcher callbacks), `0x407C30E4` (static processor entry 2), `0x40838844` (RAM dispatcher table entry 2) | is the SMAC-message delivery path installed (dispatcher installed = the enable-TRX handler is reachable) |

**No patch is built.** The decode names runtime state and a delivery path, not a
wrong instruction. Forcing `0x4010E150 = 0x33` in firmware would need a code
cave (the builder composes in-place, equal-length segments only) and would be a
blind hardware write if the word is already set. The read-first pack costs one
boot; the approval-gated W-M1 host write is the cheap confirmation only if M1
reads a closed word.

**The conditional next patch family (not built, for the follow-up lane):** if
M1 shows the triplet closed *and* M5 shows the dispatcher installed, the
minimal instrument is a **PD12 cave patch** that, in the sub-2 MAC-start path
(after CA `0x4B01A`), writes `0x4010E150/54/58` - not an in-place segment.
That is a new builder capability (a cave segment) and needs its own lane; it is
out of scope here and must not be attempted blind.

## 5. Risk assessment for the probe fire

| probe | risk | mitigation |
| --- | --- | --- |
| M1/M2/M3 device reads | none - read-only; region 3 is host-readable and every address was already read by earlier fires except `0x4010E150/54/58` | read-only `bar0read`; stop on a read fault |
| M4/M4b firmware RAM reads | none - read-only | protected by the fire's existing `bar0read` discipline |
| M5 mailbox reads | none - read-only; `0x400360xx` is read by the firmware ISR every message, a host read is a passive load | record; no write |
| **W-M1 (optional, approval-gated)** | medium - a host write to `0x4010E150/54/58`; the registers are the band-1 TRX enable and their semantics are [I]; the host write path is not guaranteed (the classgate W3 attempts showed one register rejecting both mechanisms, the boot-kick fire showed another sticking) | only after M1 reads a closed word; write `0x33`, `0xFF`, `0xFF` in that order and read back; a write that does not read back is a valid negative (host-unwritable -> firmware cave patch lane); abort on any page/mask anomaly; power-cycle on an anomaly; never write any other device word |
| the fire itself | unchanged from PD10 | recovery armed first, UART read-only, one boot per tuple, page/state/mask anomaly -> power-cycle |

## 6. What each outcome means (the decision table)

| M1 (`0x404C6150`) | M2 | M4 | verdict / next |
| --- | --- | --- | --- |
| `0x33` + `0xFF` + `0xFF` | healthy | staged | **the TRX gate is open**: the silence is downstream, in the SMAC hard-MAC's TBTT/descriptor fetch. Next lane: the per-link descriptor contents (the M4 chain's device addresses and the descriptor at `+0x6C0`) vs the band-0 working copy; do not patch blind |
| `0` (or any non-`0x33`) | healthy | staged | **the gate is NAMED**: the enable/disable-TRX message never ran for band 1. W-M1 (approval-gated) is the cheap confirmation: write the triplet, re-scan P13. Beacon appears -> the gate is confirmed and the host has a workaround; no beacon -> the SMAC still gates and the next lane is the message producer |
| any | readback mismatch (`0x4010C238 != 0x1039` etc.) | any | the band-1 SMAC block never passed its self-test on this boot: firmware-internal; record and hand to the boot-init lane (no host fix) |
| any | any | `+0x6C6 != 1` or the per-link pointers differ from the VAP start's published ones | the beacon state is not staged on this boot: re-check the 0x0065 ladder (a beacon-state lane), not the emission |
| any | any | any, **but the log shows 0x103** | the sub-3 "busy" path is spinning (`ctx+0x5C0 == 2`): the build never runs - a cadence/build-state lane, not the emission |

PASS of the fire = the M-pack is complete and the M1 row is unambiguous; the
fire is **not** expected to produce a beacon unless W-M1 runs.

## 7. Honest unknowns

* **[U] the live `0x4010E150/54/58`** - the decisive one; the whole lane exists
  to read it.
* **[U] the live `0x4011451C/0x40114520` and `0x4010C238/0x4010C23C`** - the
  self-test readbacks; the boot's own sequences check them and log on mismatch,
  but no fire has recorded the log ids or the words.
* **[U] the memory space of `[perlink+0x2B8]`** - the per-slot pointer target:
  it may be a firmware RAM object or a SMAC-window address; the per-link
  `+0x6B8/+0x6C0` words observed by beaconfire3 (`0x0101D188`/`0x01006744`) are
  device-window addresses, so the slot pointer is probably in the same space.
  The probe prints it first and then reads its `+0x14`/`+0x8C4` with the right
  window.
* **`state[0x28]`** - the builder's variant selector (`u8[state+0x28] == 1`
  takes the `0xC4` header branch); its writer was not located in this lane
  (no direct `#0x14F8` store exists). The beacon identity of the sub-3 frame
  remains [I] (from the wheel lane), not re-proven here.
* **[I] the linkage "SMAC message type 2 -> CA `0xE8520`"** - the static
  processor table CA `0x10B0DC` is unreferenced as a table, and the live
  dispatcher reads a RAM table at CA `0x18083C` (50 entries, type <= 0x31).
  The boot installs at least one entry via CA `0x47236`; the full install path
  is [U]. The probe `0x40838844` settles whether entry 2 is installed.
* **[U] the SMAC hard-MAC's descriptor fetch** - outside the firmware image;
  the M4 chain's device addresses are the only host-visible handle on it.

## 8. Reproduction

```
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-fw-macair/tools/wifi_fw_macair_re.py
$PY $T --selftest        # 461/461 PASS, exit 0 (device-free KAT)
$PY $T --decode          # = evidence/decode.txt
$PY $T --tables          # = evidence/tables.txt
$PY $T --probes          # = evidence/probes.txt
$PY $T --verify-artifact /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin
                         # 476/476 PASS + VERIFY PASS
```

The pinned firmware is local and uncommitted (`--fw` overrides the path). The
tool never writes an image and never emits vendor firmware bytes: it prints
addresses, mnemonics, register values and OUR derived fields only.
