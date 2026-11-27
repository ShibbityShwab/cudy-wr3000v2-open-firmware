# REPORT - the forward/dest table and the per-dest nibble: structure, writer, boot value, fix

**Lane:** wifi-rx-dest-nibble. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20...c3ef311b`; **CA = file offset + 0x40000**). Companions:
[README.md](README.md), [TABLES.md](TABLES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/](tools/), [evidence/](evidence/). Tool: --selftest **69/69 PASS**; every
CA/field/value below is asserted there. Bench facts are cited from
`build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (mem-entries 2026-11-28
01:00).

---

## 0. Verdict (one paragraph)

The P22 "chip-manager forward/dest table" **is the 19-slot module-context table**
(`ctx(k) = 0x119758 + k*0xB40`, stride 0xB40 - the bench note's 0xACC0 is a misread;
0x11A298-0x119758 = 0xB40). The CRX builder resolves `u8[rxinfo+6]` through 0xBC524 to a
module context and copies `u8[ctx+2]&0xF` into the g1 id13's `hdr[1]>>4`, which
`hcc_msg_tx` uses as the destination-record index: **nibble 0 = dest record 0 = the only
wired destination = "HCC TX Thread" → ETE → D2H = the host/CPU delivery path**; every
other nibble resolves to a zeroed dest record and the post returns 0x8B2D silently (log
0x4B3, free node, **no counter** - exactly the C6 no-counter drop the RX pass observed).
The table and the nibbles are written **only by the firmware's own boot/create code**:
the boot init chain 0x49204 fills the table and zeroes the bodies, and the **only**
`ctx+2` writer in the whole image is the create helper 0xFE6DC with `ctx[2] = G[2] =
byte[0x170E2A] = 0` - so the nibble is **0 by construction** on every boot and every
ladder that uses the standard key-0x64 create, and there is no H2D message that can
program a non-zero nibble (the rxdisp2 "H2D forward-config message" does not exist on
this image). The vendor's own stock boot confirms nibble 0 everywhere (stock census:
"bid byte always 0x01"). The bench's 7/7/4/7 is therefore **not a boot default and not
producible by any located writer**; the two honest explanations and the discriminating
one-pass probe are in Q3/Q4.

---

## Q1. The dest table's exact structure and the nibble values

**Structure.** Two base literals, one object (TABLES T1):

```
chip-manager view (0x170E08):  entries = +0x650 (CA 0x171458, 19 x u32)
                               base    = +0x6FC (CA 0x171504, u16)
arena view        (0x170E28):  entries = +0x630 (same CA 0x171458)
                               base    = +0x6DC (same CA 0x171504)
dest(idx) = u16[base] + u32[entries + 4*idx],  idx <= 0x12          (0xBC524)
```

`0xBC524` (the builder's "fwd/dest resolver", asserted at 0xBC54A-0xBC558 with the
literal 0x170E08 at 0xBC564) is the **same resolver** as the module-context lookup
`0xFE578` (base 0x170E28, `+(0x18C+idx)*4` and `+0x6DC`; asserted 0xFE59C-0xFE5B4). The
chip-manager object is BSS, so the table exists only at runtime; its content is the boot
task's fill: `dest(k) = 0x119758 + k*0xB40`, k = 0..18, base = 0, pool end 0x126D18
(0x49204 chain, TABLES T2). Each "dest" is a **0xB40-byte module context**, and the
builder's per-dest byte reads (0xBA15C-0xBA172, asserted) are the vendor header
convention verbatim:

```
hdr[1] bits7:4 = u8[ctx+2] & 0xF   (the "nibble", bfi r3,r2,#4,#4)
hdr[2]         = u8[ctx+1]
hdr[3]         = u8[ctx+0]         (the module id)
```

**Nibble meaning.** `hcc_msg_tx` copies `hdr[1]>>4` to `hdr[9]` (0x102782, asserted)
and indexes the per-destination record array `0x171B6C + 0x448 + 0x18*nibble`
(0x10279A-0x1027AA, asserted). Only destination 0 is wired: the hcc map 0x103FB8
declares **dest start 0, dest count 1** (asserted), the per-dest init body 0x47DF8 runs
for dest 0 only, and dest records 1..15 stay zeroed BSS. So:

* **nibble 0 = the host/CPU delivery path.** Dest record 0 (CA 0x171FB4) → group 1
  (g1→q0, group table asserted) → queue q0 → customer0 **"HCC TX Thread"** (entry
  0xC515F, asserted) → ETE deposit → D2H notify id 6. This is the same transport that
  delivers the working g1 id3 config replies, so it is demonstrably alive on the bench.
* **nibble 1..15 = silent drop.** 0x102744 sees the zeroed dest record (map NULL) and
  returns 0; 0x102760 returns **0x8B2D** (asserted 0x102744-0x1027B8); the builder logs
  line 0x4B3, frees the node and moves **no counter**. This is precisely the C6
  no-counter gate the 2026-11-28 pass attributes to the drop.
* The values 4/7 have **no live meaning on this image** - they are destination indices
  of HCC instances that exist only in multi-dest firmware builds (the image itself
  declares exactly one). They are also invalid for the byte's other two uses: the
  refcount key 0x943CC(ctx[2], id) at 0x44AE4 and the per-link record index
  0xB1D90(ctx[2], rec) at 0x44B4C, and critically **0xA4FC8(ctx[2], band) at 0x44B6E
  requires ctx[2] == 0** (else log 0x361, NULL chip, the VAP bind at 0x44BBC stores
  NULL). ctx[2] is therefore a per-module **unit/destination byte that must be 0 on
  this board for every one of its three readers**.

**Corrections to the rxdisp2 reading.** (a) The stride is 0xB40, not 0xACC0. (b) The
table is not a "forward/dest" table the host configures - it is the boot-static
module-context table, and the "dest nibble" is a field of the *module context* the
frame's forward index selects. (c) There is no "dest nibble 0 must be programmed"
configuration step: 0 is what the create path writes unconditionally (Q2).

---

## Q2. Who writes the table and the nibbles

**The boot task writes the table, once, in its post-send init chain** (0x49204, reached
from 0x4831C; all asserted):

```
0x49210  memset(0x170E28, 0x700, 0)          ; arena zero (includes the table region)
0x4923A  u16[0x170E28+0x6DC] = 0             ; base = 0  (= CA 0x171504)
0x49242  loop k = 0..18:
           r0 = 0x119758 + k*0xB40           ; literal 0x119758 @0x49330 (asserted)
           str r0, [r8, #4]!                 ; table[0x171458 + 4k] = r0 (r8 = 0x171454)
           memset(r0, 0xB40, 0)              ; the module-ctx body is ZEROED
0x49290  [0x170E28+0x6FC] = 0x126D18         ; pool end
```

The census proves this is the **only** writer: a whole-image 2-byte-step scan finds
exactly 47 code sites that load any ctx/table/chip literal (0x119758, 0x170E08,
0x170E28, 0x15CA08, ...; the exact list is asserted), and of those only the 0x49204
chain stores into the table/arena range (asserted store set:
`[r4,#0x624]/[r4,#0x620]/[r4,#0x62C]/[r4,#0x6DC]/[r4,#0x6FC]/[r4,#0x6F4]/[r4,#0x6F0]/
[r4,#0x6F8]` plus the post-indexed slot fill).

**The nibble byte is written only by the create helper, and only with 0** (0xFE6BC,
reached from the H2D g0 id1 key-0x64 worker 0x449E4 at 0x44AAC, and from the boot's own
module-18 create at 0x48862 - the helper's only two callers):

```
0xFE6DA  ldrb r3, [r1, #2]    ; r1 = the descriptor = G = 0x170E28 (passed by BOTH callers)
0xFE6DC  strb r3, [r0, #2]    ; ctx[2] = G[2]      <-- the ONLY [rx,#2] byte store in the helper
0xFE6DE  ldrb r3, [r1, #1]
0xFE6E0  strb r3, [r0, #1]    ; ctx[1] = G[1] = 0
0xFE6E4  strb r3, [r0, #3]    ; ctx[3] = 0
0xFE6E8  strb r2, [r0]        ; ctx[0] = id (data[4])
```

G[2] = byte[0x170E2A] is itself 0 on every boot: the boot per-record body memsets G
(0x620 B, 0x485C8-0x485D0), writes `G[2] = record idx` (0x485DC, idx = 0), `G[3] = 0`
and `G[1] = 0` (0x485E2/0x485E4), then `G[0] = 0x12` (0x487FA); the 0x49210 memset
zeroes it again. Nothing else in the image writes byte 0x170E2A.

**Is it per-port or static?** The *table* is boot-static (fixed linear fill; no host
writer). The *nibble* is a per-module byte the create path programs - but the value it
programs is the constant G[2] = 0, and **no other message or code path can set it**:
a byte-store census over all 217 key-table-A workers, all 88 table-B workers, all 40+19
g0/g2 handlers, plus a register-taint walk from every 0xFE578/0x961AE call site, finds
no other `strb [ctx,#2]`; specifically the nine AP-plan workers (key 0x64 create/VAP-add
0x449E4, key 0x65 VAP start 0x46394, key 0xF7 desc_table 0x45A30, key 0x1F7
dfs_mode 0xB5B9C, key 0x124 ap_chan 0x841B8, key 0x127 ap_cfg 0x84DA4, key 0x7E7
dfs_set 0xB58FC, key 0x242 band start 0x4C524) contain no ctx+2 write - the only
`strb [rx,#2]` among them is the dfs_mode worker's own D2H message-header builder
at 0xB6062, proven by its 0x102822 alloc (0xB6030) / 0x102760 post (0xB606E)
context (all asserted). The vendor .ko has no direct write either: the module
holds no firmware-window constant for the ctx region (the only 0x6B8000-class dword sits
inside `.rel.ARM.exidx` - a relocation record, not code), and its own header builder
mirrors the *host-side* ctx struct
(`hdr[1] = (ctx[2]&0xf)<<4 | 1` at wifi.ko 0x600cc), which the stock capture shows
leaving dst nibble 0 on every record ("bid byte always 0x01", wifi-stock-h2d-census
T3). **Conclusion: the vendor's boot leaves the nibble 0 everywhere; per-port
programming of a non-zero nibble is not a thing this firmware supports.**

---

## Q3. Why 7/7/4/7 - boot defaults, or programmed?

**The boot default is 0, with three independent proofs:**

1. the 0x49242 loop zeroes every 0xB40 body (the table fill and the zero run in the
   same iteration, so a filled table implies zeroed bodies);
2. the only ctx[2] writer is 0xFE6DC with value G[2] = 0 (Q2);
3. the vendor's own stock boot shows dst nibble 0 on all 142 captured g0 id1 records and
   every other family ("bid byte always 0x01") - the vendor never runs with 4 or 7.

A direct readback exists too: the calibration-boot ctx4 pack reads `u32 @0x7D4458 = 4`
(wifi-bench-tooling PHASES C2), i.e. ctx4 head = {id=4, 0, 0, 0} - byte2 nibble **0**,
exactly as derived, on a boot whose ladder used the same key-0x64 create.

So the bench's 7/7/4/7 is neither a boot default nor the vendor's value. The census
found no firmware writer that can produce it, and no host writer exists (our driver
posts H2D frames only; the dp_setup device-RAM writes are PKTRAM datapath tables, not
module contexts). The two honest explanations:

* **(A) probe-side arithmetic (preferred).** The P22 harness computed
  `u8[dest_i+2]&0xF` with `dest_i` not converted to the region-5 window of the ctx body
  (e.g. the entry value used as a BAR0 offset, or a doubled 0x6B8000). The same harness
  read P20b/P21 exactly, so its window arithmetic is right *for those addresses*; the
  ctx reads are a different conversion (0x7D1758-family vs 0x829458-family). Every
  candidate misread I could simulate against the stock image fails to reproduce 7/7/4/7
  exactly, so the misread, if any, is in the harness's own arithmetic - the FIRE-RECIPE
  settles it by reading the same bytes twice (u32 first-word AND u8 nibble).
* **(B) an unlocated writer.** If the u32 reads confirm non-zero byte2, the writer is
  neither a key-table worker nor a g0/g2 handler (censused) - the remaining candidates
  are a block-copy into the ctx head from a data table (the memcpy tail at 0xBBFFC is
  the only generic `strb [rx,#2]` found) or a path that only runs under the
  boot-time RX exception this boot recorded (mask 0x04000010 at the boot check). The
  FIRE-RECIPE's step-3 re-read after every ladder stage names the step if (B) is real.

**What the vendor's boot leaves in the host dest entry (the module the RX frames
resolve through): 0.** And with nibble 0 the g1 id13 routes to the host. Therefore if
the box really reads 7/7/4/7, the silent drop the RX pass saw is consistent - and if it
reads 0, the drop must be re-attributed to the builder's other no-counter gates (the
class-nibble {1,2} gate 0xB9864 or the G7 NULL-dest case), which is the fallback branch
of the FIRE-RECIPE.

---

## Q4. The fix

**Firmware/protocol side - no new write is needed; the sequence that yields nibble 0 is
the one the bench already runs:**

1. boot (0x49204 fills the table, zeroes the bodies, base 0);
2. the g0 id1 key-0x64 create/VAP-add (worker 0x449E4 → helper 0xFE6BC) for every module
   the AP ladder uses - this **is** the "write the host dest nibble 0" step: ctx[2] is
   set to 0 unconditionally, and it is the only writer;
3. nothing else: no forward-config H2D message exists, and none is required.

The bench's ladder (C2 ctx-create t1 → txq_sync72 → user_add → vap_add 0x64 →
desc_table/dfs/ap_chan/ap_ssid/ap_cfg → band_start 0x242 → ap_vap_start 0x65) is
already the correct sequence; if the nibble reads non-zero, the module was created
through a path that is not key-0x64 (or the read is wrong), not through a missing
configuration message.

**Host-side driver gate candidate.** Add a read-only gate to the provider module's
post-AP-plan pack: read `u32 @BAR0 0x7D1758 + k*0xB40` for the ladder's modules (and
the 19 nibble bytes `0x7D175A + k*0xB40`), dmesg them
(`cfg80211: dest-nibble gate: ctx%d head=0x%08x nibble=%d`), and
**fail-closed the RX verdict** (`BLOCKED-DEST-NIBBLE`) if any created module's
byte2 low nibble != 0. This converts the current silent firmware drop into a
host-visible, named gate, and it proves the nibble state in the same pass that judges
RX delivery.

**FIRE-RECIPE**: [FIRE-RECIPE.md](FIRE-RECIPE.md) - one attended read-only pass:
pre-ladder full ctx reads → post-C2 ctx4 head (expect {4,0,0,0}) → post-AP-plan all-19
nibble reads (PASS-1 = all 0) → auth stimulus (PASS-2 = host frames > 0 with page
golden / mask 0). If the u32 and the u8 disagree at the same address, the P22 nibble
arithmetic is the bug and the builder's remaining no-counter gates (class nibble
0xB9864) become the next decode target.

---

## 5. What would falsify this report

* A bench read of a created module's first word u32 showing a non-zero byte2 → an
  unlocated writer exists (hypothesis B); the step-by-step re-read then names it.
* A g1 id13 delivered while the nibble bytes read non-zero → the dest resolution model
  is wrong (re-derive hcc_msg_tx's hdr[9] consumption).
* A host H2D message found that stores to 0x170E08+0x650 or to a module ctx+2 → the
  census missed a writer (the census is machine-asserted, so this would mean a
  non-literal-addressed writer - the first place to look is a block copy).

## 6. Safety

Read-only loads only; no writes anywhere; never write CA 0x400392F0; never read the RC
misc window 0x10160000..0x1016FFFF; no retries on a failed width; one coherent boot per
tuple; P0/ready-pair before the nibble pass. This lane touched no device.

---

# CORRECTIONS (2026-11-28 live destnib pass) - the flat-ctx model is WRONG; the drop is real

Added after the live N0-N2 reads appended to
`build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt`. Tool: --selftest now
**96/96 PASS** (the 27 new `corr` rows assert everything below).

## C1. The address window: the ctx pool needs +0x60000 (the lane's 0x7D1758-family is code)

The lane's host conversion `phys = 0x40000000 + 0x6B8000 + CA` is right, but **the table
entries are firmware-window addresses, not CAs**. The firmware's data window
`[0x110000, 0x170000)` maps to CA with **+0x60000** (the "pool window"), while
`[0x170000, 0x1D0000)` is identity. Live pins:

* table CA 0x171458 reads at phys 0x40829458 = 0x40000000 + 0x6B8000 + 0x171458 (identity ✓);
* the entries' targets 0x119758 + k*0xB40 read live at phys **0x40831758 + k*0xB40** = CA
  0x179758 + k*0xB40 = fw + 0x60000 ✓;
* pool end fw 0x126D18 → CA 0x186D18 = 0x179758 + 19*0xB40 ✓.

So `ctx(k)` is at **CA 0x179758 + k*0xB40, phys 0x40831758 + k*0xB40, BAR0
0x831758 + k*0xB40**. The lane's 0x7D1758-family (= 0x6B8000 + the raw fw literal) reads
**ARM code**: verified image bytes at CA 0x119758+k*0xB40+2 are 0x60/0xD3/0x14/0x4F -
nibbles 0/3/4/F, **not** 7/7/4/7. The original bench P22 read (7/7/4/7) was therefore at
the **correct** addresses all along; the lane "corrected" it into the wrong window.

## C2. The struct model: the pool bodies are list heads, not {id,ctx[1],ctx[2],ctx[3]} records

Live (box-state N0-N2, asserted as cited data):

```
ctx0 head (CA 0x179758) = 0x00179B90 -> node @0x179B90 = {0x0017A658, +4: 0x00179758}
ctx1 head (CA 0x17A298) = 0x0017328C -> node @0x17328C = {0x001795A8, +4: 0x0017A298}
ctx2 head (CA 0x17ADD8) = 0x0014CFB8 -> node @0x14CFB8 = {0x00000000, +4: 0x00000000}
ctx3 head (CA 0x17B918) = 0x0017B8EC -> node @0x17B8EC = {0x0017B914, +4: 0x0017ADFC}
```

Each body's first word is a **"next" pointer of a linked record list** whose cells are
8-byte {next, prev} nodes - the same idiom the create helper builds at 0xFE756-0xFE766
(16 self-linked {n,n} cells at +0xFC..+0x17C, asserted). ctx0/ctx1 nodes carry the head
address in their +4 word (back-pointer = the head). ctx2's node is a zeroed BSS cell
(both conversions - 0x14CFB8 identity and 0x1ACFB8 fold - land beyond the image). ctx3's
node threads between body3-4 (0x17B914) and body2+0x24 (0x17ADFC); the exact head
placement for ctx3 is noted, not fully resolved. The writer of these cells is **not
located in this lane's census** (which covered byte-stores to ctx+2 and the table range
only) - it is a new hunt target; the live values are recorded as data.

The builder's `u8[ctx+2]` (0xBA15C, asserted with the intervening instructions - there is
**no** load of `[r0]` between the 0xBA134 gate and the read) is therefore **byte2 of the
head word** = bits 16..23 of the "next" pointer = 0x17/0x17/0x14/0x17 → **nibbles
7/7/4/7**. It is not a programmed byte field at all.

## C3. Two arenas: the create helper writes the 0x1ADB80-arena record, NOT the pool body

0xFE558(0) returns the **address constant 0x1ADB80** (literal at 0xFE574, asserted), so
0xFE578's loads are `u32[0x1ADB80+0x630+4*idx]` + `u16[0x1ADB80+0x6DC]` =
**u32[0x1AE1B0+4*idx] + u16[0x1AE25C]** - a **second table**, not the 0x171458/0x171504
table the lane claimed was "THE SAME TABLE". The create path (worker 0x449E4 →
0x961AE = tail-call to 0xFE578 → 0xFE6BC, all asserted) writes {id,G1,G2,0} into THAT
arena's record. This is exactly why the pool body4 reads **0x00000000 post-C2** - the
lane's N1 expectation 0x00000004 was derived from the wrong object identity, and the
"0xFE6DC is the only ctx+2 writer" census constrains the *arena records*, not the pool
bodies. The boot's own module-18 create (0x4882C-0x48862) also goes through 0x961AE, so
**no code in the image writes {id,0,0,0} into the chipmgr pool bodies at all**.

## C4. The verdict: the builder reads 7/7/4/7 - THE DROP IS REAL

Chain (all asserted): 0xBA0FC `idx = u8[rxinfo+6]` → 0xBC524 = `u16[0x171504] +
u32[0x171458+4*idx]` (live 0 + 0x119758-class; the resolver returns the entry itself, no
deref) → 0xBA15C `u8[res+2]&0xF` → `hdr[1]>>4` → `hcc_msg_tx` dest record →
unwired record → 0x102760 = **0x8B2D** → log 0x4B3, free, **no counter** (0xBA180-0xBA196,
asserted). For idx 0-3 the nibble byte is 0x17/0x17/0x14/0x17 → **7/7/4/7** - exactly the
no-counter drop the 2026-11-28 pass recorded (+0xCC1 3→15 = descriptors started, all other
counters 0, zero g1 id13, mask 0).

The "nibble 0 host path OK" hypothesis is **falsified**: byte2 = 0 holds only for zeroed
bodies (ctx4 = 0x00000000 on this boot), and any frame resolving through a zeroed body
would have been *delivered* - zero deliveries were observed, so the frames resolved
through the non-zero bodies (or died at an earlier no-counter gate). Either way the
lane's central claim "nibble 0 by construction, 7/7/4/7 must be a probe error" is
disproven by the live words at the true addresses.

**Honest residuals.** (1) `u8[rxinfo+6]` is not read live by this lane; the zero-delivery
observation implies no frame hit a zeroed body, but the earlier no-counter gates
(0x914CC/class-nibble 0xB9864) cannot be excluded by counters alone. (2) The pool-body
word0 writer is unlocated (the census scope did not cover it). (3) The vendor-stock
"bid byte always 0x01" fact is about the *host* .ko's hdr[1] builder (wifi.ko 0x600cc),
not the firmware pool bodies - it does not constrain the bodies' byte2 on a stock boot.
