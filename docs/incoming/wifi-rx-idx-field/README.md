# wifi-rx-idx-field - the RX descriptor's index byte `u8[rxinfo+6]`: what it is, who writes it, and why the builder resolves pointer slots

**Lane:** `wifi-rx-idx-field`. **HOST-ONLY static decode** of the pinned vendor Wi-Fi
firmware (`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...c3ef311b`, **CA = file offset + 0x40000**). No device
contact, no writes, no vendor bytes tracked. Tool:
[tools/wifi_rx_idx_field_re.py](tools/wifi_rx_idx_field_re.py) `--selftest`
**38/38 PASS**; every CA/field/value quoted in this lane is asserted there.

**One-line result.** `u8[rxinfo+6]` is the **destination module index (0..0x12)** of the
received frame - the index of the chip-manager module context the CRX builder delivers the
frame to. The rxinfo is the 48-byte RX-info block in the frame wrapper node's pool-slot
record (`0x40CBA(node) = 0x409EA(node)+0xC`; 0x409EA resolves the slot base from the
node's class/flavor/slot bytes via 0x408F8); the builder normalizes it from
the frame's MAC RX descriptor fields at 0xB98F8-0xB9A56 and the normalization **zeroes
byte +6** - the operative writers are the builder's own routing steps (0x101D56 and the
chip-manager fan-out 0xB9BD6/0xB9F8C, which store the resolved module record's id byte).
The per-frame loop reads it **raw** (0xBA0FC `ldrb r0,[r0,#6]`, no mask/shift) and
resolves `0xBC524(idx) = u16[0x171504] + u32[0x171458+4*idx]` - and this is **the same
table** the create path resolves through 0xFE578 (0x170E08+0x650 == 0x170E28+0x630 ==
**0x171458**; the destnib C3 "second arena 0x1ADB80" is refuted: 0x1ADB80 is only a
non-zero sentinel that 0xFE558 returns, and 0x943AC(0) = 0x170E28 is what 0xFE578 really
indexes). Each entry points at a 0xB40 pool body whose bytes the create helper writes as
`{id, G[1], G[2]=0, 0}` - so a **created** module's byte2 = 0 = nibble 0 = host delivery.
The bench's bodies hold **list pointers** instead (0x179B90/0x17328C/0x14CFB8/0x17B8EC,
byte2 nibbles 7/7/4/7) and the bench's C2-created body4 reads **0x00000000** - i.e. the
create never landed there - so the builder resolves pointer bytes into the dest nibble
and every frame dies in the silent 0x8B2D no-counter drop. The writer census is
machine-asserted: no firmware CPU instruction writes full words into the pool-body heads
(the only full-word write in the head region is the create helper's `body[8] = G[4]`),
so the list pointers come from outside the CPU path (MAC RX hardware into the pool
region, or a host window write) - the FIRE-RECIPE discriminates in one read-only pass.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the four mission answers, the corrections to the prior lanes, the evidence |
| [TABLES.md](TABLES.md) | the one-table identity, the record head, the rxinfo field map, the writer census |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only pass: the live rxinfo+6 probe + the fix verification |
| [tools/](tools/) | `wifi_rx_idx_field_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-idx-field/tools/wifi_rx_idx_field_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-idx-field/tools/wifi_rx_idx_field_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-idx-field/tools/wifi_rx_idx_field_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-idx-field/tools/wifi_rx_idx_field_re.py --probes
```

The tool opens the vendor image in place (never copies it) and emits no firmware bytes.

## Provenance / inputs

* `wifi-rx-dest-nibble` (task-247): the dest-nibble model and its CORRECTIONS - this lane
  corrects C3 (the "0x1ADB80 second arena"), completes the "who writes the pool bodies"
  census, and decodes the `u8[rxinfo+6]` byte that lane left unread.
* `rxdisp2` (task-242): the C6 gate matrix, the builder sites 0xBA0FC/0xBC524/0xBA15C.
* `wifi-rx-mac-delivery` / `wifi-rx-smac-complete` / `wifi-rx-d2h-post`: the frame-wrapper
  node layout, the producer, `hcc_msg_tx` 0x102760 and `hdr[9] = hdr[1]>>4`.
* `wifi-ctx-create`: the key-0x64 create chain (worker 0x449E4 -> 0x961AE -> 0xFE6BC).
* Bench: `build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (mem-entries
  2026-11-28 01:00) and the destnib N0c-N10c corrected reads (cited, not re-fired).

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC misc
window `0x10160000..0x1016FFFF`; no retries of a failed width; one coherent boot per
tuple. This lane touched no device.
