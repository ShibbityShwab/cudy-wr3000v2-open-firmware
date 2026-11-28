# TABLES - the decoded firmware/host interface (BA/aggregation + rate control)

Every address is a CA in the pinned firmware unless marked `.ko` (host module `.text`/`.data`
offset). `firmware RAM phys = CA + 0x406B8000`; `BAR0 = phys - 0x40000000`. Reproduce with
`tools/fw_tables.py --selftest` (42/42) and `--all`. No vendor byte or firmware byte is
reproduced here - derived addresses, keys, offsets, field maps only.

## T1. The two H2D dispatch layers (new [V])

### T1.1 group-0 H2D table at CA `0x10CCFC` (12-byte rows `{u32 id, u32 fn|Thumb, u32 aux}`)

| id | handler CA | role |
| ---: | ---: | --- |
| 0x01 | 0x43D58 | config-event carrier (keyed, T2) |
| 0x02 | 0xD6068 | alg-cfg carrier (keyed, T3) |
| 0x0A | 0x5FF64 | BA relay |
| 0x0B | 0x5E2F4 | A-MPDU TX start/end |
| 0x1C | 0x5DFA0 | TX BA notify -> internal MAC-core msg 0x0B |
| 0x0F | 0x62EC0 | sibling |
| 0x11 | 0x62E1C | scan-slot bind sibling (uses 0x95188) |

(The table has holes; full enumeration in `evidence/fw-dispatch-tables.txt`.)

### T1.2 config-event key tables (8-byte rows `{u16 key, u16 x, u32 fn}`)

* main: CA `0x10C23C`, 217 rows, sentinel-free; secondary: CA `0x103BF8`, 88 rows.
* dispatch: handler CA `0x43D58` scans main then secondary for the u16 at `payload+8`;
  calls `fn(module, payload[?], payload+0x18)` after a 2-byte sanity gate.

BA/RC-relevant keys:

| key | handler CA | role |
| ---: | ---: | --- |
| 0x00D7 | 0x8746C | send BAR (requires slot state 2) |
| 0x00F1 | 0x80E62 | dump BA bitmap - **NOP, returns 0** |
| 0x01DB | 0x8121C | A-MPDU aggregation number -> CA 0x165BD0 |
| 0x032B | 0x81914 | band `[+0x19A]` bit 6 |
| 0x032C | 0x81250 | module `[+0xDA]` bits 0..2 (BAW class `[I]`) |
| 0x035D | 0x41E5A | TWT enable -> module `[+0xDA]` bits 6/7 (sibling, shared byte) |

### T1.3 alg-cfg command table (16-byte-row-equivalent, 8-byte rows) at CA `0x106EFC`

| key | handler CA | role |
| ---: | ---: | --- |
| 0x00FE | 0xD5B40 | alg family 0x00/0xC8/0x12D branch |
| **0x0101** | **0xD5FA6** | **the `alg_cfg` engine (rate control + TPC + eq/otp/ns)** |
| 0x0102 | 0xD5F80 | alg sync-only command |
| sentinel | 0x1451 | table end |

## T2. BA/aggregation - host messages and firmware state

### T2.1 H2D messages (inherited byte-exact; firmware-read fields confirmed here)

| msg | total | firmware reads | firmware writes |
| --- | ---: | --- | --- |
| g0 0x0A subtype 1 | 44 B | `+0x02` u16 obj key, `+0x07` u8 TID, `+0x09` u8 action (0=configure), `+0x0C` u16 BAW, `+0x10` u16 timeout, `+0x12` u8 A-MSDU, `+0x14` u16 dialog, `+0x15` u8 policy; `+0x08` ignored | slot ctx: `+0x10` BAW(min), `+0x13`=2, `+0x17` A-MSDU, `+0x18` timeout, `+0x1A` max(1,BAW), `+0x15` compare; calls `0x95188`, `0x8D024`, `0xB764C`, `0xBCD54` |
| g0 0x0A subtype 2 | 44 B | `+0x02` obj key, `+0x07` TID, `+0x14` clear flag (0) | `0x5FEC0` clear: `+0x12`=0, `+0x05`=0, credit word = 0 |
| g0 0x0B start | 20 B | `+0x00`=0, `+0x01` TID, `+0x02` u16 seq, `+0x04` u16 obj key, `+0x06` flow/force flag | `0x95188`: role, credit guard, `+0x1A`=seq, `+0x10`=min(BAW), bind table/records |
| g0 0x0B end | 20 B | `+0x00`=1, `+0x01` TID, `+0x04` u16 obj key | `u16(obj+(tid+8)*0x20+6)=0`, `u8(obj+tid*0x20+0xF1)=0` |
| g0 0x1C notify | 32 B | **nothing** (header only: `hdr[1].hi`, `hdr[2]`, `hdr[3]`) | alloc 0xCC, internal MAC-core msg id 0x0B, `hdr[0]`=2, `hdr[0xD0]`=1, send 0x102760 (error -> 0x102820 free + log) |

### T2.2 The per-TID slot context at `obj + 0xEC + slot*0x20`

| off | width | field | notes |
| ---: | ---: | --- | --- |
| +0x05 | u8 | role | 1 if `module[0x18C]&0x20` else 2 [I] |
| +0x10 | u16 | BAW floor / window start | min-rule writes |
| +0x12 | u8 | count/end | firmware-owned; only the clear path writes |
| +0x13 | u8 | **state: 2 = armed** | the gate for `0x0B` start and `key 0x00D7` |
| +0x15 | u16 | dialog/compare (u16) | mismatch triggers `0x950C4(module,obj,slot,1,0x20)` |
| +0x17 | u8 | A-MSDU / mode | |
| +0x18 | u16 | BA timeout | |
| +0x1A | u16 | seq / value | last write of `0x95188` |

### T2.3 BA firmware machinery

| symbol (decoded role) | CA | notes |
| --- | ---: | --- |
| BA relay handler | 0x5FF64 | `/../wifi-scan-full/REPORT.md` §3 (fully decoded) |
| A-MPDU start/end handler | 0x5E2F4 | new here (§BA-AGG 4.2) |
| TX BA notify handler | 0x5DFA0 | new here (§BA-AGG 4.3) |
| per-slot bind programmer | 0x95188 | role/value/bind-table writes, min rule |
| credit guard | 0x5FE40 | `>9000` + value `>8` -> `chip+0x1A90` +/-1 [I] |
| clear helper | 0x5FEC0 | slot clear |
| object lookup | 0xD6A1E -> 0x94728 | `(0,key)` -> pool object |
| object pool descriptor | CA 0x170E28 | `+0x6E8` count, `+0x6EC` stride, `+0x6FC` base |
| object pool body | CA 0x126D18 | 146 x 0x388 (`../wifi-scan-full` §4) |
| slot bind table | CA 0x1064260 | index `(obj*0x28+slot+8)*2`, bit 11 valid |
| slot bind records | CA 0x1067BE0 | stride 0x28; `[0]=v-1`, `[1]=max` |
| aggregation number global | CA 0x165BD0 | u16; `key 0x01DB` |
| config-key dispatcher | CA 0x43D58 | T1.2 |

### T2.4 D2H BA events (host side, inherited `wifi-ba-agg` T7)

| id | payload | host action |
| ---: | --- | --- |
| 2 | `[0..1]` uid, `[2]` TID, `[3]` peer index, `[4]` protocol | TX BA setup -> ADDBA request |
| 3 | same | DELBA per active TX TID |
| 0x0F | `[12..13]` uid, `[19]` tid, `[20]` initiator, `[21]` reason | DELBA to peer |
| 0x1D | chip bytes, uid, TID, action 0/1/2, embedded action frame at +20 for action 1 | unified action state machine |

## T3. Rate control - firmware side (new [V])

| symbol (decoded role) | CA | notes |
| --- | ---: | --- |
| g0 id2 keyed carrier | 0xD6068 | keys 0xFE/0x101/0x102 -> handlers |
| alg engine key 0x0101 | 0xD5FA6 | zeroes `dev_ret`; 34-range dispatch; response via 0x85914 iff `need_w4` |
| alg range table | CA 0x106D4C (+0x18) | 34 x 12 B `{u16 lo,u16 hi,u16 meta,...,u32 fn@+0x20}` |
| RC range handler [400,428) | 0x6B990 | 22-row subhandler table CA 0x10D1BC |
| cfg 401 handler | 0x6F864 | mode in ar_ctx+0x02; fixed-mode per-rank programming at +0x94 |
| cfg 409 handler | 0x6C4AC | 26-descriptor table CA 0x1048F8 |
| cfg 410 handler | 0x6BD3C | per-rank rate index from rate table bits 7..10 |
| cfg 421 handler | 0x6BB9C | per-station TX/RX rate report |
| MAC -> station index | 0x1028F4 | 0xFFF = absent |
| RX rate record | 0xE53C4 | auto mode: `0xE1494(sta,class)`; fixed mode: rate table |
| TX rate record | 0x9D4A0 | rate_state + 0x47C (+0x4FC for class 6) |
| rate record getter | 0xE1494 | `rate_state + (class+4)*0x10` |
| rate-state array base | CA 0x18B34C | 0x40 x 0x514 (0xE1030; `idx<0x40`) |
| rate-state element stride | 0x514 | |
| per-station TX rate descriptor | +0x47C..+0x481 | second copy +0x4FC |
| per-station RX rate records | +0x40 + 0x10*k | k = 0..3 |
| ar context array | CA 0x18B184 | 2 x 0xE4 (band 0/1) |
| rate table | CA 0x16F9B0 | blocks 0x28/0x50/0x78/0xA0/0xC8/0xF0/0x118/0x140; entries 0x14 |
| rate word layout | +6/+0xA/+0xE/+0x12 | rank 0..3; rate idx bits 7..10; `&0x7FF` |
| ar descriptor table | CA 0x1048F8 | 26 rows `{u8 knob,u8 width,u16 off,u32 name_ptr}` |
| rx fallback record table | CA 0x151CC0 | used when the per-user state is absent |
| response builder | 0x85914 | g1 id3 syn 0x0101 |

## T4. Readback map (firmware RAM, `bar0read3 <phys>`)

| observable | CA | phys | width |
| --- | ---: | ---: | ---: |
| ar ctx band0 | 0x18B184 | 0x40843184 | 0xE4 |
| ar ctx band1 | 0x18B268 | 0x40843268 | 0xE4 |
| rate table | 0x16F9B0 | 0x408279B0 | runtime |
| per-station rate array | 0x18B34C | 0x4084334C | 0x40 x 0x514 |
| rx fallback records | 0x151CC0 | 0x40809CC0 | runtime |
| object-pool descriptor | 0x170E28 | 0x40828E28 | 0x700+ |
| BA slot bind table | 0x1064260 | 0x4171C260 | runtime |
| BA slot bind records | 0x1067BE0 | 0x4171FBE0 | runtime |
| A-MPDU aggregation number | 0x165BD0 | 0x4081DBD0 | u16 |

Integrity check for the whole map: `python3 tools/fw_tables.py --readback`.

## T5. Host fire surfaces already available (no new build)

| rung | artifact | readback route |
| --- | --- | --- |
| BA B2 no-peer | `firepack/ba-tx` (`ba_enable=1`) | `tools/fw_tables.py --readback` pool sanity + `cfg80211_status ba:` |
| BA B3 real session | `firepack/ba-tx` | slot ctx readback (T2.2) + D2H 2/3/0x0F/0x1D |
| RC R6 mode | `firepack/rc2` | `rc_status`/`rc_log`, ar ctx `+0x02` |
| RC R6b rate report | `firepack/rc2` | `echo <mac> > rc_ration_get` -> 30-byte `g1 id3` body |
| RC ar knobs | `firepack/rc2` | `rc_ar_set`/`rc_ar_get` + ar ctx knob offsets (T3/§RATE-4.1) |
