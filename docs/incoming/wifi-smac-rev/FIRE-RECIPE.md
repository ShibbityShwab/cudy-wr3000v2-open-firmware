# FIRE-RECIPE — two SMAC-only fires (one at a time)

**These fires were designed by a host-only lane and were NOT run here.** They write SMAC
DTCM through the BAR0 viewport. Preconditions for every fire: bench link PASS
(`tools/bench-link.sh`), recovery card READY (`tools/recovery-card.sh`), a human at the
bench, `STATUS.md` names the delivery plan, and the read-only probe pack
([PROBE-PACK.json](PROBE-PACK.json)) sampled first.

Address rule: SMAC DTCM local `L` is host phys `0x401C0000 + L`; device register `D` is host
phys `D + 0x3B8000`. Restore each byte/word to its stock value in the same boot.

## FIRE-F2 — 5 GHz beacon state (do this one first: it touches only SMAC-private DTCM)

**Preconditions**
* the CPU0 two-cycle staging fix has run: T1 (`0x401D65E0`) != 0, T2 (`0x401D66AC`) reads
  `0x00000100`;
* T3 (`0x401D66AE`) reads `0`; P7b (`0x401D1CFA`) reads `0`; P9 (`0x404248C4`) reads `0`.

**Steps**
1. write `u8 0x401D66AE = 0x64`   (band1 entry `+0x116` = 100 TU);
2. write `u8 0x401D1CFA = 1`      (band1 ctx `+0xEE` = 1, opens the pre-TX beacon branch);
3. wait two beacon intervals; re-read P9 and the `0x4006C8C4`/`0x404248C4` word, T3, T1.

**Expected evidence (mechanism proof, not a full AP)**
* P9 becomes `0x????9000` (low16 `0x9000` = `0x64 << 10` truncated): the SMAC consumed the
  interval and armed the per-band MAC timing word;
* the SMAC's pre-TX event now executes `ITCM+0x5346`: it reads `entry+0x48`, converts it
  with `FUN_000043EC`, writes `MAC+0x8B0`/`+0`/`+4`/`+8` and submits class 4;
* if the air capture still shows nothing with P9/P3/T1 healthy, the emission ceiling is
  downstream of both firmware gates (MAC/TBTT hardware) — record the double-sample.

**Abort/restore:** `u8 0x401D66AE = 0`, `u8 0x401D1CFA = 0`.

## FIRE-F1 — 2.4 GHz ACK handshake (second; it touches a CPU0-owned byte)

**Preconditions**
* P4b (`0x401D6595`) reads `1` and P4a (`0x401D6594`) reads `0` (the stock boot pair);
* P1 (`0x401D64C0`) sampled; if 0, stage a 92-byte zeroed TX descriptor buffer in PKTRAM and
  compute its device address (PKTRAM CPU address + `0x1000000`).

**Steps**
1. if P1 == 0: write the descriptor's *device address* to `u32 0x401D64C0`;
2. write `u8 0x401D6595 = 0`   (clear the gate the SMAC's ACK builder waits on);
3. client AUTH; sample P1/P4a/P4b, the CPU0 band0 RX counters, and the SMAC MAC block
   `0x4004C020`/`0x40404820`.

**Expected evidence**
* if the hardware filter already admits the auth: the SMAC's `FUN_00004DA0` takes the
  frame-type-8 branch, sets `entry+0x114 = 1`, and submits a class-4 response from
  `entry+0x40`; the client sees an ACK and the CPU0 RX counters move;
* if it does not: the frame still never reaches the SMAC — the hardware filter is confirmed
  as gate 1 and the `+0x50/+0x54` mode-word probe is the next read.

**Abort/restore:** `u8 0x401D6595 = 1`, `u32 0x401D64C0 = 0` (stock values). Never leave a
host-written descriptor address live across an unrelated boot.

## Ordering rule

F2 first (self-contained SMAC state), F1 second (CPU0-owned handshake). Do not combine both
in one boot before each is proven alone; a change that fixes one question can suppress the
other via the shared per-link entry.
