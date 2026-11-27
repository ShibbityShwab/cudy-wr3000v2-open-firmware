# TABLES - PD11 static evidence pins

All values asserted by [tools/wifi_rx_frame_filter_re.py](tools/wifi_rx_frame_filter_re.py)
`--selftest` (**181/181 PASS**) against the pinned vendor blob (928,920 B, sha256
`7fc87e20...311b`), the PD4 base image (sha256 `cfe24bfb...037b1`), the fired PD5B
artifact (sha256 `8cbcb8fd...6f34`) and the built PD11 image (sha256
`7d04e789...694e`). **CA = file offset + 0x40000**; host-RAM phys = `CA + 0x406B8000`;
device-IO phys = `CA + 0x3B8000`. `rxinfo = 0x40CBA(node) = slotbase+0xC`;
`desc = 0x40CCE(node) = slotbase+0x3C`.

## T1 - the PD11 recipe (4 segments, one combined recipe on the PD4 base)

| seg | file | CA | len | source pin (sha16) | our patched decode |
| ---: | ---: | ---: | ---: | --- | --- |
| S1 Gmgmt#1 | `0x79D04` | `0xB9D04` | 2 | `d4c91cf4c789c996` | `cmp r3, #0x70` |
| S2 Gmgmt#2 | `0x79D42` | `0xB9D42` | 2 | `48bdf18e74045282` | `cmp r1, #0x70` |
| S3 split site | `0x79D20` | `0xB9D20` | 4 | `c2e5ed623f2b3cf3` | `bl #0x1082c0` |
| S4 filter cave | `0xC82C0` | `0x1082C0` | 184 | `d81bfb50e59a9abb` (**RAZ** source) | the cave (T5) |

* S1/S2 are carried **verbatim** from `../wifi-fw-class-patch/PD5B-MGMT.recipe.json`
  (KAT: file/len/source sha16/patched bytes identical) - the live class 7 must pass the
  two management-class checks or the frames die at `0x984` before the split.
* S3 is the only vendor instruction replaced: `bne.w 0xB9EAA` -> `bl 0x1082C0`. The
  preceding `and #0xC` (`0xB9D1A`) and `cmp #8` (`0xB9D1E`) stay vendor bytes.
* S4 is OUR code (assembled with the repo toolchain; source
  [tools/pd11_cave.S](tools/pd11_cave.S)). The source window is part of the PD4 zero
  static-data gap.
* diff vs PD4 = **173 bytes**, all inside these windows; diff vs the fired PD5B =
  **171 bytes** (3 in S3 + 168 in S4).

## T2 - the split decision (the vendor path PD11 hooks)

| CA | instruction | role |
| ---: | --- | --- |
| `0xB9CFE` | `ldrb r2,[r5,#8]` | Gmgmt#1: rxinfo[8] (class nibble + flags) |
| `0xB9D00` | `and r3,r2,#0xf0` | isolate the class nibble |
| `0xB9D04` | `cmp r3,#0x10` (**PD11: `#0x70`**) | vendor class-1 check (live class 7 needs the PD5B compare) |
| `0xB9D06` | `beq #0xB9D16` | pass -> the split |
| `0xB9D08` | `movw r1,#0x984` | class-drop log |
| **`0xB9D16`** | `ldrh.w r3,[r5,#0x15]` | the route/D2 word (normalized raw `slotbase+0x2A`) |
| `0xB9D1A` | `and r3,r3,#0xc` | route selector bits 2-3 (vendor, untouched) |
| `0xB9D1E` | `cmp r3,#8` | vendor split compare (untouched) |
| **`0xB9D20`** | `bne.w 0xB9EAA` -> **`bl 0x1082C0`** | the split branch (S3) - the PD11 hook |
| `0xB9D24` | `mov r0,r4` | the vendor local-management entry = the `bx lr` fall-through |
| `0xB9D3C` | `ldrb r2,[r0,#8]` | Gmgmt#2 (local path) |
| `0xB9D42` | `cmp r1,#0x10` (**PD11: `#0x70`**) | the second class check |
| `0xB9D4E` | `and r3,r3,#0x70` | D2 = rxinfo[0x15] bits 4-6 |
| `0xB9D52` | `cmp r3,#0x40` | the vendor local-consumption test |
| `0xB9D54` | `bne.w 0xB9E9E` | D2 reject -> log 0x6FC -> free/drop |
| `0xB9D58` | `movs r3,#6` | D2 accept: the address-report formatter |
| `0xB9E5A` / `0xB9E7E` | `bl 0xBD738` (arg 7 / arg 6) | the g1 id0x14 / id0x15 reports |
| `0xB9EA2` | `movw r1,#0x6fc` | the D2-reject log id |
| **`0xB9EAA`** | `ldrb r1,[r5,#6]` | the DELIVERY entry (the push target of the filter) |
| `0xB9EAC`/`0xB9EB0` | `movs r0,#0` / `bne.w 0xBA07E` | module index 0x12 -> fan-out, else the ordinary route |
| `0xBA07E` | `bl 0xFE578` | module-context resolution (fail: log 0x8A5) |
| `0xBA092` | `bl 0x914CC` | host-list enqueue (fail: log 0x822) |
| `0xBA110`/`0xBA114` | `add r1,r2,#0xc` / `cmp #0x680` | G8 length cap (log 0x497 + band+0xCC5) |
| `0xBA134`/`0xBA138` | `cbnz r0,#0xBA144` / `movw r1,#0x49f` | G7 dest resolver (log 0x49F) |
| `0xBA150` | `movs r3,#0xd` | the g1 id13 |
| `0xBA17A` / `0xBA18C` | `bl 0x102760` / `movw r1,#0x4b3` | the post / post-fail log |

Early route dispatch (`0xB9A04-0xB9A2A`): `ip = u16[slotbase+0x2A]`; `and r1,ip,#0xC`;
`cmp r1,#8`; route `0` -> `0xB9A38` (ordinary host path), route `8` -> the local path
above (with `rxinfo[0x15] = ip` stored at `0xB9A26`), route `4`/`0xC` -> the
alternate-header family at `0xBA198` (log `0x599`).

## T3 - the raw descriptor byte map (the fields visible at the split)

The normalization (`0xB98EA-0xB9A56`) builds the 48-byte rxinfo block at `sp+0x30` from
these raw received-frame descriptor bytes (`slotbase+N`), then `memcpy`s 0x30 bytes back
over `rxinfo`. The MPDU begins at `slotbase+0x3C` and is **not** covered by the memcpy.

| raw offset | width | rxinfo target | meaning |
| ---: | ---: | --- | --- |
| `+0x1C` | u16 | `[0x17]`, `[0x19]` | sequence/first-buffer fields |
| `+0x1D` bit6 / bit7 / bit4 | bit | `[8].0`, `[9].0`, `[9].1` | the forward flag / secondary / class-adjacent bit |
| `+0x1E` | u8 | `[0xA]` | descriptor field |
| **`+0x1F` high nibble** | 4 bit | `[8].7:4` | **the class** (the value Gmgmt reads; live 7) |
| `+0x20` bits2-4 / bit7 | bits | `[0xE]` | descriptor flags |
| **`+0x2A`** | u16 | **`[0x15]`** | **bits 2-3 route, bits 4-6 D2** |
| `+0x2C` bits0-11 | u12 | `[0x13]` | the local formatter's chip-record key |
| `+0x2E` | u8 | `[4]` | the S4 window-family selector |
| `+0x32` | u16 | `[0x11]` | the MPDU frame length |
| `+0x37` low nibble | 4 bit | `[9].5:2` | the local report's address source |
| **`+0x3C`** | byte 0 | (not normalized) | **the MPDU frame-control byte 0** = `rxinfo+0x30` |

The vendor itself reads the MPDU FC byte: P gate `0xB9C1E` (`&0xFC == 0x40` =
probe-request class), routing pass `0x101D94` (`&0xFC == 0x80` = beacon class).

## T4 - the discriminator census (client vs the AP's own frames)

Client column = the live/decoded F1 frame facts; AP column = the frames the split-8 route
carries during the AP start ([U] where no live capture exists - the witness counters
resolve it). Grades: [V] asserted, [V\*] committed lane/bench, [I] inference, [U] needs
a device read.

| # | candidate | client-origin | the AP's own | verdict |
| ---: | --- | --- | --- | --- |
| 1 | route `[0x15]&0xC` | `8` [V\* PD9] | `8` (definition) [V] | branch selector, not a discriminator |
| 2 | D2 `[0x15]&0x70` | `!= 0x40` -> log 0x6FC [V decode + V\*] | consumed = `0x40`; rejected **[U]** | separates consumed/dropped only |
| 3 | class `[8]>>4` | `7` (RC-config stamp `0x4F2E` -> `(v>>9)&0xF=7`) [V\*] | `7` (same stamp) [V] | **no** |
| 4 | module index `[6]` | **[U]** | **[U]** | not usable this lane |
| 5 | **MPDU FC byte 0** `+0x30` | mgmt **requests** `0x40`/`0xB0`/`0x00`/`0x20` [I composition, V decode] | response/beacon `0x80`/`0x50`/`0x10` [I; **[U]** live] | **the chosen signature** |
| 6 | length `[0x11]` | auth ~30 B [I] | beacon > 100 B [I] | too variable |
| 7 | forward flag `[9].0` | [U] | [U] | unknown |
| 8 | `[9]&0x3C` (raw `+0x37` low nibble) | [U] | [U] | unknown |
| 9 | delivery dest nibble (`[6]` -> `0xBC524` -> `u8[rec+2]&0xF`) | [U] | n/a | not available at the split |
| 10 | TA/RA/BSSID vs the VAP MAC | client MAC | the AP's own MAC | **definitive**, needs the VAP-MAC chain [U] - follow-up |

PD11's filter = the conjunction of #2 (the vendor drop set) **and** #5 (the client
signature) **and** the host arm gate; #3/#1 are proven non-discriminating and #4/#9 are
unavailable at the split.

## T5 - the cave code map (CA 0x1082C0, 184 B; counters CA 0x108380, arm CA 0x108390)

| CA | instruction | role |
| ---: | --- | --- |
| `0x1082C0` | `ldr.w ip,[pc,#0xac]` | r12 = the counter base (literal `0x00108380`) |
| `0x1082C4` | `ldrh.w r3,[r5,#0x15]` | the route/D2 word |
| `0x1082C8` | `and r3,r3,#0xc` | the vendor route selector |
| `0x1082CC` | `cmp r3,#8` | the vendor split compare |
| `0x1082CE` | `bne.w 0x108358` | route != 8 -> the vendor delivery jump |
| `0x1082D2`-`D8` | `ldrb/adds/strb` `[ip,#0]` | **C0**: split-8 frames |
| `0x1082E0` | `and r3,r3,#0x70` | the D2 field |
| `0x1082E4` | `cmp r3,#0x40` | the vendor local-consumption test |
| `0x1082E6` | `beq.w 0x10834C` | D2 == 0x40 -> vendor keep (C1) |
| `0x1082EA`-`F0` | `ldrb/adds/strb` `[ip,#2]` | **C2**: D2-rejected (the 0x6FC drop set) |
| `0x1082F4` | `ldr.w r1,[pc,#0x7c]` | the arm cell (literal `0x00108390`) |
| `0x1082F8` | `ldrb r1,[r1]` | the arm byte |
| `0x1082FA` | `cmp r1,#0x5a` | the arm magic |
| `0x1082FC` | `bne.w 0x10834A` | unarmed -> exact vendor return |
| `0x108300` | `ldrb.w r3,[r5,#0x30]` | the MPDU FC byte 0 |
| `0x108304`/`0x108308` | `and r3,#0xc` / `cmp r3,#0` | management type test |
| `0x10830A` | `bne.w 0x108340` | non-management -> armed keep (C4) |
| `0x10830E`-`0x108316` | `ldrb` / `and #0xf0` / `cmp #0xb0` | the subtype tests: `0xB0` auth |
| `0x10831C`/`0x108322`/`0x108328` | `cmp #0x40`/`#0x00`/`#0x20` | probe-req / assoc-req / reassoc-req |
| `0x10832E` | `b.w 0x108340` | any other subtype -> armed keep (C4) |
| `0x108332`-`0x108338` | `ldrb/adds/strb` `[ip,#3]` | **C3**: client redirects |
| `0x10833C` | `b.w 0x108362` | -> the vendor delivery entry |
| `0x108340`-`0x108346` | `ldrb/adds/strb` `[ip,#4]` | **C4**: armed but excluded |
| `0x10834A` | `bx lr` | -> `0xB9D24` (the vendor local path) |
| `0x10834C`-`0x108352` | `ldrb/adds/strb` `[ip,#1]` | **C1**: D2-accepted (vendor-consumed) |
| `0x108356` | `bx lr` | -> `0xB9D24` (the vendor local path) |
| `0x108358`-`0x10835E` | `ldrb/adds/strb` `[ip,#5]` | **C5**: route != 8 |
| `0x108362` | `b.w 0xB9EAA` | the vendor DELIVERY entry |
| `0x108370`/`0x108374` | `.word 0x00108380` / `.word 0x00108390` | the two literals |

Discipline (KAT-asserted): no BL/BLX, no push/pop, branches only within the cave or to
`0xB9EAA`, stores only the six counter bytes, clobbers only r0-r3/r12, r4-r11 preserved.

## T6 - the witness counters and the arm cell

| cell | CA | host phys | meaning |
| --- | ---: | ---: | --- |
| C0 | `0x108380` | `0x407C0380` b0 | split-8 frames entering |
| C1 | `0x108381` | `0x407C0380` b1 | D2 == 0x40 (vendor-consumed) |
| C2 | `0x108382` | `0x407C0380` b2 | D2 != 0x40 (the 0x6FC drop set) |
| C3 | `0x108383` | `0x407C0380` b3 | armed redirects |
| C4 | `0x108384` | `0x407C0384` b0 | armed but excluded |
| C5 | `0x108385` | `0x407C0384` b1 | route != 8 (vendor delivery) |
| ARM | `0x108390` | `0x407C0390` | `0x5A` = armed; any other byte = unarmed |

The counters are RMW byte increments in the single builder context (no race). The arm
cell is RAZ in the shipped image; the host writes the magic only after AP-ENABLED and
disarms after the stimulus. `bar0read3 0x407C0380` / `0x407C0384` read the two dwords.

## T7 - the probe conversions (identity window; prior-lane pins re-asserted)

| probe | phys | source |
| --- | ---: | --- |
| PD11 counters | `0x407C0380` / `0x407C0384` | this lane (CA `0x108380`/`0x108384`) |
| PD11 arm cell | `0x407C0390` | this lane (CA `0x108390`) |
| g1 id13 item stats | `0x40831290` | `wifi-rx-post-class` T3 (`CA 0x179290`) |
| P24 band0+0xCC0/0xCC1/0xCC5 | `0x4082D8B0` | `rxdisp2` T1 |
| log ring (off/count) | `0x407D081E` / `0x407D0820`; ring `0x407D01CE..` | `wifi-rx-post-class` T4 |
| P25 staged fault frame | `0x6F800C` (mask `0x6F8008`) | prior fire packs |
| g1 id0x14/0x15 | the D2H catalogue | PD5B/PD8 readouts |

Log ids that name the outcome: `0x6FC` = the vendor D2 drop (a frame stayed vendor);
`0x8A5`/`0x822`/`0x49F`/`0x4B3` = the delivery route rejected a redirected frame;
`0x63A`/`0x660` = the vendor local consumer ran (D2 == 0x40); `0x984`/`0x6ED` = the
class compares did not take (wrong image); `0xA6A` = Gclass rejected the class.

## T8 - corrections and honest unknowns

| item | correction / status |
| --- | --- |
| "the split-8 branch is a local-management sink" | it is the vendor's management-report **consumer**: D2 == 0x40 -> g1 id0x14/0x15 reports; D2 != 0x40 -> log `0x6FC` drop (`wifi-rx-post-class` correction, re-asserted here) |
| "PD8B proves a redirect cannot separate the frames" | PD8B proves a **blanket** D2-reject redirect is unsafe at AP time; PD11 adds the frame-class test + the host arm window + the witness counters |
| "the class is the discriminator" | the class is the same RC-config stamp (7) on every frame - non-discriminating [V] |
| the AP-start frame classes (D2/FC) | **[U]** - the PD11 witness counters (C0/C1/C2/C5, unarmed) measure them in the first boot |
| the arm-cell visibility to the device CPU | **[U]** - the host write/readback + the C3/C4 counters decide; if invisible, the follow-up needs an uncached/device-IO arm path |
| the client stimulus subtype mix | **[U]** - the whitelist covers all four request subtypes; C3/C4 show the split |
| `rxinfo[6]` for split frames / the delivery sub-route | **[U]** - either vendor sub-route can only drop (0x8A5/0x49F) |
| the definitive TA-vs-AP-MAC discriminator | **[U]** - needs the VAP-MAC pointer chain; named follow-up |
