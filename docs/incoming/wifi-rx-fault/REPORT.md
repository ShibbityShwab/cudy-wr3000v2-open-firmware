# REPORT - the RX-path exception record: mask 0x04000010 is a DATA ABORT, and one read-only pass names the instruction

**Lane:** wifi-rx-fault. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B, sha256
`7fc87e20…c3ef311b`; **CA = file offset + 0x40000**). Tool:
[tools/wifi_rx_fault_re.py](tools/wifi_rx_fault_re.py) `--selftest` **177/177 PASS**; every
CA/field/value below is asserted there. Bench facts are cited, not re-fired. Companions:
[README.md](README.md), [TABLES.md](TABLES.md), [PROBES.md](PROBES.md),
[FIRE-RECIPE.md](FIRE-RECIPE.md), [evidence/](evidence/).

Grades: **[V]** re-derived here from the pinned image; **[V\*]** prior lane / bench;
**[I]** inference; **[U]** needs a device read.

---

## 0. The answer (updated with the Lead's turn-4 record)

**The mask's exception bit is a data abort, not an undef.** `0x04000010` = `0x10` (bit
`1<<4`, vector id 4) + the `0x04000000` software marker. Vector id 4 is the only vector
whose thunk applies the ARM `-8` LR fixup (TABLES T2) - the data-abort fixup; the ROM slot
cross-check and two sibling lanes' bench mapping agree. The "bit4 = undef" shorthand in
`wifi-rx-post-class` / `wifi-f1-rx-dispatch` (and in the task brief) is inverted; TABLES T7
lists the corrections.

**The firmware saves the complete post-mortem, and it named the fault.** The mask is at CA
0x40008 and a **17-word frozen register frame at CA 0x4000C..0x4004F** (host phys
**0x406F8008 / 0x406F800C**): r0..r12, the SVC-banked SP and LR, the faulting PC, the SPSR.
The Lead's P-F1 read (turn-4 boot) gave `w15 = 0xC19D8`, which is the **`str r3,[r3]` of
BUG stub 0xC19D6** - a deliberate panic, not a wild-pointer deref. The record's other words
identify the caller exactly (TABLES T8): `w8 = w7 = 0x22` (dispatcher event id), `w5 =
0x46939` (handler slot = the **channel-expiry ISR CA 0x46938**), `w4 = 0x17D398` (dispatcher
object), `w2 = 0x40101250` (the source word the ISR cleared), `w14 = 0xC2F4D` (the
dispatcher's return address - the ISR **tail-called** the slot with `bx r3`, so LR stayed
the dispatcher's). The slot is **CA 0x118AEC = [0x117C00+0xEEC]**; the boot prelude stamps
it with the BUG stub 0xC19D7 at CA 0x47D02, and the image **never installs a real service
there** - a one-shot dispatch hook disarmed after boot. Any channel-expiry event after the
prelude is therefore fatal by design; the AP/chan path started the channel-expiry source
during the burst (1 strike, 27 frames at P-F4) and the firmware died mid-RX.

**The fix (provable-safe, two equivalent forms; PD12-A is HELD).** Write 0 into the slot so
the ISR takes its own `cbz r3` no-service return path *after* it has already called
0xC6DB8(id) and cleared the source bit (the IRQ is fully acked):
* **W-PD12C** - host window write u32 0 to **BAR0 0x7D0AEC** after the golden gate and
  before the AP plan (no flash, reversible);
* **PD12-C** - durable firmware: patch the pool word CA 0x47DE8 (file 0x7DE8)
  `0x000C19D7 -> 0x00000000`; the prelude then stamps the slot with 0. Artifacts:
  `FIRMWARE.PD12C.bin` sha256 `2b7d814e…f99739b` (stock base), `FIRMWARE.PD12C_PD4.bin`
  sha256 `50fb7ab7…2a2db46` (PD4 base) - both verified by the committed builder, 3-byte diff
  census = the segment ([evidence/pd12c-build.txt](evidence/pd12c-build.txt)).

With the panic removed the RX path is finally observable: the same boot will show whether
the client frames deliver (g1 id13) or which silent gate still drops them. **PD12-A** (the
0xB2CE2 list trap) is **HELD** - the record excludes it; keep the recipe for a future record
whose w15 is 0xB2CE2.

---

## 1. Q1 - where the faulting PC/state is saved (exact addresses, formats, decode)

### 1.1 The size of the API

The image installs its own five-entry ARM handler table at CA 0x40050 (the ROM reads it):
`{0x103140, 0x103114, 0x1030E8, 0x1030BC, 0x103090}` [V]. The four exception stubs are
identical ARM prologues; each builds a 17-word frame and branches through an ARM veneer
(`ldr pc,[pc,#-4]`) into a Thumb thunk that sets the vector id and rewrites the saved LR:

| stub | id | thunk | fixup |
| ---: | ---: | ---: | ---: |
| 0x103090 | 1 | 0xC6FEA | `subs r3,#4` |
| 0x1030BC | 2 | 0xC6FE0 | `subs r3,#4` |
| 0x1030E8 | 3 | 0xC6FD6 | `subs r3,#4` |
| **0x103114** | **4** | **0xC6FC8** | **`subs r3,#8`** |

The thunks `ldr r3,[r0,#0x3c]` (the saved exception LR) then `subs` and store back, so w15 in
the record is LR minus the fixup. Only a data abort returns LR = PC+8 on ARMv7-A; the id4
stub is therefore the **data-abort** handler, and mask bit `0x10` = data abort. The ROM-slot
cross-check in `wifi-rom-dump` §8 maps the same stub to the data-abort slot [V\*], and
`wifi-irq-unmask` E6 / `wifi-h2d-send` REPORT-G0ID1-HANDLER record the bench-proven mapping
`mask 0x10 = data abort` [V\*].

### 1.2 The record the host can read

The common routine CA 0xC6E14 does, in order [V]:

1. OR `1<<id` into the halfword at CA 0x40008 (`ldrh/orrs/strh` at 0xC6E90..0xC6E96, id in
   r1 from the thunk, `lsls r1,r6`);
2. copy 17 words from the frame base to CA 0x4000C..0x4004C (`ldr r2,[r4,#0x00..0x40]` /
   `str r2,[r3,#0x04..0x44]`, r3 = 0x40008);
3. announce `out[1] = 4` (CA 0x40039014) and dump 3 blocks into PKTRAM (TABLES T5);
4. park on CA 0x4000010C == 0xCECE, then tail-call 0xFDF72 and **never resume the faulting
   instruction** (the faulting context is abandoned and the record survives).

| probe | address | width | content |
| --- | --- | ---: | --- |
| mask + marker | CA 0x40008 / **phys 0x406F8008** | u32 | low16 = `1<<id` bits, high16 = marker |
| frame | CA 0x4000C..0x4004F / **phys 0x406F800C** | 17 × u32 | w0..w12 = r0..r12; w13 = SVC SP; w14 = SVC LR; **w15 = faulting PC**; w16 = SPSR |

**PC formula:** data abort (bit 0x10) -> `PC = w15` exactly. Undef (bit 0x02) ->
`PC = w15` for ARM state / 32-bit Thumb, `w15+2` for a 16-bit Thumb `udf` (best effort).
Prefetch abort / SVC (bits 0x04/0x08) -> `PC = w15`.
**Mode:** `w16 & 0x1F` (0x13 SVC, 0x12 IRQ, 0x17 ABT). If SVC, `w14` is the faulting
function's own caller (a backtrace level); if IRQ/ABT, `w14` is the SVC-bank LR and is not
the caller.
**Lifetime:** the mask accumulates and is never cleared by the image; the frame and the
crash dump are overwritten by every new exception, so the record is the **last** exception
of the boot. Read after the burst, before a power-cycle.

### 1.3 The marker (bit26) is not an exception class

The upper halfword at CA 0x4000A is written by exactly two stock-image sites [V]: the
marker helper **0x404FE** (`[0x4000A] |= 0x400`, returns normally) and the panic-with-mask
stub **0xC19E2** (`[0x4000A] |= u16[*r0]`, then dies on `str r3,[r3]` at 0xC19EE). Both
produce 0x0400 for the observed record. Because the handler never resumes the faulting
instruction, the panic stub's own store-to-0 would be the recorded fault (w15 = 0xC19EE);
any other w15 means the marker was set by 0x404FE on the path before the fault. The three
BUG stubs (0xC19D0/0xC19D6/0xC19DC) have **no** marker write - a bare BUG strike yields mask
0x10 *without* bit26, which does not match 0x04000010 on its own.

## 2. Q2 - the fault candidates in the RX frame path (site + precondition)

### 2.1 The path the 48 frames take

From the pinned image's g2/id3 consumer CA 0xBA1C8 (called from 0xBBC9C) [V]:

```
0xBA240  +0xCC1 += 1          (descriptor counter, BEFORE the gates)
0xBA24C  dequeue 0xD1A6C
0xBA3D4  bl 0x8D2B8 ; 0xBA3D8 ldr r1,[r0,#-4]        <- unchecked (T6-B)
0xBA3E0  bl 0xB2C5C           (list unlink; failure -> +0xCCC += 1 at 0xBA3FC)
         inside 0xB2C5C: 0xB2CE2 str r3,[r3] (r3 = [list+0x5A8] == 0)   <- STORE-TO-0 TRAP
0xBA408  0x102822(class 6)    (alloc; failure -> +0xCCD)
0xBA444  bl 0x409EA ; 0xBA44A ldrb r1,[r0]            <- unchecked (T6-B)
0xBA48A  bl 0xB9780           (the builder: Gclass 0xB9864, split 0xB9D1E,
                               delivery 0xB9EAA -> 0xFE578 -> 0x914CC)
```

so `+0xCC1 = 48` proves 48 descriptor starts, **not** 48 builder runs or deliveries; the
fault can strike any one frame and the firmware's supervisor restarts the RX context for the
next one (the mask accumulates the same bit; the driver's `vector_capture` count is the
count of strikes - PROBES P-F8).

### 2.2 Family A - deliberate store-to-0 traps (mask shape exact)

| CA | site | precondition |
| ---: | --- | --- |
| **0xB2CE2** | list unlink 0xB2C5C (called per frame) | `u32[list+0x5A8] == 0` on unlink -> empty-list underflow / double unlink |
| 0xC19EE | panic-with-mask 0xC19E2 | the panic path ran with a mask code at *r0 (marker written by the stub) |
| 0xC19D2 / 0xC19D8 / 0xC19DE | the three BUG stubs | a boot/ready-pair error-dispatch pointer from the 0x47DDC pool was called (no marker) |
| 0xC7002 | event-enable bounds helper 0xC6FF4 | an event id outside `0x10..0x5F` was registered |
| 0xBF5CC / 0xBFA8A / 0xBFAF6 | heap/list/queue services in the 0xBFxxx cluster | reachable only through a corrupt list/ring the frame path touches |

The store-to-0 aborts *before* the `udf #0xff` and the handler never returns to it, so the
recorded mask is `0x10` only - exactly what the bench saw. This is why the fault was
previously read as an "undef": the `udf` exists in the trap code but is unreachable after a
successful data abort.

### 2.3 Family B - unchecked helper-return derefs

Ten sites in the builder/consumer dereference a helper return without a guard (TABLES T6-B);
each has a distinctive fault address computed from the frame's own registers, e.g.
`0xB9820 ldrb r7,[r0,#-0x1f]` -> 0xFFFFFFE1 when `0x40CCE` returns 0, `0xBD6C6
ldrb r2,[r0,#9]` -> 0x9 when `0x40CBA` returns 0, `0xBD6E0 ldrb r2,[r3]` -> 0x0 when the
`0x8CFF8` out-pointer stayed 0. `0x40CBA/0x40CCE` return 0 when their handle is 0 or when
`0x409EA` rejects the object (it logs 0x656/0x65A first), so the log ring (PROBES P-F7)
names the rejection before the fault.

### 2.4 What the record settles

Both families are pre-registered; the record picks one in a single read. If w15 is a T6-A
trap PC, the fault is an invariant strike (fix = PD12-A, or fix the state that trips it).
If w15 is a T6-B load/store, the computed fault address names the helper and the caller
(`w14`). If w15 lands in the `0xFE578`/`0x914CC` delivery-route callees, the precondition is
the user/vap context state (P-F5; the PD4 `ctx+0x190 == 0` rule).

## 2.5 The turn-4 record decoded: the deliberate BUG() path (the actual fault)

The Lead's captured frame (`mask 0x04000010`; `w15=0xC19D8 w14=0xC2F4D w8=w7=0x22
w5=0x46939 w4=0x17D398 w2=0x40101250 w0=w1=w3=0 w13=0x1BCC90 w16=0x60000133`) decodes
end-to-end from the pinned image (TABLES T8; transcript
[evidence/turn4-record-decode.txt](evidence/turn4-record-decode.txt), replay with
`--decode-frame`):

1. **event 0x22** is pending in the dispatcher status word CA 0x4016010C (record w7/w8);
   the per-CPU dispatcher CA 0xC2EFC takes handler `[0x17D398+0x98+0x22*4] = 0x46939`
   (record w4/w5) and `blx r5` at CA 0xC2F4A (return address 0xC2F4D = record w14).
2. **CA 0x46938** is the channel-expiry ISR: `bl 0xC6DB8(id)` (the per-CPU event id 0x22 on
   CPU0 / 0x23 on CPU1, registered by CA 0xBEDD8 via 0xC6DA2 and enabled via 0xC6FF4),
   clears bit5 of the source word **0x40101250** (record w2), then
   `ldr r3,[0x117C00+0xEEC] ; cbz r3 ; pop.w {r4,lr} ; bx r3` - a **tail call**, so LR stays
   the dispatcher's 0xC2F4D (record w14).
3. the slot **CA 0x118AEC = [0x117C00+0xEEC]** holds the stamped BUG stub **0xC19D7**: the
   only image writer is the boot prelude `str.w r3,[r4,#0xeec]` at **CA 0x47D02** (inside
   the disarm block CA 0x47CE4-0x47D08; the literal it loads is the pool word CA 0x47DE8 =
   0x000C19D7). The image never installs a real service into that slot.
4. **BUG stub 0xC19D6** executes `movs r3,#0 ; str r3,[r3]` -> a precise **data abort at CA
   0xC19D8** (record w15; mask 0x10), and the handler never resumes, so the `udf #0xff`
   after the store never adds bit 0x02.

Signature note: only `w15/w14/w8/w7/w5/w4/w2` (+`w0..w3`) match the chain; `w6/w9/w10/w11`
(`0x2D0F/0x12/0x17E3FE/0x12`) are leftovers of the ISR's non-preserving callees.

**Condition / invariant:** the one-shot dispatch is disarmed by the boot state-machine
prelude (its gate is the `0xBC1DC(0,5)` dispatch at CA 0x47CF0); the slot's only clean state
is 0, and the vendor's design requires the channel-expiry service to be armed from outside
the image. Our boot neither arms it nor prevents the channel-expiry event, so the first
expiry after the prelude is a BUG by construction. The A1 line armed the channel/TX
machinery (`chan_tx_cali=1` was the message that made the beacon emit), which is what
exposes the disarmed hook; the turn-4 boot took 1 strike after 27 frames.

**Fix:** [FIRE-RECIPE.md](FIRE-RECIPE.md) §5 - **W-PD12C** (host window write u32 0 to BAR0
0x7D0AEC after the golden gate, before the AP plan) or **PD12-C** (durable: CA 0x47DE8
`0x000C19D7 -> 0`; artifact shas in TABLES T9). Both make the prelude stamp the slot with 0,
so the ISR takes its own `cbz r3` return path with the IRQ already acked. Then re-fire the
A1 line and read the RX state: the panic-free boot answers whether the client frames deliver
(g1 id13) or which silent gate still drops them.

## 3. Q3 - the probe pack and the fix

The read-only pack is [PROBES.md](PROBES.md): P-F0 phase frame, **P-F1 the record**,
P-F2 crash dump, P-F3 SVC stack, P-F4 counter ladder, P-F5 context state, P-F6 VAP identity,
P-F7 log ring, P-F8 driver exception count, and the new **P-G** pack (the one-shot slots,
the event blocks, the wheel state). It is designed so that one boot (with the current fix
line + the client burst) answers: *which* exception, *which instruction*, *which phase*,
*how many strikes* - the turn-4 boot validated it. Decode with
`tools/wifi_rx_fault_re.py --decode-frame <mask> <w0>..<w16>`.

### 3.1 PD12-A - HELD (the 0xB2CE2 list-trap conversion was not the turn-4 fault)

**Status: HELD.** The turn-4 record puts the fault at CA 0xC19D8 (the panic stub), so PD12-A is not fired. Kept for the case a future record shows w15 = 0xB2CE2. Recipe (host-only build with the committed
`opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py`, schema
`hi5622-fw-patch-recipe/1`, `based_on` = the PD4 artifact or the current image - pin it):

| field | value |
| --- | --- |
| segment | CPU 0xB2CE2 / file **0x72CE2** |
| window | 4 B: `1b 60 ff de` (`str r3,[r3]; udf #0xff`) |
| patched | **`fb e7`** (`b.n 0xB2CDC`) then the two dead bytes |
| target | 0xB2CDC = `movw r0,#0x8b2d; b.n 0xB2C7E` = the function's existing "log + return error" arm |
| effect | an empty-list unlink returns the same failure value the caller already handles (0x8B2D -> `+0xCCC`, re-arm); no exception, no state not already produced by the failure contract |
| risk | the trap arm is unreachable unless the list invariant breaks; normal boots are byte-identical in behaviour. KAT the patch and diff the image (2 bytes) before firing |
| built artifacts | stock base `FIRMWARE.PD12A.bin` sha256 `ea054ef61e2ce23b1713afbbf856fa77369d7e552aeb77b4a88e4ccaf6d1b66e`; PD4 base `FIRMWARE.PD12A_PD4.bin` sha256 `d5da62b49dac19fedf93a93cebd568ac2e54ef138cc9ae6ba5dfa9fbbac7b5ea`; both verified by the builder, 2-byte diff census = the segment ([evidence/pd12a-build.txt](evidence/pd12a-build.txt)) |

PD12-A alone does not deliver frames - it stops the firmware from faulting so the counters
and the log ring can name the remaining gate (and lets the RX thread survive). Fire it *after*
P-F1 has confirmed the T6-A 0xB2CE2 family; if the record names another T6-A trap, retarget
the same recipe to that trap (all use the same store-to-0 + udf shape).

### 3.2 PD12-B - the conditional guard (family B)

If the record names a T6-B deref, the guard is a 4-byte `bl` retarget at that site to a cave
stub that calls the same helper and substitutes a safe zeroed `rxinfo`-shaped buffer when the
return is 0. Do not build it blind: the cave must be a verified zero gap outside the boot
memsets and the exception staging area (the PD4 gap at 0x108197..0x108413 is now occupied by
the PD4 stub; use the lane's `--cave` census before writing). This is the PD8 lesson: no
in-place redirect without the failure contract.

### 3.3 The host-side VAP identity (still open, now separable)

The A1 readback shows the VAP identity never reached the SMAC (`ctx494 = 0`, band0 MAC words
= the sentinel/test pattern). That may still gate delivery, but it is **not** the turn-4
fault: the panic chain (TABLES T8) is independent of the VAP MAC. Order of work: (1) apply
W-PD12C or PD12-C so the firmware stops dying on the channel-expiry slot; (2) re-fire with
P-F1..P-F5 and read whether the frames deliver; (3) if delivery still fails, land the
`set_mac_addr` / context-create fix (vapmac + createland lanes) and read the log ring.

## 4. What this lane refutes / corrects

* **The mask decode.** `0x04000010` is a data abort (+marker), not an undef. The "bit4 =
  undef" shorthand is inverted in `wifi-rx-post-class` README/TABLES, `wifi-f1-rx-dispatch`
  REPORT §2.1 and the task brief (TABLES T7). The decode is not cosmetic: it changes the PC
  formula from "+2 best effort" to "w15 is exact".
* **The "undef" narrative.** There is no bare-`udf` execution needed to explain the mask: a
  deliberate store-to-0 trap produces 0x10 with no 0x02 precisely because the handler never
  resumes the faulting instruction. The `udf #0xff` in the trap stubs is unreachable after a
  successful data abort.
* **The crash-dump rec0.** It is the boot-log arena copy (CA 0x1BD000), not the faulting
  call chain as `wifi-f1-rxdispatch` P26 says; the call chain comes from w14 and the SVC SP.
* **The "PD4 marker".** Both marker writers are stock image code; the PD4 patch contains
  neither (TABLES T3).
* **The B1 reading** (`+0xCCE` producer alloc starvation as the F1 root cause): superseded on
  the A1 line, where `+0xCC0 = +0xCC1 = 48` (the producer and descriptor stages run). The
  fault is downstream of the intake.
* **This lane's own turn-1 ranking.** The pre-registered top candidate (the 0xB2CE2 list
  trap, "family A") was **not** the fault: the record's w15 = 0xC19D8 puts it in the
  deliberate-panic family, dispatched from the channel-expiry one-shot slot (TABLES T8).
  PD12-A is held; the corrected fix is W-PD12C / PD12-C (TABLES T9).

## 5. Deliverables and regenerate

| file | what |
| --- | --- |
| [README.md](README.md) | lane summary, status, contents |
| [REPORT.md](REPORT.md) | this report (Q1/Q2/Q3, corrections, fix) |
| [TABLES.md](TABLES.md) | T1 record, T2 mask, T3 marker, T4 handler contract, T5 crash dump, T6 candidates, T7 corrections |
| [PROBES.md](PROBES.md) | the read-only pack P-F0..P-F8 + decision matrix |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended one-boot procedure + patch recipes |
| [PD12C-SLOTZERO.recipe.json](PD12C-SLOTZERO.recipe.json) / [PD12C-PD4-SLOTZERO.recipe.json](PD12C-PD4-SLOTZERO.recipe.json) | the 4-byte PD12-C one-shot-slot recipes (stock / PD4 base) |
| [PD12A-LISTTRAP.recipe.json](PD12A-LISTTRAP.recipe.json) / [PD12A-PD4-LISTTRAP.recipe.json](PD12A-PD4-LISTTRAP.recipe.json) | PD12-A, **HELD** (list-trap conversion; not the turn-4 site) |
| [tools/wifi_rx_fault_re.py](tools/wifi_rx_fault_re.py) | the asserted decode, probe generator, frame decoder |
| [evidence/](evidence/) | selftest/decode/tables/probes/panic + the turn-4 record decode + the build transcripts |

```
.provision-venv/bin/python tools/wifi_rx_fault_re.py --selftest   # 177/177
.provision-venv/bin/python tools/wifi_rx_fault_re.py --decode
.provision-venv/bin/python tools/wifi_rx_fault_re.py --tables
.provision-venv/bin/python tools/wifi_rx_fault_re.py --probes
.provision-venv/bin/python tools/wifi_rx_fault_re.py --panic
.provision-venv/bin/python tools/wifi_rx_fault_re.py --decode-frame <mask> <w0> .. <w16>
```

The tool opens the pinned image in place (never copies it) and prints addresses, mnemonics
and values only - never vendor bytes.
