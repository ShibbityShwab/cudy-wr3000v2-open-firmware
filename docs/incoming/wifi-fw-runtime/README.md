# wifi-fw-runtime — the Hi5622V100 Wi-Fi firmware's runtime architecture (host-only RE reference)

**Status:** complete reference lane, 2026-11-28. **HOST-ONLY**: no router contact, no build, no
flash, no UART. The vendor firmware blob and vendor modules are read in place and **never copied
into this directory**; everything here is derived annotation (addresses, offsets, structures,
decoded instruction sequences).

**The question this lane answers:** the notebook had many lanes that decode *individual*
firmware commands, workers and patches, but no document describing **how the firmware actually
runs**: its boot contract, the RTOS that schedules the core(s), the interrupt/event dispatcher,
the timer and messaging machinery, the memory map (TCM/PKTRAM/WRAM/IO), and the fault path. This
is that document.

## Read this first

* [`REPORT.md`](REPORT.md) — **the reference**: architecture map, entry points, structures,
  memory map, fault path, with per-claim evidence (`[V]` verified here, `[V*]` bench-measured by
  a cited lane, `[I]` inference, `[U]` needs a device read).

## Deliverables

| path | contents |
| --- | --- |
| `REPORT.md` | the firmware runtime architecture reference (10 sections + entry/structure catalogues) |
| `tools/fwrt.py` | this lane's host-only helper: decompile-dump index, capstone decode, literal/branch/word xref census, `movimm` scan, `selftest` (48/48 PASS), `evidence` generator |
| `evidence/header.txt` | image-header word map (entry A/B, crash board, five vectors) |
| `evidence/entry-points.txt` | IRQ trampoline (ARM) + entry B disassembly |
| `evidence/boot-memory.txt` | entry-A boot memory initialiser (ITCM/DTCM copy, BSS/PKTRAM clear) |
| `evidence/scheduler.txt` | scheduler start/main loop, ARM context-switch halves, scheduler body head |
| `evidence/irq-dispatcher.txt` | event dispatcher 0xC2EFC + tick handler 0xC6C88 |
| `evidence/fault.txt` | five exception stubs, common fault routine 0xC6E14, crash-record table |
| `evidence/memory-map.txt` | 21-entry MPU/region table, TCM descriptor math, per-core table, PKTRAM pool |
| `evidence/messaging.txt` | HCC H2D dispatcher 0xC18AC, mailbox wrappers, message alloc/send/free |

## Artifact identity (pinned)

| artifact | identity |
| --- | --- |
| firmware image | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…311b` |
| device ini | `…/hi_wifi/cfg_device_hisi.ini` (ITCM/DTCM/custom-blob loader keys) |
| decompiler dump | `/tmp/ghfw/dump.c` (Ghidra 12.2 headless, base 0x40000) |
| vendor modules | `…/lib/hisilicon/ko/hi5622v100_{plat,wifi}.ko` (read-only, symbols only) |

**Address convention (project-wide):** CPU address CA = file offset + 0x40000. Host BAR0 rules:
firmware CPU = `0x6B8000+CA`; IO CA = `0x3B8000+(CA−0x40000000)`; PKTRAM = `0x1D8000+(CA−0x01000000)`.

## Reproduce

```bash
# from the repo root; stock python3 lacks capstone -> use the provision venv
PY=.provision-venv/bin/python
$PY opensource/docs/incoming/wifi-fw-runtime/tools/fwrt.py selftest        # 48/48 PASS
$PY opensource/docs/incoming/wifi-fw-runtime/tools/fwrt.py dis 0x40064 0x400c4 --arm
$PY opensource/docs/incoming/wifi-fw-runtime/tools/fwrt.py dis 0xc704c 0xc7100
$PY opensource/docs/incoming/wifi-fw-runtime/tools/fwrt.py lit 0xc6e14
$PY opensource/docs/incoming/wifi-fw-runtime/tools/fwrt.py refs 0x10582b8
$PY opensource/docs/incoming/wifi-fw-runtime/tools/fwrt.py evidence evidence   # regenerate evidence/
```

If `/tmp/ghfw/dump.c` is missing, regenerate it with the standard command in `TOOLING.md`
(Ghidra 12.2 headless, `-loader-baseAddr 0x40000`, `DumpFuncs.java`).

## How this lane relates to the rest of the corpus

It is a **synthesis lane**: it does not re-litigate the specialised decodes. Facts owned by other
lanes are cited in the report with their grades (`wifi-rom-flow` boot/vector contract,
`wifi-event-router` event-controller register map, `wifi-fw-wheel` timer-wheel/beacon chain,
`wifi-abort-rca` abort RCA, `wifi-fw-postboot` post-handshake state, `wifi-fw-desc-pool` band/
descriptor-pool, `wifi-firmware-re` image map and host regions, `wifi-hcc-service`/`wifi-fw-audit`
HCC contract). New here (re-derived from the image in this lane):

1. the **boot memory initialiser** (ITCM blade → 0x400000, DTCM blade → 0x410000, BSS
   0x117C00–0x1ADDE0, PKTRAM 0x1000000–0x10E0000) and the **platform custom-info block CA
   0x1B2800** that supplies the blade descriptors;
2. the **21-entry MPU/region table CA 0x106134** and the per-core CP15 c6 programming;
3. the **RTOS**: per-core control block CA 0x173060+0xCC*core, TCB fields (0x238 B), stack-page
   header, scheduler main loop CA 0xC704C, ARM context switch CA 0x102C04/0x102C14, deferred
   dispatch CA 0xC26B8, idle thread CA 0xC6A08, 10-tick quantum;
4. the **IRQ path**: image+0x64 trampoline, event dispatcher CA 0xC2EFC, 64-slot handler table
   CA 0x17D430, per-task last-8-event trace ring, event 0x1D tick handler CA 0xC6C88;
5. the **messaging layer anchors**: HCC instance CA 0x10C190 + H2D bitmap dispatcher CA 0xC18AC,
   PKTRAM netbuf pool CA 0x10582B8 with the static per-type/index buffer map, message router
   registry CA 0x171B6C, message API 0x102822/0x102760/0xBEFF8;
6. the **fault path end-to-end**: exception-seen mask at CA 0x40008, 17-word crash frame staged
   into the image header (0x4000C–0x4004F), per-core fault-notify events 0x22/0x23, three-region
   crash snapshot to PKTRAM CA 0x10DB800, and the **`0xcece` host-recovery spin** at CA
   0x4000010C.

## Limits

* Static-only: no execution, no device read. Device-side facts are cited from prior lanes as
  `[V*]` and not re-measured.
* Open items are listed in REPORT.md §11 (ROM behaviour, CP15 c6 field naming, tick clock,
  runtime-constructed H2D handler pointers, full per-band/per-VAP field decode owned by the
  specialised lanes).
* The decompiler dump merges some data/entry islands into pseudo-functions; every claim was
  cross-checked with a direct capstone disassembly at the cited CA.
