# FIRE-RECIPE - the MAC-mask closure pass (read-only, one attended boot)

**Owner:** the Lead. **Lane:** wifi-mac-enable-mask. **Prerequisites:**
bench-link PASS, recovery door armed (UDP 69), box UP at 192.168.1.1 with the
same boot the F1 counters were read from (or a fresh boot - all expected
values here are boot-stable), UART capture running, `.omo-secrets` live
values only in the terminal.

**Safety (binding):** READ-ONLY. No write to any address in this recipe; no
retries on a failed width; never read the RC misc window 0x10160000..0x1016
FFFF; never write CA 0x400392F0. Any read that returns a width error is
skipped, not widened.

## Why this fire

The 2026-11-27 21:30 pass read P8 = 0x0F / P9 = 0x1039 and the 22:30 entry
called the 0x1039-vs-0x1029 bit4 delta "the one consistent asymmetry". This
lane's static decode shows 0x1039 IS the expected healthy-boot value (boot
self-test residue 0x1039 OR start mask 0x1029). One attended read-only pass
closes the question: prove the self-test ran (mirrors), read the per-source
routing table, and name bit4 with a stimulus differential.

## Rungs (order matters; every rung is reads only)

### R1 - premise (2 reads)

Read P8 = 0x40108214 (expect 0x0F) and P9 = 0x4010C220 (expect **0x1039**).

Decision: P9 = 0x1039 -> proceed. P9 = 0x1029 -> **the boot self-test did
not run or failed** (firmware log lines 0x2FE/0x305) - that is the real
band1 anomaly; stop and record, do not "fix" by writing.

### R2 - self-test evidence (4 reads)

Read the four mirrors: 0x4010C238 (u16 == 0x1039), 0x4010C23C (u16 == 0x39),
0x40108228 and 0x4010822C (bits[0:12] == 0xF00).

Decision matrix:

| P9 | mirrors | verdict | next |
| --- | --- | --- | --- |
| 0x1039 | match | healthy; self-test ran this boot | R3 |
| 0x1039 | mismatch | the word was overwritten AFTER the self-test (TRX worker band0-enable path writes body[2] to 0x4010C220) | R2b |
| 0x1029 | anything | self-test skipped/failed this boot | stop, record |

R2b: re-read P9 after each host ladder step (band starts, VAP state 0x0073,
mode 0x0069, any TRX message) until the value changes from 0x1039 - the
step that changes it is the clobberer.

### R3 - the per-source IRQ routing table (41 reads, RAM)

Read 41 bytes at 0x16EC48+0xF73..+0xF9B (phys 0x40826D3B..). Record the
values next to TABLES T6 (each byte feeds one MAC-block/glue-INTC field).
Nonzero bytes = the live source->line config; all-zero = the mapping is
pure hardware and the enable-bit -> INTC-id map stays [U].

### R4 - boot-written IRQ state (14 reads)

0x401082A0=0, 0x4010C2AC=0, 0x401082E8.b0=0, 0x4010C2F4.b0=0,
0x40108600=3, 0x4010860C=1, 0x40108610=1, 0x4010C600=3, 0x4010C60C=1,
0x4010C610=1, 0x4011080C/0x4011480C (5, bit0 set after start),
0x40002218=1, 0x40002260 u16 == 0x1F8. Any deviation = a skipped boot-init
step; record, do not write.

### R5 - the stimulus differential that names bit4 (optional, only with a
band1-capable client on the bench)

Pre-read P9a/P9b and the chain-A status words 0x400420E8 (band0) /
0x400620E8 (band1). Have a 5 GHz client attempt auth. Post-read the same.

Decision: if 0x4010C23C moves on band1 RX activity -> bit4 (or one of the
0x39 bits) is band1's RX-class source and the self-test residue is
load-bearing for band1 RX (the "intended" 0x1029 would have disarmed it).
If 0x4010C23C stays 0x39 while the band1 client retransmits -> band1's RX
source is a bit the firmware never enables (bit2 under the positional
reading) and the 5G RX gap is expected by construction.

## Recording

All values go into the fire transcript (build/uart-logs/ convention) and
the ledger entry. The lane tool's `--probes` output is the expected-value
table for the diff; do not paste vendor bytes into tracked text - decoded
register values only.

## The one-line bench probe this lane recommends

`Read P8/P9 + the four mirrors (0x4010C238/0x4010C23C/0x40108228/0x4010822C)
+ the 41-byte RAM table 0x16EC48+0xF73 in one boot: expect
0x0F / 0x1039 / 0x1039 / 0x39 / 0xF00 / 0xF00 - any P9 != 0x1039 means the
boot self-test was skipped and THAT is the band1 anomaly.`
