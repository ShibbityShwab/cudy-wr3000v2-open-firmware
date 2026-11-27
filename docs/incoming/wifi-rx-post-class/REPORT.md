# REPORT - the post-class delivery chain (branch B) and the live class-byte source (branch A)

**Lane:** wifi-rx-post-class (task-249). **HOST-ONLY static decode** of the pinned
vendor firmware (928,920 B, sha256 `7fc87e20...c3ef311b`; **CA = file offset +
0x40000**). Every CA, field name, condition and log id below is asserted by
[tools/wifi_rx_post_class_re.py](tools/wifi_rx_post_class_re.py) `--selftest`
**41/41 PASS**. Bench facts are cited from the prior lanes / ledger and are not
re-fired here. Grades: **[V]** re-derived here, **[V\*]** committed earlier lane or
bench, **[I]** inference, **[U]** needs a device read.

---

## 0. Verdict (one paragraph)

**Branch B is fully decoded, and the mgmt class checks are NOT the end of the path.**
`0xB9D04`/`0xB9D42` only gate a *split*: a passed frame reaches `0xB9D16`, which reads
`rxinfo[0x15]` bits 2-3; **if that field is 8 the frame takes the firmware's ALTERNATE
HOST-REPORT route - instead of the full-frame g1 id13 delivery it posts the
`0xBD738` address reports as g1 id0x14 (20) / id0x15 (21) - so the host sees a report
but never the frame, and no g1 id13 is ever built, no matter what the class says.** The
item path's earlier g1 id0x27 report at `0xB9C6C` is a separate, data-class-frames-only
message (`u8[desc]&0xFC == 0x40`), not the F1 delivery. If it is not 8 the frame is routed by `rxinfo[6]` through
`0xFE578(0, module)` (`0xBA07E`), enqueued into the host list by `0x914CC`
(`0xBA092`), and only then does the per-frame loop build the g1 id13 (`0xBA144`) and
post it (`0xBA17A` -> `0x102760`); that tail has exactly four no-counter exits
(`0x8A5`, `0x822`, `0x49F`, `0x4B3`) plus one truly silent one (NULL q0 notifier,
`0x1027FE`). **The most likely remaining drop for a class-7 frame is the 0xB9D1E
destination-split diverting the frame into the local path**; the second candidate is the
module-context lookup at `0xBA07E`; both are readable in one boot through the firmware
log ring (**new probe**: phys `0x407D01CE`), whose records carry the log id at +0xE.
**Branch A: the live class byte is a MAC-stamped received-descriptor field.** It is the
high nibble of `slotbase+0x1F` (`= rxinfo[0x13]`), read at `0xB982A` for Gclass and
preserved by the per-frame normalization at `0xB99CC`; **no CPU store covers that byte
in any RX frame-path region** (census in this lane; the decoder's only covering store,
`0xBA486`, fills a *new* g2-id2 report-message buffer from `ldrsh[desc+0x96]`), the
init-template route is falsified by PD5, and the config word that feeds it
(`u32[0x400002CC]` bits 9-12, live 7) is host-unwritable (W3 closed). **There is no
host-window write for this field.** The exact correction is therefore a consumption-side
firmware patch: **CA 0xB99CC, 10 bytes, stamp class 1** ("PD5C", the vendor value, opens
both mgmt checks); the already-staged PD5B (`0xB9D04`/`0xB9D42` compare rewrite) remains
the one-boot diagnostic, and the Gclass `{0,3}` compares (`0xB9864`) must not be touched
for class 7.

---

## 1. The model in one picture

```
MAC RX DMA writes the received-frame descriptor prefix (raw):
  slotbase+0xC .. +0x3B   (rxinfo block; +0x1F = rxinfo[0x13] = CLASS|fwd-bit)
        |
0xBA1C8 decoder (per descriptor) ---- +0xCC1 counter, g2-id2 report build, then
        |                                   bl 0xB9780 (THE ONLY CALLER, 0xBA48A)
        v
0xB9780 "post this frame" (CA range 0xB9780-0xBA1C8)
  G1 0xB97EE  [chip+0x1A00] != 0                          log 0xA4E, 0x8B2D
  Gsel 0xB9816-0xB9832  fwd byte bit6, class nibble       (0xB2CF4 prep fail: 0xA5D)
  Gclass 0xB9864-0xB9868  class nibble in {0,3} -> drop-all log 0xA6A, 0xC510A, 0x8B2D
  item loop 0xB98B4: pop 0x1024EA -> 0x40CBA rxinfo -> normalize 0xB98F8-0xB9A56
        S3 0xB9A84  u8[rxinfo+2] > u16[rxinfo+0x11]        log 0x9A4
        S4 0xB9A9A/0xB9B30  rxinfo[4] window family         log 0x9F5/0x9EE/0x9FF
        S5 0xB9B72/0xB9B9E  module lookup (0x961AE / 0xF4B58) log 0x384/0x36F
        P  0xB9BDC  P=[s+0xE20]; u8[P+0x70]; u8[desc]&0xFC==0x40; 0xBDE98  log 0xA28/0x1B3
           0xB9C6C  build+post a g1 id0x27 report              log 0x180
        Gmgmt#1 0xB9CFE  rxinfo[8]&0xF0 == 0x10            log 0x984
        SPLIT   0xB9D1E  rxinfo[0x15]&0xC == 8 ?  local : host
          local: 0xB9D24-0xB9E9C (Gmgmt#2 0xB9D3C log 0x6ED; D2 0xB9D4E log 0x6FC;
                 module 0x961AE log 0x68E; 0xD6A1E/0xBD6B8/0xBD738) -> free 0xB98D2
          host:  0xB9EAA  rxinfo[6] == 0x12 ? module-18 loop 0xB9EB4 : 0xBA07E
                 0xBA07E  0xFE578(0, rxinfo[6])              log 0x8A5
                 0xBA092  0x914CC(frame, ctx, sp+0x60)        log 0x822
  drain 0xB987A -> per-frame loop 0xBA0A0
        0xBA0C0 pop, 0x409EA, 0x40CBA                       log 0x48C
        G8 0xBA110  len+0x3C+0xC <= 0x680                    log 0x497 + band+0xCC5++
        G7 0xBA134  dest = 0xBC524(rxinfo[6]) != 0          log 0x49F
        build 0xBA144-0xBA172  g1 id13 (hdr[6]=13, group nibble 1)
        0xBA174  MPDU copy 0x4BDCE
        post 0xBA17A -> 0x102760                            log 0x4B3
0x102760: dest rec 0x171B6C+0x448+0x18*hdr[9]; group 0x102744; item[13].stats++;
          queue 0x1024CE; list_add_tail q0+0x40; notifier q0+0xC0
          notifier NULL -> return 0 SILENTLY (0x1027FE)
          else flag +0x48, 0xC2A54(notifier+4)  ->  HCC TX Thread (entry 0xC515F)
          -> ETE deposit 0xC192A -> d2h_notify 0xC6170 (id 6)          [V*]
```

---

## 2. Q1 - branch B: the complete path after the mgmt class checks

### 2.1 What `0xB9D04` actually gates: a split, not the delivery

The first class check is on the *trunk*: it must pass before anything else on the item
path runs. The pass target is **not** the delivery - it is the split:

```
0xB9CFE  ldrb r2,[r5,#8]        rxinfo[8]
0xB9D00  and  r3,r2,#0xF0
0xB9D04  cmp  r3,#0x10          (PD5B: -> #0x70)
0xB9D06  beq  0xB9D16           pass
0xB9D08  movw r1,#0x984         fail: log 0x984 -> 0xA2E -> return 0x8B2D,
                                free the node (0xB98D2), NO counter
0xB9D16  ldrh r3,[r5,#0x15]     rxinfo[0x15]
0xB9D1A  and  r3,r3,#0xC
0xB9D1E  cmp  r3,#8
0xB9D20  bne.w 0xB9EAA          != 8  -> the host/module route
                                == 8  -> the LOCAL management path (0xB9D24..)
```

`rxinfo[0x15]` is the normalized copy of the raw descriptor's `u16` at
`slotbase+0x2A` (`0xB9A04`/`0xB9A26`). Bits 2-3 are a *destination/route* code:
`8` = the firmware's own management-consumption path, `4`/`0xC` = the alternate
header form (`0xBA198`, log `0x599`), `0` = ordinary host delivery. **This is the one
structural decision that silently prevents host delivery** - and it happens *after* the
class checks, exactly in branch B's blind spot.

### 2.2 The alternate host-report route (`0xB9D24`-`0xB9E9C`; reachable only when the split reads 8)

**Correction (this lane, after the PD8 work - the earlier "local management-consumption"
naming was wrong):** this route is not a sink. Its terminal calls `0xBD738` build and
post a **g1 id0x14 (20)** / **g1 id0x15 (21)** host message through the same
`0x102760` (`0xBD858` writes the id into `hdr[6]`, `0xBD85A` sets the group nibble 1,
`0xBD8A6` posts; the id is chosen by the third argument: `0xB9E5A` passes 7 -> id 0x14,
`0xB9E7E` passes 6 -> id 0x15). So a split-8 frame is *reported* (an address/type
report, a 0xA-byte payload) and the node is freed - the host gets a notification, not
the frame. That is why the g1 id13 count stays 0 on a split-8 boot: **"0 g1 id13" is
not yet proof of a drop**; the alternate reports must be checked in the D2H
catalogue.

| gate | CA | condition | on failure |
| --- | ---: | --- | --- |
| rxinfo refetch | 0xB9D24-0xB9D2A | `0x40CBA(frame) != 0` | log 0x6E5 -> drop tail |
| Gmgmt#2 | 0xB9D3C-0xB9D44 | `rxinfo[8]&0xF0 == 0x10` (PD5B's 2nd site) | log 0x6ED -> 0xA2E, 0x8B2D |
| D2 | 0xB9D4E-0xB9D54 | `rxinfo[0x15]&0x70 == 0x40` | log 0x6FC -> 0xA2E, 0x8B2D |
| rxinfo refetch | 0xB9D64-0xB9D6A | `0x40CBA(frame) != 0` | log 0x686 |
| module | 0xB9D72-0xB9D7E | `0x961AE(rxinfo[6]) != 0` | log 0x68E, 0x8B2D |
| chip rec | 0xB9D8E-0xB9DB2 | `0xD6A1E(rxinfo[0x13])`, `0xBD6B8(frame, sp+0x30)` | log 0x629 / drop |
| formatter | 0xB9DDC-0xB9E04 | `0x1028F4(module, sp+0x30, 6)` | log 0x63A / 0x62F |
| consume | 0xB9E36-0xB9E76 | `module[+4] == 2`; `[r8+0x3D] != 3`; `0xBD6B8`; then `0xBD738(frame,sp+0x30,7)` -> **g1 id0x14** (and the 6-arg call -> **g1 id0x15**) | log 0x660, then free (the report is already posted) |

**This path always ends by freeing the item at `0xB98D2`, after (conditionally) posting
the g1 id0x14/0x15 report.** It never produces a g1 id13. So a frame the split sends
here is visible to the host only as an id20/21 report. This is the most likely
remainder for branch B **if** the MAC's descriptor sets bits 2-3 = 8 - and it is
exactly what PD8 forces away (section 7).

### 2.3 The host route (`0xB9EAA`-`0xBA092`; reachable only when the split != 8)

```
0xB9EAA  ldrb r1,[r5,#6]        rxinfo[6] = the module id (set at 0xB9BDA / 0xB9F8C)
0xB9EAE  cmp  r1,#0x12
0xB9EB0  bne.w 0xBA07E          != 0x12 -> the ordinary host route
                                == 0x12 -> the module-18 search loop 0xB9EB4:
                                  bl 0x581C8, 0xFE578 over the chip module list,
                                  0xBEE68 node alloc + 0x30-byte rxinfo copy,
                                  enqueue at 0xB9F8E-0xB9F92 (0x914CC)
0xBA07E  bl 0xFE578             (r0=0, r1=rxinfo[6]) = the module context
0xBA084  cbnz r0,0xBA08E        NULL -> log 0x8A5 -> drop 0x8B2D, NO counter
0xBA08E  add r2,sp,#0x60        the host-delivery list
0xBA090  mov r0,r4 (the frame)
0xBA092  bl 0x914CC             fail -> log 0x822 -> drop, NO counter
0xBA09A  beq.w 0xB986C          success -> next item; when the list drains:
0xB987A  bne.w 0xBA0A0          -> the per-frame loop
```

### 2.4 The per-frame loop to the g1 id13 and the post

| gate | CA | condition | on failure |
| --- | ---: | --- | --- |
| pop | 0xBA0BE-0xBA0C4 | `0x1024EA(sp+0x60)` | list empty -> finish |
| resolve | 0xBA0C6-0xBA0CE | `0x409EA`, `0x40CBA` | log 0x48C, free, next |
| frame_len | 0xBA0F8 | `u16[rxinfo+0x11]` | - |
| dest idx | 0xBA0FC-0xBA108 | `0xBC524(u8[rxinfo+6])` | - |
| **G8** | 0xBA110-0xBA118 | `frame_len+0x3C+0xC <= 0x680` | log 0x497 **+ band+0xCC5++** |
| **G7** | 0xBA134 | dest != 0 | log 0x49F, free, next |
| build | 0xBA144-0xBA172 | group nibble 1 (`sb=1`), `hdr[6]=13`, `hdr[4]=len+0x3C`, dest bytes | - |
| copy | 0xBA174 | `0x4BDCE` (MPDU) | - |
| **post** | 0xBA17A | `0x102760(msg) == 0` | log 0x4B3, free |

`0x102760` internals (all asserted): `hdr[9] = hdr[1]>>4` (the dest nibble);
dest record `0x171B6C+0x448+0x18*hdr[9]`; group resolver `0x102744` (fail: log `0x189`,
return `0x8B2D`); `item[id].stats++` for the item array element (g1 id13 ->
**CA 0x179290 / phys 0x40831290**, the P-g1 probe); queue resolver `0x1024CE` (fail
log `0x189`); lock, `list_add_tail(q0+0x40)`, unlock; `notifier = [q0+0xC0]`:
- NULL -> **`0x1027FE cbz r4,0x102814` returns 0 with no log and no wake** (S8 - the
  message is parked in q0 forever);
- else `[notifier+0x48] = 1` (atomic `0x1024BC`) and `0xC2A54(notifier+4)` (**wake**).
Then the **HCC TX Thread** (thread table record at CA `0x10CFC8`, id 0, entry
`0xC515F`) drains q0 -> ETE deposit (`0xC192A`) -> `d2h_notify` (`0xC6170`, id 6)
**[V\*** - the same route as the working g1 id3 config replies].

### 2.5 Q1 answer: the named most-likely remaining drop sites

**For a class-7 frame (the class passes Gclass, PD5B opens the checks):**

1. **`0xB9D1E`-`0xB9D20` - the destination-split (ranked #1, and now the PD8 test).**
   It is the only remainder that is a *routing decision* rather than a fault: if the
   MAC's descriptor carries bits 2-3 = 8, the frame is reported as g1 id0x14/0x15 and
   no host g1 id13 is possible, with no counter anywhere and only the alternate-route
   log ids (`0x6FC`/`0x62F`/`0x660`) as evidence. The ranking is a judgment; the log
   ring and the id20/21 catalogue decide it (TABLES T4).
2. **`0xBA07E` - `0xFE578(0, rxinfo[6])` returns 0** (log `0x8A5`): the module context
for the frame's module id is missing. **The frame never reaches the list.**
3. **`0xBA092` - `0x914CC` enqueue failure** (log `0x822`).
4. **`0xBA134` - G7 dest resolver** (log `0x49F`; the classgate lane's S6).
5. G8 `0xBA110` (log `0x497` + the only counter) and the post `0xBA17A` (log `0x4B3`).
6. **`0x1027FE` - the NULL-notifier silent success** (S8): impossible on our boot, it
   would require q0's notifier to be NULL while the g1 id3 replies still deliver.

**For a class-0 frame (the Gclass answer):** the drop is `0xB9864`-`0xB9868`, log
`0xA6A`, the descriptor list freed by `0xC510A`, return `0x8B2D`, **no counter** - and
it happens *before* the item path, so neither the mgmt checks nor any gate in 2.2-2.4
is ever reached.

**The decisive observation is the firmware log ring** (TABLES T4 / FIRE-RECIPE): one
record per log call, record magic `0x17E` at +0, **log id at +0xE**, argument at +0x14.
The ring is at CA `0x1181CE`, cap `0x650`, with the write offset at CA `0x11881E` and
the count at `0x118820` (**phys `0x407D01CE` / `0x407D081E` / `0x407D0820` under the
identity window**). A pre/post read around the auth burst names the drop: `0xA6A` =
Gclass (class 0/3), `0x984`/`0x6ED` = the class checks, `0x8A5`/`0x822` = the route,
`0x49F` = G7, `0x497` = G8, `0x4B3` = the post, `0x9A4`/`0x9F5`/`0x9EE`/`0x384` =
the pre-class gates.

---

## 3. Q2 - branch A: where the live per-frame class byte comes from, and the exact fix

### 3.1 The field and its two consumers [V]

* **Home:** `slotbase+0x1F`, i.e. `rxinfo[0x13]`. Arithmetic: the builder reads
  `u8[0x40CCE(frame)-0x1D]` (`0xB982A`), `0x40CCE` returns `0x409EA+0x3C`, and
  `0x3C-0x1D = 0xC+0x13 = 0x1F`.
* **Consumer 1 (the gate):** `0xB982A` reads it, `0xB9832` takes the high nibble =
  the class handed to Gclass (`0xB9864`).
* **Consumer 2 (the pass-through):** the per-frame normalization at `0xB99CC`-`0xB99D6`
  writes the same high nibble into `rxinfo[8]` bits 4-7 (the value the two mgmt compares
  read). It is a *preserve*, not a create.
* **It is consumed exactly once:** the normalization's `memcpy` at `0xB9A56` writes the
  rebuilt 48-byte block back over the slot, so `slotbase+0x1F` afterwards holds
  `rxinfo[0x13] = u16[slotbase+0x2C]&0xFFF` (`0xB99F8-0xB9A00`) - a different field.
  The class byte therefore belongs to the *raw, pre-normalization* received descriptor.

### 3.2 The writer census [V here, [I] on the hardware step]

* **No CPU store covers `slotbase+0x1F` in any RX frame-path region** (builder+decoder
  `0xB9780-0xBA4A4`, SMAC producer `0xB52F0-0xB5500`, CRX consumer
  `0xBBC9C-0xBBD80`, dest resolver `0xBC524-0xBC55C`, post `0x102744-0x102818`,
  enqueue helper `0x914CC-0x91580`). The decoder's **only** covering store is
  `0xBA486 strh r3,[r0,#0x1E]`, and it fills a **newly allocated g2-id2 report message**
  (`0x102822(0x14,6)` at `0xBA40C`), not the received-frame slot - its source is
  `ldrsh[desc+0x96]` (`0xBA28C`/`0xBA290`).
* **The init-template route is falsified by PD5 [V\***: the packer's type-3 variant
  stamps `[0x16FBB8+0x1F] = ubfx(u32[0x400002CC],9,4)` (`0x47586`-`0x4758C`), but the
  record has exactly **two** literal references in the whole image (`0x471A0` the
  packer, `0x723E4` a health gate on byte 0) - no CPU reader of +0x1F - and the PD5
  fire read the stamp `0x01` live yet delivery stayed 0.
* **The config word is host-unwritable [V\***: live `u32[0x400002CC] = 0x4F2E`, class
  nibble `(v>>9)&0xF = 7`; the W3-KNOB fire (the driver's own iATU window write) left
  the read view at `0x4F2E` - the line is closed.

**Conclusion:** the live class byte is written by the MAC receive path before the
firmware sees it (a hardware-stamped descriptor field, [I]); its value is the class
config the vendor host stack would program (`7` live on our boot) and no host-RAM write
can change it. **There is no W1/W2-style host-window candidate for this field.**

### 3.3 The exact correction: CA 0xB99CC, 10 bytes, "PD5C" [V]

The correctable site is the **consumption-side per-frame normalization** - the only
place the class nibble is turned into the value the mgmt checks compare:

```
CA 0xB99CC (file 0x799CC), 10 bytes:
  now:  ldrb r2,[r0,#-0x1d] ; lsrs r2,r2,#4 ; bfi r1,r2,#4,#4
  PD5C: movs r2,#1          ; nop            ; bfi r1,r2,#4,#4 ; nop
effect: rxinfo[8].7:4 := 1 on every frame = the vendor management class
        -> both Gmgmt compares pass with all gate semantics untouched
        -> Gclass {0,3} untouched, the fwd bit and every other field preserved
```

* The window is exactly two 16-bit instructions + one 32-bit instruction
  (4+2+4 = 10 bytes); the replacement is `movs r2,#1` (2) + `nop` (2) +
  `bfi r1,r2,#4,#4` (4) + `nop` (2) = 10 bytes. It is a **firmware patch** in the same
  class as PD5/PD5B (built with the existing `fw_patch_builder` recipe shape, base
  PD4); this lane does not build the artifact.
* Why it is better than PD5B for the *fix*: PD5B accepts a non-vendor class 7 at the
  two gates and rejects genuine class-1 frames; PD5C restores the vendor's class-1
  semantics and leaves every gate byte-identical. PD5B stays the **diagnostic** (one
  boot, already staged).
* If branch B2 holds instead (the live class reads 0/3), PD5C changes nothing because
  the frame never reaches the item path: the only lever then is the Gclass accept
  (`0xB9864`-`0xB9868`) - a **Lead safety decision** that opens unclassified (`0`) and
  invalid (`3`) descriptors to the full post path - or a vendor-stock boot that programs
  the class config. Record, do not patch.

### 3.4 What the residual risks are

* PD5C is a *new* patch site: it must be KAT'd and its window must not overlap PD4/PD5.
  It touches only the per-frame normalization; the descriptor's raw content is unchanged.
* If the live class turns out to be 7 but the split at `0xB9D1E` is 8, PD5C (like PD5B)
  cannot deliver: the frame is consumed locally. That is branch B1 and the log ring
  shows it (`0x6FC`/`0x6ED`/`0x62F` family, no `0x49F`/`0x4B3`).

---

## 4. Corrections to the prior lanes' model

* **The mgmt class check is not the delivery gate, it is the trunk gate before a
  split** (`0xB9D1E`). The classgate lane's S2 was described as "per-node drop"; the
  drop is real but the pass path continues into the split, not into the host path.
* **The host g1 id13 is emitted only by the per-frame loop `0xBA0A0`**, which is
  reached *only* when the `sp+0x60` host list is non-empty, i.e. only via the
  `0x914CC` enqueue (`0xBA092` or `0xB9F92`). The classgate lane's S7/S8 table is
  correct but sits behind that enqueue; the enqueue itself is the new gate
  (`0xBA07E`/`0xBA092`, logs `0x8A5`/`0x822`).
* **The class byte has no in-image writer at all** (the init template record is
  write-only to the CPU except its health byte), so the branch-A fix cannot be a
  host-window write; the classgate3 W3 line stays closed and the lane's earlier
  "the class byte is the missing field" is right about *what* is missing but wrong
  about *where to fix it* (the config register is not writable; the consumer is).
* **A new observation surface exists: the firmware log ring.** The prior lanes used
  counters and records; the ring (CA `0x1181CE`, record id at +0xE) names the exact
  gate in one read-only pass (TABLES T4).

## 5. What would falsify this report

* PD5B delivers g1 id13 > 0 -> branch A: the class check *was* the last gate (section 3
  stands, PD5C is the fix). The report's branch-B map is then not exercised.
* The PD5B boot's D2H catalogue shows **g1 id0x14 (20) / id0x15 (21)** after the
  stimulus -> the frames took the split-8 route and were *reported*, not dropped; the
  F1 metric (id13) is a delivery-format mismatch. PD8 (section 7) is then the direct
  test of the split.
* PD5B does not deliver and the log ring shows `0xA6A` -> the live class is 0/3, not 7;
  section 3.2's [I] hardware step is confirmed *unclassified*, and the PD5C patch is
  not applicable (Gclass drop).
* PD5B does not deliver and the log ring shows `0x8A5`/`0x822` -> the report's named
  drop sites 2/3 hold; PD5C will not help either (the class passes, the route fails).
* The log ring cannot be read at `0x407D01CE` (unmapped / implausible offset) -> the
  window is wrong for this region; fall back to P24 + P-g1 + the descriptor walk and
  record the miss (the ring probe is explicitly best-effort).
* A live read of `slotbase+0x1F` after the stimulus shows a value whose high nibble is
  not the config nibble `(u32[0x400002CC]>>9)&0xF` -> a second writer exists; stop and
  re-open the census (this lane's census covers the RX path regions only).

## 6. Safety

Read-only static analysis; no device contact, no /dev/mem, no register read or write,
no network, no artifact built outside this lane. The patch text is instruction
mnemonics and offsets, never vendor bytes; the tool never emits firmware bytes. The
probe pack is read-only except the standard H2D ladder posts of the fire it supports;
the log-ring read is a plain host-RAM read under the already-pinned identity window.
Never write CA `0x400392F0`; never read the RC misc window; never write the class
config register (W3 closed).

---

## 7. PD8 - the split force (FIRE-RECIPE-PD8.md; recipe PD8-SPLIT.recipe.json)

The PD5B fire was **negative** (g1 id13 = 0, golden:1 / mask 0). This lane's ranked #1
remainder is the split; PD8 forces it to the delivery side.

### 7.1 The edit [V]

```
CA 0xB9D16  ldrh.w r3,[r5,#0x15]     rxinfo[0x15]
CA 0xB9D1A  and  r3,r3,#0xc          the destination bits 2-3
CA 0xB9D1E  cmp  r3,#8               PD8: cmp r3,#0xF
CA 0xB9D20  bne.w 0xB9EAA            the DELIVERY route (never taken for == 8 before)
CA 0xB9D24  ...                      the ALTERNATE route (id0x14/0x15 reports)
```

The mask `and #0xC` restricts the compared value to **{0, 4, 8, 0xC}**; the PD8
constant **0xF can never be produced by it**, so the `bne.w` at `0xB9D20` is now
*always taken* and the fall-through into the alternate route (`0xB9D24`) is dead. One
opcode byte changes (`file 0x79D1F`, the cmp immediate); the branch, the delivery
route and every gate keep their vendor bytes. This is the minimal, fail-safe edit:
it cannot corrupt state, it only re-routes the one case (`== 8`). A useful invariant
follows: both callers of the alternate-route formatter `0xBD738` (`0xB9E5A`, `0xB9E7E`)
lie inside the now-unreachable `0xB9D24`-`0xB9E9C` window, so **under PD8 the whole
g1 id0x14/0x15 report formatter is dead code** - if the fire still shows id20/21, the
loaded image is not PD8.

### 7.2 PD8 = the fired PD5B + the split force [V]

PD8 carries the two PD5B compares as well (`0xB9D04`, `0xB9D42`), because the live
class 7 would otherwise die at Gmgmt#1 *before* the split and PD8 would be a no-op.
The artifact therefore differs from the **fired PD5B-MGMT image by exactly one byte**
(`file 0x79D1E`) and from PD4 by exactly three (KAT-asserted): the PD8 fire is the
clean one-variable experiment "PD5B + the split forced to delivery".

### 7.3 Build pins [V - built with the committed builder]

| item | value |
| --- | --- |
| recipe (tracked) | [PD8-SPLIT.recipe.json](PD8-SPLIT.recipe.json), name `PD8`, 3 segments |
| base | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, 928,920 B, sha256 `cfe24bfb...3037b1` |
| segments | file `0x79D04` `cmp r3,#0x10 -> #0x70`; file `0x79D42` `cmp r1,#0x10 -> #0x70`; **file `0x79D1E` `cmp r3,#8 -> #0xF`** |
| build command | `fw_patch_builder.py --fw <PD4> --out /home/shibbityshwab/fwpatch8 --recipe-file PD8-SPLIT.recipe.json --build PD8 --allow-other-source --deploy-name FIRMWARE.PD8.bin` |
| **artifact** | `/home/shibbityshwab/fwpatch8/FIRMWARE.PD8.bin`, **928,920 B, sha256 `bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd`** |
| manifest | `/home/shibbityshwab/fwpatch8/manifest.json` (`--verify` PASS, `--verify-manifest` PASS with `--fw PD4`) |
| diff vs PD4 | exactly 3 file offsets: `0x79D04`, `0x79D1E`, `0x79D42` |
| diff vs fired PD5B | exactly 1 file offset: `0x79D1E` |
| evidence | [evidence/pd8-build.txt](evidence/pd8-build.txt) (builder output, pins, diff census - offsets/hashes/decodes only) |

### 7.4 The safety judgement (the Lead's question) [V + I]

**Safe to build and fire as a one-boot diagnostic.** The split-8 route is a *pure
reporter*: `0xBD738` allocates a 10-byte message, copies an address/type payload,
posts through `0x102760`, and returns (the only state is a rate-limit timestamp at
`0x171F00+0xFC`, `0xBD7A0`-`0xBD7C2`); no firmware state machine is mutated, and no
gate is removed from the delivery route. The cost of PD8 is therefore bounded: for
frames whose descriptor destination bits read 8, the id0x14/0x15 reports stop and the
frames are re-routed to the module route (`0xB9EAA` -> `0xFE578` -> `0x914CC` ->
the g1 id13 build), where they either deliver or drop through the already-decoded
gates (`0x8A5`/`0x822`/`0x49F`/`0x4B3`). The firmware's *own* internal management is
not on this route: the only two callers of `0xBD738` are the split-8 branch itself
(`0xB9E5A`, `0xB9E7E`), so PD8 suppresses a host reporting path, not an internal
handler. Residual risks: (i) more module-route traffic/logs if many frames read 8;
(ii) the alternate reports are needed by *some* vendor-side consumer we cannot see
(the vendor driver might treat id0x14/0x15 as "frame available" and fetch it
elsewhere) - irrelevant for our clean-room host, which does not consume them;
(iii) if the split is not the gate, PD8 is a clean no-op for those frames (the
compare only changes the == 8 case) and the fire still reads branch B. Reversibility:
reload the PD4/PD5B line; the flash image is untouched.

### 7.5 What the PD8 fire decides [V]

| observation | conclusion |
| --- | --- |
| g1 id13 > 0, golden:1/mask 0 | **the split was the last gate** - PD5B+split delivers; the F1's class check AND the split route are both required |
| g1 id13 = 0 and the ring shows the delivery-route ids (0x8A5/0x822/0x49F/0x4B3) | the split was not the blocker; the drop is downstream (module route / G7 / post) |
| g1 id13 = 0 and the ring shows the alternate-route ids (0x6FC/0x62F/0x660) | impossible under PD8 for split-8 frames (the branch is forced) - means the frames are == 8 but the forced route drops before it logs, or the image did not take: verify the loaded sha |
| g1 id13 = 0 and g1 id0x14/0x15 still appear | the alternate route still ran: the loaded image is not PD8 (verify `fw_path` + the boot log fw identity) |

