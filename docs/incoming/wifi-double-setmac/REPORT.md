# REPORT - the HOST-MESSAGE route: both set_mac branches (chain-A + admission record) from one key-0x0000 message series, no firmware patch

**Lane:** `wifi-double-setmac`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins - the 2026-11-29 13:45 entry names exactly this
route as the remaining clean one). **HOST-ONLY**: source delta, local builds,
device-free KATs. No device was contacted, no register written, no fire.
**The Lead fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md).

Grades: **[V]** re-derived/asserted by [tools/kat-doublemac.py](tools/kat-doublemac.py)
(see [evidence/kat.txt](evidence/kat.txt)); **[V\*]** a bench datum from a
committed lane / the ledger; **[I]** inference.

---

## 0. THE ANSWER (one paragraph)

The driver now implements the host-message route the beacon-chain decode called
"the only path that keeps `gate3e9 = 0` and needs no flash": with the new
default-inert parameter **`set_mac_twice=1`**, the key-0x0000 `set_mac` step
posts the frame **once** (the worker's `!=2` branch: the SMAC chain-A encoder
CA `0xBD038`), **host-writes `u8[mctx+0x3E9] = 2`** through a gated firmware-RAM
BAR0 write (RMW of `u32[mctx+0x3E8]`, read back; host phys =
`0x40000000 + 0x6B8000 + mctx`, the runtime mctx from the driver's own module-
table derivation - **`0x407D1B41`** for the historical mctx CA `0x00119758`),
**posts the same frame a second time** (the worker's `==2` branch: the 12-byte
admission record via CA `0xF4744` into the table at CA `0x01067260`), bounded-
waits for the record and prints its row/bitmap, then **restores the create-mode
byte to 0** before the later plan steps so the `0x0073 vap_state_syn=1` worker
(CA `0x5FC80`, which re-tests the byte at `0x5FD0C`) sees the body6=0 mode every
beaconing boot ran **[V census from `../wifi-beacon-chain`; I on causality]**.
The firmware stays **PD4 / `FIRMWARE.PD13R.bin`** (no patch: PD13/14/15/16 are
all rejected by their fires [V\*]); the role byte is the proven bench-side RMW
`0x4082CBF0` byte 1 = 1 before the AP start [V\*]. With `set_mac_twice=0`
(default) the module is the D1 module byte-for-byte on the wire and performs
**no** new device access. The artifact is
`/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko`
**423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`**,
**80 params** (= the D1 79 + `set_mac_twice`), vermagic
`6.18.60 SMP mod_unload ARMv7 p2v8`; the copied D1 tree re-derives the D1
artifact `0cbc9e57`/418,488 B **before** the delta, so the delta is the only
variable **[V: build script]**. KAT **53/53 PASS**.

---

## 1. The design under test [V from the two sibling lanes; I on the fire's outcome]

The firmware facts are the committed decodes of
[../wifi-beacon-chain/REPORT.md](../wifi-beacon-chain/REPORT.md) sec 1-4 and
[../wifi-fw-admit/D1-VAPWAIT.md](../wifi-fw-admit/D1-VAPWAIT.md) /
[ROLE-FIX.md](../wifi-fw-admit/ROLE-FIX.md); this lane did not re-derive the
image:

* The set_mac worker **CA `0x840B4`** (key `0x0000`, 6-byte body) always copies
  the body MAC into the VAP identity `u32[mctx+0x190]+0..5` - the field the
  beacon builder CA `0xA3A9C` copies into the beacon header `+4..+9` (the
  **beacon identity**) - and then branches on **`u8[mctx+0x3E9]`** at
  `0x840E4`:
  * **`!= 2`** -> the **SMAC chain-A encoder** (`CA 0xBD038` -> band0
    `chainA+0xEC = rev16(mac[0..1])`, `+0xF0 = rev16(mac[2..3])<<16 |
    mac[4]<<8 | mac[5]`; `CA 0xBC830` -> `+0xF4/+0xF8`). This is the branch
    every **beaconing** body6=0 boot ran [V\*].
  * **`== 2`** -> the **admission-record branch**: build the 12-byte unicast
    record (role = `u8[per-link+1]` at CA `0x8415C`, `per-link =
    u32[mctx+0x4B0]`) and apply it via CA `0xF4744` into the table at CA
    `0x01067260` (+ the per-user structures and the allocator bitmap CA
    `0x001ADA40`); **it skips the chain-A calls** [V].
* The mode byte has **exactly one writer** in the image - the key-0x0064
  create continuation CA `0x44C6C`, source = create-body byte 6 (`data[6]`,
  our builder's memset 0 by default) - and **23 byte readers**, including the
  create continuation's own mode select and the AP-path workers CA `0x5FD0C`
  (inside CA `0x5FC80`, reached by our plan's `0x0073 vap_state_syn=1` step)
  and CA `0x6057E` [V].
* The D1 fire (create body byte 6 = 2) made the create continuation set
  `[mctx+0x3E9] = 2`, so the **first** set_mac call took the record branch and
  the chain-A never ran; every body6=2 boot lost the beacon (3+ boots) while
  the body6=0 boots beaconed (the beacon lottery: the ledger 2026-11-29 13:10
  and 12:50 entries) [V\*]. PD14 (record + chain-A firmware fall-through)
  reproduced the beacon-less record boot; PD15 (role-only) closed the H2D
  lane; PD16 (gate nop) did not boot (2/2, garbage page) - **the firmware
  route is exhausted** [V\*: ledger 2026-11-29 13:30/13:45].

**The route.** Keep the create body byte 6 = **0** (the beacon-friendly
configuration, and the only configuration that ever beacons [V\*]), let the
first key-0x0000 frame run the chain-A branch, **poke the mode byte from the
host** (`u8[mctx+0x3E9] = 2` through the firmware-RAM window), post the same
frame again so the worker takes the record branch, then restore the byte to 0.
The result is the 12-byte admission record **and** the chain-A words **and**
the body6=0 mode for every other firmware reader in the same boot - with the
PD4 firmware unchanged. This is exactly the alternative (d) of
[../wifi-beacon-chain/REPORT.md](../wifi-beacon-chain/REPORT.md) sec 5.2 and
the ledger 2026-11-29 13:45 route.

## 2. Why the restore of the mode byte is part of the delta [I, census V]

The raw sketch ("write 2, post again") leaves `u8[mctx+0x3E9] = 2` behind for
the rest of the boot. But the plan posts `vap_state_syn=1` (key `0x0073`)
**after** the set_mac step; that worker's `type==2 && state==1` branch reaches
CA `0x5FC80`, which applies the per-link MAC and then **tests
`u8[mctx+0x3E9]` at CA `0x5FD0C`**: `==2` runs an extra per-link block
(CA `0x7D718` / `0xB2168` / `0xF5C54` / `0x92D28` + `0x948FE`), `==0` skips it
[V census, I causality]. Leaving 2 in place would therefore recreate the
**body6=2 confound in the middle of a body6=0 boot** - precisely the variable
the beacon-chain lane identified as the plausible beacon suppressor. The
delta therefore restores the byte to **0** after the second worker's record is
observed (the record's apply is the proof the branch was taken; a bounded
wait), so every later plan step sees the mode the proven body6=0 beacon boots
had. The record is already applied at that point and is not undone by the
restore [V: the record branch does not re-read the byte after `0x840DE`].

The restore is **evidence-gated, not blind**: the driver reads back the word
after each write and logs `gate3e9` after every transition; a timeout on the
record wait is evidence-grade (the plan continues, the line says
`record=ABSENT`) because the mode is restored regardless and the beacon datum
stays attributable.

## 3. What was implemented (3 files, additions only)

The delta is [patches/0001-set-mac-twice.patch](patches/0001-set-mac-twice.patch)
(**additions only**, 3 source files; every other D1-tree source file is
byte-identical [V]):

| file | added |
| --- | --- |
| `hi5622_scan.c` | the `set_mac_twice` param (default 0, `0444`) + the twice step: runtime-mctx probe, pre-write `gate3e9 == 0` fail-closed check, bounded chain-A-completion wait (CA `0x400420EC`/`0x400420F0` encoding of the posted MAC), the RMW write + readback check, the second `hi5622_frame_post()` (label **`vap_set_mac_2`**), the bounded record wait + the D1 admission-table/bitmap probe line (**`admission set_mac_twice-post2:`**), the second-worker readback line (**`set_mac_twice post2:`**), and the restore-to-0 with readback; fail-closed parameter gates (`>1` refused before any frame; `=1` requires `vap_set_mac=1`) |
| `transport.c` | one gated helper **`hi5622_fw_ram_write()`** next to `hi5622_fw_ram_read()`: requires the programmed iATU windows, range-checks the CPU offset into the region-5 firmware-RAM window, routes the write through the existing `hi5622_write32()` (so the CA `0x400392F0` NEVER-WRITE gate still applies), `wmb()`; **no other caller** |
| `hi5622_driver.h` | the helper's declaration |

**Default-inert contract:** `set_mac_twice=0` (declared without initializer) =
the D1 module's single frame, no write, no new dmesg line; the only new
global defined symbol in the artifact is `hi5622_fw_ram_write`; the param set
is exactly the D1 set + `set_mac_twice`; the frame bytes are **reused**, not
rebuilt (the patch adds no wire-byte store) [V: KAT].

**The write is the only device state change:** two u32 writes to
`u32[mctx+0x3E8]` (the poke and the restore), both through the firmware-RAM
window, both read back; RAM-only, undone by a power-cycle; no flash, no
firmware change, no other register class touched [V: source gate].

## 4. Verification (host-only) [V]

| check | result |
| --- | --- |
| the copied D1 tree re-derives the D1 artifact before the delta | **PASS**: 418,488 B sha256 `0cbc9e57...52d3` = the D1 pin |
| delta build | **0 warnings / 0 errors**; stripped **423,896 B sha256 `f2d277e9...326b`**, unstripped 1,617,136 B sha256 `2e157a89...112f` |
| reproducibility | the lane build script does a **clean copy + baseline build + patch + delta build** and reproduces both pins byte-exactly ([evidence/build-repro.txt](evidence/build-repro.txt)) |
| parameter identity | **80** params = the D1 79 + `set_mac_twice`; vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` = unchanged |
| delta census | **3 files, additions only** (332 added lines, 0 removed); the patch applies cleanly to fresh D1 copies and reproduces the patched files byte-exactly; every other D1-tree source file byte-identical |
| default-inert gates | param default 0/`0444`; every new runtime path gated `== 1` (2 sites); `>1` refused before any frame; no new frame builder; no wire-byte store; no forbidden CA `0x400392F0` in the delta; the base NEVER-WRITE gate is retained |
| address gates | the runtime formula `0x40000000 + 0x6b8000 + mctx` is in the source/logs; historical mctx `0x00119758` -> word `0x407D1B40`, byte **`0x407D1B41`**; chain-A encoding `0x00000200`/`0x68693501` for the bench MAC `02:00:68:69:35:01` |
| device-free KAT | [tools/kat-doublemac.py](tools/kat-doublemac.py) **53/53 PASS** ([evidence/kat.txt](evidence/kat.txt)) |

## 5. The runtime mctx and the physical address formula (TASK 2)

The driver does **not** hardcode the historical CA. The twice step calls the
same probe the D1 readback uses; the probe derives the mctx from the live
module table:

```
mctx = hi5622_beacon5g_mctx_ca( u32[module_table_slot0], u32[module_table_base] )
     = slot0 + (u16)base,   accepted only inside the firmware-RAM range
```

and the physical address is computed with the contract window constants:

```
host_phys(u32[mctx + off]) = 0x40000000          (BAR0 PCI host base)
                           + 0x6B8000            (region-5 inbound window)
                           + mctx + off
```

* the mode **word** is `mctx+0x3E8`; the mode **byte** is `mctx+0x3E9`
  (byte 1 of the word, shift 8);
* for the historical bench mctx CA **`0x00119758`**:
  word phys **`0x407D1B40`**, byte phys **`0x407D1B41`**;
* the driver prints the live values in the evidence line
  (`mctx=0x...`, `the byte u8[mctx+0x3e9] is host phys 0x...`) and refuses
  (no second frame) if the write readback is not 2, so a differing mctx at
  runtime is **self-adapting** - the fire's box-side checks can use the
  printed phys instead of `0x407D1B41`;
* the recipe's box-side formula for a probe: take the `ctx=` printed by the
  plan's `vap_add post:` line (historically `0x00119758`) and read
  `bar0read1 $((0x406B8000 + CTX + 0x3E9))`; after the plan it must read
  **0** (the restore), and the dmesg `set_mac_twice: mode byte write ...`
  line is the readback datum for the 2.

## 6. The fire

[FIRE-RECIPE.md](FIRE-RECIPE.md): the F1-closed R1 line with
`fw_path=hi_wifi/FIRMWARE.PD13R.bin` (= PD4 `cfe24bfb...`) + `vap_add_body6=0
vap_wait_valid=0 set_mac_twice=1`; the RAM slot zero (`0x407D0AEC = 0`) **and**
the role RMW (`0x4082CBF0` byte 1 = 1) after the golden gate and **before** the
AP start; the guard AP and the client auth stimulus. PASS = the beacon on air
(scan `cudy-ap-test-he` / BSSID `02:00:68:69:35:01`) + the second post's
readback (`gate3e9=2`, `record=PRESENT`) + the admission row (`+4..5 =
0x000B`, MAC `00 02 01 35 69 68`) + the chain-A words (`0x403FA0EC/F0 =
0x00000200/0x68693501`) + the client auth (subtype `0x0b`, hostapd
`authenticated`), with the golden page/state/mask and slot 0.

## 7. Honest limits

* **The two-post route is designed, not yet fired.** Every step is derived
  from static decodes and proven host-write classes (the slot zero and the
  role byte are the same RAM-write class [V\*]); the acceptance test is the
  fire's readbacks.
* **The chain-A-completion wait is bounded evidence, not a hard gate**: if the
  first call's chain-A encoding is not observed within 200 ms, the plan still
  pokes and posts the second frame (the record is the route's own goal and the
  identity copy is common to both branches) - the dmesg line says
  `chain-A NOT OBSERVED`, which is a recorded negative, not a silent pass.
* **The record wait is bounded evidence too** (`record=ABSENT` on timeout);
  the mode is restored either way, so the boot stays a beacon-attributable
  body6=0 boot even when the record is missing.
* **The poke window is real**: for a few milliseconds `u8[mctx+0x3E9]` is 2
  and any concurrent firmware reader of the 23 sees the body6=2 value. Only
  one worker must see it (the second set_mac); the plan's later steps see the
  restored 0. A concurrent reader in the window is the residual risk of the
  host-message route (the firmware route had the same value permanently).
* **The role byte is still a bench write** (the H14-proven `0x4082CBF0` RMW):
  the driver does not need it for the record to exist (D1 built role-0 rows
  [V\*]), but the unicast-admission acceptance wants role 1 (`+4..5 = 0x000B`
  [V\*: ledger 2026-11-29 12:50]).
* The beacon lottery is physical: a beacon-absent boot with every readback
  right is the variance [V\*: ledger], not a new negative for this delta.
* No device was contacted; one fresh power-cycled boot per rung, one load,
  never `rmmod`.

## 8. Reproduction

```
# the lane build (clean D1 copy -> D1 baseline check -> patch -> delta build -> pins)
sh opensource/docs/incoming/wifi-double-setmac/tools/build-doublemac.sh

# the device-free KAT
.provision-venv/bin/python opensource/docs/incoming/wifi-double-setmac/tools/kat-doublemac.py
```

The build script uses the shared lab kernel/toolchain
(`/home/shibbityshwab/openwrt-lab-upstream-target/...linux-6.18.60` +
gcc-14.4.0 musl-eabi), writes only under
`/home/shibbityshwab/doublemac/`, and checks the final whole-file sha, size,
param count and vermagic [V].

## 9. The byte-level note on the evidence line

The first `vap_set_mac post:` line (the D1 line, unconditional) prints
`gate3e9=0` and `smac band0 idx0=<+0xEC>/<+0xF4>`; the module's existing probe
does **not** read `+0xF0` (the `0xBD038` key word), so the twice step reads it
itself and prints it in `set_mac_twice: first set_mac chain-A ... (+0xEC,
+0xF0)`. The fire's PASS uses that early line for the chain-A datum (the later
`0x0073` step can re-apply chain-A from `perlink+0xF4..F9` if its latch
`u8[ctx+0x534]` is clear, per
[../wifi-beacon-chain/FIRE-RECIPE.md](../wifi-beacon-chain/FIRE-RECIPE.md) H4).
