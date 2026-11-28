# TABLES - the address entry, the set_mac hole, the call censuses, the two demoted tables

Firmware: 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`,
**CA = file offset + 0x40000**. All `[V]` rows are re-derived from the pinned image by
[tools/kat_macrx_admit.py](tools/kat_macrx_admit.py) (`--selftest` **88/88 PASS**,
[evidence/selftest.txt](evidence/selftest.txt)); the dump is
[evidence/decode.txt](evidence/decode.txt). Grades: **[V]** asserted from the pinned image,
**[V\*]** Lead/bench datum, **[I]** inference.

## T1 - pins

| item | value |
| --- | --- |
| vendor image | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` |
| length / sha256 | 928,920 B / `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| CA mapping | CA = file offset + `0x40000` |
| disassembler | capstone 5.0.7 (Thumb) via `.provision-venv/bin/python` |
| KAT | `--selftest` 88/88 PASS |
| optional firmware artifact (not fired) | `/home/shibbityshwab/macrxadmit/artifacts/FIRMWARE.PD18.bin` 928,920 B sha256 `80561b6fa933c941...` (PD4 + the 2-byte CA `0x84168` window, builder-verified) |

## T2 - the per-chain address entry (the unicast admission surface)

Layout, both encoders: `base = u32[ctx+0x2A0]`, `idx = u8[helper+2]`,
`slot = base + idx*0x80`, `helper = u32[mctx+0x4AC]`, and `ctx` is the band
context returned by the getter CA `0xF4F48(u8[helper], u8[helper+1])`
(CA `0x00174BF0` for band0, `+0xE28` = `0x00175A18` for band1) **[V]**.

| field | width | written by | value for `02:00:68:69:35:01` |
| --- | --- | --- | --- |
| slot `+0x00/+0x04` | u32 x2 | **pair A** CA `0xBD038` | `0x00000200`, `0x68693501` |
| slot `+0x08/+0x0C` | u32 x2 | **pair B** CA `0xBC830` | `0x00000200`, `0x68693501` |
| `+0x10..+0x7F` | - | not written by the encoders | - |

Encoding (`0xBD0AC`/`0xBD0B0` and `0xBC8A2`/`0xBC8A6`, both `[V]`):

* word0 = `rev16(u16(mac[0..1]))` -> `raw(rev16(0x0002)) = 0x0200` -> `00000200`;
* word1 = `rev16(u16(mac[2..3])) << 16 | mac[4] << 8 | mac[5]` -> `0x6869_35_01`.

Gate matrix (both encoders, `[V]`):

| gate | `0xBD038` | `0xBC830` |
| --- | --- | --- |
| helper non-NULL | `0xBD03E cbnz r0, 0xBD04E` (NULL -> log `0x518`, return) | **no test** (`0xBC834 ldrb r3,[r0,#3]` dereferences it) |
| `u8[helper+3] != 5` | `0xBD052 cmp r3,#5` / `0xBD054 bne` | `0xBC838 cmp` / `0xBC83A bne` |
| `u8[helper+2] <= 0xF` | `0xBD066 cmp r5,#0xF` / `0xBD068 bls` | `0xBC84C cmp r7,#0xF` / `0xBC84E bls` |
| band ctx = `0xF4F48(u8[helper],u8[helper+1])` != 0 | `0xBD086 bl 0xF4F48` / `0xBD08A cbz` | `0xBC872 bl 0xF4F48` / `0xBC876 cbnz` |

`+0xE4`/`+0xE8` (the two words **before** slot 0) are **not** part of the address
identity and are **not** written by either encoder: the band-start/timer code
writes them (`0x4B6EE`/`0x4B81C` store `-1`/the timer word around a `0x8FC` flag
`bfi`; `0x4DF0E`/`0x4DFBA` likewise) **[V]**. So "the chain-A needs +0xE4/+0xE8"
is not supported by the decode.

## T3 - the set_mac worker CA `0x840B4` (the hole) [V]

| CA | instruction | meaning |
| ---: | --- | --- |
| `0x840B4` | `push {r4,r5,r6,lr}` | r5 = mctx, r4 = body, r6 = `u32[mctx+0x4AC]` |
| `0x840BA` | `ldr.w r6,[r0,#0x4ac]` | the helper (chain/user record) |
| `0x840C2-0x840DC` | 6 x `ldrb/strb` via `u32[mctx+0x190]` | VAP identity = body[0..5] (both branches) |
| `0x840DE` | `ldrb.w r3,[r5,#0x3e9]` | the mode byte |
| `0x840E4` | `bne #0x8416A` | mode != 2 -> **chain-A branch** |
| `0x840E6-0x84164` | record build + `bl 0xF4744` | mode == 2 -> the 12-byte record |
| `0x84168` | **`b #0x84156`** | **mode == 2 RETURNS here - the chain-A branch is skipped** |
| `0x8416A` | `mov r1,r4` / `mov r0,r6` | chain-A branch: r1 = MAC buffer, r0 = helper |
| `0x8416E` | `bl #0xBD038` | **pair A** (every type) |
| `0x84172` | `ldrb r3,[r5,#4]` / `cmp #2` | type byte `u8[mctx+4]` |
| `0x8417C` | `bl #0xBC830` | **pair B for the AP type (2) - unconditional** |
| `0x84186` | `ldrb.w r3,[r5,#0x52e]` | type 1 (STA): the "peer programmed" flag |
| `0x84192` | `bl #0xBC830` | **pair B for type 1 when `u8[mctx+0x52E]==0`** |

Mode byte (`u8[mctx+0x3E9]`) has one writer (create body byte 6, CA `0x44C6C`)
and 23 readers (`../wifi-beacon-chain` T6); the bench drives it to `2` with a
host FW-RAM poke (`0x407D1B41`, the D1 line) to force the record branch **[V\***].

## T4 - call-site censuses (the "pair B has one writer" proof) [V]

| callee | sites |
| --- | --- |
| `0xBD038` (pair A) | 6: `0x44988`, **`0x4516A` (create path, from `u32[mctx+0x190]`)**, `0x5E1C6`, `0x5E244`, `0x6483C`, **`0x8416E` (set_mac)** |
| `0xBC830` (pair B) | 5: `0x5E2CA` + `0x62F5A` (runtime "set MAC" paths that also set `u8[mctx+0x52E]=1`), **`0x8417C` + `0x84192` (set_mac)**, `0x93A6E` (release, sets `+0x52E=0`) |
| `0xF4744` (12-byte record add) | 2: `0x84164` (set_mac record branch), `0x989F4` (the per-user record path) |
| `0xB524C` (per-user device pointer) | 2: `0x5F576` (normal registration), `0x62410` (the `[mctx+0x4A0]==0` failure path) |
| `0xEE394` (device-pointer translator) | many; the per-user writer uses it at `0xB5268` |

**No `0xBC830` call exists in the create worker `0x449E4..0x45300`** -> pair B is
never written at create; its **only** reachable writer is the set_mac chain
branch (plus the two runtime MAC-set paths, which our flow does not use).

## T5 - the 12-byte "admission record" is a firmware hash DB, not the RX filter [V]

| item | value |
| --- | --- |
| table | CA `0x01067260` = PKTRAM phys `0x4023F260`, 12-byte entries, `0x80` = 128 slots |
| entry `+0` | next pointer (hash bucket list) |
| entry `+4..5` | `{bits 1-2 role; bit 3 VAP marker; bits 4-15 = u16[mctx+0x522] & 0xFFF}` |
| entry `+6..11` | the 6-byte MAC (`+6..7` BE head, `+8..11` the rev16-pair tail) |
| add | CA `0xF4744` (`0xF4786 movs r3,#0xc` stride; `0xF478C strh [r3,#6]`; `0xF4790 str [r3,#8]`; slot via `0xB073A`) |
| lookup/remove | CA `0xB2B1A`: `ldr.w r4,[r2,r1,lsl #2]` bucket head; `ldrh r7,[r4,#6]` == key head; `ldr r1,[r4,#8]` == `rev(key tail)`; `ldr r4,[r4]` next |
| literal loads | exactly **2**: `0xF4772` (add) and `0xB2BAA` (lookup/remove) |
| RX-chain reference | **none** (`0xB9780`-`0xBA4A4`, `0xBBC9C`, `0x102744` never load it) |

Consequence: the record is a firmware peer/address database (the two `0xF4744`
call paths build different 22-byte records: set_mac and the per-user path at
`0x989F4`). Building it cannot open a hardware RX match, which is exactly what
the bench saw (D1/PD14/H1 records present, auth still not ACKed) **[V\*]**.

## T6 - the SMAC per-link per-user pointer table (hardware-consumed, candidate B) [V]

| item | value |
| --- | --- |
| block | CA `0x00416480` + `0x118*idx` (SMAC DTCM; the beacon/TBTT control block) |
| `entry+0x00..0x3F` | **16 per-user device pointers** |
| writer | CA `0xB524C`: `[entry + slot*4] = translate(u32[mctx+0x4A0]+0x20)`, `entry = u32[mctx+0x4B0]+0x6B0`, `slot = u8[helper+2]` |
| normal caller | CA `0x5F576` (the user-start path; sets `u32[mctx+0x4A0]` first at `0x5F54E`) |
| failure caller | CA `0x62410` (when `[mctx+0x4A0]==0`, logs and calls with a NULL object) |
| literal loads | 3: `0x46CDA`, `0x5E994` (clear), `0xA3BA2` (beacon build) |
| status | **not the primary suspect**: the per-user registration runs on our boots (the user-start path with `[mctx+0x4A0]!=0`); the probe pack reads `entry+slot` so a failure there is distinguishable (P7) |

## T7 - host-phys derivations, and the **mapping caveat** the probe must settle

| object | derivable? | phys |
| --- | --- | --- |
| FW-RAM object (`CA 0x000x_xxxx`) | yes, `0x406B8000 + CA` | band ctx `0x4082CBF0`; `ctx+0x2A0` = **`0x4082CE90`**; 2.4 GHz band object `0x40814A08` |
| PKTRAM object (`CA 0x01xx_xxxx`) | yes, `0x401D8000 + (CA-0x01000000)` | VAP `CA 0x01010F18` -> **`0x401E8F18`** (+`0x4AC` -> `0x401E93C4`); table `CA 0x01067260` -> `0x4023F260` (bench-proven) |
| device IO (`CA 0x400x_xxxx`) | yes, `0x403B8000 + (CA-0x40000000)` | candidate A block `0x40042000` -> `0x403FA000`; candidate B `0x40083000` -> `0x4043B000` |

**Resolution (bench-proven).** The encoder base for band0 is **`0x40042000`**
(host phys `0x403FA000`): the bench's own set_mac readout observed pair A
`+0xEC = 0x00000200` at host `0x403FA0EC` on a clean PD4 boot
(`build/evidence-bench-gates/2026-11-29-pd13r-probe.txt`), and `0x403FA0EC` is
`device 0x400420EC = base + idx0*0x80 + 0xEC` **[V\*]**. The second static
candidate (`0x40083000`, built into `ctx+0x2A0` by the CA `0xD20FC` init) must
therefore belong to another context; the candidate-A host addresses stand:
band0 `0x403FA000`, band1 `0x4041A000`, pair A `+0xEC/+0xF0`, pair B
`+0xF4/+0xF8`, stride `0x80`.
The probe still reads `u32 phys 0x4082CE90` (P2) and `u8[helper+1]/u8[helper+2]`
(P5) so the **slot** (`band`, `idx`) is known rather than assumed - a wrong slot
is the remaining cheap way to be fooled.

## T8 - the bench evidence this lane explains [V\*]

| datum | source | explanation |
| --- | --- | --- |
| **`smac band0 idx0=0x00000200/0x00000000`** - pair A present, **pair B = 0** | PD13R probe dmesg (`2026-11-29-pd13r-probe.txt`) | **the address entry is half-programmed on a real boot: the exact hole this lane names. Pair B's only writers are the set_mac chain branch + the runtime MAC-set paths.** |
| the client sends the auth 3x, "authentication timed out" | PD5C fire, `mem-entries.md` 19:30 | no ACK -> no address match at the hard MAC (pair B = 0) |
| rx_parse sees only subtype `0x04` (probes), delivered | PD5C fire | broadcast needs no per-address match; unicast does |
| `+0xCC0` producer / `+0xCC1` descriptor unchanged across the auth | `mem-entries.md` 07:20 | the frame never reached the firmware -> MAC-side drop |
| the 12-byte record present (`0x02000009`), auth still absent | PD5C fire | the record is a firmware DB, not the RX filter (T5) |
| the class stamp armed (PD5C) does not help | PD5C fire | the class gate is downstream of the MAC match |
| the per-link byte `0` keeps the beacon, `1` kills it | `mem-entries.md` 15:15/15:40 | the beacon build indexes `0x00416480 + 0x118*byte`; unrelated to the address match |
| an auth **did** arrive on the H1 boot and was refused `bad-channel` | `mem-entries.md` 17:00 | that boot ran the record + no late role write; the parse channel bug was then the visible failure - it is consistent with a partially-programmed chain entry being the difference, and is re-testable by P7/P10 |
