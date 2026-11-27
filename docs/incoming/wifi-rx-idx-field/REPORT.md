# REPORT - the RX descriptor's index byte `u8[rxinfo+6]`: structure, writers, resolution, fix

**Lane:** wifi-rx-idx-field. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20...c3ef311b`; **CA = file offset + 0x40000**). Companions:
[README.md](README.md), [TABLES.md](TABLES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/](tools/), [evidence/](evidence/). Tool: --selftest **38/38 PASS**; every
CA/field/value below is asserted there. Bench facts are cited from
`build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (mem-entries 2026-11-28
01:00) and the destnib lane's corrected N0c-N10c reads.

---

## 0. Verdict (one paragraph)

`u8[rxinfo+6]` is the **destination module index (0..0x12)** - the chip-manager module
whose context record supplies the g1-id13's `hdr[1]>>4` dest nibble. The rxinfo is the
48-byte RX-info block carried as the payload of every received-frame wrapper node
(`0x40CBA(node) = 0x409EA(node)+0xC`); the CRX builder normalizes it from the frame's
MAC RX descriptor fields (0xB98F8-0xB9A56) and that normalization **zeroes byte +6**, so
the operative writers are the builder's own routing steps: the mgmt path stores
`info[6] = u8[0x961AE(0x12)] = 0x12` (the chip-manager record's id byte, 0xB9BD6) and
the 0x12 fan-out stores each module's id (0xB9F8C); the producer's original value is
discarded. The per-frame loop reads it **raw** - 0xBA0FC is a plain `ldrb r0,[r0,#6]`
with no mask/shift, and 0xBC524 only bounds-checks idx <= 0x12 - then resolves
`u16[0x171504] + u32[0x171458+4*idx]` and copies `u8[res+2]&0xF` into the dest nibble.
**0x171458 is ONE table shared by both resolvers** (0x170E08+0x650 == 0x170E28+0x630;
0xFE578 indexes the 0x943AC(0) = 0x170E28 object, and 0x1ADB80 is only a non-zero
sentinel - the destnib C3 "second arena" correction is refuted). Each entry points at a
0xB40 pool body; the create helper 0xFE6BC writes the record head {id, G[1], **G[2]=0**,
0} there, so a **created** module resolves nibble 0 = the host delivery path. The bench's
bodies hold list pointers instead (byte2 = 0x17/0x17/0x14/0x17 -> 7/7/4/7) and the
C2-created body4 reads 0x00000000 - the create never landed - so the frames resolve
pointer bytes into the dest nibble and die in the 0x8B2D silent no-counter drop, exactly
the 2026-11-28 pass. The census (F1/F2/F3, machine-asserted) proves **no firmware CPU
instruction writes full words into the pool-body heads** outside the create helper - the
list pointers must come from a non-CPU writer (MAC RX hardware into the pool region or a
host window write); the FIRE-RECIPE discriminates in one read-only pass and names the
fix: land the create in the body the builder resolves (or stop the pointer writer), then
the idx byte itself needs no correction.

---

## Q1. What is the rxinfo structure - where the descriptor lives, who writes +6, its meaning

**The descriptor's home.** Each received frame travels as a wrapper node whose HCC
header (12 B) and RX-info block sit in the node's **pool-slot record**: `rxinfo =
0x40CBA(node) = 0x409EA(node) + 0xC` (0x40CBA is exactly `bl 0x409ea; adds r0,#0xc`;
0x409EA tail-calls 0x408F8, which resolves the slot base from the node's
{class, flavor, slot} bytes 5..7: poolbase = pool_table(flavor) +
stride*(slot_idx - count), tables 0x1048C48/0x1042DE8/0x103B048/0x102ABA8, strides
0x44/0x25C/0x324/0x684 - asserted D1). The per-frame MAC RX descriptor fields the
normalization consumes sit at `0x40CCE(node)-0x20..-0x1` = poolbase+0x1C..+0x3B, i.e.
**inside the same block's upper half** (info[0x10..0x2F]) - the producer fills that
half from the MAC/DMAC RX descriptor and the builder re-packs the whole block.

**Who writes +6.** Three layers, in delivery order:

1. *The producer* (SMAC RX completion -> frame-chain builder): fills the node's original
   info block - but its info[6] value is **irrelevant**: the builder's normalization
   `memset(sp+0x30, 0x30, 0)` (0xB98EA-0xB98F4) zeroes byte +6 and the memcpy at
   0xB9A4C-0xB9A56 overwrites the node's block before any reader (asserted D2-D4).
2. *The builder's routing pass* 0x101D56(info, node) at 0xB9A80 (dst-MAC-based routing,
   the 0xBC9F0/0xBC930 chipmgr helpers): the exact info[6] store inside it is [I] - not
   isolated in this lane's budget; the discriminating live probe (FIRE-RECIPE P-idx-D)
   settles it.
3. *The builder's mgmt path* (the operative, asserted writers):
   - 0xB9BD6: `info[6] = u8[0x961AE(0x12)]` = the chip-manager record's byte 0 = **0x12**
     (module 18; the boot itself creates it via 0x4882C-0x48862, asserted C5/D7);
   - 0xB9F8C: in the 0x12 fan-out (0xB9F0E-0xB9F96), every per-module copy and the last
     module's original node get `info[6] = u8[ctx_record]` = that module's id byte
     (asserted D8).

**Intended meaning.** A **dest/module index** (0..0x12), not a class id or a band/port
field: it selects the module context through 0xBC524, whose +2 byte (written 0 by the
create) is the hcc destination nibble. 0x12 (the chip manager) means "fan out to all
modules in u8[chip+k]"; any other value routes straight to that module. It is NOT masked
or shifted anywhere (T4/E1); the `<= 0x12` bound lives inside 0xBC524.

## Q2. Why the pointer slots - is the byte transformed, and vendor-stock vs our boot

**Raw, untransformed.** 0xBA0FC is `ldrb r0,[r0,#6]` immediately followed by
`bl 0xbc524` (the intervening 0xBA0FE-0xBA106 compute only the length fields; asserted
E1). No ubfx/and on the idx. 0xBC524 returns `entry + base` **without dereferencing**
(0xBC54A-0xBC558), and the builder reads `u8[res+2]` **directly** (0xBA15C) - so for
idx 0..3 the nibble byte is byte2 of whatever the pool bodies 0..3 hold. On the bench
boot those are list-pointer heads (0x179B90/0x17328C/0x14CFB8/0x17B8EC) -> byte2 nibbles
**7/7/4/7** -> hcc dest records 7/7/4/7 unwired -> 0x102760 = 0x8B2D -> log 0x4B3,
free, no counter (asserted E4/G2) - the exact C6 no-counter drop of the 2026-11-28 pass
(+0xCC1 moved 3->15, +0xCCE/0xCC5 static, zero g1 id13).

**Why 0..3.** The chip object's module list `u8[chip+k]` (chip = 0x15CA08 +
0x1B68*u8[band+1], asserted F6) enumerates the band's modules; the first four are the
modules whose bodies the boot left un-created, hence pointer-holding. The idx the
per-frame loop sees is therefore 0..3 **on this boot** - it is a property of the chip
list and of which records were actually created, not of the byte format.

**Vendor-stock vs our boot.** The boot task itself creates module 18 ({0x12,0,0,0}) on
EVERY boot, stock included (asserted C5). On a stock boot the vendor hostapd creates the
VAP modules through the same key-0x64 worker (0x449E4 -> 0x961AE -> 0xFE6BC), writing
{id, 0, 0, 0} into the pool bodies - byte2 = 0 - so the same code path resolves nibble 0
and the host .ko receives the frames (the stock census' "bid byte always 0x01" is the
host-side mirror of exactly this nibble-0 invariant). On OUR boot the C2 create did NOT
land: live body4 = 0x00000000 post-C2 (the create worker's free-check
`u8[body[data[1]]+1] == 0` via 0x9438C at 0x44A08-0x44A10, or a dispatch miss, refused
it), and bodies 0-3 hold pointers. The nibble-0 requirement is therefore **satisfied by
the create path itself - the bench's ladder is not producing it**.

## Q3. Who writes the pool bodies' word0 pointers

**No firmware CPU instruction does - the census is machine-asserted** (T5/F1/F2/F3):

* literal census: the pool base 0x119758 is materialized at exactly ONE code site
  (0x4922A, the boot chain); no code materializes any address inside
  [0x119758+0x30, 0x126D18);
* resolver-store census: through every call site of 0xBC524 / 0xFE578 / 0x961AE /
  0xBC5D6, no full-word store at [rec+0] or [rec+4] exists within the tracked window
  (only byte stores into the record head, i.e. the create family);
* the create helper 0xFE6BC is the only full-word writer in the head region, and it
  writes +8 (G[4]), not +0 (asserted F4); its list idiom writes cells at
  +0xFC..+0x17C, never word0 (asserted C3).

The live pointers (0x179B90/0x17328C/0x14CFB8/0x17B8EC, 8-byte {next, prev} cells whose
prev points back at the head) must therefore come from **outside the CPU path**: the
leading candidates are (a) the MAC RX hardware DMA'ing RX-completion/descriptor state
into the pool region (the pool is the per-module RX arena handed to the MAC), and (b) a
host-side window write. The pool bodies were zeroed at boot (0x49242's memset), so the
values were written after boot on that pass - the FIRE-RECIPE's stepwise re-read
(pre-ladder / post-C2 / post-AP-plan / post-stimulus) names the trigger. Note the 0x75FC2
`strd r3,r3,[r0]` store the destnib hunt would have flagged writes a *different*
12-byte-record table via 0x75C58, not the pool (checked and excluded).

## Q4. The fix direction, the probe pack, the fire

**Fix direction - no firmware change, and no idx-byte change; the lever is the record
content the idx resolves to.** The builder is correct end to end: a created module
record has byte2 = 0 -> nibble 0 -> host delivery. The bench's two failures are (1) the
C2 create never landed in the pool body the builder resolves (body4 = 0 live; the
create's own slot-check `u8[body[data[1]]+1] == 0` at 0x44A08-0x44A10 is the gate to
verify) and (2) bodies 0-3 carry list pointers from a non-CPU writer. So:

1. **Primary fix:** make the ladder's ctx-create land: verify the key-0x64 worker ran
   (probe N1: the created module's body word0 must read {id, 0, 0, 0}); if the
   free-check refused, the host's create slot/order is the bug (the EDCA/R5 fires'
   "interface pre-C2, C2 type 1" lessons already constrain it). With created records,
   the same frames resolve nibble 0.
2. **Secondary (if the pointers persist on created bodies):** hunt the non-CPU writer
   with the stepwise re-read; the host-side mitigation is a **fail-closed gate** in the
   provider module that reads the 19 nibble bytes (BAR0 0x83175A + k*0xB40) after the
   AP plan and refuses the RX verdict (`BLOCKED-DEST-NIBBLE`) if any byte2 nibble != 0.
3. **Explicitly NOT needed:** no H2D "forward-config" message exists; no mask/shift fix
   on the idx byte (it is raw by design); no dest-table re-programming (0 is the boot
   value and 0xBC524 already reads it).

**Probe pack (read-only, emitted by the tool, FIRE-RECIPE has the full pass):**
P-idx-D is the lane's missing datum - the live `u8[rxinfo+6]` of the frames actually
processed: node = first item of the q1 list (CA 0x171C94 -> node), rxinfo = 0x409EA(node)
+ 0xC, **idx = u8[node+0x12]** (phys 0x4082xxxx for the 0x17xxxx nodes) - read it right
after the auth burst, together with the 19 body heads (BAR0 0x831758+k*0xB40) and the
P24 counter ladder. PASS = live idx resolves (via 0xBC524: u16@0x829504 +
u32@0x829458+4*idx) to a body whose byte2&0xF = **0**, AND host frames > 0 with page
golden / mask 0.
**FIRE-RECIPE:** [FIRE-RECIPE.md](FIRE-RECIPE.md) - one attended read-only pass: boot ->
N0c heads (expect the four pointers) -> ladder with C2 -> N1 post-C2 body4 (expect
{4,0,0,0} = the create LANDED - the current 0x00000000 is the bug) -> post-AP-plan 19
nibbles -> auth stimulus -> P-idx-D live rxinfo[6] + P24 pre/post + host D2H catalogue.
PASS-1 = the create landed (N1 {4,0,0,0}); PASS-2 = live idx -> nibble-0 slot; PASS-3 =
host frames > 0, page golden / mask 0.

---

## 5. Corrections to the prior lanes

* **destnib C3 is refuted** (its "two arenas" model): 0xFE578's entry read uses the
  0x943AC(0) = 0x170E28 object, and 0x170E28+0x630 == 0x170E08+0x650 == **0x171458** -
  ONE table, filled by the boot chain, read by both the create path and the builder.
  0x1ADB80 is a non-zero sentinel only (0xFE558). The create helper therefore writes its
  {id, G1, G2=0, 0} head **into the pool body the builder reads** - the destnib lane's
  original "the table is the same object" claim was right and its C3 self-correction was
  wrong.
* **destnib C2's "nibble 0 only on zeroed bodies"** is refined: nibble 0 is produced by
  *created* records ({id,0,0,0}), not by zeroed ones; a zeroed body would also yield 0
  but is the create-missed state.
* **destnib C4's "7/7/4/7 -> drop"** is confirmed at instruction level (E3/E4/G2) and its
  honest residual "the idx byte was not read live" is answered by the P-idx-D probe.
* **The pool-body word0 writer** remains non-CPU per the extended census (F1/F2/F3) - the
  residual is now narrowed: MAC-hardware or host-window, named by the stepwise re-read.

## 6. What would falsify this report

* A bench read of a created module's body word0 != {id, 0, 0, 0} with the create logged
  OK -> the create helper's record is not the builder's record (re-derive 0xFE578's
  runtime table; the [U] branch of the FIRE-RECIPE).
* The live idx (P-idx-D) reads 0x90/0x8C/0xB8/0xEC-class values (> 0x12) -> the frames
  die at G7 (log 0x49F) instead of the nibble drop; the counter ladder can't tell the
  two apart, so the P-idx-D read is decisive.
* A body head that changes between two reads with no stimulus and no ladder step -> a
  hardware DMA writer is confirmed (the stepwise re-read names the source).

## 7. Safety

Read-only loads only; no writes anywhere; never write CA 0x400392F0; never read the RC
misc window 0x10160000..0x1016FFFF; no retries on a failed width; one coherent boot per
tuple; P0/ready-pair before the nibble pass. This lane touched no device.
