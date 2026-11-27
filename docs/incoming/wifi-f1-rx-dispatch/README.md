# wifi-f1-rx-dispatch - the firmware-internal F1 RX break: the intake alloc gate, the undef fault, and the next fire

**Lane:** `wifi-f1-rx-dispatch` (the F1 RX-dispatch lane). **HOST-ONLY** static decode of the pinned vendor
Wi-Fi firmware (`rootfs-2.4.15/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256
`7fc87e20...c3ef311b`, **CA = file offset + 0x40000**). No device contact, no writes, no
vendor bytes tracked. Tool: [tools/fw_f1_rxdispatch_re.py](tools/fw_f1_rxdispatch_re.py)
`--selftest` **62/62 PASS** + `--ledger` **8/8**; every CA/field/bench-value below is
asserted there. Grades: **[V]** re-derived here, **[V\*]** prior lane/bench, **[I]**
inference, **[U]** needs a device read.

## One-line result

The F1 is **inside the firmware RX intake, not the CRX builder (C6 is exonerated) and not
the SMAC hardware**. Two named sub-breaks, both measured: **(B1) the producer's message-alloc
gate** - the RX-complete ISR 0xB53A4 ran 10 times, every entry failed its
`0x102822(size 0x14, class 6)` HCC message alloc (the bench's `+0xCCE = 10`; this lane
proves `+0xCCE` is an **alloc-fail** counter, correcting rxdisp2's "post-fail" reading),
so the g2/id3 RX-complete message was **never posted**, `+0xCC1` stays 0 and the whole
consumer chain starves; **(B2) the live-auth undef fault** - the auth stimulus raises an
exception the image stages as **mask 0x04000010 = bit4 undef + bit26 software marker**
(both classified here), which aborts the RX event *before* the producer's entry counter,
so `+0xCC0` never moves on the stimulus. The single read-only pass P25-P29 (the staged
exception frame, the PKTRAM crash dump, the class-6 pool, the IRQ slot table) names the
exact fault site and the exact missing state.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the RX descriptor chain, the exception classification, the C6/C8 verdict, the corrections, the fault-site hypothesis |
| [TABLES.md](TABLES.md) | the exception bitmap, the chain, the producer body, the class-6 pool, the crash-dump records, the trap inventory, the probe conversions |
| [PROBES.md](PROBES.md) | the read-only pack P25-P29 (extends rxdisp2 P20-P24) + the decision matrix |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only fire: ladder, burst, decisions, PASS/abort rules |
| [tools/](tools/) | `fw_f1_rxdispatch_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes/ledger output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-f1-rx-dispatch/tools/fw_f1_rxdispatch_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-f1-rx-dispatch/tools/fw_f1_rxdispatch_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-f1-rx-dispatch/tools/fw_f1_rxdispatch_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-f1-rx-dispatch/tools/fw_f1_rxdispatch_re.py --probes
.provision-venv/bin/python opensource/docs/incoming/wifi-f1-rx-dispatch/tools/fw_f1_rxdispatch_re.py --ledger
```

The tool opens the vendor image in place (never copies it) and emits no firmware bytes.

## Provenance / inputs

* `rxdisp2` (task-242): the C5/C6/C7 decode, the +0xCC1/+0xCCC/+0xCCD counter sites
  (re-verified here), the P20-P24 pack this lane extends.
* `wifi-rx-smac-complete` (task-221): the producer 0xB53A4 and the IRQ dispatch.
* `wifi-rx-mac-delivery` (task-220): the consumer chain and the PPDU pool.
* `wifi-rx-d2h-post` (task-226): the 0x102760 queue routing; `wifi-f1-from-capture`:
  the stock H2D negative (no RX-enable message exists).
* `wifi-abort-rca` + `wifi-rom-flow`: the exception frame layout and the r1 bitmap.
* `wifi-beacon-driver-id`: the +0xCC2 writer (0xC055E) and the SMAC-liveness fact.
* Bench: the 2026-11-27 21:00 P24 fire, 21:30 task-221 fire, 23:45 EDCA fire
  (`build/evidence-bench-gates/2026-11-27-edca-fire/box-state.txt`), quoted from
  `mem-entries.md`.

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC misc
window `0x10160000..0x1016FFFF`; no retries on a failed width; one coherent boot per
tuple. This lane touched no device.
