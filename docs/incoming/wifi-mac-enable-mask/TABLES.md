# TABLES - lane wifi-mac-enable-mask (task-221 follow-up)

All firmware addresses are CPU addresses in the project's image-linear
convention: **CPU = file offset + 0x40000** of the pinned FIRMWARE.bin
(928,920 B, sha256 7fc87e20...311b). Host read paths:
**firmware RAM phys = 0x40000000 + (CPU + 0x6B8000)**;
**device IO phys = CPU + 0x3B8000**. Everything here is re-derived by
tools/fw_mac_enable_mask_re.py --selftest (83/83 PASS) from the local
artifacts; no vendor byte is stored in this repository.

Grades: **[V]** re-derived by the committed tool; **[V\*]** measured by a
committed lane/Lead; **[I]** inference; **[U]** needs a device read.

## T1. The per-band MAC IRQ register map [V]

| role | band0 (MAC0 @ 0x40108000) | band1 (SMAC @ 0x4010C000) |
| --- | --- | --- |
| enable word (P8/P9) | 0x40108214 | 0x4010C220 |
| config words (field-written) | 0x4010820C (field[5..8]) | 0x4010C204 (field[0..4]), 0x4010C208/0x4010C20C (field[4..7]), 0x4010C210 (field[5..8]); 0x4010C200 also TRX-worker target |
| readback mirrors (self-test) | 0x40108228/0x4010822C = mask << 8 | 0x4010C238 = mask; 0x4010C23C = mask & 0x3F |
| route A (boot-zeroed) | 0x401082A0 | 0x4010C2AC |
| route B (boot: bit0 == 0) | 0x401082E8 | 0x4010C2F4 |
| event cfg (boot: 3 / 1 / 1) | 0x40108600 / 0x4010860C / 0x40108610 | 0x4010C600 / 0x4010C60C / 0x4010C610 |
| MAC start latch | 0x4011080C | 0x4011480C |

## T2. Writer inventory of the two enable words [V]

| register | site | owner | effect |
| --- | ---: | --- | --- |
| 0x4010C220 | 0x4AFB2/BC/C6/D0 | start CA 0x4AF0C | OR 1 \| 8 \| 0x20 \| 0x1000 = **0x1029** |
| 0x4010C220 | 0xBE2B6/C0/CA/D4 | stop CA 0xBE294 | clear 1 \| 8 \| 0x20 \| 0x1000 |
| 0x4010C220 | 0xD9606..0xD9646 | SMAC self-test CA 0xD9604 | walk 0x10,0x18,0x38,0x1038,**0x1039** (left set) |
| 0x4010C220 | 0xE85CE | TRX worker CA 0xE8520 | band0-enable path: = body[2] |
| 0x40108214 | 0x4B0C8/D2/DC/E6 | start CA 0x4AF0C | OR 1 \| 2 \| 4 \| 8 = **0x0F** |
| 0x40108214 | 0xBE30C/16/20/2A | stop CA 0xBE294 | clear 1 \| 2 \| 4 \| 8 |
| 0x40108214 | 0xD973C..0xD9770 | MAC0 self-test CA 0xD973C | walk 4,5,7,**0xF** (left set) |
| 0x40108214 | 0xE856E | TRX worker CA 0xE8520 | band0-disable path: = 0 |

**Bit4 (0x10) of 0x4010C220 is written ONLY by the SMAC self-test** (first
walk value, 0xD9606/0xD960E). Start never ORs it, stop never clears it.

## T3. The two self-test helpers [V]

| | SMAC check CA 0xD9604 (band1) | MAC0 check CA 0xD973C (band0) |
| --- | --- | --- |
| register | 0x4010C220 (lit CA 0xD967C) | 0x40108214 (lit CA 0xD97AC) |
| walk | 0x10, 0x18, 0x38, 0x1038, 0x1039 | 4, 5, 7, 0xF |
| bit order | 4, 3, 5, 12, 0 | 2, 0, 1, 3 |
| final (left in register) | 0x1039 | 0xF |
| verify A | 0x4010C238 u16 == 0x1039 (cmp 0xD9658, err 0x2FE) | 0x40108228 bits[0:12] == 0xF00 (0xD9780, err 0x28F) |
| verify B | 0x4010C23C u16 == 0x39 (cmp 0xD9670, err 0x305) | 0x4010822C bits[0:12] == 0xF00 (0xD979C, err 0x296) |
| bit never touched | bit2 (0x4) | bit4 (0x10) |

## T4. Boot init CA 0xD1B68 - IRQ-block programming, then both self-tests [V]

| site | register | effect |
| ---: | --- | --- |
| 0xD1BBC | 0x4011080C | = 5 |
| 0xD1BC6 | 0x4011480C | = 5 |
| 0xD1BCC | 0x40002218 | = 1 |
| 0xD1BDA | 0x40002260 | u16 == 0x1F8 else log err 0x340 |
| 0xD1C38 | 0x4000221C | u16 == 0x78 else log err 0x347 |
| 0xD1C48 | 0x401082A0 | = 0 |
| 0xD1C4E | 0x4010C2AC | = 0 |
| 0xD1C5A | 0x401082E8 | bit0 == 0 else err 0x35D |
| 0xD1C68 | 0x4010C2F4 | bit0 == 0 else err 0x364 |
| 0xD1C76 | 0x40108600 | = 3 |
| 0xD1C7C | 0x4010C600 | = 3 |
| 0xD1C82 | 0x4010860C | = 1 (healthy path) |
| 0xD1C88 | 0x40108610 | = 1 |
| 0xD1C8E | 0x4010C60C | = 1 |
| 0xD1C94 | 0x4010C610 | = 1 |
| 0xD1C98 | call | 0xD97BC (band0 reset) |
| 0xD1C9C | call | 0xD973C (MAC0 check -> 0x40108214 = 0xF) |
| 0xD1CA0 | call | 0xD968C (band1 reset) |
| 0xD1CA4 | call | **0xD9604 (SMAC check -> 0x4010C220 = 0x1039)** |

Both checks run on the healthy init path **before** the per-band loop and
independently of the chip-type check -> P8 = 0x0F and P9 = 0x1039 are the
guaranteed boot values (start ORs 0xF/0x1029 on top: no change).

## T5. TRX worker CA 0xE8520 - crossed-band paths [V]

| path | gate | effect |
| --- | --- | --- |
| band1 enable | body[+0xA]==1, on!=0 | 0xD968C + **0xD9604** (0xE85B0/0xE85B4); INTC 0x40002268 = 0x3F, 0x40002264 = 0x30 |
| band1 disable | body[+0xA]==1, on==0 | 0xD97BC + 0xD973C (0xE854C/0xE8550) - the **band0** pair; INTC 0x3F/0xC |
| band0 enable | body[+0xA]!=1, on!=0 | body[2] -> 0x40114500, 0x4010C200, **0x4010C220** (0xE85C2/0xE85C8/0xE85CE); INTC body[2]/0x30 |
| band0 disable | body[+0xA]!=1, on==0 | 0 -> 0x40110500, 0x4010820C, 0x40108214 (0xE8560/0xE8568/0xE856E); INTC 0/0xC |

## T6. Both-band IRQ config fn CA 0x9F2C4 -> RAM table 0x16EC48 [V]

Source bytes (runtime RAM, read them live): u8[0x16EC48 + 0xF73..0xF9B],
distributed by the field writer 0xD986C(reg, pos, width, value). All 26 rows
are asserted by the tool (literal + call site + source byte + pos/width).

| site | register | source byte | field |
| ---: | --- | --- | --- |
| 0x9F542 | 0x40110534 | +0xF73 | [6..9] |
| 0x9F54E | 0x40110524 | +0xF76 | [6..9] |
| 0x9F55A | 0x4011052C | +0xF77 | [6..9] |
| 0x9F566 | 0x4011053C | +0xF98 | [6..9] |
| 0x9F572 | 0x40110528 | +0xF78 | [6..9] |
| 0x9F57E | 0x40110538 | +0xF78 | [6..9] |
| 0x9F58A | 0x4011452C | +0xF74 | [6..9] |
| 0x9F596 | 0x4011453C | +0xF8B | [6..9] |
| 0x9F5A2 | 0x40114528 | +0xF75 | [6..9] |
| 0x9F5AE | 0x40114538 | +0xF8F | [6..9] |
| 0x9F5C2 | 0x40110530 | +0xF8C | [6..9] |
| 0x9F5CE | 0x40110540 | +0xF8D | [6..9] |
| 0x9F5DA | 0x40114524 | +0xF8A | [6..9] |
| 0x9F5E6 | 0x40114534 | +0xF99 | [6..9] |
| 0x9F5F2 | 0x40114530 | +0xF8E | [6..9] |
| 0x9F5FE | 0x40114540 | +0xF8F | [6..9] |
| 0x9F612 | 0x40110538 | +0xF9A | [6..9] |
| 0x9F61E | 0x40114540 | +0xF9B | [6..9] |
| 0x9F62A | 0x4010820C | +0xF7E | [5..8] |
| 0x9F636 | 0x4010C210 | +0xF83 | [5..8] |
| 0x9F642 | 0x4010C208 | +0xF85 | [4..7] |
| 0x9F64E | 0x4010C20C | +0xF97 | [4..7] |
| 0x9F65A | 0x4010C204 | +0xF86 | [0..4] |
| 0x9F666 | 0x40003274 | +0xF84 | [4..7] |
| 0x9F672 | 0x4000327C | +0xF87 | [0..4] |
| 0x9F67E | 0x40003418 | +0xF88 | [7..11] |

## T7. INTC ids and the RX-complete producer [V, ../wifi-rx-smac-complete]

| element | value |
| --- | --- |
| band0 IRQs | 47, 49, 50, 51, 52, 82, 83, 59 |
| band1 IRQs | 53, 55, 56, 57, 58, 84, 85, 60 |
| RX-complete | IRQ 49 (band0) / 55 (band1) -> body 0xB53A4 |
| producer gate | `[[band_obj+0x2A0]]+0xE8` bit2 SET -> return (0xB53B2/0xB53B4) |
| producer ack | 4 -> `[[band_obj+0x2A0]]+0xE4` (0xB53F8) |
| INTC enable | 0xC6FF4 W1S 1<<(irq&31) at 0x40161100 + (irq>>5)*4 |
| dispatch | 0xC2EFC reads 0x4016010C; handler [0x17D398+0x98+4*id]; ack 0x40160110 |

## T8. The asymmetry arithmetic [V]

| fact | check |
| --- | --- |
| 0x1039 == 0x1029 \| 0x10 | bit4 is the ONLY delta |
| 0x1029 bits | {0, 3, 5, 12} |
| 0x1039 bits | {0, 3, 4, 5, 12} |
| 0x0F bits | {0, 1, 2, 3} |
| band1 walk covers | exactly {0, 3, 4, 5, 12} |
| band0 walk covers | exactly {0, 1, 2, 3} |
| healthy-boot P8 | 0xF \| 0xF = 0x0F |
| healthy-boot P9 | 0x1039 \| 0x1029 = 0x1039 |

## T9. Negative results [V]

* No pc-relative literal writer of 0x4010C220/0x40108214 exists outside
  {start, stop, self-test, TRX worker} (image-wide scan).
* Neither config word 0x4010820C/0x4010C200..0x4010C210 is read by any ISR
  body at runtime (only field-writes + write-back reads) - they are not
  "status" words.
* The readback mirrors 0x4010C238/0x4010C23C/0x40108228/0x4010822C are
  read only by the self-tests.
* The enable-bit -> INTC-id map is not encoded in the image ([U], hardware
  + the runtime RAM table).

## T10. Reproduction

| mode | output |
| --- | --- |
| `--selftest` | 83 assertions over every table/constant above; exit 0 PASS |
| `--decode` | register map, self-test walks, writer call chains, verdict |
| `--tables` | T1-T9 with sites and values |
| `--probes` | the R-pack with CA/BAR0/phys and expected values |
