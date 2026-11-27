# wifi-h2-role - H2, the final admission fix: the per-link role byte 1 for the SECOND set_mac, restored to 0 before the AP start/beacon build

**Lane:** `wifi-h2-role`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins - the **2026-11-29 15:40 H1 entry**). **HOST-ONLY**:
source delta, local builds, device-free KATs; **this lane never fires** - the
Lead fires with [FIRE-RECIPE.md](FIRE-RECIPE.md). Write scope: this directory +
`/home/shibbityshwab/h2role/`.

## What this is

The H1 fire (ledger 2026-11-29 15:40) proved the beacon suppressor live: with
the per-link role byte `u8[per-link+1]` at **0** for the whole boot, the
admission record (role 0x09 + the MAC) **and** the 2.4 GHz beacon coexist (the
host scan = 1), but the client's unicast auth still timed out - the record's
role bits must be the full **0x000B** (role 1) for the admission, and the role
byte **1** is what the beacon build itself reads (CA `0xA3B8C` -> per-VAP table
CA `0x00416480 + 0x118*byte`). The H3 shell restore after the AP start did not
re-trigger the build; the byte must be **0 from the start of the AP start**.

**H2** is the driver-side fix with **no firmware change**: inside the existing
`set_mac_twice` step of the wifi-double-setmac module, *temporarily* set
`u8[per-link+1] = 1` right before the **second** key-0x0000 `set_mac` post (so
the admission record's role bits are 0x000B), then **restore the saved byte
(0) and read it back before returning to the plan** - the AP start's beacon
build (CA `0xA3B8C`) and the later `0x0073 vap_state_syn` worker then see 0,
the value every beaconing boot had. The new default-inert parameter is
**`role_temp_write=1`**; the firmware stays **PD4 / `FIRMWARE.PD13R.bin`**.

## Pins (the short form; full pins in [TABLES.md](TABLES.md) T1)

| item | pin |
| --- | --- |
| **module (fire this)** | `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` **427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`**, **81 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| base tree (identity-gated) | `/home/shibbityshwab/doublemac/build/tree-doublemac` - its clean copy **re-derives the wifi-double-setmac artifact `f2d277e9...326b` (423,896 B, 80 params) byte-exactly BEFORE the delta** |
| delta patch | [patches/0001-h2-role-temp-write.patch](patches/0001-h2-role-temp-write.patch) sha256 `e8dd32b6...ee84`, **additions only, 1 file** (`hi5622_scan.c`), 8 hunks |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb...037b1` (928,920 B) - **unchanged, no patch** |
| build / KAT | [tools/build-h2role.sh](tools/build-h2role.sh) / [tools/kat-h2role.py](tools/kat-h2role.py) |
| evidence | [evidence/build-repro.txt](evidence/build-repro.txt), [evidence/kat.txt](evidence/kat.txt), [evidence/artifact-pins.txt](evidence/artifact-pins.txt) |

## The delta in one line

`hi5622_scan.c` only: the `role_temp_write` param (default 0, `0444`) + the
save/write/**restore** window inside `hi5622_scan_post_vap_set_mac_twice()`
(per-link = `u32[mctx+0x4B0]`; the role byte is `u8[per-link+1]`; a RAM-only
u32 RMW **through the existing gated `hi5622_fw_ram_write()`**; fail-closed
param gates `>1` refused and `=1` requires `set_mac_twice=1`; the pre-route
byte must read **0** or the step refuses; every failure path restores it).
Derived constants: per-link -> host phys `0x40000000 + 0x6B8000 + per-link`,
the role byte at `+1`; for the historical per-link CA `0x174BF0` the word is
**`0x4082CBF0`** and the byte **`0x4082CBF1`**. With `role_temp_write=0` the
module is the wifi-double-setmac module in every device access and dmesg line.

## Files

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the H1 evidence, the H2 design, the exact sequence, the restore-before-beacon rationale, verification, honest limits |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the fire: pins, the F1-closed R1 *line + the two knobs*, the slot zero (NO host role write), the guard AP + scan, the auth, the PASS readout + readback expectations, matrix, rollback, abort rules |
| [TABLES.md](TABLES.md) | pins, the one knob, the sequence table, the dmesg contract, the readback addresses, the fail-closed gates |
| `patches/0001-h2-role-temp-write.patch` | the additions-only delta (1 file) |
| `tools/build-h2role.sh` | clean doublemac copy -> baseline identity check -> patch -> build -> pins |
| `tools/kat-h2role.py` | the device-free KAT/gates |
| `evidence/` | build transcript, build logs, KAT log, artifact pins |
