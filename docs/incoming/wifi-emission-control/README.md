# wifi-emission-control - the DSH pickup: the real driver tree, the vendor beacon path, and the fire-line confound

**Lane:** `wifi-emission-control`, 2026-11-29 (host clock; the pickup of `HANDOFF-DSH.md`).
**HOST-ONLY**: no fire, no device write, no ssh/scp. The only device-side reads were the resident
status checks (`tools/session-brief.sh`, `tools/bench-link.sh`, `tools/recovery-card.sh`) and the
already-running read-only UART capture log. **The Lead fires.**
No vendor binary or firmware byte is reproduced here: symbol names, addresses, message ids, lengths
and hashes only (the campaign publication rule).

## The answer in one paragraph

Three things the handoff got wrong or left open are settled: **(1)** the campaign driver that is
actually deployed is the `stockparity/tree` lineage (module sha prefix `a47a4745`), which **has** the
AP-start/beacon-template code - the round-185/186 "driver has no beacon code" finding inspected the
obsolete Nov-22 transport-only work tree, not the campaign driver; **(2)** handoff step (b) is
answered - the vendor driver stages the 156-byte AP-config body (0x0127: beacon interval, DTIM,
template) as an H2D config event and then starts the VAP; it has **no host beacon TX path**, so the
firmware-wheel-only model is the right target; **(3)** the current fires are **not** a controlled
reproduction of the boots that actually radiated: the emission-proven line (rounds 63-65) ran
`D2`+`F2c` on `FIRMWARE.PD13R` with no `F2r` and no DP block, while every recent fire adds the DP
block and/or drops `F2c` and/or swaps the firmware. Also `stock_parity=1` must **not** be added to
the two-cycle line: the validator refuses that combination by design, and the two-cycle rung is the
route that produced the on-air beacon.

Full evidence, the exact comparison table and the ranked next steps: [REPORT.md](REPORT.md).
