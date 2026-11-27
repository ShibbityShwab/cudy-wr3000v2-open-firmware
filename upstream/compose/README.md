# Upstream composition descriptors (the Option B fold mechanism)

<!-- SPDX-License-Identifier: GPL-2.0-only -->

**Status:** the 16 folds are executed here (2026-11-29, the upstream-v4 lane).
This directory implements the recommended option from
[FOLD-PIPELINE-DECISION.md](../upstream-v4/FOLD-PIPELINE-DECISION.md): the v2 review
form's folds are review-side compositions over the unchanged L0 bench stack.

## Why descriptors

The generator (`../series-6.18/tools/gen-series.py`) maps one L0 patch to one review
entry with a byte-identical guarantee. A fold merges several L0 patches (and drops bench
gates/diagnostic hunks) into one entry - a many-to-one mapping the 1:1 generator cannot
express. A descriptor states the composition explicitly, and the generator's `--v2` mode
builds the entry from it and verifies the result against the recorded hash.

## The descriptor format

One JSON file per composed review entry, named after the entry stem.  The current
set (10 descriptors) carries all 16 folds: 0012 (066+067), 0019 (027), 0020 (048),
0024 (053), 0025 (031), 0026 (038+041+051), 0027 (032), 0028 (036+043+044+046),
0029 (059), 0030 (060).

```json
{
  "entry": "0027-net-lsw-eqm-qminit",
  "message": "commit-messages/v2/0027-net-lsw-eqm-qminit.txt",
  "status": "RFC",
  "pieces": [
    {"patch": "032-net-lsw-eqm-qminit.patch", "hunks": "all"}
  ],
  "drop": [
    {"pattern": "luofu_switch_qminit_gate", "piece": "032-...", "hunk": 5,
     "reason": "lab gate drop: ..."}
  ],
  "recontext": [],
  "fragments": [],
  "inserts": [],
  "dropped_in_fragments": [],
  "sections": [
    {"file": "0027-net-lsw-eqm-qminit/01.diff"}
  ],
  "expected_sha256": "<the emitted sha256>"
}
```

The fields (all optional beyond the basics):

- `entry` - the review-form stem (must be in the generator's `V2_COMPOSED` set);
- `message` - the commit-message path relative to `../series-6.18/` (the folded
  entries shared with the v1 form use `commit-messages/v2/<entry>.txt` so the v1
  form stays byte-identical);
- `status` - the review status label (`RFC` / `ready-for-review`);
- `pieces` - the ordered L0 sources; `hunks` is `"all"` or a list of 1-based hunk
  indices of that patch's diff (numbered across the patch's files);
- `drop` - the textual drops: a global `pattern`+`reason`, a hunk-scoped
  `{pattern, piece, hunk}`, an `entire` hunk drop, or a contiguous `line_from`/
  `line_to` range inside one hunk.  Every drop must remove at least one line or
  the composition fails closed;
- `recontext` - context-line-only replacements inside one hunk (`find`/`replace`
  with a `reason`; +/- lines can never be rewritten here);
- `fragments` - authored whole-hunk replacements under `fragments/<entry>/`
  (used where the de-gated code itself must differ from the L0 text);
- `inserts` - authored + lines inserted after an anchored line of one hunk;
- `dropped_in_fragments` - the gate drops applied inside fragments, verified
  fail-closed (the pattern must exist in the source pieces and must be gone
  from the emitted body);
- `sections` - the recorded tree-diff sections (`fragments/<entry>/NN.diff`,
  one `--- / +++` section per file) captured host-side from the chain's tree
  states; when present, the entry is emitted as their concatenation (perfect
  line numbers and trailing context), and the pieces/drop/recontext/fragment
  rules remain the audit record;
- `expected_sha256` - the emitted body's hash; the generator fails closed on a
  mismatch.

## The generator contract (`--v2`)

1. For each descriptor whose `entry` is in `V2_COMPOSED`, assemble the diff: the
   recorded `sections` when present, otherwise the pieces with the fragments,
   drops, recontexts, inserts and the creation reduction applied.
2. Verify `expected_sha256`; on a mismatch the generation fails closed.
3. Prepend the message's mail header exactly as the 1:1 path does.
4. `--check` covers both paths: the 1:1 entries keep the byte-identical
   verification, the composed entries verify against their recorded hashes;
   the pieces-assembled entries also re-run the line-level carry check.

## Current state

The 10 descriptors are complete and their hashes recorded (`compose.py --check`
reports 10/10 MATCH).  The 30-patch v2 form applies 30/30 to pristine
linux-6.18.60 with patch(1) and git am (identical trees; checkpatch 0 errors /
73 warnings), and the v1 form stays byte-identical.  The remaining host
acceptance items (full compile, dt_binding_check, image chain) are recorded in
`../docs/incoming/upstream-v4/V2-COMPOSED-GENERATION.md`.
