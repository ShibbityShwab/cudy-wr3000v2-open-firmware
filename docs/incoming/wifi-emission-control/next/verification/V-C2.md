# V-C2 - adversarial verification of TrackC-2 (C2: CPU0 INTC/vector registration, RX producer, qemu playbacks)

**Verifier:** v-c2 (independent). **Date:** 2026-12-02. **Mode: HOST-ONLY** - no device contact
(no rsh/rscp/ping/ssh/UART/TFTP), no build, no fire, no git, writes only under `next/verification/`.
**Target under test:** `next/trackC/C2-intc.md` (405 lines) + `next/trackC/C2-claims.json` (25 claims).
**Task:** independent re-derivation from the pinned artifacts - **do not trust the deliverable**.

**Pins (re-checked live):**

| artifact | pin |
| --- | --- |
| CPU0 firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`; **CA = file offset + 0x40000**; CPU0 image file 0x0..0xD7BC3 |
| SMAC halves | ITCM file 0xD7BC4..0xE252B (SMAC-local 0); DTCM file 0xE252C..0xE2C97 (SMAC-local 0x10000) |
| ROM dump | `/home/shibbityshwab/staging-fi/rom16k.bin` 16,384 B sha256 `fcfd464fd2bdfc1ab8b3f731ce19c7037885699f21796753654ae85c2198faa4` |
| Ghidra dump | `/home/shibbityshwab/fwruntime/dump.c` 122,708 lines / **1,812** `FUN_` headers |
| qemu recipe | `next/trackC/C2-qemu-gen.py` / `C2-qemu-harness.s` / `C2-qemu-link.ld` (COMMITTED files; rerun as-is) |

**Independent tooling:** my own capstone-5.0.7 Python census/decoder
(`next/verification/tools/v_c2_recheck.py`), GNU binutils 2.38 objdump on a CPU0 slice,
rizin Thumb disassembly, and a fresh `qemu-system-arm` run of the committed recipe. No C2
decoder script was used for any static claim; C2's qemu recipe was used only because claim 5
requires replaying exactly the committed recipe.

**Result summary: 60/60 asserted facts re-derived PASS (0 FAIL).** The C2 decode is
substantially correct. Four word-level items in C2's prose/claims need correction (C2-06
priority arguments, C2-10 NULL-handler return, C2-24 band-set selector, C2-22/C2-intc.md Track-C
"info[+6] forward-flag writer not recovered" framing) - see §4/§5. The **decisive** correction is
the last one: the `info[+6]` writer **is** identified (C1) and is **already in the committed
dump**, so C2's "structurally blind to the writer" conclusion is false even though its dump-coverage
census is correct.

---

## 1. Headline verdicts (the claims requested by the task)

| id | claim | verdict | independent evidence | regen |
| --- | --- | --- | --- | --- |
| V-C2-1 | ROM IRQ vector 0x18 -> 0x34 -> 0x40064 trampoline -> dispatcher CA 0xC2EFC: pending=[0x4016010C]; id=pending&0x3FF; handler=(id<=0x5F)?[0x17D398+0x98+4*id]:0; cpsie i; blx handler; cpsid i; EOI [0x40160110]=FULL pending word | **PASS** | ROM 0x18=`e59ff014` -> ROM 0x34=`00040064`; CA 0x40064 ARM `sub lr,lr,#4; srsdb; cps #0x13; ... blx 0xC2EFC @0x40094`; no in-image branch to 0x40064; dispatcher literals CA 0xC3010..0xC3020 = `4016010C/0017D398/FFFFF000/0017D3D8/40160110`; 0xC2F08 `ubfx r8,r7,#0,#0xa`; 0xC2F0C `cmp r8,#0x5f`; 0xC2F12/16 `addls/ldrls #0x98`; 0xC2F46/4A/4C `cpsie/blx r5/cpsid`; 0xC2F52 `str r7,[r3]` (EOI=full word). A2.2 qemu replay matches too. | `v_c2_recheck.py` checks C1.1-C1.7; objdump/rizin cross-check in `evidence/v_c2_objdump_crosscheck.out`, `evidence/v_c2_rizin_crosscheck.out` |
| V-C2-2 | Handler record 0x17D398: count word (([0x40161004]&0x1F)+1)<<5 = 0x60; array 0x17D430; FIQ slot 0x17D42C; defaults id0/1/0x1D = 0xC2080/0xC20A2/0xC6C88; zeroed/default-filled by image entry A CA 0x46970 which also programs the ARMv7-R MPU from CA 0x106134 and calls controller init CA 0xC3024 | **PASS** | image header word 0 = `0x00046971` (Thumb entry A 0x46970); 0x46E86-0x46E94 = `ldr r3,[0x40161004]; and #0x1F; adds #1; lsls #5; str [0x17D398]`; 0x46E5C-0x46E66 = 0xC1E0C fill(0x17D430, 0x180, value=r6=0) and the only branch into 0x46DFC is 0x46DA8 (after `movs r6,#0` at 0x46DA6); defaults 0xC2081/0xC20A3/0xC6C89 stored at 0x17D430+0/+4/+0x74; 0x40161000 written 0 (r6) then 1 (sl); `bl 0xC2020` @0x46E0A and `bl 0xC3024` @0x46EDA. MPU table CA 0x106134 = 21x16 B; consumer 0xC2020 loops 0x15 records into writer 0xC19F8 (`mcr p15 c6,c2,0 / c6,c1,0 / c6,c1,2 / c6,c1,4`); callers of 0xC2020 = 0x46E0A and 0xC743C. Count value 0x60 = hardware nibble 2; formula [V], value [V*] (committed bench read, `wifi-irq-unmask/REPORT.md` §coreword = 0x60 on the golden boot). | `v_c2_recheck.py` checks PINS-3, C2.1-C2.16, C6.10; entry-A seed also in C2 sec. 9 |
| V-C2-3 | Per-band RX registration: per-band init CA 0xD1B68 (called from boot task CA 0x47624 at CA 0x48314) registers CPU0 ids 0x31 -> handler 0xB54C9 and 0x37 -> handler 0xB54BD (wrappers 0xB54C8/0xB54BC tail to producer body CA 0xB53A4), prio 5, followed by enable writes via CA 0xC6FF4 (id 0x31 -> bit17 of 0x40161104 = 0x00020000; id 0x37 -> bit23 = 0x00800000). Producer body 0xB53A4: status gate [band+0x2A0]+0xE8 bit2; u8[band+0xCC0]++; dequeue 0xB084C; ack 4 to [smac_ctx+0xE4]; frame chain 0xB0C88 -> 20-byte g2/id3 -> 0x102760 | **PASS** | only direct caller of 0xD1B68 = 0x48314 (branch census); entry-A literal CA 0x4751C = `0x00047625` (boot task 0x47624) loaded at 0x47416 and queued via 0xC745C; band-set 0 triples = (0x2F,5,0xAEC95) (0x31,5,0xB54C9) (0x32,5,0xB0D51) (0x33,5,0xAEC69) (0x34,5,0xAEB75) (0x52,0xE,0xAE48D) (0x53,5,0xB0D51) (0x3B,5,0xB0C45); band-set 1 = (0x35,5,0xAEC89) (0x37,5,0xB54BD) (0x38,5,0xB0D45) (0x39,5,0xAEC5D) (0x3A,5,0xAEB69) (0x54,0xE,0xAE481) (0x55,5,0xB0D45) (0x3C,5,0xB0C39); each registrar `bl 0xC6DA2` is followed by `bl 0xC6FF4`; wrappers = `ldr r3,=0x180814; ldr r0,[r3,#8]/[r3,#0x1C]; b 0xB53A4`; enable CA 0xC6FF4 = range 0x10..0x5F, W1S 1<<(id&31) -> 0x40161100+4*(id>>5); producer body instructions asserted one-by-one (gate `lsls #0x1D / bmi`, `ldrb/adds/strb [r0,#0xCC0]`, `bl 0xB084C` with r0=band+0x348, ack `str r2,[r3,#0xE4]` at both success paths, `bl 0xB0C88`, `bl 0xB2BD8`, alloc 0x14 via 0x102822, `strb #3 -> [r0,#6]` (g2/id3), chain -> [r0,#0xC], band -> [r0,#0x14], `bl 0x102760`). All addresses/facts [V]; physical band labels (band0=2.4 GHz, band1=5 GHz) are [V*] project lane convention, the registration decode itself only proves band-index 0/1. **Side correction:** the band-set selector is the per-band record byte +0xDD, not the [0x17FCA8+0xB68] byte (C2-24) - see §4. | `v_c2_recheck.py` checks C3.1-C3.12; qemu EN outputs match (claim 5) |
| V-C2-4 | The CORRECTIONS: (a) the DECODE-PLAN/task-6 'device-base map at CA 0x1061E0 points at intc base 0x40160000 computed-access' is wrong - CA 0x1061E0 is MPU DRACR of region 10 (base 0x40040000); the intc record is region 13 in the MPU table at CA 0x106134, record CA 0x106204 = {0x0D, 0x40160000, 0x19, 0x1110}; (b) 'the smac_* name table is a build-artifact name table with no literal references' is wrong - it is SMAC DTCM data at CA 0x12266C with 0 CPU0 references but 45 SMAC-ITCM ldr references (DTCM-local name pointers 0x10140..0x10664) | **PASS** | (a) table CA 0x106134 = 21 records {region#, base, DRSR, DRACR}; rec 13 CA 0x106204 = `{0x0D, 0x40160000, 0x19, 0x1110}`; CA 0x1061E0 = `0x00001101` = DRACR of rec 10 (base field at CA 0x1061D8 = 0x40040000); whole-image INTC literal census = **27** words in 0x40160000..0x40161FFF = 25 aligned (24 code literal-pool words all referenced by a PC-relative ldr + 1 MPU data word at CA 0x106208) + 2 unaligned false positives (CA 0xE4913 val 0x401600E9; CA 0xFCA96 val 0x4016060A); **0** movw/movt pairs construct any 0x4016xxxx address. (b) 45 contiguous `smac_*` strings at file 0xE266C..0xE2BA3 (CA 0x12266C.., SMAC-local 0x10140..0x10664); **0** CPU0-addressable references (0x4101xx load addresses and CA image addresses; the 15 raw 32-bit alignments equal to `0x0001055C` are overlapping halves of u16 data tables, not literal pointers); **45** SMAC-ITCM PC-relative ldr literal loads of the 45 name pointers (all 45 found; e.g. 2.4 GHz ISR loads 0x10198 at 0x2AA6, 5 GHz ISR loads 0x10180 at 0x298E). | `v_c2_recheck.py` checks C2.12-C2.16, C4.1-C4.9; regen `v_c2_recheck.py` |
| V-C2-5 | THE TWO QEMU EXPERIMENTS: rerun the committed recipes and confirm the reported values: (a) dispatcher playback: req=0x31 -> handler called + eoi=0x31; 0x5F called; 0x60 not; 0x10000031 low-10-bit dispatch with EOI=full word; (b) registration playback: slot31=0x000B54C9; tgt word [0x40161830]=0x00000100; duplicate rc=-1; PRIO word [0x40161430]=0x00005000; EN 0x31 -> [0x40161104]=0x00020000; EN 0x37 -> 0x00800000 | **PASS** | Fresh rerun of exactly the committed `C2-qemu-gen.py` + `C2-qemu-harness.s` + `C2-qemu-link.ld` (as/ld 2.38.20220708, qemu-system-arm 11.1.3, `-M virt -m 256 -nographic -kernel harness.elf -d in_asm`) produced serial output **byte-identical** to C2-intc.md Appendix A.2 (13 lines; diff clean) - see `evidence/v_c2_qemu_serial.out` / `evidence/v_c2_qemu_summary.txt`. Non-material reproducibility note: the in_asm trace has 689 lines here (C2 appendix says 713; grep 0x480010 = 55 blocks, 0x480030 = 54); the asserted values are independent of the trace line count. | `sh next/verification/tools/v_c2_rerun_qemu.sh` (prints the same 13 serial lines) |
| V-C2-6 | The claimed gap: the committed Ghidra dump is MISSING all 16 checked entry/registration/RX-root functions (entry A 0x46970, boot task 0x47624, dispatcher 0xC2EFC, controller init 0xC3024, registrar 0xC74B0, wrapper 0xC6DA2, priority 0xC1A3C, per-band init 0xD1B68, defaults 0xC2080/0xC20A2/0xC6C88, RX wrappers 0xB54C8/0xB54BC, producer 0xB53A4, consumer 0xBBC9C, decoder 0xBA1C8) while 5 RX-chain callees (0xB9780/0xB0C88/0xB084C/0xB2BD8/0x102760) are present - verify by grepping the dump | **PASS (census)** | dump.c parsed: 1,812 `FUN_` headers; all 16 listed CAs absent from the header index; all 5 listed CAs present; enable 0xC6FF4 and raise 0xC6DB8 present (as C2's sec. 6 table says). This part of C2 is exact. | `v_c2_recheck.py` checks C6.1-C6.4; one-liner `grep -n 'FUN_000b53a4' /home/shibbityshwab/fwruntime/dump.c` (empty) |
| V-C2-7 | C2's interpretation of the above gap: "the frame-record / info[+6] forward-flag writer is not reachable with the committed dump"; "the writer ... is either inside the chain producer 0xB0C88 or the message consumer 0xBBC9C/0xBA1C8; both roots are missing" | **CORRECTED** | C1 is right and C2 is wrong: `info[+6]` is **not** a forward flag - it is a software-written **destination-module index** (0..0x12). Its writer is CA `0xB9BDA` (`strb r3,[r5,#6]`, class default) and CA `0xB9F8C` (`strb r3,[r2,#6]`, management per-VAP), both inside **FUN_000b9780, which IS present in the committed dump**. Host forwarding is decided upstream in FUN_000914cc by the stack byte at `sp+0x19` (init 1 @0x914EE/0x914F0, cleared 0 @0x91566/0x91568); the node is appended to the builder list only at 0x9195E-0x9196A when that byte == 1 (`bl 0x102662`). The G7 loop only validates `info[+6]` as a resolvable destination: 0xBA0FC `ldrb r0,[r0,#6]`; 0xBA108 `bl 0xBC524`; 0xBA134 `cbnz r0` (NULL -> log 0x49F, free node). So the writer is **identified and dump-visible**; what C2 actually found missing (the IRQ/vector/registration layer) is real but is not the `info[+6]` writer and does not make that writer unreachable. | `v_c2_recheck.py` checks C6.5-C6.9; C1 sites re-derived independently. Correct final wording in §5. |

**One-line verdict:** C2's hardware-registration decode is **independently reproduced in full**
(60/60 assertions); the qemu playbacks reproduce exactly; its two "corrections" are correct;
its dump-coverage census is correct; but its Track-C framing of `info[+6]` as the unrecovered
forward flag is **CORRECTED** (C1's writer identification stands).

---

## 2. Independent evidence detail

### 2.1 ROM vector -> trampoline -> dispatcher (claim 1)

| stage | independent fact | grade |
| --- | --- | --- |
| ROM vector | ROM 0x18 = `0xE59FF014` (`ldr pc,[pc,#0x14]`; ROM PC = 0x20) -> word at ROM 0x34 = `0x00040064` | [V] |
| trampoline | CA 0x40064: `sub lr,lr,#4` (04 e0 4e e2), `srsdb sp!,#0x13`, `cps #0x13`, push {r0-r12}, `blx #0xC2EFC` at CA 0x40094 (ARM mode; rfeia at 0x400C0). Branch census: no direct branch to 0x40064 anywhere in the CPU0 image. | [V] |
| dispatcher | CA 0xC2EFC..0xC3023 Thumb-2. Literal pool: 0xC3010=`0x4016010C`, 0xC3014=`0x17D398`, 0xC3018=`0xFFFFF000`, 0xC301C=`0x17D3D8`, 0xC3020=`0x40160110`. 0xC2F00 `ldr r3,=0x4016010C`; 0xC2F04 `ldr r7,[r3]`; 0xC2F08 `ubfx r8,r7,#0,#0xa`; 0xC2F0C `cmp r8,#0x5F`; 0xC2F12 `addls r3,r4,r8,lsl #2`; 0xC2F16 `ldrls r5,[r3,#0x98]` -> handler table at 0x17D430; 0xC2F46 `cpsie i`; 0xC2F4A `blx r5`; 0xC2F4C `cpsid i`; 0xC2F4E/52 `ldr r3,=0x40160110; str r7,[r3]` = **EOI gets the full 32-bit pending word** (not the 10-bit id). Latency path when `[0x17D398+0x74]==1` (0xC2F38). | [V] |
| FIQ sibling | CA 0xC2EEC: `ldr r3,=0x17D398; ldr r3,[r3,#0x94]; cbz r3; bx r3` -> FIQ slot CA 0x17D42C. | [V] |

### 2.2 Handler record + image entry A (claim 2)

* Image header word 0 = `0x00046971` -> Thumb entry A = CA 0x46970 (file 0x6970); word 1 = `0x000C742D` (entry B).
* Entry A at CA 0x46E86..0x46E94: `ldr r3,[0x40161004]; and r3,#0x1F; adds r3,#1; lsls r3,#5; str r3,[0x17D398]`.
  The count is therefore a pure function of hardware ID bits; **0x60 requires [0x40161004]&0x1F == 2**.
  The 0x60 **value** is not decidable from the file - it relies on the committed golden-boot read
  (wifi-irq-unmask `REPORT.md`: "coreword [CA 0x17D398] = 0x60 on the golden boot (bench read)").
* Entry A at CA 0x46E5C..0x46E66: `mov.w r3,#0x180; mov r2,r6; mov r1,r3; mov r0,r7; bl 0xC1E0C`
  with r7 = 0x17D430 (literal at 0x47148), and r2 = r6 = 0. The fill helper CA 0xC1E0C has
  signature `(dst, len, value, cap)`: it moves r5=r2 (value), r2=r1 (len), clamps len to r3,
  then calls CA 0x1031A4(dst, value, len). So it is `memset(0x17D430, 0x180, 0)`.
  r6=0 is set at CA 0x46DA6 and is the only way into the 0x46DFC..0x46E66 tail (branch census:
  the only direct branch to 0x46DFC is the `b` at 0x46DA8).
* Defaults: 0x46E78 `ldr r3,=0xC2081` -> 0x46E7C `str r3,[r7]`; 0x46E7E `ldr r3,=0xC20A3` -> `str [r7,#4]`; 0x46E82 `ldr r3,=0xC6C89` -> `str [r7,#0x74]` (id 0x1D: 0x17D430+4*0x1D = 0x17D4A4). Thumb bit set -> handlers 0xC2080/0xC20A2/0xC6C88.
* 0x46E88 `ldr r7,=0x40161000`; 0x46E98 `str r6,[r7]` (0) then 0x46EC8 `mov.w sl,#1` / 0x46ED4 `str.w sl,[r7]` (1) - the controller hold-then-enable sequence.
* Entry A also calls MPU installer CA 0xC2020 at 0x46E0A and controller init CA 0xC3024 at 0x46EDA.
* Controller init CA 0xC3024 re-derived write-by-write: 0x40161380 = -1; then writes -1 to
  0x40161400..0x4016141C (8 words via r2+0x80..+0x9C); 0x40160104 = 0xFF; 0x40160108 = 3;
  four priority calls CA 0xC1A3C; global enable [0x40160100] = 1. **The four priority-call arguments
  are `(id,prio) = (0,0), (1,0xE), (2,0), (0x1D,0xE)` - C2-06's "0xE for ids 0,1,2,0x1D" is
  wrong (CORRECTED).**
* Record layout re-derived from the users: +0 count, +0x40 dispatcher lock (0x17D3D8: dispatcher
  literal 0xC301C), +0x74 instrumentation selector (dispatcher read 0xC2F38), +0x94 FIQ slot
  (0x17D42C: FIQ dispatcher), +0x98 handler array (0x17D430: dispatcher +0x98, registrar add.w
  r3,r5,r4,lsl #2 / [r3,#0x98]), +0xB78 registration/enable lock (0x17DF10: registrar
  `addw r0,r5,#0xB78`; enable CA 0xC6FF4 same).

### 2.3 ARMv7-R MPU table and "no computed INTC base" (claims 2 & 4a)

| rec | CA | region# | base | DRSR | DRACR |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 0x1061D4 | 0x0A | 0x40040000 | 0x23 | 0x1101 |
| 13 | 0x106204 | 0x0D | 0x40160000 | **0x19** (enabled, 8 KiB) | 0x1110 |

* CA 0x1061E0 is the **DRACR word 0x1101** of record 10 (its DRBAR is the word at CA 0x1061D8 =
  0x40040000) - not the INTC record and not a device-base lookup.
* Consumer CA 0xC2020: `mrc/mcr p15` MMU off; loop r5 = 0..0x14 over records at CA 0x106134;
  call writer CA 0xC19F8 per record; OR results; MMU on. Writer CA 0xC19F8 layout:
  `{u32 region#, u32 base, u32 DRSR, u32 DRACR}` (reads ldrd r4,r1,[r0]; ldrb [r0,#8] size bits
  1..5; ldrd r2,r0,[r0,#8]) then `mcr p15,0,r4,c6,c2,0; mcr ...,c6,c1,0; mcr ...,c6,c1,2; mcr ...,c6,c1,4`.
* Callers of CA 0xC2020 (branch census): 0x46E0A (entry A) and 0xC743C only.
* Whole-image INTC-word census (every byte offset): **27** words in 0x40160000..0x40161FFF.
  Aligned: 25 = 24 code literal words (each referenced by at least one PC-relative `ldr`:
  0x4715C/0x47168/0x4716C/0x47170/0x47174/0x47178/0x471A8/0x47514, 0xC1A80/0xC1A88/0xC20F4/
  0xC3010/0xC3020/0xC3094/0xC3098/0xC309C/0xC6D04/0xC6E0C/0xC6F94/0xC7044/0xC70FC/0xC7100/
  0xC7104/0xC753C) + 1 MPU data word CA 0x106208. Unaligned: 2 false positives (CA 0xE4913 =
  0x401600E9, CA 0xFCA96 = 0x4016060A). A movw/movt pair scan over all 2-byte offsets finds **0**
  pairs forming any 0x4016xxxx address. => the INTC base is always a literal; the MPU table only
  maps the window. **C2 correction (a) stands.**

### 2.4 Per-band registration and the two RX wrappers (claim 3)

* The only direct caller of CA 0xD1B68 is CA 0x48314 (inside the boot task whose entry pointer
  0x00047625 is stored at CA 0x4751C in entry A's literal pool and loaded at 0x47416; entry A then
  queues it via CA 0xC745C).
* The function loops over per-band records (stride 0xE28; count u8[0x174BE0+0xE]); the band index is
  stored to `u8[per-band record+0xDD]` at 0xD1D74 and selects the registration set at
  0xD1E8C/0xD1EE8 (0 -> set 0; 1 -> set 1; other -> error log/return 0x65).
* Set 0 (band index 0) registrar triples (id, prio, Thumb handler word) and immediate enable:
  0x2F/5/0xAEC95, **0x31/5/0xB54C9**, 0x32/5/0xB0D51, 0x33/5/0xAEC69, 0x34/5/0xAEB75,
  0x52/0xE/0xAE48D, 0x53/5/0xB0D51, 0x3B/5/0xB0C45; set 1 (band index 1):
  0x35/5/0xAEC89, **0x37/5/0xB54BD**, 0x38/5/0xB0D45, 0x39/5/0xAEC5D, 0x3A/5/0xAEB69,
  0x54/0xE/0xAE481, 0x55/5/0xB0D45, 0x3C/5/0xB0C39. Exact call sites: 0xD1EFE/0xD1F04 and
  0xD21E6/0xD21EC.
* Wrappers: CA 0xB54C8 = `ldr r3,=0x180814; ldr r0,[r3,#8]; b 0xB53A4`; CA 0xB54BC =
  `ldr r3,=0x180814; ldr r0,[r3,#0x1C]; b 0xB53A4`.
* Enable CA 0xC6FF4: `sub r3,r0,#0x10; cmp r3,#0x4F` (0x10<=id<=0x5F), lock, compare id with
  u32[0x17D398], `1 << (id&31)`, `strlo.w r4,[r3, r2, lsl #2]` with r3=0x40161100 and
  r2=id>>5. Computed: 0x31 -> [0x40161104] |= 0x00020000 (bit 17); 0x37 -> 0x00800000 (bit 23).
* Producer CA 0xB53A4: asserted instruction by instruction in `v_c2_recheck.py` check C3.10:
  gate `[band+0x2A0] -> +0xE8; lsls #0x1D; bmi return`; `ldrb r3,[r0,#0xCC0]; adds #1; strb`;
  `bl 0xB084C(band+0x348, &out, 3)`; `str r2(4),[r3(smac_ctx),#0xE4]` ack on the empty/error
  path (0xB53F2-0xB53F8) and on the success path (0xB5418-0xB5420); `bl 0xB0C88`;
  `sub r0,#8 -> r7`; `bl 0xB2BD8(band+0x66C, r7)`; `movs r0,#0x14; bl 0x102822` (20-byte
  message); hdr[0] group nibble 2 via bfi; hdr[6]=3; hdr[0xC]=frame chain; hdr[0x14]=band object;
  `bl 0x102760` post. Failure counters: band+0xCCE.

### 2.5 smac_* name table (claim 4b)

* 45 contiguous strings starting at file 0xE266C = CA 0x12266C = SMAC-local DTCM 0x10140; last name
  `smac_tx_exit_2g_isr` at SMAC-local 0x10664 (file 0xE2B90). The table lives in the SMAC DTCM
  initial-data half of the image (file 0xE252C..0xE2C97), not in the CPU0 image.
* CPU0-image references: **0** addressable references (no 0x4101xx DTCM load-address words and no CA
  0x122xxx image-address words). A raw 32-bit sweep finds 15 coincidental alignments equal to
  0x0001055C inside u16 data tables (e.g. word from bytes `5c 05 00 00`), none of which is a
  PC-relative literal load or an address - so it is not a reference.
* SMAC-ITCM reference census: **45** PC-relative ldr literal loads of exactly the 45 DTCM-local
  name pointers (one per ISR/msg wrapper), including the 2.4 GHz RX ISR (ITCM 0x2A98) loading
  0x10198 at instruction 0x2AA6 (literal pool 0x2BA0) and the 5 GHz RX ISR (ITCM 0x2980) loading
  0x10180 at 0x298E (pool 0x2A8C).
* SMAC-side registration context (C2-15): registrar ITCM 0x90 bounds id<=0x5F and stores the handler
  in table 0x107B8[slot]; the registration list at ITCM 0x91A8..0x948C contains
  (slot 0x24, event 6, handler 0x2A99->0x2A98) and (slot 0x30, event 5, handler 0x2981->0x2980);
  the enable list at 0x9490+ includes 0x24 and 0x30. Re-derived.

### 2.6 Ghidra dump coverage + C1 writer (claim 6)

* dump.c header index (regex `^/\* ===== FUN_([0-9a-f]{8}) @`): **1,812** functions.
* The 16 checked entry/registration/RX-root CAs are all absent: 0x46970, 0x47624, 0xC2EFC, 0xC3024,
  0xC74B0, 0xC6DA2, 0xC1A3C, 0xD1B68, 0xC2080, 0xC20A2, 0xC6C88, 0xB54C8, 0xB54BC, 0xB53A4,
  0xBBC9C, 0xBA1C8.
* The 5 checked callees are present: 0xB9780, 0xB0C88, 0xB084C, 0xB2BD8, 0x102760. Enable 0xC6FF4
  and raise 0xC6DB8 are present too.
* **0xB9780 (the CRX builder that writes info[+6]) is one of the dump-present functions.** The
  two info[+6] stores are at CA 0xB9BDA (`strb r3,[r5,#6]`) and CA 0xB9F8C
  (`strb r3,[r2,#6]`); the G7 consumer `ldrb r0,[r0,#6]` is at 0xBA0FC, dest resolver
  `bl 0xBC524` at 0xBA108, NULL/NULL-log gate `cbnz r0` at 0xBA134. The
  host-forward decision is the stack flag `[sp+0x19]` in FUN_000914cc: set 1 at 0x914EE/0x914F0,
  cleared 0 at 0x91566/0x91568, tested at 0x9195E-0x91964 and used to gate the append
  `bl 0x102662` at 0x9196A. All re-derived independently.

---

## 3. Full C2-claims.json adjudication (C2-01..C2-25)

| claim | verdict | note (independent evidence in §2 / `v_c2_recheck.py`) |
| --- | --- | --- |
| C2-01 ROM vector -> 0x40064 | PASS | ROM 0x18/0x34 re-derived |
| C2-02 trampoline + no callers | PASS | ARM decode; branch census 0 |
| C2-03 dispatcher semantics | PASS | instruction-level + literal pool + qemu |
| C2-04 record layout 0x17D398 | PASS | +0/+0x40/+0x74/+0x94/+0x98/+0xB78 all re-derived |
| C2-05 entry A count/defaults/MPU/controller init | PASS | count formula, memset, defaults, zero-then-one, calls at 0x46E0A/0x46EDA |
| C2-06 controller init write list | **CORRECTED** | writes correct; priority arguments are (id,prio) = (0,0),(1,0xE),(2,0),(0x1D,0xE), not 0xE for all four |
| C2-07 registrar semantics | PASS | slot store, duplicate -1, priority, target-core byte lane (id>0x1F && id<count only) |
| C2-08 enable W1S + bits | PASS | range/count/W1S re-derived; qemu EN words match |
| C2-09 raise mirror | PASS | 0x40161180+4*(id>>5) and +0x100 mirror 0x40161280 |
| C2-10 wrapper validation | **CORRECTED** | id>0x5F -> BUG; **NULL handler returns -1 (0xC6DB2), it does not take the BUG path** |
| C2-11 per-band registration list | PASS | 8+8 triples + id 0x3D tail re-derived |
| C2-12 RX handlers 0x31/0x37 + wrappers | PASS | id/prio/handler/wrapper->body confirmed; physical band labels are [V*] convention |
| C2-13 producer body | PASS | every gate/ack/chain/message instruction re-derived |
| C2-14 name table | PASS | 45 names, 0 CPU0 addressable refs, 45 ITCM ldr refs |
| C2-15 SMAC registrar/table/triples/enables | PASS | 0x107B8 table; 0x24/6/0x2A98 and 0x30/5/0x2980; enable list |
| C2-16 MPU table + INTC region 13 | PASS | 21 records, rec 13 exact, 0x1061E0 rec 10 DRACR |
| C2-17 literal census 27/24/1/2 + no movw/movt | PASS | reproduced exactly |
| C2-18 dump coverage 16 missing / 5 present | PASS | 1,812 headers; exact lists |
| C2-19 dispatcher qemu playback | PASS | fresh rerun byte-identical to A.2 |
| C2-20 registration qemu playback | PASS | fresh rerun byte-identical to A.2 |
| C2-21 expected live probe values | PASS (with grades) | addresses/arithmetic [V]; 0x60 and 0xC19D1 are [V*] committed bench reads; handler words are [V] code expectations conditional on boot-task run; band-array pointer values [V*]/[I] |
| C2-22 "writer downstream of intc-rooted producer or message-rooted consumer" | **CORRECTED** | wrong premise: info[+6] is a destination index written in dump-present 0xB9780; the forward flag is sp+0x19 in FUN_000914cc; the technique list remains useful for the upstream layer |
| C2-23 SMAC RX ISRs 0x2A98/0x2980 + name pointer | PASS | 0x2AA6 -> 0x10198 confirmed; 5 GHz 0x298E -> 0x10180 added |
| C2-24 band selector [0x17FCA8+0xB68] 0/1 -> sets | **CORRECTED** | that byte gates the whole per-band init body (0 -> early success return; 1 -> run; >1 error-log); the **set selection** is u8[per-band record+0xDD] (0/1) at 0xD1E8C/0xD1EE8 |
| C2-25 FIQ slot conditional stamp | PASS | 0x47CE4..0x47D08: r0=5, `bl 0xBC1DC`, cbnz skip, `str 0xC19D1,[0x17D42C]` (literals 0x47DEC/0x47DF0) |

---

## 4. Corrections issued to C2 (word-level, all independently evidenced)

1. **C2-06 (controller-init priorities).** C2 wrote "priorities of ids 0, 1, 2, 0x1D | 0xE".
   The actual call arguments are (id,prio) = (0,0), (1,0xE), (2,0), (0x1D,0xE) (CA 0xC3052-0xC307A).
   Correct wording: "priority CA 0xC1A3C is called with (id,prio) (0,0), (1,0xE), (2,0), (0x1D,0xE)".
2. **C2-10 (wrapper NULL validation).** C2 wrote "rejects NULL handler and id>0x5F with the BUG path".
   The NULL handler takes the `movs r0,#-1; bx lr` return at CA 0xC6DB2 (no BUG); only id>0x5F
   takes the write-0+`udf` BUG path (CA 0xC6DA8).
3. **C2-24 (per-band selector byte).** C2 wrote "selects the band set from the config byte at
   [0x17FCA8+0xB68] (0 -> band-0 set, 1 -> band-1 set, else error log)". That byte (=0x180810) is a
   global init-phase gate: `<=1` routes to 0xD3F9E; 0 returns success without running the body,
   1 runs it, `>1` error-logs and returns 0x65. The band set is selected inside the loop by
   u8[per-band record+0xDD] (band index converted to 0/1 at 0xD1D74) tested at 0xD1E8C/0xD1EE8.
   Correct wording: "the body runs only when u8[0x17FCA8+0xB68]==1; it then loops over the present
   per-band records and selects the registration set by u8[record+0xDD] (0=band0, 1=band1)".
4. **C2-22 / C2-intc.md Track-C framing (see §5).** `info[+6]` is not a forward flag; its writer
   is identified (C1) inside dump-present FUN_000b9780. C2's stated "writer not recovered / either
   producer 0xB0C88 or consumer 0xBBC9C->0xBA1C8" is wrong.
5. **Minor:** C2-05's parenthetical "(matches the committed [V*] bench read 0x60)" - the committed
   datum exists but in `wifi-irq-unmask/REPORT.md`, not in C2's own lane; formula is [V],
   value [V*]. C2-14's "0 CPU0 references" is true for addressable references; 15 coincidental
   u16-table 32-bit alignments matching 0x0001055C exist and should be excluded explicitly.

Non-material reproducibility note: the qemu in_asm trace line count was 689 on this rerun
(C2-intc.md Appendix A.2 says 713); serial output is identical and the asserted values do not
depend on the trace length.

---

## 5. C1/C2 reconciliation - the correct final wording

**Correct final wording (use this):**

> The per-frame `info[+6]` byte is a **software-written destination-module index** in 0..0x12,
> not a forward/append flag. The CPU0 CRX builder FUN_000b9780 (present in the committed dump)
> writes it at exactly two byte-store sites - CA **0xB9BDA** (`strb r3,[r5,#6]`, class-default
> value from FUN_000961ae -> FUN_000fe578) and CA **0xB9F8C** (`strb r3,[r2,#6]`, management
> per-VAP override from FUN_000fe578(0, u8[chip+2+idx])) - immediately before its two
> FUN_000914cc call sites (0xB9F92, 0xBA092). Host delivery is decided **upstream** of that write:
> FUN_000914cc's forward flag is the stack byte at `sp+0x19` (initialised 1 at 0x914EE/0x914F0,
> cleared 0 at 0x91566/0x91568), and a frame node is appended to the builder's host list only at
> 0x9195E-0x9196A when that flag == 1 (`bl 0x102662`). `info[+6]` then only selects the
> destination module: 0xBA0FC `ldrb r0,[r0,#6]` -> 0xBA108 `bl 0xBC524(idx)`; a NULL dest
> drops the node at 0xBA134 with log 0x49F. Therefore **C1 is correct and C2's "info[+6] writer not
> recovered" is wrong**: the writer is identified and dump-visible; what C2 actually recovered is
> the (real) IRQ/vector/registration layer, whose incompleteness in the dump is a coverage gap but
> not the reason the info[+6] writer was "unreachable". The remaining unknown for Mode B is not the
> info[+6] writer: it is (i) whether the per-band registration/ISR actually executed on our boot
> (settled by the six read-only probes in §7) and (ii) the upstream MAC RX admission / RX-descriptor
> `Gclass`/`Gsel` bytes (0xB9864/0xB9816) and the auth-specific consumption in FUN_0008F77C
> (auth block 0x8F874) - i.e. Track B, not a missing info[+6] writer.

Consequently `next/DECODE-PLAN.md`'s Track-C premise ("the flag's writer (the frame-record builder)
is the SMAC RX ISR; its entry is not recoverable from the name table") is **also wrong in both
halves**: the name table is SMAC DTCM data (not a build-artifact table), and the info[+6] writer is
CPU0 FUN_000b9780, not the SMAC ISR.

---

## 6. Decisive next technique (corrected target)

The registration path is now decoded end-to-end; the decode does **not** change the bench picture
by itself. The decisive next step is to decide whether the RX record is produced and appended, and
where the unicast auth is consumed - not to keep hunting an info[+6] writer.

### 6.1 Seeded Ghidra decompile (static; list is exact)

Fresh raw import (`ghidra-headless /tmp/ghfw proj -import FIRMWARE.bin -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000`),
then seed and analyze in this order:

1. **Hardware/entry layer:** ARM 0x40064 (ROM IRQ trampoline), 0x103090/0x1030BC/0x1030E8/
   0x103114/0x103140 (vector stubs); Thumb **entry A 0x46970**, **boot task 0x47624**, **IRQ
   dispatcher 0xC2EFC**, FIQ dispatcher 0xC2EEC.
2. **Registration primitives:** 0xC3024 (controller init), 0xC74B0 (registrar), 0xC6DA2 (wrapper),
   0xC6FF4 (enable), 0xC6DB8 (raise), 0xC1A3C (priority), 0xC2020 (MPU apply)/0xC19F8 (writer),
   **per-band init 0xD1B68**; registered handlers 0xC2080/0xC20A2/0xC6C88/0xC20F8/0x40670/0x4065C/
   0x40524/0x461B6/0x46848/0x40294/0x402A0/0x462F8/0x4624C/0x46938; the per-band SMAC wrappers
   (band sets in §2.4; 0xB0D50 and 0xB0D44 are shared by two ids each, plus 0xAEA1C for id 0x3D)
   and producer body 0xB53A4 / consumer 0xBBC9C / per-frame decoder 0xBA1C8.
3. **The real Track-C target:** `FUN_000914cc` (forward decision), `FUN_0008f77c` (management
   processor; auth block 0x8F874, duplicate/SA suppression 0x8F994-0x8F9B8, generic unicast/broadcast/
   probe routing 0x8F82E-0x8F864 - these FUN_0008f77c internals are C1's decode [V] and were NOT
   re-derived by this verification), the VAP eligibility loop 0xB9EE2-0xB9F6C, the CRX builder Gsel
   0xB9816 / Gclass 0xB9864, and the MAC RX admission writers (Track B). Already dump-present, so no
   seeded decompile is needed for them; use the dump directly with rizin xrefs.
Expected deliverable: the store/clear PC of the `sp+0x19` byte and the predicate that makes
probes pass and unicast auth fail (candidate: MAC address admission or the auth block's
SA/sequence duplicate suppression at 0x8F994).

### 6.2 qemu + gdb watchpoint replay (dynamic; corrected observable)

Extend the proven C2 harness pattern (qemu-system-arm -M virt, firmware bytes relocated into RAM,
externals NOP-ed): relocate the contiguous producer span CA 0xB53A4..0xB54D3 into RAM (e.g.
0x48006000; wrappers and body use PC-relative branches, so keep the span together); patch only the
absolute literals: 0x180814 -> RAM band-object table in the wrappers; the body's own literal-pool
targets (0x41CDE/0x41F90 log, 0x102822 alloc, 0x102760 post, 0xB52F0 re-arm) can be NOP-ed one at a
time. Build a RAM band object: [+0x2A0] -> SMAC ctx stub, [+0x348] state (gate clear), [+0x66C] list
head, [+0xCC0]=0; SMAC ctx [+0xE8]=0 (gate clear), [+0xE4]=0 (ack). Pre-populate the completion ring
so 0xB084C returns a synthetic record whose +6 byte is the watch target; wire the chain node to
0xB0C88. Run `qemu-system-arm ... -gdb tcp::1234 -S`, attach
`arm-none-linux-gnueabihf-gdb`, set `watch *(unsigned char*)(<record>+6)`.

**Corrected expected observable:** the watchpoint will **not** fire in the producer path
(0xB54C8 -> 0xB53A4 -> 0xB0C88); info[+6] is written later by FUN_000b9780 at 0xB9BDA/0xB9F8C after
the record is delivered to the CRX builder. The decisive watchpoints are instead
(1) `watch *(unsigned char*)(<frame_stack>+0x19)` / break at 0x9195E-0x9196A in FUN_000914cc
(fires on the host-forward decision; with a synthetic auth record the predicate at 0x8F874/0x8F994
decides it) and (2) `watch *(unsigned int*)(node_payload-0x1F)` / break at 0xB9816/0xB9864
(Gsel/Gclass descriptor bytes; class nibble must be 1 or 2). -d in_asm should show
0xB54C8 -> 0xB53A4 -> ... -> 0xB9780 when a record is delivered; if the watch at `sp+0x19` never
fires, the frame was dropped before the host list (upstream MAC admission / descriptor routing),
which is then the Track-B answer.

### 6.3 Why this is decisive

* It closes the only remaining *software* degree of freedom on the decoded path: whether a record
  exists, whether the append flag is set, and whether the auth-specific block (0x8F874) consumes it.
* It needs no firmware modification and no device write; the watchpoint replay is deterministic and
  reproduces the same instruction stream the SoC runs.
* The registration layer is already settled statically and dynamically (this verification), so any
  remaining failure is downstream of it - the technique above is the shortest path to decide which.

---

## 7. Exact read-only bench reads (no fire; human-attended; no writes)

Host mapping: `host_phys = 0x40000000 + 0x6B8000 + CA` (CPU image RAM window; verified for all
six addresses below). **None of these writes anything; the INTC enable/raise banks 0x4016xxxx are
not host-visible** (outside the host region-3 window 0x40000000..0x4011FFFF and outside the six
inbound iATU regions [V*]), so the enable words remain inferred, not readable.

| # | read (u32 unless noted) | CA | expected on a stock-class boot | proves / discriminates |
| ---: | --- | ---: | --- | --- |
| 1 | **0x40835398** | 0x17D398 | `0x00000060` (count word; formula [V], value [V*]) | image entry A ran the INTC init; 0x60 implies `[0x40161004]&0x1F==2` |
| 2 | **0x408354F4** | 0x17D430+4*0x31 | `0x000B54C9` (Thumb handler 0xB54C8) | boot task ran the per-band init for band 0 (2.4 GHz) |
| 3 | **0x4083550C** | 0x17D430+4*0x37 | `0x000B54BD` (Thumb handler 0xB54BC) | per-band init for band 1 (5 GHz) |
| 4 | **0x4083542C** | 0x17D42C (record+0x94) | `0x000C19D1` (BUG stub; [V*] committed read) | boot task ran the late prelude and one-shot disarmed the reset-dispatch FIQ slot (it is set at CA 0x47D08 only when the CA 0xBC1DC(5) probe returns 0) |
| 5 | **0x40838814** (array) | 0x180814 | `[0x4083881C]` = band-0 object pointer (stock-class `0x00174BF0`), `[0x40838830]` = band-1 (`0x00175A18`) ([V*] prior-lane publish data; [I] for a stock boot) | the producer has its per-band objects (wrappers deref +8/+0x1C of this array) |
| 6 | **0x4082D8B0** (u8 counter) | 0x174BF0+0xCC0 | increments on every RX-complete | the producer body 0xB53A4 actually executes (the [V*] "P8 producer" observable); read twice around a probe injection |

Interpretation: (2)+(3) holding their expected values while (6) never moves means the break is **not**
the INTC registration (look at enable/raise or the MAC/upstream path); (2)/(3) reading 0 while (1)
holds 0x60 means the boot task/per-band-init ordering class (a different failure class). (4) reading
0 means the boot task did not reach CA 0x47D08 (consistent with the boot-task-not-run class the
prior lanes discuss). No read of the RC misc window `0x10161000`; no UART; no writes; no fire.

---

## 8. Regeneration (host-only; exact commands)

Evidence committed next to this report:
`evidence/v_c2_recheck.out` (60 PASS lines), `evidence/v_c2_qemu_serial.out`,
`evidence/v_c2_qemu_summary.txt`, `evidence/v_c2_objdump_crosscheck.out`,
`evidence/v_c2_rizin_crosscheck.out`.

```sh
REPO=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
cd $REPO
# pins
sha256sum $FW /home/shibbityshwab/staging-fi/rom16k.bin
# 60 independent assertions (static decode + dump census + probe arithmetic)
.provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_c2_recheck.py
# qemu replay of the committed recipe (prints the 13 serial lines from C2 Appendix A.2)
sh opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_c2_rerun_qemu.sh
# fast dump check for one missing function
grep -n 'FUN_000b53a4' /home/shibbityshwab/fwruntime/dump.c      # empty
grep -n 'FUN_000b9780' /home/shibbityshwab/fwruntime/dump.c      # present
```

(qemu details: qemu-system-arm 11.1.3, GNU as/ld 2.38.20220708; the scripts use only /tmp
scratch and never copy vendor bytes into tracked text.)

---

## 9. Limits of this verification

1. **Hardware semantics stay [U]:** the meaning/behaviour of the INTC registers 0x40161000/04,
   the enable/raise banks 0x401611xx/0x401612xx/0x401613xx and the 0x40161C00 block is not proven
   by instruction playback; the qemu experiments exercise the firmware's own instructions with
   stubbed externals, not the real interrupt controller or MAC.
2. **Live values stay [U] except where a committed bench read is cited:** count word 0x60 and FIQ
   slot 0xC19D1 are [V*]; handler slots 0x000B54C9/0x000B54BD are [V] code expectations whose live
   presence depends on the boot task having run; band-array pointer values are [V*]/[I].
3. **Physical band labels** (band0 = 2.4 GHz, band1 = 5 GHz) are the project's lane convention
   [V*]; the registration decode itself proves band-index 0/1 only.
4. **C1's band label in its sec. 5** ("0xB54BC band 0") is transposed relative to the per-band init
   registration (selector 0 -> 0xB54C8): C1's writer conclusion does not depend on it, but do not
   reuse that parenthetical. C2's own band labels are consistent with the registration decode.
5. **Name-table reference count** is 0 addressable CPU0 references; the 15 raw word matches
   (0x0001055C) are overlapping halves of u16 data tables, not pointers - do not present them as
   "references" either way without that caveat.
6. `FUN_0008f77c`'s internal auth block (0x8F874/0x8F994) is C1's decode [V]; this verification only
   re-derived the `info[+6]` stores, the G7 consumer, and the `sp+0x19` forward-flag gate that bind
   C1's claim, not the auth-block internals.
7. No device contact was made; no firmware/driver change is proposed by this verification.
