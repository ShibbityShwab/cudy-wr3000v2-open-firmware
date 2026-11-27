# REPORT - the key-0x64 create's missing landing: the gate, the heads, the host-side fix

**Lane:** wifi-rx-create-landing. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20...c3ef311b`; **CA = file offset + 0x40000**). Companions:
[README.md](README.md), [TABLES.md](TABLES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/](tools/), [evidence/](evidence/). Tool: --selftest **39/39 PASS**; every
CA/field/value below is asserted there. Bench facts are cited from
`build/evidence-bench-gates/2026-11-28-rxidx-pass/box-state.txt` (mem-entries 2026-11-28
02:30) and `build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (01:00).

---

## 0. Verdict (one paragraph)

The key-0x64 create never writes its `{id, G1, G2=0, 0}` head because the worker's
**G argument is zero**: 0x449E4 loads `r5 = u32[0x169E90]` (0x44A98, the create-descriptor
cell's word0) and passes it to 0xFE6BC, whose argument gate `cbz r1` (0xFE6C6) refuses with
log 0x2FD / return 0x64 before the head-write block 0xFE6DA-0xFE6F8 - so body4 stays
0x00000000, exactly the bench. The cell is written by exactly ONE instruction in the whole
image, the boot-create task's `str r5,[r7],#8` at 0x486A8, and that task fails before
reaching it: its arena-ring pop `FE5C0(0x171448)` (0x48554) returns 0 because the create
task runs **before** the arena-init task that pushes the ring item (FE5EA at 0x4922E) - a
boot-order defect, not a host bug, and it fires on vendor boots too (the vendor never
noticed because zeroed bodies also yield nibble 0; live body18 = 0 on our boot is the
proof the boot create never landed either). The rxidx suspects are exonerated: the
free-check 0x44A08-0x44A10 passes (body4[1] = 0) and the resolver is fine (table filled).
The heads holding list pointers (Q2) are written by **no CPU instruction** - the extended
census (H1-H4) closes the rxidx F1-F3 census; the list-idiom init 0xFE756-0xFE766 is
excluded (it never touches word0 and its cells sit at +0xFC..+0x17C, not the live
offsets) - leaving the MAC RX hardware's pool-region writes as the writer, discriminated
by the FIRE-RECIPE's stepwise re-read. The fix (Q3) is a **firmware-state precondition via
host window writes**: `u32 @ BAR0 0x821E90 = 0x00017028` (open the G gate) and
`u32 @ BAR0 0x831758+k*0xB40 = 0x0000000k` for k = 0..4 (the record heads), before the
C2; the corrected N1 expectation is **body4 = 0x00000004**; PASS = body4 = {4,0,0,0} +
the 19 nibble bytes all 0 + host frames > 0 with page golden/mask 0.

---

## Q1. The full write path and the gate that fails

**The path** (all asserted B1-C7/D1-D4): dispatcher 0x43D58 -> key-0x64 worker 0x449E4 ->
helper 0xFE6BC -> body write.

1. **Dispatcher 0x43D58** (B1-B5): resolves `ctx = FE578(0, hdr[3])`; for the C2 frame
   hdr[3] = 4 -> entry4 = boot fill `0x119758+4*0xB40` = 0x11C458, base 0 -> non-zero ->
   passes. Key lookup: `u16[hdr+0x14]` = 0x0064 against table A 0x10C23C -> entry 1 ->
   worker 0x449E4 -> `blx` with (ctx, u8[hdr+0x16], data = hdr+0x18).
2. **Gate A** (0x449F2, C1): `FE578(0, data[1]=4)` = 0x11C458 -> non-zero -> **passes**.
3. **The free-check** (0x44A08-0x44A10, C2): `0x9438C(body4[1])`; 0x9438C returns
   &create_desc = 0x169E90 when its arg is 0, else 0. Live body4 = 0x00000000 -> body4[1]
   = 0 -> r8 = 0x169E90 -> **passes** (the rxidx lane's first suspect is exonerated).
4. **Gate C** (0x44A28, C3): `0xBC726(data[4]=4)` = the per-id refcount
   (u8[0x170E08+id+0x6E8]++, saturating) -> 4 <= 0x12 -> returns 0 -> **passes**.
5. **Gate D** (0x44A4E, C4): `FE578(0, data[4]=4)` -> same body4 -> **passes**.
6. **The G load** (0x44A98, C5): `ldr.w r5, [r8]` = `u32[0x169E90]` = **0** ->
   `FE6BC(body4, r1=0, 4, data)`.
7. **THE GATE** (0xFE6C6, D1): FE6BC's `cbz r1` -> log 0x2FD ("107a0096"), return 0x64.
   The head-write block 0xFE6DA-0xFE6F8 (D2) **never executes**.
8. The worker's refusal tail (C6): log 0x1F9, `0x943CC(body[2], id)`, return 0x64; the
   dispatcher logs 0xA3F and returns 0x64 (B5) - the message is still consumed by the
   mailbox layer, matching the bench's "C2 pair ran (consumed), body4 = 0".

**Why u32[0x169E90] is 0** (E1-E4/F1-F7): the cell is BSS (beyond the image). The boot
init (0x49266-0x49296) memsets the object (0x24 B) and fills ONLY +0x14/+0x18/+0x20; a
full census of every code site that materializes 0x169E80..0x169ED0 (E3) finds **no store
to word0 or +4** - the only word0 writer in the image is the boot-create task's
`str r5, [r7], #8` at 0x486A8 (E2, r7 = the 0x9438C return, r5 = `FDDD8(0)` =
`0x943AC(0)` = 0x170E28, F4). That task dies before 0x486A8: its ring pop
`FE5C0(0x171448)` at 0x48554 (F1-F3) returns 0 on an empty ring, and the ONLY pusher of
the ring item 1 is the arena-init task's `FE5EA(0x170E28+0x620, 1)` at 0x4922E (F5) -
which runs AFTER the create task in the boot chain (F6: the create task 0x48480-0x48F66
sits before the arena-init 0x491C0-0x49300 and its error tail jumps into the init's tail
at 0x484B4). Bench corroboration (F7/G1): live body18 = 0 (the boot create never reached
its own FE6BC call at 0x48862; the destnib N9c read) while the table IS filled (the
arena-init completed) - the create-before-init order is the boot's real behavior, on
every boot, vendor included.

## Q2. Who writes the ctx heads' list pointers

**No CPU instruction can** - the census is now closed on all the paths the rxidx F1-F3
could not see:

* H1 (F1/F2 re-run): the literal 0x119758 materializes at exactly one code site (the boot
  fill 0x4922A); no literal inside [0x119758+0x30, 0x126D18) exists anywhere.
* H2: no **physical** pool address (0x40831758..0x4083ED18) is materialized anywhere - so
  no firmware code programs the MAC with the pool via a literal.
* H3 (F3 re-run): no `str`/`strd` at [rec]/[rec+4] through any resolver return
  (0xBC524/0xFE578/0x961AE/0xBC5D6).
* H4 (NEW): no store through a register **loaded from the table region** (0x630..0x6D0 of
  the arena/chip objects) reaches [rec]/[rec+4] - the direct-table-read path F3 could not
  cover. The only arena-object self-stores are the chip-manager init's own fields.
* H5: the list-idiom init 0xFE756-0xFE766 (16 self-linked 8-byte cells) writes ONLY
  body+0xFC..+0x17C and the heads at +0x17C/+0x180 - **never word0**, and the live heads
  (body0+0x438 / body0+0x450-class offsets) lie outside that range (G1 asserts it). The
  "list init" candidate is excluded.
* H6: the 0xFDA0C init at +0x400 writes a 0xDEAD4EAD-marked block, never word0.

**The candidates left standing:** the MAC RX hardware's pool-region writes, or a host
window write. The bench constrains it: the heads were already non-zero **pre-ladder** on
the 2026-11-28 pass (N0c reads), and the audited ladder's host side posts mailbox messages
only (no pool-region window writes) - while the heads moved +0x18 (3 cells) between the
01:00 and 02:30 boots, i.e. the values track per-boot RX-side activity. That points at
**the MAC RX hardware** writing its completion/list state into the pool region it was
handed (the pool is the per-module RX arena; the values are 8-byte {next, prev}-shaped
records with prev = the head). The FIRE-RECIPE's stepwise re-read (pre-ladder / post-C2 /
post-AP-plan / post-stimulus) names the exact trigger; if the re-read instead shows the
values appear only after a specific ladder step, the host-window candidate is re-opened.
The honest grade: [I] between the two, [V] that no CPU instruction can do it.

## Q3. The fix, the corrected N1, the fire

**The fix is a firmware-state precondition, applied by host window writes - no payload
change, no ordering change, never a firmware patch.** (The payload is already correct:
data = {3,4,0,0,4,0,...}, G3; no re-ordering can make the boot-create's empty-ring pop
succeed, and the ladder's create comes after that failure by construction.)

1. **Open the G gate:** write `u32 @ BAR0 0x821E90 (phys 0x40821E90) = 0x00017028` - the
   G arena. G[2] = byte[0x170E2A] = 0 by the arena-init memset (D4), so a landed create
   writes body[2] = 0 = the host dest nibble, and body[1]/body[8] = 0 too. The C2 then
   lands **body4 = {4,0,0,0}** (head write precedes the +0x190 alloc, D3, so even an alloc
   failure cannot undo the head). This makes the N1 discriminator pass and is the health
   proof that the gate model is right. Bonus consistency: the landed FE6BC also allocates
   body4[0x190] (0xFE7D4-0xFE7E4), which is exactly the pointer the key-0xD8 txq_sync72
   worker dereferences (`ldr.w r3,[r0,#0x190]` at 0x8103C) - so the fix also de-faults
   the txq sync that follows the C2 in the ladder.
2. **Fix the record heads the builder actually reads:** write
   `u32 @ BAR0 0x831758+k*0xB40 = 0x0000000k` for k = 0..4 - {k,0,0,0} heads, byte2 = 0,
   byte0 = a sane module id. This is required because the live frames resolve through
   bodies 0-3 (their heads hold the MAC-written pointers -> nibbles 7/7/4/7 -> the
   0x8B2D silent drop), not through body4; the writes must land AFTER the heads-writer's
   trigger (the stepwise re-read names it; it fired pre-ladder on both passes, so
   pre-C2 writes stick).
3. **Fail-closed gate (belt-and-braces):** after the AP plan, the provider reads the 19
   nibble bytes `u8 @ BAR0 0x83175A+k*0xB40`; any non-zero -> refuse
   `BLOCKED-DEST-NIBBLE` (the writer re-fired; re-apply and re-check).

**Corrected N1 expectation:** `u32 @ BAR0 0x834458 = 0x00000004` post-C2 (the old
expectation "0x00000000 = the create missed" is what the fix removes).

**PASS =** body4 = {4,0,0,0} AND the 19 nibble bytes all 0 AND host frames > 0 with page
golden / mask 0. See [FIRE-RECIPE.md](FIRE-RECIPE.md) for the full attended pass.

---

## 5. Corrections to the prior lanes

* **rxidx "the free-check 0x44A08-0x44A10 is the first suspect" - refuted as the failing
  gate:** it PASSES on the bench (body4[1] = 0 live); the failing gate is FE6BC's
  `cbz r1` (0xFE6C6), one call deeper, fed by the create-desc cell the rxidx lane did not
  model (its T2 says "head written by boot memset -> create helper" - true, but the helper
  is only reachable through the G gate the boot never opens).
* **rxidx "the boot creates module 18 on every boot" (C5/T2) - refuted by the live N9c = 0**
  and by the code: the boot-create task's own ring pop fails before its FE6BC call. body18
  = 0 is the expected state on every boot, not a bench anomaly.
* **rxidx "the pool is the per-module RX arena handed to the MAC" - kept and strengthened**
  (H2 shows no CPU-side MAC programming with pool addresses, so the hand-off is not via a
  literal; the heads are consistent with MAC RX state).
* **destnib C3 ("two arenas") - stays refuted** (rxidx A6/A7 re-asserted here as C7: the
  create target IS the builder's body).

## 6. What would falsify this report

* Bench read of `u32 @ BAR0 0x821E90` != 0 while body4 = 0 post-C2 -> the G gate is not
  the refusal (re-derive the worker's r8 at 0x44A98; the D1/D2 read is decisive).
* Bench read of the arena ring (BAR0 0x829448) with count != 1 and create_desc[0] = 0 ->
  the boot-order story is wrong (another consumer drained the ring; re-derive FE5C0's
  caller sequence).
* The stepwise N5 re-read shows a body head changing right after one specific ladder step
  -> the writer is triggered by that message (host-window candidate re-opens), and the
  pre-C2 writes must move after it.

## 7. Safety

Read-only loads plus the two named window writes (the precondition); no writes anywhere
else; never write CA 0x400392F0; never read the RC misc window 0x10160000..0x1016FFFF; no
retries on a failed width; one coherent boot per tuple; P0/ready-pair before the pack.
This lane touched no device.
