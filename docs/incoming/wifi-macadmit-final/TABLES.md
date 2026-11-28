# TABLES - the pins, the address-match census, the dispatch tables, the staging, the host-phys map

Firmware: 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`,
**CA = file offset + 0x40000**. Host views: firmware RAM phys = `0x40000000 + CA + 0x6B8000`;
device IO phys = `CA + 0x3B8000`; PKTRAM phys = `0x401D8000 + (CA - 0x01000000)`.
All `[V]` rows are re-derived from the pinned image by
[tools/macadmit_final_re.py](tools/macadmit_final_re.py) `--selftest` (**8/8 groups PASS**,
[evidence/selftest.txt](evidence/selftest.txt)); dumps in [evidence/](evidence/).
Grades: **[V]** asserted, **[V\*]** committed lane/bench, **[I]** inference, **[U]** needs a device read.

## T1 - pins

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e20...311b` |
| vendor host module (context only; not re-decoded here) | `/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko` 3,581,748 B sha256 `22fa789a...c7d2` |
| CA mapping | CA = file offset + `0x40000` (KAT-checked on the pair-A store site) |
| disassembler | capstone 5.0.7 Thumb via `.provision-venv/bin/python` |
| KAT | `--selftest` 8/8 groups PASS |

## T2 - the own-address surface and its writer census [V]

`base = u32[ctx+0x2A0]`; `slot = base + idx*0x80`; `idx = u8[helper+2]`;
`helper = u32[mctx+0x4AC]`; `ctx = 0xF4F48(u8[helper], u8[helper+1])`
(band0 `CA 0x174BF0`, band1 `CA 0x175A18`, stride `0xE28`).

| word | store site | encoder | value for `02:00:68:69:35:01` |
| --- | ---: | --- | --- |
| slot `+0xEC` | `0xBD0AC` `str.w r0,[r2,#0xec]` | `0xBD038` pair A | `0x00000200` |
| slot `+0xF0` | `0xBD0B0` `str.w r3,[r2,#0xf0]` | `0xBD038` pair A | `0x68693501` |
| slot `+0xF4` | `0xBC8A2` `str.w r0,[r2,#0xf4]` | `0xBC830` pair B | `0x00000200` |
| slot `+0xF8` | `0xBC8A6` `str.w r3,[r2,#0xf8]` | `0xBC830` pair B | `0x68693501` |

Whole-image census through `u32[ctx+0x2A0]` ([evidence/block-census.txt](evidence/block-census.txt)):

| census item | value |
| --- | --- |
| `u32[ctx+0x2A0]` load sites | **133** |
| of those, store-bearing | **114** |
| stores through the base | **306** |
| `+0xEC` / `+0xF0` / `+0xF4` writers | **exactly one each** (the sites above) |
| `+0xF8` writers | one code writer `0xBC8A6`; the extra hit `0xD3FFA` is inside the literal/data blob `0xD3FA4..0xD4034` (misdecode, not code) |
| `+0x40` / `+0x44` writers | **none** (the TX-descriptor-pointer hypothesis has no writer) |
| other words written | `+0x50` (9 sites), `+0x54` (4), `+0xC0` (1), `+0x60` (14), `+0x5C`, `+0xE4`/`+0xE8`, `+0x8EC`..`+0x8FC`, `+0x91C` array (74) |

## T3 - the mode/status pair `+0x50/+0x54` (the last unread state) [V]

| owner | site | effect |
| --- | ---: | --- |
| band start (g0 id1 key `0x0242`, worker `0x4C524`, attribution **[I]**) | `0x4DE88-0x4DE98` | saves `+0x50`/`+0x54` to `[0x7C*band+savetab]+0x90/+0x94` |
| band start | `0x4DE9C`/`0x4DEA0`/`0x4DEA6` | writes **`-1`** to `+0x50` and `+0x54` |
| same worker / stop | `0x4DF68`/`0x4DF72` | restores the saved words |
| band start, timer word | `0x4DF0E`/`0x4DF1E`/`0x4DF20` | `+0xE4 = -1`; saves `+0xE8`, writes `0x3B` |
| g0 id1 key `0x017D` (worker `0x43A49`) | `0x43ABC`/`0x43ACA` | `bit0` of `+0xC0` and `+0x54` := message flag |
| user connect (user key `0x0F`, `0x62EC0`) | `0x62FD4`/`0x62FE0`, `0x631A4`/`0x63202` | `+0x50 |= 0x20000`, then `+0x50 |= 0x10000` (gated `body[0x1C]==1`) |
| worker `0xAE8A5` (g0 id1 key `0x0104`) | `0xAE942`/`0xAE99E`, `0xAEE7C` | writes/ORs `+0x50` |

Boot expectation: `+0x50 = +0x54 = 0xFFFFFFFF`, `+0xE4 = 0xFFFFFFFF`, `+0xE8 = 0x3B`.
**Never read on the bench** (PROBES P5-P8).

## T4 - the two dispatch tables [V]

| table | CA | stride / layout | entries | proof |
| --- | ---: | --- | ---: | --- |
| A: `g0 id1` config keys | `0x10C244` | 8 B `{key, handler \| 1}` | **198** | keys used by the campaign resolve: `0x0000 -> 0x840B4` (set_mac), `0x0064 -> 0x449E4` (create), `0x0065 -> 0x46394` (vap start), `0x0069 -> 0x839B4`, `0x0073 -> 0x84920`, `0x0242 -> 0x4C524` (band start), `0x07E8 -> 0x429B0` (chan_tx_cali) |
| B: the runtime user/station family | `0x10CD34` | 12 B `{0, key, handler \| 1}` | **24** (keys `0x07..0x22`) | `0x0F -> 0x62EC0`, `0x10 -> 0x5E28C`, `0x11 -> 0x62E1C`, `0x12 -> 0x5DE7C`, `0x0B -> 0x5E2F4`, `0x17 -> 0x5F950`, `0x18 -> 0x5F8BC` |

**No key in Table A writes the chain pair except `0x0000`.** The mission's suspects
`0x5E2CA`/`0x62F5A` are inside Table-B handlers (the user MAC-set/connect paths), not AP
paths [evidence/tables.txt](evidence/tables.txt).

## T5 - the runtime MAC-set handlers (Table B) [V]

| handler | message | writes |
| --- | --- | --- |
| `0x62EC0` | user key `0x0F` (connect) | `0xBD114(vap, body+0xC)` -> `vap+0x494`; `0xBC830(helper, body+0xC)` -> pair B; `[vap+0x52E] = 1`; if `body[0x1C] == 1` also `+0x50 |= 0x10000\|0x20000` |
| `0x5E28C` | user key `0x10` (set MAC) | `0xBC830(helper, body+0x14)` -> pair B; `0xBD114(vap, body+0x14)`; `[vap+0x52E] = 1` |
| `0x62E1C` | user key `0x11` | (user path, same family) |
| `0x5DE7C` | user key `0x12` | copies 0x70 B into `[vap+0x190]+0x2BC`; sets the 16-slot bit0 words at `u32[perlink+0x2A4]+0x54+i*0x40` (`0x5DEFE-0x5DF12`) |

All resolve a user object from `body[3]` (`0x961AE`) - the station/user family. The vendor
host sends these from the `hdpp_user_sync_*`/`hmac_user_*` paths, which for an AP run only
when a client associates (REPORT section 3).

## T6 - the VAP-start staging (the "(a) per-user table" writer) [V]

`g0 id1 key 0x0065` -> worker `0x46394`; AP branch `u8[vap+4]==2`:

| site | action |
| ---: | --- |
| `0x46414` | `0xBD114(vap, u32[vap+0x190])`; `0xBD114` copies 6 B into `vap+0x494` |
| `0x464B6` | `0x5F450(user_start)`; inside it `0x5F576 -> 0xB524C` |
| `0xB526C`/`0xB5270` | `[u32[mctx+0x4B0]+0x6B0 + 4*slot] = translate(u32[mctx+0x4A0]+0x20)` |
| `0x464F2-0x4659A` | allocates the 0x118-B per-VAP record (`[perlink+0x6B8]`) and the 0x5C descriptor (`[perlink+0x6C0]`); `[perlink+0x6C4] = 0x10`; `[perlink+0x6C6] = 1` (staged) |
| `0x466CE` | `0xB5290(perlink, record, sp+0x3C)` |
| `0x46708-0x46714` | `translate(record+0x20)` stored through `[perlink+0x6BC]` (device publication) |

## T7 - the demoted / excluded candidates

| candidate | verdict |
| --- | --- |
| the 12-byte "admission record" (`0x02000009`) | firmware peer DB, present, not an RX filter (`../wifi-macrx-admit` T5) [V*] |
| the class stamp (PD5C) | downstream of the MAC match (builder `0xB9864`) [V*] |
| `+0x40`/`+0x44` TX descriptor pointers | **no writer at all** in the census [V] |
| SMAC block `+0x114/+0x115` "u16 0x0100" | the SMAC block `0x416480` has only 3 literal refs (`0x46CDA`, `0x5E994` clear, `0xA3BA2` beacon build); no host-message handler writes a `+0x114/+0x115` pair [V] |
| `+0xE4`/`+0xE8` | band start/stop snapshot words, not identity [V] |
| the per-user pointer table | written by the VAP start itself (`0x5F450 -> 0xB524C`) - probe P9 confirms/refutes [V] |

## T8 - host-phys map (probe addresses)

| object | derivation | phys |
| --- | --- | ---: |
| per-link band0 / band1 | `CA 0x174BF0` / `0x175A18` | `0x4082CBF0` / `0x4082DA18` |
| `[perlink+0x2A0]` (block base word) | `CA 0x174E90` | `0x4082CE90` |
| `[perlink+0x6B0]` per-user pointer table | `CA 0x1752A0` | **`0x4082D2A0`** |
| `[perlink+0x6B8/0x6BC/0x6C0]` staging pointers | `CA 0x1752A8..B0` | `0x4082D2A8/B0` |
| `[perlink+0x6C4/0x6C6]` record size / staged flag | `CA 0x1752B4/B6` | `0x4082D2B4/B6` |
| band0 block | base `0x40042000` | `0x403FA000` |
| band1 block | base `0x40062000` | `0x4041A000` |
| block `+0x50/+0x54` | | `0x403FA050/54`, `0x4041A050/54` |
| block pair A/B | | `0x403FA0EC/F0/F4/F8` |
| VAP object `+0x494` | `CA 0x01010F18` | `0x401E8F18+0x494 = 0x401E93AC` |

## T9 - the bench data this lane explains [V*]

| datum | source | explanation |
| --- | --- | --- |
| PD18 wrote both pairs and the auth still timed out | `mem-entries` 11:45 | the pairs are the only own-address state, and they are correct - the gate is beyond them (mode words or the SMAC comparator) |
| the runtime MAC-set paths were the last suspects | `mem-entries` 11:45 | they are user/station handlers (Table B), unreachable before the first auth |
| the 5G staging skip (`entry+0x48 = 0`) | `mem-entries` 20:00 | the same VAP-start staging family; P10-P13 make the 2.4 state visible |
