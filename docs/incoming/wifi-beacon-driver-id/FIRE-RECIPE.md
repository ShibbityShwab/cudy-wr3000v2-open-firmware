# FIRE-RECIPE - the attended read-only beacon-driver pass (the Lead fires)

**Lane:** wifi-beacon-driver-id. **One attended, READ-ONLY bench pass** that
settles the two honest unknowns of the REPORT (§9): (a) the live value of the
firmware-internal beacon gate 0x40101220/0x40101208 per band, and (b) the
firmware cadence loop's live signature (CB9 rate, ring bitmap, state-machine
cycle, wheel head). No write anywhere. Preconditions, probe set (PROBES.md
P1-P5), decision matrix and abort rules below.

## Preconditions

1. Bench link PASS (`tools/bench-link.sh`), recovery door armed
   (`tools/recovery-card.sh`), UART capture running (read-only).
2. The box is on the proven image with the **2.4 GHz AP beaconing** (the
   differential's reference; verify with the external observer first - if
   band0 is not beaconing this pass measures nothing).
3. The host module is the current deployed build; dmesg available for the
   control rung.

## The pass (all reads, no writes)

1. **R0 control:** read band0 obj+0xCC2 (0x4082D8B2) once - nonzero proves the
   delivery channel and the SMAC event processor are live before the ladder
   (same guard as rxdisp2's P0).
2. **R1 gates:** P1 - read 0x404B9220 (0x40101220) and 0x404B9208
   (0x40101208). Record the full words.
3. **R2 liveness A:** P2 band0 row - CB9 0x4082D8A9, ring 0x4040A2B8, status
   0x403FA0E8, ack 0x403FA0E4, event word 0x4040A2C0. Then band1 row
   (0x4082E6D1, 0x4042A2B8, 0x4041A0E8, 0x4041A0E4, 0x4042A2C0).
4. **R3 state:** P3 - band0 state 0x40815ED8 (16 B), band0 node 0x40815EE8
   (u64 deadline + u32 next), wheel head 0x407CFFD8, service 0x407D0AEC;
   band1 state 0x40817A40.
5. **R4 MAC blocks:** P4 - 0x404C8548/4C, 0x404CC548/4C, 0x404C8588,
   0x404CC588.
6. **R5 TBTT/latch window:** P5 - 0x404B9584..0x404B95AC, 0x404B95CC,
   0x403BA4B0.
7. **R6 liveness B:** repeat R2/R3 after ~300 ms and diff (CB9 delta = the
   fire rate; state[1] cycle; wheel head identity).
8. **R7 control close:** dmesg count of the D2H g2/id9 liveness lines (the
   module's H2D log, if the trace is on) over the same window.

## Decision matrix

| observation | verdict | consequence |
| --- | --- | --- |
| R1 0x40101220 bit1=1 bit0=0; R6 band0 CB9 advances ~10 fires/s; band1 CB9 static | **the delta is confirmed at the gate**: the firmware resumed band0 and never resumed band1 | 5G beacon enable is firmware-internal, host-closed (the lane's answer stands; no host fix exists) |
| R1 bit1=0 while band0 beacons | the "running" bit is not required for the hardware TBTT once started - the gate semantics need a re-read | capture + stop; a new lane re-derives 0x40101220 |
| R6 band0 CB9 static | the common timer is NOT the continuous cadence (it fired only 9 times ever) | the cadence is the deadline wheel alone; re-rank §3 |
| R3 wheel head == 0x15DEE0 (band0 state+0x10) and R6 state[1] cycles | the state machine is the firmware scheduler feeding the MAC TBTT (the cadence loop proven live) | answer complete; record as the closing evidence |
| R3 band1 state == 0x01000219-style (state[1]=2) | band1's state machine reached "started" but its resume never ran | matches the R4b fire; the delta is the firmware-internal resume trigger |
| R2 ring u16 nonzero on band0 | the SMAC fires timer slots; capture the bitmap to name the slot ids (u8[slot+5] of obj+0x150..) | optional decode extension |
| R4 band1 0x404CC548 = 0x6101 and R1 bit0 = 0 | band1 hardware initialised but never enabled | 5G fix = firmware-side resume; document, do not poke |

## Abort rules

Stop and capture if: any read faults/returns garbage on a validated width; the
page/state/mask goes non-golden; the H2D lane closes; or band0 stops
beaconing mid-pass. Never write anything. Never write CA 0x400392F0. Never
read 0x10160000..0x1016FFFF. Never write 0x40101220/0x40101208 (the R1 fire
already proved host writes are dropped - a retry is a wasted risk, not a
probe). Power-cycle only with the human attending; the recovery door stays
armed for the whole pass.

## Expected run length

~2 minutes (8 read groups + the 300 ms double sample), fully read-only; the
2.4 GHz AP stays up throughout.
