# TABLES - wifi-5g-tbtt pins, the per-link control block, writers/readers, host windows, probe phys

All `[V]` rows are re-derived from the pinned image by
[`tools/wifi_5g_tbtt_re.py`](tools/wifi_5g_tbtt_re.py) (`--selftest`
**107/107 PASS**, [evidence/selftest.txt](evidence/selftest.txt)).
**CA = file offset + 0x40000**; host phys = `0x40000000 + BAR0 offset`.

## T1 - pins

| item | value |
| --- | --- |
| vendor image | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` |
| length / sha256 | 928,920 B / `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| disassembler | capstone 5.0.7 (Thumb) via `.provision-venv/bin/python` |
| table base CA / stride | `0x00416480` / `0x118` (2 entries) |
| table count vs literals | the image contains the word `0x00416480` exactly 4 times: CA `0x46DE4`, `0x5E9B8`, `0xA3C44`, `0xD3C5C` |
| KAT | `--selftest` 107/107 PASS |

## T2 - what the table is, in one line

The **per-link (band) SMAC control block** in the SMAC DTCM; entry
`idx = u8[per-link+1]` (band0 -> 0 at CA `0x174BF0`, band1 -> 1 at CA
`0x175A18`). The 0x0065 VAP start stages the beacon descriptor and publishes
its device address at `entry+0x48`; the beacon build stamps the interval at
`entry+0x116`; the boot SMAC init builds both entries and the nine SMAC
message channels that point into them.

## T3 - field map (entry = CA `0x00416480 + 0x118*idx`)

| offset | width | role | writer / reader |
| ---: | --- | --- | --- |
| `+0x00..+0x3F` | 16 x u32 | per-user device pointers | W CA `0xB524C`; clear CA `0x5E958` |
| `+0x40` | u32 | TX-descriptor device pointer | W CA `0x9810A`; clear CA `0xD4780` |
| `+0x44` | u32 | 2nd TX-descriptor device pointer | W CA `0x98320`; clear CA `0xD47E4` |
| `+0x48` | u32 | **beacon-descriptor device pointer** | W CA `0x46714`; clear CA `0x8702A` |
| `+0x4C..+0xAB` | 7 x 0x10 | SMAC message payload slots (ch 0..6) | boot CA `0xD3AF6..0xD3B3E` -> CA `0xB0D96` |
| `+0xAC..+0xFB` | - | not wired | - |
| `+0xFC` | u32 | payload slot (ch 8) | boot CA `0xD3B42` |
| `+0x100` | u32 | payload slot (ch 9) | boot CA `0xD3B4E` |
| `+0x104..+0x113` | - | not wired | - |
| `+0x114` | u8 | state byte (boot 0) | W CA `0xD3BF2`; check CA `0x5307E` [I] |
| `+0x115` | u8 | valid byte (boot 1) | W CA `0xD3BF2`; set CA `0x5308A`, `0xD478A` [I] |
| `+0x116` | u8 | **beacon/TBTT interval (TU)** | W CA `0xA3BA8` |
| `+0x117` | u8 | unreferenced | - |

`+0x114..+0x117` boot value: `u16 0x0100` then interval byte at `+0x116`
(`0x114=0x00, 0x115=0x01, 0x116=interval, 0x117=0`).

## T4 - the nine SMAC message-channel descriptors (band object + 0x410 + 0x28*idx)

Built by CA `0xB0D96` (boot sites CA `0xD3AF6..0xD3B56`, payload pointers
`entry+{4C,5C,6C,7C,8C,9C,AC,FC,100}`; index 7 is skipped).

| descriptor offset | width | value / role |
| ---: | --- | --- |
| `+0x00` | u8 | valid = 1 (CA `0xB0DC0`) |
| `+0x04` | u16 | count = 4 (idx != 8) / 1 (idx 8) |
| `+0x06` | u16 | payload stride = 4 |
| `+0x08` / `+0x0A` | u16 | advanced count (flush CA `0xB2106`) |
| `+0x0C` | u32 | payload pointer = the table slot (CA `0xB0DC4`) |
| `+0x10` | u32 | ack device address = `[bandobj+0x2A4]+100+idx*64` (CA `0xB0DD6`, flush store CA `0xB214A`) |
| `+0x14` | u32 | ring device address = `[bandobj+0x2B8]+(idx+9)*4` (CA `0xB0DE4`, flush store CA `0xB2154`) |
| `+0x18` / `+0x1C` | u32 | 0 |

These are the firmware's SMAC **message** channels, not the beacon fetch; the
probe pack reads them so channel state cannot be mistaken for beacon state.

## T5 - the VAP start's per-link beacon state (`per-link` = band object)

| field | CA anchor (band0 / band1) | writer |
| --- | --- | --- |
| `+0x6B0` | `0x174BF0+0x6B0` / `0x175A18+0x6B0` | band object base ptr = table entry (boot CA `0xD3BCA`) |
| `+0x6B8` | `+0x6B8` | 280-B beacon record (VAP start CA `0x46596`) |
| `+0x6BC` | `+0x6BC` | pointer to the `entry+0x48` slot (boot CA `0xD3BDC`) |
| `+0x6C0` | `+0x6C0` | 92-B TX descriptor (VAP start CA `0x46590`) |
| `+0x6C4` | `+0x6C4` | u16 = 16 (VAP start CA `0x46588`) |
| `+0x6C6` | `+0x6C6` | u8 = 1 "beacon state exists" (VAP start CA `0x4659A`; cleared by stop CA `0x8705C`) |
| `+0x6C8` | `+0x6C8` | pointer to `entry+0x40` (boot CA `0xD3BFA`) |
| `+0x6D4` | `+0x6D4` | pointer to `entry+0x114` (boot CA `0xD3C06`) |
| `+0x6D8` | `+0x6D8` | pointer to `entry+0x115` (boot CA `0xD3C0A`) |
| `+0x6E0` | `+0x6E0` | pointer to `entry+0x44` (boot CA `0xD3C1A`) |
| `+0xB4` / `+0xB8` | record `+0xB4` / `+0xB8` | beacon frame device address / length (template CA `0xB52D4`/`0xB52D8`) |

## T6 - the address translator CA 0xEE394 (device-space pointers)

| class | condition | transform |
| --- | --- | --- |
| PKTRAM | `(r0 & ~0x100000) - 0x1000000 < 0xE0000` | `+0x1000000` |
| ITCM/WRAM | `r0 - 0x400000 < 0xC000` | `+0x1000000` |
| SMAC DTCM | `r0 - 0x410000 < 0x8000` | `+0x1000000` |
| FW-RAM | `r0 - 0x40000 < 0x180000` | `+0x1200000` |

Examples: `translate(0x174BF0) = 0x01374BF0`; `translate(0x416480) =
0x01416480`; `translate(0x01067260) = 0x02067260` [V].

## T7 - host windows (vendored iATU pins, ledger 2026-11-23 18:40 [V\*])

BAR0 offset `X` -> host phys `0x40000000 + X`.

| host phys range | device target | role |
| --- | ---: | --- |
| `0x40000000..0x401BFFFF` | `0x00000000` | low device window |
| `0x401C0000..0x401D7FFF` | `0x00400000` | ITCM/WRAM + **SMAC DTCM** |
| `0x401D8000..0x403B7FFF` | `0x01000000` | PKTRAM |
| `0x403B8000..0x404D7FFF` | `0x40000000` | device IO |
| `0x404D8000..0x406B7FFF` | `0x02000000` | - |
| `0x406B8000..0x408CFFFF` | `0x01200000` | firmware RAM |

## T8 - the table's host addresses (derived)

| object | CA | host phys |
| --- | ---: | ---: |
| entry 0 base | `0x00416480` | **`0x401D6480`** |
| entry 1 base | `0x00416598` | **`0x401D6598`** |
| table end | `0x004166B0` | `0x401D66B0` |
| entry 0 `+0x48` beacon desc ptr | `0x004164C8` | `0x401D64C8` |
| entry 1 `+0x48` beacon desc ptr | `0x004165E0` | `0x401D65E0` |
| entry 0 `+0x116` interval | `0x00416596` | `0x401D6596` |
| entry 1 `+0x116` interval | `0x004166AE` | `0x401D66AE` |
| band0 per-link base | `0x00174BF0` | `0x4082CBF0` |
| band1 per-link base | `0x00175A18` | `0x4082DA18` |
| band0 per-link `+0x1` index | `0x00174BF1` | `0x4082CBF1` |
| band1 per-link `+0x1` index | `0x00175A19` | `0x4082DA19` |
| band0 per-link `+0x6C6` valid | `0x001752B6` | `0x4082D2B6` |
| band1 per-link `+0x6C6` valid | `0x001760DE` | `0x4082E0DE` |
| band0 desc[0] (+0x410) | `0x00175000` | `0x4082D000` |
| band1 desc[0] (+0x410) | `0x00175E28` | `0x4082DE28` |

**Do not use `CA + 0x406B8000` for this object:** it yields `0x40ACE480`,
which is past every enabled BAR0 viewport (viewport 5 ends at `0x408CFFFF`);
the DTCM object is reachable only through viewport 1.
`../wifi-fw-record-apply/TABLES.md` T4's `0x40ACE480` is superseded.

## T9 - bench-proven anchors this lane relies on [V\*]

| datum | value | source |
| --- | --- | --- |
| DTCM window readable/writable at phys `0x401D0000` | yes (GP3/GP4 wrote the TCM payload; stock read confirmed) | ledger 2026-11-24 |
| band0 per-link phys `0x4082CBF0` | `0x00174BF0`, live reads on every fire | `../wifi-fw-beacon-tx`, `../wifi-fw-macair` |
| band0 role write at phys `0x4082CBF1` | bench-proven host FW-RAM write | `../wifi-fw-record-apply` |
| band0 record flag `+0x6C6` | `1` on a beaconing AP | `../wifi-fw-beacon-tx` C1 |
