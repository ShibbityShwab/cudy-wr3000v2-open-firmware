# TABLES - the wifi-h2-role pins, the write/restore sequence, the dmesg contract and the fail-closed gates

All host-side values asserted device-free by
[tools/kat-h2role.py](tools/kat-h2role.py) ([evidence/kat.txt](evidence/kat.txt)).
**FW-RAM host phys = CA + 0x406B8000** (i.e. `0x40000000 + 0x6B8000 + CA`).
**The Lead fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md); this lane never
contacts the router.

## T1 - the one-line map and pins

| fact | value |
| --- | --- |
| new knob | **`role_temp_write`** uint, default **0** (`0444`), declared without initializer -> the module is the wifi-double-setmac module with the knob off |
| required combination | `role_temp_write=1` needs `set_mac_twice=1` (refused before any frame otherwise); `set_mac_twice=1` in turn needs `vap_set_mac=1` |
| firmware | PD4 `FIRMWARE.PD13R.bin` `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` **unchanged** |
| artifact | `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` **427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`**, **81 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| base tree | `/home/shibbityshwab/doublemac/build/tree-doublemac`, whose clean copy re-derives the doublemac artifact **`f2d277e9...326b` (423,896 B, 80 params)** before the delta |
| delta | [patches/0001-h2-role-temp-write.patch](patches/0001-h2-role-temp-write.patch) `e8dd32b6...ee84`, additions only, 1 file, 8 hunks (patched `hi5622_scan.c` = `ae689da1...a356`) |
| per-link | `u32[mctx+0x4B0]` (`HI5622_BEACON5G_MCTX_LINK_OFF = 0x4b0`); historical live CA **`0x00174BF0`** |
| **role byte** | **`u8[per-link+1]`** = byte 1 (bits 8-15) of `u32[per-link]`; historical host phys **`0x4082CBF1`** (`0x4082CBF0` = the word) |
| role value | **1** (the full record role bits -> row `+4..5 = 0x000B`); the saved pre-route value must be **0** |
| consumers | the second set_mac worker's record build CA `0x8415C`; the beacon build CA `0xA3B8C` (per-VAP table CA `0x00416480 + 0x118*byte`); the data-path event callbacks; the VAP teardown CA `0x5E958` (decode: `../wifi-fw-record-apply/REPORT.md` sec 5) |
| beacon-suppressor proof | H1 fire = the same record with the byte 0 all boot -> record `0x0009` + beacon on air; ledger `2026-11-29 15:40` |

## T2 - the sequence the delta implements (inside the existing twice step)

| # | step | device access | code anchor (patched `hi5622_scan.c`) |
| ---: | --- | --- | --- |
| a | the first key-0x0000 `set_mac` post (chain-A branch) + its readback | unchanged | existing `hi5622_scan_post_vap_set_mac()` |
| b | bounded wait for the chain-A words, then **read `per-link = u32[mctx+0x4B0]`** | read FRAM | 2b block |
| c | **save `u8[per-link+1]`** (must be 0; else REFUSE before any second frame) | read FRAM | 2b block |
| d | **write `u8[per-link+1] = 1`** (RMW of `u32[per-link]`) + read back the role byte = 1 | **gated FRAM u32 write** | 2b block |
| e | the existing mode-byte write `u8[mctx+0x3E9] = 2` (RMW of `u32[mctx+0x3E8]`) + readback | gated FRAM u32 write | existing step 3 |
| f | the second key-0x0000 `set_mac` post -> worker CA `0x8415C` reads role 1 -> CA `0xF4744` applies row `+4..5 = 0x000B` | wire (same 36-B frame) | existing step 4 |
| g | bounded record wait + admission table/bitmap readback | read PKTRAM/FRAM | existing step 5 |
| h | **RESTORE `u8[per-link+1]` = saved 0** + readback the byte = 0 **BEFORE returning to the plan**; a restore that does not confirm aborts the AP start | **gated FRAM u32 write** | 5b block |
| i | the existing second-worker readback (gate3e9 still 2) | read | existing step 6 |
| j | the existing mode-byte restore `u8[mctx+0x3E9] = 0` + readback | gated FRAM u32 write | existing step 7 |
| k | the plan continues: `vap_set_mode` / `0x0073 vap_state_syn` / ... / AP-ENABLED -> the **beacon build CA `0xA3B8C` reads the restored 0** | the AP start | inherited |

**Why the restore is where it is:** the byte feeds the beacon build that runs
on every interval; the H3 fire (restore *after* the AP start) did not bring the
beacon back (ledger `2026-11-29 15:15`), so the byte must be 0 **for the whole
AP start**, not merely later. The record is already applied when 5b runs and
the worker does not re-read the byte after CA `0x84160` (decode:
`../wifi-fw-record-apply/REPORT.md` sec 2/5), so the restore cannot undo the
record.

## T3 - the dmesg contract (the fire's readout, in order)

Grep: `dmesg | grep -E "start_ap beacon_static=1 plan|vap_add post:|frame post 'vap_set_mac|vap_set_mac:|vap_set_mac post:|set_mac_twice|role_temp_write|admission set_mac_twice-post2|AP-ENABLED|mgmt RX filter"`

| # | line (expected substrings) | datum |
| ---: | --- | --- |
| 1 | `start_ap beacon_static=1 plan: ... 14 steps ... vap_add ... vap_set_mac` | the plan |
| 2 | `vap_add post: index=0 ... ctx=0x... perlink=0x00174bf0 ... published=0x00174bf0` | the live mctx/per-link |
| 3 | `frame post 'vap_set_mac'` + `vap_set_mac: posted g0 id1 key 0x0000 body 02:00:68:69:35:01` | the first post |
| 4 | `vap_set_mac post: ... gate3e9=0 ... (match)` | the first call's body6=0 branch |
| 5 | `set_mac_twice: first set_mac chain-A OBSERVED ... +0xEC=0x00000200 +0xF0=0x68693501 ... gate3e9=0` | the chain-A ran |
| 6 | **`role_temp_write: saved u8[per-link+1]=0 and set it to 1 for the second set_mac (... role byte host phys 0x4082cbf1; published per-link=0x00174bf0) - the record's role bits will be the full 0x000B`** | the H2 save + write |
| 7 | `set_mac_twice: mode byte write u8[mctx+0x3e9]=2 (... gate3e9=2 ...)` | the existing poke |
| 8 | `frame post 'vap_set_mac_2'` + `set_mac_twice: posted g0 id1 key 0x0000 a SECOND time ... gate3e9=2 ... out[0]=0x00000000` | the record post |
| 9 | **`admission set_mac_twice-post2: bitmap=0x... rows_nonzero=1 first_slot=0 row=<next>/0200000B/68693501`** | **the record, role 1 (`+4..5 = 0x000B`)** |
| 10 | **`role_temp_write: RESTORED u8[per-link+1]=0 (saved 0, write rc=0, readback word 0x... byte=0; role byte host phys 0x4082cbf1; per-link=0x00174bf0) BEFORE the AP start/beacon build - the beacon build CA 0xA3B8C reads the restored byte; record=PRESENT`** | **the restore, before the AP start** |
| 11 | `set_mac_twice post2: ... gate3e9=2 ...` | the second worker ran |
| 12 | `set_mac_twice: create-mode byte restored to gate3e9=0 (... ) ... record=PRESENT` | the body6=0 mode back |
| 13 | `AP-ENABLED` + the mgmt RX filter line | the AP started |

## T4 - the box-side readbacks (host `bar0*` tools; immediately after AP-ENABLED)

| host phys | expect | meaning |
| --- | --- | --- |
| `0x4023F260` | the row's chain next pointer (0 before, list ptr after) | admission slot 0 |
| **`0x4023F264`** | **`0x0200000B`** (low half **`0x000B`** = role 1 + marker + in-use) | **THE RECORD ROLE** (H1 had `0x02000009`) |
| `0x4023F268` | `0x68693501` | MAC `00 02 01 35 69 68` at row `+8..11` |
| `0x40865A40` | bit 0 set | allocator bitmap |
| `0x403FA0EC` / `0x403FA0F0` | `0x00000200` / `0x68693501` | band-0 chain-A |
| `0x407D1B41` | `0` | the mode byte after the plan (restored) |
| **`0x4082CBF1`** | **`0`** | **the role byte after the AP start (restored by the driver - NOT a host write)** |
| `0x4082CBF0` | byte 1 = 0, the rest unchanged | the per-link word |
| `0x40816408` | `0x00174BF0` | the published per-link pointer (unchanged) |

## T5 - the fail-closed gates (default-inert + write/restore)

| gate | behaviour |
| --- | --- |
| `role_temp_write` default/off | 0 -> no new device access, no new dmesg line; the module is the doublemac module (`set_mac_twice=1` alone behaves as before) |
| invalid knob values | `>1` -> REFUSED before any frame; `=1` without `set_mac_twice=1` -> REFUSED before any frame |
| per-link resolvable | `u32[mctx+0x4B0] == 0` -> REFUSED (no second frame) |
| pre-route byte | `u8[per-link+1] != 0` -> REFUSED (a leftover role write would defeat the restore; power-cycle) |
| write readback | role byte must read back 1; the mode byte must read back 2; a failure -> best-effort restore of the role byte, abort before the second post |
| restore readback | the role byte must read back the saved 0 **before returning to the plan**; otherwise the AP start aborts (`-EIO`) so a suppressor-set boot can never be read as a beacon datum |
| failure paths | the mode-write failure, the mode-readback failure and the second-post failure all restore the role byte best-effort before returning |
| no other device access | the delta adds no frame builder/post, no wire-byte store, no register write, no `0x400392F0`; the only write primitive is the existing gated `hi5622_fw_ram_write()` |
| global symbols | none added; only the param section entries `__param_role_temp_write` / `__param_str_role_temp_write` and static locals appear |
