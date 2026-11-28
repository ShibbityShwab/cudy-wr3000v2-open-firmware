# REHEARSAL - the one-command curated sync, rehearsed end-to-end (host-only, NOT executed on the real clone)

Companion to [SYNC-FINAL-PLAN.md](SYNC-FINAL-PLAN.md). **Status:** rehearsed on a throwaway
`cp -a` of the curated clone; the real curated clone was never written, nothing was committed,
nothing was pushed, no network was used. Full host-side evidence (logs + the itemized rsync
operations) is under `~/syncfinal/rehearsal/` and `~/syncfinal/work/`; this page is the tracked
summary.

**Script:** `~/syncfinal/tools/sync-curated.sh` - sha256
`28c1b9148c305bb628dbf2afff399ccf11738e1f5c2fc2883473b795a902ae75` at the final rehearsal.

## Context

| item | value |
| --- | --- |
| source | `opensource` at `ea5a02f` (`master`), copy mapping clean, 4,360 tracked files |
| source commits since pin `a0aa6b1` | 481 |
| curated parent | `4bd4360`, clean, 324 tracked, `main == LOCAL origin/main` (no fetch) |
| rehearsal clone | throwaway `cp -a` at `~/syncfinal/rehearsal/curated` (real clone stayed `0 dirty` / `4bd4360` throughout) |

## Runs

| # | run | exit | result |
| ---: | --- | ---: | --- |
| R1 | dry-run (`--cur <rehearsal clone>`) | 0 | `29 new dirs, 274 new files, 99 updated files, 11 deletions`; no writes |
| R2 | apply (`--apply --allow-out-of-mapping-churn`) | 0 | all gates PASS; validators PASS; staged in the worktree; HEAD unchanged (**no commit**) |
| R3 | dry-run against the **real** clone (default target) | 0 | same preview; real clone still 0 dirty afterwards |
| R4 | `--no-upstream-v4` dry-run | 0 | `20 new dirs, 188 new files, 99 updated, 11 deletions` (the Lead-pick lane dropped) |
| N1 | dirty curated clone | 2 | `FAIL [A3] curated clone is NOT clean (1 paths)` |
| N2 | curated clone with a stray tracked file under a `--delete` mirror | 2 | `FAIL [B2] unreviewed deletion(s) ...` (reviewed-deletion allow-list works) |
| N3 | curated clone whose `origin` points at another repo | 2 | `FAIL [A3] origin is not the curated repo` |
| N4 | strict source-clean mode with the live out-of-mapping churn present | 2 | `FAIL [A2] source tree is NOT clean` (the documented flag is what tolerates it) |

## Result facts (R2)

- HEAD still `4bd4360`: gate C4 proves the script stopped **before** any commit.
- worktree diff **366 paths** = 275 new untracked + 82 modified tracked + 9 deleted tracked;
  the other 17 of the 99 updated paths collapse back to identical curated files after the
  host-path normalization; `91 files changed, 3872 insertions(+), 2227 deletions(-)` (before
  the 275 new files are staged).
- expected curated tree after the owner's `git add -A` + commit: **590 tracked paths**
  (`324 -> 590`); 2 carried symlinks (`rc.d/S96luofu_record_pair`, `rc.d/S99heartbeat`) - both
  dangling in the **source** too (pre-existing source finding, not a sync defect).
- policy invariants on the result: **0** binary files on disk (0 `.dtb/.dtbo`, 0 vendor
  `.o/.ko/.bin/.img`), **0** absolute host paths (330 occurrences in 49 files normalized to `~`),
  **0** non-documentation MACs, **0** box/bench OUI-family MACs, **0** key material; **1**
  documented prose reference to `.omo-secrets` (in `docs/BENCH-READONLY-INVENTORY.md`, exactly
  the allowance the script enforces).
- validators: `gen-series --check` -> `v1 series up to date (26 patches)` +
  `v2 composed series up to date (30 patches)`; `compose --check` -> 10 `MATCH`, 0 failures;
  `sha256sum -c validation/sha256sums.txt` -> 0 FAILED.
- rollback drill: a failed apply followed by the printed
  `git reset --hard 4bd4360 && git clean -fd` restored the rehearsal clone to `324` tracked /
  `0` dirty.

## Logs (host-only)

`~/syncfinal/rehearsal/logs/{dryrun,apply,dryrun-real-clone,dryrun-no-upstream-v4,negative-*}.log`,
`~/syncfinal/rehearsal/logs/preview-final.tsv` (the 462 itemized rsync operations applied),
`~/syncfinal/rehearsal/logs/validators-final.txt`, and per-run artifacts under
`~/syncfinal/work/runs/`. `~/syncfinal/rehearsal/EVIDENCE.md` is the extended evidence note.

## Limits

- The "remote tip" claim is against the LOCAL `origin/main` ref (no network). The post-push
  G6 fresh-clone check is a network step owned by the owner.
- The rehearsal proves the procedure and the gates, not the live remote.
- The rehearsal clone is intentionally left in the staged-but-uncommitted state (R2) as evidence.
