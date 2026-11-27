# SYNC-STAGING - the curated `cudy-wr3000v2-openwrt` sync: the four fail-closed findings CLEARED, re-gated live, staged (NOT executed, NOT pushed)

**Lane:** `syncfix` (host-only preparation). **Status: STAGED ONLY - the fix batch below is
ready but UNCOMMITTED (the Lead commits it), then the sync waits for the owner's go.** No router
contact, no network, no fetch/push/pull, no write to a curated repository, no history rewrite.
This page supersedes the `curedsync` staging of the same session: the four fail-closed findings
it carried are cleared in the live source tree, the staged procedure is corrected where the
rehearsal found gaps, and the whole sync was rehearsed end-to-end against throwaway copies under
`/tmp` (the real curated clone was never written).

**Re-staged:** 2026-11-28 session (host clock 2026-11-27 ~14:2x-15:0x +07; the repo clock runs
ahead - the last-appended ledger entry is the 2026-11-28 14:20 W3-KNOB FIRE record). Prepared at
root `b494933` and submodule `ceac5df` plus this lane's uncommitted fix batch. Scratch evidence
(host-only, regenerable): `/tmp/syncfix-scans/` (`verify-sync.sh`, `verify.out`,
`manifest-recheck.txt`, `delta-changed.txt`, `delta-curated-only.txt`, `delta-new-syncable.txt`,
`dtb-hashes.txt`, `hostpath-files.txt`), `/tmp/syncfix-preview/` (throwaway rehearsal tree),
`/tmp/syncfix-val/` (disposable `opensource`-named copy for the gen-series check).
`/tmp/curedsync-main/` is superseded.

**One-line status:** the source has MOVED since the 2026-11-25 plan (pin `a0aa6b1` -> `ceac5df`,
**443 source commits behind the curated tip**, 444 after the fix commit), the curated repo is
still clean at `4bd4360` == its local `origin/main`, and **the four fail-closed findings are now
CLEARED** - the ten committed `.dtb/.dtbo` build artifacts are untracked + gitignored + still
rsync-excluded; the eight retained-lane files carry only PUBLISH.md §3 documentation values
(including the byte-reversed hex words); the genimage2 evidence is source-sanitized to the curated
`~` convention and the sync normalizes the remaining copied host paths; the three notebook-side
publish pages and every `wifi-*` research lane are confirmed outside the copy mapping. The staged
sync passes its own rehearsal (G1-G5, 0 binary files, 0 real MACs, 0 absolute host paths). **It
must not run until the Lead commits this fix batch and the owner gives the go; the push remains a
separate owner decision.**

---

## 0. Findings vs the staged state

| # | fail-closed finding (curedsync) | state now | where |
| ---: | --- | --- | --- |
| 1 | 10 tracked `.dtb/.dtbo` build artifacts would enter the curated repo | **CLEARED** - untracked (staged deletions) + `*.dtb`/`*.dtbo` gitignored + rsync-excluded; hashes recorded in prose | §4.1 |
| 2 | real per-unit MACs in 8 retained-lane files | **CLEARED** - 8 files / 23 lines redacted to PUBLISH.md documentation values, incl. the reversed hex-word and reversed-colon encodings | §4.2 |
| 3 | host paths in the genimage2 evidence | **CLEARED** - 9 files / 49 occurrences sanitized source-side; the remaining copied host paths are normalized at copy time (the curated `~` convention) | §4.4 |
| 4 | notebook-side PUBLISH pages must not be copied | **CONFIRMED** - not in the copy mapping, not tracked in the curated repo, manifest row corrected | §4.3 |

The rehearsal also found and fixed five staging defects that were not in the curedsync findings -
see §4.5 (missing `upstream/compose` mirror, a `--delete` that would eat a curated note, the G3
`.gitignore` false positive, the too-narrow G4 allowlist, curated-only files that must not be
overwritten).

## 1. The four sync preconditions (from SYNC-PLAN.md §0) - live re-check

| # | precondition (plan) | live state | evidence (this session, host-only) |
| ---: | --- | --- | --- |
| 1 | The Lead's explicit go (the push is a separate decision) | **NOT YET GIVEN** - expected; this page exists so the go is the only missing piece | this page is prepared, nothing executed |
| 2 | Source tree settled and clean: `git -C opensource status --porcelain` empty + the upstream series final | **PASS at HEAD `ceac5df`, PENDING this fix batch's commit** - the three untracked in-flight paths of the curedsync staging (VERIFY-IMAGE + `validation/image-v2/`) are now committed, and the upstream series/validation is final. Current worktree = this lane's 29-path fix batch (19 `M` + 10 staged `D`, §4 lists them) + two NEW untracked in-flight lane dirs of other lanes (`docs/incoming/firepack/`, `docs/incoming/wifi-fw-class-patch/` - both outside the sync copy set). After the Lead commits: clean, HEAD = `ceac5df`+1 | `git -C opensource status --porcelain`; `git -C opensource log --oneline -1` = `ceac5df`; fix-batch diffstat (§4) |
| 3 | Curated clone clean and at its remote tip | **PASS (local ref)** - `/home/shibbityshwab/repos/cudy-wr3000v2-openwrt`: `main` = `origin/main` = `4bd4360`, porcelain EMPTY, 324 tracked files, **0 binary files**, **0 real per-unit MACs**, **0 `/home/` paths**. Caveat: the comparison is against the local `origin/main` ref (last fetched 2026-11-21); this lane performs no network, so the live remote was not re-fetched | `git -C <cur> status -sb` = `## main...origin/main`; `git -C <cur> ls-files | grep -Ei '\.(o|ko|...)$'` -> none; MAC/host-path greps -> none |
| 4 | No release claim implied (the curated repo stays "not a release") | **PASS (by construction)** - the staged copy commands touch content only; the curated README/NOTICE "not a release" wording is preserved and re-gated (§6 G5) | curated `README.md`/`NOTICE.md`; gate G5 |

**Precondition verdict: the sync must wait on #1 and on the Lead's commit of this fix batch
(#2).** `git -C opensource status --porcelain` must be empty again at the new HEAD before S1.

## 2. The live checks (a-d)

### (a) Root notebook - clean/synced state

- `master` = `b494933` ("SESSION WAVE 2026-11-28 (2): the F1 walked to the hardware boundary ...
  plus the W3-KNOB fire and the sync staging"), **3 commits ahead** of local `origin/master`
  (`1309c6d`). The three unpushed commits are documentation-only plus the `opensource` submodule
  pointer.
- Worktree: clean except ` M opensource` (the submodule pointer that the Lead will refresh with
  the fix-batch commit).
- `tools/check-repo.sh` = **PASS (10/10)**, re-run live this session; it agrees the root/STATUS
  surface is consistent (STATUS 2026-11-28 14:25 +07 is not older than the last-appended ledger
  entry 2026-11-28 14:20).
- The notebook push (root + legacy submodule) remains a separate Lead decision (README checklist
  item 12), unchanged.

### (b) `opensource/` submodule - the fix batch, the new wave, the scans

- HEAD = **`ceac5df`** ("the F1-final wave: classgate ... curedsync (the SYNC-STAGING plan with
  the MAC-redaction findings)") - **3 commits ahead** of its local `origin/master` (`45765e7`);
  the legacy-repo push is Lead/owner-gated. The worktree was clean before this lane's fix batch;
  the curedsync staging's in-flight genimage2 evidence is committed at `ceac5df`.
- **This lane's fix batch (29 paths, UNCOMMITTED - the Lead commits it):** 19 `M` + 10 staged
  `D`. It is exactly the redaction/exclusion set plus this cleared-findings page:
  - `.gitignore` (adds the `*.dtb`/`*.dtbo` guard);
  - 8 retained-lane MAC/encoding redactions (§4.2);
  - 9 genimage2 evidence host-path sanitizations (§4.4);
  - 10 `.dtb/.dtbo` index deletions (§4.1; the worktree files stay on disk, now ignored);
  - this page (`SYNC-STAGING.md`, the cleared findings, corrected commands and gates).
- Tracked-file binary scan (the mission's extension list + more):
  `git -C opensource ls-files | grep -Ei '\.(ko|o|bin|img|dtb|dtbo|elf|ubi|squashfs|apk|pyc|so|a|rom)$'`
  -> **0 hits at the fix-batch worktree** (was the 10 `.dtb/.dtbo`; no vendor `.ko/.o`, no
  firmware `.bin/.img`, no UBI, no pyc). After the Lead commits and the deletions take effect the
  invariant holds for the published half.
- MAC scan (the curedsync §4.2 file set + the whole sync copy set): **no real per-unit MAC or its
  byte-reversed/hex-word encoding remains in any copied path** (§4.2); the rehearsal scans the
  whole curated result and passes.
- Secrets scan (tracked text): no key material; the only `BEGIN ... KEY` strings in the
  submodule are self-test detector patterns in an excluded `wifi-final-image-2` lane (not
  copied). `.omo-secrets` mentions in the sync copy set are doc references only (and not copied -
  the G3 note in §6).
- Host-path scan: the genimage2 evidence is clean; the remaining absolute paths in the copy set
  (48 files / 301 occurrences - upstream validation logs/preprocessed DTS, target-skeleton
  port-notes, the lsw-forwarding/vendor-userspace/wifi-thermal-re retained lanes, upstream-v4
  compile/release/series evidence) are normalized
  at copy time per the curated convention (§4.4).
- `opensource/tools/publish-prep-check.sh`: **NOT run** (the curedsync run sat 35+ min in its
  recursive SPDX grep over the gitignored tree and never reached section C; its partial output is
  `/tmp/curedsync-main/publish-prep-check.out`). The targeted scans above replace it for this
  lane; the full checker is an owner/lane step after all lanes land.

### (c) Curated `cudy-wr3000v2-openwrt` stale-by-N gap (recomputed live)

- Pin: source `a0aa6b1` (2026-11-22, the sixteenth sync, W23 thermal) -> curated tip `4bd4360`.
- Source now `ceac5df`. **Stale-by: 443 source commits** (`git -C opensource rev-list --count
  a0aa6b1..HEAD` = 443; the curedsync number was 442 at `4414478`). After the Lead commits the
  fix batch it is **444**.
- Per-file delta recomputed live by blob sha (curated tree vs source worktree, same-path):
  **102 changed + 19 curated-only**. Break-down of the 19: 9 curated-specific files that stay
  curated (`LICENSE-MIT`, `LICENSE-GPL-2.0`, `docs/PUBLISHING.md`, `docs/README.md`,
  `docs/REVERSAL-REPORT.md`, `docs/INSTALL-RECOVERY-LESSONS.md`, `tools/README.md`,
  `tools/stock-telnet-install.sh`, `tools/telnet-exec.py`) + **10 source-deleted paths**: 9
  mirror deletions (reviewed in §5) and 1 curated lane note that is KEPT because retained lanes
  are copied without `--delete` (`docs/incoming/multi-port-probe/README.md`).
- Source-only syncable paths (new since the pin), recomputed and re-classified
  (`/tmp/syncfix-scans/manifest-recheck.txt`):
  - `upstream/` - **171**: `upstream/series-6.18/` 106 (the **v2 30-patch review form**
    `series/v2/` + `source/` fold diffs, `commit-messages/v2/` + new L0 messages 0027-0030,
    `tools/dts-upstream-filter.py`, validation dirs `series-v2/`, `release-line-v3/`,
    `release-line-v4/`, ...) + **`upstream/compose/` 65** (the 16-fold compose engine: 10
    descriptors + fragment diffs + `tools/compose.py`);
  - `target-skeleton/` - **15**: the 12 luofu YAML DT bindings (`docs/bindings/`, PR gate 6) +
    bindings README, `S96luofu_record_pair`, `docs/incoming/qm-decode/` doc;
  - named docs - **2** syncable (`docs/DOCUMENTATION-HUNT.md`, `docs/VENDOR-SKB-BRIDGE-PORT.md`);
    3 notebook-side pages excluded (§4.3), 16 unpicked docs-root pages not in the mapping;
  - retained lanes - **1** new (`docs/incoming/lsw-forwarding/TRACK-STATUS.md`);
  - `docs/incoming/upstream-v4/` - **86** text files (the upstream-submission lane: V2 generation
    docs, VERIFY-COMPILE, VERIFY-IMAGE, compile-v2 + image-v2 evidence) - a **Lead-pick** to
    include as a retained port lane; its 6 `.dtb/.dtbo` artifacts are excluded (the other 4
    excluded artifacts are under the two mirrored trees).
  - Excluded from the copy: 3 notebook-side publish pages, 16 unpicked docs-root pages, **2,615
    wifi-research files**, 664 other new paths, and the 10 binary artifacts.
  - **Total new copyable text paths: 275** (`A` 171 + `B` 15 + `C` 2 + `D` 1 + `E` 86).
- Features now in the source but absent from the curated repo: the v2 30-patch upstream form
  (30/30 apply, compile RC=0, bindings 0 errors, DTS byte-identical `1c200daf`), the 16-fold
  composition layer, the 12 DT bindings, the 8 revised L0 patches, the 4 new L0 commit messages
  (0027-0030), the new validation records, and the retained-lane updates. The Wi-Fi firmware
  decode lanes (`rxidx`/`destnib2`/`intervalstore2`/`beacon-fix` + all `wifi-*` lanes) remain
  policy-excluded, unchanged.
- Curated `cudy-wr3000v2-cve`: `9b1e7d1` == local `origin/main`, clean, 13 files - **no sync
  needed**.

### (d) Legacy submodule / history-purge state - UNCHANGED, owner-gated

- Per `opensource/docs/PUBLISH-PREP.md` + `PUBLISH-PURGE-RUNBOOK.md`: the legacy
  `cudy-wr3000v2-open-firmware` repo stays public; its history carries the ten vendor TR6560 BSP
  `.o` files + one accidental pyc. The purge runbook (P0-P9) was dry-run validated 2026-11-21 in
  throwaway clones and **never executed**. Owner-only: force-push `master`, branch
  delete-or-rewrite, GitHub Support cache purge; legacy containment (archive/private) is also
  owner-only. **No change; nothing for this lane to do.**

## 3. The stale-gap number (for the provenance edit)

**443 source commits behind** at `ceac5df` (pin `a0aa6b1`), **444** once the fix batch is
committed. The seventeenth-sync provenance section must quote: pin **the fix-batch commit**
(notebook parents `b494933` + the submodule-pointer commit the Lead makes), L0 66 (001-060,
066/067; 062-065 excluded bench diagnostics) with 8 refreshed patches, the v2 30-patch form +
the compose layer, the 12 bindings, compile-v2 + image-v2 evidence, the **10 excluded `.dtb/.dtbo`
recorded as sizes/hashes in prose (§4.1)**, the **redacted-MAC note (§4.2)**, and "still not a
release".

## 4. The findings, now cleared

### 4.1 - the ten build artifacts: untracked + ignored + excluded (CLEARED)

They **were committed** (added by `90a431d`, `aeb6dbf`, `30473cb`, `4414478`); all ten are our own
compile outputs of our own DTS, but they are binaries and the curated repo is born-clean with a
**0-binary-files invariant**. What the fix batch does:

1. `git rm --cached` on the ten paths (**index only**; the worktree files stay on disk, unchanged);
   the Lead commits the deletions. `git checkout HEAD -- <paths>` reverses it.
2. `.gitignore` gains `*.dtb` / `*.dtbo` (the files are now ignored: `git status` stays clean
   after the commit; the `.dts`/`.dtso` sources remain tracked, and `git check-ignore -v` reports
   the rule).
3. The rsync `EXCL='--exclude=*.dtb --exclude=*.dtbo'` stays a **second line of defence** (an
   rsync copy does not honour `.gitignore`).
4. The technical content is recorded in prose instead of bytes (sizes + sha256, worktree files):

| path at the source | size | sha256 | origin |
| --- | ---: | --- | --- |
| `upstream/series-6.18/validation/release-line-v3/luofu-r116.dtb` | 12,722 B | `40b71de5d63b4b670375de87f740f45576ef94d948c01e4644d398d890240077` | release line v3 |
| `upstream/series-6.18/validation/release-line-v3/luofu-r116.series.dtb` | 12,554 B | `4f2e0e8d27d7bc627102f9e38d9bf2e7fcb32502083c67c48011799520a038df` | release line v3 |
| `upstream/series-6.18/validation/release-line-v4/luofu-r116.dtb` | 12,848 B | `1c200daf8046cb154e5e6dfa990cd827348ab960da9fce13596ebfa0bb4e04b8` | release line v4 |
| `upstream/series-6.18/validation/release-line-v4/luofu-r116.series.dtb` | 12,680 B | `2a5eb334a6f551005e641a297bcc71e52ef74b7038ed5d7288b253b1de0fc89a` | release line v4 |
| `docs/incoming/upstream-v4/validation/release-line-v4/luofu-r116.dtb` | 12,848 B | `1c200daf8046cb154e5e6dfa990cd827348ab960da9fce13596ebfa0bb4e04b8` | upstream-v4 release line |
| `docs/incoming/upstream-v4/validation/release-line-v4/luofu-r116.series.dtb` | 12,680 B | `2a5eb334a6f551005e641a297bcc71e52ef74b7038ed5d7288b253b1de0fc89a` | upstream-v4 release line |
| `docs/incoming/upstream-v4/validation/compile-v2/luofu-r116.dtb` | 12,680 B | `2a5eb334a6f551005e641a297bcc71e52ef74b7038ed5d7288b253b1de0fc89a` | compile-v2 gate |
| `docs/incoming/upstream-v4/validation/compile-v2/luofu-r116.strict.dtb` | 12,680 B | `2a5eb334a6f551005e641a297bcc71e52ef74b7038ed5d7288b253b1de0fc89a` | compile-v2 strict |
| `docs/incoming/upstream-v4/validation/compile-v2/luofu-r116.w1.dtb` | 12,680 B | `2a5eb334a6f551005e641a297bcc71e52ef74b7038ed5d7288b253b1de0fc89a` | compile-v2 -W1 |
| `docs/incoming/upstream-v4/validation/compile-v2/luofu-r116-overlay.dtbo` | 230 B | `8e4ab83b575dc14d9f3131dc01d1cbdccc63b38f8f8c4fa774da0d1f200b23b6` | compile-v2 overlay |

The 12,680 B base DTB is `2a5eb334...` (the established "DTB 12,680 B sha256 `2a5eb334...`"
prose pin); the release-line DTB `1c200daf...` matches the image-chain DTB hash quoted in §2c.

Verification: tracked binary scan = 0 at the fix batch; rehearsal G2 = PASS; no `.dtb/.dtbo` is
copied into the rehearsal curated tree (`find` = empty).

### 4.2 - real per-unit MACs: redacted to documentation values (CLEARED)

The eight files the sync copies carried the unit's two box MACs, the two bench NIC MACs, and one
host LAN IP in several encodings. The fix batch (8 files, **23 changed lines**) replaces every
occurrence with the PUBLISH.md §3 documentation values and re-derives the encoded forms so the
decoded relations are preserved (a bench identifier was substituted; no protocol value, offset or
counter changed):

| file | lines | substitution |
| --- | --- | --- |
| `docs/incoming/lsw-forwarding/cfe/FLOW-MODEL.md` | 114 | box MAC pair -> `02:00:00:00:00:01` / `02:00:00:00:00:02`; host LAN IP -> `192.168.50.100` |
| `docs/incoming/lsw-forwarding/cfe/FWD-PHASE-ANALYSIS.md` | 5, 49, 52, 56, 62-65 | box MAC pair (colon + reversed hex words `01000000 0002`/`02000000 0002`), bench NICs -> `02:00:00:00:00:0a`/`0b` (nhp words `0a000000 0002`/`0b000000 0002`), LAN IP -> `192.168.50.100` with the LE key word re-encoded `7332a8c0` -> `6432a8c0` |
| `docs/incoming/lsw-forwarding/cfe/OUR-SIDE-VALIDATION.md` | 25, 99 | bench NIC -> `02:00:00:00:00:0a`; reversed colon form -> `0a:00:00:00:00:02` |
| `docs/incoming/lsw-forwarding/MINIMAL-EXPERIMENT.md` | 150 | bench NIC -> `02:00:00:00:00:0a` |
| `docs/incoming/lsw-forwarding/UNKNOWNS-AND-READS.md` | 68, 243 | bench NIC -> `02:00:00:00:00:0a` |
| `docs/incoming/lsw-forwarding/m1b/M1B-RESULTS.md` | 31, 32, 62, 63, 71-73 | bench NICs -> `02:00:00:00:00:0a`/`0b`; DHCP lease IP -> `192.168.50.100` |
| `docs/incoming/lsw-forwarding/E0A-ANALYSIS.md` | 43 | box-MAC redacted prefix -> `02:00:00:...` |
| `target-skeleton/docs/incoming/qm-decode/LIVE-DEVMEM-EXPERIMENTS.md` | 36 | bench NIC -> `02:00:00:00:00:0a` |

Notes:

- The previous curated copies used an older masked style (`02:00:00:xx:xx:xx`) and left the
  byte-reversed hex words untouched; the new values are the PUBLISH.md **full documentation
  values** and also cover the reversed encodings, so the sync intentionally refreshes those
  lines. the `02:00:00:00:00:0N` / `02:00:00:xx:xx:xx` family is the project's documentation-MAC range.
- **This page itself was scrubbed**: the curedsync version quoted the real values (table + gate
  commands), and that version is committed in `ceac5df`'s history. HEAD is now clean; the
  historical copy is the same class of exposure as `PUBLISH-PREP` and is an owner/Lead decision
  (a history rewrite is outside this lane and outside the sync).
- Residual real values **outside the sync copy set** (not copied; flagged for a later notebook
  lane): `docs/PUBLISH-PREP.md` (the notebook-side exposure record), `docs/phase42/block-structure.md`,
  `docs/incoming/wifi-image-3-flash/RUNBOOK.md`.
- Rehearsal G4a/G4b = PASS: no real per-unit MAC or encoded form anywhere in the rehearsed
  curated tree; the only MAC-shaped tokens in new/changed paths are the documentation values
  above and the repo's existing fixture set (`00:11:22:33:44:55`, `aa:bb:cc:dd:ee:ff`, `...`).

### 4.3 - the three publish pages stay notebook-side (CONFIRMED excluded)

`docs/PUBLISH-PREP.md`, `docs/PUBLISH-READINESS.md`, `docs/PUBLISH-PURGE-RUNBOOK.md` are **not in
the copy mapping**: the staged copy takes only two named docs (`DOCUMENTATION-HUNT.md`,
`VENDOR-SKB-BRIDGE-PORT.md`) and never mirrors `opensource/docs/` wholesale; the curated repo does
not track the pages (324 tracked files, none matching); G5 fails the sync if any appears. The
curedsync scratch manifest had them in its `C-named-docs` group - that artifact is superseded by
`/tmp/syncfix-scans/manifest-recheck.txt`, which lists them under
`C-notebook-side-excluded (3)`. The curated convention (they describe destructive legacy-repo
operations and quote the real MAC/IP values) is unchanged.

### 4.4 - host paths: sanitized in the genimage2 evidence, normalized at copy time (CLEARED)

- **Source-side (the lane's evidence, done):** the genimage2 lane's files - `VERIFY-IMAGE.md` +
  the 8 host-path files under `validation/image-v2/` (9 files, **49 occurrences**) - are
  sanitized `/home/shibbityshwab` -> `~` per the curated convention (the curated repo's own
  `docs/PUBLISHING.md`: "absolute host paths sanitized to `~`"). Hashes, sizes and the technical
  content are unchanged; `git grep /home/shibbityshwab` over the genimage2 evidence is now empty.
- **The rest of the copy set (normalized by the staged sync):** 48 source files / 301 occurrences
  remain absolute in the mirrored trees and retained lanes (the wider curated convention always
  normalized on the copy: the pre-existing curated validation logs already read `~`). The staged
  S5b pass rewrites `/home/shibbityshwab` -> `~` in the curated working tree (text files only,
  `.git` excluded, before the gates) - no source-side edits to other lanes' evidence.
- **Gate fix:** the curated `.gitignore` intentionally lists `.omo-secrets/` as an ignored
  directory, so G3 now excludes `.gitignore` (the curedsync gate would have false-positived
  forever). Rehearsal G3 = PASS: 0 absolute host paths, 0 secret patterns in the curated result.

### 4.5 - staging corrections found by the rehearsal (NEW)

1. **`upstream/compose/` was missing from the staged mirrors.** The 65-file v2 fold engine
   (`upstream/compose/*.json` + `fragments/` + `tools/compose.py` support elsewhere) is part of
   the counted new-upstream paths but S3/S5 only mirrored `upstream/series-6.18/`. Added; the
   Lead may still drop it (nothing else depends on it).
2. **Retained lanes must be copied WITHOUT `--delete`.** The curedsync S4 used `--delete`, which
   would have deleted the curated lane note `docs/incoming/multi-port-probe/README.md`. The staged
   copy preserves curated notes; the only intended deletions are the 9 source-removed files
   listed in §5.
3. **G3 `.gitignore` false positive** (above).
4. **G4 was too narrow** (it would have flagged the repo's documented fixture MACs and did not
   cover the byte-reversed encodings). G4 is now a whole-tree documentation-allowlist scan (§6).
5. **Curated-only files are never overwritten:** `.gitignore`, `README.md`, `NOTICE.md` differ
   from the source and stay curated (the curated `.gitignore` carries the binary/secret ignores;
   the wording carries "not a release"); `docs/PUBLISHING.md`, `docs/README.md` are edited, not
   copied. The staged copy list touches trees, retained lanes and two named docs only.

## 5. The staged sync (exact ordered commands; dry-run first; STOP before push)

```sh
# 0. variables
REPO=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
SRC=$REPO/opensource
CUR=/home/shibbityshwab/repos/cudy-wr3000v2-openwrt
EXCL='--exclude=*.dtb --exclude=*.dtbo'

# S1. gates (MUST pass; re-run IMMEDIATELY before the sync - the worktree is live)
git -C "$SRC" status --porcelain                          # MUST be empty (the Lead committed the fix batch)
git -C "$SRC" log --oneline -1                            # record the source pin (expect ceac5df+1 or newer)
git -C "$SRC" rev-list --count a0aa6b1..HEAD              # record the stale count (expect 444+)
git -C "$CUR" status --porcelain                          # MUST be empty
git -C "$CUR" rev-parse main origin/main                  # MUST be equal; re-fetch first if the remote may have moved (network action - Lead/owner)

# S2. source-side redactions/extensions already landed (gates S1 + §4); verify:
#     - no tracked binaries, no real per-unit MAC / encoded form
git -C "$SRC" ls-files | grep -Ei '\.(ko|o|bin|img|dtb|dtbo|elf|ubi|squashfs|apk|pyc|so|a|rom)$' || echo 'no tracked binaries (OK)'
git -C "$SRC" grep -nEi 'd4:0d:ab(:[0-9a-f]{2}){3}|00:e[0-9a-f]:4c(:[0-9a-f]{2}){3}' \
  -- upstream/series-6.18 target-skeleton docs/incoming/lsw-forwarding docs/incoming/upstream-v4 \
     docs/incoming/loader-re docs/incoming/vendor-userspace docs/incoming/wifi-thermal-re \
  || echo 'no box/bench MAC families in the copy set (OK)'
#     (the exact-needle rehearsal incl. the reversed hex/colon encodings:
#      /tmp/syncfix-scans/verify-sync.sh - regenerate from the §4.2 file list)

# S3. dry-run the mirrored trees (no writes; --exclude keeps the curated 0-binary invariant)
rsync -an --delete $EXCL --itemize-changes "$SRC/upstream/series-6.18/" "$CUR/upstream/series-6.18/"
rsync -an --delete $EXCL --itemize-changes "$SRC/upstream/compose/"     "$CUR/upstream/compose/"
rsync -an --delete $EXCL --itemize-changes "$SRC/target-skeleton/"      "$CUR/target-skeleton/"

# S4. dry-run the retained lanes (NO --delete: the curated lane notes must survive) + named docs
for d in loader-re lsw-forwarding multi-port-probe upstream-blockers vendor-userspace wifi-thermal-re; do
  rsync -an "$SRC/docs/incoming/$d/" "$CUR/docs/incoming/$d/"
done
rsync -an "$SRC/docs/DOCUMENTATION-HUNT.md" "$SRC/docs/VENDOR-SKB-BRIDGE-PORT.md" "$CUR/docs/"
# optional Lead-pick (reviewed as a retained port lane): the upstream-v4 text files
rsync -an $EXCL "$SRC/docs/incoming/upstream-v4/" "$CUR/docs/incoming/upstream-v4/"

# S5. apply (after reviewing the dry-run item lists; the 9 deletions below are intended)
rsync -a --delete $EXCL "$SRC/upstream/series-6.18/" "$CUR/upstream/series-6.18/"
rsync -a --delete $EXCL "$SRC/upstream/compose/"     "$CUR/upstream/compose/"
rsync -a --delete $EXCL "$SRC/target-skeleton/"      "$CUR/target-skeleton/"
for d in loader-re lsw-forwarding multi-port-probe upstream-blockers vendor-userspace wifi-thermal-re; do
  rsync -a "$SRC/docs/incoming/$d/" "$CUR/docs/incoming/$d/"
done
rsync -a "$SRC/docs/DOCUMENTATION-HUNT.md" "$SRC/docs/VENDOR-SKB-BRIDGE-PORT.md" "$CUR/docs/"
rsync -a $EXCL "$SRC/docs/incoming/upstream-v4/" "$CUR/docs/incoming/upstream-v4/"

#     the 9 intended mirror deletions (source-removed; reviewed):
#       docs/incoming/multi-port-probe/README.md is KEPT (curated note; no --delete above)
#       target-skeleton/.../Kconfig, base-files/etc/init.d/{heartbeat,luofu-pair-record,luofu_record_pair},
#       base-files/etc/rc.d/{K99luofu-pair-record,S01luofu-pair-record},
#       luofu/profiles/cudy_wr3000-v2.mk.unused, target-skeleton/tools/ubi-volume-check.py,
#       upstream/series-6.18/validation/release-line/patch1-backups.txt

# S5b. the curated host-path convention: absolute /home/<user> paths -> ~ (text files only)
grep -rIlZ --exclude-dir=.git -e '/home/shibbityshwab' "$CUR" | xargs -0 -r sed -i 's#/home/shibbityshwab#~#g'

# S6. provenance edits (curated-only files, never copied):
#   docs/PUBLISHING.md      - new "## The seventeenth sync (2026-11-28): ..." section:
#                             pin <fix-commit>, notebook parents b494933 + the pointer commit, L0 66
#                             (8 refreshed), v2 30-patch form + compose layer, 12 DT bindings,
#                             compile-v2 (RC=0, bindings 0 errors, DTB 12,680 B 2a5eb334...) +
#                             image-v2 (6,256,959 B 878593b9..., reproducible), the excluded
#                             artifacts (10 dtb/dtbo recorded as sizes/hashes in §4.1), the
#                             redacted-MAC note (§4.2), the retained-lane updates,
#                             "still not a release".
#   docs/README.md          - snapshot/pin line refresh.
#   README.md / NOTICE.md   - update ONLY if the summary claims change; keep "not a release".
#   NEVER overwrite the curated .gitignore / LICENSE-* / tools/.

# S7. curated-side validation refresh (the curated convention re-runs the validators on its own tree)
(cd "$CUR/upstream/series-6.18" && sha256sum -c validation/sha256sums.txt)          # must end 0 FAILED
V=/tmp/syncfix-val; rm -rf "$V"; mkdir -p "$V"; rsync -a "$CUR/" "$V/opensource/"
(cd "$V/opensource/upstream/series-6.18" && python3 tools/gen-series.py --check)   # v1 26/26 + v2 30/30
(cd "$V/opensource" && python3 upstream/series-6.18/tools/compose.py --check)      # 10/10 MATCH
#   "$CUR/upstream/series-6.18/tools/check-release-line.sh" <linux-6.18.60.tar.xz> /tmp/syncfix-rl  # L0 55/55, needs the tarball - optional
#   (gen-series.py hardcodes <repo>/opensource/target-skeleton, hence the disposable opensource/-named copy)

# S8. commit in the curated clone (still NO push)
git -C "$CUR" add -A
git -C "$CUR" commit -m "sync: source pin <fix-commit> - v2 30-patch upstream form + compose layer + 12 DT bindings + L0 refresh + compile/image validation + retained-lane updates + redactions (2026-11-28 wave close-out)"
git -C "$CUR" log --oneline -3
# then STOP. The push is the owner's explicit decision, exactly as PUBLISH.md requires.
# If the decision is no: git -C "$CUR" reset --hard origin/main discards the local sync commit only.
```

**Rehearsal result (the throwaway copy in `/tmp/syncfix-preview/`, curated 4bd4360 + the above
S3/S4/S5/S5b):** 275 additions, 76 modifications, 9 deletions -> curated
tracked files 324 -> **590**; G2/G3/G4/G5/EXCL all PASS; no `.dtb` on disk, no absolute host
path, no real MAC/encoded form; `sha256sum -c` 0 FAILED; `gen-series --check` v1 26/26 + v2 30/30;
`compose --check` 10/10 MATCH; every new/changed file is text (no NUL bytes).

## 6. Pre-push verification gates (read-only, in the curated clone, BEFORE the commit and again after it)

```sh
CUR=/home/shibbityshwab/repos/cudy-wr3000v2-openwrt
# G1 - clean status + no stray untracked (after the copy: a reviewable diff; after the commit: empty)
git -C "$CUR" status --short
# G2 - 0 binary files anywhere in the tracked tree (the born-clean invariant)
git -C "$CUR" ls-files | grep -Ei '\.(o|ko|a|so|bin|img|dtb|dtbo|elf|ubi|squashfs|apk|pyc|rom)$' || echo 'no binary files'   # MUST print 'no binary files'
# G3 - no secret/credential/absolute-host-path patterns; the curated .gitignore intentionally lists
#      .omo-secrets/ as an ignored dir, so it is excluded from the scan
git -C "$CUR" grep -nE 'BEGIN (RSA|OPENSSH|EC|PRIVATE) KEY|\.omo-secrets|/home/shibbityshwab|/root/\.ssh' -- . ':!.gitignore' \
  || echo 'no secret/host-path patterns'
# G4 - every MAC-shaped token in the tracked tree must be a documentation/fixture value
#      (the allowlist is the documented/test MACs used across the repo + the PUBLISH.md doc values)
git -C "$CUR" grep -nE '([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}' -- . | grep -vE \
  '02:00:00:00:00:0[0-9ab]|0a:00:00:00:00:02|00:11:22:(33:44:5[56]|33:44:aa|ff:ff:ff|00:00:0[01])|0[12]:11:22:33:44:5[56]|0[12]:22:33:44:55:66|(AA|aa|A4|a4):(BB|bb):(CC|cc):(DD|dd):(EE|ee):(FF|ff)|aa:bb:cc:(dd:ee:ff|dd:ee:fe|dd:ef:00|ff:ff:ff|00:00:00)|de:ad:be:ef:ff:f[ef]|fe:ff:ff:(ff:ff:ff|00:00:00)|00:00:00:(00:00:00|12:34:56)|ff:ff:ff:ff:ff:ff|a0:b2:c3:d4:e5:f6|10:20:3[01](:[0-9a-f]{2}){3}|00:01:02:03:04:05' \
  || echo 'no non-documentation MACs'
#      plus the box/bench OUI families must never appear as a full colon-form MAC:
git -C "$CUR" grep -nEi 'd4:0d:ab(:[0-9a-f]{2}){3}|00:e[0-9a-f]:4c(:[0-9a-f]{2}){3}' -- . \
  || echo 'no box/bench OUI-family MACs'
#      (the exact-needle rehearsal incl. the byte-reversed hex/colon encodings was run from
#       /tmp/syncfix-scans/verify-sync.sh over the rehearsed result; regenerate from §4.2)
# G5 - the no-release wording survives; the notebook-side pages are absent
grep -n 'not a release\|curated research material' "$CUR/README.md" "$CUR/NOTICE.md"
git -C "$CUR" ls-files | grep -E 'PUBLISH-(PREP|READINESS|PURGE-RUNBOOK)' && echo 'G5 FAIL' || echo 'notebook-side pages absent (OK)'
# EXCL - no wifi-research lane copied (the two retained/curated wifi docs are expected)
git -C "$CUR" diff --cached --name-only | grep 'docs/incoming/wifi-' \
  | grep -v -e 'docs/incoming/wifi-thermal-re/' -e 'target-skeleton/docs/incoming/wifi-recon/' \
  || echo 'no wifi-research lane staged (OK)'
# G6 - the fresh-clone check the earlier syncs used (post-push, Lead/owner, network):
#   git clone --depth 1 https://github.com/ShibbityShwab/cudy-wr3000v2-openwrt.git /tmp/curedsync-clone
#   verify: sha256sum -c upstream/series-6.18/validation/sha256sums.txt, gen-series --check,
#   series/v2 byte-identical to the source, 0 binary files, no secret/MAC/absolute-host-path patterns.
```

A sync is acceptable only if G1-G5 + the EXCL check pass; the push happens only after the owner's
go and G6.

## 7. Owner-gated items (explicitly NOT done by this lane)

1. **The Lead's commit of this fix batch** in `opensource` (19 `M` + 10 staged `D`, §4), then the
   root submodule pointer commit. Until then S1/S2 cannot pass.
2. **The go for this sync** and, separately, **the push** of the curated repo (SYNC-PLAN
   precondition #1).
3. **MAINTAINERS / DCO / SPDX / Copyright identity** - the upstream submission's author
   identities and sign-offs; still open, owner-only.
4. **The legacy history purge** + containment (archive/private) - runbook dry-run validated,
   never executed; owner-only force-push/branch/cache actions (§2d).
5. The notebook pushes (root 3 commits ahead, submodule 3 ahead of its local origin ref) -
   Lead's explicit go, separate from the curated sync.
6. Root `LICENSE`/`NOTICE` pair and the B2 publish-prep items.
7. The history decision for the curedsync staging commit `ceac5df`, whose `SYNC-STAGING.md`
   version quoted the real MACs (HEAD is scrubbed by this page; history is not rewritten here).

## 8. Honest limits

- No network was used: the curated "at its remote tip" claim rests on the local `origin/main`
  ref (last fetched 2026-11-21); the root/submodule "ahead" counts rest on local refs.
  Re-fetch is a network action reserved for the Lead/owner immediately before acting.
- The rehearsal ran against **throwaway copies** (`cp -a` of the curated clone and `/tmp` mirrors),
  never the real curated clone; it proves the procedure and gates, not the live remote.
- The untrack is an **index change**: the ten build artifacts stay on the local disk (ignored) and
  can be regenerated by the compile/validation lanes; `git checkout HEAD -- <paths>` reverses it.
  The pin advances by one commit when the Lead commits, so the recorded stale count moves
  443 -> 444 and the numbers above are labelled for both states.
- The shared submodule worktree is live: during this re-staging two new untracked lane dirs
  appeared (`docs/incoming/firepack/`, `docs/incoming/wifi-fw-class-patch/`) - both outside the
  sync copy set, and S1 re-gates everything at run time.
- The notebook clock runs ahead of the host clock; every "live" value above is pinned to the
  trees at the stated HEADs (`b494933` / `ceac5df` + fix batch) and to the rehearsal.
- `publish-prep-check.sh` was not run (known 35+ min hang in its recursive SPDX grep); the
  targeted binary/MAC/secret/host-path scans replace it here. A full run remains an owner/lane
  step after all lanes land.
- G4's durable form scans colon-form MACs against a documented allowlist; the exact-value check
  for the byte-reversed hex/colon encodings is in the rehearsal script (scratch, regenerable from
  the §4.2 file list) - it passed on the rehearsed curated result.

## 9. Evidence pins (regenerable, host-only)

- stale count: `git -C opensource rev-list --count a0aa6b1..HEAD` -> `443` (HEAD `ceac5df`);
  `444` after the fix commit.
- delta: `102 changed / 19 curated-only` by same-path blob sha
  (`/tmp/syncfix-scans/delta-changed.txt`, `delta-curated-only.txt`).
- new copyable paths: `275` = A 171 / B 15 / C 2 / D 1 / E 86 (`manifest-recheck.txt`);
  excluded: 3 notebook-side, 16 unpicked docs-root, 2,615 wifi-research, 664 other, 10 binaries.
- binaries: `git -C opensource ls-files | grep -Ei '\.(ko|o|bin|img|dtb|dtbo|elf|ubi|squashfs|apk|pyc|so|a|rom)$'`
  -> none (3878 tracked files at the fix batch); curated: none.
- excluded artifacts: `/tmp/syncfix-scans/dtb-hashes.txt` (sizes + sha256 of the ten).
- MACs: the §4.2 file/line table; source copy-set scan clean; rehearsal G4 clean.
- host paths: source copy set 48 files / 301 occurrences (`hostpath-files.txt`) -> normalized at
  copy; rehearsal G3 clean; genimage2 evidence clean.
- roots/submodule: `git status`, `git log --oneline -3`, `rev-parse HEAD origin/master`
  (`ceac5df` / `45765e7`; root `b494933` / `1309c6d`); `tools/check-repo.sh` PASS 10/10.
- curated: openwrt `4bd4360` == `origin/main`, 324 files, clean; cve `9b1e7d1` == `origin/main`,
  13 files, clean.
- rehearsal: `/tmp/syncfix-scans/verify.out` (275 A / 76 M / 9 D, G2-G5 PASS, 590 tracked after);
  validators `sha256sum -c` 0 FAILED, `gen-series --check` 26/26 + 30/30, `compose --check` 10/10.
- ledger context: last-appended entry 2026-11-28 14:20 (W3-KNOB FIRE; root STATUS 2026-11-28
  14:25 +07, checked by check-repo); the repo clock runs ahead of the host clock.
