# wifi-fw-macair - the 5 GHz MAC on-air emission gate (what happens after the beacon is submitted)

**Lane:** `wifi-fw-macair`, 2026-11-28. **HOST-ONLY**: static decode of the
pinned local firmware, a device-free KAT, and a read-only probe pack. No device
was contacted; no vendor binary is tracked; no fire was run. **The Lead fires**
with [FIRE-RECIPE.md](FIRE-RECIPE.md).

**Mission.** The PD10 fire (2026-11-28 18:45) proved the 5 GHz generation chain
runs - the deadline wheel re-arms (`state[0xd]` +10/s), the sub-3 per-slot
build/submit counter advances (`state[0x60]` +7/s), the band MAC enable word
`0x4010C220` stays `0x1039`, the resume word `0x40101220` is `0x0b`, and the
band-1 common timer fires - and **P13 still shows no 5200 MHz beacon**. This
lane decodes the emission path that remains: where the sub-3 "submit"
(CA `0xA6F14`) actually puts the frame, what turns a submitted frame into an
on-air transmission, and the per-band TX-enable state that no committed fire
has ever read. It ships **the probe pack** (the mission's "otherwise" branch):
**no firmware patch is built**, because the decode names a read-first
discriminator and a patch would need a code cave the builder does not support.

**The answer in one paragraph.** The sub-3 handler CA `0x4C246` first stakes the
per-slot hardware words (`[perlink+0x2B8]+0x14 |= 0x20`, `[+0x8C4] = the TBTT
interval`), then builds the frame (CA `0xA3A00` -> enqueue CA `0xBFE54` -> the
per-band TX scheduler CA `0xB8528`), then calls CA `0xA6F14`, whose first act is
the **SMAC beacon-update command** CA `0xF5E74` (a type-1, len-4 message
`{band, 100 TU, pointer, 0x201, 4}` posted through the firmware->SMAC mailbox
CA `0xBF3BC` -> CA `0x46824` -> doorbell CA `0xBBd54`, registers `0x400360xx`),
followed by a status check, a per-slot update, a 10-queue flush and an internal
message; only then does the sub-3 tail call the per-band **MAC/TX disable**
CA `0xBE294`. The vendor design is a **stage/reset + arm** pair: the following
sub-2 tick's MAC start CA `0x4AF0C` clears exactly the two slot fields the sub-3
set and re-arms the band MAC. Nothing in the firmware code transmits: the air
emission is the **SMAC hard-MAC's TBTT** over the per-link beacon state staged at
VAP start (`perlink+0x6B8/+0x6BC/+0x6C0`, `+0x6C4 = 16`, `+0x6C6 = 1`), and the
last per-band gate before that is the **enable-TRX SMAC message**. Its handler
is CA `0xE8520` (static processor table CA `0x10B0DC` entry 2 = `0xE8521`); for
band 1 (message band byte `1`, enable byte `1`) it runs the band-1 MAC pulse
CA `0xD968C` (`0x40114500 <- 4,0xc,0x4c,0xcc,0xcd,0xcf,0xdf,0xff`, readback
`0x4011451C/0x40114520 == 0xFF`) and the band-1 self-test CA `0xD9604`
(`0x4010C220 <- 0x10,0x18,0x38,0x1038,0x1039`, readback `0x4010C238 == 0x1039`,
`0x4010C23C == 0x39`), and then writes the **band-1-only TRX enable triplet
`0x4010E150 <- 0x33`, `0x4010E154 <- 0xFF`, `0x4010E158 <- 0xFF`** (the disable
branch zeroes exactly those words via `0x4010E1B8-0x68/-0x64/-0x60`). Those
three words are the only band-1 TX-enable MMIO that no committed fire has read
(the fires read `0x4010C220` and the `0x40101220/08` gates; the live smoke's
`0x40114548 = 0x6101` is the init-table value, not this enable). The lane's
decisive probe is therefore `bar0read 0x404C6150` - `0x33` means the TRX gate is
open (the residual is the SMAC TBTT/descriptor), anything else means the
enable-TRX message never ran for band 1 and the gate is named.

**Deliverables**

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the full decode and the three mission answers: the submit destination instruction by instruction, the band0-vs-band1 TX-path comparison at the same points, the named gate and its ranking, the risk assessment and the honest unknowns |
| [TABLES.md](TABLES.md) | every pinned address/instruction/literal (T1-T13), the field maps and the probe pack with host phys |
| [PROBE-PACK.json](PROBE-PACK.json) | the machine-readable read-only probe pack (addresses, widths, expected values, decision rules) - this lane's replacement for a patch recipe |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the box procedure: hand-push PD10, the accepted R5 5G load line, the M-pack probes, the decision table, the approval-gated optional W-M1 write test, PASS/PARTIAL/ABORT and rollback |
| [tools/wifi_fw_macair_re.py](tools/wifi_fw_macair_re.py) | the verifier/KAT: `--selftest` (461 checks, device-free), `--decode`, `--tables`, `--probes`, `--verify-artifact`; asserts every claim of this lane against the pinned bytes and never emits vendor bytes |
| [evidence/](evidence/) | `selftest.txt`, `decode.txt`, `tables.txt`, `probes.txt`, `verify-artifact.txt` |

**Reproduce** (host-only; the pinned vendor blob is local and uncommitted):

    PY=.provision-venv/bin/python
    T=opensource/docs/incoming/wifi-fw-macair/tools/wifi_fw_macair_re.py
    $PY $T --selftest          # 461/461 PASS, exit 0
    $PY $T --decode            # = evidence/decode.txt
    $PY $T --tables            # = evidence/tables.txt
    $PY $T --probes            # = evidence/probes.txt
    $PY $T --verify-artifact /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin
    # -> 476/476 PASS + VERIFY PASS (the PD10 image is the fire's artifact pin)

**Artifact pins (no image is built by this lane).**

| item | value |
| --- | --- |
| vendor blob | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| base image | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| current fire image | `/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin`, sha256 `b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07` (the probe pack runs on top of it; no new image) |

**Why no patch.** The decode does not name a *firmware instruction* that is
provably wrong; it names a *per-band runtime state* (`0x4010E150`) and a
delivery path (the SMAC mailbox) that only a read can discriminate. A patch
that forced the TRX word would have to be injected into an existing function
(the builder composes in-place segments of unchanged length only) or a code
cave, and forcing a hardware enable without knowing whether the word is already
set is exactly the blind-write class the ledger's LESSONS forbids. The
read-first pack costs one boot and settles it; the approval-gated host write
test (W-M1, [FIRE-RECIPE.md](FIRE-RECIPE.md) section 4.3) is the cheap follow-up.

**One-line state:** the probe pack is pinned and self-tested; the next step is
one attended 5 GHz fire on `hi_wifi/FIRMWARE.PD10.bin` with the M1-M5 probes -
the decisive read is `0x404C6150` (`0x4010E150`), `0x33` = the TRX gate is open,
anything else = the enable-TRX message never ran for band 1.

**Safety:** inherited unchanged from `../wifi-fw-wheel/FIRE-RECIPE.md`, the
5G ladder recipes and `../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`: recovery
armed first, UART read-only (never write the tty), never write CA `0x400392F0`,
never read the RC misc window `0x10161000..0x1016ffff`, never touch endpoint
`0001:00:00.0`, one coherent boot per tuple, page/state/mask anomaly ->
power-cycle, no blind flash, no `rmmod` after the CPU release. The probe pack
itself is **read-only**; the optional W-M1 write test is explicitly
approval-gated and has its own abort rule.
