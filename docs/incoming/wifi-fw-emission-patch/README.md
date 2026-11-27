# wifi-fw-emission-patch - PD6: the 5 GHz band1 beacon-emission firmware patch

**Lane:** `wifi-fw-emission-patch`, 2026-11-28. **HOST-ONLY**: static decode of the
pinned local firmware, a local patched-image build, and device-free KATs. No
device was contacted; no vendor binary is tracked; no fire was run. **The Lead
fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md).

**Patch:** **PD6_5G** - a two-segment, 4-byte firmware patch on the PD4 base that
closes the two residual gates decoded after the 2026-11-28 beacon fire 3:

1. **S1 - the interval garbage.** The 5 GHz `ap_cfg -> 0x0006 -> 0x0065 -> 0x0242`
   ladder feeds the firmware's own beacon-interval writer `0xF5A18` from
   `u16(VAP+0x10)` twice and from the message body once; on the live band1 VAP
   record `VAP+0x10` reads `0xFFFFFFFF` (the fire-3 artifact), so the **last**
   write (the 0x0065 template-publish chain, CA `0x5F55C`) programs the per-band
   SMAC interval word with `0xFFFF` instead of `100`. S1 keys that last write to
   `100` TU.
2. **S2 - the never-bootstrapped band drive.** The per-band common-timer callback
   CA `0x4C6DC` gates its band-drive block (`0x4C388` timer-node cancel +
   `0x4ADF8` event-0x1F publish) on `state[1] == 3`. The live band1 state after
   the ladder is `state[1] = 2`; the only writer of `3` is the firmware's internal
   event-0x1F sub-3 handler (CA `0x4C24A` inside CA `0x4C082`), and the event-0x1F
   producer (`0x4ADF8`) is only reached from that same drive block or from the
   deadline-wheel action `0x4B148`, whose insert/re-arm path is gated by
   `state[0xb]` (boot value 1, never cleared on the 5 GHz AP path). The cadence
   therefore cannot bootstrap: S2 neutralises the `state[1] != 3` branch so the
   drive block also runs in the live state `2`. The change is additive - state 3
   still behaves exactly as before.

**Artifacts** (local; never committed - see the repo's publication policy):

| item | value |
| --- | --- |
| base image | `/home/shibbityshwab/fwpatch5g/FIRMWARE.PD4.bin`, 928,920 B, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (PD4) |
| built image | `/home/shibbityshwab/fwpatch5g/FIRMWARE.PD6_5G.bin`, 928,920 B, sha256 `6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1` |
| deploy alias | `/home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin` (byte-identical; sha256 above) - the bench `fw_path` name |
| builder manifest | `/home/shibbityshwab/fwpatch5g/manifest.json` (`PD6_5G`, `verified: true`) |
| recipe | [PD6-5G.recipe.json](PD6-5G.recipe.json) (`hi5622-fw-patch-recipe/1`, source pin = the PD4 image) |
| KAT | **116/116 PASS** ([evidence/kat.txt](evidence/kat.txt)) |

**Deliverables**

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the full decode: the fire-3 residual, the interval data path and the three `0xF5A18` callers, the band state machine and the event-0x1F bootstrap, the state[1] writer census, the chosen patch sites with exact instructions/branch offsets, the risk assessment and the rejected alternatives |
| [TABLES.md](TABLES.md) | every pinned address/instruction table (T1-T9) + the patch-byte table |
| [PD6-5G.recipe.json](PD6-5G.recipe.json) | the machine-readable recipe (offsets/window sha16/OUR patch bytes only) |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the box procedure: hand-push the image, the accepted R5 5G load line with `fw_path=hi_wifi/FIRMWARE.PD6-5G.bin`, the ladder, interface-before-C2, C2 TYPE 1, ch40 hostapd, expected dmesg, probes P14b/P15/P16/P1/P9/P12, P13 = the 5200 MHz observer scan, PASS/abort/rollback |
| [tools/fw_emission_patch_re.py](tools/fw_emission_patch_re.py) | the verifier/KAT: `--selftest` (116 checks, device-free), `--decode`, `--tables`, `--verify-artifact`; rebuilds the PD4 base from the pinned vendor blob + the committed PD4 recipe, applies PD6_5G in memory, and asserts every decode site |
| [evidence/](evidence/) | `kat.txt`, `decode.txt`, `tables.txt`, `build.txt` (build + verify + manifest transcript), `verify-artifact.txt` |

**Reproduce** (host-only; the pinned vendor blob is local and uncommitted):

    PY=.provision-venv/bin/python
    T=opensource/docs/incoming/wifi-fw-emission-patch/tools/fw_emission_patch_re.py
    $PY $T --selftest        # 116/116 PASS, exit 0
    $PY $T --decode          # = evidence/decode.txt
    $PY $T --tables          # = evidence/tables.txt
    $PY $T --verify-artifact /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin

    # rebuild the image (the PD4 base is the pinned PD4 image; --allow-other-source
    # is the builder's explicit documented override for a non-vendor base)
    B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
    $PY $B --fw /home/shibbityshwab/fwpatch5g/FIRMWARE.PD4.bin --allow-other-source \
        --out /home/shibbityshwab/fwpatch5g --recipe-file \
        opensource/docs/incoming/wifi-fw-emission-patch/PD6-5G.recipe.json \
        --deploy-name FIRMWARE.PD6_5G.bin --build PD6_5G

**Integration note:** this recipe pins the **PD4 base only** and does not compose
any other lane's patch. The sibling `../wifi-fw-class-patch/PD5-CLASS.recipe.json`
(same PD4 base) is a separate recipe/chain - if the Lead wants both on one image,
a combining recipe (PD4 + PD5_CLASS segments + the two PD6_5G segments) has to be
built explicitly; the builder refuses two recipes that touch the same window, so
the combined form must be a single recipe file.

**One-line state:** PD6_5G is built, pinned, and KAT-clean; the next step is one
attended 5 GHz fire with the fire-3 module and `fw_path=hi_wifi/FIRMWARE.PD6-5G.bin`
(PASS = the 5200 MHz observer scan sees `cudy-ap-test-5g40`).

**Safety:** the box rules are inherited unchanged from
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md` and `../wifi-beacon-state-0065/FIRE-RECIPE.md`:
recovery armed first, UART read-only (never write to the tty), never write CA
`0x400392F0`, never read the RC misc window `0x10161000..0x1016ffff`, never touch
endpoint `0001:00:00.0`, page/state/mask anomaly -> power-cycle, no blind flash,
no `rmmod` after the CPU release, one coherent boot per tuple.
