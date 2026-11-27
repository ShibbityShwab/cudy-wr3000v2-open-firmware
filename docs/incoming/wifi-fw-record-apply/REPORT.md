# REPORT - the CA 0xF4744 decode: the record apply writes admission-private state only; the beacon-path suppressor is the record route's per-link role byte; the fix (PD17 arm-gated restore + host-side deltas)

**Lane:** `wifi-fw-record-apply`, 2026-11-30 (repo-ledger clock; the newest
dated `mem-entries.md` entry wins - `2026-11-29 14:45`, the final discriminator).
**HOST-ONLY**: static decode of the pinned local firmware, one local patched-image
build, device-free KATs. No device was contacted, no register written, no fire.
**The Lead fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md).

Grades: **[V]** re-derived here from the pinned image by
[tools/kat_pd17.py](tools/kat_pd17.py) (`106/106 PASS`,
[evidence/kat.txt](evidence/kat.txt)); **[V\*]** a bench datum from a committed
lane / the ledger; **[I]** inference; **[U]** needs a device read.

---

## 0. THE ANSWER (one paragraph)

The mission's premise - "the admission-record apply CA `0xF4744` suppresses the
beacon through the writes it performs" - is **not supported by the image**:
`0xF4744`'s complete, linear-decoded write set is the 12-byte admission row at
PKTRAM CA `0x01067260`, the hash-chain link at CA `0x01066A60`, one allocator
bit at FW-RAM CA `0x001ADA40`, and a balanced per-link mutex/HW-semaphore
acquire+release (CA `0xB286C`/`0xB285C`); the 0x50-byte per-user record at
CA `0x01064260` is behind `record[8]==0` and our path (`record[8]=1` at CA
`0x84144`) never executes those stores. **No store and no literal in `0xF4744`
reaches the wheel, the per-band state (`bandobj+0x14D0`), the TBTT program
words, the per-VAP table CA `0x00416480`, the data path, the mctx, the band
object or any MAC TX/enable/arm register** ([V]: the store census + literal set,
[TABLES](TABLES.md) T2/T3), and the admission database has no beacon-path
reader at all - only the admission subsystem itself and the MAC RX address
lookup consume it. What the failing boots *did* change for the beacon path is
outside the apply: to make the record's role bits nonzero the route writes the
per-link role byte **`u8[perlink+1]=1`** (FW-RAM host phys `0x4082CBF1`,
per-link CA `0x174BF0`), and that exact byte is read by the beacon build itself
(CA `0xA3AC2` loads the published per-link, CA `0xA3B8C` reads
`u8[perlink+1]`, CA `0xA3BA4/0xA3BA8` index the FW-RAM per-VAP table
`0x00416480 + 0x118*u8[perlink+1]` and stamp `+0x116` with the per-band TBTT
value) and by the data-path event callbacks as the per-VAP/per-user index pair
(`0xFC0*[perlink+0] + 0x7E0*[perlink+1]` off CA `0x00173800`). Every beaconing
`body6=0` boot had that byte at **0**; the record route leaves it at **1** for
the rest of the boot (the doublemac module restores only the mode byte
`mctx+0x3E9`). The fix therefore needs no change to the record apply: **PD17**
is an arm-gated cave at CA `0x1083A0` that replaces the apply's call site CA
`0x84164`; unarmed it calls `0xF4744` with the vendor's own arguments and
returns to CA `0x84168` (behaviour-identical -> the boot cannot change), armed
it restores `u8[perlink+1]` from a host-written cell **after the apply, in the
same worker call**, so the same boot keeps the row `+4..5 = 0x000B` (role 1) and
the body6=0 per-link the beacon build expects. The preferred zero-firmware
deltas are host-side (sec 7): drop the role write (record role 0), or restore
the byte from the driver right after the record readback - and a one-write shell
restore that tests the mechanism today with the existing module.

---

## 1. Method

* Decode the pinned PD4 image (CA = file offset + 0x40000) with capstone 5.0.7;
  the apply CA `0xF4744` is decoded linearly from its entry to its epilogue
  (the function ends at CA `0xF48A4` `b 0xF4846`); call/literal/reader censuses
  use a 2-byte resync sweep over the whole image.
* Every fact below is asserted by the device-free KAT (106 checks), including
  the full store census, the literal set and the tamper negatives.
* The build is the shared `../wifi-bench-tooling/tools/fw_patch_builder.py` on
  the PD4 artifact pin; the KAT re-derives PD17 byte-identically.

## 2. The apply CA 0xF4744, instruction by instruction [V]

Called from the `g0 id1 key 0x0000` set_mac worker CA `0x840B4` at CA `0x84164`
with `r0 = u32[mctx+0x4B0]` (**the per-link**, CA `0x174BF0`) and `r1 = sp`
(the 22-byte record built at CA `0x84104-0x84160`). The worker reaches this call
only from the `u8[mctx+0x3E9]==2` branch (CA `0x840E4 bne 0x8416A` skips it);
after the call it returns 0 (CA `0x84168 b 0x84156`). The only other caller is
CA `0x989F4` - the station/user record path, which sets `record[8]=0`.

```
F4744  push {r4-r8,sb,sl,fp,lr}; sub sp,#0x14
F4752  sl = r0 (per-link), r4 = r1 (record); r6 = sp+0xC; *r6 = 0
F475A  r0 = literal 0x001ADA40 (bitmap); r1 = 0x10 (bytes = 128 slots)
F475C  bl 0xB073A          ; alloc: first zero bit -> [r6] = slot, r0 = 0/0x8B2D
F4760  bne 0xF4846          ; allocator failure -> log 0x1F7 (0x8B2D path is CA 0xB073A's own log)
F4764  ; row build: row = table(0x01067260) + 12*slot
F4764  r8 = MAC[0] | MAC[1]<<8            (rev16 of u16 MAC[0..1] -> BE)
F4770  r7 = rev16(u16 record[2..3])<<8 | MAC[4] | MAC[5]<<16   (MAC[2..5] rev16-pair)
F478C  row[+6..7] = r8 ; row[+8..11] = r7
F4792  row[+4] bit1-2 = record[9] (role); F47A0 row[+4] bit3 = record[8] (=1 marker)
F47A6  row[+4..5] bits4-15 = u16(record[6..7]) & 0xFFF (the "user index" field)
F47B4  if record[8] == 0:                    <-- NOT our path (record[8]=1)
         per-user 0x50*idx at 0x01064260: memset, MAC, flags (CA 0xC1E0C)
F482A  r0 = record; bl 0xB0786               ; hash = (sum MAC[0..5]) & 0x1FF
F4832  if hash >= 0x200 -> log 0x1F7, return
F484C  walk heads[hash] (0x01066A60) to the tail (max 16 -> log 0x206)
F486C  bl 0xB286C(sl, &slot)                 ; per-link mutex + HW semaphore 0x40101924
F4882  row = table + 12*slot; *tail = row; row[0] = old head
F4894  row[+4] bit0 = 1 (in use)
F489E  bl 0xB285C(sl)                        ; release (write 0 to 0x40101924 + mutex)
F48A4  return 0
```

The record fields read: `[0..5]` MAC, `[6..7]` u16 (user index), `[8]` marker,
`[9]` role, `[0xA..0x15]` (zero on the set_mac path, used by the user record
path). The apply never writes the record (it is a `const` input).

## 3. The write census and why no beacon machinery is involved [V]

**The complete set of writes on our path** is [TABLES](TABLES.md) T2: 7
row/chain stores (`row+4`, `row+4..5`, `row+4` bit0, `row+6..7`, `row+8..11`,
`row[0]`, `heads[hash]`), one stack slot, one bitmap bit (via CA `0xB073A` ->
CA `0xC1F50`, a plain bit-set at CA `0x001ADA40`), and the per-link mutex pair.
The per-user block (CA `0x01064260`) is **not written** because the set_mac
record sets `record[8]=1` (CA `0x84144/0x84146`) and CA `0xF47B8` branches over
it; the memset/field stores at `0xF47CA-0xF4828` belong to the station-record
caller only.

**The data-structure reader census** shows the structures are private to the
admission subsystem:
* table CA `0x01067260`: only CA `0xF4772` (apply) and CA `0xB2BAA` (delete);
* heads CA `0x01066A60`: CA `0xF484C` (apply), CA `0xB2B4A` (find), CA `0x82C36`
  (the MAC RX admission lookup - `0xB0786` hash, heads walk, `[row+6]`/`[row+8]`
  compare), CA `0xD3C64` (boot init);
* bitmap CA `0x001ADA40`: CA `0xF475A` (alloc), CA `0xB2BB6` (free);
* per-user CA `0x01064260`: only the admission subsystem (apply / user add
  CA `0xB2A34` / lookup) - and the beacon build's own table CA `0x00416480` is
  a *different* structure.

**The apply's literal set is exactly** `{0x001ADA40 bitmap, 0x01067260 table,
0x01064260 per-user, 0x01066A60 heads, two log tags}` [V, KAT]. It contains
none of: the wheel object CA `0x00117C00` / wheel head CA `0x00117FD8`, the
band objects CA `0x0015CA08`/`0x0015E570`, the per-band state
`bandobj+0x14D0`, the per-link CA `0x00174BF0` (which arrives as an argument,
never as a literal), the per-VAP table CA `0x00416480`, the data-path base
CA `0x00173800`, the mctx CA `0x00119758`, or any of the MAC enable/arm
registers (`0x40108214`, `0x40114500`, `0x4010C220`, `0x4011080C`). The only
device access is the semaphore pair inside CA `0xB286C`/`0xB285C`
(`0x40101920/24/28`), taken and released within the call.

**Conclusion:** there is no write in CA `0xF4744` that can suppress the beacon's
emission machinery. The prior "record apply = suppressor" conclusion is a
correlation; the decode below identifies the real beacon-path delta.

## 4. The ordering question (Q2) [V]

The `==2` branch skips the SMAC chain-A encoders CA `0xBD038`/`0xBC830` [V].
That is **not** a mechanism for the beacon for two reasons: (a) the beacon
identity is the VAP object MAC (CA `0xA3A9C` copies `u32[mctx+0x190]+0..5` into
the frame `+4..+9`), and the set_mac worker writes that identity in **both**
branches (CA `0x840C2-0x840DC` before the test, re-copied CA `0x840E6-0x84102`
inside the record branch); (b) the chain-A per-chain MAC words are the SMAC
device chain's address, not read by the beacon build or the cadence (the
cadence uses `chainA+0xE4/+0xE8`; the host wrote the band-0 chain-A words on
the failing boots and the beacon was still absent [V\*], ledger 14:15). The
`0xF4744` call itself takes no chain-A register. So the ordering is exonerated;
the remaining deltas of the record route are enumerated in sec 5.

## 5. The deltas the record route actually makes to the beacon path [V decode + V\* bench]

| # | delta | beacon-path visibility | status |
| ---: | --- | --- | --- |
| 1 | the admission row/chain/bitmap written (CA `0xF4744`) | none: the structures have no beacon reader (sec 3) | **exonerated by the decode** |
| 2 | the `==2` branch skips the chain-A | none: the beacon identity is the VAP MAC; the chain-A words are not a beacon input (sec 4) | **exonerated** |
| 3 | the mode byte `u8[mctx+0x3E9]=2` window | 23 byte readers incl. beacon-region CA `0x5FD0C`/`0x6057E`, but the module restores it to 0 before the later plan steps; the readers run at AP start (after the restore) | **transient; restored** - keep as a control variable |
| 4 | **the host role write `u8[perlink+1]=1`** | **read by the beacon build itself** (CA `0xA3AC2` -> `0xA3B8C` -> `0xA3BA8`, the per-VAP table `0x00416480` index and `+0x116` stamp) and by the data-path event callbacks as a per-VAP/per-user index (CA `0x74604/0x746C0`, base `0x00173800`) and the VAP teardown CA `0x5E958` | **the prime suppressor candidate**: persistent for the rest of the boot, present in every failing boot, absent in every beaconing boot |
| 5 | the extra H2D frame / plan geometry of the double set_mac | the plan completed (the dmesg contract lines 1-11 [V\*]); no code reads the plan order | no mechanism found; a control |

**The per-link byte is the one thing on the beacon build's own execution path.**
The beacon build reads it on *every* interval (`0xA3B8C`), so the failing boots
differ from the beaconing ones at the exact instruction that stamps the per-VAP
state before the frame is built (CA `0xA3A00`) and submitted (CA `0xA6F14`).
With the byte at 1 the stamp goes to `0x416480+0x118` (entry 1); with 0 (every
beaconing boot) it goes to entry 0. The record keeps its role bits either way:
they are copied into the row at apply time (CA `0xF4792-0xF47B2`) and the
worker does not re-read the byte afterwards [V: the only perlink[1] read in the
worker is CA `0x8415C`].

**[I on causality]** the mechanism is a static decode + the boot census
(record boots had the byte 1, beaconing boots 0); it is not yet a measured
delta. The fire matrix (sec 8) makes it a one-boot measurement.

## 6. The fix: PD17, an arm-gated restore cave (built) [V]

Design goal: keep the record apply (and the record's role bits) **and**
re-establish the per-link byte the beacon build expects, with **zero boot risk**
(the earlier create/set_mac patches PD13/PD15/PD16 broke the boot because the
boot's create/set_mac path runs the patched code). The PD11/PD5C pattern is
used: a host-written magic byte arms the change; unarmed the image is
behaviour-identical.

* **S1** CA `0x84164`: the vendor `bl 0xF4744` (record apply) -> `bl 0x1083A0`.
  This site is reached only from the worker's `==2` record branch.
* **S2** CA `0x1083A0` (36 B in the PD4 zero static-data gap): unarmed
  (`u8[0x1083E0] != 0x5A`) it executes `push {r4,lr}; mov r4,r5; bl 0xF4744;
  pop {r4,pc}` - the vendor call with the vendor's own `r0`/`r1` and the vendor
  return address CA `0x84168`; armed it also does
  `r0 = u32[r4+0x4B0]; r1 = u8[0x1083E4]; u8[r0+1] = r1` - the restore, in the
  same worker call, immediately after the apply.
* Host cells (zero in the image): arm CA `0x1083E0` = host phys
  **`0x407C03E0`** (`0x5A`), saved CA `0x1083E4` = host phys **`0x407C03E4`**
  (the pre-route `u8[0x4082CBF1]`, expected 0).

The artifact: `/home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin`
**928,920 B sha256 `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9`**,
37 changed bytes vs PD4 (3 in S1 + 34 in S2), builder verify + manifest verify
PASS, KAT 106/106. The recipe is [PD17-ROLERESTORE.recipe.json](PD17-ROLERESTORE.recipe.json);
the cave encoder [tools/pd17_cave.py](tools/pd17_cave.py).

**Boot safety, stated precisely:** the pin-verified facts are that S1 is reached
only from the record branch; that the unarmed cave calls the same function with
the same arguments, returns to the same address, writes only the stack, and
that the next vendor instruction does not depend on the cave's flags; that the
cave and cells are in a region with no literal/branch/ADR reference in the
vendor image or PD4; and that the cells are zero in the built image (so the
unarmed state is the power-on state). The cave is armed only after the boot
golden gate, never during the boot.

**Coexistence:** the cave sits in the same zero gap as the PD11/PD9 artifacts
but at disjoint offsets (PD4 stub `0x108240..0x10827F`, PD11 cave/counters/arm
`0x1082C0..0x108391`, PD9 counters `0x108318..0x10831F`, PD17 `0x1083A0..0x1083E7`),
so PD17 can be combined with them in one image by a future recipe chain
(separate windows, no overlap).

## 7. The preferred host-side compensation (no firmware risk) [I, with exact writes]

The mission prefers host-side. Three variants, in order of effort:

**(H1) Drop the role write - the cheapest discriminator and possibly the final
fix.** The record's role bits are only a nicety inferred for the RX admission
(the PD14 hypothesis, never validated for the auth: every role-1 boot lacked a
beacon and every role-0 record boot was never auth-tested [V\*]). With the
doublemac route and **no** `0x4082CBF0` write the record is applied with role 0
(row `+4..5 = 0x0009`), the per-link byte stays 0, and the beacon should behave
exactly like the body6=0 controls. No build, no restore. Run C1 (sec 8); if the
beacon returns, the record/beacon coexistence is already solved and the role
question moves to the auth rung (where the correct role can be decided against
the RX consumer instead of inside the beacon's per-link).

**(H2) Restore the byte from the driver after the record readback.** In the
doublemac tree's `set_mac_twice` restore step (which already writes
`u8[mctx+0x3E9]=0` after the record is observed), add a saved-value RMW of
`u8[perlink+1]`: `perlink = fw_ram_read32(mctx+0x4B0)`; the byte host phys is
`perlink + 0x406B8000 + 1`; save the byte before the second post, restore it
after the record readback. Then the H3b shell role write is unnecessary (the
driver sets 1 for the record, restores 0 for the beacon build). This is the
clean one-boot production route with no firmware change - a ~10-line delta in
the sibling lane's tree (out of this lane's write scope; the exact delta is in
[FIRE-RECIPE.md](FIRE-RECIPE.md) H3b).

**(H3) Shell restore right after the guard AP start (test today, existing
module).** Keep today's line (role write before the AP, the module applies the
record and restores `0x3E9`), then immediately re-write `u8[0x4082CBF0]` byte 1
back to the saved value (0): `V=$(bar0read4 0x4082CBF0); bar0write4 0x4082CBF0
$(( (V & ~0xFF00) )); bar0read4 0x4082CBF0` (byte 1 == 0), then run the host
scan. Because the beacon is rebuilt every interval, a restore that lands even a
few hundred ms after AP-ENABLED still turns subsequent builds back to entry 0 -
a positive scan is a direct proof of the mechanism. No build, one boot.

**If H1/H2/H3 and PD17 all leave the beacon absent**, the remaining suspects are
the record route's timing/plan geometry or the record's effect on the AP-start
sequence (a later worker), and the next split is: same line with
`set_mac_twice=0` (no record) vs with it, then the AP plan step timing. The
`0xF4744` write decode above is what makes that the honest remainder.

## 8. The fire matrix (the Lead fires; one rung per fresh boot)

[TABLES.md](TABLES.md) T7 is the full matrix. The decisive order is:

1. **C0** - PD17 **unarmed**, no role write, no arm/saved cells: boot golden,
   AP-ENABLED, beacon on air, record row `+4..5 = 0x0009`. Proves PD17 is
   boot-safe (the unarmed state is the power-on state by construction).
2. **C1** - the doublemac route **without the role write**: record `0x0009` +
   beacon on air -> the role byte was the suppressor (mechanism proven) and the
   record/beacon coexistence is solved host-side.
3. **C2** - the doublemac route + role write + **shell restore** after the AP:
   record `0x000B` + beacon on air -> the role-1 record and the beacon coexist;
   the driver delta (H2) becomes the production line.
4. **C3** - **PD17 armed** + role write + saved cell 0: record `0x000B` +
   per-link byte read back 0 + beacon on air -> the firmware fix.
5. Then the auth on whichever line passed (the Case-C door: subtype `0x0b`,
   hostapd `authenticated`).

The one datum to capture on every rung: `bar0read4 0x4082CBF0`
(byte 1 = the per-link role byte) **after** AP-ENABLED, plus the host scan and
the admission row (`0x4023F260/4/8`) and bitmap (`0x40865A40`).

## 9. Honest limits

* **The suppressor is a decoded candidate, not a measured fact.** The decode
  positively excludes the `0xF4744` writes; the per-link byte read by the
  beacon build (sec 5) is the best and only beacon-path-visible delta, but the
  boot data are correlational (body6=2 / role-write boots lacked the beacon;
  body6=0 / role-0 boots had it) and the 2.4 beacon has a known variance [V\*].
  C1/C2/C3 make it a measurement; nothing here should be quoted as proven
  causality before that fire.
* **Which reader suppresses is not isolated.** The byte feeds the beacon build's
  per-VAP stamp *and* the data-path event-callback index *and* the VAP teardown.
  A C3 boot that beacons proves the byte; it does not separate the three.
* **The role value for the RX admission is unsettled** (the PD14 role-1
  hypothesis was never auth-validated). PD17 keeps the PD14-proven `+4..5 =
  0x000B`; H1 keeps `0x0009`. The auth rung decides.
* **The per-VAP table CA `0x00416480`'s field `+0x116` semantics** are decoded
  structurally (the beacon build writes `u16[bandstate+0x34] >> 10` there, the
  2-slot index = `u8[perlink+1]`) but not functionally proven; the full
  functional proof would need a live read of the table around a beacon build
  (read-only probes exist in the sibling lanes).
* **PD17 is a research artifact**: it is fail-closed for the bench line only
  (the record branch + an armed cell); it does not implement a general
  role/index policy, and it is not an upstream patch.
* The box-side facts quoted with [V\*] are the committed fire records of the
  sibling lanes; this lane did not re-fire them.

## 10. Reproduction

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-fw-record-apply
B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
OUT=/home/shibbityshwab/recordapply/artifacts

$PY $B --build PD17 --recipe-file $L/PD17-ROLERESTORE.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin \
    --allow-other-source --deploy-name FIRMWARE.PD17.bin --out $OUT \
    --manifest-out $OUT/manifest-PD17.json
$PY $B --verify $OUT/FIRMWARE.PD17.bin --patch PD17 \
    --recipe-file $L/PD17-ROLERESTORE.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
$PY $B --verify-manifest $OUT/manifest-PD17.json \
    --recipe-file $L/PD17-ROLERESTORE.recipe.json \
    --fw /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin --allow-other-source
$PY $L/tools/kat_pd17.py            # 106/106 PASS
$PY $L/tools/kat_pd17.py --decode   # = evidence/site-decode.txt
```
