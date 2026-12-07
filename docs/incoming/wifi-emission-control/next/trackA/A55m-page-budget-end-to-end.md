# A55m - end-to-end h2d_status page-budget fix (guaranteed critical rows)

STATUS: host-only. READ-ONLY instrumentation fix: no lever, no new param (params stay 109), no wire/register/firmware write, no timers; default behavior byte-identical.

## 1. Problem
In A55j/k/l the h2d_status attribute overflowed: the witness block plus the page-filling bandstage pushed the output past PAGE_SIZE, so every row emitted AFTER them - including the A53/H-FMT `tx-witness cells:` row (user+0xF1) - was truncated (D1 missing W3 -> A53 CONTEXT INVALID).

## 2. Fix (exact row order)
h2d_status_show now emits, in order:
  (a) the critical block, FIRST and always inside the page:
      tx-witness w3b: <user_ca/uid/f1/ff/fc/104/103/106/ctx18c> (~200 B)
      tx-witness w3b-ext: <b18/b1a/b1c/b1d/b20/b21/b40/b44/u50/b7c/u90/u94/u328/b32a/b32d/e/f/ctx4> (~240 B)
      tx-witness cfg: user_32A=.. user_328=.. (~90 B)
      tx-witness cells: f1=<8 hex> bandval=<8 hex> rate=[<8 u32>] vap144c=.. d6c=.. d6d=.. (~260 B) - the H-FMT witness the wrapper expects, same derivation/format as before (aligned +0xF1 stride 0x20, bandval from H2D_BS_RATE_CPU, rate row, vap bytes);
  (b) the bounded witness block (H2D_WITNESS_BUDGET=1536 B): class, class2, desc, txq2 (first+last), txq-window, ringctl-state, logstore-window;
  (c) txq-state + bandstage/live rows (the page filler) within the remaining budget.
A hard total budget H2D_STATUS_BUDGET=3800 B is enforced at the end of h2d_status_show: if pos exceeds it, pos is clamped, a deliberate `[a55m h2d tail-drop at 3800 B]` marker is written and the buffer is NUL-terminated. Every scnprintf uses PAGE_SIZE - pos (never negative/overflow).

## 3. Budget math
Critical ~790 B + witness <=1536 B (actual ~1400-1500) = ~2300 B; bandstage/live get the remaining ~1500 B of the 3800 B cap. Output is therefore always <= 3800 B < PAGE_SIZE (4096). The cells row and the whole critical+witness block are emitted before any bandstage row, so no bandstage/live volume can truncate them.

## 4. Wrapper contracts retained
- `tx-witness cells: f1=...` present in every dump (A53 D1/H-FMT).
- `tx-witness w3b:` and `tx-witness w3b-ext:` present (A55 W3B/W3B-EXT values).
- `tx-witness cfg: user_32A=.. user_328=..` present (A55 CFG inputs -> CFG_OK).
- bandstage rows the wrapper greps (bandstage bctx/vap/user aid=1/rows u1/svi + the live rows) are still emitted before the clamp; only the far bandstage tail can be dropped on a very full page, by design.
- The A51 in-run witness/pre snapshot is produced outside this attribute (wrapper/box-out path) and is unaffected.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 9c9ba288b87c63ad2dd336936649c1e60300275f2f54d4c74f56903aff214626 (2,072,120 B); strip-debug deploy bc7ee87d106b42cc194ad717bdcecde534c4dbaee8a6124e7ea1312dccedc2b6 (632,508 B).
- KATs: 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24, A55g 17/17, A55h 15/15, A55i 10/10, A55j 12/12, A55k 18/18 + new A55m 9/9 (cells in critical block, critical membership order, total budget <= PAGE_SIZE, tail-drop clamp, bandstage/witness rows retained, no writes); host harness 55/55; A55c guard PASS.
- Patch 0040: 4,156 B, 112 lines, 4 hunks, 1 file (h2d_send.c); forward/reverse identical; git apply --check OK.

## 6. Fire plan (round320-a55m)
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module. One attended cold boot, no rmmod, recovery armed. Acceptance: raw a28/h2d_status.txt contains `tx-witness cells:` (f1 non-empty) together with w3b/w3b-ext/cfg and the witness rows; total file <= 3800 B; A53 CONTEXT (D1 W3) can be produced; A51/A52 gates unchanged. Deciders unchanged (D1; D-NOCTX/D-CLASS0/D-CLASSN/D-DESC/D-TXQ2/D-AIR).
