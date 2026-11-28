# SYNC-FINAL-PLAN - the curated `cudy-wr3000v2-openwrt` sync is now ONE FAIL-CLOSED COMMAND

**Status: PREPARED + REHEARSED, NOT EXECUTED on the real curated clone, NOT committed, NOT
pushed.** This page supersedes the *procedure* parts of [SYNC-PLAN.md](../publication-status/SYNC-PLAN.md)
and [SYNC-STAGING.md](../publication-status/SYNC-STAGING.md) with fresh live numbers and an
executable script; the owner gates they describe are unchanged (the sync and the push remain two
separate explicit owner decisions). Companion: [REHEARSAL.md](REHEARSAL.md) (the rehearsal
evidence) and the host-side script `~/syncfinal/tools/sync-curated.sh` (sha256 pinned below).

- **The one command:** `~/syncfinal/tools/sync-curated.sh` (dry-run by default) then
  `~/syncfinal/tools/sync-curated.sh --apply` (writes the curated worktree, gates, **stops
  before any commit**).
- It is host-local by design: it lives outside the notebook and is **not** in the copy mapping,
  so it never lands in the curated repo.
- Nothing was pushed or fetched by this lane; no network and no router contact was used.

---

## 1. Current delta (recomputed live; the 251-commit / 92-file figure is stale)

Source of truth: the notebook's `opensource/` submodule at **`ea5a02f`** (`master`, clean over
the copy mapping, 4,360 tracked files). Target: the curated clone at **`4bd4360`** (`main` =
LOCAL `origin/main`, clean, 324 tracked files). Last-sync source pin: `a0aa6b1`.

| metric | value | note |
| --- | ---: | --- |
| source commits since the last-sync pin `a0aa6b1` | **481** | SYNC-PLAN said 251; SYNC-STAGING said 443 at `ceac5df` |
| mapped content changes (same path, differing blob) | **99** | docs-root 6 (incl. `docs/REVERSAL-REPORT.md` copied from the superproject) / `upstream/series-6.18` 35 / `target-skeleton` 43 / retained lanes 15 |
| curated-owned files that differ from the source but **must not be overwritten** | 3 | `.gitignore`, `README.md`, `NOTICE.md` (curated wording/ignores win) |
| new copyable paths (source-only, in mapping) | **275** | `upstream/series-6.18` **106**, `upstream/compose` **65**, `target-skeleton` **15**, named docs **2** (`DOCUMENTATION-HUNT.md`, `VENDOR-SKB-BRIDGE-PORT.md`), `docs/incoming/lsw-forwarding/TRACK-STATUS.md` **1**, `docs/incoming/upstream-v4/` **86** (Lead-pick retained lane) |
| source-deleted curated paths | **10** | 9 become mirror deletions (8 `target-skeleton` files + 1 `upstream/series-6.18` file) and 2 emptied dirs are removed by `--delete`; the 10th (`docs/incoming/multi-port-probe/README.md`) is a curated lane note that is **kept** because retained lanes are copied without `--delete` |
| copy set (source paths the script mirrors) | **578** | 576 regular files + 2 symlinks |
| new dirs / new files / updated / deletions in the rehearsal preview | **29 / 274+1 symlink / 99 / 11** | 275 new paths total (the `cL` symlink is `rc.d/S96luofu_record_pair`) |
| expected curated tree after the owner's commit | **590 tracked paths** | 324 -> 590 (`-9` deleted, `+275` new) |

No *new* copyable file appeared between `ceac5df` and `ea5a02f`: the 38 commits in that window
are Wi-Fi research lanes (outside the mapping). The delta is a **content refresh** of the port
surface: the v2 30-patch review form + `source/` folds, the 16-fold `upstream/compose` engine,
the 12 DT bindings, the 8 refreshed L0 patches, the new L0 commit messages, the compile-v2 /
image-v2 validation evidence, the `upstream-v4` submission lane, and the redacted retained-lane
updates.

**Excluded by policy (never copied):** vendor `.o/.ko`, firmware/`*.bin`/`*.img`, `.dtb/.dtbo`
build artifacts (10 are no longer tracked at the source: untracked + gitignored; the script's
`EXCL` is a second line of defence), calibration data, the Wi-Fi research module trees and their
fired artifacts, `.omo-secrets`, and the three notebook-side publication pages
(`PUBLISH-PREP.md`, `PUBLISH-READINESS.md`, `PUBLISH-PURGE-RUNBOOK.md`).

---

## 2. Hard preconditions - live status

| # | precondition (SYNC-PLAN §0) | live state (2026-11-28) | verdict |
| ---: | --- | --- | --- |
| 1 | The owner's explicit go; the push is a separate decision | **NOT GIVEN** - expected. The script enforces this mechanically: it never commits and never pushes; `--apply` is the explicit hand-off. | owner |
| 2 | Source tree settled and clean | **CLEAN over the copy mapping** at `ea5a02f`. The whole worktree is *not* clean because other live lanes are in flight (a fluctuating set of out-of-mapping paths (16 at the first apply run, 19 when this lane's own `sync-final/` docs landed, 21 at the last check: tracked `M` in the wifi lanes + untracked `docs-final`/`wifi-setmac-order`/`wifi-subsystems`)). Strict mode refuses that; `--allow-out-of-mapping-churn` tolerates it because the copy never reads those paths. | **PASS with flag, or commit/stash the lanes first** |
| 3 | Curated clone clean and at its remote tip | **PASS (local refs only, no network):** clean, 324 tracked, `main == origin/main == 4bd4360`; origin is the curated repo. Caveat: the local `origin/main` ref was last fetched 2026-11-21 - a real re-fetch is a **network** action the owner runs immediately before the push decision. | PASS (local) |
| 4 | No release claim implied | **PASS:** the curated `README.md`/`NOTICE.md` still say "not a release"; gate G5 fails the sync if that changes or if a notebook-side page appears. | PASS |

**Verdict: READY to execute at the owner's will.** The only open inputs are the owner's go, the
push decision, and the choice between "commit the in-flight lanes first" and
`--allow-out-of-mapping-churn` for precondition 2.

---

## 3. The one command (dry-run by default, fail-closed)

```sh
~/syncfinal/tools/sync-curated.sh                 # A. preconditions + itemized preview, NO writes
~/syncfinal/tools/sync-curated.sh --apply         # write + normalize + all gates + validators, then STOP

# in the live swarm (out-of-mapping lanes in flight; the copy never reads them):
~/syncfinal/tools/sync-curated.sh --apply --allow-out-of-mapping-churn
```

Other flags: `--no-upstream-v4` (drop the Lead-pick lane), `--cur DIR` / `--repo DIR` /
`--work DIR` (rehearsal against a throwaway clone), `--help`. Exit codes: `0` ok, `2` gate or
precondition refusal, `3` post-apply gate failure (rollback printed), `64` usage.

The script pins the source/curated paths, mirror mapping, exclusions, deletion allow-list, MAC
documentation allow-list and gate patterns internally. Static audit: it executes **no** `git
fetch`, `git pull`, `git push`, `git add` or `git commit`; the commit/push commands are only
*printed* at the end for the owner. Gate C4 re-checks that HEAD did not move, so a commit cannot
sneak in.

---

## 4. The exact copy mapping (mirrors SYNC-PLAN §1, corrected by the SYNC-STAGING rehearsal)

| curated path | source | mode |
| --- | --- | --- |
| `upstream/series-6.18/` | `opensource/upstream/series-6.18/` | **mirror with `--delete`** |
| `upstream/compose/` | `opensource/upstream/compose/` | **mirror with `--delete`** (added by SYNC-STAGING: it was missing from the first staging) |
| `target-skeleton/` | `opensource/target-skeleton/` | **mirror with `--delete`** |
| `docs/incoming/{loader-re,lsw-forwarding,multi-port-probe,upstream-blockers,vendor-userspace,wifi-thermal-re}/` | same source path | copy, **NO `--delete`** (curated lane notes survive) |
| `docs/incoming/upstream-v4/` | same source path | Lead-pick retained port lane, copy, no `--delete`; `--no-upstream-v4` drops it |
| the 17 named docs (`TARGET-DESIGN.md`, `ROADMAP-OPENWRT.md`, `GPL-REQUEST.md`, `SKELETON-SMOKE.md`, `TARGET-SKELETON.md`, `REMAINING-DRIVERS.md`, `TRAILER-FORMAT.md`, `BENCH-READONLY-INVENTORY.md`, `INVENTORY-2026-11-18.md`, `LSW-SPEC.md`, `PIE-DATAPATH.md`, `MISC-SOC-BLOCKS.md`, `SMP-RE.md`, `MULTI-PORT-PLAN.md`, `SELECTOR-0x21.md`, `DOCUMENTATION-HUNT.md`, `VENDOR-SKB-BRIDGE-PORT.md`) | `opensource/docs/<same>` | copy |
| `docs/REVERSAL-REPORT.md` | **superproject** `REVERSAL-REPORT.md` | copy (curated-only name) |
| `.gitignore`, `README.md`, `NOTICE.md`, `LICENSE-*`, `tools/`, `docs/PUBLISHING.md`, `docs/README.md`, `docs/INSTALL-RECOVERY-LESSONS.md` | curated-specific | **never overwritten** (README/NOTICE wording and the curated ignores win; `docs/PUBLISHING.md` / `docs/README.md` are edited by the owner, not copied) |

**Reviewed deletion allow-list** (any other `--delete` deletion aborts the run): the 9 source-
removed files under `target-skeleton/` (`Kconfig`, `init.d/{heartbeat,luofu-pair-record,luofu_record_pair}`,
`rc.d/{K99luofu-pair-record,S01luofu-pair-record}`, `luofu/profiles/cudy_wr3000-v2.mk.unused`,
`tools/ubi-volume-check.py`) + `upstream/series-6.18/validation/release-line/patch1-backups.txt`,
and the two now-empty directories those deletions leave behind.

### Policy applied on the copy (PUBLISH.md forward rules)

- **No binaries:** `--exclude` for `.git`, `*.dtb`, `*.dtbo`, `*.o`, `*.ko`, `*.a`, `*.so*`,
  `*.bin`, `*.img`, `*.elf`, `*.ubi*`, `*.squashfs`, `*.apk`, `*.pyc`, `*.rom`, archives and
  `__pycache__`; plus a tracked-tree binary-extension gate on the result (the born-clean
  invariant of the curated repo).
- **No absolute host paths:** 330 occurrences in 49 changed files are rewritten
  `/home/<host-user>` -> `~` (the curated convention) inside the curated worktree only; a
  post-normalization scan must find 0.
- **No real per-unit MACs:** every colon-form MAC in the resulting tree must match the project's
  documentation/fixture allow-list (`02:00:00:00:00:0N` family etc.), and the box/bench OUI
  families must not appear at all. Source-side redactions are already in `ea5a02f`; the gate
  proves the copy.
- **No secrets:** key armor, `/root/.ssh`, `.omo-secrets` values fail the run. One **documented
  allowance** exists for a prose path reference (`.omo-secrets/router_ed25519`) in
  `docs/BENCH-READONLY-INVENTORY.md`, exactly 1 occurrence in exactly that file; any growth
  fails the sync.

---

## 5. Gates the script runs (fail-closed)

| gate | what it proves |
| --- | --- |
| A0-A1 | tools present; source/curated paths are git repos; no tree syncs onto itself |
| A2 | source clean **over the copy mapping** (tracked changes/untracked files inside the mapping are fatal; out-of-mapping churn needs the explicit flag) |
| A3 | curated clone clean, on `main`, `main == LOCAL origin/main`, origin is the curated repo |
| A4 | curated mirror trees hold no untracked/ignored files that `--delete` would remove |
| A5 | every mapped source path exists; destinations are not symlinks |
| A6 | no tracked binaries anywhere in the source published half; `.dtb`/`.dtbo` ignore guard present |
| A8 | copy-set content scan: text-only, 0 binary extensions, 0 NUL bytes, 0 key material, 0 non-documentation MACs, 0 OUI-family MACs (absolute host paths are counted and reported here, normalized later) |
| B1-B2 | itemized preview; every `--delete` deletion is on the reviewed allow-list |
| C0-C4 | preconditions re-checked immediately before the write; applied ops **identical** to the reviewed preview; host-path normalization; **HEAD unchanged (no commit)** |
| G1 | every changed path is inside the copy mapping |
| G2-G4 | result: 0 tracked binaries / 0 NUL-byte files; 0 secret patterns / 0 absolute host paths; 0 non-documentation MACs / 0 box-bench OUI MACs |
| G5 | "not a release" wording survives; the notebook-side publish pages are absent |
| EXCL | no Wi-Fi research lane staged (`wifi-thermal-re` is the only allowed `wifi-*` retained lane) |
| E1-E3 | `gen-series --check` (v1 26 + v2 30), `compose --check` (16-fold, 10 MATCH), `sha256sum -c validation/sha256sums.txt` (0 FAILED) on a throwaway `opensource/`-named copy |

Any failure exits non-zero and prints the exact rollback. Nothing is committed, nothing is pushed.

---

## 6. Rehearsal result (see [REHEARSAL.md](REHEARSAL.md))

Local rehearsal against a throwaway `cp -a` of the curated clone (the real clone stayed
`0 dirty` / `4bd4360` throughout):

- dry-run exit 0, preview `29 new dirs, 274 new files, 99 updated, 11 deletions`;
- `--apply` exit 0: every A/B/C/G/EXCL/E gate PASS, HEAD unchanged (no commit), resulting
  worktree = 275 new + 82 modified + 9 deleted tracked paths, 590 tracked paths expected after
  the owner's commit; 0 binary files on disk, 0 absolute host paths, 0 non-documentation MACs;
- validators: v1 26 patches up to date, v2 composed series 30 patches up to date, 10/10 compose
  `MATCH`, 0 failed sha256 sums;
- negative tests: dirty curated clone -> A3 refusal; unreviewed mirror deletion -> B2 refusal;
  foreign origin URL -> A3 refusal; strict clean mode with live out-of-mapping churn -> A2
  refusal (the flag is what tolerates it).

---

## 7. Owner run sequence (the only manual steps left)

```sh
# 1. dry-run; read the itemized preview path printed at the end
~/syncfinal/tools/sync-curated.sh --allow-out-of-mapping-churn

# 2. apply (writes the curated worktree, normalizes host paths, runs every gate + validator)
~/syncfinal/tools/sync-curated.sh --apply --allow-out-of-mapping-churn

# 3. curated-only provenance edits (the script never touches these):
#    - docs/PUBLISHING.md: new "seventeenth sync (2026-11-28)" section - pin <source pin>,
#      notebook parents, v2 30-patch form + compose layer, 12 DT bindings, L0 refresh,
#      compile-v2/image-v2 validation, the excluded artifacts recorded as sizes/hashes in prose,
#      the redacted-MAC note, the retained-lane updates, "still not a release";
#    - docs/README.md: snapshot/pin line;
#    - README.md / NOTICE.md: only if the summary claims changed (keep "not a release").

# 4. review, then commit (printed by the script; the script never does it):
git -C ~/repos/cudy-wr3000v2-openwrt status --short
git -C ~/repos/cudy-wr3000v2-openwrt diff --stat
git -C ~/repos/cudy-wr3000v2-openwrt add -A
git -C ~/repos/cudy-wr3000v2-openwrt commit -m "sync: source pin <pin> - ..."

# 5. STOP. The push is a separate owner decision: network re-fetch, the G6 fresh-clone check
#    (SYNC-STAGING §6), then `git push origin main` only on the explicit go.
#    A "no" decision discards the local sync commit only:
#    git -C ~/repos/cudy-wr3000v2-openwrt reset --hard origin/main
```

---

## 8. Findings, honest limits, and what this lane did NOT do

- **Dangling symlinks carried from the source:** the mirrored `target-skeleton` keeps
  `rc.d/S96luofu_record_pair -> ../init.d/luofu_record_pair` and `rc.d/S99heartbeat ->
  ../init.d/heartbeat`; the source removed `init.d/` itself, so these are dangling **in the
  source HEAD too**. The sync mirrors the source byte-for-byte; fixing the target-skeleton's
  symlinks is a separate source-lane finding, not a sync action.
- **The live swarm makes "whole tree clean" unreachable:** other lanes keep untracked/edited
  files outside the copy mapping. The script defaults to strict clean (SYNC-PLAN §0.2) and
  `--allow-out-of-mapping-churn` is the explicit, documented tolerance; the copy never reads
  out-of-mapping paths and gate C0 re-checks the mapping scope immediately before the write.
- **Local refs only:** "curated clone at its remote tip" is verified against the LOCAL
  `origin/main` (last fetched 2026-11-21). Re-fetch is a network action reserved for the owner;
  the G6 fresh-clone check after the push is also theirs.
- **No `publish-prep-check.sh` run** (it has a known 35+ min hang in the recursive SPDX grep);
  the targeted binary/MAC/secret/host-path scans in the script replace it for this lane. The
  full checker remains an owner/lane step after all lanes land.
- **The script is host-local** (`~/syncfinal/tools/sync-curated.sh`), outside the notebook and
  outside the copy mapping; this page + [REHEARSAL.md](REHEARSAL.md) are the tracked record.
  Script sha256 at the final rehearsal:
  `28c1b9148c305bb628dbf2afff399ccf11738e1f5c2fc2883473b795a902ae75`.
- **No network, no router contact, no curated-repo write, no commit, no push** was performed by
  this lane. The real curated clone was read once for status/refs and never modified.
- This lane itself adds an untracked `docs/incoming/sync-final/` directory: it is **not** in the
  copy mapping (it never reaches the curated repo), but it counts as out-of-mapping churn for
  the script's strict mode until the Lead commits it.
- The M2/bench/Wi-Fi research record stays in the notebook: nothing from the wifi-research
  lanes is part of this sync.
