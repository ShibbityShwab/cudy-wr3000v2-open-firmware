# FIRE-RECIPE - wifi-stage-gates: the read-only gate-naming pass (P0), the PD19 unarmed control (P1), the PD19 armed witness+retry (P2)

**Lane:** `wifi-stage-gates`. Host-only decode + KAT ([REPORT.md](REPORT.md),
[PROBE-PACK.json](PROBE-PACK.json), `--selftest` **63/63 PASS**). This is the
attended bench pass. Nothing here is executed by the lane. **The Lead fires.**

Prerequisite discipline (AGENTS.md): `tools/bench-link.sh` PASS, recovery door
READY (`tools/recovery-card.sh`), UART capture read-only to an absolute path
(`tools/uart-capture.sh`), one fresh boot per sample set, no typing into the tty,
no blind flash. `STATUS.md` names the delivery plan before any write.

## Deliverable of this lane

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/stagegates/FIRMWARE.PD19.bin` |
| sha256 / len | `bde65c3fe748fac339687d09c32d9a8487b97b97ecad97cf71706ea5d4e77157` / 928,920 B |
| base | PD4 (`cfe24bfb…037b1`) |
| recipe | [PD19.recipe.json](PD19.recipe.json) (4 segments: 2 hooks + 2 gated caves) |
| verify | `fw_patch_builder.py --verify` PASS, `--verify-manifest` PASS ([evidence/build.txt](evidence/build.txt)) |
| arm byte | CA `0x108228` = host phys **`0x407C0228`**; write `0x5A` as one byte |
| witnesses | CA `0x10822C` / `0x108230` = host phys **`0x407C022C`** / **`0x407C0230`** (read-only) |
| boot safety | unarmed, each cave re-executes the identical vendor `bl 0xBF128` and returns into the identical continuation; the gate decision and every store are unchanged |

## The line to reproduce

The exact last-attempt 5G line: the R5 module line + the firmware under test
(`fw_path` -> PD19 in P1/P2, PD4 in P0), `band5g=1 vap5g=1`, the C2 with
`ctx_create_band=1`, the ch40 AP, `vap_add_index=0 vap_start_module=0`,
`ap_start_mode=0`, UART capture running before the ladder, the external observer
scan available. Keep every module parameter identical to the last attempt - this
lane changes only the firmware image and (P2) one RAM byte.

## P0 - the read-only gate pack (PD4, fresh boot)

Sample S0 (before the 5G AP start), S1 (after AP-ENABLED), S2 (one interval
later + the scan). All reads are `bar0read`; nothing is written.

| # | read | host phys | the decision |
| --- | --- | ---: | --- |
| C0a | `ctx+0x4B0` (G2) | `0x407D1C08` | 0 at S0 -> G2 is the gate (then read C0g: `+0x116 != 0` post-start would refute it) |
| C0b | `ctx+0x4B8` (G1) | `0x407D1C10` | 0 at S0 -> G1; the worker returns at `0x463D4` |
| C0c | band-1 publish word | `0x40817F70` | 0 -> the band-1 link layer, not this gate |
| C0d | band-1 per-link `+0x6C4` dword **at S0** | `0x4082E0DC` | != 0 at S0 -> a stale staged state (G3 will skip); 0 at S0 and S1 -> G4/G5 or the stop |
| C0e | band-1 per-link `+0x6C6` (G3) | `0x4082E0DE` | 1 at S0 -> G3 |
| C0f | entry1 `+0x48` | `0x401D65E0` | the staging datum (after S1) |
| C0g | entry1 `+0x116` | `0x401D66AE` | != 0 post-start proves the sub-3 build ran => `ctx+0x4B0` was valid => G2 was open |
| C0h | band-0 controls | `0x401D64C8` / `0x401D6596` / `0x4082D2B4` | the same-boot control; if a 2.4 AP runs, its record appearing exonerates the allocator |
| C0i | UART log ids around the 0x0065 | - | **0x517** G0, **0x51E** G1, **0xFA** G2, **0x106** G4, **0x10F** G5 (plus `0x374`/`0x36C` warnings) |

P0 alone can name the gate if the UART capture catches the id and/or C0d changes
between S0 and S1. If it does (e.g. `0x106` -> G4), the C2/PD19 rung becomes
optional; record the row and hand it back.

## P1 - the PD19 unarmed control (fresh boot)

1. Deploy PD19, load the exact last 5G line. Do **not** write the arm byte.
2. Bring up the same APs; sample S0/S1/S2.
3. Read the arm byte (`0x407C0228` = 0) and the witnesses (`0x407C022C`,
   `0x407C0230` = 0).

**PASS** = page golden:1 / mask 0, the AP-ENABLED set identical to PD4, the
unarmed markers 0, and `entry1+0x48` matching the PD4 outcome. That is the
boot-safety control for the two caves.

## P2 - the PD19 armed witness+retry (fresh boot)

1. Deploy PD19, load the same line, then write **one byte** `0x5A` to host phys
   `0x407C0228` and read it back.
2. The same 5G AP start on ch40; sample S0/S1/S2; run the 5180/5200 MHz observer
   scan.
3. Read the witnesses `0x407C022C` / `0x407C0230` and `entry1+0x48`
   (`0x401D65E0`), `per-link+0x6C4` (`0x4082E0DC`).

**PASS (fix)** = `entry1+0x48 != 0` **AND** `per-link+0x6C4 dword =
0x00010010` **AND** the 5200 MHz beacon on air, with both witnesses 0.

**PASS (diagnosis, even if the beacon does not return)** = the witnesses name
the gate:

| witness | verdict |
| --- | --- |
| `0x41` at `0x407C022C` | **G4 - the 280-B record allocation - is the skipped gate** (the retry ran) |
| `0x43` at `0x407C0230` | **G5 - the 92-B descriptor allocation - is the skipped gate** |
| `0x4F` at either | the allocation failure is deterministic (pool state/class), not transient |
| both 0 and `entry1+0x48 != 0` | the allocations succeed; the preceding skip was the post-start VAP stop or a state race |
| both 0 and `entry1+0x48 == 0` | G4/G5 exonerated -> G0/G1/G3 or the VAP stop; the C0a/C0b/C0e rows + the UART ids decide |

## Stop rules

* read-only until the P2 arm write; the only write in this lane is **one byte**
  (`0x407C0228 = 0x5A`), RAM only, reversed by a power cycle;
* **never** write the SMAC DTCM table (`0x401D6xxx`), the per-link objects or
  the entry words; never write the witness cells from the host (they are the
  cave's datum);
* never read the RC misc window `0x10160000..0x1016FFFF`;
* one fresh boot per rung; no AP restart inside a boot (the double-start
  teardown, `../wifi-beacon-state-0065/` §6); keep the single-0x0065 rule
  (`../wifi-beacon-fix-0065/`);
* any read fault / page anomaly -> stop, power-cycle, record; a non-golden boot
  is not a datum.

## The datum to record in every case

S0/S1/S2 of C0a..C0i, the arm byte and both witnesses, `entry1+0x48` /
`entry1+0x114` dword / `entry1+0x116`, the band-0 controls, the 2.4 GHz record
presence (if a 2.4 AP ran), the host scan result, the golden-page/mask state,
and the P2 decision row.
