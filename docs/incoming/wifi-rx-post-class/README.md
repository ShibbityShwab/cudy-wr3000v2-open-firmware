# wifi-rx-post-class (task-249) - pre-decoding BOTH PD5B outcomes

**Lane:** wifi-rx-post-class. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20...c3ef311b`; **CA = file offset + 0x40000**; host-RAM
**phys = CA + 0x406B8000**, device-IO **phys = CA + 0x3B8000**). Tool:
[tools/wifi_rx_post_class_re.py](tools/wifi_rx_post_class_re.py) `--selftest`
**41/41 PASS**; every CA/field/value below is asserted there. Bench facts are cited,
not re-fired. Companions: [REPORT.md](REPORT.md), [TABLES.md](TABLES.md),
[FIRE-RECIPE.md](FIRE-RECIPE.md), [evidence/](evidence/).

**Status:** the PD5B-MGMT fire is **NEGATIVE** (g1 id13 = 0, golden:1 / mask 0). This
lane's ranked #1 remainder - the `0xB9D16`/`0xB9D1E` destination-split - is therefore
now **built as PD8** (`PD8-SPLIT.recipe.json`; artifact
`/home/shibbityshwab/fwpatch8/FIRMWARE.PD8.bin`, 928,920 B, sha256
`bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd`), and the fire
procedure is [FIRE-RECIPE-PD8.md](FIRE-RECIPE-PD8.md). PD8 = the fired PD5B + one
opcode byte (`file 0x79D1E`, `cmp r3,#8 -> cmp r3,#0xF`) that makes the delivery-side
`bne.w` at `0xB9D20` always taken.

**Correction that matters for the PD5B readout:** the split-8 branch is **not a sink** -
it posts the alternate host report **g1 id0x14 (20) / id0x15 (21)** via `0xBD738`. So a
PD5B boot with "0 g1 id13" may still have delivered id20/21 reports; check those in the
catalogue before calling it a drop.

## 0. What this lane adds (one paragraph)

Branch B is now decoded to the last instruction: after `0xB9D04` the frame is not yet
on the host path - it must pass a **destination-bits split at `0xB9D1E`**
(`rxinfo[0x15]&0xC == 8` routes it onto the firmware's *alternate host report* path
(g1 id0x14/0x15 via `0xBD738`), which never emits the g1 id13 full-frame delivery), then the module route (`0xFE578(0, rxinfo[6])`
at `0xBA07E`), the enqueue (`0x914CC` at `0xBA092`), then the per-frame loop's G8 cap
(**the only counter in the whole chain**, band+0xCC5), G7 dest resolver (`0xBC524`), the
g1 id13 build, and the post `0x102760` (whose one silent exit is a NULL q0 notifier).
Branch A is answered too: the live class byte is a **received-frame descriptor field**
(`slotbase+0x1F` high nibble) that no CPU store covers in any RX path region; the init
template route is falsified by PD5 and the config register is host-unwritable (W3
closed) - so there is **no host-window write** for it, and the correctable site is the
**per-frame normalization at `CA 0xB99CC`** (stamp the vendor class 1 = "PD5C", 10
bytes), with PD5B as the staged diagnostic. The probe pack gains a decisive new read:
the **firmware log ring at phys `0x407D01CE`** (record magic `0x17E`, log id at +0xE),
which names the exact gate that fired.

## 1. The two branches and the first read that separates them

| observation after the PD5B boot + auth burst | branch | next |
| --- | --- | --- |
| host g1 id13 > 0, page golden:1, mask 0 | **A** - the mgmt class check was the last gate | the class is the gate; close the F1 and pick the fix: PD5C (per-frame stamp) or the vendor-class route |
| g1 id13 = 0, +0xCC0/+0xCC1 move, +0xCC5 0, mask 0, **the class word still 7 / the template byte 7** | **B1** - class 7 passes Gclass + the patched checks, the drop is downstream | read the log ring: one of `0x8A5` / `0x822` / `0x49F` / `0x4B3` names the gate (TABLES T4) |
| g1 id13 = 0 and the **log ring shows `0xA6A`** | **B2** - the live class is 0/3, Gclass drops before every check | the class *source* is the problem: the MAC stamps unclassified; only a Gclass patch (Lead safety decision) or the class config can open it - the config register is host-unwritable |
| g1 id13 = 0 and the log ring shows `0x984`/`0x6ED` | the PD5B image did not take (stale load) | verify the loaded fw sha/bytes; no further patch |

## 2. The deliverables

* **[REPORT.md](REPORT.md)** - Q1 (the complete post-class-check gate chain, every
  silent return, the named most-likely drop sites) and Q2 (the live class byte's
  writer/consumption, the exact correctable site and why no host-window write exists).
* **[TABLES.md](TABLES.md)** - T1 gate map, T2 the raw descriptor byte map (incl. the
  destination split and the class byte), T3 the probe conversions, T4 the log-id
  vocabulary, T5 the patch sites, T6 corrections to the prior lanes.
* **[FIRE-RECIPE.md](FIRE-RECIPE.md)** - the combined probe pack for a PD5B-class boot:
  the pre/post reads that discriminate A vs B, the log-ring decode, and the decision
  table.
* **[FIRE-RECIPE-PD8.md](FIRE-RECIPE-PD8.md)** + **[PD8-SPLIT.recipe.json](PD8-SPLIT.recipe.json)**
  - the split-force diagnostic built on the fired PD5B (one opcode byte changes the
  `cmp r3,#8` into an unsatisfiable `cmp r3,#0xF`), with the artifact pins, the
  safety judgement and the fire/decision tables.
* **[evidence/](evidence/)** - `selftest.txt` (45/45 PASS), `gates.txt`, `probes.txt`,
  `tables.txt`, `patches.txt`, `pd8-build.txt` (builder build/verify/manifest + pins).

## 3. Regenerate

    .provision-venv/bin/python tools/wifi_rx_post_class_re.py --selftest
    .provision-venv/bin/python tools/wifi_rx_post_class_re.py --gates
    .provision-venv/bin/python tools/wifi_rx_post_class_re.py --probes
    .provision-venv/bin/python tools/wifi_rx_post_class_re.py --tables
    .provision-venv/bin/python tools/wifi_rx_post_class_re.py --patches
    # PD8 (KAT): the recipe + the artifact, asserted by --selftest items 42-45;
    # rebuild with opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py

The tool opens the pinned image in place, asserts every claim, and prints addresses,
mnemonics and literal VALUES only - it never copies the image and never emits vendor
bytes.

## 4. Grades and scope

[V] re-derived here and asserted by --selftest; [V*] committed earlier lane / bench;
[I] inference; [U] needs a device read. The lane touched no device. It does not fire,
does not build a firmware artifact, and does not modify any other lane.
