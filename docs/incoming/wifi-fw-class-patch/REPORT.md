# REPORT - PD5-CLASS: the RX class-gate firmware patch (packer placement), the decode, the decision

**Lane:** `wifi-fw-class-patch` (HOST-ONLY). This lane builds **PD5-CLASS** - the firmware
patch that makes the RX class gate accept the class the live RX path actually carries.
**Base:** the pinned PD4 artifact `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`
(928,920 B, sha256 `cfe24bfb...037b1`; **CA = file offset + 0x40000**), itself = the vendor
blob (`7fc87e20...`) + the committed PD4 recipe - re-derived byte-exact by the KAT.
**Artifact:** `/home/shibbityshwab/fwpatch/FIRMWARE.PD5-CLASS.bin`, 928,920 B, sha256
`36aded21...1125` (also `/home/shibbityshwab/fwpatch/FIRMWARE.PD5_CLASS.bin`, same
bytes, for bench tooling whose patched-name grammar has no `-`). **Recipe:**
[PD5-CLASS.recipe.json](PD5-CLASS.recipe.json). **Tool:** [tools/pd5_class_patch_re.py](tools/pd5_class_patch_re.py)
`--selftest` **84/84 PASS** (KAT; every byte/site/value below is asserted), `--static`
**68/68 PASS** (the host-only subset). Companions: [README.md](README.md),
[TABLES.md](TABLES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[FIRE-RECIPE-PD5B.md](FIRE-RECIPE-PD5B.md), [evidence/](evidence/).

**STATUS 2026-11-28 (bench, after this lane's first build):** the PD5 fire executed - the
patch landed (PPD5-1 template byte `0x01`) but the host delivery stayed **0 g1 id13** with
page golden:1 / mask 0 and the AP beaconing, so the template→descriptor propagation [I] is
**falsified**. This lane then built **PD5B-MGMT**, the diagnostic that rewrites the two
management `class==1` compares to accept the live class 7 - see section 8 and
[FIRE-RECIPE-PD5B.md](FIRE-RECIPE-PD5B.md).

Bench facts are cited from the `wifi-rx-class-gate` lane (49/49) and the ledgers
(`mem-entries.md` 2026-11-28 11:50 / 12:10 / 13:00 / 13:30 / 14:20) and are **not re-fired
here**. Grades: **[V]** re-derived here, **[V\*]** committed earlier lane / bench, **[I]**
inference, **[U]** needs a device read.

---

## 0. Verdict (one paragraph)

The RX path is complete host-side up to one field: the frame descriptor's **class nibble**.
On our boot it is the chip's unprogrammed power-on value - the class config field
`u32[0x400002CC]` bits 9-12 = **7** (live `0x00004F2E`, read-only pin) - while the RX builder
delivers management frames only for class **1** (the vendor-programmed value). The
instruction decode shows the drop is **not** the 0xB9864 compare: that gate literally drops
only `{0,3}` and class 7 passes it; the live class dies at the **two class==1 checks on the
management delivery path**, `0xB9CFE` (log `0x984`) and the second, previously unnamed
`0xB9D3C` (log `0x6ED`), both ending in log `0xA2E`, return `0x8B2D`, no counter (the F1
signature). The safer placement is **not** to teach the gate a new class, but to restore the
**vendor-programmed template value at its source**: the init-time template packer's
chip-type-3 variant stores the class nibble into the RX descriptor template record
(`fw 0x16FBB8+0x1F`, the only in-image class source) at CPU **0x4758C** from
`u32[0x400002CC]` bits 9-12. PD5 replaces the 4-byte `ubfx` at **0x47588** with
`movs r3,#1 ; nop`, so the template is stamped **1** - exactly what a vendor boot programs -
and every downstream class consumer sees the vendor's own value with **all gate semantics
byte-identical** (the Gclass `{0,3}` protection and both `==1` checks stay). The gate-side
alternative was rejected: it needs **two** compare rewrites (0xB9D04 and 0xB9D42 - the
mission brief named one), redefines a non-vendor, out-of-range class (7) as the accepted
management class, would drop genuine class-1 frames, and has no vendor analogue. The patch is
one instruction in an init path on the `type != 1` branch (our chip is type 3, efuse `0x186`),
does not touch the image header, entry words or exception area, and is fail-safe: if the
hardware does not derive the descriptor class from this stamp, the patch changes nothing.

---

## 1. The two candidate sites - exact instruction decode

All bytes below are from the PD4 base (identical in the vendor blob at these sites; the KAT
asserts them). `CA = file + 0x40000`.

### 1.1 Site A - the RX class gate (what actually drops)

**A-Gclass** (0xB9864, the gate the mission brief named):

```
CA 0xB9820  ldrb r7,[r0,#-0x1f]        ; the forward-flag byte   (slot+0x1D)
CA 0xB982A  ldrb r4,[r0,#-0x1d]        ; the class byte          (slot+0x1F)
CA 0xB982E  ubfx r7,r7,#6,#1           ; fwd flag = bit6
CA 0xB9832  lsrs r4,r4,#4              ; class nibble = HIGH nibble
CA 0xB9834  cbz  r7,#0xB9858           ; flag 0 -> direct list
CA 0xB983E  bl   #0xB2CF4              ; flag 1 -> forwarded prep (fail: log 0xA5D)
CA 0xB9864  cmp  r4,#3     [03 2C]     ; ---- Gclass ----
CA 0xB9866  beq  #0xB989A  [18 D0]     ; class == 3 -> DROP-ALL
CA 0xB9868  cbz  r4,#0xB989A [BC B1]   ; class == 0 -> DROP-ALL
   (pass) 0xB986A ... -> the routing/post path at 0x102760
   (drop) 0xB989A  log(0xA6A, nibble) ; 0xC510A frees the list ; return 0x8B2D, NO COUNTER
```

**The drop set is literally `{0,3}` - nothing else.** Class 7 (the live value) is **accepted**
by this gate. The classgate lane's shorthand "drop 0/3, expect 1/2" is the intended value
range, not the literal compare: no code site drops 7.

**A-Gmgmt #1** (0xB9CFE - the class==1 check the classgate lane named):

```
CA 0xB9CFE  ldrb r2,[r5,#8]     [2A 7A] ; rxinfo[8] (built by the normalization at 0xB99CC)
CA 0xB9D00  and  r3,r2,#0xF0   [02 F0 F0 03]
CA 0xB9D04  cmp  r3,#0x10      [10 2B] ; class nibble == 1 ?
CA 0xB9D06  beq  #0xB9D16      [06 D0] ; pass -> the mgmt delivery sub-path
CA 0xB9D08  movw r1,#0x984 ; log -> 0xB9DB4 -> log 0xA2E, return 0x8B2D, NO COUNTER
```

**A-Gmgmt #2** (0xB9D3C - the second check the prior lane did not name; reached only after
#1 passes):

```
CA 0xB9D3C  ldrb r2,[r0,#8]     [02 7A] ; the same rxinfo[8]
CA 0xB9D3E  and  r1,r2,#0xF0   [02 F0 F0 01]
CA 0xB9D42  cmp  r1,#0x10      [10 29] ; class nibble == 1 ?  (again)
CA 0xB9D44  beq  #0xB9D4E      [03 D0]
CA 0xB9D46  lsrs r2,r2,#4 ; movw r1,#0x6ED ; log -> the same 0xA2E/0x8B2D drop
```

The KAT's region census (`and #0xF0 ; cmp #0x10` pairs over 0xB9780-0xBA200) finds **exactly
these two** class checks; there is no third.

**What class 7 does, therefore:** passes Gclass (7 ∉ {0,3}), then fails Gmgmt #1 → log
`0x984` → log `0xA2E` → return `0x8B2D` → the descriptor is freed with **no counter moved**.
That is exactly the F1 bench signature (`+0xCC0/+0xCC1` = 12/12 descriptors started,
`+0xCC5` 0, zero g1 id13, mask 0). The descriptor-class-byte model behind it is [I] (the
live descriptor byte was never read - FIRE-RECIPE PPD5-2 reads it); the config-word value 7
is [V\*] live.

### 1.2 Site B - the init-time RX template packer (the chosen placement)

The class byte's only in-image source. The packer head, inside the SMAC RX init function:

```
CA 0x46F84  ldr r2,[pc,#0x214]   [85 4A] -> literal @0x4719C = 0x40000280 (the RC-config block)
CA 0x46F86  ldr r1,[pc,#0x218]   [86 49] -> literal @0x471A0 = 0x16FBB8 (the RX template record)
CA 0x46F88  ldr r3,[r2,#0x28] ; strb r3,[r1]     ; template+0 = u8(efuse) = 0x86 (the 0x723CE sanity gate)
   ... one store per template byte, from the RC-config fields ...
CA 0x470B0  bl   #0x40D60        [F9 F7 56 FE]  ; chip type: {2,0x34}->1, {5,0x85}->2, else->3
CA 0x470B4  cmp  r0,sl           [50 45]        ; sl = 1  (set by `mov.w sl,#1` at CA 0x46EC8)
CA 0x470B6  bne.w #0x4752C       [40 F0 39 82]  ; type != 1 -> the variant  (OUR CHIP, type 3)
CA 0x470BA-0x47120                  ; the chip-TYPE-1 tail (class store at 0x4710A-0x47110) - SKIPPED
   ...
CA 0x4752C  ; the chip-type-3 variant (r1 = 0x16FBB8, r2 = 0x40000280; no r1/r2 write before the store)
CA 0x47586  ldr  r3,[r2,#0x4C]   [D3 6C]        ; r3 = u32[0x40000280+0x4C] = u32[0x400002CC]
CA 0x47588  ubfx r3,r3,#9,#4     [C3 F3 43 23]  ; <-- THE CLASS NIBBLE  (live value 7)
CA 0x4758C  strb r3,[r1,#0x1F]   [CB 77]        ; RX template record +0x1F = the class byte
CA 0x475DE  b    #0x47124        [A1 E5]        ; variant re-join
```

* **Why +0x1F is the class byte the gate reads:** `0x1F = 0xC + 0x13` - the template record
  at `fw 0x16FBB8` and the frame descriptor's `rxinfo` block share the layout, so
  template+0x1F is rxinfo[0x13], the descriptor byte the Gclass read shifts right
  (`0x40CCE(frame)-0x1D = slotbase+0x1F`). The class gate's byte and the packer's byte are
  the same field of the same template. [V]
* **Our chip takes the variant:** efuse `0x186` → `u8[u32[0x400002A8]] = 0x86` → the type
  dispatch returns **3**; `sl` is the constant **1** (`mov.w sl,#1` at 0x46EC8, the only
  `sl` writer before the dispatch). The type-1 class pair at 0x4710A/0x47110 is not executed
  on our boot. [V] (the efuse value is [V\*] device-measured in wifi-firmware-re).
* **The template record's only CPU references:** the literal `0x16FBB8` occurs twice in the
  whole image - the packer's `r1` (literal @0x471A0) and the sanity gate at 0x723CE
  (literal @0x723E4, `u8[0x16FBB8] != 0` health check). No code reads +0x1F; the consumer of
  the record is the MAC RX hardware (the no-CPU-per-frame-writer census of the classgate
  lane). [V]
* **Where the live 7 comes from:** `u32[0x400002CC]` = **0x00004F2E** (live read-only pin,
  W3-KNOB fire), bits 9-12 = 7. The firmware itself never writes the RC-config block, the
  host cannot write this register (the W3-KNOB fire: the driver's own iATU-window write left
  the read view at 0x4F2E and disturbed the firmware), and the value is the chip's own
  power-on default. The vendor host stack programs it (stock boots deliver class-1
  management frames). [V\*] / [I]

### 1.3 The patch, byte for byte

The 8-byte window at **file 0x7586** (CA 0x47586) and the only change - replace the
4-byte class extract with a constant 1:

```
source : d3 6c | c3 f3 43 23 | cb 77     ldr r3,[r2,#0x4c] ; ubfx r3,r3,#9,#4 ; strb r3,[r1,#0x1f]
patched: d3 6c | 01 23 00 bf | cb 77     ldr r3,[r2,#0x4c] ; movs r3,#1 ; nop ; strb r3,[r1,#0x1f]
```

`0123` = `movs r3,#1` (the vendor-programmed class), `00bf` = `nop` (keeps the 16-bit Thumb
alignment; the following `strb` at 0x4758C is untouched). The store now writes **1** into
the RX template class byte `fw 0x16FBB8+0x1F` on every boot, for every stamped record.
The KAT asserts the pre/post decode, that the window is exactly two 16-bit instructions in
the middle, that only file 0x7588-0x758B change, and that the ldr/strb bytes are identical.

---

## 2. The placement decision - why the packer, not the gate

The mission asks to pick the safer of (a) patch the gate compares to accept the live class
and (b) patch the packer to stamp 1. **Chosen: (b).** The reasoning, in order of weight:

1. **The gate is not one site, and class 7 is not a gate value.** The literal Gclass compare
   already accepts 7; the only sites that reject 7 are the **two** mgmt class==1 checks
   (0xB9D04, 0xB9D42). Option (a) therefore requires at least two compare rewrites
   (`cmp #0x10` → `cmp #0x70`: `10 2B`→`70 2B` at 0xB9D04 and `10 29`→`70 29` at 0xB9D42),
   not the 0xB9864 pair. And it would permanently redefine the management class as **7** - a
   value no vendor writer emits and outside the class range the RX design uses - while
   **rejecting genuine class-1 management frames** (a latent regression if the class field is
   ever programmed correctly, e.g. by a vendor-stock boot).
2. **Frames that must stay dropped stay dropped - both ways.** Gclass's `{0,3}` drop is a
   deliberate protection: class 0 is unclassified and class 3 is invalid/control, and those
   descriptors must never reach the routing/post path (the chip-manager/dest lookups). PD5
   leaves that gate byte-identical. Option (a) also leaves Gclass intact - but if the
   descriptor class turns out to be 0 rather than 7 (the alternate no-shift model), option
   (a) fixes nothing and its only remedy (accepting 0 at Gclass) would open the unclassified
   frames the gate exists to drop. (b) is fail-safe in that failure mode.
3. **The vendor's own behavior is the target, not a new contract.** A vendor-stock boot
   delivers class-1 management frames, so the vendor's class field is 1 (the only value that
   yields an accepted mgmt frame through the class path) and its template byte is `0x01` -
   precisely the packed byte the packer writes from `ubfx(...,9,4)`. PD5 reproduces the
   vendor-programmed **data**, not a new gate semantic. Whatever transformation the MAC
   applies between the template byte and the descriptor (the lane's standing low-nibble →
   descriptor model; [I]), the vendor's 1 maps to an accepted class by construction; the
   patched 1 is therefore the correct value under every consistent model.
4. **Blast radius.** The packer patch changes one 4-byte instruction in an **init-time** path,
   on the `type != 1` branch only (dead on type-1/2 chips; this image is for this unit), with
   no branch target, no gate and no post-path byte touched. Option (a) changes runtime gate
   logic on the delivery path of every management frame.

**Risk of (b), stated honestly:** if the MAC hardware does not derive the descriptor class
from the template record (i.e. the class byte arrives from somewhere outside the image's
model), the patch is a **no-op** - it cannot make things worse, but it will not deliver
either. The fire discriminates in one boot: the **template stamp probe** (PPD5-1,
`u8 @ phys 0x40827BD7` = identity `fw 0x16FBB8+0x1F`) must read **0x01** (proves the patch
ran and the packer executed), and the **live frame class probe** (PPD5-2, the band-0 list
walk) reads the descriptor's class nibble. If the stamp is 1 but the live class is not 1,
the hardware model is wrong and the next decode is the descriptor source (not another blind
patch). A second residual: the same config word's bits 1-4 feed the template forward-flag
byte (`+0x1D`, live 7); if the transform model holds, the fwd flag's bit6 may set and route
the frame through the forwarded-prep path (`0xB983E bl 0xB2CF4`, failure log `0xA5D`). PD5
does not touch that field (out of scope, and the vendor's fwd programming is unknown); the
fire probes the fwd byte (`u8[slot+0x1D]`) alongside the class and the decision table names
the fallback.

**What the gate-side alternative would look like (documented, NOT applied):**

```
0xB9D04  cmp r3,#0x10  [10 2B] -> cmp r3,#0x70  [70 2B]
0xB9D42  cmp r1,#0x10  [10 29] -> cmp r1,#0x70  [70 29]
(0xB9864 needs no change for class 7; do NOT patch the cbz to accept 0)
```

The recipe contains neither; the KAT asserts the recipe's window is not those sites.

---

## 3. The artifact and the recipe

The recipe follows the `wifi-irq-unmask` schema (`hi5622-fw-patch-recipe/1`, consumed by
`wifi-bench-tooling/tools/fw_patch_builder.py --recipe-file`): pinned source sha256/len,
one window with a source sha16, OUR patch bytes, the exact capstone decode expectation, no
vendor bytes. **Base choice:** the source pin is the **PD4 artifact** (`cfe24bfb...`, the
bench's deployed image), so the recipe is the single delta on top of it and the built file
is exactly PD4 + this one instruction. The KAT re-derives PD4 from the pinned vendor blob
with the sibling lane's committed PD4 recipe and asserts it is byte-identical, then asserts
**route A (PD4 + PD5) == route B (vendor + PD4 recipe + PD5)**; the tooling chain
(`based_on: PD4`) was not used because this builder's `--build` re-applies a chain twice
(`cmd_build` passes `entry["chain"]` to `apply_recipes`, which resolves each parent again →
`recipe-overlap`); recorded for the tooling lane.

| pin | value |
| --- | --- |
| vendor blob (provenance only) | 928,920 B `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base artifact | 928,920 B `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| **PD5 artifact** `/home/shibbityshwab/fwpatch/FIRMWARE.PD5-CLASS.bin` | **928,920 B `36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125`** |
| builder-name twin `FIRMWARE.PD5_CLASS.bin` | same bytes / sha256 (bench tooling grammar has no `-`) |
| recipe window | file 0x7586 len 8, source sha16 `7a8f44e15d238458`, patched `d36c012300bfcb77` |
| manifest | `/home/shibbityshwab/fwpatch/manifest.json` (1 build, source = PD4 pin, `verified: true`) |

---

## 4. The KAT (`--selftest` 84/84 PASS; `--static` 68/68 PASS)

The KAT is device-free and runs on this host (needs the `.provision-venv` capstone 5.0.7 and
the built artifact). It asserts, in three groups:

* **Static (route + sites, 68 checks):** vendor/PD4 pins; PD4 == vendor + committed PD4
  recipe; recipe document (schema/name/source/based_on/one segment/file/len/sha16/patched
  hex/expect); the segment is outside the protected image header; the Gclass decode
  (`cmp #3/beq/cbz` → target 0xB989A, drop set {0,3}) and that the live class 7 is not in
  it; the class-nibble read and normalization; **exactly two** mgmt class==1 checks with
  their drop log ids; the rejected alternative's raw bytes and hypothetical decode; the
  packer head literals (0x40000280 / 0x16FBB8), the template literal census (2 sites), the
  sanity gate; `sl = 1` at 0x46EC8 and no other sl write before the dispatch; the type
  dispatch decode and the type-3 return; the variant class load/extract/store, its re-join,
  and r1/r2 stability; the template+0x1F ↔ rxinfo[0x13] arithmetic and the identity/fold
  phys conversions; the exact pre/post patch decode; the route A == route B full-image
  equality; unchanged length; untouched entry words and exception area; the only diff vs
  PD4 being the 4 patched bytes; all gate instructions byte-identical to PD4.
* **Artifact (full-image):** artifact length/sha256, full-image equality to the route output,
  entry words/exception area untouched, exactly the 4 patched bytes differ from PD4, the
  window bytes equal the recipe's patched_hex, the dash-named and builder-named artifacts
  are identical, the builder manifest binds the artifact; **`fw_patch_builder.py --verify`
  PASS** and **`--verify-manifest` PASS** through the committed CLI.
* **Negative controls:** a flipped patch byte is REFUSED by the builder (`verify-mismatch`);
  an entry-word change is REFUSED.

The KAT result: **84/84 PASS** (`evidence/kat.txt`); the static core re-runs anywhere:
`68/68 PASS` (`evidence/static.txt`).

---

## 5. Corrections and new facts

* **The 0xB9864 gate does not drop class 7.** Its literal drop set is `{0,3}`; the live
  class 7 passes it. The class values the RX design uses are 1 (management) and 2; the
  classgate lane's "1/2 only" is the intended range, not a compare. (The F1 drop is the
  **mgmt** `==1` gate.)
* **There is a second mgmt class==1 check at 0xB9D3C** (log `0x6ED`) - the classgate lane's
  T1 names only 0xB9CFE. Any gate-side patch must change both, which strengthens the case
  for the packer placement.
* **The correct PD4 base path:** the mission's
  `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.PD4.bin` does not
  exist; the byte-identical pinned PD4 (sha256 `cfe24bfb...`) lives at
  `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` (the rescue set's README pins it).
  The recipe source pins the sha, so the path is documentary only.
* **`sl = 1` is now [V]** (`mov.w sl,#1` at CA 0x46EC8, no other sl writer before the
  dispatch at 0x470B4); the classgate3 lane had it as an assertion without the constant's
  site.
* **The builder's `based_on` chaining is broken for this use** (double apply of the chain
  in `cmd_build`); the lane uses the PD4 artifact as the pinned source instead and records
  the limitation. (PD2/PD3/PD3B/PD4 are all `based_on: null`, so this is the first lane to
  hit it.)
* **The class field really is host-unwritable** (W3-KNOB fire, 2026-11-28 14:20): the
  firmware-side template stamp is the only remaining lever - this lane uses it.

## 6. What would falsify this report

* PPD5-1 reads the identity template byte `0x40827BD7` != `0x01` after a PD5 boot → the
  packer patch did not take (wrong variant/path, or the packer did not execute) - stop and
  re-decode; do not loop boots.
* PPD5-1 reads `0x01` but PPD5-2 reads a live descriptor class != 1 → the hardware does not
  derive the class from the template stamp; the placement is wrong (fail-safe no-op) - the
  next decode is the descriptor class source, not a gate patch.
* PPD5-2 reads class 1, the auth stimulus delivers g1 id13 > 0, golden:1/mask 0 → **PASS** -
  the F1's last gate is closed.
* PPD5-2 reads class 1, no delivery, `+0xCC0/+0xCC1` move and `+0xCC5` 0 → the class is not
  the last drop: the classgate decision table's S3-S6 / fwd-flag branch (read `info[2]`,
  `info[4]`, `u8[chip+0x5E]`, and the fwd byte bit6).
* A live read of the template byte that contradicts the config field (low nibble !=
  `(u32[0x400002CC]>>9)&0xF` on a vendor/PD4 boot) → the template/slot mapping is wrong;
  stop and re-derive (never judge the fix on one read).

## 7. Safety (this lane touched no device)

Read-only static analysis of local images; no network, no router contact, no `/dev/mem`, no
register writes. The patched artifact stays outside the repos
(`/home/shibbityshwab/fwpatch/`); the tracked lane carries only the recipe (offsets, sha16s,
OUR patch bytes), the docs and the logs. The fire (Lead only, human at the bench, recovery
armed) is in [FIRE-RECIPE.md](FIRE-RECIPE.md): it only loads a firmware file - no flash, no
register write; rollback is the PD4 load line. Never write CA `0x400392F0`; never read the
RC misc window (`0x4016xxxx` / host `0x10160000`-class); never write `0x400002CC` (the W3
line is closed).

## 8. PD5 fire result (negative) and PD5B-MGMT (the diagnostic)

**The PD5 fire (2026-11-28, bench, the Lead):** `FIRMWARE.PD5-CLASS.bin`
(`36aded21...1125`) loaded with `fw_path=hi_wifi/FIRMWARE.PD5-CLASS.bin`; the AP beaconed,
page golden:1 / mask 0, **PPD5-1 read the identity template byte `0x01`** - the packer patch
landed exactly as designed - and the auth stimulus still produced **0 host g1 id13**. The
template stamp therefore does **not** propagate to the live per-frame descriptor class: the
section-1.2 [I] step (the MAC deriving the descriptor class from the record the packer
stamps) is **falsified**. The remaining in-image class source is the config word / register
path (the MAC stamping from `u32[0x400002CC]` bits 9-12 = 7), which is why the live class
stays 7 - the model the gate-side alternative (a) was always about. Falsifier 2 of section 6
has fired: re-decode the descriptor class source; do not loop boots.

**PD5B-MGMT - the diagnostic (artifact `8cbcb8fd...a6f34`, 928,920 B):** the lane's
documented alternative, built on the **PD4 base** (no packer change, so the test is
independent of the stamp-propagation question): rewrite **only** the two management
`class==1` compares to accept the live class 7.

```
Gmgmt #1  CA 0xB9D04  file 0x79D04  `10 2b` -> `70 2b`   cmp r3,#0x10 -> cmp r3,#0x70
Gmgmt #2  CA 0xB9D42  file 0x79D42  `10 29` -> `70 29`   cmp r1,#0x10 -> cmp r1,#0x70
(recipe PD5B-MGMT.recipe.json, source = the PD4 pin, two non-overlapping 2-byte windows;
 the Gclass `{0,3}` drop and every other gate instruction stay byte-identical; only two
 bytes differ from PD4: file 0x79D04 and 0x79D42)
```

KAT `--selftest-pd5b` **68/68 PASS**: the two compare sites pre/post (capstone), the
unchanged `and`/`beq` and the Gclass drop bytes, the complete two-site class-mask census, the
route A == route B full-image equality, unchanged length, untouched entry words/exception
area, only-diff-vs-PD4, full-image `--verify` PASS, `--verify-manifest` 2/2 PASS (both
builds), tamper negatives. Pins: recipe [PD5B-MGMT.recipe.json](PD5B-MGMT.recipe.json),
artifact `/home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin` (twin `FIRMWARE.PD5B_MGMT.bin`),
manifest 2 builds.

**What the fire decides:** PASS (host g1 id13 > 0) proves the management class check **was**
the last gate and the live class is 7; frames staying 0 proves the management class check is
**not** the last gate - with the live-class probe separating "downstream of the checks"
(class 7: S3-S6/fwd/post) from "never reached" (class 0: the Gclass `{0,3}` drop). The
diagnostic image is **not a candidate fix** (its rewritten compares reject genuine class-1/2
management frames); it is retired after the test and the box returns to the PD4 load line.
Procedure: [FIRE-RECIPE-PD5B.md](FIRE-RECIPE-PD5B.md).
