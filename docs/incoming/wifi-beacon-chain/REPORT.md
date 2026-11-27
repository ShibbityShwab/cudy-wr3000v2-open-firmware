# REPORT - BEACON vs ADMISSION-RECORD: the set_mac worker's two branches, the SMAC chain-A encoder requirements, and PD16 (a both-path build)

**Lane:** `wifi-beacon-chain`, 2026-11-29 (repo-ledger clock; the newest dated
`mem-entries.md` entry wins). **HOST-ONLY**: static decode of the pinned local
firmware, one local patched-image build and device-free KATs. No device was
contacted, no register written, no fire. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md).

Grades: **[V]** re-derived here from the pinned image by
[tools/kat_pd16_both.py](tools/kat_pd16_both.py) (`88/88 PASS`,
[evidence/kat.txt](evidence/kat.txt)); **[V\*]** a bench datum from a committed
lane / the ledger; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph)

The set_mac worker CA `0x840B4` does **not** have a genuine "record XOR
chain-A" conflict - the two are two call sites in one function, and the
`u8[mctx+0x3E9]==2` test that selects between them is a **mode byte**, not the
admission flag: it has exactly **one** writer (the create continuation CA
`0x44C6C`, from create-body byte `[7+6]`) and **23** byte readers in the
VAP/user/beacon subsystems, including the create continuation's own mode select
(`[mctx+0x3E9]==2` -> mode 5 instead of the create type, CA `0x44C7C-0x44C84`)
and two beacon-region sites (CA `0x5FD0C` in the 0x5FC80 worker, CA `0x6057E`
in the 0x601FC worker). Our `body6=2` host byte therefore flips the whole mode,
and that - not the missing chain-A - is the plausible reason every body6=2 boot
lost the beacon. The firmware **beacon identity is the VAP object's MAC** (CA
`0xA3A9C` copies `[mctx+0x190]+0..5` into the beacon header `+4..+9`), and the
worker writes it in **both** branches (`0x840C2-0x840DC`), so the chain-A
per-chain MAC words are **not** the beacon identity; they are the SMAC device
chain's per-chain address (`chainA+idx*0x80+{0xEC,0xF0}` by CA `0xBD038`,
`{0xF4,0xF8}` by CA `0xBC830`), whose only firmware consumer is the SMAC
device chain, and the "other chain-A writer" premise is refuted: the 0x0065
VAP-start helper CA `0xBD114` is a 6-byte VAP-MAC -> `mctx+0x494` copy (CA
`0xC1E44`) and never touches the chain-A. **PD16** resolves the practical
trade-off without the mode flip: it nops the worker's `0x3E9` gate branch
(record always built), sets the record role byte to 1, and falls through into
the original chain-A branch after CA `0xF4744` - so with `vap_add_body6=0` the
mode byte stays 0 for all 23 readers (the create continuation keeps mode 2, the
beacon-region branches stay in the body6=0 configuration) while the same call
writes the admission record **and** the chain-A words (`+0xEC = 0x00000200`,
`+0xF0 = 0x68693501` for the bench MAC). The fire's one decisive question is
whether PD16, which now differs from the body6=0 boots by *only* the record and
the role, keeps the beacon: yes -> the trade-off is closed and the mode byte was
the suppressor; no -> the `0xF4744` record apply is exonerated only by the next
split, and the chain-A is exonerated because it ran on every beaconing
body6=0 boot [V\*].

---

## 1. The set_mac worker CA 0x840B4, instruction by instruction [V]

`g0 id1 key 0x0000` (payload = the 6-byte VAP MAC) dispatches (table A row 17,
key `0x0000` -> worker `0x840B5`) to CA `0x840B4`. Base-of-PD4 decode (all
sites asserted in the KAT):

```
840B4  push {r4,r5,r6,lr}; r5 = mctx; r6 = helper = u32[mctx+0x4AC]; r4 = body
840C0  cbz r2, 0x840DE                  ; no body -> skip the identity copy
840C2..840DC  copy body[0..5] -> u32[mctx+0x190] +0..5   ; THE VAP IDENTITY
840DE  r3 = u8[mctx+0x3E9]
840E2  cmp r3, #2
840E4  bne 0x8416A                      ; !=2 -> the SMAC chain-A branch
840E6..840F8  re-copy body[0..5] -> [mctx+0x190] (r4 = body, still live)
84104  r3 = 0x16; r4 = u32[mctx+0x190]
84110  bl 0xC1E0C                        ; zero the 22-byte record on the stack
84114..84138  record[0..5] = VAP MAC; 8413C u16[mctx+0x522] -> record[6..7]
84144  record[8] = 1
84116/8414A  r0 = u32[mctx+0x4B0] (per-link); cbnz -> 0x8415C; else log 0x25E, return
8415C  role = u8[per-link+1] -> record[9]; 84164 bl 0xF4744 (the record apply)
84168  b 0x84156 (return 0)
8416A  r1 = r4 (the body, 6 MAC bytes); r0 = r6 (helper); bl 0xBD038
84172  if u8[mctx+4] == 2: r1 = r4; r0 = r6; bl 0xBC830
84180  if u8[mctx+4] == 1 && u8[mctx+0x52E] == 0: bl 0xBC830
84156  movs r0,#0; pop
```

So per call the two branches are exclusive, but the reason is the mode byte -
and the **identity write is common**. CA `0xF4744` (the record apply) allocates
a 12-byte row through the bitmap allocator CA `0xB073A` into the table at CA
`0x01067260`, fills it from the 22-byte record (`+6..7` = MAC[0..1] BE, `+8` =
MAC[2..5] packed, `+4..5` = role<<1 | bit3 | u16[mctx+0x522]<<4) and adds the
per-user structure/list (CA `0x01064260`/`0x01066A60`) under a per-link lock
(CA `0xB286C`/`0xB285C`); it writes **no** chain-A register, so an ordering
argument ("chain-A before/after the record") has no mechanism - the chain-A
callees read only the helper, the MAC bytes and the band object [V].

## 2. The SMAC chain-A encoder requirements [V]

Both encoders take `(r0 = helper = u32[mctx+0x4AC], r1 = a 6-byte MAC buffer)`
and write the SMAC device chain A of the band the helper selects:

| writer | gates | chain base | stores |
| --- | --- | --- | --- |
| CA `0xBD038` | helper != 0; `u8[helper+3] != 5`; `u8[helper+2] <= 0xF`; CA `0xF4F48(u8[helper], u8[helper+1])` -> band object != 0 | `u32[bandobj+0x2A0]` (band0 CA `0x40042000`, band1 `0x40062000`) | `[chain + idx*0x80 + 0xEC]` = `rev16(u16(mac[0..1]))`; `[..+0xF0]` = `rev16(u16(mac[2..3]))<<16 \| mac[4]<<8 \| mac[5]` with `idx = u8[helper+2]` |
| CA `0xBC830` | same gates | same | the same two encodings at `+0xF4` / `+0xF8` |

For the bench AP MAC `02:00:68:69:35:01` the values are `+0xEC = 0x00000200`
and `+0xF0 = 0x68693501` (asserted by the KAT). **Requirements for a chain-A
write to land from the set_mac message: just the 6-byte body and a live
mctx/helper**; no per-link, no gate3e9, no VAP-start precondition. The chain-A
encoder is also called from six other sites (CA `0x044988`, `0x04516A`,
`0x05E1C6`, `0x05E244`, `0x06483C` for `0xBD038`; `0x05E2CA`, `0x062F5A`,
`0x093A6E` for `0xBC830`), all VAP/user MAC-update helpers - so "the set_mac
branch is the only chain-A writer" is false in the image as a whole; it is the
only one our 0x0000 message reaches [V, call-site census in the KAT].

## 3. The 0x0065 VAP-start is not a substitute chain-A writer [V]

The 0x0065 worker CA `0x46394` calls CA `0xBD114(ctx, u32(ctx+0x190))` at
`0x46414`. CA `0xBD114` is:

```
BD114  push {r3,lr}; r2 = r1
BD116  if (!ctx || !vap) return 0x8B2D
BD11C  r3 = 6; r0 = ctx + 0x494; r1 = 6; bl 0xC1E44   ; memcpy(ctx+0x494, vap, 6)
```

i.e. the **VAP-MAC -> `mctx+0x494`** record copy; its body contains no call to
`0xBD038`/`0xBC830` (KAT check). Its five call sites are `0x46414` (the 0x0065
worker), `0x5E2D8`, `0x622F2`, `0x6232A`, `0x62F50` (VAP/user state paths).
**Posting 0x0065 (as our plan does) can never write the chain-A words**, so
option (c) of the mission ("make the 0x0065's chain-A write sufficient") is not
available without its own patch; it needs no patch once the set_mac worker is
made to run both branches.

## 4. What the beacon actually consumes - and why body6=2 broke it [V + I]

1. **Beacon identity = the VAP object MAC.** CA `0xA3A9C` loads
   `u32[mctx+0x190]` and copies its 6 bytes into the beacon header `+4..+9`
   (KAT-asserted). That write happens in **both** set_mac branches, and the
   0x0065 helper copies the same bytes to `mctx+0x494`. The chain-A per-chain
   words are therefore not the beacon's identity; they are the SMAC device
   chain's per-chain address (the device-side RX/address chain that Case C was
   about, [`../wifi-mgmt-carrier/REPORT.md`](../wifi-mgmt-carrier/REPORT.md)).
2. **The beacon cadence uses only `chainA+0xE4/+0xE8`** - the mask/ack and
   status words of the same window (`../wifi-beacon-driver-id/REPORT.md` sec
   3.2: the common-timer ISR CA `0xAEB80` reads `[obj+0x2A0]+0xE8` and acks
   `+0xE4`); the per-chain MAC words `+0xEC..+0xF8` are not read by any decoded
   beacon path, and the window base itself is boot-written (CA `0xD1B68`)
   regardless of key 0x0000.
3. **`u8[mctx+0x3E9]` is a mode selector.** One writer (the create
   continuation CA `0x44C6C`, source = create-body byte `[7+6]`; writer census
   KAT-asserted = exactly `0x44C6C`) and 23 byte readers
   ([evidence/field-3e9-census.txt](evidence/field-3e9-census.txt)): the create
   continuation's own mode select (`if gate==2: mode = 5 else: mode =
   body[0]`, CA `0x44C7C-0x44C84`), the second admission-record build
   (CA `0x4481A`, inside the key-0x0066 worker), the country worker
   (CA `0x45D4A`/`0x45FE6`), and - the point here - the AP-path workers
   CA `0x5FD0C` (in CA `0x5FC80`) and CA `0x6057E` (in CA `0x601FC`). The
   first one is **on our own plan's path**: the R1 line posts
   `vap_state_syn=1` (key 0x0073, state 1) *after* the set_mac; the 0x0073
   worker CA `0x84920` takes the `type==2 && state==1` branch
   (`0x84A04-0x84A0C`) -> `CA 0x61E14` -> `CA 0x5FC80`, which applies the
   per-link MAC (`CA 0x5E118`, the chain-A writer that reads
   `perlink+0xF4..F9`) and then tests `u8[mctx+0x3E9]` at `0x5FD0C`:
   **gate==2 runs the extra per-link block CA `0x7D718`/`0xB2168`/`0xF5C54`/
   `0x92D28` (+`0x948FE`); gate==0 skips it** (jump to `0x5FD50`). With
   `body6=2` that block runs and the create continuation runs mode 5 instead
   of mode 2, i.e. the boot differs from the body6=0 boots in far more than
   the set_mac branch. **This is the standing confound of the "record boots
   have no beacon" correlation** [V census + call chain; I on causality]. The
   same `0x5FC80` call is a caution for the fire's chain-A readback: if its
   latch `u8[ctx+0x534]` is clear, CA `0x5E118` re-applies the chain-A from
   `perlink+0xF4` **after** our set_mac write, so the fire reads `+0xF0`
   after the plan and uses the `vap_set_mac post:` `+0xEC` as the early
   datum (a split boot with `vap_state_syn=0` exists if the readback is
   ambiguous).
4. **PD14 already ran record-then-chain-A** (window 2: CA `0x84168` ->
   `0x8416A`; the fall-through passes `r4 = u32[mctx+0x190]`, whose bytes
   0..5 are the MAC, so the chain-A got exactly the right six values) and the
   beacon was still absent 2/2 [V\*]. That leaves two readings: (a) the
   chain-A is not the beacon gate (consistent with 1-2 above), or (b) the
   body6=2 **mode flip** suppresses the beacon through sites such as
   `0x5FD0C`/`0x6057E`/the mode-5 create continuation, regardless of the
   chain-A. PD16 discriminates: it produces the record + chain-A **with the
   mode byte left at 0**.

## 5. The fix: PD16 "BOTH" (firmware) and the alternatives

### 5.1 Chosen - PD16 (firmware, 3 windows, 5 changed bytes vs PD4)

| window | file | CA | base | patched | decode | effect |
| ---: | ---: | ---: | --- | --- | --- | --- |
| 1 | `0x440E4` | `0x840E4` | `41 D1` | **`00 BF`** | `bne #0x8416A` -> **`nop`** | the `0x3E9==2` test no longer skips the admission-record branch; the test instructions stay and **nothing writes the mode byte** |
| 2 | `0x4415C` | `0x8415C` | `43 78` | **`01 23`** | `ldrb r3,[r0,#1]` -> **`movs r3,#1`** | record role = 1 (AP) - the same window PD14 fired successfully (`+4..5 = 0x000B` [V\*]) |
| 3 | `0x44168` | `0x84168` | `F5 E7` | **`FF E7`** | `b #0x84156` -> **`b #0x8416A`** | after `bl 0xF4744` continue into the chain-A branch: `0xBD038(helper, VAP object)` always, `0xBC830` for type 2 - the PD14 window 2, now combined with gate3e9 = 0 |

Patched flow: identity write (common) -> record build -> `bl 0xF4744` ->
`bl 0xBD038` (chain-A `+0xEC/+0xF0`) -> `bl 0xBC830` for `u8[mctx+4]==2`
(`+0xF4/+0xF8`) -> return. Fail-closed: if `[mctx+0x4B0]` (per-link) is 0 the
existing `0x25E` path still returns without a record (and without chain-A); the
patch changes only the key-0x0000 worker, touches no other image bytes, and
leaves the entry words and the reserved exception-record area equal to the
pinned vendor image [V].

**Why not the chain-A-first reorder?** The chain-A callees read the helper, the
6 MAC bytes and the band object; CA `0xF4744` writes the admission/per-user
tables and takes a per-link lock, none of which is an input to them - ordering
cannot change the chain-A result [V]. PD14's order is already sound; the
missing variable was the mode byte, which PD16 removes.

### 5.2 Alternatives considered

* **(d) Host-message only: two set_mac posts with a mode-byte poke.** Keep
  `vap_add_body6=0`; post key 0x0000 once (the `!=2` branch -> chain-A), then
  write `u8[mctx+0x3E9] = 2` from the host (FW-RAM phys = `0x40000000 + CA +
  0x6B8000`; for the historical mctx CA `0x00119758` the byte is CA
  `0x00119B41` -> phys **`0x407D1B41`**), then post key 0x0000 again (the
  record branch) - the role byte is the proven H14 RAM write
  (`0x4082CBF1`). Deterministic and no firmware change, **but the deployed
  module posts set_mac exactly once**, so this needs a driver delta (a second
  `hi5622_scan_post_vap_set_mac()` after the poke). It is the fallback if
  PD16's fire is refused or the admission apply shows a regression, and it is
  the only path that keeps gate3e9 = 0 **and** needs no flash.
* **(e) Host write of the admission table row.** Rejected for now: CA `0xF4744`
  maintains the 12-byte row at CA `0x01067260` **and** an 0x50-byte per-user
  structure at CA `0x01064260` and a list at CA `0x01066A60`, plus the
  allocator bitmap at CA `0x001ADA40` (FW-RAM). Only FW-RAM BAR0 writes
  (slot zero, role byte) are bench-proven; the PKTRAM table is host-readable
  and probably writable, but a partial host-side record would be a new
  admission mechanism with untested write-through/coherency, and the record
  would then be invisible to the firmware's own lookups. Not first.

## 6. The artifact

| item | pin |
| --- | --- |
| **PD16 firmware (fire this)** | `/home/shibbityshwab/beaconchain/artifacts/FIRMWARE.PD16.bin` **928,920 B sha256 `41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2`** |
| builder manifest | `/home/shibbityshwab/beaconchain/artifacts/manifest-PD16.json` (`verified: true`, 3 segments) |
| recipe | [PD16-BOTH.recipe.json](PD16-BOTH.recipe.json) (`hi5622-fw-patch-recipe/1`, 3 segments; source pin = PD4) |
| base | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| provenance | pinned vendor `7fc87e20...311b` -> PD4 (re-derived byte-identically, `cfe24bfb...`) -> PD16 (re-derived, `41c75484...`) [V] |
| diff | vs PD4: **5 bytes** (`0x440E4 41->00`, `0x440E5 D1->BF`, `0x4415C 43->01`, `0x4415D 78->23`, `0x44168 F5->FF`); vs vendor: PD4's 59 patch bytes + these 5 |
| untouched | file `0x00..0x07` (entry A/B) and `0x08..0x4F` (reserved exception-record area) == the pinned vendor image; length unchanged; no new code cave [V] |
| KAT | [tools/kat_pd16_both.py](tools/kat_pd16_both.py) **88/88 PASS** ([evidence/kat.txt](evidence/kat.txt)) |
| build/verify | [evidence/build-verify.txt](evidence/build-verify.txt) (builder `--verify` + `--verify-manifest` PASS) |

## 7. Prediction and the fire's decision matrix

**Prediction (PD16 + `vap_add_body6=0 vap_wait_valid=0`, one fresh boot):**
(a) the `vap_set_mac post:` line shows `gate3e9=0` (the mode byte stays 0) and
the box-side admission row read (`0x4023F260/4/8`) shows `+4..5 = 0x000B` with
MAC `00 02 01 35 69 68` at `+6..11` (the D1 module's own admission dmesg probes
are gated on `vap_wait_valid=1`, which this fire keeps 0 for timing parity with
the body6=0 controls); (b) the box-side reads show band0 chain-A
`0x403FA0EC = 0x00000200` and **`0x403FA0F0 = 0x68693501`** (and, for
`u8[mctx+4]==2`, `0x403FA0F4/0x403FA0F8` - these have read 0 in earlier boots
even when `+0xEC` was written, so a 0 at `+0xF4` is not a failure of the
branch); (c) the beacon is on air (host scan sees `cudy-ap-test-he`, BSSID
`02:00:68:69:35:01`) as on the body6=0 control boots; (d) the auth (subtype
`0x0b` + hostapd `authenticated`) becomes measurable on this boot.

| observation | verdict | next |
| --- | --- | --- |
| record + chain-A `+0xF0 = 0x68693501` + `gate3e9=0` + beacon on air | **THE TRADE-OFF IS CLOSED** - chain-A and the admission record coexist and the body6=2 mode flip was the beacon suppressor | keep PD16; next rung = the client auth on the same image (the H14 role write is no longer needed) |
| record + chain-A + `gate3e9=0`, beacon absent **2 boots** | the chain-A is exonerated (it ran on every beaconing body6=0 boot [V\*]); the suppressor is then the `0xF4744` apply or another PD16 effect | split: PD16 with the record apply skipped (keep the chain-A) vs PD16 as built; then the `0xF4744`/per-user path |
| record absent, `0x25E` skipped / bitmap 0 | the per-link was 0 at set_mac time (ordering) | post the set_mac later or add the `[mctx+0x4B0]` wait (the D1 `vap_wait_valid` pattern) |
| chain-A `+0xEC = 0x200` but `+0xF0 != 0x68693501` | the fall-through's MAC source was stale | read the VAP object (phys `0x402E8F18`, or the driver's `fw_mac` line); re-check `0xBD038`'s helper gate |
| any mask/exception/page anomaly | not a rung datum | power-cycle, record, no retry in the boot |

## 8. Honest limits

* The mode-byte causality is a static census + the PD14/body6 evidence, not a
  measurement: no boot in this notebook has read `0x5FD0C`/`0x6057E` outcomes
  or the create mode field on a body6=2 boot. PD16's fire is the discriminator.
* PD16 is a **forced** record branch for every key-0x0000 message. Our plan
  sends exactly one (the AP VAP); a later STA-mode set_mac on this image would
  also insert a role-1 record. Documented as a fail-closed acceptance for this
  bench image only.
* The role value 1 is the PD14-proven AP role; a wrong role would show as a
  different `+4..5` and can be retried with `movs r3,#2` (`02 23`).
* The chain-A `+0xF4/+0xF8` write (`0xBC830`) has read back 0 on earlier boots
  even with `+0xEC` written; the fire must read `+0xF0` (the word the 0xBD038
  path writes) and treat `+0xF4` as secondary.
* No device was contacted; the image is deployed like the other PD images
  (push + `fw_path=hi_wifi/FIRMWARE.PD16.bin`, fresh boot, RAM slot zero).

## 9. Reproduction

```
PY=.provision-venv/bin/python
B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
L=opensource/docs/incoming/wifi-beacon-chain
OUT=/home/shibbityshwab/beaconchain/artifacts

# build (base = the PD4 artifact pin; recipe pins the sha256)
$PY $B --build PD16 --recipe-file $L/PD16-BOTH.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin \
    --allow-other-source --deploy-name FIRMWARE.PD16.bin --out $OUT \
    --manifest-out $OUT/manifest-PD16.json

# full-image verify + manifest
$PY $B --verify $OUT/FIRMWARE.PD16.bin --patch PD16 \
    --recipe-file $L/PD16-BOTH.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
$PY $B --verify-manifest $OUT/manifest-PD16.json \
    --recipe-file $L/PD16-BOTH.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source

# the KAT (pins, provenance, diff census, every decode fact) + evidence dumps
$PY $L/tools/kat_pd16_both.py            # 88/88 PASS
$PY $L/tools/kat_pd16_both.py --decode   # = evidence/site-decode.txt
$PY $L/tools/kat_pd16_both.py --readers  # = evidence/field-3e9-census.txt
```
