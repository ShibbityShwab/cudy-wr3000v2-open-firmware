# PROBES - the read-only beacon-driver differential (P1-P5)

All addresses are host phys (device IO phys = CA + 0x3B8000; firmware RAM
phys = 0x40000000 + CA + 0x6B8000). Regenerate with
`tools/wifi_beacon_driver_id_re.py --probes`. Band objects: band0 0x174BF0,
band1 0x175A18; chips: band0 0x15CA08, band1 0x15E570. Note: chip1+0x14D0 =
the bench's known "band-1 run-state" word (0x40817A40, read 0x01000219 in the
R4b fire) - P3 reads its band0 twin for the first time.

## P1 - the discriminator gate words (one read each, u16/u32)

| CA | phys | name | band0 want | band1 want |
| --- | ---: | --- | --- | --- |
| 0x40101220 | 0x404B9220 | beacon/MAC running (bit1 band0 / bit0 band1) | bit1 = 1 | bit0 = **0** (the delta) |
| 0x40101208 | 0x404B9208 | suspend gates (2.4G 0x2\|0x8, 5G 0x1\|0x4) | 0 | any (bit0/bit2) |
| 0x40108214 | 0x404C0214 | band0 MAC enable | 0xF | - |
| 0x4010C220 | 0x404C4220 | band1 SMAC enable | - | 0x1039 |
| 0x4011080C | 0x404C880C | band0 MAC-start bit | bit0=1 | - |
| 0x4011480C | 0x404CC80C | band1 MAC-start bit | - | bit0=1 |
| 0x4010E150/54/58 | 0x404C6150/54/58 | band1 TRX triple | - | 0x33 / 0xFF / 0xFF |

## P2 - per-band timer liveness (sample twice, ~300 ms apart)

| item | band0 phys | band1 phys |
| --- | ---: | ---: |
| obj+0xCB9 (byte; the fire counter, wrapping) | 0x4082D8A9 | 0x4082E6D1 |
| timer ring u16 [[obj+0x2BC]+0x2B8] | 0x4040A2B8 | 0x4042A2B8 |
| status u32 [[obj+0x2A0]+0xE8] | 0x403FA0E8 | 0x4041A0E8 |
| mask/ack u32 [[obj+0x2A0]+0xE4] | 0x403FA0E4 | 0x4041A0E4 |
| event word u32 [[obj+0x2BC]+0x2C0] | 0x4040A2C0 | 0x4042A2C0 |
| obj+0xCB8 / obj+0xCC2 | 0x4082D8A8 / 0x4082D8B2 | 0x4082E6D0 / 0x4082E6DA |

Expected: band0 CB9 advances (cadence rate = beacon interval ~100 ms -> ~10
fires between samples), ring u16 carries the fired-slot bitmap, band1 all
static at 0.

## P3 - the band state machines and dispatch state

| item | band0 phys | band1 phys |
| --- | ---: | ---: |
| state struct chip+0x14D0 bytes 0..0xD | 0x40815ED8 | 0x40817A40 |
| state timer node +0x10 (deadline u64 + next) | 0x40815EE8 | 0x40817A50 |
| [obj+0xC8C] callback | 0x4082D87C | 0x4082E6A4 |
| [obj+0xCA0]/[+0xCA4]/[+0xC90] | 0x4082D890/94/80 | 0x4082E6B8/BC/A8 |
| 16-slot table obj+0x150..0x18C | 0x4082CD40 | 0x4082DB68 |
| wheel head [0x117C00+0x3D8] | 0x407CFFD8 (shared) | - |
| wheel service [0x117C00+0xEEC] | 0x407D0AEC (shared) | - |

Expected: band0 state[1] cycles 0->3->0 across samples, the wheel head ==
band0 state+0x10 (0x15DEE0), band1 state static (it read 0x01000219 on the
R4b boot: state[1]=2 = post-start).

## P4 - the per-band MAC blocks (hardware TBTT + init markers)

| CA | phys | want |
| --- | ---: | --- |
| 0x40110548 / 0x4011054C | 0x404C8548/4C | band0 0x0101 / 0x0101 |
| 0x40114548 / 0x4011454C | 0x404CC548/4C | band1 0x6101 / 0x6101 |
| 0x40110588 / 0x40114588 | 0x404C8588 / 0x404CC588 | 0x33/0x22 vs 0x35/0x24 (band markers) |

Optionally double-sample the whole 0x40110xxx block to find the MAC-internal
TBTT interval counter (the one open register identity, REPORT §9).

## P5 - the alternate TBTT/latch window (expect identical to band0)

0x40101584/88/94/9C/A4/A8/AC, 0x401015CC (phys 0x404B95xx), 0x400024B0
(phys 0x403BA4B0). Want: TBTT block all-zero, latch pair 0 / 0x64 - identical
on both bands, proving (again) that these are not the cadence.

## Control rung (no register read needed)

Count the D2H **g2/id9** messages (hdr[6]=9, one per common-timer fire) and
**g2/id6** (event processor) in the host dmesg/trace while band0 beacons:
id9 present on band0 and absent for band1 confirms the D1 delta without a
single register read. (The bit8 ISR posts g2/id0x23 and the IRQ-61 handler
g2/id0x25 - do not confuse them with id9.)

## Safety

Read-only loads only. Never write CA 0x400392F0. Never read the RC misc
window 0x10160000..0x1016FFFF. Do not write 0x40101220/0x40101208: the host
write is dropped by the device (R1 fire) and a retry is a wasted risk. One
coherent boot per tuple; band0 must be beaconing for the differential to be
meaningful.
