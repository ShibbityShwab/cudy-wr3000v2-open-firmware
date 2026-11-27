# wifi-double-setmac - the host-message BOTH-branch route for the key-0x0000 `set_mac` (chain-A + admission record, PD4 firmware unchanged)

**Lane:** `wifi-double-setmac`, 2026-11-30 (repo-ledger clock; the newest
`mem-entries.md` entry wins). **HOST-ONLY**: source delta, local builds,
device-free KATs; **this lane never fires** - the Lead fires with
[FIRE-RECIPE.md](FIRE-RECIPE.md). Write scope: this directory +
`/home/shibbityshwab/doublemac/`.

## What this is

The ledger's 2026-11-29 13:45 entry names the remaining clean route after
PD13/14/15/16 all failed: **the driver posts key `0x0000` set_mac twice, with a
host write of the create-mode byte `u8[mctx+0x3E9] = 2` between them** - the
first post runs the SMAC chain-A encoder (the branch every beaconing body6=0
boot ran [V\*]), the second runs the 12-byte unicast admission-record branch
[V: `../wifi-beacon-chain` TABLES T2/T6]. The firmware stays **PD4 /
`FIRMWARE.PD13R.bin`** (no patch). The new default-inert parameter
**`set_mac_twice=1`** implements the route in the D1 tree, including the
**restore of the mode byte to 0 after the second post** so the later
`0x0073 vap_state_syn=1` worker (CA `0x5FC80`, which re-tests the byte at
`0x5FD0C`) sees the body6=0 mode the beaconing boots had. With the default
`set_mac_twice=0` the module is the D1 module byte-for-byte on the wire and
performs no new device access.

## Pins (the short form; full pins in [TABLES.md](TABLES.md) T1)

| item | pin |
| --- | --- |
| **module (fire this)** | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` **423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`**, **80 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| D1 baseline (rollback) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.baseline.ko` 418,488 B sha256 `0cbc9e57...52d3`, 79 params (re-derived from the copied D1 tree before the delta) |
| base tree | `/home/shibbityshwab/admitpatch/build/tree-vapwait` (the D1 build tree) |
| delta patch | [patches/0001-set-mac-twice.patch](patches/0001-set-mac-twice.patch) sha256 `e33067ba...df39`, additions only, 3 files |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (unchanged) |
| build / KAT | [tools/build-doublemac.sh](tools/build-doublemac.sh) / [tools/kat-doublemac.py](tools/kat-doublemac.py) |
| evidence | [evidence/build-repro.txt](evidence/build-repro.txt), [evidence/kat.txt](evidence/kat.txt) |

## The delta in one line

`hi5622_scan.c` (the param + the twice step: runtime-mctx probe, pre-write
`gate3e9 == 0` fail-closed check, bounded chain-A-completion wait, the RMW
write + readback, the second `hi5622_frame_post("vap_set_mac_2")`, the bounded
record wait + admission probe line, the second-worker readback, the
restore-to-0) + `transport.c` (the gated `hi5622_fw_ram_write()` helper) +
`hi5622_driver.h` (its declaration). **Host phys formula:**
`0x40000000 + 0x6B8000 + mctx`; the mode byte is `mctx+0x3E9` (**`0x407D1B41`**
for the historical mctx CA `0x00119758`; the driver computes it from the live
mctx and logs it).

## Files

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the design, the restore rationale, what was implemented, verification, the runtime mctx/phys formula, honest limits |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the fire: pins, load line, ladder + slot zero + role RMW, guard AP + scan, auth, PASS readout, matrix, rollback, abort rules |
| [TABLES.md](TABLES.md) | pins, the one knob, the two writes, the dmesg contract, the readback addresses, the fail-closed gates |
| `patches/0001-set-mac-twice.patch` | the additions-only delta (3 files) |
| `tools/build-doublemac.sh` | clean D1 copy -> D1 baseline identity check -> patch -> delta build -> pins |
| `tools/kat-doublemac.py` | the device-free KAT/gates |
| `evidence/` | build transcript, KAT log, build logs |
