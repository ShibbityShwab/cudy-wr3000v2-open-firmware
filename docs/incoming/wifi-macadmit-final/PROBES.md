# PROBES - the read-only pack that names the last admission state (one coherent AP boot)

**Purpose.** Everything the mission lists as host-reachable is set (pairs, record, class
stamp, enable masks) and the client's unicast auth still shows zero arrival. The decode
(`REPORT.md` section 2) leaves exactly two possibilities: (i) the band-block mode/status
pair `+0x50/+0x54` is not at the vendor value, or (ii) the admission is the SMAC's own
comparator. No lane has ever read the 15 words below on the AP boot; this pack does, and the
decision rules turn one boot into the answer.

**Rules:** read-only loads only; **one** coherent AP boot; never write before the read; keep
the read values in the session record. Forbidden: RC misc window `0x10161000`, CA
`0x400392f0`. Band1 is optional (the 2.4 question is band0) - it is listed for symmetry.

**Round-87 correction (2026-11-30):** P14's address was wrong - the 0x0065 worker's MAC copy
is at `mctx+0x494` (`0x407D1BEC`), not the VAP object's `+0x494`; see the P14 row. (The P13
staged flag and the rest of the pack are unchanged and were confirmed live.)

Every address is the host physical view:
`firmware RAM phys = 0x40000000 + CA + 0x6B8000`; `device IO phys = CA + 0x3B8000`.
Derivations (KAT-asserted, [../tools/macadmit_final_re.py](tools/macadmit_final_re.py)
`--selftest`): per-link band0 `CA 0x174BF0` = phys `0x4082CBF0`; band block base
`u32[perlink+0x2A0]` = `0x40042000` band0 (`+0x3B8000` -> `0x403FA000`) / `0x40062000`
band1 (`0x4041A000`); VAP object `CA 0x01010F18` = phys `0x401E8F18`.

## The pack

| id | phys | width | expected (vendor/decoded) | meaning |
| :-- | --: | --: | --- | --- |
| P1 | `0x403FA0EC` | 4 | `0x00000200` | band0 chain slot pair A word0 (AP MAC head; PD18) |
| P2 | `0x403FA0F0` | 4 | `0x68693501` | pair A word1 |
| P3 | `0x403FA0F4` | 4 | `0x00000200` | pair B word0 (the PD18 target) |
| P4 | `0x403FA0F8` | 4 | `0x68693501` | pair B word1 |
| **P5** | **`0x403FA050`** | 4 | **`0xFFFFFFFF`** | band-block mode/status word0 - band start writes `-1` (`0x4DEA0`); **never read** |
| **P6** | **`0x403FA054`** | 4 | **`0xFFFFFFFF`** | band-block mode/status word1 - band start writes `-1` (`0x4DEA6`); **never read** |
| **P7** | **`0x403FA0E4`** | 4 | **`0xFFFFFFFF`** | band start snapshot word (`0x4DF0E` writes `-1`); **never read** |
| **P8** | **`0x403FA0E8`** | 4 | **`0x0000003B`** | band start timer word (`0x4DF1E/0x4DF20` saves then writes `0x3B`); **never read** |
| **P9** | **`0x4082D2A0`** | 64 | 16 u32, non-zero at the VAP slot | per-user device-pointer table, `[perlink+0x6B0+4*slot]` (writer `0xB524C`); **never read** |
| **P10** | **`0x4082D2A8`** | 4 | non-zero host ptr | `[perlink+0x6B8]` = the 0x118-byte per-VAP record; **never read** |
| **P11** | **`0x4082D2AC`** | 4 | a device addr | `[perlink+0x6BC]` = the register that receives `translate(record+0x20)` (`0x46708-0x46714`); **never read** |
| P12 | `0x4082D2B0` | 4 | non-zero host ptr | `[perlink+0x6C0]` = the 0x5C descriptor |
| **P13** | **`0x4082D2B6`** | 1 | `0x01` | `[perlink+0x6C6]` = the VAP-record-staged flag (`0x4659A`) |
| **P14** | **`0x407D1BEC`** | 4+2 | `02 00 68 69 35 01` | **CORRECTED (round 87): the 0x0065 worker's MAC copy lives at `mctx+0x494` (mctx CA `0x00119758` -> phys `0x407D1BEC`; live read `0x69680002` / `0x00000135`). The old address `0x401E93AC` (the PKTRAM VAP object's `+0x494`) is a DIFFERENT object and reads 0 - that is not a gap.** |
| P15 | `0x4082CE90` | 4 | `0x40042000` | `[perlink+0x2A0]`: the band block base the encoders use |

Then, if P11 is a plausible device address `D`, one follow-up read: `0x403B8000 + (D - 0x40000000)`
width 4 - the published per-VAP record pointer. Non-zero = the record is published; 0 = the
publication never happened.

Band1 equivalents (optional): `0x4041A050`, `0x4041A054`, `0x4041A0E4`, `0x4041A0E8`,
`0x4082E0C8` (band1 per-user table), `0x4082DA18+0x2A0` = `0x4082DCB8` (band1 block base).

## Decision rules (one boot each)

| # | condition | reading | action |
| --: | --- | --- | --- |
| D1 | P1-P4 != `0x200`/`0x68693501` | the pair write did not persist on this boot | re-run the PD18 pair write, re-read; do not read further |
| **D2** | **P5 or P6 != `0xFFFFFFFF`** | **the band-block mode/status words are not the vendor's - the MAC's receive mode is the remaining host-writable admission state** | **host write `0x403FA050 = 0x403FA054 = 0xFFFFFFFF` after the AP is up, then fire the auth** |
| D3 | P13 != 1 or P10/P11 == 0 | the per-VAP record was never staged/published | record the values; the `0x0065` staging is the missing step (same defect class as the 5G `entry+0x48 == 0`) |
| D4 | P9 all zero | the per-user table is empty (the VAP-start `0x5F450 -> 0xB524C` registration did not run/land) | record; the per-user registration is the missing firmware step |
| D5 | P1-P4 nominal, P5/P6 = `0xFFFFFFFF`, P13 = 1, P9/P10/P11 non-zero, auth still silent | every writable state is vendor-nominal | **the MAC's RX admission is hardware-internal**; stop host-write attempts on this axis and record the boundary |

## The computed host-write fix (only under D2)

```
# save first:  prev50 = read u32 0x403FA050 ; prev54 = read u32 0x403FA054
u32 0x403FA050 = 0xFFFFFFFF     # band block +0x50 (0x40042000 + 0x3B8000 + 0x50)
u32 0x403FA054 = 0xFFFFFFFF     # band block +0x54
# band1: 0x4041A050 / 0x4041A054 (same values)
```

Timing: **after** the AP start (the start saves and restores the pair at
`0x4DE88-0x4DEA6` / `0x4DF68/0x4DF72`), **before** the auth stimulus. Same block and same
safety class as the proven `0x403FA0EC/F0` write. Restore the saved values if the beacon or
the AP drops. Do not write `+0xE4/+0xE8` (start/stop snapshot words) and do not write the
identity pairs (already vendor-correct).

## Overlap with the earlier probe packs (what is actually new)

* `../wifi-macrx-admit` P4 reads the 16 slots' `+0xEC/F0/F4/F8` only - the mode/status pair
  `+0x50/+0x54` and the start/stop words `+0xE4/+0xE8` are **not** in that loop, and no lane's
  probe pack contains those addresses (grep of `opensource/docs/incoming/**/*.md`).
* `../wifi-macrx-admit` P7 reads `0x4082D2A0` (the per-user table base - our P9) and the SMAC
  block's `+0x114/+0x115`; P10-P13 (`perlink+0x6B8/0x6BC/0x6C0/0x6C6`, the 0x118-record
  staging pointers and the staged flag) and P1-P8 are new.

## What this pack deliberately does not do

* No writes before the read: the boot's own band-start values are the datum.
* No retries on a failed width; no per-band mixing in one tuple.
* It does not try the user-family keys `0x0F/0x10` (they are station paths and cannot
  precede the first auth; see `REPORT.md` section 3).
