# wifi-beacon-chain - BEACON vs ADMISSION-RECORD: the both-path firmware build (PD16)

**Lane:** `wifi-beacon-chain`, 2026-11-29 (repo-ledger clock). **HOST-ONLY**:
static decode of the pinned local firmware, one local patched-image build and
device-free KATs. No device was contacted, no register was written, nothing was
flashed. **The Lead fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md). No vendor
binary/object is tracked: the lane carries the recipe (file offsets +
source-window sha16 + OUR 2-byte patch bytes), the docs and the evidence logs.

## The one paragraph

The **BEACON vs ADMISSION-RECORD trade-off is not a firmware XOR**: the
key-0x0000 set_mac worker CA `0x840B4` builds the admission record when the
mode byte `u8[mctx+0x3E9]==2` and otherwise runs the SMAC chain-A encoder (CA
`0xBD038`/`0xBC830`), but that byte is a **mode selector** with one writer (the
create continuation CA `0x44C6C`, from create-body byte 6) and **23** byte
readers in the VAP/user/beacon subsystems - including the create continuation's
own mode select (mode 5 when 2) and two beacon-region sites (CA `0x5FD0C`,
`0x6057E`). Our `body6=2` host byte hence flips far more than the set_mac
branch, which is the plausible confound in "every body6=2 boot lost the
beacon". The chain-A words are **not** the beacon identity: the beacon's
BSSID/SA comes from the VAP object MAC (CA `0xA3A9C`), written by **both**
set_mac branches, and the "other chain-A writer" premise is refuted - the
0x0065 VAP-start helper CA `0xBD114` is a VAP-MAC -> `mctx+0x494` memcpy and
never touches the chain-A. **PD16** therefore keeps the mode byte at 0
(`vap_add_body6=0`) and forces the record branch locally (nop the `0x3E9` gate
at CA `0x840E4`), patches the record role to 1 (CA `0x8415C`) and falls through
from the record apply into the original chain-A branch (CA `0x84168` ->
`0x8416A`, the PD14 window 2): one set_mac call then writes the admission
record **and** the chain-A per-chain MAC words (`+0xEC = 0x00000200`,
`+0xF0 = 0x68693501` for the bench MAC) with the body6=0 configuration intact.
The fire decides whether the beacon comes back with the record present - the
decisive split between "the mode flip suppressed the beacon" and "the record
apply is the suppressor".

## Result status

* **PD16 artifact built, verified and KAT'd (host-only):**
  `/home/shibbityshwab/beaconchain/artifacts/FIRMWARE.PD16.bin` **928,920 B
  sha256 `41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2`**
  (PD4 + 3 windows = 5 changed bytes); builder `--verify` and
  `--verify-manifest` PASS; KAT **88/88 PASS**.
* **Not fired.** The fire is the Lead's; PASS/FAIL and the decision matrix are
  in [FIRE-RECIPE.md](FIRE-RECIPE.md) H5.

## What the decode settled

| question | answer | grade |
| --- | --- | --- |
| chain-A encoder requirements | `(r0 = u32[mctx+0x4AC] helper, r1 = 6-byte MAC)`; gates `helper!=0`, `u8[helper+3]!=5`, `u8[helper+2]<=0xF`, `0xF4F48(u8[helper],u8[helper+1])` -> band object; chain base `u32[bandobj+0x2A0]`; writes `chainA+idx*0x80+{0xEC,0xF0}` (CA `0xBD038`) and `{0xF4,0xF8}` (CA `0xBC830`) | [V] |
| beacon's dependence on the chain-A | none decoded: the beacon identity is the VAP object MAC (CA `0xA3A9C`), written in both set_mac branches; the cadence path reads only `chainA+0xE4/+0xE8` | [V] identity/readers; [I] causality |
| does the 0x0065 VAP-start write the chain-A? | **no** - CA `0xBD114` = `memcpy(mctx+0x494, VAP, 6)`; no chain-A call in its body | [V] |
| why did PD14's fall-through still have no beacon? | PD14 ran record->chain-A, but on a body6=2 boot - the mode byte was 2; the mode flip has 23 readers incl. two beacon-region sites | [V] census; [I] cause |
| can the record + chain-A coexist in one call? | **yes** - PD16 (this artifact); the ordering is irrelevant (the two callees share no state: CA `0xF4744` writes only the admission/per-user tables + lock) | [V] |

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | **the full analysis**: the worker flow, the chain-A encoder decode and encoding, the 0xBD114 correction, the beacon identity, the mode-byte reader census, the fix options (a)-(e) and why PD16, the artifact, the predictions and the limits |
| [TABLES.md](TABLES.md) | the instruction/data tables: pins, the worker flow, the chain-A registers + encodings, the 0xBD114 body, the identity consumer, the `u8[mctx+0x3E9]` field census, the fire readbacks with host phys |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | **the fire note** (inherit the bench procedure; delta = PD16 + `vap_add_body6=0 vap_wait_valid=0`): deploy, load line, ladder/slot zero/guard AP/client, the readout order, PASS matrix, rollback, abort rules |
| [PD16-BOTH.recipe.json](PD16-BOTH.recipe.json) | the machine-readable recipe (`hi5622-fw-patch-recipe/1`, 3 segments, source pin = PD4) |
| [tools/kat_pd16_both.py](tools/kat_pd16_both.py) | the KAT/verifier: pins + provenance (`vendor -> PD4 -> PD16`), diff census, every decode site, the call-site censuses, the MAC encoding; `--decode` / `--readers` evidence dumps |
| [evidence/](evidence/) | `kat.txt` (88/88), `build-verify.txt`, `site-decode.txt` (base/patched worker + the chain-A/identity decodes), `field-3e9-census.txt` (the 1 writer + 23 readers) |

## Regenerate (host-only; `.provision-venv/bin/python`)

```
PY=.provision-venv/bin/python
B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
L=opensource/docs/incoming/wifi-beacon-chain
OUT=/home/shibbityshwab/beaconchain/artifacts

$PY $B --build PD16 --recipe-file $L/PD16-BOTH.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin \
    --allow-other-source --deploy-name FIRMWARE.PD16.bin --out $OUT \
    --manifest-out $OUT/manifest-PD16.json
$PY $B --verify $OUT/FIRMWARE.PD16.bin --patch PD16 \
    --recipe-file $L/PD16-BOTH.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
$PY $B --verify-manifest $OUT/manifest-PD16.json \
    --recipe-file $L/PD16-BOTH.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
$PY $L/tools/kat_pd16_both.py            # 88/88 PASS
```

## Provenance / policy

* Host-only static analysis + one local build; **no device contact** in this
  lane.
* The recipe carries offsets, source-window sha16 and OUR patch bytes only; the
  patched image and the derived KAT evidence live outside the repository under
  `/home/shibbityshwab/beaconchain/`.
* Base = the deployed PD4 research image, re-derived byte-identically from the
  pinned vendor blob with the sibling `../wifi-irq-unmask/PD4.recipe.json` by
  the same builder (KAT check 7). Sibling decodes cited (not re-derived):
  `../wifi-beacon-driver-id` (cadence/ISR), `../wifi-fw-admit` (the admission
  record + the H14 host-role path), `../wifi-vapmac-fire` / `../wifi-vendor-cmds`
  (the key-0x0000 geometry), `../wifi-beacon-state-0065` (the 0x0065 worker),
  and the newest ledger entries (2026-11-29 10:15 - 13:10). The newest dated
  `mem-entries.md` entry wins over older claims; the fire is the Lead's.
