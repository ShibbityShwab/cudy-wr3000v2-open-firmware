# LAYOUT - the 48-byte RX-info block RE-DERIVED from the 2026-11-29 live refusal

**Lane:** `wifi-rx-chan-fix` (from `wifi-rx-payload2`). **HOST-ONLY**: this
lane never contacted the router; the Lead fires. The block below is **live
device telemetry** (the driver's own `refused reason=bad-channel` line),
quoted by the ledger - never vendor binary. The vendor firmware is read in
place only for the derived offsets (no byte is reproduced).

**Sources**
* the live refusal line, ledger `mem-entries.md` `2026-11-29 17:00`;
* the F1-closed 375-byte instance and the offset map of
  [../wifi-rx-payload2/PAYLOAD-MAP.md](../wifi-rx-payload2/PAYLOAD-MAP.md);
* the vendor host-decoder facts of
  [../wifi-ap-mgmt/TABLES.md](../wifi-ap-mgmt/TABLES.md) T5 (strip 60, RX
  info at data+12, `frame_len` at data+29 = info+0x11, channel at info+7,
  RSSI at info+39, frame = total-60);
* the same live block is the regression fixture in
  [../wifi-rx-payload2/tools/rx_parse_selftest.c](../wifi-rx-payload2/tools/rx_parse_selftest.c)
  (the `live_info[48]` array) - so it is already cross-checked twice.

Grades: **[V]** re-derived/asserted here by
[tools/decode_live.py](../tools/decode_live.py) and
[tools/rx_chan_fix_selftest.c](../tools/rx_chan_fix_selftest.c) `89/89`;
**[V\*]** committed lane / live fact; **[I]** inference; **[U]** needs a
device read.

---

## 0. The answer in one paragraph

The 176-byte delivered message is the **same** firmware layout as the
F1-closed 375-byte instance: `12-byte HCC header + 48-byte RX info + 802.11
MPDU`, with `total = frame_len + 60` and `info+0x11 = frame_len` - and the
live instance is unusually strong proof of that because **the refusal
happened *after* the `info-len!=total-60` gate passed** (the parser refused at
`bad-channel`, the gate that runs later), so `info+0x11 = 0x0074 = 116 =
176-60` is live-confirmed, and `info+0x00 = 92 = 116-24`, `info+0x02 = 24`,
`info+0x15 = 0x0040` (route bits 2:3 = 0 = host) and `info+0x27 = 0xaa` (-86
dBm) all line up. **The ch-6 value is NOT in this 48-byte block**: there is
no `0x06` byte anywhere in it and no `u16 == 2437` (0x2437) anywhere in the
block or the header; the +7 byte is `0x00`, which is the firmware's per-chip
channel cache left unset on our host-driven bring-up, not a malformed channel.
So the frame arrived **on** ch 6 with the block's channel byte 0, and the old
**unconditional** strict gate on that byte ("refuse anything that is not a
band-plan channel") was **our** delivery bug - not a wrong channel offset.
The corrected parse keeps the byte as optional metadata (0 = unknown, freq 0,
exactly what the vendor host does), keeps a strict sanity mode that only
refuses a **nonzero** out-of-band byte, and exposes the mode as the
`rx_chan_check` module param (0 = off = accept any, 1 = strict) so the fire
can bypass it if the layout is ever in doubt.

---

## 1. The live line, field by field [V\*]

The refusal line (ledger `2026-11-29 17:00`), verbatim:

    hi5622: rx_parse g1 id13 refused reason=bad-channel
      hdr=01 00 00 00 b0 00 0d 00 00 00 5a 5a
      info=5c 00 18 00 ff a0 00 00 11 0e 00 00 00 ff 04 03
           00 74 00 ff 0f 40 00 ea 08 00 00 ff 0f 00 00 00
           00 00 00 00 00 00 00 aa 00 00 00 00 00 00 00 00
      avail=164 wire_len=176

*(The line as relayed in the task carried the info run with one extra `0x00`
in the long zero run - 49 spaced values. The printer is fixed at
`HIMG2_RX_INFO_LEN = 48` bytes, the RSSI vendor offset is +0x27, and the
canonical 48-byte block above puts `0xaa` exactly at +0x27; it is also the
block recorded in the payload2 lane's KAT. The extra token is a transcript
slip, nothing else.)*

### 1a. The 12-byte HCC header [V]

| off | size | hex | field | live value / meaning |
| ---: | ---: | --- | --- | --- |
| +0 | 1 | `01` | group low nibble | **1** = the hmac D2H group-1 family; high nibble (producer/alloc) 0 |
| +1 | 1 | `00` | destination nibble (high) / alloc (low) | **0 = host delivery** (the only wired dest), alloc 0 |
| +2 | 1 | `00` | dst module record +1 (unit) | 0 |
| +3 | 1 | `00` | dst module record +0 (id) | 0 (the chip-manager record resolves elsewhere; routing ran in firmware) |
| +4 | 2 | `b0 00` | **total** (u16 LE) | **176** = `frame_len + 60`; `wire_len=176` **matches** |
| +6 | 2 | `0d 00` | **message id** (u16 LE) | **13** = the g1 id13 delivered-frame event |
| +8 | 1 | `00` | ring/deposit byte, [U] | not consumed |
| +9 | 1 | `00` | destination nibble dispatch index | 0 = the host delivery record |
| +10 | 2 | `5a 5a` | HCC framing tag (u16 LE) | 0x5a5a |

**Two misreadings in the ledger that this lane corrects (both [V]):**

1. *"the len 0x0d? the frame_len 0x0d?"* - `0x0d` is at **hdr+6**, the
   **message id** (13). It is not a length. The frame length is 116, and it
   lives at `info+0x11` (below).
2. *"the hdr byte 4 = 0xb0 = an AUTH!"* - `0xb0` is at **hdr+4**, the **low
   byte of the transport total** `0x00b0 = 176`. It is not the frame control.
   The AUTH frame control **is** `0xb0` (`fc = 0x00b0`: protocol 0, type 0
   management, subtype 0x0b authentication) - and that is exactly why the eye
   caught it: the transport total's low byte and an AUTH FC happen to share
   `0xb0`. But the MPDU's frame control lives at **payload + 0x30** (wire
   +0x3C), which the old refusal line **did not print**. So the refusal line
   **proves the envelope and the 116-byte frame length; it does not print the
   subtype**. The next fire's line (this lane's glue prints `frame=` in the
   refusal, and the decode line prints `fc=`/`subtype=`) is decisive on the
   subtype; 116 B is plausible for an auth with IEs (e.g. SAE) but a bare
   open-auth is 30 B - so the recipe's PASS is keyed to the *delivered* frame's
   `subtype 0x0b`, not to a guess from the envelope.

---

## 2. The 48-byte RX-info block [V]

Decoded by [tools/decode_live.py](../tools/decode_live.py) (asserted):

| rxinfo | live | field | evidence / meaning |
| ---: | ---: | --- | --- |
| +0x00 | `5c 00` | payload length u16 = **92** | `= frame_len - header_len = 116 - 24` [V] |
| +0x02 | `18` | 802.11 header length = **24** | the auth/probe-request 24-byte MAC header [V] |
| +0x03 | `00` | - | - |
| +0x04 | `ff` | RX window-family / class byte | the firmware's descriptor family field (the G6 window gate reads it); **not** a channel [V\*] |
| +0x05 | `a0` | descriptor/type byte | not consumed by the host decode; **not** a channel (a bare `0xa0` byte, no 6) [V\*] |
| +0x06 | `00` | cached module index | the dest resolver reads it in firmware; not a channel [V\*] |
| **+0x07** | **`00`** | **channel byte** | **UNSET (0) - the bug**; the firmware's per-chip channel cache `u8[chip+0xD72]` is never programmed by our host-driven AP bring-up, so 0 = "no channel". Vendor host maps 0 -> freq 0 and cfg80211 never validates the RX frequency [V\*] |
| +0x08 | `11` | class nibble = **1** | bits 7:4 = 1 (2.4 GHz class-like); **not** a channel [V] |
| +0x09 | `0e` | flags byte | bit0 forward flag = 0, bit1 secondary = 1, bits2-5 = 3; the old G7 gate reads this family, not a channel [V\*] |
| +0x0a..+0x10 | `00 00 00 ff 04 03 00` | descriptor fields | not consumed |
| **+0x11** | **`74 00`** | **frame_len u16 = 116** | **`= total - 60`; LIVE-CONFIRMED** because the `info-len!=total-60` gate had already passed when `bad-channel` fired [V] |
| +0x13 | `ff 0f` | length/seq word | 0x0fff (12-bit mask artifact of the descriptor word), **not** a channel [V\*] |
| **+0x15** | **`40 00`** | **route word** = 0x0040 | bits 2:3 = 0 -> **host delivery** [V] |
| +0x17 | `ea 08` | length/seq word | 0x08ea, not a channel |
| +0x19..+0x20 | `00 00 ff 0f 00 00 00 00` | length/seq words | 0x0fff variants; not channels |
| +0x21..+0x26 | `00` x6 | - | - |
| **+0x27** | **`aa`** | **RSSI s8 = -86 dBm** | the vendor cb+39 offset; a plausible 2.4 GHz client RSSI [V] |
| +0x28..+0x2f | `00` x8 | RX-status word + padding | not consumed |

Note: the header-only refusal line cannot show the MPDU (it starts at
payload+0x30 / wire +0x3C); the frame's first bytes are what the new build's
`frame=` field prints.

---

## 3. The channel-6 search in this block - exhaustive [V]

The task asked where the ch-6 (2437 MHz) value actually lives in this block.
It does **not** live in it. The scan ([tools/decode_live.py](../tools/decode_live.py)
asserts every line):

| form searched | result |
| --- | --- |
| byte `0x06` anywhere in the 48-byte info | **absent** |
| u16 `2437` (`0x0985`) or `0x2437` anywhere in the info | **absent** |
| u16 `6` anywhere in the info | **absent** |
| u16 `2437` anywhere in the 12-byte header | **absent** |
| `0x06` anywhere in the header | **absent** |

Candidates examined and rejected:

* **+0x04 `ff`, +0x05 `a0`** - these are the RX window-family / descriptor
  type bytes ([V\*] map), not a channel. `0xa0ff` is not 2437 and `a0`/`ff`
  are not 6.
* **+0x08 `11`, +0x09 `0e`** - class nibble 1 and the flags byte; `0x11`=17
  and `0x0e`=14 are neither 6 nor a 2.4 GHz channel form (the class nibble is
  1, not 6).
* the **length words** `0x0fff`/`0x08ea` - 12-bit descriptor extract artifacts.

**Therefore:** the channel is simply not transported on this firmware path.
The +7 byte is the firmware's **channel cache**, not the RX channel; with the
AP started by our host messages the firmware never runs its own channel-config
path, so the cache stays 0. This is exactly the vendor's own mapping: 0 -> no
frequency computed, and the frame is still delivered. The "channel test fails
on a ch-6 frame" is true, but the failing test - not the frame - was wrong.

---

## 4. Why the rest of the layout is still trusted [V]

The gate order in the parse is: tag -> total!=wire -> total<84 ->
payload-truncated -> **info-len!=total-60** -> frame-len window -> channel.
The live line's reason is `bad-channel`, i.e. **all five earlier gates
passed**, including `info+0x11 == total-60`. That makes the +0x11 field a
live-confirmed frame length, and +0x00/+0x02 consistent with it (92 = 116-24,
header 24). The +0x15 route word and +0x27 RSSI are then read from the same
verified block. The only wrong input was the channel gate's assumption.

---

## 5. The fix (see [REPORT.md](REPORT.md) for the code)

| `rx_chan_check` | behaviour |
| ---: | --- |
| **1** (compiled default) | **strict:** a **NONZERO** channel byte must be a band-plan channel (1..13, 14, 32..177, 182..196), else the frame is refused `bad-channel`; **0 = unset is accepted as unknown** (freq 0) - the live case; |
| **0** | off: accept **any** channel byte; a non-band-plan value yields freq 0 / `channel_known=0`. |

The fire passes `rx_chan_check=0` (the explicit bypass), while the default
strict mode already accepts the live block - both were tested in the KAT.
The channel is never a hard gate at 0, in either mode, because 0 is the
firmware's documented host-driven state and the vendor host delivers it.
