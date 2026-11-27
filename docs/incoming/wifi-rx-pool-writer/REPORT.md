# REPORT - who wrote the RX pool-body list heads: the non-CPU candidate census, the verdict, the discriminator

**Lane:** wifi-rx-pool-writer. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20...c3ef311b`; **CA = file offset + 0x40000**) and the pinned vendor
modules (`hi5622v100_plat.ko` 371,708 B sha256 `27c69791...bba27`,
`hi5622v100_wifi.ko` 3,581,748 B sha256 `22fa789a...c7d2`). Companions:
[README.md](README.md), [TABLES.md](TABLES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/](tools/), [evidence/](evidence/). Tool: --selftest **32/32 PASS**; every
CA/field/value below is asserted there. Bench facts are cited from
`build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` and
`.../2026-11-28-rxidx-pass/box-state.txt` (mem-entries 2026-11-28 01:00 / 02:30) and
the destnib lane's C1-C4 corrections.

---

## 0. Verdict (one paragraph)

The pool-body list heads are **not written by any non-CPU writer**. Machine-asserted:
no image dword anywhere equals any live pointer value (A1), the only in-pool literals
in code are the boot fill 0x4922A and the body0+0x2C reference 0x109920 (A2), the
static {device-register → RAM-value} pair census has exactly 51 entries and **none
targets the pool** [0x119758, 0x126D18) (C1/C2/C3), the ETE/DR engine's RAM targets are
PKTRAM 0x0106xxxx + host DRAM + its 0x4003Axxx register window (D1-D3), the SMAC is
registers + a firmware-filled 0x114F18 block + a bit-armed completion ring in the
band-object region (E1-E4), and **neither vendor module holds any pool-body address or
live pointer value in any file-backed section** (G1-G4) - the vendor's RX rings live in
host DRAM and H2D flows through the host-DRAM SR ring, so no vendor code builds these
nodes in host RAM and DMAs them. The live cells are the firmware's own list idiom
(0xFDA0C / 0xFE756-0xFE766, F2/F3), threaded through the firmware's own runtime data
region - beside the group table (fw 0x10CFB8), inside the boot-built grp0 dispatch
table (fw 0x1195A8, B3), and inside pool bodies at non-cell offsets (H2) - with a
per-boot head drift (0x179B90 → 0x179BA8, H3) that is an allocator/ordering artifact.
The writer is therefore **CPU code writing through computed addresses** - the class the
rxidx census (literal-only + 30-insn windows after resolver calls, TABLES T7) cannot
exclude - with the Wi-Fi chip's ROM/second core (ete-engine's S0/S1 gap) as the only
non-CPU residual candidate. The FIRE-RECIPE's S0-S6 read-only pass names the agent and
the stage with a live datum.

---

## Q1. The non-CPU writer census: every candidate, its address range, its trigger

The pool region: **fw [0x119758, 0x126D18) = CA [0x179758, 0x186D18) = phys
[0x40831758, 0x408E6D18) = BAR0 [0x831758, 0x846D18)** - 19 x 0xB40 module-context
bodies, zeroed by the boot chain 0x49242 and whose table (0x171458) the boot chain
fills (H4, rxidx B1-B3). Every engine that can touch device RAM:

### C1. The MAC RX DMA / RX-descriptor hardware (MAC window 0x4010xxxx-0x4011xxxx)
**Range:** the MAC/SMAC glue registers (0x4010xxxx/0x4011xxxx) plus whatever RAM the
firmware programs into them. **The census:** every static {device-register, RAM-value}
pair in the image is enumerated (C1: exactly 51) and **none of the 51 RAM values lies
in the pool** (C2); the near-pool targets are all *below* the pool base -
0x117E94/0x117ED8 (0x4000604C/0x40100110), 0x117C00 (0x40101250/0x40105030-family),
0x1180E0 (0x40161180), 0x116104/0x116154 (0x40000560/0x40000280), 0x114EDC
(0x400005B4), 0x115216 (0x4010A0C8) (C3) - i.e. the boot-built dispatch/desc tables
that end at 0x119690 (TABLES T1). No code materializes any in-pool address for a MAC
register (A2). **Trigger:** RX traffic / PPDU completions. **Verdict:** excluded by
address range - the MAC has no programmed way to write the pool; its completions feed
the SMAC path (E3/E4), whose ring lives in the band object.

### C2. The ETE / DR ring engine (window 0x4003A000-0x4003AFFF)
**Range:** the DR/SR channel registers (0x4003A400/0x450/0x4A0, 0x4003A590/0x5E0/
0x630/0x680, D2), the hardware-authored send words 0x4003AC00+/0x4003AC18+ and fills
(+0x3C), the engine blocks +0x540/+0x720, the doors +0x7C0/+0x7D0; its data targets are
the **PKTRAM staging areas 0x01060440/0x01060330/0x01060220/0x01060110** (image-static
in the DR records at 0x10F2B8/0x10F60C/0x10F960/0x10FCB4, D1) and the **host-DRAM
rings** (SR group A / DR group B bases are host-DRAM dev VAs, ete-init lane [V]). None
of these windows overlaps the pool (D3). **Trigger:** status bits 16-19 of 0x4003A874
+ the sending trigger 0xC625A - a path the ete-engine lane proved dead on our boot
(no image/host write can author the status/send words). **Verdict:** excluded.

### C3. The SMAC register block (0x40042000 band0 / 0x40062000 band1)
**Range:** the SMAC register blocks (+0xE4 ack, +0xE8 status, read/written by the
producer 0xB53A4 as registers, E4); the **RAM attach block fw 0x114F18..0x115100** -
which the smac-start lane proved is **firmware-filled data** (61 x 4 u16 from the
0x1B2A87/0x1B2AAC tables, attach stores at 0xD2BC8/0xD2CA0, E1), not SMAC-written; and
the **completion ring at band_obj+0x348 = CA 0x174F38** - a bit-armed ring (stride@+6,
depth@+8, base@+0xC, armed bit 0x2000000, E3) dequeued by the producer. The ring's
**enqueuer** is the one open sub-question (SMAC hardware or another firmware body) -
but the ring is in the **band-object region (0x174BF0+)**, not the pool (E2/H5).
**Trigger:** PPDU completions. **Verdict:** excluded for the pool heads; the enqueuer
is observable in S4.

### C4. The host inbound viewport write side (vendor driver + our driver)
**Range:** BAR0-windowed device addresses + host DRAM. **Vendor modules:** neither
holds **any** pool-body address in any file-backed section (fw/CA/BAR0/phys forms,
G1), nor any live pointer value (G2); the only BAR0/phys pool-window constants are the
round window base **0x840000** (G3), and the fw/CA-window .data/.rodata constants are
the round firmware-RAM bases 0x120000/0x180000, never a body address (G4). The vendor's
RX data path is `hmac_rx_complete_ring_proc`-style processing of **host-DRAM ring
events** (the SR/DR rings), and its device-RAM writes are the ETE mirror fields, the
0xF7 desc-table upload (whose blob the firmware copies into the *desc* pool at fw
0x117B48/0x117AD4 - not the module pool), and doorbells. **Our driver:** H2D frames
through the host-DRAM SR ring ("SR node word1 (len<<16)|0x6d2b", h2d-send lane) +
dp_setup PKTRAM datapath tables + doorbells (destnib lane [V*]). **Trigger:** host
posts. **Verdict:** excluded statically - no host code holds an address that reaches
the pool bodies; the S5 two-window readback guards the probe side live.

### C5. The Wi-Fi chip's ROM / second core (the S0/S1 first-stage)
**Range:** unconstrained - the ROM runs per-boot before/alongside the image and no
image census can see its writes (ete-engine: entry A spins on 0x1BF008 == 2, the ROM
partner handshake; the ETE global/config area that no image or host code writes).
**Trigger:** boot. **Verdict:** the only non-CPU candidate left standing - but a
first-stage that builds {next,prev} cells with CA pointers into *module-context*
bodies it would have to know from the image's static data is implausible, and the S0
boot-stage sample + S6 chain walk can confirm or refute it live.

### C6. (The honest hole) the firmware CPU via computed addresses
The bodies are module contexts with many **runtime pointer fields** (+0x4B8 read by the
deliver function 0x914CC, I2; +0x4B0 per-link; +0x187/+0x3E9 per the create/deliver
paths) reached through table-loaded pointers - invisible to a literal census. The rxidx
F3 store census covers only **30 instructions after bl to {0xBC524, 0xFE578, 0x961AE,
0xBC5D6}** (I1) and its F1/F2 are literal-only (TABLES T7) - so a store to body+0
through a body pointer fetched from the table, or from the chip objects (0x15CA08
family), or inside a registered callback ([G+0x33C]/[G+0x340] with G = 0x1747C4, F5),
is not covered. **Verdict:** the best-fitting writer class - the live cells are the
firmware's own list style (F2/F3), sit in the firmware's own runtime structures (B3),
and drift per boot like an allocator (H3).

---

## Q2. Which candidate explains the live values - and the vendor cross-check

**The live datum (cited [V\*]):** heads word0 = 0x179BA8 / 0x17328C / 0x14CFB8 /
0x17B8EC (nibbles 7/7/4/7, H1); the destnib C2 node dumps show 8-byte cells
{next, prev}: node@0x179B90 = {0x17A658, **0x179758**} and node@0x17328C = {0x1795A8,
**0x17A298**} - prev = the head for the first node of each chain (H2) - the classic
sentinel-list idiom the firmware itself builds (0xFDA0C: `[r0]=0` then self-linked
cells; 0xFE756-0xFE766: 16 self-linked cells per created body, F2/F3). The node
addresses are all firmware-runtime-RAM addresses, not engine buffers:
**0x10CFB8** sits 0x44 past the in-image group table CA 0x10CF74 (B1), **0x1195A8**
falls inside the boot-built grp0 dispatch table [0x119438, 0x119690) (B3), and the
ctx3 chain threads through ctx2's own body (0x17ADFC = ctx2+0x24, 0x17B8EC = ctx2+0xB14,
0x17B914 = ctx2+0xB3C, H2). No DMA engine fabricates CA-form {next,prev} back-pointers;
every engine that could write RAM has a programmed range that stops short of the pool
(Q1/C1-C3), and the per-boot head drift (0x179B90 → 0x179BA8 = body0+0x438 → +0x450,
H3) is an allocation-order artifact, not a register-programmed value.

**The vendor cross-check:** no vendor code builds these nodes in host RAM and DMAs
them - it holds no address that reaches the pool bodies (G1/G2), its RX rings are
host-DRAM ring events, and its H2D path is the host-DRAM SR ring. **The answer is
therefore a negative for every non-CPU candidate**: the writer is CPU code through
computed addresses (image task/callback code, or the ROM second core); the rxidx
"no firmware CPU instruction writes the heads" claim is true only inside its census
scope (TABLES T7), which this lane proves incomplete by construction (I1/I2/F5).

**Why the bench's heads look like "lists" at all:** the bodies were never created on
the bench (body4 = 0 post-C2, H1), so word0/word4 retain whatever the boot/attach
phases left - and the bodies' own queue/deliver plumbing (the 0x914CC deliver path, the
per-group dispatch tables directly below the pool) is exactly the machinery that
threads nodes through these addresses.

---

## Q3. The discriminator probe pack and the fire (summary; FIRE-RECIPE has the full pass)

**The pack (all read-only):**

| stage | reads | discriminates |
| --- | --- | --- |
| S0 pre-ladder | the 19 heads word0 **and word4** @ BAR0 0x831758+k\*0xB40 + 0x4 | boot-time writer (image task vs ROM) vs ladder-driven writer |
| S1 post-C2 | body4 head @ BAR0 0x834458 | the create landing (expected 0, known) |
| S2 post-AP-plan | all 19 heads + nibble bytes | whether the AP ladder rewrites heads |
| S3 post-stimulus | the same, delta after the auth burst | RX-triggered writer; correlate with S4 |
| S4 engine pointers | SMAC ring object @ BAR0 0x4082EF38 (depth/stride/base + entry armed bits); ETE send words 0x3F2C00-0x3F2C0C + fills 0x3F25CC-class + doors 0x3F27C0/0x3F27D0; MAC masks 0x4C0214 (0x40108214) / 0x4C4220 (0x4010C220); SMAC ack/status 0x3FA0E4/0x3FA0E8 | which engine (if any) advanced with the heads |
| S5 two-window | head u32 @ BAR0 0x831758 **and** @ 0x7D1758 | kills the probe-arithmetic artifact (destnib C1 trap) |
| S6 chain walk | head.next → node {next,prev} for bodies 0-3 | sentinel-list idiom (CPU writer) vs engine garbage |

**PASS = the writer identified with a live datum:** (a) S0 shows pointer-idiom heads
with word4 back-links on a fresh boot with **zero** host stimulus, different per boot
→ boot-time CPU/ROM writer, with S1/S2 naming the ladder step; (b) S3 heads move
**only when** the S4 SMAC ring advances while ETE send words/fills stay static → the
SMAC-path CPU producer/consumer wrote them (hardware could not write prev back-links);
(c) S6 shows proper {next,prev} sentinel chains → CPU list code confirmed (hardware
writes no back-pointers).

**FIRE-RECIPE:** [FIRE-RECIPE.md](FIRE-RECIPE.md) - one attended read-only pass with
the S0-S6 ladder, the decision table, and the abort rules.

---

## 5. Corrections to the prior lanes

* **rxidx F1/F2/F3's "no CPU instruction writes full words into the pool-body heads"
  is census-scoped, not exhaustive** (TABLES T7): literal-only materialization +
  stores within 30 instructions after four resolver call sites. Stores through
  table-loaded body pointers, chip-object paths, and registered callbacks
  ([G+0x33C]/[G+0x340], F5) are outside the scope - and the bodies demonstrably carry
  runtime pointer fields reached that way (+0x4B8, I2). The rxidx conclusion "the list
  pointers must come from a non-CPU writer" is therefore **not established**; this
  lane's Q1 census closes the question in the other direction (no non-CPU writer has
  the range).
* **destnib C2's "list head" reading is the right one** (H1/H2), but its "writer is
  not located" residual is now a candidate-ranked question, not an open hunt: the
  idiom, the node locations, and the per-boot drift all point at CPU list code.
* **ete-engine's ROM S0/S1 gap** is hereby promoted to "the only non-CPU residual" -
  with the S0/S6 live probes able to refute even that.

## 6. What would falsify this report

* A bench read where a head changes while the S4 engine pointers are static AND the
  node chain has no back-links → a hardware writer outside the census (re-derive the
  MAC RX buffer programming at runtime; the MAC-mask/link-init paths).
* A vendor host write (dmesg/MMIO trace) that lands in BAR0 0x831758+ → a host window
  path this lane's module scan cannot see (it scans constants, not runtime-computed
  window writes); the S5 readback + the host-side viewport trace settle it.
* An S0 read showing the heads ALREADY pointer-idiom on a boot that never ran any
  ladder step, with values that repeat exactly across boots → a static first-stage
  (ROM) writer - the C5 branch.

## 7. Safety

Read-only loads only; no writes anywhere; never write CA 0x400392F0; never read the RC
misc window 0x10160000..0x1016FFFF; no retries on a failed width; one coherent boot per
tuple; P0/ready-pair before the pass. This lane touched no device.
