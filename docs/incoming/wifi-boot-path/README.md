# wifi-boot-path — the boot/bring-up delta that gates the unicast ACK (the SMAC response handshake)

**Lane:** `wifi-boot-path`, 2026-11-28. **HOST-ONLY**: static decode of the pinned local
firmware and the vendor host modules, plus the project's own lane records. No router contact,
no image built, no device write, no UART, no git. No vendor bytes are committed.

**Question.** The stock vendor 5.10 stack associates a WPA2 client on this box with the same
`FIRMWARE.bin` and the same Hi5622 silicon; our clean-room 6.18 stack with byte-exact stock
CPU0 setup (the stock_parity rung, the admission record, both chain pairs) still gets no ACK
to the client's unicast auth. What does the vendor boot/bring-up do that ours does not, at the
PCIe / firmware-load / MAC-SMAC-init / ring level — and, specifically, does anything write the
SMAC per-link entry's `+0x115` byte (the response-builder gate) or the other DTCM levers at
boot?

**Answer (short).** The vendor host driver writes **none** of them — the SMAC per-link entries
are owned by the CPU0 firmware. The gate is a CPU0 TX handshake: the firmware sets `+0x115 = 1`
while it stages a frame and **clears it to 0 on completion** through the per-link pointer slot
`+0x6D8` (set CA `0x5308A`, clear CA `0x531B0`, boot init CA `0xD3BF2`), and stages
`entry+0x40` with the descriptor device address at CA `0x9810A`. Our stock_parity boot showed
`+0x115 = 1, +0x40 = 0` because **our stack never transmitted a host-originated frame before the
client's auth**: the `.mgmt_tx` carrier was fail-closed and the in-driver AP MLME drops probe
responses. The stock's hostapd answers the client's probe request with a probe response
(raw HCC g0/id6 mgmt-TX message) before the auth — that first CPU0 submission opens the gate.
Fix: add a **TX prime** (one mgmt frame via the corrected g0/id6 carrier) after AP start, then
verify read-only that `entry0+0x40 != 0` and `entry0+0x115 == 0`. Do **not** host-write the SMAC
DTCM: the F2 fire did and the SMAC faulted.

Read [REPORT.md](REPORT.md) first; the ordered vendor-vs-ours table is [TABLES.md](TABLES.md)
T6; the attended procedure is [FIRE-RECIPE.md](FIRE-RECIPE.md).

## Deliverables

| file | contents |
| --- | --- |
| [REPORT.md](REPORT.md) | the answer, the `+0x115` settlement, the ordered bring-up compare, the ranked deltas, the exact fix, the story corrections, open items |
| [TABLES.md](TABLES.md) | T1 the response-gate fields, T2 the complete `+0x115` writer set, T3 the CPU0 submit path, T4 the per-link pointer map, T5 the negative host-module census, T6 boot/bring-up checkpoints, T7 bench anchors |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | R0/R1/R1b/R2 rungs, the read-only probe pack, pass/fail/stop rules |
| [tools/kat_bootpath.py](tools/kat_bootpath.py) | self-test, **20/20 PASS** against the pinned local artifacts |
| [evidence/README.md](evidence/README.md) | how the [V] rows are regenerated; derived-only notes |

## Reproduction

```bash
PY=.provision-venv/bin/python
$PY opensource/docs/incoming/wifi-boot-path/tools/kat_bootpath.py    # 20/20 PASS, read-only
```

The self-test reads (never copies) the pinned local artifacts:
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`
(sha256 `7fc87e20…311b`, 928,920 B) and the two vendor host modules under
`rootfs-2.5.24/lib/modules/5.10.201/`. Paths can be overridden with
`BOOTPATH_FW` / `BOOTPATH_PLAT` / `BOOTPATH_WIFI`; on hosts without those artifacts the
self-test fails loudly rather than guessing.

## Lane rules observed

* HOST-ONLY: nothing here contacts the router. The fire recipe is for the Lead/human.
* No vendor bytes in tracked text: only derived annotation (addresses, offsets, mnemonics,
  field values). The raw disassembly excerpts live in local scratch
  (`/home/shibbityshwab/bootpath/`), not in this directory.
* Read-only probes only; the SMAC-DTCM write path is explicitly withdrawn (F2 fault).
