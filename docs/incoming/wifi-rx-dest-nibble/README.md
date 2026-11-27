# wifi-rx-dest-nibble - the chip-manager forward/dest table and the per-dest nibble

**Lane:** `wifi-rx-dest-nibble`. **HOST-ONLY static decode** of the pinned vendor Wi-Fi
firmware (`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...c3ef311b`, **CA = file offset + 0x40000**). No device
contact, no writes, no vendor bytes tracked. Tool:
[tools/fw_destnib_re.py](tools/fw_destnib_re.py) `--selftest` **69/69 PASS**; every
CA/field/value quoted in this lane is asserted there.

**One-line result.** The P22 "forward/dest table" **is the 19-slot module-context
table** (`ctx(k) = 0x119758 + k*0xB40`, stride **0xB40** - the bench note's "0xACC0" is
a misread): the CRX builder's `u8[rxinfo+6]` selects a module context through the
resolver 0xBC524, and the "per-dest nibble" is **`u8[ctx+2]&0xF`**, the module's
destination byte copied into the g1 id13 header's `hdr[1]>>4`. **Nibble 0 = the host
path** (dest record 0, the only wired destination: `hcc_msg_tx` → q0 → "HCC TX Thread"
→ ETE → D2H). Nibbles 1..15 resolve to zeroed dest records and the post fails with
0x8B2D - the silent no-counter drop the 2026-11-28 RX pass saw. **The whole table and
every nibble are written ONLY by the firmware's own boot/create code, and the value is
0 by construction**: the boot init chain 0x49204 fills the table and zeroes the bodies,
and the only `ctx+2` writer in the image is the create helper 0xFE6DC with
`ctx[2] = G[2] = byte[0x170E2A] = 0`. No H2D message and no host write programs a
non-zero nibble; the vendor's stock boot confirms nibble 0 everywhere (the stock census'
"bid byte always 0x01"). The bench's observed 7/7/4/7 is therefore **not a boot default
and not producible by any located writer** - the FIRE-RECIPE discriminates a probe-side
misread from an unlocated writer in one read-only pass.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the four mission answers, the evidence, the honest gaps |
| [TABLES.md](TABLES.md) | the table/record structure, the nibble semantics, the writer census |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only pass: pre/post reads, PASS criteria |
| [PROBES.md](PROBES.md) | the read-only probe pack N0-N8 + interpretation matrix |
| [tools/](tools/) | `fw_destnib_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-dest-nibble/tools/fw_destnib_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-dest-nibble/tools/fw_destnib_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-dest-nibble/tools/fw_destnib_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-dest-nibble/tools/fw_destnib_re.py --probes
```

The tool opens the vendor image in place (never copies it) and emits no firmware bytes.

## Provenance / inputs

* `rxdisp2` (task-242): the P22 probe definition, the builder's dest copy at 0xBA15C,
  the C7 "non-zero nibble = silent drop" inference this lane turns into instruction
  facts.
* `wifi-boot-gate`: the 0x49204 init chain, the G arena, the 0xFE578 lookup arithmetic.
* `wifi-ctx-create` (task-101): the g0 id1 key-0x64 create chain (worker 0x449E4 →
  helper 0xFE6BC), the ctx[0..3] write.
* `wifi-rx-d2h-post` (task-226): `hcc_msg_tx` 0x102760 and `hdr[9] = hdr[1]>>4`.
* `wifi-app-ie` / `wifi-stock-h2d-census`: the vendor header convention
  `hdr[1] = (ctx[2]&0xf)<<4 | 1` and the "bid byte always 0x01" stock fact.
* Bench: `build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (quoted from
  `mem-entries.md` 2026-11-28 01:00).

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC misc
window `0x10160000..0x1016FFFF`; no retries on a failed width; one coherent boot per
tuple. This lane touched no device.
