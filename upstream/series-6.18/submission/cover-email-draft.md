# Cover-email draft (v2 RFC form) - DO NOT SEND FROM THIS NOTEBOOK

- **Status:** draft for the owner to review and send manually if they choose.
  No account, list subscription or email transport is part of this package.
- **Form:** **v2 30-patch composed review form** (`../series/v2/`) + the
  DTS-series entry DTS-0001 (2026-12-09 PR-1 posting-package refresh).  Nothing
  below is invented; the numbers are the ones recorded in `../04-validation.md`
  (section 34), `../05-release-line.md` (section 16) and
  `../../../docs/incoming/upstream-v4/{VERIFY-COMPILE,VERIFY-IMAGE}.md`.
- **No Tested-by/Reviewed-by/Acked-by is claimed** (see `TESTED-BY-POLICY.md`).
- **Owner gate before sending:** a real legal name/address for the
  `Signed-off-by` (the patches currently carry the documentation placeholder
  identity) and the owner's approval of the v2 form as the posted form.

**Subject:** `[RFC PATCH 00/30] ARM: hisilicon: add Hi5671Y "luofu" (Cudy WR3000 v2) platform and driver support`

**To:** linux-arm-kernel@lists.infradead.org, devicetree@vger.kernel.org,
netdev@vger.kernel.org

**Cc:** the maintainers listed in `../02-maintainers-proposal.md` (plus the
devicetree and netdev maintainers for their subsystems).

---

Hi,

This is an **RFC, not a merge request**.  It is the first public review round
for a 30-patch kernel series adding support for the HiSilicon Hi5671Y "luofu"
SoC and the Cudy WR3000 v2.0 (board R116): ARM machine/Kconfig/early boot, CRG
clock-reset, watchdog, FMC SPI-NAND, MDIO + four PHYs, five GMACs, pinctrl,
PCIe host, thermal sensor, PIE packet engine, the internal LSW switch
(including the EQM queue-manager, PFE/IFC and NAPT initialization stages), the
restart and A/B boot-selector drivers, and the SMP bring-up patch.

The series is deliberately split by readiness in patch 00/30: core platform
(first direction review), ready-but-draft drivers, and RFC/do-not-merge drafts
(PIE, LSW, GEMAC front end, restart, PCIe).  Several entries are composed from
related lab patches so that one reviewable change owns one file set; the
composition is recorded in `opensource/upstream/compose/`.  Individual patches
are marked RFC or do-not-merge in the series descriptions.  Please treat the
RFC group as a request for direction, not as code ready to merge.

**DTS dependency.**  SMP correctness depends on a devicetree contract the stock
bootloader consumes before Linux runs (`/aliases/console` and
`/reserved-memory/flashinfo@80600000`).  The kernel form is kernel-only, so
the board devicetree ships as the separate DTS-series entry **DTS-0001**
(`../dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch`,
sha256 `6fa1c690...`, 703-line filtered payload); it must be posted together
with kernel patch 0018.  0018 without the DTS contract is inert.  The base DTB
totalsize needs 8-byte alignment for the stock bootfip gate-word load; the
target build pads it with `pad-dtb.py` (12,680 B DTB, sha256 `2a5eb334...`;
see `../06-dts-series-dependency.md`).

**What has been validated (host-only):**

- **The 30-patch form applies:** 30/30 with both `patch(1)` (16 hunks with
  offsets, 0 fuzz, 0 rejects) and `git am`, and the two resulting trees are
  identical.  The v2 form is regenerated/pinned by `tools/gen-series.py`
  (`--check` verifies v1 26/26 and v2 30/30 byte-for-byte) and the composed
  entries by `tools/compose.py --check` (10/10 MATCH).
- **checkpatch:** 0 errors / 73 warnings, both default and `--strict`.
- **Compile:** full `W=1` compile on the target toolchain (OpenWrt GCC 14.4.0)
  with `CONFIG_WERROR=y` is RC=0, and **zero** warnings come from any series
  file.  Three format-warning families are demoted because they fire in four
  pre-existing pristine core files untouched by the series; this is recorded
  explicitly, not hidden (see `../04-validation.md` section 34).
- **Bindings and DTS:** `dt_binding_check` with zero schema errors; board DTB
  12,680 B `2a5eb334...`; the release-line validator passes 55/55 with 0 fuzz
  and the DTS contract check is clean.
- **Image chain:** the v2-form target build completes `make -j16 world` RC=0
  and produces a byte-reproducible 6,256,959 B sysupgrade image
  (`878593b9...`) whose FIP slice, UBI rootfs and container pass their
  independent structural checks.  This is an image of the *target's* lab patch
  stack, not a claim that the kernel form builds an OpenWrt release.

There is **no** upstream Tested-by: the only hardware evidence is
target-image bench evidence from this board (DTS-purpose image 6e9c54d0:
stock loader staging PASS, 2 CPUs, `GIC-0 29 Level twd`, cmdline
ubi.mtd=rootfsb + project marker; previous baselines c3ef2a50, f6685b80,
7421bb7a; PCIe link and both Hi5622 endpoints enumerate).  The v4
`reset-gpios` change to the board DTS is host-validated but **awaits its one
attended boot** [U]; host checks are necessary but not sufficient.  Wi-Fi is
**[X] out of scope** for this wired-first series: the vendor firmware is
closed and the GPL source request is unanswered, and nothing in this series
claims Wi-Fi support.

**Documented hardware blockers:** all the loader/hardware contract blockers
that were tracked individually are closed by boot-tests (TWD level-high
f6685b80; MAC/switch/compatible c3ef2a50; `hsan,flashinfo_reserved`
loader binding 6e9c54d0).  Pinctrl consumer states, consumer clocks, the A/B
selector protocol beyond the measured cell, LED description, thermal support
and the native LSW/PIE data path remain explicitly out of scope or [U].
The remaining review items (per-patch RFC/do-not-merge markings, binding
split, `acp-gate`) are normal RFC content.

I would welcome comments on the split, the composition (one entry owning one
file set) and the RFC group; I am not asking for a merge in this round and I
will not add a Tested-by that no independent party gave.

Thanks,
[owner name/email]
