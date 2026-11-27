# REPORT - the F3 unicast-admission bind: decode, decision, patch, limits

**Lane:** wifi-fw-admit, 2026-11-29 (repo-ledger clock). **HOST-ONLY**: no
device was contacted; the image and the artifacts were read/built locally. The
Lead fires with [FIRE-RECIPE.md](FIRE-RECIPE.md). Grades: **[V]** = asserted
from the pinned image here (KAT 53/53 + [evidence/site-decode.txt](evidence/site-decode.txt)),
**[V\*]** = Lead/bench datum from the ledger and the fire evidence,
**[I]** = inference, **[U]** = needs a device read.

> **POST-FIRE UPDATE (fire attempt 1): PD13 faulted at the AP start and is
> REJECTED.** The F3 decision and the `[vap+0x4B0]` story below are superseded
> by [ORDERING-ANALYSIS.md](ORDERING-ANALYSIS.md) and TABLES T8: the field is
> the module-context per-link pointer (`[mctx+0x4B0]`, live `0x00174BF0`), the
> set_mac gate passes, and the next fire uses the revert artifact
> `FIRMWARE.PD13R.bin` (= the PD4 image) with a read-only probe pack.

## 0. The answer

The create worker's `[vap+0x4B0]` store at CA `0x44BBC` is reachable only
through a two-step gate: G-c (`0x44B74 cbz r0, 0x44B7E`, the band-object
lookup CA `0xA4FC8`) and G-d (`0x44B7C cbnz r3, 0x44BBC`, the published word
`u32[bandobj+0x1A00]`). **The G-d taken target is the store block itself**;
its fall-through is the `0x2CC` error/log path - so the inherited "make the
cbnz fall through" idea would never reach the store. The correct minimal F3
patch is therefore **two windows**: `cbnz r3, 0x44BBC` -> `b 0x44BBC` (2 B)
and `str.w r3, [r4, #0x4B0]` -> `str.w r0, [r4, #0x4B0]` (4 B window, one
byte changes). The result, **PD13**, is the deployed PD4 artifact with **3
changed bytes**, unchanged length (928,920 B), untouched image header/entry
words and reserved exception-record area, builder **full-image verify PASS**,
manifest **PASS**, KAT **53/53**. With PD13, whenever the band-object lookup
succeeds `[vap+0x4B0] = bandobj` (CA `0x15CA08`, nonzero), so the `g0 id1 key
0x0000` set_mac worker passes its `0x8414A` gate and CA `0xF4744` writes the
**12-byte unicast-admission record** (role byte `[[vap+0x4B0]+1]` =
`[bandobj+1]`); the MAC then has the address entry that admits the client's
unicast auth (the Case-C door). The fire decides: the record
`00 02 01 35 69 68` at `0x4023F260 + 6..11`, the auth delivered (subtype
`0x0b`), hostapd answering.

**Honest limit, stated up front:** the decode does **not** confirm the 08:10
ledger reading "G-a/G-b/G-c block the record". G-a cannot block (all create
types converge to the shared block), G-b is log-only, and the C-2 fire
measured both published words nonzero - so on that boot G-c and G-d should
have passed and the bind should already have stored `0x174BF0`. PD13 changes
the **stored value** and the **role-byte source**; it cannot repair a G-c
failure or a refused create helper. The fire's firmware-log read
(`0x1F9` vs `0x2CC` vs `0x25E`-only) is what separates those branches; PD13 is
the decisive experiment the lane selected, not a proven fix for every Case-C
sub-branch (§5).

## 1. Inputs and what was given vs decoded here

Given by the lane and the Lead [V\*]:

* the unicast auth is dropped by the MAC before the RX counters (Case C:
  counters do not move; PD11 witnesses 0; chain-A words intact);
* the 12-byte MAC admission table at host phys `0x4023F260` is empty;
* the set_mac worker CA `0x840B4` writes the record through CA `0xF4744` only
  when `[vap+0x4B0] != 0`, else logs fw error `0x25E` and returns;
* the create worker is the H2D `g0 id1 key 0x0064` worker CA `0x449E4`, whose
  AP branch stores `[vap+0x4B0] = u32[bandobj+0x1A00]` at CA `0x44BBC` behind
  G-a/G-b/G-c/G-d;
* the C-2 probe: 2.4 GHz published word `0x40816408 = 0x00174BF0` (nonzero),
  5 GHz `0x40817F70 = 0x00175A18` (nonzero), 2.4 band-VAP count
  `0x40814A18` byte2 = 1; the admission table stayed empty and the direct
  `[vap+0x4B0]` read is an out-of-window artifact (the VAP is a PKTRAM
  object; see TABLES T7.5).

Verified here by decode [V] (TABLES T2/T3, evidence/site-decode.txt):

* every instruction of the gate block CA `0x44AF2..0x44C60`, including the
  exact bytes at the two patch sites and the adjacent stores that prove
  `r0` is the band object at the store;
* the set_mac chain CA `0x84100..0x84168` (the `0x4B0` load, the `0x25E` skip
  path, the role-byte `[r0+1]`, the `0xF4744` call);
* the fall-through of the G-d branch is `0x44B7E mov.w r1, #0x2CC` (the error
  path), and the post-store re-check at CA `0x44C34` re-reads the published
  word before the success continuation;
* the 3-byte diff census and the untouched image areas.

## 2. The decode of CA `0x44B70-0x44BD0` (and the enclosing block)

Numbers: image CA = file + `0x40000`; firmware-RAM phys = `0x406B8000` + CA;
PKTRAM phys = `0x40000000 + 0x1D8000 + (CA - 0x01000000)`.

The create helper CA `0xFE6BC` is called at `0x44AAC`; `r0 = 0` continues at
`0x44AF2` (the create body), a nonzero `r0` logs id `0x1F9` at `0x44AC0` and
returns - **the gate block is never reached on a refused create** [V].

```
0x44B10  ldrb  r3, [r4, #4]        ; [vap+4] = the create type
0x44B16  cmp   r3, #2
0x44B3C  bne   0x44BB0             ; type != 2 -> 0x44BB0 (type 1 call; all converge 0x44B44)
0x44B3E  movs  r3, #4              ; AP-only prelude
0x44B40  strb.w r3, [r4, #0xAB8]
0x44B44  ... (sp adjust) ...
0x44B4C  ldrb  r0, [r4, #2]
0x44B4E  bl    #0xB1D90            ; G-b helper
0x44B52  cbnz  r0, 0x44B58
0x44B54  ldr   r3, [sp, #0x10]     ; G-b arg (the create helper's ctx/bank record)
0x44B56  cbnz  r3, 0x44B6C         ; G-b pass -> G-c
0x44B58  ... log id 0x2C5 ...      ; G-b fail: LOG ONLY, falls into 0x44B6C
0x44B6C  ldrb  r1, [r7, #0x12]     ; the band selector from the create body
0x44B6E  ldrb  r0, [r4, #2]
0x44B70  bl    #0xA4FC8            ; G-c: r0 = bandobj (>0 = resolved)
0x44B74  cbz   r0, 0x44B7E         ; G-c fail -> 0x2CC error path
0x44B76  add.w r1, r0, #0x1A00     ; r1 = bandobj+0x1A00 (kept for the re-check)
0x44B7A  ldr   r3, [r1]            ; G-d input = the band object's published word
0x44B7C  cbnz  r3, 0x44BBC         ; G-d pass -> THE BIND BLOCK (taken target!)
0x44B7E  mov.w r1, #0x2CC          ; G-d fail -> log 0x2CC then the error path
...
0x44BB0  cmp   r3, #1              ; the non-AP create types
0x44BB2  bne   0x44B44
0x44BB4  mov   r0, r4
0x44BB6  bl    #0x94518
0x44BBA  b     0x44B44
0x44BBC  str.w r3, [r4, #0x4B0]    ; [vap+0x4B0] = the published word
0x44BC0  ldr   r3, [sp, #0x10]
0x44BC2  str.w r0, [r4, #0x4B8]    ; [vap+0x4B8] = bandobj  (r0 is still bandobj)
0x44BC6  str.w r3, [r4, #0x4B4]    ; [vap+0x4B4] = [sp+0x10]
0x44BCA  ldr.w r3, [r4, #0x190]    ; the VAP identity buffer
0x44BCE  cbz   r3, 0x44BF8
0x44BD0  ldrb  r2, [r0, #0x1E] ... ; copy 6 B bandobj+0x1E..0x23 into [vap+0x190]
0x44BF8  ldrb  r3, [r0, #0x12]     ; the band-VAP list count (append below)
...
0x44C34  ldr.w sb, [r1]            ; POST-STORE re-check: the published word again
0x44C38  cmp.w sb, #0
0x44C3C  bne   0x44C60             ; nonzero -> the success continuation
0x44C3E  ... log 0x235 ; log 0x2E4 ; b 0x44B8A  ; zero -> the error return
0x44C60  ... success continuation (uses sb; 0x44CA8 ldrb r3,[sb,#0x14C]) ...
```

Three facts drive the patch design [V]:

1. **The G-d branch's taken target is the store block; the fall-through is
   the error path.** "Patch the cbnz so it always falls through" (the
   inherited F3 note) would send the create into the `0x2CC` log/return and
   never store anything. The correct neutralization is an unconditional
   `b 0x44BBC`.
2. **`r0` is the band object at the store.** `0x44B74` tests the `0xA4FC8`
   return; `0x44B76` adds the published-word offset to it; the only
   intervening instruction is the `ldr r3,[r1]`; and the adjacent
   `0x44BC2` already stores the same `r0` to `[vap+0x4B8]`. So `str r0` after
   the branch is the band object by construction, not by guess.
3. **The bind block is shared by all create types.** The AP-only part is the
   prelude `0x44B3E-0x44B43`; `0x44B3C bne 0x44BB0` routes every other type
   through `0x44BB0` into `0x44B44`. The inherited "AP branch" wording
   describes the type-2 prelude, not the gate/store block. PD13 therefore
   affects any VAP create that reaches the block with a resolved band object
   (TABLES T7.2).

## 3. The patch decision

**Chosen: two windows (gate + store).**

| option | bytes | effect | verdict |
| --- | ---: | --- | --- |
| (a) store-only `str.w r3 -> r0` | 1 changed byte | stores bandobj only if G-d already passes | insufficient by the mission's own Note: it does not ensure the store executes when G-d fails; on the C-2 boot it only changes a nonzero value to another nonzero value |
| (b) `b 0x44BBC` + store `r0` | 3 changed bytes | the bind executes whenever G-c resolved the band object, and stores `bandobj` | **chosen** - it covers both the G-d-pass and G-d-fail boot states; on a G-d-pass boot (b) is byte-behaviour-identical to (a)+vendor gate, on a G-d-fail boot (b) is the only variant that can put a nonzero `[vap+0x4B0]` in place |
| NOP the cbnz | 2 B | falls into the `0x2CC` error path - never stores | **wrong** [V] |
| force the post-store re-check (`0x44C34`) | +2 B | would run the success continuation with a zero published word, then `0x44CA8 ldrb r3,[sb,#0x14C]` dereferences 0 | **unsafe** [V]; not done |
| patch the create helper / G-c | - | repairs branches PD13 cannot see | out of scope by design (fail-closed) |

Fail-closed boundaries kept by PD13 [V]:

* **G-c** (`0x44B74 cbz r0, 0x44B7E`): no band object -> no bind, error path;
* the create helper refusal (`0x44AB2` -> `0x1F9`) is untouched;
* the post-store published-word re-check (`0x44C34`) is untouched, so on a
  G-d-fail (previously erroring) boot the create still errors at the same
  place - after the forced bind, not before;
* all instructions outside the two windows are byte-identical to the PD4
  base (3-byte diff census).

The recipe (TABLES T3 / [PD13-ADMIT.recipe.json](PD13-ADMIT.recipe.json):
source = the PD4 artifact pin `cfe24bfb...`, windows file `0x4B7C` len 2
sha16 `8d9589d6812da51a` -> `1ee0` (`b #0x44bbc`) and file `0x4BBC` len 4
sha16 `6a26c042468fc69b` -> `c4f8b004` (`str.w r0, [r4, #0x4b0]`), with the
capstone `expect` strings enforced by the builder).

## 4. The effect chain

1. The create worker runs; G-c resolves `bandobj`; PD13 takes the branch
   unconditionally and stores **`[vap+0x4B0] = bandobj`** (2.4 GHz:
   `0x0015CA08`), non-zero. `[vap+0x4B8]`/`[vap+0x4B4]`/the identity copy/the
   list append are unchanged.
2. The set_mac worker CA `0x840B4` loads `[vap+0x4B0]` (`0x84116`), passes
   `0x8414A`, takes the role byte `[[vap+0x4B0]+1]` = `u8[bandobj+1]` and
   calls CA `0xF4744`, which allocates a slot and writes the 12-byte record
   into the MAC address table at PKTRAM phys **`0x4023F260`** (TABLES T4).
3. The record's `+6..11` are `00 02 01 35 69 68` for the bench MAC
   `02:00:68:69:35:01`; `+4..5` carry the role in bits1-2, bit3 = the VAP
   marker and `u16[vap+0x522] & 0xFFF` above.
4. The MAC now has the unicast address entry, so the client's auth can reach
   the firmware RX path (the Case-C gate). The role byte source moved from
   the published per-link context (`u8[0x4082CBF1]`) to the band object
   (`u8[0x40814A09]`) - the fire reads both (TABLES T5 rows 3/4/6) [V -> U].

## 5. Honest limits (read before firing)

* **PD13 does not prove the Case-C root cause; it is the decisive
  experiment.** The bind-run question is separate: if the create worker's
  helper refused (`0x1F9`) or G-c failed (`0x2CC`), PD13 never executes and
  the fire will show an empty table plus that log id. The fire's log-ring
  read is the discriminator (TABLES T5 row 11 / T6).
* **The C-2 boot is inconsistent with a G-d failure.** Both published words
  were nonzero, so on that boot the bind should have run and stored
  `0x174BF0`. If it did, the missing record is downstream of `[vap+0x4B0]`
  (the set_mac message's VAP identity or the `0xF4744` write), and PD13's
  value change (plus the role-byte change) is the experiment that tests
  whether the *value* `/ [bandobj+1]` role matters. The fire separates this
  from the bind-run branch.
* **The role byte under PD13 is `u8[bandobj+1]`**, statically unknown. If it
  is 0, the record still exists but with role bits 0 (TABLES T6 row 6); the
  fire reads the record's `+4..5` and both role bytes.
* **The 2.4 GHz / 5 GHz published-slot address correction** (5 GHz band object
  CA `0x15E570`, slot `0x40817F70`) is arithmetic + the C-2 read; it is
  recorded in TABLES T7.4 so the next probe pack is consistent.
* No device contact, no register write, no flash, no module rebuild. The
  module stays the F1-closed combined artifact; only the firmware image
  changes.

## 6. Verification performed (host-only, device-free)

| check | result |
| --- | --- |
| pins: pinned vendor image, PD4 base, PD13 artifact, twin | **PASS** (`7fc87e20...`, `cfe24bfb...`, `d08d8c5e...`; twin identical) |
| provenance: PD4 artifact == recipe `PD4` applied to the pinned vendor blob | **PASS** (byte-identical, 2 windows) |
| provenance: PD13 == PD4 artifact + recipe `PD13` (2 windows) | **PASS** (byte-identical) |
| diff census | **PASS**: exactly 3 bytes differ (`0x4B7C f3->1e`, `0x4B7D b9->e0`, `0x4BBF 34->04`); length 928,920 B unchanged |
| untouched areas | **PASS**: entry words `0x00..0x07` and reserved exception-record area `0x08..0x4F` == pinned vendor (RAZ); PD4 windows `0x7610`/`0x916A`/`0xC8240` unchanged |
| capstone decode of the sites | **PASS**: base `cbnz r3, #0x44bbc` / `str.w r3, [r4, #0x4b0]`; patched `b #0x44bbc` / `str.w r0, [r4, #0x4b0]`; the branch target == the store's CA; the fall-through == the `0x2CC` log path; the `0x44BC2` store proves `r0` = bandobj |
| set_mac chain bytes | **PASS**: `0x84116 ldr.w r0,[r5,#0x4b0]`; `0x8414A cbnz r0` / skip logs `0x25E`; `0x8415C` role byte `[r0+1]` -> `[sp+9]`; `0x84164 bl 0xF4744`; identical to PD4 |
| builder full-image verify (`--verify`) | **PASS** (`d08d8c5e...`, 928,920 B) |
| builder manifest (`--verify-manifest`) | **PASS** (1 build, 0 failures) |
| manifest content | **PASS**: source = PD4 pin; out sha/len pin the artifact; segments = the two F3 windows; `validate_patched_fw` = `patched-verified` |
| tamper negatives | **PASS**: one flipped byte, gate reverted, store reverted, short image, wrong source pin, stale window sha16, entry-word window, exception-record crossing, store-only/gate-only variants, manifest sha tamper, output inside the repo - all **refused** with the expected codes |
| KAT total | **53/53 PASS** (`evidence/kat.txt`) |

## 7. Files and reproduction

* [PD13-ADMIT.recipe.json](PD13-ADMIT.recipe.json) - the recipe;
  [FIRE-RECIPE.md](FIRE-RECIPE.md) - the fire; [TABLES.md](TABLES.md) - pins,
  decode, effect, reads, matrix, corrections.
* Artifacts (outside the repo): `/home/shibbityshwab/admitpatch/FIRMWARE.PD13ADMIT.bin`,
  `.../FIRMWARE.PD13-ADMIT.bin`, `.../manifest.json`; the KAT tool is
  `/home/shibbityshwab/admitpatch/tools/kat_pd13_admit.py`.
* Commands: [README.md](README.md) "Regenerate"; the decode log is
  [evidence/site-decode.txt](evidence/site-decode.txt).

## 8. Provenance / policy

* The vendor image's offsets/hashes, OUR patch bytes and derived values only -
  no vendor blob/object is committed (the only image bytes in tracked text are
  the two patch-site source windows and the 3 changed bytes in the decode log);
  the patched firmware and the local KAT stay under
  `/home/shibbityshwab/admitpatch/` (never `/tmp`, never the repo).
* The create-worker/key mapping is the sibling lanes' decode
  (`../wifi-h2d-send/REPORT.md` key table; `../wifi-ctx-create/REPORT.md`;
  `../wifi-boot-gate/REPORT.md` E11) - cited, not re-derived. The Case-C chain
  is the Lead's bench record + `../wifi-mgmt-carrier/` sec 3e / T10 / T11 /
  `evidence/AUTH-RX-DECODE.txt` sec 9. The newest dated `mem-entries.md`
  entries (2026-11-29 07:50 and 08:10) win over older claims; where this lane's
  decode differs from that ledger entry it is stated explicitly (TABLES T7).
