# wifi-mac-enable-mask - the per-band MAC enable words: the 0x1039-vs-0x1029 bit4 asymmetry decoded

**Lane:** `wifi-mac-enable-mask` (task-221 follow-up, the MAC-mask hypothesis). **HOST-ONLY**
static decode of the pinned vendor Wi-Fi firmware (`/home/shibbityshwab/recovery-extract/
lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20...c3ef311b`,
**CA = file offset + 0x40000**). No device contact, no writes, no vendor bytes tracked.
Tool: [tools/fw_mac_enable_mask_re.py](tools/fw_mac_enable_mask_re.py) `--selftest`
**83/83 PASS**; every CA/register/expected value below is asserted there.

**One-line result.** The P9 value 0x1039 is **not** an anomaly: band1's enable word
`0x4010C220` holds `boot self-test final 0x1039 | start mask 0x1029` on every healthy boot.
The start path CA 0x4AF0C arms bits 0|3|5|12 (=0x1029); the SMAC self-test CA 0xD9604
walks 0x10→0x18→0x38→0x1038→0x1039 and leaves its final value in the register, and the
boot init 0xD1B68 runs that self-test **every boot** (0xD1CA4). Bit4 (0x10) is therefore
a genuine fifth band1 mask bit set *only* by the self-test - it is not a sticky status
latch and not written by the start path. For band0 the self-test walks exactly bits 0..3,
so `0x0F` is complete: **the MAC-mask hypothesis is refuted for the broken band0 RX**
(the missing bit does not exist on band0), and band1's live mask is a superset of the
intended one (nothing missing either). The enable-bit → INTC-id map stays hardware
([U]); the new read-only probe pack settles it live.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the full decode: bit map, the two writers, bit4, the task-221 closure |
| [TABLES.md](TABLES.md) | register map, writer inventory, self-test walks, boot-init inventory |
| [PROBES.md](PROBES.md) | the read-only R-pack (CA/BAR0/phys + expected values) |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the Lead's next attended read-only pass + decision matrix |
| [tools/](tools/) | `fw_mac_enable_mask_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-mac-enable-mask/tools/fw_mac_enable_mask_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-mac-enable-mask/tools/fw_mac_enable_mask_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-mac-enable-mask/tools/fw_mac_enable_mask_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-mac-enable-mask/tools/fw_mac_enable_mask_re.py --probes
```

The tool opens the vendor image in place (never copies it) and emits no firmware bytes.

## Provenance / inputs

* `wifi-fw-tbtt-arm` (task-193): start CA 0x4AF0C / stop CA 0xBE294 bit ops, the
  check-helper constants first sighted (its T5), the 0x1029 "expected" wording this lane
  corrects.
* `wifi-rx-smac-complete` (task-221): the INTC id sets, the producer body 0xB53A4, the
  G0 "[U] mask-bit -> INTC id" open item this lane closes as far as the image allows.
* `wifi-smac-start` (task-215): boot init CA 0xD1B68, chain-A bases, the +672/+640 field
  model.
* Bench: mem-entries 2026-11-27 21:30 (P8=0x0F, P9=0x1039) and 22:30 (the asymmetry).

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC misc
window `0x10160000..0x1016FFFF`; no retries on a failed width; one coherent boot per
tuple.
