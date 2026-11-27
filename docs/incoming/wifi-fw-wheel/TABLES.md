# TABLES - PD10 static evidence pins

All values asserted by `tools/wifi_fw_wheel_re.py --selftest` (**387/387 PASS**)
against the pinned vendor blob (928,920 B, sha256 `7fc87e20…311b`), the PD4
base image (sha256 `cfe24bfb…037b1`), the PD6_5G image (sha256
`6414c5c4…eacc1`) and the built PD10 image (sha256 `b9642722…ee07`).
**CA = file offset + 0x40000**; host RAM phys = `CA + 0x406B8000`; device phys =
`CA + 0x3B8000`.

## T1 - the PD10 segments (4 segments, 8 bytes total vs PD4)

| seg | file | CA | source bytes | source decode | patched bytes | patched decode |
| --- | ---: | ---: | --- | --- | --- | --- |
| **S1 interval** (PD6_5G) | 0x1F556 | 0x5F556 | `19 8a` | `ldrh r1, [r3, #0x10]` | `64 21` | `movs r1, #0x64` |
| **S2 drive gate** (PD6_5G) | 0xC750 | 0x4C750 | `12 d1` | `bne #0x4c778` | `00 bf` | `nop` |
| **S5a resolver exit** (new) | 0xC77E | 0x4C77E | `a0 b1` | `cbz r0, #0x4c7aa` | `00 bf` | `nop` |
| **S5b state[0xb] exit** (new) | 0xC784 | 0x4C784 | `11 d0` | `beq #0x4c7aa` | `00 bf` | `nop` |

Window pins: S1 source sha16 `21e37e09a6134865`; S2 `9bdf4d7fd293e379`; S5a
`42dec0ac7505b626`; S5b `64ce5d97a0a9f3a9`. PD10 is byte-identical to PD4
except at file `0x1F556/57`, `0xC750/51`, `0xC77E/7F`, `0xC784/85` (**8
bytes**), and byte-identical to PD6_5G except file `0xC77E/7F` and
`0xC784/85` (**4 bytes**). The resolver call CA `0x4C77A` itself is kept.

## T2 - the wheel re-arm path (the callback CA 0x4C6DC and its tail)

| CA | instruction | role |
| ---: | --- | --- |
| 0x4C6DC | `mov r3, r1` | callback `(id, bandobj)`; boot-installed `[obj+0xC8C]` |
| 0x4C6E0/0x4C6E2/0x4C6E4 | `ldrb r1,[r1,#1]; ldrb r0,[r3]; bl 0xA4FC8` | `chip = 0x15CA08 + 0x1B68*band` (A4FC8 requires arg0==0, arg1<=1) |
| 0x4C6FC/0x4C700 | `movw r6,#0x14d0; ldrb r3,[r0,r6]` | `state = chip + 0x14D0` |
| 0x4C734/0x4C738 | `movw r3,#0x14d0; ldrb r2,[r5,r3]` | pre-gate: `state[0]` |
| 0x4C73E/0x4C740/0x4C744 | `bl 0x4BDB8; cbz` | pre-gate: `(state[0]&1) && state[1] != 0` |
| 0x4C746/0x4C74A | `tst.w r2,#0xe0; bne 0x4C7A0` | pre-gate: `state[0]` bits 5..7 -> CA 0x4A4E4 path |
| 0x4C74C/0x4C74E | `ldrb r3,[r4,#1]; cmp r3,#3` | **`state[1]`**: the drive state |
| **0x4C750** | **`bne 0x4C778` -> `nop` (S2)** | the drive-block gate |
| 0x4C768/0x4C76A | `mov r0,r4; bl 0x4C388` | drive: cancel the state timer node (CA 0x41478) |
| 0x4C76E/0x4C772 | `movs r3,#0; strb r3,[r4,#8]` | the event sub-type source (`state[8]`) - **not patched** (S6 rejected) |
| 0x4C774 | `bl 0x4ADF8` | publish event 0x1F (sub-2) |
| 0x4C778/0x4C77A | `mov r0,r5; bl 0x4AE7C` | tail: the VAP resolver call (kept) |
| **0x4C77E** | **`cbz r0, #0x4C7AA` -> `nop` (S5a)** | **tail exit #1 removed** |
| 0x4C780/0x4C782 | `ldrb r3,[r4,#0xb]; cmp #1` | tail: `state[0xb]` |
| **0x4C784** | **`beq #0x4C7AA` -> `nop` (S5b)** | **tail exit #2 removed** |
| 0x4C78C | `strb r3,[r4,#0xd]` after `adds r3,#1` | `state[0xd]++` - the insert counter (probe) |
| 0x4C790/0x4C794 | `ldrb r1,[r4,#5]; subs r1,#0xc` | count = `state[5]` - 12 (= 38 live) |
| 0x4C79C | `b.w 0x4B120` | tail call: insert the next wake in the wheel |

## T3 - the VAP resolver CA 0x4AE7C (the first tail gate)

| CA | instruction | role |
| ---: | --- | --- |
| 0x4AE80/0x4AE84/0x4AE86 | `ldrb r3,[r0,#0x12]; cmp #1; bne 0x4AEE8` | `chip[0x12]` must be 1, else log + return 0 |
| 0x4AE96 | `ldrb r0,[r5,r6]` | the chip's VAP slot list entry |
| 0x4AEB0/0x4AEB4 | `bl 0x944DE; cmp r0,#1` | resolve the per-VAP object (band match) |
| 0x4AED4/0x4AEDA/0x4AEDE | `ldrb r3,[r4,#4]; ldrb r3,[r4,#0xe]; cmp #2` | requires `u8[obj+4]==2`, `u8[obj+0xe]` in 1..3 |
| 0x4AEE2 | `mov r0,r4` | return the bound VAP object |
| 0x4AEE8/0x4AEF2 | `movw r2,#0x14d0; ldrb.w r2,[r0,#0xd6d]` | the failure log datum |

Callers (BL census, exhaustive): CA `0x4C438` (pre-start), CA `0x4C5FA`
(0x0242 sub-command 1 - the [V] control that it returns non-zero on the live
ladder boot), CA `0x4C77A` (the callback tail).

## T4 - the insert and the hardware arm (CA 0x4B120 -> 0x41594 -> 0x405C8)

| item | value |
| --- | --- |
| insert wrapper | CA `0x4B120(state, count)`: `0x4B128 bl 0x41594(state+0x10, count)` |
| deadline wheel object | literal CA `0x41688` = `0x00117C00` |
| wheel head | literal CA `0x4168C` = `0x00117FD8` = wheel + 0x3D8 → host phys `0x407CFFD8` |
| insert body | CA `0x41594`: lock wheel+0x3F4; count 0 -> -1; dedup walk (same node present -> `0x100000`); empty head: `node[0]=count`, `node[4]=0`, `node[0x10]=old head`, head=node; then `0x415EE bl 0x405C8(wheel_ctl=CA 0x117FD8, node)` |
| channel table | literal CA `0x40654` = `0x0010E6BC` (8 channels, 12-byte entries) |
| countdown cap | literal CA `0x40658` = `0x0001A36E` |
| channel programmer | CA `0x405C8`: channel state word `[ctl+0x10]`; scale `0x9C40` (< 4) / `0x6400` (>= 4); `countdown = delta*scale` clamped; program the channel base; `orr #1` enable |
| expiry | hardware channel 0x40106000/0x40119000 (IRQ 64/66) -> ISR CA `0x46938` -> service `[0x117C00+0xEEC]` -> node action `[state+0x18]` (cited from `../wifi-beacon-driver-id` §3.3) |

## T5 - the expiry action CA 0x4B148 and the event alternation

| CA | instruction | role |
| ---: | --- | --- |
| 0x4B148 | `push {r4, lr}` | the boot-installed action (literal CA `0x49128` = `0x0004B149`, stored CA `0x48EEE`) |
| 0x4B14E/0x4B152 | `bl 0xA4FC8; cbz` | resolve the band object from the band number |
| 0x4B16E/0x4B170 | `ldrb r3,[r4,#1]; cbnz` | requires `state[1] != 0` |
| 0x4B180/0x4B186 | `ldrb r3,[r4,#8]; strb` | `state[8]++` (the tick counter) |
| 0x4B188 | `bl 0x4ADF8` | event 0x1F: **sub-3 when `state[8]` odd** |
| 0x4B18C/0x4B190/0x4B192 | `ldrb r1,[r4,#8]; cmp r3,r1; bls` | `state[7] > state[8]` -> re-arm, else stop |
| 0x4B19A/0x4B19E | `ldrb r3,[r4,#6]` / `ldrb r3,[r4,#5]` | odd tick: count = `state[6]-state[9]`; even: `state[5]-state[8]` |
| 0x4B1A8 | `b 0x4B120` | the action tail re-arm |

`state[7] = 2` live -> a wheel cycle = one odd tick (sub-3) + one even tick
(sub-2), then the callback re-inserts.

## T6 - the event publisher CA 0x4ADF8 and the dispatch table

| item | value |
| --- | --- |
| publisher | CA `0x4ADF8(state)`: alloc 6 dwords (CA `0x4AE00`), `msg[6] = 0x1F` (CA `0x4AE1E/0x4AE28`), `msg[0xd]=state[2]` (CA `0x4AE3C`), `msg[0xe]=state[3]` (CA `0x4AE40`), `msg[0xf]=state[8]` (CA `0x4AE44`), **`msg[0xc] = 3 if state[8]&1 else 2`** (CA `0x4AE48..0x4AE52`), post CA `0x102760` (CA `0x4AE56`) |
| sub-type bytes | CA `0x4AE50` `strb r2,[r0,#0xc]` (2, even) / CA `0x4AE52` `strb r3,[r0,#0xc]` (3, odd) |
| dispatch table entry | CA `0x10CCB4`: `{u32 key = 0x1F, u32 handler = 0x0004C083}` (8-byte entries; next entries key 0x23 -> 0x0004B1B1, key 0x25 -> 0x000811E3) |
| callers of the publisher | CA `0x4B188` (the wheel action), CA `0x4C774` (the drive block) - exhaustive |

## T7 - the event-0x1F handler CA 0x4C082: sub-3 = beacon build/submit + MAC reset

| CA | instruction | role |
| ---: | --- | --- |
| 0x4C088/0x4C092 | `bl 0x409EA; bl 0xA4FC8` | per-band dispatch record from the message; band object from `msg[0xd]/[0xe]` |
| 0x4C0AC | `movw r8,#0x14d0` | `state = bandobj + 0x14D0` |
| 0x4C0EA/0x4C0EC/0x4C0EE | `ldrb r3,[r6,#0xc]; cmp #3; bne 0x4C344` | sub-type dispatch |
| 0x4C246/0x4C24A | `movs r3,#3; strb r3,[r5,#1]` | **`state[1] = 3`** (the drive state) |
| 0x4C24C | `bl 0x961E0` | per-slot resolve / VAP step |
| 0x4C260/0x4C264/0x4C266 | `ldrb.w r2,[r6,#0x5c0]; cmp #2; bne 0x4C286` | the per-band build state: 2 = busy -> stop path |
| 0x4C286..0x4C2A4 | build record | `[ctx+0x520]=[vap+0x10]` (interval), `[ctx+0x552]=u8[vap]`, `[ctx+0x554]=[vap+0x4B0]`, `[ctx+0x558]=vap+0x834` |
| 0x4C2B8/0x4C2BA/0x4C2BE | `ldr r3,[r2,#0x14]; orr #0x20; str` | **arm the per-slot beacon** |
| 0x4C2C4/0x4C2CA/0x4C2CE/0x4C2D2 | `ldrh r1,[r5,#0x34]; ldr [r2,#0x8c4]; bfi #0,#0x10; str` | **program the per-slot TBTT interval** |
| 0x4C2EC/0x4C2F6 | `movs r3,#2; strb.w r3,[r6,#0x5c0]` | build state = busy |
| 0x4C308 | `bl 0xA3A00` | **build the per-slot management frame** |
| 0x4C32E | `bl 0xA6F14` | **submit the frame to the per-slot queue** |
| 0x4C332/0x4C338 | `movs r3,#1; ...` | build state = ready; `[ctx+0x5C4] = 0` |
| **0x4C276/0x4C27A** | **`ldr r0,[r7,#0x4b0]; bl 0xBE294`** | **the per-band MAC/TX disable - the stage/reset half** |
| 0x4C27E/0x4C280/0x4C282 | `ldr r3,[r5,#0x60]; adds r3,#1; str` | **`state[0x60]++` - the sub-3 counter (the fire observable)** |
| 0x4C344/0x4C346/0x4C34E | `cmp r3,#2; bne; bl 0x4AF0C` | sub-2: MAC start (early-returns at `state[1]==2`) |
| 0x4C356/0x4C35A/0x4C366 | `bl 0x8F71C; ldrb r3,[r5,#0xd]; bl 0x4B88C` | sub-2: per-VAP band update (`state[0xd] <= 8`) |

Callers of CA `0xA3A00` (BL census, exhaustive): CA `0x4C308`, `0x63FC2`,
`0x64046`, `0x96FC0`, `0xA6FF2`. Callers of CA `0xA6F14`: CA `0x4C32E`,
`0x96FF0`, `0xA7016`.

## T8 - the per-band MAC/TX disable CA 0xBE294 (the stage/reset pair proof)

| CA | instruction | role |
| ---: | --- | --- |
| 0xBE294 | `movs r2,#0` | CA `0xBE294(TXobj)`: the disable |
| 0xBE298/0xBE29E | `ldrb.w r3,[r0,#0x11d]; cmp #1` | band byte (0 = 2.4 GHz, 1 = 5 GHz) |
| 0xBE2A6 | `str r2,[r3]` | write 0 to the band MAC block base |
| 0xBE2B6/0xBE2C0/0xBE2CA/0xBE2D4 | `bic r2,r2,#1/#8/#0x20/#0x1000` | band1: clear `0x4010C220` bits 0/3/5/12 |
| 0xBE2E0 | `bl 0xF4504` | reset the per-slot helper |
| 0xBE30C/0xBE316/0xBE320/0xBE32A | `bic r2,r2,#1/#2/#4/#8` | band0: clear the low nibble of `0x40108214` |

Literals: CA `0xBE330` = `0x40114500` (band1 MAC block base), CA `0xBE334` =
`0x40110500` (band0 MAC block base), CA `0xBE338` = `0x4010C220` (band1 SMAC
enable), CA `0xBE33C` = `0x4011080C` (band0 MAC-start bit), CA `0xBE340` =
`0x40108214` (band0 MAC enable). This is why forcing the drive's event to
sub-3 forever (S6) is not equivalent to the vendor alternation.

## T9 - the MAC start and the state producers

| item | value |
| --- | --- |
| MAC start | CA `0x4AF0C(chip, state)`: `state[1] == 2` -> return (CA `0x4AF2A..0x4AF2E`); `state[4] == 0xFF` -> return (CA `0x4AF32..0x4AF36`); ...; `state[1] = 2` at CA `0x4B05C/0x4B05E`; `state[0x64]++` at CA `0x4B060/0x4B064` |
| MAC-start callers | CA `0x4BEB0`, `0x4C34E` (sub-2), `0x4C3EC` (state machine CA `0x4C3AC`), `0x4C612` (0x0242 sub-command 1), `0x4C652` |
| pre-start | CA `0x4C3FC(chip, mode)`: resolve the bound VAP (CA `0x4C438`), `state[4] = u8[vapobj]` (CA `0x4C446`), reads the VAP interval `[vap+0x10]` (CA `0x4C49C`), `ratio = interval/(state[5]+state[6])` (CA `0x4C4A6`), zero -> `state[5]=state[6]=interval>>1` (CA `0x4C4B0..0x4C4BE`), `state[7] = 2*ratio` (CA `0x4C4C0`), `state[1] = 1` (CA `0x4C4DC`). The observed boot path gives `state[5]=state[6]=50`, `state[7]=2` -> the callback insert count `state[5]-12 = 38` |
| 0x0242 handler | CA `0x4C524`: `chip = u32[bandobj+0x4B8]` (CA `0x4C526`), 9 sub-commands via `tbb` (CA `0x4C538/0x4C53C`). Sub-command 1 (CA `0x4C5E2`): `state[0] |= 1`, pre-start CA `0x4C3FC`, then resolve and if `u8[vapobj+0xe] == 1` (CA `0x4C608`) -> MAC start CA `0x4C612` |
| common tail | CA `0x4C5BA..0x4C5DC`: `ratio = 100/(state[5]+state[6])` (CA `0x4C5C2`), `state[7] = 2*ratio` (CA `0x4C5C8`), `state[0x34] = min(0x7FFF, state[6]<<10)` (CA `0x4C5D4/0x4C5DC`) - **the per-slot TBTT interval value the sub-3 handler programs** |
| sub-command 7/8 | CA `0x4C6C6` / `0x4C6CC`: `state[5] = msg[3]` / `state[6] = msg[4]` (the wheel counts, only if the ladder sends them) |

## T10 - `state[0xb]`: the link-timing-valid flag

| item | value |
| --- | --- |
| boot | CA `0x48E84` `strb r2,[r7,#0xb]` with `r2 = 1` (CA `0x48E72`; zeroed after the store at CA `0x48E86`) - **every band's boot init leaves 1** |
| the only other writers | CA `0x4BF42` (=0) and CA `0x4BF52` (=1) inside CA `0x4BEC4` |
| config CA `0x4BEC4` | pre-gate CA `0x4BED8 bl 0x4BDB8`; `fp == 1` -> thresholds `1000*cfg[+0x28/+0x2C/+0x30]/cfg[+0x24]` (CA `0x4BF00..0x4BF14`); `fp != 1` -> the same from the record at `state+0x50` (CA `0x4BFB6..0x4BFDE`); `state[0xb] = 0` iff `state[0x6c] <= all three` (CA `0x4BF40..0x4BF4E`); clears `state[0xc]` (CA `0x4BF44`); zeros `state[0xd]/[0xe]` (CA `0x4BF94/96`); memsets `state+0x50,0x10` (CA `0x4BF8C..0x4BF9E`) |
| callers | CA `0x5A458`, `0x5B358` only (the link/STA join path; `r2 = 1` at CA `0x5A452/0x5A456`) |
| message-builder false positives | CA `0x4BA54`, `0x4BA7E`, `0x4BAA4` (the CA `0x4BAxx` builder's message buffer) - excluded by context |
| semantics [I] | 1 = the band's timing value `state[0x6c]` is outside the link-timing windows -> do **not** arm the deadline wheel; 0 = timing valid -> the wheel may re-arm. Per-band (each band has its own `chip+0x14D0`). Not a mode, not per-VAP |

## T11 - the probe pack (host phys = CA + 0x406B8000)

| probe | CA | host phys | width | note |
| --- | ---: | ---: | --- | --- |
| `state[0xb]` band1 | 0x15FA4B | **0x40817A4B** | u8 | the wheel re-arm flag: boot 1; PD6 fire read 0 |
| `state[0xb]` band0 (control) | 0x15DEE3 | **0x40815EE3** | u8 | the working band's flag |
| `state[0xd]` band1 | 0x15FA4D | **0x40817A4D** | u8 | **the callback-tail insert counter (S5 observable)** |
| `state[0x60]` band1 | 0x15FAA0 | **0x40817AA0** | u32 | **the sub-3 beacon-build counter** |
| `state[0x64]` band1 | 0x15FAA4 | 0x40817AA4 | u32 | the MAC-start counter |
| `state[0x34]` band1 | 0x15FA74 | 0x40817A74 | u16 | the per-slot TBTT interval value |
| `state+0x10` node band1 | 0x15FA50 | 0x40817A50 | u64 | the state timer/wheel node |
| wheel head | 0x117FD8 | **0x407CFFD8** | u32 | the deadline-wheel head (0 or a `state+0x10` node) |
| `state[0x6c]` band1 | 0x15FAAC | 0x40817AAC | u32 | the timing value CA `0x4BEC4` compares |
| `state+0x50` record band1 | 0x15FA90 | 0x40817A90 | u64 | cleared by the link-timing config |

Device-view controls used by the fire (not RAM): the band1 SMAC enable
`0x4010C220` (read at `0x404C4220`, expect `0x1039` at rest; CA `0xBE294`
clears bits on a sub-3), the interval slot word `0x4006600C` (read at
`0x4041E00C`, low16 `0x64` on Fire A), the resume word `0x40101220`
(`0x404B9220`, P16 = `0x0b`).

## T12 - artifact pins

| item | value |
| --- | --- |
| vendor blob | 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base | 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| PD6_5G | 928,920 B sha256 `6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1` |
| **PD10** | 928,920 B sha256 `b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07` |
| manifest | `/home/shibbityshwab/fwpatch10/manifest.json` (`PD10`, `verified: true`, 4 segments) |
| KAT | `tools/wifi_fw_wheel_re.py --selftest` = **387/387 PASS** |

## T13 - untouched / protected areas (KAT)

| item | file window | state |
| --- | --- | --- |
| live image entry words | 0x00..0x07 | byte-identical to PD4 |
| reserved exception-record area | 0x08..0x4F | byte-identical to PD4 |
| live exception handler table | 0x50..0xFFF | byte-identical to PD4 |
| PD4 base windows | 0x916A+4, 0xC8240+64 | byte-identical to PD4 |
| patch segments | 0x1F556+2, 0xC750+2, 0xC77E+2, 0xC784+2 | the only differing bytes vs PD4 |
