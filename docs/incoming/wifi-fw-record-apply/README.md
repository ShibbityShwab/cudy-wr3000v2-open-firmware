# wifi-fw-record-apply - WHY the unicast-admission record suppresses the 2.4 GHz beacon: the CA 0xF4744 decode, the per-link byte the beacon build reads, and PD17 (arm-gated restore)


> **Alias - PD17-ROLERESTORE (one artifact, not a suppressor).** The lane's PD17 artifact
> (`PD17-ROLERESTORE.recipe.json`; 928,920 B, sha256 `4fa45dab...`; unfired; KAT 106/106) is the
> arm-gated role *restore* that follows the record apply. It is **not** the "PD17 `role=1`" beacon
> suppressor that `../wifi-vendor-order/TABLES.md` lists under NEVER - the suppressor is only the
> *armed* role-1 cell, and the unarmed path is vendor-identical. Use this alias in every fire
> plan that says "PD17".
**Lane:** `wifi-fw-record-apply`, 2026-11-30 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins). **HOST-ONLY**: this lane never contacted the router,
never wrote a register and never flashed anything. The Lead fires with
[FIRE-RECIPE.md](FIRE-RECIPE.md); a human is at the bench and owns every step.
No vendor blob/object is tracked: this lane carries only the recipe (offsets +
source-window sha16 + OUR patch bytes), the docs, the KAT and the verify logs.
The only image bytes in tracked text are the two patch-site source windows
(4 B + the cave's RAZ source) - the minimum needed to describe the patch; the
image itself is never copied.

## The one paragraph

The record apply **CA `0xF4744` does not touch the beacon emission machinery**:
its complete linear-decoded write set is the 12-byte admission row at PKTRAM CA
`0x01067260`, the hash-chain link at CA `0x01066A60`, one bit in the allocator
bitmap at FW-RAM CA `0x001ADA40`, and a balanced per-link mutex/HW-semaphore
acquire+release (CA `0xB286C`/`0xB285C`) - and the 0x50-byte per-user record at
CA `0x01064260` is **behind `record[8]==0` and is not written by this path at
all** (`record[8]=1` at CA `0x84144`, skip at CA `0xF47B8`). No store and no
literal in that function reaches the wheel (CA `0x00117C00`/`0x00117FD8`), the
per-band state (`bandobj+0x14D0`), the per-VAP table CA `0x00416480`, the data
path, or any MAC TX/enable/arm register; the table and the bitmap have exactly
one other consumer each - the same admission subsystem (`0xB2B18` find/delete,
`0xB2A34` user add, `0x82BC8` MAC lookup, `0xD3Bxx` boot init). The failing
boots' only *beacon-path-visible, persistent* difference is outside the apply:
the record route's **host role write `u8[perlink+1]=1`** (FW-RAM host phys
`0x4082CBF1`, per-link CA `0x174BF0`). That byte is read **by the beacon build
itself**: CA `0xA3AC2` loads the published per-link from `bandctx+0x1A00`, CA
`0xA3B8C` reads `u8[perlink+1]` (must be `<=1`) and CA `0xA3BA4/0xA3BA8` index
the FW-RAM per-VAP table `0x00416480 + 0x118*u8[perlink+1]` to stamp the
beacon's per-band TBTT value at `+0x116`; the same two bytes are the per-VAP/
per-user indices of the data-path event callbacks (CA `0x745E0`/`0x7469C`:
`0xFC0*[perlink+0] + 0x7E0*[perlink+1]` off CA `0x00173800`) and of the VAP
teardown CA `0x5E958`. Every beaconing `body6=0` boot had that byte at **0**;
the record route leaves it at **1** for the rest of the boot (only the mode byte
`mctx+0x3E9` is restored by the module, not this one). **PD17** is the boot-safe
fix: an arm-gated cave at CA `0x1083A0` (the PD4 zero static-data gap) that
replaces the record-apply call site CA `0x84164`; unarmed it calls CA `0xF4744`
with the vendor's own arguments and returns to CA `0x84168` (behaviour-identical,
so the boot's create/set_mac path cannot change), armed it restores
`u8[perlink+1]` from a host-written cell **inside the same worker call, after the
apply**. The preferred zero-firmware alternative is host-side and is in
[REPORT.md](REPORT.md) sec 7: drop the role write (record role 0) or restore the
byte from the driver right after the record readback - plus one shell restore
that tests the mechanism with the existing module, no new build.

**Status: host-only; nothing fired. PD17 artifact built, verified, KAT 106/106.**

## The answer in one line per question

| question | answer |
| --- | --- |
| Q1: every write CA `0xF4744` performs | the 12-B row (CA `0x01067260`), the hash-chain link (CA `0x01066A60`), one bitmap bit (CA `0x001ADA40`), the per-link mutex pair; per-user CA `0x01064260 behind `record[8]==0` (not this path); no registers, no band object, no mctx, no chain-A ([TABLES](TABLES.md) T2/T3) |
| Q2: the plausible beacon-relevant write | **none exists in `0xF4744`**; the ordering delta (`==2` skips the chain-A) is exonerated (the beacon identity is the VAP MAC, written in both branches, and the host wrote the band-0 chain-A); the beacon-relevant change is the persistent per-link byte `u8[perlink+1]=1` read by the beacon build itself (T5) |
| Q3: the boot-safe fix | **PD17** arm-gated restore cave (built) - keeps the apply + record, restores the per-link byte after it, unarmed = vendor behaviour; plus the preferred host-side deltas: drop the role write or restore the byte from the driver after the record, and a no-build shell restore test (REPORT sec 7) |
| Q4: build | `/home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin` **928,920 B sha256 `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9`**, 37 changed bytes vs PD4, builder verify + manifest verify PASS, KAT 106/106 |

## Pins

| artifact | pin |
| --- | --- |
| pinned vendor image (provenance) | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` 928,920 B sha256 `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| **base artifact** | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` 928,920 B sha256 **`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`** |
| **PD17 artifact (fire with the doublemac module)** | `/home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin` **928,920 B sha256 `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9`** (37 changed bytes vs PD4) |
| manifest | `/home/shibbityshwab/recordapply/artifacts/manifest-PD17.json` (`verified: true`, sha of the build `4fa45dab...`, 2 segments) |
| recipe | [PD17-ROLERESTORE.recipe.json](PD17-ROLERESTORE.recipe.json) (`hi5622-fw-patch-recipe/1`, 2 segments, source pin = PD4) |
| host module (unchanged, sibling lane) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` 423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`, 80 params (`vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1`) |
| rollback firmware | PD4 `cfe24bfb...` (RAM-only; the box copy of `FIRMWARE.PD13R.bin` is the same bytes) |
| KAT | [tools/kat_pd17.py](tools/kat_pd17.py) **106/106 PASS** ([evidence/kat.txt](evidence/kat.txt)) |
| cave assembler | [tools/pd17_cave.py](tools/pd17_cave.py) (the cave's byte schedule + literals; asserted by the KAT) |

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | **the decode**: the `0xF4744` instruction and write census, the callee graph, the reader census, the beacon-path consumers of `u8[perlink+1]`, the fix design (PD17 + host-side), the fire matrix, honest limits |
| [TABLES.md](TABLES.md) | T1 pins/addresses, T2 the `0xF4744` store census with targets, T3 the four structures + the per-user skip, T4 the callees, T5 the beacon-path consumers of the per-link bytes, T6 the PD17 recipe + cave schedule, T7 the diff census, T8 the fire decision matrix |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the fire: the doublemac R1 line + PD17 + the arm/saved cells + the guard AP + the auth; decisive reads; rollback |
| [PD17-ROLERESTORE.recipe.json](PD17-ROLERESTORE.recipe.json) | the patch recipe (PD4 source pin, 2 segments: site 4 B + cave 36 B, sha16 + OUR bytes + capstone expect) |
| [tools/kat_pd17.py](tools/kat_pd17.py) | the device-free KAT (pins, provenance re-derive, diff census, `0xF4744` write/literal census, beacon-build/event-callback decode, cave schedule, unarmed equivalence, tamper negatives) |
| [tools/pd17_cave.py](tools/pd17_cave.py) | the cave encoder/decoder (the source of the recipe's cave bytes) |
| [evidence/kat.txt](evidence/kat.txt) | the KAT output (**106/106**) |
| [evidence/build-verify.txt](evidence/build-verify.txt) | the builder `--verify` + `--verify-manifest` output and the 37-byte diff census |
| [evidence/site-decode.txt](evidence/site-decode.txt) | the cave schedule, the `0xF4744` store/literal census, the beacon-build per-link read dump |
| [evidence/artifact-pins.txt](evidence/artifact-pins.txt) | the built artifact + manifest sha256 |

## Regenerate (host-only; `.provision-venv/bin/python`, capstone 5.0.7)

```
PY=.provision-venv/bin/python
B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
L=opensource/docs/incoming/wifi-fw-record-apply
OUT=/home/shibbityshwab/recordapply/artifacts

# 1. build (base = the PD4 artifact pin; the recipe pins its sha256)
$PY $B --build PD17 --recipe-file $L/PD17-ROLERESTORE.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin \
    --allow-other-source --deploy-name FIRMWARE.PD17.bin --out $OUT \
    --manifest-out $OUT/manifest-PD17.json

# 2. full-image verify + manifest
$PY $B --verify $OUT/FIRMWARE.PD17.bin --patch PD17 \
    --recipe-file $L/PD17-ROLERESTORE.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
$PY $B --verify-manifest $OUT/manifest-PD17.json \
    --recipe-file $L/PD17-ROLERESTORE.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source

# 3. the cave schedule/encoder + the KAT (device-free)
$PY $L/tools/pd17_cave.py                  # the cave bytes + decode
$PY $L/tools/kat_pd17.py                   # 106/106 PASS
$PY $L/tools/kat_pd17.py --decode          # = evidence/site-decode.txt
```

The KAT re-derives PD17 from the **pinned PD4 artifact** through the shared
builder (byte-identical), so the chain pinned-vendor -> PD4 -> PD17 is closed
without copying any vendor bytes.

## Provenance / policy

* Host-only static analysis + local builds; **no device contact** in this lane.
* The recipe carries **offsets, source-window sha16 and OUR patch bytes only**;
  the patched firmware and the KAT scratch live outside the repository under
  `/home/shibbityshwab/recordapply/`. `/tmp` is not used for artifacts.
* The base is the deployed PD4 research image (`cfe24bfb...`), which the KAT
  re-derives from the pinned vendor image with the sibling lane's recipe `PD4`
  (`../wifi-irq-unmask/PD4.recipe.json`); the builder is
  `../wifi-bench-tooling/tools/fw_patch_builder.py`.
* The bench data this lane reasons on are the committed fire records: the
  `wifi-fw-admit`, `wifi-beacon-chain`, `wifi-double-setmac`,
  `wifi-fw-wheel` lanes and the ledger entries `2026-11-29 13:10/14:15/14:45`
  (the record/beacon mutual exclusion) - all host-only static decode here.
* The newest dated ledger entry wins; the fire is the Lead's.
