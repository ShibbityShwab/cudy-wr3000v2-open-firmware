# TABLES - the F3 unicast-admission bind: pins, decode, patch, effect, fire reads

**Lane:** wifi-fw-admit, 2026-11-29 (repo-ledger clock). Host-only. Conversions
used throughout (the same conventions as the sibling lanes):

* image **CA = file offset + 0x40000** (the image is loaded at CPU `0x40000`);
* firmware-RAM object **host phys = 0x406B8000 + CA** (i.e. `0x40000000 + 0x6B8000 + CA`);
* **PKTRAM** object **host phys = 0x40000000 + 0x1D8000 + (CA - 0x01000000)**.

Every CA/sha16/byte below is re-derived by the local KAT
(`/home/shibbityshwab/admitpatch/tools/kat_pd13_admit.py`, **53/53 PASS**) and by
[evidence/site-decode.txt](evidence/site-decode.txt). Bench facts are the
Lead's, cited from `mem-entries.md` (2026-11-29 07:50 / 08:10) and
`build/evidence-bench-gates/2026-11-29-auth-filter-fire.txt`; they are not
re-fired here. Grades: **[V]** asserted from the pinned image here, **[V\*]**
Lead/bench datum, **[I]** inference.

## T1 - pins and artifacts

| item | value |
| --- | --- |
| pinned vendor image (provenance source) | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` **928,920 B** sha256 **`7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b`** |
| base artifact / **recipe source pin** | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` **928,920 B** sha256 **`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`** (= recipe `PD4` applied to the pinned vendor blob, KAT-verified) |
| **PD13 artifact** | `/home/shibbityshwab/admitpatch/FIRMWARE.PD13ADMIT.bin` **928,920 B** sha256 **`d08d8c5e0db45c488a2cee47f4b5b4d4996e81f6ba03f6d9774e594ca80a4408`** |
| PD13 lane-label twin | `/home/shibbityshwab/admitpatch/FIRMWARE.PD13-ADMIT.bin` (byte-identical, same sha256) |
| manifest | `/home/shibbityshwab/admitpatch/manifest.json`, schema `hi5622-fw-patch-manifest/1`, tool `wifi-bench-tooling/1`, one build `PD13` |
| recipe | [PD13-ADMIT.recipe.json](PD13-ADMIT.recipe.json), schema `hi5622-fw-patch-recipe/1`, name `PD13`, `based_on: null` |
| module for the fire | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko` **415,996 B** sha256 **`2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3`**, 77 params (the F1-closed line's combined artifact; **not** changed by this lane) |
| slot zero (RAM, no flash) | W-PD12C: host BAR0 u32 write `0` to phys **`0x407D0AEC`** (CA `0x118AEC`); PD13 does **not** fold in the durable PD12-C |
| rollback | the PD4 image `cfe24bfb...` (FIRE-RECIPE H8) |

## T2 - the create-worker gate block (the F3 site)

The H2D `g0 id1 key 0x0064` create worker: dispatch entry **CA `0x449E4`**
(function family CA `0x437B0`; the key-0x0064 mapping is the sibling lanes'
`wifi-h2d-send`/`wifi-ctx-create` decode [V]). After the create helper CA
`0xFE6BC` returns 0 (`0x44AB2 cbz r0, 0x44AF2`), the create runs the block
below **[V, decode in evidence/site-decode.txt]**:

| CA range | base (PD4) instructions | role |
| ---: | --- | --- |
| `0x44AF2-0x44B0F` | bookkeeping from the helper's r0 (`[vap+0x533]` bits, `[vap+0x831]=1`) | create-success head |
| `0x44B10` / `0x44B16` | `ldrb r3,[r4,#4]` / `cmp r3,#2` | G-a input: `[vap+4]` = the create type |
| `0x44B3C` | `bne 0x44BB0` | type != 2 -> `0x44BB0` (type 1 does `bl 0x94518`; **all types converge to `0x44B44`**) |
| `0x44B3E-0x44B43` | `movs r3,#4` ; `strb.w r3,[r4,#0xAB8]` | the AP-only prelude |
| `0x44B44-0x44B53` | `movs r3,#0` ; `add r1,sp,#0xB8` ; `str r3,[r1,#-0xA8]!` ; `ldrb r0,[r4,#2]` ; `bl #0xB1D90` ; `cbnz r0,0x44B58` | G-b helper |
| `0x44B54-0x44B57` | `ldr r3,[sp,#0x10]` ; `cbnz r3,0x44B6C` | G-b test (`[sp+0x10]` = the ctx/bank record) |
| `0x44B58-0x44B6B` | `movw r1,#0x2C5` ; log `bl 0x42C28` | **G-b failure is LOG-ONLY** (no branch away) |
| `0x44B6C-0x44B73` | `ldrb r1,[r7,#0x12]` ; `ldrb r0,[r4,#2]` ; `bl #0xA4FC8` | G-c: `r0 = bandobj = A4FC8([vap+2], body[0x12])` |
| `0x44B74` | `cbz r0, 0x44B7E` | **G-c hard gate** (kept by PD13) |
| `0x44B76-0x44B7B` | `add.w r1,r0,#0x1A00` ; `ldr r3,[r1]` | **G-d input** = `u32[bandobj+0x1A00]` (the published word) |
| `0x44B7C` | `cbnz r3, 0x44BBC` | **G-d gate**; the taken target is the bind block; the fall-through `0x44B7E` is the error path |
| `0x44B7E-0x44B91` | `mov.w r1,#0x2CC` ; log ; `bl 0x42C28` | G-c/G-d error path head (log id `0x2CC`, type byte in the high 24 bits) |
| `0x44B92-0x44BAD` | logs ; `movw r5,#0x8B2D` ; `b 0x44ACA` | error return (`r5` = the return code) |
| `0x44BB0-0x44BBB` | `cmp r3,#1` ; `bne 0x44B44` ; (`type==1`) `bl 0x94518` ; `b 0x44B44` | other create types rejoin the block |
| `0x44BBC` | `str.w r3, [r4, #0x4B0]` | **THE BIND: `[vap+0x4B0]` = the published word** |
| `0x44BC0-0x44BC9` | `ldr r3,[sp,#0x10]` ; `str.w r0,[r4,#0x4B8]` ; `str.w r3,[r4,#0x4B4]` | `[vap+0x4B8] = bandobj`, `[vap+0x4B4] = [sp+0x10]` |
| `0x44BCA-0x44BF7` | `ldr [vap+0x190]` ; copy 6 B `bandobj+0x1E..0x23` ; `add r2,[vap]` | identity-buffer write (unchanged) |
| `0x44BF8-0x44C33` | band-VAP list append: `u8[bandobj+0x12]` count, list byte, count++ | unchanged |
| `0x44C34-0x44C3D` | `ldr.w sb,[r1]` ; `cmp.w sb,#0` ; `bne 0x44C60` | **post-store re-check** of the published word (kept) |
| `0x44C3E-0x44C5F` | logs `0x235` + `0x2E4` ; `b 0x44B8A` | re-check failure (published word zero) -> error return |
| `0x44C60-` | success continuation; **`0x44CA8 ldrb r3,[sb,#0x14C]` dereferences the published word** | why the re-check must not be forced |

`r0` at the store is the band object from the `0x44B70 bl 0xA4FC8` (nothing
between `0x44B74` and `0x44BBC` writes r0; the adjacent `0x44BC2` store already
writes the same `r0` to `[vap+0x4B8]`) **[V]**.

## T3 - the F3 windows and the changed bytes

| window | file | CA | len | base bytes | base sha16 | patched bytes | capstone decode | why |
| ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- |
| 1 | `0x4B7C` | `0x44B7C` | 2 | `f3 b9` | `8d9589d6812da51a` | **`1e e0`** | `cbnz r3, #0x44bbc` -> **`b #0x44bbc`** | neutralize G-d so the bind executes whenever G-c passed; the taken target IS the store |
| 2 | `0x4BBC` | `0x44BBC` | 4 | `c4 f8 b0 34` | `6a26c042468fc69b` | **`c4 f8 b0 04`** | `str.w r3, [r4, #0x4b0]` -> **`str.w r0, [r4, #0x4b0]`** | store the band object, not the published word |

* window bytes: **6**; **changed bytes: 3** - file `0x4B7C` `f3 -> 1e`, file
  `0x4B7D` `b9 -> e0`, file `0x4BBF` `34 -> 04`; every other byte of the
  928,920 B image is identical to the PD4 base **[V, diff census]**;
* image length unchanged (928,920 B); image entry words file `0x00..0x07` and
  the reserved exception-record area file `0x08..0x4F` are identical to the
  pinned vendor image (RAZ) **[V]**;
* the PD4 windows (file `0x916A` `b.w` redirect, file `0xC8240` 64-byte cave)
  are untouched by PD13 **[V]**;
* a **NOP** at window 1 would be wrong: the fall-through `0x44B7E` is the
  `0x2CC` error/log path, the store is only on the taken branch **[V]**.

## T4 - the post-patch effect chain (create -> record -> MAC admission)

1. **create worker** (`g0 id1 key 0x0064`, CA `0x449E4`): the success path
   reaches `0x44AF2`. With PD13, once G-c returns a nonzero band object the
   bind block at `0x44BBC` executes (G-d bypassed) and writes
   **`[vap+0x4B0] = bandobj`** (`0x0015CA08` for the 2.4 GHz band) - a
   nonzero pointer **[V]**.
2. **set_mac worker** (`g0 id1 key 0x0000`, CA `0x840B4`): `0x84116 ldr.w
   r0,[r5,#0x4B0]`; `0x8414A cbnz r0, 0x8415C`; the skip path logs **`0x25E`**
   and returns **[V]**. With a nonzero `[vap+0x4B0]`:
   * `0x8415C ldrb r3,[r0,#1]` = the role byte `[[vap+0x4B0]+1]` -> `[sp+9]`;
   * `0x84164 bl #0xF4744` applies the 12-byte record (slot allocator CA
     `0xB073A`, 128 slots) into the MAC address table **CA `0x01067260` =
     PKTRAM host phys `0x4023F260`** (12-byte entries) **[V]**;
   * record layout: `+0..3 = 0`; `+4..5` u16 = `{bits1-2 role; bit3 = 1 (VAP
     marker); bits4-15 = u16[vap+0x522] & 0xFFF}`; `+6..7 = MAC[0..1]` BE;
     `+8..11 = MAC[2..5]` rev16-pair. For the bench AP MAC
     `02:00:68:69:35:01`: **`+6..11 = 00 02 01 35 69 68`**;
     `+8..11 = 01 35 69 68` (word `0x68693501`) **[V]**.
3. **MAC admission**: the unicast entry exists -> the MAC can hand the
   client's unicast auth frames to the RX path instead of dropping them before
   the counters (the Case-C gate) **[V\* + I]**.
4. **the role byte moves with the patch**: base path (if the bind ran) stores
   the published per-link context (2.4 GHz: CA `0x174BF0`) -> role byte
   `u8[0x174BF1]` = host phys **`0x4082CBF1`**. PD13 stores the band object
   (CA `0x15CA08`) -> role byte `u8[0x15CA09]` = host phys **`0x40814A09`**.
   The fire reads **both** (T5) **[V -> U at fire]**.

## T5 - the fire reads (host phys, read-only; bar0read* on the box)

| # | read | phys | expected on PASS | meaning |
| ---: | --- | ---: | --- | --- |
| 1 | admission table entries, n = 0..15 | `0x4023F260 + 12*n` | an entry with `+6..11 = 00 02 01 35 69 68`, `+4..5` bit3 = 1 | **the unicast-admission record exists** (F3 worked) |
| 2 | record `+4..5` u16 | same | `(role<<1) \| 8 \| ((u16[vap+0x522]&0xFFF)<<4)`; role = the byte 3 reads | the role the MAC will use |
| 3 | band object (2.4 GHz) | `0x40814A08` (CA `0x15CA08`) | `0x0015CA08`-class object; `u8[+1]` = the PD13 role source | role-byte source (PD13 path) |
| 4 | published per-link word (2.4 GHz) | `0x40816408` (CA `0x15E408`) | `0x00174BF0`-class (live `0x174BF0` [V\*]) | the base-path value the patch replaces |
| 5 | published per-link word (5 GHz) | `0x40817F70` (CA `0x15FF70`) | live `0x00175A18` [V\*] | contrast (band 1 object CA `0x15E570` = 2.4 + `0x1B68`) |
| 6 | base-path role byte | `0x4082CBF1` (CA `0x174BF1`) | record it (the value the vendor path would use) | role comparison |
| 7 | 2.4 GHz band-VAP list count | `0x40814A1A` (CA `0x15CA1A`) | `1` [V\*] | the beacon-variance gate stays intact |
| 8 | band0 RX arrival counters | `0x4082D8B0` (+0xCC0/+0xCC1) | **move across the auth burst** if the frame reaches the firmware | the arrival datum |
| 9 | client auth delivery (driver) | dmesg | `rx_parse g1 id13 frame ...` + `rx_parse mgmt delivered ... subtype 0x0b` (or g1 id13 count > 0) | **the auth is admitted** |
| 10 | hostapd answer (driver) | dmesg | `frame post 'mgmt_tx'` + `cfg80211: mgmt TX posted (subtype 0x0b ...)`; hostapd `IEEE 802.11: authenticated` | **hostapd answered** |
| 11 | firmware log ring | L-off `0x407D081E` (u16, valid `<= 0x650`), L-cnt `0x407D0820` (u8), records `0x407D01CE..0x407D081E` (magic `0x17E` at +0, log id u16 at +0x0E, arg at +0x14) | **no `0x25E`, no `0x2CC`, no `0x1F9`** for the create/set_mac pair | names the gate if the record does not land |
| 12 | safety | page `0x86807FEF` / state `1` / mask `0` (`0x406F8008`), slot `0x407D0AEC = 0` | golden / 0 | abort the rung on any anomaly; `vector_capture` absent |

Log ids the fire must distinguish (create worker CA `0x449E4` family, all
`[V]` decode of the log calls): **`0x1F9`** = the create helper `0xFE6BC`
refused (CA `0x44AC0`, arg = its return code) - the bind block is never
reached; **`0x2C5`** = G-b advisory only (CA `0x44B62`); **`0x2CC`** = G-c or
G-d failed (CA `0x44B7E`); **`0x235` + `0x2E4`** = the post-store re-check saw
a zero published word (CA `0x44C3E` / `0x44C52`); **`0x2A3`** / **`0x2DC`** =
the band-VAP list count / template gates (`0x44BFE` / `0x44C0C`);
**`0x414` / `0x41B` / `0xCD` / `0xD3`** = the create arguments never resolved
(the `0xFE578` / `0x9438C` / `0xBC726` / `0x961AE` chain, CA `0x449FA` /
`0x44A12` / `0x44A2E` / `0x44A56`). The set_mac worker's skip is **`0x25E`**
(CA `0x8414C`).

## T6 - the fire decision matrix (one fresh boot per row) - superseded for the next fire by T8

| observation | meaning | next |
| --- | --- | --- |
| T5-1 record present + T5-9 auth `0x0b` delivered + T5-10 hostapd answered | **F3 PASS - the admission door is closed**; Case C was the record | record; next rung **R2** (`+sta_ops=1`) for the association |
| record present, T5-8 counters do not move, no auth `0x0b` | the record is not sufficient; the MAC RX class/route decides | the next firmware lane: class word `0x403B82CC`, chain controls `0x403FA0E8`/`0x403FA0FC` (Case-C tree) |
| record absent + log `0x25E` + log `0x1F9` | the create helper refused (before the gate block) - PD13 never executes | decode CA `0xFE6BC`'s return codes and the create body the driver posts (host-message fix) |
| record absent + log `0x25E` + log `0x2CC` | G-c failed (`0xA4FC8` returned 0) - the kept hard gate | decode the create body's band selector / `[vap+2]` (host-message fix) |
| record absent + log `0x25E` + no create log | the create worker did not run the bind path for this VAP, or the set_mac resolved another VAP object | re-open the key-0x0064 worker mapping / the VAP-object identity (the role + `[vap+0x4B0]` reads are non-conclusive from the host window) |
| record present but role bits 0 (`+4..5` = `0x0008`-class only) | `u8[bandobj+1]` is not a role; the record exists with role 0 | do not relax; the next patch targets the role source (e.g. store the published word when nonzero, else the band object) |
| the mgmt filter line absent | the R1 line's `mgmt_filter=1` path did not program | re-roll the boot with the R1 line; do not read the auth result |
| any mask != 0 / exception / page anomaly | not a rung datum | power-cycle immediately, record, no retry in the boot |

## T7 - corrections and honest limits (the F3 decision itself is superseded by T8/ORDERING-ANALYSIS)

1. **The G-d fall-through is not the store [V].** `cbnz r3, 0x44BBC` takes
   the bind when the published word is nonzero; the fall-through `0x44B7E` is
   the `0x2CC` error path. The F3 note "patch the cbnz to always fall through"
   is therefore unsafe/wrong; PD13 uses an unconditional `b 0x44BBC` instead.
2. **The bind block is not AP-only [V].** The AP-only part is the prelude
   `0x44B3E-0x44B43` (`[vap+0xAB8] = 4`); every create type converges to
   `0x44B44` (`0x44B3C bne 0x44BB0` -> `0x44BB0 cmp r3,#1` -> `0x44B44`). PD13
   therefore acts on **any VAP create** that resolves a band object. This is
   consistent with the bind being a per-link bind, not an AP-mode special
   case; it is documented rather than narrowed.
3. **The 08:10 ledger phrase "G-a/G-b/G-c (not G-d) block the record" is not
   what the decode shows [V + V\*].** G-a cannot block (all types converge to
   the shared block), G-b is log-only (`0x2C5`), and the C-2 fire measured both
   published words nonzero (`0x174BF0` / `0x175A18`), so G-c and G-d should
   both pass on that boot. PD13 then changes the **stored value**
   (`0x174BF0` -> `0x15CA08`) and the **role-byte source**, not whether the
   bind runs. If the admission record still does not land, the fire's log ids
   separate the remaining candidates: `0x1F9` (create helper refused before
   the block) vs `0x2CC` (G-c failed) vs `0x25E`-only (the set_mac message/VAP
   identity). PD13 is the decisive experiment the lane selected (F3), not a
   proven fix for every Case-C sub-branch.
4. **The 5 GHz band-object address in the inherited tables is stale [V + V\*].**
   With the band stride `0x1B68`, 5 GHz = CA `0x15E570`, whose published slot
   `+0x1A00` is CA `0x15FF70` = host phys **`0x40817F70`** - exactly the
   address the C-2 fire read (`0x175A18` = the bank1 context). The inherited
   "band object CA `0x00165B70`" line is inconsistent with its own `+0x1B68`
   claim; use `0x15E570` / slot `0x40817F70`.
5. **The VAP object itself is not host-readable [V\* + I].** The VAP is a
   PKTRAM object (`0x01010F18` -> phys `0x402E8F18`; `[vap+0x4B0]` would be
   `0x402E93C8`); the Case-C probe read 0 there and the C-2 fire classed it as
   the documented out-of-window artifact. The fire must infer `[vap+0x4B0]`
   from the record + log ids + the role-byte reads, never from a direct VAP
   read.
6. **The post-store re-check must not be forced [V].** The success
   continuation dereferences the published word (`0x44CA8 ldrb r3,[sb,#0x14C]`);
   forcing the re-check with a zero published word would read CA `0x14C` and
   fault. PD13 deliberately keeps `0x44C34` (and the G-c `cbz`) intact.
7. **PD13 does not repair G-c or the create helper [V].** Those are the
   fail-closed boundaries: if the band object does not resolve, no bind; if
   the create helper returns nonzero, the block is never reached.

---

## T8 - POST-FIRE CORRECTIONS (fire attempt 1: PD13 rejected; the object/ordering re-decode)

**The fire (Lead, attempt 1).** PD13 was the only change from the working
baseline; the AP start faulted: page `0xC42302E9/0x0/0x1B9000/0x1B9F38`, mask
**`0x04000018`** (low halfword = SVC `0x08` + data abort `0x10`; high halfword
= the `0x0400` software marker), golden:0; the admission table was never
reached (no AP start). **PD13 is REJECTED and must not be fired again**; the
pinned record stays in `manifest.json` for the fire-1 history.

**The revert.** `FIRMWARE.PD13R.bin` = the original gate+store restored,
**byte-identical to PD4** (928,920 B sha256
`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`; recipe
[PD13R-REVERT.recipe.json](PD13R-REVERT.recipe.json); manifest
`manifest-PD13R.json`; [evidence/revert-verify.txt](evidence/revert-verify.txt)).

### T8.1 why PD13 faulted - `[mctx+0x4B0]` is a per-link POINTER, not a role word

| consumer | what it does with `[mctx+0x4B0]` | source |
| --- | --- | --- |
| event callbacks CA `0x745E0` / `0x7469C` | `r4 = [ctx+0x4B0]`; per-user/per-VAP offsets from `[r4]` / `[r4+1]` with strides `0xFC0`/`0x7E0`; writes at `r4+0xDF8..` / `r4+0xDE0..` | `../wifi-hcc-link/REPORT.md` sec 5.3 |
| channel worker `0x0124` | bails on `module+0x4B0 == 0` before storing its body | driver comment, `hi5622_scan.c` |
| VAP-start worker `0x0065` | needs `module+0x4B0` as the per-link record | sibling lanes |
| data-path helper CA `0xA52C0` | guards on `[obj+0x4B0]`, then `0xDA6DC` / `0x88AFC` | `../wifi-hcc-link/REPORT.md` |

Storing `bandobj` (`0x0015CA08`) there makes the per-link path index into and
write inside the band object -> the observed SVC+data abort. The store VALUE
must remain the published per-link pointer; only the build could change.

### T8.2 the object correction: the field is on the module ctx (mctx), not the VAP

| fact | value | source |
| --- | --- | --- |
| driver defines | `MCTX_VAP_OFF 0x190`, `MCTX_LINK_OFF 0x4B0`, `MCTX_BAND_OBJ_OFF 0x4B8` | `hi5622_beacon5g.h` 103-106 (`mgmtcarrier/build/tree-combined`) |
| live readback (fire dmesg) | `vap_add post: ctx=0x00119758 perlink=0x00174bf0 vap=0x01010f18 bandobject=0x0015ca08 published=0x00174bf0` | `build/evidence-bench-gates/2026-11-29-auth-filter-fire.txt` (the C-2 record) |
| => the bind stored | `[mctx+0x4B0] = 0x00174BF0` (nonzero) | the driver's own readback |
| => the set_mac gate `0x8414A` | **PASSES**; the `0x25E` skip inference was based on the wrong object | T8.3 |
| host-readable windows (driver contract) | PKTRAM region CA `0x01000000` at BAR0 `0x1D8000`: VAP CA `0x01010F18` -> phys **`0x402E8F18`**, admission table CA `0x01067260` -> phys **`0x4023F260`** | `hi5622_contract.h`, `transport.c` region table |
| `hi5622_reg_read_ca()` | the region-checked reader the driver uses for the VAP MAC (`vap_set_mac` probe) - so the VAP/PKTRAM reads are valid (the "out-of-window" claim is refuted) | `hi5622_scan.c` probe |

### T8.3 the admission chain, re-decoded (the real preconditions)

| step | CA | detail |
| --- | ---: | --- |
| set_mac worker entry | `0x840B4` | `r5 = mctx`, `r4` = the 6-byte MAC |
| identity write | `0x840C2-0x840DC` | MAC -> the VAP object at `*[mctx+0x190]` |
| **branch gate** | `0x840DE-0x840E4` | `ldrb [mctx+0x3E9]; cmp #2; bne 0x8416A` - **no record if `0x3E9 != 2`** |
| record build | `0x840E6-0x84146` | 0x16-byte stack record; `+8`=1 (VAP marker), `+9` = role |
| nonzero gate | `0x84116` / `0x8414A` | `ldr r0,[mctx+0x4B0]; cbnz` (passes live) |
| skip | `0x8414C-0x84158` | `0x25E` log; return |
| apply | `0x84164` -> `0xF4744` | role `u8[r0+1]`, slot alloc `0xB073A`, 12-byte row |
| allocator | `0xB073A` | scans the 16-byte bitmap (128 slots) at CA **`0x001ADA40`** = FW-RAM phys **`0x40865A40`**; `0x8B2D` = no free slot |
| table | `0xF4772` literal `0x01067260` | 12-byte rows at phys **`0x4023F260`**; **one code writer only** (no firmware clear path in the image) |
| `[mctx+0x3E9]` writer | create continuation CA `0x44C6C` | from the create body byte `[r7+6]`, AFTER the bind store |

### T8.4 the create-vs-set_mac ordering (host + firmware facts)

* host: `hi5622_frame_post()` keeps one frame in flight and waits for the
  previous announce consumption (`out[0]`); the plan order is `vap_add ->
  readback -> vap_set_mac -> ...` (`hi5622_scan.c` ~3350-3400).
* firmware: the mailbox dispatcher (`CA 0xC18AC`) **acks at the top of its
  loop (clears `out[0]`, writes the ack), then calls the handler** that runs
  the message worker (`../wifi-h2d-catalog/REPORT.md` sec 3). So the host's
  "consumed" is **not** a worker-completion ack; the H2D SR frames are then
  processed by the message worker in ring order.
* the set_mac worker's real dependency is `[mctx+0x3E9]==2` (written late in
  the create continuation); `[mctx+0x4B0]` is written earlier (the bind
  store). Neither was captured at set_mac time in any fire.
* the driver's readback already saw `perlink=0x00174BF0` after the vap_add
  post (before the set_mac post) => the bind store had landed; the open
  question is the continuation's `0x3E9` store and the allocator/table write.

### T8.5 the next fire's probe addresses (read-only; full pack in FIRE-RECIPE H10)

| probe | phys | meaning |
| --- | ---: | --- |
| admission table rows | `0x4023F260 + 12*n` | the record `00 02 01 35 69 68` at +6..11, or all zero |
| allocator bitmap | `0x40865A40` (4 dwords) | free slots = 0; set bits = the apply ran |
| `[mctx+0x4B0]` | `0x406B8000 + mctx + 0x4B0` | the per-link pointer (expect `0x00174BF0`-class) |
| `[mctx+0x3E8]` u32 | `0x406B8000 + mctx + 0x3E8` | byte1 = `gate3e9` (candidate A) |
| `[mctx+0x190]` / `[mctx+0x4B8]` | `+0x190` / `+0x4B8` | the VAP / band-object CAs |
| fw log ring | L-off `0x407D081E`, L-cnt `0x407D0820`, ring `0x407D01CE..` | `0x25E` (skip), `0x2CC`/`0x1F9` (create), apply/allocator ids |
| driver dmesg | - | `vap_add post:` perlink/bandobject; `vap_set_mac post:` **gate3e9**/ctx494/fw_mac |

Candidates: **A** branch gate (`0x3E9 != 2`), **B** skip gate (`0x25E`),
**C** allocator/apply failure, **D** record applied then overwritten.

### T8.6 the D1 build (post-probe) - module pins and the branch-semantics correction

The PD13R probe confirmed branch A: at the set_mac post `gate3e9=0` and
`ctx494=0`. The firmware create continuation copies the **create body byte
`[r7+6]`** into `u8[mctx+0x3E9]` (`CA 0x44C68`/`0x44C6C`), and our VAP-add
builder has always sent `data[6]=0` - so the set_mac `==2` branch (the
**admission-record** branch: re-copy the identity, `CA 0xF4744`, return) is
unreachable, and the `!=2` branch is the **SMAC chain-A encoder**
(`0xBD038`/`0xBC830`). The earlier "`[vap+0x3E9]==2` = the chain-A branch,
live 2" note was inverted on both counts.

D1 (implemented) = two default-inert host-side knobs on the combined module:
`vap_add_body6` (0 default; 2 = write `data[6]=2`; only 0|2, else the builder
refuses) and `vap_wait_valid` (0 default; 1 = wait for
`[mctx+0x190]!=0 && [mctx+0x4B0]!=0 && u8[mctx+0x3E9]==2` before the set_mac
frame + read-only admission-table/bitmap probes after the frame and after the
AP start).

| item | pin |
| --- | --- |
| **D1 module** | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko` **418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**, 79 params |
| D1 unstripped | `.../hi5622_wifi.vapwait.unstripped.ko` 1,608,448 B sha256 `23e3e2c3a8fc0a4e839f14c5632b3c63a8cad6c0922d15d1d8d2ced8cd88aed1` |
| baseline / rollback | `2d7287df...` 415,996 B / 77 params (unchanged) |
| source delta | 2 files, additions only: `hi5622_scan.c` (169 lines), `vapstart_frames.c` (33 + the two includes) |
| gates | baseline rebuild == `2d7287df`; patched build 0 warnings/0 errors; params = 77 + 2; vermagic unchanged; exported symbols unchanged; KAT **38/38** |
| fire | FIRE-RECIPE H11: the F1-closed R1 line + `vap_add_body6=2 vap_wait_valid=1` on the PD13R/PD4 image |

### T8.7 the role byte and PD14 (post-D1 fire)

The D1 fire wrote the record (MAC `00 02 01 35 69 68`, +4..5 = `0x0009` ->
role bits1-2 = 0) and the auth still dropped. The role is read at CA `0x8415C`
(`ldrb r3,[r0,#1]`, `r0=[mctx+0x4B0]`) = `u8[per-link+1]`; the per-link is the
bank ctx CA `0x174BE0+0x10` (accessor `0xB1EE4`; bank1 +`0xE28`), and the boot
publisher CA `0x48A70-0x48A7E` reads that byte, clamps it to 2 and stores it
at **`bandobj+0xD70`** - the attach flag the `0x01F7` DFS worker requires
== 1. Our boot leaves it 0; no create-body byte feeds it (the create only
stores the published pointer), so the fix is firmware-side.

**PD14** = PD4 + 2 two-byte windows: `0x8415C` `ldrb r3,[r0,#1]` ->
`movs r3,#1` (role 1/AP) and `0x84168` `b #0x84156` -> `b #0x8416A`
(after the record apply, run the SMAC chain-A encoder branch that the
body6=2 record branch bypassed). Pin: **928,920 B sha256
`47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264`**
(changed bytes `0x4415C 43->01`, `0x4415D 78->23`, `0x44168 f5->ff`); fire =
D1 module + PD14 + `vap_add_body6=2 vap_wait_valid=1` (FIRE-RECIPE H12).

### T8.8 PD15 (role-only split)

PD14's fire: admission rows complete (role 1, MAC `00 02 01 35 69 68`) but the
beacon absent on two boots (PD13R/PD4 had it) -> window 2 (the chain-A
fall-through) is the suspect. **PD15** = PD4 + only the role window
(file `0x4415C` `43 78` -> `01 23`; window 2 left at the original
`f5 e7` = `b #0x84156`). Pin: **928,920 B sha256
`eb4692b819259db7dd60529c9b4fbabdd6f8d0d8f999a202574a1ada170166de`** (2 changed
bytes `0x4415C 43->01`, `0x4415D 78->23`; vs PD14 exactly one byte
`0x44168 ff->f5`). Fire: FIRE-RECIPE H13 (beacon first, then rows, then auth).
