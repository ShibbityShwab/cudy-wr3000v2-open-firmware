# TABLES - wifi-5g-emission: the pinned addresses, gates and probe map

Conventions: **CA = file offset + 0x40000** of the pinned `FIRMWARE.bin`
(928,920 B, sha256 `7fc87e20…311b`). Every row marked [V] is asserted by
`tools/fw_5g_emission_re.py --selftest`. Firmware RAM host phys =
`0x40000000 + CA + 0x6B8000`; SMAC DTCM host phys =
`0x401C0000 + (CA - 0x400000)`; device IO host phys = `CA + 0x3B8000`.

## T1. The event-0x1F chain (the missing beacon pass) [V]

| CA | what |
| ---: | --- |
| `0x10CCB4` | dispatch entry = `{u32 key 0x1F, u32 handler 0x0004C083, u32 next 0}` |
| `0x4ADF8` | publisher: `msg[6]=0x1F`; `msg[0xc] = 3 if (state[8]&1) else 2`; `msg[0xd]=state[2]`, `msg[0xe]=state[3]`, `msg[0xf]=state[8]` |
| `0x4B148` | wheel expiry action; `0x4B188 bl 0x4ADF8` (odd tick -> sub-3) |
| `0x4C774` | drive-block publisher call (tick selector 0 -> sub-2) |
| `0x4C082` | the event-0x1F handler |
| `0x4C246` | **the sub-3 block** (entered only from `0x4C236`) |
| `0x4C344` | the sub-2 branch (MAC start / per-VAP updates) |
| `0x4C6DC` | the per-band common-timer callback |
| `0x4C77E` | callback EXIT #1: `cbz r0,0x4C7AA` after the resolver CA `0x4AE7C` |
| `0x4C784` | callback EXIT #2: `beq 0x4C7AA` when `u8[state+0xB] == 1` |
| `0x4C786/0x4C78C` | past both exits: `u8[state+0xD]++` (the insert counter) |
| `0x4C79C` | `b.w CA 0x4B120` -> `0x41594` (wheel insert) -> `0x405C8` (arm) |
| `0x4BEC4` | the only wheel-arming input (link-timing config, `state[0xB]`); callers `0x5A458`/`0x5B358` only |
| `0x48E84` | boot band init stores `state[0xB] = 1` (the EXIT #2 value) |
| `0x49128` | boot literal `0x4B149` (the wheel expiry action pointer) |
| `0x49130` | boot literal `0x4C6DD` (the callback pointer) |

## T2. The sub-3 gate list, in execution order [V]

| # | gate | CA | evidence |
| ---: | --- | ---: | --- |
| 1 | `u8[state+1] != 0` | `0x4C0B4`/`0x4C0B8` | `ldrb r3,[r5,#1]` / `beq.w 0x4C36C` |
| 2 | VAP ctx `0x961AE(u8[state+4]) != 0` | `0x4C0BE` | `bl 0x961AE` |
| 3 | `msg[0xc] == 3` | `0x4C0EA`/`0x4C0EE` | `cmp r3,#3` / `bne.w 0x4C344` |
| 4 | start helper CA `0x4C01C` and `0x581C8(0)` | `0x4C0F2`/`0x4C102` | `bl 0x4C01C` / `bl 0x581C8` |
| 5 | `tst.w state[0], #0xE0` then `0x4A4E4(bandobj)==1` | `0x4C142`/`0x4C15C` | `tst.w` / `bl 0x4A4E4` |
| 6 | band VAP table byte `u8[0x173800+0x7E0*band+0x4B8] <= 1` | `0x4C22A`/`0x4C230` | `ldrb.w r3,[r3,#0x4B8]` / `bhi 0x4C208` |
| 7 | **`u8[vapctx+0xE] == 1`** | `0x4C232`/`0x4C236` | `ldrb r3,[r7,#0xE]` / `beq 0x4C246` |

## T3. The sub-3's missing actions [V]

| CA | action |
| ---: | --- |
| `0x4C246/0x4C24A` | `state[1] = 3` |
| `0x4C2B0/0x4C2B4` | `slot = u32[u32[vapctx+0x4B0] + 0x2B8]` |
| `0x4C2B8..0x4C2BE` | `[slot+0x14] \|= 0x20` (arm the per-slot beacon) |
| `0x4C2C4..0x4C2D2` | `[slot+0x8C4]` low16 = `u16[state+0x34]` (the TBTT stage) |
| `0x4C2F6` | `u8[ctx+0x5C0] = 2` (build-state busy) |
| `0x4C308` | **build** the beacon frame: CA `0xA3A00` |
| `0x4C32E` | **submit** the beacon state: CA `0xA6F14` |
| `0x4C332/0x4C334` | `u8[ctx+0x5C0] = 1`, `u32[ctx+0x5C4] = 0` (ready) |
| `0x4C276/0x4C27A` | band MAC/TX disable CA `0xBE294(u32[vapctx+0x4B0])` |
| `0x4C27E/0x4C282` | `u32[state+0x60]++` (the sub-3 tick counter) |

## T4. The SMAC-side consumer (the command / doorbell) [V]

| CA | what |
| ---: | --- |
| `0xA6F14` | the beacon-state submit; `0xA6F5C bl 0x7D718` |
| `0x7D718` | `b.w 0xF5E74` (the SMAC beacon-update thunk) |
| `0xF5E74` | the command body: band = `u8[perlink+1]` (`0xF5EA4`), interval = 100 TU (`0xF5EAC`), flags `0x201` (`0xF5EB0`), class 4 (`0xF5EC2`), post at `0xF5EC6` |
| `0xBF3BC` | the mailbox post (channel index `u8[desc+9]=2`, class `u8[desc+0xA]=4`, ack wait at `perlink+0xC04+4*mch`) |
| `0x46824` | the 32-byte envelope builder `{type=1, len=4, payload}` (`0xBF46E`) |
| `0xBBd54` | the doorbell (`0xBF480`); literals: ring `0x40036900`, ack `0x40036004`, enable `0x40036010`, mask `0x4003601C`, window `0x40036024` |
| `0x416480 + 0x118*band + 0x48` | the beacon descriptor device pointer fetched by the SMAC hard-MAC (no CPU0 reader; no literal `0x01416480` in the image) |

## T5. The +0x116 interval stamp [V]

| CA | what |
| ---: | --- |
| `0xA3A00` | the beacon builder (its only callers: `0x4C308` sub-3, `0x63FC2`, `0x64046`, `0x96FC0`, `0xA6FF2`) |
| `0xA3A90/0xA3A94` | the variant gate: `u8[state+0x28] == 1` |
| `0xA3ABC/0xA3AC2` | the publish gate `u32[bandobj+0x1A00] != 0` |
| `0xA3ABE/0xA3AC0` | `r3 = u16[state+0x34] >> 10` |
| `0xA3B8C/0xA3B90` | `idx = u8[perlink+1]`, require `idx <= 1` |
| `0xA3B9E/0xA3BA4` | `r2 = 0x416480 + 0x118*idx` (entry base literal `0x416480` at CA `0xA3C44`) |
| **`0xA3BA8`** | **`strb.w r3,[r2,#0x116]`** - the interval stamp |
| live | `0x401D66AC = 0x00000100` = `+0x114=0x00`, `+0x115=0x01`, `+0x116=0x00` -> the build has not run |

The writer census: `strb.w` with disp `0x116` occurs exactly once in the image
(`0xA3BA8`); `strh` with disp `0x34` on the band state occurs at `0x4C5DC`
(the 0x0242 subcmd-0 delta) only.

## T6. The 0x0069 path (channel timing + the early SMAC command) [V]

| CA | what |
| ---: | --- |
| `0x839B4` | key-0x0069 worker (the Ghidra dump's `FUN_000839b4`) |
| `0x83A4E` | `bl 0x7D718` - the SMAC beacon-update command, **unconditional** (with `u32[mctx+0x4B0]`) |
| `0x83A66` | `bl 0xF4EF4` - the per-link RX-mode writer |
| `0x83AA8` | `bl 0xF4DEC` - the per-link channel-timing writer, guarded by `u8[mctx+4] != 1` |
| `0xF4DEC` | writes the perlink object's channel (`+0x2CC+0xC`), slot/CCA (`+0x2D8+0x2FC`, `+0x2DC+0x38`), channel flag (`+0x2CC+0x598`) |
| `0x5FB7C`, `0xA57F8` | the writer's other two callers (the full census: `{0x5FB7C, 0x83AA8, 0xA57F8}`) |

## T7. The probe map (host phys) [V]

| tag | read | host phys | expected |
| --- | --- | ---: | --- |
| C0f | `u32[entry1+0x48]` | `0x401D65E0` | `0x0201D1A8` (staged) |
| W0 | `u32[entry1+0x114]` | `0x401D66AC` | `0x00000100` until the sub-3 runs |
| **W1** | **`u8[entry1+0x116]`** | **`0x401D66AE`** | **nonzero after the sub-3; the key datum** |
| W2 | `u8[entry0+0x116]` | `0x401D6596` | the band-0 reference in the same boot |
| S0 | `u16[bandstate1+0x34]` | `0x40817A74` | the TBTT interval value |
| S1 | `u8[bandstate1+0xD]` | `0x40817A4D` | +1 per wheel insert |
| S2 | `u32[bandstate1+0x60]` | `0x40817AA0` | + per sub-3 tick |
| K0 | `u8[mctx+0x5C0]` | `0x407D1D18` | `1` = build ready, `2` = busy |
| K1 | `u32[mctx+0x5C4]` | `0x407D1D1C` | `0` after a completed build |
| P0 | `u32[perlink+0x2B8]` | `0x4082DCD0` | the per-slot pointer |
| P1 | `u32[perlink+0x6BC]` | `0x4082E0D4` | `0x004165E0` (the `+0x48` slot) |
| C0e | `u32[perlink+0x6C4]` | `0x4082E0DC` | `0x00010010` |
| T0 | `u8[0x173800+0x7E0+0x4B8]` | `0x4082C498` | `<= 1` (the sub-3 gate) |
| H0 | `u32[wheel head CA 0x117FD8]` | `0x407D7FD8` | `state+0x10` after the insert |

Arm-register controls (already host-set on the last fire): `0x4010C220` =
`0x404C4220` -> `0x1039`; `0x40114548` = `0x404CC548` -> `0x6101`;
`0x4011480C` = `0x404CC80C` -> `0x5`; `0x4010E150/54/58` =
`0x404C6150/54/58` -> `0x33`/`0xFF`/`0xFF`; `0x40101220` = `0x404B9220` ->
bit0; `0x40101208` = `0x404B9208` -> bits 1|4 clear.
SMAC mailbox (read-if-visible): `0x40036900` = `0x403EE900`,
`0x40036004/10/1C/24` = `0x403EE004/10/1C/24`.

## T8. Corrections to earlier lanes

1. The `+0x116 = 0x64` expectation is arithmetically impossible
   (`(u16[state+0x34] >> 10) & 0xff`); nonzero is the health datum and the
   band-0 entry is the in-boot reference (the beacon-stage lane's correction,
   re-asserted here).
2. The `0x401D66AC` read is the **dword at `entry+0x114`**; its `0x100` is the
   boot-written `state=0x00 / valid=0x01` pair, not evidence of a build.
3. `0x4011480C`'s device-IO host phys is `0x404CC80C` (the `0x4000` band
   offset applies before the `+0x3B8000` window conversion).
4. The SMAC doorbell registers are at host phys `0x403EExxx` (not
   `0x403F6xxx`); whether that window is host-visible is [U] and the probe
   pack marks it read-if-visible.
