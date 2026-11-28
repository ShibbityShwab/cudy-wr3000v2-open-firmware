# Hi5622V100 Wi-Fi firmware — RUNTIME ARCHITECTURE REFERENCE

**Lane:** `wifi-fw-runtime`. **HOST-ONLY**: static analysis of the pinned local firmware blob +
the vendor host modules read in place. No router was contacted, no image was built, no flash, no
UART. **No vendor bytes are reproduced in this directory** — everything below is derived
annotation (addresses, offsets, decoded structure, instruction mnemonics).

This is the "how the firmware actually works" document the notebook was missing: the boot
contract, the RTOS that runs on the Wi-Fi core(s), the interrupt/event dispatcher, the
timer/messaging machinery, the memory map (TCM/PKTRAM/WRAM/IO) and the fault path — each claim
pinned to a decompiled/disassembled site. It is a **reference**, not a patch lane: it changes no
image.

Inputs (local evidence, read in place, never copied):

| artifact | identity | convention |
| --- | --- | --- |
| `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` | 928,920 B, sha256 `7fc87e20…311b` | **CA = file offset + 0x40000** |
| `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/cfg_device_hisi.ini` | device-custom ini (ITCM/DTCM/custom-blob loader keys) | loader addresses are CA |
| `/tmp/ghfw/dump.c` | Ghidra 12.2 headless decompiler dump of that blob (base 0x40000) | function keys are CA |
| `hi5622v100_plat.ko` / `hi5622v100_wifi.ko` | vendor host modules (symbols; read in place) | `.data` region table |
| prior lanes | `wifi-rom-flow`, `wifi-event-router`, `wifi-fw-wheel`, `wifi-abort-rca`, `wifi-fw-postboot`, `wifi-fw-audit`, `wifi-thermical-re` / `wifi-firmware-re` (cited, not repeated) | [V*] = device-measured |

Tool: [`tools/fwrt.py`](tools/fwrt.py) (this lane; capstone decode, decompile index, literal
resolver, branch/word xref census, `--selftest`). Reproduction: §11.

Grades: **[V]** re-derived here from the pinned artifacts; **[V\*]** bench-measured by a cited
prior lane; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph)

The image is a **single-loaded bare-metal ARMv7 image for the Wi-Fi chip's embedded core(s)**
(2 cores are enumerated; CA = file+0x40000). The mask ROM owns the real vectors and the loader:
it consumes a **0x64-byte image header** at CA 0x40000 whose words are {entry A = system/HW
init 0x46970, entry B = OS bootstrap 0xC742C}, a **17-word crash bulletin board** (+0x08 mask,
+0x0C..+0x4C frame) and the **first five ARM exception vectors** (+0x50..+0x60). The image end
carries two **relocatable blade images** — an **ITCM image** (CA 0x117BC4, len 0xA968 → copied to
CA 0x400000, 64 KiB window) that starts with an 8-entry ARM vector table and the IRQ/fast-path
code, and a **DTCM image** (CA 0x12252C, len 0x76C → CA 0x410000, 32 KiB window) that is an
interrupt/registration descriptor table. Entry A is the boot memory initialiser: it reads the
host-populated **platform custom-info block at CA 0x1B2800** (the ini's
`firmware_plat_custom_*`), copies ITCM/DTCM out of the image into TCM, programs a **21-entry
MPU/region table (CA 0x106134)** via CP15 c6, disarms/initialises the SoC and clock blocks, then
**clears BSS 0x117C00–0x1ADDE0 and PKTRAM 0x1000000–0x10E0000**. ROM then calls entry B per core:
set a system flag, zero the **4 KiB stack-page header**, per-core cache/MPU init, event-controller
init (CA 0x40160100 block), create the `idle0`/`idle1` threads, and enter the **scheduler
main loop CA 0xC704C**. That loop arms the hardware tick (CA 0x40160600, reload 0x61A800, software
event 0x1D), picks the highest-priority ready TCB from the per-core control block
**CA 0x173060 + core*0xCC**, and context-switches through the **ARM veneer CA 0x103B60 →
0x102C04/0x102C14** (save/restore 16-word frame + SPSR, full software switch, not an exception
return). Hardware interrupts enter through **image+0x64** (an ARM trampoline at CA 0x40064) which
saves the context, reads the event controller's current vector **CA 0x4016010C**, calls the
dispatcher **0xC2EFC**, and dispatches the id (≤0x5F) through the 64-slot handler table
**CA 0x17D430**; after the handler it re-arms, and if the current task's stack-page flag is set it
runs the **deferred dispatch 0xC26B8** (which is where rescheduling happens). Timers exist at two
levels: the 0x1D tick with a **10-tick round-robin quantum** per priority (tick handler
0xC6C88), and a software **deadline wheel** at CA 0x117C00 (head 0x117FD8) whose nodes are linked
by the OS wait/sleep primitive `0xC2E3C → 0x41594`; protocol timers hang off the boot-installed
common-timer callback 0x4C6DC. Host Wi-Fi messages arrive as **HCC H2D mailbox bits**: the
wrapper CA 0x40294 loads the **HCC instance 0x10C190**, ack (out[5] 0x400392F0), read+clear
pending mask (out[0] 0x40039010), ring the H2D-done doorbell (out[2] 0x400392D4), then
**dispatches each set bit through the instance's 10-entry {fn,arg} table (template word
0x118D68 = ITCM-blade offset 0x11A4 → runtime CA 0x4011A4)**. The consumers allocate **16-byte netbuf headers from the PKTRAM
pool CA 0x10582B8**, fill them, and route them through the message table at **CA 0x171B6C** with
the portable API `0x102822 alloc / 0x102760 send / 0xBEFF8 free`; the idle thread (0xC6A08) also
produces the D2H heartbeat and drains a PKTRAM ring. Faults are a **crash bulletin board +
host-recovery handshake**: the five ARM stubs build a 17-word frame, the common routine
0xC6E14 raises per-core event 0x22/0x23, stages the frame into the image header
(CA 0x40008/0x4000C–0x4004F), snapshots three crash regions into PKTRAM CA 0x10DB800, announces
`out[1] ← 4` + doorbell `0x40101434 ← 1`, and then **spins until the host writes the `0xcece`
recovery magic to CA 0x4000010C** — which is exactly the "stuck exception, power-cycle only"
state the bench saw. Everything else in the runtime is built from three primitives: per-core
spinlocks/seqlocks (0xC2354/0xC2394/0xC2730), a self-referential doubly-linked list op
(0xC2114/0xC2122) and the static netbuf/pool allocator. There is no heap.

---

## 1. Image layout, header, and the ROM contract

### 1.1 Overall map (CA = file+0x40000) [V unless marked]

| CA range | content | evidence |
| --- | --- | --- |
| 0x40000–0x40064 | **image header** (see 1.2) | header words [V] |
| 0x40064–0x1081xx | dense ARM/Thumb code (`0x40064` = IRQ trampoline, ARM) | disasm [V] |
| ~0x108200–0x108400 | zero alignment gap | [V] |
| ~0x108400–0x10FA00 | string/debug-name region (thread names, lock names, smac_* ISR/message names) | [V] |
| ~0x10FA00–0x10FC00 | zero alignment gap | [V] |
| ~0x10FC00–0x117Bxx | static tables: msg/HCC tables, IO-init tables, netbuf pool descriptors, band channel maps | [V] |
| 0x117B48 / 0x117AD4 | band-0 (14-row) / band-1 (29-row) channel maps | prior `wifi-fw-desc-pool` [V] |
| **0x117C00** | **global data base**: timer wheel/global objects; BSS clear starts here | literals [V], §5 |
| 0x117BC4 + 0xA968 | **ITCM source image** (vectors + fast-path/IRQ code) | ini + entry-A copy [V] |
| 0x12252C + 0x76C | **DTCM source image** (interrupt/registration table) | ini + entry-A copy [V] |
| 0x122C98 | image end (CA; 928,920 B blob) | size [V] |
| 0x1B2800 | **platform custom-info block** (host-populated, 0x60 B) | entry A `r6` [V]; ini key [V] |
| 0x1B2860 | **Wi-Fi custom blob** (host-populated; ini len 0x9A8) | ini [V] |
| 0x1BD000 / 0x1BE000 | per-core 4 KiB thread stack tops (core1/core0) | thread-create literals [V], §4 |
| 0x1BF000 | **host/firmware handshake page** (boot loader uses it as loader-area top) | entry A literal [V], prior `wifi-rom-flow` [V*] |
| 0x1ADDE0 | BSS clear end | entry A literal [V] |
| 0x1000000–0x10E0000 | PKTRAM cleared at boot; 0x10582B8 netbuf pool; 0x1060440+ rings; 0x10DB800 crash dump | entry A / literals [V] |
| 0x400000 / 0x410000 | TCM destinations: ITCM 64 KiB / DTCM 32 KiB | entry-A copy [V], MPU table [V] |
| 0x40000000+ | IO window (event controller 0x40160100, mailbox 0x40039000, ETE 0x4003A000, MAC/UART/etc.) | code literals [V] |

Six host-visible inbound regions (vendor `.ko` region table, prior `wifi-firmware-re` §3.1 [V] /
bench-confirmed [V\*]): region 0 `0x00000000–0x001BFFFF` ROM_WRAM; 1 `0x00400000–0x00417FFF`
TCM_NOACP; 2 `0x01000000–0x011DFFFF` PKTRAM_NOACP; 3 `0x40000000–0x4011FFFF` IO;
4 `0x02000000–0x021DFFFF` ACP; 5 `0x01200000–0x01417FFF` ACP/firmware. Host BAR0 rules: firmware
CPU addresses = `0x6B8000 + CA`; IO CA = `0x3B8000 + (CA − 0x40000000)`; PKTRAM = `0x1D8000 +
(CA − 0x01000000)` (prior `wifi-fw-ready-gate` §5 [V]).

### 1.2 The 0x64-byte image header — three roles at once [V]

Words at CA 0x40000 (all verified by direct read of the pinned blob):

| offset | word | role |
| --- | --- | --- |
| +0x00 | `0x00046971` | Thumb **entry A** (system/HW init, CA 0x46970) |
| +0x04 | `0x000C742D` | Thumb **entry B** (OS bootstrap, CA 0xC742C) |
| +0x08 | `0x0000` → runtime halfword **exception-seen mask** | common routine ORs `1<<vector` here (§8) |
| +0x0C..+0x4F | 17 zero words → runtime **exception frame** | 0xC6E14 copies the interrupted 17-word frame here |
| +0x50 | `0x00103140` | ARM **reset** vector |
| +0x54 | `0x00103114` | ARM **undefined** vector |
| +0x58 | `0x001030E8` | ARM **SVC** vector |
| +0x5C | `0x001030BC` | ARM **prefetch abort** vector |
| +0x60 | `0x00103090` | ARM **data abort** vector |
| +0x64 | ARM code: IRQ/exception trampoline (0x40064) | ROM's IRQ path target (§3.1) |

So the header is **loader descriptor + fault bulletin board + vector tail** simultaneously. The
five exception entries are the first five entries of the standard ARM table (IRQ/FIQ are ROM's).

### 1.3 The two header entries

**Entry A — CA 0x46970 (Thumb), system/HW initialiser [V]**
Large function; touches SoC clock/reset glue at CA 0x40105000 and 0x401012xx, reads the
custom-info block **CA 0x1B2800** (`ldr r6,=0x1B2800` at 0x469AC), copies the config words
`[r6+0x24..0x54]` into its own structure, configures UART/clock/PHY-side blocks, and calls
`0xBBDEC` ×2, `0x40D60` ×3, `0x40EE8`, `0x4010A`, `0x40244` (udelay), the event-controller init
**`0xC3024`** (0x46EDA) and **`0x4041C`** (0x46EF2), raises an event through `0xC6DB8` (0x46946),
zeroes its own stack-page header (`0xC2082`, 0x46D34), and then runs **the boot memory
initialiser** (§2) at 0x46D38–0x46DA0. It is only reachable from the ROM (no in-image caller
[V, branch census]).

**Entry B — CA 0xC742C (Thumb), per-core OS bootstrap [V]** (`dis`: 0xC742C..0xC7456):
1. `[0x17D398] |= 0x10` — set the OS-initialised flag in the system object.
2. `bl 0xC2082` — zero this core's 4 KiB **stack-page header** (16 bytes at SP page base).
3. `bl 0xC2020` — per-core **cache + MPU init**: CP15 cache maintenance helpers, then loop 21
   times over the **MPU/region table CA 0x106134**, calling `0xC19F8` (CP15 c6 writes), then
   re-enable caches (see §2.3).
4. `bl 0xC3024` — **event-controller init**: `0x40160100 ← 1`, `0x40160104 ← 0xFF`,
   `0x40160108 ← 3`, fill 9 event-priority words at `0x40161380`, program event priorities
   through `0xC1A3C` and fail-fast if any fails.
5. `bl 0xC2098` (read core id), `bl 0xBEDD8(3)` (per-core message/hcc side init).
6. `bl 0xC73A0` — create the **idle thread for this core** (§4.4).
7. tail `b 0xC704C` — enter the **scheduler start** (§4.1).

The ROM is expected to invoke A once and B on every core (the exact per-core entry split is
**[U]**; the idle-create code explicitly branches on `FUN_0xC2098 & 3`, so B is written for both).

### 1.4 Reset and the boot-task slot

The reset vector stub CA 0x103140 pops the ROM-saved r0, `srsdb/cps #0x13`, saves a full frame,
reads `[0x17D398+0x94]` and `bx`es it if non-zero — the **reset dispatch slot** (`CA 0x17D42C`)
**[V]**. On a cold boot the slot must already contain Thumb 0x00047629 (the one-shot **boot
task 0x47628**), but 0x47628 is *not materialised anywhere in the image* (literal/movw/movt/ADR/BL
census) — the ROM arms it **[V** scan, **[I]** ROM action; prior `wifi-rom-flow` §2.4 reached the
same conclusion). The boot task runs the first-boot init, sends the id-1 message, and disarms its
own slot to a BUG stub (0xC19D1) so it can never run twice.

---

## 2. Boot memory initialiser (entry A, CA 0x46D38–0x46DA0) [V]

This is the single most important block for the memory map. Registers at the site:

```
0x46D3A  ldr  r2,[r6,#4]      ; custom-info[+4]
0x46D42  ldr  r3,[r6,#8]      ; custom-info[+8]
0x46D44  ldr  r8,[r6,#0xC]    ; custom-info[+0xC]
0x46D48  ldr  sb,[r6,#0x10]   ; custom-info[+0x10]        (r6 = 0x1B2800)
0x46D4C  ldr  r1,=0x1BF000    ; loader-area top guard
0x46D4E  add  r0,sb,r8 ; cmp r0,r1 ; bhi skip
0x46D56  movs r1,#0xC000 ; mov r0,#0x400000 ; bl 0xC1E44   ; safe memcpy(dst 0x400000, cap 0xC000, src=[+4], len=[+8])
0x46D64  mov  r2,r8 ; mov r3,sb ; movs r1,#0x8000 ; mov r0,#0x410000 ; bl 0xC1E44
0x46D78  memset(dst=0x416400, len=0x80, 0) ; [0x416400] = custom-info[0]   ; DTCM tail scratch
0x46D86  ldr r0,=0x117C00 ; ldr r3,=0x1ADDE0 ; memset(0x117C00, 0x1ADDE0-0x117C00, 0)
0x46D94  memset(0x01000000, 0xE0000, 0)
```

* **ITCM image** (src CA 0x117BC4, len 0xA968) → **CA 0x400000** (window cap 0xC000 = 64 KiB).
* **DTCM image** (src CA 0x12252C, len 0x76C) → **CA 0x410000** (window cap 0x8000 = 32 KiB).
* **BSS** = CA 0x117C00–0x1ADDE0 (615 KiB) cleared.
* **PKTRAM** = CA 0x01000000–0x010E0000 (896 KiB) cleared.

The {src,len} pairs live in the **platform custom-info block at CA 0x1B2800** (host-populated;
ini keys `firmware_plat_custom_src_addr=0x1b2800`, `firmware_plat_custom_len=0x60`), at
`+0x04..+0x10`. The `cfg_device_hisi.ini` values are exactly consistent with the observed copy
bounds: `firmware_itcm_src_addr=0x117bc4`, `firmware_itcm_len=0xa968`,
`firmware_dtcm_src_addr=0x12252c`, `firmware_dtcm_len=0x76c` — and
`0x117BC4+0xA968 = 0x12252C`, `0x12252C+0x76C = 0x122C98` = image end [V, ini math]. So the
firmware **self-loads its TCM blades from its own tail**; the host only has to publish the
descriptor block. The safe-memcpy helper `0xC1E44` is `(dst, dst_capacity, src, len)` and enforces
capacity + non-overlap (decompiled at 0xC1E44) [V].

### 2.1 The ITCM blade (CA 0x117BC4, len 0xA968)

Starts with an **8-entry ARM exception vector table** [V, dis]:
`ldr pc,[pc,#0x18]` ×5, `nop`, `ldr pc,[pc,#0x14]` ×2, whose literals are
`0xA3EC, 0xA324, 0xA34C, 0xA374, 0xA39C, 0xA4B0` — i.e. the ITCM blade lets the mask ROM own the
handler bodies (ROM addresses < 0x40000) while the blade owns the vector location. After the
vectors the blade is mixed ARM/Thumb fast-path code; e.g. 0x117C54 is a range-checked event
dispatcher stub (`cmp r0,#0x5F`; `movw r3,#0x7B8; movt r3,#1` → **handler table at ROM CA
0x107B8**), and the panic idiom `movs r3,#0; str r3,[r3]; udf #0xff` appears throughout. This is
the second, independent event path noted by `wifi-event-router` ("dispatcher in the image tail",
handler table at 0x107B8) [V] — now localised: it is **ITCM code at CA 0x400000+offset** once
loaded, fed by the second controller 0x4018010C/0x40180110.

### 2.2 The DTCM blade (CA 0x12252C, len 0x76C)

An array of 12-byte triplets `{IO CA, id, 0}` [V, read in place]:
`{0x40034000,0x3A}, {0x40034014,0x3A}, {0x40034028,0x3A}, {0x4003403C,0x3A},
{0x40035000,0x3B}, … {0x40107000,0x3A}` plus later non-IO entries. Shape and the `id` column
(0x3A/0x3B/…) identify it as the **interrupt/registration descriptor table for the fast-path
layer** (which register block raises which event id). The exact consumer is the ITCM IRQ path
**[I]** — it is DTCM-resident data and the ITCM blade is the only code guaranteed to be adjacent.

### 2.3 The MPU / region table CA 0x106134 (21 × 16 B) [V]

Programmed by `0xC2020` → `0xC19F8`, which writes CP15 c6 from each entry
(`mcr p15,0,<word0>,c6,c2,0`; `word1→c6,c1,0`; `word2→c6,c1,2`; `word3→c6,c1,4`), with an
alignment check derived from `word2` bits [5:1] (`size exponent`, mask `0x100<<(e-7)-1`).
Decoded table (base = word1; usable size from the encoding; attr = word3):

| idx | base | size enc | derived size | attr |
| --- | --- | --- | --- | --- |
| 0 | 0x00000000 | 0x3F | (special) | 0x100F |
| 1 | 0x00000000 | 0x1B | 4 KiB | 0x050F |
| 2 | 0x00040000 | 0x23 | 256 KiB | 0x010F |
| 3 | 0x00080000 | 0x25 | 512 KiB | 0x010F |
| 4 | 0x00100000 | 0xC027 | 1 MiB | 0x010F |
| 5 | **0x00400000** | 0xC01F | **64 KiB (ITCM)** | 0x110C |
| 6 | **0x00410000** | 0x1D | **32 KiB (DTCM)** | 0x110C |
| 7 | **0x01000000** | 0x8027 | 1 MiB (PKTRAM, cached) | 0x110C |
| 8 | 0x01100000 | 0x8027 | 1 MiB (PKTRAM, cached) | 0x110C |
| 9 | 0x40000000 | 0x23 | 256 KiB (IO slot0) | 0x1101 |
| 10 | 0x40040000 | 0x23 | 256 KiB (IO slot5/MAC) | 0x1101 |
| 11 | 0x40080000 | 0x25 | 512 KiB (IO slot6) | 0x1101 |
| 12 | 0x40100000 | 0x21 | 128 KiB (IO misc) | 0x1101 |
| 13 | 0x40160000 | 0x19 | 8 KiB (event controller) | 0x1110 |
| 14 | 0x80000000 | 0x3D | 2 GiB (host-DRAM window) | 0x1101 |
| 15 | 0x01000000 | 0xC025 | 512 KiB (PKTRAM alias) | 0x110F |
| 16 | 0x01100000 | 0xC025 | 512 KiB (PKTRAM alias) | 0x110F |
| 17 | 0x00000000 | 0x113 | (ROM/vector view) | 0x150F |
| 18 | 0x00040000 | 0x123 | 256 KiB | 0x050F |
| 19 | 0x00080000 | 0x23 | 256 KiB | 0x050F |
| 20 | 0x000C0000 | 0x21 | 128 KiB | 0x050F |

Take-aways: the firmware's own view of memory is **WRAM 0x40000–0x1FFFFF, ITCM 0x400000 (64K),
DTCM 0x410000 (32K), PKTRAM 0x1000000/0x1100000 (two 1 MiB banks with a second, differently
attributed 512 KiB alias each — cached vs uncached/DMA view), IO slots at 0x40000000/0x40040000/
0x40080000/0x40100000, the event controller 0x40160000, and a 2 GiB host-DRAM window at
0x80000000**. Entries 17–20 are the ROM/exception-code views of the same WRAM banks (different
attrs). Naming of the CP15 fields is [V] for the writes and [I] for "MPU" (the core may be a
custom ARMv7-R class unit; the exact c6 semantics are [U]).

---

## 3. Interrupts and the event dispatcher (the "main loop" on the IRQ side)

### 3.1 Hardware entry: image+0x64 ARM trampoline [V]

CA 0x40064 (ARM state) is the only in-image dispatch entry the ROM can vector to. Sequence
(disassembled):

```
sub lr,lr,#4 ; srsdb sp!,#0x13 ; cps #0x13        ; SVC stack, ARM exception-style save
push {r0-r12} ; align sp ; push {align,lr}
page = sp & ~0xFFF ; [page+4]++ (dispatch nesting)
blx 0xC2EFC                                       ; C event dispatcher
[page+4]-- ; r6=[page] ; if (r5==0) ... ; if r6: bl 0x103B50   ; 0x103B50 = ldr pc → 0xC26B8 (deferred dispatch)
clrex ; restore ; rfeia sp!                        ; return to interrupted context
```

So the channel is: **ROM IRQ vector → image 0x40064 → event dispatcher 0xC2EFC → (optionally)
deferred dispatch 0xC26B8 before return**. The per-core **stack-page header** is the OS's
current-context state: `[page+0]` = deferred-work pending, `[page+4]` = dispatch nesting,
`[page+8]` = in-IRQ nesting (used by `0xC21DA`), `[page+0xC]` = current TCB pointer (`0xC2BEC`).
Every task stack is a 4 KiB-aligned page, so `S & ~0xFFF` finds it.

### 3.2 The event dispatcher 0xC2EFC [V]

```
r7 = [0x4016010C]           ; current-vector status word, low 10 bits = event id
id = r7 & 0x3FF ; (id ≤ 0x5F) ? handler = [0x17D398 + 0x98 + id*4] : handler = 0
[page+8]++ ; r0:r1 = 0x4181C()          ; 64-bit free-running time base
lock(0x17D3D8)                          ; system-object lock (+0x40)
if ([0x17D398+0x74] != 1) ...           ; per-core dispatch mode (single-core fast path)
cpsie i ; if (handler) handler() ; cpsid i
[0x40160110] = r7                       ; ACK/EOI: write the status word back
...
if (current TCB && [page+8]==0):
    TCB->irq_time (+0xA8, 64-bit) += now - entry_time
    idx = TCB->+0xC8[core]++ & 7 ; TCB->+0xD0[core*8+idx] = id     ; per-task last-8-event trace ring
```

Two structures are established here: the **64-entry event handler table at CA 0x17D430**
(0x17D398+0x98, RAM, populated by entry A: `[0]=0xC2081`, `[1]=0xC20A3`, `[0x1D]=0xC6C89`, …) and
the **per-TCB event trace ring** (`+0xC8` counter, `+0xD0` 8 slots/core). The event controller
register block is the one previously decoded by `wifi-event-router` §2 [V]/[V\*]: enable
0x40160100, threshold +4, config +8, status +0xC, ack +0x10, per-event banks
enable 0x40161100+4*(id>>5), pending-set 0x40161180 and mirror 0x40161280, priority
0x40161400+4*(id>>2) (writer `0xC1A3C`), target byte 0x40161800+… (writer `0xC74B0`).

### 3.3 Raise / enable primitives [V]

* `0xC6DB8(event, …)`: range-check `0x10 ≤ id ≤ 0x5F` (else `str r3,[r3]; udf` panic), takes the
  system lock at `0x17D398+0x2DE`, then `[0x40161180 + 4*(id>>5)] = 1<<(id&31)` and the mirror
  `[0x40161280 + …]` — i.e. software-set an event (decompiled and disassembled).
* `0xC6FF4(event, …)`: same range check, `[0x40161100 + 4*(id>>5)] = 1<<(id&31)` — per-event
  enable (W1S).
* `0xC1A3C(id, level)`: event priority programming, validates id against a global count and
  writes the priority bank at 0x40161400 [V, called by 0xC3024].
* `0xC6C88` = **event 0x1D handler** = the OS tick (§4.3); `0xC6A08` = idle-thread body (§4.5).

Event catalog (firmware-raised, census over `bl 0xC6DB8`/`0xC6FF4` plus known handlers):

| id | source/site | meaning |
| --- | --- | --- |
| 0x1D | enabled by scheduler start 0xC708C; handler 0xC6C88 | **OS tick** (hardware timer 0x40160600) |
| 0x22 / 0x23 | common-exception routine 0xC6E2E, per-core table 0x105FDC | **fault notify** (core0/core1) |
| 0x30/0x31/0x32 | PHY/radio code 0xD43E4, 0xB0CB6 | radio/PHY completion group |
| 0x36/0x37/0x38 | same | radio sub-events |
| 0x3D | 0xD43E4 | radio event |
| 0x46 | enabled in `FUN_00041844` | MAC/channel event |
| 0x4C | raised by `pcie_msg_init` (0x49754/0x4975A), handler = H2D mailbox dispatcher 0xC18AC | **host H2D doorbell** |
| 0x4E | raised by same; handler = D2H flush 0xC6108 | **D2H flush request** |
| 0x53 | 0xB073A/0xB0CB6 | radio event |

The full smac-side event names live in the image's debug name blob (CA 0x12266C off-set region:
`smac_common_timer_2g_isr`, `smac_rx_complete_5g_isr`, `smac_tbtt_5g_isr`, …) and the
`smac_msg_proc_*` H2D command surface (prior `wifi-firmware-re` §1.6 [V]); the **name blob is not
referenced by code** (name-only debug blob [V], prior `wifi-fw-desc-pool`).

### 3.4 The OS tick (event 0x1D → 0xC6C88) [V]

```
/* 0xC6C88 */ writes 1 to [0x4016060C] (timer clear/latch)
core = 0xC2098() ; lock(0x173060 + core*0xCC) ; cur = [core_cb+0x34]
if (cur) { if (--cur->quantum (+0x88) == 0) {
    cur->quantum = 10                                     ; 10-tick round robin
    if (cur->ready list non-trivial && cur->prio (+0x31) > 0xF) ...
    else { list_remove(cur); list_insert(core_cb + 0x3C + prio*8, cur); *[stack-page+0] = 1 } ; request reschedule
} }
unlock
```

The 10-tick quantum is visible directly (`movs r3,#0xA; str r3,[r1,#0x88]`). Setting
`[stack-page+0]` is what makes the IRQ trampoline call the deferred-dispatch path on the way out.

---

## 4. The RTOS: tasks, scheduler, context switch

### 4.1 Scheduler start / per-core main loop CA 0xC704C [V]

```
0xC704C: [page+4] != 0 ? (nested) : panic(path via UDF)
        set timer block CA 0x40160600: [0]=0x61A800, [4]=0x61A800, [8]=7, [0xC]=1
        enable event 0x1D (0xC6FF4)
        [page+4]++ ; cpsid i
  loop: next = 0xC2324(core_cb)                  ; highest-priority ready TCB
        if (next) { 0xC2442(core_cb,next); [core_cb+0x34]=next; next->flags|=1;
                    set core bits; b.w 0x103B60 }   ; veneer → 0x102C04 context restore
        else      { 0xC2B7A(); [0]=0 }             ; idle path / panic if no idle task
```

`0x103B60` is a Thumb "bx pc"-style veneer into ARM `b 0x102C04`; `0x102C04` is the ARM
**restore half** of the context switch:

```
0x102C04 (ARM): ldr sp,[r0] ; ldm sp!,{r4} ; msr spsr_fsxc,r4 ; ldm sp!,{r0-r12,lr,pc}^
0x102C14 (ARM): stmdb sp!,{lr} ; push {r0-r12} ; mrs r4,apsr ; ...  (save+store sp into *r0)
```

called as `0x102C04(prev_tcb+8)` / `0x102C14(prev+8, next+8)` (TCB+0x08 = saved SP). This is a
full software context switch in SVC mode (not an exception return). The veneer at 0x103B50 is
`ldr pc,[pc,#-4] → 0xC26B8` (deferred dispatch).

### 4.2 The scheduler body CA 0xC24DE (`sched(force)`) [V]

Per-core control block (CBC) = **CA 0x173060 + core*0xCC**. Fields established by the code:

| off | meaning | evidence |
| --- | --- | --- |
| +0x00..0x30 | (seqlock/counters; `0xC2354` wait-free read of a 32-bit counter packed as two u16 halves) | disasm |
| **+0x34** | current TCB | `[core_cb+0x34]` everywhere |
| +0x38 | previous/current shadow TCB (cleared on switch) | 0xC2B88/0xC24DE |
| **+0x3C + 8*prio** | 16 ready-queue list heads (doubly linked, self-referential) | 0xC2324/0xC246C |
| +0xBC | per-core "yield/rotation" byte | 0xC24DE/0xC20C0 |
| **+0xBE** | 16-bit **ready bitmap** (bit n = priority-n queue non-empty) | 0xC2324 |
| +0xC0 | current highest priority (u16) | 0xC24DE/0xC246C |
| +0xC2 | lowest/effective priority (u16) | 0xC2442 |
| +0xC4 | blocked/timed-out list head | 0xC28E4/0xC2B88 |
| +0xC8 etc. | (per-core counters) | — |

Scheduler flow (decompiled 0xC24DE): lock core; `cur=[+0x34]`; if none → idle path; if
`force==0 && cur->state != 2` dequeue/rotate; compare priorities; `pick = 0xC2324(cbc)`; if
`pick != cur` set `cbc->cur=pick`, `pick->flags |= 1`, `save = 0x102C14(cur+8, pick+8)`; unlock;
`0xC26E0()` drains deferred work. `0xC2324` = bitmap → lowest set bit → list head:
`bitmap=*(u16*)(cbc+0xBE); prio=31-clz(bitmap&-bitmap); return (prio≤0xF)? *(cbc+0x3C+8*prio) : 0`.

### 4.3 TCB layout (created by 0xC7218, static pool) [V]

Size **0x238 B**; static idle TCBs at **CA 0x17DF80 + core*0x238** (0x17D398+0xBE8; core0
0x17DF80, core1 0x17E1B8 — `0xC73A0` computes exactly `0x17D398+0xBE8+core*0x238`). Creation
spec (24 B):

```
+0x00 char* name      +0x04 entry fn     +0x08 arg
+0x0C stack base      +0x10 stack size   +0x14 priority byte
+0x15 core byte       (+0x16.. padding)
```

TCB fields (verified against creator, trampoline 0xC2B88, tick 0xC6C88, dispatcher 0xC2EFC):

| off | meaning | evidence |
| --- | --- | --- |
| +0x00/+0x04 | self-referential list links (ready/blocked queues) | 0xC7218 |
| **+0x08** | saved SP (context switch slot) | 0xC102C14 call sites |
| +0x0C | entry fn | 0xC7218, trampoline `bx r3` |
| +0x10 | entry arg | trampoline `ldr r0,[r5,#0x10]` |
| +0x14 | stack base (also: stack-page pointer semantics) | creator |
| +0x18 | stack size | creator |
| +0x1C | `1<<priority` (bitmap mask) | creator |
| +0x20 | 16-byte task name (spec `*name` copied by the safe-memcpy helper) | creator |
| **+0x30** | state byte: 1 ready / 2 running / 3 ready-again / 5 terminating | 0xC2B58/0xC2992 |
| **+0x31** | priority (0..15) | creator/tick/scheduler |
| +0x32 | affinity core byte | 0xC73A0 spec +0x15 |
| **+0x33** | flags: bit0 = on-core/running; bits1..4 = core id (`bfi`) | scheduler |
| +0x34/+0x38 | wait-object links | 0xC2C08/0xC2B88 |
| **+0x50** | embedded wait-lock | 0xC2E3C |
| +0x84 | wait deadline / event-set word | scheduler |
| **+0x88** | remaining time-slice ticks (starts 0xA) | tick 0xC6C88 |
| +0x94 | priority copy for ready ordering | 0xC245/0xC2A54 |
| +0x98..0xAC | blocked-list links | 0xC2442/0xC24DE |
| **+0xA8..0xAF** | accumulated IRQ time (64-bit) | dispatcher 0xC2EFC |
| **+0xB0..0xBF** | accumulated per-core busy time | dispatcher |
| **+0xC8 / +0xD0** | event-trace counter / 8-slot×2-core ring of last IRQ ids | dispatcher |
| +0xE0/+0xF0/+0xF4 | per-task deferred-event array (0x14 B entries, count at +0xF0) | 0xC2C08/0xC216E |

### 4.4 Thread creation and the idle tasks

* `0xC7218(tcb, spec)` — initialise TCB + build the initial 16-word save frame
  `{CPSR, r0..r12, lr, pc}` at `stack_base+size-0x40`, with PC = trampoline 0xC2B88|1, LR =
  0xC2E1C, r0 = TCB. **Note the frame order is CPSR first, r0..r12, lr, pc** — not the ARM
  exception layout.
* `0xC2B88` — the thread trampoline: clear run flag, mark core debug word, releases locks,
  `0xC2B7A` (idle/IRQ-enable), then `(*(fn))(arg)`; it never returns (a task returning hits the
  panic stub).
* `0xC745C(spec)` — **dynamic thread create**: pops a TCB from the global free list at
  **CA 0x17E3F0** (`0xC2394` lock at **0x17F7F0**), sets stack base from the pool node
  (`TCB+0x14`), creates and resumes it (literals at 0xC7460/0xC7466/0xC7484). Threads are
  preallocated TCB+4 KiB-stack pairs; there is no malloc.
* `0xC73A0` — **idle0/idle1 creation** (called by entry B): spec name `idle0`/`idle1`, fn
  0xC6A09, arg 0x17D398, stack base `(0x1BE - core)*0x1000` (core0 0x1BE000, core1 0x1BD000),
  size 0x1000, priority **0xF**, affinity = core id. TCB = 0x17DF80+core*0x238.

### 4.5 The idle thread 0xC6A08 and its work [V]

The idle task runs forever:
1. per-core **state word**: `[*(0x105FDC+core*8) + 0xC] = 0x76` — i.e. write state 0x76 to
   **CA 0x4010300C (core0) / 0x4010400C (core1)** (per-core IO debug/state block; host-readable
   through region 3).
2. drain the ring context at `[0x17D398+0x2A4]`: copy ≤0x400-byte chunks into a per-core staging
   area at 0x17D674+core*0x400, verify with `0x40C70` (checksum), and kick a message send.
3. every 0x3FF iterations: read **CA 0x40039224** (bits 9..14), and if the field is 3 or 5 raise
   event 0x5E via `0x40874`.
4. heartbeat: every ~0x026259FF timebase units (if `[0x17D398+0xB1C] != 0` and elapsed >
   threshold), allocate a message (`0x102822(10,6)`), fill it with the **`HEARTBEAT`** string
   (CA 0x106328), send it through the message router (`0x102760`), and bump
   `+0xB14/+0xB18/+0xB20` counters. This is the firmware's liveness publish to the host.
5. `WaitForInterrupt()` (WFI) and loop.

### 4.6 Blocking / wake primitives

* `0xC2E3C(timeout)` = **wait/sleep**: if current TCB and not in IRQ, inserts `TCB+0x38` into the
  deadline wheel via `0x41594` with the given timeout, sets state 2→3, calls `sched(0)`, and on
  wake distinguishes timeout vs signal ([V] decompiled; returns 0 / 2 / 0x00010002/0x00200001
  tokens).
* `0xC2A54(object)` = **wait on a message/wait object**: walks the object's 0x34/0x3C wait list,
  matches owner/deadline, wakes via `0xC2992`; `0xC2AF6`/`0xC2B40` are the matching abort/complete
  helpers.
* `0xC2992` = "make runnable": moves a TCB from blocked/ready state to the ready queue and
  requests a reschedule.
* Locks: `0xC2394` = IRQ-save + `0xC2354` (LDREX/STREX seqlock-style counter on the lock word);
  `0xC2730` = release; `0xC2382` = increment the stack-page nesting counter; `0xC2114/0xC2122` =
  insertion into (or priority-ordered insertion into) a doubly-linked list.

---

## 5. Timer subsystem

### 5.1 Hardware tick

Block **CA 0x40160600**: +0x00 reload, +0x04 compare, +0x08 control, +0x0C clear/latch [V].
Scheduler start writes `0x61A800 = 6,400,000` to reload+compare, control 7, and enables event
0x1D; the tick handler writes 1 to +0x0C. With the core clock this is the OS tick that drives
time slicing (quantum 10) — the exact time unit is **[U]** (no clock-tree measurement here).

### 5.2 Software deadline wheel (CA 0x117C00)

The global data base 0x117C00 is the firmware's **timer/wheel object** (references from
0x401D0/0x4044C/0x4082C/0x40ACC/0x41594/0x44xxx; prior `wifi-fw-wheel` names it "wheel
CA 0x117C00, head 0x117FD8" [V]). Primitives:

* `0x41594(node, timeout)` — insert a timeout node into the wheel (head 0x117FD8, lock 0x17DEA8,
  buckets 0x118028); used by the OS sleep path `0xC2E3C(TCB+0x38, t)`.
* `0x41478(node)` — cancel.
* `0x4C6DC` — the **common-timer callback**, boot-installed as `[obj+0xC8C]` from the boot
  literal 0x49130; its tail resolves the VAP, pushes `state[0xd]++`, and re-arms the per-band
  protocol timer through `0x4B120 → 0x41594` with hardware channel programming `0x405C8`
  (channel table CA 0x10E6BC, countdown cap CA 0x1A36E) — full decode in `wifi-fw-wheel` §0 [V].
  The timer object for this layer is at **CA 0x173800** (`0x4C6DC` literal) [V].
* `0x4B148` — the expiry action installed as `[state+0x18]`; bumps `state[8]`, posts event 0x1F,
  re-arms while `state[7] > state[8]` (per-band beacon/report timer, prior lane [V]).

---

## 6. Host messaging: HCC, H2D dispatch, netbuf/message router

### 6.1 The HCC instance and the out[] mailbox [V]

* HCC instance **CA 0x10C190** (image data; `0x40294: ldr r0,=0x10C190; b.w 0xC18AC`).
* `0x402A0`: `ldr r0,=0x10C0F4; b.w 0xC6108` — D2H flush entry with a second object
  **(CA 0x10C0F4)**.
* The out[] words the instance points at are the known mailbox registers: **out[0] = 0x40039010
  H2D pending bitmap**, **out[1] = 0x40039014 D2H bitmap**, **out[2] = 0x400392D4 H2D doorbell**,
  **out[5] = 0x400392F0 host ack (never host-written)**, D2H doorbell 0x40101434. The instance
  also has a **10-entry {fn,arg} handler table at instance+0x20**; the static template word is
  0x118D68, i.e. ITCM-blade offset 0x11A4, so after the blade is copied to 0x400000 the runtime
  table lives at **CA 0x4011A4** **[I]** (the template word is [V]).
* `0x402B4`: deferred callback helper — object+0x04 ctx, sets bit in `[ctx+0x420/+0x424]`, then
  calls `[object+0x40]` if the corresponding bit is set.

### 6.2 H2D dispatcher CA 0xC18AC [V, disassembled]

```
r6=instance ; if (!instance) return
[instance+0x0C] ← 1                         ; ack to host (out[5] 0x400392F0)
pending = [instance+0x04] ; [instance+0x04] ← 0    ; read+clear out[0] map
[instance+0x10] ← 8                         ; H2D-done doorbell (out[2] 0x400392D4)
if (!pending) return
loop: bit = 31-clz(pending & -pending) ; if (bit > 9) return
      fn = table[bit].fn ; arg = table[bit].arg ; if (fn) fn(arg)
      pending &= ~(1<<bit) ; loop
```

i.e. a **10-channel bitmap event pump**: each host "H2D message pending" bit selects a handler
that pulls the actual frame from the HCC rings. Handler table construction was not found as a
static write in this lane: the instance template lives in the ITCM blade area and is completed at
runtime **[U]**; the template word 0x118D68 itself was verified [V].

### 6.3 The message layer (PKTRAM netbufs + router) [V]

* **Netbuf pool base CA 0x010582B8** (PKTRAM; `0x409FA`, `0x408BE`, `0xBF008` literals). Pool
  element = **16-byte record**, located by `base + index*0x10`; fields read by the code: `+1` =
  state/flags (high nibble used by send), `+4` = u16 length, `+5` = flags (class nibble),
  `+6` low nibble = pool type, `+6` high nibble + `+7` = 12-bit index. The handle is translated by
  `0x409EA`/`0x408F8` to that slot's **fixed PKTRAM data buffer**; the exact 16-byte-record vs
  databuf split is **[U]**, but the frame data itself is written at databuf+0xC by `0x40C70`
  (alloc → `memcpy(buf+0xC, …)` → send), so the packet/command content starts at +0xC of the
  data area.
* `0x409EA(hdr)` = **validate + get payload**: checks `hdr == 0x10582B8 + index*0x10`, then
  `0x408F8` maps (type,index) to the *static* PKTRAM buffer address (hard-coded table:
  type6/7/8 × index → CA 0x01000008, 0x01001108, 0x010030B0, 0x0102ABA8, 0x0103B048,
  0x01042DE8, 0x01048C48, 0x010582B8, … each with a per-slot length) [V]. So the "allocator" is a
  **static partitioned buffer map**, not a heap: each netbuf index has a fixed PKTRAM home and a
  fixed length.
* `0x102822(len, type)` = allocate netbuf of `len+0xC` (`0xBEE68`), stamp length/flags.
* `0x102760(handle)` = **send/dispatch**: the queue class byte (written to databuf+9 from
  databuf+1>>4) selects a channel via `0x102744(class*0x18 + 0x448 + base)`, where the routing
  base word is **CA 0x171B6C** (`0x1027A6` literal) — i.e. the HCC message routing registry the
  boot task populates (prior `wifi-rom-flow` §6), 0x18-byte class records; the frame is appended
  and a waiter is woken through `0xC2A54(chan+4)`.
* `0xBEFF8(hdr)` = free back to the pool (returns to the class list at `pool+0x4C`, updates
  counters `+0x40/+0x42/+0x4A/+0x38`).
* `0x40C70` = "send raw buffer" convenience (alloc+memcpy+send), used by the idle-loop ring drain;
  `0x40ACC` = the D2H producer that allocates messages, fills them from `[0x117C00+0x3C4]` and
  tracks byte counters `+0x20/+0x24`.

### 6.4 Thread/HCC objects in the table area

The static table region holds initialised **thread/module objects**, e.g. at CA 0x497B0 the
`pcie_thread` context: `{name ptr "pcie_thread" (0x1043DE), fn 0x000C63C1, out[0] 0x40101434,
out[1] 0x40039014, out[2] 0x40039010, lock-name ptrs}`, and at CA 0x103FB8 the
`HCC TX Thread` record `{name 0x10CFC8, 7, 0x10CF74, 0x1040A8, ..., 3}` with sibling records for
`HCC RX Thread` / `HCC OAM Thread` (names at CA 0x10CFC8/0x10CFF8/0x10D028) [V]. The same area
holds the lock-debug-name structs (`&g_hcc_timer_lock`, `&pst_netbuf_pool->st_spinlock`,
`&pst_mem_subpool->st_spinlock`, …) and the D2H/counter objects — i.e. **the firmware's device
object database is static image data at CA 0x10FC00–0x117Bxx**, not constructed at boot [V].

---

## 7. Memory map and the allocator

### 7.1 Consolidated map

```
CPU address space (firmware view)
0x00000000  mask ROM (vectors/handlers; handler bodies referenced by the ITCM vectors live at
            0xA324..0x12EEC — the ROM is larger than the 16 KiB dump we have)          [V]/[I]
0x00040000  IMAGE load base (header/code/data/tables; ends 0x122C98)                   [V]
0x00400000  ITCM 64 KiB: vector table + fast-path/IRQ code (copied at boot)            [V]
0x00410000  DTCM 32 KiB: interrupt/registration descriptor table (copied at boot)      [V]
0x01000000  PKTRAM bank 0 (+0x01100000 bank 1): netbuf pool 0x10582B8; static per-type
            buffers 0x1000008/0x1001108/0x10030B0/0x102ABA8/0x103B048/0x1042DE8/
            0x1048C48; ring staging 0x1060440+; crash dump 0x10DB800–0x10DFFFF           [V]
0x02000000  ACP SRAM (host region)                                                     [V*]
0x40000000  IO: 0x40039000 mailbox block, 0x4003A000 ETE block, 0x40034000/0x40035000
            interrupt pump/descriptor blocks, 0x40103000/0x40104000 per-core debug/state,
            0x40105000 SoC clock/reset, 0x40160000 event controller, 0x40180000 second
            controller, 0x401012xx/0x401014xx misc, 0x40160600 timer block, MAC regs at
            0x400060xx                                                               [V]
WRAM map (region 0):
0x40000..image end      image (loaded as one blob)                                    [V]
0x103xxx..0x117Bxx      static tables (MPU table, netbuf descs, band maps, …)         [V]
0x117C00..0x1ADDE0      firmware globals/BSS (cleared at boot; system object 0x17D398,
                        OS control 0x173060, HCC/thread objects, locks, rings)        [V]
0x1B2800 (0x60)         host platform custom-info block                              [V]/[I]
0x1B2860 (0x9A8)        host Wi-Fi custom blob                                       [V, ini]
0x1BD000 / 0x1BE000     per-core 4 KiB thread stacks (core1/core0 tops)               [V]
0x1BF000                handshake page (ROM/firmware loader boundary)                  [V]/[V*]
```

### 7.2 Global-data object anchors [V, literal evidence]

| CA | object | evidence |
| --- | --- | --- |
| 0x117C00 | global data base / timer-wheel object (panic latch at +0x378, D2H producer state +0x3C0..) | literals from 0x401D0/0x4044C/0x40874/0x40ACC |
| 0x117C28 | netbuf pool descriptor base; per-type block = `0x117C28-0x360 + type*0x90` = **0x1178C8 + 0x90*type** | 0x40858 literal |
| 0x117FD8 | wheel head list | 0x41594/0x41478 |
| 0x17D398 | **system object** — +0x94 reset slot, +0x98 event table 0x17D430, +0x2A4 ring ctx, +0x378 panic, +0xB14.. heartbeat, +0xBE0 fault stage bits, +0xBE8 idle TCB base, +0x2DE lock | many |
| 0x173060 | **per-core OS/control block array** (stride 0xCC) | 0xC24DE/0xC6C88/0xC2B88 |
| 0x17E3F0 | dynamic-thread TCB free-list head (lock 0x17F7F0) | 0xC745C |
| 0x173800 | protocol/common-timer object | 0x4C6DC |
| 0x171B6C | HCC message routing registry (boot task populates) | 0x102760; prior `wifi-rom-flow` §6 |
| 0x17DF10 | event/lock object (+0x2DE lock) | 0xC6DB8 |
| 0x17D430 | 64-entry event handler table | 0xC2EFC, entry A |
| 0x17DF78 | fault-stage bit word (+0xBE0 of 0x17D398) | 0xC6E14 |
| 0x17DF80 | static idle TCBs (2×0x238; core0 0x17DF80, core1 0x17E1B8) | 0xC73A0 |

### 7.3 The allocator

There is **no general heap**. Allocation is two static schemes:

1. **Netbuf/packet buffers** — 16-byte netbuf headers in the PKTRAM pool at 0x010582B8,
   mapped to static PKTRAM buffers by the per-type/index table in `0x408F8` (§6.3). Free-list
   management is the class list at `pool+0x4C`, counters at `+0x38/+0x40/+0x42/+0x4A`; the
   accessor validates the header address before every use (defensive, panics with log ids
   0x900/0x909/0x93A/0x93E on corruption).
2. **TCB/stack allocation** — preallocated `{TCB 0x238 + 4 KiB stack}` pairs on a global free
   list (0x17E3F0, lock 0x17F7F0), popped by `0xC745C`.

Memory for *transient* protocol data is the same netbuf scheme; the "mem subpool" / "netbuf
pool" lock names in the image database confirm two named pool groups at the OS level
(`&pst_mem_subpool->st_spinlock` CA 0x104258, `&pst_netbuf_pool->st_spinlock` CA 0x104276,
referenced from the static object database at CA 0x47950) [V]. Exact subpool block sizes are
**[U]** (not needed for the architecture).

---

## 8. Fault / exception handling

### 8.1 The five stubs and the common routine

Header vectors point at five ARM stubs **CA 0x103090/0x1030BC/0x1030E8/0x103114/0x103140**
(data abort / prefetch / SVC / undefined / reset) [V]. The first four build a 17-word saved frame
and jump through the ARM↔Thumb veneers **CA 0x103B40–0x103B70** into per-vector thunks that set
`r1` = {1=data abort, 2=prefetch, 3=SVC, 4=undefined} and branch to the common routine
**CA 0xC6E14** (prior `wifi-rom-flow` §2 + re-verified literals here) [V].

### 8.2 The common fault routine CA 0xC6E14 [V, disassembled]

```
lock 0x17DF44 (system+0xBAC)
raise event  *(u32*)(0x105FDC + core*8 + 4)   ; = 0x22 (core0) / 0x23 (core1) — notify the peer
[0x40101250] &= ~0x20
[0x17D398+0xBE0] |= 1
per-core wake word: [0x40161F00] = (core==1? 0x10002 : 0x20002)
[0x4003022C] = 0 ; [0x4000010C] = 0 ; [0x40000108] = 0     ; quiesce the boot gates
[0x40008] |= 1<<r1                                        ; exception-seen mask (halfword)
<copy 17 words from the saved frame (r4) to CA 0x4000C..0x4004F>   ; the "bulletin board"
flush caches 0x40000-0x1C0000 and 0x1000000-0x1060000 (0x102EE4)
for each of 3 crash records at CA 0x10F294 {src,len,0}:
     copy src→running destination (starts CA 0x010DB800, ends 0x010DFFFF)
[0x17D398+0xBE0] |= 2 ; clear CA 0x40000558 bit0
pulse ETE/mbox helpers (0x407C0/0x4078E on 0x40039000/0x40039800)
[0x40039014] = 4                     ; out[1] D2H announce: exception dump available
[0x40101434] = 1                     ; D2H doorbell
[0x17D398+0xBE0] |= 8
spin until [0x4000010C] == 0xcece    ; WAIT FOR THE HOST TO ACKNOWLEDGE (release gate)
unlock ; tail-call 0xFDF72           ; (never normally reached without the magic)
```

The three crash records are exactly [V, table read in place]:

| record | src CA | len | runtime destination |
| --- | --- | --- | --- |
| 0 | 0x001BD000 (top WRAM stack/loader page) | 0x2000 | 0x010DB800 |
| 1 | 0x4003A000 (ETE register snapshot window) | 0xC28 | 0x010DC800 |
| 2 | 0x40039000 (mailbox/HCC block) | 0xD5C | 0x010DD428 |

The dump window 0x010DB800–0x010DFFFF is **host-readable** through PKTRAM region 2 (BAR0
`0x1D8000+(CA-0x1000000)` → 0x2B3800), which is why the bench could read `DEVICE EXCP_INFO`
state. The final `0xcece` spin is the mechanism behind the observed "stuck exception /
needs physical power-cycle" class: **the firmware does not reset itself after a fault; it
parks in the handler waiting for the host driver to write the release magic.**

### 8.3 Panic/BUG stubs

The image's panic idiom is `movs r3,#0 ; str r3,[r3] ; udf #0xff` — a deliberate null-store then
UDF, 38 distinct `software_udf` sites in the decompiler dump [V]. `0x40874(log_id)` is the
BUG()-with-latch helper (sets `[0x117C00+0x378]=1` then panics); `0x42C28` is the log/assert
formatter used with per-site ids (e.g. 0x8b2d is the generic "NOT_SUPPORTED" return token).
The boot task disarms the reset slot 0x17D42C to a BUG stub **CA 0x19D1** (0xC19D0 area) so a
second reset dispatch panics instead of re-running first-boot [V, prior `wifi-rom-flow` §5].
`0xC2E14` = "task returned / no idle TCB" panic; `0xC704C`'s no-task path null-stores too.

---

## 9. Entry-point catalogue (all CA, all [V])

| CA | state | role |
| --- | --- | --- |
| 0x40000 | header | loader descriptor + crash board + 5 vectors |
| 0x40064 | ARM | IRQ/exception trampoline → 0xC2EFC → deferred 0xC26B8 |
| 0x401A4..0x42xxx | Thumb | HAL/runtime library: udelay 0x40244, hcc wrappers 0x40294/0x402A0, netbuf 0x4082C/0x408B0/0x408F8/0x409EA, BUG 0x40874, MAC/ring 0x41844, timer-wheel 0x41594/0x41478, log/assert 0x41FF2/0x41DF4 |
| 0x46970 | Thumb | **entry A** system/HW init + boot memory initialiser (0x46D38) |
| 0x47628 | Thumb | one-shot boot task (ROM-armed in 0x17D42C) |
| 0x497B0 | data | `pcie_thread`/transport static object |
| 0xC2EFC | Thumb | **C event dispatcher** (IRQ) |
| 0xC24DE | Thumb | **scheduler/context switch** |
| 0xC26B8 | Thumb | **deferred dispatch** (IRQ-exit bottom half) |
| 0xC704C | Thumb | **scheduler start / per-core main loop** |
| 0xC7218 | Thumb | TCB initialiser |
| 0xC73A0 | Thumb | idle-thread creation |
| 0xC742C | Thumb | **entry B** per-core OS bootstrap |
| 0xC745C | Thumb | dynamic thread creation from pool |
| 0xC6A08 | Thumb | **idle thread body** (state word, ring drain, heartbeat, WFI) |
| 0xC6C88 | Thumb | **event 0x1D tick handler** (time slice) |
| 0xC6DB8 / 0xC6FF4 | Thumb | event raise / enable |
| 0xC6E14 | ARM | **common exception handler** (crash board + host handshake) |
| 0xC18AC | Thumb | **H2D mailbox dispatcher** |
| 0xC6108 / 0xC6170 | Thumb | D2H flush / D2H notify |
| 0x102822 / 0x102760 / 0xBEFF8 | Thumb | message alloc / send / free |
| 0x102C04 / 0x102C14 | ARM | context restore / save (switch) |
| 0x103B40..0x103B70 | ARM | exception/OS veneers |
| 0x106134 | data | MPU/region table (21 entries) |
| 0x117BC4 | data | ITCM blade (8 ARM vectors + fast-path code) |
| 0x12252C | data | DTCM blade (interrupt/registration table) |
| 0x105FDC | data | per-core {IO debug block, fault-notify event id} |
| 0x10F294 | data | crash-dump descriptor table |
| 0x10C190 | data | HCC instance |
| 0x173060 | data | per-core OS control blocks |
| 0x17D398 | data | system object |

---

## 10. Per-band / per-VAP structures (what is pinned here)

The runtime per-band/per-VAP layer is the protocol layer *on top* of this OS; this lane pins its
anchors and defers the field-level decode to the specialised lanes that already own it:

* **Band maps**: band-0 14-row map CA 0x117B48, band-1 29-row map CA 0x117AD4 (prior
  `wifi-fw-desc-pool` [V]) — right below the global data base, i.e. the band channel map is a
  static table refreshed from the runtime descriptor pool CA 0x1ADC98.
* **Band state objects**: the timer-wheel "state" object used by the beacon/report chain
  (`state[1]`, `state[7]`, `state[8]`, `state[0xb]`, `state[0xd]`, `state[0x34]`, `state[0x60]`,
  node at `state+0x10`, expiry fn at `state+0x18`) — owned by `wifi-fw-wheel` (CA 0x4C6DC/0x4B148
  [V]); its timer object is CA 0x173800 (this lane [V]).
* **Per-band callbacks**: VAP-start worker CA 0x971D8 calls `G+0x370`/`G+0x374`
  (**CA 0x174B34/0x174B38**) band-start hooks (prior `wifi-fw-desc-pool` [V]); the resolved VAP
  context is returned by CA 0x4AE7C (VAP resolver, referenced from the common-timer tail).
* **Per-core/per-VAP records**: the record base is `[r4+0x190] + 0x1C*core`, with the descriptor
  base at record+0x2CC and arrays at +0x2B8/+0x3CC (prior `wifi-rom-flow` §8 [V]); the abort
  RCA lane ties the data-abort crash to this record's +0x2CC being zero [V]/[I].
* **Band-1 specifics** (silent-beacon campaign): two globals at CA 0x174B34/0x174B38 and the
  descriptor-pool valid bit CA 0x1ADC98+0x08 (bit 0x00800000) are the two silent gates already
  decoded by `wifi-fw-desc-pool` [V]; this lane adds nothing at field level and does not re-open it.

---

## 11. Method, reproduction, limits

Tools: [`tools/fwrt.py`](tools/fwrt.py) (this lane). It reads the pinned blob and the prior
Ghidra dump in place, and never copies vendor bytes. Commands used for every numbered claim:

```bash
# 0. decompiler dump (if absent; 36 s, prior lanes' standard command)
ghidra-headless /tmp/ghfw proj \
  -import /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin \
  -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000 \
  -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java /tmp/ghfw/dump.c -deleteProject

# 1. this lane's tool (capstone decode + decompile index + literal/branch/word xrefs)
python3 tools/fwrt.py selftest
python3 tools/fwrt.py show 0xc6e14          # decompiled body of the containing function
python3 tools/fwrt.py dis 0x40064 0x400c4 --arm
python3 tools/fwrt.py dis 0xc704c 0xc7100
python3 tools/fwrt.py lit 0xc6e14           # literal pool values of the containing function
python3 tools/fwrt.py refs 0x10582b8        # all word references + loader sites
python3 tools/fwrt.py movimm 0x400000 0x410000
```

Evidence files in [`evidence/`](evidence/): `entry-points.txt` (header/entry disassembly),
`boot-memory.txt` (entry-A copy/memset sites), `scheduler.txt` (main loop + switch + primitives),
`irq-dispatcher.txt` (trampoline + dispatcher + tick), `fault.txt` (stubs/common handler/crash
records), `memory-map.txt` (MPU table + segment descriptors + PKTRAM pool), `messaging.txt`
(HCC dispatcher/instance/message router). Regenerate with
`python3 tools/fwrt.py evidence evidence/`.

Limits and open items:
* **[U]** exact ROM behaviour (vector installation, entry A/B dispatch order, reset-slot arming,
  whether the ROM or host writes the 0x1B2800 custom-info block's TCM descriptors).
* **[U]** CP15 c6 field naming (custom MPU vs ARMv7-R MPU); the table content and the writes are
  verified, the architectural name is inference.
* **[U]** literal cycle clock of the 0x1D tick and the wheel (no clock-tree measurement here).
* **[U]** 10 H2D handler pointers (runtime-constructed; static template at 0x118D68 inside the
  ITCM blade).
* **[U]** full per-band/per-VAP field decode — owned by the specialised lanes (§10).
* The decompiler dump merges several data/entry islands into pseudo-functions (e.g. the
  0x103A40 data blob); every claim above was checked against a direct capstone disassembly at
  the cited CA, not only the decompiler text.

Provenance: all inputs are local artifacts read in place; no vendor bytes are committed. The
pinned firmware identity (sha256 `7fc87e20…311b`) is unchanged.
