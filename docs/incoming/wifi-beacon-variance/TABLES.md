# TABLES - wifi-beacon-variance: the pinned addresses, the per-boot matrix, the gate mapping

Grades: **[V]** re-derived here from the committed lanes + the pinned firmware;
**[V\*]** bench-measured (ledger/box-state); **[I]** inference; **[U]** needs a
device read.

Address convention (committed lanes, re-derived here):
**CA = firmware CPU address** (file offset + 0x40000). Host read paths:
**firmware-RAM phys = `0x406B8000 + CA`**; **device-IO phys = `0x403B8000 + CA`**
(CA is the absolute `0x40xxxxxx` value). `bar0read <host-phys>` is the
committed PROT_READ-only helper (`../wifi-bench-tooling/tools/bar0read.c`).
Never write CA `0x400392F0`; never read the RC misc window
`0x10161000..0x1016ffff`.

## T1. The fixed boot-table anchors (same on every boot) [V\*]

| object | CA | host phys | note |
| --- | ---: | ---: | --- |
| module ctx slot 0 (`mctx`) | 0x00119758 | 0x407D1758 | boot table 0x119758 + k*0xB40 |
| band0 band object | 0x0015CA08 | 0x40814A08 | CA 0xA4FC8(0,0); **0x15E570 is band1** |
| band1 band object | 0x0015E570 | 0x40816570 | - |
| band0 per-link (default) | 0x00174BF0 | 0x4082CBF0 | the 0x0064 bind publish word |
| band1 per-link (default) | 0x00175A18 | 0x4082DA18 | the R5 fire's value |

## T2. The module-ctx words (the probe pack's A-pack) [V + V\*]

| # | word | CA | host phys | decode |
| ---: | --- | ---: | ---: | --- |
| A1 | mctx+0x04 | 0x0011975C | 0x407D175C | type byte0: **2 = AP** |
| A2 | mctx+0x0C | 0x00119764 | 0x407D1764 | byte2 = mctx[0x0E] (G12; **1** after a 0x0065) |
| A3 | mctx+0x10 | 0x00119768 | 0x407D1768 | ch / band / field / valid (the EDCA boot: 0x05000006 = ch6 band0 valid5) |
| A4 | mctx+0x190 | 0x001198E8 | 0x407D18E8 | the VAP pointer (**stable 0x01010F18**; outside the host FW-RAM window) |
| A5 | mctx+0x4B0 | 0x00119C08 | 0x407D1C08 | the per-link (G16 pre; band0 0x00174BF0 / band1 0x00175A18) |
| A6 | mctx+0x4B4 | 0x00119C0C | 0x407D1C0C | the bank context (the 0x0064 writes the same published word) |
| A7 | mctx+0x4B8 | 0x00119C10 | 0x407D1C10 | the band object (band0 0x15CA08 / band1 0x15E570) |
| A8 | mctx+0x440 | 0x00119B98 | 0x407D1B98 | byte0 = b440 (the band-1 RF-programme enable, G9) |
| A9 | mctx+0x49C/0x4A0/0x4A6/0x4F7 | 0x00119BF4.. | 0x407D1BF4.. | the template slots (G17): p49c / p4a0 / p4a6 (u16) / p4f7 |
| A10 | mctx+0x4AC | 0x00119C04 | 0x407D1C04 | the start helper (expect 0x010067A8) |

## T3. The band object (B-pack) [V + V\*]

phys = 0x406B8000 + u32(mctx+0x4B8) + off (band0 base = 0x40814A08,
band1 base = 0x40816570).

| # | field | off | host phys band0 | expect |
| ---: | --- | ---: | ---: | --- |
| B1 | publish word | +0x1A00 | 0x40816408 | nonzero and **equal to the per-link**; 0 = the 0x0064 bind did not run |
| B2 | VAP-list count byte | +0x12 (byte2) | 0x40814A1A | 1 |
| B3 | run-state state[0..3] | +0x14D0 | 0x40815ED8 | state[1]==2 = the CA 0x4AF0C arm ran (ledger: the band0 state @0x40815ED8) |
| B4 | state[4] | +0x14D4 (byte0) | 0x40815EDC | 0x00 = the 0x4C3FC pre-start bound this VAP; 0xFF = it never ran |
| B5 | counter | +0x64 (byte0) | 0x40814A6C | 1 after the 0x0242 arm |
| B6 | interval mirror | +0xDB8 | 0x408157C0 | 100 = the vendor 0x0006 worker wrote it (G15c) |
| B7 | band-id gate | +0xD6E (byte2) | 0x40815776 | 0 = the 0x581C8 gate passes |
| B8 | band-up flag | +0xEC8 (byte0) | 0x408158D0 | 1 = normal (G11) |
| B9 | SMAC status window ptr | +0x2A0 | 0x40814CA8 | 0x40042000 band0 / 0x40062000 band1 (boot value) |
| B10 | device-word base ptr | +0x2A8 | 0x40814CB0 | the 0xF5A18 device-word base |
| B11 | common-timer counter | +0xCB9 (byte1) | 0x408156C1 | wrapping byte; sample twice for the fire rate |
| B12 | event-processor counter | +0xCC2 (byte2) | 0x408156CA | - |

## T4. The per-link beacon state (C-pack) [V + V\*]

phys = 0x406B8000 + u32(mctx+0x4B0) + off (band0 base = 0x4082CBF0).

| # | field | off | expect |
| ---: | --- | ---: | --- |
| C1 | frame buffer | +0x6B8 | nonzero (the 0x0065 built it) |
| C2 | descriptor | +0x6C0 | nonzero |
| C3 | +0x6C4 / +0x6C6 | +0x6C4 | u16 = **16**, u8 = **1** ("the beacon state exists") |
| C4 | aux | +0x6BC | the 0xEE394 publish |
| C5 | band byte | +0x11D (byte1) | 0 for the 2.4 link |
| C6 | per-slot arm record | +0x2B8 | the sub-3 stage record pointer |
| C7 | +0xC00 record | +0xC00 | the R5 fire's P14c compare record (should stay empty on a fresh boot) |

## T5. The band arm words (D-pack, device IO) [V + V\*]

| # | register | CA | host phys | expect |
| ---: | --- | ---: | ---: | --- |
| D1 | band0 MAC enable | 0x40108214 | 0x404C0214 | **0x0000000F** after the CA 0x4AF0C arm |
| D2 | band0 MAC-start bit | 0x4011080C | 0x404C880C | bit0 = 1 |
| D3 | band0 TRX config | 0x4010820C | 0x404C020C | the CA 0x9F628 PHY config word (value [U]) |
| D4 | band0 self-test readback | 0x40108228 | 0x404C0228 | low12 = 0xF00 |
| D5 | band0 reset-pulse readbacks | 0x4011051C/0x40110520 | 0x404C851C/0x404C8520 | 0xFF / 0xFF |
| D6 | band1 control arm | 0x4010C220 | 0x404C4220 | 0x1039 = healthy (the P1 control) |
| D7 | band1 MAC block | 0x40114548 | 0x404CC548 | 0x6101 = the init-table value |
| D8 | band1 TRX triplet | 0x4010E150/54/58 | 0x404C6150/54/58 | 0x33/0xFF/0xFF = enabled |
| D9 | run/resume word | 0x40101220 | 0x404B9220 | bit1 = band0 resume, bit0 = band1 (**the createland pass: 0x0b**) |
| D10 | suspend word | 0x40101208 | 0x404B9208 | 2.4 GHz bits 2/8 clear |

The D1/D2/D5 addresses are the band-0 instances of the
[../wifi-fw-macair/TABLES.md](../wifi-fw-macair/TABLES.md) band-symmetric
start/disable pair (CA 0x4AF0C / 0xBE294); D3 is the band-0 TRX config the
PHY config CA 0x9F628 writes. The D6-D8 band-1 controls are the values the
5 GHz fires already read.

## T5b. The C2 context-create frame and the band VAP list [V + V\*]

The boot ladder's `h2d_ctx_create` (the C2) is itself a **key-0x0064** g0-id1
config event (the ordered precondition of the TXQ sync). Its wire body is
built by `h2d_send_logic.c` `h2d_build_ctx_create()`:

| data byte | value | firmware consumer |
| ---: | ---: | --- |
| [0] | ctx type 1/2/3 (the ladder uses 1) | create helper CA 0xFE6BC type gate -> creates the module ctx (`ctx[4]` = the type) |
| [1] | vap 4 (`H2D_CTX_VAP`) | parent ctx lookup (`0xFE578(0, body[1])`) |
| [4] | user 4 (`H2D_CTX_USER`) | created module index; **appended to the band VAP list** |
| [0x11] | 0 | helper flag |
| [0x12] | **the band selector** (0 = 2.4 GHz, 1 = 5 GHz; new `ctx_create_band`) | CA 0x44B6C -> CA 0xA4FC8 -> the band object the module binds to |

The key-0x0064 worker CA 0x449E4 (after the create and the published-word bind
gate at CA 0x44B76): stores ctx+0x4B0/+0x4B4/+0x4B8 (CA 0x44BBC-0x44BC6), then
appends the band VAP list:

| CA | instruction | meaning |
| ---: | --- | --- |
| 0x44BF8 | `ldrb r3,[bandobj,#0x12]` | the list count (must be <= 0x11) |
| 0x44C24 | `strb r3+1,[bandobj,#0x12]` | **count+1** |
| 0x44C28 | `strb body[4],[bandobj,count]` | **bandobj[count] = body[4]** (the created module) |
| 0x44C2C-0x44C32 | type==1 only | the separate +0x13 count |

The band-VAP resolver CA 0x4AE7C (**the green_ap pre-start gate**) returns 0
unless `u8[bandobj+0x12] == 1`; with the C2's historic band 0 the first fire
block read `count=2, entry0=4` on 3/3 boots (the C2 entry 4 + the AP start's
entry 0) and G2 refused. `ctx_create_band=1` moves the C2 entry to the 5 GHz
list, leaving the 2.4 GHz list at count=1/entry0=0 for the single gated VAP
add.

## T6. The G15c interval gate - host-phys correction [V arithmetic]

RUNBOOK-0065FIX3's probe table lists `G15c u32[band+0xDB8]` at host phys
`0x40817F28`. That is the phys of CPU `0x15FF28`; the field is at
**bandobj 0x15E570 + 0xDB8 = CPU 0x15F328** -> **host phys 0x40813328**
(0x406B8000 + 0x15F328). `0x40817F28` is a typo, not a second record:
`0x406B8000 + 0x15FF28 = 0x40817F28`, and CPU 0x15FF70 (the band-1 publish
word) is 0x40817F70 - the runbook's G16a row is correct. The driver's own
G15c read uses the live bandobj pointer, so it reads 0x40813328; a manual
`bar0read` must use that address. Band0's mirror is CPU 0x15CA08 + 0xDB8 =
0x15D7C0 -> phys **0x408157C0**.

## T7. The per-boot matrix (compact; full table in REPORT §1)

| boot | fw/module | page/mask | AP-ENABLED | scan | key datum |
| --- | --- | --- | --- | ---: | --- |
| AX-1 / AX re-verify | PD4 HE | golden/0 | yes | 1 | HE IEs on air |
| EDCA baseline | fc674e57 | golden/0 | yes | 1 | 5-step plan; perlink 0x174BF0, bandobj 0x15CA08 |
| F1-nibble-clean / classgate / W3 | image-3 | golden/0 | yes | 1 | - |
| PD5 / PD5B / PD9 verdict / PD11 #2 | PD5/PD5B/PD9/PD11 + 68p | golden/0 | yes | 1 | - |
| createland pass | image-3 | golden/0 | yes | **0** | **CB9 9/s, 0x40101220 = 0x0b** |
| PD9 #1 / PD11 #1 / PD5C #1 | PD9/PD11/PD5C + 68p | golden/0 | yes | **0** | the classifier's target |
| PD8 #1 / PD8B #1 | PD8/PD8B | **degraded** | no | - | a different class (boot variance) |

## T8. The lane's gate mapping (the patch) [V]

| change | file | gate/behaviour |
| --- | --- | --- |
| the gated 0x0065 posts for bands 0 and 1 | hi5622_vap_start_g0.c `_plan` | `post = (vap_start_g0 == 1)` |
| the plan carries the band; body[2] = the plan's band | hi5622_vap_start_g0.{c,h} | a 2.4 start never writes band 1 into mctx[0x11] |
| G8 band consistency; G9/G11/G13 band-1-only | hi5622_vap_start_g0.c `_precheck`/`_verdict` | band 0: G2/G3/G4/G5/G7/G8/G10/G16 hard, G9/G11/G13 evidence |
| the 0x0242 green_ap posts for bands 0 and 1 | hi5622_band_start.c `_plan` | `post = (band_start == 1)` |
| G16 pre uses `u32(bandobj+0x1A00)` | hi5622_scan.c | band 0 0x15E408 / band 1 0x15FF70 |
| the band-arm evidence line | hi5622_scan.c | D1-D10 in the boot's dmesg |
| everything else | unchanged | G15c/G19c/G16 post/G17/G12/single-post |

## T9. The verdict table (the probe pack and the fire dmesg share it)

| F-pack observation | class | next |
| --- | --- | --- |
| C3 +0x6C6 = 0 (or A5 per-link = 0) | **B** - beacon state absent | the beaconvar2g G16 gates refuse the start with the values; if M1 is also suspected, the green_ap test still cannot run without the state |
| C3 = 16/1 but B3 state[1] != 2 or D1 != 0xF | **A** - state present, MAC not armed | the green_ap (0x0242) is the missing step -> fire beaconvar2g |
| C3 = 16/1, B3 state[1]=2, D1=0xF, B6=100, no BSS | **C** - host state complete, no emission | the firmware emission band (the macair B1-B4 probes + the UART log ids) |
| BSS seen | beaconing datum | record; the classifier is for the non-beaconing boots |
