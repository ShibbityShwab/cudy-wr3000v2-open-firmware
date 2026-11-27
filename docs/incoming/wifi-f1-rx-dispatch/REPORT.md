# REPORT - the firmware-internal F1 RX break: the intake alloc gate, the undef fault, the C6/C8 verdict

**Lane:** wifi-f1-rx-dispatch (the F1 RX-dispatch lane). **HOST-ONLY static decode** of the pinned
rootfs-2.4.15/lib/firmware/hi_wifi/FIRMWARE.bin (928,920 B, sha256 7fc87e20...c3ef311b;
**CA = file offset + 0x40000**). Companions: [README.md](README.md), [TABLES.md](TABLES.md),
[PROBES.md](PROBES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md), [tools/](tools/),
[evidence/](evidence/). Tool: `--selftest` **62/62 PASS** + `--ledger` **8/8**; every
CA/field/value quoted below is asserted there (the [V\*] bench values are cross-checked
against `box-state.txt` / `mem-entries.md`).

**Prior context (cited, not redone):** the SMAC RX-complete producer is the unique
group-2/id-3 builder 0xB53A4 registered for band0 IRQ 49 (task-221); the consumer chain
0x10CC18[id3] -> 0xBBC9C -> 0xBA1C8 -> 0xB9780 builds the host-bound g1/id13
(task-220/221/226); 0x102760 is a per-destination queue enqueue, q1 = local dispatch
(task-226); "HCC RX Thread" 0x102552 = the H2D service (task-216); the builder gate
matrix G1-G10 (task-164); the bench F1 datums (mem-entries 2026-11-27 21:00/21:30/23:45).

---

## 0. Verdict

1. **The F1 is inside the firmware RX intake (C8), and it is now TWO named sub-breaks,
   neither of them the CRX builder (C6) and neither the SMAC hardware [V + V\*]:**
   * **B1 - the producer's message-alloc gate.** The bench measured `band+0xCC0 = 10`
     (producer entries) and `band+0xCCE = 10` (see the correction in sec. 3: **+0xCCE
     counts message-ALLOC failures**, not post failures). 10 entries, 10 alloc failures,
     zero posts. The g2/id3 RX-complete message therefore **never entered the dispatch
     queue**, so `+0xCC1 = 0` (no descriptor ever started), the builder 0xB9780 never
     ran, no g1/id13 was ever built, and the host got nothing. This alone reproduces the
     whole F1 (frames = 0, sticky MAC status bit10) with **no fault involved**.
   * **B2 - the live-auth undef fault.** On the live auth stimulus the firmware takes an
     exception staged as **mask 0x04000010**: bit 4 = **undef** (undefined instruction;
     classified in sec. 2) and bit 26 = a **software marker** in the mask's upper
     halfword (written by 0x404FE or the panic-with-mask stub 0xC19E2; sec. 2). The
     fault fires **before** the producer's entry counter (the 21:00 fire shows +0xCC0
     static on the stimulus), i.e. in the event dispatch / ISR entry - not in the body's
     counters and not in the builder.
2. **C6 is exonerated, and so are its gates.** The builder's only counters are all 0 on
   the bench (`+0xCC5` cap drops, `+0xCCC` forward-prep fails, `+0xCCD` report-alloc
   fails), its init-time gate P21 (`chip+0x1A00 = 0x174BF0`) is non-zero, and `+0xCC1`
   proves the builder was never entered. The class nibble {1,2} gate (0xB9864), the
   forward/dest resolution (0xBC524) and the len cap (0xBA110) are **not** the missing
   field - they never got a frame to look at.
3. **C8's missing state is named.** The frame's content is irrelevant until the intake
   passes two things: (a) the **class-6 HCC message pool's bucket-0 supply** (free count
   / free-list head at 0x117C28+0x40/+0x4C - P27), and (b) the **INTC handler slot** for
   whatever event id the auth burst raises (0x17D430+4*id - P28). One read-only pass
   (P25-P29) reads the staged exception frame, the PKTRAM crash dump, the pool and the
   slot table and names the exact fault PC and the exact missing word.
4. **FIX candidates (ranked, all firmware-side; no host H2D message reaches any of
   this - consistent with the stock-capture negative [V\*]):** (1) the class-6 pool
   fill/init state (P27 decides); (2) the missing IRQ registration for the RX event id
   (P28 + P25 decide). The host-side lever is the *read-only* evidence pass, not another
   message.

---

## 1. The full firmware RX descriptor chain (Q1) [V + V\*]

    radio -> MAC/DMAC receives the PPDU
      writes the frame into the host-programmed RX buffers (host DRAM rings, vendor-correct
        per the rx-format/layout lanes) and/or the PKTRAM banks;
      writes a PPDU-completion entry into the firmware completion ring at band+0x348
        (ring fields: u16 stride @+6, u16 index @+8 (low 15 bits), ptr base @+0xC;
         an entry word >= 0x2000000 marks "empty" - 0xB084C skip test);
      raises the INTC event (pending word 0x4016010C).
    IRQ: vector 0x40064 -> event dispatcher 0xC2EFC
      id = [0x4016010C] & 0x3FF (bound 0x5F); handler = [0x17D430 + 4*id]
      (table base 0x17D398+0x98); cpsie i; blx handler; ack = write pending back to
      0x40160110.  An UNREGISTERED slot here -> blx into garbage -> the undef (B2).
    wrapper 0xB54C8 (band0): loads the band object from RAM 0x180814+8 -> body 0xB53A4.
    producer body 0xB53A4 (band0 IRQ 49):
      gate: bit 2 of [ [band+0x2A0] + 0xE8 ] SET -> return (no counter);
      +0xCC0++ (entry counter, 0xB53BE-0xB53C4);
      0xBFD4C (ring-side service, band+0x370 ring / +0x5AC lock / +0x5A0 list);
      0xB084C(band+0x348, &out, 3)  dequeue completion entry (0xD1A6C/0xBC200/0xD1B40);
      0xB0C88(entry)  frame-chain pointer; 0x02xxxxxx PKTRAM CA -> 0x01xxxxxx;
      0xB2BD8(band+0x66C, node-8)  unlink the PPDU descriptor from the alloced list;
      ack [ [band+0x2A0] + 0xE4 ] = 4;
      0x102822(size 0x14, class 6)  <-- B1: the alloc gate (fail -> log 0x257,
        +0xCCE++, log 0x2C1, re-arm 0xB52F0(band, band+0x320, node), return);
      fill hdr: group 2 (bfi @0xB5468), id 3 (@0xB5470), dest nibble = u8[band]
        (@0xB5476), hdr[0x14] = band, hdr[0xC] = frame chain;
      post 0x102760 @0xB5492 (post-fail: log 0x275, free, re-arm - NO counter).
    dispatch: 0x102760 -> q1 (0x171C54) -> customer1 0x171E84 ("HCC RX Thread" 0x102552)
      -> 0xFD7E8 -> g2 table 0x10CC18 id3 -> 0xBBC9C -> 0xBA1C8 per frame:
      +0xCC1++ (descriptor started), 0xB2C5C forward prep (fail -> +0xCCC), g2/id2 report
      alloc (fail -> +0xCCD), then the CRX builder 0xB9780:
      G1 [chip+0x1A00]; class nibble {1,2}; G7 dest 0xBC524; G8 len+0x3C <= 0x680
      (+0xCC5 on drop) -> g1/id13 -> 0x102760 -> q0 -> "HCC TX Thread" ->
      ETE 0xC192A -> d2h_notify 0xC6170 -> host.

### 1.1 Descriptor pools / banks (Q1: where the MAC writes frames)

| bank | CA / phys | who writes | decode |
| --- | --- | --- | --- |
| PKTRAM banks | 0x01000000+ (BAR0 0x1D8000+(CA-0x01000000)) | MAC/DMAC DMA; firmware init 0x40380-0x403A6 (memset 0x010030B0=0, 0x01001108+0x1FA4=0, first 6 B of 0x01000000=0xFF via 0xC1E0C) | the descriptor bank area; frame chains live here (0xB0C88 normalizes 0x02xxxxxx -> 0x01xxxxxx) |
| PPDU descriptor pool | head 0x01019F80 / tail 0x010186A8, count 0x10 [V\*] | firmware boot init 0xC016C/0xBF128 (0x1A0-B descriptors); re-arm 0xB52F0 links 0x198-B nodes into band+0x66C from the +0x320 pool | the descriptors the MAC consumes per PPDU |
| completion ring | band0+0x348 (CA 0x175338) | MAC writes completion entries; 0xB084C dequeues (+6 stride, +8 idx, +0xC base) | the producer's input |
| host RX rings | host DRAM (device-authored 36-B headers) | MAC/DMAC writes frames; host completion ring separate | vendor-correct on our host [V\*] |
| class-6 msg pool | 0x117C28 (boot obj +0x28) | firmware pool fill (sec. 4); 0x102822/0xBEE68 alloc | the intake's message supply (B1) |

---

## 2. The exception machinery and the mask 0x04000010 (Q2) [V]

### 2.1 The bitmap

| bit | vector | stub | veneer | thunk (r1) |
| ---: | --- | --- | --- | --- |
| 1 (0x02) | data abort | 0x103090 | 0x103B48 | 0xC6FEA (id1, lr-4) |
| 2 (0x04) | prefetch abort | 0x1030BC | 0x103B40 | 0xC6FE0 (id2, lr-4) |
| 3 (0x08) | svc | 0x1030E8 | 0x103B70 | 0xC6FD6 (id3, lr-4) |
| 4 (0x10) | **undef** | 0x103114 | 0x103B68 | 0xC6FC8 (id4, lr-8) |

The image header words at 0x40050..0x40060 select the stubs; each stub builds a 17-word
frame (r0..r12, SVC SP/LR, exception LR, SPSR) and the thunks set r1 = 1..4; the common
routine 0xC6E14 does `[0x40008] (halfword) |= 1<<r1` (0xC6E90-0xC6E96), copies the frame
to **0x4000C..0x4004C**, announces **out[1] = 4** (0x40039014), dumps memory into PKTRAM
(sec. 2.3), then **parks on gate 0x4000010C == 0xcece** (0xC6F74 spin) until the host's
C1e service writes 0xcece, then resumes past the trap.

### 2.2 What 0x04000010 means

* **bit 4 = undef.** The live RX stimulus took an *undefined instruction*. The image
  handler only ever ORs the **halfword** at 0x40008, so bit 4 is a real image-staged
  undef, not an artifact. (The EDCA-fire driver capture confirms it: `vector_capture
  data=0x00000010` = mask&0xFFFF at the fault tick [V\*].)
* **bit 26 = 0x04000000 - a software marker in the mask's UPPER halfword [0x4000A].**
  Exactly two image writers exist: the marker helper **0x404FE** (`[0x4000A] |= 0x400`,
  returns normally - a "seen" marker in the 0x40xxx mailbox/service cluster) and the
  **panic-with-mask stub 0xC19E2** (`[0x4000A] |= u16[*r0]`, then falls into the BUG
  stub `str r3,[r3]; udf #0xff`). The exception stager never touches the upper halfword,
  so 0x04000000 is a deliberate record, not an exception class. Which writer ran is
  settled by the staged frame (P25); the marker value 0x0400 matches 0x404FE's literal
  exactly.
* **undef-only (no bit 1) constrains the trap.** The four BUG stubs (0xC19D0/0xC19D6/
  0xC19DC/0xC19EC) and the 0xB2C5C list trap (0xB2CE2) all do `str r3,[r3]` FIRST
  (a write to address 0, which normally data-aborts -> bit 1) and only then `udf`. The
  observed mask has bit 4 **without** bit 1, so the fault is either (a) a **bare udf**
  (e.g. the IRQ-bounds trap 0xC7004 pattern), (b) a dispatch into an unregistered IRQ
  slot (0xC2EFC's `blx [0x17D430+4*id]` executing garbage), or (c) a BUG-stub execution
  in a context where the write to address 0 did not fault. (b) is the best fit for
  "fault before the producer counter": the event id the auth burst raises has no
  registered handler.

### 2.3 The crash dump the handler leaves for us [V]

On every exception 0xC6E14 copies three blocks into PKTRAM 0x010DB800..0x010DFFFF
(records at 0x10F294, stride 0xC, via the bounds-checked copy 0xC1E44):

| record | src | len | content |
| --- | --- | ---: | --- |
| 0 | 0x001BD000 | 0x2000 | the SVC/IRQ **stack** (the faulting call chain, LIFO) |
| 1 | 0x4003A000 | 0xC28 | host-interface register block |
| 2 | 0x40039000 | 0xD5C | the mailbox registers |

Together with the staged frame (P25) this yields the exact fault PC (word15 + 4 for ids
1-3 / + 8 for id 4), the mode (word16 SPSR: 0x13 = SVC, 0x12 = IRQ) and the caller
chain - all host-readable, no firmware change.

---

## 3. The correction that re-frames the bench datum (Q1/Q3) [V]

rxdisp2 documented `band+0xCCE` as "the producer post of the g2 id3 failed". The raw
producer body says otherwise, and the tool asserts it:

* the **alloc-fail** path: 0xB542C `cbnz r0, ...` (message == 0) -> log **0x257** ->
  **+0xCCE++** (0xB543C-0xB5442) -> log 0x2C1 -> re-arm 0xB52F0 -> return;
* the **post-fail** path: 0xB549C log **0x275** -> free 0x102820 -> log 0x2C1 -> re-arm
  -> return - and **no 0xCCE access anywhere between 0xB5492 and 0xB54B2**.

Therefore the 2026-11-27 21:00 datum `+0xCC0 = 10` AND `+0xCCE = 10` (both static across
the stimulus) means: **the producer entered 10 times and all 10 entries failed their
class-6 message allocation** - the completion was dequeued, the frame chain obtained,
the PPDU unlinked, the SMAC acked, and the message was never built. Zero g2/id3 posts,
zero dispatcher runs, zero builder runs. B1 is measured, not hypothesized.

### 3.1 Why the alloc fails (the class-6 pool) [V decode, U runtime]

0x102822(size, class=r1) -> 0xBEE68(class, size+0xC, 1). Class 6 resolves (0x40858) to
pool ctx **0x117C28** (boot object 0x117C00 + 0x28). Buckets are 0x14-stride records
with **u16 free @+0x40** and **free-list head @+0x4C**; an alloc fails when free == 0,
the head is NULL, or `u8[head+4] != 0` (stuck-busy). (A low-watermark reserve - free
<= 5 -> fail - applies only to class-6 bucket 3 with the non-2 flag, so it does not
explain bucket-0 failures.) The producer's size (0x14+0xC = 0x20) lands in **bucket 0**
(free @0x117C68, head @0x117C74 - P27).

The **heartbeat** (0xC6BB2) allocates from the same class 6 every second and succeeds
(the host receives HEARTBEAT in the same boots [V\*]), so the pool is not permanently
dead - the producer's 10 failures are a boot-window/context state: the pool had free==0,
a NULL head or a busy head whenever the producer ran (its 10 entries cluster before/at
AP bring-up), or the ISR-context alloc hit the same stuck head repeatedly. P27 reads the
pool and settles which. The pool-fill init is the firmware's own (the sizing helper
0x403EC walks the 0xC-stride table at 0x10EE28); no host H2D message reaches it - the
fix is the firmware's own init state, observed read-only.

### 3.2 The +0xCC2 "-16" datum, demoted [V + V\*]

The 21:00 fire's only mover was `+0xCC2 = 0xF3 -> 0xE3`. The single writer is
0xC0554-0xC055E: `ldrb [band+0xCC2]; adds r3, #1; strb` - a **+1** entry counter of the
SMAC status/event processor (the beacon-driver-id lane pinned the same writer). The
observed delta is a u8 wrap of +1 increments (+240 mod 256), not a -16 decrement and not
an RX signal. It is excluded from the decision matrix.

---

## 4. C6 vs C8 (Q3): the answer

**C8.** The received frame does not reach the builder because the intake never forwards
it: `+0xCC1 = 0` (0xBA1C8 never started a descriptor), with `+0xCC0 = +0xCCE = 10`
(producer ran, every message alloc failed - B1) and the live-auth undef aborting the
event before the producer count (B2). The exact field/state the intake lacks, in ranked
order:

1. **the class-6 pool's bucket-0 supply** at producer time (free @0x117C68 / head
   @0x117C74; P27) - if free==0 or head NULL/stuck-busy, every g2/id3 alloc fails and
   B1 is the whole F1;
2. **a registered INTC handler slot** for the auth-burst event id (0x17D430+4*id; P28) -
   if the slot is garbage, the dispatcher's blx executes garbage and B2 (the undef) is
   the event-dispatch fault;
3. NOT the class nibble, NOT the forward/dest resolution, NOT the RX-ctx install (P21
   = 0x174BF0 healthy), NOT the len cap - all C6-side and all never reached.

---

## 5. Fault-site hypothesis and fix candidates (Q4)

**Hypothesis.** On a host-only boot the firmware's RX intake is half-initialized:
(a) the class-6 message pool is empty/not-yet-filled when the first RX completions
arrive (10/10 alloc failures), so every received frame is dropped at the message alloc
with the SMAC acked and the PPDU re-armed - the MAC keeps receiving (sticky status
bit10), the host keeps seeing nothing; (b) on the live auth burst the SMAC raises an
INTC event id whose handler slot was never registered, the dispatcher `blx`s into
garbage, the image stages an **undef** (bit 4) and a software marker (bit 26), the
handler parks on the 0xcece gate and the C1e service unparks it - the RX event dies
before the producer counter, so `+0xCC0` never moves on the stimulus. Both sub-breaks
are upstream of everything the host can configure; no H2D message carries an RX-ring,
TRX or pool init (stock-capture negative [V\*]).

**Read-only probe pack:** P25-P29 (PROBES.md) - the staged frame, the PKTRAM crash dump,
the pool, the slot table, plus the re-run P20/P24 ladder - one coherent boot, one burst.

**Fix candidates (firmware-side; do not guess a host poke):**
1. If P27 shows the pool at/under reserve and P25 shows no fault on later traffic: the
   lever is the firmware's class-6 pool fill (the 0x403EC/0x40xxx init cluster) - the
   missing stage is firmware-init, observed and reported, not host-writable.
2. If P28 shows a garbage slot and P25's fault PC matches the dispatch: the lever is the
   firmware's per-band IRQ registration (0xD1B68 registers 47,49,50,51,52,82,83,59 for
   band0) missing the RX event id - again firmware-side.
3. If P25's fault PC lands inside the producer/allocator (0xB53A4/0xB084C/0xBEE68) or
   the 0xB2C5C trap: a trap-in-intake, the specific trap site names the fix.

---

## 6. What would falsify this report

* P27 shows bucket-0 free > 0 with a valid head and +0xCCE moves again with the pool
  healthy -> B1's pool reading is wrong (the alloc fail has another cause; re-derive
  from the 0x257 log context).
* P25's fault PC resolves into the builder (0xB9780) or 0xBA1C8 -> the +0xCC1=0 datum
  was stale and C6 returns (read the +0xCC1 counter again in the same boot).
* P28 shows every slot a valid in-image handler -> the dispatch-garbage hypothesis is
  dead; the undef is a trap in a registered handler (P25 names it).
* The stimulus produces a g1/id13 with page golden and mask 0 -> the F1 is pre-fix;
  close the lane.

---

## 7. Safety

Read-only loads only; no writes anywhere; never write CA 0x400392F0; never read the RC
misc window 0x10160000..0x1016FFFF; no retries of a failed width; one coherent boot per
tuple; P0 before the counter pass so a dead delivery channel is not misread as an RX
fault. This lane touched no device.
