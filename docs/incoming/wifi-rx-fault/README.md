# wifi-rx-fault - the exception record that names the RX-path fault (mask 0x04000010)

**Lane:** wifi-rx-fault. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B, sha256
`7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`; **CA = file offset +
0x40000**; firmware RAM **phys = 0x40000000 + 0x6B8000 + CA**; chip IO **phys =
0x40000000 + 0x3B8000 + (CA & 0xFFFFF)**; PKTRAM **phys = 0x40000000 + 0x1D8000 +
(CA − 0x01000000)**). Tool: [tools/wifi_rx_fault_re.py](tools/wifi_rx_fault_re.py)
`--selftest` **177/177 PASS**; every CA/field/value below is asserted there. Bench facts are
cited from `mem-entries.md`, `build/evidence-bench-gates/2026-11-28-a1-fire.txt` and the
Lead's **turn-4 record** (quoted in [evidence/turn4-record-decode.txt](evidence/turn4-record-decode.txt)).
Companions: [REPORT.md](REPORT.md), [TABLES.md](TABLES.md), [PROBES.md](PROBES.md),
[FIRE-RECIPE.md](FIRE-RECIPE.md), [evidence/](evidence/).

**Status:** HOST-ONLY. The P-F1 pack captured the record (Lead's turn-4 boot) and it **named
the faulting instruction**: the fault is the firmware's **deliberate BUG() path**, not the
0xB2CE2 list trap. PD12-A is **HELD**; the corrected fix is **PD12-C** (firmware, 4-byte
literal) or the equivalent host-window write **W-PD12C**. The box was not contacted by this
lane; no device write, no firmware byte is reproduced. Grades: **[V]** asserted here from
the pinned image, **[V\*]** bench/Lead record, **[I]** inference, **[U]** needs a device read.

## One-line result

`mask 0x04000010` = **one data abort (bit `1<<4`) + the stock image's `0x0400` software
marker**; the staged frame (CA 0x40008 mask + CA 0x4000C..0x4004F, host phys
**0x406F8008 / 0x406F800C**) shows **w15 = 0xC19D8 = the `str r3,[r3]` of BUG stub
0xC19D6**, tail-called from the **channel-expiry ISR CA 0x46938** (dispatcher event id
**0x22**, record w8/w7; handler slot 0x46939 = w5; the source word 0x40101250 the ISR
cleared = w2; the dispatcher return 0xC2F4D = w14) through the **one-shot service slot
CA 0x118AEC = [0x117C00+0xEEC]**, which the boot prelude CA 0x47D02 stamps with the BUG stub
0xC19D7. The image never installs a real service into that slot, so any channel-expiry event
after the boot prelude is fatal by design. **Fix:** write 0 to the slot (host window write
`BAR0 0x7D0AEC`, or the durable firmware patch **PD12-C**: the pool word CA 0x47DE8
`0x000C19D7 -> 0x00000000`) - the ISR then takes its own `cbz r3` no-service return path
after acking the source. The RX delivery question is unchanged and only observable after
this panic is removed.

## The answers to the task's questions (short form)

1. **Where is the faulting PC/state saved?** The image installs its own five-entry handler
   table at CA 0x40050; every exception stub saves a 17-word frame that the common routine
   CA 0xC6E14 copies to CA 0x4000C..0x4004F (mask OR at 0xC6E90 into CA 0x40008). Layout:
   w0..w12 = r0..r12, w13 = SVC SP, w14 = SVC LR, **w15 = faulting PC** (data abort: exact;
   undef: exact for ARM/32-bit Thumb), w16 = SPSR. Host reads: **0x406F8008 (u32 mask +
   marker)** and **0x406F800C (17 u32)**. The handler parks on 0xCECE and never resumes the
   fault; the frame/dump survive until the next exception. Details: TABLES T1/T2/T4.
2. **What faulted (the turn-4 record)?** A **deliberate BUG() dispatch on the
   channel-expiry one-shot slot**, decoded end-to-end in TABLES T8: event 0x22 -> dispatcher
   CA 0xC2EFC -> ISR CA 0x46938 -> `bx [0x117C00+0xEEC]` = 0xC19D7 -> BUG at CA 0xC19D8.
   The image's only writer of that slot is the boot prelude (CA 0x47D02); it is a one-shot
   hook that is disarmed after boot and can only work if armed from outside the image. The
   earlier candidate families (the 0xB2CE2 list trap, the unchecked rxinfo derefs) are still
   enumerated in TABLES T6 but the record **excludes** them for this boot.
3. **The fix + the probe pack.** [PROBES.md](PROBES.md): P-F0 phase frame, **P-F1 the
   record**, P-F2 crash dump, P-F3 SVC stack, P-F4 counter ladder, P-F5 context state,
   P-F6 VAP identity, P-F7 log ring, P-F8 driver exception count, and the new **P-G** pack
   for the one-shot slots / event blocks / wheel state. Fixes in
   [FIRE-RECIPE.md](FIRE-RECIPE.md): **W-PD12C** (host window write u32 0 to phys
   **0x407D0AEC** / BAR0 0x7D0AEC after the golden gate, before the AP plan - no flash) and **PD12-C**
   (durable firmware: CA 0x47DE8 `0x000C19D7 -> 0`; stock-base artifact sha256
   `2b7d814e…f99739b`, PD4-base `50fb7ab7…2a2db46`). **PD12-A is HELD** (not the fault).

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the record, the mask decode, the turn-4 panic chain, the fix |
| [TABLES.md](TABLES.md) | T1 record/addresses, T2 mask, T3 marker, T4 handler contract, T5 crash dump, T6 candidate families, T7 corrections, **T8 the panic chain**, **T9 the fixes** |
| [PROBES.md](PROBES.md) | the read-only pack P-F0..P-F8 + **P-G** + the decision matrix |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the next fire (W-PD12C), PD12-C build/fire, PD12-B, rollback |
| [PD12C-SLOTZERO.recipe.json](PD12C-SLOTZERO.recipe.json) / [PD12C-PD4-SLOTZERO.recipe.json](PD12C-PD4-SLOTZERO.recipe.json) | the durable PD12-C recipes (stock / PD4 base) |
| [PD12A-LISTTRAP.recipe.json](PD12A-LISTTRAP.recipe.json) / [PD12A-PD4-LISTTRAP.recipe.json](PD12A-PD4-LISTTRAP.recipe.json) | PD12-A, **HELD** (not the turn-4 faulting site) |
| [tools/wifi_rx_fault_re.py](tools/wifi_rx_fault_re.py) | asserted decode, `--panic`, probe generator, `--decode-frame` |
| [evidence/](evidence/) | `selftest.txt` (177/177), `decode.txt`, `tables.txt`, `probes.txt`, `panic.txt`, `turn4-record-decode.txt`, `frame-decode-synthetic.txt`, `pd12a-build.txt`, `pd12c-build.txt` |

## Regenerate

```
.provision-venv/bin/python tools/wifi_rx_fault_re.py --selftest
.provision-venv/bin/python tools/wifi_rx_fault_re.py --decode
.provision-venv/bin/python tools/wifi_rx_fault_re.py --tables
.provision-venv/bin/python tools/wifi_rx_fault_re.py --probes
.provision-venv/bin/python tools/wifi_rx_fault_re.py --panic
.provision-venv/bin/python tools/wifi_rx_fault_re.py --decode-frame <mask> <w0> .. <w16>
```

The tool opens the vendor image in place, asserts every claim, and prints addresses,
mnemonics and literal values only - it never copies the image and never emits vendor bytes.

## Provenance

* Pinned artifact: `recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (sha256 pinned
  above); PD4 artifact `firmware-rescue/FIRMWARE.PD4.bin` (`cfe24bfb…037b1`).
* Bench: the Lead's turn-4 record (`mask 0x04000010`; w15=0xC19D8, w14=0xC2F4D,
  w8=w7=0x22, w5=0x46939, w4=0x17D398, w2=0x40101250; 1 strike at P-F8, 27 frames at
  P-F4); `build/evidence-bench-gates/2026-11-28-a1-fire.txt`; `mem-entries.md` tail.
* Prior lanes re-derived or corrected here: `wifi-rx-post-class` (mask shorthand, log ring),
  `wifi-f1-rx-dispatch` (exception frame layout, crash-dump table, P25/P26),
  `wifi-rom-dump` §8 (ROM slot order: stub 0x103114 = data abort), `wifi-rom-s01` (§6/§7:
  the 0x1BD000 arena), `wifi-irq-unmask` PD2/PD4 (the bench-proven mask mapping, the
  ctx+0x190 rule), `wifi-h2d-send` REPORT-G0ID1-HANDLER, `rxdisp2` (P12/P21/P22),
  `wifi-beacon-driver-id` §3.3 (the channel-expiry ISR 0x46938 clearing the source and
  tail-calling the service), `wifi-fw-wheel` (the deadline wheel), `wifi-fw-ready-gate`
  (the boot prelude one-shot disarm block 0x47CF6-0x47D08), `wifi-fw-postboot` (the
  one-shot slot stamps), `wifi-rx-frame-filter` (PD11).

**Safety:** read-only loads only in the pack; the two fixes are (a) a host-window write of
one u32 and (b) a 4-byte firmware literal patch, both explicit, reversible and documented;
never write CA 0x400392F0; never read the RC misc window 0x10160000..0x1016FFFF. This lane
touched no device.
