# TABLES - wifi-stage-gates: pins, the deeper gates, the record creator, the clearer census, the PD19 patch

All **[V]** rows are re-derived from the pinned image by
[`tools/wifi_stage_gates_re.py`](tools/wifi_stage_gates_re.py) (`--selftest`
**63/63 PASS**, [evidence/selftest.txt](evidence/selftest.txt)).
**CA = file offset + 0x40000**. Host phys: FW-RAM = `0x40000000 + CA + 0x6B8000`
(viewport 5); SMAC DTCM = `0x401C0000 + (CA - 0x400000)` (viewport 1).

## T1 - pins

| item | value |
| --- | --- |
| vendor image | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, 928,920 B, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| PD19 | `/home/shibbityshwab/stagegates/FIRMWARE.PD19.bin`, 928,920 B, sha256 `bde65c3fe748fac339687d09c32d9a8487b97b97ecad97cf71706ea5d4e77157` |
| disassembler | capstone 5.0.7 (Thumb) via `.provision-venv/bin/python` |
| KAT | `--selftest` 63/63 PASS |

## T2 - the deeper gates of the key-0x0065 worker (CA 0x46394)

| gate | CA | test | on fail |
| ---: | ---: | --- | --- |
| G0 | `0x463AE` | `r8 = 0x961AE(u8[mctx])` = `0xFE578(0,u8[mctx])` != 0 | log `0x517`, return 100 |
| G1 | `0x463D4` | `u32[mctx+0x4B8]` != 0 (the band object) | log `0x51E`, return 100 |
| **G2** | `0x46450` | **`u32[r8+0x4B0]` != 0** (the per-link) | log `0xFA`, SKIP the block |
| **G3** | `0x464F2` | `u8[perlink+0x6C6] != 1` (state exists) | `beq 0x46460`, SKIP the block |
| **G4** | `0x4650A` | `0xBF128(0xCE2,0x104,4,0x118)` != 0 (280-B record) | log `0x106`, SKIP |
| **G5** | `0x46530` | `0xBF128(0xCE2,0x10D,0,0x5C)` != 0 (92-B descriptor) | log `0x10F`, free the record, SKIP |
| (frame) | `0x465A6` | `u32[fp+0x4AC] != 0` (the start helper) | skips the FRAME only; `0x465CA -> 0x46708` rejoins the staging |

G2's operand correction: `0x463B2 mov r8,r0` after the G0 call, so G2 reads
**`0x961AE(u8[mctx])+0x4B0`**, not `mctx+0x4B0` (identical only when
`0xFE578(0,u8[mctx]) == mctx`, as on the fired `vap_add_index=0` line).

## T3 - the record creator (the only one [V])

| CA | store |
| ---: | --- |
| `0x46588` | `perlink+0x6C4 = 16` (u16) |
| `0x46590` | `perlink+0x6C0 = the 92-B descriptor` |
| `0x46596` | `perlink+0x6B8 = the 280-B record` |
| `0x4659A` | `perlink+0x6C6 = 1` ("state exists") |
| `0x46708` | `add.w r0,sb,#0x20` (the record's descriptor part) |
| `0x4670C` | `bl 0xEE394` (CPU -> device address) |
| `0x46710` | `r5 = u32[perlink+0x6BC]` (the boot slot = `&entry+0x48`) |
| **`0x46714`** | **`*r5 = r0` -> `entry+0x48 = translate(record+0x20)`** |

Record content (template CA `0xB5290` at `0x466CE`): `record+8 =
u32[src+0xC]`; **`record+0xB4 = translate(u32[src+8])`** (the beacon frame's
device address); **`record+0xB8 = u16[src+0x1C]`** (the frame length). Fetch
chain: `entry+0x48 -> record+0x20 -> record+0xB4/+0xB8`.

## T4 - the clearer census (whole-image `str*` scan [V])

| word | writers |
| --- | --- |
| `entry+0x48` | `0x46714` (the staging); **only clearer `0x8702A`** (VAP stop) |
| `perlink+0x6C4` | `0x46588` (=16), `0x87058` (=0); `0xE70B0`, `0x121A80` are a different object class |
| `perlink+0x6C6` | `0x4659A` (=1), `0x8705C` (=0) |
| `perlink+0x6B8`/`+0x6C0` | set `0x46590`/`0x46596`; freed + zeroed `0x87032..0x87054` |
| `entry+0x116` | **`0xA3BA8` only** (the per-band build CA `0xA3A00`: `u16[state+0xC]>>10`, range 0..63) |

The key-0x0065 tail teardown `0x5E95C` (reached from the second post when
`u32[ctx+0x4A0] != 0`, `0x4648E`) frees the ctx link and clears
`ctx+0x49C/0x4A0` - it does **not** clear the staging (KAT: no `+0x48`/`+0x6C4`/
`+0x6C6` store in `0x5E95C..0x5E9BC`). So `{+0x48, +0x6C4, +0x6C6} = 0` is
produced only by "never staged" or by the VAP stop.

## T5 - the allocator contract [V]

| call | args | continuation |
| --- | --- | --- |
| G4 (`0x4650A`) | `0xBF128(0xCE2, 0x104, group 4, 0x118)` | `mov sb,r0; cbnz r0,0x46518`; fail `0x46512` log `0x106` |
| G5 (`0x46530`) | `0xBF128(0xCE2, 0x10D, group 0, 0x5C)` | `mov r7,r0; cbnz r0,0x46552`; fail `0x46538` log `0x10F` + free(sb) |

`0xBF128`: `table = u32[0xBF240] = 0x172134` (beyond the image -> boot-built
RAM); `if u16[table+0x188*group] < size+8 -> return 0`; then a free-list walk
(chunk stride `0x40`, `u16[chunk+0x38]` = the block size). The class/groups are
**band-symmetric**.

## T6 - the host-message contract (source, `firepack/_basetrees/fireprep-r5merged`)

| key | dispatcher ctx | worker | wire fields |
| ---: | --- | ---: | --- |
| `0x0064` | `0xFE578(0,hdr[3])` | `0x449E4` | `data[1]` = parent (entry ctx), `data[4]` = module index (the bind ctx), `data[0x12]` = band |
| `0x0065` | `0xFE578(0,hdr[3])` | `0x46394` | `data[1]` = state, `data[2]` = cfg_a (band), `data[3]` = cfg_b, `data[4..7]` = the vap+0x414 word |
| `0x0067` | `0xFE578(0,hdr[3])` | `0x45F74` | VAP stop (calls `0x5E95C` + `0x971D8`, `0x4C3FC(bandobj,2)`, the release helpers) |

The create worker **memsets `0xFE578(0,data[4])+0x490` for `0x6B0` bytes**
(`0x44A80..0x44AA0`) before its bind - this wipes `+0x4B0/+0x4B8/+0x4A0/+0x49C`/
`+0x4AC`; only the conditional bind (`0x44BBC/0x44BC2`, publish word
`u32[bandobj+0x1A00] != 0`, else log `0x2CC` + return `0x8B2D`) re-installs
them. **The driver's `vapscan_vap_start()` never sets `field_b`** (the defaults
leave it 0) while `vapscan_vap_add()` sets `field_b = vap_add_index` - safe
only while `vap_add_index = 0`.

## T7 - host phys (read / write pins)

| object | CA | host phys |
| --- | ---: | ---: |
| module ctx (slot 0) | `0x119758` | `0x407D1758` |
| `ctx+0x4B0` (G2's word) | `0x119C08` | `0x407D1C08` |
| `ctx+0x4B8` (G1's word) | `0x119C10` | `0x407D1C10` |
| band-1 publish word (`bandobj+0x1A00`) | `0x15FF70` | `0x40817F70` |
| band-1 per-link `+0x6C4` dword | `0x1760DC` | `0x4082E0DC` |
| band-1 per-link `+0x6C6` | `0x1760DE` | `0x4082E0DE` |
| entry1 `+0x48` (the staging) | `0x4165E0` | `0x401D65E0` |
| entry1 `+0x116` (the build stamp) | `0x4166AE` | `0x401D66AE` |
| **PD19 arm byte** | `0x108228` | **`0x407C0228`** |
| **PD19 G4 witness** | `0x10822C` | **`0x407C022C`** |
| **PD19 G5 witness** | `0x108230` | **`0x407C0230`** |
| band-0 controls | `0x15E408` / `0x174BF0+0x6C4` / `0x4164C8` / `0x416596` | `0x40816408` / `0x4082D2B4` / `0x401D64C8` / `0x401D6596` |

## T8 - the PD19 patch

| segment | CA | file | len | content |
| --- | ---: | ---: | ---: | --- |
| S1 hook G4 | `0x4650A` | `0x650A` | 4 | `c1f045fe` = `bl #0x108198` |
| S2 hook G5 | `0x46530` | `0x6530` | 4 | `c1f056fe` = `bl #0x1081e0` |
| S3 cave1 | `0x108198` | `0xC8198` | 68 | the G4 body + literals `0x00108228`, `0x0010822C` |
| S4 cave2 | `0x1081E0` | `0xC81E0` | 68 | the G5 body + literals `0x00108228`, `0x00108230` |

Cave placement: inside the PD4 zero static-data gap `[0x108197, 0x108240)`
(the PD4 stub cave starts at `0x108240`; PD18's cave is at `0x108280`, PD11
`0x1082C0`, PD17 `0x1083A0` - all clear). The arm and witness cells
`0x108228/0x10822C/0x108230` are zero in the image and are **not** written by
the recipe.

Cave1 instructions [V, KAT-pinned]:

```
108198 bl 0xbf128            ; the vendor alloc, args live (0xCE2,0x104,4,0x118)
10819C mov sb,r0 ; 10819E cbnz r0,0x1081d0
1081A0 ldr r0,[pc,#0x30] ; 1081A4 ldrb r0,[r0] ; 1081A6 cmp r0,#0x5a ; 1081A8 bne 0x1081cc
1081AC ldr r1,[pc,#0x2c] ; 1081AE movs r0,#0x41 ; strb r0,[r1]
1081B2 movw r0,#0xce2 ; 1081B6 movs r2,#4 ; 1081B8 movw r3,#0x118
1081BC bl 0xbf128 ; 1081C0 mov sb,r0 ; 1081C2 cmp r0,#0 ; 1081C4 bne 0x1081d0
1081C6 ldr r1,[pc,#0x10] ; 1081C8 movs r0,#0x4f ; 1081CA strb r0,[r1]
1081CC b.w 0x46512            ; the vendor log-0x106/skip continuation
1081D0 b.w 0x46518            ; the vendor success continuation (r0 = pointer)
1081D4 .word 0x00108228 ; 1081D8 .word 0x0010822c
```

Cave2 is the same contract with `r7`, `(0xCE2,0x10D,0,0x5C)`, the witness
`0x108230` = `0x43`, and the continuations `0x46552` / `0x46538`.

## T9 - the live datum this lane explains [V\*]

From `build/evidence-bench-gates/2026-11-29-5g-tbtt-probe.txt` (host-local,
gitignored; quoted, not re-assumed): fw PD13R(=PD4) + the R5 5G line, golden:1/
mask 0, ch40 AP started.

| read | phys | value | meaning |
| --- | ---: | --- | --- |
| P4 band-1 index byte | `0x4082DA19` | `0x01` | correct |
| P5 band-1 `+0x6C4` dword | `0x4082E0DC` | `0x00` | no record (or a stopped one) |
| P6 entry1 `+0x48` | `0x401D65E0` | `0x00000000` | no staging (or a stopped one) |
| **P7 entry1 `+0x116`** | `0x401D66AE` | **`0x01`** | **the sub-3 build ran -> `ctx+0x4B0` was non-zero/valid -> G2 was OPEN** |
| band-0 controls | `0x401D64C8` / `0x401D6596` / `0x4082D2B4` | `0` / `0` / `0` | no 2.4 AP that boot; no same-boot allocator control |
| TRX / MAC arm | `0x404C6150` / `0x404C4220` | `0x33` / `0x1039` | open / armed (not the gate) |

**Ranked verdict.** G2: excluded (the `+0x116` witness). G3: 0 pre-start on
the R5 pack [V\*] (re-read `0x4082E0DE` before relying on it - the P14 family
read the `+0xC00` record). Remaining: **G4/G5** (the allocations) or the
**post-start VAP stop clear** (`0x87024`). The P0 pack + PD19's witnesses
settle it in one boot.
