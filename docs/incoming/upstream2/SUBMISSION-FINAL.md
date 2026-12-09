# Upstream submission - the final package assessment (the goal round 67)

<!-- SPDX-License-Identifier: GPL-2.0-only -->

**Status:** 2026-11-27. This page is the submission-lane's final reconciliation after the
2026-11-27 bench day. It does not replace `docs/upstream/SUBMISSION-STATUS.md` (the
definitive per-item checklist); it records what changed and what a posting would carry.

## What is now TRUE (the 2026-11-27 day)

1. **The target assembles and a full image builds byte-reproducibly** - the 85-file target,
   the board DTS (the DTB `1c200daf`, the 24/24 board contract), `make -j16 world` RC=0, the
   6,267,199 B image `b991f4c4`. (Host-built, never booted on a device.)
2. **All five host-doable PR gates are CLEARED** - the bench-only base-files removed, the
   Kconfig stub deleted, the package lists decided, the `config-6.18` submission-clean (the
   lab gates + the rootfsb + the CMDLINE_FORCE + the DEVMEM removed), the stale comments fixed.
3. **The PCIe review items are documented** (`upstream2/PCIe-REVIEW.md`).
4. **The DT bindings are extracted and validated** - the 12 `hisilicon,luofu-*` YAMLs in
   `target-skeleton/docs/bindings/`, all parsing as valid YAML, as the review surface.
5. **The install path is honestly split** (`upstream2/INSTALL-PATH.md`): Path A (the bench
   image #3's rootfs-only install) executed and accepted; Path B (the target sysupgrade +
   the kernel-slot write + the A/B selector) never run.

## What PR-1 would carry (ready for a reviewer)

The target + the board DTS + the minimal boot plumbing (the mach 001, the TEXT_OFFSET 002/003,
the CRG 004 (+014 folded), the watchdog 005, the restart 010, the pinctrl 011, the SMP 018, the
clock tree 019) + the three host tools + the per-board `config-6.18`. The bindings ride as their
own review surface (the extracted YAMLs). The bench-only material is gone.

## What PR-1 still needs (updated 2026-12-09; the owner decisions, not editing)

1. **The MAINTAINERS entry + the real Signed-off-by identities** (the owner).
2. **The dtbs_check against the submission-time mainline** (the expected `wifi-pcie-hog`
   warning is documented; the check itself needs the mainline's dt-schema).
   **Partially superseded:** the v2 form's `dt_binding_check` now runs with 0 schema
   errors (`../upstream-v4/VERIFY-COMPILE.md`); the full board-DTS `dtbs_check` against
   submission-time mainline is still owed.
3. ~~**The v2 review form generation**~~ - **DONE 2026-12-09 (a119):** the 30-patch
   composed form (`../../upstream/series-6.18/series/v2/`) is generated and
   host-accepted (30/30 apply, compile+dt_binding_check+image chain PASS; v1 is
   historical).  The owner must approve it as the posted form; the refreshed
   package is `../../upstream/series-6.18/submission/`.
4. **The one attended boot of a target-built image** (the install Path B bootstrap)
   - unchanged, still owed.
5. **The owner publication decisions** (history purge / curated repos, DCO,
   COPYING/CONTRIBUTING, link fixes).

## The verdict

**The target/DTS/image/PR-1 material is in genuine review form on every host-checkable axis.**
**2026-12-09 update:** the v2 form generation is done and host-accepted, the manifest/assembly
stale entries are fixed and the L0 image was rebuilt from the post-PR-gate tree (image
`27d2b9fe...`, 6,267,199 B - still never booted).  What remains is: the owner identities and
the v2-as-posted-form approval, the submission-time dtbs_check, and the bench-attended Path-B
bootstrap.  The submission cannot be posted today only because of those owner/bench gates;
nothing in PR-1's host scope is unreviewed, and the bench-only material is out of scope.
