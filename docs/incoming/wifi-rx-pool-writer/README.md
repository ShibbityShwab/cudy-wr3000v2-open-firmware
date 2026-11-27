# wifi-rx-pool-writer - the non-CPU writer of the RX pool-body list heads: full candidate census, the verdict, and the discriminator pack

**Lane:** `wifi-rx-pool-writer`. **HOST-ONLY static decode** of the pinned vendor Wi-Fi
firmware (`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...c3ef311b`, **CA = file offset + 0x40000**) and the pinned
vendor modules (`/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_plat.ko`
371,708 B sha256 `27c69791...bba27`, `hi5622v100_wifi.ko` 3,581,748 B sha256
`22fa789a...c7d2`). No device contact, no writes, no vendor bytes tracked. Tool:
[tools/wifi_rx_pool_writer_re.py](tools/wifi_rx_pool_writer_re.py) `--selftest`
**32/32 PASS**; every CA/field/value quoted in this lane is asserted there.

**One-line result.** The bench's pool-body heads (ctx(k) = CA 0x179758 + k\*0xB40,
phys 0x40831758 + k\*0xB40, BAR0 0x831758 + k\*0xB40) hold 8-byte {next,prev} list
cells with CA-form pointers - and **no non-CPU writer has a programmed address range
that reaches the pool region**: the MAC RX DMA's every static device↔RAM target is
below the pool (0x114EDC..0x1180E0 family), the ETE/DR engine writes PKTRAM
(0x01060110..0x01060440) + host DRAM + its register window (0x4003A000-0x4003AFFF),
the SMAC block is registers (0x40042000/0x40062000) + a firmware-filled RAM block
(0x114F18) + a completion ring in the band object (CA 0x174F38), and **neither vendor
module holds a single pool-body address or live pointer value in any file-backed
section** (the vendor's RX rings live in host DRAM; H2D goes through the host-DRAM SR
ring). The list idiom is the firmware's own (0xFDA0C list-head init, 0xFE756-0xFE766
self-linked cells), the nodes thread through the firmware's own runtime data region
(fw 0x10CFB8 beside the group table, fw 0x1195A8 inside the boot-built grp0 dispatch
table, pool-body interiors), and the per-boot head drift (0x179B90 → 0x179BA8) is an
allocator/ordering artifact - so the writer is **CPU code writing through computed
addresses** (the class the rxidx census structurally cannot exclude), with the Wi-Fi
chip's ROM/second core (the ete-engine S0/S1 gap) as the only non-CPU residual. The
FIRE-RECIPE discriminates the agent and the stage in one read-only pass: boot-stage
head sampling (S0-S3), the missing word4 reads, the candidate-engine write pointers
(S4), the two-window readback guard (S5), and the node-chain walk (S6).

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the three mission answers: the candidate census, the verdict, the discriminator |
| [TABLES.md](TABLES.md) | the address map, the pair census, the node map, the census blind spots |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only pass that names the writer with a live datum |
| [tools/](tools/) | `wifi_rx_pool_writer_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-pool-writer/tools/wifi_rx_pool_writer_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-pool-writer/tools/wifi_rx_pool_writer_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-pool-writer/tools/wifi_rx_pool_writer_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-pool-writer/tools/wifi_rx_pool_writer_re.py --probes
```

The tool opens the pinned artifacts in place (never copies them) and emits no firmware
or vendor bytes.

## Provenance / inputs

* `wifi-rx-idx-field` (the mission's base): the writer census F1/F2/F3 and its blind
  spots (this lane's TABLES T7), the pool geometry, the one-table model.
* `wifi-rx-dest-nibble` (CORRECTIONS C1-C4): the live node dumps, the +0x60000 window
  fold, the {next,prev} idiom reading.
* `wifi-ete-engine` / `wifi-ete-init`: the ETE window map, the DR/SR ring model, the
  PKTRAM staging bases, the ROM S0/S1 gap.
* `wifi-rx-smac-complete` / `wifi-smac-start` / `wifi-ppdu-init`: the producer 0xB53A4,
  the completion ring 0xB084C, the SMAC attach block 0x114F18, the band-object region.
* `wifi-rx-mac-delivery` / `wifi-rx-d2h-post`: the delivery chain, the group table, the
  queue routing.
* Bench: `build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` and
  `build/evidence-bench-gates/2026-11-28-rxidx-pass/box-state.txt` (mem-entries
  2026-11-28 01:00 / 02:30), cited, not re-fired.

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC misc
window `0x10160000..0x1016FFFF`; no retries of a failed width; one coherent boot per
tuple. This lane touched no device.
