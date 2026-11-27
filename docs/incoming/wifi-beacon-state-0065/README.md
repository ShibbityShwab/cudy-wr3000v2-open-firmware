# wifi-beacon-state-0065 - why the 0x0065 VAP start did NOT create the per-link beacon state (R5 fire post-mortem)

**Lane:** `wifi-beacon-state-0065`, 2026-11-28. **HOST-ONLY** static decode of the
pinned vendor Wi-Fi firmware (`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...311b`, **CA = file offset + 0x40000**). No device
contact, no writes, no vendor bytes tracked. The Lead fires. Tool:
[tools/wifi_beacon_state_0065_re.py](tools/wifi_beacon_state_0065_re.py)
`--selftest` **324/324 PASS** - every CA/field/expected value below is asserted
there against the pinned image in place.

**One-line result.** The R5 fire's 0x0065 did not leave a live per-link beacon
state because of three stacked failures, all now pinned to instructions: (1)
the fire posted **key 0x0065 twice** (`vap_start_g0` before the 0x0242 and the
carrier's `ap_vap_start` after it - `beacon_vap_start=1` in the load line), and
a second 0x0065 whose tail finds `ctx+0x4A0` set **tears the first build's
template down** (CA 0x5E95C clears ctx+0x4A0/0x49C) before rebuilding; (2) the
beacon interval never survived into the VAP the workers read - `VAP+0x10` read
back as `0xFFFFFFFF`, so the 0x0127's conditional store (0x84F4A, the only
VAP+0x10 writer in the chain) was wiped/never landed, and both the template
chain 0x5F450 and the 0x0242 pre-start 0x4C3FC consumed garbage; (3) the P14
probe read the **+0xC00 record** (0x176618) while the 0x0065 writes the
`ctx+0x4B0` per-link (0x175A18) - the record identity is an open discriminator,
not a proven "no build". The fix is **not a reorder**: a fail-closed G15 gate
(poll `u32[VAP+0x10] == beacon_interval` after the ap_cfg, before the 0x0065),
a G16 per-link gate, a G17 template-slot read, and single-posting the 0x0065.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the full decode: the 0x0065 worker, the 0x5F450 chain, the 0x0127 staging, state4, vap+0x10, and the fire re-explanation |
| [TABLES.md](TABLES.md) | instruction/data tables and the field maps (per-link, VAP, band run-state, ctx helper slots) |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only verification pass + the corrected host-message fix + abort rules |
| [tools/](tools/) | `wifi_beacon_state_0065_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-state-0065/tools/wifi_beacon_state_0065_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-state-0065/tools/wifi_beacon_state_0065_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-state-0065/tools/wifi_beacon_state_0065_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-beacon-state-0065/tools/wifi_beacon_state_0065_re.py --probes
```

The tool opens the vendor image in place (never copies it) and emits no firmware bytes.

## Provenance / inputs

* The R5 fire evidence: `build/evidence-bench-gates/2026-11-27-r5-fire/box-state.txt`
  and the mem-entries.md 2026-11-27 23:59 entry [V\*].
* Prior lanes: `../wifi-fw-beacon-tx` (the chain), `../wifi-fw-tbtt-arm` (R0/R3),
  `../wifi-band1-start-send-5` (the R5 order + verdicts), `../wifi-beacon-driver-id`
  (cadence/emission), `../wifi-5g-smac-keys` (the dispatcher), `../wifi-fire-prep`
  (RUNBOOK-R5). The R5-merged driver tree: `/tmp/fireprep-r5merged`.
* New here: the complete 0x46394/0x5F450/0x5E95C/0x84DA4/0xF5A18/0x4C524/0x4C3FC/
  0x4AE7C/0x4AF0C instruction-level decode, the conditional-store discovery
  (0x84F4A), the double-0x0065 teardown path, and the P14 record arithmetic.

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC
misc window `0x10160000..0x1016FFFF`; no retries on a failed width; one coherent
boot per tuple. Host read paths: firmware RAM phys = `0x40000000 + CA + 0x6B8000`;
device IO phys = `CA + 0x3B8000`.
