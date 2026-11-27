# wifi-fw-class-patch - PD5-CLASS: the RX class-gate firmware patch (packer placement)

**Lane:** `wifi-fw-class-patch`. **HOST-ONLY static RE + local build.** No device contact, no
network, no `/dev/mem`, no writes anywhere except the lane dir and
`/home/shibbityshwab/fwpatch/`. **Base:** the pinned PD4 artifact
`/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` (928,920 B, sha256
`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`; CA = file offset +
0x40000), itself the pinned vendor blob (`7fc87e20...`) + the committed PD4 recipe
(re-derived byte-exact by the KAT). Tool:
[tools/pd5_class_patch_re.py](tools/pd5_class_patch_re.py) - `--selftest` **84/84 PASS**
(KAT), `--static` **68/68 PASS** (host-only subset), `--decode`, `--census`, `--recipe`.

**One-line result.** The F1's last drop is the **class nibble**: our boot's descriptor class
byte is the chip's power-on default from the class config field `u32[0x400002CC]` bits 9-12
= 7, while the RX builder delivers management frames only for class **1** (the vendor value)
- at the **two** mgmt `class==1` checks (`0xB9CFE` log `0x984`, `0xB9D3C` log `0x6ED`), not
at the 0xB9864 compare (which literally drops only `{0,3}`, so 7 passes it). **PD5-CLASS**
patches the class at its source: in the chip-type-3 init **template packer variant**, the
4-byte `ubfx r3,r3,#9,#4` at CA **0x47588** (loads `u32[0x400002CC]` bits 9-12) becomes
`movs r3,#1 ; nop`, so the RX template record `fw 0x16FBB8+0x1F` is stamped **1** - exactly
the vendor-programmed value. Every gate instruction stays byte-identical (the `{0,3}`
protection and both `==1` checks are untouched); the change is one instruction in an
init-time path on the `type != 1` branch (our chip is type 3). The gate-side alternative
(two compare rewrites to accept 7) was rejected: it redefines a non-vendor class and would
drop genuine class-1 frames.

**STATUS 2026-11-28 (bench):** the PD5 fire executed - the packer patch landed (PPD5-1
identity template byte `0x01`) but the host delivery stayed **0 g1 id13** (golden:1 / mask 0,
AP beaconing): the template→descriptor propagation [I] is **falsified**. Diagnostic
**PD5B-MGMT** was then built (the lane's documented gate-side alternative: rewrite **only**
the two management `class==1` compares to accept the live class 7; PD4 base, one instruction
per site) - see [FIRE-RECIPE-PD5B.md](FIRE-RECIPE-PD5B.md); KAT `--selftest-pd5b` **68/68
PASS**. PD5B is a diagnostic, not a candidate fix (it rejects genuine class-1/2 frames).

## The patch and the artifact

```
recipe  PD5-CLASS.recipe.json   (schema hi5622-fw-patch-recipe/1)
        source  = the pinned PD4 artifact (sha256/len above)
        segment = file 0x7586 len 8, source_sha16 7a8f44e15d238458
        source  d3 6c | c3 f3 43 23 | cb 77   ldr r3,[r2,#0x4c] ; ubfx r3,r3,#9,#4 ; strb r3,[r1,#0x1f]
        patched d3 6c | 01 23 00 bf | cb 77   ldr r3,[r2,#0x4c] ; movs r3,#1 ; nop ; strb r3,[r1,#0x1f]
        (CA 0x47586-0x4758D; the only changed bytes are file 0x7588-0x758B)

artifact /home/shibbityshwab/fwpatch/FIRMWARE.PD5-CLASS.bin   928,920 B
          sha256 36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125
twin     /home/shibbityshwab/fwpatch/FIRMWARE.PD5_CLASS.bin   same bytes (bench-tooling
          patched-name grammar has no '-')
manifest /home/shibbityshwab/fwpatch/manifest.json             (1 build, verified)
```

`fw_patch_builder.py --verify` PASS, `--verify-manifest` PASS, KAT 84/84 PASS. The image
header (file 0x00/0x04 entry words, file 0x08-0x4F exception-record area) is untouched; the
length is unchanged; the only difference from the PD4 base is the 4 patched bytes.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the verdict, the exact decode of both candidate sites, the placement decision + risk, the KAT, the corrections |
| [TABLES.md](TABLES.md) | sites, class matrix, packer field map, recipe window, pins, probe conversions, the rejected alternative, grades |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended PD5 box procedure: push, the accepted 2.4 load line with `fw_path=hi_wifi/FIRMWARE.PD5-CLASS.bin`, the ladder, the probes, PASS, abort/rollback |
| [FIRE-RECIPE-PD5B.md](FIRE-RECIPE-PD5B.md) | the PD5B-MGMT diagnostic procedure: the two-compare image, the same ladder, the decisive host g1 id13 read, the decision tree, rollback |
| [PD5-CLASS.recipe.json](PD5-CLASS.recipe.json) | the machine-readable PD5 recipe (offsets/sha16/OUR patch bytes only) |
| [PD5B-MGMT.recipe.json](PD5B-MGMT.recipe.json) | the diagnostic PD5B recipe (two 2-byte compare windows on the PD4 base) |
| [tools/pd5_class_patch_re.py](tools/pd5_class_patch_re.py) | re-derivation + KAT: `--decode`/`--census`/`--selftest`/`--static` (PD5) and `--decode-pd5b`/`--selftest-pd5b` (PD5B) |
| [evidence/](evidence/) | `kat.txt` (84/84), `static.txt` (68/68), `kat-pd5b.txt` (68/68), `decode.txt`, `decode-pd5b.txt`, `census.txt`, `build-verify.txt`, `build-verify-pd5b.txt` (regenerable) |

## PD5B-MGMT artifact (the diagnostic)

```
recipe  PD5B-MGMT.recipe.json   (schema hi5622-fw-patch-recipe/1, source = the PD4 pin)
        seg0 = file 0x79D04 len 2, source sha16 d4c91cf4c789c996, '10 2b' -> '70 2b'  (cmp r3,#0x10 -> #0x70)
        seg1 = file 0x79D42 len 2, source sha16 48bdf18e74045282, '10 29' -> '70 29'  (cmp r1,#0x10 -> #0x70)
        (base = PD4: no packer change; Gclass {0,3} and every other gate instruction byte-identical)

artifact /home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin   928,920 B
          sha256 8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34
twin     /home/shibbityshwab/fwpatch/FIRMWARE.PD5B_MGMT.bin   same bytes
manifest /home/shibbityshwab/fwpatch/manifest.json            2 builds (PD5_CLASS + PD5B_MGMT)
```

## Regenerate

```
cd <repo-root>
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-fw-class-patch
$PY $T/tools/pd5_class_patch_re.py --static          # 68/68, host-only, no artifact needed
$PY $T/tools/pd5_class_patch_re.py --decode          # the two sites, pre/post patch
$PY $T/tools/pd5_class_patch_re.py --census          # literal/class-mask census
# build (writes only outside the repos):
$PY opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source \
    --build PD5_CLASS --recipe-file $T/PD5-CLASS.recipe.json \
    --out /home/shibbityshwab/fwpatch --deploy-name FIRMWARE.PD5_CLASS.bin
$PY $T/tools/pd5_class_patch_re.py --selftest         # 84/84 incl. the full-image verify

# PD5B-MGMT (the diagnostic; base = the same pinned PD4 artifact):
$PY opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source \
    --build PD5B_MGMT --recipe-file $T/PD5B-MGMT.recipe.json \
    --out /home/shibbityshwab/fwpatch --deploy-name FIRMWARE.PD5B_MGMT.bin
$PY $T/tools/pd5_class_patch_re.py --selftest-pd5b    # 68/68, full-image verify + manifest
```

The tool opens the pinned images in place (never copies vendor bytes) and emits no firmware
bytes; the artifact/manifest stay under `/home/shibbityshwab/fwpatch/`.

## Provenance / inputs

* `wifi-rx-class-gate` (49/49): the Gclass/Gmgmt decode, the class provenance model, the
  chip-type-3 packer variant, the identity template address, the live config-word pin.
* `wifi-rx-create-landing` (39/39) + `wifi-rx-idx-field` (38/38) + `wifi-rx-dest-nibble`
  (96/96): the landed create (`body4 = {4,0,0,0}`), the nibble-0 dest resolution, the
  builder-runs proof - the host-side chain this patch completes.
* `wifi-irq-unmask` / `wifi-bench-tooling`: the PD2-PD4 recipe schema, the builder, the
  manifest contract; PD4 is the bench's deployed image.
* Bench/ledger: `wifi-rx-class-gate` FIRE passes 2026-11-28 11:50 / 12:10 / 13:00 / 13:30 /
  14:20 (`mem-entries.md` tail) - cited, not re-fired.

**Safety:** this lane touched no device. The fire (Lead only, human at the bench, recovery
door armed) loads a firmware file - no flash, no register write; rollback is the PD4 load
line. Never write CA `0x400392F0`; never read the RC misc window (`0x4016xxxx` / host
`0x10160000`-class); never write `0x400002CC` (the W3 line is closed).
