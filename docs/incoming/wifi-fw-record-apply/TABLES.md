# TABLES - the CA 0xF4744 write census, the beacon-path consumers of the per-link, and the PD17 pins

All values asserted device-free by [tools/kat_pd17.py](tools/kat_pd17.py)
(**106/106 PASS**, [evidence/kat.txt](evidence/kat.txt)) against the pinned
vendor blob (928,920 B, sha256 `7fc87e20...311b`), the PD4 base image
(sha256 `cfe24bfb...037b1`) and the built PD17 image (sha256
`4fa45dab...ccb9`). **CA = file offset + 0x40000**;
FW-RAM host phys = `CA + 0x406B8000`; PKTRAM host phys =
`CA - 0x01000000 + 0x401D8000`; device-IO phys = `CA + 0x3B8000`.

## T1 - the one-line map

| fact | value |
| --- | --- |
| record apply caller | `g0 id1 key 0x0000` set_mac worker CA **`0x840B4`**, last block, only from the `u8[mctx+0x3E9]==2` branch (`0x840E4 bne 0x8416A` skips it) |
| apply entry | CA **`0xF4744`**, args `r0 = u32[mctx+0x4B0]` (per-link, CA `0x174BF0`), `r1 = sp` (22-byte record) |
| apply return | CA `0x84168` (`b 0x84156` -> return 0); two call sites in the image: `0x84164` (set_mac VAP record) and `0x989F4` (the user/station record, `record[8]=0`) |
| record layout (set_mac) | `[0..5]` MAC; `[6..7] = u16[mctx+0x522]`; `[8] = 1` (marker); `[9]` role; `[0xA..0x15]` zero (memset CA `0xC1E0C` of 0x16 B, CA `0x84110`; set at `0x84144/0x84146`/`0x84160`) |
| admission table | 12-byte rows, 128 slots, PKTRAM CA **`0x01067260`** (host phys `0x4023F260`) |
| per-user record | 0x50-byte entries, index `record[6..7] & 0xFFF`, PKTRAM CA **`0x01064260`**, **skipped** when `record[8]!=0` (CA `0xF47B4 ldrb r2,[r4,#8]; 0xF47B8 bne 0xF482A`) |
| hash chain heads | 512 x u32, PKTRAM CA **`0x01066A60`**; hash = `(sum of the 6 MAC bytes) & 0x1FF` (CA `0xB0786`) |
| allocator bitmap | 16 B (128 bits), FW-RAM CA **`0x001ADA40`** (host phys `0x40865A40`); alloc CA `0xB073A` -> set-bit CA `0xC1F50` |
| per-link lock | mutex at `perlink+8` (CA `0xFDF8E`/`0xFDF50`) + HW semaphore regs `0x40101920/24/28` (CA `0xB286C`/`0xB285C`), balanced |

## T2 - CA 0xF4744: the complete linear-decoded store census (23 stores)

| CA | instruction | effective target | on the set_mac path? |
| ---: | --- | --- | --- |
| `0xF474E` | `strh r3,[r6,#-4]!` | stack (slot scratch) | yes |
| `0xF478C` | `strh.w r8,[r3,#6]` | row `+6..7` = MAC[0..1] BE | yes |
| `0xF4790` | `str r7,[r3,#8]` | row `+8..11` = MAC[2..5] (rev16-pair) | yes |
| `0xF4796` | `str r1,[sp,#4]` | stack (table base save) | yes |
| `0xF479C` | `strb r2,[r3,#4]` | row `+4` = role bits 1-2 | yes |
| `0xF47A4` | `strb r2,[r3,#4]` | row `+4` = bit3 VAP marker | yes |
| `0xF47B2` | `strh r2,[r3,#4]` | row `+4..5` = role<<1 + bit3=1 + (u16[mctx+0x522]&0xFFF)<<4 | yes |
| `0xF47D6` | `strh.w r8,[r1,#4]` | per-user `+4..5` | **no** (record[8]==0 path) |
| `0xF47DA` | `str.w r7,[sb,r5]` | per-user `+0..3` = MAC[2..5] | **no** |
| `0xF47E0` | `strb r3,[r1,#6]` | per-user `+6` | **no** |
| `0xF47E4` | `strb r3,[r1,#7]` | per-user `+7` | **no** |
| `0xF47EE` | `strh r3,[r1,#8]` | per-user `+8..9` | **no** |
| `0xF47FA` | `strb r3,[r1,#9]` | per-user `+9` bit3 | **no** |
| `0xF4802` | `strb r3,[r1,#9]` | per-user `+9` bit4 | **no** |
| `0xF480A` | `strb r3,[r1,#9]` | per-user `+9` bit5 | **no** |
| `0xF4812` | `strb r3,[r1,#9]` | per-user `+9` bit6 | **no** |
| `0xF481A` | `strb r3,[r1,#9]` | per-user `+9` bit7 | **no** |
| `0xF4824` | `strb r3,[r1,#0xa]` | per-user `+0xa` | **no** |
| `0xF4828` | `strb r3,[r1,#0xb]` | per-user `+0xb` | **no** |
| `0xF4838` | `str r3,[sp,#0xc]` | stack (lock flags) | yes |
| `0xF488E` | `str r3,[r5]` | `*&heads[hash]` = the row (chain head) | yes |
| `0xF4890` | `str.w r4,[r2,fp]` | row `+0..3` = old head | yes |
| `0xF489C` | `strb r2,[r3,#4]` | row `+4` bit0 = in-use | yes |

**The whole write set on the set_mac path is therefore**: 7 row/chain stores +
1 stack + (via callees) the bitmap bit and the lock. **No store targets a
device register, the per-link body (other than the mutex fields), the mctx, the
band object, the wheel, the per-VAP table CA `0x00416480`, or the data-path
base CA `0x00173800`.**

## T3 - CA 0xF4744: the literal set and the callees

| literal pool | value | meaning |
| ---: | ---: | --- |
| CA `0xF48A8` | `0x001ADA40` | allocator bitmap (FW-RAM) |
| CA `0xF48AC` | `0x01067260` | 12-byte admission table |
| CA `0xF48BC` | `0x01064260` | 0x50-byte per-user records |
| CA `0xF48B4` | `0x01066A60` | 512 hash heads |
| CA `0xF48B0` / `0xF48B8` | `0x107A10EF` / `0x103710EF` | log-tag constants (failure logs only) |

| CA | callee | role | path |
| ---: | ---: | --- | --- |
| `0xF475C` | `0xB073A` | alloc a bit from a 16-byte bitmap, write the slot index to `[r2]`, fail `0x8B2D` when full | always |
| `0xF47CA` | `0xC1E0C` | memset the 0x50-B per-user record | per-user only |
| `0xF482C` | `0xB0786` | MAC byte-sum hash (`& 0x1FF`) | always |
| `0xF4842` | `0x41F90` | log (hash `>= 0x200`: id `0x1F7`) | failure |
| `0xF4870` | `0xB286C` | per-link mutex + HW semaphore acquire (fail: log id `0x20C`) | always (released) |
| `0xF487C` | `0x42C28` | log (lock failure id `0x20C`) | failure |
| `0xF48A0` | `0xB285C` | release (`strh 0 -> 0x40101924` + mutex release) | always |

Reader census of the three structures: the table base `0x01067260` is loaded
only at CA `0xF4772` (the apply) and CA `0xB2BAA` (the delete path); the heads
`0x01066A60` at CA `0xF484C` (apply), `0xB2B4A` (find), `0x82C36` (MAC lookup
consumer), `0xD3C64` (boot init); the bitmap at CA `0xF475A` (apply) and
`0xB2BB6` (free). The only consumer outside the admission subsystem is the
MAC RX admission lookup at CA `0x82BC8` (`0xB0786` hash -> heads walk ->
`[row+6]`/`[row+8]` MAC compare) - **no beacon-path code reads the admission
database at all**.

## T4 - the beacon build's read of the per-link (the beacon-path datum)

The sub-3 event handler CA `0x4C082` builds the per-slot beacon in CA `0xA3A00`
(call site CA `0x4C308`; args `r0 = band ctx`, `r1 = the bound VAP object`,
`r2 = frame buffer`, `r3 = bandstate+0x28`, stack `[sp]=sp+0xC`, `[sp+4]=1`).

| CA | instruction | role |
| ---: | --- | --- |
| `0xA3A9C` | `ldr.w r3,[r5,#0x190]` | the beacon identity source = the VAP object MAC (copied to frame `+4..9` at `0xA3A9E-0xA3AB6`) - written by **both** set_mac branches |
| `0xA3AB8` | `add.w r3, sb, #0x1a00` | band ctx + 0x1A00 = the **published per-link pointer** (band publisher CA `0x48A68/0x48A6C`) |
| `0xA3ABC` | `ldr r2,[r3]` | r2 = the per-link (CA `0x174BF0` for band 0) |
| `0xA3AC2` | `cmp r2,#0` | 0 -> log id `0x1E0` and continue |
| `0xA3AC4` | `bne 0xA3B8C` | the live path |
| **`0xA3B8C`** | **`ldrb r2,[r2,#1]`** | **u8[per-link+1] - the byte the host role write sets** |
| `0xA3B8E` | `cmp r2,#1` | `>1` -> log id `0x1E5` and skip the stamp |
| `0xA3B9E` | `mov.w r0,#0x118` | the per-VAP table stride |
| `0xA3BA2` | `ldr r1,[pc,#0xa0]` | table base CA **`0x00416480`** (FW-RAM, host phys `0x40ACE480`) |
| `0xA3BA4` | `mla r2,r0,r2,r1` | entry = `0x416480 + 0x118*u8[perlink+1]` |
| `0xA3BA8` | `strb.w r3,[r2,#0x116]` | stamp = `u16[bandstate+0x34] >> 10` (the per-band TBTT interval value, sub-3 sets `state[0x34]` at CA `0x4C5D4`) |

The same two per-link bytes are the per-VAP/per-user indices of the data path:

| CA | instruction | role |
| ---: | --- | --- |
| `0x745E0` | `ldr.w r4,[r0,#0x4B0]` | the event callback 1 takes the per-link |
| `0x74600/0x74604/0x74608` | `mov.w r3,#0x7E0; ldrb r2,[r4,#1]; muls r3,r2,r3` | offset = `0x7E0*u8[perlink+1]` |
| `0x74606/0x7460A/0x7460E` | `ldrb r6,[r4]; mov.w r2,#0xFC0; mla r6,r2,r6,r3` | + `0xFC0*u8[perlink]` |
| `0x74612` | `ldr r3,[pc,#0x84]` | data-path base CA **`0x00173800`** |
| `0x74698`-ish | descriptor writes | `perlink+0xDF8..`, `perlink+0xDE0..` |
| `0x7469C` | `ldr.w r4,[r0,#0x4B0]` ... `0x746C0/0x746C2` | the second callback, same two-byte index pair |
| `0x5E958` | `ldr.w r3,[r4,#0x4B0]; ldrb r3,[r3,#1]; cmp #1 ...` | VAP teardown clears `0x416480+0x118*u8[perlink+1] + 4*mctx[0]` |

**Consequence:** with `u8[perlink+1] = 0` (every beaconing `body6=0` boot) the
beacon build stamps entry 0 of the per-VAP table and the callbacks use the
per-user index 0. The record route's host role write leaves the byte at **1**
for the rest of the boot. `0xF4744` does not write this byte; the host does (and
the driver only restores the mode byte `mctx+0x3E9`).

## T5 - PD17 (the chosen firmware fix): recipe + cave

Recipe `PD17` on the PD4 base, 2 segments:

| seg | file | CA | len | source pin | our patched bytes | decode |
| ---: | ---: | ---: | ---: | --- | --- | --- |
| S1 apply site | `0x44164` | `0x84164` | 4 | `3a55709eefff70f0` (`70 f0 ee fa`) | `84f01cf9` | `bl #0x1083a0` (was `bl #0xf4744`) |
| S2 cave | `0xC83A0` | `0x1083A0` | 36 | `6db65fd59fd356f6` (**RAZ**, 36 zero bytes) | `10b52c46ecf7cef9044a12785a2a04d1d4f8b00402490978417010bde0831000e4831000` | see below |

Cave schedule (verified by capstone in the KAT):

| CA | bytes | instruction |
| ---: | --- | --- |
| `0x1083A0` | `10 b5` | `push {r4,lr}` |
| `0x1083A2` | `2c 46` | `mov r4,r5` (save the live mctx; r5 = the worker's mctx) |
| `0x1083A4` | `ec f7 ce f9` | `bl 0xF4744` (the vendor apply, unchanged arguments r0/r1) |
| `0x1083A8` | `04 4a` | `ldr r2,[pc,#0x10]` -> arm cell CA `0x1083E0` |
| `0x1083AA` | `12 78` | `ldrb r2,[r2]` |
| `0x1083AC` | `5a 2a` | `cmp r2,#0x5A` |
| `0x1083AE` | `04 d1` | `bne 0x1083BA` (**unarmed -> pop, exactly the vendor call**) |
| `0x1083B0` | `d4 f8 b0 04` | `ldr.w r0,[r4,#0x4b0]` (the per-link) |
| `0x1083B4` | `02 49` | `ldr r1,[pc,#8]` -> saved cell CA `0x1083E4` |
| `0x1083B6` | `09 78` | `ldrb r1,[r1]` |
| `0x1083B8` | `41 70` | `strb r1,[r0,#1]` (restore `u8[perlink+1]`) |
| `0x1083BA` | `10 bd` | `pop {r4,pc}` -> returns to CA `0x84168` |
| `0x1083BC` | `e0 83 10 00` | literal: arm cell CA `0x1083E0` |
| `0x1083C0` | `e4 83 10 00` | literal: saved cell CA `0x1083E4` |

Host-written cells (stay zero in the image; both u32-aligned so `bar0write4`
is safe): arm cell CA `0x1083E0` = host phys **`0x407C03E0`** (write `0x5A`),
saved cell CA `0x1083E4` = host phys **`0x407C03E4`** (write the pre-route
`u8[0x4082CBF1]`, expected 0).

**Unarmed equivalence:** the cave then executes `push {r4,lr}; mov r4,r5;
bl 0xF4744; pop {r4,pc}` - the same call with the same arguments (`r0 =
per-link`, `r1 = record` set by CA `0x84116`/`0x8415E`) and the same return
address (CA `0x84168`), no other memory write and no flag dependence (the next
vendor instruction at `0x84168` is `b 0x84156`, then `movs r0,#0`). The boot's
create/set_mac path therefore cannot change while the cell is 0.

## T6 - the diff census and protected areas

| item | state |
| --- | --- |
| diff vs PD4 | **37 bytes**: file `0x44164`, `0x44166..67` (3 B of the site; `0x44165` coincides) + file `0xC83A0..0xC83BE` (31 B) + `0xC83C0..0xC83C2` (3 B) of the cave - no other byte |
| length | unchanged 928,920 B |
| entry words / reserved exception-record area | file `0x00..0x4F` == the pinned vendor image |
| cave source | 36 zero bytes in PD4, inside the PD4 zero static-data gap `[0x108197,0x108413)` (sibling `wifi-rx-frame-filter` sec 3.3) |
| gap neighbours (no overlap) | PD4 stub cave `0x108240..0x10827F`, PD11 cave/counters/arm `0x1082C0..0x108391`, PD9 funnel counters `0x108318..0x10831F` |
| references into the cave window | none in the vendor image and none in PD4 (whole-image literal + branch/ADR census) |
| arm/saved cells | CA `0x1083E0` / `0x1083E4`, zero in PD4 and PD17, in the gap, no reference |

## T7 - the fire decision matrix (one line per fresh boot)

| run | configuration | PASS datum | verdict -> next |
| ---: | --- | --- | --- |
| C0 | PD17 **unarmed** + the doublemac R1 line (no arm/saved writes, **no role write**) | page golden:1/mask 0, AP-ENABLED, beacon on air, record row `+4..5 = 0x0009` (role 0) | PD17 is boot-safe; then C1 |
| C1 | the doublemac route **without the role write** (`vap_add_body6=0 set_mac_twice=1`; record role 0, per-link byte stays 0) | record present `0x0009` + **beacon on air** | **the role write was the beacon suppressor** (mechanism proven) -> C2/C3 for the role-1 record |
| C1b | the doublemac route **with the role write** (today's failing line) | record `0x000B` + **beacon absent** | reproduces the matrix; the confounder is pinned (then C2/C3) |
| C2 | the doublemac route + role write + **host restore** `u8[0x4082CBF1]=0` right after the guard AP start | record `0x000B` + **beacon on air** (the restore can be late: beacons repeat) | the preferred **host-side** fix works with no firmware change -> put the restore in the driver (REPORT sec 7) |
| C3 | **PD17 armed** + role write + saved cell = 0 + the doublemac route | record `0x000B` + the per-link byte read back **0** + **beacon on air** | the production firmware fix works -> keep PD17; next rung = the auth on the same boot |
| C3- | PD17 armed but the saved cell unwritten/wrong | record present, beacon absent | not a rung datum - re-check the arm/saved readbacks |

Any mask/page/`state != 1` anomaly is not a rung datum: power-cycle, record,
no retry in the boot.
