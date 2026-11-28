# REPORT - wifi-5g-emission: what remains between the staged beacon descriptor and the antenna

**Lane:** `wifi-5g-emission`, 2026-11-28. **HOST-ONLY**: static decode of the
pinned local firmware + a device-free KAT. No device was contacted, no
register written, no image flashed, no fire run. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md).

Grades: **[V]** re-derived here from the pinned bytes by the committed tool
(`--selftest` **161/161 PASS**, [evidence/selftest.txt](evidence/selftest.txt));
**[V\*]** a bench datum quoted from a committed fire / the ledger (never
re-assumed); **[I]** inference; **[U]** needs a device read.
Firmware address convention: **CA = file offset + 0x40000** of the pinned
`FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`);
firmware RAM host phys = `0x40000000 + CA + 0x6B8000`;
SMAC DTCM host phys = `0x401C0000 + (CA - 0x400000)`;
device IO host phys = `0xCA + 0x3B8000`.

Companion lanes cited, not re-derived: [`../wifi-two-cycle/`](../wifi-two-cycle/REPORT.md)
(the staging fix and its fire recipe), [`../wifi-fw-wheel/`](../wifi-fw-wheel/REPORT.md)
(the wheel / event-0x1F / PD10 decode), [`../wifi-fw-macair/`](../wifi-fw-macair/REPORT.md)
(the submit destination and the TRX probe), [`../wifi-beacon-stage/`](../wifi-beacon-stage/REPORT.md)
(the +0x48 staging store and the +0x116 arithmetic correction),
[`../wifi-5g-tbtt/`](../wifi-5g-tbtt/REPORT.md) (the per-link SMAC control block),
[`../wifi-0127-interval-store/`](../wifi-0127-interval-store/REPORT.md) (the
VAP+0x10 interval record and the vendor response order),
[`../wifi-fw-tbtt-arm/`](../wifi-fw-tbtt-arm/REPORT.md) (the arm registers).

---

## 0. THE ANSWER (one paragraph)

Between the staged descriptor (`entry1+0x48 = 0x0201D1A8`, deterministic after
the two-cycle fix) and the antenna, exactly **one firmware action is missing:
the event-0x1F sub-3 pass** - the per-slot beacon stage/submit at
CA `0x4C082 -> 0x4C246`, summoned only by the deadline wheel. It is the only
code that (i) arms the per-slot TBTT words
`[u32(perlink+0x2B8)+0x14] |= 0x20` and
`[+0x8C4] low16 = u16[bandstate+0x34]` (CA `0x4C2B8..0x4C2D2`), (ii) builds and
enqueues the beacon frame (CA `0xA3A00`) and submits the beacon state
(CA `0xA6F14`), (iii) posts the **SMAC beacon-update command** CA `0xF5E74`
(payload `{band = u8[perlink+1], 100 TU, ptr, 0x201, class 4}`) through the
firmware->SMAC mailbox CA `0xBF3BC` -> message builder CA `0x46824` ->
**doorbell CA `0xBBd54`** (ring `0x40036900`, ack `0x40036004`, channel enable
`0x40036010`, mask `0x4003601C`, payload window `0x40036024`) - the "kick" the
SMAC needs - and (iv) writes the per-entry **interval stamp**
`u8[0x416480 + 0x118*band + 0x116] = (u16[bandstate+0x34] >> 10) & 0xff`
(CA `0xA3BA8`). **The live DTCM word `0x401D66AC = 0x00000100` decodes to
`+0x114 = 0x00`, `+0x115 = 0x01`, `+0x116 = 0x00`**: only the boot-written
state/valid pair is there, the stamp is still zero -> the build has **not run
since the staging**. (Decode rule: the stamp is bits 16..23 of that dword; the
beacon-stage recipe's own expected value for `0x401D66AC` is `0x100`, i.e. the
boot state/valid pair with a zero stamp. If a boot instead reads `0x10100`,
the stamp byte is 1 and a builder pass has run - the R4 pack's W1/K0/S2 then
decide, and the same fire still applies because it re-runs the vendor's sub-3
*after* the staging.) It cannot run: the sub-3's only two callers are the wheel
expiry CA `0x4B148` and the drive block CA `0x4C774`, both of which post only
through the publisher CA `0x4ADF8`; the wheel is never armed on an AP-only boot
because the common-timer callback CA `0x4C6DC`'s shared tail exits at
CA `0x4C77E` (resolver CA `0x4AE7C` returned 0) and at CA `0x4C784`
(`u8[state+0xB] == 1`, the boot value from CA `0x48E84`), and the only
wheel-arming input (the link-timing config CA `0x4BEC4`, `state[0xB]`) is
reached only from the per-link/STA join path CA `0x5A458`/`0x5B358` - no H2D
key maps to it. The two-cycle fix opened the staging gates (G1/G2) but not the
wheel. The SMAC therefore has the descriptor but has never been told the beacon
is staged, and its per-entry TBTT stage/interval is empty.

## 1. Why the four prior halves do not compose (the fire matrix)

| fire (committed) | staging `entry1+0x48` | wheel -> sub-3 | on air |
| --- | --- | --- | --- |
| PD18/PD19 cave, pre-two-cycle | 0 | PN19 hooks never ran | no |
| 5G host-bind fire | 0 (deeper gate) | - | no |
| **PD10 fire** (wheel patch, R5 line) | **0** (no bind cycle) | **runs** (`state[0xd]` +10/s, `state[0x60]` +7/s) | no |
| **two-cycle fire** (staging fix, PD4/PD13R) | **0x0201D1A8** | **not armed** (PD4 tail exits) | no |
| **this lane's fix: PD10 + two-cycle** | **0x0201D1A8** (two-cycle) | **runs** (PD10) | **the fire** |

The two halves are each proven and have never been combined; the decode says
they are the two halves of the same missing action. This is the pass candidate.

## 2. (a) The firmware beacon-build / event-0x1F path [V]

### 2.1 Dispatch and publisher

* Dispatch table entry CA `0x10CCB4` = `{u32 key 0x1F, u32 handler 0x0004C083,
  u32 next 0}` (asserted).
* Publisher CA `0x4ADF8(state)`: builds a 6-dword event message
  (`msg[6] = 0x1F` at CA `0x4AE1E/28`), `msg[0xd] = state[2]`,
  `msg[0xe] = state[3]`, `msg[0xf] = state[8]`, and
  **`msg[0xc] = 3 if (state[8] & 1) else 2`** (the `itet mi` at
  CA `0x4AE4C..0x4AE52`), then posts through CA `0x102760`.
* The publisher has exactly **two** BL callers: the wheel expiry action
  CA `0x4B148` at `0x4B188` (odd tick -> sub-3) and the drive block at
  CA `0x4C774` (tick selector forced 0 -> sub-2).

### 2.2 Handler CA `0x4C082` and the sub-3 gate list (in execution order)

| # | gate | CA | instruction |
| ---: | --- | ---: | --- |
| 0 | the event record resolves (CA `0x409EA`) | `0x4C088` | `bl 0x409EA` |
| 1 | band object `A4FC8(msg[0xd], msg[0xe]) != 0` | `0x4C092` | `bl 0xA4FC8` |
| 2 | `u8[state+1] != 0` else return | `0x4C0B4` | `ldrb r3,[r5,#1]` / `beq.w 0x4C36C` |
| 3 | VAP ctx `0x961AE(u8[state+4]) != 0` | `0x4C0BE` | `bl 0x961AE` |
| 4 | `msg[0xc] == 3` -> sub-3, else sub-2 CA `0x4C344` | `0x4C0EE` | `bne.w 0x4C344` |
| 5 | bandobj state[0] bit1 | `0x4C0CC` | `ldrb r3,[r4,r8]; lsls #0x1E` |
| 6 | the start helper CA `0x4C01C(bandobj) != 0` -> `0x95AD0(perlink)` | `0x4C0F2` | `bl 0x4C01C` |
| 7 | `0x581C8(0) != 0` | `0x4C102` | `bl 0x581C8` |
| 8 | bandobj state[0] bits 5..7 zero -> `0x581C8` again, then `0x4A4E4(bandobj) == 1` | `0x4C142` / `0x4C156` | `tst.w #0xE0` / `bl 0x4A4E4` |
| 9 | band VAP table byte `u8[0x173800 + 0x7E0*band + 0x4B8] <= 1` | `0x4C22A` | `ldrb.w r3,[r3,#0x4B8]` / `bhi 0x4C208` |
| **10** | **`u8[vapctx+0xE] == 1`** (the 0x0065 G12 latch) | `0x4C232` | `ldrb r3,[r7,#0xE]` / `beq 0x4C246` |

Gate 10 is the one the 0x0065 VAP start itself satisfies: its G12 latch writes
`mctx[0x0E] = 1` (CA `0x46418-0x4641A`), live-confirmed by the two-cycle fire's
`vap_start_g0 post: mctx[0x0e]=1`.

### 2.3 The sub-3 actions (what is missing)

```
0x4C246  movs r3,#3 ; strb r3,[r5,#1]            state[1] = 3
0x4C24C  bl 0x961E0                              per-slot resolve
0x4C260  ldrb r2,[r6,#0x5C0] ; cmp #2 ; bne ...  build-state gate (2 = busy)
0x4C286  [ctx+0x5C4] = ctx+0x520                 the build record
0x4C28E  [ctx+0x524] = [vapctx+0x10]             the interval (100 from the 0x0006)
0x4C296  [ctx+0x520] = [vapctx+0x10]
0x4C29C  [ctx+0x552] = u8[vapctx]                the band/slot byte
0x4C2A4  [ctx+0x554] = [vapctx+0x4B0]            the per-link
0x4C2AC  [ctx+0x558] = vapctx+0x834
0x4C2B0  r3 = [vapctx+0x4B0] -> r2 = [r3+0x2B8]  slot = the per-slot record
0x4C2B8  [slot+0x14] |= 0x20                     ARM the per-slot beacon
0x4C2C4  r1 = u16[state+0x34]
0x4C2CA  [slot+0x8C4] low16 = r1                 PER-SLOT TBTT STAGE
0x4C2F6  ctx[0x5C0] = 2                          build-state = busy
0x4C308  bl 0xA3A00                              BUILD the beacon frame
0x4C32E  bl 0xA6F14                              SUBMIT the beacon state
0x4C332  ctx[0x5C0] = 1 ; ctx[0x5C4] = 0         ready
0x4C276  bl 0xBE294([vapctx+0x4B0])              band MAC/TX disable (tail)
0x4C27E  state[0x60]++                           the tick counter
0x4C284  return
```

The sub-2 branch CA `0x4C344` then runs the MAC start CA `0x4AF0C` (which
clears exactly `[slot+0x14]` bit5 and `[slot+0x8C4]` at CA `0x4B028/0x4B03A`)
and the per-VAP updates - the vendor's **stage/reset + arm** pair. Only the
odd tick (sub-3) writes the SMAC-facing state.

## 3. (b) The SMAC-side consumer of the +0x48 descriptor [V]

1. **The descriptor fetch itself is hardware.** The per-link SMAC control block
   at CA `0x416480 + 0x118*u8[perlink+1]` is DTCM; `+0x48` holds the beacon
   descriptor device pointer (`translate(record+0x20)`), and the SMAC's fetch
   chain is `entry+0x48 -> record+0x20 -> record+0xB4/0xB8`. A whole-image u32
   scan finds **no literal `0x01416480`** (the SMAC-side address); no CPU0 code
   reads `+0x48` back. There is no host register, base/len/valid triple or
   doorbell *for the descriptor fetch*: the SMAC hard-MAC owns it at fixed DTCM
   addresses.
2. **The firmware-side consumer is the SMAC beacon-update command.** The only
   firmware action that "kicks" the SMAC for a link's beacon is
   CA `0xA6F14` -> `0x7D718` (a `b.w` thunk) -> **CA `0xF5E74`**:
   * payload: `{byte0 = u8[perlink+1] (the band), word1 = 100 (TU),
     ptr = a firmware stack record, halfword 0x201, byte 4 (class)}`
     (CA `0xF5EA4`/`0xF5EAC`/`0xF5EB0`/`0xF5EC2`, asserted);
   * transport: mailbox `CA 0xBF3BC` -> message builder CA `0x46824`
     (32-byte envelope `{type=1, len=4, payload}`) -> **doorbell CA `0xBBd54`**
     with the register literals `0x40036900` (ring base), `0x40036004` (ack),
     `0x40036010` (channel enable), `0x4003601C` (channel mask),
     `0x40036024` (payload window) (all asserted from the literal pool).
   * The doorbell takes a mailbox channel index (`u8[desc+9] = 2`) and waits
     for the ack word at `perlink + 0xC04 + 4*mch`.
3. **The "valid bit" is not the missing piece.** The per-entry
   `+0x114`/`+0x115` pair is boot-written (`0x00`/`0x01`,
   `CA 0xD3BF2`); the staging store (CA `0x46714`) does not touch it and does
   not need to. The live `0x401D66AC = 0x00000100` proves the valid byte is
   already 1 - what is missing is `+0x116` (the interval stamp) and the
   command/doorbell.

## 4. (c) The +0x116 interval stamp [V]

* **Writer CA `0xA3BA8`**: `strb.w r3,[r2,#0x116]` where
  `r2 = 0x416480 + 0x118*idx`, `idx = u8[perlink+1]` (CA `0xA3B9E/0xA3BA4`,
  entry base literal `0x416480` at CA `0xA3C44`), and
  `r3 = (u16[state+0x34] >> 10) & 0xff` (CA `0xA3ABE/0xA3AC0`). The path
  requires `u32[bandobj+0x1A00] != 0` (CA `0xA3ABC/0xA3AC2`, live `0x175A18`)
  and `idx <= 1` (CA `0xA3B8C/0xA3B90`), and it lives in the builder's
  variant-1 branch (`u8[state+0x28] == 1`, CA `0xA3A90/0xA3A94`).
* **Does it run after the staging? No.** The live read
  `0x401D66AC = 0x00000100` = `+0x114 = 0x00, +0x115 = 0x01, +0x116 = 0x00`.
  The stamp is the *build-ran* witness: nonzero means the sub-3 builder
  executed for that band; `0` means it has not run since the last clear.
  (The expected value is **not** `0x64`: the arithmetic is a `u16 >> 10`, as
  the beacon-stage lane corrected. The health comparison is against the band-0
  entry `0x401D6596` in the same boot, where a beaconing 2.4 GHz AP gives a
  nonzero reference.)
* The writer's only caller chain is the builder CA `0xA3A00`; the builder's
  only callers are `{0x4C308 (sub-3), 0x63FC2, 0x64046, 0x96FC0, 0xA6FF2}`
  (whole-image BL census, asserted) - so a zero stamp with a bound VAP is a
  proof that the sub-3 (and its four siblings) have not built the band-1
  beacon.

## 5. (d) The 0x0069 path's channel timing and the SMAC command order [V]

* The key-0x0069 worker CA `0x839B4` (decompiled in the Ghidra dump) does, in
  order: `0x961AE(u8[mctx])` lookup; body stores
  (`mctx[0xF] = body[0]`, `mctx[0x11] = body[1]`, `mctx[0x12] = body[2]`);
  the FSM/mode helpers; then
  **`thunk_FUN_000f5e74(u32[mctx+0x4B0])` at CA `0x83A4E`** - the same SMAC
  beacon-update command, with the per-link - and **only if
  `u8[mctx+4] != 1`**: `u8[bandobj+0x19B0]`, `u8[bandobj+0xD72]`, and
  **CA `0xF4DEC(u32[bandobj+0x1A00], &local_1c)` at CA `0x83AA8`** (the
  per-link channel-timing writer: channel at `+0x2CC+0xC`, slot/CCA words at
  `+0x2D8+0x2FC` and `+0x2DC+0x38`, channel flag at `+0x2CC+0x598`), followed
  by the per-VAP updates.
* Its callers are exactly three (asserted): `0x5FB7C`, **`0x83AA8` (0x0069)**,
  `0xA57F8`; the RX-mode writer CA `0xF4EF4` is called at `0x83A66` by the
  same worker and by `0x5FB5E`/`0xA57DA`.
* **This is not the missing step by itself, but it is the order defect.** In
  the two-cycle plan `vap_set_mode` is step 3 - *before* the `bind_cycle` and
  before the `0x0065` staging. So the SMAC is told about the beacon (interval
  100 TU) **before the descriptor exists**, and (if the SMAC latches at post
  time) never afterwards: the vendor's only re-notification is the sub-3 tick.
  The channel timing is a per-link RF/timing field, not the TBTT interval; the
  probe pack reads the per-link timing words and the stamp to discriminate.

## 6. THE FIX (ranked)

### Fix 1 (recommended, no new build): PD10 + two-cycle

Fire the already-pinned **PD10** firmware (`b9642722…ee07` = PD4 + S1 + S2 +
S5a CA `0x4C77E` + S5b CA `0x4C784`; the two exits are what keep the wheel
unarmed) **with** the already-pinned **two-cycle module**
(`320cba6c…10ac`, `vap_two_cycle=1`; the staging). The wheel then inserts and
ticks, and the vendor's own sub-3 performs (i)-(iv) above at the common-timer
rate. This is the only tuple never fired: each half alone is proven, and the
decode says they compose. Full procedure + probes: [FIRE-RECIPE.md](FIRE-RECIPE.md).

### Fix 2 (arm-gated cave; keeps PD4/PD13R firmware): post the sub-3 at the staging tail

A 4-byte hook at **CA `0x46708`** (the `0x0065` staging tail; the vendor bytes
are `add.w r0,sb,#0x20` / `bl 0xEE394` / `ldr.w r5,[r6,#0x6BC]` /
`str r0,[r5]`) into a cave that, **when armed**:

1. executes the vendor's own four staging instructions (so the store is not
   lost);
2. computes `band = u8[perlink+1]` (perlink is r6 at that point),
   `bandobj = A4FC8(0, band)` (CA `0xA4FC8`), `state = bandobj + 0x14D0`;
3. forces the odd tick `u8[state+8] = 1` and calls the vendor publisher
   **CA `0x4ADF8(state)`** - the vendor's own event-0x1F sub-3 dispatch;
4. branches back to the vendor continuation CA `0x46460`.

Unarmed, it must be byte-identical (the hook re-executes the four vendor
instructions). This is the `wifi-beacon-stage` PD18 cave pattern; the bench
builder supports caves (PD18 precedent). Exact design in
[FIRE-RECIPE.md](FIRE-RECIPE.md) §5; it is the fallback if the Lead wants the
fired firmware unchanged.

### Fix 4 (driver param; a half-fix): re-post the 0x0069 after the staging

The key-0x0069 worker already posts the SMAC beacon-update command
(CA `0x83A4E`, with the live per-link). A new fail-closed parameter in the
two-cycle module could re-post the 0x0069 frame **after** `bind_cycle` and the
`0x0065` (one frame, no plan reorder) so the SMAC is re-notified after the
staging. This covers the command ordering only: it does not write the `+0x116`
stamp and does not arm the per-slot words, so it is strictly weaker than
Fix 1/2 and should not be the first rung.

### Fix 3 (host write; diagnostic only): the interval stamp

`bar0write 0x401D66AE = <u8[0x401D6596] read on a beaconing 2.4 GHz boot>`
- one reversible byte. It tests whether the per-entry stamp alone gates the
hardware TBTT, but it does **not** post the SMAC command and does **not** arm
the per-slot words, so a negative does not refute Fix 1/2. Probe it, then
revert.

## 7. Honest unknowns [U]

* **Why the 2.4 GHz beacon works without the wheel.** The working 2.4 GHz AP
  beacons on our own image while its callback tail also takes the same two
  exits, so the sub-3 is not the only route to a beacon. The resolution this
  lane could not settle from static bytes alone: the 2.4 band's SMAC state is
  completed by the boot-time/C2 path (the C2 context create is band-0-bound on
  the accepted line), while band 1's per-slot/interval state is only completed
  by the sub-3. The fire decides it: if W1 is already nonzero and K0 = 1 on
  the pre-fix boot, a builder pass ran for band 1 and the remaining candidate
  is the SMAC-side fetch (the documented ceiling); if W1 = 0 and K0 = 2/absent
  (the statically predicted state), the sub-3 is the missing link. Either way
  the same fire is the next datum.

* `u8[state+0x34]`'s unit and the exact stamp value the vendor writes per band
  (the formula is `u16 >> 10`; the value is whatever the interval writer
  leaves). The probe pack reads the band-0 reference in the same boot.
* Whether the SMAC latches the beacon-update command at post time or re-reads
  the per-link/descriptor each TBTT. Fix 1/2 make the command happen *after*
  the staging either way.
* Whether the per-slot words `[slot+0x14]` bit5 / `[slot+0x8C4]` are consumed
  by the SMAC at the MAC start (sub-2 clears them) or only at the next stage.
  Fix 1/2 run the vendor's own alternation, so this does not change the fix.
