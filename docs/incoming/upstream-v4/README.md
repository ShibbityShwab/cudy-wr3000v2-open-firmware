# upstream-v4 - 013a -> DT reset-gpios fold, series regeneration, v2 review-form status

**Lane:** `upstream-v4` / `platform-fold` (shared task **task-171**), **host-only**
(no router, no bench link, no UART, no TFTP, no flash; no vendor binary
touched). **Session date 2026-11-29.**  Supersedes the open-item statements of
[../upstream-v3/README.md](../upstream-v3/README.md) where they disagree; the
in-tree docs carry matching v4 update notes.

## Verdict in one paragraph

The **013a -> DT `reset-gpios` fold is done**: the endpoint reset pulse is now
board data on the RC0 node (active-low `reset-gpios` + `reset-assert-us`/
`reset-deassert-us`), consumed by the PCIe driver through the GPIO-consumer
API, with the binding updated; 013a is deleted, L0 is 66 patches and the
release line is **55 include / 11 exclude**.  DTS-0001 was regenerated from the
new 715-line single source, the review form was regenerated from the new 0013
and both host validators re-ran **PASS** (L2 26/26 patch(1)+git am, identical
trees, checkpatch 0 errors / 73 warnings; L1 55/55, 0 fuzz, DTS + DTS-0001
contracts OK) plus a W=1 single-object compile RC=0.  **Update 2026-11-29: the
v2 form is now generated and host-accepted** - the 16 folds are executed in
the composition layer (see [V2-COMPOSED-GENERATION.md](V2-COMPOSED-GENERATION.md)):
the composed set is 10 entries carrying all 16 folds, the descriptor drop
lists record the bench-gate drops, the folded messages are refreshed, and the
30-patch form applies **30/30** with patch(1) and git am on pristine
linux-6.18.60 (identical trees, checkpatch 0 errors / 73 warnings) while the
v1 form stays byte-identical.  **Update 2026-11-29 (compile acceptance, lane
`genverify`): the compile gate is FAIL on the generated form** - the v2 0012
insert anchored into `luofu_tvsensor_remove()` instead of the probe tail, so
`drivers/thermal/luofu_tvsensor.c` no longer compiles (3 undeclared locals);
every other series file compiles W=1-clean, the board DTS is 0-warning and
byte-identical to the v4 record, and `dt_binding_check` surfaces 14 masked
schema errors in 7 example files (shared with the v1 form).  Full record and
the regeneration fix: [VERIFY-COMPILE.md](VERIFY-COMPILE.md).  What remains:
regenerate 0012 and re-run the compile gate, fix the 14 binding-example errors,
the v2-form target image chain and the one attended boot of the active-DTS
change.  Nothing was posted or pushed; no device was touched.

## One-screen state (2026-11-29)

| area | state | evidence |
| --- | --- | --- |
| **the fold** | 0013 carries optional `reset-gpios`/`reset-assert-us`/`reset-deassert-us` (assert -> hold 20 ms -> release -> settle 100 ms before RC clock/LTSSM); binding documents them; RC0 DTS node supplies `<&porta 20/21/28 GPIO_ACTIVE_LOW>` | [REPORT.md](REPORT.md) section 2; [artifacts/](artifacts/) |
| **release line (L1)** | **55 include / 11 exclude** (013a folded into 013); validator **PASS** 55/55, 152 file events, 3 offset hunks, **0 fuzz, 0 rejects**, strict git apply all 55; DTS contract + DTS-0001 identity OK | `upstream/series-6.18/validation/release-line-v4/summary.txt`; [validation/release-line-v4/](validation/release-line-v4/) |
| **DTS-0001 (L4)** | regenerated v4: sha256 `6fa1c690...`, 716 lines / 703-line payload, applies + compiles (12,680 B `2a5eb334...`, 8-byte aligned), byte-identical to the filtered single source, no W23 leak | [REPORT.md](REPORT.md) section 3; validator summary |
| **L2 review form** | regenerated 26-patch form (new 0013 body + message); 26/26 patch(1) and `git am`, identical trees, 3 offsets, 0 fuzz, checkpatch **0 errors / 73 warnings**; `gen-series.py --check` clean | [validation/series-v4/](validation/series-v4/) |
| **compile** | folded `pcie-luofu.c` compiles **RC=0 at W=1** with OpenWrt GCC 14.4.0 (single object, reflink copy of the target build tree) | [validation/compile/pcie-luofu-compile.log](validation/compile/pcie-luofu-compile.log) |
| **v2 full compile acceptance (2026-11-29)** | **FAIL on the generated form**: apply re-verified 30/30; `make -j16 W=1 zImage` RC=2 - sole series blocker `drivers/thermal/luofu_tvsensor.c` (v2-0012 insert mis-anchored into remove(); 3 undeclared locals), all other series files W=1-clean; 6 switch.c kernel-doc warnings; 14 masked binding-example schema errors (7 files, shared with v1); board DTS 0 warnings, DTB `2a5eb334...` byte-identical; image chain RC=0 for the target stack only | [VERIFY-COMPILE.md](VERIFY-COMPILE.md); [validation/compile-v2/](validation/compile-v2/) |
| **v2 review form (30 patches)** | **generated and host-accepted (2026-11-29)**: `gen-series.py --v2` builds `series/v2/` from the 10 fold descriptors (compose **10/10 MATCH**, `--check` covers both forms, v1 unchanged 26/26); the 16 folds are executed in the composition layer (recorded tree-diff sections, drop lists filled, messages refreshed); **30/30 patch(1) 0 fuzz + 30/30 git am, identical trees, checkpatch 0 errors / 73 warnings** | [V2-COMPOSED-GENERATION.md](V2-COMPOSED-GENERATION.md); `upstream/series-6.18/validation/series-v2/` |
| **hardware** | GP1 (2026-11-24) remains the hardware-validated line; the v4 DT-property form is an **active change and has NOT been boot-tested** - one attended boot is the gate | [REPORT.md](REPORT.md) section 6 |
| **posted/pushed?** | **No.** Nothing sent to any list/maintainer/repo; no push | this page |

## Read in this order

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | main report: the fold, regenerated artefacts, validation evidence, hardware status, limits, reproduction |
| [V2-REVIEW-FORM-STATUS.md](V2-REVIEW-FORM-STATUS.md) | the 30-patch v2 question: what the fold did/did not unblock, the 16 remaining folds, the fold-pipeline decision, the attended-boot gate, acceptance-criteria status, ordered next steps |
| [V2-COMPOSED-GENERATION.md](V2-COMPOSED-GENERATION.md) | the 2026-11-29 execution of the 16 folds in the composition layer: the 10 composed descriptors, the recorded drop lists, the tree-diff section emission, the 30/30 apply contract and the remaining acceptance items |
| [VERIFY-COMPILE.md](VERIFY-COMPILE.md) | the full v2 compile acceptance (2026-11-29, lane `genverify`): commands, RC/warning records, the tvsensor mis-anchoring root cause, the 14 binding-example errors, DTS and image-chain results, the honest remaining list |
| [EVIDENCE.md](EVIDENCE.md) | claim -> artefact/log map |
| [artifacts/](artifacts/) | delivery copies of the four regenerated artefacts (canonical files stay in the tree) |
| [validation/](validation/) | host validation logs: L2 series, L1 release line, compile, compile-v2; plus compiled DTBs from our own DTS |
| [../../upstream/series-6.18/](../../upstream/series-6.18/) | the relocated artefacts are tested there; the v4 notes are in its `README.md`, `05`/`06`/`07` and `04-validation.md` section 33 |

## Hard boundaries kept

* **Host-only**: no device command, no bench link, no UART/TFTP/flash; every
  hardware statement quotes the parent ledger or a committed lane.
* **No vendor bytes / no secrets**: firmware/ROM/module identities are SHA-256
  only; no vendor object, extracted DTS, calibration/EFUSE data, per-unit
  MAC/serial or key material was added.  The DTBs committed in the validation
  logs are compiled from our own board DTS (same practice as the v3 logs).
* **Commit inside `opensource/` only**, no push, no history rewrite, no release
  decision.

## Re-verify (host-only)

```sh
cd opensource
# L2 review form apply/checkpatch (pristine linux-6.18.60 tree)
upstream/series-6.18/tools/run-validation.sh --use-tree <pristine-6.18.60> /tmp/v4-l2
# v2 composed review form (30 patches, 30/30)
upstream/series-6.18/tools/run-validation.sh --series series/v2 --use-tree <pristine-6.18.60> /tmp/v4-v2
# L1 release line + DTS/DTS-0001 contract (55 patches)
upstream/series-6.18/tools/check-release-line.sh --use-tree <pristine-6.18.60> /tmp/v4-l1
# drift check of the generated forms
(cd upstream/series-6.18 && python3 tools/gen-series.py --check)   # -> 26 + 30 patches
upstream/series-6.18/tools/compose.py --check                      # -> 10/10 MATCH
```
