# upstream-acc - v2 composed form acceptance re-run (host-only, 2026-11-28)

This lane re-ran the acceptance set that the upstream-v4 documents describe
for the 30-patch v2 form, from the tracked inputs, on the host.  It is a
**verification lane**: it reports what passes and fails and wrote nothing
outside this directory and `/home/shibbityshwab/upstreamacc/`.

**Read in this order**

1. [REPORT.md](REPORT.md) - verdict, the step-by-step pass/fail table, the
   checkpatch blocker (49 trailing-whitespace errors in both forms), the
   stale-validation-record finding, and the image-chain build-id forensics.
2. [COMMAND-LOG.md](COMMAND-LOG.md) - the exact commands and exit codes.
3. [results.tsv](results.tsv) - machine-readable results.
4. `evidence/` - the raw logs and derived summaries behind every claim.

**One-line verdict.** Composition/generation, `--check`, sha256sums, the
full `W=1` compile (0 series warnings), `dt_binding_check`, the board DTS
(byte-identical to the recorded DTB) and the full image chain (build +
structural checks) all pass; `run-validation.sh` **fails** at checkpatch with
49 trailing-whitespace errors inherited from 7 L0 binding-example patches, and
the lane documents' "0 errors / 73 warnings / 3 offset hunks" record is stale.
The recorded image hashes are path-dependent (DWARF build-id) and were not
reproduced from a different absolute build path.

Rules honoured: no router/bench contact, no UART/TFTP/flash, no network, no
vendor bytes or secrets in tracked text, no git command on the repository
(the validation harness runs `git init/am` only inside its disposable scratch
trees), and all build scratch lives under `~/upstreamacc/` (not `/tmp`).
