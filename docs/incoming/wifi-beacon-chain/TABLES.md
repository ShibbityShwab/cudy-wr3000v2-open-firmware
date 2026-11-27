# TABLES - wifi-beacon-chain (PD16): pins, the worker flow, the chain-A encoder, the mode field, the fire reads

All addresses are CPU addresses (CA); **CA = file offset + 0x40000**. Every
`[V]` row is re-derived from the pinned image by
[tools/kat_pd16_both.py](tools/kat_pd16_both.py) (88/88 PASS,
[evidence/kat.txt](evidence/kat.txt)).

## T1 - pins

| item | value |
| --- | --- |
| pinned vendor image | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base artifact | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| **PD16 artifact (fire this)** | `/home/shibbityshwab/beaconchain/artifacts/FIRMWARE.PD16.bin` 928,920 B sha256 **`41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2`** |
| PD16 manifest | `/home/shibbityshwab/beaconchain/artifacts/manifest-PD16.json` (`hi5622-fw-patch-manifest/1`, `verified: true`) |
| recipe | [PD16-BOTH.recipe.json](PD16-BOTH.recipe.json) (3 segments) |
| builder | `opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py` |
| module (unchanged by this lane) | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko` 418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`, 79 params - fire with `vap_add_body6=0 vap_wait_valid=0` |
| rollback firmware | PD4 `cfe24bfb...` (`fw_path=hi_wifi/FIRMWARE.PD4.bin`) |
| slot zero (RAM) | host BAR0 write u32 `0` to phys `0x407D0AEC` (W-PD12C), after the golden gate, verify 0 |

## T2 - the set_mac worker CA 0x840B4 (base reachable flow) [V]

| CA | base instruction | meaning |
| ---: | --- | --- |
| `0x840B4` | `push {r4,r5,r6,lr}` | r5 = mctx, r6 = helper = `u32[mctx+0x4AC]`, r4 = body |
| `0x840C0` | `cbz r2, #0x840DE` | no body -> skip the identity copy |
| `0x840C2-0x840DC` | 6 x `ldrb/strb` via `u32[mctx+0x190]` | **VAP identity = body[0..5]** (both branches) |
| `0x840DE` | `ldrb.w r3, [r5, #0x3e9]` | the mode byte |
| `0x840E2` | `cmp r3, #2` | mode test |
| `0x840E4` | `bne #0x8416A` | !=2 -> chain-A branch (PD16 nops this) |
| `0x840E6-0x84168` | record build + `bl #0xF4744` | the 22-B record -> admission table |
| `0x84116/0x8414A` | `ldr [r5,#0x4b0]` / `cbnz` | per-link gate (0 -> log `0x25E`, return) |
| `0x8415C` | `ldrb r3, [r0, #1]` | role = `u8[per-link+1]` (PD16: `movs r3,#1`) |
| `0x84168` | `b #0x84156` | return (PD16: `b #0x8416A`, the fall-through) |
| `0x8416A-0x8416E` | `mov r1,r4; mov r0,r6; bl #0xBD038` | chain-A encoder (`r1` = VAP object after the record) |
| `0x84172-0x8417C` | `ldrb [r5,#4]; cmp #2; ... bl #0xBC830` | second chain-A writer for type 2 (AP) |
| `0x84180-0x84192` | type==1 path | `u8[mctx+0x52E]==0` -> `bl #0xBC830` |

## T3 - the chain-A encoder CA 0xBD038 / 0xBC830 [V]

| item | `0xBD038` | `0xBC830` |
| --- | --- | --- |
| args | r0 = helper `[mctx+0x4AC]`, r1 = 6-B MAC buffer | same |
| gates | helper != 0; `u8[helper+3] != 5`; `u8[helper+2] <= 0xF`; `0xF4F48(u8[helper], u8[helper+1]) != 0` | same |
| chain base | `u32[bandobj+0x2A0]` | same |
| index | `idx = u8[helper+2]`; slot = `chain + idx*0x80` | same |
| stores | `+0xEC = rev16(u16(mac[0..1]))`; `+0xF0 = rev16(u16(mac[2..3]))<<16 \| mac[4]<<8 \| mac[5]` | the same two values at `+0xF4` / `+0xF8` |
| bench MAC `02:00:68:69:35:01` | `+0xEC = 0x00000200`, `+0xF0 = 0x68693501` | `+0xF4 = 0x00000200`, `+0xF8 = 0x68693501` |
| device phys (band0) | CA `0x400420EC`, `0x400420F0` -> host `0x403FA0EC`, `0x403FA0F0` | CA `0x400420F4/F8` -> host `0x403FA0F4/F8` |
| device phys (band1) | CA `0x400620EC/F0` -> host `0x4041A0EC/F0` | CA `0x400620F4/F8` -> host `0x4041A0F4/F8` |

Call-site census (KAT-asserted): `0xBD038` <- `0x044988`, `0x04516A`,
`0x05E1C6`, `0x05E244`, `0x06483C`, `0x08416E` (set_mac); `0xBC830` <-
`0x05E2CA`, `0x062F5A`, `0x08417C`, `0x084192`, `0x093A6E`; `0xBD114` <-
`0x046414` (0x0065 worker), `0x05E2D8`, `0x0622F2`, `0x06232A`, `0x062F50`;
`0xF4744` <- `0x084164` (set_mac record branch), `0x0989F4`.

## T4 - the VAP-start helper CA 0xBD114 is NOT a chain-A writer [V]

| CA | instruction | meaning |
| ---: | --- | --- |
| `0xBD114` | `push {r3,lr}` | args r0 = ctx, r1 = VAP object |
| `0xBD116` | `mov r2, r1` | source = the VAP object (MAC bytes 0..5) |
| `0xBD11C-0xBD124` | `movs r3,#6; addw r0,r0,#0x494; mov r1,r3; bl #0xC1E44` | `memcpy(mctx+0x494, VAP, 6)` - the SMAC VAP record, **not** the chain-A |
| body | - | no `bl 0xBD038` / `bl 0xBC830` (KAT) |

Called from CA `0x46414` by the key-0x0065 worker CA `0x46394`. So posting
0x0065 cannot write the chain-A words.

## T5 - the beacon identity consumer CA 0xA3A9C [V]

| CA | instruction | effect |
| ---: | --- | --- |
| `0xA3A9C` | `ldr.w r3, [r5, #0x190]` | the VAP object = the identity source |
| `0xA3AA0-0xA3AB6` | 6 x `ldrb/strb` | VAP MAC -> beacon header `+4..+9` (DA/BSSID/SA field) |

The identity is written by **both** set_mac branches (`0x840C2`) and by CA
`0xBD114` (to `mctx+0x494`), so the chain-A registers are not the beacon
identity. The beacon cadence chain reads only `[bandobj+0x2A0]+0xE4/+0xE8`
(common-timer ISR CA `0xAEB80`, `../wifi-beacon-driver-id/REPORT.md` sec 3.2).

## T6 - the mode field `u8[mctx+0x3E9]` [V]

| item | value |
| --- | --- |
| writers | exactly one: CA `0x44C6C` `strb.w r3,[r4,#0x3e9]` from create-body byte `[r7+6]` (CA `0x44C68`) |
| readers | 23 `ldrb.w` sites (census in [evidence/field-3e9-census.txt](evidence/field-3e9-census.txt)): `0x04481A`, `0x044C7C`, `0x044DCC`, `0x04523C`, `0x045D4A`, `0x045FE6`, `0x05FD0C`, `0x06057E`, `0x063D18`, `0x064756`, `0x0648E4`, `0x0840DE`, `0x0915B6`, `0x0961A2`, `0x096460`, `0x097828`, `0x0979F6`, `0x09874C`, `0x0A4274`, `0x0A5B72`, `0x0A5DF4`, `0x0B71BA`, `0x0C9EA6` |
| create mode select | CA `0x44C7C-0x44C84`: `if gate == 2: mode = 5; else: mode = body[0]` (then the `{1,2,5}` check at `0x44C8C`) |
| AP-path readers | CA `0x5FD0C` (in CA `0x5FC80`) and CA `0x6057E` (in CA `0x601FC`). `0x5FD0C` is reached by the plan's own `vap_state_syn=1` step: key 0x0073 -> worker CA `0x84920` (`type==2 && state==1`, CA `0x84A04-0x84A0C`) -> CA `0x61E14` -> CA `0x5FC80` -> `0x5FD0C`: gate==2 runs the per-link block CA `0x7D718`/`0xB2168`/`0xF5C54`/`0x92D28`/`0x948FE`; gate==0 skips it (CA `0x5FD50`). CA `0x5FC80` also calls CA `0x5E118` (chain-A from `perlink+0xF4..F9`) before the test, gated by `u8[ctx+0x534]` |
| PD16 | does not write the field: the create body byte 6 stays 0 -> every reader keeps the body6=0 behaviour |

## T7 - PD16 windows (recipe [PD16-BOTH.recipe.json](PD16-BOTH.recipe.json))

| # | file | CA | source sha16 | patched (OUR bytes) | decode |
| ---: | ---: | ---: | --- | --- | --- |
| 1 | `0x440E4` | `0x840E4` | `26a5745249a6d0c7` | `00bf` | `nop` |
| 2 | `0x4415C` | `0x8415C` | `6f67d899399ed4fc` | `0123` | `movs r3, #1` |
| 3 | `0x44168` | `0x84168` | `5e979987889bc2a4` | `ffe7` | `b #0x8416a` |

Changed bytes vs PD4: **5** (`0x440E4 41->00`, `0x440E5 D1->BF`, `0x4415C
43->01`, `0x4415D 78->23`, `0x44168 F5->FF`); length 928,920; entry words
(file `0x00..0x07`) and reserved exception-record area (file `0x08..0x4F`) ==
the pinned vendor image.

## T8 - the fire readbacks (host phys; RAM phys = `0x40000000 + CA + 0x6B8000`; device IO phys = `CA + 0x3B8000`) [V geometry]

| # | object | host phys | width | expected (PD16) |
| ---: | --- | ---: | ---: | --- |
| R1 | band0 chain-A `+0xEC` | `0x403FA0EC` | u32 | `0x00000200` |
| R2 | band0 chain-A `+0xF0` (the key word) | `0x403FA0F0` | u32 | **`0x68693501`** |
| R3 | band0 chain-A `+0xF4` (`0xBC830`) | `0x403FA0F4` | u32 | `0x00000200` (secondary; has read 0 before) |
| R4 | band1 chain-A `+0xEC` / `+0xF0` | `0x4041A0EC` / `0x4041A0F0` | u32 | as the firmware writes them |
| R5 | admission table row 0 | `0x4023F260` / `+4` / `+8` | u32 x3 | row with MAC `00 02 01 35 69 68` |
| R6 | admission allocator bitmap | `0x40865A40` | u32 | bit set for the row slot |
| R7 | role byte (H14, optional) | `0x4082CBF1` | u8 | 1 (PD16 patches the role; the read is a cross-check) |
| R8 | mode byte `u8[mctx+0x3E9]` | `0x407D1B41` (historical mctx CA `0x00119758`) | u8 | **0** (the create body byte 6 = 0) |
| R9 | published per-link pointer | `0x40816408` | u32 | `0x00174BF0` (unchanged) |
| R10 | beacon (host scan) | - | - | `cudy-ap-test-he`, BSSID `02:00:68:69:35:01` |

The driver's `vap_set_mac post:` dmesg (D1 module) prints `gate3e9`, `fw_mac`,
`ctx494`, `smac band0 idx0=<+0xEC>/<+0xF4>` and band1, and the admission probes
print the row/bitmap after the set_mac and after the AP start - so R1/R5/R6/R8
come from dmesg; **R2 needs `bar0read4 0x403FA0F0`** (the module probe does not
read `+0xF0`).
