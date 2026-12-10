# PROJECT FINAL INDEX - clean-room hi5622 driver on luofu v2 (Cudy WR3000 v2)

**Updated:** 2026-12-13. One-page index of locked deliverables, evidence anchors and the remaining owner-only gates for the closed-out bench project.
**Driver package (current):** A118-fix71b - module `bffe25d5`/2,356,664 B/**121 params**, deploy `9fe0d0bd`/738,200 B/121, patch 0088 `0a412953` (246,923 B/5,761 lines/107 hunks/20 files), report `6fe97435` (redacted), pins `39467b84` (redacted). Full KAT 28/28 exit 0 (TrackA-5 `stock_setmac_once` 87/87, A68 120/120, A60 13/13, A56 24/24), harness 55/55.
**Records:** REPORT through 630+, EVIDENCE-INDEX through EV-793, DECISIONS through D288, BENCH-LOG through 250; root and opensource repos pushed each milestone.

## 1. LOCKED DELIVERABLES

| Deliverable | Path | sha256 |
|---|---|---|
| **TX DATA-PLANE PROOF** (original mission target) | `opensource/docs/incoming/wifi-emission-control/next/trackA/TX-DATA-PLANE-PROOF.md` | `4f534a02…` |
| **WPA3-SAE LANE - FINAL REPORT** (honest documented negative) | `opensource/docs/incoming/wifi-emission-control/WPA3-SAE-LANE-FINAL.md` | `486029e0…` |
| **0x0B defect characterisation + host-lane closure** | REPORT 624-629, D282/D284/D287, memo `build/audit/a118fix66-decode.md` | memo `ff925cdb…` |
| **PROJECT FINAL INDEX** (this file) | `opensource/docs/incoming/wifi-emission-control/PROJECT-FINAL.md` | (see repo) |

**TX data plane proof:** round385-a111 attempt7, module `20be382a` - A33 PASS-FULL, A96 ping 2/2, A69 `prot_to_client=39`; boot-intermittency caveat documented.

**WPA3 lane closure:** V2 `ctl[7]=0x50` applied (`cls5h st=4 rpctl=01/00/50`) chain flat; V1 deferred cadence verified (`dfr=4/4/0`) chain flat; V5 `ctl[4]=0x00` wire-verified (`rpctl=00/00/50`) chain flat; `cls5qd` proved CA `0x60860` fallback NOT taken; Option-A guarded carrier lane ran 5/5 boots (sticky `hls=1`) with ZERO `0x888e` on air; firmware decode: g0-id6 route selector `ctl[4]` at `0x602B4`, CA `0x60860` → CA `0xBFE54` queue manager vs `0x60332` descriptor lane.

**Original 0x0B delivery defect - firmware-side, HOST LANE STOPPED (D296):** the last hypothesis (MAC-stamped SPLIT route to the firmware-local g1 id0x14/0x15 report path) was REFUTED by range-validated read-only instrumentation: the g1 item[20]/[21] counters read ZERO across the whole genuine no-auth boot (final n=144 and all 23 in-window samples; pointer chain g1=0x001191b8 valid) while chip501=0x02, lastauth=0/0/0 and the A16 RXCTX cc counters were static 0 => the frames never reached the local-report path and were not dropped at the observed gates => the drop is PRE-CLASS/LOG-FREE in the firmware MAC/RX intake; not addressable read-only, no host driver work remains, firmware patch = owner approval only. Earlier characterised evidence: no-auth boot class has a VALID RX filter (`fv=1/filt=0x3c15`) and 17 mgmt frames delivered (`seen=17 ok=17 drop=0`) yet ZERO auth-subtype frames reach the host (`auth=0`; `auth_to_client=0` vs `auth_from_client=15`), while the firmware deposit path is live (`dr0 in/deposited/notify=227/227/227`, `enable=1`) and A27 routing words read `w115=0x00/w40=0`. Levers: **R1 NOT APPLICABLE** (`rearm=0/0/0/0` early-out), **R2 NOT IMPLEMENTED**, **R3 executed exactly once** (`r3=1/1/0/1`) and insufficient; **MGMT RX filter/bitmap lane CLOSED** (filter is a plain subtype bitmask; bit 11 = subtype 0x0B already set; coverage not boot-state-dependent; R4 would be a no-op). => the defect is firmware-side frame-class routing/host-list handling; applying a firmware patch requires **explicit owner approval**.

## 2. HOW TO REPRODUCE / RE-VERIFY

* Bench facts and recovery: `BENCH-FACTS.md`, `tools/bench-link.sh`, `tools/recovery-card.sh`.
* Package pins: `opensource/docs/incoming/wifi-emission-control/next/trackA/evidence/A118-fix-pins.txt`.
* Firmware/tree: patch 0088 in `opensource/.../patches/0088-a118fix-wpa3-assoc-forward.patch` + driver tree; full KAT `run-kat.sh` all 28 blocks.
* Waves/evidence: `build/linux-kbuild/waves/round385-a111` (TX proof), `round437-a118fix39d` (radiating datum), `round449-462` (WPA3 lever negatives), `round462-a118fix64/prior-fire/noauth-valid-filter-r1-not-applicable` and `round463-a118fix65/prior-fire/noauth-r3-insufficient` (0x0B evidence). All `build/` paths are gitignored local evidence.
* Firmware decode memos: `build/audit/a118fix51-decode.md` (`df8b0a6b`), `a118fix56-decode.md` (`4945c090`), `a118fix58-decode.md` (`3d85b810`), `a118fix66-decode.md` (`ff925cdb`).

## 3. REMAINING WORK = OWNER-ONLY

1. **Firmware patch decision** for the firmware-side 0x0B delivery gate: a read-only proposal memo (`build/audit/a118fix67-proposal.md`, in progress) will give exact patch points, risk, rollback and test plan; **applying it requires explicit owner approval** and is otherwise out of scope.
2. **OpenWrt PR-1 posting gates**: (a) real legal name/e-mail for the kernel DCO `Signed-off-by` + MAINTAINERS entry; (b) owner approval of the v2 30-patch posted form; (c) one attended Path-B bootstrap install on inactive pair B (recovery armed) with `platform_do_upgrade` rollback test. Rebuilt L0 image 6,267,199 B sha `27d2b9fe` is deterministic, never booted and **NOT FLASHABLE** as-is.
3. Optional: further bench exploration only if the owner reopens a lane; no host-side research lever remains for the WPA3/0x0B threads.
