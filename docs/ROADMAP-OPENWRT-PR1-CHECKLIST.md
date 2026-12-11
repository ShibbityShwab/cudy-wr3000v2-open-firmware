# PR-1 posting checklist and plan - HiSilicon luofu target + Cudy WR3000 v2

> **STATUS: PARKED / DEFERRED (owner directive, 2026-12-11):** do NOT submit anything upstream (OpenWrt or kernel) until we have our own COMPLETELY WORKING local firmware on the unit. This package is frozen as prepared evidence (sha 9be638e8) and will be refreshed only after the local-firmware completeness gate passes. See DECISIONS D297 and the LOCAL-FIRMWARE-COMPLETENESS plan.

<!-- SPDX-License-Identifier: GPL-2.0-only -->

**Status:** host-side verification + posting plan (docs-only; nothing was posted, pushed, or
sent; no legal identity was invented).  **Date:** 2026-12-10.
**Package state verified at:** opensource submodule `00908b26` (the branch is live - the lead
commits on it; re-check `git -C opensource rev-parse HEAD` before executing any step).
**Companion records:** D188 (lane decision), D191 (a119 refresh), a117 audit
(`build/audit/a117-openwrt-scaffold.md`), a119 refresh report
(`build/audit/a119-pr1-refresh/REPORT.md`, sha256 `71e61b2e...`, gitignored),
`docs/upstream/SUBMISSION-STATUS.md` section 0.2, `docs/ROADMAP-OPENWRT.md`.

**What this document is for:** a lead/owner-executable checklist for the two posting surfaces
plus the one bench acceptance gate that remain between the verified host package and PR-1
being sent.  It does **not** change the package.  Owner-only steps are marked `[OWNER]`;
mechanical host work still to be executed is marked `[HOST]`.

---

## 0. One-screen status

| gate | state (2026-12-10) | who |
| --- | --- | --- |
| Package host state (v1/v2 series, assembly, manifests, DTS, release line) | **VERIFIED** - see section 2 | done (this doc) |
| Kernel v2 30-patch review form (recommended posting form) | **READY**; host-accepted; approval as posted form pending | [OWNER] |
| Kernel v1 26-patch form (fallback) | READY (regenerated + re-validated); historical form | [OWNER] picks |
| OpenWrt target PR content (target tree + patch subset) | **DECISION NEEDED + TRIM NOT EXECUTED** (section 3) | [OWNER] + [HOST] |
| DCO `Signed-off-by` + binding `maintainers:` + MAINTAINERS entry | placeholder identity only (128 tracked files) | [OWNER] name/e-mail, then [HOST] regeneration |
| One attended Path-B bootstrap install + `platform_do_upgrade` rollback test | **NOT RUN**; L0 image `27d2b9fe` is NOT FLASHABLE as-is | [OWNER]/bench |
| OpenWrt CI | expected to build the target; naming/signoff rules known (section 7) | review-time |
| Posting | not started; nothing sent | [OWNER] |

**Verdict:** the kernel-series half of PR-1 is postable modulo the DCO identity and the
v2-form approval; the OpenWrt-target half needs the content-scope decision below executed
before it is a normal PR; the bench gate is independent and still open.

---

## 1. What PR-1 is (three separate things - do not conflate)

1. **PR-A - `openwrt/openwrt` target PR** "add HiSilicon luofu target + Cudy WR3000 v2.0
   board DTS": the OpenWrt target directory, board DTS, image recipe and the kernel patch
   subset that target needs (sections 3-4).  This is the "PR-1" of D188.
2. **PR-B - kernel RFC series to upstream lists** (linux-arm-kernel / devicetree / netdev):
   the **v2 30-patch composed review form** (`opensource/upstream/series-6.18/series/v2/`)
   plus the separate **DTS-0001** board-DTS entry (sections 5-6).
3. **Bench acceptance**: one attended Path-B bootstrap install on inactive pair B with
   `platform_do_upgrade` and a rollback test (section 9).  The image already rebuilt from the
   current post-PR-gate tree (6,267,199 B sha256 `27d2b9fe`) is **NOT FLASHABLE** until this
   gate runs.

Order: host prep (section 8 phase 1) -> kernel RFC (phase 2) -> target PR after the
kernel-side dependencies have a home (phase 3) -> bench acceptance (phase 4) -> follow-up
driver PRs (phase 5).  That matches `SUBMISSION-STATUS.md` section 8.

---

## 2. Package state verified in this pass (2026-12-10, host-only)

Commands ran against the repo tree and a pristine `linux-6.18.60` extraction
(`--use-tree`, read-only copies; scratch trimmed after).  Logs:
`build/audit/a119-pr1-refresh/verify-2026-12-10/` (gitignored).

### 2.1 Patch-series integrity

| check | v1 form (`series/`) | v2 form (`series/v2/`) |
| --- | --- | --- |
| patch count / order | 26, `0001`-`0026` | 30, `0001`-`0030` |
| `patch(1)` sequential apply on pristine 6.18.60 | **26/26 RC=0**, 9 hunks with offsets, **0 fuzz** | **30/30 RC=0**, 16 hunks with offsets, **0 fuzz** |
| `git am` | 26/26 RC=0 | 30/30 RC=0 |
| tree equivalence patch(1) vs git am | **identical** | **identical** |
| checkpatch (`--no-tree`, default and strict) | **0 errors / 73 warnings** | **0 errors / 73 warnings** |
| `tools/gen-series.py --check` | clean (26/26 byte-identical to sources) | clean (30/30) |
| `tools/compose.py --check` | n/a | **10/10 MATCH** |
| `validation/sha256sums.txt` | `sha256sum -c`: **133/133 OK** (66 L0 sources + 26 v1 + 30 v2 + 10 composed source diffs + DTS-0001) |
| `submission/MANIFEST.sha256` | `sha256sum -c`: **242/242 OK** (whole package tree + the two single-source DTS files) |

No residual host paths, secrets, vendor blobs or binaries in the posting files
(`series/v2/*.patch` clean of `/home`, `/tmp`, MACs, `.omo-secrets`; 13 non-patch
installed target files all carry SPDX).  The submodule working tree was clean at the verified
HEAD.

### 2.2 Target-tree / DTS / image-recipe presence

- `target-skeleton/` assembles **82 installed files**: **66 kernel patches** + `Makefile` +
  `luofu/{target.mk,config-6.18,config-5.10}` + `image/{Makefile,luofu.mk,luofu-ubinize.cfg}`
  + 4 `base-files` files + 2 DTS/overlay + 3 host tools.  `assemble-target.sh
  --check/--manifest/--verify` all PASS; the tracked manifest is byte-identical to a fresh
  generation (sha256 `91920260...`).
- board DTS `dts/luofu-r116.dts`: **715 lines**, sha256 `6774221e...` (loader hand-off nodes
  present, RC0 `reset-gpios` fold in, retired `wifi-pcie-hog` absent); overlay
  `luofu-r116-overlay.dtso` 90 lines.
- image recipe: uImage -> FIP slice (gate magic `0xd7b7ab1e`, load/entry `0x80608000`) ->
  kernel FIP manifest -> two-volume UBI rootfs (static `squashfs` + empty autoresize
  `rootfs_data`) -> sysupgrade container, fail-closed stages in `image/luofu.mk`;
  **no factory/install stanza** by design.
- release line L1: **55 include / 11 exclude**, 55/55 patch(1), 0 fuzz; DTB 12,848 B
  `1c200daf...`; DTS-0001 `6fa1c690...` compiles to 12,680 B `2a5eb334...`; manifest
  `e077544b...`, INCLUDED `cd7ae90c...` (`validation/release-line-v4/` PASS).
- review surface: 12 `hisilicon,luofu-*` YAML bindings + README under
  `target-skeleton/docs/bindings/` (not installed into the target tree).

### 2.3 Build / image evidence (host)

| record | result |
| --- | --- |
| v2-form compile record (`docs/incoming/upstream-v4/VERIFY-COMPILE.md` + `validation/compile-v2/`) | 30/30 apply; `W=1` `CONFIG_WERROR=y`: run A RC=2 only on 8 pre-existing format warnings in 4 pristine core files; run C RC=0 demoting exactly the 3 format families; **0 series-file warnings**; `dt_binding_check` RC=0, **0 schema errors**, 13 example DTBs; board DTB 12,680 B `2a5eb334...` |
| v2-form image chain (`VERIFY-IMAGE.md` + `validation/image-v2/`) | `make -j16 world` RC=0; byte-reproducible image **6,256,959 B `878593b9...`**; slice `e93b0f1b...`; rootfs `927c00d4...`; container payloads byte-identical; second clean+world identical |
| L0 image rebuilt from the current post-PR-gate target (a119; `build/audit/a119-pr1-refresh/REPORT.md`) | **6,267,199 B `27d2b9fe...`**, slice `6fba167b...`, rootfs `dfc602fa...`, DTB/DTBO = v4 records; `fip-slice.py check` + `luofu-image.py check-container` PASS; deterministic (2 clean builds); `CONFIG_WERROR=y` with **0 `-Wno-error`**; **never booted; NOT FLASHABLE-UNTIL-INSTALLED** |

**Image reproducibility caveat [important for PR-A]:** the a119 L0 image was built with the
historical lab tree's existing `.config` (`CONFIG_KERNEL_DEVMEM=y`) and the tree-local
`M target/linux/generic/config-6.18` DEVMEM line.  The posted `luofu/config-6.18` is
submission-clean (`# CONFIG_DEVMEM is not set`, CMDLINE scrubbed, no bench gates), so a
**fresh OpenWrt build from the PR will not reproduce `27d2b9fe`** - upstream CI results are
the authoritative CI evidence; `27d2b9fe` is lab/bench evidence for the target recipe.

### 2.4 DCO / identity state

- Every v2 patch carries `From: ShibbityShwab <18537102+ShibbityShwab@users.noreply.github.com>`
  and `Signed-off-by: ...` with that GitHub noreply identity; `02-maintainers-proposal.md`
  explicitly labels it a **placeholder for DCO purposes**; the 12 in-patch + 12 review-surface
  YAML `maintainers:` fields carry the same placeholder.
- Inventory: **128 tracked files** contain the placeholder (sources: 36 `commit-messages*`
  templates, 12 L0 source patches, 12 review-surface YAMLs,
  `02-maintainers-proposal.md`/`00-cover-letter.md`/`01-commit-messages.md`, and
  `tools/gen-series.py` `IDENT`; generated outputs: 26 v1 + 30 v2 patches + generated
  message docs).  Replacement procedure: section 6.
- **OPENWRT SIDE HARD RULE:** OpenWrt `formalities.json` at submission-time main has
  `"check_noreply_email": true` and `"check_signoff": true` - a GitHub noreply e-mail in
  the PR commits will be flagged.  The owner **must** use a real legal name + non-noreply
  e-mail.

### 2.5 Stale/leftover-state check

- No uncommitted drafts in the opensource submodule at the verified HEAD; the a119 refresh is
  committed (D191).
- Historical "v2 not generated" statements in `04/05/06` and `SUBMISSION-STATUS` sections
  0/0.1 are explicitly marked **(superseded 2026-12-09)** in place; no action needed.
- Pre-existing dangling symlinks under `docs/incoming/wifi-image-*/build-evidence/...`
  (rootfs-extract evidence) are unrelated to PR-1 and not in any posting path.
- Two package-content items found (section 10): `luofu/config-5.10` is assembled but is
  reference-only and should not be posted; `014` is a separate patch (not folded into
  `004` as `SUBMISSION-STATUS` 8.1 assumed).

---

## 3. PR-A content scope - the one decision that still changes files [OWNER] + [HOST]

The scaffold is **two things at once**: the L0 lab build source (66 patches, 82 installed
files, the tested image) and the proposed upstream PR content (`SUBMISSION-STATUS` 8.1:
target tree + **minimal boot subset** 001, 002/003, 004(+014), 005, 010, 011, 018, 019).
They are not the same tree.

| option | content | pro | con |
| --- | --- | --- | --- |
| **A - post the L0 stack as-is** | all 66 patches + the 82-file assembly | matches the tested image and all existing evidence; zero new host work | carries bench diagnostics/gates (028/029/030/033-035/037/039/062-065), the gated PIE/LSW/GEMAC drafts (009/015/016/020-026), `058` (bench canonical config) and `config-5.10`; reviewers will object |
| **B - trim to the 8.1 minimal subset (recommended)** | target tree + patches `001, 002, 003, 004, 005, 010, 011, 018, 019` (+ decide `014` fold), `config-6.18`, image recipe, board DTS/overlay, board base-files, 3 host tools | reviewer-clean, matches `SUBMISSION-STATUS` 8.1 and `PR-READINESS` gates 1-5 | [HOST] trim + rebuild + re-verify the image from the trimmed tree (~0.5 d); the bench image must then be rebuilt before the Path-B test |

If option B: drop `luofu/config-5.10` (reference only), drop ALL `patches-6.18/` outside the
9-patch subset (keep `014` only if the owner wants the polarity fix as a separate patch in
PR-1), drop the `test-*.sh` / `build-kernel-slice.sh` helpers the assembler does not
install, and keep the review-surface YAMLs as review artifacts (not installed).  Then re-run
`assemble-target.sh --apply` into a clean OpenWrt tree,
`make target/linux/clean && make -j16 world`, and refresh the assembly manifest.

**Nothing else in this checklist depends on A-vs-B**; all posting text has a
`[OWNER: A/B]` slot.  Option A can post immediately after the owner gates; option B adds
the host work above and (strictly) invalidates `27d2b9fe` as the PR image.

---

## 4. PR-A: `openwrt/openwrt` target PR - exact description (owner fill-ins marked)

**Title:** `target: add hisilicon/luofu and the Cudy WR3000 v2 (board R116)`

**Branch:** one branch, one commit per logical content unit (at minimum: target skeleton +
board DTS + image recipe/tools); every commit ends with
`Signed-off-by: [OWNER: legal name] <[OWNER: e-mail]>`.  OpenWrt CI enforces sign-off, no
noreply e-mail, subject <= 80 chars (soft 60), body lines <= 100, no merge commits.

**PR body:**

```markdown
Add a new OpenWrt target for the HiSilicon Hi5671Y "luofu" SoC and the Cudy
WR3000 v2.0 (board R116).  The retail enclosure can say "v1"; the PCB is the
luofu v2 design, not the MediaTek MT7981 v1 design.

Target: target/linux/hisilicon (BOARD:=hisilicon, SUBTARGET:=luofu,
CPU_TYPE:=cortex-a9, KERNEL_PATCHVER:=6.18)
Device: cudy_wr3000-v2 (board R116; device DTS luofu-r116)

Image handling: the stock U-Boot only boots the vendor FIP container, so the
recipe wraps zImage into a legacy uImage (load/entry 0x80608000, TEXT_OFFSET
0x00608000) + a FIP trailer regenerated from our own base DTB + loader-match
overlay (gate magic 0xd7b7ab1e), writes the squashfs rootfs into a static UBI
volume with an empty autoresize rootfs_data volume, and emits a sysupgrade
container.  There is deliberately **no factory/install stanza**: the install
path has not been executed end-to-end yet.

Board DTS: provided by this PR as target/linux/hisilicon/dts/luofu-r116.dts
(the same content is posted to linux-arm-kernel as a separate kernel DTS patch,
because the SMP bring-up depends on the /aliases/console + flashinfo reserved
memory loader hand-off nodes).

[OWNER: choose one and delete the other]
[OWNER-A] The kernel patch subset in this PR is the target's current L0 stack
(66 patches); it includes the driver work in progress and bench diagnostics.
[OWNER-B] The kernel patch subset in this PR is the minimal boot subset: 001,
002, 003, 004 (+014), 005, 010, 011, 018, 019.  The remaining drivers and
bench-only patches are follow-up PRs.

What is NOT included / not claimed:
- Wi-Fi: NOT supported.  The only radio stack is the vendor 5.10 binary over a
  closed firmware; the GPL source request is unanswered.  Board page must
  state "[X] not supported".
- Native LSW/PIE Ethernet forwarding: separate project, not a PR-1 claim.
- Install path: unproven; no factory image, no platform_do_upgrade claim.

Build/verification (host): assembled and built in an OpenWrt main tree
(linux-6.18.60, GCC 14.4.0); make defconfig + make target/linux/clean +
make -j16 world RC=0; fip-slice/container structure re-parsed from the built
bytes.  [OWNER: attach the current evidence pointer/hash after the content
decision; do not claim a hardware boot of this PR image.]

Signed-off-by: [OWNER: legal name] <[OWNER: e-mail]>
```

**CI expectation:** `Build Kernel` runs on `target/linux/**` changes; add label
`ci:kernel:hisilicon:luofu` / `ci:target:hisilicon:luofu` (formats used by
`.github/workflows/label-kernel.yml` / `label-target.yml`; the comment example is
`ci:target:x86:64`) to force a full target/kernel build.  `build-pr-profile` and
`llm-review` run automatically.  Expected reviewer comments: custom host tools in
`scripts/` (justify target-build tooling), the binding review surface being outside the
tree, and the LED nodes' legacy `label = "oem:green:...";` syntax (project llm-review rule
prefers `color`/`function` - mechanical cleanup, section 10).

---

## 5. PR-B: kernel RFC series - exact plan (POSTING FORM PENDING OWNER)

**Recommended form:** the **v2 30-patch composed form** (`series/v2/`), generated from L0
by `tools/gen-series.py --v2` (compose 10/10 MATCH), posted as **one RFC series for
direction** plus the separate **DTS-0001** entry.  The one-page cover email is
`submission/cover-email-draft.md` (v2, ready to fill in); the v1 26-patch form is the
fallback if the owner rejects v2 (regenerated and validated, but the historical form).

**Subject (cover):** `[RFC PATCH 00/30] ARM: hisilicon: add Hi5671Y "luofu" (Cudy WR3000 v2) platform and driver support`

**To:** linux-arm-kernel@lists.infradead.org, devicetree@vger.kernel.org,
netdev@vger.kernel.org  **Cc:** the maintainers from `02-maintainers-proposal.md` +
`scripts/get_maintainer.pl` output + linux-kernel for the cover.

**Alternatives the owner may prefer:** (i) split per `SUBMISSION-STATUS` section 8.2
(core arm-soc RFC 0001-0003 first, then per-subsystem series, MAINTAINERS patch, bindings
split one-per-driver, SMP 0018 + DTS-0001 last); (ii) post only the ready-for-review group
(0004/0005/0007/0008/0012/0014/0019).  Both need posting-form edits (split, renumber,
per-series cover) - not done here; the bundle is built for the single 30-patch RFC form.

**Mechanics at send time:**
- [HOST] add RFC prefixes as appropriate (`[RFC PATCH NN/30]`); the per-patch status marks
  (RFC / draft) are already in the bundle's `01-commit-messages` documents;
- [HOST] wrap **DTS-0001** as a proper mail patch: it is currently a bare unified diff - it
  needs its own commit message + `[RFC PATCH 1/1]` subject + `Signed-off-by:`;
- [HOST] `git send-email --dry-run` first; check From/SoB identity and no Bcc;
- [OWNER] confirm the posted form (v2 recommended) and whether one RFC or split;
- **do not** attach the notebook/public repo; post the patches and cover text only.

---

## 6. DCO `Signed-off-by` / MAINTAINERS block - owner fills, host regenerates

**Owner input required (exact):**

```
Legal name:        [OWNER: real legal name - the DCO is a real-name certificate]
E-mail:            [OWNER: real e-mail, NOT a github noreply address]
Git author line:   [OWNER: legal name] <[OWNER: e-mail]>
MAINTAINERS S:     [OWNER: Maintained | Supported]   (recommend: Maintained)
```

**MAINTAINERS placeholder block** (add as its own patch, first or last in the series; the full
pattern list is `02-maintainers-proposal.md` lines 28-65):

```
HISILICON LUOFU (Hi5671Y) ARM SOC
M:	[OWNER: legal name] <[OWNER: e-mail]>
L:	linux-arm-kernel@lists.infradead.org (moderated for non-subscribers)
L:	linux-kernel@vger.kernel.org
S:	[OWNER: Maintained]
F:	arch/arm/mach-hisilicon/
F:	arch/arm/boot/dts/hisilicon/luofu-*
... (the remaining F: patterns verbatim from 02-maintainers-proposal.md)
```

**Replacement inventory** (all 128 tracked files with the placeholder; the authoritative list
is `git grep -l '18537102+ShibbityShwab@users.noreply.github.com'` in opensource):

| source of truth | files | how to replace |
| --- | --- | --- |
| `tools/gen-series.py` `IDENT` constant | 1 | set `IDENT = "[OWNER: legal name] <[OWNER: e-mail]>"` |
| `commit-messages/*.txt` + `commit-messages/v2/*.txt` `Signed-off-by:` lines | 36 | replace the identity string in every template |
| L0 source patches' YAML `maintainers:` fields | 12 | replace in `patches-6.18/*.patch` |
| review-surface YAML copies | 12 | replace in `target-skeleton/docs/bindings/*.yaml` |
| `00-cover-letter.md`, `01-commit-messages.md`, `02-maintainers-proposal.md` | 3 | replace text; MAINTAINERS `M:` line gets the real pair |
| generated outputs (`series/`, `series/v2/`, generated message docs) | - | do **not** hand-edit; regenerate |

**Regeneration + re-verification (host, ~0.5 d; no device):**

```sh
cd opensource/upstream/series-6.18
python3 tools/gen-series.py                 # v1 form + 01-commit-messages.md
python3 tools/gen-series.py --v2            # v2 form + series/v2/01-commit-messages.md
# then the a119-style inventory refresh:

#   validation/sha256sums.txt: recompute all 133 entries
#   submission/MANIFEST.sha256: regenerate over the package tree (242 entries)
# re-run: tools/run-validation.sh (v1), run-validation.sh --series series/v2,
#         tools/gen-series.py --check, tools/compose.py --check
# verify: git grep -l '18537102+ShibbityShwab' must return NOTHING
```

The DTS-series patch and the target tree carry no `Signed-off-by` themselves; the SoB is
added when the owner commits/creates the mail patches and the OpenWrt PR branch commits
(OpenWrt CI `check_signoff`/`check_signature` and the kernel DCO both apply).

---

## 7. CI / lint expectations (what review and CI will run)

**Kernel series (mailing list):**
- `scripts/checkpatch.pl` on every patch: current record **0 errors / 73 warnings** (default
  and strict) - expected and documented; do not claim "clean"; reviewers may ask to reduce.
- `make ARCH=arm dt_binding_check DT_SCHEMA_FILES="hisilicon,luofu-"`: current record RC=0,
  **0 schema errors**, 13 example DTBs (`docs/incoming/upstream-v4/validation/compile-v2/`).
- board DTS: `cpp` + `dtc` plain/strict/`-W1` RC=0, DTB 12,680 B `2a5eb334...`; full
  **`dtbs_check` against submission-time mainline is still owed** (run once the series is
  rebased on the mainline of the day).
- `W=1` compile: RC=0 with the documented 3-family demotion for 4 pristine core files only;
  no series-file warnings.  Image build: `W=0` `CONFIG_WERROR=y` unsoftened - the two
  records are reconciled in `04-validation.md` section 34 and `VERIFY-*.md`.
- `scripts/get_maintainer.pl` on every new file must return the MAINTAINERS entry after the
  identity patch; `git am` 30/30 and `patch(1)` 0 fuzz are the accepted apply records.
- DCO: every patch From/SoB identity must be the real owner identity before sending.

**OpenWrt target PR:**
- CI: `Build Kernel` (target/linux/** changes) and optionally a forced
  `ci:kernel:hisilicon:luofu` / `ci:target:hisilicon:luofu` label run;
  `build-pr-profile` and `llm-review` run automatically.
- `formalities.json` at submission-time main: sign-off required, signature required,
  **no GitHub noreply e-mail**, no merge commits, subject <= 80 chars (soft 60), body lines
  <= 100, release notes required.  Check `git log --format='%an <%ae>' upstream..HEAD` and
  fix identities before opening the PR.
- Local full-build evidence to quote: assembled tree `make defconfig` +
  `make target/linux/clean` + `make -j16 world` RC=0, image structural checks PASS
  (L0 image `27d2b9fe`; v2-form image `878593b9` for the kernel form's target build).
- Expected reviewer comments (mechanical, not blockers): legacy LED `label = "...";` syntax
  (use `color`/`function` per `.github/llm-review-rules.md`), custom `scripts/` tooling
  justification, the binding review surface being outside the tree, `014` folding, and
  `config-5.10` not belonging in the posted tree.

---

## 8. Ordered posting steps

**Phase 0 - owner decisions (nothing sent; no files changed) [OWNER]**
1. Provide the legal name + e-mail (+ MAINTAINERS `S:` choice).
2. Approve the **v2 30-patch form** as the posted kernel form (or v1).
3. Choose **PR-A content scope A (L0 as-is) or B (8.1 minimal subset)**.
4. Approve single-RFC vs split kernel posting form (single 30-patch RFC recommended for the
   first direction round; split is the reviewer-friendlier follow-up).
5. Schedule the bench session and approve the Path-B install experiment.

**Phase 1 - host prep (no device; [HOST], after 1/2/3)**
6. Execute the identity replacement + regeneration (section 6); refresh sha256sums +
   MANIFEST; re-run both validations and `gen-series.py --check`/`compose.py --check`.
7. Create the MAINTAINERS patch (own file/patch) and the DTS-0001 mail wrapper (section 5).
8. If option B: trim the target tree (section 3), rebuild + re-verify the image, refresh the
   assembly manifest.
9. Final pre-post gate: `git grep` placeholder empty; manifests verify; nothing uncommitted
   except the intended posting branch; record the final posted-form hashes in the submission
   README/manifest (a119 procedure).

**Phase 2 - kernel RFC [OWNER + HOST, no device]**
10. `git send-email --dry-run` the cover + 30 patches + DTS-0001 (+ MAINTAINERS patch) to the
    lists above; verify threading, From/SoB, subject prefixes and recipients.
11. Send.  Record Message-IDs and posted-form hashes in the ledger/EVIDENCE-INDEX.

**Phase 3 - OpenWrt target PR [OWNER]**
12. Branch from submission-time `openwrt/openwrt` main; commit target + DTS + image
    recipe/tools (+ chosen patch subset) with real SoB; open the PR with the section-4 body;
    add the CI label; answer review.

**Phase 4 - bench acceptance [OWNER/bench]**
13. One attended Path-B bootstrap install on inactive pair B (recovery armed): boot gates
    (our Data Size/Image Name, 2 CPUs, `board_name=cudy,wr3000-v2`, LAN/SSH/overlay), then
    `platform_do_upgrade` end-to-end with read-back and a rollback test; only then drop the
    NOT-FLASHABLE marker and update the board page/PR text.
14. Record the result in the ledger and the target README/RELEASE-NOTES.

**Phase 5 - after direction/acceptance**
15. Follow-up driver PRs per `SUBMISSION-STATUS` 8.1 (PR-2..N), kernel series split per 8.2,
    `dtbs_check` against mainline, binding split + MAINTAINERS refresh; Wi-Fi stays out.

---

## 9. OWNER-ONLY gates (explicit; nothing can be posted past these)

1. **Real legal name + e-mail** for the kernel DCO `Signed-off-by` and the MAINTAINERS
   entry (and for the OpenWrt PR commits; noreply e-mail is rejected by OpenWrt CI).  The repo
   placeholder identity is not a legal identity and must not be sent.
2. **Approval of the v2 30-patch form** (`series/v2/`) as the posted kernel form (v1 is the
   fallback/historical form).
3. **One attended Path-B bootstrap install** on inactive pair B (recovery armed) with
   `platform_do_upgrade` + **rollback test**; the L0 image **6,267,199 B `27d2b9fe`** is
   deterministic but **NOT FLASHABLE** as-is and has never booted.
4. **Content-scope approval for PR-A** (full L0 stack vs 8.1 minimal subset) - owner decision,
   after which the trim/rebuild is host work.
5. **Approval of the single-RFC vs split kernel posting form** (and whether Wi-Fi stays
   "[X] not supported" - recommended yes).

---

## 10. Blockers / open items found by this verification

1. **PR-A content scope is undecided and the trim is not executed** (section 3).  The
   scaffold currently posts the lab L0 stack, not the `SUBMISSION-STATUS` 8.1 minimal PR-1
   subset; this is the main non-owner gap between "package verified" and "normal upstream PR".
   Option B needs ~0.5 d host work + image rebuild.
2. **`luofu/config-5.10`** is installed by the assembler (reference-only, 5.10 vendor
   config); it should not be in the posted target tree (host, trivial).
3. **`014` is a separate patch**, not folded into `004` (the 8.1 text assumed the fold);
   decide keep-as-separate vs fold (host).
4. **MAINTAINERS patch and DTS-0001 mail wrapper do not exist yet** as postable files; both
   are host-mechanical and depend on the owner identity (section 6).
5. **Image reproducibility caveat** (section 2.3): `27d2b9fe` carries the lab tree's DEVMEM
   setting; a clean OpenWrt build from the PR will differ.  Quote CI results, not the lab sha,
   as the PR build evidence.
6. **`dtbs_check` against submission-time mainline is still owed** (dt_binding_check on the
   submission form passed).
7. **73 checkpatch warnings** are documented; acceptable for RFC but reviewers may ask to
   reduce - do not describe the series as checkpatch-clean.
8. Historical superseded statements in `04/05/06`/`SUBMISSION-STATUS` are already marked in
   place; no action.  The submodule is live (lead commits) - re-verify HEAD before posting.

---

## 11. Evidence pointers and reproduction

| claim | pointer |
| --- | --- |
| package state, manifests, DCO inventory | this doc section 2; logs `build/audit/a119-pr1-refresh/verify-2026-12-10/` (gitignored) |
| a119 refresh (image `27d2b9fe`, manifests, docs) | `build/audit/a119-pr1-refresh/REPORT.md` sha256 `71e61b2e...`; D191 |
| definitive per-item submission checklist | `opensource/docs/upstream/SUBMISSION-STATUS.md` (section 0.2 current; section 8 split) |
| target PR gates | `opensource/docs/incoming/upstream2/PR-READINESS.md` |
| kernel v2 form + acceptance | `opensource/upstream/series-6.18/{README.md,04-validation.md}`; `opensource/docs/incoming/upstream-v4/{VERIFY-COMPILE,VERIFY-IMAGE}.md` |
| cover letter / PR text | `upstream/series-6.18/submission/cover-email-draft.md`, `00-cover-letter.md` |
| identity proposal / MAINTAINERS block | `upstream/series-6.18/02-maintainers-proposal.md` |
| target assembly / image recipe | `opensource/target-skeleton/`, `docs/incoming/upstream2/validation/assembly/`, `docs/incoming/upstream2/INSTALL-PATH.md` |
| reproducible verification of section 2 | `tools/gen-series.py --check`; `tools/compose.py --check`; `tools/run-validation.sh [--series series/v2] --use-tree <6.18.60>`; `sha256sum -c validation/sha256sums.txt`; `(cd submission && sha256sum -c MANIFEST.sha256)`; `assemble-target.sh --check/--manifest/--verify`; `tools/check-release-line.sh` |

---

## 12. Prohibitions (do not violate while executing this checklist)

- Do not post, push, open a PR, or send mail from this notebook; posting is an owner action
  after the gates above.
- Do not invent a legal name/e-mail, and do not substitute a GitHub noreply address for DCO.
- Do not add vendor blobs/binaries, firmware, calibration data, per-unit MAC/serial values or
  secrets to any posted file (they are not in the package; keep it that way).
- Do not publish/link the notebook to support a posting; the patches and the PR text are the
  only artifacts that leave this repo.
- Do not claim an upstream Tested-by/Reviewed-by, a hardware boot of the PR image, Wi-Fi
  support, or an install path before the bench gate passes.

---

*This document is docs-only and host-only.  It was produced without posting anything, without
using a real identity, and without touching the device.*
