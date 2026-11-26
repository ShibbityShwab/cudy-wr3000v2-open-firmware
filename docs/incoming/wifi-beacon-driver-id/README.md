# wifi-beacon-driver-id - what actually drives the 2.4 GHz beacon (TBTT block is not it)

**Lane:** `wifi-beacon-driver-id`. **HOST-ONLY static decode** of the pinned
vendor Wi-Fi firmware (`rootfs-2.4.15/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...311b`, **CA = file offset + 0x40000**). No device
contact, no writes, no vendor bytes tracked. Tool:
[tools/wifi_beacon_driver_id_re.py](tools/wifi_beacon_driver_id_re.py)
`--selftest` **319/319 PASS**; every CA/field/value below is asserted there
(the crashed predecessor's 15 failing assertions are fixed in firmware's
favour - each correction is listed in the REPORT).

**One-line result.** The 2.4 GHz beacon cadence is the **per-band SMAC common
timer** (IRQ 51 band0 / IRQ 57 band1 -> ISR CA 0xAEB80 -> band state machine
CA 0x4C6DC on chip+0x14D0 -> reschedule via the firmware deadline wheel
CA 0x41594/0x405C8 on hardware channels 0x40106000/0x40119000), and the
**emission** is the per-band MAC hardware TBTT over the per-link beacon staged
at VAP start CA 0x46394. The firmware TBTT block 0x40101584..AC is the
alternate link-join timing path - all-zero on the WORKING band, so it is NOT
the cadence (the R8b conclusion stands, but with the driver named). The live
band0-vs-band1 discriminator is obj+0xCB9 (**9 vs 0**: band1's common timer
never fired); its static cause is the firmware-internal beacon gate
**0x40101220** (bit1 band0 / bit0 band1), written only by the firmware's own
resume/suspend processors - no host key reaches them, and the band1 arm
(CA 0x4AF0C) is state-machine-only because the VAP-start MAC hook G+0x370 is
NULL with no installer.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the full decode: cadence, emission, the per-band delta, the RX-gate cross-check, the 15 corrections |
| [TABLES.md](TABLES.md) | device-window/IRQ/timer-wheel tables + field map |
| [PROBES.md](PROBES.md) | the read-only differential probe pack (P1-P5) |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only pass + decision matrix |
| [tools/](tools/) | `wifi_beacon_driver_id_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-driver-id/tools/wifi_beacon_driver_id_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-driver-id/tools/wifi_beacon_driver_id_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-driver-id/tools/wifi_beacon_driver_id_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-driver-id/tools/wifi_beacon_driver_id_re.py --probes
```
