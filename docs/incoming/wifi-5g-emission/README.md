# wifi-5g-emission - the last link: the event-0x1F sub-3 beacon pass

Host-only decode lane (2026-11-28). No device contact by this lane; the Lead
fires. Report: [REPORT.md](REPORT.md). Fire recipe:
[FIRE-RECIPE.md](FIRE-RECIPE.md). Read map:
[PROBE-PACK.json](PROBE-PACK.json). Pinned decode: [TABLES.md](TABLES.md).

**The problem.** The two-cycle fix made the 5 GHz staging deterministic
(`entry1+0x48 = 0x0201D1A8`) and the host set the arm registers to their armed
values (`0x4010C220 = 0x1039`, `0x40114548 = 0x6101`, `0x4010E150 = 0x33`,
`0x4011480C = 0x5`) - yet no 5200 MHz beacon is on air. What remains between
the staged descriptor and the antenna?

**The answer.** One firmware pass is missing: the **event-0x1F sub-3** at
CA `0x4C082 -> 0x4C246` - the per-slot beacon stage/submit. It is the only
code that arms the per-slot TBTT words, builds+submits the beacon, posts the
**SMAC beacon-update command** (CA `0xF5E74` -> mailbox CA `0xBF3BC` ->
doorbell CA `0xBBd54`) and writes the per-entry interval stamp
(CA `0xA3BA8`). The live DTCM word `0x401D66AC = 0x00000100` proves the stamp
is still `0` (`+0x114 = 0x00`, `+0x115 = 0x01`, `+0x116 = 0x00`) - the build
has not run since the staging. It cannot run on the fired firmware: the sub-3
is summoned only by the deadline wheel, and the wheel's shared tail exits
before the insert on the AP-only path (CA `0x4C77E` resolver-0, CA `0x4C784`
`u8[state+0xB] == 1`, the boot value); no H2D key arms it.

**The fix (no new build).** Fire the already-pinned **PD10** firmware
(`b9642722…ee07`; S5a/S5b nop exactly those two exits) **together with** the
already-pinned **two-cycle** module (`320cba6c…10ac`, `vap_two_cycle=1`; the
staging). The two halves are each proven alone and have never been combined;
the combining fire is [FIRE-RECIPE.md](FIRE-RECIPE.md). Fallbacks: an
arm-gated cave at the staging tail (§5 of the fire recipe) or a one-byte
host-write diagnostic (`0x401D66AE`).

| item | value |
| --- | --- |
| firmware blob (pinned) | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…311b` |
| fire firmware | `/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin`, sha256 `b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07` (built and pinned by `../wifi-fw-wheel/`) |
| fire module | `/home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko`, 437,432 B, sha256 `320cba6c7dd556edd198cf9ede88e630c4619993210ee7938c7863180d4110ac`, 84 params, `vap_two_cycle=1` (built and pinned by `../wifi-two-cycle/`) |
| KAT | `tools/fw_5g_emission_re.py --selftest` -> **161/161 PASS** |
| evidence | [evidence/selftest.txt](evidence/selftest.txt), [evidence/decode.txt](evidence/decode.txt), [evidence/probes.txt](evidence/probes.txt) |

Regeneration (host-only, from this directory):

    PY=.provision-venv/bin/python
    $PY tools/fw_5g_emission_re.py --selftest   # = evidence/selftest.txt
    $PY tools/fw_5g_emission_re.py --decode     # = evidence/decode.txt
    $PY tools/fw_5g_emission_re.py --probes     # = evidence/probes.txt

No vendor byte is reproduced in this lane; the tool reads the pinned blob in
place and prints derived addresses, mnemonics and probe values only.
