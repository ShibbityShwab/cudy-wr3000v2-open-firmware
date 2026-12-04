# A25 - the W1/W2 ETE engine-parity staged experiment (ete_arm_parity, default OFF) - REVISION 2

STATUS: host-only Phase-A25 deliverable of lane wifi-emission-control, TrackA. This is
**revision 2**, written after the independent verifier returned NO-GO on revision 1
(build/audit/w1w2-verify.md, 2026-12-04): B1 placement, B2 W2 mask, B3 ack-readback
semantics, B4 0xFFFFFFFF coverage, B5 report accuracy, B6 minor code notes. It keeps the
A21 sec. 4 staged experiment that A22 ranked as the best remaining host-side fire
candidate for the 64-node D2H stall (expected FAIL, decisive), fixes those blockers, and
re-pins the artifact. New tracked patch 0012 (service.c only) on top of the accepted
0002-0011 chain. The module keeps ONE param (94 total; the build gate is unchanged) and
one read-only result attribute; with the param at its default 0 the accepted line's
behaviour is unchanged. No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

## 0. Revision 2 delta (verifier NO-GO -> fix)

| verifier item | revision-1 problem | revision-2 fix |
| --- | --- | --- |
| **B1 placement** | try() ran pre-release inside hcc_arm_rings, where boot_complete, all-7-enables==1 and the direct-reader layout_ok are FALSE (live 20261203T152157Z: arm 51.7 s released=0 enable=0, boot_latched 52.71 s, release 51.91 s, ready 53.08 s), so it always SKIPPED at the boot gate and never wrote | the one-shot moved to hcc_service_pass() (inside h->lock, directly after the direct-reader poll and before the cfg80211 ready step), called only when hi5622_ete_parity_ready() holds: param != 0 && !attempted && boot_latched && plat_ready && dev_ready && phase READY_TXQ_SYNC/ACTIVE && all four rd.ch[].layout_ok. The six hard gates are unchanged and are re-checked inside the try before any write |
| **B2 W2 mask** | tested bits & 0x0000F800 (dead: bits = status & 0x001F0707) and would have acked the expected status 0x100 (SR-error bit 8) | SR-error field is status[10:8] = **0x00000700**: recorded verbatim, NEVER acked; ack ONLY SR-done bits [2:0] = **0x00000007**; DR-done [20:16] = 0x001F0000 captured, never acked; param > 2 refused (no read, no write) |
| **B3 ack readback** | required readback(CA 0x4003950C) == ack|bits, but A21 1.3 calls the register write-1-to-clear (vendor ISR: read; OR status bits; write) and no live evidence shows a sticky readback | clear-register readback is recorded but NOT compared; the write is verified where it is observable - the acked SR-done bits must clear in the STATUS register on the next read; if still set -> ABORT_ACK_SEM (8), no further writes |
| **B4 0xFFFFFFFF** | exception-mask read was masked/unchecked; channel-enable 0xFFFFFFFF read was reported as a plain gate SKIP | every direct readl in the experiment is 0xFFFFFFFF-checked; any 0xFFFFFFFF -> ABORT_WINDOW (2) = STOP with no further writes (gates, W1/W2 pre-reads, readbacks, status, exception mask) |
| **B5 doc accuracy** | "one new function" (three static helpers); blanket "every read" claim false; stale "no commit/push" line; W2 one-shot vs A21's service-loop timing | this revision-2 report and evidence re-derive every claim; deviations from A21 are listed in sec. 10 |
| **B6 code notes** | raw writel bypassed the NEVER_WRITE guard; the "already attempted" branch clobbered abort before logging; level > 2 behaved as 2; level 1 left excp_after = 0 | experiment writes go through the existing NEVER_WRITE-guarded hcc_writel(); attempted is checked before any state reset; level > 2 is refused; excp_after is set on every validated read |

## 1. Why: the two residual vendor host actions and the ranked falsification fire

A21 re-derived the vendor host ETE bring-up and proved the vendor has **no host start
write** for the D2H direction (the per-channel enable, the device-local ring program and
the D2H notify are all firmware/device acts; the host doorbell exists only for H2D/SR).
Comparing the vendor writes with our arm path leaves exactly two deltas:

* **W1** - the vendor's init-only glue **channel-resource RMW**, CA 0x400392E8
  &= 0xFFFFFC20. It is the only known-missing vendor write in our arm; its cleared-bit
  semantics are [U].
* **W2** - the vendor ISR's **completion-status ack**: status CA 0x40039510 & 0x001F0707
  OR-written into the clear register CA 0x4003950C. Our ete_intr_ack attr reads the
  *clear* register, so it always logged 0 - a missing service, not a start.

A22 ranked **W1 first** and **expected FAIL**: if neither W1 nor W2 moves the direct
reader past 64 nodes within an auth window, the "host can start/repair the engine"
hypothesis is refuted and the remaining levers are firmware-side. This patch makes that
single yes/no fire possible with a default-off, verified, bounded, abort-on-anomaly
experiment.

## 2. What was added (service.c only; one param, three static helpers, one attr)

The patch adds three static helpers - hi5622_ete_parity_excp(),
hi5622_ete_parity_gates() (with hi5622_ete_parity_ready() as the trigger predicate) and
hi5622_ete_arm_parity_try() - plus the module param and the read-only ete_parity attr.

### 2.1 Placement: the post-boot service pass (revision 2; fixes B1)

Revision 1 called the try from hcc_arm_rings, before the CPU release. The gates it
requires are post-boot state, so it could only SKIP (sec. 4.1 has the live timeline).
Revision 2 removes that call and instead calls the try from hcc_service_pass():

* inside the existing h->lock, directly after hi5622_d2h_poll() (the direct-reader pass)
  and before the cfg80211 ready step;
* only when hi5622_ete_parity_ready() holds: param != 0, a fresh attempt, boot_latched,
  plat_ready, dev_ready, phase in {HCC_PHASE_READY_TXQ_SYNC, HCC_PHASE_ACTIVE}, and
  rd.ch[0..3].layout_ok all true;
* the trigger evaluates host-memory fields only (no device IO), so with the default
  param 0 the try is not even called, and the try itself returns on its first line;
* one attempt per module load: st->attempted is set on entry; any gate SKIP or abort is
  final for the load (re-arm needs a module reload; A25/REV2 is "do not retry
  in-session").
The six hard gates are identical to revision 1 and are re-evaluated inside the try
immediately before the first write; the trigger is only the placement/eligibility
condition, never a replacement for a gate.

### 2.2 Param (0644, default 0; param count 93 -> 94, unavoidable and documented)

| value | behaviour |
| --- | --- |
| **0 (default)** | accepted line behaviour unchanged: the trigger does not call the try and the try's FIRST statement returns before any MMIO |
| 1 | W1 only: glue chn_res RMW |
| 2 | W1 + W2: additionally the completion-status ack service |
| > 2 | refused as SKIP (ABORT_GATE, why = "parameter > 2"); no read, no write |

The param may be set at module load or any time after boot; the one-shot fires on the
next service pass (5 ms default cadence) once the post-boot ready state holds.

### 2.3 Hard fail-closed gates (all checked before any write; any failure = SKIP, zero writes)

| bit | gate | expected |
| --- | --- | --- |
| 0 | windows programmed | ctx->bar0 && ctx->windows_programmed |
| 1 | boot complete | hi5622_boot_complete() true (handshake page +8 == 2) |
| 2 | ETE block id | readl(ETE_BAR0+0x00) == 0x0000010A |
| 3 | intr word | readl(CA 0x40039508) == 0x3F201818 |
| 4 | all 7 channel enables | SR0-2 and DR0-3 +0x00 == 1 each |
| 5 | rd layout self-check | rd.ch[0..3].layout_ok all true |

W1 additionally requires the glue pre-read to be exactly the vendor pre-state
0x000003FF (0x00000020 already = INVALID/inconclusive; anything else = SKIP). Every
direct readl in the experiment is 0xFFFFFFFF-checked; a 0xFFFFFFFF read sets
ABORT_WINDOW (STOP) with no further writes.

### 2.4 W1 exact write (one write per load)

| ID | level | CA (BAR0) | operation | expected readback |
| --- | --- | --- | --- | --- |
| W1 | >= 1 | 0x400392E8 (0x3F12E8) glue chn_res | read; require exactly 0x000003FF; hcc_writel(v & 0xFFFFFC20) | == post; vendor pre 0x3FF -> **0x20**; mismatch = ABORT_READBACK, no further writes |

The write goes through the existing hcc_writel() helper, so the NEVER_WRITE CA guard is
in the path (the revision-1 raw writel bypassed it; fixes B6).

### 2.5 W2: corrected mask and ack-readback semantics (fixes B2/B3)

Status word CA 0x40039510, mask 0x001F0707 (A21 1.3): [2:0] SR done = 0x00000007,
[10:8] SR error = **0x00000700**, [20:16] DR done = 0x001F0000. The clear/ack register
is CA 0x4003950C.

* **Ack only the intended completion bits**: acked = status & 0x00000007 (SR done).
* **NEVER ack the SR-error field**: bits & 0x00000700 (which includes the expected
  latched status 0x100 = bit 8) are recorded verbatim and the iteration stops with no
  write. In the documented boot the status is 0x00000100, so W2 performs ZERO writes and
  reports "SR-error bits in status, NOT acked".
* **Never ack a DR-done bit**: bits & 0x001F0000 -> ABORT_DR_DONE, capture rd_status
  immediately, no write (A21 4.2).
* **Write**: ack = readl(CA 0x4003950C); hcc_writel(CA 0x4003950C, ack | acked) - the
  vendor's read+OR sequence; bounded to HI5622_ETE_PARITY_W2_MAX = 4 writes.
* **Ack-readback semantics**: CA 0x4003950C is write-1-to-clear (A21 1.3), so its
  readback has no sticky value and is recorded, not compared. The write is verified by
  re-reading the STATUS register: the acked SR-done bits must be clear; if still set ->
  ABORT_ACK_SEM (8), no further writes.
* Before the write the intr word is re-read and must still be 0x3F201818; after each
  write the firmware exception mask is re-read and must be unchanged; every one of those
  reads is 0xFFFFFFFF-checked.

### 2.6 Abort taxonomy (visible in the attr; no further writes after any abort)

| abort | value | meaning |
| --- | --- | --- |
| OK | 0 | no abort |
| GATE | 1 | a gate failed / unexpected pre-state -> SKIP, zero writes |
| WINDOW | 2 | a read returned 0xFFFFFFFF -> STOP |
| READBACK | 3 | W1 readback mismatch |
| EXCP_MASK | 4 | firmware exception mask (CA 0x00040008 & 0xffff) changed |
| INTR_MASK | 5 | intr word changed under W2 |
| DR_DONE | 6 | status showed a DR transfer-done bit (captured, not acked) |
| INVALID | 7 | W1 pre-state already the vendor post 0x20 (inconclusive) |
| ACK_SEM | 8 | acked SR-done bits still set after the ack write |

### 2.7 Read-only result attribute

ete_parity (DEVICE_ATTR_RO, added to the service group): one line with param,
attempted/abort/why/gates, W1 pre/post/readback, the four W2 status/ack/readback/
status-after quadruples and the exception mask before/after. The show path performs no
device access. The fire read is a single cat.

## 3. Default-off proof (the accepted line is unchanged)

* the param is declared with no initialiser -> 0;
* the trigger hi5622_ete_parity_ready() returns false when the param is 0 (host-memory
  check only) and the try's FIRST statement is "if (!hi5622_ete_arm_parity) return;"
  before any readl/writel;
* the patch adds no raw writel()/writew()/writeb()/iowrite()/memcpy_toio()/PCI-config
  write; the only two experiment write sites call the existing NEVER_WRITE-guarded
  hcc_writel() helper, inside W1/W2 beyond the gates;
* patch 0012 is additions only vs the REV2b base (5 hunks, 1 file, 450 added / 0
  removed lines); no existing arm read/write is modified - hcc_arm_rings is unchanged
  except that the experiment call is not there;
* built module check (objdump --disassemble=hcc_service_pass, where the helpers are
  inlined): the param load + cmp #0 + branch out precedes every experiment MMIO; with
  the param at 0 the default path jumps straight to the mutex_unlock after the
  experiment block (0x66dc in the pinned build). See evidence/A25-patch-verify.txt.

## 4. Runtime gate verification (new in revision 2)

### 4.1 The pre-release placement could never pass (verifier B1, live evidence)

file build/uart-logs/20261203T152157Z-uart-fire-lineA.log (documented fire line):

| log line | time | event |
| --- | --- | --- |
| 676 | 51.732 s | HCC arm ... released=0 |
| 679-685 | 51.77-51.87 s | every SR/DR channel enable reads 0x00000000 |
| 686 | 51.883 s | HCC arm: 7 channels armed ... firmware-owned enable still 0x0 |
| 688 | 51.913 s | release: 0x5a5a -> CA 0x40000108 |
| 762 | 52.713 s | hcc-core: boot_latched data=0x00000001 |
| 787 | 53.042 s | hcc-core: device_ready data=0x00000001 |
| 788 | 53.065 s | D2H DIRECT READY #2: g4 id2 device_ready decoded directly |
| 789 | 53.084 s | cfg80211: ready handshake decoded (phase=READY_TXQ_SYNC, id1+id2) |

The revision-1 call ran 0.98 s before boot_latched and 1.35 s before the ready handshake,
with enables 0 and the reader layout not yet established: the boot gate (bit 1) always
failed first. The revision-2 trigger waits for exactly this post-boot state.

### 4.2 Live post-boot gate values (stored box read-out)

file build/linux-kbuild/waves/round211-intrack-fire/box-out.log (read-only ete_dump on
the documented box boot):

| read-out | value | gate |
| --- | --- | --- |
| handshake page CA 0x001bf000 (+8) | 2 (and golden=1) | bit 1 boot_complete |
| g+0x000 | 0x0000010A | bit 2 ETE block id |
| ch0..ch6 +0x00 | 0x00000001 each | bit 4 all seven enables |
| intr block CA 0x40039508 | 0x3F201818 | bit 3 intr word |
| intr block CA 0x40039510 | 0x00000100 | W2 expected status (bit 8 = SR-error, NOT acked) |

### 4.3 layout_ok (gate bit 5)

rd_chan_layout() sets rd.ch[i].layout_ok in the direct-reader poll that runs in the same
hcc_service_pass immediately before the trigger; the firmware record is self-checked
(chan/send CA + cfg pointer + depth) before any record read (A23 sec. 2, and the A23
witness read the records successfully on hardware). The flag is also visible read-only
to the fire operator BEFORE enabling the experiment: cat rd_status prints "layout=OK" or
"layout=MISMATCH" per DR channel (d2h.c rd_status_show). If any channel is MISMATCH the
trigger never fires (attempted=0, zero writes); the fire plan records that as INVALID.

### 4.4 What a fire would see if the trigger never latches

The attr would show attempted=0, abort=0, param at the set level, and no W1/W2 data.
That means the post-boot ready/layout preconditions never held on that boot (e.g. ready
handshake timeout): INVALID, do not expect the experiment to have written anything.

## 5. PASS / FAIL / INVALID / STOP (A21 4.3, adapted to revision 2)

**PASS (any one, within ~10 s of a client auth attempt):** rd_status nodes advance past
64 and keep advancing; or hcc_events id3 (ETE transfer done) becomes > 0; or mgmt
rx_delivered / ap_mlme rx queued becomes > 0. On PASS record which W moved it (W1 vs W2)
and promote that write out of the experiment param.

**FAIL (expected):** W1 performed with matching readback (ete_parity: abort=0, W1 pre
0x3ff -> post/rd 0x20), boot complete, a client auth attempt inside the window, and after
>= 10 s rd_status nodes still 64, hcc_events id3 == 0 and mgmt rx_delivered == 0. W2 in
the expected boot reports "SR-error bits in status, NOT acked" with writes=0 (status
0x100 only); its verdict is therefore "nothing ackable was latched", not a data loss.

**INVALID (no verdict; do not retry in-session):** W1 pre-read already 0x20 (abort=7) or
any readback mismatch; attempted=0 after ready (trigger never latched); boot not complete;
no client auth attempt in the window; an existing arm readback MISMATCH.

**STOP (capture, power-cycle, do not retry):** any experiment read returns 0xFFFFFFFF
(ABORT_WINDOW); PCIe AER/fatal or SError in dmesg; firmware exception mask changes;
device heartbeat/g4 id4 stops; a channel enable reads back 0 after a write; panic.
Recovery = standard power-off + armed recovery door; MMIO-only, no flash, no
persistence, no firmware patch.

## 6. Pins (revision 2; full detail in evidence/A25-pins.txt)

Built with /home/shibbityshwab/stockparity/tools/build.sh (sha256
bb8c42153e8521e9e5fabbeeeb766550cd569c2496359063e24d56e7f1879bb9; UNCHANGED by revision 2:
EXPECT_PARAMS=94, EXPECT_CC=63).

| item | pin |
| --- | --- |
| clean build gates | CC=63, warnings=0, errors=0, **params=94**, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8, ALL GATES PASS (both builds) |
| builds | built TWICE; module and deploy shas identical both times; saved build-1/build-2 modules byte-identical (cmp) |
| tree module tree/hi5622_wifi.ko | **1,915,556 B, sha256 f43170b76086c5ec8f1a7274e827e2915b7bddacbb911d34bca9d9217297b49f** |
| unstripped deploy artifact | 1,915,556 B, same sha256 |
| **strip-debug deploy artifact** (the fire wrapper's file) | **563,572 B, sha256 7abdb3f82f17bd079e97d652907a1433d4b19da9215b5b348c37ad6bb3296ab9**, 95 params (A28 tree: +mgmt_ctl_parity), .symtab/.strtab kept |
| new patch patches/0012-ete-arm-parity.patch | sha256 **d74661a3ea4bccbc65f2dc9a331ab934ff898b204821f2a1d1831eff76610644**, 20,464 B, 487 lines, 5 hunks, 1 file (service.c), additions only (450/0) |
| patch base (REV2b tree) | service.c 9522c9cc... (tree.leadbase/service.c; unchanged by 0004-0011) |
| edited source | service.c 2ba9a239... |
| patches 0002-0011 | UNCHANGED (the submodule diff for this revision is patch 0012 + A25 + A25 evidence only) |
| KAT sources (unchanged) | sso 95499e6a... (87/87), rx-attrib cc0733a4... (85/85), stock-parity d7c3ff04... (116/116) |

Host-side artifact check: modinfo shows ete_arm_parity:uint (95 params (A28 tree: +mgmt_ctl_parity)); nm shows
hi5622_ete_arm_parity, hi5622_ete_parity, ete_parity_show, dev_attr_ete_parity; the try
and ready helpers are inlined into hcc_service_pass; strings show the ete_parity row.

## 7. Regeneration commands

    # 0. pre-edit copy of the changed file (REV2b base)
    mkdir -p /tmp/a25r2/snapshot
    cp -p /home/shibbityshwab/stockparity/tree.leadbase/service.c /tmp/a25r2/snapshot/
    sha256sum /tmp/a25r2/snapshot/service.c   # 9522c9cc40e0fa75637de6532b222234c4d90d698ecf9ecb78b0c354f6317c9f

    # 1. clean build TWICE (both overwrite tree/artifacts; record the shas)
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a25r2/build1
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a25r2/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect f43170b7... (1,915,556 B) and 7abdb3f8... (563,572 B) both times

    # 2. host KAT (all three blocks; unchanged sources)
    OUT=/tmp/a25r2 bash /home/shibbityshwab/stockparity/tools/run-kat.sh
    # expect 116/116, 87/87, 85/85

    # 3. regenerate the tracked patch from the pre-edit copy + the edited tree
    cd /tmp/a25r2
    diff -u --label a/service.c --label b/service.c snapshot/service.c /home/shibbityshwab/stockparity/tree/service.c > 0012-ete-arm-parity.patch
    sha256sum 0012-ete-arm-parity.patch   # d74661a3...
    cp 0012-ete-arm-parity.patch /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/opensource/docs/incoming/wifi-emission-control/next/trackA/patches/

    # 4. verify forward + reverse + regeneration identity
    rm -rf /tmp/a25r2/fwd2 /tmp/a25r2/rev2 && mkdir -p /tmp/a25r2/fwd2 /tmp/a25r2/rev2
    cp -p /tmp/a25r2/snapshot/service.c /tmp/a25r2/fwd2/service.c
    cp -p /home/shibbityshwab/stockparity/tree/service.c /tmp/a25r2/rev2/service.c
    ( cd /tmp/a25r2/fwd2 && patch -p1 -s < ../0012-ete-arm-parity.patch )
    cmp /tmp/a25r2/fwd2/service.c /home/shibbityshwab/stockparity/tree/service.c
    ( cd /tmp/a25r2/rev2 && patch -p1 -R -s < ../0012-ete-arm-parity.patch )
    cmp /tmp/a25r2/rev2/service.c /tmp/a25r2/snapshot/service.c

    # 5. default-off proof
    sed -n '/static void hi5622_ete_arm_parity_try/,/st->attempted = true;/p' /home/shibbityshwab/stockparity/tree/service.c
    grep -n 'hcc_writel(ctx, glue_off' /home/shibbityshwab/stockparity/tree/service.c
    grep -n 'hcc_writel(ctx, intr_off + 4u' /home/shibbityshwab/stockparity/tree/service.c
    objdump --disassemble=hcc_service_pass <ko>          # param load/cmp/branch before MMIO

## 8. Risks (fire plan must account for these)

1. **W1 now writes post-boot** (revision-2 placement; the gates require
   boot-complete/ready/enables/layout, so W1 can no longer run at the vendor's
   pre-release moment - see sec. 10). The write is the same value/mask; the cleared-bit
   semantics of glue CA 0x400392E8 are [U]; a bad value could wedge the glue/ETE path.
   One write per load, MMIO-only, reverted by a power-cycle (no flash/firmware/PCI-config
   persistence).
2. **W2 writes the ETE intr clear register CA 0x4003950C** (write-1-to-clear OR of the
   acked bits). At most 4 writes; only SR-done bits; NEVER the SR-error field (including
   the expected status 0x100) and never a DR-done bit - so in the expected boot W2
   performs zero writes and only records the latched 0x100.
3. A bad write can wedge the ETE/PCIe path: the fire must have the recovery door armed
   and a power-cycle at hand; abort/STOP on any anomaly (0xFFFFFFFF window,
   readback/status mismatch, exception-mask change, AER/SError in dmesg).
4. Default-off: with ete_arm_parity=0 there is no read and no write from this experiment.
5. No new host memory, no DMA, no firmware-RAM write, no mailbox write, no rmmod.
6. layout_ok is the only gate whose live value is not in a stored read-out; the fire
   plan reads it read-only via cat rd_status before enabling the param.

## 9. Evidence map

* evidence/A25-build-gates.txt, A25-build1-gates.out, A25-build2-gates.out - the two
  clean builds and their identical shas (params=94)
* evidence/A25-build-determinism.txt - module and deploy artifacts byte-identical
  (cmp) across the two builds; local saved modules under build/linux-kbuild/a25-r2/
* evidence/A25-build1.log, A25-build2.log - raw build logs
* evidence/A25-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A25-patch-verify.txt - forward+reverse apply, regeneration identity,
  additions-only, forbidden-CA scan, default-off source + built-module proof, W2 mask
  and ack-semantics derivation
* evidence/A25-placement-gates.txt - the live placement timeline (B1), the new trigger,
  post-boot live gate values and the layout_ok/W2 expectations
* evidence/A25-pins.txt - every sha/size, the param/gates/writes/abort table and risks
* local (gitignored) build evidence: build/linux-kbuild/a25-r2/
* A21/A22 were not edited.

## 10. Reconciliation with A21 and scope notes

* **W1 timing vs A21 4.1.** A21 said boot-complete is not required for W1 because the
  vendor does the RMW before release. Revision 2 deliberately requires it: the verifier
  B1 demanded a post-boot trusted context, and the live boot proves the pre-release
  point cannot pass the other gates. The experiment therefore asks "applying the same
  glue RMW to an already-running, already-stalled engine - does it change engine
  behaviour?", not "is a vendor init-time RMW missing". This is a stated deviation; if
  W1 PASSes, a follow-up can decide whether a pre-release variant (with a revised gate
  set) is worth a separate fire.
* **W2 timing vs A21 4.2.** A21 describes W2 as a service-loop action at most once per
  100 ms; revision 2 keeps the bounded one-shot (max 4 writes) that revision 1 had. The
  deviation is not a safety issue (bounded, verified) but it is recorded here: the
  one-shot cannot exercise the periodic service cadence.
* **Every-read claim** is scoped to this patch's own direct readl calls (gates, W1/W2
  pre-reads, readbacks, status, exception-mask). Existing helper reads (e.g. inside
  hi5622_boot_complete) are unchanged accepted-line code.
* **No commit/push.** This revision is a host-only working-tree change. (Revision 1 was
  committed by the lane at opensource 2c22eea; the verifier's B5 "no commit/push" line
  referred to that state. This revision neither commits nor pushes.)
* **Other A-reports' shared-artifact pins.** Revision 1's edit updated the shared
  module/deploy pins in A10/A11/A13/A15/A16/A18/A19/A23 to the revision-1 values.
  Revision 2 changes those artifact pins again, but the replacement task's write scope
  is this A25 report + patch + A25 evidence only, so those rows were NOT touched and are
  stale for the revision-2 artifact; the lane owner must re-pin or redirect them.
* host-only: no router/SSH/fire/bench contact; REPORT.md, EVIDENCE-INDEX.md, STATUS.md
  and the ledger were not touched; nothing committed or pushed.
