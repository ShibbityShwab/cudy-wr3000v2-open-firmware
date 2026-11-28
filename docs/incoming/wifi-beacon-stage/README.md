# wifi-beacon-stage - why the 0x0065 VAP start staged no band-1 beacon descriptor, and the boot-safe fix

**Lane:** `wifi-beacon-stage`, 2026-11-30 (repo-ledger clock). **HOST-ONLY**:
static decode of the pinned local firmware + a device-free KAT + an arm-gated
firmware cave built outside every git repository. No device was contacted, no
register written, no image flashed from this lane. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md).

Pinned firmware: `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20…311b`; base PD4 sha256 `cfe24bfb…037b1`; **CA =
file offset + 0x40000**.

## The question

The 5G's last gate is the SMAC beacon staging: the per-link SMAC control block
(CA `0x00416480 + 0x118*band`, band 1 = phys `0x401D6598`) reads `+0x48 = 0`
(the beacon-descriptor device pointer = `translate(beacon record+0x20)`,
written by the key-0x0065 VAP start at CA `0x46714`) and `+0x116 = 0x01`.
The TRX is open (`0x33`), the band index is 1, the AP started. Why did the
0x0065 staging not write `+0x48` for band 1?

## The answer in three lines

1. `+0x48` is written by a straight-line tail (CA `0x46708..0x46714`) reached
   **only if the worker's beacon-state block runs**; that block has exactly
   five gates: the VAP/module ctx resolve (`0x463AE`), the band object
   `u32[ctx+0x4B8]` (`0x463D4`), **the per-link `u32[ctx+0x4B0]` (`0x46450`,
   log `0xFA` + skip)**, the "state exists" byte `u8[perlink+0x6C6]`
   (`0x464F2`), and the two allocations. The code is band-symmetric - the only
   per-band selector is the boot index byte, which is 1.
2. The live probe's band-1 per-link `+0x6C4` dword reading **0** proves the
   block was skipped *before* the record was created: the gate is not the band
   index, the band object, the slot pointer, or the beacon build (which ran:
   `+0x116` is nonzero on band 1 and 0 on band 0). The only writer feeding the
   skip gate is the key-0x0064 create bind at CA `0x44BBC`, so the 5G skip is a
   **module-context/ordering state**, not a per-band firmware rule.
3. The fix is **PD18**: a 4-byte hook at CA `0x46450` into a 44-byte
   **ARM-GATED CAVE**; unarmed it re-executes the vendor load (byte-identical
   behaviour), armed it completes the missing bind from the already-bound band
   object **only when the vendor would skip anyway**. A host-write of the same
   two RAM words is the cheaper control rung.

Also corrected: the "healthy `+0x116 = 0x64`" target is arithmetically
unreachable from the stamp instruction (`u16 >> 10` = 0..63); the staging
health datum is `+0x48 != 0` plus the on-air beacon.

## Files

| file | purpose |
| --- | --- |
| [REPORT.md](REPORT.md) | THE ANSWER, the instruction-level staging decode, the band-vs-band comparison, the fix options, honest limits |
| [TABLES.md](TABLES.md) | pins, the gate set, the bind, the writer census, host phys, the PD18 patch, the 20:00 probe |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | C0 read-only gate pack, C1 unarmed control, C2 armed fix, C3 host-write alternative |
| [PD18.recipe.json](PD18.recipe.json) | the 2-segment firmware recipe (hook + cave; our bytes only) |
| [tools/wifi_beacon_stage_re.py](tools/wifi_beacon_stage_re.py) | the decoder + KAT (`--selftest` 90/90 PASS) + `--build` |
| [evidence/](evidence/) | `selftest.txt`, `decode.txt`, `tables.txt`, `probes.txt`, `build.txt` |

Artifacts (local, outside the repo): `/home/shibbityshwab/beaconstage/FIRMWARE.PD18.bin`
(sha256 `ef42c9ed…4a1d`, 928,920 B) + `manifest.json`.

## Reproduction

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-beacon-stage
$PY $L/tools/wifi_beacon_stage_re.py --selftest   # 90/90 PASS, exit 0 (device-free)
$PY $L/tools/wifi_beacon_stage_re.py --decode     # = evidence/decode.txt
$PY $L/tools/wifi_beacon_stage_re.py --tables     # = evidence/tables.txt
$PY $L/tools/wifi_beacon_stage_re.py --probes     # = evidence/probes.txt
$PY $L/tools/wifi_beacon_stage_re.py --build      # rebuild + verify PD18 (never inside the repo)
```

The pinned firmware and the PD4 base stay local and uncommitted (`HI5622_FW` /
`HI5622_PD4` override). The tool never writes an image into a git repository
and never emits vendor firmware bytes: it prints addresses, mnemonics and OUR
patch bytes only.

> **NAME COLLISION WARNING (2026-11-28 audit):** TWO different images were built as
> "PD18". This lane's PD18 is **PD18-STAGE (the armed G2 cave)** - deploy it as `FIRMWARE.PD18-STAGE.bin`, never as a
> bare `FIRMWARE.PD18.bin` (the other PD18 is the sibling lane's `PD18-PAIRB (the 2-byte chain-A)`).
