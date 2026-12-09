# Luofu / Cudy WR3000 v2.0 - OpenWrt target skeleton

> **2026-12-09 PR-1 posting-package refresh (a119, host-only).**  The tree is
> now the **82-file post-PR-gate assembly** (66 patches): the 2026-11-26 PR gate
> removed the bench-only `base-files/etc/init.d/heartbeat` and
> `.../luofu_record_pair` and the `Kconfig` review stub, and this refresh
> removed the two dangling `etc/rc.d` symlinks that still pointed at the
> deleted init scripts.  The assembly manifest was regenerated
> (`../docs/incoming/upstream2/validation/assembly/`: 82 files, sha256
> `91920260...`, `--verify` OK), and the L0 image was rebuilt from this exact
> tree in a pristine copy of the historical build tree: all RCs=0, image
> `27d2b9fe...` 6,267,199 B, kernel slice `6fba167b...`, rootfs UBI
> `dfc602fa...`, structural checks PASS, second clean rebuild byte-identical
> (evidence: parent `build/audit/a119-pr1-refresh/`, gitignored).  It is still
> **never booted** and marked NOT FLASHABLE, and the install path is still
> unproven.  Statements below that mention the removed recorder/Kconfig files or
> the 85-/67-file counts describe the earlier dates and are historical; the
> 2026-11-24 block's "the real boot-pair recorder is now enabled" is superseded
> by the PR-1 trims (the recorder is a bench convenience, not a PR-1 file).
>
> **STATUS (2026-11-24): BENCH-VERIFIED 2-CPU TARGET + BUILD-VERIFIED CHECKPOINT - NOT A
> PUBLIC/FLASHABLE RELEASE, NOT UPSTREAM-ACCEPTED.** The target (67 patches, board DTS,
> image chain, config) builds in an isolated OpenWrt main tree and a full image build
> passes; the 2026-11-24 checkpoint fixes are: patch 013a (GP1 endpoint reset pulse) and
> the retired Wi-Fi GPIO hog are committed, the real boot-pair recorder is now enabled
> (the bench-only duplicate is retired) and the recorder/platform use the hardware
> `boot-selector` sysfs name, and the stale "schematic" headers are replaced with the
> verified status. Evidence, hashes and the patch classification for submission:
> [../docs/incoming/wifi-upstream-target/REPORT.md](../docs/incoming/wifi-upstream-target/REPORT.md).
> The 2026-11-21 status block follows as history.
>
> The target now builds a 6.18 kernel image that boots on the unit and was
> bench-verified on 2026-11-21: **2 CPUs** (the fix is the board-DTS loader
> hand-off contract described in [RELEASE-NOTES.md](RELEASE-NOTES.md)), wired LAN
> through the documented CPU-copy mirror workaround, SSH, persistent ubifs
> overlay, 15-minute soak with 0 failures and reboot persistence (canonical
> image `974e6ca6`).  The **release line** (51 target patches plus the DTS
> hand-off fix; the bench-only SMP diagnostics are excluded) and the exact
> verified configuration are in
> [../upstream/series-6.18/05-release-line.md](../upstream/series-6.18/05-release-line.md).
> It is still **not** a flashable or public release: the fail-closed install
> path has never run on a device, Wi-Fi is vendor-only, native CFE forwarding
> is a separate project, and nothing here is upstream-reviewed.
>
> Historical status block follows; read it as the pre-bench record.  The dated
> session bullets below are the chronological record: where they say "nothing
> has booted" or "never run on hardware", they describe the state at that date,
> not the 2026-11-21 baseline above.  This directory contains a first-pass,
> reviewable **shape** of the OpenWrt target files described in
> [TARGET-DESIGN.md](../docs/TARGET-DESIGN.md) sections 4-6.
> It has been exercised against `openwrt main` (`27663a0`) at the target-metadata,
> kernel-prepare, kernel-config and kernel-compile stages: the draft patch series,
> including the 2026-11-18 early-boot `TEXT_OFFSET` fix (`003`), builds the full
> `linux-6.18.60` kernel with the tree's own OpenWrt GCC 14.4.0 toolchain and the real
> `0x80608000` load/entry address (2026-11-18 - see
> [SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md)). A first **FIP kernel slice** was then
> assembled from our own base DTB + loader-match overlay + uImage and structurally
> validated (2026-11-18, fourth session; `tools/build-kernel-slice.sh`). **It has never
> been booted; there is no rootfs, no sysupgrade container and no install image, and
> nothing here has ever run on a router.** The executable artifacts are
> `tools/fip-slice.py` (safe read-only paths: `check`, `check-trailer`) and
> `tools/build-kernel-slice.sh` (host-only, fail-closed, refuses vendor-derived inputs).
> On 2026-11-18 (fifth session) the first draft **driver series** was added: the board's
> CRG clock/reset controller (patch `004`) and watchdog (patch `005`) with their YAML
> bindings, device-tree clock-id header and DTS nodes. A sixth session added the network
> trio: an MDIO bus controller (`007`), the Genius PHY driver (`008`) and a **partial**
> GEMAC binding/resource driver (`009` - the TX/RX ring DMA data path is not implemented,
> so the GEMAC nodes stay disabled). The same session also added the board's **FMC
> SPI-NAND controller** (patch `006` - a SPI-MEM controller with the mainline SPI-NAND
> stack behind it, its YAML binding and the DTS conversion to a SPI bus + `spi-nand`
> child). A seventh session added the **machine-restart driver** (patch `010` -
> a restart handler over the SYSCTRL and CRG syscon nodes: boot-selector
> save, CRG software-reset command and a CRG watchdog fallback; the reset
> command is PROVISIONAL). Further sessions added pinctrl (`011`), thermal (`012`),
> the DWC PCIe host (`013`), the CRG reset-polarity fix (`014`) and the **PIE packet
> engine draft** (`015` - refuses to arm the engine until its register inventory is
> captured). A twelfth session added the **internal-switch D1a probe skeleton**
> (patch `016` - binding/resource/port-model validation only; the probe refuses to
> program the switch, the node stays disabled and the switch is modelled as
> switchdev over the GEMAC port netdevs, not DSA). All of them compile as built-ins
> into the same 6.18 kernel build (host-only) and have **never run on hardware**.
> The design these files
> encode is not accepted upstream: the rest of the driver series, image recipe and device
> page do not exist. **Do not read this directory as upstream progress.**
>
> **2026-11-18 (image-recipe session): the image chain is IMPLEMENTED and was
> built host-side.** `image/luofu.mk` now carries real `Build/` stages for the
> whole recipe (zImage -> legacy uImage with the derived load/entry -> generated
> FIP trailer -> validated kernel slice -> manifest -> squashfs in a static UBI
> volume + the empty dynamic `rootfs_data` overlay volume -> sysupgrade container),
> `base-files/lib/upgrade/platform.sh`
> implements a structural `platform_check_image` and a host-side A/B
> `platform_do_upgrade` (writes only the inactive pair, selector last;
> still never run on hardware), and `tools/luofu-image.py`
> builds/validates the rootfs UBI and the container. A full `make world` in an isolated `openwrt main` clone (commit `27663a0`, `linux-6.18.60`, patches `001`-`015`) then completed RC=0 and produced a 6,175,022-byte `...-squashfs-sysupgrade.bin` (sha256 `ea143b03...`) whose kernel slice, rootfs UBI and `fip-manifest.txt` were re-validated from the built bytes (see SKELETON-SMOKE.md, image-recipe session).
> Nothing has booted; there is still no install/factory path. Details and hashes:
> [SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (image-recipe session).
>
> **2026-11-18 (A/B install session): the selector interface and the write path
> are IMPLEMENTED host-side.** Patch `017` adds
> `drivers/soc/hisilicon/luofu-selector.c` (`current_pair` / `next_pair` sysfs
> over the shared SYSCTRL boot-register cell; probe reads no register; the
> store accepts only the measured recorded pairs 0x10/0x11 and verifies the
> read-back), `platform.sh` now writes the inactive kernel/rootfs pair and
> moves the selector as the last step, and `tools/test-platform-abinstall.sh`
> runs the real functions against mocked `/proc/mtd`, selector sysfs and
> mtd/ubiformat/reboot shims. 58/58 mocked assertions pass, including the real built container. The container still says
> NOT FLASHABLE: **nothing has booted or been flashed**, and one attended A/B
> validation plus the env-block question are still open.
>
> **2026-11-18 (selector-fix session): the selector contract is CORRECTED against local
> evidence and the image now records the running pair at boot.**
> [`docs/SELECTOR-0x21.md`](../docs/SELECTOR-0x21.md) reconstructs the loader behaviour:
> the pair is selected by the env `bootflag` and the SYSCTRL cell is its
> opposite-pair/failed-boot record; `0x21` is the project's bench marker, never a vendor
> value (vendor userspace writes only `0x10`/`0x11`) and never persists. Patch `017` now
> documents that and stores with the loader-style low-byte read-modify-write (upper 24 bits
> preserved, whole-cell read-back), and the target image gains
> `base-files/etc/init.d/luofu_record_pair`, enabled automatically in the rootfs, which
> re-records the running pair after every successful boot. Without it the reboot after a normal
> boot would silently take the loader's failover path. Host-only: nothing has booted.
>
> **2026-11-18 (SMP-RE session): the vendor SMP enable-method is DECODED and the port
> is drafted host-side.** Patch `018` adds `arch/arm/mach-hisilicon/platsmp.c`
> (`CPU_METHOD_OF_DECLARE(luofu_smp, "hisilicon,luofu-smp")`, SCU enable, fail-safe
> missing-node path) plus the machine Kconfig/Makefile/descriptor refactor; the DTS
> selects the method in the incoming integration patch. The release sequence (SYSCTRL pen
> word at `0xc00`, CRG resume bits at `0x38` from the vendor `core-info`, wakeup IPI;
> no SMC/PSCI) is decoded from both stock vendor vmlinux images and the vendor base DTB
> and documented in [SMP-RE.md](../docs/SMP-RE.md), with the staged UP-first -> attended
> plan and the [U] list. The series (001-018) applies/prepares/compiles host-side; **the
> release has never run on hardware**.
>
> **2026-11-18 (bdinfo MAC provisioning session): the target image provisions
> its LAN/WAN MAC addresses from the factory MAC, host-validated only.**
> `base-files/lib/functions/luofu-mac.sh` (new, sourced by
> `base-files/etc/board.d/02_network`) reads the plaintext 6-byte factory MAC at
> `bdinfo+0xde00` (the vendor 2.5.24 read path: `mtd_get_mac_binary bdinfo 0xde00`,
> with a direct `/dev/mtdN` fallback found by partition label), validates it (unicast,
> universally administered, not erased/zero, OUI/NIC sanity), derives LAN = base MAC and
> WAN = base+1 exactly like the vendor scripts, and records both through the standard
> `ucidef_set_interface_macaddr` board.json path; a missing/corrupt copy falls back to a
> clearly logged locally-administered random pair, and the factory partition is only ever
> read. The interface map itself stays a placeholder (the LSW switch driver is still
> missing), so the addresses are recorded but cannot reach a netdev yet.
> `tools/test-mac-provisioning.sh` runs 103 mocked assertions (fake `/proc/mtd`, fake
> mtd devices, mocked helpers; all pass), and a full `make world -j16` in an isolated
> clone produced openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin (6,185,262 B, sha256 `54652e56241e26eba0e95bc7fa663950c6e69ddb834dba77beb5b1afbeea2cac`) with the
> helper and board script installed in the rootfs. **Nothing has booted; no MAC has been
> read from a real unit or applied to a netdev.**
>
> **2026-11-19 (bdinfo MAC nvmem session): the factory MAC is also exposed to the KERNEL
> netdev layer; host-validated only.** The board DTS now exposes the plaintext 6-byte
> factory-MAC copy at `bdinfo+0xde00` as an MTD nvmem cell (partition `read-only` +
> `nvmem-layout`/`fixed-layout` with one `mac-base` cell at `+0xde00`, 6 bytes; the
> provider is the stock MTD nvmem registration in `drivers/mtd/mtdcore.c`, so there is no
> target-local driver or binding) and the four live GEMAC nodes consume it with
> `nvmem-cells = <&bdinfo_mac N>`: LAN = base (gmac1..3, offset 0), WAN = base+1 (gmac4,
> offset 1), the vendor userspace rule. Patch `026` hardens the GEMAC driver for that
> source: `-EPROBE_DEFER` from the nvmem provider defers probe instead of randomising, and
> the standard `ndo_set_mac_address`/`ndo_validate_addr` callbacks let the userspace
> provisioner apply the same addresses. A DTB without the partition keeps the existing
> logged random fallback. The `mac-base` cell post-processing is an OpenWrt-carried
> backport of upstream nvmem commits (generic pending `804`/`809-01`), stated as a
> dependency. `board.d/02_network` also applies the vendor LAN/WAN interface map
> (WAN = eth3, LAN = eth2 eth1 eth0) behind a netdev-presence guard, so no netifd config is
> invented while the GEMAC netdevs stay attended-gated. **Nothing has booted: the MTD nvmem
> read path is unmeasured [U].**
>
> **2026-11-18 (CRG clock-tree session): the CRG clock tree is MODELLED, read-only.** Patch
> `019` extends the patch-`004` CRG driver with the decoded vendor clock tree: the 16 gate
> clocks are parented on their real input clocks (apb/ahb/gemacN/lsw_dp/lsw_pfe), the two
> PLLs (control words at `0x198`/`0x1e0`, status word `0x90`) and the two muxes
> (`0x138`) are read-only clock outputs of the same provider (header IDs 16-19), and the
> node's `clocks`/`clock-names` now describe all seven input clocks, with the four missing
> fixed clocks added to the DTS. The PLL rate equation is decoded from the vendor
> `hi_clk.ko` disassembly but is **unverified on hardware**; there is no `set_rate` and
> the CPU mux can never be switched (it selects the CPU clock source). The series
> (001-019) applies/prepares/compiles host-side; **nothing has booted**.
>
> **2026-11-18 (first-install session): the stock-to-image install path is DESIGNED and
> host-side tooling exists.** The parent (private) repository gains
> `tools/first-install-stock.sh` (read-only by default; writes only with explicit
> attended + recovery-armed flags; writes only the inactive pair by mtd label /
> ubiformat; full-region read-backs; selector handover last; never env/active/rootfs_data)
> and `tools/tests/first-install.test.sh` (144 mocked assertions passing). The design,
> preconditions, expected loader/UART output, rollback/recovery cost and the [U] list are
> in [FIRST-INSTALL.md](../docs/FIRST-INSTALL.md). **Nothing has been executed on a
> router; the first install remains an attended bench step.**
>
> **2026-11-18 (PIE datapath session): the PIE ring engine is IMPLEMENTED behind an
> explicit arm gate and the GEMAC front end is glued to it, host-only.** Patch `020`
> turns the patch-`015` scaffolding into a draft ring engine from the measured
> 2026-11-18 baseline: coherent 32-byte descriptor rings for the two active RX/TX
> channels (the board's live `<0x8 0x600>` x2 RX / `<0xc 0x2>` TX configuration, now
> described by the binding's `hisilicon,rx-ring`/`hisilicon,tx-ring` properties),
> the recovered v250 channel/register initialization, mask/unmask + NAPI receive
> sequencing, the global RX enable via `0x3200` bit 0 and a TX producer with
> poll-only completion. The probe validates every resource and refuses before the
> first register write unless `luofu_pie.arm=1` is given on the kernel command
> line; every programmed value is read back and a mismatch tears the engine down.
> Patch `009`'s GEMAC becomes a phylink front end that registers a netdev only
> after the PIE backend is armed and forwards transmit to it; the nodes stay
> `disabled`. At that point the RX completion decode was still [U] (the poll recycled
> buffers and counted drops) and the internal-switch egress map remained the long pole
> for any traffic claim; **nothing had been booted or written on hardware**. Patch
> `024` later recovers and implements the RX completion decode and the normal TX
> descriptor (see the 2026-11-19 completion-decode paragraph below).
>
> **2026-11-18 (LSW init session): the internal-switch probe is now a READ-ONLY baseline
> probe (patch `021`).** It extends patch `016` with the measured 2026-11-18 W1 baseline:
> the binding now carries the two engine DDR windows (`queue` 0x80000000/4 MiB,
> `flow` 0x80400000/1 MiB, validated but never ioremapped) and the
> `hisilicon,port-bitmap` value (`<0xf01 0x1ff0>`); the driver adds a powered-state gate
> (CRG gate word `0x20` bits 0/1, read-only through the CRG syscon, plus the four reset
> lines through the reset API - active-low per patch `014`), a 30-word measured register
> baseline and a word-for-word read-only validation of both qid maps against a model that
> re-derives the measured contiguous qid 1..104 allocation (table A ports 4-12 qids 1-72,
> table B ports 40-43 qids 73-104). The derived qid-table write recipes are documented as
> the D1b W2 write set (LSW-SPEC.md 7.7) but the driver contains **no `writel()`**: it
> still always fails closed. Patch `021` applies after `020`; the series applies/prepares/
> compiles host-side; **nothing has booted**.
>
> **2026-11-19 (connectivity session): the minimum network path is implemented host-side and
> gate-wired (patches `022`/`023`).** Patch `022` turns the read-only LSW probe into a two-gate
> staged write path: `luofu_switch.arm=1` is the attended W3 step (enable the two gate clocks,
> release the four resets, verify the powered state, snapshot the block read-only - no LSW
> register write) and `luofu_switch.arm=1 luofu_switch.qidmap=1` is W4/W5 (pre-write conformance gate,
> program the D1b W2 qid-map set for the 13 populated rows, read every word back and restore on
> mismatch). The default boot stays read-only. The devicetree port model now carries the measured
> hardware port number (`hisilicon,port` 9-12). Patch `023` makes the GEMAC netdev register only
> when the PIE engine is armed **and** `luofu_switch_ready()` reports the egress map verified,
> switches phylink to `PHYLINK_NETDEV` (the draft's `PHYLINK_DEV` never drove the carrier) and
> gives the netdev a DT MAC source with random fallback; `LUOFU_GMAC` now depends on
> `LUOFU_SWITCH`. The board DTS enables the `lsw`, `pie` and `gmac1`-`gmac4` nodes (gmac0 stays
> disabled); a normal boot logs the refusals and registers nothing. **No driver code has executed
> on hardware**: no LSW register written, no PIE ring armed, no netdev. Attended sequence and the
> proven/unverified split are in [SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) ("connectivity
> session") and this directory's `docs/incoming/net-lane/SUMMARY.md`. Full series `001`-`023`
> applies/prepares/compiles host-side with WERROR and no warnings; config symbol-identical and
> idempotent; bindings and board DTS validate.
>
> **2026-11-19 (LSW egress session): TX egress decode + the R1/R3/R5 probe-configuration
> stage (patch `025`, host-only, never executed).** Patch `025` adds a third attended gate,
> `luofu_switch.egress=1` (requires `arm=1`): after the W3 power step it runs a pre-write
> conformance gate (EQM indirect interface idle, target words stable, `fam+0x504` equal to the
> computed cell count), programs the vendor R1/R3/R5 probe-configuration words (dp/ips/eqm; R4
> stays read-only), reads every written word back against a value derived from the pre-write
> snapshot and restores the found state on mismatch. The driver reaches ready only when the
> probe configuration **and** the qid map are verified; `egress` without `qidmap`, or
> `qidmap` without `egress`, restores and refuses. The same session decoded the
> `port_bitmap` u64 cell order (the queue-allocation bitmap {4..12, 32, 40..43}, which
> reproduces the measured qid map), the EQM indirect command word (7.5) and the TX-frame
> egress split: per frame the vendor writes **no** LSW register - a 32-byte PIE descriptor
> (port/vport words plus a queue handle that is zero in this build) and the EQM queue tables
> programmed at init carry the state. The per-frame egress selection and the EQM queue-table
> contents are still [U], so patch `025` is a verification step, not a proven data path.
> Host-only validation: the 001-025 chain (25 patches, including the PIE lane's `024`) applies
> to pristine 6.18.60 (25/25, 0 rejects), full vmlinux compile with WERROR and no warnings from
> the changed files, checkpatch clean (one commit-message style note, same as every pure-diff
> patch in this series). Attended sequence and proof/unverified
> split: [SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) ("LSW egress session") and
> `docs/incoming/lsw-egress/SUMMARY.md`. **No hardware access, no register written.**
> **2026-11-19 (PIE completion-decode session): the RX completion and normal TX descriptor are
> decoded and implemented (patch `024`, host-only, never executed).** The vendor `hi_kpie.ko`
> v250 functions were disassembled (`hi_pie_rx_get_desc`, `hi_pie_drv_rx_recv`,
> `hi_net_rx_proc`, `hi_pie_tx_send`, `hi_pie_tx_set_desc` + its type-0 helper) and the
> descriptor layouts are tabulated in [../docs/PIE-DATAPATH.md](../docs/PIE-DATAPATH.md)
> section 5.2. The PIE poll decodes length/status/port from each completion, drops
> error/oversize/unknown-port frames and delivers valid ones to the net_device that registered
> the completed internal-switch port; it re-arms slots with fresh buffers and writes the
> recovered RX write/"sf" pointers. TX builds the full recovered normal non-TSO descriptor from
> the MAC's `hisilicon,port` value (8..12, the vendor `port` cells) and rings the doorbell with
> the masked ring index; TX completion is reclaimed from the ring-index read pointer. The GEMAC
> binding now requires `hisilicon,port` and the board DTS carries it on all five MAC nodes.
> **No driver code has executed on hardware**; the arm gate `luofu_pie.arm=1` and every
> fail-closed path are unchanged, checksum offload/VLAN acceleration are not claimed
> (`CHECKSUM_NONE`, in-frame tag kept), and the switch-side egress queue handle is still [U].
> Full series `001`-`024` applies/prepares/compiles host-side with WERROR and no warnings;
> bindings and board DTS validate; config symbol-identical and idempotent; checkpatch 0/0;
> the 001-026 chain (with the parallel `025`/`026` lanes) applies in order and compiles
> warning-free. Attended tests and the proven/unverified split are in
> [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) ("PIE completion-decode session") and
> `docs/incoming/pie-decode/SUMMARY.md`.
>
> **2026-11-19 (attended hardware bring-up): the image chain BOOTED to userspace on the
> WR3000 v2.** U-Boot's failover path booted the written pair: kernel 6.18.60 banner (UP,
> **1 CPU** - the image was built from patches `001`-`017`, so patch `018`'s SMP release was
> not part of it; historical - the 2026-11-21 release baseline boots 2 CPUs, see
> [RELEASE-NOTES.md](RELEASE-NOTES.md)), UBI attached the rootfs slot, `ubiblock0_0` mounted the static squashfs,
> and `/sbin/init` -> preinit -> procd -> console ran on our own build. The boot fixes this
> needed are in the target tree (`CONFIG_CMDLINE_FORCE`, 4 KiB squashfs padding before
> ubinize, `CONFIG_XZ_DEC_ARM`). No network, no persistent overlay and a `board_detect`
> warning were observed; see the afternoon entry below.
>
> **2026-11-19 (afternoon, host-only, NOT FLASHED): persistent overlay + board_detect fix +
> production image rebuild from the FULL series `001`-`023`.** The rootfs slot now carries
> the standard OpenWrt two-volume UBI - static `squashfs` **plus an EMPTY dynamic
> `rootfs_data` overlay volume** (`vol_size=1MiB`, `vol_flags=autoresize`); fstools
> `mount_root` finds it by name and the kernel's first read-write UBIFS mount formats it, so
> the next boot has a persistent overlay instead of the tmpfs fallback (source-verified in
> the tree's kernel/fstools sources; never booted). The stale `board.d/02_network` line
> that sourced the nonexistent `/lib/functions/board.sh` is gone (the image ships the
> corrected board.d + `luofu-mac.sh`), a build guard now fails the image if any installed
> board.d sources a missing helper, and the container marker is
> `BOOT-VERIFIED RECIPE / NOT FLASHABLE-UNTIL-INSTALLED`. A clean production image was
> rebuilt in the isolated clone from patches `001`-`023` (SMP, clock tree, PIE, LSW W1
> probe, LSW gated qid-map write path, GEMAC netdev readiness) with the boot fixes intact:
> sha256/size and every validation result are in SKELETON-SMOKE.md (2026-11-19 afternoon
> session). **The booted image was `001`-`017`; THIS rebuild has not been flashed or
> booted, and the next attended boot is the first test of the full series (SMP + the new
> LSW/PIE/GEMAC drivers).**
>
> **PUBLICATION: NOT READY.** The published `opensource/` half must not be cited as a
> submission-ready repository: ten vendor `.o` files remain in its history and the
> publish checklist is open ([PUBLISH-READINESS.md](../docs/PUBLISH-READINESS.md)).
> This skeleton contains **no** vendor binaries, firmware blobs, extracted DTBs, DTS
> dumps, calibration data or credentials. Values quoted or embedded here are
> structural facts documented in [TARGET-DESIGN.md](../docs/TARGET-DESIGN.md) or in
> the parent evidence index; the artifacts that carry them are local-only.

Everything here is marked one of:

| marker | meaning |
| --- | --- |
| **VERIFIED** | backed by a repo artifact or a dated ledger entry (citation given) |
| **SCHEMATIC** | file shape only; it does not build/run, and it is not a claim |
| **TODO** | implementation, binding or measurement that does not exist |
| **[U]** | unverified/open - a fact nobody has measured yet (TARGET-DESIGN.md legend) |

---

## 1. What is in here, exactly

| path | what it is | real OpenWrt tree location |
| --- | --- | --- |
| `README.md` | this file: status, facts, mapping, TODOs | nowhere (repo documentation) |
| `RELEASE-NOTES.md` | short release status (2026-11-21): verified 2-CPU baseline, the DTS-only SMP fix, the working-LAN workaround, the false-hang retraction | nowhere (repo documentation) |
| `target/linux/hisilicon/Makefile` | target definition: `ARCH:=arm`, `BOARD:=hisilicon`, `SUBTARGETS:=luofu`, feature flags, kernel-version placeholder, default package sketch (**SCHEMATIC**) | `target/linux/hisilicon/Makefile` |
| `target/linux/hisilicon/Kconfig` | **removed for PR-1 (2026-11-27)**: carried as a review stub only; the kernel platform symbols belong in the kernel patch `arch/arm/mach-hisilicon/Kconfig` (patch 001) | not part of the target; see PR-READINESS gate 2 |
| `target/linux/hisilicon/luofu/target.mk` | subtarget: board name, `CPU_TYPE:=cortex-a9`, NAND feature, package sketch (**SCHEMATIC**) | `target/linux/hisilicon/luofu/target.mk` |
| `target/linux/hisilicon/patches-6.18/001-arm-mach-hisilicon-luofu.patch` | draft kernel machine support: new `arch/arm/mach-hisilicon/{Kconfig,Makefile,luofu.c}`; `ARCH_LUOFU` (under the existing upstream `ARCH_HISI`), clean UP-only DT machine descriptor for `hisilicon,luofu-r116`/`hisilicon,luofu`, documented TODO for the `cudy,wr3000-v2` compat, SMP, restart and the L2 AUX replay. **Applies cleanly in the 6.18 tree and the machine object compiles**; never upstreamed, never booted. | `target/linux/hisilicon/patches-<ver>/` |
| `target/linux/hisilicon/patches-6.18/002-arm-kconfig-textofs.patch` | draft core ARM integration: source the new mach Kconfig from `arch/arm/Kconfig`, `machine-$(CONFIG_ARCH_LUOFU) += hisilicon`, `textofs-$(CONFIG_ARCH_LUOFU) := 0x00608000` (load-address derivation, TARGET-DESIGN.md 3.2/5.2). Applies cleanly; compiles together with patch `003` below, which makes the non-immediate offset assemble. | same |
| `target/linux/hisilicon/patches-6.18/003-arm-textofs-nonimmediate.patch` | draft core ARM early-boot fix (2026-11-18): replaces the four `#TEXT_OFFSET` ARM immediates (`arch/arm/kernel/head.S` stext + `pgtbl` macro, `arch/arm/boot/compressed/head.S` two sites) with the kernel's portable `mov_l` constant macro, so the required `0x00608000` text offset assembles (ARM can only encode an 8-bit rotated immediate). Applies cleanly; **full kernel compile RC=0**; load/entry verified at `0x80608000` from the built artifacts. Not reviewed upstream. | same |
| `target/linux/hisilicon/patches-6.18/004-arm-clk-reset-luofu-crg.patch` | first real upstream-style driver (2026-11-18, fifth session): new `drivers/clk/hisilicon/crg-luofu.c` (16 gate clocks + 2-cell-offset reset controller over one **syscon regmap**; gate geometry is driver data, clock IDs are the DT ABI), `include/dt-bindings/clock/hisilicon,luofu-crg.h`, YAML `Documentation/devicetree/bindings/clock/hisilicon,luofu-crg.yaml`, Kconfig/Makefile (`CONFIG_LUOFU_CRG`). Applies cleanly to pristine 6.18.60; **host kernel compile RC=0, no warnings**; `dt_binding_check` pass; **never booted, never bench-run**. | `target/linux/hisilicon/patches-<ver>/` |
| `target/linux/hisilicon/patches-6.18/005-arm-watchdog-luofu-wdt.patch` | first real upstream-style driver (2026-11-18, fifth session): new `drivers/watchdog/luofu-wdt.c` (6.18 `devm` watchdog API; hwver-2 register values are driver data; child of the CRG syscon node, so **no second MMIO claim**; no restart handler/IRQ - documented TODOs), YAML `Documentation/devicetree/bindings/watchdog/hisilicon,luofu-wdt.yaml`, Kconfig/Makefile (`CONFIG_LUOFU_WDT`). Applies cleanly to pristine 6.18.60; **host kernel compile RC=0, no warnings**; `dt_binding_check` pass; **never booted, never bench-run**. | same |
| `target/linux/hisilicon/patches-6.18/006-arm-mtd-nand-luofu-fmc.patch` | FMC SPI-NAND controller (2026-11-18, sixth session): new `drivers/spi/spi-luofu-fmc.c`, a SPI-MEM controller for the 0x10a20000 FMC; the mainline SPI-NAND stack (`drivers/mtd/nand/spi`, ESMT `F50L1G41LC`) owns chip detection, on-die ECC, OOB layout, bad-block handling and the 17 `fixed-partitions`; YAML `Documentation/devicetree/bindings/mtd/hisilicon,luofu-fmc.yaml`, Kconfig/Makefile (`CONFIG_LUOFU_FMC`) and the SPI/SPI-NAND config symbols. Applies cleanly to pristine 6.18.60; **host kernel compile RC=0, 0 warnings from the new files**; `dt_binding_check` pass; **never booted, never bench-run** - the FMC ECC, DMA-OOB and quad-enable semantics are unverified. NOTE: the ESMT F50L1G41LC chip entry is a v6.19 addition supplied here by OpenWrt's generic backport `434-...`. | `target/linux/hisilicon/patches-<ver>/` |
| `target/linux/hisilicon/patches-6.18/007-net-mdio-luofu.patch` | network trio 1/3 (2026-11-18, sixth session): new `drivers/net/mdio/mdio-luofu.c` (6.18 MDIO bus API; the frame/status/data register model and the polled handshake are the ones a previous out-of-tree 5.10 driver exercised on the lab board), Kconfig/Makefile (`CONFIG_LUOFU_MDIO` in `drivers/net/mdio/`), YAML `Documentation/devicetree/bindings/net/hisilicon,luofu-mdio.yaml`. Applies cleanly to pristine 6.18.60; **host kernel compile RC=0, no warnings**; `dt_binding_check` pass; **never booted, never bench-run**. | `target/linux/hisilicon/patches-<ver>/` |
| `target/linux/hisilicon/patches-6.18/008-net-phy-luofu.patch` | network trio 2/3: new `drivers/net/phy/luofu-phy.c` (PHYLIB driver for the Hisilicon "Genius" PHY, PHY ID `0x20669a00` / mask `0xffffff00`; generic clause 22 ops; the vendor per-PHY firmware patch is **not** loaded - documented TODO), Kconfig/Makefile (`CONFIG_LUOFU_PHY`). No YAML by design: PHY drivers match by PHY ID and the PHY children stay standard `ethernet-phy-ieee802.3-c22` nodes. **Host kernel compile RC=0, no warnings**; `checkpatch` clean; **never booted**. | same |
| `target/linux/hisilicon/patches-6.18/009-net-gmac-luofu.patch` | network trio 3/3, **PARTIAL**: new `drivers/net/ethernet/hisilicon/luofu-gmac.c` (platform driver; claims the binding and validates reg/clocks/resets/phy-mode/phy-handle, then **refuses to probe** - the TX/RX ring DMA model is not implemented and has never been decoded, so no netdev is registered), Kconfig/Makefile (`CONFIG_LUOFU_GMAC`), YAML `Documentation/devicetree/bindings/net/hisilicon,luofu-gmac.yaml`. **Host kernel compile RC=0, no warnings**; `dt_binding_check` pass; the GEMAC DTS nodes stay `disabled`. **Not a data-path driver at `009`; extended by `020`; never booted.** | same |
| `target/linux/hisilicon/patches-6.18/020-net-pie-datapath-luofu.patch` | PIE datapath + GEMAC glue (2026-11-18, PIE-datapath session): extends patch `015`'s `drivers/net/ethernet/hisilicon/luofu-pie.c` into a **draft ring engine** - coherent 32-byte descriptor rings for the measured two active RX/TX channels, the recovered v250 global/per-channel register init, mask/unmask + NAPI RX path with the global RX enable via `0x3200` bit 0, a TX producer with poll-only completion, an internal header + exported backend for the MAC, and a read-back verification that tears the engine down on any mismatch; the engine is only armed by the `luofu_pie.arm=1` command-line opt-in (otherwise probe writes no register, enables no clock/reset and requests no IRQ). Also extends patch `009`'s `luofu-gmac.c` into a draft phylink/netdev front end that registers a netdev only when the PIE backend is armed, forwards `ndo_start_xmit` to PIE and writes only the measured 1 Gbps link-up/link-down MAC words; the binding gains the `hisilicon,rx-ring`/`hisilicon,tx-ring` ring tables and both YAMLs are updated. **Host kernel compile RC=0 (0 warnings from the new/changed files), `dt_binding_check` pass, board DTS zero warnings, config re-derivation idempotent, checkpatch 0/0**; RX completion decode and the switch egress map are still open, **never booted, and no PIE register has ever been written**. | same |
| `target/linux/hisilicon/patches-6.18/021-net-lsw-init-luofu.patch` | internal-switch read-only D1b baseline probe (2026-11-18, LSW-init session): extends patch `016` with the 17-window model (two measured DDR windows validated but never ioremapped), the CRG syscon powered-state gate, the 30-word measured register baseline and the word-for-word read-only validation of both qid maps (384 measured words, derived contiguous qid 1..104 model); no `writel()`, no clock/reset write, no netdev/switchdev registration, probe always fails closed. **Host compile/binding/DTS/config/checkpatch clean; never run on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/022-net-lsw-qidmap-write-luofu.patch` | **connectivity 1/2** (2026-11-19): LSW staged write path behind explicit attended gates - `luofu_switch.arm=1` does W3 (enable the two gate clocks, release the four resets, re-check the powered state, snapshot the measured words/qid maps read-only; no LSW register write) and `luofu_switch.arm=1 luofu_switch.qidmap=1` does W4/W5 (pre-write conformance gate, program the W2 qid-map set for the 13 populated rows, full readback verification, restore-on-mismatch). New `luofu-switch.h` publishes `luofu_switch_probed()`/`luofu_switch_ready()`; the devicetree port model gains the measured hardware port number (`hisilicon,port` 9-12) validated against the populated qid rows. Kconfig help only, no symbol. **Host compile (WERROR, 0 warnings), `dt_binding_check`, board DTS zero warnings, checkpatch 0/0; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/023-net-gmac-netdev-connect-luofu.patch` | **connectivity 2/2** (2026-11-19): GEMAC netdev readiness - registration requires `luofu_pie_armed()` **and** `luofu_switch_ready()` (`LUOFU_GMAC` now `depends on LUOFU_SWITCH`); phylink type fixed to `PHYLINK_NETDEV` with `config.dev = &ndev->dev` so the resolve work drives the carrier; netdev address from `of_get_mac_address()` with a logged random locally-administered fallback; link-up log line. The only MAC register writes stay the measured 1 Gbps link-up/down words. **Host compile (WERROR, 0 warnings), `dt_binding_check`, checkpatch 0/0; never executed on hardware; RX delivery and TX egress selection remain open.** | same |
| `target/linux/hisilicon/patches-6.18/024-net-pie-completion-decode-luofu.patch` | **PIE completion decode 1/1** (2026-11-19, host-only, never executed): decodes the recovered v250 RX completion descriptor (u16 frame length at +0, 7-bit status/error at +8, port/vport at +16 or the packed +23/+24 fields, tag class at +10 bits 5:4) and feeds it into the NAPI poll - validated length, error frames and unknown ports are dropped and counted, good frames are handed to the net_device that registered the completion port (`luofu_pie_rx_register()`/`unregister()`, called by the GEMAC front end around open/stop with the DT `hisilicon,port` 8..12), and the slot is re-armed with a fresh coherent buffer plus the recovered write/"sf" pointer update. TX now writes the full recovered normal non-TSO descriptor (valid/class/offload byte, DMA address, `port` number plus its `1 << port` bitmap tag, type-0 control words) and rings the doorbell with the masked ring index; completion reclaim uses the ring-index read pointer. Keeps `luofu_pie.arm=1` and the fail-closed probe; no S/W checksum or VLAN offload is claimed (`CHECKSUM_NONE`, in-frame tag preserved); TSO and multi-fragment TX descriptors are decoded at branch level only and not written. Binding: the GEMAC binding adds the required `hisilicon,port`, the PIE binding describes the decode. **Host compile (WERROR, 0 warnings), `dt_binding_check`, board DTS zero warnings, checkpatch 0/0; never executed on hardware; descriptor acceptance and the LSW egress queue handle remain open.** | same |
| `target/linux/hisilicon/patches-6.18/025-net-lsw-egress-luofu.patch` | **LSW egress 1/1** (2026-11-19, host-only, never executed): third attended gate `luofu_switch.egress=1` (requires `arm=1`) implementing the vendor R1/R3/R5 probe-configuration write set in `luofu-switch.c`/`luofu-switch-regs.h` - pre-write conformance (EQM indirect interface idle, stable target words, `fam+0x504` equal to the computed cell count), the nine dp/ips/eqm writes in the recovered order, readback against values derived from the pre-write snapshot, restore-on-mismatch (also in `remove()`), and a ready state that requires both this stage and the qid map. R4/`fam` is read-only; the EQM queue tables stay excluded (contents [U]). Records the `port_bitmap` queue-allocation decode and the EQM indirect command-word decode. **Host compile (WERROR, 0 warnings from the changed files), 001-025 chain apply RC=0 (25/25), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/026-net-gmac-bdinfo-mac-nvmem.patch` | **bdinfo MAC nvmem 1/1** (2026-11-19): GEMAC MAC-source hardening for the board-DTS nvmem wiring - `of_get_mac_address()` now runs before netdev allocation, `-EPROBE_DEFER` from a not-yet-registered MTD nvmem provider defers probe (instead of randomly inventing an identity), every other error keeps the logged random fallback, and the driver installs the standard `ndo_set_mac_address = eth_mac_addr` / `ndo_validate_addr = eth_validate_addr` callbacks so the existing userspace provisioner can apply the same factory addresses through netifd. No new write path, no register access. **Host compile (WERROR, 0 warnings), `dt_binding_check`, board DTS zero warnings, dt-validate no new diagnostic, checkpatch 0/0; never executed on hardware; the MTD nvmem read is [U].** | same |
| `target/linux/hisilicon/patches-6.18/032-net-lsw-eqm-qminit.patch` | **LSW QM/EQM 1/1** (2026-11-19; decode host-only, first hardware run image 14791958): fifth attended gate `luofu_switch.qminit=1` (requires `arm=1 egress=1 qidmap=1 eps=1`) implementing the recovered EQM queue-manager init write set in `luofu-switch.c`/`luofu-switch-regs.h` - tables 19 (cell-count record), 32 (per-queue-port deque record), 35 (per-qid buffer record), 17 (scheduler profile), 16 (per-qid tag row) and 34 (per-qid deque map) for the nine wired queue groups (ports 4..12, qids 1..72, profiles {0..7,17,18}) = 169 entries / 845 words, decoded from the pinned vendor `hi_lsw_dp.ko` fixture (no vendor binary added). Pre-write conformance (indirect interface idle, every target entry stable across two reads), pre-write snapshot, values derived from the snapshot plus the vendor formulas, per-field readback verification, restore-on-mismatch and restore in `remove()`; `luofu_switch_ready()` requires the whole W3-W7 write set, so the GEMAC front end cannot register a netdev on a partial data path. **Three hardware rounds (2026-11-19), all refused fail-closed with GEMAC unregistered.** Round 1 (image 14791958): W3-W6 verified on silicon, W7 snapshot passed (845 words read, stable, interface idle), strict table-19 readback failed (wrote 0xffffffff, read 0x3fff). Round 2 (image 5d2c5476): table-19 acknowledge path worked and its read view (fresh block 0x0, after write 0x3fff 0x3e8 0x3fff 0x1ffffff 0x0) proved the engine implements per-word field-width masks of the written record; **tables 32 and 35 verified on silicon**, then table 17 failed on its words 0/4 (read 0 although written) while words 1-3 read back exactly - so the write/read data-register mapping is correct, not shifted, and the engine simply does not implement all words as readable. The fixed patch (revision 3) uses **tiered verification**: STRICT fail-closed only on bench-proven fields (table 32 slot priorities, table 35 word 0 bytes 1-2, table 17 words 1-3), DIAG for the not-yet-bench-proven tables 16/34 (writes acknowledged, read views logged for promotion), ACK for write-only table 19; restore restores only bench-proven entries and deliberately leaves table 19 / tables 16/34 as written (their read views cannot restore a record), with the block powered down and readiness refused; the mismatch log prints the bench-proven mask, snapshot value and full 5-word read view. Also corrects patch 025's EQM indirect error bit (bit29, not bit5) and restores the W6 EPS words on failure/remove. Table 38 (needs the vendor table-manager id) and the ports 40..43 virtual-port class are deliberately excluded and documented. **Host compile (WERROR, 0 warnings), 001-034 chain apply RC=0 (34/34), checkpatch 0 errors; bindings/DTS/config unchanged.** | same |
| `target/linux/hisilicon/patches-6.18/036-net-lsw-pfe-init.patch` | **LSW PFE init 1/1 + W7 counter fix** (2026-11-20, host-only, never executed): sixth attended gate `luofu_switch.pfe=1` (requires `arm=1 egress=1 qidmap=1 eps=1 qminit=1`) implementing the recovered **PFE forwarding-engine base init** - the vendor runs the PFE probe after the DP probe and programs four direct words before its CFE/rootif layer is usable: `pe+0x400 = 2`, `pfe_glb+0x2c` = read-modify keeping bits 15..0, `pfe_glb+0x204 = 1`, `opp+0x110 = 0` (decoded from the pinned `hi_lsw_pfe.ko`, 52,412 B, sha256 `12ea9fcb90bef0b77f8ba54b4781f72de4af91b2a24c31d68813878212c49d1a`). Every word snapshotted, stable-two-reads, computed expected value, read back, restore-on-mismatch (also in `remove()`); readiness now requires W3-W8, so GEMAC only registers with the PFE init in place. Also fixes the revision-3 tier-count bug (the success line printed 0 verified because every masked entry incremented the diagnostic counter; now STRICT-passing entries count verified - 91 = 9 table-32 + 72 table-35 + 10 table-17 - and only tables 16/34 count as diagnostic, 77). Documents the remaining gap layers (IFC default-classification table at `ifc+0x50000` 16-byte entries, L2/VLAN + CFE/rootif contract, NAPT/MCC, table 38/VP class, per-port MAC config, PIE queue handle) for the following stages. **Host compile (WERROR, 0 warnings), 001-036 chain apply RC=0 (36/36), checkpatch 0 errors; bindings/DTS/config unchanged; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/038-net-gmac-maxframe-init.patch` | **MAC max-frame init 1/1 (W9)** (2026-11-20, host-only, never executed): seventh attended gate `luofu_gmac.hwinit=1` - the vendor MAC driver programs register **0x100** with low 14 bits = MTU+4 (`hi_mac_hw_mtu@0x38c`; helpers are plain base+offset MMIO) and the MAC drops over-max frames in **both** directions (rx/tx_overmax_pkt counters). Our GEMAC front end never wrote it; with six gates armed on hardware the link was up but no frame moved (zero PIE RX, no wire TX), so a zero max-frame is the next decoded candidate. W9 snapshots reg 0x100, requires it stable across two reads, writes `(pre & ~GENMASK(13,0)) | ((mtu+4) & GENMASK(13,0))`, reads back, restores the snapshot on mismatch and re-runs from `ndo_change_mtu`; the GEMAC driver refuses to register a netdev unless W9 is armed once the accepted attended path is reached. Only that one MAC register is touched. **Host compile (WERROR, 0 warnings), 001-038 chain apply RC=0 (38/38), checkpatch 0 errors; bindings/DTS/config unchanged; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/010-arm-luofu-restart.patch` | machine restart (2026-11-18, seventh session): new `drivers/power/reset/luofu-reboot.c` (restart handler over two syscon regmaps: saves the SYSCTRL A/B boot selector with a read-back write-same, issues the CRG software-reset command from the vendor `reboot-offset`/`softrst_val0/1` values and falls back to the CRG watchdog; probe touches no register), YAMLs `power/reset/hisilicon,luofu-reboot.yaml` and `soc/hisilicon/hisilicon,luofu-sysctrl.yaml`, Kconfig/Makefile (`CONFIG_LUOFU_REBOOT`). Applies cleanly to pristine 6.18.60; **host kernel compile RC=0, no warnings**; `dt_binding_check` pass; **the CRG reset command sequence is PROVISIONAL and has never run on hardware; never booted**. | `target/linux/hisilicon/patches-<ver>/` |
| `target/linux/hisilicon/luofu/config-5.10` | kernel-config skeleton derived from the only kernel the lab has evidence for (5.10.201) - **NOT the final upstream config**; lab symbol names marked. Superseded for 6.18 by the re-derived file below; kept as the 5.10 reference | `target/linux/hisilicon/luofu/config-<release>` after re-derivation |
| `target/linux/hisilicon/luofu/config-6.18` | **re-derived** 6.18 kernel-config delta (2026-11-18) emitted by the tree's canonical top-level `make kernel_oldconfig` with its own OpenWrt GCC 14.4.0 toolchain; provenance-marked (**[L]** lab value / **[P]** platform selection / **[N]** new driver symbols + their selects / unmarked oldconfig resolution); idempotent under a second run, and symbol-identical to a canonical re-derivation with the new driver Kconfig. It enables `ARCH_HISI`+`ARCH_LUOFU`+`CONFIG_LUOFU_CRG/WDT/FMC`, the SPI/SPI-NAND stack (`CONFIG_SPI`, `CONFIG_SPI_MEM`, `CONFIG_MTD_SPI_NAND`), the network symbols `CONFIG_LUOFU_MDIO/PHY/GMAC` (GEMAC now a draft netdev/phylink front end over PIE), the pinctrl/thermal/PCIe/PIE/switch drafts (`CONFIG_LUOFU_PINCTRL`, `CONFIG_LUOFU_TVSENSOR`, `CONFIG_LUOFU_PCIE`, `CONFIG_LUOFU_PIE`, `CONFIG_LUOFU_SWITCH`) and the boot selector (`CONFIG_LUOFU_SELECTOR`); patch `020` makes GEMAC select `CONFIG_PHYLINK`, so the delta resolves it to `y`; patch `021` adds no symbol (help text only), and patches `022`/`023` add no symbol either (both `CONFIG_LUOFU_SWITCH` and `CONFIG_LUOFU_GMAC` stay `y`; the new `LUOFU_GMAC depends on LUOFU_SWITCH` resolves identically), so the delta's symbol set is unchanged by them; with patches `001`-`023` the **full kernel compiles** (RC=0, `CONFIG_WERROR=y`, 0 warnings) and only the 2026-11-19 userspace boot was ever run | same |
| `target/linux/hisilicon/image/Makefile` + `image/luofu.mk` + `image/luofu-ubinize.cfg` | board image Makefile (main idiom: `image.mk`, includes the subtarget file, `BuildImage`) plus the **real** target image chain: `kernel-bin | luofu-check-textofs | append-dtb | uImage none | luofu-fip-slice | luofu-fip-manifest`, then `luofu-rootfs-ubi | luofu-sysupgrade-container | append-metadata`. Every target-specific stage validates its own output and fails closed; the rootfs UBI stage emits the static `squashfs` volume **plus the empty dynamic `rootfs_data` overlay volume (autoresize)**, and a base-files guard fails the build if an installed board.d sources a missing helper. **host-built 2026-11-18; rebuilt 2026-11-19 with the overlay volume and series `001`-`023` (image sha256 see the build session below; never flashed/booted)** | `target/linux/hisilicon/image/` |
| `target/linux/hisilicon/luofu/profiles/cudy_wr3000-v2.mk.unused` | legacy profile sketch, kept only as history; main derives the device symbol from the image stanza | not copied (only if a targeted release uses profiles) |
| `target/linux/hisilicon/base-files/lib/upgrade/platform.sh` | sysupgrade hooks: `platform_check_image` re-derives the container structure from the received bytes (tar layout, `CONTROL`, uImage load/entry, FIP trailer/gate/descriptor constants, rootfs UBI volume shape, `fip-manifest.txt` cross-check, slot budgets) and returns 74 for a foreign/vendor image; `platform_do_upgrade` implements the A/B install path host-side (two in-boot witnesses must agree on the active pair, the inactive kernel+rootfs slots are located by `/proc/mtd` label, written with `mtd`/`ubiformat`, read back, and only then the selector moves; it never touches the active pair, `rootfs_data` or the env blocks). **`sh -n` clean; host-checked against the real built container and corrupted/foreign variants; install path mocked-tested by `tools/test-platform-abinstall.sh`; never run on hardware**. The two-witness active-pair check is only valid because the image re-records the running pair on every boot (recorder row below); the handover is the loader's env-mismatch path, not an env write (corrected 2026-11-18, [`SELECTOR-0x21.md`](../docs/SELECTOR-0x21.md)) | same path (board-level base-files) |
| `target/linux/hisilicon/base-files/etc/init.d/luofu_record_pair` (**removed for PR-1, 2026-11-26**) | boot-time running-pair recorder (2026-11-18 selector-fix session): `START=96`, after `/etc/init.d/done`; derives the booted rootfs pair from `/sys/class/ubi/ubi0/mtd_num` plus that mtd's `/proc/mtd` label (with an optional `/proc/cmdline` `ubi.mtd=` cross-check), waits a bounded time for the luofu-selector interface, logs through syslog, and writes the running pair to `next_pair` only when the recorded value is one of the two established pairs and differs (idempotent; a matching record means no write). It never writes manual/unknown values, never blocks the boot indefinitely and never touches the env blocks. `sh -n` clean; mocked-tested in `tools/test-platform-abinstall.sh`; enabled automatically by the image (`prepare_rootfs` creates `S96luofu_record_pair`); **never run on hardware** | same path (board-level base-files) |
| `target/linux/hisilicon/base-files/etc/board.d/02_network` | board detection / network-defaults at board level (main idiom): applies the vendor LAN/WAN interface map through `luofu-netdev.sh` **only when the four GEMAC netdevs exist** (guarded placeholder below; no netifd config is invented while the netdevs are attended-gated) and calls the factory-MAC provisioning helper, recording LAN/WAN addresses through the standard `ucidef_set_interface_macaddr` board.json path (**host-validated**, never booted) | same path (mode 0755) |
| `target/linux/hisilicon/base-files/lib/functions/luofu-mac.sh` | factory-MAC provisioning helper (2026-11-18): reads the plaintext 6-byte `bdinfo` copy at `0xde00` with `mtd_get_mac_binary` (direct `/dev/mtdN` fallback), validates it (unicast, universally administered, not erased/zero, OUI/NIC sanity incl. the `...:ff:ff:ff` WAN-wrap case), derives LAN = base MAC and WAN = base+1 exactly like the vendor scripts, records both with `ucidef_set_interface_macaddr`, and falls back to a logged locally-administered random pair when bdinfo is missing/corrupt; the bdinfo partition is never written. `sh -n` clean; mocked-tested by `tools/test-mac-provisioning.sh`; **never run on hardware** | same path (board-level base-files) |
| `target/linux/hisilicon/base-files/lib/functions/luofu-netdev.sh` | guarded LAN/WAN interface map (2026-11-19): records the vendor R116 map (WAN = `eth3`, LAN = `eth2 eth1 eth0`, `parent:rootfs-2.4.15/etc/board.d/02_network:25-29`) only when all four expected GEMAC netdevs exist, and logs a placeholder naming the missing devices otherwise - it never invents a netifd config for a device that does not exist. Documents the LSW MAC-port correlation (gmac1..4 = ports 9..12; qid-table rows cover switch ports 4-12, of which 4-7 are the internal PIE host ports) and carries the `TODO(netdevs)` for the day the netdevs stop being attended-gated. `LUOFU_NET_TEST_ROOT` seam for host tests; mocked-tested by `tools/test-mac-nvmem.sh`; **never run on hardware** | same path (board-level base-files) |
| `tools/test-mac-provisioning.sh` | host-side mocked test for the factory-MAC provisioning: sources the real `luofu-mac.sh` with `LUOFU_MAC_TEST_ROOT` pointing at a fake `/proc/mtd`, fake mtd devices and mocked `mtd_get_mac_binary`/`/dev/urandom`/`ucidef_set_interface_macaddr` seams. Covers both read paths, label-not-index lookup, the exact `0xde00` offset (with decoys elsewhere), normalization, every validation rejection, the vendor `macaddr_add` increment (incl. the NIC-field wrap) against the system.sh implementation, random-fallback bit handling/failure, the apply order and that the factory bytes are never modified: **103/103 assertions pass** (2026-11-18; still passes after the 2026-11-19 board.d change) | repo tool (host-only; no device) |
| `tools/test-mac-nvmem.sh` | host-side test for the bdinfo-MAC nvmem wiring and the guarded LAN/WAN map (2026-11-19): static checks of the board.d/helper/patch wiring, a synthetic `bdinfo` image read exactly like `mtd_nvmem_reg_read()` (decoys outside `+0xde00`, erased/all-zero fail-safe cases, kernel 48-bit vs userspace 24-bit add wrap), per-node cell offsets parsed from the DTS, cpp+dtc compile of the board DTS with zero warnings plus decompiled-tree phandle checks (`--kernel <tree>`), and mocked `/sys/class/net` scenarios of the interface map (all present -> vendor map; any missing -> placeholder, no config invented). Also re-runs `test-mac-provisioning.sh` (103/103) for backward compatibility: **96/96 assertions pass** (2026-11-19) | repo tool (host-only; no device) |
| `target/linux/hisilicon/dts/luofu-r116.dts` | draft upstreamable DTS derived from the lab DTS; TODO-heavy. The CRG, watchdog and FMC nodes match their written bindings (CRG = one syscon system-controller node + watchdog child with clock IDs from the header; FMC = a SPI bus with one `spi-nand` child carrying the 17 fixed partitions and consuming the CRG `sfc_clk` gate and `sfc_rst` reset), the MDIO node matches patch `007` (seven CRG resets added), the GEMAC nodes match patches `009`/`020`/`023`/`026` and the PIE node carries the measured two-RX/two-TX ring tables (patch `020`); the bdinfo partition carries the factory-MAC nvmem cell (`read-only` + `nvmem-layout`/`fixed-layout`/`mac-base` at `+0xde00`, 6 bytes) and gmac1..3 use cell offset 0 (LAN base) / gmac4 offset 1 (WAN base+1, patch `026`); the net-lane DTS now enables the LSW/PIE/GEMAC nodes, but the drivers still fail closed on a default boot (PIE only arms behind `luofu_pie.arm=1`, the LSW probe refuses without `luofu_switch.arm=1`, and GEMAC refuses/defer until both are ready); the SYSCTRL syscon also carries the machine-restart (`010`) and boot-selector (`017`) nodes, the latter enabled because its probe performs no register access; every other node is still a proposal (**UNTESTED**). The target `dts/` + `DEVICE_DTS_DIR := ../dts` mechanism is the chosen delivery, a kernel-patch copy is an alternative not to be hand-maintained in parallel | `target/linux/hisilicon/dts/luofu-r116.dts` |
| `dts/luofu-r116-overlay.dts` | minimal **loader-match stub** for our own base DTB: root `vendor_id="hsan"`, compatible `hsan-luofu`, `board_id=<3>`, one no-op fragment targeting `/`; mirrors the decoded overlay matcher and applies with libfdt. Not a vendor DTBO, no vendor bytes; it becomes a real board overlay only when there is a real board delta (and binding) to carry (**UNTESTED**, never booted) | `target/linux/hisilicon/dts/luofu-r116-overlay.dts` |
| `tools/fip-slice.py` | decoded trailer parser + fail-closed check/assemble/manifest + **`make-trailer`** (generates a structurally valid trailer from user-supplied base DTB + overlays; refuses to skip the gate/match/overlay checks; no vendor bytes embedded; one attended boot of a novel trailer still required) | `scripts/fip-slice.py` (or a target-local tools path) in the OpenWrt tree |
| `tools/luofu-image.py` | host assembly/validation helper for the image recipe: `rootfs-ubi` (squashfs -> the standard two-volume UBI: static `squashfs` at vol_id 0 plus the **empty dynamic `rootfs_data` overlay volume** at vol_id 1, `vol_size=1MiB`, `vol_flags=autoresize`; re-parses EC/VID headers and CRCs, the layout volume table, both volumes' name/type/flags/reserved PEBs, the cfg-vol_size-vs-reserved cross-check, every static-LEB data CRC, the reserve-vs-slot budget and the rootfs slot budget), `sysupgrade` (deterministic tar with `CONTROL`, `kernel`, `root`, `fip-manifest.txt` and the honest `BOOT-VERIFIED RECIPE / NOT FLASHABLE-UNTIL-INSTALLED` `INSTALL-STATUS.txt` marker; cross-checks the slice against a manifest re-derived from the bytes) and `check-container` (independent read-back of a built container). Refuses vendor-derived input paths, unknown ubinize-cfg keys, a pre-filled/non-autoresize `rootfs_data` volume and a non-static squashfs volume; never touches a device | `scripts/luofu-image.py` |
| `tools/build-kernel-slice.sh` | reproducible, fail-closed **host** script for the first own-artifact FIP kernel slice: cpp+dtc the base DTS and the match overlay, `mkimage` the 6.18 zImage, generate the trailer with `make-trailer`, assemble the slice, run `check`/`manifest`, and re-read the gate/descriptor/load address independently. Refuses missing inputs and any vendor-derived input path; never touches a device. It outputs a structurally validated slice that has **never been booted** | the standalone host reproduction that produced the first own-artifact slice (never booted); its steps are now also wired into `image/luofu.mk` |
| `tools/test-platform-abinstall.sh` | host-side mocked test for the A/B install path: sources the real `base-files/lib/upgrade/platform.sh`, exports the script's `LUOFU_TEST_ROOT` hook to a fixture tree and runs `platform_do_upgrade` against fake `/proc/mtd`, fake `/sys/class/ubi/ubi0/mtd_num`, fake selector sysfs and `mtd`/`ubiformat`/`sync`/`reboot` shims. Covers A->B and B->A slot selection, the kernel-then-rootfs-then-sync write order, the last-step selector move, and refusals for an unmeasured selector, a selector/rootfs pair mismatch, a missing selector, slot-budget overflows, a foreign image, a failing kernel/rootfs write, a failing selector store and a failed container re-check; and the boot-time recorder (16 additional scenarios: A/B boot recording, idempotence, manual/unknown/absent-interface/absent-UBI fail-safe paths, a failing store, a failed read-back and a cmdline cross-check disagreement); with `--container` it also runs the real built image through the real `platform_check_image`. 94/94 fixture assertions and 100/100 with the real 6,185,262 B container pass (2026-11-18 selector-fix session) | repo tool (host-only; no device) |
| `../docs/TARGET-SKELETON.md` | one-page index/status of this skeleton, pointing back at TARGET-DESIGN.md | nowhere (repo documentation) |

Deliberately **absent**: a factory/install image stanza (the first-install path is an
open question, TARGET-DESIGN.md section 5.5), any Wi-Fi driver, any switch data path (the
internal switch has a read-only probe draft only) and any U-Boot source. The A/B write path now exists host-side (`platform_do_upgrade`, selector
driver patch `017`), but it has never run on hardware and the install path remains
unvalidated (TARGET-DESIGN.md section 3.4).

---

## 2. What is verified from the lab (citations)

These are the facts the skeleton is built on. They are evidence from the bench and
the parent repository; they are **not** evidence that any target builds or boots.

| fact | evidence |
| --- | --- |
| Board is the luofu v2 design (Hi5671Y, 2x Cortex-A9, 128 MB DDR3, 128 MB NAND, board R116), **not** the MediaTek v1; enclosure label may say v1 | TARGET-DESIGN.md section 2 (`HARDWARE-IDENTITY.md`; parent `BENCH-FACTS.md` section 1) |
| Stock loader boots with `bootcmd=mtd read kernel${bootflag} ${loadaddr}; bootfip ${loadaddr}`; `loadaddr=0x83200000`, `bootflag=a/b` | TARGET-DESIGN.md section 3.1; parent `BENCH-FACTS.md` section 5; local env dump (not published) |
| `bootfip` accepts only the vendor FIP package (uImage + trailer); a bare uImage is refused | TARGET-DESIGN.md section 3.1; `docs/phase42-decode/report.md`; ledger 2026-10-14 |
| The pre-entry gate is the overlay-container magic `0xd7b7ab1e` at `0x40 + ih_size + base-DTB totalsize`; entry is taken only if the applier returns 0 | TARGET-DESIGN.md section 3.2; `docs/phase42-decode/report.md` section 2; ledger PHASE 95/99 (2026-10-11) |
| The bench lane carries a fixed **40,732-byte** trailer copied verbatim into every slice. The format was decoded offline on 2026-11-18 (from the local U-Boot binary + artifacts); `make-trailer` now reproduces the vendor 2.4.15 container (40,828 B) and the 2.5.24 container byte-for-byte from user-supplied inputs. The bench lane itself still copies the fixed artifact until a generated trailer has had one attended boot | `docs/TRAILER-FORMAT.md`; ledger 2026-11-18 (trailer decode); parent `tools/fire-preflight.sh`; ledger 2026-11-17 08:05 |
| Trailer anatomy: base DTB 31,220 B + 96-byte descriptor + overlay 4,592 B (board_id 0) + overlay 4,920 B (board_id 3); container total 9,608 B; the fixed artifact is 96 B shorter than the vendor tail (missing bytes inside the last overlay's 1,024-byte FDT padding) | TARGET-DESIGN.md section 3.2; ledger PHASE 91; re-parsed locally on 2026-11-18 from the local-only artifact (the artifact is not in this repo) |
| uImage identity in the bench lane: `mkimage -A arm -O linux -T kernel -C none -a 0x80608000 -e 0x80608000 -n Linux-5.10.201`; `bootfip` reads it as `Image Name: Linux-5.10.201` | TARGET-DESIGN.md section 3.2; local build lane `build-3dl.sh`; ledger PHASE 100/125 |
| Load/entry address follows from the loader staging base and the kernel's `TEXT_OFFSET`: `(0x83200000 & 0xf8000000) + 0x00608000 = 0x80608000`; the lab hit this as a link-address defect | TARGET-DESIGN.md section 3.2; ledger PHASE 93-100 |
| NAND partition map (17 fixed partitions, total 0x8000000) and slot sizes: `kernela`/`kernelb` 8,650,752 B, `rootfsa`/`rootfsb` 24,313,856 B | TARGET-DESIGN.md section 3.3; `docs/soc/vendor-dt-notes.md` section 6; parent `BENCH-FACTS.md` section 5 |
| The lab DTS is wrong for upstream: it truncates `upgrade` to 0x1500000 and adds a bench `lab` partition; the stock size is 0x1d80000 | TARGET-DESIGN.md section 3.3; `tools/lab-src/arch/arm/boot/dts/luofu-r116.dts` (parent) |
| rootfs slots hold squashfs in a static UBI volume named `squashfs` **plus the empty dynamic `rootfs_data` overlay volume** (vol_id 1, `vol_size=1MiB`, `vol_flags=autoresize`); geometry p=131072 m=2048 s=2048 O=2048, 117 LEBs of 126,976 B in the lab build | TARGET-DESIGN.md sections 5.1/5.3; `docs/FLASH-PLAN.md` 0.1 |
| the persistent overlay is an **in-slot empty dynamic UBI volume `rootfs_data`** (autoresize; the kernel UBIFS autocreate formats it on the first read-write mount - source-verified, never booted); the vendor shared mtd15 `rootfs_data` JFFS2 partition is **not** used and is left untouched | TARGET-DESIGN.md sections 5.1/5.3; `docs/HAZARDS.md` section 6; 2026-11-19 afternoon rebuild |
| A/B pair is selected by the loader's env `bootflag` (`bootcmd` reads `kernel${bootflag}`); the SYSCTRL cell `0x10100C08` is its record: bootfip stores the opposite pair's low byte before Linux starts (0x11 for an A boot, 0x10 for a B boot) and the loader re-stamps the env on a mismatch. 0x00 = power-on cleared; `0x21` = the project's bench marker (vendor userspace writes only 0x10/0x11; normalised on the same boot, never persists). A boot that reaches userspace must re-record the running pair, which the target image's recorder does. Environment blocks enva (mtd3)/envb (mtd4), format `crc32-LE(4) \| flags(1) \| data(131067)`, loader-owned | `docs/SELECTOR-0x21.md` (local-evidence reconstruction); TARGET-DESIGN.md section 3.4; parent `BENCH-FACTS.md` section 5 |
| Stock U-Boot checksum verifiers are off the boot path; the uImage hcrc/dcrc checks are not what refuses a slice | TARGET-DESIGN.md section 3.1; `docs/phase42-decode/report.md` section 2 |
| DTS node values (addresses, interrupts, clock/reset geometry, partitions, PHY mapping, thermal trips) | `tools/lab-src/arch/arm/boot/dts/luofu-r116.dts` (parent tracked mirror); `docs/soc/vendor-dt-notes.md`; TARGET-DESIGN.md section 6 |
| Live LSW windows, W1 register baseline and qid maps A/B (2026-11-18) | read-only inventory `parent:build/bench-inventory/20261118T130512Z-inv1-run/` (476 LSW reads, all stable); analysis [INVENTORY-2026-11-18.md](../docs/INVENTORY-2026-11-18.md) section 3; [V] for that one boot |

**Decoded on 2026-11-18 (offline, see `docs/TRAILER-FORMAT.md`):** the overlay
match rule (vendor_id env + compatible-family table + board_id/strap), the descriptor
shape (+8/+12/+20 are hard-checked `32`, +16 is the entry count, entries are 32-byte
totalsize/offset records), the 96-byte short-trailer explanation (zero FDT padding cut),
the loader validation order (uImage header only, no CRC, FDT header, applier, overlay
apply), and the fact that the vendor containers can be generated byte-for-byte.

**Still not verified:** the meaning of the +8/+12/+20 constants and the unvalidated
+24/+28/entry reserved words, the 628-byte slot-only scrambled region after the
container, whether the stock loader overrides `/chosen/bootargs`, how `root=`/UBI
arguments reach the kernel, the selector protocol for both pairs, the Linux read path
for the boot selector, the install path, and any driver or DTS build. The factory-MAC
source is resolved (`bdinfo+0xde00`, TARGET-DESIGN.md open question 5) and the target
provisioning is implemented and mocked-tested, but **nothing has read bdinfo on a booted
target yet**. The same six bytes are also wired into the kernel through the bdinfo MTD
nvmem cell (2026-11-19), but that read path is equally unmeasured, and the addresses reach
a netdev only once the switch port map exists. One attended boot of a novel generated
trailer is still required.
See TARGET-DESIGN.md section 12.

---

## 3. The non-negotiable image facts

These come from the stock loader and were found the hard way on the bench (TARGET-DESIGN.md
section 3). Any future recipe that contradicts one of them is wrong. The image
`Makefile` repeats them inline.

### 3.1 Kernel slot = legacy uImage + FIP overlay-container trailer

    +------------------+-----------------------------+---------------------------+
    | uImage header    | kernel payload              | FIP trailer               |
    | 0x40 bytes       | zImage (+ appended DTB)     | base DTB + descriptor +   |
    |                  |                             | board DTBO overlays       |
    +------------------+-----------------------------+---------------------------+
    ^ slice offset 0                                 ^ 0x40 + ih_size

- The slot budget is **8,650,752 bytes**. Anything larger must fail the build.
- Trailer anatomy (the vendor 2.4.15 container, 40,828 B; values recovered from
  the local-only stock slot dump and the vendor sysupgrade image): base DTB at 0
  (FDT `d00dfeed`, totalsize 31,220 = 0x79f4); 96-byte overlay-container
  descriptor at 31,220 (32-byte header + 2 x 32-byte entries for this board);
  overlay 0 4,592 B at 31,316 (board_id 0); overlay 1 4,920 B at 35,908
  (board_id 3, this R116). The descriptor's container total is 9,608 B, so the
  nominal end is 40,828 B. A second independent vendor container in the 2.5.24
  firmware (base DTB 31,300; overlays 4,604/4,968; total 9,668) has the same
  descriptor shape. See `docs/TRAILER-FORMAT.md` for the byte tables.
- The fixed bench-lane trailer is **40,732 bytes and is byte-identical to the
  first 40,732 bytes of that 40,828-byte container**: the last 96 bytes of the
  last overlay's 1,024-byte all-zero FDT trailing padding are absent (its
  logical content still ends at 39,804 B). Both lengths have booted on the
  bench. The loader tolerates the short version because the applier never
  compares the declared container total with the bytes present, and the overlay
  is opened into a 128 KiB work buffer where the missing bytes fall in unused
  FDT padding. **Why the artifact was cut to 40,732 is not documented** [U];
  the arithmetic 31,220 + 4,592 + 4,920 = 40,732 (the old descriptor-less tail
  size) suggests the historical length was kept [I]. The 40,732 size is a lab
  convention enforced by the fire preflight, not a loader requirement.
- The 96-byte descriptor is now **fully decoded** (2026-11-18 disassembly of the
  on-device U-Boot 2022.07 build; big-endian words, relative to the descriptor):
  header `+0` magic `0xd7b7ab1e`, `+4` container total (the loader only
  checks it is <= 8 MiB), `+8`/`+12`/`+20` required constant **32** (their meanings
  are [U]; the loader accepts nothing else), `+16` entry count (<= 64, the
  applier's loop bound), `+24`/`+28` unread zero. Entries start at `+32`, stride
  32, count entries: entry `+0` = that overlay's FDT totalsize (the loader does
  not read it), entry `+4` = overlay offset relative to the descriptor (read; the
  target must be a valid FDT <= 128 KiB), entry `+8..+28` unread zero.
  Correcting the earlier reading: `+36` is entry 0's offset (96 = 32 + 32 x
  count), not a stored descriptor length; `+68` is entry 1's offset (4,688 =
  96 + 4,592). `tools/fip-slice.py` recomputes all of this from the file it is
  given; no vendor bytes are embedded.
- The overlay match rule is **decoded** as well: the loader compares the
  overlay's root `vendor_id` with the environment's `vendorid` (stock: `hsan`),
  then matches the first `compatible` string against an 11-row
  family/vendor table (our row is `luofu`/`hsan`; `hsan-luofu` contains the
  token), then selects by `board_id`: against an environment `boardid` if one
  is set, otherwise against the hardware board strap read from four pinctrl
  "cfg" registers (`0x14940000 + 4*{0x0a,0x0b,0x12,0x13}`, bit 6). The R116
  strap value is 3 (the board_id=3 overlay is the one the stock loader applied
  to this unit). The **first** matching overlay is applied to the base DTB with
  libfdt `fdt_overlay_apply`; if none matches, the applier returns non-zero,
  `bootfip` prints "boot apply overlay fail" and never jumps. Details and
  evidence: `docs/TRAILER-FORMAT.md` section 6.
- `bootfip` validates the uImage magic, the ARM architecture byte, a non-zero
  `ih_size`, the base DTB header and then the gate/descriptor/overlay checks
  above; it does **not** verify the uImage hcrc/dcrc or the load/entry address.
  A generated trailer must therefore satisfy the structural checks, and the
  build must still derive/assert the load address (section 3.4).
- The fixed artifact (`md5 7e5a83c0...`, sha256 `336b0792...`) is local-only and
  is **not** in this repository; the verified lane keeps copying it. From
  2026-11-18 `tools/fip-slice.py make-trailer` can generate a structurally
  validated trailer from a user-supplied base DTB + overlays (fail-closed,
  mirroring every decoded loader check, and reproducing both recorded vendor
  containers byte-for-byte in its regression test). That generation is **not
  hardware-proven**: one attended boot on a recovered unit is still required
  before the image recipe relies on it (TARGET-DESIGN.md section 5.2). A
  generated trailer is not 40,732 B; that size is only the bench-lane
  convention. **The first generated trailer was assembled into a complete slice
  on 2026-11-18 (fourth session): 8,984 B base DTB + 64 B descriptor + 230 B
  match overlay = 9,278 B trailer, 3,214,542 B slice, sha256 `3311a3e5...`;
  structurally validated only, never booted - see
  [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md).**

### 3.2 The gate magic is checked before kernel entry

The stock loader's overlay applier reads the 32-bit big-endian word at

    slice offset 0x40 + ih_size + base-DTB totalsize     (== the descriptor's magic)

and requires **`0xd7b7ab1e`**. It is position-sensitive: any change to `ih_size`,
the base DTB size, or the container bytes moves the gate and the loader prints a
failure and never jumps. The uImage hcrc/dcrc verifiers are on a loader path that
`bootcmd` never calls, so they are **not** the guard (TARGET-DESIGN.md section 3.1;
`docs/phase42-decode/report.md` section 2). A build recipe must fail closed if the
gate does not verify.

### 3.3 Slot sizes, A/B sysupgrade metadata

- Kernel slots `kernela` (mtd11) / `kernelb` (mtd12): **8,650,752 B** each.
- Rootfs slots `rootfsa` (mtd13) / `rootfsb` (mtd14): **24,313,856 B** each; each
  holds a squashfs image inside a static UBI volume named `squashfs` **plus the
  persistent overlay as an empty dynamic UBI volume `rootfs_data`** (vol_id 1,
  `vol_size=1MiB`, `vol_flags=autoresize`; TARGET-DESIGN.md section 5.3). The kernel
  formats the empty volume on the first read-write mount, so the image build needs no
  `mkfs.ubifs` step; UBI autoresize grows it to the free PEBs of the slot (2026-11-19
  afternoon, host-only - never booted).
- The vendor shared `rootfs_data` partition (mtd15, 22 MB, JFFS2) is **not** the
  overlay in this design and is left untouched; the overlay is per-slot, so an upgrade
  writes the inactive slot's empty overlay and the running pair keeps its own. There is
  no shared overlay to keep in sync across versions.
- Proposed sysupgrade container (schema **not frozen**, TARGET-DESIGN.md section 5.4):

      CONTROL            board=/target=/version=
      kernel             full FIP slice
      root               rootfs UBI image
      fip-manifest.txt   ih_size, base-DTB totalsize, gate offset+magic,
                         container sha256, overlay sizes, slice sha256/length

  `platform_check_image` (not written) must: match the board; reject a slice over the
  slot budget; recompute the gate/container fields from the received bytes; verify the
  manifest against those bytes; validate the root UBI volume name/geometry/length; and
  refuse anything else - including a vendor `recovery.bin`. `platform_do_upgrade`
  (not written) must write only the **inactive** pair via `/proc/mtd` labels, update
  **both** environment copies with the measured `crc32-LE | flags | data` format and the
  boot selector, verify by reading back a hash, and leave the previous pair bootable.
  It must **not** use U-Boot's TFTP `fipupdate_eth`/`rootfsupdate_eth` commands, which
  overwrite both slots. Rollback is by switching back, **not** by relying on a
  "slot failed" status word - that older claim is not supported by the 2026-11-16
  captures (TARGET-DESIGN.md section 3.4).
- Selector facts (corrected 2026-11-18, [`SELECTOR-0x21.md`](../docs/SELECTOR-0x21.md)):
  the env `bootflag` selects the pair and the SYSCTRL cell `0x10100C08` is its record
  (`0x10` A pair / `0x11` B pair recorded, `0x00` power-on cleared, `0x21` the project's
  bench marker). The Linux read/store path is implemented host-side (patch `017`, low-byte
  read-modify-write) and the image re-records the running pair at boot, but the whole protocol
  remains **[U]** until one attended A/B validation.

### 3.4 Load/entry must be derived, not copied

The loader stages the slot at `0x83200000`; the ARM decompressor computes
`(pc & 0xf8000000) + TEXT_OFFSET`. With `TEXT_OFFSET = 0x00608000` the address is
`0x80608000`. `TEXT_OFFSET` is **not** a `.config` symbol: it comes from `textofs-y`
in `arch/arm/Makefile`, so the platform patch must set
`textofs-$(CONFIG_ARCH_LUOFU) := 0x00608000`, and the image build must assert

    uImage ih_load == ih_ep == (loader_stage & 0xf8000000) + TEXT_OFFSET

The lab hit a link-address defect by not doing this (TARGET-DESIGN.md section 3.2;
ledger PHASE 93-100). Patch `003` (section 4) makes the kernel boot code materialize
this non-immediate `TEXT_OFFSET` (`mov_l`) so the linker `textofs` contract and the
`0x80608000` derivation hold in a real build; with `001`-`003` the full kernel compiles
and `System.map` gives `_text = 0xc0608000`. This skeleton's image Makefile names the
derivation and `tools/fip-slice.py assemble --loader-stage/--text-offset` asserts it;
`tools/build-kernel-slice.sh` now performs the derivation and assertion end-to-end on
the host (2026-11-18), but the real OpenWrt build wiring is still TODO.

---

## 4. How these files map into a real OpenWrt tree

They are not a drop-in target. The mapping is:

    openwrt/                                    target-skeleton/
    ├── target/linux/hisilicon/                 ├── target/linux/hisilicon/
    │   ├── Makefile                            │   ├── Makefile
    │   ├── Kconfig                             │   ├── Kconfig
    │   ├── patches-6.18/                       │   ├── patches-6.18/
    │   │   ├── 001-arm-mach-hisilicon-luofu.patch
    │   │   ├── 002-arm-kconfig-textofs.patch
    │   │   └── 003-arm-textofs-nonimmediate.patch
    │   └── luofu/                              │   └── luofu/
    │       ├── target.mk                       │       ├── target.mk
    │       ├── config-<release>                │       ├── config-5.10  (5.10 reference)
    │       │                                   │       └── config-6.18  (re-derived)
    │       ├── image/Makefile                  │       ├── image/Makefile
    │       │                                   │       ├── image/luofu.mk
    │       │                                   │       ├── image/luofu-ubinize.cfg
    │       ├── profiles/                       │       ├── profiles/
    │       └── base-files/...                  │       └── base-files/...
    │                                           │           (lib/upgrade/platform.sh)
    ├── target/linux/hisilicon/dts/luofu-r116.dts         <- dts/luofu-r116.dts
    ├── target/linux/hisilicon/dts/luofu-r116-overlay.dtso
    │                                           <- dts/luofu-r116-overlay.dts
    │                                              RENAMED: the DEVICE_DTS_OVERLAY rule
    │                                              only compiles .dtso sources
    ├── target/linux/hisilicon/Makefile         must set KERNELNAME:=zImage
    ├── scripts/fip-slice.py                    <- tools/fip-slice.py
    └── scripts/luofu-image.py                  <- tools/luofu-image.py

The remaining data path and switch blocks have evidence-graded specifications: the PIE
packet-engine data path in [../docs/PIE-DATAPATH.md](../docs/PIE-DATAPATH.md) (a refusing draft
of the driver is patch `015`) and the internal switch (switchdev, register/table/port model,
D0-D2 plan) in [../docs/LSW-SPEC.md](../docs/LSW-SPEC.md); the overall plan is
[../docs/REMAINING-DRIVERS.md](../docs/REMAINING-DRIVERS.md). The internal switch driver remains
unwritten.

The **draft kernel patch series** (written 2026-11-18; TARGET-DESIGN.md sections 4.1, 7)
is `patches-6.18/`:

- `001` adds `arch/arm/mach-hisilicon/Kconfig` with `ARCH_LUOFU` as a platform under
  the already-existing upstream `ARCH_HISI` (the upstream tree defines `ARCH_HISI` in
  `arch/arm/mach-hisi/Kconfig`; it must not be redefined), the machine Makefile
  (`obj-y += luofu.o`) and the cleaned `luofu.c` machine descriptor. The descriptor
  sets only `dt_compat` and the L2 AUX replay; `map_io`/`init_early`/`init_time`/
  `init_machine` are deliberately left at their DT-platform defaults; SMP is provided by
  the patch-`018` `platsmp.c` enable-method (the machine descriptor keeps no `.smp` hook)
  and restart by the patch-`010` driver.  The 2026-11-21 release baseline boots 2 CPUs;
  see [RELEASE-NOTES.md](RELEASE-NOTES.md). No bench breadcrumbs, no vendor symbol
  stubs, no vendor-facing `dt_compat`.
- `002` wires it into core ARM: `source "arch/arm/mach-hisilicon/Kconfig"` in
  `arch/arm/Kconfig`, `machine-$(CONFIG_ARCH_LUOFU) += hisilicon` and
  `textofs-$(CONFIG_ARCH_LUOFU) := 0x00608000` in `arch/arm/Makefile`. The textofs
  value is required by the load-address derivation (section 3.4); on its own it does
  not compile in stock 6.18 (the value is not an ARM immediate) - see `003`.
- `003` makes that non-immediate text offset assemble in the early boot code: it
  replaces the four `#TEXT_OFFSET` immediates with the kernel's portable `mov_l`
  constant macro (`movw`/`movt` on ARMv7; literal load on pre-ARMv7), keeping the
  linker `textofs` contract and the load address unchanged. With `001`-`003` the full
  kernel compiles; details and evidence in SKELETON-SMOKE.md (third session).
- `004` adds the first real driver, upstream-style: `drivers/clk/hisilicon/crg-luofu.c`
  registers the 16 CRG gate clocks and the reset controller from one node. The node is
  modelled as `"hisilicon,luofu-crg", "syscon", "simple-mfd"`, so the driver (and the
  watchdog child in `005`) use a single syscon regmap over the shared `0x14880000`
  page: no `request_mem_region()`, no second mapping, no overlapping resource. Gate
  geometry is a driver table indexed by `dt-bindings/clock/hisilicon,luofu-crg.h`
  (clock IDs 0..15 preserve the lab ordering contract); resets keep the documented
  2-cell `(CRG page offset, bit)` form, range-checked to the three reset words. The
  YAML is `Documentation/devicetree/bindings/clock/hisilicon,luofu-crg.yaml`.
- `005` adds the watchdog: `drivers/watchdog/luofu-wdt.c`, 6.18 watchdog API,
  hwver-2 register values and offsets as driver data, no restart handler and no IRQ
  (both documented TODOs), YAML
  `Documentation/devicetree/bindings/watchdog/hisilicon,luofu-wdt.yaml`. It has no
  `reg`: it is the child of the CRG syscon node, which is what removes the lab-lane
  `-EBUSY`/`devm_ioremap()` workaround and keeps probe register-free.
- `006` adds the FMC SPI-NAND controller: `drivers/spi/spi-luofu-fmc.c` is a SPI-MEM
  controller for the 0x10a20000 FMC (the command engine for command/address/short-data
  phases, the measured DMA engine for page + OOB transfers), and the mainline SPI-NAND
  stack supplies chip detection, the on-die ECC engine, the ESMT OOB layout, bad-block
  handling and the 17 `fixed-partitions`. The lab driver's custom `mtd_info`, sysctrl
  breadcrumbs, JFFS2/UBI edits and "read ECC off" flag are absent. The vendor DT props
  become standard SPI properties (`spi_cs` -> the child's `reg`, `enable-quad-mode` ->
  `spi-{tx,rx}-bus-width`), the DTS node becomes a SPI bus with a `spi-nand` child, and the
  controller consumes the CRG clock cell (`LUOFU_CLK_SFC`) and the 2-cell reset
  (`<&crg 0x2c 0x0>`). The YAML is
  `Documentation/devicetree/bindings/mtd/hisilicon,luofu-fmc.yaml`. NOTE: the ESMT
  F50L1G41LC chip entry is a v6.19 upstream addition and reaches this 6.18 target through
  OpenWrt's generic backport
  `434-v6.19-mtd-spinand-esmt-add-support-for-F50L1G41LC.patch` - not vanilla 6.18.60.
- `007` adds the MDIO bus controller: `drivers/net/mdio/mdio-luofu.c` (platform
  driver + `devm_mdiobus_alloc_size`/`of_mdiobus_register`, gate clock via
  `devm_clk_get_enabled`, the seven CRG resets as a reset array). The transfer is the
  decoded MMIO handshake (`0x20` done/ack, `0x2c` busy, `0x30` frame, `0x38` data) that a
  previous out-of-tree 5.10 driver exercised on the lab board; this port has only been
  host-compiled. Clock IDs/resets come from the CRG provider. YAML
  `Documentation/devicetree/bindings/net/hisilicon,luofu-mdio.yaml`.
- `008` adds the Genius PHY driver: `drivers/net/phy/luofu-phy.c`, a PHYLIB driver matched
  by PHY ID (`0x20669a00`/mask `0xffffff00`) with the generic clause 22 ops, so the PHY
  children stay standard `ethernet-phy-ieee802.3-c22` nodes and no YAML is added (PHY
  drivers are ID-matched upstream). The vendor per-PHY firmware patch is a documented TODO.
- `009` adds the GEMAC **partial** port: `drivers/net/ethernet/hisilicon/luofu-gmac.c`
  claims the binding and validates the resources (one clock, two reset lines, phy-mode,
  phy-handle) and then refuses to probe, because the TX/RX ring DMA programming model has
  never been decoded and a guessed model could hang the bus. The driver registers no
  netdev, and the DTS GEMAC nodes are `disabled`; YAML
  `Documentation/devicetree/bindings/net/hisilicon,luofu-gmac.yaml`. The data path is the
  remaining blocker before Ethernet can be claimed.
- `010` adds the provisional machine-restart driver: `drivers/power/reset/luofu-reboot.c`
  plus YAMLs for the reboot node and a `hisilicon,luofu-sysctrl` syscon node. It saves the
  boot selector with a read-back/write-same (only the measured A/B encodings), writes the
  vendor softrst pair to the CRG reboot word (PROVISIONAL - the exact order/width was never
  measured) and falls back to a bounded watchdog arm rather than parking the box. Probe
  performs no register access; nothing has run on hardware.
- `011` adds the peripheral pinctrl driver: `drivers/pinctrl/hisilicon/pinctrl-luofu.c`
  (6.18 pinctrl framework, 37 pins / 24 groups / 24 functions re-verified from the vendor
  module, pinconf bits decoded from the module's config ops) + YAML; probe writes no mux or
  cfg register, and consumer pin states remain open. YAML
  `Documentation/devicetree/bindings/pinctrl/hisilicon,luofu-pinctrl.yaml`.
- `012` adds the thermal sensor: `drivers/thermal/luofu_tvsensor.c` (read-only, vendor v4
  conversion on `+0x24`, 6.18 of-thermal API) + YAML, with the DTS `cls0-thermal` zone using
  the vendor trips (115 C passive / 125 C critical, 3 C hysteresis, 1 s polling) and no
  cooling map. **W23 (patches 066/067) supersedes the read path**: it turns out the vendor
  DT enables the sensor and the real chip is the hwver-3/v1 variant - raw = `base+0x04[9:0]`,
  mC = ((165*raw-20625)/797)*1000-40000, with the vendor gated enable/trim sequence, a 0x408
  register window and a module gate (default off). Bench-proven 2026-11-22: gate off ->
  ENODATA; enable -> 59 C idle / 63 C under 2-CPU load, registers match, no IRQ. YAML
  `Documentation/devicetree/bindings/thermal/hisilicon,luofu-tvsensor.yaml`.
- `013` adds the DWC PCIe host controller draft: `drivers/pci/controller/dwc/pcie-luofu.c`
  (+ YAML) programs the two root complexes from the DT `ranges`/iATU data, with clocks,
  resets, RC mode and link handling; the hard rules are encoded (never read the misc
  window, aligned dwords only). The Wi-Fi PCIe endpoint is [X], so the endpoint nodes are
  documented but not enabled. YAML
  `Documentation/devicetree/bindings/pci/hisilicon,luofu-pcie.yaml`.
- `014` fixes the CRG reset polarity discovered by the PCIe lane: the vendor reset class is
  active-low (assert clears the bit, deassert sets it; measured `0x14880034 = 0x000ff309`
  with both RCs up), so patch `004`'s original assert=set/deassert=clear was inverted.
  Patch `014` swaps the two operations and inverts `reset_control_status`; all reset
  consumers (FMC, MDIO/GEMAC, PCIe) now release their lines through the standard API
  correctly. Host-compiled only.
- `015` adds the PIE packet-engine **draft**: `drivers/net/ethernet/hisilicon/luofu-pie.c`
  (+ YAML) validates the 64 KiB window, the CRG clock/reset, the four named IRQs and
  `dma-coherent`, allocates the coherent RX/TX ring bookkeeping (4 x 1024 x 32 B RX, 4 x 4096 x
  32 B TX), and then **refuses to probe** (`-EOPNOTSUPP`) because the register/channel inventory
  has not been captured on hardware: no register access, clock enable, reset toggle, IRQ request
  or NAPI registration happens. The recovered v250 offsets/descriptor accessors/IRQ schedule are
  compiled scaffolding with the unrecovered fields left zero and marked TODO. The DTS node is
  disabled; the data path remains unverified. YAML
  `Documentation/devicetree/bindings/net/hisilicon,luofu-pie.yaml`.
- `016` adds the internal LSW switch **D1a** probe skeleton: `drivers/net/ethernet/
  hisilicon/luofu-switch.c` (+ YAML) validates the 15 switch MMIO windows, the two
  CRG gate clocks, the four CRG reset lines and the switch port model
  (`ethernet-ports` children naming the GEMAC node that owns each port's netdev),
  then refuses to probe (`-EOPNOTSUPP`) because the register/queue/port-id model has
  never been measured on hardware. The switch is modelled as switchdev over the
  per-port GEMAC netdevs, not as DSA (no CPU-port tag exists in the recovered model;
  LSW-SPEC.md 9.3). No register is read or written, no clock/reset is driven, no
  netdev or switchdev notifier is registered; the node stays `disabled`. The vendor
  `queue`/`flow` DDR regions and the WoE block are deliberately not modelled. The
  forwarding milestone (D1b-D1d) still needs the attended register inventory and the
  reviewed write set. YAML
  `Documentation/devicetree/bindings/net/hisilicon,luofu-switch.yaml`.
- `021` turns the internal-switch D1a skeleton into a **read-only D1b baseline probe**:
  the binding gains the two engine DDR windows (`queue` 0x80000000/4 MiB, `flow`
  0x80400000/1 MiB - measured live post-loader-fixup values, validated and never mapped),
  the `hisilicon,crg` phandle and the `hisilicon,port-bitmap` cells (`<0xf01 0x1ff0>`);
  `luofu-switch-regs.h` records the measured register map and evidence grades (every
  offset [V] measured, field meanings [I]/[U]); the driver gates its first register read on
  the measured powered state (both CRG gate bits set, all four reset lines released), then
  validates 30 measured baseline words and re-derives both qid maps, comparing all 384
  measured table words without writing anything. It still never writes a register, never
  enables a clock, never drives a reset, registers no netdev/switchdev notifier and always
  fails closed; the D1b W2 write set is documented but unimplemented (LSW-SPEC.md 7.7).
  YAML `Documentation/devicetree/bindings/net/hisilicon,luofu-switch.yaml`, new header
  `drivers/net/ethernet/hisilicon/luofu-switch-regs.h`.
- `022` adds the first **connectivity write step** to the switch driver, behind two explicit
  attended gates: `luofu_switch.arm=1` does the W3 power/snapshot step (enable the two CRG gate
  clocks, release the four resets, re-check the powered state read-only, snapshot the measured
  words and qid tables - **no LSW register write**) and `luofu_switch.arm=1 luofu_switch.qidmap=1`
  does W4/W5 (pre-write conformance gate: unpopulated qid-map rows must read zero; program the
  W2 table-A/table-B rows for ports 4-12 and 40-43; read every word back and restore the found
  values on mismatch). The default boot is unchanged read-only. New `luofu-switch.h` publishes
  `luofu_switch_probed()`/`luofu_switch_ready()`; the port children gain the measured hardware
  port number (`hisilicon,port` 9-12) validated against the populated qid rows; the binding and
  Kconfig help are updated (no new symbol). Never executed on hardware.
- `023` makes the GEMAC netdev usable: registration requires the PIE backend armed **and**
  `luofu_switch_ready()`; `LUOFU_GMAC` now `depends on LUOFU_SWITCH`; phylink is set to
  `PHYLINK_NETDEV` with `config.dev = &ndev->dev` so the resolve work drives the carrier; the
  netdev address comes from `of_get_mac_address()` with a logged random locally-administered
  fallback; a link-up log line is added. The only MAC register writes remain the measured
  1 Gbps link-up/down words. Never executed on hardware; RX delivery and PIE TX egress
  selection remain open.
- No separate arm-dts Makefile patch: the board DTS is delivered through the target's
  `dts/` + `DEVICE_DTS_DIR := ../dts` mechanism, so a second `arch/arm/boot/dts`
  copy would be a hand-maintained duplicate (TARGET-DESIGN.md section 6.1).

Still missing from the submission:

- the rest of the driver + dt-binding series (switch data path, GEMAC data path -
  TARGET-DESIGN.md section 7); pinctrl (`011`), thermal (`012`), the PCIe host (`013`,
  endpoint [X]) and the PIE packet engine (`015`, draft) are now drafted too. The
  CRG/WDT (`004`/`005`), FMC SPI-NAND (`006`), network trio (`007`-`009`), restart (`010`),
  pinctrl (`011`), thermal (`012`), PCIe host (`013`), CRG reset-polarity fix (`014`),
  PIE (`015`) and internal-switch D1a skeleton (`016`) drafts exist with their YAMLs (the
  PHY driver needs none), but they are host-compile-validated only: no bench run, no boot,
  no upstream review. The GEMAC driver is a **resource/binding half only** - the TX/RX
  ring DMA data path is not implemented, so there is no Ethernet data path yet (MDIO +
  PHY are complete ports); the switch driver (`016`) is a **probe skeleton only** - it
  validates resources and refuses to program the switch, so there is no forwarding either;
- a bench-verified reset path: patch `010` compiles and binds, but which of its
  write sequences actually resets the SoC is unmeasured; the CRG command
  pair is PROVISIONAL and the selector protocol is still [U] on hardware
  (TARGET-DESIGN.md section 3.4);
- the A/B install path: `platform.sh` implements the real structural
  `platform_check_image` and a host-side A/B `platform_do_upgrade` (inactive pair
  only, selector written last, mocked tests), and the image records the running pair at boot
  (recorder above), but the selector protocol and the install path are still [U] on hardware
  (TARGET-DESIGN.md 3.4, 5.4, 5.5); the cell's upper 24 bits and the env re-stamp are
  unmeasured;
- the sysupgrade container schema is implemented in the recipe and every field is
  cross-checked at build time, but it is **not frozen** and no container has been
  written to a device;
- a trailer generator (TARGET-DESIGN.md section 5.2) - **written and structurally validated** (`tools/fip-slice.py make-trailer`, byte-exact against both vendor containers); a novel generated trailer still needs one attended boot.

The DTS delivery is an open question: OpenWrt targets commonly keep board DTS files
under `target/linux/<board>/dts/`, while a new SoC DTS may be cleaner as a kernel patch
under `arch/arm/boot/dts/`. Pick one, never both hand-maintained (TARGET-DESIGN.md
section 6.1).

---

## 5. What has actually been checked (and what has not)

Checked on the author's host on 2026-11-18, nothing more:

- `tools/fip-slice.py`: `python3 -m py_compile` passes. `check`/`assemble`/`manifest`
  were exercised against a synthetic uImage + the local-only 40,732-byte bench trailer
  and against corrupted variants (tampered gate magic, truncated input, bad uImage
  magic, wrong load address, overwrite without `--force`): expected pass/fail outcomes.
  **`make-trailer` is implemented and was validated offline**: from local-only vendor
  inputs it reproduces the 2.4.15 container (40,828 B) and the 2.5.24 container
  byte-for-byte, and the generator refuses mismatched vendor/board/family, oversized
  overlays, non-FDT inputs and failed libfdt overlay application. No vendor bytes were
  copied into the repository; one attended boot of a novel trailer remains required.
- **OpenWrt main smoke test (2026-11-18)**: copied into `openwrt main` (commit
  `27663a0`), `make defconfig` PASS (generated
  `CONFIG_TARGET_hisilicon_luofu_DEVICE_cudy_wr3000-v2=y`) and
  `make target/linux/prepare` RC=0 (kernel 6.18.60). No image/boot at that stage; the
  full kernel compile came later the same day (third bullet below). Details:
  [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md).
- **Kernel patch series + config re-derivation (2026-11-18, host-only)**: both draft
  patches apply cleanly to `linux-6.18.60` in the same `openwrt main` clone
  (`patch -p1 --dry-run` PASS, `make target/linux/prepare` RC=0, no `.rej`); the
  patched tree has `arch/arm/mach-hisilicon/` and the `textofs`/machine lines. The
  canonical top-level `make kernel_oldconfig` was run to completion: it built the
  tree's own OpenWrt GCC 14.4.0 toolchain from source (~13.5 minutes) and emitted a new
  `luofu/config-6.18` delta - `ARCH_HISI=y`, `ARCH_LUOFU=y`, ARMv7/LE/VFP, 281
  symbols - and a second run was byte-identical. The machine object
  `arch/arm/mach-hisilicon/luofu.o` **compiles** with that toolchain and its
  `DT_MACHINE_START` entry is in the object. At that point `make target/linux/compile`
  stopped on ONE blocker: stock `arch/arm/kernel/head.S` cannot encode
  `#TEXT_OFFSET = 0x00608000` as an ARM immediate. An earlier pass with the bench GCC
  11.3 also hit 94 `retain`-attribute errors under `CONFIG_WERROR`; that was the
  unsupported compiler and is gone with the tree's GCC 14.4. A local, **non-delivered**
  workaround (kernel-`.config` `CONFIG_WERROR` off + `TEXT_OFFSET=0x00008000`) built a
  3,205,816-byte zImage; that proved the rest of the patch/config builds but was **not**
  a bootable image and **not** evidence that the target works. Exact commands, errors
  and logs: [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md).
- **`TEXT_OFFSET` fix + full kernel compile (2026-11-18, third host-only session)**:
  patch `003` (section 4) makes the non-encodable `0x00608000` assemble via `mov_l`.
  In the same clone, with the kernel build tree removed so it is a clean build,
  `make target/linux/prepare` RC=0 and `make target/linux/compile V=s -j16` **RC=0**
  with the tree's own OpenWrt GCC 14.4.0 toolchain (`CONFIG_WERROR=y`; no make
  override): `arch/arm/boot/zImage`, 3,205,200 B, sha256
  `45ad00d502ed7b2386f83db794e9015267f4f9d66de8d0deaab8aca24cf18d10`. `System.map`
  gives `_text = 0xc0608000` / `swapper_pg_dir = 0xc0604000`, and the linked early
  boot code contains the `movw/movt` `0x00608000` materialization at all four sites;
  the load/entry derivation is `(0x83200000 & 0xf8000000) + 0x00608000 = 0x80608000`,
  i.e. the image recipe's `mkimage -a 0x80608000 -e 0x80608000` is unchanged. **This
  is a compile product, not a bootable image**: it had no FIP trailer, no rootfs and
  was never booted (the fourth-session bullet below adds the structurally validated
  slice). Evidence is local-only under
  `build/linux-kbuild/waves/upstream-6.18-textoffset-20261118/`; exact disassembly,
  hashes and derivation: [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md).
- **First own-artifact FIP kernel slice (2026-11-18, fourth host-only session)**:
  `tools/build-kernel-slice.sh` compiled the draft DTS (no source change needed; one
  expected `unique_unit_address` warning), compiled the new loader-match overlay,
  wrapped the 3,205,200 B zImage in a legacy uImage (`Linux-6.18.60`, load/entry
  `0x80608000`), generated a 9,278 B trailer with `fip-slice.py make-trailer`
  (`--overlay-apply require`), assembled a **3,214,542 B** slice (5,436,210 B under the
  slot budget) and validated it with `check` + `manifest` plus independent gate/
  descriptor and system-dtc re-reads. Two clean runs are byte-identical
  (`SOURCE_DATE_EPOCH=0`). Slice sha256 `3311a3e5...`; gate `0xd7b7ab1e` at
  `0x310ba8`. **Never booted; not flashable through the current bench fire lane
  (fixed 40,732-byte trailer preflight).** Details:
  [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (fourth session).
- **First real driver series - CRG clock/reset + watchdog (2026-11-18, fifth host-only
  session)**: patches `004` and `005` add the two drivers, their YAML bindings, the
  `dt-bindings/clock/hisilicon,luofu-crg.h` clock-ID ABI and the DTS nodes. Results:
  both patches apply to pristine `linux-6.18.60` (`patch -p1 --dry-run` RC=0) and in
  the clone (`make target/linux/prepare` RC=0); the full kernel compiles
  (`make target/linux/compile V=s -j16` **RC=0**, 1190 s, tree's own OpenWrt GCC 14.4.0,
  `CONFIG_WERROR=y`, **0 warnings from the new files**), with `CONFIG_LUOFU_CRG=y` +
  `CONFIG_LUOFU_WDT=y` built-in and both probes in `System.map`; `zImage` 3,222,416 B
  sha256 `50cd07a1...`. The board DTS compiles with the patched kernel's own dtc
  (1.7.2) to an 8,944 B DTB (sha256 `86396521...`) with **zero warnings** - the former
  `unique_unit_address` collision is gone. `dt_binding_check` passes for both YAMLs
  (dtschema 2026.9; `yamllint` unavailable, that one lint step skipped) and the DTS CRG
  subtree validates RC=0 against the real board DTB. An independent cross-check confirms
  all 16 clock IDs match the driver table and the dt-bindings header and all 15 existing
  consumers use the expected IDs. The hand-added config delta is symbol-identical to a
  canonical `make kernel_oldconfig` re-derivation. `checkpatch.pl`: 0 errors / 0
  warnings on both drivers and the header; neither driver claims MMIO
  (`request_mem_region`/`ioremap` absent, one shared syscon regmap) and neither probe
  touches a register. **Nothing was booted or bench-tested; the binding maintainer entry
  and the upstream review are open.** Exact commands/results:
  [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (fifth session).
- **Network trio - MDIO bus, Genius PHY, partial GEMAC (2026-11-18, sixth host-only
  session)**: patches `007` (MDIO bus controller on the 6.18 MDIO API), `008`
  (Genius PHY driver, ID-matched, no binding) and `009` (GEMAC binding + resource
  driver, **partial: no TX/RX ring DMA data path**) plus the DTS/config edits. Results:
  all three apply to pristine `linux-6.18.60` (`patch -p1 --dry-run` RC=0) and in
  the clone (`make target/linux/prepare` RC=0); the full kernel compiles
  (`make target/linux/compile V=s -j16` **RC=0**, 1284.97 s, tree's own
  OpenWrt GCC 14.4.0, `CONFIG_WERROR=y`, **0 warnings**), with
  `CONFIG_LUOFU_MDIO=y` + `CONFIG_LUOFU_PHY=y` + `CONFIG_LUOFU_GMAC=y`
  built-in and all three probes in `System.map`; `zImage` 3,223,728 B sha256
  `2749c294fe95b6fe3ece2ecc26357dbb44d0aa5e5fc765699e8865f0a6e5b6f5` (the `TEXT_OFFSET` contract is unchanged:
  `_text = 0xc0608000`). The board DTS compiles with the patched kernel's own dtc
  to a 9,459 B DTB (sha256 `f6781920eedc8421ffbe5d72aa6adecc9f64509ee2316f62263aabd5f4f9c887`) with **zero warnings**.
  `dt_binding_check` passes for both new YAMLs (dtschema 2026.9; `yamllint`
  unavailable, that lint step skipped); `checkpatch.pl` reports 0 errors / 0 warnings
  / 0 checks on all three drivers; there are no lab/bench breadcrumbs or vendor-only
  properties. **The GEMAC driver registers no netdev and refuses to probe** (the ring/DMA
  model is not decoded) and its DTS nodes are `disabled`; MDIO and PHY are complete
  ports. Nothing was booted or bench-tested. Exact commands/results:
  [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (sixth session).
- **FMC SPI-NAND controller (2026-11-18, sixth host-only session)**: patch `006` adds the
  FMC as a SPI-MEM controller with the mainline SPI-NAND stack behind it, its YAML binding
  and the DTS conversion (SPI bus + `spi-nand` child with the 17 fixed partitions).
  Results: the patch applies to pristine `linux-6.18.60` (`patch -p1 --dry-run` RC=0) and
  in an isolated clone copy (`make target/linux/prepare` RC=0); the full kernel compiles
  (`make target/linux/compile V=s -j16` **RC=0**, 109 s wall clock, tree's own OpenWrt GCC
  14.4.0, `CONFIG_WERROR=y`, **0 warnings from the new files**), with `CONFIG_LUOFU_FMC=y`
  built-in and `luofu_fmc_probe` / `luofu_fmc_exec_op` in `System.map`; `zImage`
  3,248,984 B sha256 `51f340ad...`. The board DTS compiles with the patched kernel's own
  dtc (1.7.2) to a 9,163 B DTB (sha256 `3541b267...`) with **zero warnings**, and its FMC
  subtree validates against the binding schema (`dt-validate` RC=0). `dt_binding_check`
  passes for the YAML (dtschema 2026.9; `yamllint` unavailable, that lint step skipped).
  The hand-added config delta is symbol-identical to a canonical `make kernel_oldconfig`
  re-derivation (285/285, idempotent, merged config identical). `checkpatch.pl`: 0 errors /
  0 warnings on the driver and the YAML. **Nothing was booted or bench-tested; the ECC,
  DMA-OOB and quad-enable semantics and the v6.19 ESMT chip-entry dependency are open.**
  Exact commands/results: [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (sixth
  session, FMC/NAND port).
- **Internal LSW switch D1a probe skeleton (2026-11-18, twelfth host-only session)**:
  patch `016` adds `drivers/net/ethernet/hisilicon/luofu-switch.c`, its YAML binding,
  `CONFIG_LUOFU_SWITCH` and the board DTS switch node (disabled). Results: the patch
  applies to pristine `linux-6.18.60` (`patch -p1 --dry-run` RC=0) and in the isolated
  clone (`make target/linux/prepare` RC=0); the full kernel compiles
  (`make target/linux/compile V=s -j16` **RC=0**, tree's own OpenWrt GCC 14.4.0,
  `CONFIG_WERROR=y`, **0 warnings from the new files**), with `CONFIG_LUOFU_SWITCH=y`
  built-in and `luofu_lsw_probe` in `System.map`; zImage 3263624 B sha256
  `201ba86863d8ee6c14d865702ee2339cd3e373c30fbb4b94983afcc2d72df83f`; the board DTS compiles with the patched kernel's own dtc to a
  10538 B DTB (sha256 `ff34bc7f7e744b61bbc0ca7bd0934317e46d837c87d024592fc08335ed5ce4a0`) with **zero warnings**; `dt_binding_check`
  passes for the new YAML; `checkpatch.pl` reports 0 errors / 0 warnings / 0 checks;
  the probe path has no MMIO access at all and refuses with `-EOPNOTSUPP`.
  **Nothing was booted or bench-tested; the switch register/queue/port-id model remains
  unmeasured.** Exact commands/results:
  [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (twelfth session).
- **Internal LSW read-only D1b baseline probe (2026-11-18, LSW-init host-only session)**:
  patch `021` extends patch `016` with the measured W1 baseline (17-window model incl. the
  two DDR windows, the CRG syscon powered-state gate, 30 measured register words and a
  word-for-word read-only qid-map model check) and the binding/DTS/header changes.
  Results: the full series **001-021** applies to pristine `linux-6.18.60` in order
  (21 patches, 82 files patched, **0 failed hunks, 0 `.rej`/`.orig`, RC=0**; `021`
  applies after `020` with a 6-line offset in the hisilicon ethernet Kconfig);
  `make target/linux/prepare` RC=0 (1,209 patching lines) and
  `make target/linux/compile V=s -j10` **RC=0 with 0 errors and 0 warnings under
  `CONFIG_WERROR=y`** (121 s; zImage 3,279,096 B sha256 `96b927d3...`);
  `_text = 0xc0608000` and the `0x00608000` materialization at both compressed-head
  sites confirm `TEXT_OFFSET` unchanged; `CONFIG_LUOFU_SWITCH=y`, `CONFIG_PHYLINK=y`
  and `luofu_switch_probe` in `System.map`, config delta symbol-identical to the
  committed one and idempotent under two `make kernel_oldconfig` runs (`76aaafc8...`); `dt_binding_check` RC=0; board DTS zero warnings (11,516 B DTB, sha256
  `43c1e94bef3e3e35a639523aab57b7d2618f0f02ef26c60747be89e674c24638`); `dt-validate` reports no diagnostic for the switch node;
  `checkpatch` **0/0/0** on the modified Kconfig, driver, register header and YAML.
  **Nothing was booted or bench-tested; no register is written by the driver; the
  switch data path, the write set and the port-id mapping remain open.** Exact
  commands/results: [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (LSW-init
  session).
- **Connectivity path: LSW W2 qid-map write gate + GEMAC netdev readiness (2026-11-19,
  connectivity host-only session)**: patches `022`/`023` (see the table above) plus the
  shared.patch DTS/config updates. Results: the full series **001-023** applies to pristine
  `linux-6.18.60` in order (**23 patches, 90 files patched, 0 failed hunks, 0 `.rej`/`.orig`,
  RC=0**; patch `021`'s Kconfig hunk applies at a 6-line offset, which is why the OpenWrt
  pipeline leaves one GNU-patch `Kconfig.orig` backup - not a failure); `make
  target/linux/prepare` RC=0 (1,223 patching lines); `make target/linux/compile V=s -j16`
  **RC=0 with 0 errors and 0 warnings under `CONFIG_WERROR=y`** (1,254 s; zImage 3,281,376 B
  sha256 `5903db04928e58214a816a5809f186d579857c8e1c5c0e695cc9035bd68e91ca`); `_text =
  0xc0608000`, `swapper_pg_dir = 0xc0604000` and `DTEXT_OFFSET=0x00608000` at both head
  sites confirm `TEXT_OFFSET` unchanged; `luofu_switch_probed`/`luofu_switch_ready` exported
  and both probe symbols in `System.map`; config symbol set identical to the committed one and
  two consecutive `make kernel_oldconfig` runs byte-identical (`d1af1b2a...`); two changed
  YAMLs `dt_binding_check` RC=0; board DTS zero warnings (11,571 B DTB, sha256
  `7fd33522c89ee06369538fa40f8790d200c68d92fdf2e85995c3ec1fe37a9e05`) and `dt-validate` reports
  no diagnostic for the switch/PIE/GEMAC nodes; `checkpatch` **0/0/0** on the Kconfig, the
  switch driver/header/regs header, the GEMAC driver and both YAMLs. **Nothing was booted or
  bench-tested with these patches**: no LSW register has been written by our kernel, no PIE
  ring armed, no netdev registered; RX delivery and the PIE TX egress selection remain open.
  Exact commands/results: [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md) (connectivity
  session).
- **bdinfo MAC nvmem + kernel netdev address + guarded LAN/WAN map (2026-11-19, host-only
  session)**: board DTS (bdinfo partition `read-only` + `fixed-layout`/`mac-base` cell at
  `+0xde00`, GEMAC `nvmem-cells` offsets 0/0/0/1), patch `026` and the two base-files
  artifacts; see the table rows above. Results: the final series (**001-026**; the 024/025
  numbers landed from the two in-flight lanes during this session) applies to pristine
  `linux-6.18.60` in numeric order (**26 patches, 100 files patched, 0 failed hunks,
  0 `.rej`/`.orig`**; 026's hunks were refreshed against the post-024 context and re-validated
  as a clean apply); the full kernel was prepared from the pristine tarball in the isolated
  clone (**prepare RC=0**, 1,233 patching lines) and this lane's code compiles
  **RC=0 with 0 errors and 0 warnings under `CONFIG_WERROR=y`** in the 001-023+026 build;
  the final 001-026 compile is **blocked by patch 024** (`luofu-pie.c`: `GRO_DROP`
  undeclared - outside this lane; `luofu-gmac.o` and `luofu-switch.o` compile in that same
  tree); `dt_binding_check` RC=0 for the changed GEMAC binding;
  board DTS compiles with zero warnings (11,996 B DTB, sha256 `e9c1649f...`) and
  `dt-validate` stays at the same 5 pre-existing diagnostics (none for the bdinfo/nvmem/GEMAC
  nodes); `checkpatch` 0/0 on the driver and the YAML; `tools/test-mac-nvmem.sh` 96/96 and
  the pre-existing `tools/test-mac-provisioning.sh` still 103/103. **Nothing was booted**:
  the MTD nvmem read path, the deferral ordering and the interface map on a real attended
  boot remain [U]. Exact commands/results: [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md)
  (bdinfo-MAC-nvmem session).
- `dts/luofu-r116.dts`: parses after `cpp` + `dtc` to a DTB on the host with the patched
  kernel's own dtc (1.7.2) and **zero warnings** (the former deliberate
  `unique_unit_address` collision between the CRG and watchdog nodes is resolved by the
  syscon-parent design - see the driver-session bullet above). This is a kernel-dtc
  compile of the target DTS plus a subtree schema validation; a full-draft-DTS
  `dtbs_check` is still NOT clean because every other node still has a TODO binding.
- `base-files/etc/board.d/02_network` and `lib/upgrade/platform.sh`: `sh -n` passes.
- **Image recipe build (2026-11-18, image-recipe host-only session)**: the real
  target image chain in `image/luofu.mk` (plus `image/luofu-ubinize.cfg`,
  `base-files/lib/upgrade/platform.sh` and `tools/luofu-image.py`) was installed
  in an isolated `openwrt main` clone (`27663a0`, `linux-6.18.60`, patches
  `001`-`015`) and the whole tree was built: `make defconfig` RC=0 and
  `make world -j16` RC=0. The build produced
  `bin/targets/hisilicon/luofu/openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin`
  (6,175,022 B, sha256 `ea143b03d9d248b3e2b21723ef639e42817e66da847285496ebbc46e12756881`)
  from a 3,283,008-byte FIP kernel slice (`23c3286b...`) and a 2,883,584-byte
  rootfs UBI (`d3c5611c...`, static volume `squashfs`, 22 PEBs = 2 layout + 20
  data). The slice carries a uImage (`Linux-6.18.60`, ih_size 3,272,457,
  load/entry `0x80608000`) with the DTB appended, a trailer generated from OUR
  board DTB + loader-match overlay (10,487 B) and the gate magic `0xd7b7ab1e`
  at `0x32171a`; `image/luofu.mk` recomputes and asserts the load/entry address
  from the loader staging base and `TEXT_OFFSET`, and reads `_text` back from
  the built `vmlinux` with the target `nm`. The container carries
  `CONTROL`, `kernel`, `root`, `fip-manifest.txt` and `INSTALL-STATUS.txt`
  (NOT FLASHABLE); `tools/luofu-image.py check-container` re-validated every
  field from the final bytes, `platform_check_image` (sourced from
  `base-files/lib/upgrade/platform.sh`) accepted the real artifact and refused
  corrupted/foreign variants, and two consecutive `make world` runs produced a
  byte-identical image (REPRODUCIBLE). **Nothing was booted, and
  `platform_do_upgrade` still refuses to write.** Details, commands and exact
  sizes/hashes: [../docs/SKELETON-SMOKE.md](../docs/SKELETON-SMOKE.md)
  (image-recipe session).
- **Persistent overlay + board_detect fix + full-series rebuild (2026-11-19 afternoon,
  host-only, not flashed)**: the image chain was rebuilt from the FULL series `001`-`023` in
  the isolated clone (patches `018` SMP / `019` clock tree / `020` PIE datapath / `021` LSW
  read-only probe / `022` LSW gated qid-map write path / `023` GEMAC netdev readiness) with
  the 2026-11-19 boot fixes intact (`CONFIG_CMDLINE_FORCE`, `CONFIG_XZ_DEC_ARM`, 4 KiB
  padding). `image/luofu-ubinize.cfg` now emits the standard OpenWrt two-volume rootfs UBI
  (static `squashfs` + **empty dynamic `rootfs_data`** with `vol_flags=autoresize`),
  `tools/luofu-image.py` re-parses and validates both volumes plus the reserve-vs-slot
  budget, and a build-time guard rejects any installed board.d that sources a missing helper
  (`board_detect`'s `/lib/functions/board.sh` failure class; the image ships the corrected
  board.d + `luofu-mac.sh`). The DTS supplied by the net lane enables the LSW/PIE/GEMAC nodes
  (12 enabled nodes; PIE is still behind its `luofu_pie.arm=1` gate and the LSW probe is
  fail-closed). Result: `openwrt-hisilicon-luofu-cudy_wr3000-v2-squashfs-sysupgrade.bin`
  (6,205,742 B, sha256 `15dae772984669545f175806cff70216039684e494f6196e0a94b71530026b99`);
  kernel slice 3,305,732 B (`Linux-6.18.60`, ih_size 3,293,803, load/ep `0x80608000`, gate
  `0xd7b7ab1e` at `0x326fde`; base DTB 11,571 B); rootfs UBI 2,883,584 B,
  volume 0 `squashfs` static 20 PEBs, volume 1 `rootfs_data` dynamic/empty/autoresize
  reserved 9 PEBs (31 reserved of the 185-PEB slot); container marker
  `BOOT-VERIFIED RECIPE / NOT FLASHABLE-UNTIL-INSTALLED`. Checks: `check-container` PASS;
  negative tests refuse the old/single-volume/pre-filled variants; installed board.d, MAC
  helper, pair recorder and platform.sh `sh -n` clean; `test-platform-abinstall.sh
  --container` 100/100; `first-install.test.sh --real-container` 144/144;
  `test-mac-provisioning.sh` 103/103; `config-6.18` unchanged (`2982d663...`); 23/23
  series patches applied with 0 rejects. **The image booted on 2026-11-19 was built from
  patches `001`-`017` only (UP, 1 CPU): this rebuild was the first image carrying the full
  series, the SMP release and the enabled LSW/PIE/GEMAC nodes, and it had not been flashed or
  booted at that time.  Historical note: the follow-up bench work (2026-11-20/21) booted the
  full stack and verified 2 CPUs + working LAN on 2026-11-21 - see
  [RELEASE-NOTES.md](RELEASE-NOTES.md).** Evidence (local-only):
  `build/linux-kbuild/waves/2026-11-19-overlay-image/`.
- **A/B install path (2026-11-18, A/B install host-only session)**: patch `017`
  adds the `luofu-selector` sysfs interface and `017`+shared edits add its board
  DTS node and `CONFIG_LUOFU_SELECTOR=y`; `platform.sh` now implements
  `platform_do_upgrade` (selector + booted-rootfs pair cross-check, inactive pair
  by label, kernel `mtd write` then `ubiformat`, read-backs, selector last) and
  `tools/test-platform-abinstall.sh` runs it against mocked MTD/sysfs/tools.
    Validation in the isolated clone: patch `017` applies to pristine
  `linux-6.18.60` and after `001`-`016`; `make target/linux/prepare` RC=0
  (1,198 patching lines, 0 rej/orig) and `make target/linux/compile V=s
  -j16` RC=0 with **0 warnings** (`CONFIG_WERROR=y`); zImage 3,262,472 B
  sha256 `a4e4f6c0...`; `_text = 0xc0608000` and `DTEXT_OFFSET=0x00608000`
  (TEXT_OFFSET unchanged); `dt_binding_check` RC=0; board DTS zero warnings
  (10,664 B DTB sha256 `5726f7cd...`); config re-derivation idempotent
  (`4106877f...`, 309 symbols identical); `checkpatch` 0/0/0; `sh -n` clean;
  mocked harness 58/58 including the real 6,185,262 B container
  (`0303d76a...`).
  **Nothing has booted, nothing was flashed**: the env-block re-stamp and one
  attended A/B validation remain [U].
- **Selector correction + boot pair recorder (2026-11-18, selector-fix session)**: the
  selector contract above is superseded by [`../docs/SELECTOR-0x21.md`](../docs/SELECTOR-0x21.md)
  (env `bootflag` selects, cell records, `0x21` is the project's bench value and never
  persists). Patch `017` is corrected (comments/ABI, loader-style low-byte store with
  read-back), the image gains `base-files/etc/init.d/luofu_record_pair` so a successful boot
  re-records the running pair, and `platform.sh`/the mocked harness document the dependency.
  Re-validated host-side in isolated clones: series applies to pristine `linux-6.18.60` and
  via `git am`; `make target/linux/prepare` RC=0; full compile RC=0 with 0 warnings;
  `dt_binding_check` RC=0; board DTS zero warnings; config re-derivation idempotent;
  `checkpatch` 0 errors; harness 94/94 (100/100 with the real container); the rebuilt image
  contains the enabled recorder. Still nothing booted or flashed.

**Not done, and not claimed:** the built sysupgrade container has never been
booted or written to a device (one attended boot of a generated FIP trailer is still
required), the A/B install path has never run on hardware (implemented host-side and
mocked-tested only; one attended A/B validation is owed), the first-install path is
designed host-side with fail-closed tooling and mocked tests but has never run, no device
interaction, no UART, no bench tool run, and no network data
path (the GEMAC driver is a resource/binding half only and its DTS nodes are
disabled). The image is a host build product with a real OpenWrt rootfs,
not a release. The four driver bindings (CRG, watchdog, MDIO, GEMAC) pass
`dt_binding_check` (the PHY driver needs none) but have had no upstream review, and
a full-draft-DTS `dtbs_check` is still not clean (every other node has a TODO binding). The
zImage produced by the compile stage and the uImage + FIP slice assembled by
`tools/build-kernel-slice.sh` are host build products that satisfy the *decoded* loader
structure; they are not deliverable images and have never been loaded on hardware. The bench
fire lane still copies the fixed 40,732-byte trailer and does not accept a generated one yet.

---

## 6. Unknowns and TODOs

Cross-cutting (all [U]/[I], TARGET-DESIGN.md section 12):

1. **Trailer regeneration** - decoded and implemented (`docs/TRAILER-FORMAT.md`,
   `fip-slice.py make-trailer`, byte-exact against both vendor containers), and the
   first generated trailer has now been assembled into a complete slice by
   `tools/build-kernel-slice.sh` (structurally validated, never booted). What remains:
   one attended boot of a novel generated trailer; the host steps are now wired into
   `image/luofu.mk` and the whole image chain is host-built (SKELETON-SMOKE.md,
   image-recipe session), and the unknowns listed in TRAILER-FORMAT.md (constant
   meanings, 628-byte slot region).
2. **Boot arguments** - how the rootfs selector reaches the kernel, and whether the
   stock U-Boot overrides `/chosen/bootargs`.
3. **Install path** - stock TFTP recovery vs a documented vendor-root install
   (TARGET-DESIGN.md section 5.5). No factory image is defined until this is executed.
4. **Selector protocol** - exact env-block/bootreg write sequence for both pairs and a
   Linux read path. Blocks `platform.sh`.
5. **MAC address / efuse** - **RESOLVED (2026-11-18/19)**: the factory MAC is the plaintext
   `bdinfo+0xde00` copy (`bdinfo mac`, WAN = base+1), implemented in userspace
   (`luofu-mac.sh`, 103 mocked assertions) and in the kernel (bdinfo MTD nvmem `mac-base`
   cell + GEMAC `nvmem-cells`, patch `026`). Both are host-validated only; the on-hardware
   read path and the netdev/interface-map behaviour remain [U].
6. **Overlay filesystem** - JFFS2 kept for the first submission (decision in
   TARGET-DESIGN.md section 5.3); conversion to UBI is a later option only.
7. **Switch driver model** - **RESOLVED 2026-11-18: switchdev over per-port netdevs, not
   DSA** (no CPU-port tag in the recovered model; each wired port already has a GEMAC
   netdev; the vendor integration is switchdev; LSW-SPEC.md 9.3). The binding's
   `ethernet-ports` children are the port model; patch `016` is the D1a probe skeleton
   and patch `021` adds the measured W1 baseline and the read-only W2 model validation
   (powered-state gate, 30-word register baseline, both qid maps re-derived and compared).
   Still open: the switch data path itself (D1b-D1d need the attended write set and
   W3-W6 experiments, LSW-SPEC.md 7.7/12.3), the port-id mapping and the board
   `02_network` port map.
8. **SMP - RESOLVED on the target (2026-11-21).** Patch `018` provides `platsmp.c`; the
   release-critical piece is the board-DTS loader hand-off contract (`/aliases/console` +
   `/reserved-memory/flashinfo@80600000`), verified with 2 CPUs on the canonical image
   `974e6ca6`.  Upstream review of 0018 and an upstream DTS series remain open - see
   [RELEASE-NOTES.md](RELEASE-NOTES.md) and
   [../upstream/series-6.18/05-release-line.md](../upstream/series-6.18/05-release-line.md).
9. **Wi-Fi scope statement** - out of the first submission; the vendor stack is not
   mac80211 and the firmware is closed (TARGET-DESIGN.md section 8.3).
10. **Publication sequence** - history purge before any of this can point at a public
    tree.
11. **TEXT_OFFSET is not an ARM immediate** - **RESOLVED 2026-11-18 (third host-only
    session)** by `patches-6.18/003-arm-textofs-nonimmediate.patch`: the four
    `#TEXT_OFFSET` immediates (`arch/arm/kernel/head.S` stext + `pgtbl` macro,
    `arch/arm/boot/compressed/head.S` two sites) now materialize the constant with
    `mov_l`. The full kernel compiles (RC=0) with `0x00608000` and the load/entry
    derivation still resolves to `0x80608000` (section 5; SKELETON-SMOKE.md third
    session). The patch is not reviewed upstream; no offset change was made.
12. **OpenWrt toolchain** - RESOLVED: the tree's own GCC 14.4.0 toolchain was built
    from source by `make kernel_oldconfig` (~13.5 minutes) and used for the committed
    `config-6.18`, the failed pre-fix compile and the successful post-fix full kernel
    compile; the earlier GCC 11.3 `retain`/`CONFIG_WERROR` failure is gone. The
    toolchain is no longer a blocker for the kernel build.

13. **GEMAC data path** - the TX/RX ring and DMA programming model is not decoded, so
    patch `009` is a resource/binding half only (no netdev; its DTS nodes are
    disabled). This blocks the wired Ethernet data path; MDIO + PHY are complete ports.
    The vendor GPL source (request open) or a citable reverse-engineering record is the
    prerequisite.
14. **Genius PHY firmware patch** - the vendor driver downloads a per-PHY firmware patch
    (`lsw/hi_ephy_%xv%x.bin`) before link training; its format and necessity are not
    decoded. The 6.18 PHY driver uses the generic clause 22 path and loads nothing; if
    hardware tests show a link-training difference from the vendor stack, that patch is
    the first suspect (a hypothesis to test, not a claim).

Skeleton-specific findings recorded while writing the files:

- **Board compatible vs device name**: `dts/luofu-r116.dts` keeps the lab root
  compatible `"hisilicon,luofu-r116", "hisilicon,luofu"`, while the image recipe sketch
  (following TARGET-DESIGN.md section 4.2) uses `SUPPORTED_DEVICES += cudy,wr3000-v2`.
  OpenWrt's `board_name`/sysupgrade match and the DTS compatible order must be made to
  agree; the decision is open (an upstream board DTS would normally carry a
  `cudy,wr3000-v2` compatible first).
- **Kernel config**: `config-5.10` is committed because 5.10.201 is the only kernel
  with lab evidence; `config-6.18` is now **re-derived** through the tree's own
  `oldconfig` path (2026-11-18, see section 5). Re-deriving it with the previous
  5.10-derived reference as input silently dropped the whole platform (no
  `ARCH_MULTI_V7` -> ARMv5/ARM926T fallback); fixing the input by restoring the
  user-selectable symbols the lab config has (`ARCH_MULTIPLATFORM`, `ARCH_MULTI_V7`,
  `ARM_THUMB`, `VFP`, `VFPv3`) is what makes it select `ARCH_HISI`/`ARCH_LUOFU`.
  Regenerating with the derived file is idempotent.
- **Duplicate unit address at 0x14880000: RESOLVED (2026-11-18, fifth session).** The
  CRG page is now one `system-controller@14880000` node (`"hisilicon,luofu-crg",
  "syscon", "simple-mfd"`) with the watchdog as a child that has no `reg`; the two
  drivers share one syscon regmap. The former deliberate dtc
  `unique_unit_address` warning is gone (the DTB now compiles with zero warnings) and
  there is no overlapping MMIO claim.
- **Vendor 2-cell reset form**: kept, documented in the CRG binding and range-checked
  by the driver to the three reset words (`0x2c/0x30/0x34`) so a specifier can never
  reach the watchdog/soft-reset/mux/PLL words. Converting it to a named reset-ID table
  is still a TODO for the submission (it changes every consumer's cells and needs an
  agreed reset-ID inventory).
- **SP804 interrupt** `<1 0x2f 4>` is not a valid mainline PPI cell value (PPIs are
  0..15 in the binding). Marked NEEDS-VERIFICATION in the DTS; it only matters if the
  SP804 is used (the board uses the TWD).
- **Kconfig placement**: a target directory normally has no `Kconfig`; the required
  platform symbols belong in the kernel patch. The file here is a review stub and says
  so. The patch series now defines `ARCH_LUOFU` in `arch/arm/mach-hisilicon/Kconfig`
  **depending on** the upstream `ARCH_HISI` rather than redefining `ARCH_HISI`
  (redefining it would be a Kconfig duplicate); an alternative upstream shape would be
  to add the platform to the existing `arch/arm/mach-hisi/Kconfig`, which review would
  decide.
- **ARCH_HISI defaults**: enabling `ARCH_HISI` default-enables the clock/reset/thermal
  drivers of other Hisilicon SoCs (`default ARCH_HISI` in their Kconfig). The
  re-derived config marks them `[D-default]`; they should be pruned or the defaults
  tightened before submission.
- **No arm-dts Makefile patch needed**: the target delivers the board DTS through
  `dts/` + `DEVICE_DTS_DIR := ../dts`; a parallel `arch/arm/boot/dts` entry would be
  the hand-maintained duplicate the design forbids. (The `003` slot in
  `patches-6.18/` is the TEXT_OFFSET boot-code fix, not a DTS patch.)

---

## 7. Safety and publication constraints honored

- No device was touched: no bench tools, no UART, no SSH, no flash. This is a
  host-side documentation/skeleton deliverable; the 2026-11-18 patch/config sessions
  (including the sixth-session network port) ran only OpenWrt make targets and a kernel
  compile in the local clone.
- No vendor binaries, `.o/.ko`, firmware blobs, calibration data, extracted DTBs,
  U-Boot images, credentials or dumps are present. Named values (`0xd7b7ab1e`,
  40,732, slot sizes, addresses) are structural facts already documented in the
  published `TARGET-DESIGN.md`/`phase42-decode` analysis.
- No false buildability: every file says SCHEMATIC/UNTESTED, and this README states
  plainly what did and did not build. What exists: the patches apply, the config
  re-derives, and the full kernel compiles with the tree's own OpenWrt GCC 14.4.0
  toolchain and the correct `0x80608000` load-address derivation (2026-11-18, section 5;
  third-session evidence in SKELETON-SMOKE.md). What does not: any image (FIP slice,
  trailer, rootfs) and any boot. The zImage from that compile is an intermediate build
  product, not a target image; the earlier evidence-only workaround zImage is superseded
  and nothing is shipped.
- The publication caveat stands: the `opensource/` submodule is **NOT READY** until
  the history purge in [PUBLISH-READINESS.md](../docs/PUBLISH-READINESS.md) is done.

---

## 8. Reading order

1. [TARGET-DESIGN.md](../docs/TARGET-DESIGN.md) - the source of truth for this design.
2. [ROADMAP-OPENWRT.md](../docs/ROADMAP-OPENWRT.md) - phased plan and current status.
3. [TARGET-SKELETON.md](../docs/TARGET-SKELETON.md) - short index of this directory.
4. `docs/phase42-decode/report.md` - the loader gate decode.
5. `docs/soc/vendor-dt-notes.md` - the vendor DT read (partitions, overlays, compatibles).
6. [FIRST-INSTALL.md](../docs/FIRST-INSTALL.md) - the stock-to-image first-install design,
   tooling, risks and the [U] list.
7. `docs/FLASH-PLAN.md` - measured slot switch / UBI geometry.
8. [PUBLISH-READINESS.md](../docs/PUBLISH-READINESS.md) - why this half is not public yet.
| `target/linux/hisilicon/patches-6.18/040-net-gmac-w9-diag.patch` | **W9 diag/write split + max-frame formula fix** (2026-11-20, host-only, never executed): the round-4b bench read W9 back as `0x334005e0` (1504) against a found default of `0x334005ee` (1518); the vendor `hi_mac_hw_mtu` adds 4 to a frame-length argument (MTU+14), so the correct value is **MTU+18** (1518) and the 038 MTU+4 would have marked every full-size frame over-max in both directions. The seven-gate image 45d248ff reset/fell back to stock **during the traffic test** while the six-gate image without W9 survived the same test, so patch 040 makes W9 a **read-only diagnostic** (logs 0x100/ctrl/port-mode on every GEMAC, no write), moves the write behind a separate `luofu_gmac.hwinitwrite=1` gate that only touches the port in `luofu_gmac.hwinit_port` (default 11 = bench eth2), keeps the corrected never-lowering formula with pre/post logs, and adds `luofu_gmac.trace=1` xmit instrumentation (MAC words before/after the PIE doorbell) to attribute a hang. **Host compile (WERROR, 0 warnings), 001-040 series apply RC=0 (40/40), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/041-net-gmac-macconf-nodoorbell.patch` | **MAC config replay + doorbell bisection** (2026-11-20, host-only, never executed): the diag run (6cf5de37) showed reg 0x0 reads 0 (not the enable) and the box hung after one descriptor/doorbell; decoded vendor `hi_mac_hw_config` writes 0x18=1/reset, 0x14=speed+duplex code, 0x18=0/release, 0x1c=1, RMW 0x40 (clear bits 8..15 + bit 24, set bit 24) and **no 0x0 write**. Patch 041 adds `luofu_gmac.macconf=1` (replay that sequence at link-up with pre/post logs), `luofu_pie.nodoorbell=1` (publish descriptors without the channel doorbell to prove engine-processing vs descriptor/DMA hang), and `luofu_gmac.txhalt=1` (stop the TX queue after the first xmit). **Host compile (WERROR, 0 warnings), 001-041 series apply RC=0 (41/41), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/042-net-gmac-w9-master-off.patch` | **W9 master switch (default off)** (2026-11-20, host-only, never executed): the round-4d bisection (2d904721, no doorbell writes, no xmit MMIO reads, W9 read-only) still hung under traffic, leaving the W9 probe diag reads + extra ndo_change_mtu as the only W9 runtime effects vs the surviving 001-037 image. Patch 042 adds `luofu_gmac.w9` master switch (default OFF): with `w9=0` the probe does no W9 MMIO, no registration gate and installs the pre-038 netdev ops (no change_mtu); `w9=1` re-enables hwinit/hwinitwrite. Enables a seven-gate zero-W9-code image for isolation. **Host compile (WERROR, 0 warnings), 001-042 series apply RC=0 (43/43), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/048-net-pie-rxcfg-w13.patch` | **W13_RXCFG: PIE RX-config word + gmac dump fix** (2026-11-20, host-only, never executed): the W13 dump matched stock everywhere except pie+0x3404 (ours 0, stock 0x1b04). Decoded hi_pie_rx_init_chan: 0x3404 = 2-bit/channel OR of (cfg[16]&3) at ch*2; 0x3408 = ring-size>9600 bitmap (ours 0, consistent); 0x3504+ch*16 = size>>7 (already programmed); no writer exists for 0x3400/0x340c (left alone). Patch 048 adds gated luofu_pie.rxcfg=1 (required with arm for fail-closed arming): snapshot / stable / write stock 0x1b04 / exact readback / restore-on-mismatch; also fixes the gmac.dump call that patch 047 placed after the macconf early-return (so a24ba64e printed no gmac-dump lines). **Host compile (WERROR, 0 warnings), 001-049 series apply RC=0 (49/49), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/048-net-pie-rxcfg-w13.patch` | **W13_RXCFG: PIE RX-config word + gmac dump fix** (2026-11-20, host-only, never executed): the W13 dump matched stock everywhere except pie+0x3404 (ours 0, stock 0x1b04). Decoded hi_pie_rx_init_chan: 0x3404 = 2-bit/channel OR of (cfg[16]&3) at ch*2; 0x3408 = ring-size>9600 bitmap (ours 0, consistent); 0x3504+ch*16 = size>>7 (already programmed); no writer exists for 0x3400/0x340c (left alone). Patch 048 adds gated luofu_pie.rxcfg=1 (required with arm for fail-closed arming): snapshot / stable / write stock 0x1b04 / exact readback / restore-on-mismatch; also fixes the gmac.dump call that patch 047 placed after the macconf early-return (so a24ba64e printed no gmac-dump lines). **Host compile (WERROR, 0 warnings), 001-049 series apply RC=0 (49/49), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/049-net-lsw-pie-page-scan.patch | **W14 page scan of all LSW/PIE windows** (2026-11-20, host-only, never executed): W13_RXCFG verified on silicon and all comparable programmable state now matches stock, yet RX never fires; the remaining class is the runtime flow/port tables the vendor CFE modules install (hi_kcfe_pub imports only netdev/notifier APIs; the table-manager consumers cannot load on 6.18). Patch 049 adds read-only page-granularity scans (luofu_switch.scan=1: 15 LSW windows x 128 pages, non-zero pages only; luofu_pie.scan=1: 16 PIE pages) with the matching stock devmem command, to locate the missing table pages. **Host compile (WERROR, 0 warnings), 001-050 series apply RC=0 (50/50), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/048-net-pie-rxcfg-w13.patch` | **W13_RXCFG: PIE RX-config word + gmac dump fix** (2026-11-20, host-only, never executed): the W13 dump matched stock everywhere except pie+0x3404 (ours 0, stock 0x1b04). Decoded hi_pie_rx_init_chan: 0x3404 = 2-bit/channel OR of (cfg[16]&3) at ch*2; 0x3408 = ring-size>9600 bitmap (ours 0, consistent); 0x3504+ch*16 = size>>7 (already programmed); no writer exists for 0x3400/0x340c (left alone). Patch 048 adds gated luofu_pie.rxcfg=1 (required with arm for fail-closed arming): snapshot / stable / write stock 0x1b04 / exact readback / restore-on-mismatch; also fixes the gmac.dump call that patch 047 placed after the macconf early-return (so a24ba64e printed no gmac-dump lines). **Host compile (WERROR, 0 warnings), 001-049 series apply RC=0 (49/49), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/049-net-lsw-pie-page-scan.patch | **W14 page scan of all LSW/PIE windows** (2026-11-20, host-only, never executed): W13_RXCFG verified on silicon and all comparable programmable state now matches stock, yet RX never fires; the remaining class is the runtime flow/port tables the vendor CFE modules install (hi_kcfe_pub imports only netdev/notifier APIs; the table-manager consumers cannot load on 6.18). Patch 049 adds read-only page-granularity scans (luofu_switch.scan=1: 15 LSW windows x 128 pages, non-zero pages only; luofu_pie.scan=1: 16 PIE pages) with the matching stock devmem command, to locate the missing table pages. **Host compile (WERROR, 0 warnings), 001-050 series apply RC=0 (50/50), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/050-net-lsw-pagedump-w15.patch | **W15 page-content dump + counter classification** (2026-11-20, host-only, never executed): the W14 page-map diff (15 non-zero stock pages) classifies as **runtime counter/status**, not config - every differing offset appears in the vendor fixtures only as a read in hi_dp_dfx_dump_cnt/hi_pfe_dfx_dump_cnt, never as an init write; the same 0x1b6 occurs in five engines, the fam pair reads 0x2f9/0x2fa, ours are small running counters, and the persistent-looking pages already match. Patch 050 adds luofu_switch.pagedump=1: 16 words of every differing page + matched controls, read twice 10 ms apart, labelled STABLE (persistent candidate) or CHANGED (do not replay), for a stock content diff before any write. **Host compile (WERROR, 0 warnings), 001-051 series apply RC=0 (51/51), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/048-net-pie-rxcfg-w13.patch` | **W13_RXCFG: PIE RX-config word + gmac dump fix** (2026-11-20, host-only, never executed): the W13 dump matched stock everywhere except pie+0x3404 (ours 0, stock 0x1b04). Decoded hi_pie_rx_init_chan: 0x3404 = 2-bit/channel OR of (cfg[16]&3) at ch*2; 0x3408 = ring-size>9600 bitmap (ours 0, consistent); 0x3504+ch*16 = size>>7 (already programmed); no writer exists for 0x3400/0x340c (left alone). Patch 048 adds gated luofu_pie.rxcfg=1 (required with arm for fail-closed arming): snapshot / stable / write stock 0x1b04 / exact readback / restore-on-mismatch; also fixes the gmac.dump call that patch 047 placed after the macconf early-return (so a24ba64e printed no gmac-dump lines). **Host compile (WERROR, 0 warnings), 001-049 series apply RC=0 (49/49), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/049-net-lsw-pie-page-scan.patch | **W14 page scan of all LSW/PIE windows** (2026-11-20, host-only, never executed): W13_RXCFG verified on silicon and all comparable programmable state now matches stock, yet RX never fires; the remaining class is the runtime flow/port tables the vendor CFE modules install (hi_kcfe_pub imports only netdev/notifier APIs; the table-manager consumers cannot load on 6.18). Patch 049 adds read-only page-granularity scans (luofu_switch.scan=1: 15 LSW windows x 128 pages, non-zero pages only; luofu_pie.scan=1: 16 PIE pages) with the matching stock devmem command, to locate the missing table pages. **Host compile (WERROR, 0 warnings), 001-050 series apply RC=0 (50/50), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/050-net-lsw-pagedump-w15.patch | **W15 page-content dump + counter classification** (2026-11-20, host-only, never executed): the W14 page-map diff (15 non-zero stock pages) classifies as **runtime counter/status**, not config - every differing offset appears in the vendor fixtures only as a read in hi_dp_dfx_dump_cnt/hi_pfe_dfx_dump_cnt, never as an init write; the same 0x1b6 occurs in five engines, the fam pair reads 0x2f9/0x2fa, ours are small running counters, and the persistent-looking pages already match. Patch 050 adds luofu_switch.pagedump=1: 16 words of every differing page + matched controls, read twice 10 ms apart, labelled STABLE (persistent candidate) or CHANGED (do not replay), for a stock content diff before any write. **Host compile (WERROR, 0 warnings), 001-051 series apply RC=0 (51/51), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/051-net-gmac-macregs-w16.patch | **W16 static GEMAC config words** (2026-11-20, host-only, never executed): the GEMAC window diff (144 common words, window 0x14480000) has six differences. Decode: 0x1c is static config (hi_mac_hw_config writes 1; ours 0 because macconf was off); 0x100 is max-frame+pause (stock 0x33400600 -> limit 1536, ours MTU+18=1518; vendor frame-length convention +36, formula [U] value [V]); 0xa4/0xac/0xb0/0xb8 are statistics counters read by himac_read_stats (no init write - not replayed). Patch 051 adds gated luofu_gmac.macregs=1 (required for registration, fail-closed): snapshot/stable/readback/restore, writes 0x1c=1 and 0x100=(pre and not 0x3fff) or 0x600. **Host compile (WERROR, 0 warnings), 001-052 series apply RC=0 (52/52), checkpatch 0 errors; never executed on hardware.** | same |

Native forwarding (W22) is the canonical path: the driver initializes the PFE
NAPT/flow engine and the engine punts unicast to the CPU, so no mirror is used.
The old CPU-copy mirror fallback (luofu_switch.cpu_mirror=1 mirror_dst=4 with
luofu_pie.cpucopy_deliver=1 cpucopy_port=11, patches 054-057) is kept only for
the documented fallback image.
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/048-net-pie-rxcfg-w13.patch` | **W13_RXCFG: PIE RX-config word + gmac dump fix** (2026-11-20, host-only, never executed): the W13 dump matched stock everywhere except pie+0x3404 (ours 0, stock 0x1b04). Decoded hi_pie_rx_init_chan: 0x3404 = 2-bit/channel OR of (cfg[16]&3) at ch*2; 0x3408 = ring-size>9600 bitmap (ours 0, consistent); 0x3504+ch*16 = size>>7 (already programmed); no writer exists for 0x3400/0x340c (left alone). Patch 048 adds gated luofu_pie.rxcfg=1 (required with arm for fail-closed arming): snapshot / stable / write stock 0x1b04 / exact readback / restore-on-mismatch; also fixes the gmac.dump call that patch 047 placed after the macconf early-return (so a24ba64e printed no gmac-dump lines). **Host compile (WERROR, 0 warnings), 001-049 series apply RC=0 (49/49), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/049-net-lsw-pie-page-scan.patch | **W14 page scan of all LSW/PIE windows** (2026-11-20, host-only, never executed): W13_RXCFG verified on silicon and all comparable programmable state now matches stock, yet RX never fires; the remaining class is the runtime flow/port tables the vendor CFE modules install (hi_kcfe_pub imports only netdev/notifier APIs; the table-manager consumers cannot load on 6.18). Patch 049 adds read-only page-granularity scans (luofu_switch.scan=1: 15 LSW windows x 128 pages, non-zero pages only; luofu_pie.scan=1: 16 PIE pages) with the matching stock devmem command, to locate the missing table pages. **Host compile (WERROR, 0 warnings), 001-050 series apply RC=0 (50/50), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/050-net-lsw-pagedump-w15.patch | **W15 page-content dump + counter classification** (2026-11-20, host-only, never executed): the W14 page-map diff (15 non-zero stock pages) classifies as **runtime counter/status**, not config - every differing offset appears in the vendor fixtures only as a read in hi_dp_dfx_dump_cnt/hi_pfe_dfx_dump_cnt, never as an init write; the same 0x1b6 occurs in five engines, the fam pair reads 0x2f9/0x2fa, ours are small running counters, and the persistent-looking pages already match. Patch 050 adds luofu_switch.pagedump=1: 16 words of every differing page + matched controls, read twice 10 ms apart, labelled STABLE (persistent candidate) or CHANGED (do not replay), for a stock content diff before any write. **Host compile (WERROR, 0 warnings), 001-051 series apply RC=0 (51/51), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/051-net-gmac-macregs-w16.patch | **W16 static GEMAC config words** (2026-11-20, host-only, never executed): the GEMAC window diff (144 common words, window 0x14480000) has six differences. Decode: 0x1c is static config (hi_mac_hw_config writes 1; ours 0 because macconf was off); 0x100 is max-frame+pause (stock 0x33400600 -> limit 1536, ours MTU+18=1518; vendor frame-length convention +36, formula [U] value [V]); 0xa4/0xac/0xb0/0xb8 are statistics counters read by himac_read_stats (no init write - not replayed). Patch 051 adds gated luofu_gmac.macregs=1 (required for registration, fail-closed): snapshot/stable/readback/restore, writes 0x1c=1 and 0x100=(pre and not 0x3fff) or 0x600. **Host compile (WERROR, 0 warnings), 001-052 series apply RC=0 (52/52), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/048-net-pie-rxcfg-w13.patch` | **W13_RXCFG: PIE RX-config word + gmac dump fix** (2026-11-20, host-only, never executed): the W13 dump matched stock everywhere except pie+0x3404 (ours 0, stock 0x1b04). Decoded hi_pie_rx_init_chan: 0x3404 = 2-bit/channel OR of (cfg[16]&3) at ch*2; 0x3408 = ring-size>9600 bitmap (ours 0, consistent); 0x3504+ch*16 = size>>7 (already programmed); no writer exists for 0x3400/0x340c (left alone). Patch 048 adds gated luofu_pie.rxcfg=1 (required with arm for fail-closed arming): snapshot / stable / write stock 0x1b04 / exact readback / restore-on-mismatch; also fixes the gmac.dump call that patch 047 placed after the macconf early-return (so a24ba64e printed no gmac-dump lines). **Host compile (WERROR, 0 warnings), 001-049 series apply RC=0 (49/49), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/049-net-lsw-pie-page-scan.patch | **W14 page scan of all LSW/PIE windows** (2026-11-20, host-only, never executed): W13_RXCFG verified on silicon and all comparable programmable state now matches stock, yet RX never fires; the remaining class is the runtime flow/port tables the vendor CFE modules install (hi_kcfe_pub imports only netdev/notifier APIs; the table-manager consumers cannot load on 6.18). Patch 049 adds read-only page-granularity scans (luofu_switch.scan=1: 15 LSW windows x 128 pages, non-zero pages only; luofu_pie.scan=1: 16 PIE pages) with the matching stock devmem command, to locate the missing table pages. **Host compile (WERROR, 0 warnings), 001-050 series apply RC=0 (50/50), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/050-net-lsw-pagedump-w15.patch | **W15 page-content dump + counter classification** (2026-11-20, host-only, never executed): the W14 page-map diff (15 non-zero stock pages) classifies as **runtime counter/status**, not config - every differing offset appears in the vendor fixtures only as a read in hi_dp_dfx_dump_cnt/hi_pfe_dfx_dump_cnt, never as an init write; the same 0x1b6 occurs in five engines, the fam pair reads 0x2f9/0x2fa, ours are small running counters, and the persistent-looking pages already match. Patch 050 adds luofu_switch.pagedump=1: 16 words of every differing page + matched controls, read twice 10 ms apart, labelled STABLE (persistent candidate) or CHANGED (do not replay), for a stock content diff before any write. **Host compile (WERROR, 0 warnings), 001-051 series apply RC=0 (51/51), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/051-net-gmac-macregs-w16.patch | **W16 static GEMAC config words** (2026-11-20, host-only, never executed): the GEMAC window diff (144 common words, window 0x14480000) has six differences. Decode: 0x1c is static config (hi_mac_hw_config writes 1; ours 0 because macconf was off); 0x100 is max-frame+pause (stock 0x33400600 -> limit 1536, ours MTU+18=1518; vendor frame-length convention +36, formula [U] value [V]); 0xa4/0xac/0xb0/0xb8 are statistics counters read by himac_read_stats (no init write - not replayed). Patch 051 adds gated luofu_gmac.macregs=1 (required for registration, fail-closed): snapshot/stable/readback/restore, writes 0x1c=1 and 0x100=(pre and not 0x3fff) or 0x600. **Host compile (WERROR, 0 warnings), 001-052 series apply RC=0 (52/52), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/043-net-lsw-ifc-default-table.patch` | **IFC default-classification table (W10)** (2026-11-20, host-only, never executed): the macconf image proved the MAC sequence complete but traffic still dead, so the next vendor layer is the classifier. Decoded `hi_pfe_ifc_init@0x794`: eight default entries, each written through the ifc+0x120 command/data engine (5 words; `0xc0000000 | index`; poll bit31, bit29 error - the EQM-style protocol) and the 4-word tab128 entry at `ifc+0x50000 + index*16`. Payloads extracted by emulating the pinned `hi_lsw_pfe.ko` (sha256 `12ea9fcb...`) and cross-checked by hand for entries 1-5; only tab128 word0 of entries 3..7 depends on the vendor allocator id (0 -> `0x1d00`). Patch 043 adds gate `luofu_switch.ifc=1` (requires arm/egress/qidmap/eps/qminit/pfe): engine idle pre-check, tab128 snapshot + stability + exact readback (restore on mismatch), engine descriptors acknowledged, readiness requires W3-W10. Includes bench verification and failure-signature documentation. **Host compile (WERROR, 0 warnings), 001-044 series apply RC=0 (44/44), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/045-net-lsw-state-dump.patch` | **Read-only LSW state dump (W11)** (2026-11-20, host-only, never executed): all ten stages W3-W10 verified on silicon (image 24794d64: IFC engine idle, tab128 exact, heartbeat stable) yet no frame crosses, so the missing state is the vendor runtime L2/VLAN/port-forwarding configuration installed by the `hi_kcfe_lrn_*`/`hi_kcara` modules, which cannot load on 6.18. Patch 045 adds `luofu_switch.dump=1`: after the armed path it prints a bounded read-only snapshot of the candidate forwarding areas (l2 config/table area, ifc defaults, dp/eps/pe/eqm/opp state, fam/ips) for a stock-vs-ours diff, no writes, plus the attended diff procedure. **Host compile (WERROR, 0 warnings), 001-046 series apply RC=0 (46/46), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/046-net-lsw-ifc-fix-eps-ext.patch` | **W10 correction + W12 extended EPS/DP stage** (2026-11-20, host-only, never executed): the stock-vs-ours dump diff proved the W10 tab128 entries were written one slot too low (array index vs vendor idx) and with the wrong allocator id (0x1d00 vs stock 0x1d01); patch 046 writes entries 1..8 at ifc+0x50000+idx*16 with the stock word0 values (0x0, 0x00100800, 0x1d01 x5, 0x00100800). It also adds W12 `luofu_switch.ext=1` (requires arm/egress/qidmap/eps/qminit/pfe/ifc): the 16 unprogrammed extended EPS words (eps+0xb20..0xb3c, eps+0xba0..0xbbc, stock values) and the DP runtime word dp+0x1c=0x18000 (vendor probe writes BIT(16)|mem-info field; stock adds BIT(15), meaning [U]) with snapshot/stability/readback/restore and fail-closed readiness W3-W12. The eqm+0x48..0x70 diff is documented as indirect command/data residue, not configuration; the W11 dump now covers IFC entry 8. **Host compile (WERROR, 0 warnings), 001-047 series apply RC=0 (47/47), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/047-net-pie-gmac-rxstate-dump.patch` | **PIE/GEMAC RX-state read-only dump (W13 diagnostic)** (2026-11-20, host-only, never executed): all LSW stages W3-W12 verify yet no PIE RX interrupt has ever fired; the LSW dump windows are exhausted, so patch 047 adds opt-in read-only dumps of the PIE RX/TX state (the addresses the stock inventory measured, incl. 0x3404/0x3700 real-vs-stock candidates) and of the GEMAC windows at link-up for a stock devmem comparison. No writes. The diff then defines the gated W13 write set. **Host compile (WERROR, 0 warnings), 001-048 series apply RC=0 (48/48), checkpatch 0 errors; never executed on hardware.** | same |
| `target/linux/hisilicon/patches-6.18/048-net-pie-rxcfg-w13.patch` | **W13_RXCFG: PIE RX-config word + gmac dump fix** (2026-11-20, host-only, never executed): the W13 dump matched stock everywhere except pie+0x3404 (ours 0, stock 0x1b04). Decoded hi_pie_rx_init_chan: 0x3404 = 2-bit/channel OR of (cfg[16]&3) at ch*2; 0x3408 = ring-size>9600 bitmap (ours 0, consistent); 0x3504+ch*16 = size>>7 (already programmed); no writer exists for 0x3400/0x340c (left alone). Patch 048 adds gated luofu_pie.rxcfg=1 (required with arm for fail-closed arming): snapshot / stable / write stock 0x1b04 / exact readback / restore-on-mismatch; also fixes the gmac.dump call that patch 047 placed after the macconf early-return (so a24ba64e printed no gmac-dump lines). **Host compile (WERROR, 0 warnings), 001-049 series apply RC=0 (49/49), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/049-net-lsw-pie-page-scan.patch | **W14 page scan of all LSW/PIE windows** (2026-11-20, host-only, never executed): W13_RXCFG verified on silicon and all comparable programmable state now matches stock, yet RX never fires; the remaining class is the runtime flow/port tables the vendor CFE modules install (hi_kcfe_pub imports only netdev/notifier APIs; the table-manager consumers cannot load on 6.18). Patch 049 adds read-only page-granularity scans (luofu_switch.scan=1: 15 LSW windows x 128 pages, non-zero pages only; luofu_pie.scan=1: 16 PIE pages) with the matching stock devmem command, to locate the missing table pages. **Host compile (WERROR, 0 warnings), 001-050 series apply RC=0 (50/50), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/050-net-lsw-pagedump-w15.patch | **W15 page-content dump + counter classification** (2026-11-20, host-only, never executed): the W14 page-map diff (15 non-zero stock pages) classifies as **runtime counter/status**, not config - every differing offset appears in the vendor fixtures only as a read in hi_dp_dfx_dump_cnt/hi_pfe_dfx_dump_cnt, never as an init write; the same 0x1b6 occurs in five engines, the fam pair reads 0x2f9/0x2fa, ours are small running counters, and the persistent-looking pages already match. Patch 050 adds luofu_switch.pagedump=1: 16 words of every differing page + matched controls, read twice 10 ms apart, labelled STABLE (persistent candidate) or CHANGED (do not replay), for a stock content diff before any write. **Host compile (WERROR, 0 warnings), 001-051 series apply RC=0 (51/51), checkpatch 0 errors; never executed on hardware.** | same |
| target/linux/hisilicon/patches-6.18/051-net-gmac-macregs-w16.patch | **W16 static GEMAC config words** (2026-11-20, host-only, never executed): the GEMAC window diff (144 common words, window 0x14480000) has six differences. Decode: 0x1c is static config (hi_mac_hw_config writes 1; ours 0 because macconf was off); 0x100 is max-frame+pause (stock 0x33400600 -> limit 1536, ours MTU+18=1518; vendor frame-length convention +36, formula [U] value [V]); 0xa4/0xac/0xb0/0xb8 are statistics counters read by himac_read_stats (no init write - not replayed). Patch 051 adds gated luofu_gmac.macregs=1 (required for registration, fail-closed): snapshot/stable/readback/restore, writes 0x1c=1 and 0x100=(pre and not 0x3fff) or 0x600. **Host compile (WERROR, 0 warnings), 001-052 series apply RC=0 (52/52), checkpatch 0 errors; never executed on hardware.** | same |

## Canonical attended bench command line (verified 2-CPU baseline, image 974e6ca6)

Built-in kernel command line (the stock loader supplies none; forced by
`CONFIG_CMDLINE_FORCE` in `target/linux/hisilicon/luofu/config-6.18`):

    ubi.mtd=rootfsb ubi.block=0,0 root=/dev/ubiblock0_0 rootfstype=squashfs
    rootwait console=ttyS0,115200 earlycon noinitrd cma=0 maxcpus=2 nr_cpus=2
    additional_cpus=1

Extra kernel arguments for the working LAN (all gates attended; hardware
recovery armed for every fire; defaults are off).  **No `luofu_smp_*` tokens
are used** - those belong to the closed SMP investigation only:

    luofu_switch.arm=1 luofu_switch.egress=1 luofu_switch.qidmap=1 luofu_switch.eps=1
    luofu_switch.qminit=1 luofu_switch.pfe=1 luofu_switch.naptinit=1 luofu_switch.ifc=1
    luofu_switch.ext=1
    luofu_pie.arm=1 luofu_pie.rxcfg=1
    luofu_gmac.macregs=1

`luofu_pie.rxdiag=1` / `luofu_pie.rxstroke=1` / `luofu_pie.rxtrace=1` and the
`dump`/`scan`/`pagedump` gates are optional diagnostics, not canonical.
cpu_mirror dst 4 is the CPU port identified by the W19 dwell sweep; it is
re-applied 200 ms after every MAC link-up and re-latched every 2 s because the
OPP mirror registers do not survive switch port-up.  cpucopy_deliver hands the
resulting port-0 completions to eth2 (port 11).  **This is the documented bench
workaround; native CFE L2/VLAN forwarding remains a separate project.**
DEVMEM is compiled in and the static devmem tool is on the canonical image as an
optional debugging aid.  The exact verified configuration and image hash are in
[../upstream/series-6.18/05-release-line.md](../upstream/series-6.18/05-release-line.md)
section 4; the short release status is [RELEASE-NOTES.md](RELEASE-NOTES.md).

## Verification matrix for the verified 2-CPU image 974e6ca6

- boot: U-Boot completes the stock hand-off staging (`alias console`/
  `serialnr->`/`atag_addr=0x80601000`), then `smp: Brought up 1 node, 2 CPUs`,
  CPU1 `mpidr 80000001`, 3987.86 BogoMIPS, `/proc/cpuinfo` = 2, online 0-1,
  SCU CONFIG bit 5 set.
- ping -c50 192.168.1.1 -> 0% loss; repeat -c25 -> 0% loss (fast path).
- SSH login to 192.168.1.1 over br-lan, reboot, SSH again.
- overlay persistence: write under /overlay (ubifs rw), reboot, file survives.
- console: W19_CPU_MIRROR apply lines after each link-up and every ~2 s
  (pre==post), RXCPUCOPY lines for host traffic, heartbeat continuous, no Oops;
  15-minute continuous-ping soak with 0 failures; reboot returns with 2 CPUs.
- native forwarding, Wi-Fi and the install path are **not** in this matrix (see
  RELEASE-NOTES.md "Not included / not claimed").

## Patch-series / release-line sync (2026-11-21)

The release line is defined in
[../upstream/series-6.18/05-release-line.md](../upstream/series-6.18/05-release-line.md)
with a one-row-per-patch manifest in
[../upstream/series-6.18/release-line/manifest.tsv](../upstream/series-6.18/release-line/manifest.tsv):

- L0 lab stack: 62 patch files (001-058 + 062-065; the former duplicate-042 and
  its dependent diagnostics were renumbered, so filename order is dependency
  order), the stack the canonical image was built from;
- L1 release line: 51 patches = L0 minus the 11 bench-only SMP diagnostics
  (028, 029, 033, 034, 035, 037, 039, 062, 063, 064, 065); host validation is
  [../upstream/series-6.18/tools/check-release-line.sh](../upstream/series-6.18/tools/check-release-line.sh)
  (51/51 patch(1) with **0 fuzz**, strict git apply 51/51; L0 62/62 0 fuzz;
  loader hand-off DTS contract compiles and the two nodes are present);
- L2 upstream review form: the 26-patch
  [../upstream/series-6.18/series/](../upstream/series-6.18/series/) plus docs
  (content unchanged apart from the 0018 message update);
- L3 upstream DTS-series entry **DTS-0001**:
  [../upstream/series-6.18/dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch](../upstream/series-6.18/dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch)
  (board DTS + loader hand-off nodes, byte-identical to this target's DTS;
  companion to 0018, documented in
  [../upstream/series-6.18/06-dts-series-dependency.md](../upstream/series-6.18/06-dts-series-dependency.md)).
  The validator applies/compiles it and checks the contract.

Publication/cleanup still owed before a clean release snapshot: sync L1 + L3 +
the updated docs to the curated public repos (separate repositories, not touched
from this notebook).  Publishing must still pass the confidentiality/vendor-
binary checks - no vendor .ko/.o or blobs in tracked text.
