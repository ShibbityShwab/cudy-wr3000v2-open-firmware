# REPORT — is there a SECONDARY executable image / microcode for the SMAC in FIRMWARE.bin?

**Lane:** `wifi-smac-hunt` (host-only RE). **Date:** 2026-11-28 (repo clock).
**Scope:** static analysis of the pinned vendor Wi-Fi firmware blob and the two INI files that
ship beside it, plus the vendor host modules read in place. **No router contact, no image
built, no fire, no UART, no git.** No vendor binary content is reproduced here: everything
below is derived annotation (offsets, sizes, structure, addresses, mnemonics).

**Inputs (local, read in place, never copied):**

| artifact | identity |
| --- | --- |
| `lib/firmware/hi_wifi/FIRMWARE.bin` | 928,920 B = `0xE2C98`, sha256 `7fc87e20…311b` |
| `cfg_device_hisi.ini` | device INI, build-written "boundary" block (the four section bounds) |
| `cfg_hi5622v100_hisi.ini` | host/board SDK INI (carries an *older* boundary block) |
| `hi5622v100_plat.ko` / `hi5622v100_wifi.ko` | vendor host modules (strings/region table, read in place) |
| prior lanes | `wifi-fw-runtime`, `wifi-s1-cpu1`, `wifi-5g-tbtt`, `wifi-firmware-re`, `wifi-event-router`, `DRIVER-BLACKBOX §16` (cited, re-derived where marked) |
| tool | [`tools/smac_hunt.py`](tools/smac_hunt.py) — this lane; reads the blob in place, `selftest` 36/36 PASS |

Convention (project-wide): **CA = file offset + 0x40000**. The blob is 928,920 B, so its
CAs span `0x40000..0x122C97` and **EOF CA = 0x122C98**.

Grades: **[V]** re-derived here from the pinned artifacts by the committed tool; **[V\*]** a
bench datum from a committed lane; **[I]** inference; **[U]** unknown without a device read.

---

## 0. THE ANSWER — **(b) a secondary executable image EXISTS**

**FIRMWARE.bin is not a single image. It contains two executable images and one data image:**

1. the **CPU0 image** — the main bare-metal ARMv7 protocol/HCC/PHY-control firmware
   (CA `0x40000..0x117BC3`, 883,652 B) that the project has reversed; and
2. a **second, independent ARMv7 executable image** at the tail:
   **ITCM code** 43,368 B at CA `0x117BC4` (loaded to TCM `0x400000`, cap `0xC000`) and
   **DTCM initialized data** 1,900 B at CA `0x12252C` (loaded to TCM `0x410000`, cap `0x8000`).

That second image is the **firmware of a second ARM core in the Wi-Fi chip — the SMAC side**:
the vendor memmap calls its data window `excp_smac_dtcm` [V, plat.ko region table], and the
DTCM data half of the image carries the blob's only `smac_*` symbol table — 45 names:
32 `smac_*_isr` + 13 `smac_msg_proc_*` [V]. The CPU0 image has none of those names.

The image is a **plain, uncompressed base-0 ARMv7 image** (ARM exception vector table,
Thumb-2 body, ARM fast handlers, interworking veneer table) — not ELF, not encrypted, not a
container. It is **decodable statically** with the recipe in §8; a Ghidra raw import at base 0
seeded from its own vectors/veneers recovers **268 functions**.

**The CPU0 image does not execute it and does not even reference it:** the CPU0 image holds
**zero literals** equal to the ITCM/DTCM source CAs `0x117BC4` / `0x12252C` / EOF `0x122C98`
[V]; the only CPU0 code that touches it is the boot copy — entry A reads a **host-written
platform-custom block at CA `0x1B2800`** (device INI keys) and copies the two halves into TCM,
then the boot path **wipes the source bytes** with the BSS clear `0x117C00..0x1ADDE0` [V].

**Nothing else is in the file.** There is no third image, no encrypted/compressed payload, no
DSP/PHY microcode, no loadable overlay beyond the two halves above: the complete file is
accounted for byte-by-byte by §1; container magics are absent; the maximum 4 KiB entropy is
7.32 (dense code, not crypto/compression); the only extra vector table in the blob is at the
ITCM start and the only extra interworking veneer table is at the ITCM tail [V].

**Consequence for the open 5G/TBTT question.** The repo's "the SMAC hard-MAC descriptor fetch
is outside the firmware image — documentation-only ceiling" is **not established**. The SMAC
side's firmware *is* in this blob, and it is the layer that owns the per-link SMAC control
block at TCM/DTCM `0x16480` (system CA `0x416480`): the second image **initializes that block**
(clears 0x2DC B there and wires the nine message-channel slots and both 0x118-B link entries)
[V]. Why the earlier literal census missed it: the SMAC image addresses its own DTCM at
*local* `0x10000`, so the per-link table appears as the constant **`0x16480`**, built by
`movw/movt` — not as the system-CA literal `0x416480` nor the ACP-view `0x01416480` the TBTT
lane searched [V]. Whether the beacon/TBTT *fetch* itself is SMAC firmware or the silicon it
programs is now a **decode task on this image** (§8 P4), not a hardware dead end.

---

## 1. The complete blob map

All values re-derived here; the map tiles the file exactly (`evidence/map.txt`).

| # | file range | CA range | len | H (4K) | content |
| --- | --- | --- | ---: | ---: | --- |
| 1 | `0x000000..0x000063` | `0x040000..0x040063` | 100 | 1.48 | image header: entry-A word `0x46971`, entry-B word `0xC742D`, 17-word crash bulletin board, first five ARM exception vectors |
| 2 | `0x000064..0x0C3B77` | `0x040064..0x103B77` | 801,556 | 7.26 | **CPU0 code** — ARM IRQ trampoline at CA `0x40064`, dense Thumb-2 body, ARM exception stubs CA `0x103090..0x103140`, interworking veneers CA `0x103B40..0x103B77`; 1,763 Ghidra functions start below CA `0x108400` |
| 3 | `0x0C3B78..0x0C8196` | `0x103B78..0x108196` | 17,951 | 6.02 | **CPU0 static init tables** — incl. the 21-entry MPU/region table at CA `0x106134`; first table word at CA `0x103B78` |
| 4 | `0x0C8197..0x0C8413` | `0x108197..0x108413` | 637 | 0 | alignment pad |
| 5 | `0x0C8414..0x0CF97C` | `0x108414..0x10F97C` | 30,057 | 4.14 | **CPU0 strings / debug names** (locks, threads, algorithm parameter names, `err_name`, …) |
| 6 | `0x0CF97D..0x0CFC7B` | `0x10F97D..0x10FC7B` | 767 | 0 | alignment pad |
| 7 | `0x0CFC7C..0x0D7BC3` | `0x10FC7C..0x117BC3` | 32,584 | 5.69 | **CPU0 static tables** — msg/HCC tables, IO-init tables, netbuf pool descriptors, band channel maps (CA `0x117B48`/`0x117AD4`), small ARM veneer runs |
| 8 | `0x0D7BC4..0x0E252B` | `0x117BC4..0x12252B` | 43,368 | 7.05 | **SECOND IMAGE — ITCM code half** (SMAC core), base-0 ARMv7 |
| 9 | `0x0E252C..0x0E2C97` | `0x12252C..0x122C97` | 1,900 | 4.45 | **SECOND IMAGE — DTCM data half** (SMAC core initialized data) |
| | | | **928,920** | | = EOF; accounting OK |

**Runtime overlay note.** CA is the *loaded* address, and the image is one contiguous load
from CA `0x40000`. The BSS that boot clears is CA `0x117C00..0x1ADDE0` (entry-A literals
`0x46DEC` / `0x46DF0`; clear site CA `0x46D86..0x46D92`). So region 8 (from CA `0x117C00` on) and region 9 are also inside the BSS window: the boot
copies the two halves into TCM **first**, then zeroes that whole window — the blade bytes are
source-only, wiped at runtime. Only the first `0x3C` bytes of region 8
(`0x117BC4..0x117BFF`) sit below the BSS base.

---

## 2. The second image: format, entry points, and purpose

**Scope note.** This lane settles *what the second image is and that it exists*; it does not
settle the chip's total core count. Prior lanes enumerate 2 RTOS cores inside the CPU0 image
(per-core control block CA `0x173060 + core*0xCC`) — that structure is orthogonal and was not
re-decoded here. What is settled: the ITCM/DTCM half is **not** CPU0's code (no copy relation,
own vectors/tables), it is loaded into the second core's TCM, and it carries the SMAC-side
namespace.

### 2.1 It is a standalone image, not a copy of CPU0 code [V]

* **Base-0 linked ARMv7.** The ITCM half opens with a standard ARM vector table
  (`ITCM+0x00`): `reset -> 0xA3EC`, `undef -> 0xA324`, `svc -> 0xA34C`, `pabt -> 0xA374`,
  `dabt -> 0xA39C`, `IRQ -> 0xA4B0`; a `nop` sits at `+0x14` and FIQ is intentionally absent
  (mask ROM keeps FIQ). All targets are ITCM offsets — the core runs with the ITCM visible at
  **local `0x0`**, i.e. the image is linked for the core's own TCM view, not for CA space.
* **Mixed ARM + Thumb-2.** Thumb-2 body between the vector block and `+0xA324` (the
  recovered functions start at `+0x40`; `+0x80`/`+0x90` are the null-write+`udf` panic
  stubs); ARM exception handlers and helpers `+0xA324..+0xA938`; six interworking veneers
  `+0xA938..+0xA968` targeting Thumb entries `0x80`, `0x8E14`, `0x8E24`, `0x8E30`, `0x8E3C`,
  `0x8EA8`.
* **Its own runtime skeleton.** Reset handler (`0xA3EC`) sets per-mode stacks in DTCM-local
  `0x17800/0x17C00/0x18000`, does CP15 c9/c1 setup, then jumps through the tail veneer
  `0xA960 -> 0x8EA8` (Thumb init). Init `0x8EA8` clears the DTCM sentinel at local `0x10070`,
  memsets `0x107B8..0x14408` (`0x3C50` B of DTCM state), runs a CP15 c6 region-programming
  loop from a table at DTCM-local `0x10680`, programs the SoC glue at
  `0x40033024..0x40033048`, re-clears the **0x60-entry event handler table at DTCM-local
  `0x107B8`** (`0x180` B), then initializes the **per-core event controller at `0x4018xxxx`**
  (`0x40180100/04/08`, `0x40181000/1100/1180/1280/1380/1400/1800/1C00`) [V].
* **Its own event path.** IRQ entry `0xA4B0` (ARM) saves the interrupted context and calls
  the Thumb IRQ dispatcher `0x8E48`, which reads the event vector from `0x4018010C` (index
  `< 0x60`), calls the handler through the `0x107B8` table, then runs the deferred dispatch
  `0x8E70`. This mirrors CPU0's `0x40160100`/`0x17D430` dispatcher — the two cores run the
  same *shape* of RTOS-less event loop with different private tables.
* **No copy relationship to CPU0.** Long-n-gram comparison of the ITCM half against the whole
  CPU0 code region: 0 common 48-byte grams, 4 common 32-byte grams (chance overlaps) [V].
* **No strings.** The ITCM half contains no `smac_`/format/symbol strings; all 45 `smac_*`
  names live in the DTCM data half.

### 2.2 The core's local address map [V/I]

The addresses the image builds and stores pin its *own* view — TCM locally at 0, system map
identity:

| local view | what | evidence |
| --- | --- | --- |
| `0x00000..0x0FFFF` | ITCM (code) — image is linked at 0 | vector-table targets are ITCM offsets; veneer table at the end |
| `0x10000..0x17FFF` | DTCM (data) — the 1,900-B DTCM half loads at local `0x10000` | all of the image's data pointers fall in `0x10000..0x17FFF`, exactly the 32-KiB DTCM window: base `0x10000`, handler table `0x107B8`, band objects `0x118B0`, `0x129A8`, `0x13AA0`, init-memset end `0x14408`, param block `0x16400`, per-link block `0x16480`, `0x16800`, stacks `0x17800/0x17C00` (top `0x18000`) |
| `0x40000000+` | device IO identity | decompiled C writes `0x40033xxx`, `0x40034xxx/35xxx`, `0x40036xxx`, `0x4006xxxx`, `0x4010xxxx`, `0x4018xxxx` |
| `0x1000000+` | PKTRAM: plausible (raw constants in range) but **not confirmed** | movw/movt census is heuristic; CPU0/CPU1 share PKTRAM in other lanes [U] |

The system view maps the same pair at **CA `0x400000` / `0x410000`** (vendor memmap regions
`excp_wram` / `excp_smac_dtcm`, readable at BAR0 `0x1C0000` / `0x1D0000`) [V*]. The two views
are consistent: the pair keeps the same 64 KiB relative offset (`0x400000 -> 0x410000`,
local `0x0 -> 0x10000`), which is also why the reset handler's emergency stacks end exactly at
the DTCM top (local `0x18000`).

### 2.3 The DTCM data half, decoded [V]

| DTCM offset (local = +0x10000) | content |
| --- | --- |
| `+0x000..+0x06B` | nine 12-byte hardware descriptors `{device CA, value, 0}`: `0x40034000/14/28/3C <- 0x3A`, `0x40035000/14/28/3C <- 0x3B`, `0x40107000 <- 0x3A` |
| `+0x06C` | count word `0x0F` |
| `+0x070` | sentinel `0xDEADBEEF` — **the only little-endian DEADBEEF in the blob**, and the image's own init clears it (site `0x8EA8`, local `0x10070 = 0`), i.e. the list is consumed |
| `+0x074..+0x0FF` | index/event tables (e.g. `0x8000, 0x224, 0x23C, 0x414, …`; `0x04, 0x17, 0x18, 0x19, …, 0x30, 0x1008, 0x1009, …, 0x1025`; `0x40032000, 0x20`) |
| `+0x100..+0x13F` | 256-byte initial `0/1` flag matrix |
| `+0x140..+0x67B` | **45-entry `smac_*` name table** — 32 `smac_*_isr` + 13 `smac_msg_proc_*` (first `smac_coex_rx_abort_end_5g_isr`, last `smac_tx_exit_2g_isr`); the only place in the whole 928,920-B blob where these names occur |
| `+0x680..+0x72F` | 10-entry 16-byte table consumed by the CP15 c6 programming loop of init `0x8EF8` |
| `+0x730..+0x76B` | retry/backoff growth series `0, 0, 1, 3, 6, 13, 26, 52, 104, 209, 419, 838, 1677, 3355, 6710` |

Parts of this data half are shared verbatim with CPU0 static tables (e.g. the `+0x77..+0xF8`
table mirrors CA `0x103B77+`, and the backoff series also appears at CA `0x105F9D+`) — both
images come from the same vendor build tree [V]. The `0x3A`/`0x3B` field in the register
descriptors is a tag/value whose exact semantics is **[U]** (decode plan P5). The register list, the name table and
the `0x680` table are **DTCM-only** [V].

### 2.4 What the image does — the first function-level facts [V, Ghidra C]

* **Owns the per-link SMAC control block.** Function `ITCM+0x99B8` stores the constant
  `0x16480` (DTCM-local = CA `0x416480`) as the band object's link-block pointer, **clears
  `0x2DC` B at `0x16480`**, and writes the link-entry payload-slot pointers of both
  `0x118`-B link entries (`base+0x4C/5C/6C/7C/8C/9C/AC`, `+0xFC`, `+0x100`, and the second
  entry at each `+0x118`: `+0x164/174/184/194/1A4/1B4/1C4/1D4/214/218`), plus the second
  entry pointer (`base+0x118`) and the block end (`base+0x230`) into the band object. This is
  exactly the field map the `wifi-5g-tbtt` lane published for CA `0x416480` — but its
  **writer side** is here, in the second image.
* **Consumes the host parameter block** at `0x16400` (CA `0x416400`): reads its byte `+0x20`,
  writes the `+0x10..+0x1F` bytes and `+0xC` words, sets `+0x20 = 1`, and clears the DTCM
  sentinel `0x70`; this is the block boot wrote from the host custom data (see §3).
* **Per-band/per-channel state**: the decompiled code indexes band objects at
  DTCM-local `0x118B0` with stride `0x35C` (135 references), and uses `0x129A8` (19),
  `0x13AA0` (20), `0x10078` (5), `0x1076C`, `0x14408` (init memset end).
* **Hardware programming**: the recovered C writes/reads MAC-side device blocks —
  `0x40033xxx` (SoC glue), `0x40034xxx`/`0x40035xxx` (the same blocks the DTCM register list
  names), `0x40036xxx`, `0x4006xxxx` (descriptor/DMA side), `0x4010xxxx`, and the `0x4018xxxx`
  event controller. It writes TX/RX descriptor pointer arrays per user (16 entries, stride
  `0x40`) into device space and stages descriptor pointers into DTCM structures.
  (The committed tool prints the movw/movt census; note the census is a *pairing heuristic* —
  the DTCM-local hits quoted above are confirmed independently in the decompiled C.)

---

## 3. The CPU0 → second-core hand-off (boot/loader decode)

**Entry A loads the second image and then wipes its source** — CA `0x46970..0x46D94` [V]:

1. reads the **platform-custom block at CA `0x1B2800`** (literal at CA `0x46A78`; the device
   INI's `firmware_plat_custom_*`); custom words `+4/+8` and `+0xC/+0x10` are the two
   `{source CA, length}` pairs;
2. range-checks `lenA+lenB < 0x1BF000`, then `safe_copy(0x400000, cap 0xC000, src, len)` and
   `safe_copy(0x410000, cap 0x8000, src, len)` via the checked wrapper CA `0xC1E44`
   (memcpy CA `0x1036AC`);
3. `memset(0x416400, 0, 0x80)` and `*(u32*)0x416400 = custom_plat[0]` — the SMAC parameter
   block;
4. BSS clear `0x117C00..0x1ADDE0` (CA `0x46D86`) and PKTRAM clear `0x1000000..0x10E0000`
   (CA `0x46D9C`) — **the blade source bytes are zeroed here, after the copies**;
5. handshake page CA `0x1BF000` `{+0=0, +C=0xABCD}`, wake doorbell CA `0x40161F00` = `0x20000`
   (target core 1), then poll `+8 == 2` — the mask-ROM release path writes the 2 [V* from
   `wifi-s1-cpu1`, code mechanism re-derived].

The copy **sources and lengths are host-supplied** (the device INI values). The CPU0 image
cannot locate the tail by itself: its literal census contains **no** word equal to
`0x117BC4`, `0x12252C` or `0x122C98` [V]. The CPU0 image does reference the *SMAC DTCM data*
it shares at runtime — CA `0x416400` (param block), `0x416480` (per-link table, 4 sites),
`0x4166B0`, `0x416800` (descriptor state) — i.e. the inter-core contract is **shared DTCM**,
with CPU0 staging descriptors and the SMAC side consuming them [V; consistent with the
`wifi-5g-tbtt` field map].

The two TCM windows are mapped in CPU0's MPU/region table (CA `0x106134`): entries for
`0x400000` (attrs `0xC01F`/`0x110C`) and `0x410000` (attrs `0x1D`/`0x110C`) [V].

**Vendor naming that ties this to "SMAC":** `hi5622v100_plat.ko`'s region table names
CA `0x400000` `excp_wram` and CA `0x410000` **`excp_smac_dtcm`**; its exception strings
include **`EXCP_HEARTBT_TIMEOUT(SMAC)`** and `SMAC` [V, strings/region table in place]. So the
second core's data TCM is, in the vendor's own words, the SMAC DTCM.

---

## 4. Falsification: there is no third image / microcode / compressed payload

Each check is reproducible with `tools/smac_hunt.py scan` (`evidence/scan.txt`) [V]:

| check | result |
| --- | --- |
| ELF / gzip / bzip2 / zstd / PNG / tar container magics | 0 occurrences |
| maximum 4 KiB entropy | 7.323 at CA `0xFC600` — dense code; encrypted/compressed data would sit ≈7.9–8.0 |
| vector-table runs (`ldr pc,[pc,#…]` ≥2 words) | only the ITCM image start (CA `0x117BC4`, 5-word run + its 2-word tail) and one 2-word false positive inside CPU0 code |
| interworking veneer words (`0xE51FF004`) | 11 total: 5 in CPU0's code tail (CA `0x103B40..0x103B70`) + 6 in the ITCM tail — no third veneer table |
| whole-file accounting | 9 regions tile all 928,920 B; the 6 zero runs ≥ `0x200` B are alignment padding only |
| CPU0 literals equal to the tail source CAs | 0 for `0x117BC4`, `0x12252C`, `0x122C98` |
| `DEADBEEF` occurrences | exactly 1 (the SMAC DTCM sentinel); no second sentinel/descriptor block |
| `smac_*` names outside the DTCM half | none (`smac_tbtt_2g_isr` occurs exactly once, at file `0xE29FC`, inside the DTCM half) |
| the four host-custom segments (`itcm/dtcm/plat_custom/wifi_custom`) | the two custom blocks are at CA `0x1B2800`/`0x1B2860`, **above EOF** — host-written WRAM, not file content; only the two TCM halves are in-file |

The last item closes the "loadable overlays" hypothesis: the only loadable segments the
firmware knows about are the two TCM halves; the custom blocks are boot-time host input.

---

## 5. INI cross-check — which load map is real

There are **two different boundary blocks** in the shipped INI pair, and only one describes
this file (`evidence/ini.txt`):

| key | `cfg_device_hisi.ini` (device, build-written) | `cfg_hi5622v100_hisi.ini` (host/board SDK) |
| --- | --- | --- |
| itcm src / len | `0x117BC4` / `0xA968` | `0xF009C` / `0xADD0` |
| dtcm src / len | `0x12252C` / `0x76C` | `0xFAE6C` / `0x1098` |
| plat custom | `0x1B2800` / `0x60` | `0x1B2800` / `0x10` ("custom") |
| wifi custom | `0x1B2860` / `0x9A8` | — |

* The **device INI tiles the pinned blob exactly**: `0x117BC4 + 0xA968 = 0x12252C`,
  `+ 0x76C = 0x122C98` = EOF CA, and its source values are the file offsets the boot copy
  consumes [V]. It is authoritative (the boot code's contract and the file agree byte-exactly).
* The **host INI block is stale** — an SDK template for a different firmware build:
  under the same CA convention its values would address file `0xB009C..0xBAE6C` /
  `0xBAE6C..0xBBF04`, i.e. inside the CPU0 code/name regions, and its lengths differ by
  `0x468` / `0x92C` from the device INI [V]. It must not be used as this image's load map.
  (The 2.4.15 and 2.5.24 rootfs copies carry identical values for these keys, so this is not a
  version skew between the two rootfss — it is a stale SDK default.)

**Red-herring correction:** a reading that treats the host INI values as "CA, so file offset =
CA − 0x40000" produces two ranges inside the CPU0 image; those are not image boundaries. The
correct in-file boundaries come only from the device INI and are confirmed by the boot copy
code and by the ITCM vector table.

---

## 6. Corrections / re-grades to prior lanes

1. **`wifi-fw-runtime` §0/§1.1** described the ITCM/DTCM tail as *"two relocatable blade images
   … the main image's parts"* and the image as *"a single-loaded bare-metal ARMv7 image for the
   Wi-Fi chip's embedded core(s)"*. The map is right; the ownership is not: the two halves are
   a **separate base-0 image with its own vector table, handler table, event controller and
   stack discipline**, executed by the second core. "Single image" holds only for CPU0.
2. **`wifi-firmware-re` §1.8** placed a *"register-init table of `{device CA, value, 0}` triplets
   … at the end of the file"*. That table is the head of the **DTCM data half** at file
   `0xE252C` (their listing is off by 8; the table is not part of the CPU0 image and not the
   CPU0 build's end).
3. **`wifi-5g-tbtt` / `wifi-fw-macair`** concluded that the per-link block CA `0x416480` is
   consumed by the **SMAC hard-MAC only**, that no firmware reader exists (literal scans for
   `0x00416480` / `0x01416480`), and that the remaining gate is a *"documentation-only,
   hardware ceiling"*. The scan was of the **wrong address view**: the second image addresses
   its DTCM locally (base `0x10000`), so the table appears as `0x16480` (built by `movw/movt`)
   and the image **clears and wires that exact block** at `ITCM+0x99B8` [V, two independent
   decodes]. The beacon chain may still be gated in the silicon, but that must now be shown
   *after* the SMAC image is decoded — not assumed from the CPU0 image alone.
4. **`wifi-s1-cpu1`** ("FIRMWARE.bin is a two-image container") is **confirmed** [V] and
   extended: the secondary image is the **SMAC core's** firmware (name table + vendor region
   name), its local TCM map is `ITCM 0x0 / DTCM 0x10000`, and it is the owner/initializer of
   the shared SMAC DTCM structures (`0x416400` parameter block, `0x416480` link block).

---

## 7. What this changes for the project

* The "SMAC hard-MAC" is **not a pure black box**: it has a CPU image in the same blob, and
  the project has already decoded the CPU0 side's half of the shared-DTCM contract. The
  remaining 5G/TBTT unknown is now a bounded static problem on a 43,368-B image.
* The reverse-engineering frontier moves from *"host register we cannot see"* to *"SMAC
  firmware path from the per-link block to the MAC fetch"* — which is decodable offline and
  then testable with the existing read-only TCM windows (BAR0 `0x1C0000`/`0x1D0000`) and
  shared-DTCM reads.
* It also explains why the CPU0-only patch lanes plateaued: they can stage the DTCM
  descriptors, but the consumer/transmitter side is the second core's firmware and the MAC
  engines it programs.

---

## 8. Decode plan for the second image

**Goal:** decide (i) whether the per-link/TBTT fetch is executed by SMAC firmware or by
hardware, (ii) how host H2D messages reach the `smac_msg_proc_*` handlers, (iii) which device
blocks the SMAC programs (the register-init lists' semantics).

**Setup (already proven here).** Extract the two halves to a local scratch dir and run Ghidra
12.2 with a raw base-0 import; seed the mode context from the vector/veneer table, create
functions at the seeded entries, then let analysis grow the call graph:

```bash
# scratch, local only (never commit the slice)
python - <<'EOF'
d=open('/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin','rb').read()
open('/home/shibbityshwab/smachunt/itcm_blade.bin','wb').write(d[0xD7BC4:0xD7BC4+0xA968])
open('/home/shibbityshwab/smachunt/dtcm_blade.bin','wb').write(d[0xE252C:0xE252C+0x76C])
EOF
ghidra-headless /home/shibbityshwab/smachunt/ghidra proj \
  -import /home/shibbityshwab/smachunt/itcm_blade.bin \
  -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x0 \
  -scriptPath opensource/docs/incoming/wifi-smac-hunt/tools/ghidra:<repo>/tools/ghidra \
  -postScript SeedEntries.java <entry list>
# then -process the same project with DumpFuncs.java (268 functions recovered in the pilot)
```

Entry list: ARM `0xA3EC, 0xA324, 0xA34C, 0xA374, 0xA39C, 0xA4B0, 0xA4E4, 0xA4F8`; Thumb
`0x80, 0x9A, 0x120C, 0x8E14, 0x8E24, 0x8E30, 0x8E3C, 0x8E48, 0x8E70, 0x8E8E, 0x8EA8`; plus the
six veneer targets. `smac_hunt.py itcm` prints this list and the movw/movt census.

**P1 — core skeleton.** Confirm the reset/init path (`0xA3EC -> 0x8EA8 -> 0x8EF8`) and the
IRQ path (`0xA4B0 -> 0x8E48 -> 0x107B8[idx] -> deferred 0x8E70`); enumerate the 0x60 handler
slots and which static writers populate DTCM `0x107B8` (`0x9ACC` and friends) — that is the
SMAC event map.
**P2 — the shared-DTCM contract.** Follow `0x99B8`'s callees and the two band objects at
DTCM `0x118B0` (stride `0x35C`); map every read of the per-link block (`0x16480`) fields,
especially the beacon pointer slot `+0x48` and the interval stamp `+0x116` that the TBTT lane
documented; goal: find the code that consumes the staged beacon descriptor, or prove the
block is written only for hardware.
**P3 — H2D routing.** Locate the 13 `smac_msg_proc_*` handlers (name table gives the
namespace; the handler addresses will be 0x107B8-class table entries or a second table) and
the path that forwards a CPU0 H2D message into them; this closes the "wire ids unknown" item
of `wifi-h2d-inject`.
**P4 — TBTT/beacon.** Xrefs from DTCM `0x16480`/`0x16800` and the `0x4018` event ids
(`0x1008..0x1025` in the DTCM table) to the ARM fast handlers at `0xA324..0xA938`; identify
the SMAC TBTT ISR path. This decides the "SMAC hard-MAC fetch" question.
**P5 — register lists.** Decode the nine `{device CA, value, 0}` descriptors and the CP15 c6
table at DTCM `0x680`; identify their consumers (the code around `ITCM+0x680` and the helper
`ITCM+0x948` already reads device regs `0x400340A0`/`0x400350A0` and indexes the DTCM
`0x10000` descriptor table).
**P6 — timers/backoff.** The `0x730` growth series and the common-timer path
(`smac_common_timer_*_isr`) — map to the SMAC timer/backoff logic.
**P7 — runtime validation (read-only; for the Lead's attended session).** On a live boot read
BAR0 `0x1C0000` (ITCM) and `0x1D0000` (SMAC DTCM) and check: DTCM offset `0x70` sentinel = 0
(init ran), DTCM `0x7B8` handler table populated, `0x16480` block cleared/wired, and the
per-band object at `0x118B0` — these are pure reads inside an enabled BAR0 viewport, no
device writes. (No router contact was made by this lane.)

---

## 9. Evidence table

| # | claim | method | grade |
| ---: | --- | --- | --- |
| C1 | file = CPU0 image `0x40000..0x117BC3` + ITCM code 43,368 B + DTCM data 1,900 B; accounting 100 % | region map + tool `map`; `evidence/map.txt` | [V] |
| C2 | the ITCM half is a standalone base-0 ARMv7 image (own vectors, Thumb body, ARM handlers, veneer table, 268 functions) | capstone + Ghidra raw import at base 0; `evidence/itcm.txt` | [V] |
| C3 | the DTCM half is that core's initialized data (register descriptors, 45-name `smac_*` table, CP15 c6 table, backoff series) | `evidence/dtcm.txt` | [V] |
| C4 | the `smac_*` ISR/H2D-handler names exist only in the DTCM half — they name the second core's functions | whole-blob string ownership scan; `evidence/scan.txt` | [V] |
| C5 | CPU0 loads both halves into TCM from host-supplied bounds (custom block CA `0x1B2800`), then BSS-clears the source | entry A disassembly CA `0x46D3A..0x46D94`; tool `ini` | [V] |
| C6 | CPU0 has no literal reference to the tail source CAs and does not execute the second image | literal census; `evidence/scan.txt` | [V] |
| C7 | the second image addresses its DTCM at local `0x10000` and initializes the per-link SMAC block at `0x16480` (=CA `0x416480`), incl. `0x2DC`-B clear and the nine message-slot pointers | movw/movt census + Ghidra C `FUN_000099b8`; §2.4 | [V] |
| C8 | no third image / microcode / container / compressed payload exists | magic/entropy/vector/veneer scans; region accounting; `evidence/scan.txt` | [V] |
| C9 | the device INI load map is authoritative and tiles EOF; the host INI block is a stale template | `evidence/ini.txt` | [V] |
| C10 | the second core is the vendor's "SMAC" side (region `excp_smac_dtcm`, `EXCP_HEARTBT_TIMEOUT(SMAC)`) | plat.ko region table/strings in place; DTCM name ownership | [V] |
| C11 | the per-link descriptor consumer is the SMAC firmware and/or the MAC hardware it programs — **open** | C7 + TBTT lane's hardware reading; not yet decided | [U] |
| C12 | the TBTT/macair "documentation-only ceiling" is not established until C11 is decoded | C7/C11 | [I] |

---

## 10. Reproduction

```bash
PY=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2/.provision-venv/bin/python
T=opensource/docs/incoming/wifi-smac-hunt/tools/smac_hunt.py

$PY $T map       # the nine-region map, accounting, zero-run audit
$PY $T itcm      # second-image vectors, veneers, entry points, address-view census
$PY $T dtcm      # second-image data structures (register list, 45-name table, tables)
$PY $T scan      # container/entropy/vector/veneer/ownership falsification scans
$PY $T ini       # device vs host INI load maps vs this blob
$PY $T selftest  # 36/36 PASS

# regenerate this lane's evidence/
for c in map itcm dtcm scan ini selftest; do $PY $T $c > evidence/$c.txt; done
```

The tool reads `HI5622_FW` (default: the pinned local blob) in place and prints derived
annotation only. No device contact; the runtime rows (P7) are for an attended, read-only
session and were not performed by this lane.

*No vendor binary, firmware byte, calibration value, secret or router datum is included in
this lane; only derived addresses, offsets, sizes, structure and disassembly facts.*
