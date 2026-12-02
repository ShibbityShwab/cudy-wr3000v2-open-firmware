# C2 - CPU0 INTC/vector registration and the decisive next technique for the frame-record forward flag

**Agent:** c2-intc (shared task-6, Track C-2). **Date:** 2026-12-02.
**Host-only:** no device contact (no rsh/rscp/ping/ssh/UART/TFTP), no image built, no git, no fire proposed by this track.
**Scope:** the pinned CPU0 firmware (/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin,
928,920 B, sha256 7fc87e20...c3ef311b) and the SMAC image it carries; every claim re-derived in place.
Grades: **[V]** re-derived this operation from a named local artifact (regen below); **[V*]** committed
lane/bench datum; **[I]** inference; **[U]** unknown / needs a device read.

## 0. THE ANSWER (one paragraph)

The CPU0 interrupt registration path is fully mapped, and it does **not** obtain the INTC base from any
'device-base map': the image entry **CA 0x46970** (the ROM-loaded entry A - present in no committed
decompiler dump) programs the ARMv7-R **MPU** from the 21-entry region table at **CA 0x106134** (the INTC is
region 13 of that table: base **0x40160000**, DRSR 0x19 = 8 KiB enabled, DRACR 0x1110), then zeroes the RAM
event-handler record at **0x17D398**, derives its count word (([0x40161004] & 0x1F) + 1) << 5 (= 0x60 on
this silicon class), installs three default handlers (id 0 -> **0xC2080**, id 1 -> **0xC20A2**,
id 0x1D -> **0xC6C88**), fills the default priority/target/enable words, and calls the controller init
**CA 0xC3024** (global enable 0x40160100=1, threshold 0x40160104=0xFF, config 0x40160108=3, priorities).
The hardware IRQ vector is the ROM vector 6 -> **CA 0x40064** (ARM trampoline) -> dispatcher **CA 0xC2EFC**:
pending = [0x4016010C], id = pending & 0x3FF, handler = (id <= 0x5F) ? [0x17D398 + 0x98 + 4*id] : 0, then
cpsie i; blx handler; cpsid i, then EOI [0x40160110] = pending. The 2.4 GHz and 5 GHz SMAC RX-complete
sources are registered from the **per-band init CA 0xD1B68** (called by the boot task **CA 0x47624** at
CA 0x48314) as CPU0 event ids **0x31 (49)** -> handler **0xB54C9** (wrapper 0xB54C8) and **0x37 (55)** ->
handler **0xB54BD** (wrapper 0xB54BC), both priority 5, each followed by an enable 0xC6FF4(id) writing the
W1S bit 1<<(id&31) into 0x40161100 + 4*(id>>5) (id 0x31 -> bit 17 of 0x40161104 = 0x00020000; id 0x37 ->
bit 23 = 0x00800000). Both wrappers load the per-band object from RAM 0x180814+8 / +0x1C and tail-branch
into the common producer body **CA 0xB53A4**. The 'smac_* name table' is **not** a CPU0 build artifact and
not a registration table: it is the **SMAC DTCM initial data half** at file 0xE252C+0x140 (CA 0x12266C), it
has **zero** references from the CPU0 image, and it is referenced by **45 PC-relative literal loads inside
the SMAC ITCM image** (DTCM-local name pointers 0x10140..0x10664, one per ISR/msg_proc wrapper); the actual
registration tables are CPU0 RAM 0x17D398+0x98+4*id (60 entries, filled by registrar CA 0xC74B0) and SMAC
DTCM 0x107B8[slot] (filled by SMAC registrar ITCM 0x90), with the SMAC RX-complete slots **0x24 / 0x30** ->
handlers **0x2A98 / 0x2980**. Two qemu-system-arm playbacks were run and reproduce the dispatcher and the
registrar exactly (sections 5.1/5.2). The frame-record / info[+6] forward-flag writer is **not reachable
with the committed Ghidra dump** because that dump is structurally blind to the hardware-entry/
indirect-call layer (0 of the 16 checked entry/registration/RX-root functions are present, while 5 of their
callees are); the decisive next technique is a **seeded decompile** plus a **qemu+gdb watchpoint replay** of
the RX producer interrupt path, with exact seeds, patch recipe, host-phys probes and expected observables in
section 7.

### 0.1 Corrections to prior claims (carry these)

| # | prior claim | re-derivation | grade |
| --- | --- | --- | --- |
| C-1 | 'the device-base map at CA 0x1061E0 points at the intc base 0x40160000 but it is a computed access' (next/DECODE-PLAN.md Track C; echoed in task-6) | **wrong object and wrong offset.** CA 0x106134 is the ARMv7-R MPU region table (21 x 16 B records {u32 region#, u32 base, u32 DRSR, u32 DRACR}, consumed by CA 0xC2020 whose callers are CA 0x46E0A and CA 0xC743C). The INTC record is at **CA 0x106204-0x106213**: {0x0D, 0x40160000, 0x19, 0x1110}. CA 0x1061E0 is the DRACR word of region 10 (base 0x40040000). It is an MPU map, not a device-base lookup; **no instruction computes the INTC base from it** - all 24 INTC MMIO literals in the image are direct PC-relative loads (sec. 4). | [V] |
| C-2 | 'the build-artifact function-name table ... with NO literal references' (task-6 / DECODE-PLAN) | **the names are runtime SMAC data, not a CPU0 build artifact.** The 45 smac_* names are the SMAC DTCM initial-data half (file 0xE252C+0x140 = CA 0x12266C, loaded by entry A to CA 0x410000). CPU0-image references to them: **0**. SMAC-ITCM references: **45 ldr literal loads** of DTCM-local pointers 0x10140..0x10664 (sec. 3). | [V] |
| C-3 | 'the RX-complete ISR entry is not recoverable from the name table; the interrupt-registration path is [U]' (DECODE-PLAN) | **recoverable; the registration path is now decoded end-to-end** (sec. 2). The name table is not a registration table at all; the registration is the CPU0 handler table 0x17D398 and the SMAC handler table 0x107B8, both decoded here. | [V] |
| C-4 | prior registry decodes (wifi-rx-smac-complete, wifi-irq-unmask) for dispatcher/enable/raise/priority/producer | **re-derived and confirmed**, with the qemu playback as an independent dynamic check; two refinements: the dispatcher writes the **full 32-bit pending word** to EOI (not the 10-bit id), and the registrar's target-core table is [0x105F8C + 3*id + 2] with a byte-lane write at 0x40161800 + (id & ~3). | [V] |

## 1. Conventions and artifacts

* CPU0 image: file 0x0..0xD7BC3 <-> CA 0x40000..0x117BC3 (CA = file + 0x40000).
* SMAC ITCM half: file 0xD7BC4..0xE252B (SMAC-local 0; loaded to CA 0x400000 by entry A).
* SMAC DTCM half: file 0xE252C..0xE2C97 (SMAC-local 0x10000; loaded to CA 0x410000).
* Pinned decompile dump: /home/shibbityshwab/fwruntime/dump.c (Ghidra 12.2, raw base 0x40000, 1812 functions, CA-addressed). Second dump /home/shibbityshwab/vendorassoc/fw-dump.c.
* ROM dump: /home/shibbityshwab/staging-fi/rom16k.bin (16 KiB, sha256 fcfd464f...8faa4).
* Tools used: capstone 5.0.7 (.provision-venv/bin/python) for instruction/literal census; the Ghidra dump for coverage comparison; qemu-system-arm (A15, -M virt) for the two playbacks; GNU arm-none-linux-gnueabihf-{as,ld,objdump,nm} from build/linux-kbuild/toolchain/bin to build the harness.
* No vendor bytes are reproduced here; only addresses, ids, mnemonics, small instruction windows and derived values.

## 2. The CPU0 interrupt/registration path (re-derived)

### 2.1 ROM vector -> image trampoline

| stage | CA | facts |
| --- | ---: | --- |
| ROM ARM vector table | ROM 0x00..0x1C | 8 x ldr pc,[pc,#imm]; IRQ slot ROM 0x18 loads ROM 0x34 = **0x00040064** [V] |
| image ARM trampoline | **CA 0x40064** | sub lr,lr,#4; srsdb sp!,#0x13; cps #0x13; push {r0-r12}; ... blx 0xC2EFC; on return a deferred-dispatch call to CA 0x103B50 when the nesting page word is non-zero; rfeia sp! [V] |
| FIQ dispatcher | **CA 0xC2EEC** | r3=[0x17D398]; r3=[r3+0x94]; if (r3) bx r3 -> the FIQ slot at 0x17D42C [V] |
| IRQ dispatcher | **CA 0xC2EFC** | below [V] |

### 2.2 The IRQ dispatcher CA 0xC2EFC (Thumb-2)

Literal pool: CA 0xC3010 -> 0x4016010C (pending), 0xC3014 -> 0x17D398 (record base), 0xC3018 -> 0xFFFFF000 (stack page mask), 0xC301C -> 0x17D3D8 (dispatch lock, record base+0x40), 0xC3020 -> 0x40160110 (EOI). Instruction-level semantics:

1. r7 = *(u32*)0x4016010C; r8 = r7 & 0x3FF; r5 = (r8 <= 0x5F) ? *(u32*)(0x17D398 + 0x98 + 4*r8) : 0 (the handler array therefore starts at **0x17D430**); if the record's base+0x74 == 1 a latency/instrumentation side path at CA 0xC2F7E runs, else:
2. increment nesting busy word at (sp & 0xFFFFF000) + 8, timestamp, lock 0x17D3D8;
3. unlock, cpsie i, blx r5 if non-zero, cpsid i;
4. **EOI: *(u32*)0x40160110 = r7** (the full 32-bit pending word, not just the id);
5. lock, decrement the nesting word, return.

Verified dynamically in experiment 1 (sec. 5.1), including the exact bound (0x5F inclusive), the 0x98 + 4*id array offset, the full-word EOI, and the 'id > 0x5F -> no handler but EOI still written' behaviour.

### 2.3 The handler record at 0x17D398 (RAM)

| offset | size | content | written by |
| ---: | ---: | --- | --- |
| +0x00 | u32 | count word = (([0x40161004] & 0x1F) + 1) << 5; 0x60 expected on this silicon class (matches the committed [V*] bench read 0x60) | entry A CA 0x46E86-0x46E94 |
| +0x40 | u32 | dispatcher lock object (0x17D3D8) | used by CA 0xC2394/0xC2730 |
| +0x74 | u32 | dispatch instrumentation selector (==1 -> latency path) | writer [U] |
| +0x94 | u32 | **FIQ handler slot** (0x17D42C) | boot task CA 0x47624 at CA 0x47D08 writes CA 0xC19D1 **conditionally** (only when the CA 0xBC1DC(5) probe returns 0) [V]; live value [V*] 0xC19D1 |
| +0x98 | 0x180 | **handler array 0x17D430[0x60]** | zeroed by entry A (memset(0x17D430, 0, 0x180) at CA 0x46E5C-0x46E66), then defaults + registrar |
| +0xB78 | lock | registration/enable lock object (0x17DF10) | used by CA 0xC74B0 / CA 0xC6FF4 |

Defaults installed by entry A: **id 0 -> 0xC2080** (bx lr no-op), **id 1 -> 0xC20A2** (per-core CPU-ID read + flag set), **id 0x1D -> 0xC6C88** (scheduler tick; writes 0x4016060C then per-core bookkeeping). Ids 0,1,2,0x1D are below the enable primitive's legal range (0x10..0x5F) and are enabled by the controller-init defaults [V code; semantics of the 0x40161380 write [U]].

### 2.4 Controller init CA 0xC3024 (called from entry A at CA 0x46EDA)

| write | value | note |
| --- | --- | --- |
| 0x40161380 (word) | 0xFFFFFFFF | clear/force bank (semantics [U]) |
| 0x40161400..0x4016141C (8 words) | 0xFFFFFFFF, then priorities | priority block |
| 0x40160104 | 0xFF | priority threshold (0xC1A3C compares priority<<4 against it) |
| 0x40160108 | 3 | config |
| priorities of ids 0, 1, 2, 0x1D | 0xE via CA 0xC1A3C | failure -> deliberate BUG (write to 0 + udf) |
| 0x40160100 | 1 | **controller global enable** |

Entry A also performs the event-controller support-block writes at 0x40105024/28/2C/30/34/38/44/48 (values 0x1A, 3, 0x70, 0x301, 0x50A, 0x50, 0x7FF, 3) and writes 0x40161000 = 0 then 1, reads 0x40161004 for the count, and runs the fill loops at CA 0x47496 / 0x474A0 / 0x474AA (priority words 0x40161400+, target-core words 0x40161800+ = 0x01010101 per 4-id group, and 0xFFFFFFFF into 0x40161180+/0x40161380+ per 32-id bank). Semantics beyond the writes are [U]; the writes are [V].

### 2.5 Registration primitives

| function | CA | semantics (verified) |
| --- | ---: | --- |
| wrapper | **0xC6DA2** | (id r0, prio r1, handler r2): rejects NULL handler; rejects id > 0x5F with the BUG path; tail-calls registrar |
| registrar | **0xC74B0** | lock 0x17DF10; if [0x17D398 + 4*id + 0x98] != 0 return -1 (no duplicate); store handler; call priority CA 0xC1A3C; for id > 0x1F and id < count, load target-core byte from [0x105F8C + 3*id + 2] and write it into the id's byte lane of 0x40161800 + (id & ~3); return 0 |
| enable | **0xC6FF4** | validates 0x10 <= id <= 0x5F and id < [0x17D398]; W1S write 1<<(id&31) to 0x40161100 + 4*(id>>5); returns 0 / -1 |
| raise | **0xC6DB8** | validates as enable; writes the same bit to 0x40161180 + 4*(id>>5) and the mirror 0x40161280 + 4*(id>>5) |
| priority | **0xC1A3C** | (id, prio); validates (prio<<4) < u8[0x40160104] and id < count; writes prio<<4 into the id's byte lane of 0x40161400 + (id & ~3) |

All five were executed under qemu (sec. 5.2) and produced exactly the predicted table/MMIO words.

## 3. The registration path map (deliverable a+b)

Table: id, priority, handler word stored in 0x17D430+4*id, registration call site, subsystem. All values [V].

### 3.1 Per-band init CA 0xD1B68 (SMAC IRQs; called from the boot task at CA 0x48314)

Band selector: the function branches on the per-band config byte at [0x17FCA8 + 0xB68] (0 -> band-0 set, 1 -> band-1 set, else log + error return). Each registration is followed by its enable.

| band | id (dec) | prio | handler | registrar call site | enable call site | role (from the handler wrapper) |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0x2F (47) | 5 | 0xAEC94 | CA 0xD1EF4 | CA 0xD1EFA | SMAC event wrapper A |
| 0 | **0x31 (49)** | 5 | **0xB54C8** | CA 0xD1F04 | CA 0xD1F0A | **RX-complete 2.4 GHz -> body 0xB53A4** |
| 0 | 0x32 (50) | 5 | 0xB0D50 | CA 0xD1F14 | CA 0xD1F1A | SMAC TX status (shared with 0x53) |
| 0 | 0x33 (51) | 5 | 0xAEC68 | CA 0xD1F24 | CA 0xD1F2A | SMAC event wrapper C |
| 0 | 0x34 (52) | 5 | 0xAEB74 | CA 0xD1F34 | CA 0xD1F3A | SMAC event wrapper D |
| 0 | 0x52 (82) | 0xE | 0xAE48C | CA 0xD1F44 | CA 0xD1F4A | SMAC event wrapper |
| 0 | 0x53 (83) | 5 | 0xB0D50 | CA 0xD1F54 | CA 0xD1F5A | SMAC TX status |
| 0 | 0x3B (59) | 5 | 0xB0C44 | CA 0xD1F64 | CA 0xD1F6A | SMAC event wrapper |
| 1 | 0x35 (53) | 5 | 0xAEC88 | CA 0xD21DC | CA 0xD21E2 | SMAC event wrapper |
| 1 | **0x37 (55)** | 5 | **0xB54BC** | CA 0xD21EC | CA 0xD21F2 | **RX-complete 5 GHz -> body 0xB53A4** |
| 1 | 0x38 (56) | 5 | 0xB0D44 | CA 0xD21FC | CA 0xD2202 | SMAC TX status (shared with 0x55) |
| 1 | 0x39 (57) | 5 | 0xAEC5C | CA 0xD220C | CA 0xD2212 | SMAC event wrapper |
| 1 | 0x3A (58) | 5 | 0xAEB68 | CA 0xD221C | CA 0xD2222 | SMAC event wrapper |
| 1 | 0x54 (84) | 0xE | 0xAE480 | CA 0xD222C | CA 0xD2232 | SMAC event wrapper |
| 1 | 0x55 (85) | 5 | 0xB0D44 | CA 0xD223C | CA 0xD2242 | SMAC TX status |
| 1 | 0x3C (60) | 5 | 0xB0C38 | CA 0xD224C | (shared tail, CA 0xD1F6A) | SMAC event wrapper |
| 0/1 | 0x3D (61) | 5 | 0xAEA1C | CA 0xD3F62 | CA 0xD3F6A | SMAC event wrapper |

### 3.2 The two RX wrappers and the common producer body

| stage | CA | facts |
| --- | ---: | --- |
| wrapper 2.4 GHz | **0xB54C8** | r3 = 0x180814; r0 = [r3+8]; b 0xB53A4 |
| wrapper 5 GHz | **0xB54BC** | r3 = 0x180814; r0 = [r3+0x1C]; b 0xB53A4 |
| producer body | **0xB53A4** | status gate [[r0+0x2A0]+0xE8] bit2 -> early return; per-band entry counter u8[r0+0xCC0]++; dequeue 0xB084C(r0+0x348, &out, 3); SMAC ack [[r0+0x2A0]+0xE4] = 4; received-frame chain 0xB0C88; unlink 0xB2BD8; build 20-byte group-2/id-3 message (frame chain into hdr[0xC], band object into hdr[0x14]); post 0x102760; re-arm 0xB52F0 |
| consumer | **0xBBC9C** | group-2/id-3 handler; reads hdr[0x14]/hdr[0xC]; splices the chain; calls per-frame decoder 0xBA1C8 |
| per-frame decoder | **0xBA1C8** | once per frame -> 0xB9780 |
| CRX builder | **0xB9780** | host-visible group-1/id-13; **forward-flag gate info[+6] at 0xBA0FC/0xBA134** (the target of Track C) |

### 3.3 Other CPU0 registrations (complete census; [V])

Entry A (CA 0x46970): id 0x40 -> 0x40670 prio 5 (CA 0x46F70, **no enable call found**); id 0x42 -> 0x4065C prio 5 (CA 0x46F7A, no enable call found); id 0x3E -> 0x461B6 prio 5 (CA 0x47200) + enable (CA 0x47206); id 0x3F -> 0x46848 prio 5 (CA 0x47212) + enable (CA 0x47218).
Boot task (CA 0x47624): id 2 -> 0xC20F8 prio 0 (CA 0x47CE0); id 0x46 -> 0x40524 prio 5 (CA 0x4821A); FIQ slot conditioning + group table registrations (CA 0x47CE4 writes 0xDEAF to CA 0x4000010C; CA 0x48338/0x48346 register the firmware HCC group tables, not INTC).
pcie_msg_init CA 0x49334: id 0x2D -> 0x462F8 prio 5 (CA 0x496CA) + enable; id 0x2E -> 0x4624C prio 5 (CA 0x496DC) + enable; id 0x4C -> 0x40294 (CA 0x49800) + enable; id 0x4E -> 0x402A0 (CA 0x4980C) + enable (the H2D/D2H mailbox events).
Dynamic site CA 0xBEE40: id read from [device_obj+0x114], prio u8[..+0xC1], handler 0x46938, with a raise (0xBEE2E) and enable (0xBEE46) - the only runtime-computed INTC id [V site; object semantics [U]].
Scheduler timer: id 0x1D registered by the entry-A default and enabled at CA 0xC708C (from CA 0xC704C).

## 4. The '0x1061E0 device-base map' is the ARMv7-R MPU region table (correction)

* Table base **CA 0x106134**, 21 records of 16 B; consumed by the function at **CA 0xC2020** (MMU off -> for r5 in 0..0x14: CA 0xC19F8(0x106134 + 16*r5) -> MMU on; [V] callers CA 0x46E0A and CA 0xC743C; this function is itself absent from the committed dump).
* Record layout, recovered from the writer **CA 0xC19F8** [V]: {u32 region#, u32 base(DRBAR), u32 size+enable(DRSR), u32 access(DRACR)} -> mcr p15,0,r#,c6,c2,0 (region), c6,c1,0 (base), c6,c1,2 (size/enable), c6,c1,4 (access). A failed size-mask check returns 1<<region# (the function returns an AND of the 21 results).
* The INTC region is **region 13 at CA 0x106204**: {0x0D, 0x40160000, 0x19, 0x1110} - DRSR 0x19 = enabled, 8 KiB -> this is the 0x40160000..0x40161FFF window used throughout.
* **CA 0x1061E0 is not the INTC record**: it is DRACR of region 10 (base 0x40040000).
* **No computed INTC base exists.** Whole-CPU0-image census [V]: 27 little-endian words fall in 0x40160000..0x40161FFF; 24 are literal-pool words each loaded by a PC-relative ldr (dispatcher CA 0xC2F00/0xC2F4E; controller init CA 0xC3028/0xC3050/0xC308C; priority CA 0xC1A3E/0xC1A58; enable CA 0xC7026; registrar target CA 0xC750C; entry-A init CA 0x46E7A-0x46EBE; doorbell 0x40161F00 at CA 0x473E4/0xC20E4/0xC6E6A; scheduler timer words 0x401606xx at CA 0xC6C8E/0xC7074/0xC707A/0xC7080); 1 is the MPU-table data word at CA 0x106208; 2 are unaligned false positives. There is **no movw/movt-formed 0x4016xxxx address anywhere in the CPU0 image** [V]. So the INTC init is literal-based; the MPU table only maps the window.

## 5. Concrete experiments (deliverable d)

Both experiments are host-only: they copy the pinned image bytes locally, patch only the listed literal words / NOP the listed external calls, and run the firmware's own instruction encodings under qemu-system-arm -M virt (RAM at 0x40000000, so the patched code sees RAM where the hardware would see MMIO; UART at 0x09000000 prints results). The harness, linker script and block generator are committed next to this report (C2-qemu-gen.py, C2-qemu-harness.s, C2-qemu-link.ld); the patched blocks are generated locally and never committed. The exact recipe is Appendix A.

### 5.1 Experiment 1 - IRQ dispatcher playback (CA 0xC2EFC relocated to RAM)

Serial output observed (one line per case; req = synthetic pending word at 0x4016010C, eoi = word read back from 0x40160110, marker = the handler's store word 0x48414E44):

    DISP req=00000031 eoi=00000031 marker=48414E44
    DISP req=0000005F eoi=0000005F marker=48414E44
    DISP req=00000060 eoi=00000060 marker=00000000
    DISP req=000003FF eoi=000003FF marker=00000000
    DISP req=10000031 eoi=10000031 marker=48414E44
    DISP req=00000000 eoi=00000000 marker=00000000
    DISP req=00000031 eoi=00000031 marker=00000000

What it settles [V]:
1. pending word read from **0x4016010C**; id = low **10 bits**;
2. bound **id <= 0x5F** is inclusive (0x5F dispatches), 0x60/0x3FF do not;
3. handler fetched at **0x17D398 + 0x98 + 4*id** (case 7 loads slot 0x47 but the pending id is 0x31 -> handler not called);
4. EOI writes the **entire 32-bit pending word** to **0x40160110** (case 10000031);
5. EOI is written even when no handler dispatches;
6. the handler runs inside the dispatcher's cpsie i / cpsid i bracket (and the only other calls in the path are the stubbed lock/timestamp helpers).

### 5.2 Experiment 2 - registration-path playback (registrar CA 0xC74B0, priority CA 0xC1A3C, enable CA 0xC6FF4)

Serial output observed:

    REG rc=00000000 slot31=000B54C9 tgt=00000100
    DUP rc=FFFFFFFF
    PRIO word30=00005000
    EN 0x31 word=00020000
    EN 0x37 word=00800000

What it settles [V]:
1. registrar **CA 0xC74B0(id=0x31, prio=5, handler=0xB54C9)** returns 0 and stores **0x000B54C9** at 0x17D398 + 0x98 + 4*0x31 - the exact RX-complete 2.4 GHz handler word a live boot must hold;
2. a duplicate registration returns **-1** (the registrar refuses to overwrite a non-zero slot);
3. target-core write: [0x40161800 + 0x30] becomes **0x00000100** (target byte 0x01 = core 0, byte lane (id & 3)*8), fed from [0x105F8C + 3*id + 2];
4. priority write: [0x40161400 + 0x30] becomes **0x00005000** (prio 5 << 4 in the id's byte lane);
5. enable writes: id 0x31 writes **0x00020000** (bit 17) into [0x40161104]; id 0x37 writes **0x00800000** (bit 23) into the same word. Therefore after the per-band init the live INTC enable word for both RX-complete sources is expected to have **0x00A00000** (if both bands were initialised; 2.4 GHz only -> 0x00020000) [I for the live value; V for the write semantics].

### 5.3 Limits of the experiments

* The dispatch record (0x17D398) and handler table are relocated into RAM, and the dispatcher's external calls (timestamp/lock/unlock) were NOP-ed; the experiment exercises the dispatch semantics, not the firmware's own locking or the real SoC's INTC. It does not prove that the real controller de-asserts the pending word on EOI (hardware [U]).
* The registrar playback NOPs the lock calls and the (stubbed) priority call is replaced by setting the success register directly; the priority block itself was played back separately. The target-core and enable writes are the firmware's own instructions with the original literals (except the relocated record base).
* Neither experiment touches the device.

## 6. Why the committed dump could not reach the frame-record writer

The committed dump (1812 functions) is **structurally blind to the hardware-entry / indirect-call layer**. Coverage census against the entries decoded here [V, exact lookup in dump.c function index]:

| function | CA | in dump? |
| --- | ---: | --- |
| image entry A | 0x46970 | **MISSING** |
| boot task (creates registration) | 0x47624 | **MISSING** |
| IRQ dispatcher | 0xC2EFC | **MISSING** (FIQ dispatcher 0xC2EEC is present and ends immediately before it) |
| controller init | 0xC3024 | **MISSING** |
| registrar / wrapper / priority | 0xC74B0 / 0xC6DA2 / 0xC1A3C | **MISSING** |
| MPU setup / entry writer | 0xC2020 / 0xC19F8 | **MISSING** |
| per-band init | 0xD1B68 | **MISSING** |
| default handlers | 0xC2080 / 0xC20A2 / 0xC6C88 | **MISSING** |
| RX wrappers / producer body | 0xB54C8 / 0xB54BC / 0xB53A4 | **MISSING** |
| RX consumer / per-frame decoder | 0xBBC9C / 0xBA1C8 | **MISSING** |
| CRX builder / frame chain / dequeue / unlink / HCC post | 0xB9780 / 0xB0C88 / 0xB084C / 0xB2BD8 / 0x102760 | present |
| enable / raise | 0xC6FF4 / 0xC6DB8 | present |

Root cause: these functions are reached through **hardware vectors** (0x40064) and **indirect handler-table calls** (blx r5 in 0xC2EFC, table dispatch in 0x102866/0xFD7E8) - addresses that appear only as data in tables/registration calls, so a call-graph-based analysis never creates them as functions. The frame-record/forward-flag writer sits downstream of exactly those entries; this is the concrete reason the last layer stayed unreachable, and it is fixable (sec. 7).

## 7. Decisive next technique for the Frame Record / info[+6] forward-flag writer (deliverable e)

### 7.1 Exact entry points of the interrupt path into the RX frame record

    ROM IRQ vector (ROM 0x18 -> 0x34 = CA 0x40064)
     -> CA 0x40064  (ARM trampoline, saves context)
     -> CA 0xC2EFC  (dispatcher; pending = CA 0x4016010C, handler array CA 0x17D430 = 0x17D398+0x98)
     -> CA 0x17D430 + 4*0x31 = slot 0x31 = 0xB54C9 / +4*0x37 = slot 0x37 = 0xB54BD
          (live words a boot must hold; see 7.4 probes)
     -> CA 0xB54C8  (2.4 GHz wrapper: band obj = [0x180814+8])   CA 0xB54BC (5 GHz: [0x180814+0x1C])
     -> CA 0xB53A4  producer body:
            band_obj = r0; smac_ctx = [band_obj+0x2A0]
            gate: [smac_ctx+0xE8] bit 2 set -> return
            counter: u8[band_obj+0xCC0]++                      <- host-readable proof of execution
            dequeue: 0xB084C(band_obj+0x348, &out, 3)
            ack:     [smac_ctx+0xE4] = 4                       <- host-readable proof of execution
            frame record chain: 0xB0C88 (-> hdr[0xC] of the 20-byte HCC message)
            post:    0x102760 (group 2 / id 3)
     -> consumer: 0xBBC9C (group-2/id-3 handler) -> 0xBA1C8 per frame -> 0xB9780
     -> forward-flag gate in 0xB9780: 0xBA0FC / 0xBA134 reads info[+6]

The writer of info[+6] is therefore either inside **(i)** the chain producer at 0xB0C88 (record build) or **(ii)** the message consumer 0xBBC9C -> 0xBA1C8 (record re-read/copy). Both roots are missing from the dump; both are now reachable with the seeds below.

### 7.2 Technique A (static, cheap) - seeded Ghidra decompile

Create a **fresh** raw-import project (-processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000) and seed these entries (ARM mode for the vector stubs, Thumb for the rest), then analyze:

| seed | mode | why |
| --- | --- | --- |
| 0x40064, 0x103090, 0x1030BC, 0x1030E8, 0x103114, 0x103140 | ARM | ROM-vector/trampoline layer |
| 0x46970 (entry A), 0x47624 (boot task) | Thumb | intc init + registration driver |
| 0xC2EFC, 0xC2EEC | Thumb | IRQ / FIQ dispatch |
| 0xC3024, 0xC74B0, 0xC6DA2, 0xC6FF4, 0xC6DB8, 0xC1A3C, 0xD1B68 | Thumb | registration primitives / per-band init |
| 0xC2080, 0xC20A2, 0xC6C88, 0xC20F8, 0x40294, 0x402A0, 0x462F8, 0x4624C, 0x461B6, 0x46848, 0x40670, 0x4065C, 0x40524, 0x46938 | Thumb | registered handlers |
| 0xAEC94, 0xB54C8, 0xB0D50, 0xAEC68, 0xAEB74, 0xAE48C, 0xB0C44, 0xAEC88, 0xB54BC, 0xB0D44, 0xAEC5C, 0xAEB68, 0xAE480, 0xB0C38, 0xAEA1C | Thumb | per-band SMAC handlers |
| 0xB53A4, 0xBBC9C, 0xBA1C8 | Thumb | producer body / consumer / per-frame decoder |

Then decompile in this order: 0xB53A4 (producer; its calls 0xB084C/0xB0C88/0xB2BD8/SMAC ack are already in the dump with their layouts), then the record builder 0xB0C88, then 0xBBC9C -> 0xBA1C8 -> 0xB9780 and diff the record fields against the info[+6] read at 0xBA0FC/0xBA134. Deliverable: the store PC, the base register, and the predicate that sets it.

### 7.3 Technique B (dynamic, decisive) - qemu playback of the RX producer with a GDB watchpoint

The harness pattern of sec. 5 is proven; extend it to the producer:

1. Relocate a **single contiguous block** starting at CA 0xB53A4 through the 5 GHz wrapper's literal pool (CA 0xB53A4..0xB54D3, 0x130 B) into RAM (e.g. 0x48006000). Because the wrappers and the body preserve their PC-relative branches, keep the whole span together; patch only absolute literals: 0x180814 -> RAM band-obj array in the wrappers; the body's own literal-pool addresses (0x41CDE/0x41F90 log calls, 0x102822 alloc, 0x102760 post, 0xB52F0 re-arm) can be NOP-ed one at a time while walking the chain.
2. Build a RAM band object at 0x4807C000: [+0x2A0] = 0x4807C200 (SMAC ctx stub), [+0x348] = ring stub, [+0x66C] = list head, [+0xCC0] = 0. SMAC ctx stub: [+0xE8] = 0 (gate clear), [+0xE4] = 0 (ack). Pre-populate the completion ring so 0xB084C returns a synthetic frame record whose +6 byte is the watch target; the chain node pointer goes to 0xB0C88.
3. Run under qemu-system-arm -M virt -m 256 -nographic -kernel harness.elf -gdb tcp::1234 -S; attach arm-none-linux-gnueabihf-gdb and set watch *(unsigned char*)(<record>+6), then continue. The watchpoint fires at the **first store to info[+6]** with the writer PC and the base register.
4. Expected observables: watchpoint PC = the writer; -d in_asm log shows the execution order 0xB54C8 -> 0xB53A4 -> 0xB0C88/0xBA1C8 -> 0xB9780; the pending-word/handler dispatch is already proven by experiment 5.1 (use the same trick if starting from the vector).
5. If the writer turns out to be inside the consumer (0xBBC9C/0xBA1C8), seed it with the message the producer posts (20-byte group-2/id-3: hdr[0xC] = record chain, hdr[0x14] = band object) - that message layout is decoded ([V]) and is the only input the consumer needs.

### 7.4 Technique C (bench, read-only, no fire) - the words that split the gates

If a future read-only pass is allowed, these host-phys reads discriminate 'registration/ISR never ran' from 'ISR ran but forwarding dropped' (RAM window: phys = 0x40000000 + CA + 0x6B8000):

| probe | phys | expected (stock-class boot) | proves |
| --- | ---: | --- | --- |
| count word [0x17D398] | **0x40835398** | 0x00000060 | entry A intc init ran |
| handler slot 0x31 [0x17D430+4*0x31] | **0x408354F4** | 0x000B54C9 | boot task ran the per-band init (2.4 GHz) |
| handler slot 0x37 [0x17D430+4*0x37] | **0x4083550C** | 0x000B54BD | per-band init for 5 GHz |
| FIQ slot [0x17D42C] | **0x4083542C** | 0xC19D1 (conditional on the CA 0xBC1DC(5) probe) | boot-task late path |
| band-obj array [0x180814] | **0x40838814** | [0x4083881C] = band-0 object pointer, [0x40838830] = band-1 object pointer | producer has its band objects |
| ISR entry counter u8[band_obj+0xCC0] | **0x4082D8B0** for the stock 0x174BF0 band-0 object | increments per RX-complete | the producer body actually executes (the [V*] 'P8 producer' observable is this counter) |

If the handler slots read their expected values while RX counters never move, the break is not the INTC registration; if they read 0, the failure is boot-task/per-band-init ordering (a different class).

### 7.5 What this changes for the bench / this operation

* No driver or firmware change is proposed by this track as a fix; the answer is a **decode step**. If the Lead wants the registration state visible on the bench, the cheapest is a **read-only diagnostic attribute** in the existing probe tooling, e.g. fail-closed param rxintc_dump=1 (default 0; reads the six words in 7.4 and prints them; no writes, no fire) - it cannot break anything and it distinguishes failure classes in one boot.
* The INTC enable/raise banks are **not host-visible** (CA 0x4016xxxx is outside the host region-3 window 0x40000000..0x4011FFFF and outside the six inbound iATU regions - [V*] postboot lane), so the enable words can only be inferred from the registration code having run (the 7.4 probes).
* Fire class for the decode follow-up: none (host-only static + qemu + optional read-only probe); if a future attended fire is designed from the flag writer, it is a Track C/B decision, not this lane's.

## 8. Limits / what remains [U]

1. Hardware semantics of the unmodelled INTC registers: 0x40161000/0x40161004 (config/count source), 0x40161180 vs 0x40161280 vs 0x40161380 (raise/set/clear banks), 0x40161C00 block - writes are [V], meaning is [U].
2. The live values of the per-band init inputs: it branches on [0x17FCA8+0xB68]; whether both bands run on our boot is [U] (the 7.4 probes settle it).
3. The conditional FIQ-slot stamp (CA 0x47D08) - its guard is the CA 0xBC1DC(5) probe result, [U] live.
4. What sets the dispatcher instrumentation word [0x17D398+0x74] == 1 [U].
5. The frame-record/forward-flag writer itself: **not recovered here**; entries and technique are given (sec. 7). It is either in the producer record builder 0xB0C88 or in the consumer 0xBA1C8 path.
6. The dynamic registration at CA 0xBEE40 takes its id from a device object; the object semantics and the resulting live id are [U].
7. All qemu results are emulation of the firmware's own instructions with stubbed externals; real interrupt-controller and MAC behaviour stays [U].

## 9. Regeneration

All commands are host-only and read the pinned artifacts in place. The census tools are committed next to this report: C2-fwdis.py (capstone disassembler with literal resolution), C2-callscan.py (BL/BLX call-site census), C2-intcref.py (whole-image INTC literal census), C2-namescan.py (SMAC name-table reference census), C2-smacreg.py (SMAC registration triples), C2-smacscan.py (SMAC local-address disassembler), C2-qemu-gen.py / C2-qemu-harness.s / C2-qemu-link.ld (the two playbacks). Run them from any scratch dir; they read the pinned firmware by absolute path.

    FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    PY=.provision-venv/bin/python     # capstone 5.0.7
    # (a) artifact pins
    sha256sum $FW                       # 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
    sha256sum /home/shibbityshwab/staging-fi/rom16k.bin   # fcfd464fd2bdfc1ab8b3f731ce19c7037885699f21796753654ae85c2198faa4
    # (b) ROM IRQ vector: word at ROM 0x18 -> literal at ROM 0x34
    $PY -c "import struct;d=open('/home/shibbityshwab/staging-fi/rom16k.bin','rb').read();print(hex(struct.unpack_from('<I',d,0x34)[0]))"   # 0x40064
    # (c) dispatcher literals / instruction window: CA 0xC2EFC, literals at CA 0xC3010..0xC3023
    $PY <trackC>/C2-fwdis.py 0xC2EFC 0x128 thumb      # capstone dump with resolved literals
    # (d) registrar / enable / priority windows
    $PY <trackC>/C2-fwdis.py 0xC74B0 0xA0 thumb
    $PY <trackC>/C2-fwdis.py 0xC6FF4 0x60 thumb
    $PY <trackC>/C2-fwdis.py 0xC1A3C 0x50 thumb
    # (e) per-band registration list (8 registrar + 8 enable pairs per band)
    $PY <trackC>/C2-callscan.py 0xD1B68 0xD4000 0xC6DA2 0xC6FF4 0xC6DB8 0xC1A3C 0xC74B0
    # (f) whole-image INTC literal census (expect 27 words: 24 code literals + 1 MPU word + 2 false positives)
    $PY <trackC>/C2-intcref.py
    # (g) SMAC name-table references: 45 ldr refs from the SMAC ITCM half
    $PY <trackC>/C2-namescan.py
    # (h) SMAC registration triples (slots/events/handlers, RX 0x24->0x2A98, 0x30->0x2980)
    $PY <trackC>/C2-smacreg.py
    # (i) dump coverage census (deterministic list of PRESENT/MISSING in section 6):
    #     parse the '/\* ===== FUN_' headers of /home/shibbityshwab/fwruntime/dump.c and look
    #     up the CA list above.
    # (j) qemu experiments (Appendix A):
    cd <scratch> && $PY <trackC>/C2-qemu-gen.py          # writes the five patched .bin blocks
    TC=<repo>/build/linux-kbuild/toolchain/bin
    $TC/arm-none-linux-gnueabihf-as -march=armv7-a -o harness.o <trackC>/C2-qemu-harness.s
    $TC/arm-none-linux-gnueabihf-ld -T <trackC>/C2-qemu-link.ld -o harness.elf harness.o
    qemu-system-arm -M virt -m 256 -nographic -kernel harness.elf -d in_asm -D trace.log
    # serial output must equal Appendix A.2; <trackC> is this report's directory and
    # <scratch> must also contain the five .bin blocks (harness uses .incbin, relative path)

## Appendix A - exact qemu playback recipe (both experiments)

Toolchain: build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf-{as,ld,objdump,nm}.
Target: qemu-system-arm -M virt -m 256 -nographic -kernel harness.elf -d in_asm -D trace.log
(ARM virt RAM base 0x40000000; 0x40160xxx and 0x40161xxx fall inside RAM, so the firmware's patched code reads/writes RAM where the silicon has MMIO; PL011 UART at 0x09000000 prints the results).

### A.1 Blocks (byte ranges from the pinned image, all addresses CA)

| block | source range | len | patches (offset within block -> value) |
| --- | --- | ---: | --- |
| dispatcher | CA 0xC2EFC..0xC3023 | 0x128 | NOP the 32-bit BLs at block offsets 0x2E, 0x38, 0x46, 0x58, 0x68 (external timestamp/lock/unlock); literal 0x118 -> 0x4807D000 (record base, was 0x17D398); literal 0x120 -> 0x4807D040 (lock, was 0x17D3D8) |
| registrar | CA 0xC74B0..0xC754F | 0xA0 | NOP BLs at 0x10, 0x26, 0x3C, 0x7C; replace the two 32-bit words at 0x40 with movs r6,#0; movs r0,#0; literal 0x84 -> 0x4807D000 (record base); 0x88 -> 0x4807E000 (target-core blob); 0x90 -> 0x4807DB78 (lock); 0x8C stays 0x40161800 |
| priority | CA 0xC1A3C..0xC1A8B | 0x50 | literal 0x48 -> 0x4807D000; 0x4C stays 0x40161400; 0x44 stays 0x40160104 |
| enable | CA 0xC6FF4..0xC7053 | 0x60 | NOP BLs at 0x18, 0x42; literal 0x4C -> 0x4807D000; 0x50 stays 0x40161100; 0x54 -> 0x4807DB78 |
| target-core blob | CA 0x105F8C..0x1060BB | 0x130 | none (data copy) |

Placement: code 0x48000000, dispatcher 0x48001000, registrar 0x48003000, priority 0x48004000, enable 0x48005000, record base 0x4807D000, lock 0x4807DB78, target-core blob 0x4807E000, stack top 0x4807F000. The harness is ~0x3d4 B of hand-written ARM/Thumb assembly: PL011 init + puts/puthex, per-case setup of the patched data, bx into the block (Thumb), read-back and one serial line per case; the handler stub writes marker word 0x48414E44 to 0x4807DF00 and returns.

### A.2 Expected/observed output (both runs)

    C2-INTC-REGISTRATION-TRACE v2
    DISP req=00000031 eoi=00000031 marker=48414E44      # 2.4 GHz RX id 0x31 dispatches
    DISP req=0000005F eoi=0000005F marker=48414E44      # upper bound inclusive
    DISP req=00000060 eoi=00000060 marker=00000000      # out of range
    DISP req=000003FF eoi=000003FF marker=00000000      # out of range
    DISP req=10000031 eoi=10000031 marker=48414E44      # id mask + full-word EOI
    DISP req=00000000 eoi=00000000 marker=00000000
    DISP req=00000031 eoi=00000031 marker=00000000      # index control (slot 0x47 installed)
    REG rc=00000000 slot31=000B54C9 tgt=00000100
    DUP rc=FFFFFFFF
    PRIO word30=00005000
    EN 0x31 word=00020000
    EN 0x37 word=00800000
    DONE

(The trace file has 713 lines for this run; grep -c 0x480010 counts dispatcher blocks, grep -c 0x480030 counts registrar blocks.)

## Appendix B - prior-lane claim re-derivation summary

* wifi-irq-unmask (ROM vector 0x40064, dispatcher 0xC2EFC semantics, controller enable 0xC3024, enable CA 0xC6FF4, raise CA 0xC6DB8, priority CA 0xC1A3C, target-core table 0x105F8C+3*id+2, pcie_msg_init registrations, 0x17D398 count word 0x60): **all confirmed** [V]; additions: full-word EOI, the handler record offsets (+0x40 lock, +0x74 instrumentation, +0x94 FIQ slot, +0x98 array, +0xB78 lock), and the other six registration sites.
* wifi-rx-smac-complete (dispatcher chain, per-band registration 8+16 sources, wrappers 0xB54C8/0xB54BC -> body 0xB53A4 gates/counter/ack/frame-chain/message): **re-derived and confirmed** [V]; the wrapper->body mapping and the 16-id registration table are now tabulated with call sites.
* wifi-smac-rev (SMAC registrar 0x90, DTCM handler table 0x107B8, RX slots 0x24/0x30 -> 0x2A98/0x2980, name-pointer logging): **confirmed** [V]; the name table's CPU0-reference count is now stated explicitly (0 CPU0 refs / 45 SMAC-ITCM refs).
* wifi-firmware-re sec. 1.8 / wifi-smac-hunt sec. 3 (MPU/region table CA 0x106134 maps the TCM windows; header pointers are CA values): **confirmed** [V]; this report adds the record layout and the correction that CA 0x1061E0 is not the INTC record.
* next/DECODE-PLAN.md (Track C): the premise 'intc base is a computed access from a device-base map at CA 0x1061E0' and 'name table has no literal references' both **fail re-derivation** (see section 0.1).
