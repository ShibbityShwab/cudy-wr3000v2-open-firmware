# wifi-stage-gates - the 0x0065 VAP-start worker's DEEPER gates: who creates the per-link beacon record, why band 1 got none, and the boot-safe witness+retry cave (PD19)

**Lane:** `wifi-stage-gates`, 2026-11-30 (repo-ledger clock). **HOST-ONLY**:
static decode of the pinned local firmware + the PD4 base, a device-free KAT,
and an ARM-GATED firmware cave built OUTSIDE every git repository. No device
was contacted, no register written, no image flashed from this lane. **The Lead
fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md).

Pinned firmware: `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20…311b`; base PD4 sha256 `cfe24bfb…037b1`;
**CA = file offset + 0x40000**.

## The question

The 5G's last gate is the per-link SMAC beacon staging: `entry1+0x48` (phys
`0x401D65E0`) reads 0, the band-1 per-link `+0x6C4` dword reads 0 (no beacon
record), and no 5200 MHz beacon is on air. The 2026-11-28 12:00 host-bind fire
wrote `ctx+0x4B0 = 0x175A18` and `ctx+0x4B8 = 0x15E570` (G1/G2's inputs) and
the staging **still** did not happen. Which gate of the key-0x0065 worker
(CA `0x46394`) is the one that skips it, and who creates the record?

## The answer in four lines

1. **The record has exactly one creator**: the key-0x0065 worker's G2-gated
   block, CA `0x464F2..0x4659A` (alloc `0x118` -> `perlink+0x6B8`, alloc
   `0x5C` -> `+0x6C0`, `+0x6C4 = 16`, `+0x6C6 = 1`) and the staging tail
   `0x46708..0x46714` (`entry+0x48 = translate(record+0x20)`). A whole-image
   store census confirms it: `perlink+0x6C4` writers = `{0x46588, 0x87058}`,
   `+0x6C6` writers = `{0x4659A, 0x8705C}` (plus two unrelated object classes).
2. **The gates are G0..G5**; G2 reads the *re-resolved* ctx
   (`u32[0x961AE(u8[mctx])+0x4B0]`, not `u32[mctx+0x4B0]` directly), G3 is the
   "state exists" byte, G4/G5 are the two static-pool allocations. The frame
   build after G5 **cannot** block the staging (both of its exits rejoin at
   `0x46708`).
3. **G2 is NOT the failing gate.** `entry1+0x116 = 0x01` on the 2026-11-29
   20:00 probe is a positive witness: the only `+0x116` writer is the per-band
   build CA `0xA3BA8`, and its caller (the event-0x1F sub-3 handler CA
   `0x4C246`) dereferences `u32[ctx+0x4B0]` (`[..+0x2B8]` at CA `0x4C2B4`)
   *before* the build — on a golden:1/mask-0 boot that proves `ctx+0x4B0 != 0`.
   So the skip is **G4/G5 (the allocations)**, or the block was staged and then
   cleared: the VAP stop CA `0x87024` is the **only** code that clears
   `entry+0x48` **and** `+0x6C4`/`+0x6C6` (stores `0x8702A`/`0x87058`/
   `0x8705C`), so the observed all-zero post-state is equally the post-stop
   state. The two are told apart by the UART gate ids (`0x106`/`0x10F` vs
   `0xFA`) and a pre-start read - the pack.
4. **PD19** is the boot-safe witness+retry: two 4-byte hooks on the two
   allocation calls (CA `0x4650A`, `0x46530`) into two 68-byte ARM-GATED CAVES.
   Unarmed, each cave re-executes the identical vendor `bl 0xBF128` with the
   identical live arguments and returns into the identical continuation -
   **byte-identical behaviour by construction**. Armed (`0x5A` at CA
   `0x108228`, host phys `0x407C0228`), a NULL return is *marked*
   (`0x41` = G4, `0x43` = G5, `0x4F` = the retry also failed at
   `0x407C022C`/`0x407C0230`) and the allocation is retried once; success
   continues with the fresh pointer, a second failure takes the vendor's own
   log-0x106/0x10F skip path. The cave changes no gate, branch or store on a
   boot whose allocations succeed; it makes the deeper gate self-reporting and
   gives a transient pool failure a second chance.

## Files

| file | purpose |
| --- | --- |
| [REPORT.md](REPORT.md) | THE ANSWER, the instruction-level record/gate decode, the clearer census, the `+0x116` witness, the ranking, the fix, honest limits |
| [TABLES.md](TABLES.md) | pins, gate set, record fields, allocator contract, clearer census, host phys, the PD19 patch, the probe addresses |
| [PROBE-PACK.json](PROBE-PACK.json) | machine-readable read-only probe pack |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the read-only gate-naming pass (P0), the PD19 unarmed control (P1), the PD19 armed witness+retry (P2), stop rules |
| [PD19.recipe.json](PD19.recipe.json) | the 4-segment firmware recipe (2 hooks + 2 caves; our bytes only) |
| [tools/wifi_stage_gates_re.py](tools/wifi_stage_gates_re.py) | the decoder + KAT (`--selftest` **63/63 PASS**) + `--decode`/`--tables`/`--probes` |
| [evidence/](evidence/) | `selftest.txt`, `decode.txt`, `tables.txt`, `probes.txt`, `build.txt` |

Artifact (local, outside the repo): `/home/shibbityshwab/stagegates/FIRMWARE.PD19.bin`
(sha256 `bde65c3f…7157`, 928,920 B) + `manifest.json`.

## Reproduction

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-stage-gates
$PY $L/tools/wifi_stage_gates_re.py --selftest   # 63/63 PASS, exit 0 (device-free)
$PY $L/tools/wifi_stage_gates_re.py --decode     # = evidence/decode.txt
$PY $L/tools/wifi_stage_gates_re.py --tables     # = evidence/tables.txt
$PY $L/tools/wifi_stage_gates_re.py --probes     # = evidence/probes.txt
```

Build (never inside the repo):

```
$PY opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py \
  --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source \
  --recipe-file $L/PD19.recipe.json --deploy-name FIRMWARE.PD19.bin \
  --build PD19 --out /home/shibbityshwab/stagegates
```

The pinned firmware and PD4 stay local and uncommitted (`HI5622_FW` /
`HI5622_PD4` / `HI5622_PD19` override). The tool never writes an image into a
git repository and never emits vendor firmware bytes.
