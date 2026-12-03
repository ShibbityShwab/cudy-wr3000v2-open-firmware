# BOUNDED REPORT TEMPLATE (Phase 7) - fill this in after the Fire A/P2 session

Purpose: end the Mode-B question in ONE short report, either way. Copy to
`next/trackA/A20-bounded-result.md`, fill the fields, and stop. No new phases, no new probes.

## Result (tick one)

- [ ] R1/R2/R3 named (entry-witness boot): the post-append loss is ____________________.
- [ ] W1 (auth never decoded into the builder): the MAC-intake layer is the wall; host cannot fix.
- [ ] W3 (dropped at a pre-SPLIT gate; log id ____): the wall is gate ____________________.
- [ ] W2/route/D2 (routed local): the wall is the MAC stamp; host cannot fix (D2 is MAC-owned).
- [ ] No change + no witness: the packet was inconclusive; the fire ran box-side only.

## Evidence class

- [ ] on-air capture of the client auth (DA=AP, subtype 0x0b) - attach path.
- [ ] box-side only (client supplicant log shows auth attempts) - stated as such; not a "VALID negative".

## What the fire showed (5-10 lines, numbers not prose)

* lastauth pre/post: ____________________
* log-store triage pre/post (head/tail/chunk/seq): ____________________
* filter/gate bytes: ____________________
* admission bitmap/bucket/pool: ____________________
* in-window log ids (if any): ____________________
* poststate/rx_attrib deltas: ____________________

## Decision recorded

- DECISIONS.md D1 updated: ____________________; D5 (continue/pivot): ____________________.
- If W1: bounded-negative report for the firmware line; host cannot fix; D5 pivot.
- If W3: name the gate + the one change to decide on; D2 (firmware authorization) becomes the question.
- If R1/R2/R3: attach the transport/drain analysis; the host-side fix question is on the table.

## Finish criterion (the audit definition)

The drop is named at the deepest layer one experiment can reach; every staged experiment is executed
or refused in writing; the evidence class is stated; the module rebuilds from tracked patches; the
owner makes the continue/pivot call. A working association is a separate project.
