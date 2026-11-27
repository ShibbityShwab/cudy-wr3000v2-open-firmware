# wifi-5g-tbtt - the SMAC per-link (per-VAP) control block: the last descriptor fetch before the band-1 beacon

**Lane:** `wifi-5g-tbtt`, 2026-11-30 (repo-ledger clock). **HOST-ONLY**:
static decode of the pinned local firmware + a device-free KAT + a read-only
bench probe pack. No device was contacted, no register written, no image
built. **The Lead fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md).

Pinned firmware: `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...311b`; **CA = file offset + 0x40000**.

## What this lane answers

The mission: decode the per-VAP table at **CA `0x00416480 + 0x118*idx`** - the
last thing between the staged 5G beacon and the SMAC hard-MAC's TBTT fetch -
name the one field that can gate the on-air emission, and ship the read-only
probe pack that settles it on the bench.

The short answer: the table is a **per-link (band) SMAC control block in the
SMAC DTCM**, two 280-byte entries (`idx = u8[per-link+1] = band index`). Its
`+0x48` word is the **device-space pointer to the staged beacon descriptor**
(written by the VAP start), its `+0x116` byte is the **beacon/TBTT interval**
(stamped by the beacon build), and its `+0x4C..+0x100` words are the payload
buffers of the nine SMAC message channels (wired to the band object's
descriptors at `+0x410+0x28*idx`). No CPU0 firmware code reads the beacon
fields back and no device register literal names the table: the consumer is
the SMAC side. So **there is no host-visible MAC valid/primed register**; the
last host-visible gate is the per-link **band-index byte** and the `+0x48`
beacon-descriptor pointer, both readable with the pack in this lane. If they
read healthy on band 1 and the band is still silent, the 5G silence is proven
to be the documented hardware ceiling.

**Address-window correction (important for the sibling lane):** the table is
in the SMAC DTCM window and is host-readable at phys **`0x401D6480`** (entry 0)
and **`0x401D6598`** (entry 1), through BAR0 viewport 1 (`0x1C0000..0x1D7FFF
-> device 0x400000`). The FW-RAM formula (`CA + 0x406B8000`) yields
`0x40ACE480`, which is **outside every enabled BAR0 viewport** (viewport 5
ends at `0x408CFFFF`) - that address in `../wifi-fw-record-apply/TABLES.md`
is unmapped and must not be used.

## Files

| file | purpose |
| --- | --- |
| [REPORT.md](REPORT.md) | THE ANSWER, the full instruction-level decode, the decision matrix, honest limits |
| [TABLES.md](TABLES.md) | pins, field map, writers/readers, host windows, phys addresses |
| [PROBE-PACK.json](PROBE-PACK.json) | machine-readable read-only probe pack |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | one attended read-only pass, box procedure |
| [tools/wifi_5g_tbtt_re.py](tools/wifi_5g_tbtt_re.py) | the decoder + device-free KAT (`--selftest` 107/107 PASS) |
| [evidence/](evidence/) | `selftest.txt`, `decode.txt`, `tables.txt`, `probes.txt` |

## Reproduction

```
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-5g-tbtt/tools/wifi_5g_tbtt_re.py
$PY $T --selftest     # 107/107 PASS, exit 0 (device-free)
$PY $T --decode       # = evidence/decode.txt
$PY $T --tables       # = evidence/tables.txt
$PY $T --probes       # = evidence/probes.txt
```

The pinned firmware stays local and uncommitted (`HI5622_FW` / `--fw`
override). The tool never writes an image and never prints firmware bytes: it
prints addresses, mnemonics/operands and derived fields only.
