# A26 - F1b: the bounded deposit-gate patch on the PD4 base - and why the F1 attempt was INVALID (base-identity error)

**Lane:** wifi-emission-control, Phase-8 host-only firmware-patch design (TrackA). **Decoder:**
decoder9. **Date:** 2026-12-04 (host clock, Asia/Bangkok). **Scope:** host-only static RE + an
offline staged image; **no device, no SSH, no fire, no commit**. Edits in this session: this file,
the new tools/f1b-stage.py, and the gitignored staged output build/fw-staged/FIRMWARE.F1b.bin +
manifest. The driver tree, the pinned firmware and every other repo file are untouched.

**Grade convention.** **[V]** re-derived this session from the pinned artifacts (file/CLI quoted).
**[V*]** a committed lane/bench datum cited, not re-derived here (the primary readout may be
retained only in the commit text). **[I]** inference from [V] facts. **[U]** unknown / needs a
device read.

**Read first (not repeated here):** A22 (the deposit-worker decode), A24 (the F1 staging),
REPORT 300/302/303 (N1 fire, F1 attempt, PD4 control fire),
opensource/docs/incoming/wifi-irq-unmask/REPORT-PD4.md + PD4.recipe.json (what PD4 is),
.../REPORT-PD2.md section 0.2 (the CA 0x1BF000 page clobber mechanism),
.../REPORT.md sections 1/4 (the firmware has no other reader of out[0]),
opensource/docs/incoming/wifi-hcc-core/REPORT.md (host boot gate, page-latch policy).

**Pins** (re-verified this session):
vendor stock /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin sha256
**7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b** (928,920 B);
accepted bench base /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin sha256
**cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1** (928,920 B, = stock + the
PD4 patch);
round280-F1 staged artifact build/fw-staged/FIRMWARE.F1.bin sha256
**bee5928844f3ac06e55229419a78fad16a5a92e480ebb392ee0c8ea9ad031105**;
staged F1b artifact build/fw-staged/FIRMWARE.F1b.bin sha256
**bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4** (928,920 B);
objdump build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump, assembler
...-as/linker/objcopy; CA = file offset + 0x40000.

---

## 0. Verdict (read this first)

### 0.1 The F1 attempt's root cause (four sentences)

The round280 F1 attempt failed **because the image it fired was not PD4**: the staged F1 artifact
is the *vendor stock* blob 7fc87e20 with the four F1 instruction edits added and contains **none**
of the accepted PD4 patch (PD4 = cfe24bfb = stock + 59 bytes, including the boot-task success-
epilogue redirect CA 0x4916A -> 0x108240 and the guarded post-boot out[0] mailbox poll stub).
A stock-based image has no post-boot reader of out[0] at all (whole-image census: the only
reader is the dispatcher reached from that PD4 cave), so the firmware never consumes the first
post-boot H2D publish, the host's 1000 ms mailbox wait expires and closes the lane, every later
H2D post is refused before any device write (17/17 refused), and the AP start aborts at the
VAP-add step. The handshake-page change (hs=0017df44/0/001be000/0, page_lost=10803) is
consistent with that same un-parked boot - it is the known firmware-side ABT-frame clobber of CA
0x1BF000 (PD2), not a store from the F1-edited D2H task, whose loop writes only DR-record fields
and PKTRAM staging nodes and never references CA 0x1BF000. The F1 loop edits are nonetheless the
wrong design (they delete the loop's count termination and busy-slot guard and drain the whole
pending list in one locked call), but they were **never given a valid test**.

### 0.2 What this changes, and what it does not

* The F1-attempt INVALID verdict stands, but the cause recorded in REPORT 302 ("the aggressive
  patch corrupted firmware message state") is **not supported by the evidence**: the failure
  chain is fully explained by the missing base patch, and a PD4-based image passes the identical
  H2D/AP-start path (round281-control2, section 1.3). A26 therefore does **not** treat F1's loop
  edits as proven-corrupting; it treats them as unproven, and designs a strictly bounded variant
  on the correct base.
* The F1b image is built from **PD4** (cfe24bfb) and carries the PD4 patch unchanged. The new
  builder fails closed on the base identity (full sha **and** PD4-window bytes), so the F1
  process hole cannot repeat silently.
* No driver/module change is needed or made: the fire uses the same proven line-A module
  (7abdb3f8..., 94 params) that round281-control2 used, whose rd_dep attribute already exposes
  the deposit counters needed to read the result.

### 0.3 F1b in one paragraph

Three fail-closed edits in the D2H deposit task (CA 0xC63C0) DR branch only: (1) replace the
window clamp at CA 0xC66B4 with a branch to a 24-byte cave at CA 0x1083A0; the cave keeps the
**original** clamp while the channel has not yet completed its first ring lap
(record+0x33C < 32) and thereafter sets the loop count to a **hard cap of 8 messages per
channel per call**; (2) nop the busy-slot exit at CA 0xC676E so the bounded overwrite can proceed
(the busy bit is owned by the idle ETE copy engine, not by the host); (3) everything else - the
loop's count termination, list head/count bookkeeping, +0xA0 deposit list, +0x33C counter, +0x324
window store, producer commit, notify, and the whole H2D/PD4 path - is untouched. Resulting
behavior: boot parity with PD4 (first-lap deposits identical, so the host ready handshake and AP
start are unchanged) and a bounded post-lap drain of at most 8 nodes per DR channel per task
invocation. Staged only, **NOT AUTHORIZED, NOT DEPLOYED**.

### 0.4 The honest decision

This is a bounded-risk **efficacy** test, not a safety fix. The design cannot guarantee that the
auth messages reach the host (the firmware reads no host-consumption state; section 3.5), and the
one residual functional risk is real: the pending list is FIFO, so if a large boot backlog is
still ahead of the auth messages the capped drain may not reach them inside the client window -
that outcome is a PARTIAL (gate works, delivery unanswered), not a safety event. The bounded
negative, if the owner prefers it, is section 5.7 option (c): keep the wall measured by N1 and
close the firmware-deposit line without another fire.

---

## 1. Re-diagnosis of the round280 F1 attempt

### 1.1 The staged F1 artifact was not PD4 [V]

Byte-exact comparison of the three pinned images (this session, section 7.2):

| pair | changed bytes | sites |
| --- | --- | --- |
| stock vs PD4 | **59** | file 0x0916A..0x0916D (4 B, the boot-epilogue branch) + file 0xC8240..0xC827D (55 nonzero B of the 64-byte cave stub) |
| stock vs F1 | **6** | file 0x0866B4 (28->00), 0x0866B6..B7 (1f->00, 46->bf), 0x0866D1 (d1->e0), 0x08676E..6F (b0->00, d1->bf) |
| PD4 vs F1 | **65** | the 59 PD4 bytes **plus** the 6 F1 bytes -> the F1 image does not contain the PD4 patch |

Concretely, at the PD4 entry site the F1 image still reads stock 00 20 21 b0 (movs r0,#0;
add sp,#0x84) instead of PD4 bf f0 69 b8 (b.w 0x108240), and the 0x108240 cave is all zero
[V: xxd -s 0x916A / -s 0xC8240]. A24 recorded this base under the label "the pinned PD4 image";
PD4's own recipe hashes the same vendor blob 7fc87e20 as its *source* (PD4.recipe.json:
source.sha256 = 7fc87e20...; patched = cfe24bfb...) - the artifact inherited the mislabel.
The fire wrapper deploys no firmware file and checks no firmware identity: its only image deploy
is the unrelated PD13R (build/assoc-final-fire-lineA.sh, deploy block), and the module's verify
step compares loaded device RAM against the *same file* on the box
(build/assoc-build-tree/transport.c, fw_upload/fw_verify), so nothing in the fire log could
have caught the wrong base [V code; I for the manual deploy provenance].

### 1.2 Consequence: a stock-based image cannot service the H2D mailbox after boot [V/V*]

PD4 exists to install the only post-boot H2D service path we have. Its stub polls out[0]
(CA 0x40039010) and calls the firmware's own dispatcher wrapper 0x40294 (-> 0xC18AC), which acks
out[5], reads+clears out[0] and pulses out[2]=8 (REPORT-PD4.md sec. 3.2). The whole-image census
in wifi-irq-unmask/REPORT.md finds **no other reader of out[0]**, and the event-0x4C IRQ path
that would call the dispatcher does not run in our boot ("post-boot contexts never run").
Therefore:

    stock image (or stock+F1)  ->  out[0] never consumed
      ->  host hcc_core_mbox_tick waits 1000 ms, sees out[0] != 0, sets h2d_lane_closed
      ->  every later H2D post is refused in the gate BEFORE any device write
      ->  the AP-start H2D frames are never delivered -> start_ap aborts.

[V] build/assoc-build-tree/hcc_core.c (lane close on mbox timeout; refusal path),
[V*] wifi-irq-unmask/REPORT.md E6 + sections 1/4 (no other out[0] reader).

### 1.3 The round280 evidence matches that chain exactly [V*]

| round280-F1 observation (file:line) | reading |
| --- | --- |
| first post-boot H2D message times out: "sh: write error: Operation timed out"; "C2=1 ... frames_sent=1 txq_sent=0 ctx_sent=1" (box-out.log:26-27) | out[0] not consumed -> 1000 ms expiry -> lane closed |
| next H2D attribute: "sh: write error: Resource busy", "TXQ=1" (box-out.log:28-29) | lane already closed |
| "frame posts: total=17 refused=17" (box-out.log:315) | all later H2D posts refused pre-write |
| "start_ap beacon_static: VAP add not posted (-16) - sequence aborted, no AP frame sent" (box-out.log:57; box-out.log:59 AP_START=FAILED) | AP start needs H2D; sequence aborted |
| "mgmt path: rx_delivered=0" (box-out.log:316); fire verdict "RUN INVALID" (fire.log:82) | no delivery question asked/answered |
| "h2d_status: lane_closed=1, ok=0 timeout=1 refused=2, txq_addr_sent=0; last attempt: msg=stub gate=lane_closed"; "hs=0017df44/00000000/001be000/00000000", "page_lost=10803" (REPORT 302; the raw readout is retained only there -> [V*]) | lane dead + handshake page not golden |

Identical run conditions with **PD4** (round281-control2, default FW_ARG) are the control:
C2=0, TXQ=0 (box-out.log:26-27), AP_START=OK (box-out.log:55), "frame posts: total=29
refused=0" (box-out.log:349), "mgmt path: rx_delivered=6" (box-out.log:350), verdict RUN
COMPLETE [V*]. The only material difference between the two fires' images was the missing PD4
patch; that is sufficient to explain the H2D/AP-start divergence.

### 1.4 The handshake-page change is not evidence of F1 loop writes [V negative + I]

* The handshake page is CPU RAM CA 0x1BF000. Its known overwrite mechanism is the firmware's
  exception frame stacking: the image's ABT recovery does not restore the ABT stack pointer, so
  consecutive data aborts stack 0x44-byte frames at 0x1BF0CC, 0x1BF088, 0x1BF044, 0x1BF000; PD2
  matched the resulting words {0x0010C190,0,0,0x1BEE50} to a frame register dump [V* REPORT-PD2
  sec. 0.2]. The round280 words {0x0017DF44,0,0x001BE000,0} have the same pointer-shaped pattern
  [I]. Neither the F1 edits nor the F1b edits cause that page to be written by the D2H task.
* [V negative] no instruction in the D2H task body 0xC63C0-0xC6802 references CA 0x1BF000: the
  task's stores are the DR record fields (CA 0x10F2B8 + 0x354*ch), the device PKTRAM staging
  nodes (record[0] base, device CAs 0x0106xxxx), and the mailbox registers written by the
  deposit op's notify (out[1] CA 0x40039014 / doorbell CA 0x40101434). The page's 0x001BF000
  literals live in the entry-A/header region (CA 0x40178/0x41228/0x4136C/0x46A60/0x46DE8), not in
  the D2H task.
* [I-high] the page clobber and the H2D death are both consequences of the same root cause: this
  boot did not park the boot task at the PD4 cave, so the firmware ran its post-epilogue
  continuation, which the PD lineage deliberately avoids. [U] the exact fault site(s) and their
  timing (the F1 run has no mask/exception readout: the rung does not read CA 0x40008).

### 1.5 What the F1 edits themselves actually do (instruction level) [V]

F1 = four 2-byte edits (CA / file / original -> new, file byte order):

| # | CA | file | original | F1 | meaning |
| --- | --- | --- | --- | --- | --- |
| f1 | 0x0C66B4 | 0x0866B4 | 28 bf | 00 bf | it cs -> nop |
| f2 | 0x0C66B6 | 0x0866B6 | 1f 46 | 00 bf | movcs r7,r3 -> nop  (f1+f2 remove the window clamp) |
| f3 | 0x0C66D0 | 0x0866D0 | 44 d1 | 44 e0 | bne.n 0xC675C -> b.n 0xC675C (always enter the emit loop) |
| f4 | 0x0C676E | 0x08676E | b0 d1 | 00 bf | bne.n 0xC66D2 (busy slot) -> nop |

Original loop semantics (A22 sec. 2.5, re-derived this session against the emit-loop disassembly;
record = CA 0x10F2B8 + 0x354*ch):

* r7 = min(msg_count[+0x68], window); window = packed distance producer[+0xC] ->
  frontier[+0x18] (frontier <= progress[+0x10]); r7 -= 1 then r3 = r7 + 1; bne at
  C66D0 enters the loop, so the loop runs exactly min(msg_count, window) times and the
  LAST iteration exits through the same bne (count termination). Note the loop is
  do-while-shaped: the terminating test is after the body's subs r7,#1 at C67A0.
* Other exits: list_pop(record+0x60) == NULL at C677A; the busy-slot guard
  ops[+0x24]=0xC1834(record, producer&0x3FF) != 0 at C675C-6E. The guard returns
  node.word1 & 0x1FFF - 0 = free, 0xD2B/0x6D2B = committed.
* Per iteration, unchanged bookkeeping: pop from record+0x60 (count +0x68--), resolve the
  frame dev-VA, size-check, deposit op 0xC61E0 (node write + commit; commit writes node.word0 THEN
  node.word1 at staging + 8*(producer&0x3FF), then packed idx-plus toggles phase at wrap),
  list_add_tail(record+0xA0, msg) (count +0xA8++), record+0x33C++, notify when
  present=1 (with record+0x1C=1 every emitted node is present).
* Window arithmetic: pending = frontier_idx - producer_idx (unsigned) when the phase bits
  differ, else depth - producer_idx + frontier_idx. This is **only valid while
  frontier == 0 and the producer has not passed the frontier in the next phase**. Once a
  patched drain advances the producer past index 0 of the next phase (state: producer 0x408,
  frontier 0, progress 0) the first formula becomes 0 - 8 = 0xFFFFFFF8, and the original
  clamp cmp r7,r3; it cs; movcs r7,r3 no longer binds (unsigned msg_count < 0xFFFFFFF8) ->
  r7 = msg_count -> the loop drains the **entire** pending list. **This is a second,
  independent reason why any design that "keeps the original clamp and only bypasses the gate"
  is unbounded after the first miss.** F1b therefore does not keep a pending-derived clamp in the
  steady state (section 2).

What F1 as staged does, with its four edits combined:

1. r7 = msg_count (+0x68) at entry - the clamp is gone; the window value is still stored to
   +0x324 (so the witness stays truthful) but no longer used.
2. The b.n makes the count test at C66D0 dead: the loop exits only on the null-list pop
   (busy exit nop'd, hdr/size failures free-and-continue). Practically: **one task invocation
   drains the whole pending list**, e.g. 204 nodes (6+ ring laps at depth 32), holding the record
   lock for the whole drain and issuing one notify per node.
3. The IT/flags block is self-consistent (both it cs and the conditional move were nop'd, no
   illegal IT state) - the F1 failure is **not** an IT-encoding fault.
4. record+0x60/+0x68 bookkeeping and producer advance are preserved; the patch does not
   corrupt list head/count. It removes predicates, not bookkeeping.
5. Consequently the 17/17 H2D refusals are **not** evidence about F1: the H2D lane was already
   dead from the base-image defect (section 1.2) before/independent of any deposit behavior, and
   the run has no deposit readout at all (the rung does not read rd_dep), so F1's actual
   effect on the D2H path is unmeasured [U].

### 1.6 What F1 must NOT do (constraints carried into F1b)

* Must not remove the loop's count termination (C66D0) nor the null-list exit; no new exit paths.
* Must not drain more than a hard cap per call/channel; the cap must not be derived from the
  firmware's pending after the first post-wrap lap (underflow, section 1.5).
* Must not touch the H2D path: the PD4 cave CA 0x108240, the dispatcher 0x40294/0xC18AC, the boot
  epilogue CA 0x4916A, and the mailbox register semantics.
* Must not touch the D2H SR receive path (same task, CA 0xC648A-0xC6520), the free-list drain
  (CA 0xC644A), the sending trigger 0xC625A, progress +0x10, frontier +0x18, or the deposit op.
* Must not overwrite the host-visible handshake page CA 0x1BF000 or write firmware RAM outside
  the fields the unpatched loop already writes.

---

## 2. F1b design

### 2.1 Requirement -> decision

| req | decision |
| --- | --- |
| (a) hard cap on emitted messages per call/channel | **cap = 8** in the steady state (movs r7,#8 in the cave, build parameter); first ring lap keeps the original behavior (section 2.3) |
| (b) preserve bookkeeping | all original instructions in the emit loop and both exits stay; only the clamp and the busy-guard branch change; +0x68/+0xA8/+0x33C/+0x324/+0xC and the deposit/notify path are the original ones |
| (c) ownership / overwrite policy | **bounded overwrite of at most cap slots per call**, justified in 2.5 (the busy flag is engine-owned and the engine is provably idle in our boot; firmware reads no host state); residual overrun risk documented and monitored |
| (d) leave the shared pcie/H2D task alone | edits are inside the DR per-channel branch only; the H2D/PD4 sites and the SR receive path are not touched |

### 2.2 Edit table (CA / file / original -> new / exact semantics) [V]

| # | CA | file | original (file order) | new (file order) | semantics |
| --- | --- | --- | --- | --- | --- |
| **E1** | 0x0C66B4 | 0x0866B4 | 28 bf 1f 46 (it cs ; movcs r7,r3) | 41 f0 74 be | b.w 0x1083A0 - go to the cave that decides first-lap clamp vs steady cap |
| **E2** | 0x1083A0 | 0x0C83A0 | 24 x 00 (zero static-data gap) | d4 f8 3c 13 20 29 02 d3 08 27 be f7 85 b9 9f 42 28 bf 1f 46 be f7 80 b9 | cave, listing below |
| **E3** | 0x0C676E | 0x08676E | b0 d1 (bne.n 0xC66D2) | 00 bf (nop) | do not abort on the still-busy slot; the emit is bounded by E1's count |

Cave listing (assembled for VMA CA 0x1083A0; toolchain command in section 4.5):

    1083a0: f8d4 133c   ldr.w  r1, [r4, #0x33C]   ; deposits already made on this channel
    1083a4: 2920        cmp    r1, #32            ; first ring lap complete? (depth 32, cfg +4)
    1083a6: d302        bcc.n  0x1083AE
    1083a8: 2708        movs   r7, #8             ; STEADY STATE: hard cap 8
    1083aa: f7be b985   b.w    0xC66B8
    1083ae: 429f        cmp    r7, r3             ; FIRST LAP: the original clamp
    1083b0: bf28        it     cs
    1083b2: 461f        movcs  r7, r3
    1083b4: f7be b980   b.w    0xC66B8

Register/flag safety of the cave: entry state r4=record, r7=msg_count, r3=window; r1 is dead from
C66B4 to the emit loop's first ldr r1,[r4,#12] at C675C; the cave returns to the original
C66B8 (mov.w r8,#0), so r8's initialization, the +0x324 store and r3 are exactly as the
original; no flag-setting instruction in the cave is consumed before C66CA (which sets its own
flags), so no caller depends on the replaced it cs/flag state.

### 2.3 First-lap parity (why the cave, not a plain constant)

A plain movs r7,#8 at CA 0xC66B4 (2-byte patch, no cave) would throttle the **boot** too:
the boot ready handshake (g4 id1 plat-ready, g4 id2 DEVICE READY) travels through this same
deposit ring, and the host's boot gates are 2 s / 20 s (hcc_core.h: HCC_PLAT_READY_MS=2000,
HCC_DEV_READY_MS=20000). In PD4 those messages are delivered inside the first ring lap; throttling
the lap to 8 per call could delay/lose them and turn the fire INVALID at the host boot gate - i.e.
it would make the test measure the wrong thing.

The cave therefore keeps the **unmodified** original clamp while record+0x33C < 32 (the
channel has not yet completed its first lap), which is byte-for-byte the proven PD4 behavior in
that region: before the producer wraps, the window branch is always the valid phase-equal branch
and every slot at the producer is genuinely free, so the nop'd busy guard is irrelevant. Once the
lap completes (+0x33C reaches 32 - the exact idx-plus wrap point), the producer has passed the
frontier and every subsequent call is steady-state capped at 8. This also deliberately avoids the
section-1.5 underflow: the cave never evaluates a pending-derived clamp once the producer has
wrapped.

### 2.4 Why cap = 8

* Bound: 8 = ring depth 32 / 4 ("a safe ring-depth fraction"). Per transport wake the task body
  can process the channels twice (the event-flag path and the work-item path each enter the
  channel loop once), so the effective per-wake ceiling is 16 nodes per channel.
* The host reader is a kernel thread polling every 5 ms (hcc_poll_ms=5,
  build/assoc-build-tree/service.c hcc_loop_thread). It detects loss when the producer advances
  more than a full ring (>32 nodes) between two polls: at 8/call that needs >=5 calls (>=3 wakes)
  inside one 5 ms interval. Host-bound message production is of order 1 msg/s (N1: in=236+34 over
  ~200 s, REPORT 300), so this is far outside the measured envelope.
* Empirical floor: the unpatched first lap itself commits up to 32 nodes in a single call and the
  host reader keeps up (PD4 boots: rd_status nodes=64 frames=64 read, REPORT 15.2/300), so a
  16-nodes-per-wake drain is inside demonstrated host tolerance.
* Build knob: tools/f1b-stage.py --cap N (1..8 for a fire; >8 refused unless
  --allow-oversized-cap; >32 impossible). The fire policy is cap <= 8.

### 2.5 Ownership policy: bounded overwrite (decision + justification)

**Decision:** F1b does not emulate ownership release; it performs a **bounded overwrite** of at
most cap committed slots per call/per channel, and documents the residual host-reader overrun
risk.

**Why this is the only defensible policy within this task's edit budget:** the ownership bit is
node.word1 & 0x1FFF in device PKTRAM. The only writer that clears it is the ETE A->B copy, which
is never commanded in our boot (progress=0, trigger=0, status=0; N1/A22 [V*]). The host direct
reader consumes the ring **read-only** from its own local read pointer and writes no device state
the firmware could consult; the firmware deposit path reads no host state at all (A22 [V-neg]).
So the firmware cannot distinguish "host has consumed slot k" from "host has not"; any
ownership-respecting design would need a new host->firmware signal in the driver, which is out of
scope (no driver change allowed for this deliverable). The bit is therefore **engine ownership of
a dead path**, not host-consumption state, and bypassing it is semantically justified; the only
real constraint it was protecting against is host-read lag, which the hard cap bounds.

### 2.6 Invariants preserved (must hold in the fire readout)

1. Message-list semantics: pop from +0x60 (count +0x68--), add to +0xA0 (count +0xA8++),
   +0x33C++ per deposit: unchanged original instructions.
2. Producer commit path (deposit op 0xC61E0 -> 0xC192A -> idx-plus 0xC1906) unchanged; the
   producer shadow +0xC remains the host reader's only producer.
3. Window/progress/frontier values are unchanged by the patch (frontier stays 0, progress stays
   0, trigger stays 0). +0x324 keeps storing the firmware's own computed window - **expected
   to read as the underflow value 0xFFFFFFxx in steady state** (section 1.5); that is the honest
   firmware arithmetic, not corruption, and the fire reader must not misread it.
4. Loop count termination (C66D0 bne) and null-list exit (C677A) unchanged.
5. H2D path untouched: the PD4 cave/dispatcher, the boot epilogue, out[0] semantics, the module's
   H2D send/verify code - no edit anywhere near them.
6. No new memory write target anywhere: see section 3.1.
7. The loop still unlocks the record (C66D2-6) on every exit and advances to the next channel
   (C66DA-6E4).

### 2.7 Expected effect (fire readout targets)

| observable | PD4 baseline (round281-control2 / N1) | F1b expected |
| --- | --- | --- |
| AP start | OK (C2=0, TXQ=0, AP_START=OK, frame posts 29/refused 0) | **identical** (first-lap parity; H2D path untouched; dmesg start_ap sequence proceeds as control) |
| rd_dep drN deposited(+0x33c) | 32 / 32 | 32 on the lap, then **>32** as post-lap messages arrive |
| rd_dep drN prod(+0xc) | 0x400 / 0x400 | advances past 0x400 (packed: idx and phase bits change) |
| rd_dep drN pend(+0x68) | 204 / 2 (N1 after the 180 s kick; smaller at the auth window) | decreases as messages are drained instead of growing |
| rd_dep drN notify(+0x340) | 32 / 32 | grows with every emitted node |
| rd_dep trigger(+0x344), released(+0x34c), freed(+0x350) | 0 / 0 / 0 | **still 0** (F1b does not command the engine; unchanged) |
| rd_dep node idx/ca/w1 | last node flags 0x6D2B (committed, present) | a **new** committed node at the new producer index, flags 0x6D2B |
| rd_status nodes/frames | 64 / 64 | **nodes > 64 and frames > 64** (direct-reader delivery count grows) |
| rd_status overruns | 0 | 0 ideally; any value is the bounded overwrite risk materializing (host-side loss, not a firmware fault) - record it |
| rd_status bad_tag/len/ptr | 0 | ideally 0; a torn node read (word0/word1 race) would show up here, bounded |
| H2D | lane_closed=0, all posts accepted | **identical** (must be; anything else is INVALID) |
| handshake page | 0x86807FEF/7/2/ABCD, page_lost=0 | identical (must be; anything else is INVALID - it would mean the boot did not run the PD4 park) |
| host mgmt / auth-relay | control2: rx_delivered=6, "D2H DIRECT decode log: 0 frame(s) kept" | dmesg "D2H DIRECT drN[...]: node=..." lines resume after the lap; ideally "D2H DIRECT: mgmt-TX relay g1 id13 (sub=... frame_id=... status=... user_idx=...)" - the actual auth-relay delivery |

Expected AP-start path effect: **none by construction** (first-lap parity + untouched H2D). If the
AP does not start, F1b's deposit change is not the plausible cause; treat as INVALID and check the
deployed-image identity first (section 5.4).

---

## 3. Safety argument and bounded-risk statement

### 3.1 The write-set invariant [V]

F1b adds **no new memory write target**. Every store F1b can perform is an instruction that the
unpatched loop already executes on a legal call: pop from record+0x60 (count +0x68), add to
record+0xA0 (count +0xA8), record+0x33C++, record+0x324 (store), the deposit op's node writes
(staging[producer] word0/word1), the producer idx-plus (record+0xC), the notify writes (out[1]
CA 0x40039014, doorbell CA 0x40101434), and the message-header tag stamp (0x5A at hdr+0xA/B) that
the unpatched emit loop also performs. The patch changes only **when/how many times** these same
writes happen after the first ring lap, and it adds one **read** of record+0x33C. It writes
nothing at CA 0x1BF000 (handshake page), nothing in the H2D/PD4 region
(CA 0x108240/0x4916A/out[0]/out[5]/out[2]), nothing in the DR register window, and it never
writes device IO registers directly.

### 3.2 Boundedness argument

1. The loop count is a compile-time constant in the steady state (r7=8) and the original
   min(msg_count,window) during the first lap; the loop cannot run longer than the smaller of
   r7 and the pending list (null-pop exit). The count termination itself is untouched.
2. A call therefore commits at most 8 nodes per DR channel in steady state (16 per task wake
   across the two passes), and at most the proven first-lap count (<= depth = 32) before the lap
   completes - the same bound the unpatched boot already exercises.
3. The record lock is held for at most one bounded emit (8 deposits), so no unbounded lock/stall
   of the transport splice path.
4. At most 2 DR rings are active (dr0, dr3) in our boot; each ring's producer progresses by <= 8
   per call, which the host reader's depth-32 ring and 5 ms poll tolerate (section 2.4).

### 3.3 Residual risks (all bounded; none can corrupt firmware state)

* **R1 host-reader overrun.** If the firmware's bounded emissions ever outpace the host reader by
  more than a full ring between polls, the reader reports overruns and reads only the newest
  depth-32 nodes - host-side frame loss, no firmware effect. Monitor rd_status overruns;
  expected 0.
* **R2 torn node read.** The commit writes node.word0 then node.word1 (CA 0xC1936 then 0xC1948);
  a host poll landing between them can see a new word0 with the previous word1. The reader's
  flags/len sanity checks catch most of it (bad_* counters, stall); worst case a
  mis-declared-length frame is delivered or skipped - host-side only.
* **R3 message-object relocation.** Emitted messages move from +0x60 to +0xA0 and are
  never freed (the trigger does not run). This is **not a new leak**: in the unpatched image all
  those messages are equally never freed, just parked in +0x60 (N1: pending 204/2, freed 0).
  F1b relocates at most cap per call, so total memory use is unchanged.
* **R4 FIFO/wake starvation (efficacy, not safety).** The auth messages are at the tail of a FIFO
  shared with whatever earlier host-bound messages are still parked; if the boot backlog is large
  and the transport does not wake the task often enough, the capped drain may not reach them in
  time. Outcome: PARTIAL (gate works, delivery unanswered). Measured by the pre/post rd_dep
  counters; this is the honest, bounded negative of the design.
* **R5 cap is a heuristic.** The firmware cannot know the host's read position, so 8 is a bound
  on *rate*, not a proof of non-overlap. If R1 materializes once, the run's delivery data must be
  read with the overrun noted, not silently accepted.

### 3.4 What cannot happen, and recovery

The image is **uploaded to device RAM by the module each boot and is not flashed**; a power cycle
returns the box to the PD4 default (round280 recovery path, REPORT 302). F1b does not write the
handshake page, H2D registers, flash, or persistent storage. The worst credible failure is a
firmware-side stall/execution difference; the box's recovery door is the ordinary physical
power-cycle + RESET/TFTP, exactly as for the previous firmware-image fires.

### 3.5 Bounded-risk statement (quotable)

> F1b adds no new firmware write target; it only relaxes the deposit loop's window/busy predicates
> after the first ring lap, with a hard per-call cap of 8 nodes per DR channel and the original
> count termination and bookkeeping preserved. The only new failure modes are host-side
> frame-loss (bounded, counted by the direct reader's overruns/bad_* counters) and failure to
> reach the FIFO tail in time (an efficacy PARTIAL). It cannot corrupt firmware memory, the
> handshake page, the H2D path, or persistent state; recovery is a power cycle.

---

## 4. Staged image

### 4.1 Pins

| role | path | sha256 | size |
| --- | --- | --- | --- |
| base (input) | /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin | cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1 | 928,920 |
| output | build/fw-staged/FIRMWARE.F1b.bin (gitignored) | bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4 | 928,920 |
| manifest | build/fw-staged/FIRMWARE.F1b.bin.manifest.txt | - | - |
| builder | tools/f1b-stage.py (new, tracked) | 30 changed bytes vs PD4 | - |

Base identity gates in the builder (all fail-closed): full sha256 == PD4 pin; size == 928,920;
both PD4 patch windows byte-exact (bff069b8 at file 0x0916A and the 64-byte stub at file
0xC8240..0xC827F); all twelve DR cfg depth bytes (CA 0x104078+12*ch, +4) == 0x20 (the cave's
first-lap threshold is the depth). Per-site original bytes: file 0x0866B4 == 28 bf 1f 46, file
0x08676E == b0 d1, cave window 0x0C83A0..0x0C83B7 all zero. The cave window must lie inside
the documented zero static-data gap CA 0x108197..0x108413 and must not overlap a PD4 window.

### 4.2 Build

    tools/f1b-stage.py                # build build/fw-staged/FIRMWARE.F1b.bin + manifest, cap=8
    tools/f1b-stage.py --check        # re-verify the output sha
    tools/f1b-stage.py --cap 4        # rebuild with another cap (1..8 for a fire)

Output (this session): out sha256 bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4
size 928920.

### 4.3 Byte-level census (fail-closed; only the intended bytes may change)

* vs PD4 base: exactly **30 changed bytes** - file 0x0866B4..B7 (4), 0x08676E..6F (2),
  0x0C83A0..B7 (24). Nothing else differs.
* vs vendor stock 7fc87e20: **89 changed bytes = 59 PD4-patch bytes + 30 F1b bytes** - proves the
  PD4 mailbox patch is preserved in the staged image (the exact check that F1 missed).
* PD4 windows are still byte-exact in the output (bff069b8 and the stub).

### 4.4 Deploy + box-side identity gate (owner-authorized fire only; nothing here executed)

    tools/rscp.sh build/fw-staged/FIRMWARE.F1b.bin \
        root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.F1b.bin
    tools/rsh.sh 'sha256sum /lib/firmware/hi_wifi/FIRMWARE.F1b.bin'
    #  == bac39a19544c4d5cdc3077918a3fad5b557e9e922534398bd21c47bde0c4b7c4

Also read the baseline before the fire: sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD4.bin
must be cfe24bfb... (the accepted control base; if the box's PD4 differs, stop and reconcile
before firing - the F1b image is built on that exact file). The module's own verify only proves
"device RAM == the same file on the box", so this box-side sha is the **only** image-identity gate.

### 4.5 Cave assembly recipe (reproduce the 24 bytes)

    cd /tmp
    cat > f1b_cave.s <<'EOF'
    .syntax unified
    .thumb
    .text
    .global _start
    _start:
        ldr.w  r1, [r4, #828]
        cmp    r1, #32
        blo    firstlap
        movs   r7, #8
        b.w    0xC66B8
    firstlap:
        cmp    r7, r3
        it     cs
        movcs  r7, r3
        b.w    0xC66B8
    EOF
    AS=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-as
    LD=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-ld
    OC=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objcopy
    $AS -mthumb -o f1b_cave.o f1b_cave.s && $LD -Ttext=0x1083A0 -o f1b_cave.elf f1b_cave.o
    $OC -O binary --only-section=.text f1b_cave.elf f1b_cave.bin
    xxd -p f1b_cave.bin
    # d4f83c13202902d30827bef785b99f4228bf1f46bef780b9

and the branch site: b.w 0x1083A0 assembled at VMA 0xC66B4 -> 41f074be (branch
displacement self-checked in the builder by decoding the T4 encoding back to the target).

---

## 5. Fire plan - one attended cold boot (NOT AUTHORIZED by this document)

### 5.1 Preconditions (all must hold)

* Owner authorization for the diagnostic firmware fire; human at the bench; recovery door armed
  (tools/recovery-card.sh READY); bench link PASS (tools/bench-link.sh); read-only UART
  capture running (tools/uart-capture.sh start); tools/fire-preflight.sh PASS.
* Host: tools/f1b-stage.py --check OK (sha above).
* Box: F1b deployed + box-side sha256 == bac39a19...; box's PD4 == cfe24bfb...
  (section 4.4).
* Module: the proven line-A module
  /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
  (sha 7abdb3f8..., 94 params, deployed by the wrapper; has rd_dep/rd_status/rd_catalog).

### 5.2 Run line

Same wrapper/environment as the passing PD4 control round281-control2, with the firmware argument
overridden (the wrapper does not deploy firmware files; FW_ARG is $1 to the box rung):

    export W=build/linux-kbuild/waves/round282-f1b
    export FW_ARG=FIRMWARE.F1b.bin
    export EMISSION=1 CLIENT=1 CLIENT_EARLY=1 AP_MLME=1 SET_MAC_TWICE=0 MGMT_FILTER=1
    export KEEPALIVE_MS=0 ALLOW_FRAMES=4096 FRAME_GAP_MS=100 VAP_FIX_AUTO=1 D2H_KICK_S=2
    export STOCK_PARITY=1 VAP_TWO_CYCLE=0 WAIT_MIN=30
    bash build/assoc-final-fire-lineA.sh

One cold boot; no retry of the same image in the same session. The client is pre-started by the
wrapper (CLIENT_EARLY=1), so its auth window lands after the AP-start window.

### 5.3 What must be true BEFORE the client window is interpreted

* "status: transport: ... fw_loaded=1 fw_verified=1 fw_size=928920" (the F1b image loaded; size
  alone does not identify it - the box-side sha does).
* H2D is alive: C2=0, TXQ=0 and no "REFUSED (H2D lane closed...)" lines. **If the first
  post-boot H2D message times out, STOP interpreting the run (INVALID)** - it means the image/boot
  is not the accepted PD4 line (this is exactly the round280 F1 signature).
* AP start succeeds: AP_START=OK / AP-ENABLED and the start_ap dmesg sequence completes;
  the AP must be up **before** the client auth window (the wrapper's pre-started client aims its
  auth at the live AP).
* Boot state is PD4-like: handshake page still 0x86807FEF / 7 / 2 / 0xABCD, page_lost=0,
  mask CA 0x40008 = 0, state CA 0x118B60 = 1. **Any deviation = INVALID** (do not record a
  negative; power-cycle, check image identity/deploy).

### 5.4 Read-only evidence collection (after the window; no writes)

Run on the box via tools/rsh.sh and save into the wave dir (these are reads; the fire line
does not do them by itself):

    cat /sys/bus/pci/devices/0000:00:00.0/rd_status    # nodes, frames, overruns, bad_*, per-channel dr*
    cat /sys/bus/pci/devices/0000:00:00.0/rd_dep       # per-channel prod/prog/front/pend + counters + node w1
    cat /sys/bus/pci/devices/0000:00:00.0/rd_catalog   # frames catalogue (g=,id=,count=)
    cat /sys/bus/pci/devices/0000:00:00.0/hcc_status   # hs=.../page_lost=..., h2d[lane_closed=...], phase
    cat /sys/bus/pci/devices/0000:00:00.0/h2d_status   # lane_closed, ok/timeout/refused, txq_addr_sent
    dmesg | grep -E 'D2H DIRECT|start_ap|AP VAP|VAP add|H2D' | tail -80
    cat /sys/bus/pci/devices/0000:00:00.0/ete_dump     # ETE status/send words (must stay idle: engine untouched)

The rung's own box-out.log already contains C2=, TXQ=, "frame posts:", "mgmt path:
rx_delivered=", the AP dmesg tail and the RUN VERDICT.

### 5.5 Outcome matrix

* **PASS (direct-path delivery proven):** AP start OK **and** rd_dep deposited(+0x33C) > 32 on
  at least one channel **and** rd_status nodes > 64 **and** frames > 64 **and** dmesg shows
  post-lap "D2H DIRECT drN[...]: node=..." deliveries with at least one auth-side witness
  ("mgmt-TX relay g1 id13" line, or "mgmt path rx_delivered" above the pre-client baseline /
  control-2's 6). This answers "is deposit -> host delivery the remaining gap?" with **yes**.
* **PARTIAL (gate proven, delivery unanswered):** AP start OK, deposited > 32, nodes/frames > 64,
  but no auth-side delivery witness. The bounded drain works; the auth messages were not reached
  in the window (FIFO backlog / wake starvation, R4). Next options: a cap=32 image (higher R1) or
  F2/engine work - a separate owner decision.
* **FAIL (no change):** AP start OK, but deposited stays 32/32 and nodes/frames stay 64
  through the auth window. The patched path did not execute (wrong deployed image, or the loop was
  never woken with pending messages). The design's claim is refuted for this boot.
* **INVALID (do not record as a negative; do not retry in-session):** AP start fails; or the H2D
  lane closes / any post is refused; or handshake page not golden / page_lost > 0 / mask != 0;
  or an unexpected firmware exception storm in dmesg/UART; or the F1b image identity is not
  verified. Reboot, then reconcile image identity/deploy and PD4 baseline before any second fire.

Overruns monitoring: rd_status overruns (global and per-channel) must be read at both the
post-AP and post-client points. overruns = 0 = the bounded overwrite stayed inside the host
reader's depth/poll envelope. overruns > 0 = R1 materialized; record it (host lost nodes);
the delivery result may be partial - it is still **not** a firmware safety event and needs no
special recovery.

### 5.6 Stop / abort / reboot rules

1. Any precondition of 5.1 fails -> no fire.
2. Box-side sha mismatch (F1b or PD4 baseline) -> no fire; re-deploy/reconcile.
3. During the run: the wrapper's existing stop rules (handshake golden, state 1, mask 0, staging 0)
   and the H2D gate of 5.3. A first post-boot H2D timeout = INVALID, stop interpreting; the run
   will self-terminate its AP sequence as in round280.
4. page_lost > 0 or non-golden hs= -> INVALID; check that the deployed image really is
   PD4+F1b (box sha) before drawing any conclusion.
5. No in-session retry: one cold boot per fire; on INVALID or after the window, power-cycle (the
   image is RAM-only; cold boot reverts to the PD4 default chosen by the loader). The staged file
   may stay on the box - it is inert unless named as FW_ARG.
6. If the run PASSes or PARTIALs: stop, collect the reads of 5.4, and do not fire again in the
   same session (the evidence is the deliverable).

### 5.7 Interpretation / next moves

(a) If PASS: the deposit gate was the only remaining host-side wall; the direct path now delivers
the firmware's host-bound messages. Next phase work becomes the client-association side, not the
deposit engine.
(b) If PARTIAL: the bounded drain works but FIFO/wake budget does not reach the auth tail - choose
between a larger bounded cap (16/32, higher overrun risk but still documented) and F2 (command the
engine copy) as a separate decision.
(c) **Bounded negative (no fire):** if the owner prefers to close the line, A22's wall + N1's
confirmation stand; F1b remains staged; the record should say the deliverable was designed and
staged but never fired, and that the round280 F1 attempt is INVALID for a base-identity reason.

---

## 6. Honest uncertainties

| tag | claim | status / what would move it |
| --- | --- | --- |
| [V] | the staged F1 artifact is stock 7fc87e20 + 6 bytes and lacks the PD4 patch; PD4 = cfe24bfb; F1b = PD4 + 30 bytes | byte census this session (sec. 7.2); the F1b builder re-derives it |
| [V] | the D2H task's emit path (r7/count termination, clamp, busy guard, list/producer/notify bookkeeping) is as described | objdump CA 0xC63C0-0xC6802 + 0xC1834/0xC192A/0xC61E0 this session; A22 |
| [V] | a stock-based image has no post-boot out[0] reader; PD4's stub is the only service path | whole-image census E6 + PD4 recipe/report [V*]; hcc_core lane-close code [V] |
| [V] | F1b adds no new write target; no store in the D2H task touches CA 0x1BF000 | disassembly; cave listing; write-set enumeration (3.1) |
| [V] | the fire's H2D/AP-start signature is exactly the missing-PD4 signature; PD4 control passes | round280 vs round281 file:line evidence (1.3) |
| [V*] | round280 h2d_status lane_closed=1 ..., hs=0017df44/0/001be000/0, page_lost=10803 | REPORT 302 only; the raw readout was not saved in the wave dir - re-citable only via the commit |
| [I-high] | the round280 page clobber is the un-parked-boot/exception path, not the F1 loop | PD2's ABT-stack arithmetic [V*] + the F1 loop's write set [V]; the round280 mask was never read, so the fault site is [U] |
| [I-high] | the deployed round280 image was the stock+F1 artifact | artifact sha + A24 + REPORT 302 + no deploy/identity line in the fire log; the H2D/AP-path divergence vs the PD4 control is only explainable by the missing base patch |
| [U] | F1's actual effect on the deposit path in round280 | the run was invalid before the client window and the rung has no rd_dep read; cannot be recovered |
| [U] | whether the auth messages reach the host inside the client window under cap=8 | the FIFO backlog at the auth instant and the number of transport wakes are not measurable host-side; the fire's rd_dep read decides it (PASS vs PARTIAL) |
| [U] | the exact host-tolerance margin (overrun threshold) for a burst drain | the depth-32 ring + 5 ms poll give an [I] margin of >=5 calls per poll; a live overruns read settles it |
| [I] | first-lap parity means the ready handshake/AP start is exactly the PD4 behavior | the cave reproduces the original clamp in the phase-equal/pre-wrap region [V code]; the boot messages' exact positions in the ring remain [U] |
| [U] | whether the +0x324 window store will read as the underflow value (0xFFFFFFxx) in steady state | follows from the CA 0xC66A4 arithmetic [V code] and the frontier staying 0 [V]; only a live read can show it - do not misread it as corruption |
| [U] | long-run behavior under F1b (message-object relocation volume, notify rate) | a single attended boot is bounded; a long soak is a different experiment |

---

## 7. Reproduction

### 7.1 Pins again (copy-paste)

    STOCK=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin   # 7fc87e20...
    PD4=/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin                       # cfe24bfb...
    F1=build/fw-staged/FIRMWARE.F1.bin                                             # bee59288...
    F1B=build/fw-staged/FIRMWARE.F1b.bin                                           # bac39a19...
    sha256sum $STOCK $PD4 $F1 $F1B

### 7.2 The one-line proofs used above

    # F1 is stock + 6 bytes, not PD4+F1: at the PD4 entry site and the cave the F1 image is stock/zero
    cmp -l $F1 $STOCK | wc -l        # 6
    cmp -l $F1 $PD4   | wc -l        # 65
    cmp -l $PD4 $STOCK | wc -l       # 59
    xxd -s 0x916A -l 4 $F1 ; xxd -s 0x916A -l 4 $PD4     # 002021b0 vs bff069b8
    xxd -s 0xC8240 -l 8 $F1 ; xxd -s 0xC8240 -l 8 $PD4   # zeros vs 0b4f81b03b68002b
    # F1b = PD4 + 30 bytes at exactly the three sites
    tools/f1b-stage.py --check
    cmp -l $F1B $PD4 | wc -l         # 30
    cmp -l $F1B $STOCK | wc -l       # 89  (= 59 PD4 + 30 F1b)

### 7.3 Disassembly windows

    OD=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-objdump
    $OD -D -b binary -m arm --disassembler-options=force-thumb --adjust-vma=0x40000 \
        --start-address=0xC66A0 --stop-address=0xC6802 $PD4     # emit loop (original)
    $OD ... --start-address=0xC66A0 --stop-address=0xC6802 $F1B # F1b cave branch/return
    $OD ... --start-address=0x1083A0 --stop-address=0x1083B8 $F1B # the cave
    $OD ... --start-address=0xC1834 --stop-address=0xC1842 $PD4  # slot-free accessor (word1 & 0x1FFF)
    $OD ... --start-address=0xC192A --stop-address=0xC1954 $PD4  # commit (word0 then word1, then idx-plus)
    $OD ... --start-address=0xC61E0 --stop-address=0xC6260 $PD4  # deposit op + notify
    $OD ... --start-address=0xC625A --stop-address=0xC6356 $PD4  # sending trigger (untouched)

### 7.4 Live evidence cited (not re-derived)

round280-F1: build/linux-kbuild/waves/round280-f1/{fire.log,box-out.log} (lines quoted in 1.3) +
REPORT 302; round281-control2: build/linux-kbuild/waves/round281-control2/{fire.log,box-out.log};
N1: build/linux-kbuild/waves/round279-n1/ + REPORT 300; the launch wrappers
/tmp/launch-fireF1.sh and /tmp/launch-fireCtl2.sh.

---

## 8. EVIDENCE-INDEX row draft (next free id at authoring time: EV-471 or later)

| ID | phase | claim | tag | refs | regen |
| --- | --- | --- | --- | --- | --- |
| **EV-471** | 8.2 | **A26 - THE F1 ATTEMPT WAS INVALID FOR A BASE-IDENTITY ERROR AND F1b IS A BOUNDED REDESIGN ON THE PD4 BASE (2026-12-04, host-only).** The staged F1 image is the vendor stock blob 7fc87e20 + 6 bytes (no PD4: PD4 = cfe24bfb = stock + 59 B, entry CA 0x4916A -> 0x108240 and the 64-byte out[0] poll stub). A stock image has no post-boot out[0] reader, so the firmware never consumes the first H2D publish: host timeout -> h2d_lane_closed -> 17/17 H2D refusals -> AP start aborts at VAP-add (round280 evidence), i.e. the observed failure is explained without F1 corrupting firmware message state; the CA 0x1BF000 page clobber is the known un-parked-boot ABT-frame path, and the F1 loop writes no such page. F1b (staged, not authorized) = PD4 + 3 edits (CA 0xC66B4 -> b.w cave; cave CA 0x1083A0 = original clamp during the first lap / hard cap 8 per channel per call afterwards; CA 0xC676E busy-guard exit -> nop), sha256 bac39a19...; it adds no write target, preserves all loop bookkeeping and the PD4/H2D path, and its fire plan is one attended cold boot with FW_ARG=FIRMWARE.F1b.bin (PASS = AP start + rd nodes>64 + auth delivery; FAIL = no change; INVALID = AP/H2D/page). | [V] + [V*] | this doc; tools/f1b-stage.py; build/fw-staged/FIRMWARE.F1b.bin + manifest; round280/round281 waves; A22/A24; PD4/PD2 reports | tools/f1b-stage.py --check; cmp -l censuses in 7.2 |

