# REPORT - the 0x0065 VAP start's beacon staging: why entry1+0x48 stayed 0, and the boot-safe fix

**Lane:** `wifi-beacon-stage`, 2026-11-30 (repo-ledger clock). **HOST-ONLY**:
static decode of the pinned local firmware + a device-free KAT + an arm-gated
firmware cave built OUTSIDE every git repository. No device was contacted, no
register written from this lane, no image flashed. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md).

Grades: **[V]** re-derived here from the pinned image by the committed tool
(`--selftest` **90/90 PASS**, [evidence/selftest.txt](evidence/selftest.txt));
**[V\*]** a bench datum from a committed lane / the ledger (quoted, not
re-assumed); **[I]** inference; **[U]** needs a device read. **CA = file offset
+ 0x40000** of the pinned `FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`).

Companion lanes: [`../wifi-5g-tbtt/`](../wifi-5g-tbtt/REPORT.md) (the per-link
SMAC control block and the corrected DTCM window), [`../wifi-fw-wheel/`](../wifi-fw-wheel/REPORT.md)
(the sub-3 beacon build/submit and the interval stamp), [`../wifi-beacon-state-0065/`](../wifi-beacon-state-0065/REPORT.md)
(the 0x0065 worker's beacon-state creation), [`../wifi-fw-record-apply/`](../wifi-fw-record-apply/REPORT.md)
(the PD17 arm-gated cave pattern this lane reuses).

---

## 0. THE ANSWER (one paragraph)

The beacon-descriptor slot `entry+0x48 = translate(beacon record+0x20)` is
written by **one** straight-line 12-byte tail of the key-0x0065 VAP-start
worker (CA `0x46708` `add.w r0,sb,#0x20` → `0x4670C bl 0xEE394` → `0x46710
ldr r5,[perlink+0x6BC]` → `0x46714 str r0,[r5]`), and that tail is reachable
**only if the worker's beacon-state block runs at all**. The block's gates are
exactly five, in order: (G0) the VAP/module ctx resolves at `0x463AE`
(`0x961AE(u8[mctx])`, else return 100); (G1) the band object `u32[ctx+0x4B8]`
is non-zero at `0x463D4` (else return 100); **(G2) the per-link
`u32[ctx+0x4B0]` is non-zero at `0x46450`** (else it logs id `0xFA` and skips
the whole block); (G3) `u8[perlink+0x6C6] != 1` at `0x464F2`; and (G4/G5) the
two allocations `0xBF128(0x118)` / `0xBF128(0x5C)` succeed. The code is
**band-symmetric**: the only per-band selector anywhere in the path is the
boot-written index byte `u8[perlink+1]`, and it reads 1 on band 1. The live
2026-11-29 20:00 probe separates the gates: the band-1 per-link's `+0x6C4`
dword reads **0** (`0x4082E0DC`, P5) - i.e. the 280-B beacon record was
**never created** - so the skip is *before* the record, and it cannot be G3
(whose state precondition is that record). What remains is G2, with G0/G1 and
the two allocations the only alternatives; and the *only* writer that feeds G2
is the key-0x0064 create/VAP-add bind at CA `0x44BBC`
(`ctx+0x4B0 = u32[bandobj+0x1A00]`, `ctx+0x4B8 = bandobj`), which is
conditional on the band's publish word but **not on any band-1 property** - so
the 5G skip is a module-context/ordering state (the bind absent or a different
module ctx), not a per-band firmware gate. Two numbers corrected: the "healthy"
`+0x116 = 0x64` is arithmetically unreachable from the stamp instruction
(`0xA3ABE ldrh` + `0xA3AC0 lsrs #0xa` → `u16 >> 10` ∈ 0..63), and the observed
`0x01` is consistent with the build *having run* (band 0's control byte is 0 on
that boot because no 2.4 GHz AP ran); the staging gate is `+0x48`, not
`+0x116`. **The fix shipped here is PD18: a 4-byte hook at CA `0x46450` into a
44-byte ARM-GATED CAVE** that, when *armed*, and *only when the vendor would
skip anyway* (`ctx+0x4B0 == 0`), completes the bind from the already-bound band
object (`[[ctx+0x4B8]+0x1A00]`) and returns; unarmed, it re-executes the
vendor's own load and returns - boot behaviour is byte-identical by
construction. Built on PD4, pinned sha256 `ef42c9ed…4a1d`, KAT 90/90, builder
verify + manifest verify PASS. Fallback/cheaper control: the same two words
written from the host (RAM-only, reversible) before the 0x0065.

---

## 1. The staging decode, instruction by instruction [V]

### 1.1 The worker and the two early returns

`key 0x0065 -> worker CA 0x46394` (dispatch pinned by
[`../wifi-vap-start/`](../wifi-vap-start/REPORT.md) §0.3). Head:

```
0x46394  push.w {r4-r8,sb,sl,fp,lr} ; r4 = mctx (the message's module object)
0x463A8  ldrb  r3,[r4,#0xE] ; 0x463AA ldrb r0,[r4]
0x463AE  bl    0x961AE               ; G0: the module/VAP ctx by u8[mctx]
0x463B4  cbnz  r0,0x463D4            ; 0 -> log 0x517, return 100
0x463D4  ldr.w sl,[r4,#0x4B8]        ; G1: the band object (the 0x0064 bind)
0x463D8  cmp.w sl,#0 ; 0x463DC bne   ; 0 -> log 0x51E, return 100
```

Note what G1 means: the *same* store that installed `ctx+0x4B0` installed
`ctx+0x4B8` (CA `0x44BBC`/`0x44BC2`), so in the vendor's own state the two are
non-zero together - the only way to see `+0x4B8 != 0, +0x4B0 == 0` is a
torn/partial update, which is exactly what a later `+0x4B0` clear (CA
`0x4490E`, the `0x900` error path, and the whole-image census in
[TABLES.md](TABLES.md) T3) or an ordering window can produce.

### 1.2 The beacon-state block and the gate G2

```
0x463EC  ldrb r3,[r5,#2] ; 0x463F0 strb r3,[r4,#0x11]   ; body[2] = the start's band
0x463F2  ldrb r3,[r5,#3] ; 0x463F4 strb r3,[r4,#0x12]   ; body[3] = the field byte
0x463F6  ldr  r3,[r5,#4] ; 0x463F8 str.w r3,[r4,#0x444] ; body[4..7] = the vap+0x414 word
0x463FC  ldrb r1,[r5,#1] ; 0x463FE bl 0xD4048           ; the VAP FSM start transition
0x46408  ldrb r3,[r4,#4] ; cmp #2                       ; the AP type -> the G12 latch
0x4641E  r5 = sl+0x1A00 ; ldr r3,[r5]                   ; the band's publish word
0x46428  cbnz r3,...     ; 0 -> log 0x363 (warn only)
0x46438  0xF593C(u32[ctx+0x4AC], u8[ctx+4])             ; the start helper
0x46440  ldr r3,[r5] ; 0x46442 cmp #0 ; 0x46444 bne 0x464E0
                                                        ; != 0 -> bandobj+0x13BC = 0xFF, log 0x374
0x46450  ldr.w r6,[r8,#0x4B0]                           ; <<< G2: THE PER-LINK
0x46454  cmp r6,#0 ; 0x46456 bne 0x464F2                ; != 0 -> the beacon state
0x46458  movs r1,#0xFA ; 0x4645C log                    ; == 0 -> LOG 0xFA, SKIP EVERYTHING
0x46460  ...the tail (0x46460..: the band-start sub-tail via 0x4A0/0x49C)
```

The `0x464E0` branch on the *publish word* is a warning only (`bandobj+0x13BC =
0xFF`, log `0x374`) - it does **not** skip. All skip logic in the block is G2,
G3 and the two allocations.

### 1.3 The block's stores and the staged slot

```
0x464F2  ldrb.w r3,[r6,#0x6C6] ; cmp #1 ; beq 0x46460    ; G3: state exists -> skip
0x4650A  0xBF128(..,0x118,..) -> sb (the beacon record)  ; G4: NULL -> log 0x106, skip
0x46530  0xBF128(..,0x5C,..)  -> r7 (the 92-B descriptor); G5: NULL -> log 0x10F, skip
0x46588  strh.w r3(=16),[r6,#0x6C4]        ; the record's presence marker
0x46590  str.w  r7,[r6,#0x6C0]             ; the descriptor
0x46596  str.w  sb,[r6,#0x6B8]             ; the 280-B beacon record
0x4659A  strb.w r3(=1),[r6,#0x6C6]         ; "beacon state exists"
0x465A6  0x961AE(u8[mctx]) -> fp ; if fp==0 or u32[fp+0x4AC]==0 -> skip the FRAME ONLY
0x465CC..0x46704  the 0x310-B beacon frame build (template 0xB5290, 0xB7208, queue 0xB3018)
0x465CA  b 0x46708                         ; the no-frame path REJOINS the staging tail
0x46708  add.w  r0,sb,#0x20                ; the record's descriptor part
0x4670C  bl     0xEE394                    ; CPU -> device address
0x46710  ldr.w  r5,[r6,#0x6BC]             ; the boot-published slot = &entry+0x48
0x46714  str    r0,[r5]                    ; <<< THE STAGING
0x46716  b      0x46460                    ; the tail
```

The record itself is filled by the template call `0xB5290` at `0x466CE`:
`record+8 = u32[src+0xC]`, **`record+0xB4 = translate(u32[src+8])`** (the
beacon frame's device address) and **`record+0xB8 = u16[src+0x1C]`** (the
length) [V, KAT R1-R3], so the SMAC's fetch chain is `entry+0x48 ->
record+0x20 -> record+0xB4/0xB8`.

**No gate exists between `0x4659A` and `0x46708` except the frame-build branch,
and that branch rejoins the same store** [V, KAT G21]. Therefore:
`entry+0x48 != 0` ⟺ the block ran past G2/G3/G4/G5. Since `+0x48` is also the
*only* thing the SMAC fetches for the beacon (the `0x0065` is the only writer;
the VAP stop CA `0x8702A` is the only clearer), a zero `+0x48` on a live
band-1 boot is proof that **the block was skipped at G2/G3/G4/G5 or the worker
returned at G0/G1** - never "the store executed with a zero value".

### 1.4 The slot pointer: correct for band 1 [V]

The slot `perlink+0x6BC` is boot-published per band by the SMAC init CA
`0xD3BDC` as `&entry + 0x48` with `entry = 0x416480 + 0x118*u8[perlink+1]`.
The index byte is written at CA `0xD1D66` as `min(band,1)`. So on band 1 the
slot is CA `0x4165E0` (host phys `0x401D65E0`) - and it *is* the live value
(2026-11-27 13:00 probe: `perlink+0x6BC = 0x4165E0`) [V\*]. A wrong slot was a
candidate and is excluded.

### 1.5 The 0x0064 bind: the only writer that can open G2 [V]

```
0x44B6C  ldrb r1,[r7,#0x12]              ; body[0x12] = the band field
0x44B6E  ldrb r0,[r4,#2]                 ; u8[ctx+2] (0 on the live path)
0x44B70  bl   0xA4FC8                    ; bandobj = 0x15CA08 + 0x1B68*band
0x44B76  add.w r1,r0,#0x1A00 ; ldr r3,[r1]   ; the band's publish word
0x44B7C  cbnz r3,0x44BBC                 ; 0 -> log 0x2CC, return 0x8B2D
0x44BBC  str.w r3,[r4,#0x4B0]            ; ctx+0x4B0 = u32[bandobj+0x1A00]
0x44BC2  str.w r0,[r4,#0x4B8]            ; ctx+0x4B8 = bandobj
0x44BC6  str.w r3,[r4,#0x4B4]            ; ctx+0x4B4 = the 0xB1D90 helper
```

`0xA4FC8(0, band)` returns `0x15CA08 + 0x1B68*band` (band 1 → `0x15E570`);
the publish word `u32[bandobj+0x1A00]` is `0x175A18` on band 1 (live, twice:
2026-11-27 05:00 and 2026-11-28 13:30) [V\*]. So the bind *can* open G2 on
band 1, and it did on the 2026-11-28 13:30 beaconfix3 boot, where the record
was present (`perlink+0x6C4 = 16, +0x6C6 = 1`, and the same block publishes
`+0x48`) [V\*].

## 2. The band-0 vs band-1 comparison: what actually differs

| object | band 0 | band 1 | verdict |
| --- | --- | --- | --- |
| the 0x0065 code path | identical | identical | the code is band-agnostic; the only selector is `u8[perlink+1]` [V] |
| index byte `u8[perlink+1]` | 0 | **1 (live P4)** | correct; G2/G3 do not read it [V/V\*] |
| the `+0x48` slot pointer `perlink+0x6BC` | `&entry0+0x48` | `&entry1+0x48` = `0x4165E0` | correct for band 1 (live) [V\*] |
| the band publish word `u32[bandobj+0x1A00]` | `0x174BF0` | `0x175A18` | both live, band-symmetric [V\*] |
| `ctx+0x4B8` / `ctx+0x4B0` | written by the 0x0064 bind | same store | the 5G boot read `perlink=0x00175a18` on the working 5G line [V\*] |
| the beacon record `+0x6C4 dword` | 0 (no 2.4 AP that boot) | **0 (P5)** | **the block was skipped for band 1 on the 20:00 boot** |
| the interval stamp `+0x116` | 0 (build never ran) | **0x01** | the build *did* run (see §3) |
| the 0x0065's start band field | body[2] | body[2] | the same builder; not a gate before G2 [V] |

**So the 5G's difference is a state difference on the module context, not a
band property**: the boot/SMAC/per-link/band objects are symmetric and live;
the staging block was skipped before the record existed. The three candidate
gates and how the fire discriminates them are in §6.

## 3. Two probe-arithmetic corrections [V, KAT S10]

1. **`+0x116 = 0x64` is not a valid healthy target.** The stamp is
   `0xA3ABE ldrh r3,[state+0x34]` then `0xA3AC0 lsrs r3,#0xa`, i.e. a
   **u16 >> 10 = 0..63**; 100 TU cannot be produced by that instruction. The
   `../wifi-5g-tbtt` recipe's `0x64` expectation is arithmetically wrong, and
   a fire must not fail on it. The stage's health datum is `+0x48 != 0` plus
   the on-air beacon; `+0x116` is compared to the **band-0 control in the same
   boot** (both zero means neither band's build ran; band1 nonzero and band0
   zero means band 1's build ran and band 0 had no AP).
2. **`+0x116 = 0x01` is evidence the build ran**, not evidence of failure:
   on the 20:00 boot band 0's `+0x116` is 0 (no 2.4 AP) while band 1's is 1,
   and the build only stamps when the band's publish word is non-zero
   (`0xA3AC2 bne`) - so the sub-3 path executed for band 1. The stamp's *unit*
   is [U] (`state+0x34` is the build-interval word; `u16>>10` is what it is).

## 4. The gates that remain, and what ranks them

| gate | evidence for | evidence against | discriminator |
| --- | --- | --- | --- |
| **G2 `ctx+0x4B0 == 0`** | it is the only skip gate that leaves no record; the 0x0064 bind is conditional and asynchronous; the 2.4 campaign already measured a `+0x4B0 == 0` window (ledger 2026-11-29 07:50/09:45) | on the 11-28 13:30 5G boot the bind was present (`perlink=0x00175a18` printed at the vap-add post) | **read `ctx+0x4B0` pre-start (`0x407D1C08`)**; the UART id `0xFA` proves it |
| G0 the VAP ctx | would return 100 (the start would be a no-op) | the AP was up in other 5G boots | UART id `0x517` |
| G1 `ctx+0x4B8 == 0` | would return 100 | it is written with G2's word; the band object was live on 11-27/28 | UART id `0x51E` + the same pre-start read |
| G4/G5 the allocations | the 20:00 boot ran the W-PD12C slot zero; pool pressure is plausible | no direct evidence | UART ids `0x106`/`0x10F` |

The cheap, decisive read is `ctx+0x4B0` **before** the 0x0065 plus the UART
log ids; the fire recipe orders them that way.

## 5. The fix: PD18 (the arm-gated cave), plus two alternatives

### 5.1 (b) PD18 - chosen and built: an ARM-GATED CAVE at the G2 hook

House pattern (PD11/PD5C/PD17): a 4-byte hook into a zero static-data gap and a
cave that behaves like the vendor unless the arm cell says `0x5A`.

* **S1 - the hook, CA `0x46450`** (file `0x6450`), the vendor
  `ldr.w r6,[r8,#0x4b0]` (4 B) → `bl 0x108280`. The cave returns into
  `0x46454 cmp r6,#0`, so the vendor's branch structure, the log-0xfa skip and
  the whole following block are untouched.
* **S2 - the cave, CA `0x108280`** (file `0xC8280`), 44 B inside the PD4 zero
  gap `[0x108197,0x108413)`, clear of the PD4 stub cave (`0x108240..0x10827D`),
  PD11 (`0x1082C0..0x108391`) and PD17 (`0x1083A0..0x1083E7`):

```
108280  ldr.w r6,[r8,#0x4b0]      ; the vendor value
108284  cbnz  r6,.done            ; present -> identical behaviour
108286  ldr   r0,[pc,#0x1c]       ; -> the arm-cell pointer (literal 0x1082A4)
108288  ldrb  r0,[r0]             ; the arm byte
10828A  cmp   r0,#0x5a
10828C  bne   .done               ; UNARMED -> identical behaviour
10828E  ldr.w r2,[r8,#0x4b8]      ; the band object the 0x0064 bind installed
108292  cbz   r2,.done
108294  movw  r3,#0x1a00
108298  ldr   r6,[r2,r3]          ; = u32[bandobj+0x1A00] (the band's per-link)
10829A  cbz   r6,.done
10829C  str.w r6,[r8,#0x4b0]      ; complete the bind the vendor would skip
1082A0  bx    lr                  ; -> 0x46454
```

  Arm cell CA `0x1082A8` (host phys **`0x407C02A8`**), zero in the image; the
  host writes `0x5A` after the firmware load.
* **Properties.** (i) Unarmed: the cave executes the vendor load and returns -
  the gate decision is bit-identical. (ii) Armed but `ctx+0x4B0 != 0` (the
  normal 2.4 GHz and the working 5G boots): the first `cbnz` exits - the new
  code is dead. (iii) Armed and `ctx+0x4B0 == 0`: it stores exactly what the
  vendor's own CA `0x44BBC` bind would have stored for that band (the
  `[[ctx+0x4B8]+0x1A00]` word), which is *strictly* new behaviour only on a
  boot where the vendor was going to skip the staging anyway. It cannot
  "fabricate" a state: the value comes from the live band object, and no other
  vendor path observes `+0x4B0` in a way this changes (the 0x0065 is the
  reader in this path).
* **Scope/limits.** The cave fixes G2 only. If the boot's skip is G0/G1 or an
  allocation, the cave is a no-op and the UART ids say so (the fire's
  decision row).

### 5.2 (a) the HOST-WRITE - the cheaper control rung

The same two words are host-reachable and the values are computable from
readable structures:

| word | host phys | value |
| --- | --- | --- |
| `ctx+0x4B0` | `0x407D1C08` | `u32[band1obj+0x1A00]` = read at `0x40817F70` (expected `0x00175A18`) |
| `ctx+0x4B8` | `0x407D1C10` | `0x0015E570` (the band-1 object, `0xA4FC8(0,1)`) |

Write them only when `0x407D1C08` reads 0, immediately **before** the 0x0065
(the 0x0064's bind would otherwise overwrite them). This is the same class as
the proven role/chain-A/mode-byte host writes; RAM only, reversible by a power
cycle. It is the **C0 rung**: if `+0x48` becomes non-zero, G2 is confirmed and
PD18 is the durable form of the same fix; if not, G2 is exonerated and the log
ids decide.

### 5.3 (c) the HOST-MESSAGE re-trigger - not recommended first

Re-posting the key-0x0064 VAP-add after the C2 and before the single 0x0065
would re-run the vendor bind. It is real (the bind is the vendor's own code)
but it re-opens the double-start self-teardown the
[`../wifi-beacon-state-0065/`](../wifi-beacon-state-0065/REPORT.md) §6 lane
measured, and it cannot help if the skip is G0/G1. Keep as a last rung.

## 6. What the fire must show

| # | rung | mechanism | PASS |
| --- | --- | --- | --- |
| C0 | the read-only gate pack before the 5G AP start | bar0read only | the row is chosen: `ctx+0x4B0` 0 or not; the UART ids; `+0x6C4`, `+0x48`, `+0x116` on both bands |
| C1 | PD18 **unarmed** + the standard 5G line | the vendor image + 4 dead bytes | page golden:1 / mask 0, AP-ENABLED, 2.4 and 5G unchanged (boot-safety control) |
| C2 | PD18 **armed** (`0x407C02A8 = 0x5A`) + the same line | the cave completes the bind | `entry1+0x48 != 0` + the band-1 record (`per-link+0x6C4 = 0x00010010`) + **the 5200 MHz beacon in the external observer scan** |
| C3 | the host-write instead of PD18 (PD4 unpatched) | two pre-start RAM words | the same PASS; if C3 and C2 both pass, keep PD18 |

Full procedure, probes and stop rules: [FIRE-RECIPE.md](FIRE-RECIPE.md).

## 7. Build, KAT, pins

| item | value |
| --- | --- |
| recipe | [PD18.recipe.json](PD18.recipe.json) (schema `hi5622-fw-patch-recipe/1`, 2 segments) |
| base | PD4 `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, sha256 `cfe24bfb…037b1` |
| artifact | `/home/shibbityshwab/beaconstage/FIRMWARE.PD18.bin`, 928,920 B, sha256 **`ef42c9ed08961522abf65941b09bec3d69aa5ca65646598bf7a961e585441a1d`** |
| builder | `../wifi-bench-tooling/tools/fw_patch_builder.py --fw <PD4> --allow-other-source --recipe-file PD18.recipe.json --deploy-name FIRMWARE.PD18.bin --build PD18` |
| verify | `--verify` PASS, `--verify-manifest` PASS ([evidence/build.txt](evidence/build.txt)) |
| KAT | `--selftest` **90/90 PASS** - every gate instruction, the bind, the build stamp, the stop clears, the host phys, the cave's 13 instructions, the arm cell zero, the whole-image diff window, the recipe round-trip, the PD18 sha |
| diff | PD18 differs from PD4 at the hook window (4 B) and the cave window (44 B) only [KAT D13] |
| protected areas | none of the entry words / exception area / live handler table / PD4 windows are touched |

## 8. Honest limits

* **The exact skipped gate is not statically provable.** The decode proves the
  gate *set*; the live probe excludes G3 (`+0x6C4 = 0` means no record) and
  ranks G2 first. The fire's C0 row + the UART ids settle it. PD18 is both the
  fix and the discriminator for G2.
* **G1 is not fixable by this cave** (the worker returns before the hook); a
  `ctx+0x4B8 == 0` boot needs the host-write rung or the create re-post.
* **The interval stamp unit is [U]**; the `+0x116` KAT asserts the instruction
  and the 0..63 range, not the vendor's intended unit.
* The cave's correctness rests on the vendor's own bind semantics
  (`ctx+0x4B0 = u32[[ctx+0x4B8]+0x1A00]`), re-derived here at CA `0x44BBC`; it
  does not validate the per-link record itself beyond what the vendor block
  does with it.
* No device was contacted; no image was flashed. The fire is the Lead's.

## 9. Reproduction

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-beacon-stage
$PY $L/tools/wifi_beacon_stage_re.py --selftest    # 90/90 PASS, exit 0
$PY $L/tools/wifi_beacon_stage_re.py --decode      # = evidence/decode.txt
$PY $L/tools/wifi_beacon_stage_re.py --tables      # = evidence/tables.txt
$PY $L/tools/wifi_beacon_stage_re.py --probes      # = evidence/probes.txt
$PY $L/tools/wifi_beacon_stage_re.py --build       # rebuild + verify PD18 (outside the repo)
```

The pinned firmware and PD4 stay local and uncommitted (`HI5622_FW` /
`HI5622_PD4` override). The tool never writes an image into a git repository
and never prints vendor firmware bytes.
