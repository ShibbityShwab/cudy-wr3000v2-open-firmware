# upstream-acc - re-run of the v2 composed form's acceptance set (host-only)

**Lane:** `upstream-acc` (delegated host-only validation; no device, no bench
link, no UART/TFTP/flash, no network, no vendor bytes, no git on the repo).
**Host clock:** 2026-11-28 13:42-14:05 +07:00 (the docs use a repo clock dated
2026-11-29; that offset is noted, not reconciled).
**Scope:** re-run the acceptance gates that V2-COMPOSED-GENERATION.md,
V2-REVIEW-FORM-STATUS.md, VERIFY-COMPILE.md, VERIFY-IMAGE.md and the
wifi-vendor-order fold decision describe for the 30-patch v2 form, and report
exactly what passes and fails.  Every claim below was produced by a command
in this session; the evidence files are listed at the end.

## Verdict

The mechanical chain is green **except one hard gate**: the current tracked
30-patch v2 form (and the v1 form) **fails `run-validation.sh` at checkpatch
with 49 errors**.  Everything else re-ran and passed on this host: composition
+ generation are byte-exact, the pristine-tree apply/git-am/checkpatch
machinery runs, the full kernel compiles at `W=1` with **zero series-file
warnings**, `dt_binding_check` and the board DTS are clean and byte-identical
to the recorded DTB, and the full OpenWrt image chain builds with all
structural validators green.  The "0 errors / 73 warnings, 3 offset hunks"
claim in the lane documents is **stale**: it describes a pre-genfix2 series,
not the tracked one.  Separately, the recorded image-chain hashes are not
reproducible from a different absolute build path (DWARF/build-id effect
isolated below); the build and all structural checks still pass.

| # | gate | result | measured |
| --- | --- | --- | --- |
| 1a | `gen-series.py` regeneration (v1 + v2) from the series source | **PASS** | 26 + 30 patches written; `diff -r` vs tracked series/ and series/v2/ empty (byte-identical) |
| 1b | `run-validation.sh --series series/v2` on pristine 6.18.60 | **FAIL** | patch(1) 30/30 RC=0, fuzz=0, 16 offset hunks; git am 30/30; trees identical; **checkpatch 49 errors / 73 warnings -> harness RC=1** |
| 1c | v1 control run (same harness, series/) | **FAIL** | 26/26 apply, 0 fuzz, git am 26/26, trees identical; **same 49 errors / 73 warnings -> RC=1** |
| 2a | `compose.py --check` | **PASS** | 10/10 MATCH (rc 0) |
| 2b | `compose.py --selftest` | **PASS** | `compose engine selftest: PASS` |
| 2c | `gen-series.py --check` (both forms) | **PASS** | "v1 series up to date (26 patches)"; "v2 composed series up to date (30 patches)" |
| 2d | `sha256sum -c validation/sha256sums.txt` | **PASS** | 133/133 OK, 0 FAILED |
| 3 | full compile gate (W=1, OpenWrt GCC 14.4.0, config sha `2b33f66f...`) | **PASS** | `MAKE_RC=0` in 130 s; zImage 3,293,408 B; 14 luofu objects; **0 luofu/series warnings**; 9 warnings all in pristine core files (pre-existing) |
| 3b | `dt_binding_check` (dtschema venv) | **PASS** | RC=0; 13 example DTBs; 0 schema errors (yamllint absent -> skipped) |
| 3c | board DTS (DTS-0001) + dtc default/strict/W=1 + overlay | **PASS** | DTB 12,680 B `2a5eb334...` = recorded compile-v2 DTB byte-identical; dtc RC=0, 0 stderr in all 3 modes; dtbo 230 B `8e4ab83b...` = record |
| 4 | full OpenWrt image chain from exactly the 30 v2 patches + DTS-0001 | **PASS (build + structure); recorded hashes not reproduced** | defconfig RC=0 (config `9e71d009...` = record), clean RC=0, **world RC=0 (424 s)**; image 6,256,959 B (size = record); fip-slice check PASS; container check PASS; rootfs UBI `927c00d4...` and image DTB `1c200daf...` byte-identical to record; kernel slice differs only by the GNU build-id (forensics below) |
| 5 | one attended boot of the v4 active-DTS change | **NOT RUN** | out of scope by design (needs the Lead, recovery armed) |

## 1. Generation and composition (steps 1a, 2)

Prerequisite checked first: the external `linux-6.18.60` tarball
(`~/openwrt-lab/dl/linux-6.18.60.tar.xz`) has the expected sha256
`3c2f44ef6acc...621e`; the extracted pristine tree
`~/luofu-reval-20261122/pristine` reports 6.18.60.  **EXTERNAL-PREREQ-MISSING
does not apply.**

Generation was run in a sandbox tree under
`/home/shibbityshwab/upstreamacc/work/opensource/...` (series copied, the
target-skeleton and compose inputs symlinked read-only from the repo) so the
tracked tree was never written.  `python3 tools/gen-series.py` (v1) and
`python3 tools/gen-series.py --v2` both exit 0 and the regenerated trees are
byte-identical to the tracked `series/` and `series/v2/` (`diff -r` empty;
30 patch sha256s recorded).  In-repo `--check` mode also passes for both
forms, which is the read-only equivalent.

`compose.py --check` reports MATCH for all 10 descriptors (0012, 0019, 0020,
0024, 0025, 0026, 0027, 0028, 0029, 0030) and `--selftest` passes.
`sha256sum -c validation/sha256sums.txt` is 133/133 OK.

## 2. THE FAILURE: run-validation.sh (steps 1b/1c)

Both forms pass everything except checkpatch.  Fresh v2 result:

```
patch(1): 30/30 patches applied, RC=0
patch(1): hunks with offset=16 fuzz=0
git am: 30/30 patches applied, RC=0
tree equivalence: identical
checkpatch (default): errors=49 warnings=73
FAIL: checkpatch reported errors (default); .../logs/checkpatch-default.log
=> VALIDATION_RC=1
```

The v1 control behaves identically (26/26 apply, git am 26/26, trees
identical, **errors=49 warnings=73**, RC=1).

**Attribution.**  The 49 errors are all `ERROR: trailing whitespace` on added
blank lines that contain 8 spaces (`+        `).  They come in exactly 7 per
patch from exactly 7 entries - the 1:1 binding-example entries:

| series entry | L0 source | trailing-space added lines in L0 |
| --- | --- | --- |
| 0005-arm-watchdog-luofu-wdt | 005-arm-watchdog-luofu-wdt | 7 |
| 0006-arm-mtd-nand-luofu-fmc | 006-arm-mtd-nand-luofu-fmc | 7 |
| 0007-net-mdio-luofu | 007-net-mdio-luofu | 7 |
| 0009-net-gmac-luofu | 009-net-gmac-luofu | 7 |
| 0010-arm-luofu-restart | 010-arm-luofu-restart | 7 |
| 0015-net-pie-luofu | 015-net-pie-luofu | 7 |
| 0016-net-lsw-luofu | 016-net-lsw-luofu | 7 |

The generator is not at fault: it carries the L0 bytes verbatim (that is its
1:1 contract), and the same 49 lines sit in the tracked v1 form.  The lines
are the blank separators added between the 7 fixed-clock nodes in each YAML
example by the "binding-example CRG clock" fix that genverify's finding 2
introduced (`opensource/target-skeleton/.../patches-6.18/005,006,007,009,010,
015,016`).  Fixing them means stripping trailing whitespace in those 7 L0
patches and regenerating both forms - the composition layer itself is
unaffected (all 7 are 1:1 entries).

**The recorded validation records are stale.**  The tracked
`validation/series-v2/checkpatch-default.log` reports 0 errors and its
per-patch "total:" line counts are 46 lines smaller for exactly those 7
entries (and 4/6 lines smaller for 0028/0029, the kernel-doc fix), and it
records `offset=3` against the actual 16.  Its mtime is earlier than the L0
binding fix.  So the lane documents' "30/30 patch(1) + 30/30 git am,
identical trees, checkpatch 0 errors / 73 warnings" and "3 offset hunks" are
reproducible claims about an **older series state**, not about the tracked
one.  (Full per-patch comparison: `evidence/stale-record-evidence.txt`.)

Scope note: `run-validation.sh` itself runs `git init/add/commit/am` inside
its disposable work directory; that is the documented harness behaviour and
no git command was run on the repository.

## 3. Compile gate (step 3) - PASS

`~/luofu-reval-20261122/pristine` copied (reflink) to
`~/upstreamacc/compile/kernel`, the 30 generated patches applied with
`patch -p1` (30/30 RC=0), the recorded merged config from
`~/genimage-v2-target/build_dir/.../linux-6.18.60/.config` installed
(sha256 `2b33f66f...` = the VERIFY-IMAGE record), `olddefconfig` RC=0, then:

```sh
make -C kernel -j16 W=1 \
  KCFLAGS="-Wno-error=format-overflow -Wno-error=format-truncation -Wno-error=suggest-attribute=format" \
  zImage
# MAKE_RC=0, 130 s; zImage 3,293,408 B
```

`CONFIG_WERROR=y`, all 11 `CONFIG_LUOFU_*=y`, all 14 luofu objects compiled,
**zero warnings from any series file**.  The only real compiler warnings are
the 9 pre-existing pristine-core format-family ones in
`security/keys/proc.c`, `arch/arm/kernel/bios32.c`, `net/8021q/vlan.c`,
`kernel/bpf/helpers.c`, `kernel/bpf/stream.c` - the three families the
documented Run C demotes; the other 1497 warning lines are the OpenWrt gcc
wrapper's `STAGING_DIR not defined` noise.  Run A (verbatim config, expect
RC=2 on only those pristine-core files) was not re-run; this lane ran the
documented PASS configuration.  The zImage is +16 B against the recorded
Run C (`3293392`), the same build-path/build-id class of difference isolated
in section 4 - not a content difference in any series file.

## 4. DT acceptance (step 3b/3c) - PASS

`dt_binding_check` with `DT_SCHEMA_FILES="hisilicon,luofu-"`: RC=0, 0 schema
errors, 13 example DTBs built (`yamllint` absent -> the usual skip warning).
DTS-0001 applies RC=0; `cpp` (0 stderr) + `dtc` default, strict and `W=1`
(0 stderr, RC=0) produce a **12,680 B DTB sha256 `2a5eb334...` byte-identical
to the VERIFY-COMPILE compile-v2 record**; `make -j16 W=1 dtbs` RC=0; the
loader hand-off content (cpus/enable-method, memory@80500000,
reserved-memory flashinfo@80600000 with atag-offset) is present in the DTB.
The overlay compiles to the recorded 230 B DTBO `8e4ab83b...`.

## 5. Image chain (step 4) - build PASS, recorded hash not reproduced

Assembled exactly as VERIFY-IMAGE.md describes: reflink copy of the warm lab
clone `~/openwrt-lab-upstream-target`, `target/linux/hisilicon` replaced with
the v2 assembly (`~/openwrt-lab-v2image/...`; 31/31 patches verified
byte-identical to the generated `series/v2/` + `dts-series/`), the three
image tools copied, `.config.seed` sha `f363ab48...`, stale-path repair
retargeted the same **140** files to 0 remaining occurrences.  Then
`make defconfig` (RC=0, `.config` `9e71d009...` = record), `make
target/linux/clean` (RC=0), `make -j16 world` (**RC=0, 424 s**).

- sysupgrade image: 6,256,959 B (size identical to record);
- rootfs UBI: 2,883,584 B `927c00d4...` = record, byte-identical;
- image-built board DTB 12,848 B `1c200daf...` and DTBO 230 B `8e4ab83b...`
  = record, byte-identical;
- `fip-slice.py check --max-size 8650752`: **PASS** (load/ep 0x80608000,
  trailer 13,142 B, gate magic 0xd7b7ab1e, slot within budget);
- `luofu-image.py check-container`: **PASS** (CONTROL
  `BOARD=cudy_wr3000-v2 TARGET=hisilicon/luofu VERSION=r0-27663a0`, rootfs
  squashfs + empty autoresize rootfs_data, both budgets, `NOT
  FLASHABLE-UNTIL-INSTALLED` marker);
- container payloads are byte-identical to the build products; merged kernel
  `.config` `2b33f66f...` = record with `CONFIG_WERROR=y`, no `-Wno-error`
  softening.

**However the recorded kernel slice / sysupgrade sha256 are not
reproduced**: kernel slice ours 3,357,998 B `d6dbb442...` vs record
3,357,814 B `e93b0f1b...` (+184 B), gate magic offset 0x333c08 vs 0x333b50;
sysupgrade ours `a4002f5a...` vs record `878593b9...` (same 6,256,959 B;
244,048 differing bytes = the kernel-slice region only).

Forensics against the recorded lane's still-present build tree
(`~/genimage-v2-target/build_dir/...`):

- `System.map` byte-identical; `.config`, `include/generated/compile.h`,
  all luofu sources identical;
- differing vmlinux sections: `.notes` (20 B = GNU build-id), `.rodata`
  (20 B = the same build-id copy), and the DWARF `.debug_info`,
  `.debug_line`, `.debug_str`, `.debug_line_str`;
- the DWARF tables embed the absolute build directory:
  `.../genimage-v2-target/build_dir/...` vs
  `.../upstreamacc/image-tree/build_dir/...`;
- `arch/arm/boot/Image` differs by exactly 40 bytes = the two 20-byte
  build-id copies.

So the loadable kernel code/data is identical; only the GNU build-id (a hash
over the DWARF, which embeds the build path) differs because the tree was
built at a different absolute path with `CONFIG_DEBUG_INFO=y` and no
`-fdebug-prefix-map`.  Reproducing the recorded byte hashes therefore
requires building at the recorded path (or adding a debug-prefix-map);
the image build + structural acceptance itself passes.

## 6. What a full v2 acceptance still needs

1. **Fix the checkpatch blocker**: strip the 49 trailing-whitespace blank
   lines in L0 patches 005/006/007/009/010/015/016, regenerate both forms,
   then re-run `run-validation.sh` for v2 (expect 30/30, 0 fuzz, 0 errors;
   the offset-hunk count will be 16, not the recorded 3) and the v1 control.
2. **Regenerate the stale validation records**: `validation/series-v2/*`,
   the `0 errors / 3 offsets` lines in `summary.txt`, and the claims in
   V2-COMPOSED-GENERATION.md / README.md; add the v1 logs too (both forms
   currently fail identically).
3. **Image-chain record**: either rebuild at `~/genimage-v2-target` (the
   recorded path) to reproduce `878593b9...`, or state the path-dependent
   build-id caveat and (optionally) add `-fdebug-prefix-map` to make the
   recorded hashes host-independent.
4. **The one attended boot** of the v4 active-DTS change (recovery armed,
   Lead fires) - unchanged, out of scope here.
5. **Non-host obligations** unchanged: owner identities / MAINTAINERS / DCO
   sign-off, final cover-letter and submission-package refresh.

Minor doc inconsistencies observed: V2-REVIEW-FORM-STATUS.md's 2026-11-27
update still says "compose 11/11 MATCH" while the actual descriptor set is
10/10; the lane docs are dated 2026-11-29 while the host clock is
2026-11-28.

## Evidence map

| claim | evidence |
| --- | --- |
| generation byte-identical, `--check` both forms | `evidence/01-gen-series-check.log`, `evidence/03-generate.log`, `evidence/v2-series-sha256.txt` |
| compose 10/10 + selftest | `evidence/02-compose-check.log` |
| sha256sums 133/133 | `evidence/05-sha256sums.log` |
| v2 validation FAIL + patch/am/tree record | `evidence/04-run-validation-v2.log`, `evidence/val-v2-patch-apply.log`, `evidence/val-v2-git-am.log`, `evidence/val-v2-checkpatch-summary.txt`, `evidence/val-v2-checkpatch-default.log` |
| v1 control FAIL | `evidence/06-run-validation-v1-control.log`, `evidence/val-v1-checkpatch-summary.txt` |
| 49-error attribution + L0 provenance | `evidence/checkpatch-attribution.txt` |
| stale recorded logs | `evidence/stale-record-evidence.txt`, `evidence/rec-totals.txt`, `evidence/fresh-totals.txt` |
| compile PASS (W=1, 0 series warnings) | `evidence/compile-summary.txt`, `evidence/make-w1-nofmterr.log` |
| dt_binding_check PASS | `evidence/dt-binding-check.log` |
| board DTS / overlay byte-identical | `evidence/dts-summary.txt`, `evidence/dts-*.err` (all 0 B) |
| image chain build + structure PASS | `evidence/image-summary.txt`, `evidence/world.log`, `evidence/fip-slice-check.log`, `evidence/container-check.log` |

Write scopes used: this directory and `/home/shibbityshwab/upstreamacc/`
(all scratch trees, the compile tree and the 10 GB image build tree live
there; no repo file outside this directory was modified, no vendor binary or
secret is included).
