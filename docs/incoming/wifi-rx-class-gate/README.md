# wifi-rx-class-gate - the builder's class-nibble gate 0xB9864 and the dest0-record wiring: the last C6 sub-gate

**Lane:** `wifi-rx-class-gate`. **HOST-ONLY static decode** of the pinned vendor Wi-Fi
firmware (`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...c3ef311b`, **CA = file offset + 0x40000**). No device
contact, no writes, no vendor bytes tracked. Tool:
[tools/wifi_rx_class_gate_re.py](tools/wifi_rx_class_gate_re.py) `--selftest`
**34/34 PASS**; every CA/field/value quoted in this lane is asserted there.

**One-line result.** With the create landed and all 19 dest nibbles resolving to 0 (the
createland pass), the surviving silent drop is the **class nibble**: the builder's gate at
`0xB9864` reads `u8[0x40CCE(frame)-0x1D] >> 4` — the high nibble of the frame node's
`rxinfo[0x13]` (= `slotbase+0x1F`) — and drops the **whole descriptor** (log `0xA6A`,
return `0x8B2D`, **no counter**) unless the nibble is 1 or 2; the mgmt fan-out path
additionally requires **exactly 1** (`0xB9CFE`, log `0x984`). No CPU instruction writes
that byte per frame (machine census over the whole RX frame path); the nibble is stamped
from the **MAC RX class config register** (device-IO `0x400002C4` bits 12-15), which the
firmware's init-time template packer (`0x46FC0`, record `0x16FBB8`) reads — and which
neither the firmware (never writes the block) nor our clean-room host ever programs, so
our boot leaves it at the reset default and every auth frame arrives class 0/3. The
dest0 record and the queue/notifier are **exonerated**: dest0 word0 = 0 is the *by-design*
destination-start index written by the same init that creates the working H2D threads
(`0x47DF8-0x47E70`), and `q0 → customer0 "HCC TX Thread" → ETE → D2H` is the proven-alive
g1 id3 path. The fix is a **host-window precondition write** in the createland W1/W2
pattern (never a firmware patch): the read-only probe pack first proves the live class
byte is 0/3, then the approval-gated **W3** writes class 1 (`0x00001000`) to the config
register once, write-only, never read back.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the four mission answers, the corrections to the bench notes, the evidence |
| [TABLES.md](TABLES.md) | the gate matrix, the dest0 record, the g1 routing, the class provenance, the probe conversions |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only probe pass + the approval-gated W3 fix |
| [tools/](tools/) | `wifi_rx_class_gate_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-class-gate/tools/wifi_rx_class_gate_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-class-gate/tools/wifi_rx_class_gate_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-class-gate/tools/wifi_rx_class_gate_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-class-gate/tools/wifi_rx_class_gate_re.py --probes
```

The tool opens the vendor image in place (never copies it) and emits no firmware bytes.

## Provenance / inputs

* `rxdisp2` (task-242): the C6 gate matrix, the counter ladder, the dest0 queue/customer
  wiring; this lane pins the exact Gclass comparison, the dest0 record content, and the
  post-path failure surface at instruction level.
* `wifi-rx-idx-field`: the rxinfo structure, the normalization field map, the `0x40CCE/
  0x409EA/0x408F8` slot arithmetic, the P-idx-D live-read technique.
* `wifi-rx-dest-nibble` (+ its live corrections C1-C4): the dest-nibble resolution and the
  7/7/4/7 drop - now superseded on the bench by the clean-nibble pass.
* `wifi-rx-create-landing`: the W1/W2 precondition-write pattern and the landed
  `body4 = {4,0,0,0}` state this lane builds on.
* `wifi-rx-crx-gating` (task-164) / `wifi-rx-d2h-post` (task-226): the CRX wire contract and
  the `0x102760` enqueue primitive.
* Bench: `build/evidence-bench-gates/2026-11-28-f1-nibble-clean/box-state.txt`
  (mem-entries 2026-11-28 11:50), quoted not re-fired.

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC misc
window (`0x10160000`-class on the host, `0x4016xxxx` as the firmware aliases it); the W3
write is approval-gated, write-only, never read back; no retries on a failed width; one
coherent boot per tuple. This lane touched no device.
