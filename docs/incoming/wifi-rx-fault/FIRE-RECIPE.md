# FIRE-RECIPE - the corrected fire: disarm the one-shot BUG slot, then read the RX path

**Lane:** wifi-rx-fault. The Lead fires; this lane touched no device. Status: the turn-4
P-F1 pack **captured the record** and it named the fault - the deliberate BUG() dispatch on
the channel-expiry one-shot slot (CA 0xC19D8; TABLES T8). **PD12-A is held.** The corrected
fix is W-PD12C (host window write, no flash) or its durable firmware twin PD12-C.

Artifact pins: firmware `FIRMWARE.bin` sha256 `7fc87e20…c3ef311b` or the deployed
`FIRMWARE.PD4.bin` sha256 `cfe24bfb…037b1`; the A1 line = module `e63ebb62` (75 params) +
`chan_tx_cali=1`; recovery armed, bench link PASS, box powered clean. Bench facts:
`build/evidence-bench-gates/2026-11-28-a1-fire.txt` + the turn-4 record.

## 0. What the boot must reproduce

The A1 shape: the 2.4 AP beacons (host scan sees the SSID) and the client sends its
management requests. The turn-4 boot also reproduced the fault exactly once (1 strike, 27
frames at P-F4) - that is the target shape for the fix verification. No beacon = re-roll.

## 1. Pre-fire (read-only)

1. `tools/fire-preflight.sh` PASS, `tools/recovery-card.sh` READY, `STATUS.md` names the
   delivery plan; power-cycle if the box carries a mask.
2. Load the A1 line, run the boot ladder, the C2, the AP plan; confirm AP-ENABLED.
3. **P-F0 / P-G** before the AP plan:
   * `bar0read4 0x406F8008` - must be 0 or 0x04000000-only;
   * `bar0read4 0x407D0AEC` (BAR0 0x7D0AEC) - **the slot**: 0xC19D7 on the stock image (disarmed), 0 after the
     fix; `bar0read4 0x408388DC` / `0x4083542C` - the other two one-shot slots;
   * `bar0read4 0x404B9250` (CA 0x40101250 status) and the per-CPU event blocks
     `0x404BB000` / `0x404BC000` (×8);
   * page CA 0x1BF000 (phys 0x40877000, 4 × u32) = `0x86807FEF / 7 / 2 / 0xABCD`, state CA
     0x118B60 (phys 0x407D0B60) = 1.

## 2. The fix (do this instead of the AP plan in the *next* boot; see §5 for the durable form)

**W-PD12C** - one host-window write, after the golden gate and **before** the AP plan:

```
bar0write4 0x407D0AEC 0x00000000    # CA 0x118AEC = [0x117C00+0xEEC]; BAR0 0x7D0AEC
bar0read4  0x407D0AEC               # verify 0 before proceeding
```

Why it is safe: 0 is the ISR's own `cbz r3` no-service path (CA 0x4695A), taken **after** the
ISR has called 0xC6DB8(id) and cleared the source bit5 of CA 0x40101250 - the IRQ is fully
acked. The image's only writer of the slot is the boot prelude (CA 0x47D02), which has
already run; nothing else reads the slot except the ISR. The write is reversible by a power
cycle. Do **not** write the other two one-shot slots.

## 3. Run + capture (read-only, same boot, this order)

1. After the W-PD12C verify, start the AP (the 5-step vendor order) and the client burst.
2. **P-F1 first**: `bar0read4 0x406F8008` (u32) and `bar0read4 0x406F800C` ×17. PASS = the
   mask stays 0 / 0x04000000-only and the frame region is stale. If mask 0x10 appears, decode
   with `--decode-frame` and **stop** (the fix missed; report the new w15).
3. **P-G**: `0x407D0AEC` (must still read 0), `0x404B9250`, the event blocks; **P-F4** counters
   `0x4082D8B0` (dword), `+0xCC5/+0xCCC/+0xCCD/+0xCCE`; **P-F8** `dmesg | grep -c
   'vector_capture'` (expect 0) and the hcc catalog (`g1 id13`, `id0x14/0x15`).
4. **The RX answer**: with the panic gone, did the frames deliver? g1 id13 > 0 = the F1
   finally delivers on this line. Still 0 with 0 exceptions = the next gate is the silent
   class/dest chain - read P-F5 (the chip0 user/vap list), P-F7 (the log ring) and P-F6 (the
   VAP MAC), then hand the result back to the class/dest lanes.
5. Save under `build/evidence-bench-gates/<date>-rxfault-fix/box-state.txt` (gitignored).

## 4. If w15 is a different site

The record decides; the map is TABLES T6/T8:
* w15 = 0xB2CE2 -> the list-unlink trap: fire the held **PD12-A** (§6);
* w15 = a T6-B load/store -> **PD12-B** cave guard (§7) and/or the host-side VAP fix (§8);
* w15 = 0xC19D8 again with the slot 0 -> the write did not land or the ISR came from another
  slot: re-read G-1a/G-1b and the two other one-shot slots.

## 5. PD12-C - the durable twin (build now, fire after a clean stock boot)

```
PY=.provision-venv/bin/python
B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
L=opensource/docs/incoming/wifi-rx-fault
# stock base:
$PY $B --build PD12C --recipe-file $L/PD12C-SLOTZERO.recipe.json --out /tmp/hi5622-pd12c
#   -> /tmp/hi5622-pd12c/FIRMWARE.PD12C.bin sha256 2b7d814ee1b1253625b7bd5d57e8fe30dae9a6a165c217fe061b70b72f99739b
# deployed-PD4 base:
$PY $B --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source \
    --build PD12C_PD4 --recipe-file $L/PD12C-PD4-SLOTZERO.recipe.json \
    --deploy-name FIRMWARE.PD12C_PD4.bin --out /tmp/hi5622-pd12c-pd4
#   -> /tmp/hi5622-pd12c-pd4/FIRMWARE.PD12C_PD4.bin sha256 50fb7ab78b2d0f9bf48b1b08f9700cdfd5ec5e52b12b36902f75efdd82a2db46
```

The recipe patches the 4-byte pool word at file **0x7DE8** (CA 0x47DE8) from `000c19d7` to
`00000000` (3 bytes differ; the high byte was already 0). The builder verifies the 4-byte
window hash `eb5eff64a2a381c3` and the decode; the diff census is exactly the segment
([evidence/pd12c-build.txt](evidence/pd12c-build.txt)). Fire it with the same A1 line
(`fw_path=hi_wifi/FIRMWARE.PD12C.bin`); PASS is identical to §3 (slot reads 0, no exception).
Rollback: `FIRMWARE.PD4.bin` (sha256 `cfe24bfb…037b1`).

## 6. PD12-A (held - only if a record shows w15 = 0xB2CE2)

Recipe: file **0x72CE2** (CA 0xB2CE2), `1b 60 ff de` -> `fb e7` (`b.n 0xB2CDC`, the
list-unlink function's existing failure return; caller already handles 0x8B2D via `+0xCCC`).
Artifacts (built, out of the repo): stock `FIRMWARE.PD12A.bin` sha256 `ea054ef6…d1b66e`,
PD4 `FIRMWARE.PD12A_PD4.bin` sha256 `d5da62b4…c7b5ea`. **Do not fire it on the current
record** - the fault is the panic stub, not this trap.

## 7. PD12-B (conditional)

If the record names a T6-B deref: a 4-byte `bl` retarget at the faulting site to a cave stub
that calls the same helper and returns a safe zeroed `rxinfo`-shaped buffer when the helper
returns 0. The cave must be a verified zero gap outside the boot memsets, the exception
staging area (CA 0x4000C..0x4004F) and the PD4 cave (0x108240). Do not build blind.

## 8. The host-side VAP identity (still open, separable)

The A1 readback shows the VAP identity never reached the SMAC (`ctx494 = 0`; band0 MAC words
= the sentinel/test pattern). It may still gate delivery but it is **not** the turn-4 fault.
Land the `set_mac_addr`/context-create fix (the `wifi-vendor-cmds` + `wifi-vapmac-fire` +
`wifi-createland` recipes) if, and only if, §3 shows the frames still not delivering with
zero exceptions.

## 9. The next fire (one line)

**Power-cycle to a clean boot, apply W-PD12C (`bar0write4 0x407D0AEC 0x00000000` after the
golden gate), run the A1 AP plan + client burst, and read P-F1 first + P-G/P-F4/P-F8 - mask
must stay 0 and g1 id13 is the RX verdict.**
