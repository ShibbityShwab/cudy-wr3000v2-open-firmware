# REPORT - H2: the per-link role byte 1 for the record, 0 for the beacon build - the driver-side final admission fix

**Lane:** `wifi-h2-role`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins - the **2026-11-29 15:40 H1 entry**). **HOST-ONLY**:
source delta, local builds, device-free KATs. No device was contacted, no
register written, no fire. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md).

Grades: **[V]** re-derived/asserted here by
[tools/kat-h2role.py](tools/kat-h2role.py) ([evidence/kat.txt](evidence/kat.txt));
**[V\*]** a bench datum from a committed lane / the ledger; **[I]** inference.

---

## 0. THE ANSWER (one paragraph)

H2 is the driver-side final admission fix with **no firmware patch**. The H1
fire (ledger 2026-11-29 15:40) proved the mechanism live: with the per-link
role byte `u8[per-link+1]` at 0 for the whole boot, the admission record
(role 0x09 + the MAC) and the 2.4 GHz beacon **coexist**, but the client's
unicast auth still timed out - so the record's role bits must be the full
**0x000B** (role 1) and the role byte 1 is the beacon suppressor the beacon
build itself reads (CA `0xA3B8C` -> per-VAP table `0x00416480 + 0x118*byte`).
This lane adds one default-inert parameter **`role_temp_write=1`** to the
wifi-double-setmac module: inside the existing `set_mac_twice` step, after the
first (chain-A) key-0x0000 post, the driver reads `per-link =
u32[mctx+0x4B0]`, saves `u8[per-link+1]` (must be 0), writes it to **1**
through the existing gated firmware-RAM helper and reads it back, the existing
mode-byte poke and the **second** `set_mac` post then build the admission
record with role 1 (row `+4..5 = 0x000B`), and **immediately after the record
readback the driver restores the byte to the saved 0 and reads it back before
returning to the plan** - so the AP start's beacon build (CA `0xA3B8C`) and
every later plan step see 0, the value every beaconing `body6=0` boot had. A
restore that does not confirm aborts the AP start. The module is built from a
**clean copy of the wifi-double-setmac build tree whose baseline re-derives
the doublemac artifact byte-exactly** (`f2d277e9...326b`, 423,896 B, 80 params)
before the delta; with `role_temp_write=0` it performs no new device access and
prints no new line. The artifact is
`/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko`
**427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`**,
**81 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`; the firmware stays
**PD4 / `FIRMWARE.PD13R.bin`** (no patch). PASS is a single fresh-boot datum:
the beacon on air (host scan) **and** the record row `+4..5 = 0x000B` **and**
the restore line (the byte back to 0, read at `0x4082CBF1`) **and** the client's
auth subtype `0x0b` with hostapd `authenticated`.

---

## 1. The evidence this delta is built on [V\* + V decode]

The lane re-uses the pinned decodes of the two sibling lanes and the H1 fire;
it does not re-derive the firmware.

* **The role byte is the record's role source.** The key-0x0000 set_mac worker
  CA `0x840B4` takes the `==2` (record) branch on `u8[mctx+0x3E9] == 2`, builds
  the 12-byte record with `role = u8[per-link+1]` (the only per-link byte read
  in the worker, CA `0x8415C`; `per-link = u32[mctx+0x4B0]`) and calls the
  apply CA `0xF4744`. The apply writes row bits 1-2 of `row+4` from
  `record[9]` (role) and bit 3 from `record[8]` (marker), plus the in-use bit0
  at the end -> with role 1 the row's low half is **0x000B**, with role 0 it is
  **0x0009** (`../wifi-fw-record-apply/REPORT.md` sec 2, TABLES T1/T2).
* **The apply itself is exonerated.** CA `0xF4744`'s complete write set is the
  admission row/chain/bitmap and a balanced per-link lock; no store or literal
  reaches the beacon machinery (`../wifi-fw-record-apply/REPORT.md` sec 3).
* **The suppressor is the per-link role byte.** The beacon build reads it on
  every interval: CA `0xA3AC2` loads the published per-link from
  `bandctx+0x1A00`, CA `0xA3B8C` loads `u8[per-link+1]`, CA `0xA3BA4` computes
  `0x00416480 + 0x118*u8[per-link+1]`, CA `0xA3BA8` stamps the per-band TBTT
  value into it (`../wifi-fw-record-apply/TABLES.md` T4). Every beaconing
  `body6=0` boot had the byte at **0**; the record route's host role write left
  it at **1** for the rest of the boot.
* **H1 made it a measurement** [V\*: ledger 2026-11-29 15:40]: the same
  doublemac route with the role write **omitted** (byte 0 throughout) gave the
  record (role 0x09 + the MAC) **and the beacon on air (host scan = 1)** in one
  boot. The auth (stimulus sent 3x) still timed out -> the role-0 record does
  not satisfy the unicast admission.
* **The restore must precede the AP start** [V\*: ledger 2026-11-29 15:15]:
  H3 restored the byte to 0 *after* the AP start and the beacon stayed absent;
  the beacon build had already read 1 (or the stamped state had already been
  derived), so a late restore does not re-trigger the build. The byte has to be
  0 for the whole AP start, and 1 only when the record is built.

**The contradiction H2 resolves:** role 1 for the record **and** role 0 for the
beacon build in the **same boot** - possible only by an intra-`set_mac`
window: set 1 -> second post -> save the record -> restore 0 -> then let the
plan reach the AP start.

## 2. The design under test [I; every address/decode V]

The delta is inside the existing `set_mac_twice` step of the sibling lane
(`../wifi-double-setmac/REPORT.md`), between the chain-A completion wait and
the second post. The step already writes `u8[mctx+0x3E9] = 2` (the
admission-record mode) and restores it to 0 before the later plan steps; H2
adds the **second** temporary byte:

```
[first set_mac post: chain-A branch]                 (unchanged)
per-link = u32[mctx+0x4B0]                           (read)
saved = u8[per-link+1]                               (read; MUST be 0)
u8[per-link+1] = 1                                   (RMW u32[per-link], read back)
u8[mctx+0x3E9] = 2                                   (existing write, read back)
[second set_mac post -> worker reads role 1 -> CA 0xF4744 -> row +4..5 = 0x000B]
[record readback: admission table + allocator bitmap]
u8[per-link+1] = saved = 0                           (RMW, read back BEFORE the plan continues)
[second-worker readback]                             (existing; gate3e9 still 2)
u8[mctx+0x3E9] = 0                                   (existing restore, read back)
[plan continues -> vap_set_mode / 0x0073 / ... / AP start -> beacon build CA 0xA3B8C reads 0]
```

Address derivation (the same formula the doublemac lane used for the mode
byte): `per-link` is a firmware-RAM CPU offset, so its host phys is
`0x40000000 (BAR0) + 0x6B8000 (region-5 inbound window) + CA`. The historical
live per-link CA **`0x174BF0`** -> word **`0x4082CBF0`**, role byte
**`0x4082CBF1`**. The driver reads the live per-link from
`u32[mctx+0x4B0]`, prints the live host phys in the evidence line, and writes
through the existing range-checked `hi5622_fw_ram_write()` (which keeps the
`0x400392F0` never-write gate). The write is RAM-only and undone by a
power-cycle.

**Save/restore, not a blind write 0:** the step saves what it found, refuses a
nonzero saved value (a leftover role write would defeat the restore and make
the boot unattributable), writes 1, and restores the saved value - so the
mechanism is self-describing and the readback lines carry both values.

## 3. What was implemented [V: patch/KAT]

The delta is [patches/0001-h2-role-temp-write.patch](patches/0001-h2-role-temp-write.patch)
(**additions only**, **1 file**, 8 hunks): `hi5622_scan.c`.

| added | what |
| --- | --- |
| the `role_temp_write` parameter | `static unsigned int hi5622_role_temp_write;` (no initializer = 0), `module_param_named(role_temp_write, ..., uint, 0444)`, `MODULE_PARM_DESC` |
| the constants | `HI5622_ROLE_TEMP_WRITE_PERLINK_OFF` (= `HI5622_BEACON5G_MCTX_LINK_OFF`, 0x4b0), `_SHIFT` = 8 (byte 1), `_ROLE` = 1, `_BAND_PUBLISH_OFF` = 0x1a00 (the published per-link pointer for the evidence line) |
| two static helpers | `hi5622_scan_role_temp_byte()` (the byte extractor) and `hi5622_scan_role_temp_rmw()` (the gated RMW: read word, mask bits 8-15, write, read back; only primitive = `hi5622_fw_ram_write()`) |
| the 2b block | open the window: per-link read, save, saved==0 gate, published-pointer readback, write 1 + readback check, evidence line (or REFUSE) |
| the 5b block | close the window after the record readback: restore the saved byte, readback check, evidence line; a failed readback aborts the AP start (`-EIO`) |
| the failure-path restores | the mode-word write failure, the mode readback failure and the second-post failure each restore the role byte best-effort before returning |
| the two parameter gates | `>1` refused before any frame; `=1` requires `set_mac_twice=1` |

**Default-inert contract:** `role_temp_write=0` -> no new device access, no new
dmesg line, no change to the wire frames; the module behaves exactly like the
wifi-double-setmac module (`set_mac_twice` alone keeps its old semantics). The
new paths are gated by `hi5622_role_temp_write == 1u`; no global symbol is
added (the param is static); no new frame builder, frame post or wire-byte
store exists.

**The only device writes of the H2 path** are two u32 firmware-RAM RMWs of
`u32[per-link]` (the write and the restore) plus the pre-existing mode-byte
RMWs of the doublemac step. All are RAM-only, read back, and undone by a
power-cycle. No flash, no firmware change, no register class other than the
region-5 window.

## 4. Verification (host-only) [V]

| check | result |
| --- | --- |
| the clean copy of the doublemac tree re-derives the doublemac artifact | **PASS**: 423,896 B sha256 `f2d277e9...326b`, 80 params = the wifi-double-setmac pin, BEFORE the delta |
| delta build | **0 warnings / 0 errors**; stripped **427,528 B sha256 `d27174c7...f35c`**, unstripped 1,622,356 B sha256 `8d0dd35f...e38b` |
| reproducibility | [tools/build-h2role.sh](tools/build-h2role.sh) does a clean copy + baseline identity build + patch + delta build and reproduces both pins byte-exactly ([evidence/build-repro.txt](evidence/build-repro.txt)) |
| delta census | **1 file, additions only** (187 added lines, 0 removed); every other base-tree source file byte-identical; the patch applies cleanly to fresh copies and reproduces the patched `hi5622_scan.c` (`ae689da1...a356`) |
| parameter identity | **81 params** = the doublemac 80 + `role_temp_write`; vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` unchanged |
| default-inert gates | param default 0/`0444`; every new runtime path gated; `>1` and "`=1` without `set_mac_twice=1`" refused before any frame; the new paths add no frame builder/post/wire store and no `0x400392F0` write; the base never-write gate retained |
| sequence gates | the role write is textually before the second `vap_set_mac_2` post; the restore is after the admission probe line and before the mode restore; the restore line prints before the second-worker readback |
| address gates | historical per-link `0x174BF0` -> word `0x4082CBF0` / byte `0x4082CBF1`; role 1 -> row low half `0x000B`, role 0 -> `0x0009` |
| device-free KAT | [tools/kat-h2role.py](tools/kat-h2role.py) **PASS** ([evidence/kat.txt](evidence/kat.txt)) |

## 5. The fire (one paragraph)

[FIRE-RECIPE.md](FIRE-RECIPE.md): the F1-closed R1 load line with
`fw_path=hi_wifi/FIRMWARE.PD13R.bin` (PD4) + **`vap_add_body6=0
vap_wait_valid=0 set_mac_twice=1 role_temp_write=1`**; after the golden gate,
the **slot zero RAM write only** (`0x407D0AEC = 0`) and **no host role write**
(the pre-route `0x4082CBF0` byte 1 must read 0; the driver does the role window
itself); then the guard AP (one hostapd, ch6, open), the host scan (the beacon
datum), and one client's auth stimulus. PASS = the dmesg contract of
[TABLES.md](TABLES.md) T3 (the save line, the role-1 record
`row=.../0200000B/68693501`, the restore line `byte=0 ... record=PRESENT`) +
the beacon on air (`cudy-ap-test-he`, BSSID `02:00:68:69:35:01`) + the box
readback `0x4082CBF1 = 0` + the auth subtype `0x0b` / hostapd `authenticated`,
with the golden page/state/mask and slot 0. One rung per fresh power-cycled
boot; one load per boot; never `rmmod`.

## 6. Honest limits

* **The write window is real** [I]: for the few milliseconds between the role
  write and the record readback, `u8[per-link+1] = 1` and any concurrent
  firmware consumer of that byte (the data-path event callbacks' per-VAP index,
  the VAP teardown) sees 1. The route needs only the second set_mac worker to
  see it; the plan is sequential and the later steps run after the restore. The
  same class of window already exists for the mode byte in the doublemac step.
* **The suppressor mechanism is not fully isolated** [I]: the byte feeds the
  beacon build's per-VAP stamp index and the data-path callback index. H2 keeps
  the beacon build's read at 0; a PASS proves the byte is the suppressor in
  that build, not which downstream consumer of the byte matters.
* **The auth gate is the open variable** [V\*]: the H1 role-0 record did not
  authenticate. H2 produces role-1 rows while restoring the byte; whether that
  is sufficient for the client's unicast auth is exactly what the fire
  measures. If the auth still drops with a role-1 record + beacon, the
  remaining suspects are the RX admission/class path (the decode shows the
  record is consumed by the MAC RX lookup CA `0x82BC8`), not the beacon.
* **The pre-route byte must be 0**: a boot with a leftover role write (e.g. a
  shell H3b write earlier in the same boot) is refused by the driver - by
  design, so a suppressor-set boot cannot be misread as an H2 datum.
* **The H2 datum is a single boot** until the Lead fires it; the beacon has a
  physical variance (the ledger's 12:50/13:10 lottery), so a beacon-absent boot
  with every readback right is a rotation, not an automatic negative.
* No device was contacted; one fresh power-cycled boot per rung, one load,
  never `rmmod`.

## 7. Reproduction

```
# the lane build (clean doublemac copy -> baseline identity -> patch -> build -> pins)
sh opensource/docs/incoming/wifi-h2-role/tools/build-h2role.sh

# the device-free KAT
.provision-venv/bin/python opensource/docs/incoming/wifi-h2-role/tools/kat-h2role.py
```

The build script uses the shared lab kernel/toolchain
(`/home/shibbityshwab/openwrt-lab-upstream-target/...linux-6.18.60` +
gcc-14.4.0 musl-eabi when that is the first lab root with both), writes only
under `/home/shibbityshwab/h2role/`, and checks the final whole-file sha, size,
param count and vermagic [V].
