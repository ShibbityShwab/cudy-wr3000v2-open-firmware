# Upstream submission package - luofu 6.18 kernel series

**Status: DOCUMENTATION-ONLY PACKAGE / RFC.  Nothing has been submitted
anywhere.**  This directory is a dry-run hand-off bundle for the owner to review
and, if they choose, send manually; it contains no accounts, no email transport
and no list subscription.  **Package form: the v2 30-patch composed review form
(`../series/v2/`) + the DTS-series entry DTS-0001.**  The v2 form is the
recommended posting form; the owner still has to approve it as the posted form
(see "Owner-only blockers" below).

> **2026-12-09 PR-1 posting-package refresh (a119, host-only; nothing was
> sent).**  The v2 30-patch form is **generated and host-accepted**: 30/30
> patch(1) + `git am` (identical trees), checkpatch 0 errors / 73 warnings,
> full `W=1` kernel compile RC=0 (zero warnings from any series file; the only
> demotions are the three format families in four **pristine core** files - the
> record and its reconciliation with the image build are in
> `../04-validation.md` section 34, `../VERIFY`-equivalent lane docs
> `../../../docs/incoming/upstream-v4/VERIFY-COMPILE.md` and
> `VERIFY-IMAGE.md`), `dt_binding_check` with zero schema errors, board DTB
> 12,680 B `2a5eb334...`, and the v2-form OpenWrt image chain
> (`make -j16 world` RC=0, byte-reproducible 6,256,959 B image
> `878593b9...`).  The **v1 forms were regenerated from the current L0
> sources** and re-validated in the same refresh (they had landed only in L0
> and the tracked files were stale): v1 26/26 patch(1) + `git am`, checkpatch
> 0 errors / 73 warnings - see `../validation/refresh-2026-12-09/`.  The hash
> inventories were regenerated: `MANIFEST.sha256` now covers every file of
> this package tree (the previous file had 13 stale hashes) and
> `../validation/sha256sums.txt` has 133 entries, all verifying.  Remaining
> work is the **one attended boot** of the v4 active-DTS change (and, for the
> OpenWrt target PR-1, the Path-B bootstrap) plus the owner-only decisions.

## Current state (2026-12-09 refresh; previous records 2026-11-29 v4)

| item | value |
| --- | --- |
| posting form (L2) | **v2 composed form, 30 patches** in `../series/v2/` (19 entries 1:1 from L0, 11 composed from 16 L0 patches by `tools/compose.py`; `gen-series.py --check` verifies v1 26/26 and v2 30/30 byte-for-byte).  The per-entry messages are in `../series/v2/01-commit-messages.md`; the composed source diffs are pinned under `../series/v2/source/`. |
| historical form (L2 v1) | `../series/` 26 patches, kept for provenance; regenerated 2026-12-09 from the fixed L0 sources and re-validated (26/26, 0 fuzz, 0 errors / 73 warnings).  **Do not post the v1 form.** |
| DTS-series entry | **DTS-0001 v4** `../dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch`, sha256 `6fa1c690...` (the 715-line single-source board DTS after the release-line W23 filter; RC0 `reset-gpios` fold in, `wifi-pcie-hog` retired).  Post with kernel patch 0018. |
| single-source board DTS | 715 lines, sha256 `6774221e...` (RC0 node carries `reset-gpios = <&porta 20/21/28 GPIO_ACTIVE_LOW>` + 20 ms/100 ms timings).  Active-DTS change not yet boot-tested [U]. |
| compiled board DTBs | image-form DTB 12,848 B `1c200daf...`; DTS-0001-form DTB 12,680 B `2a5eb334...`; overlay DTBO 230 B `8e4ab83b...` (all byte-identical across the v4 compile and image records, and re-confirmed by the a119 L0 image build). |
| release line (L1) | **55 include / 11 exclude, v4 PASS** (55/55 patch(1), 0 fuzz, 0 rejects; DTS contract OK); manifest `e077544b...`, INCLUDED `cd7ae90c...`; logs `../validation/release-line-v4/`. |
| v2 compile record | `../../../docs/incoming/upstream-v4/VERIFY-COMPILE.md` + `validation/compile-v2/`: 30/30 apply, `W=1` RC=0 with the three format families demoted for 4 pristine core files only; **zero** series warnings; `dt_binding_check` 0 schema errors. |
| v2 image record | `../../../docs/incoming/upstream-v4/VERIFY-IMAGE.md` + `validation/image-v2/`: v2-form image chain WORLD-RC=0, image 6,256,959 B `878593b9...`, kernel slice `e93b0f1b...`, rootfs UBI `927c00d4...`, container payloads byte-identical, second clean+world run byte-identical. |
| format-Werror reconciliation | **Compile record:** `W=1` with `KCFLAGS=-Wno-error=format-overflow -Wno-error=format-truncation -Wno-error=suggest-attribute=format`; the only errors without it are 8 pre-existing warnings in 4 pristine core files untouched by the series (run A RC=2).  **Image build:** OpenWrt default `W=0` with `CONFIG_WERROR=y` and **no** `-Wno-error` in the kernel config, so RC=0 shows no warning *emitted in that build*; the two records are consistent because W=1 is the stricter mode.  Exact flags/config in `../04-validation.md` section 34. |
| manifests | `MANIFEST.sha256` covers every file of this package tree + the two single-source DTS files (242 entries, all verify); `../validation/sha256sums.txt` 133 entries (66 L0 sources + 26 v1 + 30 v2 + 10 composed source diffs + DTS-0001), all verifying. |
| install path | **Path B (target sysupgrade + kernel slot + A/B selector) never run on a device.**  The a119 L0 image refresh (below) is host-only and marked NOT FLASHABLE. |
| owner-only blockers | (1) real legal name for the kernel DCO `Signed-off-by` and the MAINTAINERS entry; (2) approve the v2 30-patch form as the posted form; (3) schedule the one attended boot / Path-B bootstrap.  Nothing has been sent anywhere. |

### The a119 L0 image refresh (PR-1 host evidence, not part of the kernel form)

The OpenWrt target PR-1 carries the **L0 target stack** (all 66 files in
`../../../target-skeleton/target/linux/hisilicon/patches-6.18/`), not the 30-patch
kernel form.  Its previous image (`b991f4c4`, 2026-11-26 15:57) predated the
PR-gate trims by ~20 minutes.  The 2026-12-09 refresh rebuilt the image from the
current post-gate tree in a pristine copy of the historical build tree (exact
recipe, OpenWrt main `27663a0`, linux-6.18.60, OpenWrt GCC 14.4.0):

| product | size | sha256 |
| --- | --- | --- |
| sysupgrade container | 6,267,199 B | `27d2b9fea3072d1a4f64bc1729d4fed1d10d50fcdec168ea531285e78b0e44bc` |
| kernel FIP slice | 3,366,566 B | `6fba167b6a3bb1cc634498b0e3a70184340f4c0b6a25f8d4613200f7449a8a2a` |
| rootfs UBI | 2,883,584 B | `dfc602fa64e4621fcf5a54a7054a7a79ccebc5b47942718efd1160135ec924f5` |

Kernel-config delta vs the historical image is exactly the five PR-gate CMDLINE
changes (bench gates/rootfsb removed, `CMDLINE_FORCE` -> `CMDLINE_EXTEND`);
the removed bench base-files account for the rootfs delta.  `fip-slice.py check`
and `luofu-image.py check-container` PASS; container payloads byte-identical to
the build products; image-built DTB/DTBO byte-identical to the v4 records; the
image remains **NOT FLASHABLE-UNTIL-INSTALLED** (no device boot).  Evidence
(gitignored, not shipped): `build/audit/a119-pr1-refresh/` (build logs, 82-file
assembly manifest/verify, structural checks, determinism RCs).

## What is in this package

- `README.md` - this checklist, reproduction commands, Tested-by policy summary and blockers.
- `cover-email-draft.md` - one-page v2 RFC cover-email draft (subject `[RFC PATCH 00/30]`); **not sent**.
- `TESTED-BY-POLICY.md` - explicit policy: no upstream Tested-by/Reviewed-by is claimed.
- `MANIFEST.sha256` - sha256 of every file in this package tree and the two single-source
  DTS files; verify with `sha256sum -c MANIFEST.sha256` from inside `submission/`.
- The submission documents are the `../00-*.md`..`../07-*.md` set; `../00-cover-letter.md`
  carries the v2 update block at its top and `../04-validation.md` section 34 is this
  refresh's acceptance record.

## Load-bearing artifact hashes (authoritative per-file list: MANIFEST.sha256)

| artifact | sha256 | role |
| --- | --- | --- |
| `../../../target-skeleton/dts/luofu-r116.dts` | `6774221ef49b10888bfb277f2c7620858a798a3cf228b1660cb483df50e6b062` | single-source board DTS (outside the package tree) |
| `../../../target-skeleton/dts/luofu-r116-overlay.dtso` | `8e4ab83b575dc14d9f3131dc01d1cbdccc63b38f8f8c4fa774da0d1f200b23b6` | loader-match overlay source |
| `../dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch` | `6fa1c6901d40bc6788c7170fd99e13e4c6f1ecd07e552f3cd8ba093a78b95b01` | DTS-series entry DTS-0001 (companion of 0018) |
| `../release-line/manifest.tsv` | `e077544b548b46c24f1b0992ea1d02f1ae126feeb148e778fdf643c0fa0bb060` | release-line manifest/classification |
| `../release-line/INCLUDED.txt` | `cd7ae90c8791700661bf017742f7f46b3c66d12865fdadb05a7b9fab89351b2e` | release-line include list |
| `../release-line/EXCLUDED.txt` | `35501a8366bb3404faaf6a3c3b0bb5bce684ebd6e36a2cee03a95a31b1b6895e` | release-line exclude list |

The 26 v1 patches, 30 v2 patches, 10 v2 composed source diffs, 26+7 commit
messages, the 8 v1 docs and all validation logs have their hashes in
`MANIFEST.sha256`.

## Reproduce the validation

```sh
# 1. pristine baseline (linux-6.18.60, tarball sha256 3c2f44ef...; not stored in this repo)
#    --use-tree accepts an already-extracted pristine tree.
# 2. v2 posting form: 30/30 patch(1) + git am, identical trees, 0 errors / 73 warnings
tools/run-validation.sh --series series/v2 --use-tree <pristine> <workdir>
#    v1 historical form (same command, default series/): 26/26
tools/run-validation.sh --use-tree <pristine> <workdir>
# 3. release line (55 patches after the v4 fold)
tools/check-release-line.sh --use-tree <pristine> <workdir>
# 4. both forms up to date against the current L0 sources
python3 tools/gen-series.py --check
# 5. DTS-0001 (separate DTS series; post with kernel patch 0018)
python3 tools/gen-dts-series-patch.py --pristine <pristine> \
    --target-dts ../../../target-skeleton/dts/luofu-r116.dts \
    --out ../dts-series/0001-arm-dts-hisilicon-luofu-r116-loader-handoff.patch
# 6. inventory check
cd submission && sha256sum -c MANIFEST.sha256
cd .. && sha256sum -c validation/sha256sums.txt
```

The full-compile, `dt_binding_check` and image-chain acceptance for the v2 form
are in `../../../docs/incoming/upstream-v4/VERIFY-COMPILE.md`,
`VERIFY-IMAGE.md` and `../../../docs/incoming/upstream-v4/validation/`.
The dated both-forms re-validation of this refresh is
`../validation/refresh-2026-12-09/`.

Regenerate this manifest (the a119 procedure; run it from the `opensource/`
root after any package change, then re-run the two `sha256sum -c` commands):

```sh
cd opensource
python3 - <<'PY'
import hashlib, subprocess
root = 'upstream/series-6.18'
pkg = subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','--',root],
                     capture_output=True, text=True, check=True).stdout.split()
rel = sorted(p[len(root)+1:] for p in pkg if p != root + '/submission/MANIFEST.sha256')
entries = []
for r in rel:
    data = open(root + '/' + r, 'rb').read()
    entries.append('%s  ../%s' % (hashlib.sha256(data).hexdigest(), r))
for outside in ('../../../target-skeleton/dts/luofu-r116.dts',
                '../../../target-skeleton/dts/luofu-r116-overlay.dtso'):
    data = open('target-skeleton/dts/' + outside.rsplit('/', 1)[1], 'rb').read()
    entries.append('%s  %s' % (hashlib.sha256(data).hexdigest(), outside))
header = ('# MANIFEST.sha256 - sha256 of every file in the upstream/series-6.18 package tree\n'
          '# plus the two single-source DTS files outside it.  Paths are relative to this\n'
          '# directory; verify with:  (cd submission && sha256sum -c MANIFEST.sha256)')
open(root + '/submission/MANIFEST.sha256','w').write('\n'.join([header] + entries) + '\n')
PY
```

The header text above is the pattern; the committed file also names this refresh
and the two manifest areas.  Never hand-edit `MANIFEST.sha256` or
`../validation/sha256sums.txt`.

## Tested-by policy (summary; full text in TESTED-BY-POLICY.md)

There is **no upstream Tested-by, Reviewed-by, Acked-by or Signed-off-by from
any third party** in this package and none may be added.  The hardware evidence
is target-image bench evidence only (known-good image **7421bb7a**, 2 CPUs,
network/SSH/overlay, DTB byte-identical); it is not an upstream Test-by.  Host
checks (patch apply, dtc, contract, pad, checkpatch, compile, image chain) are
necessary but not sufficient - the rebuilt image must be boot-tested on the unit
after any active-DTS change.

## Documented hardware blockers (status 2026-11-21, unchanged)

All documented upstream hardware blockers were closed by hardware boot-tests
(TWD level-high f6685b80; MAC-nvmem removal, switch MMIO-first order and
cudy-compatible ordering c3ef2a50; the `hsan,flashinfo_reserved` loader
hand-off compatible-first 6e9c54d0; the 2026-11-22/24 PCIe GPIO/reset data).
The remaining items are normal RFC review content plus:
**[U] the one attended boot** of the v4 active-DTS change, and for the OpenWrt
target PR-1 the **[U] Path-B bootstrap** (`../../../docs/incoming/upstream2/INSTALL-PATH.md`).
Wi-Fi stays **[X] out of scope** (vendor-only, closed firmware, GPL request
unanswered) and must never be presented as supported.

## Owner-only blockers (2026-12-09)

1. **The real legal name** for the kernel DCO `Signed-off-by` (the placeholder
   identity is in the patches and in `../02-maintainers-proposal.md`) and the
   MAINTAINERS entry.
2. **Approve the v2 30-patch composed form as the posted form** (this bundle is
   refreshed to it; the v1 form stays historical).
3. **Schedule the bench sessions**: the one attended boot of the active-DTS
   change and the Path-B bootstrap (no factory image by design).

## Do not submit from this notebook

The owner must decide whether and where to send; this package intentionally has
no mailing-list transport.  Do not add a Tested-by/Reviewed-by that no
independent party gave, and do not present target-image/bench evidence as an
upstream Test-by.  This series is an RFC: ask for direction, not for merge.
