# MASTER REVERSAL REFERENCE - Cudy WR3000 v2.0 (HiSilicon luofu, board R116)

**What this is.** The single comprehensive reference for everything reversed in this project: the
SoC and its blocks, the closed Wi-Fi firmware, the clean-room host driver we built, the vendor
stack we decoded as the specification, the boundaries that are hardware-only, the artifact/pin
index, and an honest statement of what "fully reversed" would still require.

**Status of this document.** Host-only synthesis, written 2026-11-28 (host clock; the repo-ledger
tail is clock-skewed - see [the audit](../audit/AUDIT.md) §5). It touches no router, no register,
no UART, no flash, no network. It consolidates the committed record only. No vendor binary, object
file, firmware byte, calibration value, per-unit MAC/serial or secret appears here - only decode
results (addresses, message ids, offsets, hashes, sizes, structure). That is the project's
publication rule ([PUBLISH.md](../../../../PUBLISH.md), [AGENTS.md](../../../../AGENTS.md)).

**Authority order.** The newest appended `mem-entries.md` entry wins over any older claim; then
[STATUS.md](../../../../STATUS.md) §4 (the only live state page); then the lane documents. This
document is a *capstone*, not a status page: it says what is decoded and proven, and where the
record disagrees with itself it says so (§7.4). Physical invariants:
[BENCH-FACTS.md](../../../../BENCH-FACTS.md). Live state: [STATUS.md](../../../../STATUS.md).

**Evidence grading** (project convention, defined in
[REVERSAL-REPORT.md](../../../../REVERSAL-REPORT.md) §1.2):

| marker | meaning |
| --- | --- |
| **[V]** | verified from a named committed doc/artifact or a dated ledger entry, reproducible host-side from the named path; when the backing artifact is local-only (gitignored) the text says so |
| **[V\*]** | device-measured by an attended bench lane and cited in the record |
| **[I]** | inferred/planned: follows from [V] evidence but not directly measured |
| **[U]** | unknown/unmeasured: must be closed by an attended measurement |
| **[X]** | externally blocked (vendor GPL source, missing hardware dependency, owner decision) |

**The two tracks** (kept separate on purpose, [AGENTS.md](../../../../AGENTS.md)):
1. **Bench reversal** - our kernel + our drivers + our userspace on this unit
   ([PLAN-FULL-REVERSAL.md](../../../../PLAN-FULL-REVERSAL.md), §1-§3 here).
2. **Upstream submission** - own OpenWrt target, DTS, image recipe, driver series
   ([ROADMAP-OPENWRT.md](../../ROADMAP-OPENWRT.md), §6.5 here). **Not on track** as a
   submission: no target PR, no reviewed DTS, no executed install, no Wi-Fi answer. Bench gates are
   not upstream progress.

---

## 0. The project in one page

**The board.** Cudy WR3000 v2.0, HiSilicon "luofu" v2-class design, board R116: **Hi5671YV200**
SoC (2x Cortex-A9), **Hi5622v100** Wi-Fi over PCIe, 128 MB NAND, 128 MB DDR3, stock OpenWrt
22.03.6 on kernel 5.10.201. The retail label may say WR3000 *v1*; that label is not a hardware
identity and a MediaTek MT7981 v1 image cannot boot this board
([HARDWARE-IDENTITY.md](../../../../HARDWARE-IDENTITY.md)).

**What was achieved.** A clean-room 6.18 kernel and Wi-Fi driver stack that boots this board,
enumerates both Wi-Fi endpoints, boots the closed firmware from the host, speaks its HCC message
protocol full-duplex, registers a real cfg80211 wiphy and netdevs, runs the vendor firmware's
AP-start sequence, puts a **2.4 GHz AP on air with a beacon and 802.11ax (HE) IEs**, receives
client frames from the MAC, delivers management frames to `cfg80211_rx_mgmt`, writes the
unicast-admission machinery from the host, and stages/arms the **5 GHz** beacon descriptor to the
last gate. All of it is documented lane by lane; the artifact layer was re-hashed with zero
mismatches and nine lane KATs reproduced their claimed counts ([audit](../audit/AUDIT.md)).

**What remains.** Decoding stops at **hardware boundaries** the host cannot reach: the SMAC
hard-MAC's receive-admission comparator (2.4 GHz unicast auth) and its beacon-descriptor
fetch/TBTT engine (5 GHz on-air emission); plus the PHY/RF blob, the wired switch/packet-engine
bring-up, and the vendor source. "Fully reversed" in the strongest sense - every vendor
instruction and register understood and re-implementable - is **not** achieved; the honest
state is "every host-reachable link decoded and proven; the residual is inside the SMAC/PHY
hardware and the closed vendor source" (§7).

**The route map of this repository** (read in this order for a cold start):

| step | file |
| --- | --- |
| physical invariants (never violate) | [BENCH-FACTS.md](../../../../BENCH-FACTS.md) |
| live state / next action | [STATUS.md](../../../../STATUS.md) §4 |
| procedure | [RUNBOOK.md](../../../../RUNBOOK.md) |
| rules that cost fires | [LESSONS.md](../../../../LESSONS.md) |
| RE tooling (Ghidra headless = 36 s firmware decompiler dump; rizin) | [TOOLING.md](../../../../TOOLING.md) |
| claim -> artifact -> regeneration | [EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md) |
| the prior consolidated synthesis (2026-11-18/21) | [REVERSAL-REPORT.md](../../../../REVERSAL-REPORT.md) |
| the campaign record (Wi-Fi, 2026-11-27..29) | [campaign-summary](../campaign-summary/README.md) |
| claim audit / record defects | [audit](../audit/AUDIT.md) |
| every lane, one line each | [LANE-INDEX](../LANE-INDEX.md) |
| **this document** | the master reference |

---

## 1. The hardware

### 1.1 Identity and platform family

| item | value | evidence |
| --- | --- | --- |
| Board | Cudy WR3000 v2.0, HiSilicon luofu v2-class, board **R116**; enclosure label may say v1 - not a reliable identifier | [V] [HARDWARE-IDENTITY.md](../../../../HARDWARE-IDENTITY.md) |
| SoC | **Hi5671YV200** (also written Hi5671Y), 2x ARM Cortex-A9 (ARMv7-A), platform string `hsan luofu`, DT compatible `hsan-luofu` | [V] [HARDWARE-IDENTITY.md](../../../../HARDWARE-IDENTITY.md); [TARGET-DESIGN.md](../../TARGET-DESIGN.md) §2 |
| RAM | 128 MB DDR3; vendor DT `memory@80500000` reg `<0x80500000 0x7b00000>` | [V] [TARGET-DESIGN.md](../../TARGET-DESIGN.md) §2 |
| NAND | 128 MB, ESMT **F50L1G41LC**: 2048 B pages, 64 B OOB, 128 KiB erase blocks; FMC controller `0x10a20000` + 1 MiB window `0x1c000000` | [V] [REVERSAL-REPORT.md](../../../../REVERSAL-REPORT.md) §2.1; [phase53-write-path-proof.md](../../phase53-write-path-proof.md) |
| Wi-Fi | **Hi5622v100** over PCIe: two endpoints `59e7:0005`, BAR0 16 MB / BAR2 16 KB / BAR4 8 MB each, MSI count 1, IRQ 207/209; vendor modules `hi5622v100_wifi.ko` (3,564,728 B) + `hi5622v100_plat.ko`, closed `FIRMWARE.bin` 928,920 B | [V] [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §1, §3 |
| Bootloader | **U-Boot 2022.07 for luofu**, accepts only FIP packages (`bootcmd=mtd read kernel${bootflag} ${loadaddr}; bootfip ${loadaddr}`); the U-Boot prompt is unreachable (UART host->router TX dead) | [V] [BENCH-FACTS.md](../../../../BENCH-FACTS.md) §5 |
| Stock software | OpenWrt **22.03.6**, vendor target `hisilicon/luofu`, kernel **5.10.201**, 58 vendor modules under `/lib/hisilicon/ko` all declaring `license=GPL`, arch `arm_cortex-a9`/musl | [V] [GPL-REQUEST.md](../../GPL-REQUEST.md); [EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md) |
| Same-family boards (reference only) | Jeton AX3000 Core, V-SOL HG5013-4G (`wrt_hg5013_4g_h2`); Triductor TR6560 BSP is the same silicon family under `triductor,tr6560` naming, this unit's tree is `hsan-luofu` | [V] [HARDWARE-IDENTITY.md](../../../../HARDWARE-IDENTITY.md) |

### 1.2 MMIO landmarks (orientation map)

| block | window / fact | evidence |
| --- | --- | --- |
| SYSCTRL / A/B selector | `0x10100000`; selector cell `0x10100C08` (low byte selects the boot pair) | [V] [SELECTOR-0x21.md](../../SELECTOR-0x21.md) §1; patch `017` |
| CRG clock/reset | `0x14880000`; shared page modelled as one syscon+simple-mfd; **reset class is active-low** (measured `0x14880034 = 0x000ff309` with both RCs up) | [V] [REVERSAL-REPORT.md](../../../../REVERSAL-REPORT.md) §2.3; patches `004`/`014` |
| FMC (SPI-NAND) | `0x10a20000` + 1 MiB window `0x1c000000` | [V] [TARGET-DESIGN.md](../../TARGET-DESIGN.md) §2 |
| PIE packet engine | `0x10a70000-0x10a7ffff` (64 KiB), board `hwver = <0x250>` selects the v250 ops table | [V] [PIE-DATAPATH.md](../../PIE-DATAPATH.md) §3 |
| LSW switch | 15 x 512 KiB MMIO windows through a synthetic 256-slot `{base,iomem,size}` module-id table; queue/flow DDR regions are not MMIO | [V] [LSW-SPEC.md](../../LSW-SPEC.md) §5 |
| GEMAC / MDIO | `eth2` = `0x14480000` with PHY `mdio0:04`; vendor map `14380000->phy2, 14400000->phy3, 14480000->phy4, 14500000->phy5` | [V] [ETHERNET-BRINGUP-FRAMING.md](../../ETHERNET-BRINGUP-FRAMING.md) §2 |
| PCIe | two DWC-based root complexes; RC misc window is write/never-read; unaligned/sub-word DBI accesses are a panic class | [V] [TARGET-DESIGN.md](../../TARGET-DESIGN.md) §8.2 |
| pinctrl / thermal | pinctrl `0x14900100`/`0x14940000`; thermal sensor `0x14900500` (hwver 3) | [V] [REMAINING-DRIVERS.md](../../REMAINING-DRIVERS.md) §2, §3 |
| Wi-Fi endpoint windows | EP0 alias `0x403b8000` (our image) vs stock EP1 `0x583b8000`; ETE window `0x403f2000` vs stock `0x583f2000` - same on-chip registers | [V] [BENCH-FACTS.md](../../../../BENCH-FACTS.md) §7 |

**Address conventions** used throughout the Wi-Fi decode (project-wide):
- device IO <-> host BAR0: `BAR0 = 0x3B8000 + (CA - 0x40000000)` [region 3];
- firmware CPU <-> host BAR0: `BAR0 = 0x6B8000 + CPU` [region 5];
- firmware image: **CA = file offset + 0x40000**; host upload `0x1240000 + file`;
  firmware RAM phys `= 0x40000000 + 0x6B8000 + CA`; PKTRAM phys `= 0x40000000 + 0x1D8000 +
  (CA - 0x01000000)`;
- image span CPU `0x40000..0x122C98`, stack `0x1BCE54`, heap `0x117C00..0x17DFxx`.
Evidence: [wifi-rom-flow/REPORT.md](../wifi-rom-flow/REPORT.md) §1; [wifi-rx-fault](../wifi-rx-fault/README.md)
address block; [wifi-hcc-core/REPORT.md](../wifi-hcc-core/REPORT.md).

### 1.3 Flash layout and the boot chain

**Stock partition map (128 MB NAND)** [V] [REVERSAL-REPORT.md](../../../../REVERSAL-REPORT.md) §2.3:

| # | label | offset | size | # | label | offset | size |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | esbc | 0x0 | 0x40000 | 9 | log | 0x900000 | 0x440000 |
| 1 | uboota | 0x40000 | 0x100000 | 10 | pstore | 0xd40000 | 0x40000 |
| 2 | ubootb | 0x140000 | 0x100000 | 11 | **kernela** | 0xd80000 | 0x840000 |
| 3 | enva | 0x240000 | 0x40000 | 12 | **kernelb** | 0x15c0000 | 0x840000 |
| 4 | envb | 0x280000 | 0x40000 | 13 | **rootfsa** | 0x1e00000 | 0x1740000 |
| 5 | fac | 0x2c0000 | 0x200000 | 14 | **rootfsb** | 0x3540000 | 0x1740000 |
| 6 | bdinfo | 0x4c0000 | 0x40000 | 15 | **rootfs_data** (JFFS2 overlay) | 0x4c80000 | 0x1600000 |
| 7 | cfga | 0x500000 | 0x200000 | 16 | upgrade | 0x6280000 | 0x1d80000 |
| 8 | cfgb | 0x700000 | 0x200000 | | | | |

Kernel slots 8,650,752 B each; rootfs slots 24,379,392 B each; rootfs is a static UBI volume named
`squashfs`; `rootfs_data` is the JFFS2 overlay; the lab 5.10 DTS added an 18th scratch partition
inside `upgrade` (bench instrument only, never upstream).

**The FIP boot gate, decoded** [V] [TRAILER-FORMAT.md](../../../target-skeleton/docs/TRAILER-FORMAT.md)
§2-§7; [REVERSAL-REPORT.md](../../../../REVERSAL-REPORT.md) §2.4:

1. uImage magic `0x27051956`, ARM arch, nonzero `ih_size`; the uImage hcrc/dcrc are **not** checked
   on this path, and `ih_load`/`ih_ep` are printed but never compared.
2. `base_dtb = image + 0x40 + ih_size`; the applier must return 0 or `boot apply overlay fail`.
3. The applier reads a gate word at `base_dtb + base_totalsize` that must equal **`0xd7b7ab1e`**;
   container <= 8 MiB, overlays <= 64, three hard-coded `32` fields; each overlay is matched on
   `vendor_id` (env `vendorid`, stock `hsan`) + `compatible`/`board_id` against an 11-row family
   table + the board strap; the first match is applied with libfdt; later entries ignored.
4. Slice shape: `uImage (0x40) | kernel payload | trailer`; trailer = vendor base DTB (31,220 B)
   + 96-byte descriptor (32-B header + 2 x 32-B entries) + overlay0 (4,592 B, board_id 0) +
   overlay1 (4,920 B, board_id 3, adds `model = "hsan luofu/R116"`). Vendor containers are
   40,828 B (2.4.15) and 40,968 B (2.5.24); the lab artifact is **40,732 B** = first 40,732 B of
   the 2.4.15 container (the missing 96 B are padding inside the last overlay; both sizes have
   booted).
5. A byte-exact generator exists (`fip-slice.py make-trailer`) and reproduces both vendor
   containers byte-for-byte; **one attended boot of a novel generated trailer is still owed** [U].

**Slot selection and handover** [V] [SELECTOR-0x21.md](../../SELECTOR-0x21.md) §0:

- The pair is chosen by the U-Boot **env `bootflag`** (`a`/`b`), not by the cell. The SYSCTRL cell
  `0x10100C08` is the loader's **failure record**: `bootfip` writes the *opposite* pair's low byte
  on every boot; a boot that reaches userspace must be re-recorded (vendor `boot_done`, our
  `luofu-pair-record`), otherwise the *next* boot flips slots.
- Measured values: `0x10` = A pair, `0x11` = B pair, `0x00` = uninitialised (true power-on clears
  it), `0x21` = the project's bench manual-B handover value (vendor writes only `0x10`/`0x11`;
  `0x21` never persists and is normalised on the next boot). The whole-cell low-byte RMW is decoded;
  the upper 24 bits read zero on this board [U for their meaning].
- Recovery is physical: power-off, hold RESET through the counter (`RESET button is pressed for:
  0/1/2 second(s)` -> `Resetting...` -> `recovery button press`) then TFTP `recovery.bin`. The
  recovery image is the ordinary vendor sysupgrade package (RSA-2048 signed; a custom recovery.bin
  is impossible without the vendor key) and it writes **both A/B pairs** and erases `rootfs_data`
  ([loader-re/REPORT.md](../loader-re/REPORT.md) §0).
- Our image's cmdline hardcodes `ubi.mtd=rootfsb`, so it may only be written to pair B. The
  installed image on pair B today is the self-contained image #1 (§3.4); pair A is stock 2.5.24.

### 1.4 The Wi-Fi MAC/PHY (Hi5622v100)

**What the block is.** Two PCIe endpoints, one per radio, both `59e7:0005` / class `0x028000` /
subsystem vendor `0x19e5`. The 24 MB MMIO window per radio (BAR0 16 MB + BAR2 16 KB + BAR4 8 MB)
is the driver-visible surface. The MAC/PHY is driven by a vendor-owned stack inside
`hi5622v100_wifi.ko` (3,564,728 B, `vermagic=5.10.201`, `license=GPL`); the closed **928,920 B**
firmware runs on the chip's own CPU; `hi5622v100_plat.ko` is the PCIe/platform glue.
[V] [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md); [PORT-SURFACE.md](../../PORT-SURFACE.md).

**What is decoded** (all [V] docs + hardware-verified where marked):

| area | decoded | evidence |
| --- | --- | --- |
| PCIe enumeration | endpoints, BARs, MSI, iATU six-viewport map, RC link training, LTSSM `0x11`; two RC drivers (stock EP1 `0x583b8000`, ours EP0 `0x403b8000`, same registers) | [pcie-seq/](../pcie-seq/); [BENCH-FACTS.md](../../../../BENCH-FACTS.md) §7 |
| The board-side bring-up trick | the two RC links only train after **SoC GPIO0 pins 20/21/28** are driven low 20 ms then high 100 ms before the RC clock is enabled (the "endpoint reset pulse", GP1); a devicetree `wifi-pcie-hog` alone is sufficient and upstream-shaped | [V\*] [STATUS.md](../../../../STATUS.md) §3c; patch `013a`; W26a/W27b |
| Firmware boot handshake | mask-ROM S0/S1, release write `0x5A5A` -> CA `0x40000108`, gate `0xCEED` at CA `0x4000010C` (the image service path wants `0xCECE` - the host must not write that during boot), CPU0/CPU1 entries, golden page `0x86807FEF/7/2/0xABCD`, state `0x118B60 = 1` | [wifi-rom-dump/REPORT.md](../wifi-rom-dump/REPORT.md) |
| Readiness protocol | chip-group-4 id1 "platform ready" (<= 2.0 s) then id2 "DEVICE READY" (<= 20 s, payload `0x01060850`, 100-byte per-core record); the `0xcece`-gated announce routine is not the ready sender | [wifi-fw-ready-gate/REPORT.md](../wifi-fw-ready-gate/REPORT.md) |
| ETE engine | DR/SR channel registers, ring geometry, the firmware-side send trigger `CPU 0xC625A`; the host cannot author the device-ETE status/send words; the D2H path is readable **directly** through BAR0 (the working receive path) | [wifi-ete-engine/REPORT.md](../wifi-ete-engine/REPORT.md); [wifi-d2h-direct](../wifi-d2h-direct/README.md) |
| RF / PHY programming | the per-band RF image (mode 3 on band-1 context; `R+0x3A8 = 0x01800060`, `R+0x3AC = 0x03E6138A`), the P/O/R chain, the 0xF7 descriptor table (pool "US"+02, rec1 valid bit armed), the `0x01F7` frame/field-B dispatch, the v250 PHY table at CPU `0x1059C0`, `wifi_block.bin` 2,472 B (618-word vendor PHY/custom block), TRX enable triplet `0x4010E150/54/58 = 0x33/0xFF/0xFF` (open) | [V\*] [STATUS.md](../../../../STATUS.md) §3n; [wifi-fw-rf-programme/](../wifi-fw-rf-programme/README.md); [wifi-fw-rf-descriptor/](../wifi-fw-rf-descriptor/README.md); [wifi-fw-desc-pool](../wifi-fw-desc-pool/README.md); [wifi-fw-desc-table](../wifi-fw-desc-table/README.md) |
| Calibration | the vendor `alg` command surface (414 entries: 189 getters / 225 setters, 237 cfg ids), the snapshot/restore toolkit with `MANIFEST.sha256`, the live calibration values (2g/5g power params, xo ppm `0x00006060`, etc.), the per-channel/per-rate power tables in the INI | [V] [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §5-§7, §12-§14; `tools/wifi-cal-*.sh` |
| RF/regulatory data | `cfg_hi5622v100_hisi.ini` 32 KB, 3 sections (`[HOST_WIFI_NORMAL]` ~186 keys, `[HOST_WIFI_PWR_LIMIT_LU]` 186 keys, `[CUSTOM_REGDOMAIN_CFG]` 16 keys); the shipped board build marker; two power tables and the country-tag mapping (US configured vs LU table set) | [V] [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §4, §10 |
| Chip identity | `iwpriv get_chipid` -> `chip id 0x34 rev 0x00`; efuse chip id read by the firmware `0x186`; die id 16 words; the firmware banner `ChenTangV100R001C20T13`; `DEADBEEF` sentinel in an MMIO register table | [V] [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §1, §16; [STATUS.md](../../../../STATUS.md) §1 |

**What remains (PHY/MAC level)** [U]: the per-PHY firmware patch (`lsw/hi_ephy_%xv%x.bin`) is
undecoded; the exact meaning of many RF registers; the ETE hardware start (the status words are
device-hardware state); the SMAC internals (§1.5); whether ACP coherency programming is needed for
this hwver; the full TX descriptor type-1/2/3 + TSO branches (decoded at branch level only). These
are listed in [PIE-DATAPATH.md](../../PIE-DATAPATH.md) §10 and [REMAINING-DRIVERS.md](../../REMAINING-DRIVERS.md).

### 1.5 The SMAC - THE SECOND ARM CORE (decoded 2026-11-28)

> **Superseded framing (2026-11-28):** the "SMAC hard-MAC, no visible code" reading was a
> **scanning artifact**, not a fact. The SMAC is a **second ARMv7 core with its own firmware
> inside `FIRMWARE.bin`** ([wifi-smac-hunt](../wifi-smac-hunt/REPORT.md),
> [wifi-smac-rev](../wifi-smac-rev/REPORT.md)): the image at file `0x0D7BC4` (CA `0x117BC4`,
> 43,368 B = ITCM code, reset `0xA3EC`, 6 vectors, **268 functions**) + the DTCM data at
> `0x0E252C` (1,900 B, the blob's only `smac_*` name table: 32 `smac_*_isr` + 13
> `smac_msg_proc_*`). CPU0's boot copies both into the SMAC's TCM and never executes or decodes
> it (0 literals to either source). The SMAC's **local view is ITCM base 0, DTCM base 0x10000**,
> so DTCM CA `0x410000+off` = local `0x10000+off` - the table at CA `0x416480` appears to the
> SMAC as the constant `0x16480` (built by `movw/movt`), invisible to every raw-literal scan.
> The image clears/wires that block at ITCM+`0x99B8`. **The SMAC is software, and it is
> reversible.**

**What we now know (the wifi-smac-rev decode)**:

- **49 event slots recovered with the vendor's own names** (32 `smac_*_isr` + 13
  `smac_msg_proc_*`) via the IRQ dispatcher `CA 0x8E48` (vector `0x4018010C`, table `0x107B8`)
  -> the H2D mailbox ISR `0x6D8` -> callback `0x2538` -> table `0x12238`.
- **The RESPONSE builder `FUN_00004DA0`** (the per-user callback slot 0, table DTCM `0x13674`):
  the MAC-status frame-type code `8` (`(status>>1)&0x3F`) is the **response-required MGMT class**
  - the auth/assoc *requests* that need an 802.11 response - **not** the 802.11 ACK (an ACK is a
  control subtype handled by the MAC hardware, and a stock boot's own state leaves this builder
  gated). It transmits only when **`u8[entry+0x115] == 0`** (the boot value is 1; the blob has
  **no writer of 0**) **and `u32[entry+0x40] != 0`** (the staged TX descriptor). So this gate is
  the SMAC-side *management-response* path (redundant with our CPU0-side MLME, which answers the
  auth itself) - it is **not** the missing ACK.
- **The beacon builders**: `entry+0x48` is fetched/converted by `FUN_000043EC` in three places
  (`FUN_00006148`/`FUN_000057C4` gated on `ctx[0x29]==1`; the `FUN_00004FB4` branch at
  ITCM+`0x5346` gated on `u8[bandctx+0xEE]==1`, whose five byte-writers all write 0/2/5 - a
  writer of 1 exists neither in this image nor CPU0); `entry+0x116` is consumed **only** by the
  class-0 builder `FUN_00002234` -> the per-band MAC word **`+0x8C4`** =
  `(u16)(interval<<10)` (host phys `0x404248C4` band0 / `0x404648C4` band1). The TBTT ISRs
  (`smac_tbtt_2g_isr` `0x3D88` / `_5g_isr` `0x3D70`) are bookkeeping; they never fetch
  `+0x48`/`+0x116`.
- **The legal DTCM lever table** (the CPU0-written interface the SMAC reads): per-link entries
  CA `0x416480`/`0x416598`: `+0x00..0x3F` per-user pointers, `+0x40`/`+0x44` TX descriptors,
  `+0x48` beacon descriptor, `+0x4C..0x100` payload slots, `+0x114` busy, `+0x115` the ACK gate,
  `+0x116` the interval; block end `0x416800`. Host phys = `0x401C0000 + local`
  (band0 `+0x115` = `0x401D6595`, band1 `+0x116` = `0x401D66AE`).

**What remains open**: whether the **hardware** filter (the silicon comparator behind the MAC
RX engine, not in either image) is the last wall - the SMAC firmware census found **no admission
comparator** (0 byte-swap instructions, 0 constants from the band0 address block, no per-user
pointer comparison), so the receive-admission decision is silicon above the SMAC core. The
`+0x115`/`+0x40` gate is a SMAC-side **response** gate, distinct from the frame admission; the
`smacrev` reports mark the frame-class `8` = ACK mapping `[I]`. The bench F1 read-only probe
(see §5.1) settles it. Also open: the exact internal SMAC clock/reset program state.

**Decoded state (what we can read and what writes it)**:

| item | decode | evidence |
| --- | --- | --- |
| per-link SMAC control block | CA `0x00416480 + 0x118*idx`, idx = `u8[per-link+1]` = **the band index** (two 280-byte entries); `+0x48` = device-space pointer to the staged beacon descriptor; `+0x116` = beacon/TBTT interval stamp; `+0x4C..+0x100` = payload | [wifi-5g-tbtt](../wifi-5g-tbtt/README.md) |
| per-band chain address block | `u32[ctx+0x2A0]`; **pair A** at `+0xEC/+0xF0`, writer CA `0xBD038`; **pair B** at `+0xF4/+0xF8`, writer CA `0xBC830` (only reachable from the set_mac worker's chain-A branch and the runtime set-MAC paths) | [wifi-macrx-admit](../wifi-macrx-admit/README.md); [wifi-macadmit-final](../wifi-macadmit-final/README.md) |
| beacon build (per-band) | CA `0xA3B8C` reads `u8[perlink+1]` (must be <=1) and CA `0xA3BA4/A3BA8` index the per-VAP table to stamp `+0x116`; BSSID/SA from the VAP object MAC (CA `0xA3A9C`) written by both create and VAP-start | [wifi-fw-record-apply](../wifi-fw-record-apply/README.md) |
| beacon stage/submit | event-`0x1F` sub-3 at CA `0x4C082 -> 0x4C246` is the only code that arms the per-slot TBTT words, builds+submits the beacon, posts the SMAC beacon-update command (CA `0xF5E74` -> mailbox CA `0xBF3BC` -> doorbell CA `0xBBd54`) and writes the `+0x116` stamp | [wifi-5g-emission](../wifi-5g-emission/README.md) |
| beacon cadence | per-band SMAC common timer (IRQ 51 band0 / 57 band1 -> ISR CA `0xAEB80` -> band state machine CA `0x4C6DC` on chip+`0x14D0`), rescheduled by the firmware deadline wheel (CA `0x41594/0x405C8`, HW channels `0x40106000`/`0x40119000`); live band0-vs-band1 discriminator obj+`0xCB9` (9 vs 0) and the firmware-internal beacon gate `0x40101220` (bit1 band0/bit0 band1) | [wifi-beacon-driver-id](../wifi-beacon-driver-id/README.md) |
| 5G band-1 start | CA `0x4AF0C`; the missing host message is `g0-id1 key 0x0242 set_green_ap` (worker CA `0x4C524`; subcmd `body[0]`=1/2/3) posted with a fresh band-1-bound module context; the `G+0x370` callback slot is **NULL by design** (no installer anywhere in the image; slot CA `0x174B34`) | [wifi-fw-callback-install](../wifi-fw-callback-install/README.md); [STATUS.md](../../../../STATUS.md) §3n |
| RX delivery chain (F1) | the frames' path: class gate CA `0xB9864` (class-0/3 drop) -> destination split CA `0xB9D1E` (`rxinfo[0x15]&0xC == 8` -> alternate report `g1 id0x14/0x15`) -> module route CA `0xFE578` -> enqueue CA `0x914CC` -> G8 cap (band+`0xCC5`) -> G7 dest resolver CA `0xBC524` -> `g1 id13` build -> post CA `0x102760`; the `g1 id13` payload is 12-byte HCC header + 48-byte RX-info + MPDU (`total = frame_len + 0x3C`) | [wifi-rx-post-class](../wifi-rx-post-class/README.md); [wifi-rx-payload2](../wifi-rx-payload2/README.md); [rxdisp2](../rxdisp2/README.md) |
| RX per-address admission | the MAC's own-address state is the per-band chain block above; the 12-byte "admission record" at PKTRAM CA `0x01067260` (host phys `0x4023F260`) is a **firmware** MAC hash DB (add CA `0xF4744`, lookup/remove CA `0xB2B1A`) that the RX path **does not read** | [wifi-macrx-admit](../wifi-macrx-admit/README.md) |

**What remains [U]/hardware-only**: the SMAC receive-admission **comparator itself** - the exact
register/state that decides whether a unicast frame is ACKed (see §5.1); the SMAC TBTT/descriptor
**fetch engine** (the firmware builds, stages and commands; the hardware does not fetch: §5.1);
the internal SMAC clock/reset and its exact program state; why the `+0x6C4/+0x6C6` per-link record
is created only when the earlier 0x0065 gates pass.

### 1.6 The LSW - internal Ethernet switch

**What it is.** Not a tag switch: a **queue/queue-map engine plus a classification/forwarding
engine**, integrated as **switchdev on per-port netdevs, not DSA**. Register access is synthetic:
`addr = (module_id << 24) | offset` over a 256-entry `{base, iomem, size}` table.
[V] [LSW-SPEC.md](../../LSW-SPEC.md) §1.

| item | decode | status |
| --- | --- | --- |
| module ids | DP `0x40..0x44` = `dp/eps/eqm/fam/ips`; PFE ids `0,1,3,5,6,7,8,9,0xa,0xb` = `ifc/l2/napt/mcc/opp/pa/pe/pfe_glb/prbs/pub` (2 and 4 skipped); PIE "module 6" = PFE `opp` at `0x12400000`, qid tables at `opp+0x42800`/`opp+0x43800` | [V] [LSW-SPEC.md](../../LSW-SPEC.md) §5, §7.3 |
| port/queue model | 46-entry software port table (56-byte entries: valid, port id, qid base, q_num default **8**), 96-entry queue bitmap walk, 8-QIDs-per-port loop, qid-map classes 0-15/40-47/>47; physical port namespace `port-pie`, `port-prbs/loop`, `port8..port12`, `port0`, `port-xge`, `port13`, `port-woe` | [V code shape] [LSW-SPEC.md](../../LSW-SPEC.md) §6-§7 |
| DT `port_bitmap = <0xf01 0x1ff0>` | read as a u64; decoded as the queue-allocation port bitmap **{4..12, 32, 40..43}**, reproducing all 384 measured qid-map words | [V\*] [INVENTORY-2026-11-18.md](../../INVENTORY-2026-11-18.md) §3.1; [LSW-SPEC.md](../../LSW-SPEC.md) §6.3 |
| queue/flow DDR | live base `queue = 0x80000000/4 MiB`, `flow = 0x80400000/1 MiB` after the U-Boot overlay; layout inside the regions [U] | [V\*] inventory 2026-11-18 |
| EQM command engine | indirect command word decoded: index bits 15..0, table id bits 26..20, bit30 write/read, bit31 start/busy, bit29 error; table contents needed for a working queue map [U] | [V code] [LSW-SPEC.md](../../LSW-SPEC.md) §7.5 |
| CFE/rootif | a vendor-userspace compatibility layer, not hardware: rootif = named netdev in a 32-entry CFE table, driven by netdevice events, used for VLAN/subif/stats/tag/FDB; `g_intf_bypass=1` then `hi_swa`; the shipped `hi_swa` switchdev handlers are compiled **stubs** (`mov r0,#0; bx lr`) | [V] [LSW-SPEC.md](../../LSW-SPEC.md) §1, §9 |
| open list | L2 table access/format, per-port VLAN/PVID storage, IFC row encoding, ACL semantics, EQM queue-table contents, LSW-internal vs MAC port numbering, port classes 40..47, virtual-port props | [U] [LSW-SPEC.md](../../LSW-SPEC.md) §13.2 |

**Bench state.** The switch was driven on hardware in the 2026-11-19/20 gate campaign (W3-W14:
snapshot, qid-map, EPS channel map, PFE base init, IFC default class, tab128/EPS corrections, PIE
RXCFG); the wired path was ultimately made to work through the **CPU-copy mirror** (dst=4) rather
than native L2 forwarding, and the current release line has **W22 native forwarding** (kernel-side
NAPT init) proven on hardware with the mirror off (`ping 200/200`, SSH, reboot-deterministic).
The native forwarding lane's M1a proof image is `5800c9ab`; the W22 release-line image is
`50023446`. Evidence: [EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md) rows W7-W22;
[../lsw-forwarding/](../lsw-forwarding/README.md); [../lsw-forwarding/w22/](../lsw-forwarding/w22/)
and [../lsw-forwarding/m1a/](../lsw-forwarding/m1a/).

### 1.7 The PIE - packet engine

**What it is.** The SoC's packet engine (`hi_kpie`): DMA rings, NAPI, per-port contexts. **The MAC
owns the net_device; the PIE owns the packet path.** Egress port/qid is a cross-module contract
(PIE TX channel chosen by CPU id; the switch programs port->qid tables). [V]
[PIE-DATAPATH.md](../../PIE-DATAPATH.md) §1.

| item | decode |
| --- | --- |
| window/generation | `0x10a70000-0x10a7ffff`, `hwver = <0x250>` -> v250 ops table |
| registers | per-channel TX block `0x2000 + ch*0x10`, RX block `0x3000 + ch*0x10`; doorbells = writes to `+0x08` (TX/RX write pointer); completion = `+0x0c` (16-bit read pointer); RX IRQ status `0x300 + ch*4`, mask `0x400 + ch*4`; global enable `0x3200` bit 0 |
| rings | descriptor stride 32 B; `32 B << N` allocation, `1 << N` descriptors; live DT: `rx_ring = <0x8 0x600 0x8 0x600>` (2 pairs), `tx_ring = <0xc 0x2>`; live programmed TX `0x2004=0xc`, RX `0x3004=0x8` |
| IRQs | 4 vectors (SPI 88-91), each naming **two** channels (`pie-ch0,7`, `ch1,6`, `ch2,5`, `ch3,4`) over 8 slots; live stock boot configures ch0/ch1 only |
| descriptors | RX completion: u16 len +0, status/error +8 bits 6:0, port/vport +16 (or packed +23/+24), tag class +10 bits 5:4; TX normal non-TSO: u16 len +0, valid/class/offload +3, DMA addr +4, port tag +8, control +11..+19; decoded on hardware in the 2026-11-20 W20 CPU-copy path |
| DMA | coherent-only in the vendor design (`dma-coherent`, coherent allocations, no cache maintenance); ACP coherency need for 0x250 is [U] |
| open list | type-1/2/3 + TSO branches, RX flag semantics beyond tag, per-channel word meanings, TX egress queue handle, hardware acceptance of the descriptor image, wedge recovery (physical only) |

**Bench state.** PIE was armed on hardware (2 RX / 2 TX / 4 IRQ) in the W-gate campaign; the
**first real traffic** (ARP punt, then CPU-copy mirror dst=4 delivering port-0 copies to `eth2`)
produced a working 6.18 network (`ping 50/50`, SSH, rw UBIFS overlay) on images `39424b94` /
`974e6ca6`; the canonical 2-CPU image is `974e6ca6`. This is a **bench instrument path** (mirror +
CPU copy), not the native switch path; the native path is the W22/NAPT line above.

### 1.8 The rest of the SoC

Full evidence-graded specs: [MISC-SOC-BLOCKS.md](../../MISC-SOC-BLOCKS.md) (blocks F-K),
[SMP-RE.md](../../SMP-RE.md), [REMAINING-DRIVERS.md](../../REMAINING-DRIVERS.md),
[ETHERNET-BRINGUP-FRAMING.md](../../ETHERNET-BRINGUP-FRAMING.md),
[phase53-write-path-proof.md](../../phase53-write-path-proof.md).

| block | decoded [V] | remains [U] |
| --- | --- | --- |
| **F. MAC address source** | factory MAC in the encrypted `bdinfo` partition (mtd6), plain 6-byte copy at offset `0xde00`; vendor userspace wiring; env `ethaddr` is **not** the factory value; `hi_kmac` random-inits and uses `ndo_set_mac_address` | netdev MAC programming in our GEMAC; target board.d assignment (nvmem `mac-address` cell path exists in mainline) |
| **G. efuse** | full cell census, controller sequence (`hi_efuse_read` 0x7a4 / write 0x56c), safe read path; **no MAC cell**; write is one-way and not to be ported | command-word semantics, key cells |
| **H. RNG** | no hardware block: the vendor module wraps software `jitterentropy_rng` as an hwrng (quality 512); `urngd` also runs | nothing to port - drop |
| **I. LED PWM** | node/registers/clock/reset/pin functions present, **no driver anywhere** (no consumer) | out of scope |
| **I. PMU PWM** | single register, clock `osc`, one channel, `vdd_logic` pwm-regulator consumer, `avs` pin function | field arithmetic, real hwver, safety envelope |
| **J. CRG** | all fixed clocks, per-gate parents, PLL nodes, mux nodes, register model; measured 2026-11-18 raw words + live clk tree rates; PLL equation validated by PLL1; reset class active-low | in-tree parent table, mux write policy, PLL2 divider mapping |
| **K. SYSCTRL/SYSENV** | syscon + selector ABI (patches 010/017), cell census; measured `0xc00=0x80609680`, `0xc08=0x10` (upper 24 zero), `0xc10=0x82000000` | `0xc00`/`0xc10` semantics; `board_id-offset` absent on this board |
| **FMC / SPI-NAND** | ESMT F50L1G41LC geometry; 17 partitions; EC/VID/UKEB layout; read path proven (G1); a page programmed by our kernel read back byte-exact through the vendor (G2); the write-path traps (WP bit, OP_CFG 0x9D0, operand spec override, master-vs-partition, bad pages, read-after-write races) | ECC type-1 semantics, OOB from DMA, QE-after-die-reset, 15 undecoded init words, program/WREN ordering; ESMT F50L1G41LC chip entry needs OpenWrt's v6.19 backport |
| **GEMAC / MDIO / PHY** | vendor map and live 1 Gbps link; MDIO register protocol (`CMD 0x00 / WSTATUS 0x60 / RSTATUS 0x6c / FRAME 0x70 / RDATA 0x74`); Genius PHY ID `0x20669a00` mask `0xffffff00`, C22 read `0x20669a09`; MAC `PORT_MODE 0x010C0008` linked vs `0x000C0408` unlinked | MAC data path is PIE (GEMAC is the front end), per-PHY firmware patch, drive strength |
| **PCIe RC** | two DWC RCs, iATU viewports, hard rules (never read the misc window; aligned dword DBI only), the reset pulse (GP1), both links train on our 6.18 kernel | enumeration on the upstream series, endpoint PM |
| **SMP** | solved: CPU1 was never polling because the **loader handoff staging** aborts without `/aliases/console` + `/reserved-memory/flashinfo@80600000` (`atag-offset = <0x1000>`); with the nodes added, `Brought up 2 CPUs`, CPU1 mpidr `80000001`, SCU bit5 set, persistent across reboot; the 051-061 diagnostics are bench-only | nothing left for the fix; only upstream form |
| **Watchdog / restart** | vendor watchdog magic/offsets as hwver-2 driver data; selector-preserving restart driver (patch 010) | clear/enable ordering, CRG reset command offset/width (provisional) |
| **pinctrl / thermal** | pinctrl 37 pins/24 groups/24 functions, 5-hit mux, six pinconf params; thermal sensor `0x14900500`, vendor v4 conversion numerically verified, trips 115/125 °C, 3 °C hysteresis, 1 s poll | consumer states, drive-strength mapping; threshold/IRQ/trim registers |

### 1.9 Hardware decode matrix (the one-table answer)

| block | spec/decode | driven on hardware | residual |
| --- | --- | --- | --- |
| SoC identity, flash map, boot gate, selector | **complete** | yes (boots, A/B, recovery) | novel-trailer boot [U]; upper cell bits [U] |
| FMC/SPI-NAND | **complete except ECC semantics** | read + single-page write proven; UBI/JFFS2 mounts; overlay rw | ECC/OOB/QE/init-word details [U] |
| CRG / SYSCTRL / pinctrl / thermal / efuse | **complete** (read) | clock tree read, selector used, thermal read | write policy, efuse writes |
| PCIe RC + endpoints | **complete** | **both links train, both endpoints enumerate, firmware boots** | upstream shape |
| Wi-Fi MAC/PHY | **host reachable + firmware interface complete** | yes (firmware boot, calibration, RF programmed, AP) | SMAC internals, PHY patch blob, some RF regs |
| SMAC | **interface decoded** | beacon staged, records/addresses written, RX delivered | **admission comparator + TBTT/descriptor fetch** (hardware) |
| LSW | **spec complete** | mirror path + W22 native forwarding proven | table contents/VLAN/ACL/IFC encodings |
| PIE | **spec + descriptors complete** | armed, traffic moved (CPU-copy), W22 path | full descriptor/TSO semantics, ACP |
| GEMAC/MDIO/PHY | **complete** | 1 Gbps link on both stock and ours | data path ownership (PIE) |
| SMP | **solved** | 2 CPUs, persistent | upstream form |
| GNU/Linux/OpenWrt SW layer | **complete** | hybrid + self-contained images boot | upstream target |
| Vendor Wi-Fi stack | **fully mapped** | runs on stock (the specification) | source [X] |

---

## 2. The Wi-Fi firmware (Hi5622v100 closed image)

### 2.1 The image and its map

- `FIRMWARE.bin`: **928,920 B**, sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`,
  unpacked ARM/Thumb code + tables (max 4 KB entropy 7.256 b/B), banner `ChenTangV100R001C20T13`,
  test tokens `VERIFY20M`/`VERIFY40M`, a large `smac`/`hcc` symbol table, exactly one
  little-endian `DEADBEEF` at the end of an MMIO register table (count `0x0F`). The INI names the
  board build `2g_ipa_5g_ipa_AX3000_0615-oversea_CHENTANG-normal for V600_Cudy-WR3000v2_20250905`.
  [V] [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §3, §16.
- Load map (chip address space, not file offsets): `firmware_itcm_src_addr=0xf009c len=0xadd0`,
  `firmware_dtcm_src_addr=0xfae6c len=0x1098`, `firmware_custom_src_addr=0x1b2800 len=0x10`.
- Address convention: **CA = file offset + 0x40000**; image CPU span `0x40000..0x122C98`; stack
  `0x1BCE54`; heap objects `0x117C00..0x17DFxx`; host upload `0x1240000 + file`; host BAR0
  (`CPU RAM`) `= CPU + 0x6B8000`, host BAR0 (`IO block`) `= 0x3B8000 + (CA - 0x40000000)`.
- The image is a **RAM load only**: every patched variant (PD series, §2.5) is loaded by the host
  driver, never flashed. Rollback is the load line plus a power cycle.

### 2.2 Boot architecture

**Mask ROM (the 16 KiB readable window is the whole relevant ROM; 2,073 B of content then
RAZ).** [V] [wifi-rom-dump/REPORT.md](../wifi-rom-dump/REPORT.md)

| stage | what happens |
| --- | --- |
| S0 (ROM `0x8C` path) | caches/protector off, per-mode stacks, CP15 c6 MPU-style region config, protection on; split by `MPIDR & 3` into CPU0 primary / CPU1 secondary |
| CPU0 primary (ROM `0x50C/0x54C`) | clears the stale image entry-A pointer, runs the cold fallback (writes `0xBAAD` to `0x4000010C`, analog/PHY init), polls `[0x40000108] == 0x5A5A` (**host release**), writes **`0xCEED`**, re-reads `[0x40000]` and `blx` image entry A (`0x46970`) |
| CPU1 secondary = S1 (ROM `0x564`) | clears its words, records the `0xCEED` check, clears the stale entry-B pointer, arms, then `WFI` until `[0x1BF00C] == 0xABCD` **and** `[0x4000010C] == 0xCEED`; on success writes `[0x1BF008] = 1<<core` and `blx`-es image entry B (`0xC742C`) |
| host default | **release only**: write `0x5A5A` to CA `0x40000108` after the pre-release seeding; **do not write `0xCECE` to CA `0x4000010C` during boot** (that is the image service/exception gate value; overwriting `0xCEED` strands CPU1). Optional repair if `+8` stays 0: read `0x4000010C` and write `0x0000CEED` back |
| success observables | golden page `0x86807FEF / 0x7 / 0x2 / 0xABCD`, state `0x118B60 = 1`, exception mask `0x40008 = 0` |

**Image side.** Entry A `0x46970` and entry B `0xC742C` both run [V\*]. The boot-task prelude
(slot CA `0x17D42C`) runs, the destination registry CA `0x171B6C` is populated, `pcie_msg_init`
runs (`CA 0x172130`), and the firmware then reaches the **HCC/ready** state machine: state byte
`0x118B60`, per-state records at `0x118B64` (stride `0x84`); **chip-group-4 id1** ("plat ready",
`hdr[0]=4, hdr[6]=1`, empty) is built only when the state byte > 1; **id2** ("DEVICE READY",
`hdr[0]=4, hdr[6]=2`, 4-byte payload `0x01060850`) follows. The `0xcece`-gated per-core announce
routine at file `0x86E14` is **not** the ready sender (it stages boot parameters, reprograms PCIe
glue, writes `out[1] = 0x4` and spins on `0xCEED`). [V]
[wifi-fw-ready-gate/REPORT.md](../wifi-fw-ready-gate/REPORT.md);
[wifi-hcc-core/REPORT.md](../wifi-hcc-core/REPORT.md) §0.

**HCC dispatcher and the two-layer message model** (§2.3). The firmware's own HCC registration
tables are static in the image: group 2 = 19 entries (CA `0x10CC18`), group 0 = 40 entries (CA
`0x10CCFC`), plus one early group-0 id `0x2F` (CA `0x10CBEC`); each entry is
`{u16 id; u16 pad; u32 handler; u32 aux=0}`. The mailbox layer is a separate 8-byte `{fn,arg}`
table at CA `0x118D68`, ids **1, 3, 5, 6**, and **id 5 is a `BUG()` trap** with no body. [V]
[wifi-h2d-catalog/REPORT.md](../wifi-h2d-catalog/REPORT.md) §0.

**Exception / panic model.** The image's exception veneers map vectors 1-4 (data abort, prefetch
abort, SVC, undefined) to `0xC6FEA/0xC6FE0/0xC6FD6/0xC6FC8`; the "exception-seen" bitmap lives in
the host-visible register `BAR0 0x6F8008` (bit `1<<r1`); the image also carries deliberate
`BUG()` panic stubs (CA `0xC19D1/D7/E3`; the stub body is the classic `movs r3,#0; str r3,[r3];
udf`) and a crash-dump descriptor table (CA `0x10F294` -> trace RAM CA `0x010DB800`). That model
is how bench faults were classified (`mask 0x04000010` = data abort, `0x08` = svc, `0x10` =
data abort from the panic path, etc.). [V]
[wifi-rom-flow/REPORT.md](../wifi-rom-flow/REPORT.md);
[wifi-rx-fault/REPORT.md](../wifi-rx-fault/REPORT.md).

### 2.3 The message protocol

**Transport.** PCIe endpoints + the **ETE** engine + host DRAM rings: H2D frames are plain HCC
frames in host DRAM posted as **8-byte SR ring nodes**; D2H frames are 8-byte nodes in the device
group-A DR rings with bodies in device ACP SRAM. The ETE engine that would mirror device->host is
idle in our boot (the firmware-side copy trigger never runs), so the working receive path is
**direct read through the mapped BAR0 windows**; the firmware's only ETE "kick" is a send trigger
`CPU 0xC625A` reachable only from the two device-ETE status dispatchers. [V]
[wifi-ete-engine/REPORT.md](../wifi-ete-engine/REPORT.md);
[wifi-d2h-direct](../wifi-d2h-direct/README.md);
[wifi-hcc-core/REPORT.md](../wifi-hcc-core/REPORT.md).

**The frame.** 12-byte HCC header: `group = hdr[0] & 0xf`, `id = u16 hdr[6]`, destination nibble
`hdr[1].7:4`, total-length words; then the payload. The host-side protocol contract (mailbox,
boot, frame, ready, PM constants) is a single tested state machine: release -> BOOT (handshake page
`0x1BF000 +8 == 2`, latched) -> WAIT_PLAT_READY (g4 id1 <= 2.0 s) -> WAIT_DEVICE_READY (g4 id2
<= 20 s) -> READY_TXQ_SYNC (first H2D: g0 id1 TXQ config sync) -> ACTIVE (D2H/mailbox, DR service,
PM, heartbeat), with the CECE policy, coalescing, timeouts and ring wraps pinned by a 528-check
host selftest. [V] [wifi-hcc-core/REPORT.md](../wifi-hcc-core/REPORT.md).
Device->host families (live stock trace): **586 messages / 18 families / 210.1 s**; top records
`g0 id29` x381, `g2 id29` x328, `g4 id0` x153 (438-B frames), `g2 id0/key 0xD8` x136,
**`g4 id4` = ASCII "HEARTBEAT" x83**, `g2 id9` x60, `g1 id37` x28, `g12 id1` x21, `g1 id3` x12;
our driver's sender set matched **108/108 with 0 drift** against the stock's, and the unmatched
families are the RX candidates. [V\*] [STATUS.md](../../../../STATUS.md) §3n;
[wifi-f1-from-capture](../wifi-f1-from-capture/README.md); [wifi-stock-h2d-census](../wifi-stock-h2d-census/README.md).

**H2D catalog.** Group 0 covers every explicit vendor group-0 H2D sender 20/20; group 2 has 19
registered ids; the vendor group-2 senders split 9/15/3 across the two tables (open anomaly,
payload-free probe defined). Boot needs **no** HCC H2D frame; the safe first probes are mailbox id
1 (wake the global queue, no payload) and SR-carried group 0 id 0 (print-and-return stub); real
config frames only after their payload structs are replicated. [V]
[wifi-h2d-catalog/REPORT.md](../wifi-h2d-catalog/REPORT.md) §0, §4.

**The config-key space.** Most host configuration is `g0 id1` **config events** carrying a 16-bit
key; the firmware keeps two key tables (table A 217 slots, table B 88 slots) with per-key handlers,
and the vendor's own `alg` surface has 414 entries (189 getters / 225 setters). The decoded keys
that matter for the AP/RX/beacon chain:

| key | name / worker | role | evidence |
| --- | --- | --- | --- |
| `0x0000` | `set_mac_addr` (worker CA `0x840B4`) | VAP identity -> `[mctx+0x190]+0..5`; mode byte `u8[mctx+0x3E9]` selects the **admission-record branch** (mode 2) vs the **SMAC chain-A branch** (mode != 2, writes pair A via CA `0xBD038` and pair B via CA `0xBC830`) | [wifi-vendor-cmds](../wifi-vendor-cmds/README.md); [wifi-macrx-admit](../wifi-macrx-admit/README.md) |
| `0x0064` | VAP create (worker CA `0x449E4`) | allocates the module ctx, stores `[vap+0x4B0] = u32[bandobj+0x1A00]` at CA `0x44BBC` (G-d gate), continuation CA `0x44C6C` writes the mode byte | [wifi-fw-admit](../wifi-fw-admit/README.md) |
| `0x0065` | VAP start (worker CA `0x46394`) | gates G0..G5: ctx resolve `0x463AE`, band object `0x463D4`, per-link `u32[ctx+0x4B0]` `0x46450`, state byte `u8[perlink+0x6C6]` `0x464F2`, then the two allocations; staging tail `0x46708..0x46714` writes `entry+0x48` | [wifi-stage-gates](../wifi-stage-gates/README.md); [wifi-beacon-stage](../wifi-beacon-stage/README.md) |
| `0x0069` | `set_mode_event` (worker CA `0x839B4`) | writes `mctx[0x0f] = mode` and calls CA `0xF4EF4` **unconditionally** with band = `body[1]`; writes the 16-entry RX-mode field at `u32[rxctx+0x2A4]` (band0 phys `0x403FC054 + 0x40*i`, band1 `0x4041C054 + 0x40*i`) | [wifi-rxmode/REPORT.md](../wifi-rxmode/REPORT.md) |
| `0x0073` | `vap_state_syn` (worker CA `0x5FC80`) | 1-byte VAP FSM state; **state 4 = the per-VAP start / RX-enable** (CA `0x971D8`), stock sends 1/4/7; our ladder originally sent 1 and the 0x0065 re-set the state byte | [wifi-vendor-assoc](../wifi-vendor-assoc/REPORT.md); [wifi-state4](../wifi-state4/README.md) |
| `0x0006` | beacon-interval re-stage (worker CA `0x8558D`) | writes `VAP+0x10 = body[0]` on every AP ctx + `band+0xDB8` + the `0xF5A18` device word; the vendor order is `0x0124 -> 0x01CF -> 0x0127 -> 0x0152 -> 0x0129` | [wifi-0127-interval-store/README.md](../wifi-0127-interval-store/README.md) |
| `0x0124` | channel worker | channel/band activation; needs the create's ctx (the create-vs-channel dependency loop that forced the two-cycle fix) | [wifi-fw-chan-worker](../wifi-fw-chan-worker/README.md); [wifi-two-cycle](../wifi-two-cycle/README.md) |
| `0x0127` | `ap_cfg` | interval store CA `0x84F4A` (gate `body[0..3] != 0`); the store can die in a superseded VAP record | [wifi-0127-interval-store](../wifi-0127-interval-store/README.md) |
| `0x01F7` | DFS/field-B dispatch | 29-byte config event; **field B selects the band**; worker CA `0x45A31`; the 0xF7 descriptor-table path (`hmac_config_set_country` emitter, 8+16*N blob, gate CA `0x1037BC` = strcmp dedupe) | [wifi-fw-dfs-worker](../wifi-fw-dfs-worker/README.md); [wifi-fw-desc-table](../wifi-fw-desc-table/README.md) |
| `0x0242` | `set_green_ap` (worker CA `0x4C524`) | band MAC start (`CA 0x4AF0C`); `body[0]` = 1 sync start / 2 forced / 3 stop; requires a fresh band-bound module context (key `0x0064`, `body[4]=N`, `body[0x12]=1`) | [STATUS.md](../../../../STATUS.md) §3n; [wifi-band1-start*](../wifi-band1-start/README.md) |
| `0x02EA` | management-subtype filter | u16 bitmap -> VAP object `+0x188`; firmware host-list enqueue tests `(filter >> subtype) & 1`; our `.update_mgmt_frame_registrations` translates cfg80211's bitmap into it | [wifi-mgmt-carrier](../wifi-mgmt-carrier/README.md) |
| `0x0320` | TXQ table sync | 32-byte frame + a 14-write MAC program; device-RAM table arithmetic; the data-plane hand-off | [wifi-datapath-bringup](../wifi-datapath-bringup/README.md) |
| `0x035D` | TWT enable | AX TWT config event (host half decoded; agreement half blocked on the RX gate) | [wifi-ax-twt-impl](../wifi-ax-twt-impl/README.md) |
| `0x07E7` / `0x07E8` | CAC ARM / `chan_tx_cali` | CAC/DFS arm message; per-channel TX calibration sync (17x stock, the missing TX-side emission message for 2.4) | [wifi-5g-cac-context](../wifi-5g-cac-context/README.md); [campaign-summary](../campaign-summary/README.md) §1.1 |
| user family `0x0F`/`0x10` | runtime per-station MAC set | dispatch table CA `0x10CD34`, handlers `0x5E2CA`/`0x62F5A`; sent only when a client associates -> cannot precede the first auth | [wifi-macadmit-final](../wifi-macadmit-final/README.md) |

**Message geometry the host re-implements** (all [V] host-built frames, no vendor bytes):
`g0 id6` management TX = **48-byte device TX-control block + 802.11 frame inline** (not the WAL
TLV `0x01F2`); `g1 id13` full-frame RX = **12 + 48 + MPDU**; `g0 id7` user-add 180 B; `g0 id8`
notify; scan `g0 id0xC` 520 B; AP-start frames `vap_add` 48 B -> `vap_start` 40 B -> `ap_ssid`
64 B -> `ap_cfg` 184 B; `g0 0x20` vendor-IE post; the `set_mac` frame 36 B.
[campaign-summary](../campaign-summary/README.md) §1.5; [wifi-datapath/FRAME-SPECS.md](../wifi-datapath/FRAME-SPECS.md);
[wifi-sibling-gpl/MGMT-CARRIER-CORRECTION.md](../wifi-sibling-gpl/MGMT-CARRIER-CORRECTION.md).

### 2.4 Every decoded firmware subsystem

| subsystem | decoded | live/proven | lane |
| --- | --- | --- | --- |
| boot/ROM/handshake/ready | S0/S1, release/gate values, ready state machine, `0xCEED`/`0xCECE` split, panic stubs | golden boot repeatable; PD3/PD4 patch makes the H2D dispatcher run | [wifi-rom-dump](../wifi-rom-dump/README.md), [wifi-rom-flow](../wifi-rom-flow/README.md), [wifi-fw-ready-gate](../wifi-fw-ready-gate/REPORT.md), [wifi-fw-postboot](../wifi-fw-postboot/README.md) |
| HCC transport / mailbox / ETE / D2H / SR-DR rings | the full post-ready state machine; the direct-read D2H service; ring geometry; the ETE start condition; H2D send catalogue | full duplex H2D consumed in 0 polls; D2H ready pair + g1 id3/id0x12 replies | [wifi-hcc-core](../wifi-hcc-core/README.md), [wifi-hcc-link](../wifi-hcc-link/README.md), [wifi-hcc-service](../wifi-hcc-service/README.md), [wifi-d2h-direct](../wifi-d2h-direct/README.md), [wifi-ete-engine](../wifi-ete-engine/README.md), [wifi-ete-init](../wifi-ete-init/README.md), [wifi-ete-wake](../wifi-ete-wake/README.md), [wifi-host-replica](../wifi-host-replica/README.md) |
| H2D message dispatch | group 0 (40), group 2 (19), early id 0x2F, mailbox 1/3/5/6, id5 trap, the coverage/join anomalies | group-0 catalog re-verified 20/20; safe probe set defined | [wifi-h2d-catalog](../wifi-h2d-catalog/README.md), [wifi-h2d-inject](../wifi-h2d-inject/README.md) |
| VAP lifecycle | create (`0x0064`), start (`0x0065`), mode/state (`0x0069`/`0x0073`), band/interval (`0x0006`), bind gates G0-G5, the create/bind/bandobj dependency loop | real firmware VAP created (`g0 id7 user_add` committed), AP-start four frames consumed 0 polls, two-cycle staging deterministic | [wifi-vap-start](../wifi-vap-start/README.md), [wifi-vap-start-gates](../wifi-vap-start-gates/README.md), [wifi-band-start-prestart](../wifi-band-start-prestart/README.md), [wifi-two-cycle](../wifi-two-cycle/README.md), [wifi-double-setmac](../wifi-double-setmac/README.md) |
| set_mac / admission | the two branches, the 12-byte admission record + hash DB (`0xF4744` write census: row + hash link + allocator bit + per-link mutex, nothing else), the role/band byte, pair A/B encoders | record written from the host with no patch (`0x0200000B`), pair-A/B firmware fallback (PD18-PAIRB) wrote both pairs | [wifi-fw-admit](../wifi-fw-admit/README.md), [wifi-fw-record-apply](../wifi-fw-record-apply/README.md), [wifi-macrx-admit](../wifi-macrx-admit/README.md), [wifi-setmac-order](../wifi-setmac-order/README.md), [wifi-vendor-order](../wifi-vendor-order/README.md) |
| 2.4 GHz beacon | cadence (SMAC common timer + deadline wheel), emission (per-band MAC hardware TBTT over the staged per-link beacon), variance classes B/A/C, the ungated legacy 5-step plan, green_ap/interval/per-link gates | beacon on air (independent host scan), HE IEs on air, `chan_tx_cali` the missing TX message, deterministic gates built | [wifi-beacon-driver-id](../wifi-beacon-driver-id/README.md), [wifi-beacon-variance](../wifi-beacon-variance/README.md), [wifi-beacon-chain](../wifi-beacon-chain/README.md), [wifi-beacon-fix-0065](../wifi-beacon-fix-0065/README.md), [wifi-beacon-static](../wifi-beacon-static/README.md), [wifi-5ghz-beacon](../wifi-5ghz-beacon/README.md) |
| 5 GHz beacon | band start (`green_ap`), channel worker, RF descriptor/mode gate, band-1 start callbacks (G+0x370 NULL by design), VAP-start staging gates G0-G5, event-0x1F sub-3 build/submit, deadline wheel re-arm, the TBTT fetch boundary | staging crossed (two-cycle), build ran (PD10 + two-cycle), arm registers host-written, TRX open; no on-air 5200 beacon | [wifi-5g-tbtt](../wifi-5g-tbtt/README.md), [wifi-5g-emission](../wifi-5g-emission/README.md), [wifi-fw-wheel](../wifi-fw-wheel/README.md), [wifi-fw-tbtt-arm](../wifi-fw-tbtt-arm/README.md), [wifi-tbtt-timer](../wifi-tbtt-timer/README.md), [wifi-5g-tx-scheduler](../wifi-5g-tx-scheduler/README.md), [wifi-fw-macair](../wifi-fw-macair/README.md), [wifi-fw-rf-programme](../wifi-fw-rf-programme/README.md), [wifi-fw-rf-descriptor](../wifi-fw-rf-descriptor/README.md), [wifi-fw-callback-install](../wifi-fw-callback-install/README.md), [wifi-beacon-stage](../wifi-beacon-stage/README.md), [wifi-stage-gates](../wifi-stage-gates/README.md) |
| RX delivery (F1) | class gate, dest-split-8, module route, enqueue, G8 cap, G7 resolver, `g1 id13` build/post; the payload layout; the per-frame RX-descriptor gates; the local-dispatch/CRX chain | four `g1 id13` deliveries in one boot (F1 CLOSED), probes delivered at scale, our parser delivers to cfg80211 | [wifi-rx-post-class](../wifi-rx-post-class/README.md), [wifi-rx-payload2](../wifi-rx-payload2/README.md), [rxdisp2](../rxdisp2/README.md), [wifi-rx-frame-filter](../wifi-rx-frame-filter/README.md), [wifi-rx-class-gate](../wifi-rx-class-gate/README.md), [wifi-rx-dest-nibble](../wifi-rx-dest-nibble/README.md), [wifi-rx-fault](../wifi-rx-fault/README.md) |
| datapath / TX | hdpp/alg/wal families, MAC slot-5 map, TX/RX descriptor formats, MSDU-info table, ring geometries, TXQ table + address sync, the POST-ONLY MAC-consumer gap | TXQ sync consumed, frame published to the ring (wptr 0->1, completion pending), MAC consumer does not advance rptr | [wifi-datapath](../wifi-datapath/README.md), [wifi-datapath-bringup](../wifi-datapath-bringup/README.md), [wifi-dp-air](../wifi-dp-air/README.md), [wifi-dp-txrx](../wifi-dp-txrx/README.md), [wifi-dp-tuning](../wifi-dp-tuning/README.md), [wifi-data-tx](../wifi-data-tx/README.md) |
| scan | scan request/result path, channel results/beacon frames, `g0 id0xC` 520 B, BSS decode | real firmware scan results decoded into cfg80211 BSS (12 entries) | [wifi-scan-full](../wifi-scan-full/README.md), [wifi-scan-complete](../wifi-scan-complete/README.md), [wifi-scan-tuning](../wifi-scan-tuning/README.md), [wifi-scan-d2h](../wifi-scan-d2h/README.md), [wifi-scan-ap](../wifi-scan-ap/README.md) |
| STA mode / association | STA-join ops, association ladder, per-station ops, WPA/SAE framing | STA-mode plumbing decoded; association not reached (blocked by the RX gate) | [wifi-sta-join](../wifi-sta-join/README.md), [wifi-sta-static](../wifi-sta-static/README.md), [wifi-sta-ops](../wifi-sta-ops/README.md), [wifi-assoc-e2e](../wifi-assoc-e2e/README.md), [wifi-assoc-ladder.md](../wifi-assoc-ladder.md), [wifi-wpa3-sae](../wifi-wpa3-sae/README.md), [wifi-wpa-static](../wifi-wpa-static/README.md) |
| BA / A-MPDU | the vendor BA machinery, per-TID BA contexts, bind programmer, config keys, readback map | BA B1/B2 fired inert/safe; end-to-end needs a peer (`ba_enable=0`) | [wifi-ba-agg](../wifi-ba-agg/README.md), [wifi-ba-tx-impl](../wifi-ba-tx-impl/README.md), [wifi-subsystems/BA-AGGREGATION.md](../wifi-subsystems/BA-AGGREGATION.md) |
| rate control | the `alg_` engine dispatch, ar context, per-knob map, rate table, per-station state, `get_current_ration`; SET rate_mode auto = 39-B `g0 id2 key 0x0101` | rc2 fired with the wrong C2 type; rc-impl retries with type 1 + `ctx190 != 0` readback | [wifi-rate-ctl](../wifi-rate-ctl/README.md), [wifi-subsystems/RATE-CONTROL.md](../wifi-subsystems/RATE-CONTROL.md), [wifi-rc-impl-2](../wifi-rc-impl-2/README.md) |
| DFS / CAC / 160 MHz | DFS mode send, CAC context (`mctx+0x4A0`), DFS order/relax/set, the 6.18-UAPI-correct 160 MHz width selector, NOL/radar worker | DFS sends fired; 160 MHz selector never fired; CAC ARM can run despite the pre-gate | [wifi-5g-160-dfs](../wifi-5g-160-dfs/README.md), [dfs160](../dfs160/README.md), [dfs160b](../dfs160b/README.md), [wifi-5g-dfs-set](../wifi-5g-dfs-set/README.md), [wifi-5g-dfs-order](../wifi-5g-dfs-order/README.md), [wifi-5g-dfs-relax](../wifi-5g-dfs-relax/README.md), [wifi-5g-cac-context](../wifi-5g-cac-context/README.md), [wifi-fw-dfs-worker](../wifi-fw-dfs-worker/README.md) |
| 802.11ax | HE capability advertisement + HE Operation IE, BSS color, the ten advanced config-event keys + ALG text plane, TWT | **HE AP on air** (HE MAC/PHY caps, HE Operation params `0x003FF4`, BSS Color 25), TWT host half decoded | [wifi-ax-he-caps](../wifi-ax-he-caps/README.md), [wifi-ax-advanced](../wifi-ax-advanced/README.md), [wifi-ax-twt-impl](../wifi-ax-twt-impl/README.md), [wifi-bss-color](../wifi-bss-color/README.md) |
| app / vendor IE | `g0 id0x20` app-IE injection + the WEXT `set_vendor_ie` order + the per-VAP slot storage | frame posted+consumed; firmware per-VAP slot stays empty for classes 4/3/9/1 | [wifi-app-ie](../wifi-app-ie/README.md), [app-ie-image3](../app-ie-image3/README.md), [appie2](../appie2/README.md), [appie-wext2](../appie-wext2/README.md) |
| monitor / spectral | the cfg80211 monitor contract, the local-mirror monitor prototype + radiotap, the PSD register block bitfields | prototype host-tested/cross-built, never fired; vendor has **no** monitor implementation to port | [monitor-mode](../monitor-mode/README.md), [monitor2](../monitor2/README.md) |
| calibration / RF / regulatory | the `alg` dispatch chain (two channels `alg` 0x0101 and unlisted `cali` 0x0102), 414-entry table, LUT scan, per-PHY patch, regdomain tables, INI sections | 184 getter probes on device: 142 `[SUCC] / 42 [FAIL]`, no timeouts; snapshot/restore verified; RF programmed on band 1 | [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §5-§14; [wifi-regdom-fix](../wifi-regdom-fix/README.md); [wifi-power-perf](../wifi-power-perf/README.md); [wifi-thermal-re](../wifi-thermal-re/REPORT.md) |
| the vendor's own AP sequence | the stock create/set_mac/role/state ordering; the vendor driver answers the auth itself (`hmac_encap_auth_rsp` + TX, no cfg80211/hostapd); the per-VAP RX enable = `0x0000` + `0x0069` + `0x0073 {4}` | decoded; our ladder reproduces the messages, the ordering parity gap remains | [wifi-vendor-cmds](../wifi-vendor-cmds/README.md), [wifi-vendor-order](../wifi-vendor-order/README.md), [wifi-vendor-assoc](../wifi-vendor-assoc/REPORT.md), [wifi-vendor-userspace/REPORT.md](../wifi-vendor-userspace/REPORT.md) |

### 2.5 The patch lineage (PD series) and the patch method

**Method.** Every PD image is the pinned vendor blob re-derived by
`wifi-bench-tooling/tools/fw_patch_builder.py` from a per-patch **recipe** (offsets + source-window
sha16 + OUR bytes), so it is reproducible and fail-closed: the builder refuses drift, window
overlap and same-window composition, and each lane's KAT re-verifies the exact bytes and the
untouched reserved/exception areas. All PD images are **928,920 B**, `CA = file offset + 0x40000`,
and are **RAM loads** (never flashed). The deployed base is **PD4**
(`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`; = vendor blob
`7fc87e20...311b` + the PD4 recipe: the init-guarded boot-task poll that makes the firmware's H2D
dispatcher run without breaking the golden boot). [V]
[wifi-fw-audit](../wifi-fw-audit/README.md); [wifi-fw-class-patch](../wifi-fw-class-patch/README.md);
[campaign-summary](../campaign-summary/README.md) §2.

| patch | change (one line) | result | verdict |
| --- | --- | --- | --- |
| **PD3/PD4** | boot-task-epilogue poll stub: the firmware's own H2D dispatcher runs | full-duplex protocol works end to end; golden boot | **base / accepted** |
| PD5-CLASS | stamp the RX template class byte 1 | fired: stamp landed, 0 deliveries | rejected (diagnostic) |
| PD5B-MGMT | rewrite the two management class==1 compares to accept 7 | fired: still 0 `g1 id13` | rejected as fix |
| PD5C | arm-gated Gclass open + class-1 stamp at CA `0xB99CC` (+PD9 counters) | unarmed boot clean; **armed fire: still zero auth** (drop upstream of class) | correct experiment, not the fix |
| PD6_5G / PD6B | 5G interval `movs #0x64` + drive-branch nop; conditional mode-gate variant (`0aab53ae`) | PD6_5G fired: interval correct, no 5200 beacon; PD6B built, not fired | diagnostic |
| PD7 | combined 3-window image (`9c8865ea`) | built/verified | staged |
| PD8 / PD8B | force the destination split (unconditional / conditional) | both fired: AP phase degrades | **retired unsafe** |
| PD9 | delivery-funnel instrument: 8 register-preserving trampolines, per-stage counters | fired: frames **arrive** but never enter the delivery route | accepted diagnostic (closed the split question) |
| PD10 | deadline-wheel re-arm (two 2-B nops on PD6_5G) | fired: wheel re-arms (+10/s), sub-3 build/submit runs (+7/s), no beacon | not the missing piece; combined with two-cycle it made the build run |
| PD11 | frame-discriminating arm-gated redirect (host arm cell `0x108390 = 0x5A`) | fired 2x: cave never ran -> frames die upstream at the Gclass gate | superseded by PD5C |
| PD12A / PD12C | panic-slot handling: **PD12C = host-side RAM zero at phys `0x407D0AEC`** | PD12-A held; PD12-C/W-PD12C killed the first channel-expiry panic | **accepted (part of F1-closed line)** |
| PD13 / PD13R | admission bind: unconditional branch + store band object into `[vap+0x4B0]` | fired: SVC+data abort, admission table never reached; PD13R = byte-identical to PD4 | **rejected** |
| PD14 | role = 1 at record site + chain-A fall-through | fired 2x: admission complete (`0x0200000B` + MAC), **no beacon** | best admission build; superseded by the host route |
| PD15 | role window only, chain-A reverted | fired: early fault, H2D lane closed (vap_add refused) | rejected |
| PD16 | both-path build (mode 0, `0x3E9`-gate nop, role patch, fall-through) | KAT 88/88; fired 2x: firmware did not boot (garbage page) | **rejected** (exhausts the firmware-patch route) |
| PD17 | arm-gated restore cave at CA `0x1083A0` replacing the record-apply call site | built + KAT 106/106, **not fired** | the boot-safe firmware candidate |
| PD18-PAIRB | 2-byte window CA `0x84168` so the record branch falls through into chain-A | **fired 2026-11-28 11:45: both SMAC address pairs written** (`0x00000200`/`0x68693501`) + record `0x02000009` + beacon on air - **auth still timed out** | fired; the last SMAC-pair datum |
| PD18-STAGE | 4-byte hook CA `0x46450` + 44-byte cave CA `0x108280` (5G per-link bind) | built, unfired; collides by name with PD18-PAIRB | staged; **must be renamed PD20** |
| PD19 | arm-gated witness+retry cave for the 0x0065 worker's deeper gates | fired armed: gate cells 0/0 (the hooks never ran) -> the staging skip is **before** the allocations | diagnostic |

**Artifacts** (all 928,920 B, local-gitignored): vendor `7fc87e20...311b`; PD4
`cfe24bfb...037b1`; PD5 `36aded21...`; PD5B `8cbcb8fd...`; PD5C `470dfd53...c11`; PD6-5G
`6414c5c4...`; PD6B `0aab53ae...` (missing from disk per audit); PD7 `9c8865ea...`; PD8
`bcfc8a27...`; PD8B `55de6153...`; PD9 `4bdc73b4...`; PD10 `b9642722...`; PD11 `7d04e789...`;
PD13 `d08d8c5e...`; PD13R = PD4; PD14 `47809ab7...`; PD15 `eb4692b8...`; PD16 `41c75484...`;
PD17 `4fa45dab...`; PD18-PAIRB `80561b6f...`; PD18-STAGE `ef42c9ed...`; PD19 `bde65c3f...`;
`wifi_block.bin` 2,472 B `0b4ef918...`. Full table:
[campaign-summary](../campaign-summary/README.md) §3.1 + [audit](../audit/AUDIT.md) §1.

**The boot-safety lesson (each cost a fire).** Every rejected patch that touched the
create/`set_mac` path broke the boot or the H2D lane (PD13's store corrupts the per-link pointer;
PD15's early fault closes the H2D lane; PD16's gate nop stops the boot); the patches that touched
the AP-phase delivery route degraded the AP (PD8/PD8B) even when inert during the boot chain. The
pattern that works: **host-side compensation first** (role/chain-A writes, the double-`set_mac`
route - no firmware change), and when a firmware change is unavoidable an **arm-gated,
behaviour-identical-until-armed cave** built and KAT'd host-side (PD11, PD5C, PD17, PD19), with
the arm written only after AP-ENABLED + beacon and a load-line rollback to PD4. Never patch a site
that executes during boot; never fire a create/`set_mac` patch without a boot-safety decode.
[campaign-summary](../campaign-summary/README.md) §2; [wifi-rx-post-class/PD8-BOOT-SAFETY.md](../wifi-rx-post-class/PD8-BOOT-SAFETY.md).

### 2.6 What the firmware does not do

The firmware builds, stages and commands the beacon but the **hardware** fetches it; the firmware
stamps the per-VAP TBTT and posts the SMAC beacon-update command but the MAC's own TBTT engine
decides whether it goes on air; the firmware has an admission hash DB but the **hard MAC's
comparator** decides whether a unicast frame is admitted; the firmware has no installer for the
band-1 MAC-start callback slot (`G+0x370` NULL by design); and the firmware's own copy trigger for
the ETE device->host mirror never runs on our boot (which is why the host reads D2H directly).
Those are not missing decodes - they are the firmware/hardware boundary (§5).

---

## 3. The host driver - our clean-room stack

### 3.1 Architecture and components

The host stack is a set of original C modules (GPL-2.0, `vermagic 6.18.60 SMP mod_unload ARMv7
p2v8`, no vendor object code, no blobs) layered bottom-up. Each layer was its own lane with a
host selftest, a compile gate and an attended fire recipe.

```
cfg80211 (kernel)  <-- hi5622_wifi.ko (one module at a time on the bench)
  + AP start / VAP ladder        (vap_add, ap_chan, ap_ssid, ap_cfg, vap_start, band start, interval)
  + RX parse / mgmt carrier      (g1 id13 -> cfg80211_rx_mgmt; g0 id6 TX control block + frame)
  + STA ops / data plane         (sta_ops, data_tx, eapol_rx, dp rings, TXQ sync, RX drain)
  + HE caps / BA / RC / TWT / DFS / app-IE feature rungs
  + hcc_core state machine       (boot latch -> ready pair -> TXQ sync -> active; PM; heartbeat; CECE)
  + transport                    (PCIe RC window map, ETE SR/DR rings, D2H direct-read service, mailbox)
  + platform glue                (pcie-luofu RC + GPIO reset pulse, CRG, pinctrl, DTS)
```

| component | what it is | doc/lane |
| --- | --- | --- |
| **transport (pciet)** | PCIe/ETE skeleton: BAR window map, endpoint enumeration, firmware upload/verify (928,920 B, diffs=0), CPU release (`0x5A5A`), D2H gate, ETE SR0/DR0 rings (`0x8360c000`/`0x83634000`, depth 32), H2D doorbell; bench-verified stages A/B1/B2 | [wifi-transport-port](../wifi-transport-port/REPORT.md) |
| **hcc_core** | the complete post-ready protocol state machine as portable C99 + kernel adapter; 528-check fake-BAR0 selftest; the CECE policy, coalescing, timeouts, ring wrap | [wifi-hcc-core](../wifi-hcc-core/README.md) |
| **hcc service** | the service wrapper around the transport (the module the bench loaded for the first working duplex) | [wifi-hcc-service](../wifi-hcc-service/README.md) |
| **d2h direct** | direct-read D2H receive service: poll the device group-A DR rings through BAR0, decode the 12-byte header, deliver the ready pair and `g1` frames | [wifi-d2h-direct](../wifi-d2h-direct/README.md) |
| **driver-clean** | the merged, self-contained transport+protocol core (no build-time patching, no duplicate module names) | [wifi-driver-clean](../wifi-driver-clean/README.md) |
| **cfg80211** | wiphy registration gated on the ready handshake, real netdev VAP model, 39-op cfg80211<->HCC message map, `-EOPNOTSUPP` stubs for unwired ops | [wifi-cfg80211](../wifi-cfg80211/README.md) |
| **AP start / VAP ladder** | the ordered host messages for AP start (create, vap_add, vap_start, ap_ssid, ap_cfg, band start, interval re-stage, mode/state), with fail-closed gates and the `vap_two_cycle` bind cycle | [wifi-ap-start](../wifi-ap-start/README.md), [wifi-ap-mgmt](../wifi-ap-mgmt/README.md), [wifi-vap-order](../wifi-vap-order/README.md), [wifi-two-cycle](../wifi-two-cycle/README.md), [wifi-setmac-order](../wifi-setmac-order/README.md) |
| **RX parse** | `g1 id13` full-frame decode (12+48+MPDU), channel/RSSI/len extraction, delivery to `cfg80211_rx_mgmt`, the `rx_chan_check` fix for the unset per-chip channel cache | [wifi-rx-payload2](../wifi-rx-payload2/README.md), [wifi-rx-chan-fix](../wifi-rx-chan-fix/README.md), [wifi-mgmt-carrier](../wifi-mgmt-carrier/README.md) |
| **datapath** | MAC host-interface rings, TXQ table + key-`0x0320` sync, `dp_probe/dp_setup/dp_txq_sync`, TX publish, RX arm/drain | [wifi-datapath](../wifi-datapath/README.md), [wifi-datapath-bringup](../wifi-datapath-bringup/README.md), [wifi-dp-air](../wifi-dp-air/README.md) |
| **STA ops** | `.add_station`/association glue, the STA-mode ladder | [wifi-sta-ops](../wifi-sta-ops/README.md), [wifi-sta-mode](../wifi-sta-mode/README.md), [wifi-r2r3](../wifi-r2r3/README.md) |
| **feature rungs** | HE caps, BA, rate control, TWT, DFS/160, app-IE, monitor (each a fail-closed patch + host tests + fire recipe) | [firepack](../firepack/README.md) |
| **platform** | pcie-luofu RC driver (patch 013/013a incl. the GPIO reset pulse), CRG, pinctrl, thermal, FMC, boot selector, restart, DTS | §1.8; [SKELETON-SMOKE.md](../../SKELETON-SMOKE.md) |

### 3.2 Knobs (module parameters and gates)

The stack is deliberately fail-closed: every new behaviour is a module parameter defaulting to
inert, and every experiment has a before/after readback. Representative knobs (names are the
committed ones; full lists in the lanes and in each module's `modinfo`):

| knob | default | effect |
| --- | --- | --- |
| `ctx_create_band` | 0 | binds the C2 (`h2d_ctx_create`) to band 1 so the 2.4 GHz VAP list stays empty (the band-VAP resolver requires count == 1); the fix for the "count=2" G2 block |
| `vap_add_body6`, `vap_wait_valid` | 0 | create-body byte 6 = 2 + wait for the set_mac precondition (the D1 line) |
| `vap_two_cycle` | 0 | create-first order + a minimal second bind cycle after the band publish (the 5G staging fix) |
| `vap_order_fix` | 0 | the reorder that was measured to deadlock the channel worker (kept for the record) |
| `vap_start_first` | 0 | legacy add vs plan add (the count=2 regression) |
| `set_mac_twice` | 0 | host route: post key `0x0000` twice with a host write of the mode byte between them (chain-A then admission record), restore the mode byte |
| `role_temp_write` | 0 | H2 variant: temporary per-link byte write inside `set_mac_twice` |
| `set_mac_post_bind` | 0 | re-post the same 36-byte set_mac after `bind_cycle`, with the gate words read/asserted |
| `state4_post_start` | 0 | post `0x0073 vap_state_syn=4` after the `0x0065` (the vendor's per-VAP RX-enable order) |
| `rx_chan_check` | 1 | 0=off / 1=strict channel gate on `g1 id13` (the unset-cache fix) |
| `mgmt_filter` | 0 | translate cfg80211's mgmt-subtype bitmap into the firmware `g0 id1 key 0x02EA` filter |
| `sta_ops`, `eapol_rx`, `data_tx`, `wpa_keys` | 0 | R2/R3 association and data-path rungs (merged, not fired to completion) |
| `he_caps`, `band5g`, `vap5g`, `ba_enable` | 0 | HE advertisement, 5 GHz band enable, BA skeleton |
| `rx_parse` / `mgmt_rx` | 1 / 0 | the two management-delivery paths (parse vs legacy) |
| `autoload` (image policy) | 0 | nothing loads at boot in the final images |
| arm cells (e.g. `0x407C0390 = 0x5A`, `0x407C02A8 = 0x5A`) | unset | the arm-gated firmware caves' host arming cells |
| command-line gates (`luofu_pie.arm=1`, `luofu_switch.egress=1`, `luofu_gmac.hwinit=1`, `luofu_smp_*`) | off | the platform drivers' write gates (upstream series: probe-refusing by default) |

### 3.3 Proven capabilities (hardware-validated, in order of establishment)

1. **PCIe**: both RC links train (`LTSSM 0x11`), both `59e7:0005` endpoints enumerate, the board
   GPIO reset pulse is the enabling trick, and a devicetree hog alone reproduces it. [V\*]
2. **Firmware boot from the host**: 928,920 B upload+verify (diffs=0), CPU release `0x5A5A`,
   handshake page golden `0x86807FEF/7/2/0xABCD`, state 1, exception mask 0. [V\*]
3. **Ready handshake**: D2H `g4 id1` + `g4 id2` (payload `0x01060850`) decoded and latched. [V\*]
4. **Full-duplex HCC**: H2D frames posted and consumed in 0 polls; the firmware answers with new
   D2H frames (`g1 id3` 36 B, `g1 id0x12` 40 B). [V\*]
5. **First real firmware VAP**: `g0 id7 user_add` 180 B consumed, VAP committed. [V\*]
6. **cfg80211 wiphy + netdev**: `iw phy` enumerates phy0 (2.4: 13 channels; 5: 19 LU-plan
   channels), interface add/del works (ifindex 7, addr `02:00:68:69:35:01`, managed). [V\*]
7. **Real scan results**: scan request consumed, `g1 id17` channel results + `g1 id15` beacons
   decoded into cfg80211 BSS (12 entries). [V\*]
8. **Live AP**: hostapd AP-ENABLED with the four AP-start frames consumed 0 polls (ssid
   `cudy-ap-test`, then `cudy-ap-test-he`). [V\*]
9. **2.4 GHz beacon on air** (independent host observer) and **802.11ax live**: HE Capabilities
   (HE MAC `0x00011a081044`, HE PHY `0x00200e926f09ef08110c00`) + HE Operation (params
   `0x003FF4`, BSS Color 25). [V\*]
10. **RX delivery (F1 closed)**: four D2H `g1 id13` full-frame messages in one boot, zero
    exceptions, page golden, mask 0; our own parser then delivers real client management frames
    (probe requests at scale) to `cfg80211_rx_mgmt`. [V\*]
11. **Unicast-admission machinery written from the host, no firmware patch**: the 12-byte record
    (`0x0200000B` role-1 route, reproducible 3/3) and both SMAC address pairs (`PD18-PAIRB`). [V\*]
12. **5 GHz chain**: wiphy/regdomain (country US, 5 GHz IR), vendor message order, channel worker,
    VAP object, 0xF7 descriptor table, P/O/R RF chain, **RF programmed** (mode 3 + the exact
    ch36-64 image), beacon state present, **descriptor staged** (`entry1+0x48 = 0x0201D1A8`), arm
    registers written to the armed values, TRX open. [V\*]
13. **Scan/assoc plumbing**: STA ops, association ladder, WPA3-SAE per-fire modules, dnsmasq on
    the AP. (Association itself never completed - see §5.1.) [V\*]
14. **Data path**: TXQ sync, TX frame published to the ring (wptr 0->1), MAC consumer does not
    advance rptr (**POST-ONLY**); the wired SoC path works through the CPU-copy mirror and,
    separately, the W22 native-forwarding line. [V\*]

**The ceiling, stated exactly.** With the AP up and the beacon on air, a client's **unicast auth
is never received** (2.4 GHz) and the **5 GHz beacon never reaches the air**. Everything upstream
of those two doors is proven live. §5 gives the decoded boundary for each.

### 3.4 The images (bench deliverables)

| image | identity | contents / status |
| --- | --- | --- |
| **W27b** | container `4af1d1fa` | 6.18 kernel + dma-ranges, pair B (2026-11-23); the PCIe/endpoint baseline - **history** per STATUS §3n |
| **image #1** | container `ae5e28bf`, 6,922,559 B; kernel `13e81214` (slot `1794a531`); rootfs UBI `ff9f3e1c`; 83 packages (iw 6.17, hostapd-mini v2.12, cfg80211.ko, combined dp-air+AP-start v7 driver `51608fd5`) | **FLASHED + VALIDATED** 2026-11-27 (AP-ENABLED with zero /tmp deployment) - the current pair-B image |
| image #2 | container `8ba1ad22` | host-verified 84/84, not flashed |
| **image #3** | container `4cd85b5d`, 7,843,840 B; kernel **UNCHANGED** `13e81214`; rootfs UBI `90ae340c`; squashfs `ecbba4f9`; installed module `a717c86d` (64 params) / active `545192df`; cfg80211 `bc4d9c73` (regdomain fix); hostapd `fef44f3b` (802.11ax build) | host-verified 129/129, selftest 102/102, three byte-identical bakes; **not flashed** - the next image deliverable |
| earlier finalized images | `e893c388` (first 6.18 boot), `39424b94`/`974e6ca6` (working CPU-copy network, canonical 2-CPU), `a6b57361`/`45d248ff`/`6cf5de37`/`5bd06925`/`5d2c5476`/`75868fe0`/`6cb3d908`/`50023446` (W-gate + W22 native-forwarding proofs), `5800c9ab` (M1a), `14791958`/`a24ba64e`/`28034919`/`437a0766`/`e924f8a6`/`e9de3f80`/`851b3721`/`4e7cab94`/`4a38b497`/`603fcded`/`6aac...` (trace/gate campaign) | all local evidence, most gitignored; identity in [EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md) |
| upstream artifacts | 001-017 container `362ca4ec` (6,185,262 B), slice `e0826f8e`, rootfs `97ba0488`, trailer `0cf73b47`; later 001-026 image `26dde6fe`; release line 51-patch L1 (see §6.5) | host-built only, **never flashed/booted**; the container carries a NOT FLASHABLE marker |

**Install channels** (both proven): (a) the stock config-backup crypt (a crafted encrypted backup
through LuCI System->Backup->Restore gives root on stock; the documented fallback installer -
[cudy-backup-root](../cudy-backup-root/REPORT.md)); (b) the A/B path: write the inactive pair from
the stock root shell, `fw_setenv bootflag` + selector cell together, verify, and keep the vendor
pair as rollback. Recovery stays physical (RESET + TFTP, `recovery.bin` = the vendor 2.5.24
sysupgrade). [HARDWARE-IDENTITY.md](../../../../HARDWARE-IDENTITY.md); [SELECTOR-0x21.md](../../SELECTOR-0x21.md);
[../loader-re/REPORT.md](../loader-re/REPORT.md); [RUNBOOK.md](../../../../RUNBOOK.md).

### 3.5 Bench tooling and fire discipline (the operating system of the project)

- **Physical invariants**: UART read-only (host->router TX dead, burnt resistor; never transmit);
  the bench link is identified by MAC, not name; recovery is the physical RESET-counter + TFTP
  door with a human present; never flash a v1/MediaTek image; never read the RC misc window; never
  write CA `0x400392f0`; never `rmmod` the vendor modules (they panic deterministically); keep
  `hi_kpinctrl`. [BENCH-FACTS.md](../../../../BENCH-FACTS.md) §6.
- **Fire discipline**: one variable per fire, a written hypothesis, `tools/fire-preflight.sh`
  PASS, recovery armed, a validity marker in the UART capture (our uImage `Data Size`/`Image Name`
  **plus** our kernel output - `Uncompressing Linux` is the stock fallback, not us), and a ledger
  entry per fire. [LESSONS.md](../../../../LESSONS.md); [PLAN-FULL-REVERSAL.md](../../../../PLAN-FULL-REVERSAL.md)
  "Operating rules".
- **Soft cycle**: `sync; sync; reboot -f` returns the box in ~30 s and replaced the physical
  power-cycle for routine firmware-variant tests; it is not a replacement for the recovery door.
  [BENCH-FACTS.md](../../../../BENCH-FACTS.md) tail.
- **Key tools**: `tools/{uart-capture,bench-link,recovery-card,fire-preflight,fire,session-brief,apstart-guard}.sh`;
  `hi5622-bar0read`; `tools/bench-inventory.sh` (600-read read-only inventory, 145/145 tests);
  `tools/first-install-stock.sh` (144/144 mocked); `wifi-bench-tooling/tools/fw_patch_builder.py`;
  the lane KATs. [TOOLING.md](../../../../TOOLING.md).

### 3.6 What our stack does not do

No mac80211; no native switch forwarding in the shipped bench image (the CPU-copy mirror is the
bench path; W22 native is the release line); the MAC TX consumer does not consume (POST-ONLY); no
association/4-way/ping on the bench; no monitor mode (the vendor has none to port; a local-mirror
prototype exists); spectral PSD decode incomplete; 160 MHz/DFS/TWT/BA/RC are decoded and staged
but not proven end-to-end; the firmware is the **PD4 research image** (patched; never packaged);
and the whole Wi-Fi stack depends on the closed firmware blob whose licence is unresolved [X].

---

## 4. The vendor's stack (the reference decode)

### 4.1 The vendor Wi-Fi module architecture

Measured on the shipped `hi5622v100_wifi.ko` (3,564,728 B, unstripped, `vermagic=5.10.201`,
`license=GPL`, `depends=hi5622v100_plat`): **3,847 functions / 1,243,224 B of code**, by prefix
`hmac_` 1853, `wal_` 990, `mac_` 299, `hdpp_` 208, `alg_` 199, `shuangta_` 97, `hal_` 93, `oal_` 42,
`oam_` 33; 4,330 strings in the `wal_`/`oal_`/`hcc_`/`bal_`/`hmac_`/`dmac_` namespaces.
**It is not a mac80211 driver**: 15 distinct cfg80211/wiphy symbols, *zero* `ieee80211_` symbols,
and it allocates/registers its own netdevs (`alloc_netdev_mqs`) with an `ieee80211_ptr` purely for
cfg80211 bookkeeping. It imports **211 symbols through the vendor namespace `HW_RTOS_NS`** (the
only module that does) - the single strongest argument for the vendor-source path over a port.
[V] [PORT-SURFACE.md](../../PORT-SURFACE.md); [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §2.

### 4.2 The vendor module set and load order

58 GPL-declared modules under `/lib/hisilicon/ko`. The load order in `/etc/rc.d/luofu` **is** the
dependency graph [V] [VENDOR-STACK-ON-MAINLINE.md](../../VENDOR-STACK-ON-MAINLINE.md):

```
ksecurec  ->  hi_basic  ->  { hi_kpinctrl, hi_sysctrl, hi_acp, hi_kpie,
                              hi_lsw_pub -> hi_lsw_dp -> hi_lsw_pfe,
                              hi_kmdio -> hi_kphy -> hi_kmac,
                              hi_kcfe_pub -> hi_kcfe_lrn(+l2/l3/l4/mc/mc_list/vxlan)
                                 -> hi_kcara -> hi_khslink,
                              hi_swa (switchdev+rootif glue, loaded last),
                              hyfi_bridging (+ hi_netif, hi_kmsgcenter, hi_kipc),
                              hi5622v100_plat / hi5622v100_wifi (+ hcc/wifidrv components) }
```

Measured `depends=` examples and sizes are in [LSW-SPEC.md](../../LSW-SPEC.md) §2.2. The lab
kernel loaded 19 preloaded modules `ret=0` and later a 22-module chain produced a working router
on our kernel (`br-lan` 192.168.10.1/24 with `eth0 vap0 eth1 vap3 vap8 eth2 vap11`, ping 3/3) -
the counter-example at the v17 ceiling.

### 4.3 The vendor userspace

OpenWrt 22.03.6 with a vendor layer: procd/preinit/`mount_root`, the vendor rc.d chain,
`/etc/rc.d/luofu` module loader, `hsan_appm`, `wandetect`, hotplug `08-wan-detect`, `hyfibrd`
(HYFI netlink), `hi_cfm` (`/proc/hsan/*` DFX), LuCI (modified Lua), the Wi-Fi scripts
(`wifi_cal_init.sh`, `hi5622v100_cal_get.sh`) and the calibration files
(`/usr/local/factory/hi5622v100.cal`, `wifi_cali_data*.kv`). The kernel-visible contracts that
leak into driver design: `/proc/hsan/net/swa/wan_port` -> rootif chain; HYFI's private netlink;
HSLINK's interface lifecycle; the CFE FDB/port dumps. Full decode:
[wifi-vendor-userspace/REPORT.md](../wifi-vendor-userspace/REPORT.md);
[vendor-userspace](../vendor-userspace/REPORT.md); [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md) §5-§7.

### 4.4 The vendor boot → AP flow (the reference we mirrored)

| phase | vendor behaviour (decoded) | source |
| --- | --- | --- |
| kernel | vendor 5.10.201 + 58 GPL modules, `hi_rc.d/luofu` loads them; HSLINK/rootif establish interfaces | [VENDOR-STACK-ON-MAINLINE.md](../../VENDOR-STACK-ON-MAINLINE.md) |
| firmware boot | PCIe enum -> reset pulse (board GPIOs) -> ROM S0/S1 -> host upload -> release -> `0xCEED` -> entries A/B -> ready pair (g4 id1/id2) | [wifi-rom-dump](../wifi-rom-dump/README.md) |
| host service | `pcie_msg`/`hcc` service, mailbox + SR-ring frames, heartbeat (`g4 id4` "HEARTBEAT" x83 in a 210 s trace) | [wifi-hcc-service](../wifi-hcc-service/README.md); [wifi-stock-h2d-census](../wifi-stock-h2d-census/README.md) |
| band bring-up | per-band C2 context, `0x0124` channel, `0xF7/0x01F7` descriptor table, P/O/R RF programme, `0x0242 green_ap` band start, per-link gates | [wifi-fw-desc-table](../wifi-fw-desc-table/README.md); [wifi-fw-rf-programme](../wifi-fw-rf-programme/README.md) |
| AP start | `0x0000 set_mac` (identity) -> `0x0064` create (mode byte 0) -> `0x0127 ap_cfg` -> `0x0006` interval -> `0x0065` VAP start (staging) -> `0x0069` mode -> `0x0073 {4}` per-VAP RX enable -> `0x07E8 chan_tx_cali` -> (2.4 beacon emits) | [wifi-vendor-cmds](../wifi-vendor-cmds/README.md); [wifi-vendor-order](../wifi-vendor-order/README.md); [wifi-vendor-assoc](../wifi-vendor-assoc/REPORT.md) |
| security | the vendor driver answers the client's auth itself (`hmac_encap_auth_rsp` + TX; no cfg80211/hostapd in the stock AP path) | [wifi-vendor-assoc](../wifi-vendor-assoc/REPORT.md) |

**The parity gap** (the campaign's biggest open decode): the stock reaches the beacon **and** an
admitted unicast path; its exact create/set_mac/state ordering is not replicated. Decoded keys to
it: the vendor **never writes the per-link byte** (so its create mode byte is 0 and its single
set_mac never enters the record branch), and its 2.4 AP index starts at 0. Our flow's circularity
was manufactured by two bench-only deltas (the forced record branch and the role write) - the
`wifi-vendor-order` lane's conclusion. [wifi-vendor-order](../wifi-vendor-order/README.md);
[campaign-summary](../campaign-summary/README.md) O5.

### 4.5 The vendor userspace findings used by the project

Two stock-level root/observation channels, documented as security research (published sanitized in
the separate CVE repo; not part of the reversal deliverable):
- the LuCI `systime` page command-injection sink (gist + `patched/*.lua`, `rpc_inj.json`);
- the broker/MQTT JWT channel forged from the `bdinfo` secret (`gist-cudy-wr3000v2-mqtt-jwt.md`,
  `tools/forge_jwt.py`, `tools/mqtt_takeover.py`).
CVE records 2026-71960/71961 were published by VulnCheck (2026-08-19) per [EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md).
These are how the project first got root on stock; they are not needed for the reversal now (the
config-backup channel + SSH serve that role).

### 4.6 GPL and the port surface

All 58 vendor kernel modules declare `license=GPL` and the GPLv2 §3 request was sent 2026-10-01
(`support@cudy.com`); **no reply, no sent copy, no receipt is held** (the single biggest evidence
gap; the follow-up letter is drafted ready to send; the Cudy GPL page returns 404;
`JETON-GPL-EMAIL.txt` has no reply). The requested-artifacts checklist (11 items) names exactly
what would unblock the port (vendor kernel tree/config/patches, module sources, the bridge patch
series, the vendor `struct sk_buff`, DTS/DTBO+U-Boot packaging, Wi-Fi driver+firmware terms, GPL
userspace/build scripts). [GPL-REQUEST.md](../../GPL-REQUEST.md);
[PUBLISH-READINESS.md](../../PUBLISH-READINESS.md). The port-surface measurement (0 mac80211
symbols, 211 namespaced imports, 4,330 vendor strings, closed 928,920 B firmware) is why the
project chose clean-room re-implementation over porting the vendor MAC. [PORT-SURFACE.md](../../PORT-SURFACE.md).

### 4.7 The vendor ABI deltas (why the hybrid lane hit its ceiling)

These are the measured vendor-kernel divergences that make the vendor modules unportable to a
stock tree and that shaped the two paths (hybrid vs clean-room) [V]
[VENDOR-SKB-BRIDGE-PORT.md](../../VENDOR-SKB-BRIDGE-PORT.md):
`CONFIG_ARM_MODULE_PLTS=n` + `-mlong-calls` (no `.plt` sections -> a stock multi_v7 kernel rejects
the modules; the fix adds zero-size sections with `objcopy`); `finit_module` syscall **379** on ARM
(not 350); `CONFIG_WIRELESS_EXT=y` (an 8-byte `net_device` field shift; the four proven offsets
`netdev_ops 0x128`, `flags 0x138`, `priv_flags 0x13c`, `netdev_priv 0x540`); the vendor
`struct sk_buff` layout (+0x74 by `len`/`data_len`, +0x78 from the header fields onward,
`skb->data 0x118` vs `0xa0`, size 0x128 derived); the four `br_*` **exported pointer variables**
(not functions) and the vendor bridge patch series plus the `net_bridge` cache at `priv+0x10`;
HSLINK/rootif interface lifecycle; and `CONFIG_CPU_SW_DOMAIN_PAN` divergence (the v6 oops). The
hybrid line reached its documented ceiling at lab kernel v17 (HSLINK creates/destroys `br-lan` in
a loop; the four hook consumers and the `net_bridge` cache are vendor patch code we do not have
[X]). The 2026-11-14 counter-example (working LAN with the **vendor** MAC modules on our kernel)
is why M2 ("no vendor network modules") is **not** met by the bench reversal.

---

## 5. The unresolved / hardware-only boundaries

This section is the honest edge of the reversal. Everything above is decoded and (where stated)
proven; everything below is either **not host-reachable**, **not decoded**, or **blocked on an
external dependency**.

### 5.1 The SMAC boundaries (the two doors the campaign stopped at)

**Boundary A - the 2.4 GHz unicast admission.** Broadcast probes pass and are delivered to
`cfg80211_rx_mgmt`; a client's **unicast** auth (RA = the AP MAC) never arrives - the box shows
zero arrivals, no RX counters moving, no exception. Everything the host can write was written and
proven live: the VAP identity (`0x0000`), the AP start, the per-VAP RX-enable state (`0x0073 {4}`
after `0x0065`), the 12-byte admission record (`0x0200000B`, reproducible 3/3, with the bucket
pointing at our row and the "M1 link/validity" candidate exonerated), **both** SMAC address pairs
(`PD18-PAIRB`: band0 `+0xEC/F0` and `+0xF4/F8` = `0x00000200`/`0x68693501`, persisting), the band
mode/RX-mode field (verified set at the correct addresses), and an on-air beacon with a real
external client (phone) transmitting three auths. Result: the auth is still dropped **before** any
firmware-visible stage. Read the evidence:
[campaign-summary](../campaign-summary/README.md) §0.2 + its correction note;
[audit](../audit/AUDIT.md) §4-§5; [wifi-macrx-admit](../wifi-macrx-admit/README.md);
[wifi-macadmit-final](../wifi-macadmit-final/README.md); [wifi-class-route](../wifi-class-route/REPORT.md);
[wifi-rxmode/REPORT.md](../wifi-rxmode/REPORT.md); ledger tail entries 2026-11-28 11:45-14:00 and
2026-11-29 19:30.

The record on **which** state drops it is not settled to one line; the honest position is a set of
eliminated candidates plus the surviving decode:

| candidate | status |
| --- | --- |
| our own `rx_parse` channel gate | **eliminated** - the `0xb0` "auth in the parser" reading was a misread (it is the transport total's low byte); the frames that arrive are probes and they now deliver. The parser fix is real and KAT-verified ([wifi-rx-chan-fix](../wifi-rx-chan-fix/REPORT.md)) |
| the firmware delivery class gate (`0xB9864`) / split / delivery route | **eliminated as the auth gate** - PD9 proved frames never enter the delivery route; PD5C armed (class stamp 1) still produced zero auth; the frames die upstream of the class |
| the 12-byte admission record / hash DB | **eliminated as the RX gate** - the record apply CA `0xF4744` has no RX-path reader; the record was written by the host and by the firmware and the auth still dropped |
| the RX-mode field (`0x0069` -> CA `0xF4EF4`, `u32[rxctx+0x2A4]`) | **eliminated** - the field is code-settable and was verified set at the correct phys; the earlier "CLEAR" datum was a mis-addressed probe |
| the band mode/status word `+0x50` accept-all write | **contested** - its accept-all write is hardware-masked (`0xFFFFFFFF` -> `0xF3FF03FF`), which the 2026-11-28 12:30 entry read as "SMAC comparator confirmed", but the 14:00 correction read the whole +0x50/+0x54 path as a red herring ("the 2.4 is code, not silicon") and the latest lanes still list it as a live candidate; never read directly ([wifi-macadmit-final/PROBES.md](../wifi-macadmit-final/PROBES.md) P1-P15) |
| the SMAC per-address receive admission (pair A/B comparator) | **leading decode** - the hard MAC's only own-address state is the per-band chain block; pair B has exactly one writer family (the set_mac chain-A branch) and our flow's pair-B write reached the block but not the admission; PD18-PAIRB wrote both pairs and the auth still dropped, so this is now "inside the SMAC" rather than "a host write we missed" ([wifi-macrx-admit](../wifi-macrx-admit/README.md)) |
| vendor parity (create mode 0 + one set_mac, no role write) | **untested end-to-end** - the vendor-order decode says this is what the stock does; our closest reproduction (state-4 + record + pairs + beacon) still fails, so the parity gap is in the ordering/state the vendor's own boot establishes before the AP start |
| the vendor's runtime per-station MAC-set messages (`0x0F`/`0x10`, handlers `0x5E2CA`/`0x62F5A`) | **cannot be the cause** - they are sent only when a client associates, i.e. after the first auth |

> **Update 2026-11-28 (late) - three of the rows above are settled, read this before the table.**
> (a) **The vendor parity WAS tested end-to-end** and passed: `stockparity`+`ap_mlme` fired the
> **stock's exact setup** - the bandwidth byte = 2 in both writers (`mctx[0x12] = 2`), the FSM
> `3 -> 1` with the `0x0124` re-post + the `0x015D {1,0,0,0}` + the late `0x0073 {1}` immediately
> before the `0x0065`, the 17-step plan - proven against the stock's own 1,129-record H2D capture
> ([wifi-stock-diff](../wifi-stock-diff/REPORT.md), [wifi-stock-parity](../wifi-stock-parity/REPORT.md)).
> **The client's auth still timed out** => the CPU0-side setup is now at exact parity and is NOT
> the remaining difference.
> (b) **The SMAC comparator question is answered**: the SMAC core's firmware contains **no
> admission comparator** (0 byte-swap instructions, 0 constants from the band0 address block, no
> per-user pointer comparison - [wifi-smac-rev](../wifi-smac-rev/REPORT.md)); the receive-admission
> decision is silicon above the SMAC core. The SMAC-side **response** gate is
> `FUN_00004DA0` (`u8[entry+0x115]==0` + `u32[entry+0x40]!=0`); its frame-class-8=ACK mapping is
> `[I]`. A host write to the SMAC's DTCM **faults the SMAC** (the F2 fire's mask `0x3db50010`), so
> that gate is not a safe live-write target.
> (c) **The one missing reference** is the stock's own boot with a real client (a physical,
> human-attended step): it is the ground truth of the working ACK path and the only remaining
> source that cannot be reconstructed host-side.

**Decisive next steps** (all defined in the lanes, none fired): the macadmit-final P1-P15 read-only
probe pack (one boot, names which of mode/status/comparator), then a host write of
`0x403FA050/54 = 0xFFFFFFFF` after the AP start under decision rule D2, or the macrx-admit P4 scan
+ pair-B host write at the (band, idx) that holds pair A, or the vendor-parity line
(`vap_add_body6=0` + one `set_mac`), or the 2-byte firmware fallback. If all fail, the boundary is
the SMAC's comparator hardware and the only route left is vendor silicon documentation or a
different firmware build.

**Boundary B - the 5 GHz on-air emission.** The staging gate was crossed deterministically by the
host (`vap_two_cycle=1` + `ctx_create_band=0`: bind lands G1 `0x0015E570` / G2 `0x00175A18`,
`entry1+0x48 = 0x0201D1A8`, per-link record `0x00010010`); the beacon **build** then ran for the
first time (PD10 + two-cycle: `+0x116` interval stamp non-zero, `state[0x60]` sub-3 tick
advancing, wheel re-arm `state[0xd]`), the arm registers were host-written to the exact armed
values (`0x4010C220 = 0x1039`, `0x40114548 = 0x6101`, `0x4010E150 = 0x33`, `0x4011480C = 0x5`),
the TRX triplet open (`0x33/0xFF/0xFF`), AP-ENABLED, page golden, mask clean - and **no 5200 MHz
beacon is on air** (independent host observer = 0). Read:
[STATUS.md](../../../../STATUS.md) §3n; ledger 2026-11-28 16:00/16:40/17:45/20:40;
[wifi-5g-emission](../wifi-5g-emission/README.md); [wifi-fw-macair](../wifi-fw-macair/README.md);
[wifi-5g-tbtt](../wifi-5g-tbtt/README.md).

Two readings coexist in the record, and both are honest:
1. **The firmware-internal door (host-reachable in principle):** the `0x0065` worker's staging
   skip happens **before** the G4/G5 allocations (PD19 armed fire reported the gate cells 0/0 =
   hooks never ran; the `+0x116 = 1` witness proves the block was skipped or stopped before the
   record was created; the `wifi-beacon-stage`/`wifi-stage-gates` lanes narrow the gate to the
   module-context/ordering state and built PD18-STAGE (rename PD20) as an arm-gated cave, and a
   host write of the same two RAM words is the cheaper rung). If the staging can be made to
   happen at the **right instant** (a second bind cycle at the right point, or the PD20 cave), the
   build may follow without patching the MAC.
2. **The hardware door:** once staged + built + armed + TRX-open, the residual is the **SMAC
   hard-MAC TBTT/descriptor fetch** - hardware state the host cannot write and the firmware does
   not control (the M-pack fire read the TRX open and every host/firmware-reachable gate open).
   The current consolidated position ([STATUS.md](../../../../STATUS.md) §4, campaign close) is
   this hardware reading.

**Decisive next steps**: fire PD20 (renamed PD18-STAGE; arm cell `0x407C02A8 = 0x5A`) on a
beaconing boot with the pre-start read; or the host-write rung of the same two words; then the
read-only TBTT probe pack ([wifi-5g-tbtt/PROBE-PACK.json](../wifi-5g-tbtt/PROBE-PACK.json)) to distinguish
"staging skipped" from "staging cleared by a VAP stop" (the VAP stop CA `0x87024` is the only code
that clears `entry+0x48` and `+0x6C4/+0x6C6`).

### 5.2 The PHY / RF / other block boundaries

| boundary | what is missing | why it is hard |
| --- | --- | --- |
| per-PHY firmware patch | `lsw/hi_ephy_%xv%x.bin` is undecoded; the PHY's per-PHY calibration overlay is a vendor binary | no source, no public dump; the PHY works with the stock patch loaded by the vendor userspace |
| RF register semantics | many RF registers are written from the decoded per-band image but not understood individually; band-programme timing/sequencing partially decoded | writing them blindly is unsafe (PIE/AHB wedges are physical-recovery-only) |
| the ETE hardware start | the device-ETE status/send words are hardware-authored; the host cannot author them; the firmware copy trigger never runs | hardware state, not code |
| ACP coherency | whether hwver 0x250 needs the ACP programming path (recovered in the v300 init path only) | bench-only experiment under traffic |
| NAND ECC/OOB/QE | whether FMC ECC type 1 is a host engine or on-die pass-through; OOB bytes from DMA; quad-enable after die reset; 15 undecoded init words | vendor chip behaviour, no documentation; a wrong write is destructive |
| LSW table contents | EQM queue-table contents for qid->egress, L2 table format, per-port VLAN/PVID storage, IFC row encoding, ACL semantics | reverse-engineered code shape only; needs read-after-write experiments the vendor image does not exercise |
| PIE descriptor variants | TX type-1/2/3 + TSO branches, RX flag semantics, TX egress queue handle | no vendor traffic generator; needs a controlled peer |
| vendor `sk_buff` private bytes | 0x51/0x53/0xb4/0xb8 semantics (`hi_cfe_intf_rx` expectations) | RE notes were not committed; re-derivation needed before citing |
| boot-chain unknowns | semantic names of the trailer descriptor fields +24/+28, the hard-checked `32` constants, the 628-byte post-container slot region, how `root=`/`ubi.*` reaches the kernel, whether the stock TFTP recovery can write an arbitrary image | requires an attended novel-trailer boot and read-only loader work |

### 5.3 The decoded-but-not-proven ledger (grade [I]/[U])

Everything in §2.4 marked "decoded" but not "live/proven" is [I] or [U]. The largest items:
association (STA ops decoded, never completed), WPA2/WPA3 handshake (framing decoded, WPA2-AP GTK
reached, association blocked), BA end-to-end (no peer), rate-control readback (one fire away),
TWT agreement (blocked on the RX gate), 160 MHz/DFS (selector never fired), native switch
forwarding in the shipped image (W22 is the release-line proof), persistent overlay on the shipped
image (proven on the release line), and every upstream artifact (never booted/flashed).

### 5.4 The external / non-technical boundaries

- **Vendor source [X]**: the GPL request has no reply; the bridge/HYFI patches, the `sk_buff`
   definition and the Wi-Fi driver/firmware terms are unavailable. A reply would convert several
   [U] rows to port work and would change the schedule more than any code decision.
- **Firmware licence [X]**: the 928,920 B blob's redistribution terms are unresolved; the
   research image (PD4) is a RAM load and never ships.
- **Publication [X]**: the root repo is private research material; the published half is **not
   ready** (vendor `.o` files remain in the pre-policy history pending an optional purge; GPL-2.0
   text/SPDX/DCO and the provenance statement are open). [PUBLISH.md](../../../../PUBLISH.md);
   [PUBLISH-READINESS.md](../../PUBLISH-READINESS.md).
- **Owner decisions**: MAINTAINERS/DCO identity, the curated sync + push, the history purge, the
   upstream posting, the attended v4 target boot.

---

## 6. Full artifact / pin index

**Rules.** Artifacts are **not committed**: vendor blobs/modules, the built `.ko`s, the patched
firmware, images and captures live under local gitignored roots (`~/vapmacfire`, `~/beaconvar`,
`~/mgmtcarrier`, `~/doublemac`, `~/h2role`, `~/admitpatch`, `~/recordapply`, `~/firepack`,
`~/beaconchain`, `~/beaconstage`, `~/macrxadmit`, `~/stagegates`, `~/rxchanfix`, `~/fwpatch*`,
`~/firmware-rescue`, `~/recovery-extract`, `~/r2r3`, `~/subsystems`, `~/rxmode`, `~/classroute`,
`~/vendororder`, `~/audit`, `~/vendorcmds`, plus `build/`, `dumps/`, `firmware/`, `rootfs-*/`).
The repo tracks pins, recipes, sources and logs. `/tmp` is not evidence. All shas below were
re-verified byte-exactly (45 artifacts, 0 mismatches; 21/21 manifest checks) in [audit](../audit/AUDIT.md) §1.

### 6.1 Firmware images (all 928,920 B; `CA = file offset + 0x40000`)

| pin | sha256 | purpose / status |
| --- | --- | --- |
| vendor `FIRMWARE.bin` | `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` | the pinned vendor blob; every PD image derives from it |
| **PD4** | `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` | deployed research base (init-guarded boot-task poll); never packaged |
| PD5 | `36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125` | class patcher (fired; rejected) |
| PD5B | `8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34` | class compares (fired; negative) |
| PD5C | `470dfd536bebc4c698f837b7acfdd2547e2c0caa00fe941894a6c3ef31351c11` | arm-gated class fix (unarmed boot clean; armed fire fired, no auth) |
| PD6-5G | `6414c5c430616c31...b0feacc1` | 5G interval `movs #0x64` + drive nop (fired; no beacon) |
| PD6B | `0aab53ae9b970c87...1da41b4` | conditional mode-gate variant (**missing from disk** per audit) |
| PD7 | `9c8865ea1e9f6189...c9f6f2e9` | combined 3-window image |
| PD8 | `bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd` | split force (fired; unsafe) |
| PD8B | `55de6153bde8f568f91ea18933829ae47821fee9ebea36799195b3100b5f48e2` | conditional split (fired; degraded) |
| PD9 | `4bdc73b4107f6ae1ed7eb994c350ecfd7f965991969919fab449b62105cdb771` | delivery funnel instrument (fired; diagnostic) |
| PD10 | `b964272250d84c62...c5f4ee07` | deadline-wheel re-arm (fired) |
| PD11 | `7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e` | frame filter (fired; cave never ran) |
| PD13 | `d08d8c5e0db45c488a2cee47f4b5b4d4996e81f6ba03f6d9774e594ca80a4408` | admission bind (fired; faulted) |
| PD13R | `cfe24bfb...` (= PD4) | revert / rollback image |
| PD14 | `47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264` | role + chain-A (fired; admission complete, no beacon) |
| PD15 | `eb4692b819259db7dd60529c9b4fbabdd6f8d0d8f999a202574a1ada170166de` | role-only (fired; H2D closed) |
| PD16 | `41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2` | both-path (KAT 88/88; fire broken 2/2) |
| PD17 | `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9` | arm-gated role restore (built 106/106; not fired) |
| **PD18-PAIRB** | `80561b6fa933c9411ac504273ddeb622879204fbc611f204cc7348b0969b4198` | the fired both-pairs image (2026-11-28 11:45) |
| **PD18-STAGE** (rename **PD20**) | `ef42c9ed08961522abf65941b09bec3d69aa5ca65646598bf7a961e585441a1d` | 5G per-link bind cave (unfired; the name collides - see §7.4) |
| PD19 | `bde65c3fe748fac3...e5d4e77157` | arm-gated witness+retry cave (fired; gate cells 0/0) |
| `wifi_block.bin` | `0b4ef9188fc1c916...6145b32` (2,472 B) | the 618-word vendor PHY/custom block staged via `mkblocks.py`; local only |

### 6.2 Campaign driver modules (`hi5622_wifi*.ko`, all `vermagic 6.18.60 SMP mod_unload ARMv7 p2v8`, `depends=cfg80211`, GPL, built with 0 warnings)

| module | sha256 | size (B) | params | purpose |
| --- | --- | ---: | ---: | --- |
| `beaconvar2g` | `1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59` | 387,980 | 69 | 2.4 determinism (band-generic gates + green_ap + `ctx_create_band`) |
| **F1-closed** (`vapmacfire` t3) | `e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124` | 407,112 | 75 | identity + mode/state + `chan_tx_cali` + channel-first; the F1 closure artifact |
| `rx_parse` (rxpayload2) | `6ad591187fe53c3796352829635e1ebfd13abe6195a24f23f991fdbfb72b7ead` | 411,536 | 76 | `g1 id13` decode + cfg80211 delivery |
| mgmt-carrier single | `cba8b73cb9e92c5d58b05a7e07743e55e551cbe76e3b7026587ff47893096dbf` | 411,568 | 76 | `.mgmt_tx` channel fix, lenient RX decode, completion observer, `mgmt_filter` |
| mgmt + rx_parse | `2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3` | 415,996 | 77 | the turn-2 fire artifact |
| **D1** (`combined-admit`) | `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3` | 418,488 | 79 | + `vap_add_body6=2` + `vap_wait_valid=1` |
| **double-set_mac** | `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b` | 423,896 | 80 | + `set_mac_twice=1` (wrote the record on PD4) |
| **H2 role** / r2r3 | `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c` | 427,528 | 81 | + `role_temp_write=1`; also the R2/R3 base (`sta_ops`, `data_tx`, `rx_parse`) |
| `rxchanfix` | `641518c5bece5b2a...faa3707` | 427,868 | 82 | `rx_chan_check` (the unset-cache fix) |
| `setmacorder` | `6f57531ee43d1f3fd7e4ea2914f541574b341b6bc0c3eb396bc89b973830d966` | 447,728 | 85 | `set_mac_post_bind=1` |
| `state4` | `059f07f9...` | — | 85 | `state4_post_start=1` (the vendor-order RX enable) |
| `all-patch` | `5b587949...` | 308,080 | 47 | the final all-patch clean-room module (one-boot hardware-validated) |
| image #3 module | installed `a717c86d` / active `545192df` | 358,544 / 379,092 | 64 | 5G F2 chain + `he_caps` + BA skeleton + RX watermark |
| firepack rungs | `w3knob 0e237c62` / `beaconfix3 32b1655c` / `dfs160b 006a94cf` / `monitor2 8e797417` / `ba-tx 234b3d4b` / `ba-skeleton 7846084` / `rc2 3d43a3cd` / `twt ed13145a` / `app-ie 2a2fff35` | — | 58-68 | the 9 staged feature rungs (+9 lineage controls; `firepack/verify.sh` 18/18) |

### 6.3 The image / container pins

| artifact | size (B) | sha256 |
| --- | ---: | --- |
| image #1 (self-contained, **flashed**) | 6,922,559 | `ae5e28bf...` (kernel `13e81214...`, rootfs UBI `ff9f3e1c...`, module `51608fd5...`) |
| image #2 | — | `8ba1ad22...` |
| **image #3** (not flashed) | 7,843,840 | `4cd85b5d24826774878504c333d7ea24a58b423401245f2d52c699d9e54a5f53` |
| W27b (history) | — | `4af1d1fa...` / `9a8e994f...` |
| first 6.18 boot | — | `e893c388...` |
| working CPU-copy network | 6,205,742 | `39424b94...`, canonical 2-CPU `974e6ca6...` |
| W22 native-forwarding release image | — | `50023446...`; M1a proof `5800c9ab...` |
| upstream 001-017 sysupgrade (post-correction) | 6,185,262 | `362ca4ec...` (slice `e0826f8e...`, rootfs UBI `97ba0488...`, trailer `0cf73b47...`) |
| upstream 001-026 image | 6,205,742 | `26dde6fe...` |
| recovery image `tftp/recovery.bin` | 22,024,351 | md5 `bc40580943e8a9865bb8288d3294f687` (2.5.24 sysupgrade; the RSA-signed vendor container) |

### 6.4 Pins of the vendor fixtures / local evidence roots (never committed)

Vendor modules (sizes, md5/sha16 in [LSW-SPEC.md](../../LSW-SPEC.md) §2.2 and
[MISC-SOC-BLOCKS.md](../../MISC-SOC-BLOCKS.md) Appendix A): `hi_kmac`, `hi_kmdio`, `hi_kphy`,
`hi_kpie`, `hi_lsw_pub/dp/pfe`, `hi_kcfe_pub/lrn*`, `hi_kcara`, `hi_swa`, `hi_khslink`, `hi_crg`,
`hi_clk`, `hi_sysctrl`, `hi_ksysenv`, `hi_efuse`, `hi_kjent_rng`, `hi_kpmupwm`, `hi_cpufreq`,
`hi_wdt`, `hi_flash`, `hi5622v100_wifi` (3,564,728 B, sha `de78ec07...fd9521`), `hi5622v100_plat`;
vendor firmware `FIRMWARE.bin`; INI `cfg_hi5622v100_hisi.ini` (32 KB); calibration
`hi5622v100.cal`, `wifi_cali_data*.kv`, `wifi.cal`; the two rootfs trees (2.4.15 / 2.5.24, LSW/CFE
modules byte-identical between them); the two extracted DTBs; the U-Boot pair; the vendor vmlinux
(decompressed 12,207,156 B, `Linux version 5.10.201 ... Sat Nov 25 18:18:57 2023`). Paths:
`~/recovery-extract/...`, `rootfs-*/`, `dumps/router-20261108/`, `firmware/`.

### 6.5 The load-bearing lane documents (the long form)

| topic | lane/doc |
| --- | --- |
| campaign record / final Wi-Fi state | [campaign-summary](../campaign-summary/README.md) |
| claim audit / record defects | [audit](../audit/AUDIT.md) |
| firmware boot/ROM/handshake | [wifi-rom-dump](../wifi-rom-dump/README.md), [wifi-rom-flow](../wifi-rom-flow/README.md), [wifi-fw-ready-gate](../wifi-fw-ready-gate/REPORT.md), [wifi-boot-gate](../wifi-boot-gate/README.md), [wifi-boot-kick](../wifi-boot-kick/README.md) |
| protocol/transport | [wifi-hcc-core](../wifi-hcc-core/README.md), [wifi-hcc-re](../wifi-hcc-re/REPORT.md), [wifi-h2d-catalog](../wifi-h2d-catalog/README.md), [wifi-ete-engine](../wifi-ete-engine/README.md), [wifi-transport-port](../wifi-transport-port/REPORT.md) |
| AP/RX/VAP | [wifi-ap-start](../wifi-ap-start/README.md), [wifi-vap-start](../wifi-vap-start/README.md), [wifi-vap-order](../wifi-vap-order/README.md), [wifi-two-cycle](../wifi-two-cycle/README.md), [wifi-fw-admit](../wifi-fw-admit/README.md), [wifi-fw-record-apply](../wifi-fw-record-apply/README.md), [wifi-macrx-admit](../wifi-macrx-admit/README.md), [wifi-macadmit-final](../wifi-macadmit-final/README.md), [wifi-rx-post-class](../wifi-rx-post-class/README.md), [wifi-rx-payload2](../wifi-rx-payload2/README.md) |
| beacon/5G | [wifi-beacon-driver-id](../wifi-beacon-driver-id/README.md), [wifi-beacon-variance](../wifi-beacon-variance/README.md), [wifi-5g-emission](../wifi-5g-emission/README.md), [wifi-5g-tbtt](../wifi-5g-tbtt/README.md), [wifi-beacon-stage](../wifi-beacon-stage/README.md), [wifi-stage-gates](../wifi-stage-gates/README.md) |
| firmware patch lineage | [wifi-fw-class-patch](../wifi-fw-class-patch/README.md), [wifi-rx-post-class](../wifi-rx-post-class/README.md), [wifi-fw-wheel](../wifi-fw-wheel/README.md), [wifi-fw-audit](../wifi-fw-audit/README.md), [firepack](../firepack/README.md) |
| datapath | [wifi-datapath](../wifi-datapath/README.md), [wifi-datapath-bringup](../wifi-datapath-bringup/README.md), [wifi-dp-air](../wifi-dp-air/README.md) |
| vendor stack | [wifi-vendor-userspace](../wifi-vendor-userspace/README.md), [wifi-vendor-cmds](../wifi-vendor-cmds/README.md), [vendor-userspace](../vendor-userspace/REPORT.md), [DRIVER-BLACKBOX.md](../../DRIVER-BLACKBOX.md), [PORT-SURFACE.md](../../PORT-SURFACE.md) |
| SoC docs | [LSW-SPEC.md](../../LSW-SPEC.md), [PIE-DATAPATH.md](../../PIE-DATAPATH.md), [MISC-SOC-BLOCKS.md](../../MISC-SOC-BLOCKS.md), [SMP-RE.md](../../SMP-RE.md), [SELECTOR-0x21.md](../../SELECTOR-0x21.md), [REMAINING-DRIVERS.md](../../REMAINING-DRIVERS.md), [TRAILER-FORMAT.md](../../../target-skeleton/docs/TRAILER-FORMAT.md) |
| install/upstream | [FIRST-INSTALL.md](../../FIRST-INSTALL.md) (+ `tools/first-install-stock.sh`), [../upstream-v4](../upstream-v4/README.md), [../../../upstream/series-6.18/README.md](../../../upstream/series-6.18/README.md), [TARGET-DESIGN.md](../../TARGET-DESIGN.md) |
| index of everything | [LANE-INDEX.md](../LANE-INDEX.md) (232 lanes), [EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md) |

### 6.6 Bench tool index

`tools/uart-capture.sh` (read-only UART), `tools/bench-link.sh` (MAC-identified box link),
`tools/recovery-card.sh` (physical recovery card), `tools/fire-preflight.sh` / `tools/fire.sh`
(gated fire path), `tools/session-brief.sh`, `tools/apstart-guard.sh` (the sanctioned four-step AP
start), `tools/authrx-probe.sh`, `tools/bench-inventory.sh` (600-read read-only inventory),
`tools/first-install-stock.sh`, `tools/check-repo.sh`, `tools/check-lab-src.sh`,
`tools/check-init-shadow.sh`, `tools/gen-ledger-index.py`, `tools/wifi-cal-snapshot.sh` /
`tools/wifi-cal-restore.sh`, `tools/tftp_server.py`, `tools/rsh.sh` / `tools/rscp.sh`. Lane tools:
`hi5622-bar0read`, `fw_patch_builder.py`, `decode_h2d.py`, `kat_pd17.py`, `fw_h2d_tables.py`,
`macadmit_final_re.py`, `wifi_stage_gates_re.py`, `wifi_beacon_stage_re.py`,
`rx_chan_check` KAT, `wifi-subsystems/tools/*`, `firepack/verify.sh`. [TOOLING.md](../../../../TOOLING.md).

---

## 7. Honest completeness assessment

### 7.1 What "fully reversed" means - the ladder

| level | definition | status |
| --- | --- | --- |
| **L0** - boots our code | our kernel + our userspace boot on the board | **yes** (6.18.60, 2 CPUs, UBIFS overlay, networking via mirror; release-line native forwarding) |
| **L1** - every host-reachable interface decoded and exercised | PCIe, firmware boot/ready, HCC full duplex, cfg80211, AP start, scan, mgmt RX/TX, datapath publish | **yes** (with the two SMAC doors open) |
| **L2** - on-air proof | beacon + 802.11ax IEs observed by an independent radio; client frames received and delivered | **2.4 GHz yes; 5 GHz no** (emission boundary) |
| **L3** - full client service | association, 4-way handshake, DHCP/ping on the bench | **no** (unicast auth never admitted) |
| **L4** - every firmware instruction/state decoded | no [U] rows in the firmware model | **yes, for both firmware images (2026-11-28)**: the CPU0 image (1,763 functions) and - after the smachunt/smacrev wave - **the SMAC core's own image (268 functions, its ISRs, message handlers, ACK/response builder, beacon builders, TBTT ISRs) are decoded**; the vendor parity ordering is resolved (the stock H2D capture). Residual [U]s are not firmware instructions: the *silicon* RF register semantics and the MAC's internal decision (see L5) |
| **L5** - every hardware block documented and re-implementable | no [U] rows in the SoC model | **no** (PHY patch blob, ECC semantics, LSW table contents, PIE variants, ACP, and the MAC's receive-admission/auto-ACK comparator - the last is silicon above the SMAC core, proven by the SMAC firmware census) |
| **L6** - clean-room replacement of the closed vendor pieces | our own firmware/MAC/switch, or vendor source | **no** ([X] - GPL source unanswered; the Wi-Fi firmware remains closed and the PD4 research image is patched) |

**The honest one-line answer (updated 2026-11-28 late): the project is at L1-L2 for everything
host-reachable, at L4 for **both firmware images** (the CPU0 image and the SMAC core's own image
are decoded), and not at L5-L6 - the residual is *silicon* (the MAC's receive-admission/auto-ACK
comparator, the PHY patch blob, some SoC write semantics) plus the closed vendor source. The
client-service level (L3) is blocked by that silicon comparator: byte-exact stock CPU0 setup +
the clean-room MLME + a verified real client still get no ACK. The remaining host-readable
reference is the stock's own boot with a real client (physically attended); the project cannot
reach L5-L6 on this unit without vendor documentation/source or a silicon-level effort.**

### 7.2 Scorecard

| discipline | decoded | proven on hardware | residual |
| --- | --- | --- | --- |
| Hardware identity / boot chain / flash / selector | ~98% | yes | novel-trailer boot, cell upper bits, recovery write-path semantics |
| SoC blocks (CRG/SYSCTRL/pinctrl/thermal/efuse/FMC/MDIO/GEMAC/PCIe/SMP) | ~85% (read-mostly) | most (link, flash read/write, 2 CPUs, thermal read) | write policies, ECC/OOB details, PHY patch |
| Wi-Fi firmware architecture + protocol | **~97%** (both images: CPU0 + the SMAC core) | yes (boot, ready, duplex, mailboxes, messages) | RF reg semantics (silicon), a few worker orderings |
| Wi-Fi RX/TX data path (firmware side) | ~80% | RX delivery proven; TX POST-ONLY | MAC consumer start, descriptor variants |
| 2.4 GHz AP/beacon/ax | ~95% | yes (beacon + HE on air, probes delivered) | **unicast admission** |
| 5 GHz AP/beacon | ~90% | staging/build/arm/TRX proven | **on-air emission (staging instant / TBTT fetch)** |
| Association / security | ~60% (the CPU0 MLME built + the stock parity exact) | no | blocked on the MAC silicon admission; the client transmits, the box never ACKs |
| Vendor stack (reference decode) | ~90% | the vendor stack itself runs (it is the spec) | source [X]; some ABI private bytes |
| Wired switch/PIE datapath | ~75% spec | mirror path + W22 native forwarding | table contents, VLAN/ACL, full descriptor semantics |
| Upstream target/DTS/image | draft | **nothing booted** | the whole hardware column |
| Publication | prepared, not clean | — | history purge, licences, owner go |

### 7.3 What "fully reversed" would still need (prioritized)

1. **Decode or bypass the SMAC unicast comparator** (2.4 GHz). Paths: the macadmit-final probe pack
   (one boot) then the conditional host writes; the macrx-admit pair-B route; the vendor-parity
   ordering; or silicon documentation. Success = a real client's auth is ACKed and delivered.
2. **Make the 5 GHz staging instant right** (PD20 / the host write) and, if the beacon still does
   not emit, accept the SMAC TBTT/descriptor fetch as the hardware door and document it as such.
   Success = a 5200 MHz beacon seen by an independent observer.
3. **Close the firmware model**: the 0x0065 worker's earlier gates (why the staging skips before
   G4/G5), the 0x0073 state machine's full effect, the SMAC per-band init loop, the RF register
   semantics, the `0x0127` VAP-record lifecycle.
4. **Close the vendor `sk_buff`/bridge ABI** (the four private bytes, the bridge patch consumers) or
   obtain the vendor source - this is the only route to the hybrid/L4-L6 lane.
5. **Complete the association chain** (R2/R3) once the unicast admission is open: STA add, 4-way,
   DHCP; then a bench client that proves the AP end-to-end.
6. **Close the wired data path** natively (IFC/VLAN/ACL tables, EQM queue table contents, PIE
   TX-egress selection) - the W22 line is proof the NAPT init suffices for basic forwarding; the
   switch proper remains table-level [U].
7. **Close the upstream track** (target PR, DTS review, install path executed, Wi-Fi/LAN-switch
   statement, GPL receipt) - a separate, owner-gated programme.
8. **Publish**: history purge, licences, provenance statement, curated sync, then the public repos.
9. **Housekeeping fixes from the audit**: apply the PD18->PD20 rename, re-pin
   `wifi-bench-session/artifacts.env`, refresh the `wifi-cfg80211` provider symvers baseline, and
   rescind the superseded claims listed in §7.4.

### 7.4 The contradictions / superseded-claims register (do not propagate)

The record is append-only and was written fast; these are the known defects, all documented in the
[audit](../audit/AUDIT.md) and [cleanup](../cleanup/CLEANUP-PLAN.md), and this document already
uses the corrected readings:

| # | claim | resolution |
| --- | --- | --- |
| 1 | "an AUTH arrived and OUR PARSER refused it (`0xb0`)" (ledger 2026-11-29 17:00) | **contradicted** - `0xb0` is the transport total's low byte; the frame control is at payload+0x30; the delivered frames are probe requests (`subtype 0x04`). The parser channel fix is real and KAT-verified |
| 2 | "the role-1 admission record suppresses the beacon" circularity | **superseded** - the per-link byte is the **band index**, not a role; the record has no RX-path reader; PD18-PAIRB wrote both pairs and the auth still dropped |
| 3 | "the 2.4 = the SMAC hard-MAC comparator (confirmed)" (ledger 12:30) | **contested** - the 14:00 correction called the +0x50 path a red herring; the latest consolidated record keeps the SMAC as the frontier. See §5.1 (the honest position) |
| 4 | "the 2.4 is code, not silicon" (14:00) | **partially superseded** - the RX-mode field was verified set; the state-4 order was fired (composite fire) and the auth still dropped with a real client |
| 5 | "the box hangs / idle hang" (W9, 2-CPU hang) | **retracted** - bench-link outages; the box was alive on UART both times |
| 6 | "vendored modules cause the W9 traffic wedge" | resolved as the MAC control/TX-enable + W9 write pair; W8-only images survived traffic |
| 7 | "`fw_setenv` works" | **contradicted** - `/bin/fw_setenv` is a symlink to `fw_printenv`; the working path is a tmp symlink to `/bin/fw_printenv` or the selector API |
| 8 | "the U-Boot prompt is reachable / TX may be repaired" | **withdrawn** - host->router TX is dead (burnt resistor); never transmit |
| 9 | "PD18" | **two different images** (`80561b6f` pair-B fired vs `ef42c9ed` 5G cave unfired). Always say **PD18-PAIRB** / **PD18-STAGE**; rename the latter to PD20 |
| 10 | "PD17 `role=1` is a beacon suppressor" | wording conflict - the *armed* cell is the suppressor; the unarmed path is vendor-identical (use `PD17-ROLERESTORE`) |
| 11 | "the beacon is proven by the scan" (one-liners without an observer) | **superseded for on-air proof** - only the independent host observer counts; a failed scan and an absent BSS both print zero |
| 12 | "the image #3 / final image is flashed" | **no** - image #1 (`ae5e28bf`) is the flashed one; #3 (`4cd85b5d`) is host-verified only |
| 13 | "SMP is broken / CPU1 never comes up" | **closed** - the loader handoff DTS nodes were the cause; 2 CPUs persistent |
| 14 | "clean-room" as a provenance label | **corrected** - GPL-compatible reverse engineering, drivers GPL-2.0 with attribution |
| 15 | the `wifi-upstream-final`/`closeout` "frontier closed, remaining work is publication" | **contradicted** - concrete next fires exist (macadmit-final P1-P15, PD20, PD5C etc.); this master doc carries them |
| 16 | the ledger's tail **dates are not its append order** | **use append order** at the tail: the 2026-11-28 11:45-14:00 block, then 2026-11-29 00:30-20:00 (the 2026-11-29 20:00 5G-TBTT probe is the append-latest) |

### 7.5 How to read the record (hazards)

- `STATUS.md` is the only live page; the ledger is the long form; **the newest *appended* entry
  wins** (the tail's dates are clock-skewed, [audit](../audit/AUDIT.md) §5).
- A local artifact is **not** a fresh-clone receipt; cite the regeneration command or the lane.
- A U-Boot header is not proof the kernel started; `Uncompressing Linux` is the stock fallback.
- `/tmp` is not evidence; artifacts belong in the durable roots.
- Never cite a self-scan as on-air proof; never cite a grep of an unknown-writer log.
- The ledger's "23:xx"/"24:05" style entries exist (date arithmetic slips) - treat by append order.
- The `wifi-closeout`/`upstream-final` docs predate the campaign's last two weeks; the campaign
  summary + audit + this page supersede their state claims.

### 7.6 Publication boundary (repeat, because it is a rule)

The root repository is private research material and must stay private until the cleanup is done;
the published `opensource/` half is **NOT READY** (vendor `.o` files remain in the pre-policy
history pending an optional purge; GPL-2.0 `COPYING`/SPDX/DCO and the provenance statement are
open; the GPL request has no receipt). Nothing in this document is vendor bytes; the decode
results (addresses, ids, hashes, sizes, structure) are publishable findings under the project's
policy. [PUBLISH.md](../../../../PUBLISH.md); [PUBLISH-READINESS.md](../../PUBLISH-READINESS.md);
[NOTICE.md](../../../NOTICE.md).

### 7.7 Provenance of this document

Read/synthesised for this page (host-only, no transcripts): `BENCH-FACTS.md`, `HARDWARE-IDENTITY.md`,
`REVERSAL-REPORT.md`, `PLAN-FULL-REVERSAL.md`, `CURRENT-TRUTHS.md`, `STATUS.md` (incl. §3b-§4),
`EVIDENCE-INDEX.md`, `README.md`, `AGENTS.md`, `TOOLING.md`, `PUBLISH.md`, the `mem-entries.md` tail
and headings; `opensource/docs/` `PORT-SURFACE.md`, `DRIVER-BLACKBOX.md`, `LSW-SPEC.md`,
`PIE-DATAPATH.md`, `MISC-SOC-BLOCKS.md`, `SMP-RE.md`, `SELECTOR-0x21.md`, `REMAINING-DRIVERS.md`,
`VENDOR-SKB-BRIDGE-PORT.md`, `GPL-REQUEST.md`, `PUBLISH-READINESS.md`, `INVENTORY-2026-11-18.md`,
`ETHERNET-BRINGUP-FRAMING.md`, `phase53-write-path-proof.md`,
`opensource/target-skeleton/docs/TRAILER-FORMAT.md`, `opensource/docs/upstream/SUBMISSION-STATUS.md`,
`opensource/upstream/series-6.18/README.md`, `opensource/docs/incoming/LANE-INDEX.md`; and the lanes
named in §6.5 (campaign-summary and audit read in full; the rest read to their result sections).
Where a claim is only in a lane, the link names the lane. This page contributes no new measurement,
no device contact and no artifact.

---

## 8. Glossary and cross-reference

| term | meaning |
| --- | --- |
| **PIE** | the SoC packet engine (`hi_kpie`): DMA rings, NAPI, per-port contexts; the wired data path, not the MAC |
| **LSW** | the internal Ethernet switch: queue/queue-map engine + classification/forwarding tables |
| **EQM/EPS/IPS** | LSW sub-blocks (queue manager, egress/ingress port schedulers) |
| **GEMAC / MDIO / PHY** | the wired MAC front end, its MDIO bus and the Genius PHY |
| **FMC / SPI-NAND** | the NAND controller and ESMT F50L1G41LC chip |
| **CRG** | clock/reset generator (`0x14880000`) |
| **SYSCTRL / SYSENV** | the system-control page `0x10100000` and the boot selector / env interface |
| **CA** | firmware CPU address = file offset + 0x40000 (also "code address" in the lanes) |
| **PKTRAM** | the chip's packet RAM window (phys `0x40000000 + 0x1D8000 + (CA - 0x01000000)`) |
| **HCC** | the vendor host<->firmware message layer: 12-byte header, groups/ids, mailbox, SR/DR rings |
| **ETE** | the chip's transport engine that would mirror D2H rings into host DRAM (idle in our boot; we read directly) |
| **SMAC** | the hard MAC: per-band control blocks, chain address pairs, TBTT/beacon engine, receive-admission comparator |
| **D2H / H2D** | device-to-host / host-to-device |
| **SR / DR** | send/receive descriptor rings (ETE) |
| **gN idM** | HCC group N, message id M |
| **PDn** | a firmware patch recipe applied to the vendor blob (RAM load only) |
| **arm-gated cave** | a firmware patch whose code is behaviour-identical to the vendor until a host RAM arm cell is written |
| **F1** | the RX-delivery gate: client frames received by the MAC but not reaching the host |
| **BEACONVAR2G / R2 / R3 / G15-G18 / D1 / H1-H3** | campaign build / rung / gate / hypothesis identifiers (§2.5, §3.2) |
| **FIP** | the vendor boot package: uImage + trailer (base DTB + overlay container) |
| **M2** | the bench-reversal milestone "no vendor network modules bound" - **not met** |
| **G1-G6** | bench-reversal gates: FMC read, FMC program, vendor userspace on our kernel, Ethernet, Wi-Fi, sustained uptime |
| **[V]/[V\*]/[I]/[U]/[X]** | the evidence grading of §0 |

**The map of maps**: [STATUS.md](../../../../STATUS.md) (live) - [EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md)
(claims) - [REVERSAL-REPORT.md](../../../../REVERSAL-REPORT.md) (the 2026-11-18 synthesis) -
[campaign-summary](../campaign-summary/README.md) (the Wi-Fi campaign) - [audit](../audit/AUDIT.md)
(the claim audit) - [LANE-INDEX.md](../LANE-INDEX.md) (all 232 lanes) - **this page** (the master
reference).

*End of master reference. Consult [BENCH-FACTS.md](../../../../BENCH-FACTS.md) before touching the
device, [STATUS.md](../../../../STATUS.md) before acting on state, and
[EVIDENCE-INDEX.md](../../../../EVIDENCE-INDEX.md) before citing a claim.*



