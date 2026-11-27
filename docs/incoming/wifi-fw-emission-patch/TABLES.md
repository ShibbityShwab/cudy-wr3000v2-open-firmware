# TABLES - PD6_5G static evidence pins

All values asserted by `tools/fw_emission_patch_re.py --selftest` (**116/116 PASS**)
against the pinned vendor blob (928,920 B, sha256 `7fc87e20…311b`) and the PD4
base image (sha256 `cfe24bfb…037b1`). **CA = file offset + 0x40000** of the
vendor image; host read/fire addresses are in T8.

## T1 - the patch (PD6_5G, two segments, 4 bytes total)

| seg | file | CA | source bytes | source decode | patched bytes | patched decode |
| --- | ---: | ---: | --- | --- | --- | --- |
| **S1 interval** | 0x1F556 | 0x5F556 | `19 8a` | `ldrh r1, [r3, #0x10]` | `64 21` | `movs r1, #0x64` |
| **S2 drive gate** | 0xC750 | 0x4C750 | `12 d1` | `bne #0x4c778` | `00 bf` | `nop` |

Window pins: S1 source sha16 `21e37e09a6134865`; S2 source sha16
`9bdf4d7fd293e379`. The built image is byte-identical to PD4 except at file
`0x1F556/0x1F557` and `0xC750/0xC751`.

## T2 - the firmware beacon-interval writer CA 0xF5A18 [V]

Called with `(r0 = helper object, r1 = u16 interval)`; picks a per-VAP slot and
writes the 16-bit interval into a **per-band SMAC word**:

| CA | instruction | role |
| ---: | --- | --- |
| 0xF5A1E | `cmp r4, #0xf` | gate: helper[2] (slot idx) <= 0xF |
| 0xF5A24 | `cmp r2, #2` | gate: helper[3] (mode) == 2, else log+return |
| 0xF5A40 | `bl 0xF4F48` | resolve band object from helper[0], helper[1] |
| 0xF5A4A | `ldr.w r3, [r0, #0x2a8]` | chain-A window word `W` (band1 = 0x40066000) |
| 0xF5A4E | `add.w r3, r3, r4, lsl #7` | `W + 0x80*slot` |
| 0xF5A54 | `bfi r2, r5, #0, #0x10` | insert r5 (the u16 interval) into the word at `+0xC` |
| 0xF5A58 | `str r2, [r3, #0xc]` | **the per-slot interval word `+0xC`** |

Callers (exhaustive whole-image BL census): **CA 0x5F55C, 0x8534E, 0x855E0**.

## T3 - the three interval feeds and the fire-3 ladder order [V + V*]

Fire-3 ladder: `ap_cfg (0x0127) -> bcn_interval (0x0006) -> vap_start_g0 (0x0065) -> band_start (0x0242)`.

| # | caller | CA | value fed | live band1 value |
| --- | --- | ---: | --- | --- |
| 1 | 0x0127 ap_cfg, `band != 0` tail | 0x8534E | `u16(VAP+0x10)` (load CA 0x8534C) | `0xFFFF` (fire-3 artifact) |
| 2 | 0x0006 interval re-stage | 0x855E0 | `uxtb(body[0])` = 100 (CA 0x855DC) + band mirror CA 0x855CA | `100` |
| 3 | 0x0065 template-publish chain | 0x5F55C | `u16(VAP+0x10)` (load CA 0x5F556) | `0xFFFF` |

The 0x0065 chain is the **last** write in the ladder; without S1 the per-slot
interval word ends at `0xFFFF` (a *live* `VAP+0x10 = 0xFFFFFFFF` is the fire-3
G15c evidence datum; the 0x0127 store lands on a superseded VAP record - see
`../wifi-0127-interval-store/REPORT.md`).

## T4 - the 0x0065 template-publish chain CA 0x5F450 (G17 store trio) [V]

| CA | instruction |
| ---: | --- |
| 0x5F546 | `ldr.w r3, [r4, #0x190]` (VAP) |
| 0x5F54A | `strh.w r2, [r4, #0x4a6]` (G17 p4a6) |
| 0x5F54E | `str.w r5, [r4, #0x4a0]` (G17 p4a0) |
| 0x5F552 | `str.w r6, [r4, #0x49c]` (G17 p49c) |
| **0x5F556** | **`ldrh r1, [r3, #0x10]` -> `movs r1, #0x64` (S1)** |
| 0x5F558 | `ldr.w r0, [r4, #0x4ac]` (helper) |
| 0x5F55C | `bl 0xF5A18` |

## T5 - the per-band common-timer callback CA 0x4C6DC and its gates [V]

| CA | instruction | role |
| ---: | --- | --- |
| 0x4C6FC/0x4C700 | `movw r6,#0x14d0; ldrb r3,[r0,r6]` | state = chip+0x14D0 |
| 0x4C734/0x4C73C | state[0] bit3 test | band-up gate |
| 0x4C73E/0x4C744 | `bl 0x4BDB8; cbz` | gate: state[0] bit0 and state[1] != 0 |
| 0x4C74C | `ldrb r3, [r4, #1]` | **state[1]** |
| 0x4C74E | `cmp r3, #3` | is the band in the drive state? |
| **0x4C750** | **`bne 0x4C778` -> `nop` (S2)** | **skip the drive unless state[1] == 3** |
| 0x4C752 | `ldrb r3, [r4, #4]` | log state[4] |
| 0x4C76A | `bl 0x4C388` | band-drive: remove the state timer node (0x41478) |
| 0x4C772 | `strb r3, [r4, #8]` | state[8] = 0 |
| 0x4C774 | `bl 0x4ADF8` | publish event 0x1F (see T6) |
| 0x4C780-0x4C784 | `ldrb r3,[r4,#0xb]; cmp #1; beq` | re-arm gate: **state[0xb] == 1 -> return** |
| 0x4C790-0x4C79C | `ldrb r1,[r4,#5]; subs r1,#0xc; b.w 0x4B120` | insert the next wake in the wheel |

## T6 - the event-0x1F cadence path (the drive-state bootstrap) [V]

| item | value |
| --- | --- |
| event post body | `0x4ADF8`: alloc 6 B, `obj[6] = 0x1F` (CA 0x4AE28), sub-type `obj[0xc] = 3` if state[8] odd else `2`, then `0x102760` |
| dispatch table entry | CA 0x10CCB4 key `0x1F`, CA 0x10CCB8 handler `0x0004C083` (CA 0x4C082, Thumb) |
| handler dispatch | CA 0x4C082: `u8[msg+0xc] == 3` -> 0x4C246/0x4C24A; `== 2` -> 0x4C344/0x4C34E (`0x4AF0C`) |
| **state[1] = 3** | **CA 0x4C246 `movs r3,#3`; CA 0x4C248 `mov r0,r7`; CA 0x4C24A `strb r3,[r5,#1]`** |
| sub-2 work | CA 0x4C34E `bl 0x4AF0C`; CA 0x4C356 `bl 0x8F71C`; CA 0x4C366 `bl 0x4B88C` when state[0xd] <= 8 |
| wheel action pointer | boot CA 0x48EE6 loads literal CA 0x49128 = `0x0004B149`; CA 0x48EEE stores it at state+0x18 |
| wheel action | CA 0x4B148: state[8]++ (CA 0x4B180/0x4B186), `0x4ADF8` (CA 0x4B188), re-arm 0x4B120 |
| bootstrap break | the wheel node is inserted only by the callback tail CA 0x4C79C or the action tail CA 0x4B1A8; the callback tail is gated by state[0xb] == 1 (boot value, CA 0x48E84) -> band1 never posts event 0x1F -> state[1] never reaches 3 |

## T7 - the state[1] stage-writer census (band module CA 0x4A000..0x4C800) [V]

| CA | value | writer |
| ---: | ---: | --- |
| 0x48E9E | 0 | boot band init (`strb r2,[r7,#1]`; r2 was zeroed at CA 0x48E86) |
| 0x4B05E | 2 | 0x4AF0C MAC start (`strb r3,[r4,#1]` after `movs r3,#2` at CA 0x4B05C) |
| 0x4C4DC | 1 | 0x4C3FC pre-start success (`movs r3,#1` at CA 0x4C4DA) |
| 0x4C3F2 | 0 | 0x4C3AC finish (`movs r3,#0` at CA 0x4C3F0) |
| 0x4C65E | 0 | 0x0242 subcmd stop path (`movs r3,#0` at CA 0x4C65C) |
| 0x4C24A | 3 | event-0x1F sub-3 handler 0x4C082 (see T6) |

Two further byte-1 stores in the region belong to message builders, not the band
state: CA 0x4B9EC and CA 0x4BB66 (both write a message buffer byte 1). The census
excludes them by resolving the store destination; they are pinned as
`NON_STATE_BYTE1` in the tool.

## T8 - host read addresses for the fire probes

| item | CA | host phys |
| --- | ---: | ---: |
| band1 state struct chip+0x14D0 (state[0..]) | 0x15FA40 | 0x40817A40 |
| band1 band+0xDB8 interval mirror | 0x15F328 | 0x40817328 |
| 0x40101220 resume word | 0x40101220 | 0x404B9220 |
| 0x40101208 suspend word | 0x40101208 | 0x404B9208 |
| band1 SMAC per-slot interval word `+0xC` (slot i) | 0x40066000+0x80i+0xC | 0x4041E00C+0x80i |
| 0x4010C220 band1 SMAC enable | 0x4010C220 | 0x404C4220 |
| P14b per-link (ctx+0x4B0 record) fields | 0x175A18+0x6B8..+0x6C6 | (driver G16 line) |

## T9 - untouched / protected areas (KAT)

| item | file window | state |
| --- | --- | --- |
| live image entry words | 0x00..0x07 | untouched (pinned pristine) |
| reserved exception-record area | 0x08..0x4F | untouched (all zero) |
| live exception handler table | 0x50..0xFFF | untouched |
| PD4 base windows | 0x916A+4, 0xC8240+64 | byte-identical to PD4 |
| patch segments | 0x1F556+2, 0xC750+2 | the only 4 differing bytes vs PD4 |

## T10 - artifact pins

| item | value |
| --- | --- |
| vendor blob | 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base | 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| PD6_5G preferred name | `FIRMWARE.PD6_5G.bin` sha256 `6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1` |
| PD6_5G deploy name | `FIRMWARE.PD6-5G.bin` (byte-identical; builder deploy-name grammar allows only `[A-Z0-9_]`, so the dash name is the verified deploy alias) |
| manifest | `/home/shibbityshwab/fwpatch5g/manifest.json` (`PD6_5G`, `verified: true`, 2 segments) |
