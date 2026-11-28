# FIRE-RECIPE - wifi-5g-gates: one read-only gate-naming boot, then the driver order/gate fix

**Lane:** `wifi-5g-gates` (report: [REPORT.md](REPORT.md), read map:
[PROBE-PACK.json](PROBE-PACK.json)). Host-only RE; **the Lead fires**. No
firmware patch is built by this lane - the firmware under test stays the
committed PD4/PD19 image. The fix is a **driver** change (plan order + a
bind wait + the field-B one-liner), built with the existing module build
scripts of the fired R5 lineage.

Prerequisite discipline (AGENTS.md): `tools/bench-link.sh` PASS (the
USB-Ethernet **by MAC `00:e0:4c:68:02:14`**, never the phone tether),
recovery door READY (`tools/recovery-card.sh`), UART capture read-only to an
absolute path (`tools/uart-capture.sh`), one fresh boot per sample set, no
typing into the tty, no blind flash, `STATUS.md` names the delivery plan.

## Deliverable of this lane

| item | value |
| --- | --- |
| firmware | unchanged: the PD4/PD19 image already in the slot plan |
| patch | **none** (the fix is driver-side; no `fw_patch_builder` recipe) |
| driver diff | 3 points (section P1) on the fired R5 module source |
| gate it must clear | G1 `u32[mctx+0x4B8] != 0` (log `0x51E`), then G2/G3/G4/G5 |

## The line to reproduce

The exact last-attempt 5G line (`../wifi-band1-start-send-5/FIRE-RECIPE.md`):
`band5g=1 vap5g=1`, the C2 with `ctx_create_band=1`, the ch40 AP,
`vap_add_index=0 vap_start_module=0`, `vap_start_g0=1`, `ap_start_mode=0`,
`beacon_static=1 beacon_vap_start=1`, `desc_table=1 dfs_mode=1 band_start=1`,
`ap_chan_wait_ms=300`, UART capture running before the ladder, the external
5200 MHz observer available. Keep every parameter identical except the module
build under test.

## P0 - the read-only gate-naming boot (fresh boot, no fixes)

Sample **S-0** at the 0x0065 step (the driver's pre-post pack is the marker;
add the two missing rows to its print), **S-1** after AP-ENABLED, **S-2** one
beacon interval later. All reads are `bar0read`; nothing is written.

| # | read | host phys | decision |
| --- | --- | ---: | --- |
| C0b | `ctx+0x4B8` (G1) | `0x407D1C10` | 0 -> **G1 is the skipped gate** (log `0x51E`); != 0 -> G1 open |
| C0a | `ctx+0x4B0` (G2) | `0x407D1C08` | 0 with C0b != 0 -> ctx mismatch (field B) -> G2; 0 with C0b 0 -> the bind never ran |
| C0c | band-1 publish `u32[bandobj+0x1A00]` | `0x40817F70` | read at S-0; 0 -> the create ran before the band publish |
| C0d | band-1 per-link `+0x6C4/+0x6C6` dword | `0x4082E0DC` | `0x00010010` -> a state exists (then C0f must be != 0); 0 -> G3 open |
| C0e | band-1 per-link `+0x6C6` byte | `0x4082E0DE` | 1 at S-0 with C0f 0 -> impossible off the vendor writer -> re-read |
| C0f | `entry1+0x48` | `0x401D65E0` | the staging datum; 0 at S-1 -> skip confirmed |
| C0g | `entry1+0x116` **byte** | `0x401D66AE` | 0..63 -> the sub-3 build ran; `0x100`/`0x01` -> not a stamp |
| C0h | band-0 controls | `0x40816408` / `0x40817E08` / `0x4082D2B4` / `0x401D64C8` | a 2.4 AP record appearing exonerates the allocator |
| C0i | UART log ids | - | `0x51E` -> G1; `0xFA` -> G2; `0x517` -> G0; `0x106`/`0x10F` -> G4/G5 |

**P0 verdict:** C0b = 0 with C0c = 0 is the expected signature of the G1
diagnosis; C0b != 0 with C0a = 0 is the G2/field-B signature; both non-zero
with C0f = 0 needs P1's gate anyway (it is the fix's own precondition).

## P1 - the driver fix (build, no fire)

On the fired R5 module source tree (the tree of the deployed gate-inverted
module), three points (details in [REPORT.md](REPORT.md) §4):

1. **Order:** `hi5622_beacon_plan()` - move `VAP_ADD` from step 1 to
   **after `CHAN` (`ap_chan`) and immediately before `VAP_START_G0`**; move
   the start_ap `vap_add` post site with it.
2. **Gate:** in `hi5622_vap_start_g0_precheck`, add
   `u32[mctx+0x4B8] != 0 && u32[mctx+0x4B0] != 0` with a bounded retry
   (300 ms, `-EAGAIN` after) before the 0x0065 post.
3. **Field B:** in `vapscan_vap_start()`, `gp.field_b = (u8)p->module;`
   (fail closed on `> VSF_MODULE_MAX`); one module-index source for the add
   and the start.

Build with the lane's `tools/build-*.sh` (the same host build that produced
`9bf1d846…`), record the module sha256 + `.text` sha256 + parameter count +
the host tests, then run the source selftest with the updated G-set
(the R5 order test and the gate test both move: the plan order string gains
the new position of `vap_add`). Artifacts stay local/gitignored - never
committed.

**P1 build PASS** = 0 warnings, the plan/step witness prints the new order,
the host selftest passes with the bind gate, the R5 byte-identical frames
(KAT 40-B 0x0065, 33-B 0x0242, 184-B ap_cfg) unchanged.

## P2 - the fire (fresh boot, one rung)

1. Load the P1 module on the unchanged firmware, same line as P0.
2. Bring up the ch40 AP; sample S-0/S-1/S-2 + the UART capture + the
   5200 MHz observer scan.
3. **PASS** = `ctx+0x4B8 != 0` and `ctx+0x4B0 != 0` at S-0,
   `entry1+0x48 != 0` at S-1, `perlink+0x6C4` dword = `0x00010010`, the
   5200 MHz beacon on air, no `0x51E`/`0xFA` in the UART, page golden:1 /
   mask 0, AP-ENABLED identical to the last attempt.

## Stop rules

* read-only until the module load; the only writes in this rung are the module
  load itself (no RAM host writes, no firmware writes);
* **never** write the SMAC DTCM table (`0x401D6xxx`), the per-link objects or
  the entry words; never read the RC misc window `0x10160000..0x1016FFFF`;
* one fresh boot per sample set; no AP restart inside a boot (the single
  0x0065 rule - a double post tears the first build down);
* any read fault / page anomaly -> stop, power-cycle, record; a non-golden
  boot is not a datum.

## Datum to record

S-0/S-1/S-2 of C0a..C0i, the UART ids around the 0x0065, the host scan
result, the golden-page/mask state, the module pin, and the P2 PASS/PASS-rows
table.
