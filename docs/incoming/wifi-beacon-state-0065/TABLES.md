# TABLES - wifi-beacon-state-0065: instruction pins and field maps

Firmware: 928,920 B sha256 `7fc87e20...311b`, runtime **CA = file offset + 0x40000**.
Grades: **[V]** re-derived by `tools/wifi_beacon_state_0065_re.py --selftest`
(324/324 PASS) from the image in place; **[V\*]** bench/lane record; **[I]**
inference; **[U]** needs a device read. Host probe paths: firmware RAM phys =
`0x40000000 + CA + 0x6B8000`; device IO phys = `CA + 0x3B8000`. Never write CA
0x400392F0; never read the RC misc window 0x10161000..0x1016FFFF.

## T1. Dispatch pins (g0-id1 tables A 0x10C23C / B 0x103BF8) [V]

| key | worker CA | role in this chain |
| ---: | --- | --- |
| 0x0005 | 0x82878 | SSID -> **VAP+0x24** (not +0x10) |
| 0x0064 | 0x449E4 | VAP add; binds ctx+0x4B0/0x4B8 from body[0x12] band |
| 0x0065 | 0x46394 | VAP start; creates the per-link beacon state |
| 0x0069 | 0x839B4 | set_mode_event (stock sends it x7; our ladder omits) |
| 0x0073 | 0x84920 | vap_state_syn (stock x4; state 4 -> band start 0x971D8) |
| 0x0127 | 0x84DA4 | AP config; stages VAP+0x10/0x14 conditionally |
| 0x0242 | 0x4C524 | band start (green_ap); arms the MAC via 0x4AF0C |

## T2. The 0x0065 worker CA 0x46394 - every load/store this lane relies on [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x463AE | bl 0x961AE | r8 = ctx re-resolved from u8(ctx) |
| 0x463D4 | ldr.w sl,[r4,#0x4b8] | band object; 0 -> return 100 |
| 0x463F0/0x463F4/0x463F8 | strb/strb/str.w | body[2]->mctx+0x11 (band), body[3]->mctx+0x12, body[4..7]->mctx+0x444 |
| 0x463FE | bl 0xD4048 | VAP FSM(ctx, body[1]=1) -> mctx[0x0F]=1 |
| 0x46408/0x4640A | ldrb/cmp | type = u8(ctx+4) == 2 (AP) |
| 0x4640E/0x46414 | ldr.w/bl | 0xBD114(ctx, u32(ctx+0x190)) |
| 0x46418/0x4641A | movs/strb | **mctx[0x0E] = 1 (the G12 latch)** |
| 0x46426/0x46428 | ldr/cbnz | published = u32(bandobj+0x1A00) (log gate) |
| 0x46438/0x4643C | ldr.w/bl | 0xF593C(u32(ctx+0x4AC), u8(ctx+4)) - SMAC mask bit |
| 0x464E0-0x464EA | movw/movs/strb.w | published!=0: u8(bandobj+0x13BC) = 0xFF |
| 0x46450/0x46454 | ldr.w/cmp | **r6 = u32(ctx+0x4B0) = per-link; 0 -> no beacon state** |
| 0x464F2/0x464F6/0x464F8 | ldrb.w/cmp/beq | u8(perlink+0x6C6)==1 -> skip the build |
| 0x4650A/0x46530 | bl 0xBF128 | alloc 0x118 (280 B) buffer / 0x5C (92 B) descriptor |
| 0x46568/0x4656A | movs/strh | desc+0 = 0xE4 |
| 0x4656C-0x46584 | strb x12 | desc+4..+0xF = 0xFF |
| 0x46586/0x46588 | movs/strh.w | **perlink+0x6C4 = 16** |
| 0x46590 | str.w | **perlink+0x6C0 = descriptor** |
| 0x46596 | str.w | **perlink+0x6B8 = buffer** |
| 0x4659A | strb.w | **perlink+0x6C6 = 1** |
| 0x465AE/0x465B2 | ldr.w/cbnz | u32(ctx+0x4AC) != 0 gates the frame build |
| 0x46624-0x4662A | ldr.w/ldrb/strb.w | **frame+0x2D = u8(*(ctx+0x4AC)+2)** - the only helper field the build consumes |
| 0x466CE/0x466E8/0x466F8 | bl | 0xB5290 template / 0xB7208 build / 0xB3018 queue |
| 0x4670C/0x46710/0x46714 | bl/ldr.w/str | aux: 0xEE394(buffer+0x20) -> *perlink+0x6BC |
| 0x4646A-0x4647E | ldr.w/ldrb.w/strb.w | tail: VAP+0x58 bit2 = band |
| 0x4648E/0x46492 | ldr.w/cbz | **u32(ctx+0x4A0) != 0 -> 0x5E95C + 0x971D8 (band start)** |
| 0x464B6/0x464BA/0x464BE | bl/cmp/beq.w | 0x5F450(ctx); ==0 -> 0x4672E sub-tail |
| 0x46736/0x46742/0x4674A | bl | 0x8E51A / 0x4E4DC(ctx,0,0x13) / 0x4C3FC(bandobj,1) |

## T3. The template chain 0x5F450 and the teardown 0x5E95C [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x5F458/0x5F460 | ldr.w/beq | u32(ctx+0x4B0)==0 -> return 100 |
| 0x5F462/0x5F466 | ldr.w/ldr.w | r5 = u32(ctx+0x4A0), r6 = u32(ctx+0x49C) |
| 0x5F46C | beq 0x5F4E0 | r5==0 -> alloc 0x4B0-B template buffer (first build) |
| 0x5F470 | beq 0x5F522 | r5!=0 && r6==0 -> return 0x8B2D |
| 0x5F486/0x5F48A/0x5F48C | ldr.w/ldr/cmp | reads u32(VAP+0x14) (DTIM) |
| 0x5F53E/0x5F540 | subs/strb.w | DTIM!=0: ctx+0x4F7 = DTIM-1 |
| 0x5F4AC | bl 0x5EAE0 | fills the template buffer |
| 0x5F4B6/0x5F4BA | cmp.w/bls | len > 0x398 -> free + 0x8B2D |
| 0x5F54A/0x5F54E/0x5F552 | strh.w/str.w/str.w | ctx+0x4A6 = len; **ctx+0x4A0 = buffer; ctx+0x49C = buffer+0x118** |
| 0x5F556/0x5F558/0x5F55C | ldrh/ldr.w/bl | **0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10))** - interval config |
| 0x5F564/0x5F576/0x5F57E | bl | 0x5F254 / 0xB524C(perlink, u8(*helper+2), buf) / 0xF50B4 |
| 0x5F582 | movs r0,#0 | success -> the 0x0065 runs the 0x46734 sub-tail |
| 0x5E95E/0x5E964 | ldr.w/cbz | teardown gate: u32(ctx+0x4A0) |
| 0x5E96A/0x5E972 | bl | 0x95CB0(bandobj, buf) remove / 0xF4FD8(helper) |
| 0x5E97C/0x5E980 | str.w/str.w | **ctx+0x49C = 0; ctx+0x4A0 = 0 (the template is destroyed)** |

## T4. The 0x0127 AP-config worker CA 0x84DA4 [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x84DA6/0x84DB0 | ldr/bne.w | u32(body[4]) = DTIM; !=0 -> 0x84F3C |
| 0x84F3C | str [r2,#0x14] | **VAP+0x14 = DTIM (conditional)** |
| 0x84DB4/0x84DB8 | ldr/bne.w | u32(body[0]) = interval; !=0 -> 0x84F3E |
| 0x84F46/0x84F4A | ldr.w/str | **VAP+0x10 = interval (conditional; the ONLY writer in the chain)** |
| 0x84DBC-0x84DCC | ldrb.w/bfi/strb.w | mctx+0x18D bit0 = body[0x89] (hidden SSID) |
| 0x84E2A/0x84E30/0x84E32 | bl/cmp/bne.w | r6 = 0x94728(0, u16(ctx+0xACC)) (the 0x170E28 default + table index); NULL -> log 0x945, IE staging skipped (conditional; the fire's result is [U]) |
| 0x84E52-0x84E60 | ldrb.w/bfi/strb.w | VAP+0x34C bit3 = body[0x8A] (HT cap) |
| 0x84E70-0x84E92 | ldrb.w/bfi/strb.w | VAP+0x360 bits2/3 = body[0x8C]/[0x8D] (VHT cap) |
| 0x84E96-0x84EC6 | ldrh.w/ldrb.w/strh.w/strb.w | VAP+0x13A = u16(body[0x94]); VAP+0x138 bits = body[0x96..0x98] |
| 0x84EDE/0x84EE2 | ldrb.w/bl | 0xD4048(ctx, body[0x8E]) -> mctx[0x0F] = mode (6 = VHT) |
| 0x84EF2/0x84EFA | bne.w/bne.w | mctx[0x0F] in {6,10} AND band==0 -> 2.4-GHz sub-branch; band!=0 -> 0x8533E |
| 0x8533E/0x84F02 | bfc/strb.w | band!=0: mctx+0x18D bit2 clear |
| 0x85344-0x8534E | ldr.w/ldr.w/ldrh/bl | **0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10))** - the 0x0127's own interval config (value 100 in the fire) |

## T5. The beacon-interval writer CA 0xF5A18 [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0xF5A1A/0xF5A1E | ldrb/cmp | u8(helper+2) <= 0xF else log+return |
| 0xF5A20/0xF5A24/0xF5A26 | ldrb/cmp/beq | u8(helper+3) == 2 else log+return |
| 0xF5A3C-0xF5A40 | ldrb/ldrb/bl | bandobj = 0xF4F48(u8(helper+0), u8(helper+1)) |
| 0xF5A48 | cbz r5 | interval == 0 -> log 0x5d0 + return |
| 0xF5A4A-0xF5A58 | ldr.w/add.w/ldr/bfi/str | **device word [u32(bandobj+0x2A8) + 0x80*idx + 0xC] \|= u16(interval)** |

## T6. The 0x0242 chain (worker 0x4C524 / pre-start 0x4C3FC / resolver 0x4AE7C / MAC start 0x4AF0C) [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0x4C526/0x4C52C | ldr.w/beq.w | bandobj = u32(ctx+0x4B8); 0 -> return |
| 0x4C534/0x4C53C | ldrb/tbb | subcmd = body[0] table branch |
| 0x4C5E2-0x4C5F0 | ldrb/cmp/orr/strb | subcmd 1 + body[2]==1: **state[0] \|= 1** (the run-state bit) |
| 0x4C5F4 | bl | 0x4C3FC(bandobj, 0) |
| 0x4C5FA/0x4C5FE | bl/cmp | 0x4AE7C again; NULL -> shared tail |
| 0x4C602/0x4C606 | ldrb/cmp | state[1] != 0 |
| 0x4C608/0x4C60C | ldrb/cmp/bne | mctx[0x0E] == 1 |
| 0x4C612 | bl | **0x4AF0C(bandobj, &state) - the MAC arm** |
| 0x4C618 | bl | 0x8F71C (post-start) |
| 0x4C404/0x4C40A/0x4C412 | ldrb.w/lsls/bmi | 0x4C3FC gate: state[0] bit0 must be 1 |
| 0x4C424/0x4C42C | ldrb.w/cbnz | 0x581C8(u8(bandobj+0xD6E)) gate |
| 0x4C438/0x4C440 | bl/beq | 0x4AE7C(bandobj); NULL -> failure |
| 0x4C446/0x4C448 | ldrb/strb | **state[4] = u8(resolved ctx) = 0 (the bound-VAP index)** |
| 0x4C498/0x4C49C/0x4C49E | ldr.w/ldr/cbz | reads u32(ctx+0x190) then u32(VAP+0x10); **0xFFFFFFFF passes the cbz** |
| 0x4C4A0-0x4C4C0 | ldrb/ldrb/add/udiv/lsl.w/strb | **state[7] = 2*(interval/(state[5]+state[6]))** |
| 0x4C4DA/0x4C4DC | movs/strb | state[1] = 1 |
| 0x4C4EA/0x4C4EE/0x4C4F0 | bl/movs/strb | failure: 0x4C3AC + **state[4] = 0xFF** |
| 0x4AE80-0x4AE86 | ldrb/cmp/bne | resolver: u8(bandobj+0x12) count == 1 |
| 0x4AE98 | bl | 0xBCD7E(entry0) |
| 0x4AEB0/0x4AEB4 | bl/cmp | 0x944DE == 1 (the RF-enable gate) |
| 0x4AEBE/0x4AEC2 | bl/cmp | 0x101890 == 1 (the RF programme) |
| 0x4AED4-0x4AEE0 | ldrb/cmp/bne/ldrb/subs/cmp/bhi | u8(ctx+4) == 2 AND mctx[0x0E] in {1,2,3} |
| 0x4AF2A/0x4AF2E | ldrb/beq.w | 0x4AF0C: state[1]==2 -> early-out |
| 0x4AF32/0x4AF36 | ldrb/beq.w | state[4]==0xFF -> refuse |
| 0x4AF72/0x4AF84 | str.w/str.w | 0x40114500 reset pulse 0x55/0xFF (literal [V]) |
| 0x4AF98 | beq | check 0x4011451C == 0xFF |
| 0x4AFB2-0x4AFD4 | orr/str x4 | **0x4010C220 \|= 1\|8\|0x20\|0x1000 = 0x1029** |
| 0x4AFF8/0x4AFFC | orr/str | 0x4011080C-family word (band1: 0x4011480C) \|= 1 |
| 0x4B008-0x4B012 | movs/movs/orrs/str | **0x40101220 \|= (band1 ? 1 : 2)** |
| 0x4B01A | bl | 0xF5C54(perlink) |
| 0x4B05C/0x4B05E | movs/strb | **state[1] = 2** |
| 0x4B060/0x4B062 | ldr/adds | u32(state+0x64) += 1 (the P9 counter) |

## T7. Field maps [V offsets, values V\*]

| object | field | width | writer(s) | fire value / note |
| --- | --- | ---: | --- | --- |
| per-link (ctx+0x4B0) | +0x6B8 | u32 ptr | 0x46596 | P14b target; fire probed +0xC00 record instead |
| | +0x6BC | u32 ptr | 0x46714 (aux from 0xEE394) | |
| | +0x6C0 | u32 ptr | 0x46590 | 92-B descriptor |
| | +0x6C4 | u16 | 0x46588 | = 16 |
| | +0x6C6 | u8 | 0x4659A | = 1 = "beacon state exists" |
| | +0x11D | u8 | boot | band select read by 0x4AF0C |
| VAP (ctx+0x190) | +0x10 | u32 | 0x0127 0x84F4A (conditional) | **0xFFFFFFFF in the fire - the staging did not survive** |
| | +0x14 | u32 | 0x0127 0x84F3C (conditional) | |
| | +0x24 | SSID slot | 0x0005 0x82878 | |
| | +0x58 | u8 flags | 0x0065 tail bit2 = band | |
| band run-state (bandobj+0x14D0) | +0 | state[0] | 0x0242 sync (|= 1) | bit0 = the 0x4C3FC gate |
| | +1 | state[1] | 0x4C3FC (=1) / 0x4AF0C (=2) | fire: 2 after the 0x0242 |
| | +4 | state[4] | 0x4C3FC only (0x4C448/0x4C4F0) | 0xFF after the 0x0065, 0x00 after the 0x0242 |
| | +5/+6/+7 | state[5..7] | 0x4C3FC (state[7] = TBTT divisor) | garbage divisor from 0xFFFFFFFF |
| | +0x64 | u32 counter | 0x4AF0C | 1 (one start, no cadence) |
| ctx helpers | +0x4AC | u32 ptr | boot (helper object) | 0x010067A8; build reads u8(*helper+2) |
| | +0x4A0 | u32 | 0x5F450 / 0x5E95C | template buffer; the 0x0065 tail's band-start gate |
| | +0x49C | u32 | 0x5F450 / 0x5E95C | template aux |
| | +0x4A6 | u16 | 0x5F450 | template length |
| | +0x4F7 | u8 | 0x5F450 | DTIM-1 |

## T8. The R5 fire verdict rows, re-explained [V decode + V\* fire]

| observation | this lane's reading |
| --- | --- |
| G12 pass (mctx[0x0E]=1) but state4=0xFF after the 0x0065 | the worker ran its AP branch (0x46418-0x4641A) but its own 0x4C3FC either never ran (0x5F450 returned 100/0x8B2D) or bailed at the state[0]-bit0 gate (state0 was 0x00) |
| state4=0x00 / state1=2 / counter=1 after the 0x0242 | the full sync path ran: state[0]\|=1 -> 0x4C3FC -> resolver OK -> state[4]=0 -> interval cbz PASSED with 0xFFFFFFFF -> state[1]=1 -> 0x4AF0C -> state[1]=2/counter=1/0x4010C220=0x1029 |
| P1 = 0x1039 | 0x1029 arm bits + bit4 self-test residue (macmask lane); the arm ran |
| vap+0x10 = 0xFFFFFFFF | the 0x0127 conditional store did not survive to the VAP the workers read |
| P14 zero at 0x4082ECD0.. | that phys range is the +0xC00 record (0x176618+0x6B8..); the 0x0065 writes ctx+0x4B0 = 0x175A18 (base+0x000) |
| P12 two-step 0x01004390 at 0x4082E8F0 | 0x176618+0x2D8 = a valid heap pointer - the probe base is internally consistent (repoint or second record, not a typo) |
| no 5200 beacon | stacked: interval lost (garbage 0xF5A18/state[7]), template possibly torn down by the second 0x0065 (0x5E95C), and the emission/cadence gates of ../wifi-beacon-driver-id unchanged |

## T9. Probes added by this lane (read-only; see FIRE-RECIPE R3)

| # | object | CA | phys | expect |
| ---: | --- | ---: | ---: | --- |
| G15 | u32[VAP+0x10] after the 0x0127 (VAP = u32(mctx+0x190)) | two-step | two-step | == beacon_interval (100) before the 0x0065 |
| G16 | u32(mctx+0x4B0) / u32(0x15FF70) pre-0x0065 | 0x119C08 / 0x15FF70 | 0x40819C08 / 0x40817F70 | equal and nonzero |
| G17 | u32(ctx+0x4A0)/u32(ctx+0x49C)/u16(ctx+0x4A6)/u8(ctx+0x4F7) | 0x119DF8/0x119DF4/0x119DFE/0x119E4F | 0x4081BDF8/0x4081BDF4/0x4081BDFE/0x4081BE4F | template live / failure mode |
| P14b | perlink+0x6B8/0x6C0/0x6C4/0x6C6 at ctx+0x4B0 (0x175A18) | 0x1760D0/0x1760D8/0x1760DC/0x1760DE | 0x4082E0D0/0x4082E0D8/0x4082E0DC/0x4082E0DE | nonzero/nonzero/16/1 |
| P16 | 0x40101220 bit0 | 0x40101220 | 0x404B9220 | 1 after the 0x0242's 0x4AF0C |
