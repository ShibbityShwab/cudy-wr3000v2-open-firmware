# TABLES - the post-class gate map, the descriptor byte map, the probes, the log ids

**Lane:** wifi-rx-post-class. CA = file offset + 0x40000; host-RAM phys = CA +
0x406B8000 (identity window, bench-pinned); device-IO phys = CA + 0x3B8000. Every row
is asserted by [tools/wifi_rx_post_class_re.py](tools/wifi_rx_post_class_re.py)
`--selftest` (41/41 PASS). Grades: [V] re-derived here, [V*] committed lane/bench,
[I] inference, [U] needs a device read.

## T1 - the post-class-check gate map (branch B: what can still kill a frame)

`Gclass` and everything above it are still on the trunk; the rows below are ordered by
the path, and the *split* is the structural branch.

| # | CA | condition | pass | on failure (log / counter) |
| --- | ---: | --- | --- | --- |
| Gclass | 0xB9864-0xB9868 | class nibble (raw `slotbase+0x1F`>>4) **not in {0,3}** | continue | log 0xA6A, free 0xC510A, 0x8B2D, **no counter** |
| Gmgmt#1 | 0xB9CFE-0xB9D06 | `rxinfo[8]&0xF0 == 0x10` (class == 1) | 0xB9D16 | log 0x984 -> 0xA2E, 0x8B2D, **no counter** |
| **SPLIT** | 0xB9D16-0xB9D20 | `rxinfo[0x15]&0xC != 8` -> host route | 0xB9EAA | `== 8`: the ALTERNATE host-report route (`0xB9D24`), posts **g1 id0x14/0x15**, never a g1 id13 |
| Gmgmt#2 | 0xB9D3C-0xB9D44 | alternate route only: `rxinfo[8]&0xF0 == 0x10` | 0xB9D4E | log 0x6ED -> 0xA2E, 0x8B2D |
| D2 | 0xB9D4E-0xB9D54 | alternate route only: `rxinfo[0x15]&0x70 == 0x40` | 0xB9D58 | log 0x6FC -> 0xA2E |
| L-rxinfo | 0xB9D24-0xB9D2A (alternate), 0xB9D64-0xB9D6A | `0x40CBA(frame) != 0` | continue | log 0x6E5 / 0x686 |
| L-mod | 0xB9D72-0xB9D7E | alternate: `0x961AE(rxinfo[6]) != 0` | 0xB9D8E | log 0x68E, 0x8B2D |
| L-chip | 0xB9D8E-0xB9DB2 | alternate: `0xD6A1E(rxinfo[0x13])`, `0xBD6B8(frame,sp+0x30)` | 0xB9DDC | log 0x629 / drop |
| L-end | 0xB9E36-0xB9E76 | alternate: `module[+4]==2`, `[r8+0x3D]!=3`, `0xBD6B8`, `0xBD738(...,7)` -> **g1 id0x14** | free 0xB98D2 | log 0x660 / 0x63A / 0x62F |
| H-mod | 0xB9EAA-0xB9EB0 | `rxinfo[6] == 0x12` -> module-18 loop, else 0xBA07E | - | - |
| H-ctx | 0xBA07E-0xBA084 | `0xFE578(0, rxinfo[6]) != 0` | 0xBA08E | log 0x8A5, **no counter** |
| H-enq | 0xBA08E-0xBA09A | `0x914CC(frame, ctx, sp+0x60) == 0` | 0xB986C | log 0x822, **no counter** |
| P-null | 0xBA0CE-0xBA0D4 | `0x40CBA(node) != 0` | 0xBA0F8 | log 0x48C, **no counter** |
| G8 | 0xBA110-0xBA118 | `frame_len+0x3C+0xC <= 0x680` | 0xBA134 | log 0x497 **+ band+0xCC5++** (the only counter) |
| G7 | 0xBA134 | `dest = 0xBC524(rxinfo[6]) != 0` | 0xBA144 | log 0x49F, **no counter** |
| POST | 0xBA17A-0xBA182 | `0x102760(msg) == 0` | loop | log 0x4B3, free, **no counter** |
| S8 | 0x1027FE | `q0+0xC0 != NULL` | wake | **returns 0 SILENTLY** (no log, no wake) |

Delivery after the post: `q0 -> customer0 "HCC TX Thread" (CA 0x171E1C; thread record
CA 0x10CFC8, entry 0xC515F) -> ETE deposit 0xC192A -> d2h_notify 0xC6170 (id 6) [V*]`.

**The alternate route is a reporter, not a sink (corrected in this lane):** `0xBD738`
builds a 10-byte address/type report and posts it: the message id is chosen by its
third argument - `0xB9E5A` passes 7 -> **g1 id0x14 (20)**, `0xB9E7E` passes 6 ->
**g1 id0x15 (21)** (`0xBD7DE`-`0xBD7EC` selects the payload type/id, `0xBD828`/`0xBD858`
writes `hdr[6]`, `0xBD8A6` posts via `0x102760`). `0xBD738` has exactly these two
callers. So on a split-8 boot the host sees id20/21 reports, not the frame: **"0 g1
id13" alone is not proof of a drop** - check the catalogue for g1 id20/21.

## T2 - the raw received-frame descriptor byte map (pre-normalization)

`slotbase = 0x409EA(node)`; `rxinfo = 0x40CBA(node) = slotbase+0xC`;
`desc = 0x40CCE(node) = slotbase+0x3C`. The class byte is `slotbase+0x1F`
(`desc-0x1D`, `rxinfo+0x13`).

| offset | width | meaning | normalized to |
| ---: | --- | --- | --- |
| +0x1C | u16 bits0-11 | sequence/length field | rxinfo[0x19] (`0xB99F8`-`0xB9A00`) |
| +0x1D | u8 bit6 | **forward flag** (Gsel: `0xB982E`) | rxinfo[9].0 (`0xB9974`-`0xB9980`) |
| +0x1D | u8 bit7 | secondary flag | rxinfo[9].1 (`0xB9984`-`0xB9990`) |
| +0x1E | u8 | descriptor field | rxinfo[0xA] (`0xB99A4`-`0xB99A8`) |
| **+0x1F** | **u8 high nibble** | **THE CLASS** (Gclass `0xB982A`; rxinfo[8] bits4-7 `0xB99CC`) | rxinfo[8].7:4 |
| +0x1F | u8 bit4 | class-adjacent flag | rxinfo[8].0-3 (`0xB99E0`-`0xB99E8`) |
| +0x2A | u16 bits2-3 | **destination/route code** (`8` = local mgmt, `0` = host, `4/0xC` = alternate header) | rxinfo[0x15] (`0xB9A04`/`0xB9A26`; split `0xB9D1E`) |
| +0x2C | u16 bits0-11 | field that becomes rxinfo[0x13] after normalization (the class byte's home is overwritten by the `0xB9A56` memcpy) | rxinfo[0x13] |
| +0x2E | u8 | the S4 window-family selector | rxinfo[4] (`0xB99AC`-`0xB99B0`; S4 `0xB9A92`-`0xB9B6C`) |

## T3 - the probe conversions (one coherent boot; phys = CA + 0x406B8000)

| probe | what | phys | source |
| --- | --- | ---: | --- |
| P0 | D2H catalogue: ready pair + heartbeat; no g1 id13 in the pre-window | - | prior fire packs |
| P24 | band0+0xCC0/0xCC1/0xCCC/0xCCD/0xCC5/0xCCE | 0x4082D8B0..BE | FIRE-RECIPE (class-gate); counters live in the decoder `0xBA1C8` and G8 `0xBA12E` |
| P-g1 | g1 `item[13].stats` | 0x40831290 | CA 0x179290 |
| P-class-A2 | u32 RC config class word; class nibble `(v>>9)&0xF` | 0x403B82CC | classgate3 C4 |
| P-class-A | u32 RC config pool word (expect 0x7298) | 0x403B82C4 | classgate3 |
| P-tmpl | u8 template record class byte (identity address) | 0x40827BD7 | classgate3 C2 |
| P-dest0 | dest0 record 6 words | 0x40829FB4 | CA 0x171FB4 |
| P-q0 | q0+0xC0 notifier (expect 0x00171E1C) | 0x40829C30 | CA 0x171C30 |
| P-chip | u8 chip0+0x5E (the S4 family selector) | 0x40814A66 | CA 0x15CA66 |
| P-list | band0 RX list heads +0x348 / +0x3E8 | 0x4082CF38 / 0x4082CFD8 | CA 0x174F38 / 0x174FD8 |
| **L-off** | **u16 log-ring write offset** (valid iff `<= 0x650`) | **0x407D081E** | CA 0x11881E |
| **L-cnt** | **u8 log-ring record count** | **0x407D0820** | CA 0x118820 |
| **L-ring** | **the log ring itself (0x650 B, record id at +0xE)** | **0x407D01CE..0x407D081E** | CA 0x1181CE |

Window notes: the identity window holds the bench-pinned records (q/dest, band
counters, g1 item stats) and the two 0x17xxxxx direct-literal objects; the module-ctx
pool *bodies* (fw literal 0x119758) are the only +0x60000 case (runtime CA 0x179758,
written by the W2 heads). The template (0x16FBB8) is identity - the +0x60000 fold was
falsified live (classgate3 C2). The log ring is a direct-literal object (0x1181CE in
the code) -> **identity**; if the L-off read is not `<= 0x650`, record a window miss
and do not decode.

## T4 - the firmware log ring and the log-id vocabulary

Ring: CA **0x1181CE**, cap **0x650** (`0x41B9C` literal + `0x41B9E` `#0x650`), write
offset u16 at CA **0x11881E** (`0x41B98`/`0x41BBC`), record count u8 at CA **0x118820**
(`0x41BC0`). Append: `0x41B28` (`memcpy_s` at `0x41BA8`, then offset += len). Record
format (`0x413AC`): **magic u16 0x17E at +0**, **the LOG ID u16 at +0x0E**, a 32-bit
argument at +0x14, level 0x7E at +0x18; the wrapper `0x41F90` passes len 0x19.

| log id | meaning in the RX post path | CA of the emitter |
| ---: | --- | ---: |
| 0x0A6A | **Gclass drop** - the raw class nibble is 0 or 3 | 0xB989C |
| 0x0984 | **Gmgmt#1** - class != 1 (the PD5B site 1) | 0xB9D08 |
| 0x06ED | **Gmgmt#2** - class != 1 on the local path (PD5B site 2) | 0xB9D48 |
| 0x06FC | **D2** - `rxinfo[0x15]&0x70 != 0x40` | 0xB9EA2 |
| 0x06E5 / 0x0686 | local path rxinfo NULL | 0xB9D2C / 0xB9D6C |
| 0x068E | local: `0x961AE(module)` NULL | 0xB9D82 |
| 0x0629/0x063A/0x062F/0x0660 | local chip-record formatter family | 0xB9DEE / 0xB9E8E / 0xB9E2E / 0xB9E6C |
| **0x08A5** | **host route: `0xFE578(0, module)` NULL** | 0xBA088 |
| **0x0822** | **host route: `0x914CC` enqueue failed** | 0xBA078 |
| 0x048C | per-frame loop: rxinfo NULL | 0xBA0D6 |
| **0x049F** | **G7: the dest resolver `0xBC524` returned 0** | 0xBA138 |
| 0x0497 | G8: the frame_len cap (with band+0xCC5++) | 0xBA11A |
| 0x04B3 | the post `0x102760` failed | 0xBA18C |
| 0x09A4 | S3: `rxinfo[2] > rxinfo[0x11]` | 0xB9AE8 |
| 0x09F5 / 0x09EE / 0x09FF | S4: `rxinfo[4]` outside the window family | 0xB9AA6 / 0xB9B3E / 0xB9B66 |
| 0x0384 | S5: module-18 record missing | 0xB9B8C |
| 0x0189 | the post's group/queue resolver failure | 0x102794 |
| 0x084E/0x0846/0x085C/0x086E/0x0882 | module-18 loop family | 0xB9EAA-0xB9FA0 |

## T5 - the patch sites (branch A)

| id | CA (file) | window | now -> patched (instruction text) | effect |
| --- | ---: | ---: | --- | --- |
| **PD5C (recommended)** | **0xB99CC (0x799CC)** | **10 B** | `ldrb r2,[r0,#-0x1d] ; lsrs r2,r2,#4 ; bfi r1,r2,#4,#4` -> `movs r2,#1 ; nop ; bfi r1,r2,#4,#4 ; nop` | `rxinfo[8].7:4 := 1` every frame = the vendor mgmt class; both Gmgmt checks pass; all gates semantics untouched |
| PD5B (staged, diagnostic) | 0xB9D04 (0x79D04) | 2 B | `cmp r3,#0x10` -> `cmp r3,#0x70` | class 7 passes Gmgmt#1 |
| PD5B (staged, diagnostic) | 0xB9D42 (0x79D42) | 2 B | `cmp r1,#0x10` -> `cmp r1,#0x70` | class 7 passes Gmgmt#2 |
| Gclass accept (NOT authorized; Lead safety decision) | 0xB9864-0xB9868 | 6 B | `cmp r4,#3 ; beq ; cbz` -> accept the live nibble | opens class 0/3 descriptors to the whole post path |
| **NO host-window write** | - | - | - | the class byte is MAC-stamped; the config word 0x400002CC is host-unwritable (W3 closed) |

## T6 - corrections to the prior lanes

| prior claim | correction | basis |
| --- | --- | --- |
| "the mgmt class==1 check is the delivery gate" (class-gate T1/S2) | it is the *trunk* gate before the `0xB9D1E` split; a pass does not imply host delivery | T1 rows SPLIT/L-*/H-* |
| "S6 0xBA134 dest resolver" (class-gate T1/S6) | still right, but it sits *after* the enqueue gates `0xBA07E`/`0xBA092`, which the earlier tables did not name | 0xBA07E-0xBA09A |
| "the class byte is the missing field" (class-gate verdict) | right about *what*, wrong about *where to fix*: no host-window write exists; the fix is the consumer at 0xB99CC | §3 |
| "the class config register is the lever (corrected W3)" (classgate3 C4) | the register is host-unwritable (W3-KNOB fire) - the lever must be the consumer | classgate3 + W3-KNOB |
| "the class gate's only drop set is {0,3}" (wifi-fw-class-patch §1) | confirmed for Gclass; note the *second* consumer gate (Gmgmt#2) is on the local path only | T1 |
| "the split-8 branch is a local management-consumption sink" (this lane's first report) | it posts the alternate host report g1 id0x14/0x15 (`0xBD738`); the node is freed after the post | T1 note, §2.2 |
| "0 g1 id13 = no delivery" (PD5B/PD7 fire readouts) | under PD5B a split-8 frame is reported as g1 id0x14/0x15; check those ids in the catalogue before calling it a drop | §2.2, T7 |
| "no firmware log surface is used" (all prior lanes) | the log ring exists at CA 0x1181CE and is host-readable under the identity window; it names the gate | §T4 |
| the classgate3 C2 template conversion | identity (0x40827BD7) confirmed; this lane adds that no CPU reader of +0x1F exists (2 literals only) | §3.2 |

## T7 - PD8, the split force (recipe + artifact pins)

| item | value |
| --- | --- |
| recipe (tracked) | `PD8-SPLIT.recipe.json`, name `PD8`, schema `hi5622-fw-patch-recipe/1`, 3 segments |
| base | PD4 `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, 928,920 B, sha256 `cfe24bfb...3037b1` |
| seg 1 | file `0x79D04` len 2, source_sha16 `d4c91cf4c789c996`, patched `cmp r3,#0x70` (PD5B's compare #1) |
| seg 2 | file `0x79D42` len 2, source_sha16 `48bdf18e74045282`, patched `cmp r1,#0x70` (PD5B's compare #2) |
| **seg 3 (new)** | **file `0x79D1E` len 2, source_sha16 `3cdafb05b0765e84`, patched `cmp r3,#0xF`** - the split force |
| mechanism | mask `and #0xC` -> {0,4,8,0xC}; the 0xF constant is unsatisfiable -> `bne.w` at `0xB9D20` always taken -> the alternate-route fall-through `0xB9D24` is dead |
| artifact | `/home/shibbityshwab/fwpatch8/FIRMWARE.PD8.bin`, **928,920 B, sha256 `bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd`** |
| manifest | `/home/shibbityshwab/fwpatch8/manifest.json`; `--verify` PASS; `--verify-manifest --fw PD4` PASS |
| diff vs PD4 | exactly `0x79D04`, `0x79D1E`, `0x79D42` |
| diff vs fired PD5B | exactly `0x79D1E` (one opcode byte) |
| untouched by design | Gclass `0xB9864`-`0xB9868`, S3/S4/S5, the delivery route `0xB9EAA`-`0xBA092`, the per-frame loop `0xBA0A0`-`0xBA18C`, the post `0x102760` (KAT-asserted byte-identical to PD4) |
| evidence | `evidence/pd8-build.txt` |

## T8 - PD9, the delivery-funnel instrument (recipe + artifact pins)

| item | value |
| --- | --- |
| recipe (tracked) | `PD9-FUNNEL.recipe.json`, name `PD9`, 11 segments, base PD4 `cfe24bfb...3037b1` |
| segments 1-2 | CA `0xB9D04` / `0xB9D42`, `cmp #0x10 -> #0x70` (the PD5B compares, unchanged) |
| segments 3-10 | the eight trampolines (4 B each): CA `0xBA07E`, `0xBA092`, `0xBA0C0`, `0xBA0DC`, `0xBA120`, `0xBA13E`, `0xBA17A`, `0xBA186` -> `bl CAVE+4k` |
| segment 11 | the 96-byte cave CA `0x1082C0`: 8 stage entries + the tail-call body + the 8-entry callee table + 8 zero counters |
| instrument semantics | per call: push {r0,r1} ; ldrb/adds/strb the stage counter ; table lookup ; pop {r0,r1} ; bx callee - **no call in the cave**, so the callee sees the original stack/lr; behaviour identical, only the counters change |
| stages | S0 0xBA07E delivery route reached; S1 0xBA092 ctx gate passed; S2 0xBA0C0 enqueue passed; S3 0xBA0DC rxinfo-NULL drop (0x48C); S4 0xBA120 G8 drop (0x497); S5 0xBA13E G7 drop (0x49F); S6 0xBA17A post reached; S7 0xBA186 post failed |
| counters | CA `0x108318..0x10831F`, **phys `0x407C0318..1F`** (identity window) |
| artifact | `/home/shibbityshwab/fwpatch9/FIRMWARE.PD9.bin`, **928,920 B, sha256 `4bdc73b4107f6ae1ed7eb994c350ecfd7f965991969919fab449b62105cdb771`** |
| manifest | `/home/shibbityshwab/fwpatch9/manifest.json`; `--verify` PASS; `--verify-manifest --fw PD4` PASS |
| diff vs PD4 | 108 bytes inside the 11 recipe windows |
| diff vs the fired PD5B | **106 bytes in 9 windows** (the 8 trampolines + the cave) - the only change from the stable PD5B image is the instrumentation |
| untouched | the split `0xB9D16-0xB9D24` (PD8's unsafe edit is absent), Gclass, the Gmgmt load/and/pass paths, the post `0x102760` internals (KAT-asserted byte-identical to PD4) |
| safety | no re-routing, no new branch targets outside the cave, the counters live in the PD4 zero gap; the failure mode is a boot regression, not a data-path change |
| evidence | `evidence/pd9-build.txt` |

## T9 - PD5C, the arm-gated class fix + the funnel (recipe + artifact pins)

| item | value |
| --- | --- |
| recipe (tracked) | `PD5C-FUNNEL.recipe.json`, name `PD5C`, 12 segments, base PD4 `cfe24bfb...3037b1` |
| seg 1 | CA `0xB9864` (Gclass): 6 B -> `b.w` the arm-gated cave (`0x108340`) + nop; unarmed replicates the vendor `{0,3}` drop, armed accepts every class |
| seg 2 | CA `0xB99CC` (the class->rxinfo[8] normalization): 10 B -> `b.w` the stamp cave (`0x108370`) + 3 nop; unarmed replicates the vendor pass-through, armed stamps the nibble to 1 |
| segs 3-10 | the PD9 delivery-funnel trampolines (behaviour-preserving) |
| seg 11 | the PD9 funnel cave CA `0x1082C0` (counters CA `0x108318` / phys `0x407C0318`) |
| seg 12 | the class caves + literals + the arm cell: CA `0x108340..0x10839F`; the arm cell is CA `0x108390` / **phys `0x407C0390`** (1 byte, starts 0, host writes `0x5A`) |
| mechanism (corrected) | **Gclass at `0xB9864` is upstream of the proposed stamp at `0xB99CC`** (0xB9868 < 0xB98B4 < 0xB98F8 < 0xB99CC), so the stamp alone can never run on a class-0/3 frame - PD5C opens Gclass first |
| no PD5B compare | the stamp makes the class 1, so the vendor `class==1` compares pass naturally (KAT-asserted: `0xB9D04`/`0xB9D42` byte-identical to PD4) |
| the split | untouched (`0xB9D16..0xB9D24` byte-identical to PD4 - PD8's unsafe edit is absent) |
| artifact | `/home/shibbityshwab/fwpatch13/FIRMWARE.PD5C.bin`, **928,920 B, sha256 `470dfd536bebc4c698f837b7acfdd2547e2c0caa00fe941894a6c3ef31351c11`** |
| manifest | `/home/shibbityshwab/fwpatch13/manifest.json`; `--verify` PASS; `--verify-manifest --fw PD4` PASS |
| diff vs PD4 | 178 bytes inside the 12 recipe windows |
| evidence | `evidence/pd5c-build.txt` |

