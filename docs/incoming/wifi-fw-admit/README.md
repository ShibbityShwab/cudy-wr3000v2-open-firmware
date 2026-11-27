# wifi-fw-admit - the F3 unicast-admission bind firmware patch (PD13-ADMIT)

**Lane:** wifi-fw-admit, 2026-11-29 (repo-ledger clock). **HOST-ONLY**: this
lane never contacted the router, never wrote a register and never flashed
anything. The Lead fires with [FIRE-RECIPE.md](FIRE-RECIPE.md); a human is at
the bench and owns every step. No vendor blob/object is tracked: this lane
carries only the recipe (offsets + source-window sha16 + OUR patch bytes), the
docs and the verify logs. The only image bytes in tracked text are the two
patch-site source windows (2 B + 4 B) and the 3 changed bytes in the decode
log - the minimum needed to describe the patch; the image itself is never
copied.

## The one paragraph

The Case-C door is the **12-byte unicast-admission record** that the
`g0 id1 key 0x0000` set_mac worker (CA `0x840B4`) writes through CA `0xF4744`
into the MAC address table at host phys `0x4023F260` - only when the create
worker has stored a nonzero `[vap+0x4B0]`. The create worker (H2D `g0 id1 key
0x0064`, dispatch entry CA `0x449E4`) stores `[vap+0x4B0] =
u32[bandobj+0x1A00]` (the band object's *published* per-link word) at CA
`0x44BBC`, behind the G-d test `cbnz r3, 0x44BBC` at CA `0x44B7C`. This lane
built **F3**: the firmware patch **PD13** = the deployed PD4 image + two
windows that (1) turn the G-d gate into an unconditional `b #0x44BBC` and
(2) store the **band object** (`r0`) instead of the published word (`r3`).
Net: whenever the G-c band-object lookup succeeds, `[vap+0x4B0] = bandobj`
(CA `0x15CA08`, nonzero) - so the set_mac worker passes its `0x8414A` gate,
writes the admission record (role byte = `[[vap+0x4B0]+1]` = `[bandobj+1]`),
and the MAC can admit the client's unicast auth frames instead of dropping
them before the RX counters. **Artifact: 928,920 B, sha256
`d08d8c5e0db45c488a2cee47f4b5b4d4996e81f6ba03f6d9774e594ca80a4408`,
3 changed bytes, image length unchanged, entry words + reserved
exception-record area untouched, builder full-image verify PASS, manifest
PASS, KAT 53/53.** The decode also **corrects the F3 assumption**: the taken
target of the G-d `cbnz` *is* the bind block, its fall-through is the `0x2CC`
error/log path - a NOP there would never reach the store; the patch is an
unconditional branch instead.

**Status: PD13 WAS FIRED AND REJECTED (fire attempt 1 faulted).** PD13 was the
only change and the AP start died with a SVC+data abort (mask `0x04000018`,
page `0xC42302E9/0x0/0x1B9000/0x1B9F38`, golden:0, admission table never
reached). The store target was wrong: `[mctx+0x4B0]` is the module-context
**per-link pointer** consumed by the firmware per-link data/event path, so
storing the band object corrupts it. **The revert artifact is built:**
`/home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin` restores the ORIGINAL
gate+store and is **byte-identical to the working PD4 baseline**
(`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`; recipe
[PD13R-REVERT.recipe.json](PD13R-REVERT.recipe.json), manifest
`manifest-PD13R.json`). **The next fire is the D1 build** (see below) - the PD13R/PD4 image is
unchanged. **Do not fire `FIRMWARE.PD13-ADMIT.bin` again.**

**D1 (the Lead's PD13R probe confirmed branch A):** the probe measured
`gate3e9=0` / `ctx494=0` at the set_mac post, and the host-side fix is now
implemented and built: the key-0x0064 VAP-create **body byte 6 = 2** (the
create continuation copies it to `u8[mctx+0x3E9]`, which selects the set_mac
worker's admission-record branch) plus a bounded wait for that byte before
the key-0x0000 frame and read-only admission-table/bitmap probes. The D1
module is `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko`
**418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`,
79 params** (the baseline 77 + `vap_wait_valid` + `vap_add_body6`, both
default-inert), built from the current combined tree (which reproduces the
deployed `2d7287df` byte-exactly before the delta), 0 warnings/0 errors,
device-free KAT **38/38**. See [D1-VAPWAIT.md](D1-VAPWAIT.md) and
[FIRE-RECIPE.md](FIRE-RECIPE.md) H11; the fire line adds
`vap_add_body6=2 vap_wait_valid=1` to the F1-closed R1 line.

**The D1 fire wrote the admission record** (`row=00000000/02000009/68693501`,
MAC `00 02 01 35 69 68` at +6..11) but the role bits were 0 and the auth still
dropped. [ROLE-FIX.md](ROLE-FIX.md) traces the role to `u8[[mctx+0x4B0]+1]`
(the boot publisher clamps it into `bandobj+0xD70`; our boot leaves 0) and
ships **PD14** = the PD13R/PD4 image + 2 two-byte windows (role = 1; continue
into the chain-A encoder after the record apply):
`FIRMWARE.PD14.bin` **928,920 B sha256
`47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264`** (3 changed
bytes). The next fire (H12) = the D1 module + PD14 + the same knobs; PASS =
role bits nonzero + chain-A words + auth subtype `0x0b` + hostapd
`authenticated`.

**PD14 fire result:** the admission is reproducible and complete (rows
`+4..5 = 0x000B`, role 1, MAC `00 02 01 35 69 68`) **but the beacon was
absent** on two boots (PD13R/PD4 had it) -> PD14 window 2 (the chain-A
fall-through) is the suspect. **PD15** = the role-only split (window 2
reverted to the original `b #0x84156`):
`FIRMWARE.PD15.bin` **928,920 B sha256
`eb4692b819259db7dd60529c9b4fbabdd6f8d0d8f999a202574a1ada170166de`** (2 changed
bytes vs PD4). Fire H13: check the beacon first, then the rows, then the auth.

## Decode result (what the patch changes)

The create-worker gate block (all VAP-create types that reach it - the AP-only
part is the prelude CA `0x44B3E-0x44B43`; the block is shared):

| CA | base (PD4) | PD13 | meaning |
| ---: | --- | --- | --- |
| `0x44B70` | `bl 0xA4FC8` | unchanged | G-c: `r0 = bandobj = A4FC8([vap+2], body[0x12])` |
| `0x44B74` | `cbz r0, 0x44B7E` | unchanged | G-c fail -> `0x2CC` error/return (kept: fail-closed) |
| `0x44B7A` | `ldr r3,[r1]` (`r1 = bandobj+0x1A00`) | unchanged | G-d input: the published word |
| `0x44B7C` | `cbnz r3, 0x44BBC` | **`b 0x44BBC`** | the gate; the taken target IS the bind block |
| `0x44B7E` | `mov.w r1,#0x2CC` | unchanged | the G-d fall-through: the error/log path (not the store) |
| `0x44BBC` | `str.w r3,[r4,#0x4b0]` | **`str.w r0,[r4,#0x4b0]`** | the bind: store the band object |
| `0x44BC0-0x44BC6` | `ldr r3,[sp,#0x10]`; `str.w r0,[r4,#0x4b8]`; `str.w r3,[r4,#0x4b4]` | unchanged | `[vap+0x4B8] = bandobj`, `[vap+0x4B4] = [sp+0x10]` |
| `0x44C34` | `ldr.w sb,[r1]`; `cmp sb,#0`; `bne 0x44C60` | unchanged | post-store re-check of the published word (kept) |

`[vap+0x4B0]` was the published per-link context (base: CA `0x174BF0`); with
PD13 it is the band object (CA `0x15CA08`). The set_mac worker's role byte is
therefore read from `u8[bandobj+1]` = host phys `0x40814A09` (base path would
read `u8[0x174BF1]` = phys `0x4082CBF1`) - **the fire reads both**.

## Pins

| artifact | pin |
| --- | --- |
| pinned vendor image (build input provenance) | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| **base artifact (recipe source)** | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` 928,920 B sha256 **`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`** |
| **PD13 artifact - REJECTED, DO NOT FIRE** | `/home/shibbityshwab/admitpatch/FIRMWARE.PD13ADMIT.bin` 928,920 B sha256 `d08d8c5e0db45c488a2cee47f4b5b4d4996e81f6ba03f6d9774e594ca80a4408` (faulted at the AP start; kept as the fire-1 record) |
| **PD13R revert artifact (fire this / or PD4)** | `/home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin` 928,920 B sha256 **`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`** (= the PD4 baseline, byte-identical) |
| PD13 lane-label twin (identical bytes) | `/home/shibbityshwab/admitpatch/FIRMWARE.PD13-ADMIT.bin` (rejected) |
| manifests (one per source) | `/home/shibbityshwab/admitpatch/manifest.json` (PD13) and `.../manifest-PD13R.json` (PD13R), schema `hi5622-fw-patch-manifest/1` |
| **PD14 role firmware (fire with D1)** | `/home/shibbityshwab/admitpatch/FIRMWARE.PD14.bin` **928,920 B sha256 `47809ab7...69d264`** (PD4 + 3 changed bytes) |
| **D1 module (fire this, module side)** | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko` **418,488 B sha256 `0cbc9e57...ad52d3`**, 79 params |
| baseline / rollback module | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko` 415,996 B `2d7287df...a2fd3` (77 params, unchanged) |
| recipe | [PD13-ADMIT.recipe.json](PD13-ADMIT.recipe.json) (`hi5622-fw-patch-recipe/1`, name **`PD13`**) |
| module for the fire (the F1-closed line) | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko` 415,996 B sha256 `2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3` (77 params) |
| slot zero (RAM, no flash) | host BAR0 write u32 `0` to phys `0x407D0AEC` (W-PD12C; PD13 does **not** include the durable PD12-C) |
| rollback | the PD4 image `cfe24bfb...` (see FIRE-RECIPE H8) |

## Contents

| file | what |
| --- | --- |
| [ORDERING-ANALYSIS.md](ORDERING-ANALYSIS.md) | **POST-FIRE**: why PD13 faulted, the `mctx` vs VAP object correction, the admission chain re-decode, the ordering analysis and the A/B/C/D candidates, the proposed driver/firmware fixes |
| [D1-VAPWAIT.md](D1-VAPWAIT.md) | the D1 implementation: the create-body byte-6 gate, the create-continuation wait, the admission probes, the branch-semantics correction, the gates/pins and the fire acceptance |
| [REPORT.md](REPORT.md) | the decode of CA `0x44B70-0x44BD0`, the patch decision, the effect chain, the honest limits, verification (the F3 decision is superseded by ORDERING-ANALYSIS) |
| [TABLES.md](TABLES.md) | T1 pins, T2 the create-worker gate block, T3 the F3 windows/changed bytes, T4 the effect chain, T5 the fire reads, T6 the fire decision matrix, T7 corrections/limits |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the fire: the F1-closed R1 line + the PD13 image + the slot zero + the guard AP + the client auth; decisive reads; rollback (PD4) |
| [PD13-ADMIT.recipe.json](PD13-ADMIT.recipe.json) | the F3 patch recipe (rejected; PD4-base source pin, 2 windows, sha16 + OUR patch bytes + capstone expect) |
| [PD13R-REVERT.recipe.json](PD13R-REVERT.recipe.json) | the revert recipe (PD13 source pin, restores the original gate+store; output = the PD4 image) |
| [evidence/site-decode.txt](evidence/site-decode.txt) | the capstone decode of the base and the patched block, the 3-byte diff census, untouched areas |
| [evidence/build-verify.txt](evidence/build-verify.txt) | the build + full-image verify + manifest commands and output |
| [evidence/kat.txt](evidence/kat.txt) | the host-only KAT (**53/53**) incl. provenance and all tamper/refusal negatives |
| [evidence/revert-verify.txt](evidence/revert-verify.txt) | the PD13R revert build + verify log (byte-identical to PD4) |
| [evidence/d1-vapwait-build.txt](evidence/d1-vapwait-build.txt) / [evidence/d1-vapwait-kat.txt](evidence/d1-vapwait-kat.txt) | the D1 module build/gates log and the 38/38 KAT |
| [evidence/d1-vapwait-diff.txt](evidence/d1-vapwait-diff.txt) / [evidence/d1-vap-add-body6-diff.txt](evidence/d1-vap-add-body6-diff.txt) | the D1 source deltas (hi5622_scan.c and vapstart_frames.c) |

## Regenerate (host-only; `.provision-venv/bin/python`, capstone 5.0.7)

```
PY=.provision-venv/bin/python
B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
L=opensource/docs/incoming/wifi-fw-admit
ADMIT=/home/shibbityshwab/admitpatch

# 1. build (the base is the PD4 artifact; the recipe pins its sha256)
$PY $B --build PD13 --recipe-file $L/PD13-ADMIT.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin \
    --allow-other-source --deploy-name FIRMWARE.PD13ADMIT.bin --out $ADMIT
cp -p $ADMIT/FIRMWARE.PD13ADMIT.bin $ADMIT/FIRMWARE.PD13-ADMIT.bin   # the lane-label twin

# 1b. the revert artifact (restore the original gate+store; output == PD4 bytes)
$PY $B --build PD13R --recipe-file $L/PD13R-REVERT.recipe.json \
    --fw $ADMIT/FIRMWARE.PD13ADMIT.bin --allow-other-source \
    --deploy-name FIRMWARE.PD13R.bin --out $ADMIT --manifest-out $ADMIT/manifest-PD13R.json

# 2. full-image verify + manifest
$PY $B --verify $ADMIT/FIRMWARE.PD13ADMIT.bin --patch PD13 \
    --recipe-file $L/PD13-ADMIT.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
$PY $B --verify-manifest $ADMIT/manifest.json --recipe-file $L/PD13-ADMIT.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source

# 3. the KAT (pins, provenance, decode, diff census, tamper negatives) - the tool is
#    local-only (outside the repo, same policy as the patched artifact):
$PY /home/shibbityshwab/admitpatch/tools/kat_pd13_admit.py

# 3b. the D1 module (the combined tree + the two D1 deltas; KAT + pins):
$PY /home/shibbityshwab/admitpatch/tools/kat_vapwait.py
#   (the full build recipe is /home/shibbityshwab/admitpatch/evidence/d1-vapwait-build.txt;
#    source patches: /home/shibbityshwab/admitpatch/patches/0001-vap-wait-valid.patch,
#    0002-vap-add-body6.patch)

# 4. the site decode log (the human-readable dump; tool outside the repo):
$PY /home/shibbityshwab/admitpatch/tools/decode_pd13_site.py \
    > $L/evidence/site-decode.txt
```

The KAT re-derives the PD4 artifact from the **pinned vendor blob** with recipe
`PD4` (byte-identical, sha `cfe24bfb...`), then re-derives PD13 from the PD4
artifact with this recipe (byte-identical, sha `d08d8c5e...`), so the chain
pinned-vendor -> PD4 -> PD13 is closed without copying any vendor bytes.

## Provenance / policy

* Host-only static analysis + local builds; **no device contact** in this lane.
* The recipe carries **offsets, source-window sha16 and OUR patch bytes only**;
  the patched firmware and the derived KAT live outside the repository under
  `/home/shibbityshwab/admitpatch/`. `/tmp` is not used for artifacts.
* The base is the deployed PD4 research image (`cfe24bfb...`), which the KAT
  re-derives from the pinned vendor image with the sibling lane's recipe `PD4`
  (`../wifi-irq-unmask/PD4.recipe.json`); the builder is
  `../wifi-bench-tooling/tools/fw_patch_builder.py`.
* The Case-C decode this patch acts on is the Lead's bench datum plus the
  `wifi-mgmt-carrier` lane decode (`../wifi-mgmt-carrier/REPORT.md` sec 3e,
  TABLES T10/T11, `evidence/AUTH-RX-DECODE.txt` sec 9) and the two newest
  ledger entries (`mem-entries.md` 2026-11-29 07:50 and 08:10). The newest
  dated ledger entry wins over older claims; the fire is the Lead's.
