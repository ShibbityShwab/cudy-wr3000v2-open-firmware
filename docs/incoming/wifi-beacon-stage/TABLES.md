# TABLES - wifi-beacon-stage pins, the staging gate set, the bind, host phys, the PD18 patch

All **[V]** rows are re-derived from the pinned image by
[`tools/wifi_beacon_stage_re.py`](tools/wifi_beacon_stage_re.py) (`--selftest`
**90/90 PASS**, [evidence/selftest.txt](evidence/selftest.txt)).
**CA = file offset + 0x40000**. Host windows: FW-RAM phys = `0x40000000 + CA +
0x6B8000` (viewport 5); SMAC DTCM phys = `0x401C0000 + (CA - 0x400000)`
(viewport 1).

## T1 - pins

| item | value |
| --- | --- |
| vendor image | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, 928,920 B, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| PD18 | `/home/shibbityshwab/beaconstage/FIRMWARE.PD18.bin`, 928,920 B, sha256 `ef42c9ed08961522abf65941b09bec3d69aa5ca65646598bf7a961e585441a1d` |
| disassembler | capstone 5.0.7 (Thumb) via `.provision-venv/bin/python` |
| KAT | `--selftest` 90/90 PASS |

## T2 - the staging gate set (key 0x0065 -> worker CA 0x46394)

| gate | CA | test | fail action |
| ---: | ---: | --- | --- |
| G0 | `0x463AE` | `0x961AE(u8[mctx])` != 0 (the module/VAP ctx) | log `0x517`, return 100 |
| G1 | `0x463D4` | `u32[ctx+0x4B8]` != 0 (the band object) | log `0x51E`, return 100 |
| **G2** | **`0x46450`** | **`u32[ctx+0x4B0]` != 0 (the per-link)** | **log `0xFA`, SKIP the whole block** |
| G3 | `0x464F2` | `u8[perlink+0x6C6] != 1` | SKIP the whole block (state exists) |
| G4 | `0x4650A` | `0xBF128(0x118)` != 0 (the beacon record) | log `0x106`, SKIP |
| G5 | `0x46530` | `0xBF128(0x5C)` != 0 (the descriptor) | log `0x10F`, SKIP |
| (frame) | `0x465AE` | `u32[fp+0x4AC]` != 0 (the start helper) | skips the FRAME only; `0x465CA -> 0x46708` rejoins the staging |

## T3 - the staging block's stores (all inside the G2-gated block)

| CA | store |
| ---: | --- |
| `0x46588` | `perlink+0x6C4 = 16` (u16) |
| `0x46590` | `perlink+0x6C0 = the 92-B descriptor` |
| `0x46596` | `perlink+0x6B8 = the 280-B beacon record` |
| `0x4659A` | `perlink+0x6C6 = 1` |
| `0x46708` | `add.w r0,sb,#0x20` (the record's descriptor part) |
| `0x4670C` | `bl 0xEE394` (CPU -> device address) |
| `0x46710` | `r5 = u32[perlink+0x6BC]` (the boot slot = `&entry+0x48`) |
| **`0x46714`** | **`*r5 = r0` -> `entry+0x48 = translate(record+0x20)`** |

The record's content (the SMAC's fetch chain `entry+0x48 -> record+0x20 ->
record+0xB4/0xB8`) is filled by the 0x0065's template call, CA `0xB5290`, at
`0x466CE`:

| CA | store |
| ---: | --- |
| `0xB52CA`/`0xB52CC` | `record+8 = u32[src+0xC]` |
| `0xB52CE`..`0xB52D4` | `record+0xB4 = translate(u32[src+8])` (the beacon frame's device address) |
| `0xB52D8`/`0xB52DA` | `record+0xB8 = u16[src+0x1C]` (the beacon frame length) |

## T4 - writers/clearers of the gate words (whole-image census)

| word | writers | note |
| --- | --- | --- |
| `ctx+0x4B0` | `0x44BBC` = `u32[bandobj+0x1A00]` (the 0x0064 bind); `0x4490E` = 0 (the `0x900` error path); `0x48840` = NULL (the boot module-table bind, a different object class); `0x59F50`; `0x5CFF0` | the 0x0065 is a **reader** only |
| `ctx+0x4B8` | `0x44BC2` (the 0x0064 bind) | written with `+0x4B0` in the same call |
| `entry+0x48` | `0x46714` (the 0x0065 staging) | cleared only by the VAP stop `0x8702A` |
| `entry+0x116` | `0xA3BA8` (the beacon build) | `u16[state+0x34] >> 10`, range 0..63 |

## T5 - the 0x0064 bind (the only writer that can open G2)

| CA | operation |
| ---: | --- |
| `0x44B6C` | `r1 = u8[body+0x12]` (the band field) |
| `0x44B6E` | `r0 = u8[ctx+2]` (0 on the live path) |
| `0x44B70` | `bl 0xA4FC8` -> `0x15CA08 + 0x1B68*band` (band 1 -> `0x15E570`) |
| `0x44B76` | `r1 = bandobj + 0x1A00` |
| `0x44B7C` | require `u32[bandobj+0x1A00] != 0`, else log `0x2CC`, return `0x8B2D` |
| `0x44BBC` | `ctx+0x4B0 = u32[bandobj+0x1A00]` |
| `0x44BC2` | `ctx+0x4B8 = bandobj` |
| `0x44BC6` | `ctx+0x4B4 = the 0xB1D90 helper` |

## T6 - host phys (read/write pins)

| object | CA | host phys |
| --- | ---: | ---: |
| the module ctx (slot 0, live) | `0x119758` | `0x407D1758` |
| **ctx+0x4B0 (G2 the gate)** | `0x119C08` | **`0x407D1C08`** |
| **ctx+0x4B8 (the band object)** | `0x119C10` | **`0x407D1C10`** |
| band-0 object | `0x15CA08` | - |
| band-1 object | `0x15E570` | - |
| band-0 publish word | `0x15E408` | `0x40816408` |
| **band-1 publish word** | `0x15FF70` | **`0x40817F70`** |
| band-1 per-link | `0x175A18` | - |
| **band-1 per-link `+0x6C4` dword** | `0x1760DC` | **`0x4082E0DC`** (staged = `0x00010010`) |
| band-1 per-link `+0x6BC` (the slot ptr) | `0x1760D4` | `0x4082E0D4` (live = `0x4165E0`) |
| **entry1 base** | `0x416598` | **`0x401D6598`** |
| **entry1 `+0x48` (the staging)** | `0x4165E0` | **`0x401D65E0`** |
| **entry1 `+0x116` (the stamp)** | `0x4166AE` | **`0x401D66AE`** |
| entry0 `+0x48` / `+0x116` | `0x4164C8` / `0x416596` | `0x401D64C8` / `0x401D6596` |
| PD18 arm cell | `0x1082A8` | **`0x407C02A8`** |

## T7 - the PD18 patch

| segment | CA | file | bytes | content |
| --- | ---: | ---: | --- | --- |
| S1 (hook) | `0x46450` | `0x6450` | 4 | `c1f016ff` = `bl #0x108280` (was `d8f8b064` = `ldr.w r6,[r8,#0x4b0]`) |
| S2 (cave) | `0x108280` | `0xC8280` | 44 | the 13-instruction cave + pad + literal `0x001082A8` + arm cell `0x00000000` |

Cave instructions [V, KAT D7]:

```
108280 ldr.w r6,[r8,#0x4b0]     ; the vendor load
108284 cbnz  r6,0x1082A0        ; present -> identical
108286 ldr   r0,[pc,#0x1c]      ; arm-cell pointer
108288 ldrb  r0,[r0]
10828A cmp   r0,#0x5a
10828C bne   0x1082A0           ; unarmed -> identical
10828E ldr.w r2,[r8,#0x4b8]     ; the band object
108292 cbz   r2,0x1082A0
108294 movw  r3,#0x1a00
108298 ldr   r6,[r2,r3]         ; u32[bandobj+0x1A00]
10829A cbz   r6,0x1082A0
10829C str.w r6,[r8,#0x4b0]     ; complete the bind
1082A0 bx    lr                ; -> 0x46454 (cmp r6,#0)
```

Placement: inside the PD4 zero static-data gap `[0x108197,0x108413)`; no
literal, branch or ADR reference points into it [KAT D11]; it does not overlap
the PD4 stub cave (`0x108240..0x10827D`), PD11 (`0x1082C0..0x108391`) or PD17
(`0x1083A0..0x1083E7`), so PD11/PD17/PD18 can be layered.

## T8 - the 2026-11-29 20:00 probe this lane explains [V\*]

From `build/evidence-bench-gates/2026-11-29-5g-tbtt-probe.txt` (host-local,
gitignored; quoted, not re-assumed): fw PD13R(=PD4) + the R5 5G line,
golden:1/mask 0, ch40 AP started.

| read | phys | value | meaning |
| --- | ---: | --- | --- |
| P4 band-1 index byte | `0x4082DA19` | `0x01` | correct |
| **P5 band-1 per-link `+0x6C4` dword** | `0x4082E0DC` | **`0x00`** | **no beacon record -> the block was skipped before the record** |
| P6 entry1 `+0x48` | `0x401D65E0` | `0x00000000` | the beacon descriptor is not staged |
| P7 entry1 `+0x116` | `0x401D66AE` | `0x01` | the build ran (not 0x64; see REPORT §3) |
| band-0 index / `+0x6C4` / `+0x48` / `+0x114` | `0x4082CBF0` / `0x4082D2B4` / `0x401D64C8` / `0x401D6594` | `0` / `0` / `0` / `0x100` | no 2.4 AP that boot; the boot pair 0x0100 proves the entry0 window |
| TRX triplet | `0x404C6150` | `0x33` | open (not the gate) |
| `0x404C4220` / `0x404B9220` / `0x404B9208` | | `0x1039` / `0x0b` / `0` | the MAC arm / resume gate (not the gate) |
