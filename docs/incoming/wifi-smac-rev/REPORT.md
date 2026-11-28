# REPORT — the SMAC core's own firmware: the 2.4 unicast admission and the 5 GHz beacon emission

**Lane:** `wifi-smac-rev`, 2026-11-28 (repo-ledger clock; the newest dated `mem-entries.md`
entry wins). **HOST-ONLY**: static decode of the pinned local firmware. No router contact, no
writes to a device, no image built, no UART, no git. No vendor bytes are reproduced in this
lane: every value below is derived annotation (addresses, offsets, mnemonics, structure).

Grades: **[V]** re-derived here from the pinned image by the committed tool
([`tools/smacrev.py`](tools/smacrev.py), `selftest` **31/31 PASS**); **[V\*]** a committed
lane / bench datum (quoted, not re-assumed); **[I]** inference; **[U]** needs a device read.

Firmware address conventions (all three views used in this lane):

| view | rule |
| --- | --- |
| SMAC **ITCM local** | image linked at `0x00000`; `ITCM+0xNNNN` = local offset |
| SMAC **DTCM local** | data at `0x10000`; `DTCM+0xNNNN` = local offset (so the CPU0-facing per-link table `0x16480` is DTCM-local `0x16480`) |
| system **CA** | file offset + `0x40000`; the ITCM half is CA `0x117BC4..`, the DTCM half CA `0x12252C..`; the SMAC's ITCM looks like CA `0x400000` (local 0), its DTCM like CA `0x410000` (local `0x10000`) |
| host **phys** (BAR0) | DTCM: `0x401C0000 + local`; device IO: device address + `0x3B8000` (iATU viewport 1/4; supersedes the `+0x406B8000` formula for this object, `../wifi-5g-tbtt/TABLES.md` T8) |

Inputs (read in place): `FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`) — the SMAC ITCM
half = file `0x0D7BC4..0x0E252B` (43,368 B), the DTCM half = file `0x0E252C..0x0E2C97`
(1,900 B); the vendored INI boundary block; and the committed prior lanes
(`../wifi-smac-hunt/`, `../wifi-5g-tbtt/`, `../wifi-macrx-admit/`, `../wifi-macadmit-final/`,
`../wifi-5g-emission/`, `../wifi-beacon-chain/`, `../wifi-5g-smac-keys/`).

---

## 0. THE ANSWER

### 0.1 The 2.4 GHz unicast admission — **there is no admission comparator in the SMAC**

The decisive negative: the SMAC image contains **no code that compares a received frame's
address against anything**, and no code that touches the MAC's own-address table at all
[V]:

* **0** `rev`/`rev16`/byte-swap instructions in the whole image (the chain-pair words are
  stored byte-swapped — any software comparator reusing them would have to swap back) [V];
* **0** constants in the band0 chain/address-filter device block `0x40042000..0x400427FF`
  (the block the CPU0 chain encoders write: pair A at `+0xEC/+0xF0`, pair B at
  `+0xF4/+0xF8`, mode words at `+0x50/+0x54`) [V];
* the only fields of the per-link table the SMAC ever reads are the **TX/beacon hand-off**
  slots `+0x40`, `+0x44`, `+0x48`, `+0x110`, `+0x115`, `+0x116` (plus it writes the busy byte
  `+0x114`); it never reads an address word and never reads the per-user pointer array for
  an address match [V];
* the RX-complete ISRs (`smac_rx_complete_2g_isr` = ITCM+`0x2A98`, `smac_rx_complete_5g_isr`
  = ITCM+`0x2980`) read only the MAC's RX **status** word, the per-user slot ring in DTCM,
  and a per-user callback; they never look at the frame header [V].

**The accept/ACK decision is therefore the MAC hardware's own address filter**, whose only
inputs are the CPU0-written words above. The "SMAC hard-MAC comparator" hypothesis that the
`wifi-macadmit-final` lane left open is **closed: the comparator is not in the SMAC
firmware**. The last unread admission state remains the CPU0-side mode/status word pair
`+0x50/+0x54` and the hardware's read of the two chain pairs (both host-readable).

What *does* exist on the SMAC side is the **response/ACK builder** that runs after the
hardware admitted a frame — and it contains the second decisive state [V]:

> **`smac_rx_complete_2g_isr` → per-user callback table DTCM `0x13674` (slot 0) →
> `FUN_00004DA0`** (ITCM+`0x4DA0`). For a received frame whose MAC-status frame-type code is
> **8** (`(status >> 1) & 0x3f`, FUN_4DA0 at `0x4DB4..0x4DCE`) it builds the response TX
> descriptor from **per-link entry `+0x40`** … **but only if, at that moment,
> `u8[per-link+0x115] == 0`.** If `+0x115 == 1` it spins **5000** polls and returns without
> transmitting (`0x4E6A..0x4E7C` → bare `pop` at `0x4FAE`). When it does proceed it sets
> `u8[per-link+0x114] = 1` (SMAC-busy) and takes `u32[per-link+0x40]` (TX-descriptor device
> address) — a NULL `+0x40` also aborts (`0x4E86..0x4E8C`).

The boot value of that byte is **1** (CPU0 writes `u16 0x0100` at entry `+0x114`), and the
only writers found in either image **set it to 1** (CPU0 CA `0x5308A`, CA `0xD478A`);
neither image contains a writer of 0 [V at boot writer + CPU0 sites; the "no writer of 0"
is a census of both images]. So an AP boot leaves the SMAC's response/ACK path **blocked
behind `+0x115`** until CPU0 clears it — and CPU0 never does. **This is the SMAC-side reason
a unicast AUTH gets no ACK even if the hardware filter admits it: `+0x115 == 1` plus a NULL
or stale `+0x40`.** (Grade [V] for the code paths and values; [I] for the end-to-end claim,
which the probe pack in §6 settles.)

### 0.2 The 5 GHz beacon emission — the staged descriptor is consumed by **three frame builders**, the interval by **one class builder**, and the pre-TX branch that would use them is **unreachable in this image**

* **`entry+0x48` (beacon descriptor device pointer)** is fetched and converted by
  `FUN_000043EC` (ITCM+`0x43EC`, "read the staged MAC descriptor from device memory into the
  SMAC's 92-byte TX descriptor") in three places: `FUN_00006148` (gate `ctx[0x29]==1`),
  `FUN_000057C4`, and the pre-TX beacon branch of `FUN_00004FB4` (gate
  `u8[bandctx+0xEE]==1`) [V].
* **`entry+0x116` (the interval stamp)** is consumed **only** by `FUN_00002234` (ITCM+`0x2234`,
  the class-0 frame builder): when the frame context flag `ctx[0x2D]==1` it writes
  `(u16)(entry+0x116 << 10)` into the low half of the per-band MAC register
  `+0x8C4` — device **`0x4004C8C4`** (band 0) / **`0x4006C8C4`** (band 1) [V].
  With the bench's `+0x116 == 0` (`../wifi-5g-emission/` decoded `0x401D66AC = 0x00000100`)
  that register is loaded with **0** [V].
* **the TBTT ISRs** — `smac_tbtt_5g_isr` = ITCM+`0x3D70` (slot 0x31), `smac_tbtt_2g_isr` =
  ITCM+`0x3D88` (slot 0x25), both event source 0xA — call `FUN_00003BB0`, which walks the
  per-user TBTT entries (`bandctx+0x25A/+0x25C`), dereferences the per-link entry's
  per-user device pointers (`entry[user]` via the `[ctx+0x980]` array) and queues per-user
  TBTT work into the MAC's per-user descriptor at `*([0x13AA0+band*4+0xD0])+0x224` [V].
  They do **not** themselves fetch `+0x48`/`+0x116` — they are bookkeeping; the fetch is in
  the TX-frame builders.
* **the pre-TX beacon branch cannot run**: `FUN_00004FB4` takes it only when
  `u8[0x118B0 + 0x35C*band + 0xEE] == 1`, and the image's five byte-writers of that field
  write **0, 0, 0, 2, 5** only — no writer of 1 exists [V]. The `+0xEE==1` beacon/descriptor
  branch (ITCM+`0x5346`) is therefore dead code in the shipped image (until a host writes 1
  into SMAC DTCM — the fire lever in §6).

**Why it does not transmit, stated exactly:** the hardware/firmware needs a **beacon-class
frame context** (`ctx[0x29]==1` selects the `+0x48` builder; `ctx[0x2D]==1` selects the
`+0x116` TBTT/timing write) and that frame context is produced by the CPU0 side's
"beacon submit" (the F5E74 → mailbox command the emission lane traced). At the bench the
CPU0 beacon submit builds the staging (`entry+0x48 != 0`) and stamps `+0x116` on the *beacon
build* path, but the SMAC's TX-event beacon branch is gated on a state no writer sets; and
even if a beacon frame context arrives, a zero `+0x116` loads the per-band timing word
`+0x8C4` with zero. **The two SMAC-side gates to fix are: `+0x116 != 0` (interval) and the
`+0xEE`/`+0x29` frame-selection state.**

### 0.3 The fixes (short form; full recipes §6)

| # | question | fix | where (host phys) |
| ---: | --- | --- | --- |
| F1 | 2.4 ACK | make the SMAC's response path able to run: **`u8[entry+0x115] = 0`** for the 2.4 link, and ensure **`u32[entry+0x40] != 0`** (a staged TX descriptor device address) | `0x401D6595` = 0, `0x401D64C0` = descriptor dev-addr (band0) |
| F2 | 5G beacon | make the SMAC's interval word non-zero: **`u8[entry+0x116] = 0x64`** (100 TU), and (to open the pre-TX beacon branch) **`u8[bandctx+0xEE] = 1`** | `0x401D66AE` = 0x64, `0x401D1CFA` = 1 (band1) |
| F0 | both | keep the CPU0 staging contract: `+0x48 != 0` (beacon desc) and `+0x115`/`+0x114` mutually consistent (see §5) | `0x401D65E0`, `0x401D66AC..AE` |

---

## 1. Method and reproduction

The image was decoded with the recipe the `wifi-smac-hunt` lane proved: **raw base-0 import**
into Ghidra 12.2, `ARM:LE:32:v7`, `BinaryLoader -loader-baseAddr 0x0`, TMode context set to
*Thumb* on `0x3C..0xA323` and *ARM* on `0xA324..0xA967`, then `analyzeAll`. Result: **102
functions** covering `0x3C..0xA2E0` (Thumb) and `0xA324..0xA938` (ARM) with 30,488 B of code
in function bodies (the remainder is literal pools and the vector/interworking tables). The
image is small enough that every claim below is also checkable with a **linear capstone
sweep** (14,128 instructions, zero invalid decodes) — the committed tool uses that sweep so
it runs without Ghidra:

```bash
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-smac-rev/tools/smacrev.py
$PY $T selftest   # 31/31 PASS, exit 0
$PY $T map        # image map + DTCM object map + device/DTCM constant census
$PY $T isrs       # the 49 event slots + the 45-name table + name->handler bindings
$PY $T rx         # the RX/ACK path and its gates (Q1)
$PY $T beacon     # the +0x48 / +0x116 / TBTT paths and the +0xEE gate (Q2)
$PY $T census     # all device/ITCM/DTCM constants with their sites
```

The decompiled C and the Ghidra project live in the **local scratch** `/home/shibbityshwab/smacrev/`
(`smac_dump.c`, `smac_index.txt`) — not committed, not required (the tool re-derives every
asserted fact from the pinned blob in place).

Function map (recovered, `evidence/` has the instruction-level sites): the Thumb body is one
interrupt-driven, RTOS-less event loop; the ARM part is the exception entry and veneer block.
The functions this report names:

| ITCM | role | evidence |
| ---: | --- | --- |
| `0x003C` | Thumb "device event" dispatcher (first Thumb function; reached by the two `*A0` event ISRs) | `0x67C/0x690 → b 0x3C` |
| `0x0090` | event-handler **registrar** `(slot ≤ 0x5F, event ≤ 0x0F, handler)` → DTCM `0x107B8[slot]`, programs the `0x40181400`/`0x40181800` vector-select words | `0x9A..0x122` |
| `0x012C/0x0184` | event mask enable / disable (`0x40181180`, `0x40181280`, `0x40181100`) | |
| `0x01D4` | per-slot queue insert | |
| `0x02538` | **H2D message dispatcher**: `{id ≤ 0x31, len ≤ 0x1E, body}` → handler table DTCM `0x12238[id]` | §2.5 |
| `0x02A98/0x02980` | `smac_rx_complete_2g/5g_isr` | §3.3 |
| `0x02BAC/0x02C88` | `smac_tx_complete_5g/2g_isr` | |
| `0x03BB0` | TBTT implementation (per-user TBTT walk + queue insert) | §4.3 |
| `0x03D70/0x03D88` | `smac_tbtt_5g/2g_isr` | §4.3 |
| `0x04DA0` | **RX response/ACK builder** (per-user RX callback, slot 0 of DTCM `0x13674`) | §3.3 |
| `0x04FB4` | per-band TX-event handler (`smac_pre_tx_*_isr`): normal queues, and the `+0xEE==1` beacon branch at `0x5346` | §4.1 |
| `0x043EC` | **descriptor fetcher**: reads the staged MAC descriptor at a device address and converts it to the SMAC's 92-B TX descriptor | `0x43EC..0x450E` |
| `0x06148` | beacon/management descriptor builder; gate `ctx[0x29]==1`; reads `entry+0x48` | §4.1 |
| `0x02234` | class-0 frame builder; the **only** `+0x116` consumer; writes MAC `+0x8C4` | §4.2 |
| `0x06D8` | mailbox/H2D ring ISR (event slot 0x39): `0x40036810` pending word, channels `0x40036000+k*0x40`, payload window `0x40036024`, callbacks DTCM `ctx+0x7C0/0x7C4` = `0xBAC`/`0x2538` | §2.5 |
| `0x08EA8` | boot init + **main loop** (one never-returning function): CP15/MPU, event controller `0x4018xxxx`, DTCM object build, then the WFI loop `0xA04E..0xA2E0` (watchdog kick `0x40030114`, time read `0x948`) | §2.2 |
| `0xA3EC` | reset (ARM): stacks `0x17800/0x17C00/0x18000`, CP15 c1/c9, `b 0x8EA8` through the veneer `0xA960` | §2.2 |
| `0xA4B0` | IRQ entry (ARM): calls the Thumb IRQ dispatcher `0x8E48` | §2.3 |
| `0x8E48` | IRQ dispatcher: `vec = [0x4018010C] & 0x3FF`; if `vec ≤ 0x5F` call `DTCM 0x107B8[vec]`; EOI `[0x40180110]` | §2.3 |

---

## 2. The SMAC's architecture

### 2.1 Memory map of the core (local view)

| local | what | evidence |
| --- | --- | --- |
| `0x00000..0x0A967` | ITCM code (the 43,368-B image) | vector table + linked addresses |
| `0x10000..0x1076C` | DTCM initialised data (the 1,900-B half) | loaded by CPU0 to CA `0x410000` |
| `0x10070` | init-stage flag word (image clears it, later ORs stage bits `0x38`) | `0x8ECA`, `0x9224/0x922A` |
| `0x10074..0x100FF` | initial index/event tables | DTCM half |
| `0x10140..0x1067C` | the 45 `smac_*` log names (32 ISR + 13 `msg_proc`) | §2.4 |
| `0x10680..0x1076C` | CP15 c6 table, retry series | init loop `0x8EF8..0x8F3A` |
| `0x107B8..0x10A38` | **event-handler table**: 0x60 slots × 4 B + count at `0x10938` | `0x9A..0x122`, `0x107B8` census |
| `0x118B0..0x11F68` | **SMAC context**: band0 at `0x118B0`, band1 at `0x11C0C` (stride `0x35C`) | init writes + `0x35C` `mla`s |
| ↳ `+0xEC..+0x358` | per-band **frame/response context** (0x270 B) — the argument of `FUN_4DA0` | `r0 = 0x1199C/0x11CF8` from the RX ISRs |
| ↳ `+0xED` | per-band TX-state/index byte (RX ISR callback index) | `0x2A0E`, `0x3240` |
| ↳ `+0xEE` | per-band TX-mode byte: 0/2/5 writers; **1 = beacon branch in the pre-TX handler** | §4.4 |
| ↳ `+0xF2..+0xFA` | per-band control fields written by the H2D handlers | §2.6 |
| `0x11F68..0x12310` | SMAC global tail: per-band HW bases `+0x7A4..+0x7BC`, event/timer slots `+0x910..+0xA60`, **per-link entry pointer array at `+0x980/+0x984` = `0x12230/0x12234` → `0x16480/0x16598`** | init `0x99F4..0x9AB4` |
| `0x129A8..0x13AA0` | per-user / ring object: 8 user slots (stride `0x6C`), cursors `+0xCC0/+0xCC4/+0xCC8`, **per-user callback table `0x13674` (= `+0xCCC`)** | `0x2980/0x2A98`, `0x9DA6` |
| `0x13AA0..0x14408` | MAC/link object: 12-entry frame-class table `+0x8D0`, per-link entry pointer `+0x92C`, HW bases `+0x91C..+0x928`, descriptor slots `+0x64` | init `0x95C4..0x9AB4` |
| `0x14408` | end of the image's BSS clear (`0x107B8..0x14408`, `0x3C50` B) | init `0x8EB6..0x8ED2` |

The CPU0-facing **shared-DTCM contract** is the same memory as seen from CA space: the
parameter block `0x16400` (CA `0x416400`), the per-link table `0x16480`/`0x16598`
(CA `0x416480`/`0x416598`), the table end `0x166B0` and the descriptor state `0x16800`
(CA `0x416800`). Everything at `0x118B0` and above is **SMAC-private** DTCM the CPU0 image
never names (its only DTCM literals are `0x416400/0x416480/0x4166B0/0x416800` and a few
static-table addresses) — verified by a literal census of the CPU0 half.

### 2.2 Boot, init, main loop

* **Reset `0xA3EC`** (ARM): per-mode stacks at DTCM `0x17800/0x17C00/0x18000`, CP15 c1/c9
  setup, then `b 0x8EA8` (Thumb) via the tail veneer `0xA960` [V].
* **Init `0x8EA8..`**: clears DTCM `0x70`, memsets `0x107B8..0x14408`, programs the CP15 c6
  region loop (10 entries, DTCM `0x10680` table), programs the SoC glue
  `0x40033024..0x40033048`, clears the event table `0x107B8` (0x180 B) and derives its count
  `0x10938 = (([0x40180104] & 0x1F) + 1) << 5` (= 0x60 with the silicon's field), initialises the
  event controller `0x4018xxxx`
  (`0x40180100/04/08`, `0x40181000/1100/1180/1280/1380/1400/1800/1C00`), builds both band
  contexts and the per-link wiring, registers all event handlers (§2.4), then falls into the
  **main loop** at `0xA04E` (never returns) [V].
* **Main loop `0xA04E..0xA2E0`**: WFI idle; each pass kicks the watchdog (`0x40030114 = 0`),
  reads a time source (`0x948`), compares against a stored deadline
  (`[0x13AA0+0x93C]`, `[0x13AA0+0x940]`), and runs a two-segment descriptor walk over
  `0x1000000..0x2000000` (`r8 += 0x84` per pass) that logs per-entry status
  (`0x2610/0x2694/0x282C` calls with IDs `0x22A/0x25A/0x267/0x300/0x314/0x316`). The loop's
  per-entry body reads `[desc]` state, `[desc+0xF]`, and fields at `+4..+0x45` — a
  **monitor/statistics/walk of the frame-descriptor pool**, not the frame-delivery path [V/I].
* The main loop is *not* the interrupted work path: all per-frame work happens in the event
  handlers (§2.3); the loop only idles/times out.

### 2.3 The event/IRQ path

```
0xA4B0 IRQ (ARM) → 0x8E48 Thumb dispatcher:
    r4 = [0x4018010C]          ; event vector word
    idx = r4 & 0x3FF
    if idx <= 0x5F and DTCM[0x107B8 + 4*idx] != 0:
        cpsie i; blx handler          ; handler(r0..r3 as left by entry)
    [0x40180110] = r4                 ; EOI
```
[V: `0x8E48..0x8EA6`]. The handler table is filled exclusively through the registrar
`0x90` (`slot`, `event`, `handler`); `event` is written as `event << 4` into the
`0x40181400`-group selector word and, for slots > 0x1F, `1 << (slot & 3)` into the
`0x40181800` group-enable word, and the event must satisfy `(event << 4) <
([0x40180104] & 0xFF)` [V].

### 2.4 The 49 event slots (all recovered; `evidence/isrs.txt` labels every one)

36 slots are registered by the init path; 4 are SMAC-private (`0x20`, `0x39`, `0x3A`,
`0x3B`, all event 0x0E). **32 of the 36 slots** are the vendor's own 32 `smac_*_isr` names
(each wrapper logs its name pointer from DTCM `0x10140..0x10664` through `FUN_000028A4`,
which is what makes the name↔handler binding exact); the other 13 `smac_msg_proc_*` names
label the H2D command handlers of §2.5. The named event slots [V]:

| slot | event | handler | name |
| ---: | ---: | ---: | --- |
| 0x24 | 0x06 | `0x2A98` | `smac_rx_complete_2g_isr` |
| 0x30 | 0x05 | `0x2980` | `smac_rx_complete_5g_isr` |
| 0x2F | 0x08 | `0x2BAC` | `smac_tx_complete_5g_isr` |
| 0x23 | 0x08 | `0x2C88` | `smac_tx_complete_2g_isr` |
| 0x31 | 0x0A | `0x3D70` | **`smac_tbtt_5g_isr`** |
| 0x25 | 0x0A | `0x3D88` | **`smac_tbtt_2g_isr`** |
| 0x2D | 0x0A | `0x54F8` | **`smac_pre_tx_5g_isr`** (→ `FUN_4FB4(1)`) |
| 0x21 | 0x0A | `0x5510` | **`smac_pre_tx_2g_isr`** (→ `FUN_4FB4(0)`) |
| 0x2E | 0x0A | `0x6078` | `smac_tx_exit_5g_isr` |
| 0x22 | 0x0A | `0x6094` | `smac_tx_exit_2g_isr` |
| 0x26 | 0x0A | `0x3028` | `smac_common_timer_2g_isr` |
| 0x32 | 0x0A | `0x3010` | `smac_common_timer_5g_isr` |
| 0x2B | 0x06 | `0x42FC` | `smac_rx_timeout_2g_isr` |
| 0x37 | 0x05 | `0x420C` | `smac_rx_timeout_5g_isr` |
| 0x46 | 0x06 | `0x5C3C` | `smac_backoff_timeout_2g_isr` |
| 0x48 | 0x05 | `0x5C24` | `smac_backoff_timeout_5g_isr` |
| 0x47 | 0x0A | `0x605C` | `smac_lifetime_expire_2g_isr` |
| 0x49 | 0x0A | `0x6040` | `smac_lifetime_expire_5g_isr` |
| 0x2A | 0x0A | `0x6024` | `smac_tx_abort_start_2g_isr` |
| 0x36 | 0x0A | `0x6008` | `smac_tx_abort_start_5g_isr` |
| 0x4E | 0x0A | `0x5FEC` | `smac_user_ps_2g_isr` |
| 0x4F | 0x0A | `0x5FD0` | `smac_user_ps_5g_isr` |
| 0x50 | 0x0A | `0x5FB4` | `smac_user_queue_empty_2g_isr` |
| 0x51 | 0x0A | `0x5F98` | `smac_user_queue_empty_5g_isr` |
| 0x56 | 0x05 | `0x2964` | `smac_coex_rx_abort_end_2g_isr` |
| 0x57 | 0x05 | `0x2948` | `smac_coex_rx_abort_end_5g_isr` |
| 0x52 | 0x05 | `0x33B8` | `smac_coex_tx_abort_end_2g_isr` |
| 0x53 | 0x05 | `0x33A0` | `smac_coex_tx_abort_end_5g_isr` |
| 0x58 | 0x05 | `0x3478` | `smac_coex_pta_tx_abort_timeout_2g_isr` |
| 0x59 | 0x05 | `0x3460` | `smac_coex_pta_tx_abort_timeout_5g_isr` |
| 0x5A | 0x05 | `0x32E8` | `smac_coex_pta_rx_abort_timeout_2g_isr` |
| 0x5B | 0x05 | `0x32D0` | `smac_coex_pta_rx_abort_timeout_5g_isr` |
| 0x39 | 0x0E | `0x6D8` | *(unnamed)* mailbox/H2D ring ISR |
| 0x3A | 0x0E | `0x67C` | *(unnamed)* reads `0x400340A0`, → `0x3C` |
| 0x3B | 0x0E | `0x690` | *(unnamed)* reads `0x400350A0`, → `0x3C` |
| 0x20 | 0x0E | `0x914` | *(unnamed)* `0x40101250/0x40101904` block |

**Reading of the map [I]:** event source 0x05 is the 5 GHz MAC line, 0x06 the 2.4 GHz MAC
line, 0x08 the TX-complete line, 0x0A the shared per-band TX-service line (pre-TX, TBTT,
tx-exit, lifetime, timer…), and 0x0E the SMAC-system line (mailbox + the two `*A0` device
events). Every per-band ISR exists twice and the **slot index** in the vector word is what
tells the shared code which radio it is serving (e.g. TBTT: slot 0x25 passes band 0 /
2.4 GHz, slot 0x31 passes band 1 / 5 GHz).

### 2.5 The mailbox / H2D message path (the "legal command interface")

The SMAC's H2D command path is the mailbox ISR `0x6D8` (slot 0x39, event 0x0E) [V]:

```
0x06D8: ctx = 0x118B0; idx = u8[ctx+0x7BC] (=2, set by init)
        word = *(u32*)(0x40036800 + 8*idx)              ; pending mask
        loop over set bits k:  ch = 0x40036000 + k*0x40
            ctrl = [ch+0]; flags = [ch+0x0C]; ack = [ch+0x10]
            copy the channel payload window (0x40036024 + k*0x40 + …) to stack
            call cb = *(u32*)(ctx+0x7C0) or (ctx+0x7C4) ; (ctx, stack)   ; = 0xBAC / 0x2538
            ack via +0x10 (and mask via +0x1C for the upper half)
```
and the **message dispatcher** `0x2538` (one of those two callbacks) [V]:

```
payload = { u8 id, u8 len, body[len] } with id <= 0x31, len <= 0x1E
handler = *(u32*)(DTCM 0x12238 + 4*id)      ; 0x12238 = ctx+0x988
if handler: handler(stack_copy_of_body, len)
```
The 13 `smac_msg_proc_*` handlers occupy ids **1, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15**
(table filled by init at `0x98C..0x9C4`; ids 0/2/6/16 are empty, id 17 = `0x5F4C`):

| id | handler | name | effect on the band context |
| ---: | ---: | --- | --- |
| 1 | `0x3914` | `disable_trx_req` | clears MAC `+0x8F8` bit, `+0x1C`, `+0x20`, ctx `+0x320` |
| 3 | `0x389C` | `enable_trx_req` | sets MAC `+0x8F8 \|= 1`, `+0x1C = -1`, `+0x20 = 0xFFE009C0`, ctx `+0x320`, MAC `+0 = 1` |
| 4 | `0x37E8` | `tx_resume_req` | same "go" words as id 3 |
| 5 | `0x3844` | `tx_suspend_req` | if ctx `+0xED != 0` set ctx `+0xF0 = 1`, else tail-call `0x3040` |
| 7 | `0x36D4` | `beacon_tx_resume_req` | clears bit `1<<payload[1]` in `u16[ctx+0xF6]` |
| 8 | `0x3724` | `beacon_tx_suspend_req` | sets bit `1<<payload[1]` in `u16[ctx+0xF6]` |
| 9 | `0x3770` | `clr_hw_fifo_req` | zeroes MAC `+0x40`, `[ctx+0x328]`, the 9 per-user queue heads `ctx+0x15C+0x24k` |
| 10 | `0x3644` | `update_tx_bypass_ctrl_req` | builds `ctx+0x328` bitmask from 8 payload bytes, ORs into MAC `+0x14` |
| 11 | `0x35F8` | `rx_ring_reset_req` | MAC `+0x8F4` low byte ← `payload[1]` |
| 12 | `0x35B4` | `set_cali_ppdu_tx_num_req` | `ctx+0xF2` ← `payload[1]` |
| 13 | `0x3570` | `set_cali_self_cts_tx_num_req` | `ctx+0xF3` ← `payload[1]` |
| 14 | `0x34F4` | `ac_suspend_req` | `u16[ctx+0xF8/+0xFA]` ← `payload[2..3]` |
| 15 | `0x3490` | `set_mu_edca_timer_req` | `ctx+0xF4` ← `payload[1]` |

every handler validates `payload[0] <= 1` (band) and writes into
`0x118B0 + 0x35C*band`; the payload pointer is the stack copy of the mailbox body [V].
**This is the SMAC's command interface: the CPU0 firmware is the only legal producer.**

### 2.6 The TX frame-class layer (the layer the beacon rides on)

The MAC/link object `0x13AA0` carries a 12-entry **frame-class handler table** at `+0x8D0`
(written by init: `{0x2234, 0x203C, 0x203C, 0x1E44, 0x1C60, 0x5528, 0x5528, 0x1AEC,
0x1AEC, 0x13A4, 0x193C, 0x178C}`) [V]. The TX builders dispatch on `ctx[0x20] <= 0xB`:

```
0x62CE  r2 = ctx[0x20] ; if r2 > 0xB -> panic
0x62DE  r3 = *(u32*)(0x13AA0 + 0x8D0 + 4*r2)
0x62E2  blx r3                      ; r0 = ctx
```
[V]. Each class handler computes the per-band descriptor words from `ctx` and programs the
per-band MAC register block `0x4004C000`/`0x4006C000` through `*(u32*)(ctx+0x234)` and the
per-band pointer array `[ctx+0xE4]` (§5). The class handler chosen for a beacon-class frame is
`FUN_00002234` (class 0, see §4.2); `FUN_000013A4`/`FUN_00001E44`/`FUN_0000203C` are siblings
with fixed duration words.

---

## 3. Q1 — the 2.4 GHz unicast admission

### 3.1 What is upstream of the SMAC (recap, [V\*] prior lanes + re-derived)

The MAC's own-address surface is one per-band 16-slot device table (band0 base
`0x40042000`), each slot carrying **pair A** at `+0xEC/+0xF0` and **pair B** at
`+0xF4/+0xF8`, written **only** by the CPU0 chain encoders `0xBD038` (pair A) and `0xBC830`
(pair B); plus the band mode/status words `+0x50/+0x54` (`0xFFFFFFFF` at AP start, `-1`
written by CA `0x4DEA0/0x4DEA6`, the only word the user-connect path ORs `0x10000|0x20000`
into). The bench verified both pairs present for `02:00:68:69:35:01` and the auth still
vanished with no ACK, no CPU0 arrival, no RX counter movement.

### 3.2 The negative census: the SMAC is not the comparator

`tools/smacrev.py rx` + `census` re-derive, over the whole 14,128-instruction image:

* `rev`/`rev16`: **0** [V];
* device constants in `0x40042000..0x400427FF`: **0** (the only `0x4004xxxx` values are the
  per-band MAC bases `0x4004C000`/`0x4006C000` and the DMA/ring bases
  `0x40044000/0x40046000/0x40064000/0x40066000/0x40068000/0x4006C000 ..., all stored in
  SMAC DTCM and used for TX/RX descriptors) [V];
* per-link entry field reads: exactly `+0x40` (0x4E86), `+0x44` (0x4ACE), `+0x48`
  (0x5356/0x595A/0x6308), `+0x110` (0x5352), `+0x114` (read 0x5388; writes 0x4E82/0x3FF2),
  `+0x115` (0x4E6A), `+0x116` (0x23C6) [V];
* the per-user pointer array `entry[0..0xF]` is read only by the TBTT walk (`0x3CCE`:
  `r0 = entry_ptr; r0 = *(u32*)(r0 + user*4)`, used as a device address for the per-user
  TBTT descriptor) — never compared against a received address [V];
* the RX ISRs read the MAC **status** register (per-band base array `[0x1205C]`), the
  per-user ring cursor, and `u8[bandctx+0xED]` as the callback index; no frame bytes [V].

**Conclusion:** the SMAC firmware does not decide admission; the hardware address filter
does. The campaign's "SMAC comparator" question is answered **negative**, and the remaining
host-visible admission state is the CPU0-word pair `+0x50/+0x54` and the chain pairs — not
SMAC DTCM.

### 3.3 What the SMAC *does* do after admittance: the response/ACK builder

The per-band RX completion path [V]:

```
smac_rx_complete_2g_isr (0x2A98) / _5g_isr (0x2980)
  ctx = 0x118B0                        ; r4
  scan 8 per-user slots of DTCM 0x129A8 (stride 0x6C) starting at
      u8[0x129A8+0xCC0]+1 (5g) / u8[0x129A8+0x8F0]+1 (2g)   ; round-robin cursor
      for the first slot with u8[slot+0x8F5] == 1           ; "slot armed"
  if none: use slot 8 (0x360)
  idx = u8[bandctx + 0xED]             ; per-band RX callback index
  cb  = *(u32*)(0x129A8 + 0xCCC + 4*idx)                  ; = DTCM 0x13674 + 4*idx
  if cb == 0: log(0x5E with MAC status) and skip
  else: cb(r0 = bandctx + 0xEC)        ; slot 0 = ITCM 0x4DA0
  then post a completion for CPU0 (queue insert 0x1D4 with [0x129A8+0xCC8])
```
Init fills slot 0 of that table with `0x4DA1` (`0x9D2C movw r0,#0x4da1` → `0x9DA6 str
[0x129A8+0xCCC]`) [V].

`FUN_00004DA0(ctx)` = the response builder. It decodes the MAC status word
`*(u32*)([0x1205C[band]] + 0x14)` into `ctx[0x228..0x22C]`, and the frame-type code
`ft = (word >> 1) & 0x3F` lands in `ctx[0x22A]` [V]; then:

| `ft` | action |
| ---: | --- |
| 8 | **response TX**: wait `entry+0x115 == 0` (5000 polls max); set `entry+0x114 = 1`; take `entry+0x40` (TX-descriptor device address); if NULL return; else program the per-band MAC (`+0x20 |= 0x1001`, `+0x1C = 1`), build the 92-B descriptor from `ctx+0x20..`, class `*MAC = 4`, and enqueue | 
| 7 | aggregation/BA path: search the 9 per-user TX queues (`ctx+0x70+0x24k`, MAC per-user words `+0x64+0x40k`) for matching sequence state, then submit |
| other | log and return (no response) |

[V for the branches and field offsets; [I] for "8 = ACK, 7 = BA" — the class distinction
is read from the MAC status, not from a named field.]

**The exact state the ACK needs — both in the CPU0-written per-link entry:**

1. `u8[entry + 0x115] == 0` at the moment of the completion. Boot writes it **1** (CPU0
   `strh 0x0100` at `entry+0x114`), the only writers in the SMAC image are the five that
   write other bytes, and the CPU0 image's writers **set 1** (`0x5308A`, `0xD478A`; the
   CPU0 read of the pair at `0x5307E` expects `+0x114 == 1` to mean "SMAC busy"). So the
   SMAC's ACK path needs the CPU0/host to clear `+0x115`; nothing in the stock boot does.
2. `u32[entry + 0x40] != 0`: the TX-descriptor device address the SMAC will use. It is
   written by the CPU0 TX-submit path (CA `0x9810A`) and cleared by CA `0xD4780`; on an
   AP-only boot with no data TX and no ACK-slot staging it may still be 0 → the ACK path
   returns at `0x4E8C`.

That is the newly-decoded SMAC-side gate for "unicast AUTH gets no ACK": even a frame the
hardware filter admits is not acknowledged while `+0x115 == 1` (or `+0x40 == 0`), because
the SMAC — not the MAC — builds and submits the response. The bench's two observations
(no ACK, no CPU0 arrival) are then explained by two gates: gate 1 = the hardware address
filter (CPU0 chain pairs + mode words), gate 2 = this SMAC response handshake. Note the
missing software writer of 0 may be the MAC itself: boot also publishes the flag's address
to the hardware through the per-VAP pointer slots (`per-link+0x6D4` = `&+0x114`,
`per-link+0x6D8` = `&+0x115`, boot CA `0xD3C06/0xD3C0A`), so a hardware status write could
clear it — that is [U] without the probe pack.

### 3.4 The fix for Q1

* **F1a (probe first, read-only):** read `entry0` (band0, 2.4 GHz) `+0x114`, `+0x115`,
  `+0x40`, `+0x44` on the live AP; read the per-band ctx `+0xED/+0xEE`. Expected boot:
  `+0x114=0, +0x115=1` → the ACK path is blocked.
* **F1b (fire):** write `u8[entry0+0x115] = 0` (`host phys 0x401D6595`). If `+0x40` reads 0,
  stage a 92-B TX-descriptor buffer in PKTRAM (device address = buffer + `0x1000000`) and
  write its **device address** to `u32[entry0+0x40]` (`0x401D64C0`). Also keep
  `u32[entry0+0x48]` non-zero if beacons currently stage through `+0x48`.
* **F1c (alternative, legal):** force the CPU0 side to hand the SMAC a usable `+0x40` by
  sending one data TX (e.g. a probe response) through the vendor path after AP start, then
  clear `+0x115`; the SMAC will then ACK. (This is a *test* of the mechanism, not a
  permanent fix.)

Warning: `+0x114/+0x115` are CPU0/firmware-owned handshake bytes. Writing `+0x115 = 0`
while a CPU0 path believes it is 1 could make CPU0 and SMAC contend for `+0x40`. Fire only
with the recovery door armed and re-read both bytes after.

---

## 4. Q2 — the 5 GHz beacon emission

### 4.1 The `entry+0x48` descriptor route (three consumers)

`entry+0x48` is the **device address of the beacon-descriptor staging** the CPU0 VAP-start
publishes (`translate(beacon record + 0x20)`, `../wifi-5g-tbtt/` §2.4). The SMAC consumes it
in exactly three places [V]:

| site | function | gate | what it does |
| ---: | --- | --- | --- |
| `0x5356` | `FUN_00004FB4` (pre-TX event, band arg) | `u8[bandctx+0xEE] == 1` | `fp = entry+0x48`; if 0 → log+`0x54E0`; else `FUN_43EC(fp, &desc, flag)`, build a 92-B TX descriptor at `bandctx+0x2E4`, program per-band MAC `+0x8B0`/`+8`/`+4`/`+0` and submit (`FUN_5FC(desc,2)`), queue insert |
| `0x595A` | `FUN_000057C4` (TX builder) | `ctx[0x29] == 1` and per-user state (`ctx[4]==1`, `ctx[0x29]==1`) | `r8 = entry+0x48`; if 0 → `0x5AA8` (log); else `FUN_43EC`, writes MAC `+0x8B0` |
| `0x6308` | `FUN_00006148` (TX builder, called from 23 sites) | `ctx[0x29] == 1` and MAC per-user word match | `r8 = entry+0x48`; if 0 → log `0xCD`; else `FUN_43EC`, builds class-4 descriptor (`*puVar17 = 4`), `ctx[1] = 100`, returns 0 |

`FUN_000043EC` is the converter: it reads the staged MAC descriptor at the device address
through `FUN_0000A4E4(desc+0x4C, …)` and fills the SMAC's 92-byte TX descriptor (duration,
rate, flags, sequence, retry words) [V]. **So the SMAC does understand the staged
descriptor** — the question is only whether a builder ever runs.

### 4.2 The `entry+0x116` interval route (one consumer)

`FUN_00002234` (class-0 TX builder) [V]:

```
ctx[0x2D] == 1  ->  ctx[0x238] |= 0x20
                    entry = *(u32*)(0x12230 + 4*band)          ; per-link entry
                    *(u32*)(MACobj+0x14) = *(u32*)(ctx+0x238) | *(u32*)(ctx+0x23C)
                    word = *(u32*)(MACobj+0x8C4)
                    word = (word & 0xFFFF0000) | ((u16)(u8[entry+0x116] << 10))
                    *(u32*)(MACobj+0x8C4) = word
```
where `MACobj = *(u32*)(0x11994 + 4*band)` = `0x4004C000` (band0) / `0x4006C000` (band1)
(set by init: `0x981C movt r3,#0x4004`, `0x9868 movt r2,#0x4006`, stored at ctx `+0xE4/+0xE8`)
[V]. So the interval lands in the per-band MAC register **`0x4004C8C4`/`0x4006C8C4`** as
`(u16)(interval << 10)`; all other class builders write fixed duration words there
(`FUN_000013A4`: `0xFA0` if `ctx[0x4F]==1` else `0x190`; the same idiom in
`FUN_00001E44`/`0x203C`) [V]. With the bench's `+0x116 == 0` the register is loaded with 0
[V arithmetic + V\* bench value].

**Reading [I]:** `+0x8C4` is the per-frame duration/TBTT word of the MAC's TX/TBTT engine;
for a beacon-class frame the SMAC derives it from the interval stamp, for all other frames
from a fixed constant. A zero interval therefore disarms whatever timing the MAC derives
from it (the beacon cadence), which is the observed "descriptor staged, nothing on air".

### 4.3 The TBTT engine

`smac_tbtt_5g_isr`/`_2g_isr` (slots 0x31/0x25, event 0xA) are thin wrappers: log the name,
then `b FUN_00003BB0(band)` [V]. `FUN_00003BB0`:

* picks a per-user TBTT slot (`bandctx+0x4A4` cursor, +0x25A/+0x25C deadline words) [V];
* loops 16 users, testing `u16[bandctx+0xF6]` (the **suspend bitmap** written by H2D ids
  7/8) — a set bit skips that user [V];
* for each active user: `r0 = *(u32*)(entry_ptr_array[band*4] + user*4)` = the per-user
  device pointer from the per-link entry, `r0 != 0` required; a "same deadline" check
  (`(u16)… == 0x8000`) selects wrap-around; then writes the per-user TBTT word into the
  per-user descriptor table `*(u32*)(0x13AA0 + band*4 + 0xD0) + 0x224` and, when any user
  was serviced, `bandctx+0x25C = new deadline` and a queue insert [V];
* it **does not** touch `entry+0x48`/`+0x116`; the TBTT ISR schedules per-user TBTT work,
  the TX builders do the fetch [V].

### 4.4 Why it would not transmit — the two SMAC-side gates

**Gate A — the pre-TX beacon branch is unreachable.** `FUN_00004FB4` (the handler behind
both `smac_pre_tx_*_isr` slots) branches to the beacon block only when
`u8[bandctx + 0xEE] == 1` (`0x5022..0x5030`) [V]. The five byte-writers of that field in the
image are `0x530` (0), `0x32C4` (5), `0x337A` (0), `0x3390` (0), `0x3452` (2) — **no writer
of 1** [V]. So on a stock image the SMAC's TX-event beacon branch cannot be entered; the
only way is a host write to SMAC DTCM (`+0xEE` is SMAC-private, but it *is* host-physically
reachable through the DTCM window — the fire lever F2).

**Gate B — a zero interval arms the MAC word with zero.**
`u8[entry+0x116] == 0` (the bench value) → `(u16)(+0x116 << 10) == 0` written into
`MAC+0x8C4` whenever a beacon-class frame context is built [V]. So even a builder that runs
would hand the MAC a zero timing word.

**Gate C (upstream, CPU0):** the beacon-class frame context (`ctx[0x29]==1`, `ctx[0x2D]==1`)
never arrives because the CPU0 beacon submit / event-0x1F wheel pass is not armed
(`../wifi-5g-emission/` §0). The SMAC decode confirms this is the *only* way the `+0x48`
builders get a `ctx` with those flags — nothing inside the SMAC sets `ctx[0x29]/[0x2D]`
[V: those bytes are only ever read, at 0x5928/0x62FC and 0x239E].

### 4.5 The fix for Q2

* **F2a (fire, DTCM):** write `u8[entry1+0x116] = 0x64` (100 TU) at **`0x401D66AE`**;
  write `u8[bandctx1+0xEE] = 1` at **`0x401D1CFA`**. Keep `u32[entry1+0x48] != 0` (the
  two-cycle staging fix, `0x401D65E0`), and `u8[entry1+0x115] = 1` (boot; the SMAC ACK path
  wants 0 but the beacon path does not use it).
* **Expected evidence:** the SMAC's next pre-TX event executes the `0x5346` branch: reads
  `+0x48`, converts it, programs `MAC+0x8B0`, `MAC+0/+4/+8` and `MAC+0x8C4 = 0x9000` (for
  interval 0x64, `(0x64<<10)=0x19000`, low16 = `0x9000`), enqueues class 4. Read back
  `u32[0x4006C8C4]` (host phys `0x404248C4`) — non-zero proves the SMAC consumed the
  interval; read `u32[entry1+0x40]`/`MAC+0x40` for the submit.
* **F2b (the real fix):** port the CPU0 beacon-submit so it produces a `ctx` with
  `[0x29]=1`/`[0x2D]=1` — i.e. the `../wifi-5g-emission/` two-cycle + wheel fix — then the
  SMAC's own builders (`0x6148`/`0x57C4`) run without host-poking SMAC-private DTCM.

---

## 5. The legal host-side interface — what CPU0 writes that the SMAC reads

All addresses are SMAC-DTCM local; host phys = `0x401C0000 + local` (BAR0 viewport 1).
Grades as marked; the CPU0 writer/purpose columns are re-derived from the committed lanes'
site lists and re-checked here by the field census.

| local (CA) | width | SMAC reader | CPU0 writer / purpose | grade |
| --- | --- | --- | --- | --- |
| `0x16400` (CA `0x416400`) | 0x400 block | init `0x8EA8` reads `+0x20` (init flag), writes `+0xC` (length `0x3F8`), `+0x10..0x1F`, `+0x20 = 1` | boot: `memset 0x80` + `custom_plat[0]` at `+0` | [V] |
| `0x16480/0x16598` (CA `0x416480/0x416598`) | 0x118 × 2 | the **per-link entry** (band0/band1): see rows below | boot + VAP start + TX submit + teardown | [V] |
| entry `+0x00..0x3F` | 16 × u32 | TBTT walk (`0x3CCE`) as per-user device pointers | CA `0xB524C` (`translate(obj+0x20)`), clear CA `0x5E958` | [V\*] |
| entry `+0x40` | u32 | `FUN_4DA0` (`0x4E86`) — **ACK TX descriptor** | CA `0x9810A` (TX submit), clear CA `0xD4780` | [V] |
| entry `+0x44` | u32 | `FUN_4DA0` (`0x4ACE`) — second TX descriptor | CA `0x98320`, clear CA `0xD47E4` | [V] |
| entry `+0x48` | u32 | `FUN_4FB4/FUN_57C4/FUN_6148` — **beacon descriptor** | CA `0x46714` (0x0065 VAP start), clear CA `0x8702A` | [V] |
| entry `+0x4C..+0x100` | 9 slots | TX payload slots (`[ctx+0x880]`-family, e.g. `0x62B6`) | boot CA `0xD3AF6..` → CA `0xB0D96` | [V] |
| entry `+0x110` | u32 | `FUN_4FB4` (`0x5352`, clobbered; [I] unused) | not in prior map | [V] |
| entry `+0x114` | u8 | set 1 by `FUN_4DA0` (`0x4E82`), cleared by `0x3FF2`; CPU0 reads it as "SMAC busy" (CA `0x5307E`) | boot `0x0100` | [V] |
| entry `+0x115` | u8 | `FUN_4DA0` (`0x4E6A`) — **must be 0 for the ACK path** | boot `0x0100` (=1); CA `0x5308A`, `0xD478A` set 1 | [V] |
| entry `+0x116` | u8 | `FUN_00002234` (`0x23C6`) — **interval** | CA `0xA3BA8` (beacon build, every interval) | [V] |
| `0x16800` (CA `0x416800`) | 0x400 region | init uses it as the end bound of the `0x16400` config block (`0x923E..0x9262`: length `0x16800-(0x16400+8) = 0x3F8`) | boot writes a descriptor-state block at CA `0x416800` (literal CA `0x47DAC`) | [V] |

**Not a legal interface, but host-physically reachable (fire only):** the SMAC-private
fields this report pivots on — `bandctx+0xED/+0xEE` (local `0x1199D/0x1199E` band0,
`0x11CF9/0x11CFA` band1, host `0x401D199D/0x401D199E`, `0x401D1CF9/0x401D1CFA`) and the
per-link pointer array `0x12230/0x12234`. The CPU0 image never names them; writing them is
a research fire (recovery door armed), not a supported interface.

**Device-visible results of the SMAC's work** (read-only proof the SMAC acted):

| register (device) | host phys | written by | when |
| --- | --- | --- | --- |
| `0x4004C8C4` / `0x4006C8C4` | `0x404048C4` / `0x404248C4` | `FUN_00002234` + class builders | every beacon-class TX build (`+0x116<<10`) |
| `0x4004C000+0x8B0`, `+0`, `+4`, `+8` | `0x404048B0`, `0x40404800/04/08` | `FUN_4FB4`/`FUN_6148` beacon branch | descriptor submit |
| `0x4004C020`/`0x4006C020` | `0x40404820`/`0x40424820` | `FUN_4DA0`/`FUN_4FB4` | TX enable/queue state (`|= 0x1001`) |
| `0x40036810` | device + `0x3B8000` = `0x403F1810`* | SMAC mailbox ISR reads pending mask | any D2H/H2D message |
| `0x40030114` | `0x403E8114` | main loop | watchdog kick (proof of the WFI loop) |

\* device→host mapping: host = device + `0x3B8000` for the `0x40000000` iATU viewport.

---

## 6. Probe pack and fire recipes (for the Lead; host-only lane wrote none of this to a device)

**P-pack (read-only; run before any fire).** All reads are of the SMAC DTCM window
(host phys `0x401C0000`+local); use the existing `devmem`-based probe tooling and sample:
before AP start, after AP-ENABLED, and one beacon interval later.

| id | phys | width | meaning | expected stock |
| --- | ---: | ---: | --- | --- |
| P1 | `0x401D6480+0x40` | u32 | band0 entry `+0x40` ACK TX desc | 0 or a device addr |
| P2 | `0x401D6480+0x44` | u32 | band0 entry `+0x44` | |
| P3 | `0x401D6480+0x48` | u32 | band0 entry `+0x48` beacon desc | 0 |
| P4 | `0x401D6480+0x114/115` | u8×2 | band0 handshake | `00 01` |
| P5 | `0x401D6480+0x116` | u8 | band0 interval | 0 |
| T1 | `0x401D65E0` | u32 | band1 entry `+0x48` | 0x0201D1A8 after two-cycle fix |
| T2 | `0x401D66AC` | u32 | band1 `+0x114..+0x117` | `0x00000100` (stamp 0) → `0x00010100` if stamped |
| T3 | `0x401D66AE` | u8 | band1 `+0x116` interval | 0 |
| T4 | `0x401D65D8` | u32 | band1 entry `+0x40` | |
| P6 | `0x401D199D/199E` | u8×2 | band0 ctx `+0xED/+0xEE` | ED: 0/0x90, EE: 0 |
| P7 | `0x401D1CF9/1CFA` | u8×2 | band1 ctx `+0xED/+0xEE` | ED: 0/0x90, EE: 0 |
| P8 | `0x401D1994` | u32×2 | per-band MAC bases | `0x4004C000`, `0x4006C000` |
| P9 | `0x404248C4` | u32 | band1 MAC `+0x8C4` timing word | 0 at bench |
| P10 | `0x40424820` | u32 | band1 MAC `+0x20` TX enable state | |
| P11 | `0x401D07B8+4*slot` | u32 | event-handler table (spot: slot 0x31 = `0x3D71`, slot 0x39 = `0x6D9`) | populated after init |
| P12 | `0x401D2230` | u32×2 | `0x12230/0x12234` per-link entry pointer array | `0x16480`, `0x16598` |

**FIRE-F1 (2.4 ACK mechanism test).** Preconditions: bench link PASS, recovery card armed,
P4 sampled (`+0x115 == 1`). Step 1: write `u8[0x401D6595] = 0`; Step 2: if P1 == 0, stage a
92-B zeroed TX-descriptor buffer in PKTRAM, compute its device address (PKTRAM CPU address +
`0x1000000`), write it to `0x401D64C0`; Step 3: client AUTH; Step 4: read P1/P4, the CPU0
band0 RX counters and the SMAC TX-complete evidence. **Abort/restore:** write `+0x115 = 1`
and `+0x40 = 0` (the stock values) — do not leave the handshake in a foreign state.

**FIRE-F2 (5G beacon mechanism test).** Preconditions: the two-cycle staging fix has run
(T1 != 0), P5/T3 read 0, P7 `+0xEE` reads 0. Step 1: write `u8[0x401D66AE] = 0x64`;
Step 2: write `u8[0x401D1CFA] = 1`; Step 3: wait 2 beacon intervals; Step 4: read P9
(expect `0x…9000` after the SMAC build) and observe the air. **Abort/restore:** write
`+0x116 = 0`, `+0xEE = 0`.

Ordering: F2 first (it is a pure SMAC-internal state change and does not touch the
CPU0/SMAC handshake), then F1 (which writes a CPU0-owned byte). Do not combine both in one
boot until each is proven alone.

---

## 7. Evidence table

| # | claim | method | grade |
| ---: | --- | --- | --- |
| C1 | the SMAC image contains 32 `smac_*_isr` + 13 `smac_msg_proc_*` names and every one maps to a handler by the name-pointer literal | `smacrev.py isrs` (name table + literal scan) | [V] |
| C2 | 36 event slots are registered, 4 are unnamed SMAC-private (`0x20/0x39/0x3A/0x3B`); TBTT = slots 0x31/0x25, RX-complete = 0x30/0x24, pre-TX = 0x2D/0x21 | `smacrev.py isrs` (registrar-call constant recovery) | [V] |
| C3 | the IRQ dispatcher is `0x8E48` (vector `0x4018010C` → `DTCM[0x107B8+4*idx]`, EOI `0x40180110`) | linear decode `0x8E48..0x8EA6` | [V] |
| C4 | there is **no** address comparator in the SMAC: 0 byte-swaps, 0 chain-block constants, only TX/beacon entry fields read | `smacrev.py rx` + `census` | [V] |
| C5 | the RX response/ACK builder is `FUN_00004DA0`, invoked as per-user callback slot 0 from `smac_rx_complete_*`; it needs `entry+0x115 == 0` and `entry+0x40 != 0` | `0x2A0E..0x2A36`, `0x9D2C/0x9DA6`, `0x4DA0..0x4E8C` | [V] |
| C6 | `entry+0x115` boot value is 1 and the only writers found (both images) set 1 | CPU0 `strh 0x0100` at `0xD3BF2`; CPU0 CA `0x5308A/0xD478A`; SMAC writers list | [V] |
| C7 | `entry+0x116` is consumed only by `FUN_00002234`, writing `(u16)(<<10)` into MAC `+0x8C4` | `0x23C6..0x23D6` | [V] |
| C8 | the per-band MAC register bases are `0x4004C000`/`0x4006C000` and are the `+0x8C4` targets | init `0x981C/0x9868`, ctx `+0xE4/+0xE8` | [V] |
| C9 | `entry+0x48` is fetched by three builders through `FUN_000043EC` | `0x5356/0x595A/0x6308` + `0x43EC` | [V] |
| C10 | the pre-TX beacon branch is gated on `bandctx+0xEE == 1`; no writer of 1 exists in the image | `0x5022..0x5030` + 5-writer census | [V] |
| C11 | the TBTT ISRs are `0x3D70/0x3D88` → `FUN_00003BB0`, a per-user TBTT walk that never reads `+0x48/+0x116` | `smacrev.py beacon` | [V] |
| C12 | the H2D command interface is `{id ≤ 0x31, len ≤ 0x1E, body}` → DTCM `0x12238[id]`, 13 handlers with the effects in §2.5 | `0x2538`, `0x3490..0x3914` | [V] |
| C13 | the main loop is the WFI/descriptor-walk at `0xA04E..0xA2E0` (watchdog `0x40030114`, time `0x948`) | linear decode + literals | [V] |
| C14 | `+0x8C4` is the TBTT/timing word and a zero interval disarms the beacon | arithmetic `[V]` + semantics [I] | [I] |
| C15 | the bench's "no ACK / no CPU0 arrival" is explained by the CPU0 beacon-wheel gate (gate C) plus the SMAC `+0x115/+0x40` gate (gate 2) | composition of C5/C6 + `../wifi-5g-emission/` | [I] |

---

## 8. Limits (stated honestly)

* The admission **negative** is a census of this image, not a proof about the silicon: the
  hardware filter could still be the final wall; what is settled is that **no SMAC firmware
  comparator exists**, so the "SMAC hard-MAC comparator" hypothesis is closed.
* The response type codes 7/8 are decoded from the MAC status word; "8 = unicast ACK,
  7 = BA/aggregate" is [I] (the class distinction is read from hardware bits, not a name).
* `+0x8C4` semantics (duration vs TBTT load) is [I]; the arithmetic and the write site are [V].
* The `+0xEE==1` "no writer" claim is [V] for immediate byte stores across the full linear
  decode; a write through a computed pointer (e.g. a register-relative store) cannot be
  excluded at the 0-instruction-invalid level, though none was found in the call graph.
* `+0x115 == 0` as a *required* state is [V] in code; whether the vendor's normal AP path
  ever satisfies it is [U] — the probe pack (P4/T2) settles it on the bench. No software
  writer of 0 exists in either image; a hardware status write through the published pointer
  slots (`+0x6D4/+0x6D8`) is the only remaining explanation for a working vendor ACK, and it
  is [U].
* No device was contacted in this lane; all fires are for the Lead, attended, with the
  recovery door armed.
