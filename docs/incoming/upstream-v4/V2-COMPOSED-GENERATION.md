# v2 composed generation - the 16 folds executed in the composition layer (2026-11-29)

<!-- SPDX-License-Identifier: GPL-2.0-only -->

**Lane:** `upstream-v4` (extended; this page replaces the 2026-11-27 page of
the same name where it concerns the *content* state; the *generator pipeline*
facts are unchanged).  **Host-only** (no device, no bench link, no
UART/TFTP/flash, no network downloads; no vendor bytes or secrets touched).
Session date 2026-11-29 (the repo clock).

## Verdict in one paragraph

The 16 folds are now **executed in the composition layer**: the 10 composed
entries (0012, 0019, 0020, 0024, 0025, 0026, 0027, 0028, 0029, 0030) carry
all 16 folded L0 source patches, every descriptor's drop list records the
lab-gate drops, and the composed diffs are emitted as recorded tree-diff
sections with true line numbers.  The full chain is green on the host:
`compose.py --check` **10/10 MATCH**, `gen-series.py --check` **v1 26/26
byte-identical + v2 30/30**, and `run-validation.sh --series series/v2`
**30/30 patch(1) + 30/30 git am, identical trees, checkpatch 0 errors /
73 warnings** (the same 73 as the v1 form).  What remains is the compile /
dt_binding_check / image-chain acceptance and the one attended boot.

## 1. What this lane changed (write scope kept)

Only `opensource/upstream/series-6.18/{tools,series,commit-messages,
validation}` (plus the composition inputs under `opensource/upstream/compose/`
and this lane directory) were touched.  The L0 bench stack, the release line
and every other lane were left alone.  No commit was made; the Lead reviews
and commits.

| area | change |
| --- | --- |
| `tools/compose.py` | the fold engine grew: hunk-scoped / entire / range drops, context-only recontext rules, authored hunk fragments, authored inserts, a creation reduction (a created-then-modified file is one `--- /dev/null` section with the complete final content), the `sections` emission (recorded tree-diff sections), overlap-safe trailing context, hunk re-sorting by file position and `@@` count regeneration |
| `tools/gen-series.py` | `V2_COMPOSED` re-placed (the GEMAC folds moved from 0009 to 0026, the EPS fold from 0021 to 0025, the token rename into 0028); the carry check understands drops/recontexts/fragments/ranges; section-based entries skip the line-level check (their sha pins them) |
| `compose/*.json` | the 10 descriptors with the executed rules, the recorded drop lists, the recorded tree-diff `sections` and the recorded `expected_sha256` |
| `compose/fragments/` | the authored fragments and the per-entry tree-diff sections |
| `commit-messages/v2/` | the refreshed folded-entry messages (the v1 form keeps the originals and stays byte-identical); 0027-0029 reworded to state the de-gated truth |
| `series/v2/` | regenerated 30-patch form + the v2 mapping doc + `source/` provenance diffs |
| `validation/series-v2/` + `validation/sha256sums.txt` | the 30/30 records |

## 2. The re-placement (why the entry set changed)

The 2026-11-27 descriptor wiring placed the GEMAC folds at 0009, the EPS fold
at 0021 and the token rename at 0022 - the fold-probe had already shown those
positions do not provide the folded content's context.  The re-placement:

- **0009** is 1:1 again (the GEMAC folds need the post-020/024/026 front end);
- **0021** and **0022** are 1:1 again;
- **0023** stays 1:1; the GEMAC folds 038/041/051 fold into **0026** (after
  the nvmem MAC source, where the ops table, the struct and the probe hook
  they extend exist);
- the EPS fold 031 folds into **0025** (its context is the post-025 state);
- the token rename 044 folds into **0028** (it renames the post-032/036/043
  texts; its hunks against dropped gate lines are recorded as drops).

The composed set is therefore 10 entries, not 11 - the same 16 folds, all
landing where their context exists.

## 3. The gate drops (the acceptance rule, now true)

Every descriptor's `drop` list records the bench-gate drops; the de-gated
hunks are recorded as authored fragments/inserts with reasons.  The final
form's only remaining module parameters are the v1 baseline gates of the 1:1
entries (luofu_pie.arm, luofu_switch.arm/egress/qidmap - the frozen v1
content) and the accepterr experiment in 0024, which 0030 retires (its fold
content *is* the retirement).  The folded stages (EPS/EQM/PFE/IFC/ext/NAPT,
the GEMAC W9/W16 init, the RXCFG replay, the thermal enable/trim) now run
unconditionally in the composed form - the honest caveat the commit messages
state: those stages were validated behind their bench gates and have never
run on hardware in the gate-free form.

## 4. The emitted form

The composed diffs are emitted as recorded tree-diff sections
(`compose/fragments/<entry>/NN.diff`), captured from the chain's tree states.
That is why every hunk carries its true line numbers and trailing context,
why patch(1) applies 30/30 with **0 fuzz**, and why the checkpatch warnings
dropped from 81 to the v1's 73 (the composed entries no longer carry the
gated L0 text).  The descriptors' pieces/drop/recontext/fragment/insert rules
remain the audit record of every transformation, and each emission is pinned
by its `expected_sha256` (fail-closed).

## 5. The verification contracts (all hold)

```
tools/compose.py --check        -> 10/10 MATCH            (rc 0)
tools/compose.py --selftest     -> PASS
tools/gen-series.py --check     -> v1 series up to date (26 patches, byte-identical)
                                   v2 composed series up to date (30 patches)
tools/run-validation.sh --series series/v2 --use-tree <pristine> <workdir>
                                -> patch(1) 30/30 RC=0, 0 fuzz, 3 offset hunks
                                   (the same three the v1 control carries),
                                   git am 30/30, identical trees,
                                   checkpatch 0 errors / 73 warnings
                                   (default and strict)
sha256sum -c validation/sha256sums.txt  -> 133/133 OK
```

## 6. Remaining for the full host acceptance (the precise list)

1. **Full kernel compile RC=0 (W=1)** of this series with the OpenWrt GCC
   14.4.0 toolchain (the folded driver objects have not been compiled in this
   lane; the de-gated probe chains are the main compile risk to check).
2. **dt_binding_check** RC=0 for every binding (dtschema was not installed in
   this lane) and **dtc W=1** for the board DTS.
3. The **target image chain** from exactly this series.
4. The **one attended boot** of the v4 active-DTS change (recovery armed) -
   see V2-REVIEW-FORM-STATUS.md section 3.
5. The v1-side obligations are unchanged: owner identities (MAINTAINERS/DCO).

## 7. Hard boundaries kept

* Host-only: no device command, no bench link, no UART/TFTP/flash, no
  network.  Every hardware statement quotes the ledger or a committed lane.
* No vendor bytes / no secrets: hashes and diff text only.
* Write scope: only `series-6.18/{tools,series,commit-messages,validation}`,
  the composition inputs under `opensource/upstream/compose/` and this lane
  directory; no commit, no push, no release decision.

## Re-verify (host-only)

```sh
cd opensource
upstream/series-6.18/tools/compose.py --check          # 10/10 MATCH
(cd upstream/series-6.18 && python3 tools/gen-series.py --check)  # v1 + v2
upstream/series-6.18/tools/run-validation.sh --series series/v2 \
    --use-tree <pristine-6.18.60> /tmp/v2-val           # 30/30 PASS
```
