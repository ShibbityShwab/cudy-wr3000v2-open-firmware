# Validation record - luofu 6.18 series

Result summary: **PASS** for the host-only checks requested for this
submission form.  The 26 commit-ready series files apply in order to a
pristine linux-6.18.60 tree with both patch(1) and git am, the resulting
trees are identical, and checkpatch reports 0 errors.  The series was
regenerated and every check re-run on 2026-11-19 when patches 0024 (PIE RX
completion decode + TX descriptor), 0025 (gated LSW W4 egress/init write
stage) and 0026 (bdinfo-MAC nvmem GEMAC source) were added to the review
form; section 18 records that final 26-patch re-run.  Section 17 records
the 23-patch (0022/0023) re-run, section 16 the 21-patch (PIE datapath +
LSW baseline probe) re-run, section 15 the 19-patch (CRG clock tree) run,
section 14 the 18-patch (SMP 0018) run and section 13 the 17-patch
A/B-selector (0017) re-validation, including the kernel compile, binding,
DTS and config checks, which are otherwise summarised in sections 9 and
17-18.  There is no hardware validation of any kind.

Evidence tags: [V] verified by the command/run cited, [I] inferred,
[U] unmeasured, [X] blocked.

## 1. Scope and inputs

- Host: author workstation.  No network access was needed; the kernel
  tarball was already in the local download cache.  No device, UART, TFTP,
  flash, boot or bench tool was used.  [V]
- Kernel input: pristine linux-6.18.60 tarball,
  `<local-download-cache>/linux-6.18.60.tar.xz`, sha256
  `3c2f44ef6acc021a7ad444d9a2e6ec1ef488ff09368793d0004a6080f69d621e`
  (re-verified against the local download cache at the start of the final
  run).  The extracted tree reports VERSION=6, PATCHLEVEL=18, SUBLEVEL=60.  [V]
- Series input: `series/0001-...0026` generated from
  `opensource/target-skeleton/target/linux/hisilicon/patches-6.18/` by
  `tools/gen-series.py`.  Patches 0024 (PIE RX completion decode + TX
  descriptor), 0025 (gated LSW W4 egress/init write stage) and 0026
  (bdinfo-MAC nvmem GEMAC source) were added to the review form on
  2026-11-19 from the pie-decode, lsw-egress and mac-nvmem lanes; patches
  0022 (gated LSW W3/W4/W5 write path) and 0023 (GEMAC netdev readiness
  gate) were added earlier that day from the net lane; patches 0020 (PIE
  datapath + GEMAC front end) and 0021 (LSW read-only baseline probe) were
  added on 2026-11-18 from the two measured-inventory lanes; patch 0019
  (CRG clock-tree extension: gate parents, read-only PLLs/muxes, extended
  CRG YAML and four appended clock IDs) was added the same day from the
  clock-tree lane; patch 0018 (SMP bring-up: new
  `arch/arm/mach-hisilicon/platsmp.c` plus the machine
  Kconfig/Makefile/comment refactor) had been added earlier the same day,
  and patch 0017 (and its commit message) had been corrected earlier that
  day (low-byte read-modify-write store, evidence-based 0x21 provenance,
  ABI/YAML wording); the other source patches were not changed.  No
  source patch was edited for this review-form update - the series files
  are regenerated from the unchanged sources.  The target's base-files
  (`platform.sh` and `etc/init.d/luofu_record_pair`), the mocked harness
  and the board DTS are not part of the kernel series (the DTS supplies
  the seven input clocks 0019's binding requires, the PIE ring tables from
  the 0020 lane, the 17 switch windows/port bitmap from the 0021 lane, and
  the enabled switch/PIE/GMAC nodes plus the `hisilicon,port` cells from
  the net lane's shared patch).  [V]
- Tool versions: git 2.56.0, GNU patch 2.8.1, GNU tar 1.35, xz 5.8.4,
  checkpatch.pl 0.32 (from the 6.18.60 tree), perl 5.44.  [V]
- Scratch directory (not committed, local-only):
  `build/linux-kbuild/waves/2026-11-19-0026review/upstream-validation/`
  for the final 26-patch run; the 23-patch run used
  `.../2026-11-19-0023review2/upstream-validation/`, the 21-patch run used
  `.../2026-11-18-0021review/upstream-validation/`, the 19-patch run
  `.../2026-11-18-clkreview/upstream-validation/`, the 18-patch run
  `.../2026-11-18-smpreview/upstream-validation/` and the 17-patch run
  `.../2026-11-18-selectorfix/upstream-validation/`.  All are gitignored
  by the parent repository.  [V]
- The checks below were run by `tools/run-validation.sh` and can be
  reproduced with one command (section 11).

## 2. Series generation and provenance

`tools/gen-series.py` reads each source patch verbatim, converts the bare
unified diff to format-patch style by inserting only the git extended
headers (`diff --git`, `new file mode`), and prepends the per-patch
commit message from `commit-messages/`.  [V]

- diff-body identity: for all 26 patches, removing the inserted
  `diff --git`/`new file mode` lines from the generated diff yields the
  source patch byte-for-byte.  Checked for every file by the generator;
  independently re-checked for 0018 (body identical to
  `018-arm-mach-hisilicon-smp.patch`), 0019 (body identical to
  `019-arm-clk-luofu-clock-tree.patch`), 0020 (body identical to
  `020-net-pie-datapath-luofu.patch`), 0021 (body identical to
  `021-net-lsw-init-luofu.patch`), 0022 (body identical to
  `022-net-lsw-qidmap-write-luofu.patch`), 0023 (body identical to
  `023-net-gmac-netdev-connect-luofu.patch`), 0024 (body identical to
  `024-net-pie-completion-decode-luofu.patch`), 0025 (body identical to
  `025-net-lsw-egress-luofu.patch`) and 0026 (body identical to
  `026-net-gmac-bdinfo-mac-nvmem.patch`).  [V]
- the generated series carries `[PATCH NN/26]` subjects, the commit
  messages and the `Signed-off-by` placeholder; `git am` reproduces the
  subjects exactly (section 4).  [V]
- hashes of all 26 series files and all 26 source patches are recorded in
  `validation/sha256sums.txt`; `sha256sum -c` passes for all 52 entries
  in the final run.  [V]

## 3. Sequential apply with patch(1)

Command: for each series file in order,
`( cd patch-tree && patch -p1 -i <series file> )` on a copy of the
pristine tree.  [V]

- 26/26 patches: RC=0; no failed/reversed hunk; no `.rej` file.  [V]
- 3 hunks applied with an offset, 0 with fuzz.  Two are in patch 0008
  (PHY) and are unchanged from the earlier runs:
  - `drivers/net/phy/Kconfig`: `Hunk #1 succeeded at 253 (offset -75 lines).`
  - `drivers/net/phy/Makefile`: `Hunk #1 succeeded at 63 (offset -12 lines).`

  Cause [I]: patch 0008 was originally generated against the
  OpenWrt-patched kernel tree (OpenWrt generic/backport PHY patches add
  about 75 lines to that Kconfig and 12 to the Makefile before the
  insertion point), not against kernel.org 6.18.60.  The hunk content
  applies cleanly; the offset is cosmetic and is one of the "regenerate
  before sending" items in the cover letter.  [V for the offsets, I for
  the cause]
- The third offset was introduced by the 21-patch run and is unchanged:
  patch 0021's Kconfig hunk, `Hunk #1 succeeded at 188 (offset 6 lines).`
  in `drivers/net/ethernet/hisilicon/Kconfig`.  Patch 0020 edits the same
  file earlier in the series, so the insertion point has moved by six
  lines; the hunk content still applies cleanly.  Patches 0022-0026 apply
  with no offset.  [V]
- GNU patch created `.orig` backups for exactly those three offset files
  (they were removed before the tree comparison).  [V]
- 100 "patching file" events across the series; no other diagnostics.
  Patch 0018 applies four files at its position (three modified machine
  files plus the new platsmp.c), all RC=0.  Patch 0019 applies its three
  files (the CRG YAML binding, crg-luofu.c and the clock-ID header), all
  RC=0 and with no offset.  Patch 0020 applies its six files (the
  ethernet Kconfig, luofu-pie.c, the new luofu-pie.h, luofu-gmac.c and
  the two net YAML bindings) RC=0 and with no offset.  Patch 0021 applies
  its four files (the same Kconfig, the new luofu-switch-regs.h,
  luofu-switch.c and the switch YAML) RC=0 with the 6-line Kconfig offset
  above.  Patch 0022 applies its five files (the same Kconfig, the new
  luofu-switch.h, luofu-switch.c, luofu-switch-regs.h and the switch
  YAML) RC=0 and with no offset.  Patch 0023 applies its three files (the
  same Kconfig, luofu-gmac.c and the GEMAC YAML) RC=0 and with no
  offset.  Patch 0024 applies its five files (luofu-pie.c, luofu-pie.h,
  luofu-gmac.c and the GEMAC/PIE YAML bindings) RC=0 and with no offset;
  patch 0025 applies its three files (the same Kconfig help, the extended
  luofu-switch-regs.h and luofu-switch.c) RC=0 and with no offset; patch
  0026 applies its two files (luofu-gmac.c and the GEMAC YAML) RC=0 and
  with no offset.  [V]

## 4. Sequential apply with git am

Command: `git init` + baseline commit on a second copy of the pristine
tree, then `git am <series file>` in order.  [V]

- 26/26 patches: RC=0; clean work tree afterwards.  [V]
- the 26 commits have the expected subjects (oldest first):

      0001 ARM: mach-hisilicon: add Hi5671Y "luofu" machine support
      0002 ARM: luofu: add ARCH_LUOFU to Kconfig and set its text offset
      0003 ARM: head: materialize TEXT_OFFSET with mov_l
      0004 clk: hisilicon: add Luofu CRG clock and reset controller
      0005 watchdog: luofu: add Hi5671Y watchdog support
      0006 spi: spi-luofu-fmc: add Luofu FMC SPI-NAND controller
      0007 net: mdio: luofu: add MDIO bus controller
      0008 net: phy: add driver for HiSilicon Luofu "Genius" PHYs
      0009 net: ethernet: hisilicon: add partial Luofu GEMAC driver
      0010 power: reset: add Luofu machine restart driver
      0011 pinctrl: hisilicon: add Luofu peripheral pin controller
      0012 thermal: add Luofu thermal sensor driver
      0013 PCI: dwc: add Luofu PCIe host controller
      0014 clk: hisilicon: fix Luofu CRG reset polarity
      0015 net: ethernet: hisilicon: add Luofu PIE packet engine draft
      0016 net: ethernet: hisilicon: add Luofu switch probe skeleton
      0017 soc: hisilicon: add Luofu A/B boot selector
      0018 ARM: mach-hisilicon: add Hi5671Y SMP bring-up support
      0019 clk: hisilicon: add the Luofu CRG clock tree
      0020 net: ethernet: hisilicon: add the Luofu PIE datapath and GEMAC front end
      0021 net: ethernet: hisilicon: add the Luofu LSW read-only baseline probe
      0022 net: ethernet: hisilicon: add the gated Luofu LSW write path
      0023 net: ethernet: hisilicon: gate the Luofu GEMAC netdev on the LSW egress map
      0024 net: ethernet: hisilicon: decode Luofu PIE RX completions and TX descriptors
      0025 net: ethernet: hisilicon: add the gated Luofu LSW egress write stage
      0026 net: ethernet: hisilicon: use the bdinfo MAC in the Luofu GEMAC netdev

- combined diff of the 26 commits: `63 files changed, 10276 insertions(+),
  4 deletions(-)` (37 files added, 26 modified; no binary, object,
  firmware or DTB file added - checked by extension).  Patch 0018 itself is
  4 files / 169 insertions(+) / 8 deletions(-): the 159-line platsmp.c plus
  the Kconfig, Makefile and machine-comment refactor.  Patch 0019 itself is
  3 files / 697 insertions(+) / 96 deletions(-): it modifies the CRG
  driver, the CRG YAML binding and the clock-ID header, and every line it
  deletes was added by an earlier series patch, so the combined file counts
  are unchanged and the combined insertion count grew by 601 (6424 ->
  7025), not by 697.  Patch 0020 itself is 6 files / 1443 insertions(+) /
  393 deletions(-): it adds luofu-pie.h and rewrites luofu-pie.c,
  luofu-gmac.c and their bindings.  Patch 0021 itself is 4 files / 966
  insertions(+) / 223 deletions(-): it adds luofu-switch-regs.h and
  rewrites luofu-switch.c and its binding.  Because both rewrite lines that
  earlier series patches added, the combined file count grows by exactly
  the two new files (60 -> 62) while the combined insertion count grows by
  1793 (7025 -> 8818), not by 2409.  Patch 0022 itself is 5 files / 737
  insertions(+) / 119 deletions(-): it adds luofu-switch.h and rewrites
  luofu-switch.c, luofu-switch-regs.h and the switch binding, and its
  default path is the existing read-only probe.  Patch 0023 itself is 3
  files / 82 insertions(+) / 21 deletions(-): it extends luofu-gmac.c, its
  Kconfig entry and its binding, and adds no file.  Because both rewrite
  lines that earlier series patches added, the combined file count grows
  by exactly the one new header (62 -> 63) while the combined insertion
  count grows by 679 (8818 -> 9497), not by 819 (737 + 82).  Patch 0024
  itself is 5 files / 503 insertions(+) / 136 deletions(-): it rewrites
  luofu-pie.c, luofu-pie.h, luofu-gmac.c and the two net YAML bindings and
  adds no file.  Patch 0025 itself is 3 files / 425 insertions(+) /
  42 deletions(-): it rewrites luofu-switch.c, luofu-switch-regs.h and the
  ethernet Kconfig help and adds no file.  Patch 0026 itself is 2 files /
  44 insertions(+) / 15 deletions(-): it rewrites luofu-gmac.c and the
  GEMAC YAML and adds no file.  Because none of the three adds a file, the
  combined file count stays 63; because 0024/0025 rewrite lines that
  earlier series patches added, the combined insertion count grows by 779
  (9497 -> 10276), not by 972 (503 + 425 + 44).  [V]
- commit messages and `Signed-off-by` lines survive `git am` unchanged;
  see `validation/git-log.txt` (the script keeps the last 20 oneline log
  lines by design, so the 26-patch file starts at commit 7).  [V]
- no author/committer configuration other than the local scratch identity
  was used; this does not test list delivery.  [V]

## 5. Tree equivalence

`diff -r --brief --exclude=.git patch-tree amtree` (after removing the
patch(1) `.orig` backups): no output, RC=0.  The two application methods
produce identical trees.  [V]

## 6. checkpatch.pl --no-tree

Command: for every series file,
`pristine/scripts/checkpatch.pl --no-tree [--strict] <file>`.  Patch-mode
checks, i.e. the warnings a maintainer would see on the mailing list.  [V]

| # | patch | errors | warnings | checks (strict) |
| --- | --- | --- | --- | --- |
| 01 | 0001-arm-mach-hisilicon-luofu | 0 | 1 | 0 |
| 02 | 0002-arm-kconfig-textofs | 0 | 0 | 0 |
| 03 | 0003-arm-textofs-nonimmediate | 0 | 0 | 0 |
| 04 | 0004-arm-clk-reset-luofu-crg | 0 | 18 | 2 |
| 05 | 0005-arm-watchdog-luofu-wdt | 0 | 2 | 0 |
| 06 | 0006-arm-mtd-nand-luofu-fmc | 0 | 2 | 0 |
| 07 | 0007-net-mdio-luofu | 0 | 3 | 0 |
| 08 | 0008-net-phy-luofu | 0 | 2 | 0 |
| 09 | 0009-net-gmac-luofu | 0 | 2 | 0 |
| 10 | 0010-arm-luofu-restart | 0 | 2 | 0 |
| 11 | 0011-pinctrl-luofu | 0 | 2 | 0 |
| 12 | 0012-arm-thermal-luofu-tvsensor | 0 | 2 | 0 |
| 13 | 0013-arm-pci-luofu-host | 0 | 2 | 0 |
| 14 | 0014-arm-crg-reset-polarity | 0 | 1 | 0 |
| 15 | 0015-net-pie-luofu | 0 | 2 | 0 |
| 16 | 0016-net-lsw-luofu | 0 | 2 | 2 |
| 17 | 0017-soc-luofu-boot-selector | 0 | 3 | 0 |
| 18 | 0018-arm-mach-hisilicon-smp | 0 | 1 | 0 |
| 19 | 0019-arm-clk-luofu-clock-tree | 0 | 2 | 2 |
| 20 | 0020-net-pie-datapath-luofu | 0 | 2 | 0 |
| 21 | 0021-net-lsw-init-luofu | 0 | 2 | 0 |
| 22 | 0022-net-lsw-qidmap-write-luofu | 0 | 2 | 0 |
| 23 | 0023-net-gmac-netdev-connect-luofu | 0 | 1 | 0 |
| 24 | 0024-net-pie-completion-decode-luofu | 0 | 1 | 0 |
| 25 | 0025-net-lsw-egress-luofu | 0 | 0 | 0 |
| 26 | 0026-net-gmac-bdinfo-mac-nvmem | 0 | 1 | 0 |
| **total** | | **0** | **58** | **6** |

Warning breakdown (all expected, all fixable without touching driver
logic; this series was not edited because the task forbids changing the
existing patches):

| warning | count | where | disposition |
| --- | --- | --- | --- |
| added/moved/deleted file(s), does MAINTAINERS need updating? | 18 | every patch that adds files (all but 0002, 0003, 0014, 0019, 0023); 0020 adds luofu-pie.h, 0021 adds luofu-switch-regs.h and 0022 adds luofu-switch.h | add the MAINTAINERS entry from 02-maintainers-proposal.md |
| DT binding docs and includes should be a separate patch | 22 | 20 patches that mix binding (Documentation/devicetree or include/dt-bindings) and driver files; 0017 and 0019 cross the boundary twice each; 0020, 0021, 0022 and 0023 edit existing bindings, and 0024 and 0026 extend the existing PIE/GMAC YAMLs (0025 has no binding hunk) | split binding+header into their own patches before sending |
| line length of 112 exceeds 100 columns | 16 | 0004, drivers/clk/hisilicon/crg-luofu.c clock table | wrap the table |
| Kconfig help paragraph shorter than 4 lines | 2 | 0007 (LUOFU_MDIO), 0008 (LUOFU_PHY) | expand the help text |
| spinlock_t definition without comment | 2 + 2 (strict CHECK) | 0004 and 0019, crg-luofu.c structs | add a one-line comment |
| Alignment should match open parenthesis | 2 (strict CHECK) | 0016, luofu-switch.c:225/257 | re-indent continuation lines |

Why earlier per-lane "checkpatch 0/0/0" results are not contradicted: those
were file-mode runs (checkpatch `-f`, default level) which do not report
the patch-mode checks above.  In file mode today: default `-f` on
crg-luofu.c is 0 errors / 0 warnings; strict `-f` reports the same items as
CHECKs, not WARNINGs.  The patch-mode result above is the one that matters
for review.  [V]

Checkpatch RC is 1 for patches with warnings (by design); the validation
script fails only on ERROR lines, and none exist.  Patch 0017 is 436
checked lines (it grew with the corrected comments/ABI and no new
warnings).  Patch 0018 is 189 checked lines (new platsmp.c plus three small
modifications) with the single expected MAINTAINERS warning, 0 errors and
0 strict CHECKs.  Patch 0019 is 931 checked lines (the extended
crg-luofu.c plus its YAML and clock-ID header) with 2 binding-split
warnings, 0 errors and 2 strict `spinlock_t` CHECKs (it rewrites the two
structs and re-adds their lock declarations).  Patch 0020 is 2111 checked
lines (the revived PIE engine, the new header, the GEMAC front end and
their two YAML bindings) with 0 errors, the expected MAINTAINERS and
binding-split warnings, and no strict CHECKs.  Patch 0021 is 1456 checked
lines (the read-only LSW probe, the new register header, the switch
binding and the Kconfig hunk) with the same 2 expected warnings and no
strict CHECKs.  Patch 0022 is 1051 checked lines (the gated LSW write
path, the new luofu-switch.h header, the interface/register header edits,
the switch binding and the Kconfig help) with 0 errors, the expected
MAINTAINERS (new header) and binding-split warnings, and no strict
CHECKs.  Patch 0023 is 178 checked lines (the GEMAC readiness gate,
PHYLINK_NETDEV change, MAC-address plumbing, Kconfig dependency and the
GEMAC binding text) with 0 errors and the single expected binding-split
warning (it adds no file), and no strict CHECKs.  Patch 0024 is 951
checked lines (the PIE RX completion decode, RX delivery/port table, full
TX descriptor, GEMAC port sourcing and the two YAML extensions) with
0 errors, the single expected binding-split warning and no strict CHECKs
(it adds no file, so no MAINTAINERS warning).  Patch 0025 is 623 checked
lines (the W4 R1/R3/R5 stage, conformance gate, readback/restore, the
register-header write set, the Kconfig help and the readiness tightening)
with 0 errors, 0 warnings and 0 CHECKs.  Patch 0026 is 89 checked lines
(the MAC-source read/defer/fallback, the two ndo handlers and the GEMAC
binding text) with 0 errors, the single expected binding-split warning and
no strict CHECKs.  The 26-patch totals are therefore the 23-patch totals
plus 2 warnings (1 in 0024, 1 in 0026; 0025 adds none) and no new CHECKs.
[V]

## 7. What was not run in the checkpatch/apply validation

No device was touched.  The kernel rebuild, `dt_binding_check`, DTS
compile and config re-derivation are not part of `tools/run-validation.sh`;
they were re-run separately in the isolated clones per lane and are
recorded in section 13 (selector correction), section 14 (SMP addition),
section 15 (clock-tree addition), section 16 (PIE datapath + LSW
baseline probe addition), section 17 (gated LSW write path + GEMAC
netdev readiness addition) and section 18 (completion decode + LSW
egress stage + MAC-source addition); the earlier per-lane records are in
section 9.  [V]

The `--use-tree` run of the validation script reuses an already-extracted
tree; the final run for the committed logs extracted the tarball from
scratch and verified its sha256.  [V]

## 8. Results of this validation, graded

[V] - series generated from the source patches with byte-identical hunk
content; 26/26 patch(1) RC=0; 26/26 git am RC=0; identical resulting
trees; 0 checkpatch errors; the six strict CHECKs and 58 warnings are
enumerated above.
[V] - three apply offsets (two in 0008, one in 0021); no fuzz; no
rejects; 0022-0026 apply with no offset.
[I] - the offset cause is the OpenWrt-patched source tree (see section 3).
[U] - every hardware behaviour, including the decoded clock-tree PLL
rates, status bits and mux/gate parents (never read back).  No boot, no
probe, no register I/O.
[X] - Wi-Fi, internal-switch data path, GEMAC/PIE data path, first-install
path: out of scope or blocked.

## 9. Earlier recorded host-side results (not re-run here)

These are the build/binding/DTS/config results recorded in the repository
before this submission form; they are the "test evidence already
recorded" referenced by the cover letter.  They were produced in isolated
OpenWrt clones (`openwrt main` 27663a0, linux-6.18.60, the tree's own
OpenWrt GCC 14.4.0), not on this validation's pristine tarball.  [V]

| check | result | recorded in |
| --- | --- | --- |
| platform patches 0001-0003: `make target/linux/prepare` and full compile | RC=0; CONFIG_WERROR=y; zImage 3,205,200 B sha256 `45ad00d5...`; _text=stext=0xc0608000; load/entry 0x80608000 | SKELETON-SMOKE.md, third session |
| whole series 0001-0017: prepare | RC=0, 1,198 patching lines, 0 .rej/.orig | SKELETON-SMOKE.md, A/B install session |
| whole series 0001-0017: full kernel compile | RC=0, 0 warnings under CONFIG_WERROR=y; zImage 3,262,472 B sha256 `a4e4f6c0...`; CONFIG_LUOFU_SELECTOR=y; TEXT_OFFSET contract unchanged | SKELETON-SMOKE.md, A/B install session |
| whole series 0001-0018: prepare and full kernel compile (SMP lane, 2026-11-18) | prepare RC=0 (1,202 patching lines, 0 .rej/.orig); compile RC=0, no compiler warning attributable to a new or changed file (38 pre-existing modpost MODULE_DESCRIPTION warnings); zImage 3,264,472 B sha256 `ae59d998...`; platsmp.o built, `luofu_smp_*` and `__cpu_method_of_table_luofu_smp` in System.map; CONFIG_SMP=y, CONFIG_HAVE_ARM_SCU=y, CONFIG_HAVE_ARM_TWD=y; config re-derivation byte-idempotent; TEXT_OFFSET contract unchanged | SKELETON-SMOKE.md (SMP session), target-skeleton/docs/port-notes/smp/SUMMARY.md |
| whole series 0001-0019: prepare and full kernel compile (clock-tree lane, 2026-11-18) | prepare RC=0 (patch 019 applied, no `.rej`/`.orig`); compile RC=0, **0 warnings and 0 errors** under CONFIG_WERROR=y; zImage 3,264,560 B sha256 `4456b0ec...`; `drivers/clk/hisilicon/crg-luofu.o` 43,900 B with `luofu_crg_pll_recalc_rate`/`luofu_crg_mux_get_parent` in the object/System.map; CONFIG_LUOFU_CRG=y, CONFIG_COMMON_CLK=y; no new Kconfig symbol (config-6.18 re-derivation byte-idempotent `4106877f...`, kernel `.config` byte-identical to the 001-0018 lane); TEXT_OFFSET contract unchanged | SKELETON-SMOKE.md (clock-tree session), target-skeleton/docs/port-notes/clk/SUMMARY.md |
| whole series 0001-0020: prepare and full kernel compile (PIE-datapath lane, 2026-11-18) | 001-020 chain apply RC=0 (0 rejects; the only .orig files are patch 0008's two pre-existing offset files); prepare RC=0 (1,211 patching-file lines); compile RC=0, **0 warnings and 0 errors** under CONFIG_WERROR=y; zImage 3,276,656 B sha256 `dfc7b753d34ad443a76ed3ffe60e77d7e63a28b771546ba0dccc4a40a9515a5a` (build-time dependent); `luofu-pie.o` 76,740 B and `luofu-gmac.o` 45,492 B built; PIE/GEMAC/phylink symbols in System.map; CONFIG_LUOFU_PIE=y, CONFIG_LUOFU_GMAC=y, CONFIG_PHYLINK=y (resolved m -> y), CONFIG_WERROR=y; config delta symbol-identical and byte-idempotent; TEXT_OFFSET contract unchanged | target-skeleton/docs/port-notes/pie/SUMMARY.md sections 4 and 5 |
| whole series 0001-0021: prepare and full kernel compile (LSW-init lane, 2026-11-18) | the 21-patch series applied to pristine 6.18.60 (0 failed hunks, 0 rejects; 0021 has the 6-line Kconfig offset only); prepare RC=0 (1,215 patching lines, 0 rejects); compile RC=0 with CONFIG_WERROR=y, **0 errors and 0 warnings**; zImage 3,279,096 B sha256 `96b927d35e2e6c6be9980c7683de20c20a288a5df58ddf08ed7fbbe9bb1e92d3` (build-time dependent); `luofu-switch.o` built; CONFIG_LUOFU_SWITCH=y; config delta symbol-identical and byte-idempotent (`76aaafc8...`); TEXT_OFFSET contract unchanged | target-skeleton/docs/port-notes/lsw/SUMMARY.md sections 4.1 and 6 |
| whole series 0001-0023: prepare and full kernel compile (net lane, 2026-11-19) | the 23-patch series applied to pristine 6.18.60 with `patch -p1 -N`: 23/23 patches, 90 files patched, 0 failed hunks, 0 .rej/.orig, RC=0; prepare RC=0 (1,223 patching-file lines, no failed hunk); compile RC=0 with CONFIG_WERROR=y, **0 errors and 0 compiler warnings**; zImage 3,281,376 B sha256 `5903db04928e58214a816a5809f186d579857c8e1c5c0e695cc9035bd68e91ca` (build-time dependent); `luofu-switch.o`, `luofu-gmac.o` and `luofu-pie.o` compile under W=1, `luofu_switch_probed`/`luofu_switch_ready` exported and in System.map; `_text = stext = 0xc0608000`, DTEXT_OFFSET=0x00608000; config symbol set identical to the committed one and byte-idempotent (`d1af1b2a9411b5529ddef6d5ab1852059aca594eacb5de7f24adb0e35e87665b`); board DTS (not part of the series) cpp + patched-kernel dtc RC=0, zero warnings, 11,571 B sha256 `7fd33522c89ee06369538fa40f8790d200c68d92fdf2e85995c3ec1fe37a9e05`, dt-validate no diagnostic for the switch/PIE/GEMAC nodes | target-skeleton/docs/port-notes/net/SUMMARY.md sections 2-3 |
| whole series 0001-0024: prepare and full kernel compile (pie-decode lane, 2026-11-19) | the 001-024 chain applies to pristine 6.18.60 with RC=0 (24 patches, 0 failed hunks, 0 `.rej`; the only `.orig` files are the same three pre-existing fuzzy-offset backups of patches 008/021); `make target/linux/prepare` RC=0 (1,228 patching-file lines, patch 024 applied after 023; the five patched files byte-identical to the generated sources); `make target/linux/compile` RC=0 with **0 errors / 0 compiler warnings** under CONFIG_WERROR=y (37 pre-existing modpost MODULE_DESCRIPTION warnings); zImage 3,281,400 B sha256 `f4a736cf2e0ed220c7e99fca1590913504395a2001947b66ccc8f1986e788583`; luofu-pie.o/luofu-gmac.o built, `luofu_pie_rx_register`/`luofu_pie_rx_unregister`/`luofu_pie_armed`/`luofu_pie_probed`/`luofu_pie_xmit`/`luofu_gmac_probe`/`phylink_create` in System.map; TEXT_OFFSET contract unchanged (-DTEXT_OFFSET=0x00608000, `_text = stext = 0xc0608000`); config re-derivation byte-idempotent (kernel .config `4a17f17a...`, target config-6.18 `d1af1b2a...` byte-identical to the 001-023 lane - 024 adds no symbol); the extended GMAC/PIE bindings pass dt_binding_check (repeated RC=0 in the final 001-026 tree; yamllint unavailable, step skipped); checkpatch `-f` 0 errors / 0 warnings / 0 checks on the four files and both YAMLs.  The first delivery of 024 used `== GRO_DROP` and did not compile on 6.18; the results above are from the corrected sha256 `d81a44fb...` | target-skeleton/docs/port-notes/pie-decode/SUMMARY.md sections 3-4 |
| whole series 0001-0025: isolated kernel compile (lsw-egress lane, 2026-11-19) | pristine 6.18.60 copy + patches 001-025 (25 patches; 024 at sha256 `d81a44fb...`, 025 new) applied with **25/25, 0 failed hunks, 0 `.rej`, 0 `.orig`, RC=0`; resulting luofu-switch.c byte-identical to the lane's source; an isolated reflink copy of the compiled OpenWrt luofu kernel tree with 024+025 applied built `make ARCH=arm CROSS_COMPILE=... W=1 -j16 vmlinux` **RC=0**, vmlinux 133,286,956 B sha256 `63648e754d95ac289f43c7954036ec0ab1cc0e18fb91a65efb08503f616a0371`, all three changed drivers rebuilt and W=1 clean; the only warnings are six pre-existing `-Wmissing-include-dirs` notices from the copied build environment's absent `staging_dir/usr/include` shim (none from the changed drivers); checkpatch: 0 errors, one COMMIT_MESSAGE style warning because the source patch is a bare unified diff like every other series patch | target-skeleton/docs/port-notes/lsw-egress/SUMMARY.md section 4 |
| whole series 0001-0023+026: prepare and full kernel compile (mac-nvmem lane, 2026-11-19) | full prepare+rebuild from the pristine tarball: `make target/linux/prepare` RC=0 (1,225 patching-file lines, patch 026 applied through the OpenWrt pipeline) and `make target/linux/compile V=s -j16` **RC=0, 0 errors / 0 compiler warnings** under CONFIG_WERROR=y (1,418 s wall); zImage 3,281,744 B sha256 `8443c8c0c41a31a335188e1e547d6f82f5d33b61d945b4bd770d315eeac83f81`; config contains CONFIG_WERROR=y, CONFIG_MTD=y, CONFIG_NVMEM=y, CONFIG_NVMEM_LAYOUTS=y (026 adds no symbol); luofu-gmac.o rebuilt from the freshly prepared tree; the changed GEMAC binding passes dt_binding_check RC=0; board DTS compiles with zero warnings, 11,996 B sha256 `e9c1649f...`, and dt-validate RC=0 with only the five pre-existing diagnostics (none naming the bdinfo/nvmem wiring); host tests 96/96 and the pre-existing provisioner test 103/103; write-set audit finds no register/MTD write and a read-only partition.  The lane's first 001-026 attempt failed at `luofu-pie.c: 'GRO_DROP' undeclared` in the then-defective 024 (outside this lane); after the pie-decode lane fixed 024 the final fully-clean 001-026 run below supersedes it | target-skeleton/docs/port-notes/mac-nvmem/SUMMARY.md section 4 |
| whole series 0001-0026: fully-clean prepare and full kernel compile (pie-decode lane, 2026-11-19) | a separate **fresh-extraction** 001-026 build: `make target/linux/prepare` **RC=0** (1,233 patching-file lines, 0 `.rej`), `make target/linux/compile` **RC=0 with 0 errors and 0 compiler warnings** under CONFIG_WERROR=y (37 pre-existing modpost MODULE_DESCRIPTION warnings are the whole warning set); zImage **3,282,528 B sha256 `08b7674749a0c155285a89fd35fa2433c2c97ce48ee5a1773cb3541365544c67`**; `_text = stext = 0xc0608000`; the combined 024+025+026 tree also compiled RC=0 with 0 warnings (zImage 3,282,656 B sha256 `346fb1f6...`).  This is the cross-lane build the 26-patch review form asserts; it was made in the pie-decode lane, not re-run by this validation | target-skeleton/docs/port-notes/pie-decode/SUMMARY.md section 3.1 (cross-lane note) |
| dt_binding_check for every new YAML | RC=0 for CRG, watchdog, FMC, MDIO, GMAC, restart, sysctrl, pinctrl, thermal, PCIe, PIE, switch, boot-selector (dtschema 2026.9; yamllint unavailable - that one step skipped in every lane); 0018 adds no binding and 0019 no new YAML file (its CRG YAML extension re-checked RC=0 in the clock-tree lane); the patch-020 (PIE/GMAC), patch-021 (switch), patch-022 (switch), patch-023 (GEMAC), patch-024 (GEMAC/PIE - new required `hisilicon,port`) and patch-026 (GEMAC - nvmem source) binding extensions were re-checked RC=0 in their lanes, with both examples `DTEX`/`DTC [C]` clean (0025 touches no binding) | SKELETON-SMOKE.md sessions 5-12, A/B, SMP, clock-tree, PIE-datapath, LSW-init, net, PIE-decode and MAC-nvmem sessions |
| board DTS (not part of this series) | cpp + patched-kernel dtc RC=0, zero warnings; 10,664 B sha256 `5726f7cd...` without the SMP line, 10,710 B sha256 `bc599a4e...` with the enable-method line (SMP lane), 11,346 B sha256 `a31ab53f...` with the seven CRG fixed clocks and the SMP line (clock-tree lane), 11,430 B sha256 `d3a9dd86...` with the PIE ring tables (PIE-datapath lane), 11,516 B sha256 `43c1e94b...` with the switch windows and port bitmap (LSW-init lane), 11,571 B sha256 `7fd33522...` with the enabled switch/PIE/GMAC nodes and the measured `hisilicon,port` cells (net lane), 11,996 B sha256 `e9c1649f...` with the bdinfo nvmem cell/wiring (mac-nvmem lane); the final integrated 001-026 DTS is 12,076 B sha256 `5386badebc26754e01d5e585bb2632d44583797afc49bcd947f4acb0a35c085b`, cpp+dtc RC=0 with 0 stderr bytes, `fdtget` reads `hisilicon,port` = 8/9/10/11/12 on the five MAC nodes, and dt-validate of the final tree's processed schema is RC=0 with only the five pre-existing baseline diagnostics (SP804 timer, two UARTs), none naming PIE/GEMAC/nvmem | SKELETON-SMOKE.md, A/B, SMP, clock-tree, PIE-datapath, LSW-init, net, PIE-decode and MAC-nvmem sessions |
| kernel config re-derivation | `make kernel_oldconfig` twice: RC=0, byte-identical (sha256 `4106877f...`), 309 symbols identical to the delivered annotated config; the 001-0019 re-derivation is byte-idempotent at the same hash with no new symbol; the 001-0020 delta changes only CONFIG_PHYLINK m -> y; patch 0021 adds no Kconfig symbol and the 001-0021 re-derivation stayed symbol-identical and byte-idempotent (`76aaafc8...`); patches 0022/0023 add no symbol and the 001-0023 symbol set is identical to the committed config with two byte-identical re-runs (`d1af1b2a...`), the only difference from the hand-maintained file being two pre-existing boot-fix artifacts; 0024-0026 add no symbol either: the pie-decode lane's 001-024 re-derivation gives kernel .config `4a17f17a...` and target config-6.18 `d1af1b2a...` byte-identical to the 001-023 lane, the 001-026 fully-clean run repeats it, and the mac-nvmem lane confirms CONFIG_MTD/CONFIG_NVMEM/CONFIG_NVMEM_LAYOUTS were already `y` | SKELETON-SMOKE.md, A/B install, clock-tree, PIE-datapath, LSW-init, net, PIE-decode and MAC-nvmem sessions |
| image recipe (OpenWrt target, not kernel submission scope) | `make world` RC=0; reproducible 6,175,022 B sysupgrade container from our DTB/overlay/kernel; later A/B-session container 6,185,262 B; mocked install tests 58/58 | SKELETON-SMOKE.md image-recipe and A/B sessions |
| any hardware run | none.  No boot, no flash, no UART, no TFTP, no bench tool | all sessions; TARGET-DESIGN.md section 9 "explicitly not met" |

No kernel rebuild was performed for the 0020/0021, 0022/0023 or the
0024/0025/0026 review-form update; the recorded build evidence is the
lanes' results (rows added above; the review form adds commit messages and
commit-ready copies, not source changes).  The earlier 001-0018/001-0019
results are the SMP and clock-tree lanes' records.  Consequence for
reviewers: the series compiles into a real 6.18.60 kernel for this target
and its bindings pass dt_binding_check, but no driver has probed on
silicon, CPU1 has never been released, no clock rate or PLL or mux parent
has been read back, the PIE engine has never been armed, no RX completion
or TX descriptor has been observed, the LSW write campaign has never run
and the bdinfo MAC nvmem read has never executed.  The compile evidence
above is the only build evidence; nothing here claims the image boots.

## 10. Limitations of this validation

1. The pristine tree is kernel.org 6.18.60, while the recorded compile was
   in the OpenWrt-patched tree.  Apply-order and checkpatch results are
   therefore from the strictest (vanilla) baseline; a compile of this
   exact series on vanilla 6.18.60 was not re-run here.
2. checkpatch warns about missing MAINTAINERS/binding-split items by
   design; they are review work, not defects in the code's behaviour.
3. Patch 0008's offsets mean the series is not byte-identical to a
   mainline-generated posting yet; regenerate it before sending.
4. **The SMP release is host-only and therefore unproven.** Patch 0018 is
   the decode of the vendor CPU1 release; it has never executed on our
   kernel, the pen-word consumer, the CRG resume-bit semantics and the
   SCU pre-state are unmeasured (SMP-RE.md sections 7 and 10), and the
   devicetree enable-method is not part of this kernel series (board DTS),
   so the review-form series alone leaves the platform UP.  Posting it is
   gated on the attended S2 bring-up (SMP-RE.md section 8), not on this
   host validation.
5. The series is not bisect-clean until 0014 is folded into 0004 (see
   03-rationale-tree-placement.md section 6).
6. No list delivery, no CI, no stable-tree backport was tested.
7. yamllint was not installed in any lane; that one dt_binding_check lint
   step is unexercised everywhere.  [U]
8. **The CRG clock tree (0019) is decoded, not measured.**  The PLL rate
   equation, field layout, mux parents and gate parents are decoded from
   the vendor hi_clk.ko and the vendor devicetree; the boot-programmed
   control words at 0x198/0x1e0, the 0x90 status bits, the 0x138 mux
   parents and every derived rate have never been read back on this board.
   The driver is read-only by design (no set_rate, no enable/disable,
   set_parent returns -EOPNOTSUPP), so this is a description-accuracy
   question, not a write risk.  The binding now requires seven input
   clocks; the board DTS that provides them is not in this series.
9. **The PIE datapath (0020) is host-compiled only and has never been
   armed.**  The coherent rings, IRQ/NAPI scaffolding and TX producer are
   compiled, but no PIE or GEMAC register has been written by this code,
   the arm gate (kernel command line `luofu_pie.arm=1`) has never been
   passed, and both devicetree nodes stay disabled.  The RX completion
   status/length decode is [U] and no frame is delivered to the stack or
   reaches a wire (the LSW egress map does not exist).  The arm-gated
   write path is the first PIE MMIO write in the project and needs the
   attended, recovery-armed session in port-notes/pie/SUMMARY.md
   section 6.
10. **The LSW baseline probe (0021) is read-only and its baseline is one
    measured boot.**  The driver never writes a register, enables no
    clock, drives no reset and always refuses probe; the 30 baseline words
    and 384 qid-map words are the measured stock-vendor state of
    2026-11-18, so the checks are fail-closed by construction rather than
    a general model.  A second boot/unit inventory is owed, and the
    attended W2-W6 write experiments have not run
    (port-notes/lsw/SUMMARY.md section 5, LSW-SPEC.md section 12.3).
11. **The gated LSW write path (0022) has never executed.**  The default
    probe path is the 0021 read-only code; the W3 power step and the
    W4/W5 qid-map write set require the module parameters
    `luofu_lsw.arm=1` / `luofu_lsw.qidmap=1`, which have never been
    passed.  The pre-write conformance gate, the readback verification and
    the restore path are reviewed code only: no clock, reset or switch
    register has been written by this driver, no readback has been
    observed, and the W3 safety (powering the block from our own boot) and
    the W4/W5 effect are [U].  A refusal because the block state is not
    the measured vendor state is the designed fail-closed outcome, not a
    bug.
12. **The GEMAC netdev readiness gate (0023) has never registered a
    netdev.**  Registration requires the PIE arm gate and both LSW gates
    in one attended boot; that combination has never run.  The
    `PHYLINK_NETDEV` carrier fix, the devicetree MAC-address source and
    the random fallback are host-compiled only, the TX-to-egress mapping is
    still [U], and no frame has been delivered or proven to leave a port.
13. **The PIE completion/TX decode (0024) has never been observed.**  The
    RX completion field positions, the summary contract and the normal
    non-TSO TX descriptor byte image are a direct transcription of the
    vendor v250 disassembly, and they are [V] as code shapes - but no
    completion or descriptor has been accepted by the engine, the live
    length/status/port values and the tag-class effects are unobserved,
    the two RX flag classes are semantically [U], the ring-index reading of
    the pointer words is [I], and the LSW-side egress queue selection is
    still [U].  The attended RX/TX checks are in
    `target-skeleton/docs/port-notes/pie-decode/SUMMARY.md` section 6.
14. **The LSW W4 egress stage (0025) has never executed.**  The
    `luofu_lsw.egress=1` gate (which requires `luofu_lsw.arm=1`) has never
    been set, so the pre-write conformance gate, the nine R1/R3/R5 writes,
    the derived readback expectations and the restore path are reviewed
    code only; the R1/R3/R5 field semantics, the EQM indirect tables, the
    classifier/L2/VLAN formats and the per-frame egress selection remain
    [U], and the readiness tightening means a boot with only
    `arm=1 qidmap=1` now refuses after verifying the qid maps.  The
    attended sequence is in
    `target-skeleton/docs/port-notes/lsw-egress/SUMMARY.md` section 7.
15. **The bdinfo MAC nvmem source (0026) has never read factory data.**
    The MTD nvmem provider is mainline read-only/root-only and the
    partition is marked read-only, but no boot has reached the read path;
    whether the provider registers before the GEMAC probe (the
    `-EPROBE_DEFER` branch), whether our FMC/MTD stack creates the
    `bdinfo` partition with the expected label/size, whether the hardcoded
    `+0xde00` offset is the live copy and whether the userspace `macaddr`
    application still lands are all [U].  The `mac-base` cell parsing is
    an OpenWrt-carried backport, not vanilla 6.18.60; if those backports
    ever change, the WAN +1 offset silently stops being applied.

## 11. Reproduction

    # from the repository root
    opensource/upstream/series-6.18/tools/run-validation.sh \
        /path/to/linux-6.18.60.tar.xz /tmp/luofu-series-validation

or, reusing an already extracted 6.18.60 tree:

    opensource/upstream/series-6.18/tools/run-validation.sh --use-tree \
        /path/to/linux-6.18.60 /tmp/luofu-series-validation

The script extracts/copies the tree, applies the series with patch(1) and
git am, checks tree equality, runs checkpatch in both modes, writes logs
to <workdir>/logs/, and exits non-zero on the first failure.  Regenerating
the series itself (after editing a commit message) is:

    cd opensource/upstream/series-6.18
    python3 tools/gen-series.py          # rewrite series/ + 01-commit-messages.md
    python3 tools/gen-series.py --check  # verify no drift

## 12. Evidence index for this directory

`validation/` contains the raw logs of the final run:

- `patch-apply.log` - 26 patch(1) applications with RC lines and the
  three offsets;
- `git-am.log`, `git-am-summary.txt`, `git-log.txt`, `git-status.txt`,
  `git-diffstat.txt` - git am application and resulting 26 commits
  (`git-log.txt` keeps the script's last 20 oneline entries, so the final
  run's file starts at commit 7; the full subject list is in section 4);
- `tarball.txt` - the kernel tarball sha256 checked at the start of the
  run (the host download path is scrubbed to `<local-download-cache>`);
- `tree-equivalence.txt`, `tree-diff.log` - equality of the two trees;
- `checkpatch-default.log`, `checkpatch-default-summary.txt`,
  `checkpatch-strict.log`, `checkpatch-strict-summary.txt`,
  `checkpatch-summary.txt`, `checkpatch-version.txt` - checkpatch runs;
- `offsets.txt`, `version.txt`, `sha256sums.txt` - offsets, kernel version
  and all hashes (26 series files + 26 source patches + the tarball);
- `validation/` also records the kernel tarball sha256 in
  `sha256sums.txt`; the tarball itself is not copied into the repository.

Host-specific absolute paths in the committed logs were replaced by
`<scratch>`/`<series>`; no command, result or hash depends on them.

The full run also produced `patch-tree/` and `amtree/` (two ~1.4 GB kernel
trees) inside the gitignored scratch directory; they are disposable.

## 13. Selector-correction re-validation (2026-11-18, shared task-31)

The A/B selector driver (0017) and the target's base-files were corrected
against the local evidence reconstruction `opensource/docs/SELECTOR-0x21.md`:
0x21 is the project's bench handover value and not a vendor value; the
bootloader selects the pair from its env `bootflag` and the SYSCTRL cell
is its record; and the store is now the loader-style low-byte
read-modify-write (upper 24 bits preserved) with a whole-cell read-back.
Because the source patch changed, the series was regenerated and every check
in this document was re-run; this run superseded the earlier 17-patch
record for the 0017 correction.  The apply/checkpatch numbers quoted below
are that 17-patch run; section 14 is the 18-patch run, section 15 the
19-patch run, section 16 the 21-patch run and section 17 the final
23-patch run.  (Build/binding/DTS/config results here remain current.)  [V]

- series 0017 sha256
  `c58107a58f0618956fd5f73ec36c41bd89a0443e1167869f783a4a975ee37566`
  (the hash changed from the 17-patch run `1bac7bdd...` only because the
  `[PATCH NN/17]` subject denominator became `NN/18` in the final
  regeneration; the diff body and the source patch sha256
  `c991aaa50419f4b6ba0c9a37018a682c0a7a5afc66d43c611c947af25cce0f1d` are
  unchanged); commit message rewritten; `tools/gen-series.py --check`
  clean.  [V]
- sequential patch(1): 17/17 RC=0; git am: 17/17 RC=0; resulting trees
  identical; checkpatch default and strict: 0 errors / 46 warnings (0017
  still 3 - the MAINTAINERS and binding-split review items).  [V]
- isolated kernel clone (a reflink copy of the A/B-install lane's clone):
  `make target/linux/prepare V=s` RC=0 (1,198 patching lines, no
  `.rej`/`.orig` in the kernel tree); `make target/linux/compile V=s
  -j16` RC=0, **0 warnings and 0 errors** under `CONFIG_WERROR=y`;
  zImage 3,265,056 B sha256
  `5b417ce976d8bc7fb90f34056e3a3da02f271f1613fb7945ec54d99639839bb1`;
  `CONFIG_LUOFU_SELECTOR=y` built in; `_text = stext = 0xc0608000` and
  `DTEXT_OFFSET=0x00608000` (TEXT_OFFSET contract unchanged).  [V]
- boot-selector YAML `dt_binding_check` RC=0; board DTS cpp + kernel dtc
  RC=0 with zero warnings (DTB 10,664 B sha256 `5726f7cd...`, unchanged
  because only comments in the DTS source change, delivered via the incoming
  shared-doc patch); `dt-validate` RC=0 and no boot-selector diagnostic.  [V]
- config canonical re-derivation, two runs: RC=0/RC=0, byte-identical
  (`4106877fdb6dad7ee9d5d2895ed6eb878da0c6a70ff4067d664be3da380a2a1f`),
  309/309 symbols identical to the delivered delta.  [V]
- checkpatch file-mode: 0 errors / 0 warnings on the corrected driver, YAML
  and ABI doc.  [V]
- mocked sysupgrade harness (install path + boot-time recorder): 94/94
  fixture assertions and 100/100 with the real 6,185,262 B container
  (sha256 `e869f105...`).  [V]
- image build in a second isolated clone with the corrected target and the
  recorder: `make world -j16` RC=0 (0 warnings, 0 errors) produced a
  6,185,262 B container sha256
  `362ca4ece4df2b77b0e527ad5d948bbd997201ccb3bf6e2518d5ddaccbb59899`;
  the rootfs carries `/etc/init.d/luofu_record_pair` (mode 0755, byte-identical
  to the repository file) and the enabled `/etc/rc.d/S96luofu_record_pair`
  symlink; `tools/luofu-image.py check-container` PASS; the mocked harness
  passes 100/100 against this newly built container.  [V]
- the boot-time pair recorder (target base-files, not this kernel series) is
  enabled in the built rootfs and behaviourally covered by the mocked tests;
  it has never run on hardware.  [V]/[U]

Everything hardware-related remains [U]: no boot, no flash, no UART, no
device.  The env re-stamp, the cell's upper 24 bits and the first boot of a
written pair still need the attended A/B validation.

## 14. Final 18-patch re-validation (2026-11-18, shared task-34)

The SMP bring-up patch 018 was added to the review form: its source patch
`opensource/target-skeleton/target/linux/hisilicon/patches-6.18/018-arm-mach-hisilicon-smp.patch`
(sha256 `5509ca597852143a22040d8421cd794397f8f85fee841d611de68e53cca5e00b`)
is included **unchanged**, `commit-messages/0018-arm-mach-hisilicon-smp.txt`
was written, `tools/gen-series.py` learned the new series entry and group,
and the series/ files plus 01-commit-messages.md were regenerated.  The
only byte change to series files 0001-0017 is the subject denominator
`[PATCH NN/17]` -> `[PATCH NN/18]`; their diff bodies and their source
patches are unchanged.  No source patch, target-skeleton file or shared doc
was edited.  [V]

Commands (run from `opensource/upstream/series-6.18`; host paths
scrubbed):

    python3 tools/gen-series.py
    python3 tools/gen-series.py --check        # series up to date (18 patches), RC=0
    tools/run-validation.sh /path/to/linux-6.18.60.tar.xz <scratch>/upstream-validation

The tarball was hash-checked at the start of the run
(`3c2f44ef6acc021a7ad444d9a2e6ec1ef488ff09368793d0004a6080f69d621e`)
and the extracted tree reports 6.18.60.  The script exited 0
("PASS: all validation steps completed").  [V]

| check | result |
| --- | --- |
| sequential patch(1) | **18/18 RC=0**, 69 "patching file" events, 0 failed/reversed hunks, 0 `.rej`; patch 0018 is the 18th and applies its four files cleanly |
| offsets/fuzz | 2 hunks with offset (both patch 0008: `Kconfig` -75, `Makefile` -12), 0 with fuzz - unchanged from the 17-patch run |
| sequential git am | **18/18 RC=0**, clean work tree; 18 commits with the expected subjects including `0018 ARM: mach-hisilicon: add Hi5671Y SMP bring-up support` |
| combined diff | `60 files changed, 6424 insertions(+), 4 deletions(-)`; 34 files added, 26 modified; patch 0018 alone is 4 files / +169 / -8 |
| tree equivalence | `diff -r --brief --exclude=.git` RC=0, no output: the patch(1) and git am trees are identical |
| checkpatch default and strict | 0 errors, **47 warnings** (46 previous + 1 new MAINTAINERS warning in 0018), 4 strict CHECKs (0004 x2, 0016 x2); patch 0018 alone: 0 errors, 1 warning, 0 CHECKs, 189 lines |
| hashes | `sha256sum -c validation/sha256sums.txt`: 36/36 OK (18 series + 18 source patches); series 0018 `b4268e65d5e3d7ad4aa7bc2c9a733234649484b904041b46d77c92f621091e75`, source 0018 `5509ca59...`; tarball hash recorded in the same file |
| kernel build evidence | not re-run here (no rebuild needed): the SMP lane's recorded 001-0018 result is prepare RC=0 (1,202 patching lines), compile RC=0 with zImage 3,264,472 B sha256 `ae59d998...`, platsmp.o built, config re-derivation byte-idempotent; see section 9 and `target-skeleton/docs/port-notes/smp/SUMMARY.md` [V] |
| hardware | **none**.  No boot, no CPU1 release, no UART/TFTP/flash, no device.  The SMP release stays [U] until the attended S2 bring-up. |

The raw logs for this run are the refreshed files under `validation/`
(scrubbed of host-specific paths); `validation/sha256sums.txt` was
regenerated and re-verified.  [V]

This run is superseded by section 15: when 0019 was added, every
0001-0018 series file changed again only in the subject denominator
(`NN/18` -> `NN/19`) with unchanged diff bodies and source patches, and
the series hashes quoted in this section are the 18-patch form.

## 15. Final 19-patch re-validation (2026-11-18, shared task-37)

Patch 0019 (the CRG clock-tree extension) was added to the review form: its
source patch
`opensource/target-skeleton/target/linux/hisilicon/patches-6.18/019-arm-clk-luofu-clock-tree.patch`
(sha256 `9d86498b405e43cc05b77b46b5ce74d4dfa5256a3dd6f444690d85e0cbc0513c`)
is included **unchanged**,
`commit-messages/0019-arm-clk-luofu-clock-tree.txt` was written,
`tools/gen-series.py` learned the new series entry and group, and the
series/ files plus 01-commit-messages.md were regenerated.  The only byte
change to series files 0001-0018 is the subject denominator
`[PATCH NN/18]` -> `[PATCH NN/19]`; their diff bodies and their source
patches are unchanged.  No source patch, target-skeleton file or shared doc
was edited.  [V]

Commands (run from `opensource/upstream/series-6.18`; host paths
scrubbed):

    python3 tools/gen-series.py
    python3 tools/gen-series.py --check        # series up to date (19 patches), RC=0
    tools/run-validation.sh /path/to/linux-6.18.60.tar.xz <scratch>/upstream-validation

The tarball was hash-checked at the start of the run
(`3c2f44ef6acc021a7ad444d9a2e6ec1ef488ff09368793d0004a6080f69d621e`)
and the extracted tree reports 6.18.60.  The script exited 0
("PASS: all validation steps completed").  [V]

| check | result |
| --- | --- |
| sequential patch(1) | **19/19 RC=0**, 72 "patching file" events, 0 failed/reversed hunks, 0 `.rej`; patch 0019 is the 19th and applies its three files cleanly (CRG YAML, crg-luofu.c, clock-ID header) |
| offsets/fuzz | 2 hunks with offset (both patch 0008: `Kconfig` -75, `Makefile` -12), 0 with fuzz - unchanged from the 18-patch run; patch 0019 has no offset |
| sequential git am | **19/19 RC=0**, clean work tree; 19 commits with the expected subjects including `0019 clk: hisilicon: add the Luofu CRG clock tree` |
| combined diff | `60 files changed, 7025 insertions(+), 4 deletions(-)`; still 34 files added, 26 modified; patch 0019 alone is 3 files / +697 / -96 (all 96 deleted lines were added by earlier series patches, so the combined file counts are unchanged) |
| tree equivalence | `diff -r --brief --exclude=.git` RC=0, no output: the patch(1) and git am trees are identical |
| checkpatch default and strict | 0 errors, **49 warnings** (47 previous + 2 new binding-split warnings in 0019), 6 strict CHECKs (0004 x2, 0016 x2, 0019 x2); patch 0019 alone: 0 errors, 2 warnings (both `DT binding docs ... separate patch`), 2 CHECKs (`spinlock_t definition without comment` on the two struct fields it re-adds), 931 lines |
| hashes | `sha256sum -c validation/sha256sums.txt`: 38/38 OK (19 series + 19 source patches); series 0019 `9d9a89799f6398cc61c8e2bc4e23aa53c723c7d31ba18d2bb00fe4b76fe0ea5d`, source 0019 `9d86498b...`; tarball hash recorded in the same file and in `validation/tarball.txt` |
| kernel build evidence | not re-run here (no rebuild needed): the clock-tree lane's recorded 001-0019 result is prepare RC=0 (patch 019 applied, no rej/orig), compile RC=0 with 0 warnings/0 errors under CONFIG_WERROR=y, zImage 3,264,560 B sha256 `4456b0ec...`, `crg-luofu.o` built, no new config symbol (config re-derivation byte-idempotent), TEXT_OFFSET unchanged; see section 9 and `target-skeleton/docs/port-notes/clk/SUMMARY.md` [V] |
| hardware | **none**.  No boot, no clock/PLL/mux readback, no UART/TFTP/flash, no device.  The decoded clock-tree values stay [U] until the attended read-only readback. |

The raw logs for this run are the refreshed files under `validation/`
(scrubbed of host-specific paths); `validation/sha256sums.txt` was
regenerated and re-verified.  [V]

This run is superseded by section 16: when 0020/0021 were added, every
0001-0019 series file changed again only in the subject denominator
(`NN/19` -> `NN/21`) with unchanged diff bodies and source patches, and
the series hashes quoted in this section are the 19-patch form.

## 16. Final 21-patch re-validation (2026-11-18, shared task-48)

Patches 0020 (PIE datapath + GEMAC front end) and 0021 (LSW read-only
baseline probe) were added to the review form: their source patches
`opensource/target-skeleton/target/linux/hisilicon/patches-6.18/020-net-pie-datapath-luofu.patch`
(sha256 `806a113c9dc581ccb3d9248f1298f4cf8a48e1645228b525b1a4853f70bfa6e8`)
and `.../021-net-lsw-init-luofu.patch` (sha256
`de69296d80f2419b574d3af4ec4a8b83c877a711d278fc71350d14a231fe307e`)
are included **unchanged**, `commit-messages/0020-net-pie-datapath-luofu.txt`
and `commit-messages/0021-net-lsw-init-luofu.txt` were written,
`tools/gen-series.py` learned the two series entries and their statuses
(both in the "RFC / partial drafts, do not merge" group) and extended its
status legend, and the series/ files plus 01-commit-messages.md were
regenerated.  The only byte change to series files 0001-0019 is the subject
denominator `[PATCH NN/19]` -> `[PATCH NN/21]`; their diff bodies and their
source patches are unchanged.  No source patch, target-skeleton file or
shared doc was edited.  [V]

Commands (run from `opensource/upstream/series-6.18`; host paths
scrubbed):

    python3 tools/gen-series.py
    python3 tools/gen-series.py --check        # series up to date (21 patches), RC=0
    tools/run-validation.sh /path/to/linux-6.18.60.tar.xz <scratch>/upstream-validation

The tarball was hash-checked at the start of the run
(`3c2f44ef6acc021a7ad444d9a2e6ec1ef488ff09368793d0004a6080f69d621e`)
and the extracted tree reports 6.18.60.  The script exited 0
("PASS: all validation steps completed"), and the committed logs,
`validation/sha256sums.txt` and `validation/tarball.txt` were refreshed
from that run (host paths scrubbed to `<scratch>`/`<series>`/
`<local-download-cache>`).  [V]

| check | result |
| --- | --- |
| sequential patch(1) | **21/21 RC=0**, 82 "patching file" events, 0 failed/reversed hunks, 0 `.rej`; patch 0020 is the 20th and applies its six files cleanly; patch 0021 is the 21st and applies its four files cleanly (the only diagnostic is the 6-line Kconfig offset, because 0020 edits the same file first) |
| offsets/fuzz | 3 hunks with offset, 0 with fuzz: patch 0008 `drivers/net/phy/Kconfig` -75 and `drivers/net/phy/Makefile` -12 (pre-existing, unchanged), patch 0021 `drivers/net/ethernet/hisilicon/Kconfig` +6 (new) |
| sequential git am | **21/21 RC=0**, clean work tree; 21 commits with the expected subjects including `0020 net: ethernet: hisilicon: add the Luofu PIE datapath and GEMAC front end` and `0021 net: ethernet: hisilicon: add the Luofu LSW read-only baseline probe` |
| combined diff | `62 files changed, 8818 insertions(+), 4 deletions(-)`; 36 files added, 26 modified; patch 0020 alone is 6 files / +1443 / -393, patch 0021 alone is 4 files / +966 / -223 |
| tree equivalence | `diff -r --brief --exclude=.git` RC=0, no output: the patch(1) and git am trees are identical |
| checkpatch default and strict | 0 errors, **53 warnings** (49 previous + 2 per new patch: one MAINTAINERS and one binding-split warning each), 6 strict CHECKs (0004 x2, 0016 x2, 0019 x2; 0020/0021 add none); patch 0020 alone: 0 errors, 2 warnings, 0 CHECKs, 2111 lines; patch 0021 alone: 0 errors, 2 warnings, 0 CHECKs, 1456 lines |
| hashes | `sha256sum -c validation/sha256sums.txt`: 42/42 OK (21 series + 21 source patches); series 0020 `5f3e1e52c9a5fd8fa73ee3fc678b7116deef568d4eb619db52edfc3ce36f11f6`, series 0021 `7ed09990b2261716a1cf74ae48eec537168d07314d0303cfada15ff8b1604064`; source 0020 `806a113c...`, source 0021 `de69296d...`; tarball hash recorded in the same file and in `validation/tarball.txt` |
| kernel build evidence | not re-run here (no rebuild needed): the PIE-datapath lane's recorded 001-0020 result and the LSW-init lane's recorded 001-0021 result are both prepare RC=0 / compile RC=0 with **0 warnings and 0 errors** under CONFIG_WERROR=y, zImages 3,276,656 B sha256 `dfc7b753...` and 3,279,096 B sha256 `96b927d3...`, with the new objects built, the TEXT_OFFSET contract unchanged and the config re-derivations symbol-identical/byte-idempotent; see section 9 and the two port-notes summaries [V] |
| hardware | **none**.  No boot, no PIE arm (the arm path has never executed), no LSW W2-W6 write, no UART/TFTP/flash, no device.  RX completion decode and every PIE/LSW write effect remain [U]. |

The 53 warnings are the 49-warning 19-patch set plus the two expected
per-patch review items for 0020 and 0021: each adds one new header file
(`luofu-pie.h`, `luofu-switch-regs.h`, the MAINTAINERS warning) and
carries a binding hunk in the same patch (the binding-split warning).
The six strict CHECKs are unchanged.

The per-patch insertion/deletion counts above are taken from the `git am`
commit diff.  The diffstat trailer embedded in each generated patch is
computed from the patch text by `git apply --stat` and counts +1434/-384
for 0020 and +963/-220 for 0021 instead: git aligns the rewritten
comment/context blocks differently when it diffs the resulting tree, so
the two views differ by 9/9 and 3/3 lines without any difference in the
applied content: the patch(1) and git am trees are identical (section 5
and section 16).

The apply, git-am and checkpatch numbers above are the committed record;
sections 2-6 were updated to the same 21-patch form, and sections 13-15
keep the dated 17/18/19-patch history.

This run is superseded by section 17: when 0022/0023 were added, every
0001-0021 series file changed again only in the subject denominator
(`NN/21` -> `NN/23`) and in the generator's Date header (moved from the
2026-11-18 placeholder to 2026-11-19), with unchanged diff bodies and
source patches; the hashes quoted above are the 21-patch form.

## 17. Final 23-patch re-validation (2026-11-19, shared task-54)

Patches 0022 (gated LSW W3/W4/W5 write path) and 0023 (GEMAC netdev
readiness gate) were added to the review form: their source patches
`opensource/target-skeleton/target/linux/hisilicon/patches-6.18/022-net-lsw-qidmap-write-luofu.patch`
(sha256 `33ab13647791b1a0dab5edf151d8eb5a50304f1d8f2690f9f799862ad04fde3e`)
and `.../023-net-gmac-netdev-connect-luofu.patch` (sha256
`bf5fb54b663d72b62f92c873c640aaee21eb2496efeee0d06d13153dcc35d0f1`)
are included **unchanged**, `commit-messages/0022-net-lsw-qidmap-write-luofu.txt`
and `commit-messages/0023-net-gmac-netdev-connect-luofu.txt` were
written, `tools/gen-series.py` learned the two series entries, their
statuses (both in the "RFC / partial drafts, do not merge" group) and two
status-legend entries, its Date placeholder moved to the 2026-11-19
generation date, and the series/ files plus 01-commit-messages.md were
regenerated.  Every 0001-0021 series file changed again only in the
subject denominator (`[PATCH NN/21]` -> `[PATCH NN/23]`) and in the
Date header; their diff bodies and their source patches are unchanged.  No
source patch, target-skeleton file or shared doc was edited.  [V]

Commands (run from `opensource/upstream/series-6.18`; host paths
scrubbed):

    python3 tools/gen-series.py
    python3 tools/gen-series.py --check        # series up to date (23 patches), RC=0
    tools/run-validation.sh /path/to/linux-6.18.60.tar.xz <scratch>/upstream-validation

The tarball was hash-checked at the start of the run
(`3c2f44ef6acc021a7ad444d9a2e6ec1ef488ff09368793d0004a6080f69d621e`)
and the extracted tree reports 6.18.60.  The script exited 0
("PASS: all validation steps completed"), and the committed logs,
`validation/sha256sums.txt` and `validation/tarball.txt` were refreshed
from that run (host paths scrubbed to `<scratch>`/`<series>`/
`<local-download-cache>`).  [V]

| check | result |
| --- | --- |
| sequential patch(1) | **23/23 RC=0**, 90 "patching file" events, 0 failed/reversed hunks, 0 `.rej`; patch 0022 is the 22nd and applies its five files cleanly (the ethernet Kconfig, the new luofu-switch.h, luofu-switch.c, luofu-switch-regs.h and the switch YAML); patch 0023 is the 23rd and applies its three files cleanly (the same Kconfig, luofu-gmac.c and the GEMAC YAML) |
| offsets/fuzz | 3 hunks with offset, 0 with fuzz: patch 0008 `drivers/net/phy/Kconfig` -75 and `drivers/net/phy/Makefile` -12 (pre-existing), patch 0021 `drivers/net/ethernet/hisilicon/Kconfig` +6 (from the 21-patch run); patches 0022 and 0023 have no offset and there is no fuzz anywhere |
| sequential git am | **23/23 RC=0**, clean work tree; 23 commits with the expected subjects including `0022 net: ethernet: hisilicon: add the gated Luofu LSW write path` and `0023 net: ethernet: hisilicon: gate the Luofu GEMAC netdev on the LSW egress map` |
| combined diff | `63 files changed, 9497 insertions(+), 4 deletions(-)`; 37 files added, 26 modified; patch 0022 alone is 5 files / +737 / -119, patch 0023 alone is 3 files / +82 / -21 |
| tree equivalence | `diff -r --brief --exclude=.git` RC=0, no output: the patch(1) and git am trees are identical |
| checkpatch default and strict | 0 errors, **56 warnings** (53 previous + 2 in 0022 + 1 in 0023), 6 strict CHECKs (0004 x2, 0016 x2, 0019 x2; 0022/0023 add none); patch 0022 alone: 0 errors, 2 warnings (MAINTAINERS for the new luofu-switch.h, binding split for the switch YAML), 0 CHECKs, 1051 lines; patch 0023 alone: 0 errors, 1 warning (binding split for the GEMAC YAML; it adds no file), 0 CHECKs, 178 lines |
| hashes | `sha256sum -c validation/sha256sums.txt`: 46/46 OK (23 series + 23 source patches); series 0022 `955f85edb4289737fc28f9081ec3d130317c11506af8f6dc1e454b47e88e8602`, series 0023 `5da6e5fa1fab8d2bd9d1fe161a00b29a4e8baba744799af1e0cd54904fdccb49`; source 0022 `33ab1364...`, source 0023 `bf5fb54b...`; tarball hash recorded in the same file and in `validation/tarball.txt` |
| kernel build evidence | not re-run here (no rebuild needed): the net lane's recorded 001-0023 result is patch(1) 23/23 with 90 files patched and 0 rejects, prepare RC=0 (1,223 patching-file lines, no rejected hunk) and compile RC=0 with **0 warnings and 0 errors** under CONFIG_WERROR=y, zImage 3,281,376 B sha256 `5903db04928e58214a816a5809f186d579857c8e1c5c0e695cc9035bd68e91ca`; `luofu-switch.o`/`luofu-gmac.o`/`luofu-pie.o` built, `luofu_switch_probed`/`luofu_switch_ready` exported and in System.map, TEXT_OFFSET contract unchanged, config symbol-identical/byte-idempotent, binding and board-DTS checks clean; see section 9 and `target-skeleton/docs/port-notes/net/SUMMARY.md` [V] |
| hardware | **none**.  No boot, no PIE arm, no LSW W3 power step or W4/W5 qid-map write (no gate has ever been set), no readback/restore execution, no netdev registration, no UART/TFTP/flash, no device.  Every PIE/LSW write effect, the W3 safety and the GEMAC netdev carrier behaviour remain [U]. |

The 3 new warnings are the expected per-patch review items: 0022 adds one
new header (`luofu-switch.h`, the MAINTAINERS warning) and edits the
switch binding (the binding-split warning); 0023 edits the GEMAC binding
(binding split) and adds no file, so it has that one warning.  The six
strict CHECKs are unchanged.

This run is superseded by section 18: when 0024/0025/0026 were added,
every 0001-0023 series file changed again only in the subject denominator
(`NN/23` -> `NN/26`), with unchanged diff bodies, source patches and Date
header; the hashes quoted above are the 23-patch form.

## 18. Final 26-patch re-validation (2026-11-19, shared task-59)

Patches 0024 (PIE RX completion decode + TX descriptor), 0025 (gated LSW
W4 egress/init write stage) and 0026 (bdinfo-MAC nvmem GEMAC source) were
added to the review form: their source patches
`opensource/target-skeleton/target/linux/hisilicon/patches-6.18/024-net-pie-completion-decode-luofu.patch`
(sha256 `d81a44fb7c004e66d9c686d0d38ee5cccdf52e8ba6f9e454a92f091352ae36f1`),
`.../025-net-lsw-egress-luofu.patch` (sha256
`0fd8b1eafd701703c785d087f864d27142335ee335c60517e390a21773e39ce7`) and
`.../026-net-gmac-bdinfo-mac-nvmem.patch` (sha256
`f979ea9ba4ab0a6789514a3b373e66c909fc316993ec340e6d90a94d2db033b3`)
are included **unchanged**, `commit-messages/0024-net-pie-completion-decode-luofu.txt`,
`commit-messages/0025-net-lsw-egress-luofu.txt` and
`commit-messages/0026-net-gmac-bdinfo-mac-nvmem.txt` were written,
`tools/gen-series.py` learned the three series entries, their statuses
(all in the "RFC / partial drafts, do not merge" group) and three
status-legend entries, and the series/ files plus 01-commit-messages.md
were regenerated.  Every 0001-0023 series file changed again only in the
subject denominator (`[PATCH NN/23]` -> `[PATCH NN/26]`); their diff
bodies, source patches and the generator Date header are unchanged.  No
source patch, target-skeleton file or shared doc was edited.  [V]

Commands (run from `opensource/upstream/series-6.18`; host paths
scrubbed):

    python3 tools/gen-series.py
    python3 tools/gen-series.py --check        # series up to date (26 patches), RC=0
    tools/run-validation.sh /path/to/linux-6.18.60.tar.xz <scratch>/upstream-validation

The tarball was hash-checked at the start of the run
(`3c2f44ef6acc021a7ad444d9a2e6ec1ef488ff09368793d0004a6080f69d621e`)
and the extracted tree reports 6.18.60.  The script exited 0
("PASS: all validation steps completed"), and the committed logs,
`validation/sha256sums.txt` and `validation/tarball.txt` were refreshed
from that run (host paths scrubbed to `<scratch>`/`<series>`/
`<local-download-cache>`).  [V]

| check | result |
| --- | --- |
| sequential patch(1) | **26/26 RC=0**, 100 "patching file" events, 0 failed/reversed hunks, 0 `.rej`; patch 0024 is the 24th and applies its five files cleanly (luofu-pie.c, luofu-pie.h, luofu-gmac.c and the GEMAC/PIE YAMLs); patch 0025 is the 25th and applies its three files cleanly (the ethernet Kconfig help, luofu-switch-regs.h and luofu-switch.c); patch 0026 is the 26th and applies its two files cleanly (luofu-gmac.c and the GEMAC YAML) |
| offsets/fuzz | 3 hunks with offset, 0 with fuzz: patch 0008 `drivers/net/phy/Kconfig` -75 and `drivers/net/phy/Makefile` -12 (pre-existing, unchanged), patch 0021 `drivers/net/ethernet/hisilicon/Kconfig` +6 (from the 21-patch run); patches 0022-0026 have no offset.  GNU patch created the same three `.orig` backups (removed before the tree comparison) and no `.rej` |
| sequential git am | **26/26 RC=0**, clean work tree; 26 commits with the expected subjects including `0024 net: ethernet: hisilicon: decode Luofu PIE RX completions and TX descriptors`, `0025 net: ethernet: hisilicon: add the gated Luofu LSW egress write stage` and `0026 net: ethernet: hisilicon: use the bdinfo MAC in the Luofu GEMAC netdev` |
| combined diff | `63 files changed, 10276 insertions(+), 4 deletions(-)`; 37 files added, 26 modified (0024/0025/0026 add no file); patch 0024 alone is 5 files / +503 / -136, patch 0025 is 3 files / +425 / -42, patch 0026 is 2 files / +44 / -15 |
| tree equivalence | `diff -r --brief --exclude=.git` RC=0, no output: the patch(1) and git am trees are identical |
| checkpatch default and strict | 0 errors, **58 warnings** (56 previous + 1 in 0024 + 1 in 0026; 0025 adds none), 6 strict CHECKs (0004 x2, 0016 x2, 0019 x2; 0024-0026 add none); patch 0024 alone: 0 errors, 1 warning (binding split; it adds no file), 0 CHECKs, 951 lines; patch 0025 alone: 0 errors, 0 warnings, 0 CHECKs, 623 lines; patch 0026 alone: 0 errors, 1 warning (binding split), 0 CHECKs, 89 lines |
| hashes | `sha256sum -c validation/sha256sums.txt`: **52/52 OK** (26 series + 26 source patches); series 0024 `5e93d7200543407841c201a4f6bc8decc664dce5680041f384b31ad44d6271b8`, series 0025 `507ce72495c09d104b0ad63ebac44ecf20a94a36e25f81b7739802f8fa005a00`, series 0026 `099d7253f50c50ad18bce642a2d52fca7af37c9b1c7ac356038eafe3c7aa26df`; source 0024 `d81a44fb...`, source 0025 `0fd8b1ea...`, source 0026 `f979ea9b...`; tarball hash recorded in the same file and in `validation/tarball.txt` |
| kernel build evidence | not re-run here (no rebuild needed): the pie-decode lane's recorded fully-clean 001-026 build on a fresh kernel extraction is prepare RC=0 (1,233 patching-file lines, 0 `.rej`) and compile RC=0 with **0 errors and 0 compiler warnings** under CONFIG_WERROR=y (37 pre-existing modpost MODULE_DESCRIPTION warnings), zImage **3,282,528 B sha256 `08b7674749a0c155285a89fd35fa2433c2c97ce48ee5a1773cb3541365544c67`**, `_text = stext = 0xc0608000`; its 001-024 build is RC=0/0 warnings (zImage 3,281,400 B sha256 `f4a736cf...`) and the 001-026 config re-derivation stays byte-identical to the committed target config-6.18 at `d1af1b2a...` (0024-0026 add no Kconfig symbol).  The lsw-egress lane compiled 024+025 (vmlinux 133,286,956 B sha256 `63648e75...`, W=1 clean changed drivers) and the mac-nvmem lane compiled 001-023+026 (zImage 3,281,744 B sha256 `8443c8c0...`, 0 warnings, binding/DTS/host-test clean); see section 9 and the three port-notes summaries [V] |
| hardware | **none**.  No boot, no PIE arm, no RX completion or TX descriptor observed by the engine, no LSW W3 power step or W4/W5 write (no gate has ever been set), no readback/restore execution, no netdev registration, no bdinfo nvmem read, no UART/TFTP/flash, no device.  Every PIE/LSW write effect, the W4 effect and the MAC-source read path remain [U]. |

The 2 new warnings are the expected per-patch review items: 0024 extends
the existing GEMAC/PIE YAML bindings (binding split) and adds no file, and
0026 extends the existing GEMAC YAML (binding split) and adds no file;
0025 has no binding hunk and adds no file, so it is 0/0/0.  The six strict
CHECKs are unchanged from the 23-patch run.  The apply, git-am and
checkpatch numbers above are the committed record; sections 2-6 were
updated to the same 26-patch form and section 17 keeps the dated 23-patch
record.

## 19. 2026-11-21: review-form re-validation and release-line validation

Two validations were run on 2026-11-21 after the release-line consolidation.
No hardware was touched and no kernel build was re-run.

**A. Upstream review form (this directory, 26 patches).**  The only content
change is the 0018 commit message (it now records that the loader hand-off DTS
contract is required and that the target image is bench-verified).  The series
was regenerated and re-validated against pristine linux-6.18.60:

- patch(1) 26/26 RC=0, 3 offset hunks, 0 fuzz, 0 rejects;
- git am 26/26 RC=0; the two resulting trees are identical;
- checkpatch.pl --no-tree default and --strict: 0 errors, 58 warnings
  (all previously enumerated; unchanged).

Logs in this directory (patch-apply.log, git-am.log, checkpatch-*.log, etc.).

**B. Release line (see 05-release-line.md).**  The target patch stack minus the
11 bench-only SMP diagnostics, 51 patches, was applied in manifest order to
pristine 6.18.60 by tools/check-release-line.sh:

- 51/51 patch(1) RC=0, 146 file events, 6 hunks with offset, 1 hunk with
  fuzz (patch 053 against the 052 anchor; documented release-line cleanup
  item), 0 rejects;
- strict git apply diverges at 053 for the same ordering reason;
- the release-critical loader hand-off DTS contract: cpp+dtc RC=0, 0 stderr
  bytes, DTB 12,296 B sha256
  50daf3d0d50929aaa3af35fa40fae69a73428fd5b1c5bcc686795e89cb92d8eb;
  fdtget confirms /aliases/console, the flashinfo node with
  compatible = "hsan,flashinfo_reserved", reg = <0x80600000 0x4000>,
  atag-offset = <0x1000>, and /cpus/enable-method = "hisilicon,luofu-smp".

Logs in validation/release-line/.  Reproduction:

    tools/check-release-line.sh --use-tree <linux-6.18.60> /tmp/release-line

**C. Hardware evidence (not produced by this validation).**  The canonical
target image 974e6ca6 was verified on the bench on 2026-11-21 (2 CPUs, LAN via
the documented mirror workaround, SSH, ubifs overlay, 15-minute soak, reboot
persistence).  That evidence lives in the parent repository's gitignored
build/evidence-bench-gates/ and is summarised in 05-release-line.md section 3.
It is target-image evidence, not an upstream Tested-by.


## 20. 2026-11-21 release-line cleanup re-validation

This section closes the three release-line cleanup items and re-runs the
host-side validation.  No hardware was touched and no kernel build was run.

**A. Patch 053 regenerated against its post-052 context.**
`053-net-pie-rxdecode-vendor-exact.patch` was authored before 052 merged
into the same `MODULE_PARM_DESC(nodoorbell...)` anchor, which caused the one
fuzz hunk and the strict-git-apply divergence.  It was regenerated as the diff
from the post-052 file state to the intended post-053 state (same functional
content/gates; the resulting `luofu-pie.c` is byte-identical to the old
stack's final file).  New sha256:
`dc746b4629064f37d2a03f220aacbf5dd37830020ace21857ba490ff5ad94c74`.

**B. Duplicate-042 numbering resolved.**  042-net keeps its number; the former
`042-arm-hisilicon-smp-scu-gic` is now **062**, and its dependent excluded
diagnostics moved from 059/060/061 to **063/064/065** so that filename order
remains dependency order.  Patch content is unchanged; only the filenames,
manifest rows and references changed.  L0 is now 62 files: 001-058 + 062-065
(no duplicate numbers).

**C. Upstream DTS series dependency added.**  New entry **DTS-0001**:
`dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch`
(sha256 `73d93769c0cf5e63c17932c2a0f7285cd5fda59e4c93164c94a96e9cf24be788`).
It adds `arch/arm/boot/dts/hisilicon/luofu-r116.dts` (1,266 lines,
generated byte-identically from the single-source target DTS) and the
`dtb-$(CONFIG_ARCH_LUOFU) += luofu-r116.dtb` Makefile line.  Documented in
`06-dts-series-dependency.md` and referenced from the 0018 commit message and
03-rationale sections 4/6.  `tools/check-release-line.sh` now applies/compiles
it and checks the contract and the byte-identity.

**Results (2026-11-21, pristine 6.18.60 sha256 `3c2f44ef...`):**

- **L1 release line (51 patches):** patch(1) 51/51 RC=0, 146 file events,
  **3 offset hunks, 0 fuzz, 0 rejects**; strict `git apply`: **all 51 patches
  apply without fuzz**;
- **L0 lab stack (62 files, 001-058 + 062-065):** patch(1) 62/62 RC=0, 0 fuzz;
  strict `git apply` 62/62;
- **target DTS contract:** cpp+dtc RC=0, 0 stderr, DTB 12,296 B sha256
  `50daf3d0d50929aaa3af35fa40fae69a73428fd5b1c5bcc686795e89cb92d8eb`;
  fdtget confirms `/aliases/console`, the flashinfo node
  (`compatible = "hsan,flashinfo_reserved"`, `reg = <0x80600000 0x4000>`,
  `atag-offset = <0x1000>`) and
  `/cpus/enable-method = "hisilicon,luofu-smp"`;
- **DTS-0001:** applies to the L1 tree RC=0; added board DTS is byte-identical
  to the target DTS; cpp+dtc RC=0, 0 stderr, same 12,296 B DTB and identical
  contract values;
- **upstream review form (26 patches):** patch(1) 26/26 RC=0 (3 offset hunks,
  0 fuzz), `git am` 26/26 RC=0, identical trees; checkpatch default and
  `--strict`: **0 errors, 58 warnings** (unchanged; the 0018 message was
  updated to reference DTS-0001 while staying inside the 75-column commit
  description limit).

Logs: `validation/release-line/` (release line, L0, target DTS and
DTS-0001) and `validation/` (review form).  Manifest: 51 include / 11
exclude, 62 source patches, hashes regenerated in
`validation/sha256sums.txt` (89 entries, `sha256sum -c` passes).


## 21. 2026-11-21 board-feature refresh re-validation

The stock board_id=3 LED/keys overlay, the base-DTB pad step and the W17/W19
dmesg quieting landed after section 20; this re-runs the host-side validation.
No hardware was touched and no kernel build was run.

**Changes covered:**

- **DTS-0001 regenerated** from the refreshed single-source target DTS
  (1,329 lines): new sha256
  `8ee4b8e71be21f5fc61dd7c48546ce84bfb77550a08b021bdf4804707f4ce115`
  (previous `73d93769...`).  The new DTS adds the stock board feature nodes:
  gpio-keys-polled (reset GPIO22 / WPS GPIO23, active-low, 20 ms, KEY_RESTART /
  KEY_WPS_BUTTON) and six gpio-leds (`oem:green:*` on GPIO24/25/3/2/0/1).
- **Release-line hashes refreshed**: patch 054 (`dev_warn` ->
  `dev_dbg`) and patch 056 (`dev_info` -> `dev_dbg`) now hash to
  `9e3c01c3564eb654d6d69e939041ded58ae96ac33c376e18c6dcd5e620242b10` and
  `eae38ae30942a252cdc6c3dd25f02b9908c43bd8c864163877cee8581d172721`.
  Manifest sha256:
  `4da8b960c3ad83939e0766a86969e8de2737a5b6eb79c91e80d28905f7030fd0`.
  `validation/sha256sums.txt` regenerated (89 entries, `sha256sum -c`
  passes).
- **Base-DTB padding requirement**: the refreshed DTS compiles to a 13,041-byte
  DTB whose totalsize is not 8-byte aligned.  The stock U-Boot bootfip loads the
  overlay-container gate word as a 32-bit word at `base_dtb + totalsize`; the
  unaligned load data-aborted and fell back to the stock pair (measured
  2026-11-21).  The image recipe now runs `Build/luofu-pad-dtb`
  (`target-skeleton/tools/pad-dtb.py`) before `append-dtb` (pads to
  13,048 B and folds the padding into the FDT totalsize; guards
  `len(dtb) == totalsize` and `% 8 == 0`).  Documentation: top-level
  `docs/TRAILER-FORMAT.md` section 11.  The validator now exercises the pad
  step on a copy when the compiled DTB is unaligned and verifies that the loader
  hand-off contract is unchanged.

**Results (2026-11-21, pristine 6.18.60 sha256 `3c2f44ef...`):**

- **L1 release line (51 patches):** patch(1) 51/51 RC=0, 146 file events,
  3 offset hunks, **0 fuzz, 0 rejects**; strict `git apply`: **all 51 patches
  apply without fuzz**;
- **L0 lab stack (62 files, 001-058 + 062-065):** 62/62 patch(1) RC=0, 0 fuzz;
  strict `git apply` 62/62;
- **target DTS contract:** cpp+dtc RC=0, 0 stderr, DTB **13,041 B** sha256
  `49fe5c471786862e1057409ab920f866312e5f93e77585179dc20cdaebfcf536`;
  contract nodes/enable-method present; **totalsize unaligned**, pad-dtb
  exercised on a copy -> **13,048 B**, contract preserved;
- **DTS-0001:** applies to the L1 tree RC=0; added board DTS byte-identical to
  the target DTS; same 13,041 B DTB/hash and contract, same pad-step result;
- **upstream review form (26 patches):** patch(1) 26/26 RC=0 (3 offset hunks,
  0 fuzz), `git am` 26/26 RC=0, identical trees; checkpatch default and
  `--strict`: **0 errors, 58 warnings**.

Logs: `validation/release-line/` (release line, L0, target DTS, DTS-0001,
pad-dtb) and `validation/` (review form).


## 22. 2026-11-21 DTS bindings cleanup re-validation

> **SUPERSEDED BY A HARDWARE REGRESSION (2026-11-21):** the active-DTS cleanup
> recorded in this section was **not hardware-validated** and did not boot on
> the unit (image 6f19c6d6; UART log sha256 15dc3188...; see
> `07-dts-upstream-bindings.md` section 1).  It was reverted; the accepted
> cleanup is the conservative comment-only one in section 23.

The board DTS was cleaned for merge-readiness (submission-oriented comments,
standard node names/unit addresses/aliases, removed experiment prose and
unused vendor blocks).  The single source of truth is
`target-skeleton/dts/luofu-r116.dts` (was 1,329 lines, now 712); no
measured register/interrupt/clock/partition value changed (property-multiset
comparison of the old and new DTBs shows only the intentional removals).  Every
removal and rename is recorded in `07-dts-upstream-bindings.md`.

**Changes covered:**

- removed: SP804 timer (unused; TWD is the timer), LSW WOE node (no
  binding/driver), thermal sensor + zones (hardware temp reads 0, vendor DT
  disables the sensor), Wi-Fi PCIe child nodes (vendor-only), `serial1`
  alias, redundant `status = "okay"` properties, the old file header/TODO/
  bench prose;
- renamed: gpio-keys container/children (`gpio-keys`, `key-reset`,
  `key-wps`), gpio-leds children (`led-0`..`led-5`, labels
  unchanged), fixed clocks (`clock-*`), TWD node (`timer@...`), PIE
  node (`packet-engine@...`), switch node unit address
  (`ethernet-switch@80000000`, matching the binding's queue-first
  `reg-names` order), model shortened, `cudy,wr3000-v2` appended to
  the compatible (kept last so the target's board_name/sysupgrade metadata is
  unchanged; upstream ordering remains a documented blocker);
- normalised: IRQ specifiers to GIC macros, GPIO flags/keys to standard macros;
  the measured TWD PPI encoding is preserved;
- binding review: required properties/reg-names/clock/reset/interrupt names
  were checked manually against the YAMLs added by the series and the standard
  6.18 bindings.  No dtschema/dt-validate/yamllint tooling is available in this
  checkout, so `make dtbs_check` / `dt_binding_check` could not be
  run; dtc with the `unit_address_vs_reg`, `simple_bus_reg`,
  `avoid_unnecessary_addr_size` and
  `unique_unit_address_if_enabled` warning sets produced **0 warnings**.

**Results (2026-11-21, pristine 6.18.60 sha256 `3c2f44ef...`):**

- **L1 release line (51 patches):** patch(1) 51/51 RC=0, 146 file events,
  3 offset hunks, **0 fuzz, 0 rejects**; strict `git apply`: **all 51
  patches apply without fuzz**;
- **cleaned target DTS:** cpp+dtc RC=0, 0 stderr, DTB **11,702 B** sha256
  `160fad93e0d0556b8959a87efa8b5f05623e7488b632341f871d4e7a520c21b8`;
  totalsize unaligned, pad-dtb exercised on a copy -> **11,704 B** sha256
  `de2ccd5f678a69e1b925567cbd5c44900c567b679bef965f53faa3e00c2aa84f`,
  loader hand-off contract preserved; `fdtget` confirms
  `/aliases/console = /serial@1010f000`,
  `compatible = "hsan,flashinfo_reserved"`,
  `reg = <0x80600000 0x4000>`, `atag-offset = <0x1000>` and
  `/cpus/enable-method = "hisilicon,luofu-smp"`;
- **DTS-0001:** regenerated from the cleaned single source, sha256
  `d8afee63447d6205566e935fd8ec1beeb103e1eada43a67f9f5a129558df59f6`;
  applies to the L1 tree RC=0; added board DTS byte-identical to the target
  DTS; same 11,702 B DTB/hash, contract and pad-step result;
- **upstream review form (26 patches):** patch(1) 26/26 RC=0 (3 offset hunks,
  0 fuzz), `git am` 26/26 RC=0, identical trees; checkpatch default and
  `--strict`: **0 errors, 58 warnings**;
- release-line manifest/checksums unchanged for the source patches
  (51 include / 11 exclude; manifest sha256 `4da8b960...`); the
  DTS-series entry in `validation/sha256sums.txt` was refreshed to the new
  DTS-0001 hash (89 entries, `sha256sum -c` passes).

The remaining submission blockers (flashinfo compatible binding, v6.19 nvmem
cells on a 6.18 baseline, switch binding reg order, TWD IRQ flags, cudy
compatible ordering/target metadata, draft in-series drivers) are listed in
`07-dts-upstream-bindings.md` section 6.


## 23. 2026-11-21 conservative DTS cleanup after the hardware regression

The first active-DTS cleanup (section 22, commit 538377c) produced image
6f19c6d6, which did **not boot** on the unit: the kernel came up with SMP and
consumed the loader hand-off, but MTD partition registration stalled
(17 partition prints stretched from 0.90 s to 24.55 s with growing delays),
luofu-reboot/luofu-wdt never probed, and the unit reset at 24.55 s (U-Boot
watchdog) and fell back to stock pair A.  Evidence:
`build/evidence-bench-gates/2026-11-21-cleaned-dts-regression.log`,
sha256 `15dc318865ddc908e32ba8fa6d09d6a3c0f357d86a1d801b623af3bf17f21918`.
The known-good image 7421bb7a (pre-clean DTS) shows partition scan
0.93-1.16 s, luofu-reboot 2.28 s, luofu-wdt 2.30 s, ubi attach 2.68 s, init
3.01 s.  Host checks (apply, dtc, contract, pad, DTS-0001 identity) are
therefore necessary but **not sufficient**.

**Conservative cleanup (commit `7ae18f2`; the TWD level-high delta was
adopted later in commit `5b401c1`, section 25):** starting from the
pre-clean, hardware-verified DTS
(1,329 lines), only comments were removed (the long file header and all
per-node prose); every active node name, unit address, property order/value,
reg order, status, label, phandle, child name and alias is unchanged.  New
file: **691 lines**, sha256
`9d2d39db8fe5d28aaf7ede5f6350cbdf496b53148d44a8f3a22603d43c9406bc`.
**Proof:** the compiled DTB is byte-identical to the known-good DTB:
**13,041 B** sha256
`49fe5c471786862e1057409ab920f866312e5f93e77585179dc20cdaebfcf536`;
totalsize unaligned, `pad-dtb.py` pads to **13,048 B** sha256
`402e4f71d12fca46e1d940c7b60a123e3ce1a734acec17b67bbf7ae338d91e03` and
the loader hand-off contract is preserved.  Every active change from the
superseded cleanup is now listed as a separate optional delta that must be
hardware-tested before use (`07-dts-upstream-bindings.md` section 3).

**Results (2026-11-21, pristine 6.18.60 sha256 `3c2f44ef...`):**

- **DTS-0001:** regenerated from the conservative single source, sha256
  `072d0b8b63d096939d17caca5f5f24c88b58d47f0768aa593f692c1dcdd78bf9`
  (704 lines); applies to the L1 tree RC=0; added board DTS byte-identical to
  the target DTS; same 13,041 B DTB/hash, contract and pad-step result;
- **L1 release line (51 patches):** patch(1) 51/51 RC=0, 146 file events,
  3 offset hunks, **0 fuzz, 0 rejects**; strict `git apply`: all 51
  patches apply without fuzz;
- **target DTS contract:** cpp+dtc RC=0, 0 stderr; contract nodes/enable-method
  present; DTB byte-identical to the known-good devicetree;
- **upstream review form (26 patches):** patch(1) 26/26 RC=0 (3 offset hunks,
  0 fuzz), `git am` 26/26 RC=0, identical trees; checkpatch default and
  `--strict`: **0 errors, 58 warnings**;
- `gen-series.py --check` clean; `validation/sha256sums.txt` 89
  entries, `sha256sum -c` passes; manifest 51 include / 11 exclude,
  sha256 `4da8b960c3ad83939e0766a86969e8de2737a5b6eb79c91e80d28905f7030fd0`.

**Hardware boot-test of the rebuilt image is still required** after this
change; the byte-identical DTB is strong evidence, not a substitute for one
attended boot.


## 24. 2026-11-21 submission-package validation run (final)

Fresh host-only run on the current tree for the submission package
(`submission/`).  Commands: `tools/check-release-line.sh --use-tree
<pristine> <workdir>`, `tools/run-validation.sh --use-tree <pristine>
<workdir>`, `python3 tools/gen-series.py --check` and
`sha256sum -c validation/sha256sums.txt`.  No hardware and no kernel build
was involved.

**Results:**

- **release line (final run):** 51/51 patch(1) RC=0, 146 file events,
  3 offset hunks, **0 fuzz, 0 rejects**; strict `git apply`: all 51 apply
  without fuzz; board DTS compile cpp+dtc RC=0, 0 stderr; target DTB
  **13,041 B** sha256
  `49fe5c471786862e1057409ab920f866312e5f93e77585179dc20cdaebfcf536`;
  totalsize unaligned, `pad-dtb.py` pads to **13,048 B** sha256
  `402e4f71d12fca46e1d940c7b60a123e3ce1a734acec17b67bbf7ae338d91e03` and
  the loader hand-off contract is preserved; DTS-0001 applies, is
  byte-identical to the single source and compiles to the same DTB; **PASS**.
- **upstream review form (final run):** 26/26 patch(1) RC=0 (3 offset hunks,
  0 fuzz), `git am` 26/26 RC=0, resulting trees identical; checkpatch
  default and `--strict`: **0 errors, 58 warnings**.
- `gen-series.py --check`: clean (26 patches up to date);
  `validation/sha256sums.txt`: 89 entries, `sha256sum -c` passes
  89/89.
- **submission package:** `submission/README.md` (artifact checklist,
  status, commands, blockers), `submission/cover-email-draft.md` (one-page
  v3 RFC draft, not sent), `submission/TESTED-BY-POLICY.md` (no upstream
  Tested-by; target-image evidence only) and `submission/MANIFEST.sha256`
  (sha256 of every package artifact, paths relative to `submission/`,
  verified with `sha256sum -c` inside the package).  The manifest sha256
  itself is recorded in the submission commit and the hand-off report; nothing
  was submitted to any mailing list, account or web service.
- **conservative devicetree final at the time of that run:** commit `7ae18f2`
  (DTS 691 lines sha256 `9d2d39db...`; DTS-0001 sha256 `072d0b8b...`;
  compiled DTB byte-identical to the known-good DTB).  The TWD delta was
  adopted afterwards (section 25); the superseded active cleanup `538377c`
  is recorded as regressed in section 22 and is not current.
- Host checks are necessary but **not sufficient**: the rebuilt image must be
  boot-tested on the unit after any active-DTS change before it is treated as
  hardware-validated.


## 25. 2026-11-21 TWD level-high adoption (hardware boot-test) and re-validation

Blocker 6 (TWD timer interrupt flags) is now **closed**.  The measured GICD data
on the previous baseline 7421bb7a (GICD_CTLR=0x1, TYPER=0x0fc25,
ICFGR0=0xaaaaaaaa, ICFGR1=0x7dc00000, ICFGR2=0x55555555; ID29 = TWD PPI 13;
ICFGR1 bits 27:26 = 0b11; PPI configuration read-only/fixed) and the standard
level-high encoding were recorded in
`../../docs/incoming/upstream-blockers/06-twd-irq-flags/`.

**Hardware boot-test PASS:** image **f6685b80**, built from the current target
DTS with the level-high delta applied and installed with the verified telnet
installer (PASS; pair b, selector 0x11).  Boot: linux-6.18.60, 2 CPUs;
`/proc/interrupts` now reports **`GIC-0 29 Level twd`** (previously
`Edge`); TWD counts increment ~100 Hz on both CPUs; host ping 20/20 0%
loss; no Oops/BUG/Kernel panic/RCU stall; uptime stable.  Conclusion: the
standard `IRQ_TYPE_LEVEL_HIGH` encoding is correct for this board.  Adopted
in submodule commit **5b401c1** as a boot-tested active DTS delta (separate
from the conservative prose-only cleanup `7ae18f2`).

**Artifacts after adoption:**

- DTS: **700 lines**, sha256
  `13427d8e2bf7624b77fc6735932f79b9b25bf40dff1a0c859fc5cc3515b54de4`;
- DTS-0001: sha256
  `e9c9ed58b1a198bad16283d048a0498ee02297a8e1645f194df3f713c5d236b1` (713
  lines), regenerated from the single source;
- DTB: **13,041 B** sha256
  `4fde76df165689cdb859a6f79223300edc8fb27d1d239abea131d25726cbc1a9`;
  totalsize unaligned, `pad-dtb.py` pads to **13,048 B** sha256
  `4b50de73bebf6241ccb1ac62907c1de9b49a7ec7bcc6f18286f638541456e890`, loader
  hand-off contract preserved.
- New DTS-purpose hardware baseline: image **f6685b80** (supersedes 7421bb7a
  for DTS purposes; 7421bb7a remains the previous verified baseline).

**Validation (host-only, pristine 6.18.60):**

- release-line validator **PASS**: 51/51 patch(1) RC=0, 146 file events,
  3 offset hunks, **0 fuzz, 0 rejects**, strict `git apply` 51/51; target
  DTS contract and DTS-0001 identity PASS; pad step exercised (new DTB/hash
  above);
- upstream review form: not rerun - no series file changed by the DTS-only TWD
  delta; the last recorded run remains **26/26 patch(1)+`git am`,
  identical trees, 0 errors / 58 checkpatch warnings**;
- `gen-series.py --check` clean; `validation/sha256sums.txt`
  refreshed and `sha256sum -c` passes 89/89; release-line manifest
  unchanged (51 include / 11 exclude / 62 patches, sha256 `4da8b960...`).

**Blocker status:** TWD closed; **five blockers remain** (07 section 6:
drivers/YAML drafts, flashinfo binding, 6.18 MAC provisioning, switch reorder,
compatible ordering).  Logs: `validation/release-line/` refreshed.


## 26. 2026-11-21 final board deltas adopted (hardware boot-test c3ef2a50) and re-validation

The three remaining active-DTS blockers were boot-tested together and are now
**closed**: MAC-nvmem removal (6.18 userspace/vendor provisioning), switch
MMIO-first `reg`/`reg-names` order, and root compatible
`cudy,wr3000-v2` first + OpenWrt `SUPPORTED_DEVICES`.

**Hardware boot-test PASS:** image **c3ef2a50** (sha256
`c3ef2a507e6e0fc3d8991139b9668eeccae8f59995db4d17eaa5e71f68ea5879`), built
from the TWD-adopted DTS with the three draft deltas applied and installed with
the verified telnet installer (PASS; pair b, selector 0x11).  Boot:
linux-6.18.60, 2 CPUs, `/proc/interrupts` `GIC-0 29 Level twd`;
`/tmp/sysinfo/board_name = cudy,wr3000-v2`;
/proc/device-tree/compatible starts with cudy,wr3000-v2, then
hisilicon,luofu-r116 and hisilicon,luofu; eth0/eth1/eth2 MAC ...:73 and eth3
...:74 (userspace/vendor MAC provisioning works with kernel nvmem cells
removed); br-lan 192.168.1.1/24 up and ping 15/15 0% loss (switch data path
works after the reg/reg-names reorder); no Oops/BUG/panic/RCU stall.  Adopted in
submodule commit **6c2cc2f** (target DTS + OpenWrt `SUPPORTED_DEVICES`).

**Artifacts after adoption:**

- DTS: **681 lines**, sha256
  `9d96ac31b49cecebd8e99fec7b53ba0ef5ee52132383bd46cf1c0eda0b17f342`;
- DTS-0001: sha256
  `c029fd44e686e4366d238056582d4bd6c7dcc1a280cadda3792b76991c4ff5b8` (694
  lines), regenerated from the single source, byte-identical;
- DTB: **12,650 B** sha256
  `a0af289969ff7a458448a8171eaf56b8332e18c771c362880af88a1998721b94`;
  totalsize unaligned, `pad-dtb.py` pads to **12,656 B** sha256
  `01b74561869cf3d959c1a64defff6fcc70da81ef21f1370adb492eb8fe6a7df4`, loader
  hand-off contract preserved.
- New DTS-purpose hardware baseline: image **c3ef2a50** (supersedes f6685b80
  for DTS purposes; f6685b80 was the previous DTS-purpose baseline and
  7421bb7a the earlier verified baseline).

**Validation (host-only, pristine 6.18.60):**

- release-line validator **PASS**: 51/51 patch(1) RC=0, 146 file events,
  3 offset hunks, **0 fuzz, 0 rejects**, strict `git apply` 51/51; target
  DTS contract and DTS-0001 identity PASS (byte-identical); pad step exercised
  with the new DTB/hashes above;
- upstream review form: not rerun - no series file changed.  The in-series
  switch binding YAML still has the old queue-first order; adopting the drafted
  MMIO-first binding into the series is part of remaining blocker 1 and must be
  accompanied by a review-form rerun.  Last recorded run remains 26/26
  patch(1)+`git am`, identical trees, 0 errors / 58 warnings;
- `gen-series.py --check` clean; `validation/sha256sums.txt`
  refreshed and `sha256sum -c` passes 89/89; release-line manifest
  unchanged (51 include / 11 exclude / 62 patches, sha256 `4da8b960...`).

**Blocker status:** 3, 4 and 5 closed by the c3ef2a50 boot-test; TWD closed
earlier (f6685b80); **two blockers remain** (07 section 6): draft
drivers/YAMLs (including the in-series binding reorder) and the flashinfo
binding.  Logs: `validation/release-line/` refreshed.


## 27. 2026-11-21 switch binding MMIO-first adoption into the series (review-form rerun)

The boot-tested DTS already used MMIO-first switch `reg`/`reg-names`;
the in-series binding YAML (source patch
`021-net-lsw-init-luofu.patch`, and the generated review-form file
`series/0021-net-lsw-init-luofu.patch`) was reordered to match, so the DTS
and the binding now agree.  The driver needs no change: it looks the switch
resources up by name (`platform_get_resource_byname` /
`devm_platform_ioremap_resource_byname`); the enum order is internal.

The patch commit message was updated to state the new order and that the window
order is binding/DTS data only.

**Rerun results (2026-11-21, host-only):**

- **source patch** `021-net-lsw-init-luofu.patch`: sha256
  `86f6f020eb0ee6bb6fe665a11e87542dfe3df4e34864c23d855d28c14269c2e3`;
  generated review-form file
  `series/0021-net-lsw-init-luofu.patch`: sha256
  `d249a83a6da6c945cc7f8f588af1f2f2805467b84be7648aba469ed8f68f233e`;
- **upstream review form:** patch(1) 26/26 RC=0 (3 offset hunks, 0 fuzz, 0
  rejects), `git am` 26/26 RC=0, resulting trees identical; checkpatch
  default and `--strict`: **0 errors, 58 warnings**;
  `gen-series.py --check` clean;
- **release-line validator PASS:** 51/51 patch(1) RC=0, 146 file events,
  3 offset hunks, **0 fuzz, 0 rejects**, strict `git apply` 51/51; target
  DTS contract and DTS-0001 identity PASS (DTS unchanged: 681 lines sha256
  `9d96ac31...`; DTB 12,650 B sha256 `a0af2899...`, pad 12,656 B
  sha256 `01b74561...`);
- release-line manifest refreshed: 51 include / 11 exclude / 62 patches;
  manifest sha256
  `2bb7413e8291214fe09ccd84920166fc668ae72007dcbcc91727bb29e30eea70`;
  `validation/sha256sums.txt` 89 entries, `sha256sum -c` passes 89/89;
- **flashinfo binding** is the only remaining blocker.  The final host-side
  option (documented `hisilicon,luofu-flashinfo` compatible first with the
  vendor string as fallback, plus the drafted reserved-memory binding) and the
  exact one-variable loader boot-test are specified in
  `../../docs/incoming/upstream-blockers/01-flashinfo-reserved-memory/README.md`;
  it has **not** been run and no hardware claim is made.


## 28. 2026-11-21 LAST blocker closed: flashinfo compatible-first boot-test (image 6e9c54d0)

The last remaining blocker - the `hsan,flashinfo_reserved` stock-loader
hand-off binding - was closed by hardware.  The target DTS now uses
`compatible = "hisilicon,luofu-flashinfo", "hsan,flashinfo_reserved"`; the
documented upstream string is first and the vendor string stays as fallback.
The drafted reserved-memory binding remains the maintainer-facing documentation
(`docs/incoming/upstream-blockers/01-flashinfo-reserved-memory/`).

**Boot-test PASS (image 6e9c54d0):** a clean consistent stock pair was restored
by RESET-hold recovery, then the flashinfo-test image (current adopted DTS with
only the compatible list changed) was flashed over the broker channel to pair b
(mtd write kernelb, ubiformat mtd14, `fw_setenv bootflag=b` verified,
selector boot_reg 0x11 verified, FIRE_OK) and rebooted.  U-Boot logged
`bootflag b bootreg 11` and `Image Name: Linux-6.18.60`; `bootfip`
staging lines appear for the new first compatible (`alias console=/serial@1010f000`,
`serialnr->high=0x8250`, `serialnr->low=0x1010f000`,
`atag_addr=0x80601000`).  Boot: 6.18.60, 2 CPUs, `GIC-0 29 Level twd`;
`/proc/cmdline` contains `ubi.mtd=rootfsb` and the full
`luofu_switch` marker;
`/proc/device-tree/reserved-memory/flashinfo@80600000/compatible` =
`hisilicon,luofu-flashinfo hsan,flashinfo_reserved`; selector 0x11; no
Oops/BUG/panic/RCU stall.  Evidence:
`build/evidence-bench-gates/flashinfo-loader/`.  Adopted in submodule commit
**71b2167**.

**Artifacts after adoption:**

- DTS: **681 lines**, sha256
  `381b2e8ca54d88f91b23370717bc3f635b979ecb1f8e841a2b5af05f960809b2`;
- DTS-0001: sha256
  `886f3ad095fc075cdf746cb0372eaf28c912fef91592f2885a739a7211bdf74c`
  (694 lines), regenerated from the single source, byte-identical;
- DTB: **12,678 B** sha256
  `62574b118afd0aaf445b03d7ed49c9e021be78d39049dcb0626b9130f94ca899`;
  totalsize unaligned, `pad-dtb.py` pads to **12,680 B** sha256
  `8d79794effef4d29523908618ebbdb1b0a47469dffcfdbea78a239191860b055`, loader
  hand-off contract preserved (compatible pair).
- New DTS-purpose hardware baseline: image **6e9c54d0** (supersedes c3ef2a50;
  f6685b80 the previous DTS-purpose baseline and 7421bb7a the earlier verified
  baseline).

**Validation (host-only, pristine 6.18.60):**

- release-line validator **PASS** after updating its contract check to the new
  compatible pair: 51/51 patch(1) RC=0, 146 file events, 3 offset hunks,
  **0 fuzz, 0 rejects**, strict `git apply` 51/51; target DTS contract
  (`hisilicon,luofu-flashinfo hsan,flashinfo_reserved`) and DTS-0001
  identity PASS; pad step exercised (new DTB/hashes above);
- upstream review form: not rerun - no series file changed by the DTS-only
  compatible update; the last recorded run remains 26/26 patch(1)+`git am`,
  identical trees, 0 errors / 58 checkpatch warnings;
- `gen-series.py --check` clean; release-line manifest unchanged
  (51 include / 11 exclude, sha256 `2bb7413e...`);
  `validation/sha256sums.txt` refreshed (89 entries) and
  `sha256sum -c` passes 89/89.

**Blocker status: ZERO remain.**  Install/recovery lessons from the boot-test
(env bootflag + selector together after recovery, pair-b-only images, broker
requires a consistent vendor pair, mixed-pair state) are documented in the
install/recovery docs and the installer tool.  Logs:
`validation/release-line/` refreshed.

## Section 29 - W22 native forwarding release-line change (2026-11-21)

Release line extended with the two W22 patches (058 -> 059/060; L0 64 files, L1 53; manifest sha256 2bb7413e8291214fe09ccd84920166fc668ae72007dcbcc91727bb29e30eea70).  Host validation: release-line validator PASS - 53/53 include patches apply with patch(1) RC=0, 0 fuzz, 0 rejects, strict git apply 53/53; DTS contract and DTS-0001 identity unchanged (DTB 12,678 B 62574b11..., pad 12,680 B 8d79794e...).  Hardware validation: canonical image 500234462bdc2e62d963067f00ba580e639a82c10b05323533684f8536ca8c9f booted 6.18.60, 2 CPUs, TWD Level, no Oops/BUG/panic; dmesg "W22: NAPT/flow engine initialized and verified" and "connectivity path armed"; command line carries no cpu_mirror/accepterr/cpucopy tokens; host ping 200/200 0% loss and SSH work; reboot determinism re-verified (W22 init runs on every boot, ping 200/200, no errors).  M1a was first proven with the userspace replay on image 5800c9ab; W22 is the kernel implementation.  M1b (per-port delivery, LAN-to-LAN) remains the next bench step.

## Section 30 - W23 thermal fix release-line change (2026-11-22)

Release line extended with W23: patches 066 (luofu_tvsensor driver rewrite: hwver-3/v1 table, base+0x04[9:0], formula ((165*raw-20625)/797)*1000-40000 mC, vendor-order gated enable/trim sequence, module param gate default 0) and 067 (binding: 0x408 window + vendor properties).  L0 66 files, L1 55 files, manifest sha256 2bb7413e8291214fe09ccd84920166fc668ae72007dcbcc91727bb29e30eea70.  The release DTS gains the thermal node properties; this is a release-line-only DTS delta and DTS-0001 was intentionally not regenerated (the L2 upstream review form stays W22/W23-free; the validator reports the expected DTS-series difference).  Host validation: validator PASS - 55/55 include patches apply, 0 fuzz/0 rejects, strict git apply 55/55; DTS contract unchanged; target build PASS.  Hardware validation (image 5aeca54801f69715a7dca7c3046f783f0745c1aeb47f9cb55c73d04577743e0f): boot 6.18.60, 2 CPUs, no Oops/BUG; dmesg "luofu-tvsensor ... registered: hwver=3 enable=0"; gate off raw=0, zone ENODATA; enable -> raw=0x25e, temp 59000 mC, regs 0x00=0x01000000 0x04=0x25e 0x08=0x3ff0039a 0x400=0xffff0001, devmem cross-check matches, no IRQ registered, 0 warning lines; load 59000->63000 mC, cool-down observed.  Evidence build/evidence-bench-gates/w23/ (gitignored).

## Section 31 - 2026-11-22 re-validation: hardware PCIe GPIO fix, review-form and DTS-0001 regeneration

Trigger: the 2026-11-22 bench bring-up fixed the PCIe link (the failure was board
GPIO state, not the PCIe register program: GPIO0 pins 20/21/28 must be outputs driven
HIGH before training), patch 013 was updated with the hardware-verified GPIO note and
the compact endpoint-iATU note, and the board DTS gained the `wifi-pcie-hog`, the
enabled PCIe nodes and the identity `dma-ranges`.  The 0013 commit message, the
review-form copy of 0013 and DTS-0001 were stale against those commits and are
regenerated here.  Trigger commits: 5a6a500 (DTS dma-ranges), 4e959f2 (patch 013),
32d44e6 (DTS GPIO hog / cleanup).  Host-only run: no kernel/OpenWrt build, no device.

**L2 review form (pristine linux-6.18.60, patch(1) + git am + checkpatch):**

- 26/26 patches apply with patch(1) (3 offset hunks: 0008 x2, 0021 x1; **0 fuzz,
  0 rejects**) and with `git am`; the two resulting trees are identical;
- `checkpatch.pl --no-tree` default and `--strict`: **0 errors, 74 warnings** (was
  0/58 on 2026-11-21).  The +16 are all patch 0013, which now contributes 18 warnings:
  17 "Block comments use a trailing */ on a separate line" (the bench-proven GPIO and
  hardware-evidence comments) plus the known binding-split warning.  The other 25
  patches' totals are unchanged.  These are mechanical review items to fix when the
  binding is split, not errors;
- `series/0013-arm-pci-luofu-host.patch` sha256
  `667907d6e290c4824eeb5c7b20427923b2ae212024272868253392fd85725561` (new 0013
  commit message: hardware-verified on 2026-11-22, link trains and both endpoints
  enumerate, GPIO quirk, remaining RFC items; the old "never run on hardware" text is
  gone).  `01-commit-messages.md` regenerated, `gen-series.py --check` clean
  (26 patches);
- `dt_binding_check` (dtschema 2026.9, patch-0013 PCIe YAML only, full series applied):
  **RC=0**, no schema errors; only the known yamllint-unavailable warning.  Log:
  `validation/dt-binding-check.log`.

**L3 DTS-0001 regeneration (release-line filter introduced):**

- new tool `tools/dts-upstream-filter.py` is the single definition of the
  release-line -> upstream DTS delta: it strips the release-line-only W23 thermal block
  (target patches 066/067) from the single-source board DTS, restoring
  `reg = <0x14900500 0x100>` and removing hwver/trim/int-base-offset/addition-en/
  efuse-trim-en/`hisilicon,threshold-mc`.  The in-series thermal binding (0012) has
  `unevaluatedProperties: false` and documents only the 0x100 window, so the W23
  properties are not reviewable in the L2 form;
- `tools/gen-dts-series-patch.py` now applies that filter (fails closed if the
  release-line block is not found exactly once) and `tools/check-release-line.sh`
  compares the DTS-0001 payload against the **filtered** target DTS and fails if W23
  properties leak into the patch;
- DTS-0001 regenerated from the current 711-line release-line DTS: 712-line patch
  (699-line filtered payload), sha256
  `33956380db9ca5c7b91404596d6078d2f35e4a349978e41e4a1c5d5b9b5155fa`; the previous
  694-line / `886f3ad0...` entry is superseded.

**L1 release line (pristine linux-6.18.60):**

- 55/55 include patches apply, 152 file events, 3 offset hunks, **0 fuzz, 0 rejects**;
  strict `git apply` 55/55;
- target board DTS compiles (cpp+dtc RC=0, 0 stderr): DTB **12,865 B** sha256
  `d8b41ac37ec68a10ccaf2e68db0675dd6f28a83c1bb603603bbd97cc68af3ce3`, unaligned totalsize
  -> `pad-dtb.py` pads to **12,872 B**; loader hand-off contract present
  (`/aliases/console`, flashinfo compatible pair/reg/atag-offset, enable-method);
- DTS-0001 applies and its board DTS is **byte-identical to the filtered target DTS**
  (W23 delta absent by design); compiled DTB **12,697 B** sha256
  `288a5c3f3841572ecede2dc1aa223c06772c8bb2459cde31a95203cc1761763f`, pad **12,704 B**,
  same hand-off contract;
- release-line `manifest.tsv` row 013 sha refreshed to
  `2a43c9533aadb45117abe5eebb0d49248b9ac349b47cdc1c808208b22b40559c`; manifest sha256
  now `925442e00b0b212d9080b57a5ef7f01bfc51a14722a661cd4403c5927c71000c`.

**Post-regeneration state:** `validation/` refreshed from the two runs above;
`validation/sha256sums.txt` regenerated with **93 entries** (26 series + 66 L0 source
patches + DTS-0001, sha256 `041a27f45aeb3ade958e3d91d2567d8b4634bd17ecf9f5044c82459f944e0b07`)
and `sha256sum -c` passes 93/93.  Hardware note: patch 013 is now hardware-proven
(link trains, both endpoints enumerate); the 2026-11-22 DTS additions still need one
regression boot as a unit, and the hog-only path (without the hardcoded driver block)
has not been boot-tested yet.

## Section 32 - 2026-11-22 final re-validation: patch 013 workaround removal (W27b) and submission-notes restore

After Section 31, the bench produced the **W27b hog-only proof** (image sha256
`4af1d1fa...`): an image built from the board DTS (`wifi-pcie-hog` on `&porta`) and
patch 013 containing **no board-GPIO code at all** boots with both RC links trained
(LTSSM 0x11), both endpoints enumerated and GPIO0 DDR/DATA = 0x1330000f - the devicetree
hog alone drives pins 20/21/28.  The hardcoded driver workaround was therefore removed
(commit `ad711d1`) and the submission-facing documentation of patch 013 was restored on
top of that: hardware-verified header, compact 7-word / absolute-address endpoint-iATU
note, dma-ranges inbound note, corrected `start_link` comment and the documented optional
`acp-gate` binding property.  The restoration changes comments + binding text only: after
stripping C comments the driver code is identical to `ad711d1`; the board-GPIO block is
gone, not re-added.  The 0013 commit message was rewritten to record the W25d/W26a/W27b
hardware bring-up and that the board pins are DTS data.

Final re-validation (host-only, pristine linux-6.18.60, no kernel/OpenWrt build):

- review form: 26/26 patch(1) and `git am`, identical trees, 3 offset hunks, **0 fuzz,
  0 rejects**; `checkpatch.pl --no-tree` default and `--strict`: **0 errors / 73
  warnings**; patch 0013 alone: 0 errors, **17 warnings**, 821 lines checked;
- `series/0013-arm-pci-luofu-host.patch` sha256
  `45c47afd6fd83e5d8b5c5861f0715ec82a135c46c5058907668fb33ab53ada34`;
  `commit-messages/0013-arm-pci-luofu-host.txt` sha256
  `0d42436d37c7797712c292ef52437b5bb41dc240bd2fe96aa3c068564bdd72dc`;
  `gen-series.py --check` clean (26 patches);
- release line: 55/55 include patches, 152 file events, 3 offset hunks, **0 fuzz, 0
  rejects**, strict `git apply` 55/55; target board DTS compiles (cpp+dtc RC=0, 0 stderr)
  to DTB **12,865 B** sha256 `d8b41ac3...` (pad **12,872 B**), loader hand-off contract
  present;
- **DTS-0001** (unchanged by this pass: the board DTS did not change) sha256
  `33956380...` applies, its DTS is byte-identical to the release-line-filtered target
  DTS, compiles to DTB **12,697 B** sha256 `288a5c3f...` (pad **12,704 B**), contract
  present;
- `dt_binding_check` for the final PCIe binding (patch 0013 YAML, dtschema 2026.9):
  **RC=0**, 0 schema errors (yamllint step skipped); log
  `validation/dt-binding-check.log`;
- release-line `manifest.tsv` sha256
  `9893116668b68d7f8bd3b52b9f3b9e7b2e2ac9e4e2a9be56e9b5e6cff45821fe`;
  `validation/sha256sums.txt` regenerated (93 entries; `sha256sum -c` 93/93 OK);
  `submission/MANIFEST.sha256` regenerated (105 entries; verifies inside
  `submission/`); `validation/` and `validation/release-line/` logs refreshed from this
  run.

Hardware status after this pass: patch 013 is hardware-proven **without** any board-GPIO
driver code, and the 2026-11-22 board-DTS additions are boot-tested as a unit (W27b,
image sha256 `4af1d1fa...`).

## Section 33 - 2026-11-29 v4: the 013a -> DT reset-gpios fold re-validation

The 013a endpoint reset pulse (GP1, hardware-validated 2026-11-24) was folded
into review-form patch 0013 as devicetree data plus driver handling, and the
board DTS moved the GPIO0 20/21/28 lines into the RC0 node as active-low
`reset-gpios`.  This section records the host-only re-validation; nothing was
sent and no kernel build request was involved beyond the single-object compile
smoke test below.

**Artefacts**

- `013-arm-pci-luofu-host.patch` (L0 source, also the review-form 0013 body):
  sha256 `96c91d71abe74aa3ada428324b91ab08532efc39eb1d9708e1814f618247db32`;
  the driver adds `devm_gpiod_get_array_optional()` handling of
  `reset-gpios` + optional `reset-assert-us`/`reset-deassert-us` (asserted ->
  hold -> released -> settle before the RC clock and LTSSM) and the binding
  documents the three properties; 919 lines checked, **0 errors / 19 warnings**
  (the same block-comment style warnings the file already carried; no new
  warning from the fold).
- `commit-messages/0013-arm-pci-luofu-host.txt`:
  sha256 `1a254c475e9b0801ef3329118cddf09b9fed442fb2a3fc6f04a8df7b005caf3a`.
- `series/0013-arm-pci-luofu-host.patch` (regenerated by `gen-series.py`, not
  hand-edited): sha256 `875d4b08d66c0e037e77828e8836a6da8bfc68edcc0186ac2e5fbe0d39481630`.
- single-source board DTS `target-skeleton/dts/luofu-r116.dts`: **715 lines**,
  sha256 `6774221ef49b10888bfb277f2c7620858a798a3cf228b1660cb483df50e6b062`.
- DTS-0001 `dts-series/0001-...patch`: sha256
  `6fa1c6901d40bc6788c7170fd99e13e4c6f1ecd07e552f3cd8ba093a78b95b01`
  (716 lines; 703-line filtered payload).
- `013a-arm-pci-luofu-endpoint-reset-pulse.patch` deleted from L0 (66 files
  remain: 001-060 + 062-067); L1 is 55 include / 11 exclude; manifest sha256
  `e077544b548b46c24f1b0992ea1d02f1ae126feeb148e778fdf643c0fa0bb060`,
  INCLUDED sha256 `cd7ae90c8791700661bf017742f7f46b3c66d12865fdadb05a7b9fab89351b2e`.

**Review form (L2) - `tools/run-validation.sh --use-tree <pristine 6.18.60>`**

    26/26 patch(1) RC=0 (3 offset hunks, 0 fuzz, 0 rejects)
    26/26 git am RC=0, resulting trees identical (diff -r clean)
    checkpatch default and --strict: 0 errors / 73 warnings (unchanged count)
    PASS: all validation steps completed

Logs: `../docs/incoming/upstream-v4/validation/series-v4/` (patch/am logs,
checkpatch logs, tree-equivalence, diffstat).

**Release line (L1) - `tools/check-release-line.sh --use-tree`**

    55 included / 11 excluded
    patch(1): 55/55 patches RC=0, 152 file events, 3 offset hunks, 0 fuzz, 0 rejects
    strict git apply: all 55 patches apply without fuzz
    board DTS: cpp RC=0, dtc RC=0, stderr 0/0, DTB 12,848 B sha256 1c200daf...
               totalsize 8-byte aligned in this host-dtc run (pad step not needed)
    DTS contract: console=/serial@1010f000
               flashinfo=hisilicon,luofu-flashinfo hsan,flashinfo_reserved
               reg=80600000 4000 atag-offset=1000
               enable-method=hisilicon,luofu-smp
    DTS series: patch apply RC=0; board DTS byte-identical to the filtered
               target DTS; DTB 12,680 B sha256 2a5eb334... (aligned);
               contract OK; no W23 leak
    PASS

Logs: the same run is committed as `validation/release-line-v4/` and delivered
as `../docs/incoming/upstream-v4/validation/release-line-v4/`.

**Driver compile smoke test (single object, no full build)**

The folded driver was compiled against a reflink copy of the target kernel
build tree (`openwrt-lab-selectorfix-img/build_dir/.../linux-6.18.60`, which
already carries the target patches and a full build) with the OpenWrt GCC
14.4.0 toolchain:

    make ARCH=arm CROSS_COMPILE=arm-openwrt-linux- W=1 \
         drivers/pci/controller/dwc/pcie-luofu.o
    CC      drivers/pci/controller/dwc/pcie-luofu.o
    EXIT=0

No warnings from the driver at W=1.  Log:
`../docs/incoming/upstream-v4/validation/compile/pcie-luofu-compile.log`.

**Not re-run**

- `dt_binding_check`: dtschema is not installed in this session, exactly as in
  the v3 pass; the updated YAML was parsed (PyYAML) and the new properties are
  documented in the schema, but the dtschema run is still owed.  The last
  recorded `dt_binding_check` pass for this binding is the 2026-11-22
  `validation/dt-binding-check.log` run (RC=0).
- full kernel compile: not needed for a one-file driver change; the last full
  build of the byte-identical surrounding stack is the RC=0 record above.
- hardware: the v4 board DTS/driver form is an **active change and has NOT been
  boot-tested**.  One attended boot (recovery armed) remains the gate before the
  fold replaces GP1 as the hardware-validated line.

## Section 34 - 2026-12-09 a119 refresh: v2 form posting-package acceptance, both-forms re-validation, manifest regeneration, and the format-Werror reconciliation

**Lane:** a119-pr1-refresh (D188 action 1, host-only: no router, no bench link,
no UART/TFTP/flash; builds were run on this workstation only).  This section is
the dated record for the PR-1 posting-package refresh.  It supersedes the
"not generated" statements for the v2 form in this directory and in
`submission/README.md`; the historical sections above stay as written.

### 34.1 What changed (the package is now the v2 form)

- **The 30-patch composed v2 form is generated and host-accepted** and is the
  package's recommended posting form (owner approval pending).  The acceptance
  records: [VERIFY-COMPILE](../docs/incoming/upstream-v4/VERIFY-COMPILE.md) +
  `../docs/incoming/upstream-v4/validation/compile-v2/` (30/30 apply,
  `W=1` RC=0 with zero series warnings, `dt_binding_check` 0 schema errors,
  board DTB 12,680 B `2a5eb334...`) and
  [VERIFY-IMAGE](../docs/incoming/upstream-v4/VERIFY-IMAGE.md) +
  `validation/image-v2/` (v2-form image chain `make -j16 world` RC=0,
  byte-reproducible 6,256,959 B image `878593b9...`, structural checks PASS).
- **The v1 form was stale in the tracked tree and is regenerated.**
  `tools/gen-series.py` (default mode) rewrote `series/0001-0026` +
  `01-commit-messages.md` from the current L0 sources: the seven
  binding-example CRG clock fixes (L0 patches 005/006/007/009/010/015/016) had
  landed only in L0, and the tracked v1 patch files carried a stale generation
  artifact (a literal `+$` on added blank lines).  The v1 form is kept as the
  historical review form; **the v2 form is the posting form.**
- **Both forms re-validated** on the pristine linux-6.18.60 tree
  (`~/luofu-reval-20261122/pristine`, `--use-tree`), logs in
  `validation/refresh-2026-12-09/`:

  | form | patches | patch(1) | offsets/fuzz | git am | trees | checkpatch |
  | --- | --- | --- | --- | --- | --- | --- |
  | v1 (historical) | 26 | 26/26 RC=0 | 9 offset hunks, 0 fuzz | 26/26 RC=0 | identical | 0 errors / 73 warnings (default + strict) |
  | v2 (posting form) | 30 | 30/30 RC=0 | 16 offset hunks, 0 fuzz | 30/30 RC=0 | identical | 0 errors / 73 warnings (default + strict) |

  (`tools/gen-series.py --check` is clean for both forms; `compose.py --check`
  10/10 MATCH - re-run in this refresh.)
- **Hash inventories regenerated.**  `validation/sha256sums.txt` now has
  **133 entries** (66 L0 sources + 26 v1 + 30 v2 + 10 composed source diffs +
  DTS-0001), sha256 `396c4d231b75eec82ac01e198840f224c0f7db961cf1907e7c16610e9fd64461`,
  `sha256sum -c` 133/133 OK.  `submission/MANIFEST.sha256` now covers every
  file of the package tree + the two single-source DTS files; the previous
  file (105 entries, 2026-11-25) failed `sha256sum -c` on **13** entries.
  The regenerated manifest verifies clean on **242 entries** (the payload hash
  is recorded in the a119 report, `build/audit/a119-pr1-refresh/REPORT.md`;
  verify with `cd submission && sha256sum -c MANIFEST.sha256`).
- **Target-tree assembly evidence refreshed** (OpenWrt PR-1 side):
  `../docs/incoming/upstream2/validation/assembly/` - the generator
  `assemble-target.sh --manifest` now emits **82 files** (66 patches),
  manifest sha256 `91920260fa344590d6d43d026a7ec171b6d7805113b6fc84d9be706daad67530`;
  the old 85-file manifest listed three files removed by the PR gate
  (`base-files/etc/init.d/heartbeat`, `.../luofu_record_pair`, `Kconfig`)
  and predated the binding-example fixes.  The two dangling `etc/rc.d` symlinks
  for those init scripts were removed from the tracked tree.
- **L0 image rebuilt from the current post-PR-gate tree** (the previous L0
  image `b991f4c4` predated the PR-gate trims by ~20 minutes; gitignored
  evidence in `build/audit/a119-pr1-refresh/`): in a pristine copy of the
  historical build tree (OpenWrt main `27663a0`, linux-6.18.60, OpenWrt GCC
  14.4.0), `make defconfig` + `make target/linux/clean` + `make -j16 world`
  all RC=0, producing a 6,267,199 B sysupgrade image
  `27d2b9fea3072d1a4f64bc1729d4fed1d10d50fcdec168ea531285e78b0e44bc`, kernel
  slice `6fba167b...`, rootfs UBI `dfc602fa...`; `fip-slice.py check` and
  `luofu-image.py check-container` PASS, container payloads byte-identical to
  the build products, image-built DTB/DTBO byte-identical to the v4 records.
  The kernel-config delta vs `b991f4c4` is exactly the five PR-gate CMDLINE
  changes plus the removed bench base-files; the image stays
  `NOT FLASHABLE-UNTIL-INSTALLED`.

### 34.2 The format-Werror record, reconciled and stated honestly

The two v2 acceptance records use different build modes, and both are correct
if read for what they measured:

- **Compile record** (`VERIFY-COMPILE.md` + `validation/compile-v2/`): a
  pristine linux-6.18.60 tree with the 30 v2 patches applied, OpenWrt GCC
  14.4.0, the target-clone merged config (acceptance knobs: 11x
  `CONFIG_LUOFU_*=y`, `CONFIG_WERROR=y`), compiled with
  `make -j16 W=1 zImage`.
  - run A (verbatim config): **RC=2**, and the only errors are **8
    pre-existing format-family warnings in four pristine core files** that no
    series patch touches (`security/keys/proc.c` x4
    `-Wformat-overflow`, `arch/arm/kernel/bios32.c`,
    `net/8021q/vlan.c` x2, `kernel/bpf/helpers.c`); the lane's control is
    that those four files are byte-identical to pristine;
  - run C: **RC=0** with exactly
    `KCFLAGS="-Wno-error=format-overflow -Wno-error=format-truncation -Wno-error=suggest-attribute=format"`
    (`zImage` links, 3,293,392 B) - every other warning class stays under
    `CONFIG_WERROR`, and **zero** warnings or kernel-doc warnings come from
    any series file.
- **Image record** (`VERIFY-IMAGE.md` + `validation/image-v2/`, re-confirmed
  by this refresh's L0 build): the same 30-patch form built through the OpenWrt
  target system at the kernel default **`W=0`**, with `CONFIG_WERROR=y`
  and **no `-Wno-error` anywhere** in the merged kernel config (config sha256
  `2b33f66fcc6411f681ffac166c6bfa889652d64c3a132fd35fb61877cfc3117d`,
  verified in the built tree; count of `-Wno-error` strings = 0),
  `WORLD-RC=0`.  At `W=0` the nine format-family warnings of run A are not
  emitted, so RC=0 does prove no warning was emitted *in this build*, but it is
  a weaker mode than `-W=1`.
- **Reconciliation:** the records do not conflict; they measure different
  warning levels.  The honest statement is: *the v2 form is clean at `W=1`
  with the three format families demoted only for the four untouched pristine
  core files, and the image build is RC=0 at `W=0` with `CONFIG_WERROR=y`
  unsoftened.*  Neither record shows a warning from a series file.  A future
  acceptance run should state the mode explicitly (`W=0` vs `W=1`) next to
  every "zero warnings" claim; the table above is that statement for these
  records.

### 34.3 What is still owed

1. **One attended boot** of the v4 active-DTS change (board DTS `reset-gpios`
   fold), recovery armed - unchanged from section 33.
2. **Path-B bootstrap** for the OpenWrt target PR-1 (target-built image on the
   inactive pair, `platform_do_upgrade` end-to-end) - bench work, see
   `../docs/incoming/upstream2/INSTALL-PATH.md`.
3. **Owner-only:** the real legal name for the kernel DCO `Signed-off-by` /
   MAINTAINERS entry, and the owner's approval of the v2 30-patch form as the
   posted form.  Nothing was sent or pushed by this refresh.
