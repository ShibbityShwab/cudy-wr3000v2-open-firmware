# SYNC-STAGING - the curated `cudy-wr3000v2-openwrt` sync: preconditions re-verified LIVE and staged (NOT executed, NOT pushed)

**Lane:** `curedsync` (host-only preparation). **Status: STAGED ONLY.** No commit, no push,
no fetch, no network action, no write to a curated repository, no history rewrite, no device
contact. This page re-verifies the preconditions of
[SYNC-PLAN.md](SYNC-PLAN.md) against the live trees, updates the stale-gap number, and stages
the exact commands so the sync (and only then the push) is one owner approval away.

**Staged:** 2026-11-28 session (host clock 2026-11-27 ~10:40-11:10 +07; the repo clock runs
ahead - the newest dated ledger entry is the 2026-11-28 11:00 GENIMAGE2 record, which this
staging post-dates). Companion live artifacts (scratch, regenerable): `/tmp/curedsync-main/`
(`delta-current.txt`, `manifest-new.txt`, `manifest-changed.txt`, `publish-prep-check.out`).

**One-line status:** the source has MOVED since the 2026-11-25 plan (the plan was prepared at
source `e7d6cd4`, 251 commits behind the curated pin; the source is now `4414478`, **442
commits behind the pin**), the curated repo is still clean at `4bd4360` == its local
`origin/main`, and the four preconditions are **2 PASS / 1 FAIL-in-flight / 1 owner-gated** -
the sync is stageable but must not run until the in-flight lanes land and the four fail-closed
findings below (10 tracked `.dtb/.dtbo` build artifacts, real per-unit MACs in retained-lane
files, notebook-side publish pages, host paths in the genimage2 evidence) are handled.

---

## 1. The four sync preconditions (from SYNC-PLAN.md §0) - live re-check

| # | precondition (plan) | live state | evidence (this session, host-only) |
| ---: | --- | --- | --- |
| 1 | The Lead's explicit go (the push is a separate decision) | **NOT YET GIVEN** - expected; this staging exists so the go is the only missing piece | this page is prepared, nothing executed |
| 2 | Source tree settled and clean: `git -C opensource status --porcelain` empty + the upstream series final | **FAIL (in-flight, expected)** - submodule HEAD = `4414478` (the 2026-11-28 decode/fix wave, committed); worktree has 3 untracked in-flight paths: `docs/incoming/upstream-v4/VERIFY-IMAGE.md` + `docs/incoming/upstream-v4/validation/image-v2/` (the genimage2 lane - the newest ledger entry 2026-11-28 11:00 names them as its evidence) and `docs/incoming/wifi-rx-create-landing/` (createland lane, actively running during staging). The root also has in-flight ledger edits (see §2a) | `git -C opensource status --porcelain` (three `??` lines); `ps` showed the pool-writer lane executing at staging time; the shared worktree is live |
| 3 | Curated clone clean and at its remote tip | **PASS (local ref)** - `/home/shibbityshwab/repos/cudy-wr3000v2-openwrt`: `main` = `origin/main` = `4bd4360`, porcelain EMPTY, 323 tracked files, **0 binary files**. Caveat: the comparison is against the local `origin/main` ref (last fetched 2026-11-21); this lane performs no network, so the live remote was not re-fetched | `git -C <cur> status -sb` = `## main...origin/main`, `rev-parse main origin/main` = `4bd4360d5...` both; binary scan prints "NO BINARY FILES" |
| 4 | No release claim implied (the curated repo stays "not a release") | **PASS (by construction)** - the staged copy commands touch content only; the README/NOTICE "curated research material, not a release" wording is preserved and re-gated after the copy (§6 G5) | curated `README.md`/`NOTICE.md` wording at `4bd4360`; gate G5 below |

**Precondition verdict: the sync must wait on #1 and #2.** #2 is the live blocker: the
genimage2 + createland lanes are still producing files in the shared submodule worktree, and
the root ledger is being edited. Re-run gate S1 (below) immediately before the sync.

## 2. The mission's four live checks (a-d)

### (a) Root notebook - clean/synced state

- `master` = `0689405` ("SESSION WAVE 2026-11-28 ... the upstream v2 form compile-accepted
  (30/30, RC=0, bindings 0 errors)"), **2 commits ahead** of local `origin/master` (`1309c6d`).
  The two unpushed commits are documentation-only: `STATUS.md`, `mem-entries.md`,
  `mem-entries-INDEX.md`, the `opensource` submodule pointer (`4414478`).
- Worktree: at 10:41 the only dirt was the submodule; at 10:55 `mem-entries.md` and
  `mem-entries-INDEX.md` became modified (the Lead/lanes appending entries) - the root is a
  live shared worktree; expect it to keep moving until close-out.
- `tools/check-repo.sh` = **PASS (10/10)**: docs/tools, shadow guard, kernel snapshot, no vendor
  `.ko` in the root, no vendor `.o/.ko` in the published half, STATUS freshness, no retired
  phrases, links, tool refs.
- The notebook push (root + legacy submodule) remains a separate Lead decision (README.md
  checklist item 12), unchanged.

### (b) `opensource/` submodule - the new wave + secrets/vendor-byte scan

- HEAD = **`4414478`** "the 2026-11-28 decode/fix wave" (rxidx/destnib2/intervalstore2/beacon-fix
  0001-0003/genseries wave: v2 30/30 host-accepted + compile PASS, 133/133 hashes, DTS
  byte-identical) - **present and committed**; the lane dirs are present. The submodule is
  **2 commits ahead** of its local `origin/master` ref (`45765e7`); the legacy repo push is
  Lead/owner-gated.
- Tracked-file binary scan (the mission's extension list + more), run live:
  `git -C opensource ls-files | grep -Ei '\.(ko|o|bin|img|dtb|dtbo|elf|ubi|squashfs|apk|pyc|so|a|rom)$'`
  → **10 hits, all `.dtb/.dtbo` build artifacts compiled from our own DTS** (no vendor `.ko/.o`,
  no firmware `.bin/.img`, no UBI, no pyc):

  | path (tracked in the submodule at `4414478`) | size | origin |
  | --- | ---: | --- |
  | `upstream/series-6.18/validation/release-line-v3/luofu-r116.dtb` + `.series.dtb` | 2 files | release-line v3 validation |
  | `upstream/series-6.18/validation/release-line-v4/luofu-r116.dtb` + `.series.dtb` | 2 files | release-line v4 validation |
  | `docs/incoming/upstream-v4/validation/compile-v2/luofu-r116.dtb` / `.strict.dtb` / `.w1.dtb` / `luofu-r116-overlay.dtbo` | 4 files | compile-v2 gate (added by `4414478`) |
  | `docs/incoming/upstream-v4/validation/release-line-v4/luofu-r116.dtb` + `.series.dtb` | 2 files | upstream-v4 release-line v4 |

  These are **our** compile outputs (not vendor-derived), but the curated repo is born-clean
  with a **0-binary-files invariant** and its exclusion table already lists build/validation
  artifacts as prose-only; the sync must therefore EXCLUDE these 10 paths and record their
  hashes in prose (see §4.1). This is a NEW finding vs the 2026-11-25 plan (which knew of 2
  historical `.dtb`; the wave added 8 more).
- Secrets scan (tracked text): no `BEGIN ... KEY`, no `.omo-secrets` path tracked, `.omo-secrets`
  mentions are doc references only. **No secret material.**
- MAC scan (tracked text): **real per-unit MACs found in retained-lane files** - see §4.2
  (fail-closed for the curated copy).
- `opensource/tools/publish-prep-check.sh`: **aborted at staging time** after 35+ min in its
  recursive SPDX grep (the checker walks the huge gitignored tree - `build/linux-kbuild`,
  `firmware/`, `dumps/` - and made no progress past section B). The partial output (captured
  to `/tmp/curedsync-main/publish-prep-check.out`) reproduces the known set: missing root
  LICENSE/COPYING/NOTICE links (B2), worktree-dirty and 2-ahead WARNs. Re-run the full checker
  after the lanes land (the recorded 2026-11-25 run was 19 PASS / 7 FAIL / 6 WARN with no new
  finding from this wave's files).

### (c) Curated `cudy-wr3000v2-openwrt` stale-by-N gap (recomputed live)

- Pin: source `a0aa6b1` (2026-11-22, the sixteenth sync, W23 thermal) → curated tip `4bd4360`.
- Source now `4414478`. **Stale-by: 442 source commits** (`git -C opensource rev-list --count
  a0aa6b1..HEAD` = 442; the plan's 251 was measured at `e7d6cd4`; +191 since).
- Per-file delta recomputed by sha256 (curated tree vs source, same-path): **102 changed +
  19 curated-only** (was 92 changed / 16 curated-only in the plan). Break-down of the 102:
  21 docs, 8 `target-skeleton` patches-6.18 L0 refreshes (`005/006/007/009/010/013/015/016`),
  24 more target-skeleton files (DTS, image recipe, tools, port-notes), 10 retained-lane
  docs, ~39 upstream/series-6.18 files (cover/README/validation/manifest/8 series patches).
- Source-only syncable paths (new since the pin), by category:
  - `upstream/` - **175 new**: the **v2 30-patch review form** (`series/v2/` + `source/` fold
    diffs), the **compose engine tree** (10 descriptors + fragment diffs + `tools/compose.py`),
    `commit-messages/v2/` + 4 new L0 messages (`0027-0030`), `tools/dts-upstream-filter.py`,
    validation dirs `series-v2/`, `release-line-v3/`, `release-line-v4/` (of which 4 files are
    the `.dtb` artifacts to exclude).
  - `target-skeleton/` - **15 new**: the **12 luofu YAML DT bindings** (`docs/bindings/` - PR
    gate 6) + bindings README, `S96luofu_record_pair`, `docs/incoming/qm-decode/` doc.
  - named docs - 2 new syncable (`docs/DOCUMENTATION-HUNT.md`, `docs/VENDOR-SKB-BRIDGE-PORT.md`);
    3 of the plan's named docs must stay notebook-side per the curated convention (§4.3).
  - retained lanes - 1 new (`docs/incoming/lsw-forwarding/TRACK-STATUS.md`).
  - `docs/incoming/upstream-v4/` - **72 files** (the upstream-submission lane: V2 generation
    docs, VERIFY-COMPILE, compile-v2 + image-v2 evidence) - a **Lead-pick** to include as a
    retained port lane (policy allows "any new port-relevant, text-only lane the sync owner
    picks"); 6 of its files are `.dtb/.dtbo` to exclude.
- Features now in the source but absent from the curated repo: the v2 30-patch upstream form
  (30/30 apply, compile RC=0, bindings 0 errors, DTS byte-identical `1c200daf`, image chain
  RC=0 and reproducible - 6,256,959 B `878593b9...`), the 16-fold composition layer, the 12
  DT bindings, the 8 revised L0 patches, the 4 new L0 commit messages (0027-0030), the new
  validation records, and the retained-lane updates (lsw-forwarding CFE phase analyses, m1b
  results, qm-decode). The Wi-Fi firmware decode lanes (rxidx/destnib2/intervalstore2/
  beacon-fix + all `wifi-*` lanes) are policy-excluded from the curated repo, unchanged.
- Curated `cudy-wr3000v2-cve`: `9b1e7d1` == local `origin/main`, clean, unchanged - **no sync
  needed**.

### (d) Legacy submodule / history-purge state - UNCHANGED, owner-gated

- Per `opensource/docs/PUBLISH-PREP.md` + `PUBLISH-PURGE-RUNBOOK.md`: the legacy
  `cudy-wr3000v2-open-firmware` repo stays public; its history carries the ten vendor TR6560
  BSP `.o` files + one accidental pyc. The purge runbook (P0-P9) was dry-run validated
  2026-11-21 in throwaway clones and **never executed**. Owner-only: force-push `master`,
  branch delete-or-rewrite, GitHub Support cache purge; legacy containment (archive/private)
  is also owner-only. Live refs have moved since the 2026-11-21 audit (local `origin/master`
  ref now `45765e7`), which the runbook's P0 re-audit step anticipates. **No change; nothing
  for this lane to do.**

## 3. The stale-gap number (for the provenance edit)

**442 source commits behind** (pin `a0aa6b1` → source `4414478`); 102 changed + 193 new
syncable paths (minus the 10 binary-artifact excludes and the 3 notebook-side pages) + 72
upstream-v4 files as the Lead-pick. The seventeenth-sync provenance section must quote:
pin `4414478` (notebook parents `0689405`/`e9ed92d`), L0 66 (001-060, 066/067; 062-065 excluded
bench diagnostics) with 8 refreshed patches, the v2 30-patch form, the 12 bindings, and the
compile/image evidence.

## 4. Findings that gate the sync (fail-closed; resolved BEFORE any copy)

### 4.1 - ten tracked `.dtb/.dtbo` must not enter the curated repo
Exclude the 10 paths listed in §2b from the copy (`rsync --exclude`, or per-file). Record the
DTB hashes in prose in the provenance section instead (the established pattern: "DTB 12,680 B
sha256 `2a5eb334...`"). Keeps the curated 0-binary invariant.

### 4.2 - real per-unit MACs in retained-lane files must be redacted in the SOURCE first
The source HEAD carries real unit/bench MACs in files the sync would copy; the curated repo
currently contains **none** (verified by the same scan on `4bd4360`). The source-side redaction
is a notebook-lane edit (write scope outside this lane) and must land BEFORE the sync gate
runs. Exact locations (tracked at `4414478`):

| file | lines | values to redact |
| --- | --- | --- |
| `docs/incoming/lsw-forwarding/cfe/FLOW-MODEL.md` | 114 | box MACs `d4:0d:ab:64:1c:73` / `:74` + LAN IP `192.168.50.115` |
| `docs/incoming/lsw-forwarding/cfe/FWD-PHASE-ANALYSIS.md` | 49, 52, 63, 65 | box MACs (colon form AND byte-reversed hex words `731c64ab 0dd4`), bench NICs `00:e0:4c:63:17:58`, `00:e0:4c:68:02:14` |
| `docs/incoming/lsw-forwarding/cfe/OUR-SIDE-VALIDATION.md` | 25, 99 | bench NIC `00:e0:4c:63:17:58` (both byte orders) |
| `docs/incoming/lsw-forwarding/MINIMAL-EXPERIMENT.md` | 150 | bench NIC `00:e0:4c:63:17:58` |
| `docs/incoming/lsw-forwarding/UNKNOWNS-AND-READS.md` | 68, 243 | bench NIC `00:e0:4c:63:17:58` |
| `docs/incoming/lsw-forwarding/m1b/M1B-RESULTS.md` | 31, 32, 62, 63 | bench NICs `00:e0:4c:63:17:58`, `00:e0:4c:68:02:14` |
| `docs/incoming/lsw-forwarding/E0A-ANALYSIS.md` | 43 | box MAC prefix `d4:0d:ab:...` |
| `target-skeleton/docs/incoming/qm-decode/LIVE-DEVMEM-EXPERIMENTS.md` | 36 | bench NIC `00:e0:4c:63:17:58` |

Suggested replacements follow PUBLISH.md's convention: box MACs →
`02:00:00:00:00:01`/`02:00:00:00:00:02` (and the matching reversed hex words), bench NICs →
`02:00:00:00:00:0a`/`02:00:00:00:00:0b`, LAN IP → a documentation value (e.g. `192.168.50.100`).
The gate G4 below fails the sync if any of these survive.

### 4.3 - the three publish pages stay notebook-side (curated convention)
`docs/PUBLISH-PREP.md`, `docs/PUBLISH-READINESS.md`, `docs/PUBLISH-PURGE-RUNBOOK.md` are NEW
source paths but the curated repo's own eleventh-sync record explicitly keeps the purge runbook
+ publish-policy pages notebook-side (they describe destructive legacy-repo operations and quote
the real MACs). Do NOT copy them; the curated repo publishes only the pointer/status.

### 4.4 - the genimage2 lane's untracked evidence carries host paths
`docs/incoming/upstream-v4/VERIFY-IMAGE.md` and `validation/image-v2/artifacts.sha256` contain
`/home/shibbityshwab/...` scratch-clone paths. Per the curated convention (host paths → `~`),
the genimage2 lane must sanitize these before its commit lands; the sync gates G3/G4 check.

## 5. The staged sync (exact ordered commands; dry-run first; STOP before push)

```sh
# 0. variables
REPO=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
SRC=$REPO/opensource
CUR=/home/shibbityshwab/repos/cudy-wr3000v2-openwrt

# S1. gates (MUST pass; re-run IMMEDIATELY before the sync - the worktree is live)
git -C "$SRC" status --porcelain                          # MUST be empty (lanes landed)
git -C "$SRC" log --oneline -1                            # record the source pin (expect 4414478 or newer)
git -C "$CUR" status --porcelain                          # MUST be empty
git -C "$CUR" rev-parse main origin/main                  # MUST be equal; re-fetch first if the remote may have moved (network action - Lead/owner)

# S2. source-side redactions already landed (gates S1 + the §4.2 list); verify:
git -C "$SRC" grep -nE 'd4:0d:ab|00:e0:4c:63:17:58|00:e0:4c:68:02:14' -- docs/incoming/lsw-forwarding target-skeleton/docs/incoming || echo OK

# S3. dry-run the mirrored trees (no writes; --exclude keeps the curated 0-binary invariant)
EXCL='--exclude=*.dtb --exclude=*.dtbo'
rsync -an --delete $EXCL --itemize-changes "$SRC/upstream/series-6.18/" "$CUR/upstream/series-6.18/"
rsync -an --delete $EXCL --itemize-changes "$SRC/target-skeleton/" "$CUR/target-skeleton/"
# optional Lead-pick: rsync -an $EXCL "$SRC/docs/incoming/upstream-v4/" "$CUR/docs/incoming/upstream-v4/"

# S4. dry-run the retained lanes + named docs (no --delete; review-only)
for d in loader-re lsw-forwarding multi-port-probe upstream-blockers vendor-userspace wifi-thermal-re; do
  rsync -an --delete "$SRC/docs/incoming/$d/" "$CUR/docs/incoming/$d/"
done
rsync -an "$SRC/docs/DOCUMENTATION-HUNT.md" "$SRC/docs/VENDOR-SKB-BRIDGE-PORT.md" "$CUR/docs/"
# named-doc in-place updates are covered by the two tree mirrors where applicable; apply the
# remaining CHANGED docs per the reviewed /tmp/curedsync-main/manifest-changed.txt list

# S5. apply (after reviewing the dry-run item lists)
rsync -a --delete $EXCL "$SRC/upstream/series-6.18/" "$CUR/upstream/series-6.18/"
rsync -a --delete $EXCL "$SRC/target-skeleton/" "$CUR/target-skeleton/"
# ... retained lanes + named docs as reviewed; NEVER copy: docs/PUBLISH-PREP.md,
#     docs/PUBLISH-READINESS.md, docs/PUBLISH-PURGE-RUNBOOK.md, any .dtb/.dtbo, any wifi-* lane,
#     .omo-secrets, build/, dumps/, the notebook's offensive tools.

# S6. provenance edits (curated-only files, never copied):
#   docs/PUBLISHING.md      - new "## The seventeenth sync (2026-11-28): ..." section:
#                             pin 4414478, notebook parents 0689405/e9ed92d, L0 66 (8 refreshed),
#                             v2 30-patch form + compose layer, 12 DT bindings, compile-v2
#                             (RC=0, bindings 0 errors, DTB 12,680 B 2a5eb334...) + image-v2
#                             (6,256,959 B 878593b9..., reproducible), the excluded artifacts
#                             (10 dtb/dtbo recorded as hashes in prose), the redacted-MAC note,
#                             the retained-lane updates, "still not a release".
#   docs/README.md          - snapshot/pin line refresh.
#   README.md / NOTICE.md   - update ONLY if the summary claims change (v2 form 30/30 + image
#                             chain facts); keep "curated research material, not a release".

# S7. curated-side validation refresh (the curated convention re-runs the validators on its own tree)
(cd "$CUR/upstream/series-6.18" && python3 tools/gen-series.py --check)     # v1 26/26 + v2 30/30
"$CUR/upstream/series-6.18/tools/check-release-line.sh" <linux-6.18.60.tar.xz> /tmp/curedsync-rl  # L0 55/55
(cd "$CUR/upstream/series-6.18" && sha256sum -c validation/sha256sums.txt)  # after regenerating sums against the curated tree

# S8. commit in the curated clone (still NO push)
git -C "$CUR" add -A
git -C "$CUR" commit -m "sync: source pin 4414478 - v2 30-patch upstream form + compose layer + 12 DT bindings + L0 refresh + compile/image validation + retained-lane updates (2026-11-28 decode/fix wave close-out)"
git -C "$CUR" log --oneline -3
# then STOP. The push is the owner's explicit decision, exactly as PUBLISH.md requires.
# If the decision is no: git -C "$CUR" reset --hard origin/main discards the local sync commit only.
```

## 6. Pre-push verification gates (read-only, in the curated clone, BEFORE the commit and again after it)

```sh
CUR=/home/shibbityshwab/repos/cudy-wr3000v2-openwrt
# G1 - clean status + no stray untracked
git -C "$CUR" status --short
# G2 - 0 binary files anywhere in the tracked tree (the born-clean invariant)
git -C "$CUR" ls-files | grep -Ei '\.(o|ko|a|so|bin|img|dtb|dtbo|elf|ubi|squashfs|apk|pyc)$' || echo 'no binary files'   # MUST print 'no binary files'
# G3 - no secret/credential/host-path patterns
git -C "$CUR" grep -nE 'BEGIN (RSA|OPENSSH|EC|PRIVATE) KEY|\.omo-secrets|/home/shibbityshwab' || echo 'no secret/host-path patterns'
# G4 - no non-documentation MACs in the NEW/changed paths (the pre-existing fixtures are known)
git -C "$CUR" status --porcelain | awk '{print $2}' | xargs -r grep -nE '([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}' \
  | grep -vE '02:00:00:00:00|00:11:22:33:44:55|aa:bb:cc:dd:ee:ff|10:20:30:40:50:60|00:00:00:00:00:00|ff:ff:ff:ff:ff:ff' \
  || echo 'no non-documentation MACs in new/changed files'
# G5 - the no-release wording survives; relative links resolve in the curated tree
grep -n 'not a release\|curated research material' "$CUR/README.md" "$CUR/NOTICE.md" "$CUR/docs/README.md"
# G6 - the fresh-clone check the earlier syncs used (post-push, Lead/owner, network):
#   git clone --depth 1 https://github.com/ShibbityShwab/cudy-wr3000v2-openwrt.git /tmp/curedsync-clone
#   verify: sha256sum -c upstream/series-6.18/validation/sha256sums.txt, gen-series --check,
#   series/v2 byte-identical to the source, 0 binary files, no secret/MAC patterns.
```

A sync is acceptable only if G1-G5 all pass; the push happens only after the owner's go and G6.

## 7. Owner-gated items (unchanged, explicitly NOT done by this lane)

1. **The go for this sync** and, separately, **the push** of the curated repo (SYNC-PLAN
   precondition #1; README item 11).
2. **MAINTAINERS / DCO / SPDX / Copyright identity** - the upstream submission's author
   identities and sign-offs (goal-round-80 note: "the owner's go (the sync, the MAINTAINERS,
   the DCO, the history purge)"); still open, owner-only.
3. **The legacy history purge** + containment (archive/private) - runbook dry-run validated,
   never executed; owner-only force-push/branch/cache actions (§2d).
4. The notebook pushes (root 2 commits ahead, submodule 2 ahead of its local origin ref) -
   Lead's explicit go, separate from the curated sync.
5. Root `LICENSE`/`NOTICE` pair and the B2 publish-prep items - owner/lane, unchanged.

## 8. Honest limits

- No network was used: the curated "at its remote tip" claim rests on the local `origin/main`
  ref (last fetched 2026-11-21); the root/submodule "ahead" counts rest on local refs.
  Re-fetch is a network action reserved for the Lead/owner immediately before acting.
- The delta/manifest classification follows `docs/PUBLISHING.md`'s curation rules; the
  upstream-v4 lane inclusion and any new retained-lane pick are the sync owner's review.
- The shared worktree was actively changing during staging (ledger edits, a new createland
  lane, pool-writer selftests running); every "live" value above is pinned to its timestamp
  and S1 re-gates everything at run time.
- `publish-prep-check.sh` was aborted during staging (stuck in its recursive SPDX grep over the
  gitignored tree; 35+ min, no progress past section B); its partial output is at
  `/tmp/curedsync-main/publish-prep-check.out` and matches the recorded 2026-11-25 FAIL/WARN
  set - no new failure class was observed. Re-run it after the lanes land, before the sync.

## 9. Evidence pins (regenerable, host-only)

- stale count: `git -C opensource rev-list --count a0aa6b1..HEAD` → `442` (HEAD `4414478`).
- delta: `/tmp/curedsync-main/delta-current.txt` (sha256 same-path compare; 102 changed /
  19 curated-only; generator in `/tmp/curedsync-main/`).
- manifests: `/tmp/curedsync-main/manifest-new.txt` (A 175 / B 15 / C 5 / D 1 / E 72 /
  F 3046 / H 211), `/tmp/curedsync-main/manifest-changed.txt` (102).
- binaries: `git -C opensource ls-files | grep -Ei '\.(ko|o|bin|img|dtb|dtbo|elf|ubi|squashfs|apk|pyc|so|a|rom)$'`
  → the 10 `.dtb/.dtbo` paths of §2b; curated: `git -C <cur> ls-files | grep ...` → none.
- MACs: the §4.2 table (source scan) vs `git -C <cur> grep -nE 'd4:0d:ab|10:ff:e0'` → no hits.
- root: `git status`, `git log --oneline -2 origin/master..HEAD`; check-repo.sh 10/10 PASS.
- submodule: `git -C opensource status --porcelain` (3 untracked paths), `rev-parse HEAD
  origin/master` (`4414478` / `45765e7`).
- publish-prep partial (run aborted at the slow SPDX grep): `/tmp/curedsync-main/publish-prep-check.out`.
- ledger context: `mem-entries.md` newest entry 2026-11-28 11:00 (GENIMAGE2 - names the
  untracked `image-v2/` + `VERIFY-IMAGE.md` as its evidence).
