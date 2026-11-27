# TABLES - the class-nibble gate, the dest0 record, the g1 routing, the probes

**Lane:** wifi-rx-class-gate. CA = file offset + 0x40000. Every row is asserted by
tools/wifi_rx_class_gate_re.py --selftest (34/34 PASS). Grades: [V] re-derived here,
[V*] committed earlier lane / bench, [I] inference, [U] needs a device read.

## T1 - the builder gate matrix (extends rxdisp2 T4 with the exact Gclass compare)

| # | CA | condition | on failure | counter |
| --- | ---: | --- | --- | --- |
| G1 | 0xB97EE | [chip+0x1A00] != 0 | log 0xA4E, return 0x8B2D | none |
| Gsel | 0xB9816-0xB9832 | fwd flag = bit6 u8[desc-0x1F]; class nibble = u8[desc-0x1D]>>4 | prep fail log 0xA5D | none |
| **Gclass** | **0xB9864-0xB9868** | **nibble == 3 (beq) OR nibble == 0 (cbz) -> drop-ALL** | log 0xA6A, free list, 0x8B2D | **none** |
| G4 | 0xB9A84 | u8[info+2] <= u16[info+0x11] | log 0x9A4 | none |
| G5 | 0xB9A8E | u8[chip+0x5E] selects the window family | - | none |
| G6 | 0xB9A9A / 0xB9B30 | info[4] in [0x1C,0xFE] ([chip+0x5E]==0 family) / [0x4D,0xFE] (else family) | logs 0x9F5/0x9EE | none |
| Gmgmt | 0xB9CFE | class nibble (rxinfo[8]&0xF0) == 0x10, i.e. == 1 | log 0x984, per-node | none |
| G7 | 0xBA134 | dest = 0xBC524(idx) != 0 | log 0x49F | none |
| G8 | 0xBA110 | frame_len+0x3C+0xC <= 0x680 | log 0x497 | band+0xCC5 (the ONLY cc5 site) |
| Gpost | 0xBA17A | post 0x102760 == 0 | log 0x4B3, free node | none |
| Gnotif | 0x1027FE | q0+0xC0 notifier NULL -> post returns 0 SILENTLY | message sits, no wake | none (no log!) |

## T2 - the dest0 record 0x171FB4 (static, written by the per-dest init 0x47DF8-0x47E70)

| off | value | meaning | grade |
| ---: | --- | --- | --- |
| +0x00 | **0x00000000** | the dest START index (sl = map[0x103FB8+0] = 0) - 0 is the programmed value, NOT a defect | [V] |
| +0x04 | 0x00103FB8 | the hcc map ([+8]=3 n_queues, [+0xC]=3 n_customers, [+0x10]=7 n_groups) | [V] |
| +0x08 | 0x00171B70 | the queue array (q0 = +0xE4*0) | [V] |
| +0x0C | 0x00171E1C | the customer array (customer0 = +0x68*0) | [V] |
| +0x10 | 0x00171F54 | the group array (g1 rec = +0xC*1) | [V] |
| +0x14 | (BSS 0) | skipped: the 4th per-dest offset == 3 (default) | [V] |

## T3 - g1 routing for a nibble-0 post (the whole post path)

| step | site | value |
| --- | ---: | --- |
| dest record | 0x10279A-0x1027AA | 0x171B6C + 0x448 + 0x18*0 = **0x171FB4** |
| group record | 0x102756 | [dest+0x10] + 0xC*1 = **0x171F60** |
| max id / item array / qidx | 0x10CF74+0xC | 40 / 0x1191B8 (fw) / **0** (g1 -> q0) |
| item[13].stats++ | 0x1027C4 | 0x1191B8 + 16*13 + 8 = **CA 0x179290** |
| queue | 0x1024DC | [dest+8] + 0xE4*0 = **q0 0x171B70** |
| list add | 0x1027EE | 0x102662(msg, q0+0x40), under lock q0+0xC |
| notifier | 0x1027FA-0x10280C | [q0+0xC0] = customer0 0x171E1C; +0x48=1; 0xC2A54(+4) |
| delivery | 0xC515F thread | "HCC TX Thread" -> ETE deposit -> d2h notify 6 (the working g1 id3 path) [V*] |

## T4 - the class-nibble provenance chain

| step | fact | grade |
| --- | --- | --- |
| builder read | u8[0x40CCE(frame)-0x1D]>>4 = high nibble of rxinfo[0x13] (slotbase+0x1F) | [V] |
| per-frame writer | none: machine census, no strb #0x1F site in the builder/decoder/producer/post/resolver | [V] |
| init template packer | 0x46FC0-0x4712A: [0x16FBB8+0x1F] = ubfx(u32[0x40000280+0x44], 12, 4) | [V] |
| config register | device-IO 0x400002C4 (RC config block, base 0x40000280) - the firmware only READS the block | [V] |
| host-side writer | the vendor .ko holds the window base 0x3B8000 but no literal for the register ([I]); our clean-room host never programs it -> reset default | [I] |
| the +0x1F byte stores this lane identified in real code | 0x45424 / 0x48A88 / 0x4B578 (band records), 0x4F668 (PPDU record), 0x47110 / 0x4758C (the init packers) - none is a pool-node writer | [V] |

## T5 - probe conversion table

| item | CA / fw | phys | BAR0 |
| --- | --- | --- | --- |
| dest0 record (6 words) | 0x171FB4 | 0x40829FB4 | 0x829FB4 |
| q0 record / +0x40 / +0x48 / +0xC0 | 0x171B70 | 0x40829B70 / B0 / B8 / 0x40829C30 | 0x829B70 / 0x829C30 |
| g1 group record | 0x171F60 | 0x40829F60 | 0x829F60 |
| g1 id13 item stats | 0x179290 | 0x40831290 | 0x831290 |
| band0 RX lists | 0x174F38 / 0x174FD8 | 0x4082CF38 / 0x4082CFD8 | 0x82CF38 / 0x82CFD8 |
| chip0+0x5E (G5) | 0x15CA66 | 0x40814A66 | 0x814A66 |
| P24 ladder | 0x1758B0.. | 0x4082D8B0.. | 0x82D8B0.. |
| template class byte | fw 0x16FBB8+0x1F | **0x40887BD7** | 0x887BD7 |
| class config register (W3) | 0x400002C4 | 0x403B82C4 | 0x3B82C4 |
| pool tables (live) | 0x1048C48 / 0x1042DE8 / 0x103B048 / 0x102ABA8 (strides 0x44/0x25C/0x324/0x684) | 0x4080C848.. (identity) | 0x80C848.. |

## T6 - the expected live values (the FIRE-RECIPE PASS criteria)

| read | expected |
| --- | --- |
| P-class-A template byte | the packed nibble itself (low half of the byte): **1 or 2 on stock; 0/3 = the missing field on our boot** |
| P-class-B live frame class byte | **high nibble** of u8[slotbase+0x1F] = 1 (mgmt) for the auth frames |
| P-dest0 | 0x00000000 0x00103FB8 0x00171B70 0x00171E1C 0x00171F54 0x00000000 |
| P-q0 | +8=1, +0xC0=0x00171E1C |
| P-g1 | 40 / 0x001191B8 / 0; item[13].stats moves only if the builder POSTS a g1 id13 |
| P24 | +0xCC0/+0xCC1 move, +0xCC5/+0xCCC/+0xCCD/+0xCCE stay 0 on a clean pass |
| PASS | host frames (g1 id13) > 0, page golden:1, mask 0 |

## T7 - provenance and grades

| item | source | grade |
| --- | --- | --- |
| Gclass compare, Gsel bytes, Gmgmt ==1 | this lane, 0xB9816-0xB98B2 / 0xB9CFE | [V] |
| dest0 record content + word0 = dest start | this lane, 0x47DF8-0x47E70 + the 0x103FB8 map | [V] |
| post-path failure surface S1-S8 | this lane, 0x102744-0x102818 | [V] |
| class source = 0x400002C4 bits 12-15, packer 0x46FC0 | this lane (literals + instructions) | [V] |
| no per-frame CPU writer | this lane (region census) | [V] |
| reset-default class on our boot | inference from the writer census + bench signature | [I] |
| live class byte / template value | bench read-only pass | [U] |

---

## T9 - CORRECTIONS (2026-11-28 12:40, classgate3 corrective lane; tool 49/49 PASS)

### T9a - the corrected provenance: chip-type 3 = our chip, efuse_chip_id 0x186

| step | fact | grade |
| --- | --- | --- |
| chip-type dispatch | 0x40D60: u8[u32[0x400002A8]] - {2,0x34}->1, {5,0x85}->2, else->3; our 0x186 -> u8 0x86 -> **type 3**; 0x470B4/0x470B6 sends every type != 1 to the 0x4752C variant | [V] |
| main-path class byte | [0x16FBB8+0x1F] = ubfx(u32[0x400002C4],12,4) @0x4710A-0x47110 - **chip-type 1 ONLY** | [V] |
| **variant class byte (OUR chip)** | [0x16FBB8+0x1F] = ubfx(u32[**0x400002CC**],**9,4**) @0x47586-0x4758C | [V] |
| variant fwd-flag byte | [0x16FBB8+0x1D] = ubfx(u32[0x400002CC],1,4) @0x475C4-0x475CA | [V] |
| pool field (ALL types) | [0x16FBB8+5] = ubfx(u32[0x400002C4],12,4) @0x46FF2-0x46FF8 = the slot's {class,flavor} byte; live 7 = {1,3} | [V] |
| template head | [0x16FBB8+0] = u8(efuse_chip_id) = 0x86 @0x46F88-0x46F8A; the 0x723CE gate returns 0 iff that byte is non-zero (reads u8[0x16FBB8] via the 0x723E4 literal) | [V] |

### T9b - the live 0x7298 per-bit semantics (set bits {3,4,7,9,12,13,14}; bit 11 NOT set)

| bits | live nibble | template field | a flip changes |
| --- | --- | --- | --- |
| 0-3 | 8 | +1 (slot+1) | slot header byte 1 |
| 4-7 | 9 | +2 (slot+2) | slot header byte 2 |
| 8-11 | 2 | +0x15 = rxinfo[9] (ALL types); +0x27 = rxinfo[0x1B] (type-1 only) | rxinfo nibbles |
| 12-15 | 7 | +5 = slot+5 = pool {class,flavor} = {1,3} (ALL types); the class byte ONLY on type-1 | bit12=class, bits13-14=flavor (flavor 3 = pool 0x102ABA8/0x684, the 0x680-cap pool) |

### T9c - the corrected probe conversions

| item | CA / fw | phys | BAR0 | live |
| --- | --- | --- | --- | --- |
| 0x400002C4 (template+1/+2/+5/+0x15 source) | 0x400002C4 | 0x403B82C4 | 0x3B82C4 | **0x7298** (RC CONFIG block read is safe) |
| **the class word (P-class-A2, DECISIVE)** | 0x400002CC | **0x403B82CC** | 0x3B82CC | **[U] unread - read first** |
| chip-type word | 0x400002A8 | 0x403B82A8 | 0x3B82A8 | 0x186 (stock log) |
| template class byte (identity) | fw 0x16FBB8+0x1F | **0x40827BD7** | 0x827BD7 | [U] unread |
| template byte - fold (FALSIFIED) | fw 0x16FBB8+0x60000+0x1F | 0x40887BD7 | 0x887BD7 | 0xff (0xffffffff = unmapped) |

### T9d - the corrected W3

```
NOT AUTHORIZED (never fire):
  u32 0x00001000 -> phys 0x403B82C4    (the original W3: clears bits 3/4/7/9/13/14
                                        AND targets a non-class field on chip-type 3)
  u32 0x00001298 -> phys 0x403B82C4    (the mission's RMW: arithmetic right, but bits
                                        12-15 are the pool {class,flavor} field on ALL
                                        chips - it would flip flavor 3->0 and leave the
                                        class byte untouched)
THE corrected W3 (approval-gated, write-only, never read back):
  read  u32 @ phys 0x403B82CC          (P-class-A2: class nibble = (v>>9)&0xF)
  if the nibble != 1:
  write u32 (v & ~0x1E00) | 0x0200 -> phys 0x403B82CC
        (bits 9-12 = 1 = the mgmt-pass class nibble; bits 1-4 - the fwd-flag
         source - and every other field preserved)
```

### T9e - the dest0 record (live-confirmed, correcting the original +0x14 row)

| off | value | meaning | grade |
| ---: | --- | --- | --- |
| +0x14 | **0x00171FA8** | instance+4*(0+0x10F): the 4th per-dest offset is 0 (0x47E02-0x47E0C), so 0x47E64-0x47E70 STORES (0x47E66 skips only when the offset == 3); 0x171FA8 = the group-array end (0x171F54 + 7*0xC) - the live classgate-pass value, NOT "BSS 0, skipped" | [V] |
