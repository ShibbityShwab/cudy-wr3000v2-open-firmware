# wifi-beacon-fix-0065 - the beacon-state fix implemented on the R5-merged lineage (G15/G16/G17 + the single 0x0065) + the next-fire runbook

**Lane:** `wifi-beacon-fix-0065`, 2026-11-28. **HOST-ONLY fire-preparation**:
control build + patched build + host tests only; no device contact, no
firmware write, no commit. The Lead reviews and commits; the Lead fires with
[RUNBOOK-0065FIX.md](RUNBOOK-0065FIX.md). The `.ko` artifacts are local
evidence only (`/tmp/beaconfix-*`) and are never committed.

**Base:** the R5-merged tree `/tmp/fireprep-r5merged` (the
`wifi-fire-prep` port; its files are sha-identical to the R5 lineage pins).
The control build re-ran the fireprep `build-r5merged.sh` and reproduced the
pinned R5-merged artifact **e0f3a2df** (376,556 B, 68 params, 0 warnings) -
the starting gate is proven before any change.

**The fix** (one committed patch, [patches/0001-beaconfix-0065-gates.patch](patches/0001-beaconfix-0065-gates.patch),
three files, no new module parameter, no frame byte change):

| change | where | behavior |
| --- | --- | --- |
| G15 interval-survival gate | hi5622_scan.c (poll) + hi5622_vap_start_g0.c (decision) | after the ap_cfg, poll `u32[VAP+0x10] == beacon_interval` (bounded 300 ms) before the 0x0065; refuse `-EIO`, no frame |
| G16 per-link verify | probe extension + pre/post checks | pre: `u32(mctx+0x4B0)` nonzero == `u32(0x15FF70)`, `u8(perlink+0x6C6) == 0`; post: P14b (`+0x6C4 == 16`, `+0x6C6 == 1`) at the ctx+0x4B0 record + the +0xC00 record compare; refuse `-EIO` |
| G17 template-slot evidence | post probe | `ctx+0x4A0/0x49C/0x4A6/0x4F7` after EACH 0x0065 - which 0x5F450/0x5E95C outcome ran |
| single-post rule | trailing `ap_vap_start` site | with `vap_start_g0=1` the second 0x0065 is SKIPPED in-driver (`beacon_vap_start=0` is the equivalent load-line knob) |

Every new gate prints its gate name AND the read values in dmesg for the
bench capture.

**Artifact pins:**

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **381,972 B** sha256 **`e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47`** |
| `.text` | 167,604 B sha256 **`9c1498232b7e899267fcaa8e2287a14793a4e14f00455d7d7b2a7ecbd22883bf`** |
| params | **68** - the parameter set is byte-identical to the R5-merged control (no new parameter) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| warnings | **0** warnings, 0 errors |

**Host tests** (all device-free; [tools/run-beaconfix-host-tests.sh](tools/run-beaconfix-host-tests.sh)):

* L1 the R5 C selftest on the patched tree: **295/295**;
* L2 the R5 Python order test: **110/110**;
* L3 the merged-extras test adapted: **37/37**;
* L4 NEW [tools/beaconfix_gates_selftest.c](tools/beaconfix_gates_selftest.c)
  - the device-free gate model, every G15/G16/G17 refuse/pass outcome +
  the single-post rule: **43/43**;
* L5 NEW [tools/beaconfix_source_test.py](tools/beaconfix_source_test.py)
  - the source contract (gate placement, dmesg value lines, TABLES T9
  offsets, no new param): **75/75**.

Module KAT: [tools/kat-beaconfix.sh](tools/kat-beaconfix.sh) - **41/41 PASS**
(artifact pins, param-set equality vs the control, vermagic, 0-warning log,
the G15/G16/G17/single-post witness strings inside the module, the base
control e0f3a2df, the source pins, the host suite).

## Files

| file | content |
| --- | --- |
| [RUNBOOK-0065FIX.md](RUNBOOK-0065FIX.md) | the box procedure (deploy, load line, ladder, C2 TYPE 1, ch40 hostapd, expected dmesg, probes, verdicts) |
| [patches/0001-beaconfix-0065-gates.patch](patches/0001-beaconfix-0065-gates.patch) | the G15/G16/G17 + single-post delta (round-trip proven) |
| [tools/build-beaconfix.sh](tools/build-beaconfix.sh) | control (e0f3a2df) + patched build, pins, 0-warning gate |
| [tools/kat-beaconfix.sh](tools/kat-beaconfix.sh) | the artifact KAT |
| [tools/run-beaconfix-host-tests.sh](tools/run-beaconfix-host-tests.sh) | the 560-check host suite (442 adapted + 118 new) |
| [tools/beaconfix_gates_selftest.c](tools/beaconfix_gates_selftest.c), [tools/beaconfix_source_test.py](tools/beaconfix_source_test.py), [tools/beaconfix_merged_extra_test.py](tools/beaconfix_merged_extra_test.py) | the host tests |
| [evidence/](evidence/) | BUILD / HOST-TESTS / KAT / source pins (all reproducible) |

## Reproduce

    tools/build-beaconfix.sh && tools/kat-beaconfix.sh

## Inputs

* `../wifi-beacon-state-0065/` REPORT/TABLES/FIRE-RECIPE (the decode and the
  prescribed fix; 324/324 selftest tool);
* `../wifi-fire-prep/` patches/tools (the R5-merged port, its build env and
  host suite).

**Safety:** host-only; never write CA `0x400392F0`; never read the RC misc
window; no retries on a failed width; one coherent boot per tuple; the
firmware reads are read-only probes through the existing readback chain.
