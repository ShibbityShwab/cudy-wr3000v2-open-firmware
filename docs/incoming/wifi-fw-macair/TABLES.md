# TABLES - wifi-fw-macair static evidence pins

All values asserted by `tools/wifi_fw_macair_re.py --selftest`
(**461/461 PASS**; **476/476 PASS** with `--verify-artifact`) against the pinned
vendor blob (928,920 B, sha256 `7fc87e20…311b`), the PD4 base image (sha256
`cfe24bfb…037b1`) and the PD10 fire image (sha256 `b9642722…ee07`).
**CA = file offset + 0x40000**; host RAM phys = `0x40000000 + CA + 0x6B8000`;
device IO phys = `0x40000000 + 0x3B8000 + (CA - 0x40000000)`.

## T1 - artifact pins (this lane builds no image)

| item | value |
| --- | --- |
| vendor blob | 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base | 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| PD10 fire image | 928,920 B sha256 `b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07` |
| PD10 vs PD4 | exactly 8 file offsets: `0x1F556/57`, `0xC750/51`, `0xC77E/7F`, `0xC784/85` |
| PD10 segments (asserted) | S1 `0x1F556` source `ldrh r1,[r3,#0x10]` -> `64 21`; S2 `0xC750` `bne #0x4c778` -> `00 bf`; S5a `0xC77E` `cbz r0,#0x4c7aa` -> `00 bf`; S5b `0xC784` `beq #0x4c7aa` -> `00 bf` |
| KAT | `--selftest` 461/461; `--verify-artifact` 476/476 + VERIFY PASS |

## T2 - the sub-3 handler CA `0x4C246` (stage / build / submit)

| CA | instruction | role |
| ---: | --- | --- |
| 0x4C246/48/4A | `movs r3,#3; mov r0,r7; strb r3,[r5,#1]` | `state[1] = 3` |
| 0x4C24C | `bl 0x961E0` | per-slot resolve (`ctx = u8[state[4]]`) |
| 0x4C260/64/66 | `ldrb.w r2,[r6,#0x5c0]; cmp #2; bne 0x4c286` | build-state gate (2 = busy) |
| 0x4C268..0x4C272 | log 0x103 | the busy skip |
| 0x4C276/4C27A | `ldr.w r0,[r7,#0x4b0]; bl 0xbe294` | per-band MAC/TX disable (perlink) |
| 0x4C27E/80/82 | `ldr r3,[r5,#0x60]; adds #1; str` | `state[0x60]++` (also on the busy path) |
| 0x4C286/8A | `add.w sb,r6,#0x520; str.w sb,[r6,#0x5c4]` | the build record |
| 0x4C28E..0x4C2AC | `str.w` x5 | `+0x524/+0x520 = [vap+0x10]` (interval), `+0x552 = u8[vap]`, `+0x554 = [vap+0x4B0]` (perlink), `+0x558 = vap+0x834` |
| 0x4C2B0/4 | `ldr.w r3,[r7,#0x4b0]; ldr.w r2,[r3,#0x2b8]` | `slot = u32(perlink+0x2B8)` |
| 0x4C2B8/BA/BE | `ldr r3,[r2,#0x14]; orr #0x20; str` | `[slot+0x14] |= 0x20` (the per-slot arm) |
| 0x4C2C4 | `ldrh r1,[r5,#0x34]` | the TBTT interval value |
| 0x4C2CA/CE/D2 | `ldr.w r3,[r2,#0x8c4]; bfi #0,#0x10; str` | `[slot+0x8C4]` = the interval |
| 0x4C2EC/2F6 | `movs r3,#2; strb.w r3,[r6,#0x5c0]` | build state = busy |
| 0x4C2FC | `strd fp,sl,[sp]` | stack args: record, mode 1 |
| 0x4C300/04/06 | `add.w r3,r5,#0x28; mov r1,r7; mov r0,r4` | build args: `state+0x28`, vapctx, bandobj |
| 0x4C308 | `bl 0xa3a00` | build the frame |
| 0x4C30C/0E | `mov r2,r0; cbz r0,0x4c340` | build failure skips the submit |
| 0x4C326..0x4C32E | `mov r3,sl; mov r2,sb; mov r1,r8; mov r0,r4; bl 0xa6f14` | submit (beacon-state) |
| 0x4C332/334 | `movs r3,#1; strb.w r3,[r6,#0x5c0]` | build state = ready |
| 0x4C33A | `str.w r3,[r6,#0x5c4]` | record cleared |
| 0x4C33E | `b 0x4c276` | success path reaches the disable + counter |
| 0x4C340/342 | `mov r3,r0; b 0x4c328` | failure path skips only the submit |

## T3 - the builder CA `0xA3A00`

| CA | instruction | role |
| ---: | --- | --- |
| 0xA3A00 | `push.w {r0,r1,r4,r5,r6,r7,r8,sb,sl,lr}` | r0 bandobj, r1 vapctx, r2 ctx+0x588, r3 state+0x28 |
| 0xA3A3E | `strb.w sl,[r2]` | zero the queue record tag |
| 0xA3A44/4A | `mov.w r1,#0x258; bl 0xbee68` | alloc a 600-byte frame buffer |
| 0xA3A8C | `bl 0xc1e0c` | clear the TX descriptor header |
| 0xA3A90/92/94 | `ldrb r3,[r6]; cmp #1; bne 0xa3bae` | the variant selector `u8[state+0x28]` |
| 0xA3A98/9A | `movs r3,#0xc4; strh r3,[r4]` | the 0xC4 management header |
| 0xA3A9C | `ldr.w r3,[r5,#0x190]` | the VAP object -> 6-byte BSSID copy |
| 0xA3B58 | `bl 0xbfe54` | enqueue into the per-band TX scheduler |
| 0xA3B5C/5E | `mov r4,r0; cbnz r0,0xa3bc6` | failure -> log 0x370 |
| 0xA3BDC/DE/E2 | `mov r0,r8; bl 0xb9510; b 0xa3a68` | free the frame buffer, return |

## T4 - the enqueue CA `0xBFE54` and the per-band TX scheduler CA `0xB8528`

| CA | instruction | role |
| ---: | --- | --- |
| 0xBFE54 | `push.w {r4,r5,r6,r7,r8,sb,sl,fp,lr}` | `(bandobj, vapctx, frame)` |
| 0xBFE8E | `bl 0x40cba` | the frame control block |
| 0xBFE9C | `bfi r3,r2,#2,#6` | the AC / queue selector from `u8[vapctx]` |
| 0xBFEA0 | `cmp r7,#5` | queue 5 = the management queue |
| 0xC013A..0xC0146 | `ldrh r2,[r6]; …; mov r0,r8; bl 0xb8528` | call the scheduler `(vapctx, frame, len)` |
| 0xB8528 | `push.w {…}` | the scheduler submit |
| 0xB854E | `ldr.w sb,[r0,#0x4b8]` | the band object |
| 0xB860E | `bl 0xb8440` | AC / queue resolve |
| 0xB8648/656 | `mov.w r3,#0x310; bl 0xbf128` | alloc the `0x310`-byte TX descriptor |
| 0xB8732 | `bl 0xb7208` | fill the TX descriptor |
| 0xB8774 | `bl 0xa7234` | the hardware hand-off |
| 0xB877E | `bl 0x4bdce` | the band-state update |
| 0xB889E | `push.w {r4,r5,r6,r7,r8,sb,sl,lr}` | the per-AC queue kick (10 queues, `bandobj+0xDF4`, stride 0x14) |
| negative | - | no `0x4010xxxx/0x4011xxxx` literal in CA `0xB8528..0xB8A00` or CA `0xBFE54..0xC0168` (the TX path never programs a band MAC block) |
| negative | - | no `perlink+0x11D` (band-selector) access in CA `0xB8528..0xB8A00` or CA `0xBFE54..0xC0168` (the queue arbitration path is band-symmetric) |

## T5 - the submit CA `0xA6F14` and the beacon-update command CA `0xF5E74`

| CA | instruction | role |
| ---: | --- | --- |
| 0xA6F22/24 | `ldr r3,[r2,#0x34]; cbnz r3,0xa6f32` | validate `[ctx+0x554] = perlink` |
| 0xA6F32/36 | `ldrb.w r0,[r2,#0x32]; bl 0x961ae` | the slot resolve; 0 -> log 0xBC |
| 0xA6F56 | `ldr r5,[r4,#0x34]` | perlink |
| 0xA6F5C | `bl 0x7d718` | -> `b.w 0xf5e74` (the beacon-update command) |
| 0xA6F62 | `bl 0xb0c50` | the status/event check |
| 0xA6F6A | `bl 0xa3c4c` | the per-slot update |
| 0xA6F72 | `bl 0xb9450` | flush the 10 per-AC queues |
| 0xA6F7C | `b.w 0xb20ec` | post internal message id 9 |
| 0x7D718 | `b.w 0xf5e74` | the command body |
| 0xF5EA4/EA8 | `ldrb r3,[r4,#1]; strb.w r3,[sp]` | the band byte |
| 0xF5EAC/EAE | `movs r3,#0x64; str r3,[sp,#4]` | 100 TU |
| 0xF5EB0/B4 | `movw r3,#0x201; strh.w r3,[sp,#0xc]` | `0x01`/`0x02` channel/flag bytes |
| 0xF5EBE | `str.w sp,[sp,#8]` | a firmware pointer |
| 0xF5EC2 | `strb.w r3,[sp,#0xe]` (=4) | the class byte |
| 0xF5EC6 | `bl 0xbf3bc` | post through the SMAC mailbox |
| 0xF5ECE/EDC | log 0x12d on failure; `strb.w r0,[r4,#0x125]` | the submit flag |

## T6 - the firmware->SMAC mailbox (CA `0xBF3BC` -> `0x46824` -> `0xBBd54`)

| item | value |
| --- | --- |
| mailbox post | CA `0xBF3BC`: `r7 = u8[desc+9]` (index 2), `fp = u8[desc+0xA]` (class 4), `sb = u32[desc+4]` (payload ptr); channel lock CA `0x41420`; the control object CA `0x171F00`; per-channel slot `+0xB68`; arm CA `0x41594` (count 0x1388) |
| message builder | CA `0x46824`: `msg[0] = type (1)`, `msg[1] = len (4)`, 30-byte payload copy CA `0xC1E44` |
| doorbell | CA `0xBBd54`: literals CA `0xBBd56` = `0x40036900` (ring base); CA `0xBBd7C` = `0x40036004` (ack); CA `0xBBdA2` = `0x40036010` (channel enable); CA `0xBBdAE` = `0x40036024` (payload window); CA `0xBBdCA` = `0x4003601C` (channel mask) |
| ISR | CA `0x46848`, installed for IRQ 62 (`0x3E`) and IRQ 63 (`0x3F`) at CA `0x47200/0x47212` (handler literal CA `0x46849`); masks at wheel+0xEE0; per channel (0x40 stride) reads `0x4003600C/0x40036010/0x40036020`, copies 32 bytes, calls `[wheel+0xEE4]` (bit7) / `[wheel+0xEE8]` (bit6) |
| installed callbacks | `[wheel+0xEE4] = CA 0x461B6` (completion), `[wheel+0xEE8] = CA 0x467D8` (message dispatcher) - literal pools CA `0x474BC/0x474C0/0x474C4` = `0x000467D9/0x00046849/0x000461B7` |
| message dispatcher | CA `0x467D8`: `msg[0] = type (<= 0x31)`, `msg[1] = len (<= 0x1E)`; `handler = u32[0x18083C + 4*type]` (literal pool CA `0x46820` = `0x0018083C`); `blx handler(buffer, len)` |
| static processor table | CA `0x10B0DC`, 10 entries: 0 `0xE70ED`, 1 `0xDB7A1`, 2 **`0xE8521`** (enable/disable TRX, CA `0xE8520`), 3 `0xE6B01`, 4 `0xE6AB5`, 5 `0xE6A71`, 6 `0xE6A27` (the four beacon_tx resume/suspend), 7 `0xDB719`, 8 `0xE8215`, 9 `0xE83AD` |

## T7 - THE band-1 on-air enable: the TRX worker CA `0xE8520`

| CA | instruction | role |
| ---: | --- | --- |
| 0xE8520 | `push {r4,r5,r6,lr}` | the processor `(r0=?, r1=SMAC msg)` |
| 0xE8522/24 | `ldrb r3,[r1,#2]; cbz r3,0xe8538` | `msg[2] != 0` -> reject (log 0x8ff, return 0x8B2D) |
| 0xE8538/53C | `ldr.w r0,[r1,#0xe]; ldr.w r6,[r1,#0xa]` | the band word / enable word |
| 0xE8540/544/546 | `ands r5,r0,#0xff; uxtb r6,r6; bne 0xe85ac` | `r5` = band (0/1), `r6` = enable (1)/disable (0) |
| 0xE8548..0xE855A | band0 enable | `bl 0xD97BC; bl 0xD973C`; INTC 0x3F/0xC |
| 0xE855C..0xE8572 | band0 disable | `0x40110500/0x4010820C/0x40108214 <- 0` |
| 0xE85AC..0xE85BC | band1 enable | `bl 0xD968C` (MAC pulse) + `bl 0xD9604` (self-test); INTC 0x3F/0x30 |
| 0xE85BE..0xE85D4 | band1 disable | `0x40114500/0x4010C200/0x4010C220 <- 0` |
| 0xE8574/57A/580 | INTC | `0x40002268/0x40002264/0x4000226C` |
| 0xE8598 | `bl 0xb1ee4` | the band TRX state helper |
| 0xE85DE | `bl 0xd928c` | the per-band helper |
| 0xE85E2 | `cmp r5,#1` | **the band-1-only gate** |
| 0xE85E6/EA | `movs r2,#0x33; str r2,[r3]` | **`0x4010E150 = 0x33`** |
| 0xE85EC/EE/F0/F2 | `movs r3,#0xff; str r3,[r2]; str r3,[r2,#4]` | **`0x4010E154 = 0xFF`, `0x4010E158 = 0xFF`** |
| 0xE85F8..0xE8610 | `ldr r3,[pc,#0x6c]` (=`0x4010E1B8`); `str r4,[r3,#-0x68/-0x64/-0x60]` | the disable zeroes exactly `0x4010E150/54/58` |

Literal census (asserted): `0x4010E150` -> one pool word CA `0xE8660`;
`0x4010E154` -> CA `0xE8664`; `0x4010E1B8` -> CA `0xE8668`; `0x4010E158` has no
literal (written as `[0x4010E154+4]`).

## T8 - the per-band enable sequences

| function | band | sequence | readback |
| --- | --- | --- | --- |
| CA `0xD968C` | band1 MAC block | `0x40114500 <- 4, 0xC, 0x4C, 0xCC, 0xCD, 0xCF, 0xDF, 0xFF` | `0x4011451C == 0xFF`, `0x40114520 == 0xFF` |
| CA `0xD9604` | band1 MAC enable | `0x4010C220 <- 0x10, 0x18, 0x38, 0x1038, 0x1039` | `0x4010C238 == 0x1039`, `0x4010C23C == 0x39` |
| CA `0xD97BC` | band0 MAC block | `0x40110500 <- 4, 0xC, 0x4C, 0xCC, 0xCD, 0xCF, 0xDF, 0xFF` | `0x4011051C/20 == 0xFF` |
| CA `0xD973C` | band0 MAC enable | `0x40108214 <- 4, 5, 7, 0xF` | `0x40108228/2C` low12 `== 0xF00` |
| boot init | both | CA `0xD1C98` `bl 0xD97BC`; `0xD1C9C` `bl 0xD973C`; `0xD1CA0` `bl 0xD968C`; `0xD1CA4` `bl 0xD9604` | - |

Note: the boot init runs **all four** sequences (so `P1 = 0x1039` is expected
on every boot); the TRX triplet is **not** part of it.

## T9 - the band stage/arm pair CA `0x4AF0C` / CA `0xBE294`

| CA | instruction | role |
| ---: | --- | --- |
| 0x4AF5C/60/66 | `ldrb.w r3,[r6,#0x11d]; cmp #1; bne 0x4b07c` | the band selector |
| 0x4AF6A | literal `0x40114500` | band1 MAC block base |
| 0x4AF72/84 | `str.w r3,[r8]` (0x55, then 0xFF) | the reset pulse |
| 0x4AF90/96 | literal `0x4011451C`; `cmp r3,#0xff` | the reset status |
| 0x4AFAE | literal `0x4010C220` | the band1 MAC enable word |
| 0x4AFB2/BC/C6/D0 | `orr r2,r2,#1/#8/#0x20/#0x1000` | band1 arm bits |
| 0x4AFE0 | literal `0x4011080C` | the band0 MAC-start bit |
| 0x4AFE6 | `add.w r2,r2,#0x4000` | the band1 MAC-start bit `0x4011480C` |
| 0x4AFF8 | `orr r2,r2,#1` | set the MAC-start bit |
| 0x4B008/0A | (IT) `movs r2,#2` / `movs r2,#1` | band0 -> 2, band1 -> 1 |
| 0x4B00C/0E/12 | literal `0x40101220`; `orrs r2,r1; str` | the run gate |
| 0x4B01E/026/028 | `[slot+0x14]`; `bfc r3,#5,#1` | **clear the sub-3 arm bit** |
| 0x4B03A | `bfc r3,#0,#0x10` | **clear the sub-3 interval** |
| 0x4B05C/05E | `movs r3,#2; strb r3,[r4,#1]` | `state[1] = 2` |
| 0x4B060/62/64 | `ldr r3,[r4,#0x64]; adds #1; str` | `state[0x64]++` |
| 0x4B07C | literal `0x40110500` | band0 MAC block base |
| 0x4B0C4 | literal `0x40108214` | the band0 MAC enable word |
| 0x4B0C8..0x4B0E6 | `orr r2,r2,#1/#2/#4/#8` | band0 arm bits |
| 0xBE298/2A6 | `ldrb.w r3,[r0,#0x11d]; …; str r2,[r3]` | the disable: MAC block base <- 0 |
| 0xBE2B6..0xBE2D4 | `bic #1/#8/#0x20/#0x1000` | band1 enable-word clears |
| 0xBE30C..0xBE32A | `bic #1/#2/#4/#8` | band0 enable-word clears |
| 0xBE2E0 | `bl 0xf4504` | the per-slot helper reset |

## T10 - the per-band static delta

| item | band0 | band1 |
| --- | --- | --- |
| MAC init table | CA `0x105714`, 23 x `{u16 off, u16 val}` | CA `0x105770`, 23 pairs |
| differing pairs | 10 (offsets `0x548`, `0x54C`, `0x588`, `0x594`) | `0x548/0x54C` final `0x6101` vs `0x0101`; `0x588/0x594` = `0x35/0x24` vs `0x33/0x22` |
| band marker | - | bit `0x6000` (`0x6101 = 0x6000|0x0101`) |
| MAC enable word | `0x40108214` (bits 1/2/4/8) | `0x4010C220` (bits 1/8/0x20/0x1000) |
| self-test readback | `0x40108228/2C` low12 `0xF00` | `0x4010C238 == 0x1039`, `0x4010C23C == 0x39` |
| TRX config/enable | `0x4010820C` (PHY config CA `0x9F628`) + the self-test pair | **`0x4010E150 = 0x33`, `0x4010E154/8 = 0xFF`** |
| run bit | `0x40101220 |= 2` | `|= 1` |
| MAC-start bit | `0x4011080C` | `0x4011480C` |

## T11 - the probe pack (host phys)

Device-register probes (`bar0read`):

| probe | CA | host phys | expect |
| --- | ---: | ---: | --- |
| **M1.txr1_word** | `0x4010E150` | **`0x404C6150`** | `0x00000033` if the band-1 TRX enable ran |
| M1.txr1_a | `0x4010E154` | `0x404C6154` | `0x000000FF` |
| M1.txr1_b | `0x4010E158` | `0x404C6158` | `0x000000FF` |
| M1.band0_trx_cfg | `0x4010820C` | `0x404C020C` | band0 control |
| M1.band0_selftest_a/b | `0x40108228/2C` | `0x404C0228/2C` | low12 `0xF00` |
| M2.band1_selftest_a/b | `0x4010C238/23C` | `0x404C4238/23C` | `0x1039` / `0x39` |
| M2.band1_macblock_mode | `0x40114548` | `0x404CC548` | `0x6101` (init-table value) |
| M2.band1_macblock_status | `0x4011451C` | `0x404CC51C` | `0xFF` |
| M2.band0_macblock_status | `0x4011051C` | `0x404C851C` | `0xFF` |
| M3.run_gate | `0x40101220` | `0x404B9220` | `0x0B` (P16) |
| M3.suspend_gate | `0x40101208` | `0x404B9208` | the suspend latch |
| M3.band1_smac_enable | `0x4010C220` | `0x404C4220` | `0x1039` (P1) |
| M3.band0_smac_enable | `0x40108214` | `0x404C0214` | `0x0F` |

Firmware-RAM probes:

| probe | CA | host phys | note |
| --- | ---: | ---: | --- |
| M4.band0_perlink_ptr | `0x15E408` (`0x15CA08+0x1A00`) | `0x40816408` | two-step: the value is the per-link CA |
| M4.band1_perlink_ptr | `0x15FF70` (`0x15E570+0x1A00`) | `0x40817F70` | two-step |
| M4.band0_state | `0x15DED8` | `0x40815ED8` | `state[0..]` |
| M4.band1_state | `0x15FA40` | `0x40817A40` | `state[0..]` |
| M5.wheel_ee4 | `0x118AE4` | `0x407D0AE4` | `0x000461B7` (completion) |
| M5.wheel_ee8 | `0x118AE8` | `0x407D0AE8` | `0x000467D9` (dispatcher) |
| M5.static_msg_entry2 | `0x10B0E4` | `0x407C30E4` | `0x000E8521` |
| M5.ram_msg_entry2 | `0x180844` | `0x40838844` | `0x000E8521` if installed |

Derived per-link chain (from the two-step reads): `P = u32(ptr)`, then read at
`P+0x406B8000 + {0x2B8 (slot), 0x11D (band), 0x125 (submit flag),
0x6B8/0x6BC/0x6C0 (device-window addresses), 0x6C4 (=16), 0x6C6 (=1)}`; then
`slot = u32(P+0x2B8)` and its `+0x14` bit5 / `+0x8C4` low16.

## T12 - the band objects and the per-link beacon state

| object | CA | note |
| --- | ---: | --- |
| band0 chip/band object | `0x15CA08` | `0x15CA08 + 0x1B68*band` |
| band1 chip/band object | `0x15E570` | stride `0x1B68` |
| state | chip + `0x14D0` | band0 `0x15DED8`, band1 `0x15FA40` |
| published per-link | bandobj + `0x1A00` | band0 `0x15E408`, band1 `0x15FF70` |
| per-link beacon state | perlink + `0x6B8/0x6BC/0x6C0/0x6C4/0x6C6` | frame buf, aux, 92-byte descriptor, 16, 1 (created by CA `0x46394`, 0x0065) |
| per-slot arm record | `u32(perlink+0x2B8)` | `+0x14` bit5 = arm, `+0x8C4` low16 = interval; cleared by CA `0x4AF0C` |

## T13 - untouched / not-patched invariants (asserted)

| item | state |
| --- | --- |
| this lane's build output | none - no image is built; PD4/PD10 bytes are only read |
| PD10 vs PD4 | exactly the 8 pinned offsets; every other byte equal |
| PD10 segments | the 4 source instructions decode from PD4 and the 4 patch bytes are ours |
| vendor blob | sha256/len pinned; `--selftest` fails if the pin moves |
