# wifi-rx-frame-filter - PD11: the frame-discriminating RX delivery redirect

**Lane:** `wifi-rx-frame-filter`, 2026-11-28. **HOST-ONLY**: static decode of the
pinned local firmware, a local patched-image build, and device-free KATs. No device
was contacted; no vendor binary is tracked; no fire was run. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md).

**Mission.** PD9 proved the F1 frames *arrive* (P24 `0x0b0b` = 11 producer entries)
but never enter the delivery route - they take the vendor's split-8 local-management
path. PD8 (force the split to delivery) and PD8B (force only the vendor-D2-rejected
split frames to delivery) both degraded the AP phase, so *any* blanket redirect of the
split-8 route is out of bounds: the AP's own frames flow through it during the AP start.
This lane designs, builds and KATs **PD11**, a filter that hands **only the
client-origin management request frames** to the vendor delivery entry and leaves every
other frame - in particular every frame the vendor local path consumes, and every frame
that flows before the host arms the filter - on the vendor route.

## The answer in one paragraph

**The split-8 branch at CA `0xB9D20` is a *decision*, not a sink; a frame there is
either handed to the vendor local-management consumer (`D2 == 0x40`, g1 id14/15
reports) or dropped by it (`D2 != 0x40`, log `0x6FC`).** The client F1 frames take the
split-8 route (live: class nibble 7, route bits `8`, PD9's empty delivery funnel) and,
per the recorded RX verdict, die in the vendor's D2-rejected drop set - the exact live
D2 class is what the unarmed witness counters decide. The discriminator that separates
the client frames from the AP's own traffic is **not** the class (every frame carries the
same RC-config-stamped class 7) and **not** the D2 value alone (the PD8B lesson: the
AP's own split-8 frames can be D2-rejected too). The decodable,
single-cave discriminator is the **MPDU frame-control byte 0** (`rxinfo+0x30`): the
client's stimulus is 802.11 management **requests** (probe-request `0x40`, auth `0xB0`,
assoc-request `0x00`), while the AP's own frames on this path are the **response/beacon**
subtypes (`0x80`/`0x50`/`0x10`). PD11 therefore tests, at the split point: split-8 **and**
D2-rejected (the vendor's own drop set - no vendor ownership is stolen) **and**
management-type **and** a request subtype, and only then jumps to the vendor delivery
entry `0xB9EAA`. Boot/AP safety is **by construction**: the filter is inert until the host
arms a magic byte in the PD4 zero gap (`CA 0x108390 = 0x5A`), which the fire does only
after AP-ENABLED + beacon; unarmed, the cave reproduces the vendor decision exactly - same two targets, same
register state - (KAT: 181/181, exhaustive semantic model). Six witness
counters (`CA 0x108380..0x108385`, host phys `0x407C0380`) additionally measure - in the
unarmed image, with zero behavioural change - exactly which frames traverse the split-8
route during the AP start and in which D2 class: that is the live AP-frame datum PD8/PD8B
could not provide, and the fire reads it **before** arming.

**Artifacts** (local; never committed - see the repo's publication policy):

| item | value |
| --- | --- |
| base image | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, 928,920 B, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| prior image (carried compares) | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin`, sha256 `8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34` (the two class-compare windows are carried verbatim and KAT-asserted) |
| built image | `/home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin`, 928,920 B, sha256 `7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e` |
| builder manifest | `/home/shibbityshwab/fwpatch11/manifest.json` (`PD11`, `verified: true`, 4 segments) |
| recipe | [PD11-FILTER.recipe.json](PD11-FILTER.recipe.json) (`hi5622-fw-patch-recipe/1`, source pin = the PD4 image, 4 segments: `0x79D04+2`, `0x79D42+2`, `0x79D20+4`, `0xC82C0+184`) |
| diff vs PD4 / vs the fired PD5B | exactly **173 bytes inside the 4 recipe windows** / exactly **171 bytes** (3 in the split site + 168 in the cave) |
| cave / counters / arm | CA `0x1082C0` (184 B) / CA `0x108380..0x108385` (phys `0x407C0380`) / CA `0x108390` (phys `0x407C0390`, byte magic `0x5A`) |
| KAT | **181/181 PASS** ([evidence/selftest.txt](evidence/selftest.txt)) |

**Deliverables**

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the four mission answers: Q1 the complete discriminator census (every candidate field, decoded semantics, client value / AP value / grade), Q2 the design + the safe alternative (the PD8 lesson), Q3 the build + KAT, Q4 the fire design; corrections and honest unknowns |
| [TABLES.md](TABLES.md) | T1 the four windows, T2 the split/local/delivery instruction map, T3 the descriptor byte map (raw slot offsets -> rxinfo), T4 the discriminator table, T5 the cave code map, T6 the witness counters / arm cell, T7 the probe conversions, T8 corrections and open [U]s |
| [PD11-FILTER.recipe.json](PD11-FILTER.recipe.json) | the machine-readable recipe (offsets, source-window sha16 and OUR patch bytes only) |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the box procedure: the witness stage (unarmed), the arm stage, the decisive reads, PASS/abort/rollback and the decision table |
| [tools/wifi_rx_frame_filter_re.py](tools/wifi_rx_frame_filter_re.py) | the verifier/KAT: `--selftest` (181 checks, device-free), `--decode`, `--tables`, `--witness`, `--verify-artifact`; rebuilds the PD4 base from the pinned vendor blob + the committed PD4 recipe, then PD11 from PD4 + this lane's recipe, and asserts every decode site, the diff census, the zero-gap reference census and the full semantic model |
| [tools/pd11_cave.S](tools/pd11_cave.S), [tools/pd11_site.S](tools/pd11_site.S) | OUR cave and patch-site sources (assembled with the repo toolchain at the absolute link addresses; the resulting bytes are the recipe's `patched_hex`) |
| [evidence/](evidence/) | `selftest.txt`, `decode.txt`, `tables.txt`, `witness.txt`, `build.txt` (builder build/verify/manifest transcript + pins + diff census + assembly provenance), `verify-artifact.txt` |

**Reproduce** (host-only; the pinned vendor blob is local and uncommitted):

    PY=.provision-venv/bin/python
    L=opensource/docs/incoming/wifi-rx-frame-filter
    $PY $L/tools/wifi_rx_frame_filter_re.py --selftest        # 181/181 PASS, exit 0
    $PY $L/tools/wifi_rx_frame_filter_re.py --decode          # = evidence/decode.txt
    $PY $L/tools/wifi_rx_frame_filter_re.py --tables          # = evidence/tables.txt
    $PY $L/tools/wifi_rx_frame_filter_re.py --witness         # = evidence/witness.txt
    $PY $L/tools/wifi_rx_frame_filter_re.py --verify-artifact /home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin

    # rebuild the image (the PD4 base is a non-vendor base: --allow-other-source
    # is the builder's explicit documented override)
    B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
    $PY $B --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source \
        --out /home/shibbityshwab/fwpatch11 --recipe-file $L/PD11-FILTER.recipe.json \
        --deploy-name FIRMWARE.PD11.bin --build PD11

    # rebuild the two OUR-code segments (the repo toolchain; see evidence/build.txt)
    TC=build/linux-kbuild/toolchain/bin/arm-none-linux-gnueabihf
    $TC-as -mcpu=cortex-a9 -mthumb -o cave.o $L/tools/pd11_cave.S
    $TC-ld -Ttext=0x1082C0 -e 0x1082C0 -o cave.elf cave.o
    $TC-objcopy -O binary --only-section=.text cave.elf cave.bin       # 184 B

**Stacking note.** PD11 is a *single combined recipe* (PD4 base + the two PD5B-MGMT
class-compare segments + the split site + the cave). The builder refuses same-window
composition across recipes, so the PD5B segments are carried verbatim inside
[PD11-FILTER.recipe.json](PD11-FILTER.recipe.json) and the KAT asserts they are
byte-identical to `../wifi-fw-class-patch/PD5B-MGMT.recipe.json`. Nothing else is
carried: the PD8/PD8B/PD9 patches are deliberately absent (the split compare, the D2
branch and the whole local path stay vendor bytes).

**Safety in one line:** PD11 is a diagnostic image, not a shippable fix - it keeps the
non-vendor class-7 acceptance (PD5B) and adds a host-armable redirect. Boot/AP behaviour
is vendor-identical until the host writes the arm magic; a failed arm leaves the image
vendor-identical; rollback is a load-line change to `hi_wifi/FIRMWARE.PD4.bin` (no
flash, no partition write, no register write), and every fire is human-attended with the
recovery door armed. Never write CA `0x400392F0`; never read the RC misc window.
