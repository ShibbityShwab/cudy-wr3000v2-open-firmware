# wifi-fw-wheel - PD10: the 5 GHz band1 beacon-cadence bootstrap (the wheel re-arm / state[0xb] / event-0x1F producer decode)

**Lane:** `wifi-fw-wheel`, 2026-11-28. **HOST-ONLY**: static decode of the
pinned local firmware, a local patched-image build, and device-free KATs. No
device was contacted; no vendor binary is tracked; no fire was run. **The Lead
fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md).

**Mission.** After 5G Fire A (2026-11-28 17:00, PD6_5G image) the emission chain
is host-complete and interval-correct (bank1 slot0 low16 = `0x64`), the drive
branch is patched (S2) - and **P13 still shows no 5200 MHz beacon**. The
fivererank named three remainders: the deadline-wheel re-arm (the node insert
gated on `state[0xb] != 1`), the event-0x1F producer path, the MAC hardware
TBTT. This lane decodes the wheel re-arm end-to-end, settles what `state[0xb]`
is, explains exactly why S2 does not re-arm the wheel, and ships **PD10**:
two 2-byte nops on top of PD6_5G that remove the callback tail's two exits, so
the band-drive block's fall-through reaches CA `0x4B120` and re-arms the
deadline wheel on every common-timer callback.

**The answer in one paragraph.** The common-timer callback CA `0x4C6DC` has
three parts: the pre-gates, the `state[1]==3` **drive block** CA
`0x4C752..0x4C774` (cancel the timer node, `state[8]=0`, publish event 0x1F
sub-type 2), and the **shared tail** CA `0x4C778..0x4C79C`. The tail calls the
VAP resolver CA `0x4AE7C` and **exits at CA `0x4C77E` when it returns 0**; it
then tests `state[0xb]` and **exits at CA `0x4C784` when the flag is 1**; only
after both exisits does it bump `state[0xd]` and call CA `0x4B120` -> CA
`0x41594` (insert the state node at `state+0x10` into the deadline wheel, head
`CA 0x117FD8` in wheel `CA 0x117C00`) -> CA `0x405C8` (arm the hardware
channel). **S2 only opens the drive block; the re-arm is this tail and S2 does
not touch either exit, and the drive block's own event is sub-type 2, which
never starts the drive state.** `state[0xb]` is the per-band
**link-timing-valid flag**: boot's band init writes `1` (CA `0x48E84`), and the
only other writers are CA `0x4BF42`/`CA 0x4BF52` inside the link-timing config
CA `0x4BEC4` (called only from the link/STA path CA `0x5A458`/`CA 0x5B358`),
which clears it iff the band's timing value `state[0x6c]` is inside all three
link-timing thresholds; the AP-only path never calls it. The wheel expiry
action CA `0x4B148` bumps `state[8]` and publishes event 0x1F: the **odd tick
is sub-type 3**, whose handler CA `0x4C082`/CA `0x4C246` is the firmware's
per-slot **beacon build/submit** path (`state[1]=3`, slot resolve CA `0x961E0`,
frame build CA `0xA3A00`, submit CA `0xA6F14`, `[slot+0x14] |= 0x20`,
`[slot+0x8c4] = state[0x34]`, `state[0x60]++`), and the **even tick is
sub-type 2**, which re-runs the per-band MAC start CA `0x4AF0C`. The sub-3
handler is a **stage/reset pair**: its tail also calls the per-band MAC/TX
disable CA `0xBE294` (clears `0x4010C220`/`0x40108214` and the MAC block base).
PD10 therefore re-enables the vendor's **alternation** (S5a+S5b) instead of
forcing sub-3 forever (which would leave the band MAC disabled); the fire's
instruments are `state[0xd]` (the insert counter), `state[0x60]` (the sub-3
counter), the wheel head, the P1 enable word and P13.

**Artifacts** (local; never committed - see the repo's publication policy):

| item | value |
| --- | --- |
| base image | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, 928,920 B, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| prior image | `/home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin`, sha256 `6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1` (the two carried segments are rebuilt and asserted) |
| built image | `/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin`, 928,920 B, sha256 `b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07` |
| builder manifest | `/home/shibbityshwab/fwpatch10/manifest.json` (`PD10`, `verified: true`, 4 segments) |
| recipe | [PD10.recipe.json](PD10.recipe.json) (`hi5622-fw-patch-recipe/1`, source pin = the PD4 image) |
| diff vs PD4 / vs PD6_5G | exactly **8 bytes** (`0x1F556/57`, `0xC750/51`, `0xC77E/7F`, `0xC784/85`) / exactly **4 bytes** (`0xC77E/7F`, `0xC784/85`) |
| KAT | **387/387 PASS** ([evidence/kat.txt](evidence/kat.txt)) |

**Deliverables**

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the full decode and the three mission answers: the wheel re-arm path instruction by instruction, the two exits S2 cannot pass, what `state[0xb]` is (and all its writers), what the event-0x1F sub-3 handler really does (the beacon build/submit **stage/reset pair**); the patch-candidate ranking; risk assessment; honest unknowns |
| [TABLES.md](TABLES.md) | every pinned address/instruction/literal table (T1-T11) + the probe pack with host phys |
| [PD10.recipe.json](PD10.recipe.json) | the machine-readable recipe (offsets/window sha16/OUR patch bytes only) |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the box procedure: hand-push PD10, the accepted R5 5G load line with `fw_path=hi_wifi/FIRMWARE.PD10.bin`, the ladder, the probe pack (`state[0xd]`, `state[0x60]`, wheel head, `state[0xb]` both bands, P1/P16, CB9, the A1-A8 Fire A controls), P13, PASS/abort/rollback and the decision table |
| [tools/wifi_fw_wheel_re.py](tools/wifi_fw_wheel_re.py) | the verifier/KAT: `--selftest` (387 checks, device-free), `--decode`, `--tables`, `--verify-artifact`; rebuilds the PD4 base from the pinned vendor blob + the committed PD4 recipe, PD6_5G from PD4 + the emitted PD6-5G recipe, PD10 from PD4 + this lane's recipe, and asserts every decode site |
| [evidence/](evidence/) | `kat.txt`, `decode.txt`, `tables.txt`, `build.txt` (builder + manifest transcript), `verify-artifact.txt`, `selftest.txt` |

**Reproduce** (host-only; the pinned vendor blob is local and uncommitted):

    PY=.provision-venv/bin/python
    T=opensource/docs/incoming/wifi-fw-wheel/tools/wifi_fw_wheel_re.py
    $PY $T --selftest        # 387/387 PASS, exit 0
    $PY $T --decode          # = evidence/decode.txt
    $PY $T --tables          # = evidence/tables.txt
    $PY $T --verify-artifact /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin

    # rebuild the image (the PD4 base is a non-vendor base: --allow-other-source
    # is the builder's explicit documented override)
    B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
    $PY $B --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source \
        --out /home/shibbityshwab/fwpatch10 --recipe-file \
        opensource/docs/incoming/wifi-fw-wheel/PD10.recipe.json \
        --deploy-name FIRMWARE.PD10.bin --build PD10

**Stacking note.** PD10 is a *single combined recipe* (PD4 base + the two
PD6_5G segments + S5a + S5b); the builder refuses same-window composition
across recipes, so the PD6_5G segments are carried verbatim inside
[PD10.recipe.json](PD10.recipe.json) and the KAT asserts they are byte-identical
to `../wifi-fw-emission-patch/PD6-5G.recipe.json`. PD6B's S3 (the 0xF5A18
helper-mode gate) is **not** included: the Fire A probe already shows the
interval word correct, so S3 has no remaining work to do and adding it would
pin the interval write to a constant that is already in place.

**One-line state:** PD10 is built, pinned and KAT-clean; the next step is one
attended 5 GHz fire on `hi_wifi/FIRMWARE.PD10.bin` with the probe pack of
[FIRE-RECIPE.md](FIRE-RECIPE.md) - PASS = P13 sees `cudy-ap-test-5g40` at
5200 MHz, and the decisive instruments are `state[0xd]` (the callback tail
re-armed) and `state[0x60]` (the wheel tick's sub-3 beacon build ran).

**Safety:** the box rules are inherited unchanged from
`../wifi-beacon-state-0065/FIRE-RECIPE.md`,
`../wifi-fw-emission-patch/FIRE-RECIPE-PD6B.md` and
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`: recovery armed first, UART
read-only (never write the tty), never write CA `0x400392F0`, never read the RC
misc window `0x10161000..0x1016ffff`, never touch endpoint `0001:00:00.0`,
page/state/mask anomaly -> power-cycle, no blind flash, no `rmmod` after the CPU
release, one coherent boot per tuple.
