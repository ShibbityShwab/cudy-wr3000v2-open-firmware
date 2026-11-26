# v2 composed generation - the fold descriptors wired into gen-series.py (2026-11-27)

<!-- SPDX-License-Identifier: GPL-2.0-only -->

**Lane:** `upstream-v4` (extended; this page continues the work of the
composition scaffold and the 16-fold descriptor set from goal rounds 69-70
and 78-80).  **Host-only** (no device, no bench link, no UART/TFTP/flash, no
network downloads; no vendor bytes or secrets touched).  Session date
2026-11-27 (the repo clock).  Supersedes the "v2 generation blocked" states
of this directory where they concern the *generator pipeline*; the *content*
gaps it finds are new and itemised in section 6.

## Verdict in one paragraph

The 11 composed v2-fold entries are now **wired into the series generator**:
`tools/gen-series.py --v2` (alias `--compose`) builds the 30-patch review
form in `series/v2/` from the composition descriptors
(`opensource/upstream/compose/*.json`), every composed diff is verified
fail-closed against its recorded `expected_sha256` (`compose.py --check`
**11/11 MATCH**), and `gen-series.py --check` covers **both** forms (v1
26/26 byte-identical + v2 30/30).  The v1 form is byte-for-byte unchanged
(the extended validation harness re-ran it 26/26 PASS).  The honest negative:
the composed form is **not host-accepted** - only **18/30** entries apply to
pristine linux-6.18.60 (patch(1) and `git apply` agree; first failure is
composed 0009).  The 9 first-order failures are exactly the folds whose L0
hunks were never re-contextualized to the v2 entry order (the
`FOLD-EXECUTION.md` blocked list), and the descriptor drop lists are still
empty, so the bench gates remain inside the composed diffs.  Nothing was
posted or pushed; no device was touched.

## 1. What this lane changed (write scope kept)

Only `opensource/upstream/series-6.18/{tools,series,commit-messages,
validation}` and this lane directory (`opensource/docs/incoming/upstream-v4/`)
were touched.  The L0 bench stack, the descriptors, the release line and
every other lane were left alone.

| file | change |
| --- | --- |
| `tools/gen-series.py` | new `--v2`/`--compose` mode: builds the 30-patch form into `series/v2/` (19 1:1 entries keep the byte-identical path; the 11 composed entries are assembled by the fold engine and sha-verified against the descriptors); `--check` now verifies both forms (restrict with `--v1`/`--v2`); `series/v2/01-commit-messages.md` is the generated v2 mapping doc |
| `tools/compose.py` | explicit `--check`/`--write`/`--selftest` modes; `--write` emits the bare composed diffs to `series/v2/source/` as provenance; importable by the generator (no behaviour change to the 11/11 MATCH contract) |
| `tools/run-validation.sh` | optional `--series <dir>` (default `series/` = v1); everything else unchanged |
| `series/v2/` | new: 30 generated patches + the v2 mapping doc + `source/` (11 bare composed diffs) |
| `commit-messages/0027..0030` | the four new RFC messages re-wrapped to 75 columns and reworded where they claimed the fold already dropped the bench gates (section 4) |
| `validation/sha256sums.txt` | v2 section appended (30 patches + 11 composed diffs); 134/134 verify |
| `validation/series-v2/` | new logs: apply matrices, checkpatch, harness run, summary |
| `README.md`, `05-release-line.md` | name the composed generation, the `--v2` contract and the not-host-accepted status (05 section 15) |

No commit was made; the Lead reviews and commits (lane rule).

## 2. The verification contracts (all hold)

```
tools/compose.py --check        -> 11/11 MATCH            (rc 0)
tools/compose.py --selftest     -> PASS
tools/gen-series.py --check     -> v1 series up to date (26 patches)
                                   v2 composed series up to date (30 patches)
tools/run-validation.sh --use-tree <pristine> <workdir>   -> v1 control:
                                   26/26 patch(1), 26/26 git am, identical
                                   trees, 0 errors / 73 warnings (unchanged)
sha256sum -c validation/sha256sums.txt                    -> 134/134 OK
```

Drift detection was re-tested: an appended byte to a v2 patch makes
`gen-series.py --check` exit 1 with the file named on stderr; a composed
diff that no longer matches its descriptor aborts the generator fail-closed
before anything is written.

## 3. The apply validation (the honest negative)

Pristine linux-6.18.60 (the 2026-11-22 re-validation extraction, read-only
via reflink copies), sequential application of `series/v2/`:

- strict harness (`run-validation.sh --series series/v2`): **dies at patch
  0009** (composed GEMAC) -
  `../../upstream/series-6.18/validation/series-v2/harness-patch-apply.log`;
- per-patch matrix with snapshot rollback: **18/30 apply** with patch(1),
  identical verdict with `git apply --check` -
  `../../upstream/series-6.18/validation/series-v2/patch-matrix.txt`,
  `gitapply-matrix.txt`, `patch-summary.txt`.

First-order failures (the composed entry's own folded hunks do not match the
tree state at its v2 position; attribution matches the fold-probe in
`../upstream-v2-finish/validation/fold-probe.md`):

| entry | folded pieces | why it fails at its v2 position |
| --- | --- | --- |
| 0009 | 009+038+041+051 | 038/041/051 hunks need the post-0020/0023 GEMAC front end (0/6 hunks of 038 apply at 0009) |
| 0020 | 020+048 | 048 needs the post-041/047 PIE state (1/4 hunks) |
| 0021 | 021+031 | 031 needs the post-025 switch state (0/6 hunks at 0021) |
| 0022 | 022+044 | 044 needs the post-043 state (3/19 hunks) |
| 0024 | 024+053 | 053 needs the post-047/052 diagnostic-free state (2/3 hunks) |
| 0027 | 032 | needs the post-031 EPS channel map (which only lands if 0021 applied) plus its L0 context (16/24 hunks at the 0025 state) |
| 0028 | 036+043+046 | needs the post-032/034/035 and post-043 states (0/14, 0/11, 0/16 hunks at any v1 state) |
| 0029 | 059 | needs 046/036 plus the absent DROP-045/054/056 surroundings (4/12 hunks) |
| 0030 | 060 | needs 053 plus the absent DROP-055/057 surroundings (0/3 hunks) |

The 1:1 entries 0023/0025/0026 also fail in the matrix, but only because the
composed predecessors they extend (0009/0022/0024) did not land - cascade
failures, not defects of the 1:1 path (the v1 control passes 26/26).  The
two composed entries that compose cleanly are **0012** (012+066+067) and
**0019** (019+027) - matching the fold-probe's "composes at the target
state" rows.  checkpatch on all 30 v2 patches: **0 errors / 81 warnings**
(default and strict; v1 is 0/73); the +12 are the known binding-split and
MAINTAINERS review items of the folded content, and the four new RFC entries
are 0/0 after re-wrapping.

## 4. The bench gates are still in the composed diffs (finding)

All 11 descriptor `drop` lists are empty, so the fold engine carries the
source hunks verbatim and the composed entries still contain the L0 bench
gates (per-entry added `module_param` census, from the generated patches):

| entry | gates carried (examples) |
| --- | --- |
| 0009 | luofu_gmac.hwinit / macconf / macregs |
| 0012 | luofu_tvsensor enable callback (module_param_cb) |
| 0020 | luofu_pie.arm / rxcfg |
| 0021 | luofu_switch eps |
| 0022 | luofu_switch arm / qidmap (+044's option renames) |
| 0024 | luofu_pie rxdiag (053's diagnostic surroundings) |
| 0027 | luofu_switch.qminit (the whole W7 step is still gated) |
| 0028 | luofu_switch pfe / ifc / ext |
| 0029 | luofu_switch.naptinit |
| 0030 | none added (060 really retires accepterr; rxdiag context remains) |

This contradicts the acceptance rule "no `luofu_*` module parameters / bench
gates in the submission patches".  The previous round's four new messages
claimed the drops were made; they were not (the drop *patterns* live in the
descriptors, outside this lane's write scope).  This lane reworded
`commit-messages/0027..0029` to state the truth (the composition keeps the
gated form; the gate-strip is the recorded remaining fold step) and left
0030 (it really retires accepterr) as it was.

## 5. Other honest gaps

- The 7 folded entries 0009/0012/0019/0020/0021/0022/0024 still carry their
  v1 commit-message bodies: the messages describe only the base patch and do
  not mention the folded content.  The v2 mapping doc says this; a
  per-entry message refresh with the [V]/[U] evidence grades is owed.  (The
  descriptors pin the message path to the shared `commit-messages/<entry>.txt`
  files, so the refresh must either edit those files - which then also
  changes the v1 form - or the descriptor contract needs a v2-message path.)
- `opensource/upstream/compose/README.md` still says "no descriptors exist
  yet" - stale since 4f3a113/45765e7; it is outside this lane's write scope
  and needs a one-line refresh.
- The 19 1:1 v2 entries renumber their subjects to NN/30; nothing else
  changes in them.

## 6. Remaining for the full host acceptance (the precise list)

1. **Re-contextualize the 9 failing folds** to the v2 entry order (the
   `FOLD-EXECUTION.md` blocked list) or re-decide their entry placement, and
   record the new expected_sha256 per descriptor.  This is driver-content
   work in the descriptors (outside this lane's scope).
2. **Fill the descriptor drop lists** with the bench-gate/diagnostic drop
   patterns (the acceptance rule) and re-record the expected_sha256.
3. **Refresh the 7 folded entries' messages** for the folded content +
   evidence grades (decide the shared-message-file question first).
4. Re-run: `compose.py --check`, `gen-series.py --v2 && --check`,
   `run-validation.sh --series series/v2` (expect 30/30), refresh
   `validation/sha256sums.txt` and the v2 mapping doc.
5. The v1-side obligations are unchanged: full kernel compile RC=0 (W=1),
   `dt_binding_check`, the target image chain, the one attended boot of the
   v4 active-DTS change, owner identities (MAINTAINERS/DCO).

## 7. Hard boundaries kept

* Host-only: no device command, no bench link, no UART/TFTP/flash, no
  network.  Every hardware statement quotes the ledger or a committed lane.
* No vendor bytes / no secrets: hashes only.
* Write scope: only `series-6.18/{tools,series,commit-messages,validation}`
  and this lane directory; no commit, no push, no release decision.

## Re-verify (host-only)

```sh
cd opensource
upstream/series-6.18/tools/compose.py --check          # 11/11 MATCH
(cd upstream/series-6.18 && python3 tools/gen-series.py --check)  # v1 + v2
upstream/series-6.18/tools/run-validation.sh --series series/v2 \
    --use-tree <pristine-6.18.60> /tmp/v2-val          # dies at 0009 (recorded)
```
