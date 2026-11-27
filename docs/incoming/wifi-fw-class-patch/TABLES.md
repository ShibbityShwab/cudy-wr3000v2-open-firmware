# TABLES - PD5-CLASS: sites, class matrix, packer field map, recipe, pins, probes

**Lane:** wifi-fw-class-patch (HOST-ONLY). Base = the pinned PD4 artifact (928,920 B,
sha256 `cfe24bfb...`); CA = file offset + 0x40000. Every row is asserted by
[tools/pd5_class_patch_re.py](tools/pd5_class_patch_re.py) `--selftest` (84/84) or
`--static` (68/68). Grades: [V] re-derived here, [V\*] committed lane / bench, [I]
inference, [U] needs a device read.

## T1 - the two candidate sites

| site | CA | bytes | meaning | executed on our boot |
| --- | ---: | --- | --- | --- |
| Gclass read | 0xB982A / 0xB9832 | `10 f8 1d 4c` / `24 09` | class byte = u8[slot+0x1F] ; high nibble | yes |
| **Gclass compare** | **0xB9864-0xB9868** | `03 2c` `18 d0` `bc b1` | `cmp r4,#3` / `beq 0xB989A` / `cbz r4,0xB989A` → DROP **{0,3}** | yes (7 passes) |
| Gclass drop block | 0xB989A | - | log 0xA6A, 0xC510A free, return 0x8B2D, **no counter** | on class 0/3 |
| normalization | 0xB99CC-0xB99E8 | - | puts the class nibble into rxinfo[8] bits 4-7 | yes |
| **Gmgmt #1** | **0xB9CFE-0xB9D06** | `2a 7a` `02 f0 f0 03` `10 2b` `06 d0` | rxinfo[8]&0xF0 == 0x10 (class **1**) else log 0x984 | yes (7 fails) |
| **Gmgmt #2** | **0xB9D3C-0xB9D44** | `02 7a` `02 f0 f0 01` `10 29` `03 d0` | the same class==1 check again; else log 0x6ED | after #1 passes |
| mgmt drop tail | 0xB9DB4 | - | log 0xA2E, return 0x8B2D, **no counter** | both failures |
| packer head | 0x46F84 / 0x46F86 | `85 4a` / `86 49` | r2 = 0x40000280 (lits @0x4719C), r1 = 0x16FBB8 (lit @0x471A0) | yes (init) |
| `sl` constant | 0x46EC8 | `4f f0 01 0a` | `mov.w sl,#1` (the type dispatch compares the chip type to it) | yes |
| type dispatch | 0x470B0-0x470B6 | `f9 f7 56 fe` `50 45` `40 f0 39 82` | `bl 0x40D60` ; `cmp r0,sl` ; `bne.w 0x4752C` | type 3 → variant |
| variant class load | 0x47586 | `d3 6c` | `ldr r3,[r2,#0x4C]` = u32[0x400002CC] | yes (type 3) |
| **variant class extract** | **0x47588** | `c3 f3 43 23` | `ubfx r3,r3,#9,#4` = the live class 7 | **the patched instruction** |
| variant class store | 0x4758C | `cb 77` | `strb r3,[r1,#0x1F]` → template `fw 0x16FBB8+0x1F` | yes |
| variant re-join | 0x475DE | `a1 e5` | `b 0x47124` | yes |
| type-1 class pair | 0x4710A-0x47110 | - | 0x400002C4 bits 12-15 class store (type-1 only) | **skipped** |

## T2 - the class matrix (what must stay true)

Producible class sources: the 4-bit config field (via the template) and the vendor's
programmed value. The gate semantics that must remain:

| class nibble | Gclass (0xB9864) | Gmgmt #1 (0xB9CFE) | Gmgmt #2 (0xB9D3C) | delivery |
| ---: | --- | --- | --- | --- |
| 0 | **DROP-ALL** (log 0xA6A, free list) | - | - | never (unclassified) |
| **1** | pass | **pass** | **pass** | **mgmt path (the vendor value)** |
| 2 | pass | **drop** (log 0x984) | - | not a mgmt deliverable (the other MAC class) |
| 3 | **DROP-ALL** (invalid/control) | - | - | never |
| 4..15 | pass (literal code) | **drop** | - | not producible by the vendor; live 7 lands here |

PD5 makes the template stamp 1, so the frame class is 1 - the only row that delivers - and
T2 is unchanged. The gate-side alternative would have made row 7 pass and row 1 drop.

## T3 - the packer field map (type-3 variant, template `fw 0x16FBB8`)

| template byte | source (r2 = 0x40000280) | CA (store) | note |
| ---: | --- | ---: | --- |
| +0x1A | 0x400002C8 bits 5-8 | 0x475B0 | |
| +0x1B | 0x400002C8 bits 9-12 | 0x47594 | |
| +0x1C | 0x400002C8 bits 13-15 \| 0x400002CC bit0<<3 | 0x475C2 | |
| +0x1D | 0x400002CC bits 1-4 | 0x475CA | the forward-flag byte source (live 7) |
| +0x1E | 0x400002CC bits 5-8 | 0x475D2 | |
| **+0x1F** | **0x400002CC bits 9-12** | **0x4758C** | **the class byte - PD5 forces 1** |
| +0x20 | 0x400002D0 bits 13-15 \| 0x400002D0 bit0<<3 | 0x4753C | |
| +0x21..+0x23 | 0x400002D0 bits 1-4 / 5-8 / 9-12 | 0x4755A/0x47550/0x47546 | |
| +0x24..+0x27 | 0x400002A4 bits 0-3 / 4-7 / 8-11 / 12-15 | 0x47564/6E/78/82 | |
| +0x28 | 0x400002D0 bits 13-15 \| 0x400002D4 bit0<<3 | 0x475A6 | |
| +0x29 | 0x400002D4 bits 1-4 | 0x475DA | |
| +0x2A/+0x2B | 0x400002D4 (sub-cases 0x475FE/0x47604) | - | not on the main variant path |

The `0x400002C4` bits 12-15 store at 0x46FF2 (+5, the pool `{class,flavor}` byte) is on ALL
types and is **not** the class byte on our chip - do not patch it (the classgate3 refutation
of the 0x1298 write).

## T4 - the recipe window (the only change)

| file | len | source sha16 | source hex | patched hex | decode (patched) |
| ---: | ---: | --- | --- | --- | --- |
| 0x7586 | 8 | `7a8f44e15d238458` | `d36cc3f34323cb77` | `d36c012300bfcb77` | `ldr r3,[r2,#0x4c] ; movs r3,#1 ; nop ; strb r3,[r1,#0x1f]` |

Changed bytes: file 0x7588-0x758B only (`c3 f3 43 23` → `01 23 00 bf`). CA 0x47586-0x4758D.
The window is far above the protected image header (file 0x00-0x4F) and does not overlap the
PD4 segments (file 0x916A / 0xC8240).

## T5 - pins

| item | path | size | sha256 |
| --- | --- | ---: | --- |
| vendor blob (provenance) | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` | 928,920 | `7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b` |
| PD4 base | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` | 928,920 | `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| **PD5 artifact** | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5-CLASS.bin` | 928,920 | `36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125` |
| PD5 builder-name twin | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5_CLASS.bin` | 928,920 | same bytes / sha256 |
| manifest | `/home/shibbityshwab/fwpatch/manifest.json` | - | binds the artifact, source = PD4 pin |
| recipe | `opensource/docs/incoming/wifi-fw-class-patch/PD5-CLASS.recipe.json` | - | window sha16 `7a8f44e15d238458` |

## T6 - fire probe conversions (identity / folded windows)

| probe | item | CA / fw | phys | BAR0 | expected |
| --- | --- | --- | --- | --- | --- |
| PPD5-1 | template class byte (identity) | fw 0x16FBB8+0x1F | **0x40827BD7** | 0x827BD7 | **0x01** on PD5 (was 0x07/unknown); low nibble |
| PPD5-1b | window control (the falsified fold) | fw +0x60000+0x1F | 0x40887BD7 | 0x887BD7 | 0xff (unmapped - not a verdict) |
| PPD5-2 | live descriptor class byte | slotbase+0x1F | band-0 list walk | - | high nibble **1** (class) / bit6 of slot+0x1D = fwd |
| PPD5-3 | the config word (informational) | 0x400002CC | 0x403B82CC | 0x3B82CC | `0x00004F2E` (class field stays 7; **never write**) |
| P24 | descriptor/counter ladder | band0 +0xCC0.. | 0x4082D8B0.. | 0x82D8B0.. | +0xCC0/+0xCC1 move, +0xCC5 0 |
| g1 | the delivery | item[13].stats | 0x40831290 | 0x831290 | moves only on a posted g1 id13 |
| page | golden / mask | `$D/boot` `$D/status` + mask CA 0x40008 | - | - | golden:1 / mask 0 |

## T7 - the rejected alternative (a), exact bytes (NOT in the recipe)

| CA | file | source | patched | decode |
| ---: | ---: | --- | --- | --- |
| 0xB9D04 | 0x79D04 | `10 2b` | `70 2b` | `cmp r3,#0x10` → `cmp r3,#0x70` |
| 0xB9D42 | 0x79D42 | `10 29` | `70 29` | `cmp r1,#0x10` → `cmp r1,#0x70` |

Why rejected: redefines the mgmt class as 7 (no vendor analogue; outside the 1/2 range),
drops genuine class-1 frames, requires two sites (the brief named one), and does not help if
the descriptor class is actually 0. The 0xB9864 pair needs no change for 7; the `cbz` must
not be removed (it is the class-0 protection).

## T8 - corrections / new facts

| item | prior state | this lane |
| --- | --- | --- |
| 0xB9864 drop set | "expects 1/2, drops the live class" shorthand | literal **{0,3}**; class 7 **passes**; the live drop is the mgmt ==1 gate |
| mgmt class==1 sites | 0xB9CFE only (classgate lane T1) | **two**: 0xB9CFE (log 0x984) + 0xB9D3C (log 0x6ED) |
| `sl` in the type dispatch | asserted, no site | `mov.w sl,#1` @ CA 0x46EC8 [V] |
| PD4 artifact path | mission named `recovery-extract/.../FIRMWARE.PD4.bin` (absent) | the pinned PD4 is `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` (same sha) |
| builder `based_on` chains | implied usable | `--build` double-applies a chain; lane pins PD4 as the source instead |
| class register | W3 closed (host-unwritable) | confirmed; the template stamp is the remaining lever (this patch) |

## T9 - grades

| fact | grade |
| --- | --- |
| gate/packer instruction bytes, branch targets, store sites | [V] |
| class 7 ∉ {0,3}; 7 fails both ==1 checks; drop chain log 0x984/0x6ED → 0xA2E → 0x8B2D no counter | [V] |
| chip type 3 takes the variant (`cmp r0,sl`, sl=1, `bne.w 0x4752C`) | [V] + efuse 0x186 [V\*] |
| template record is the only in-image class source; 2 literal refs; hardware consumer | [V] |
| config 0x400002CC class field = 7 live; register host-unwritable | [V\*] bench |
| vendor programs class 1 on stock boots | [I] from vendor-stock delivery |
| the descriptor class byte is the stamped template nibble (the transform) | [I] (falsifier: PPD5-2) |
| the patched stamp produces a delivered mgmt frame | [U] - the fire |

---

## T10 - PD5B-MGMT: the diagnostic (the two gate compares only, base = PD4)

Appended 2026-11-28 after the PD5 fire: the template stamp landed (PPD5-1 = 0x01) but the
host delivery stayed 0 g1 id13 - the template→descriptor [I] propagation was falsified. PD5B
is the lane's documented alternative, built as an independent diagnostic: the **two**
management `class==1` compares are rewritten to accept the live class **7**, nothing else.

| site | CA | file | len | source | patched | decode |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Gmgmt #1 | 0xB9D04 | 0x79D04 | 2 | `10 2b` (sha16 `d4c91cf4c789c996`) | `70 2b` | `cmp r3,#0x10` → `cmp r3,#0x70` |
| Gmgmt #2 | 0xB9D42 | 0x79D42 | 2 | `10 29` (sha16 `48bdf18e74045282`) | `70 29` | `cmp r1,#0x10` → `cmp r1,#0x70` |

| item | value |
| --- | --- |
| recipe | `PD5B-MGMT.recipe.json` (schema `hi5622-fw-patch-recipe/1`, source = PD4 pin, based_on null, 2 segments) |
| **artifact** | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin` - **928,920 B, sha256 `8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34`** |
| twin | `FIRMWARE.PD5B_MGMT.bin` - same bytes (bench-tooling grammar has no `-`) |
| manifest | same `manifest.json`, 2 builds (PD5_CLASS + PD5B_MGMT), `--verify-manifest` 2/2 PASS |
| only diff vs PD4 | the two compare-immediate bytes: file 0x79D04 and 0x79D42 (2 bytes total) |
| untouched | Gclass `cmp r4,#3`/`beq`/`cbz` (drop set {0,3} stays), both `and #0xF0`, both `beq`, the whole packer (template byte stays 0x07), entry words 0x00/0x04, exception area 0x08-0x4F |
| KAT | `--selftest-pd5b` **68/68 PASS**; full-image verify + verify-manifest + tamper negatives |
| known cost | the rewritten compares accept class 7 only and reject genuine class-1/2 mgmt frames - **diagnostic image only, never a candidate fix** |
| the decisive observation | host g1 id13 after the auth stimulus: > 0 = the mgmt class check WAS the last gate; 0 = it is not (decision tree in FIRE-RECIPE-PD5B.md) |
