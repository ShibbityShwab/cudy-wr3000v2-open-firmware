# FIRE-RECIPE - wifi-beacon-stage: the gate read, the PD18 control, the PD18 arm (the Lead fires)

**Lane:** `wifi-beacon-stage`. Host-only decode ([REPORT.md](REPORT.md), KAT
90/90). This is the attended bench pass: **C0 read-only**, then **C1 the
unarmed boot-safety control**, then **C2 the armed fix**, with **C3** the
host-write alternative. Nothing here is executed by the lane.

Prerequisite discipline (AGENTS.md): `tools/bench-link.sh` PASS, recovery door
READY (`tools/recovery-card.sh`), UART capture read-only to an absolute path
(`tools/uart-capture.sh`), one fresh boot per sample set, no typing into the
tty, no blind flash. `STATUS.md` names the delivery plan before any write.

## Deliverable of this lane

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/beaconstage/FIRMWARE.PD18-STAGE.bin` |
| sha256 / len | `ef42c9ed08961522abf65941b09bec3d69aa5ca65646598bf7a961e585441a1d` / 928,920 B |
| base | PD4 (`cfe24bfb…037b1`) |
| recipe | [PD18.recipe.json](PD18.recipe.json) (2 segments: the hook + the cave) |
| verify | `fw_patch_builder.py --verify` PASS, `--verify-manifest` PASS ([evidence/build.txt](evidence/build.txt)) |
| arm cell | CA `0x1082A8` = host phys **`0x407C02A8`**; write `0x5A` as one byte (or the word `0x0000005A`) |
| boot safety | unarmed, the cave re-executes the vendor load (`0x46450`) and returns; the vendored path is unchanged |

## The line to reproduce

Deploy PD18 exactly as the last 5G AP attempt in `STATUS.md` (the R5 5G line:
`band5g=1 vap5g=1`, the C2 with `ctx_create_band=1`, the ch40 AP), so the
2.4 GHz reference is either absent (as on the 2026-11-29 20:00 probe) or
present - record which. Keep every module parameter identical to the last
attempt; this lane changes only the firmware image and (C2/C3) two RAM words.

## C0 - the read-only gate pack (one fresh boot, before the 5G AP start)

Send through the existing read-only path (`bar0read`, no writes). The UART
capture must be running before the AP ladder.

| # | read | host phys | expected on the working band | the decision |
| --- | --- | ---: | --- | --- |
| C0a | **`ctx+0x4B0` (G2)** | `0x407D1C08` | non-zero (`0x00175A18` on the last 5G boots) | **0 -> G2 is the gate** (the state this lane fixes); non-zero -> G2 passed, read C0b/C0c |
| C0b | `ctx+0x4B8` (G1) | `0x407D1C10` | `0x0015E570` | 0 -> the worker returns at `0x463D4`; PD18 cannot help (host-write rung or create re-post) |
| C0c | band-1 publish word | `0x40817F70` | `0x00175A18` | 0 -> the band-1 link layer, not this gate |
| C0d | band-1 per-link `+0x6C4` dword | `0x4082E0DC` | `0x00010010` after a successful start | `0` before the start is normal; read again at C1/C2 |
| C0e | band-1 per-link index byte | `0x4082DA19` | `0x01` | !=1 -> the band binding, not this gate |
| C0f | the SLOT pointer `perlink+0x6BC` | `0x4082E0D4` | `0x004165E0` | != `0x4165E0` -> the boot SMAC init, not this gate |
| C0g | entry1 `+0x48` / `+0x114` dword / `+0x116` | `0x401D65E0` / `0x401D66AC` / `0x401D66AE` | `!= 0` / `0x100` / the band-0 control's class | the staging datum; `+0x116` is NOT expected to be `0x64` (see REPORT §3) |
| C0h | band-0 controls | `0x401D64C8`, `0x401D6596`, `0x4082D2B4` | the same class as band 1 | the same-boot control for every band-1 read |
| C0i | the firmware log ids (UART) | - | - | see the table below |

The firmware's own log ids (logged by the worker/alloc helpers) are the direct
discriminator of the skipped gate: **`0x517`** (G0), **`0x51E`** (G1),
**`0xFA`** (G2), **`0x106`**/**`0x10F`** (the allocations), `0x363`/`0x36C`/
`0x374` (the publish-word warnings). Record which id(s) appear around the
0x0065 post; the UART capture is the evidence.

## C1 - the unarmed boot-safety control (PD18, fresh boot)

1. Load PD18. **Do not** write the arm cell.
2. Bring up the 2.4 GHz reference AP (if the boot uses one) and the 5G AP with
   the exact last-attempt line.
3. Record: page golden:1 / mask 0; both APs `AP-ENABLED`; the 2.4 GHz beacon in
   the external observer scan (if that band ran); the C0 pack before and after.

**PASS** = no regression versus PD4: same AP-ENABLED set, page golden, 2.4 GHz
behaviour unchanged; the arm cell reads back 0 and `entry1+0x48` matches the
PD4 outcome.

## C2 - the armed fix (PD18, fresh boot)

1. Load PD18, then write `0x5A` to host phys **`0x407C02A8`** and read it back.
2. The same line as C1 (the 5G AP on ch40).
3. Read the C0 pack after `AP-ENABLED` and after one beacon interval; run the
   5180/5200 MHz observer scan.

**PASS** = **`entry1+0x48 != 0`** (host phys `0x401D65E0`) **AND** the band-1
record present (`per-link+0x6C4` dword = `0x00010010`, host phys `0x4082E0DC`)
**AND** the **5200 MHz beacon on air** (`cudy-ap-test-5g40` in the external
observer scan).

Decision rows:

| C0a (`ctx+0x4B0` pre-start) | C2 `entry1+0x48` | verdict |
| --- | --- | --- |
| 0 | != 0 | **G2 confirmed and fixed** -> the beacon row decides the campaign; keep PD18 armed |
| 0 | 0 | G2 was not the (only) gate: the log ids from C0i name G0/G1/the alloc; hand back to this lane with the capture |
| != 0 | != 0 | the gate was already open (a timing-dependent boot); capture the same boot twice to catch the race |
| != 0 | 0 | the skip is downstream of G2: read `+0x6C6` and the ids; do not patch blind |

## C3 - the host-write alternative (PD4 unpatched, fresh boot)

Only if the Lead prefers no firmware change this cycle, or as the C2 cross-check:

1. Before the 0x0065, read `0x407D1C08`; if it is 0, write
   `u32[0x407D1C08] = u32[0x40817F70]` (expected `0x00175A18`) and
   `u32[0x407D1C10] = 0x0015E570`.
2. Post the same 5G line.
3. The same reads as C2.

**PASS/FAIL rows:** identical to C2. RAM-only, reversible by a power cycle;
the write is the value the vendor's own CA `0x44BBC` bind would have stored.
Do not write when `0x407D1C08` already reads non-zero (the bind is present;
C0a != 0 covers it).

## Stop rules

* any read fault / page anomaly -> stop, power-cycle, record; do not retry in
  the same boot;
* **never** write the SMAC DTCM table (`0x401D6xxx`), the per-link objects, or
  the entry words; this lane's only writes are the arm cell (C2) and the two
  RAM words (C3);
* never read the RC misc window `0x10160000..0x1016FFFF`;
* one fresh boot per rung; no AP restart inside a boot (the double-start
  self-teardown is documented in `../wifi-beacon-state-0065` §6);
* if the boot is not golden:1/mask 0, the sample is not a datum.

## The datum to record in every case

C0a/C0b/C0c/C0d/C0e/C0f, `entry1+0x48`, `entry1+0x114` dword, the band-0
controls, the UART log ids around the 0x0065, the host scan result, and the
boot's golden-page/mask state - plus the C2 decision row.
