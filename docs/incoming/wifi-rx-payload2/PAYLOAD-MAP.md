# PAYLOAD-MAP - the D2H HCC group-1 id-13 delivered-frame message, decoded

**Lane:** `wifi-rx-payload2` (task-250). **HOST-ONLY**: no device contact, no
vendor byte tracked. Pins: vendor firmware
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20…c3ef311b`, **CA = file offset + 0x40000** (read in
place); the F1-closed live line
`build/evidence-bench-gates/2026-11-29-F1-CLOSED.txt`; the committed lanes
`wifi-ap-mgmt`, `wifi-rx-crx-gating`, `wifi-rx-idx-field`, `wifi-rx-post-class`.

Grades: **[V]** re-derived in this lane and asserted by
[tools/rx_payload_decode.py](tools/rx_payload_decode.py) `--selftest`; **[V\*]**
committed lane / bench fact cited; **[I]** inference; **[U]** needs a device
read.

---

## 0. The answer in one paragraph

The delivered 375-byte transport is **the firmware's own received-management-
frame event**: `12-byte HCC header + 48-byte RX-info block + 802.11 MPDU`
(375 = 12 + 48 + 315). The builder is the firmware function at **CA 0xB9780**
(Thumb `0xB9781`, registered as the group-2 id-2/id-5 RX consumer); its
delivery half runs `0xBA0A0-0xBA17A` and writes exactly `total = frame_len +
0x3C` (`0xBA146`/`0xBA156`) where `frame_len` is the **u16 at RX-info +0x11**
(`0xBA0F8`). The 48-byte block is the node's normalised RX info (`rxinfo =
0x40CBA(node) = 0x409EA(node)+0xC`) copied in place at `node+0xC`, and the MPDU
is copied at `node+0x3C`; both are the same memory the message occupies, so the
wire layout is the firmware's own structure, not a host-side reinterpretation.
The destination meaning is unambiguous: the builder writes
`hdr[1].7:4 = u8[dest_record+2]&0xF` (the module-destination nibble) and the
firmware's `hcc_msg_tx` at `0x102760` copies that nibble to `hdr[9]`; **nibble 0
is the only wired destination and it means host delivery**, which is exactly the
F1-closed live line (`rsrc=0 dst=0`, i.e. `hdr[1]>>4 = 0`, `hdr[9] = 0`). The
vendor host side confirms the same layout independently: strip 60 bytes,
`u16 frame_len` at `data+29` (**= payload+17 = RX-info+0x11**) cross-checked
against `total-60`, channel at `msg+31` (**= RX-info+7**), `s8` RSSI at `msg+63`
(**= RX-info+39**), and the frame handed to `cfg80211_rx_mgmt` is exactly
`frame_len = total - 60` bytes. For the F1-closed instance that is a
**315-byte 802.11 management frame**, and the driver-side parse must take the
frame at transport offset **+0x3C** and length **total-60**.

---

## 1. The transport, 375-byte instance (the F1-closed fire) [V\*]

Live line (4x): `node=0x0202aba8 len=375 hdr g=1 id=13 rsrc=0 dst=0
total=0x177 tag=0x5a5a tag=OK len=OK payload[363]`.

| offset | size | hex | content | writer / evidence |
| ---: | ---: | ---: | --- | --- |
| 0x000 | 12 | `000` | HCC header (T2) | firmware builder 0xBA144-0xBA172 + hcc_msg_tx 0x102760 |
| 0x00C | 48 | `00C` | RX-info block (T3) | firmware normalisation 0xB98EA-0xB9A56 (in place at node+0xC) |
| 0x03C | 315 | `03C` | 802.11 MPDU (T4) | firmware MPDU copy 0xBA174; `frame_len = total - 60` |
| 0x177 | - | | **transport total = 375 (0x177)** | hdr[4:5] |

The shape generalises: `total = 60 + frame_len`, payload bytes = `48 +
frame_len`, `rxinfo[0x11] == frame_len`. `frame_len` is bounded by the
firmware's G8 cap (`total <= 0x680`) and by the driver's own window
(24..1612 B).

---

## 2. The 12-byte HCC header [V]

`node` = the message node; `slotbase = 0x409EA(node)` = the message base;
`hdr = slotbase + 0`.

| off | size | field | writer (CA) | meaning |
| ---: | ---: | --- | --- | --- |
| +0 | 1 | `group` low nibble = **1** | builder `bfi r3,sb,#0,#4` @0xBA14A (group 1 loaded @0xBA0AA) | HCC group 1 (the hmac D2H table, entry id 13) |
| +0 | 1 | high nibble | preserved by the builder (`ldrb r3,[r4]` @0xBA144) | producer/alloc nibble, **[U]**, not needed to parse |
| +1 | 1 | high nibble = **destination nibble** | builder `bfi r3,r2,#4,#4` @0xBA162, source `u8[dest_record+2]&0xF` @0xBA15C | **0 = host delivery** (the only wired dest nibble); non-0 = unwired module dest record (the `0x8B2D` silent drop) |
| +1 | 1 | low nibble | preserved | alloc/unit nibble, **[U]** |
| +2 | 1 | `u8[dest_record+1]` | @0xBA168-0xBA16C | destination module record byte +1 (unit; 0 for the chip-manager record) |
| +3 | 1 | `u8[dest_record+0]` | @0xBA16E-0xBA172 | destination module id (0x12 = module 18, the chip-manager record created at boot) |
| +4 | 2 | **total** (LE) = 60 + frame_len | builder `strh.w fp,[r4,#4]` @0xBA156 with `fp = frame_len + 0x3C` @0xBA146 | transport length (also the ring node length) |
| +6 | 2 | **message id 13** (LE) | `movs r3,#0xD; strb r3,[r4,#6]` @0xBA150-0xBA152; `strb r3,[r4,#7]` (0) @0xBA15A | D2H hmac id 0x0D = `hmac_rx_process_mgmt_event` |
| +8 | 1 | untouched by the builder | - | **[U]** (deposit/ring header byte; not consumed by the host mgmt decode) |
| +9 | 1 | **destination nibble again** | `hcc_msg_tx` 0x102782-0x102788: `ldrb r3,[r0,#1]; ubfx r3,#4,#4; strb r3,[r0,#9]` | host dispatch index: `0x1027A0` indexes `0x171B6C + 0x448 + 0x18*hdr[9]`; 0 = the host delivery record |
| +10 | 2 | **tag 0x5A5A** (LE) | not written by the builder: the image has **no** `0x5a5a` store (only two compares, CA 0xC62A6 and 0xC699E) | HCC framing tag, applied by the message/deposit path (**[U]** who stamps it); validated by the host (`tag=OK` live) |

**Naming correction:** the driver's live log (`d2h.c`) prints `rsrc = p[1]>>4`
and `dst = p[9]`. `p[1]>>4` is **not** a source - it is the *destination*
nibble (the same value as `hdr[9]`), and `p[9]` is that nibble's dispatch
index. On the F1-closed line both read 0 = host delivery.

---

## 3. The 48-byte RX-info block [V]

Offsets are relative to the payload start (`node+0xC`). The block is zeroed by
the normalisation (`memset(sp+0x30, 0, 0x30)` @0xB98EA/0xB98F4), filled from
the RX descriptor (`desc = 0x40CCE(node) = slotbase+0x3C`, so `desc-0x1F =
slotbase+0x1D = rxinfo+0x11`), copied back into the node @0xB9A4C-0xB9A56, and
then three fields are written after the copy (`0xB9A68-0xB9A7E`).

| rxinfo | size | firmware source (CA) | meaning | host side |
| ---: | ---: | --- | --- | --- |
| +0x00 | 2 | computed @0xB9A3E-0xB9A48 | payload length = `max(0, frame_len - header_len)` | not consumed |
| +0x02 | 1 | computed @0xB9A08-0xB9A38 | 802.11 header length (0x18/0x1E + 0/4 + 0/2) | **[U]** |
| +0x04 | 1 | `u8[desc-0x0E]` @0xB99AC | RX window-family / type byte (S4 selector; the G6 window gate at 0xB9A9A reads it) | not consumed |
| +0x05 | 1 | - | 0 (never written) | - |
| +0x06 | 1 | builder `ldrb r0,[r0,#6]` @0xBA0FC | raw **module index** for the dest resolver `0xBC524` (e.g. 0x12); **not** written by the normalisation | not consumed (routing ran in the firmware) |
| +0x07 | 1 | `u8[chip+0xD72]` @0xB9A7A/0xB9A7E | **channel number** | vendor `msg+31 = cb+7` → frequency |
| +0x08 | 1 | `u8[desc-0x1D]>>4` + `u8[desc-0x1F]`bit4 @0xB99CC-0xB99E8 | bits7:4 **class nibble** (Gclass / Gmgmt checks), bit0 adjacent flag | not consumed |
| +0x09 | 1 | `u8[desc-0x1F]` bits6,7 + `u8[desc-0x05]`&0xF @0xB9974-0xB99A0 | bit0 **forward flag** (the G7 delivery gate), bit1 secondary, bits2-5 misc | not consumed |
| +0x0A | 1 | `u8[desc-0x1E]` @0xB99A4 | descriptor field | not consumed |
| +0x0B | 1 | `u8[desc-0x0D]&0xF` @0xB99EC | descriptor field | not consumed |
| +0x0C | 1 | `u8[desc-0x05]>>7` @0xB9916-0xB991E | descriptor flag | not consumed |
| +0x0D | 1 | `u8[desc-0x06]` @0xB9922 | descriptor field | not consumed |
| +0x0E | 1 | `u8[desc-0x1C]&7` + `u8[desc-0x19]>>7` @0xB9936-0xB9954 | descriptor field | not consumed |
| +0x0F | 1 | `u8[desc-0x0D]>>4` @0xB99B4-0xB99C0 | descriptor field | not consumed |
| +0x10 | 1 | - | 0 | - |
| **+0x11** | **2** | `u16[desc-0x0A]` (raw) @0xB99C4-0xB99C8 | **frame_len** (the per-frame loop's read and the builder's `total - 60`) | vendor `msg+41 = cb+17`, cross-checked against `total-60` |
| +0x13 | 2 | `ubfx(u16[desc-0x10],0,12)` @0xB99F8-0xB9A00 | length/seq field 2 | **[U]** |
| **+0x15** | **2** | `u16[desc-0x12]` (raw) @0xB9A04-0xB9A26 | **route word**: bits 2:3 select the delivery path (`0` host, `4`/`0xC` alternate report, `8` vendor local management consumption) | **[U]** (the 0xB9D1E split reads it in the firmware) |
| +0x17 | 2 | `ubfx(u16[desc-0x0C],4,12)` @0xB98FE-0xB9906 | length/seq field 3 | **[U]** |
| +0x19 | 2 | `ubfx(u16[desc-0x20],0,12)` @0xB990A-0xB9912 | length/seq field 4 | **[U]** |
| +0x1B | 2 | `ubfx(u16[desc-0x08],0,12)` @0xB992A-0xB9932 | length field 5 | **[U]** |
| +0x1D | 2 | `ubfx(u16[desc-0x1C],4,12)` @0xB9958-0xB9964 | length field 6 | **[U]** |
| +0x1F | 2 | `ubfx(u16[desc-0x1A],0,12)` @0xB9968-0xB9970 | length field 7 | **[U]** |
| +0x21 | 6 | - | 0 | - |
| **+0x27** | **1 s8** | `ldrsb[slotbase+0x1D]` @0xB9A68-0xB9A6E | **RSSI** (dBm-like; vendor clamps `100+raw`) | vendor `msg+63 = cb+39` |
| +0x28 | 2 | `u16[slotbase+0x1E]` @0xB9A72-0xB9A78 | RX-status word (rate/flags family, **[U]**) | not consumed |
| +0x2A | 6 | - | 0 | - |

Notes:
* The block is exactly 48 bytes (`0x30`), which is why the host vendor copies
  `0x30` bytes from `data+12` into `hcc_msg->cb` and then strips 60.
* `rxinfo+0x11` and `rxinfo+0x27`/`+0x28` are the only fields written *after*
  the copy-back; the channel (+0x07) is among them.
* The `u16` fields at +0x11..+0x1F are **little-endian**; every one is either a
  raw descriptor u16 or a 12-bit `ubfx` extraction.

---

## 4. The 802.11 MPDU (+0x3C) and the FCS question

| frame offset | size | content |
| ---: | ---: | --- |
| +0 | 2 | frame control (LE): protocol/type/subtype |
| +2 | 2 | duration |
| +4 | 6 | addr1 |
| +10 | 6 | addr2 |
| +16 | 6 | addr3 |
| +22 | 2 | sequence control |
| +24 | - | body + IEs (subtype dependent) |

The message's frame bytes are **exactly** what the firmware copies from the RX
buffer (`frame_len` bytes, `0xBA174`), and the vendor host hands exactly
`frame_len` bytes to `cfg80211_rx_mgmt` [V, wifi-ap-mgmt T5]. There is no FCS
field and no strip step anywhere in the 0xB9780 builder, and no 802.11 length
adjustment: **the driver must pass the frame as-is (vendor parity)**.

Whether the MAC RX descriptor's length includes the 4-byte 802.11 FCS is a MAC
RX-configuration property and remains **[U]** in static analysis (no code path
strips it, no descriptor flag was found). The decoder reports a heuristic
(`fcs_guess`) for a live payload: it walks the IE chain after the
subtype-specific fixed body; if the IEs consume exactly `len-4` bytes an FCS is
present, if they consume `len` bytes it is not, otherwise the frame is
ambiguous/malformed. For the F1-closed 315-byte instance the bench does not
need the answer: the vendor's own path delivers the same bytes.

---

## 5. The gates that produced this layout (why the values are trusted)

| gate | site | condition |
| --- | ---: | --- |
| normalisation | 0xB98EA-0xB9A56 | memset 0x30 + the field map above + copy back |
| G4 | 0xB9A84 | `rxinfo[0x02] <= rxinfo[0x11]` else log 0x9A4 |
| G6 | 0xB9A9A / 0xB9B30 | `rxinfo[0x04]` inside the window family else drop (log 0x9F5/0x9EE/0x9FF) |
| Gx | 0xB9A98-0xB9B6C | gate family on `rxinfo[0x04]` (**not** frame_len - correction to the crx-gating T3 wording) |
| G7 | 0xBA134 | `dest_record = 0xBC524(rxinfo[6])` non-NULL, else log 0x49F |
| G8 | 0xBA110-0xBA12E | `total = frame_len + 60 <= 0x680`, else log 0x497 + band+0xCC5++ |
| POST | 0xBA17A | `hcc_msg_tx(0x102760)` accepted, else log 0x4B3 |
| host | 0x49C28 | `total > 59`; `u16[data+29] == total-60`; strip 60 |

---

## 6. Evidence pins (all host-side, read-only)

| pin | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e2051e80b5e…c3ef311b`; CA = file + 0x40000 |
| builder | CA 0xB9780 (Thumb 0xB9781), delivery half 0xBA0A0-0xBA17A |
| live line | `build/evidence-bench-gates/2026-11-29-F1-CLOSED.txt` (`len=375 … total=0x177 tag=0x5a5a … payload[363]`) |
| vendor host | `wifi-ap-mgmt/TABLES.md` T5 (strip 60, info 48 at data+12, channel +7, len +17, RSSI +39, frame = total-60) |
| firmware map | `wifi-rx-crx-gating/TABLES.md` T1 (the builder instruction map) |
| RX info | `wifi-rx-idx-field/TABLES.md` T3 (the normalisation field map) |
| route split | `wifi-rx-post-class/TABLES.md` T2/T5 (rxinfo[0x15] bits 2:3, the 0xB9D1E split) |

---

## 7. What is new or corrected in this lane

1. **New:** `hdr[9] = hdr[1]>>4` is derived to its instruction
   (`0x102782`-`0x102788` in `hcc_msg_tx` 0x102760) - the earlier lanes cited
   the equality, this lane pins the writer.
2. **New:** the tag `0x5a5a` is **not** written by the builder and there is no
   `0x5a5a` store in the whole image (only the compares at CA 0xC62A6 and
   0xC699E) - it is applied by the deposit/ring path **[U]**; the parse
   validates, never writes it.
3. **Correction (crx-gating T3):** the "frame_len windows 0x1c..0xfe /
   0x4d..0xfe" gates are on `rxinfo[0x04]` (`u8[desc-0x0E]`), not on
   `frame_len`; the real frame-length gate is G8 (`total <= 0x680`).
4. **Clarification:** the driver's `d2h.c` name `rsrc` for `hdr[1]>>4` is the
   *destination* nibble; `hdr[2]`/`hdr[3]` are the destination module record's
   unit/id bytes, and `hdr[9]` is that nibble's dispatch index.
5. **Confirmed triple-wise:** the RX-info block is at wire +12 and the MPDU at
   wire +60 (firmware builder, vendor host strip-60, live total-60 length
   cross-check all agree).
6. **Correction (idx-field T3, row `17:16`/`+0x41`):** that field is the byte
   pair at **RX-info +0x11** (little-endian), and the firmware stores the raw
   `u16[desc-0x0A]` there (`0xB99C4` `ldrh` / `0xB99C8` `strh`) - the table's
   `ubfx(...,0,12)` mask is not applied at that site; the 12-bit mask belongs
   to the sibling length words (+0x13/+0x17/...), which this lane re-derives
   from the same block.

---

## 8. Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-payload2/tools/rx_payload_decode.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-payload2/tools/rx_payload_decode.py --layout
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-payload2/tools/rx_payload_decode.py --demo
# a real captured payload (hex, whitespace separated) - never committed:
.provision-venv/bin/python …/rx_payload_decode.py --hex "$(cat /path/to/f1-id13.hex)"
```

The tool reads only committed lane evidence and the synthetic fixture it builds
from the documented layout; it never opens the vendor firmware and never emits
a vendor byte.
