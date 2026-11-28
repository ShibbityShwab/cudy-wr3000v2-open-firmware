# REPORT - wifi-two-cycle: the original create-first order + the key-0x0064 second (bind) cycle

**Lane:** `wifi-two-cycle`, HOST-ONLY build lane (no device contact, no build
on the device, no fire; the Lead fires). Builds the fix named by the
`wifi-vap-order` fire's measured deadlock (ledger 2026-11-28 15:10): the
`vap_order_fix=1` reorder moved the key-0x0064 VAP create after `ap_chan` and
the 0x0124 channel worker then found no module context (word 0) so the driver
correctly REFUSED the AP; the ORIGINAL create-first order lets the channel
work but (the measured premise) the create's conditional bind is skipped when
the band object is published later, so the 0x0065 worker's G1/G2 gates skip
the 5G beacon staging. The two-cycle keeps the create FIRST and adds a second,
minimal **bind cycle** after the band publish and immediately before the
0x0065.

**Deliverables:** [FIRE-RECIPE.md](FIRE-RECIPE.md) (the attended rung + the
readbacks + the verdict table), [PROBE-PACK.json](PROBE-PACK.json) (the read
map), [patches/0001-wifi-two-cycle.patch](patches/0001-wifi-two-cycle.patch)
(the 6-file source delta: 2 new + 4 modified), `tools/` (the host KAT +
plan-equivalence + pin scripts), `evidence/` (the clean build, the KAT, the
default-inertness proof, pins, the parameter delta). The artifact stays local
(gitignored by policy):
`/home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko` (pins in
[evidence/04-pins.txt](evidence/04-pins.txt); see §5). No vendor byte is
reproduced in this document; addresses are decoded facts of the committed
lanes (`wifi-fw-admit`, `wifi-fw-beacon-tx`, `wifi-beacon-stage`,
`wifi-boot-gate`, `wifi-5g-gates`, `wifi-vap-order`).

---

## 0. THE ANSWER (one paragraph)

Build a drop-in replacement of the 83-param vap-order fire module with **one
new fail-closed parameter, `vap_two_cycle`** (default 0 = the plan byte-identical,
proved against the unmodified base tree over all 4096 knob combinations). With
`vap_two_cycle=1` the ladder keeps the **ORIGINAL create-first plan order**
(the 0x0124 channel worker needs the create's module context - the measured
deadlock), forces `vap_order_fix=0` (logged), and inserts **one kernel-side,
no-frame step, `bind_cycle`**, directly after the 0x0006 interval re-stage and
immediately **before `vap_start_g0`**: it reads the live
`u32[mctx+0x4B0]`/`u32[mctx+0x4B8]`/band-VAP-list/publish words and, **only
when the create demonstrably skipped its conditional bind** (`b4b8 == 0` and
an empty band-VAP list), completes the exact vendor stores the key-0x0064
worker's tail would have made - `u32[mctx+0x4B0] = u32[bandobj+0x1A00]`,
`u32[mctx+0x4B8] = bandobj` (CA 0x44BBC/0x44BC2), plus the band-VAP list
append `u8[bandobj+0x12] = 1`, `u8[bandobj+0] = module` (CA 0x44BF8-0x44C32) -
through the existing gated `hi5622_fw_ram_write()`; the already-bound state is
a logged **no-op with no device write**, and every inconsistent state fails
closed before the 0x0065. A FULL second key-0x0064 create was **rejected**:
its own memset (CA 0x44A80) would wipe the +0x494 identity copy and the
`mctx+0x4AC` start-helper object the 0x0124 worker wrote, its create helper
re-allocates `mctx+0x190` (orphaning the VAP object), and it re-appends the
module to the band-VAP list (count 2 = the G2/G3 double-bind state) - and no
narrower firmware message reaches the bind block (only key 0x0064 does).
Build: 0 warnings / 0 errors, 58 objects; 50/50 host KAT checks + 16/16
runner gates; 84 params (base 83 + `vap_two_cycle`); vermagic
`6.18.60 SMP mod_unload ARMv7 p2v8`.

## 1. The dependency loop, exactly

Measured (ledger 2026-11-28 15:10, the vap-order fire): with
`vap_order_fix=1` the create runs after `ap_chan`; the 0x0124 channel worker
then leaves the firmware module channel context word 0 and the driver's
channel-activation gate refuses the AP
(`... did not report channel=40 band=1 valid after 300 ms (word=0)`).
The create must therefore stay **plan step 1**.

The 5G worker chain and the bind (committed decodes):

```
key-0x0064 worker CA 0x449E4 (table A row 1 - the ONLY route to the bind)
  0x44A80  memset(ctx+0x490, 0, 0x6B0)       <- wipes any PRE-create host write
  0x44AAC  create helper CA 0xFE6BC           <- allocates/replaces ctx+0x190
  0x44B70  r0 = band object (CA 0xA4FC8)
  0x44B76  r1 = r0 + 0x1A00 ; 0x44B7A ldr r3,[r1] = the published per-link
  0x44B7C  cbnz r3 -> 0x44BBC ; else log 0x2CC, return 0x8B2D, NO STORE
  0x44BBC  str.w r3,[ctx+0x4B0]   <- G2's word = u32[bandobj+0x1A00]
  0x44BC2  str.w r0,[ctx+0x4B8]   <- G1's word = bandobj
  0x44BC6  str.w r3b,[ctx+0x4B4]  <- the bank record (not on the G1/G2 path)
  0x44BF8..0x44C32  band-VAP list append (count byte bandobj+0x12,
                    entry byte bandobj+count = the create body's module id)
key-0x0065 worker CA 0x46394:
  0x463D4  r10 = u32[mctx+0x4B8] ; 0 if zero: log 0x51E, return 100   <- G1
  ... FSM start, MAC VAP start, AP branch, G12 mctx[0x0E]=1 ...
  0x46450  r6 = u32[mctx+0x4B0] ; if zero: log 0xFA, skip to the tail <- G2
  ... allocations (G3) ... 0x46714 store entry1+0x48 (the beacon staging)
```

The driver's own `vap_start_g0` precheck additionally requires the band-VAP
list to hold EXACTLY one entry equal to the module index (G2/G3), and G16
requires `u32[mctx+0x4B0] == u32[bandobj+0x1A00]` - so completing only the two
words would not be enough if the create skipped its list append: the driver
would refuse before the 0x0065. The second cycle therefore completes the
vendor store set (words + list), never more.

**Pair mapping correction.** The lane brief sketched
`mctx+0x4B8 = u32[bandobj+0x1A00]` / `mctx+0x4B0 = ...`; the committed
instruction decode (CA 0x44BBC stores r3 = the published word into +0x4B0,
CA 0x44BC2 stores r0 = the band object into +0x4B8) and the sibling lanes'
tables (`wifi-fw-admit` TABLES T2, `wifi-fw-beacon-tx` TABLES T6) disagree:
`+0x4B0` = the published per-link, `+0x4B8` = the band object. This lane
implements and KATs the instruction-level mapping.

## 2. Why NOT a second key-0x0064 create (the re-entry analysis)

The brief asked for the safest of: a second create, a narrower bind message,
or the host write. A full second create is **unsafe on the fired lineage**:

1. **It re-runs the memset** CA 0x44A80 over `ctx+0x490..+0xB3F`: that wipes
   the `u32[mctx+0x4AC]` start-helper object the 0x0124 channel worker wrote
   (the 0x5F450 chain consumes it; `wifi-fw-chan-worker` decode) and the
   `mctx+0x494` identity copy the key-0x0000 set_mac worker wrote
   (`wifi-fw-admit`), so a create placed after `ap_chan` would re-create the
   very channel state it needs.
2. **It re-allocates `mctx+0x190`** (create helper CA 0xFE7E4): the VAP object
   the key-0x0000 identity and (if placed later) the 0x0127 beacon template
   live in is replaced; the pointer the 0x0065 worker dereferences at
   CA 0x46470 would be a fresh, unstaged buffer.
3. **It re-appends the module to the band-VAP list** (CA 0x44BF8-0x44C32):
   whenever the first create DID bind (measured on at least one lineage - see
   §6), the list becomes `count=2, entry0=4/0`, the exact double-bind state
   the beacon-variance lane proved CA 0x4AE7C and the driver's G2/G3 refuse.
4. **No narrower message exists.** The bind block is inside the key-0x0064
   worker tail (CA 0x44AF2-0x44C60); table A row 1 (key 0x0064) is its only
   dispatch route (`wifi-vap-start` table), so any re-trigger is a full create.
5. The "double-start self-teardown" caution is about a second **0x0065**
   (`wifi-beacon-state-0065` §6, the trailing `ap_vap_start`), not the
   0x0064 - but points 1-3 are reason enough on their own.

The **host write** is viable this time because the earlier host-bind failure
wrote BEFORE `start_ap` and the create's memset wiped it; this write runs
after the create's dispatch (plan step 1 plus the channel-activation wait and
the 0x0006 re-stage prove it) and nothing on the ladder wipes `+0x490..`
again (the only writers are the create and the VAP stop, which this rung
never posts).

## 3. The chosen second cycle - the bind completion step

Plan position (with `vap_two_cycle=1`; 15 steps, the create group still first):

```
vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan
chan_tx_cali ap_ssid ap_cfg bcn_interval bind_cycle vap_start_g0 band_start
ap_vap_start
```

The step is a **no-frame kernel action** (`hi5622_scan_post_bind_cycle`); the
pure decision is `hi5622_bind_cycle_plan()` in the new portable unit
`hi5622_bind_cycle.{c,h}`. Inputs: module index, band, and the live
`mctx`, `u32[mctx+0x4B0]`, `u32[mctx+0x4B8]`, list count/entry,
`u32[bandobj+0x1A00]`. `bandobj = 0x15CA08 + 0x1B68*band` (band0 = 0x15CA08,
band1 = 0x15E570 - the committed boot-gate table, bench-live in the F2/G6a/R5
fires; the driver already reads the band-1 publish at the fixed
CA 0x15FF70).

| live state | decision |
| --- | --- |
| `b4b8 == bandobj`, `b4b0 == published != 0`, `count == 1`, `entry0 == module` | **no-op** (the create's bind ran; no device write, the 0x0065 proceeds) |
| `b4b8 == bandobj`, `b4b0 == 0`, `count == 1`, `entry0 == module` | write the two words only (per-link repair) |
| `b4b8 == 0`, `b4b0 == 0`, `count == 0`, `published != 0` | **write** `+0x4B0 = published`, `+0x4B8 = bandobj`, `bandobj+0x12 = 1`, `bandobj+0 = module` (the skipped-bind completion) |
| `published == 0` in either write case | `-EAGAIN`: bounded poll (10 ms x 10 = 100 ms) then refuse |
| `b4b8` bound to the OTHER band object | `-EIO` refuse (never retarget a bound ctx silently) |
| `b4b0 != published` with `b4b8 == bandobj` | `-EIO` refuse (repointed per-link - the build would land on an orphan record) |
| `b4b8 == 0` with `count != 0` or `b4b0 != 0` | `-EIO` refuse (partial bind / list without the bind - impossible from the worker, never fabricated) |
| `b4b8 == bandobj` with `count != 1` / `entry0 != module` | `-EIO` refuse (double-bind state: reload with `ctx_create_band=0` or power-cycle) |
| `mctx == 0` / bad band / bad module | `-ENODEV` / `-EINVAL` |

Every write goes through the existing gated `hi5622_fw_ram_write()`
(region-5 window, range-checked, the CA 0x400392F0 NEVER-WRITE gate), is read
back and verified; a write that does not land aborts the AP start before the
0x0065. The step logs the full pre state (the first dmesg line to print
`count`/`entry0` at the 0x0065 step) and the final readback, with the recipe
host phys.

## 4. The code changes, exactly

| file | change |
| --- | --- |
| `hi5622_bind_cycle.h` (new) | decoded facts (band-object table, publish/list/bind offsets, the 100 ms bound), the parameter contract `HI5622_BIND_CYCLE_PARM_MAX=1`, `hi5622_bind_cycle_bandobj()`, `hi5622_bind_cycle_check()`, the pure `hi5622_bind_cycle_plan()`, the verdict/status helpers. No kernel/device dependency (host-testable). |
| `hi5622_bind_cycle.c` (new) | the pure decision table of §3 + the sysfs status line. |
| `hi5622_scan_logic.h` | `HI5622_BEACON_STEP_BIND_CYCLE` (MAX 15 -> 16), the new `vap_two_cycle` plan argument + doc, `HI5622_BEACON_TWO_CYCLE_MAX`, includes the bind-cycle contract. |
| `hi5622_scan_logic.c` | the plan emits `bind_cycle` exactly once for `vap_two_cycle=1`, directly after `bcn_interval` and directly before `vap_start_g0`; the step name. Default output byte-identical (4096/4096 combinations). |
| `hi5622_scan.c` | the `vap_two_cycle` parameter (0444, default 0), the fail-closed gate before any frame, the effective order (`vap_order_fix` forced to 0 when armed, logged), the plan call, the create-first placement made explicit through `order_fix`, the `hi5622_scan_post_bind_cycle()` kernel action + its call site before the 0x0065, the sysfs status line, counters. |
| `Kbuild` | `hi5622_bind_cycle.o` in the module object list. |

Parameter gates (fail closed, before any frame):
`vap_two_cycle > 1` refused `-EINVAL`; `=1` requires `beacon_static=1` and
`vap_start_g0=1`; `vap_order_fix` is forced to 0 and the force is logged
(the combination only has a meaning in the original order).

## 5. Build, KAT, pins

| item | value |
| --- | --- |
| artifact | `/home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko` |
| sha256 / size | `320cba6c7dd556edd198cf9ede88e630c4619993210ee7938c7863180d4110ac` / 437,432 B |
| params / vermagic | 84 (prior 83 + `vap_two_cycle`; none dropped) / `6.18.60 SMP mod_unload ARMv7 p2v8` |
| build | the fired lineage's upstream-target 6.18.60 KDIR + gcc-14.4.0 musl; **58 CC, 0 warnings, 0 errors** ([evidence/01-clean-build.log](evidence/01-clean-build.log)); the rebuild is deterministic (unstripped == the tree build) |
| `.text` sha256 | `9184ea60ad0b2e3a048611c9728d69cca49e19d770a8d98b79ca36fec02259e3` (prior `70b02429…`); `.text.unlikely` unchanged |
| host KAT | **50/50** checks ([evidence/02-host-kat.txt](evidence/02-host-kat.txt)): the parameter gates, the plan order (bind_cycle directly after bcn_interval / directly before vap_start_g0, create group still step 1), the write values, all fail-closed states, the recipe host phys, the status line |
| runner gates | **16/16** ([evidence/03-run-kat.txt](evidence/03-run-kat.txt)): the KAT + the compile flags + the source-wiring greps (param, forced order, call site before the 0x0065 post, the two gated writes, the Kbuild entry, the status line) |
| default inertness | `vap_two_cycle=0` plan == the unmodified base tree's plan for **all 4096 knob combinations**, byte-identical dumps ([evidence/07-plan-equivalence.txt](evidence/07-plan-equivalence.txt)) |
| reproduction | the tracked patch applied to a fresh copy of the unmodified base tree builds to the **same slim artifact sha** (`320cba6c…`), 0 warnings ([evidence/09-reproduce.txt](evidence/09-reproduce.txt)) |
| pins | `pin: ALL GATES PASS` ([evidence/04-pins.txt](evidence/04-pins.txt)) |

## 6. What the fire decides - and the honest caveat

The rung is self-discriminating because the bind-cycle step logs the live
state before acting:

* **bind_cycle pre shows `b4b8=0`/list empty -> the step COMPLETES the bind,
  then the 0x0065 posts.** If `entry1+0x48 != 0` and the 5200 MHz beacon
  appears: the G1/G2 skip theory is confirmed and the two-cycle is the fix.
* **bind_cycle pre shows `b4b8`/`b4b0` already live -> the step is a no-op**
  (the create's conditional bind ran in that boot). The rung then measures
  the original order with live bind words: if the staging still skips, the
  G1/G2 bind theory is **falsified** and the skip is downstream (the
  2026-11-28 12:00/12:45 fires' "before the allocations" finding), and the
  `bind_cycle pre` line is the decisive datum.
* **bind_cycle REFUSED (`-EIO`)** -> the bind/list state is inconsistent (the
  double-bind signature): the AP start aborts before the 0x0065, no fault;
  reload with `ctx_create_band=0` (a 5G rung must leave the 5 GHz band-VAP
  list to the plan's single create) and re-fire on a fresh boot.

Honest limits: the band-object table (0x15CA08 + 0x1B68*band) is a decoded
constant of this firmware image (deterministic RAM layout, verified live in
three committed fires); the bind words are the only firmware state the driver
fabricates, only in the demonstrably-skipped case and only with the vendor's
own values; the rung is a research-bench host-write step, not an
upstreamable driver behaviour (a real fix remains the firmware-side ordering /
the vendor's synchronous create bind). One meaning per module load; a fresh
boot per sample set.

## 7. Evidence index

| claim | artifact |
| --- | --- |
| the source delta | [patches/0001-wifi-two-cycle.patch](patches/0001-wifi-two-cycle.patch) |
| the build environment + 0-warning clean build | [evidence/00-build-env.txt](evidence/00-build-env.txt), [evidence/01-clean-build.log](evidence/01-clean-build.log) |
| the host KAT | [evidence/02-host-kat.txt](evidence/02-host-kat.txt), [evidence/03-run-kat.txt](evidence/03-run-kat.txt) |
| artifact pins + parameter delta + section hashes | [evidence/04-pins.txt](evidence/04-pins.txt), [evidence/05-params-prior.txt](evidence/05-params-prior.txt), [evidence/06-params-new.txt](evidence/06-params-new.txt) |
| default inertness (4096 combinations) | [evidence/07-plan-equivalence.txt](evidence/07-plan-equivalence.txt) |
| patch -> clean-copy -> artifact reproduction | [evidence/08-patch-verify.txt](evidence/08-patch-verify.txt), [evidence/09-reproduce.txt](evidence/09-reproduce.txt), [evidence/10-verify2-build.log](evidence/10-verify2-build.log) |

Regeneration (host-only): `tools/run-kat.sh` (KAT + inertness + wiring),
`tools/pin.sh` (pins), from the lane directory. The compiled test binaries
and the two 4096-row plan dumps are local
(`/home/shibbityshwab/twocycle/evidence/`), not tracked.
