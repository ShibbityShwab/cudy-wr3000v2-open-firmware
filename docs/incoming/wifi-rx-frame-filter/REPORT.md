# REPORT - the frame-discriminating delivery redirect (PD11)

**Lane:** `wifi-rx-frame-filter`. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20...c3ef311b`; **CA = file offset + 0x40000**; host-RAM
**phys = CA + 0x406B8000**; device-IO **phys = CA + 0x3B8000**), the PD4 base artifact
(sha256 `cfe24bfb...3037b1`) and the local PD11 build. Tool:
[tools/wifi_rx_frame_filter_re.py](tools/wifi_rx_frame_filter_re.py) `--selftest`
**181/181 PASS**; every CA, field, value and model claim below is asserted there.
Bench facts are cited from the committed evidence files and the ledger, not re-fired.
Companions: [README.md](README.md), [TABLES.md](TABLES.md),
[FIRE-RECIPE.md](FIRE-RECIPE.md), [PD11-FILTER.recipe.json](PD11-FILTER.recipe.json),
[evidence/](evidence/). Grades: **[V]** re-derived here and asserted by the KAT;
**[V\*]** committed lane / bench evidence cited; **[I]** inference; **[U]** needs a
device read.

---

## 0. Verdict (one paragraph)

**The split-8 branch is a decision, and the correct redirect point is the decision
itself.** At `CA 0xB9D16-0xB9D20` the vendor builder tests `rxinfo[0x15]` bits 2-3:
route `0` goes to the host delivery entry `0xB9EAA`, route `8` falls through to the
local-management path `0xB9D24`, where a second field - `D2 = rxinfo[0x15]` bits 4-6 -
decides between *vendor-consumed* (`0x40`: the `0xBD6B8`/`0xBD738` g1 id14/15 address
reports) and *vendor-dropped* (log `0x6FC`, node freed). PD9 proved the client F1 frames
arrive (P24 `0x0b0b`) and never enter the delivery route, i.e. they are route-8
split frames; the class nibble cannot separate them from the AP's own traffic (all frames
carry the same RC-config-stamped class 7), and the D2 value alone cannot either (PD8B
rerouted exactly the D2-rejected set and still degraded the AP phase). **The
frame-intrinsic discriminator that is available at the split point and decodable in one
cave is the 802.11 frame-control byte 0** (`rxinfo+0x30`): the client stimulus consists of
management **requests** (probe-request `0x40`, authentication `0xB0`, assoc-request `0x00`),
whereas the AP's own frames on this path are the response/beacon subtypes
(`0x80`/`0x50`/`0x10`). PD11 patches exactly one 4-byte site (`0xB9D20`, the vendor split
branch -> `bl` to a cave at `0x1082C0`) and, at the split, hands to the vendor delivery
entry only **route 8 + D2 != 0x40 + management type + request subtype** frames while the
host has **armed** a magic byte in the PD4 zero gap; *unarmed* the cave reproduces the
vendor decision exactly (same two targets, same register state), so the boot/AP window sees a
behaviour-identical image (the PD8 lesson answered by construction). Six witness counters
in the same cave measure - unarmed, with no behavioural change - exactly which frames
traverse the split-8 route during the AP start and in which D2 class; the fire reads
that (the missing live AP-frame datum) **before** arming, then arms and fires the auth
burst. PASS = host g1 id13 delta > 0 with C3 > 0 and page golden:1 / mask 0; rollback is
a load-line change to PD4.

---

## 1. Q1 - what separates the client frames from the AP's own frames

### 1.1 The split point, instruction by instruction [V]

```
CA 0xB9CFE  ldrb r2,[r5,#8]          rxinfo[8] (class nibble + flags)
CA 0xB9D00  and  r3,r2,#0xf0
CA 0xB9D04  cmp  r3,#0x10            Gmgmt#1 (vendor class 1; PD11 = #0x70)
CA 0xB9D06  beq  0xB9D16             pass -> the split
CA 0xB9D08  movw r1,#0x984           class drop (log 0x984, free, no counter)
CA 0xB9D16  ldrh.w r3,[r5,#0x15]     rxinfo[0x15]  (= raw u16 at slotbase+0x2A)
CA 0xB9D1A  and  r3,r3,#0xc          the route selector (bits 2-3)
CA 0xB9D1E  cmp  r3,#8
CA 0xB9D20  bne.w 0xB9EAA            != 8 -> THE DELIVERY ROUTE
CA 0xB9D24  mov r0,r4                == 8 -> the LOCAL-MANAGEMENT path (fall-through)
```

The local path (`0xB9D24-0xB9E9C`) is the vendor's **management-frame report consumer**:
it refetches the rxinfo, repeats the class check (Gmgmt#2 at `0xB9D3C`, log `0x6ED`), then
tests the **D2** field:

```
CA 0xB9D4E  and  r3,r3,#0x70         D2 = rxinfo[0x15] bits 4-6
CA 0xB9D52  cmp  r3,#0x40
CA 0xB9D54  bne.w 0xB9E9E            D2 reject -> log 0x6FC -> free/drop
CA 0xB9E9E  ldrb.w r2,[sp,#0x2c]     the saved rxinfo[0x15] low byte
CA 0xB9EA2  movw r1,#0x6fc           THE VENDOR DROP LOG ID
CA 0xB9D58  ...                      D2 accept: the 0xBD6B8/0xBD738 formatter ->
                                      g1 id0x14 (arg 7 at 0xB9E5A) / g1 id0x15
                                      (arg 6 at 0xB9E7E) address reports; node freed
```

So **route 8 + D2 == 0x40 = the vendor's own local-management consumption** (reported to
the host as id20/21); **route 8 + D2 != 0x40 = the vendor's own silent drop**. Per the
recorded RX verdict the client F1 frames are in the latter set (PD9's empty delivery
funnel; the ledger's 0x6FC reading), and the AP's frames are in this branch too during
the AP start (PD8/PD8B verdict, section 1.5). PD11's C1/C2 counters make the live D2
class of both traffic classes an explicit readout instead of an assumption.

### 1.2 The fields visible at the split point [V]

The split runs on the **normalized** rxinfo block (48 B at `0x40CBA(node) = slotbase+0xC`);
the vendor's normalization (`0xB98EA-0xB9A56`) builds it at `sp+0x30` from the raw
received-frame descriptor fields and `memcpy`s 0x30 bytes back over the block. The raw
fields the cave can therefore test (asserted in the KAT):

| rxinfo | raw descriptor source | meaning (vendor consumer) |
| --- | --- | --- |
| `[0x15]` u16 | `slotbase+0x2A` (`0xB9A04`/`0xB9A26`) | bits 2-3 route, bits 4-6 D2 |
| `[8]` bits 7:4 | `slotbase+0x1F` high nibble (`0xB982A`, `0xB99CC`) | the class nibble |
| `[6]` u8 | zeroed by the normalization; set by the routing pass `0x101D56` / the mgmt path | the destination module index (0..0x12) |
| `[9]` bits 0/1 | `slotbase+0x1D` bits 6/7 (`0xB9974`/`0xB9984`) | forward flag / secondary flag |
| `[9]` bits 5:2 | `slotbase+0x37` low nibble (`0xB9994`) | the local report's address source (`0xBD6B8` reads it) |
| `[4]` u8 | `slotbase+0x2E` (`0xB99AC`) | the S4 window-family selector |
| `[0x11]` u16 | `slotbase+0x32` (`0xB99C4`) | the MPDU frame length |
| `+0x30` byte 0 | `slotbase+0x3C` = `0x40CCE(node)` | **MPDU frame-control byte 0** (the vendor itself reads it: P gate `0xB9C1E`, routing pass `0x101D94`) |

The last row is the key: `desc = slotbase+0x3C` and `rxinfo = slotbase+0xC`, so
**`rxinfo+0x30` is the MPDU byte 0** - the 802.11 frame-control byte. The vendor's own
receiver uses it for frame classes (FC `&0xFC == 0x40` = probe-request class at the P gate;
FC `&0xFC == 0x80` = the beacon class in the routing pass), and the normalization memcpy
covers only `rxinfo+0x00..0x2F`, so byte `+0x30` is the raw MPDU and survives. [V]

### 1.3 The candidate discriminator census

Client values are the live/decoded F1-frame facts; AP values are what the split-8 route
carries during the AP start. Where no live capture exists the value is graded **[U]** and
the lane's witness counters are the resolver (section 2.5).

| # | candidate | client-origin (the F1 drop set) | the AP's own frames | separates? |
| ---: | --- | --- | --- | --- |
| 1 | **route selector** `rxinfo[0x15]&0xC` | **8** (PD9: arrived, delivery funnel empty) [V\*] | **8** by definition (they are on the split-8 route) [V] | no - it is the branch selector |
| 2 | **D2** `rxinfo[0x15]&0x70` | **!= 0x40** per the recorded RX verdict (the 0x6FC drop set) [V decode + V\* ledger; live class **[U]**] | vendor-consumed frames **== 0x40**; the AP-start reject set **[U]** | partially - separates vendor-consumed from vendor-dropped, not client from AP (the PD8B lesson); PD11's C1/C2 counters decide the live side |
| 3 | **class nibble** `rxinfo[8]>>4` (= raw `+0x1F`>>4) | **7** - the live RC-config stamp `u32[0x400002CC] = 0x4F2E`, `(v>>9)&0xF = 7` [V\* classgate3/W3] | **7** - the same hardware stamp on every frame [V decode + V\*] | **no** |
| 4 | **module/dest index** `rxinfo[6]` | **[U]** (zeroed by normalization, re-set by `0x101D56`; the split route does not need it) | **[U]** | unknown; cannot key on it this lane |
| 5 | **MPDU FC byte 0** `rxinfo+0x30` | **management request subtypes**: probe-req `0x40`, auth `0xB0`, assoc-req `0x00`, reassoc-req `0x20` (the F1 `nmcli connect` burst; standard 802.11 encodings) [I subtype composition / V decode of the byte] | the AP's own TX-loopback/frame classes: beacon `0x80`, probe-resp `0x50`, assoc-resp `0x10` [I; live **U**] | **yes** - the chosen positive signature; the vendor itself classes FC `0x80`/`0x40` |
| 6 | **frame length** `rxinfo[0x11]` | auth MPDU ~30 B; probe-req variable [I] | beacon MPDU > 100 B [I] | too variable for a first patch; not used |
| 7 | **forward flag** `rxinfo[9].0` (raw `+0x1D` bit6) | [U] live; the builder entry already gated on it (Gsel `0xB9816`, fail log `0xA5D`) [V decode] | [U] | unknown; not used |
| 8 | **report address source** `rxinfo[9]&0x3C` (raw `+0x37` low nibble) | [U] | [U] | unknown; used by the vendor formatter only |
| 9 | **dest/forward nibble** of the delivery record (`rxinfo[6]` -> `0xBC524` -> `u8[rec+2]&0xF`) | [U] (delivery-route side; the createland W2 fix supplies nibble 0) | n/a | not available at the split |
| 10 | **TA / RA / BSSID** (`MPDU+4/+0xA/+0x10`) vs the VAP MAC | client MAC (not the AP's) | the AP's own MAC | **the definitive discriminator**, but the VAP-MAC pointer chain is [U]; named follow-up (section 5) |

### 1.4 What the client frames are, live [V\*]

* PD9 fire (`build/evidence-bench-gates/2026-11-28-pd9-verdict.txt`): FW `4bdc73b4`,
  boot golden:1 / mask 0, W2 + C2 type 1 + AP clean, AP-ENABLED and beaconing
  (`scan=1`); after the auth burst **P24 = `0x00000b0b`** (+0xCC0 = 11 and +0xCC1 = 11 -
  the frames arrived and the descriptors started) and **all eight PD9 delivery-route
  counters stayed 0**, g1 id13 = 0, mask 0. The frames therefore never entered
  `0xB9EAA`; they are split-8 (route 8) frames.
* The class is 7 (`P-class-A2 = 0x4F2E`), which is why PD11 must carry the two PD5B
  compares: without them the live class-7 frames die at Gmgmt#1 (log `0x984`) before the
  split. PD5B booted safe in every prior fire (`golden:1/mask 0`, AP-ENABLED +
  beaconing).
* The D2-reject → log `0x6FC` mapping is the vendor decode; the PD5B fire's log-ring read
  was inconclusive, which is exactly why PD11 counts the classes (C1/C2) instead of
  depending on a ring walk.

### 1.5 What the AP's own frames are, and why D2 alone is not enough [V\* + I]

PD8 (force the split's `==8` to delivery) and PD8B (reroute only the vendor's D2-rejected
split frames) both degraded the AP phase: `build/evidence-bench-gates/2026-11-28-pd8b-unsafe.txt`
records attempt 2 as page `0x0017DF44/0/0x1BC000/0` + mask `0x04000010`, AP failed -
identical to PD8 attempt 2. The mask decode (`0x04000010` = undef + software marker) is
the firmware's trap/panic class, i.e. a real fault, not a readout artifact. PD8 stealing
the `D2 == 0x40` subset is expected to be unsafe (those frames are the vendor's own
management consumer input). PD8B rerouting only the D2-rejected subset also failed, so
the recorded verdict is that **the AP's own frames also inhabit the split-8 route during
the AP start**, in at least one of its D2 classes. The honest caveat: PD9 attempt 1 saw
the AP fail to beacon with *no split edit at all* (`build/evidence-bench-gates/2026-11-28-pd9-attempt1.txt`),
so the AP-phase variance family exists; the PD8B verdict cannot alone prove that the
*redirect* caused attempt 2's failure. **PD11 resolves this with measurement instead of
inference**: the unarmed witness counters record exactly which frames traverse the split
during the AP start and in which D2 class (section 2.5), before any redirect is enabled.

### 1.6 Q1 answer

**No single rxinfo byte separates the classes**: the class is identical, the route is
identical by construction, and the D2 value separates *vendor-consumed* from
*vendor-dropped* but not client from AP. The clean separation is a **conjunction** - the
vendor's own drop set (`D2 != 0x40`) **and** the frame's 802.11 class
(`MPDU FC byte 0`: management type, client-request subtype) - plus a **host-armed
window** so that the boot/AP-time traffic never sees the redirect at all regardless of
its subtype mix. The witness counters are the instrument that turns the remaining [U]
(AP-frame D2/subtype values) into live data in the same boot.

---

## 2. Q2 - the design: the safest/hardest-to-break redirect

### 2.1 Why not a D2-gate bypass alone

A redirect of every D2-rejected split frame (PD8B) is *semantically* the narrowest
vendor-drop-only redirect, but it is unsafe at AP time because the AP's own frames can be
in that set (PD8B 2/2 degraded). A redirect at the D2 gate also has a second problem: it
runs *deeper* in the local path (after the Gmgmt#2 check and the rxinfo refetch), so the
patch site is a branch inside vendor consumption logic rather than at the single routing
decision the lane actually needs to change.

### 2.2 The chosen site: the split decision itself

* **One patch site**: `CA 0xB9D20` (4 B, `bne.w 0xB9EAA` -> `bl 0x1082C0`). The `and
  #0xC`/`cmp #8` at `0xB9D1A`/`0xB9D1E` and the whole local path stay vendor bytes.
* **The cave reproduces the vendor decision exactly**: route != 8 -> `b.w 0xB9EAA` (the vendor
  delivery entry); route == 8 -> `bx lr`, whose return address is the 4-byte-BL
  fall-through `0xB9D24` - the vendor local path entry. There is **no new code on the
  delivery side** and no vendor gate removed.
* **Registers**: the cave uses only r0-r3/r12 (scratch), no stack, no calls; r4 (frame
  item), r5 (rxinfo) and r6-r11 are untouched, which is what both targets expect. The
  KAT asserts the clobber/store census.

### 2.3 The discriminator (the conjunction)

Inside the split-8 branch the cave tests:

1. **D2 != 0x40** - the vendor's own drop set (log `0x6FC`). No frame the vendor
   consumes is stolen (the PD8 regression guard; the KAT proves a `D2 == 0x40` frame can
   never be redirected).
2. **The host arm byte == `0x5A`** - the safety gate (section 2.4).
3. **MPDU FC byte 0 type == management** (`fc & 0x0C == 0`).
4. **subtype in {`0xB` auth, `0x4` probe-request, `0x0` assoc-request, `0x2`
   reassoc-request}** - the client-origin request signature; the AP's own beacon /
   probe-response / assoc-response subtypes are excluded.

Only all four together jump to the vendor delivery entry. Everything else returns to the
vendor route.

### 2.4 The arm gate: boot/AP safety by construction

The PD8 lesson is that the split-8 route carries the AP's own frames **during the AP
start**. PD11 therefore does not decide "is this a client frame" against an always-on
filter - it makes the redirect **host-armable**:

* the arm byte is `CA 0x108390`, **RAZ in the shipped image** (part of the PD4 zero
  static-data gap; KAT: the vendor image's gap is entirely zero and no literal/branch
  references the cell);
* the cave reads it with one `ldrb` and compares to `0x5A`; any other value (including
  the power-on 0) leaves the image **behaviour-identical to the vendor decision** - the
  KAT's exhaustive model proves 0 mismatches over every route/D2/FC/type/subtype
  combination for every non-`0x5A` arm value;
* the host arms only **after** AP-ENABLED + a confirmed on-air beacon, and disarms after
  the stimulus; a power-cycle clears it. The boot and AP-start windows therefore cannot
  be affected by a mispredicted discriminator, by a vendor-consumed frame, or by the
  delivery route being reached with split-8 frame content it never sees in normal
  operation.

### 2.5 The witness counters: measure the AP frames before arming

Six 8-bit counters in the same zero gap (`CA 0x108380..0x108385`, host phys
`0x407C0380..0x407C0385`) are bumped by the cave:

| counter | bumped when | what it means |
| ---: | --- | --- |
| C0 | route == 8 | split-8 frames entering the split (the AP-start witness) |
| C1 | route == 8 and D2 == 0x40 | the vendor-**consumed** local-management subset |
| C2 | route == 8 and D2 != 0x40 | the vendor-**dropped** subset (the 0x6FC set) |
| C3 | the full client conjunction (armed) | the frames PD11 redirected |
| C4 | armed, but the frame failed the type/subtype test | the armed-but-kept set |
| C5 | route != 8 | ordinary frames handed to the vendor delivery entry |

The counters are read-only observability to the host; the cave writes only those six
bytes (KAT store census). In the **unarmed** image, the C0/C1/C2/C5 deltas from the
power-on to AP-ENABLED answer the live question PD8/PD8B could not:

* `C0 == 0` through the AP start -> no split-8 frames traverse the split at AP start on
  this boot: the PD8B degradation was the AP-phase variance, and the redirect is not
  implicated;
* `C0 > 0, C1 > 0` -> the split-8 route carries **vendor-consumed** frames at AP start:
  exactly the PD8 hazard, and PD11's D2 guard keeps them on the vendor route;
* `C0 > 0, C2 > 0` -> the split-8 route carries **vendor-dropped** frames at AP start:
  the PD8B hazard; the arm gate keeps them vendor-routed until the host arms, and the FC
  subtype test decides whether the client signature catches them during the armed window.

### 2.6 Failure modes (all fail-closed)

| failure | consequence | safety |
| --- | --- | --- |
| arm cell unwritable / unreadable by the host | readback != `0x5A` -> the fire stops before the stimulus | none - image stays vendor-identical |
| host write visible in host DRAM but **not observed by the device CPU** (cache/coherency; the cell is device DRAM) | C3 stays 0, no redirect, g1 id13 stays 0 | none; the fire detects it (`C2 > 0, C3 == 0`) and the follow-up must use an uncached/device-IO arm path [U] |
| an AP/other frame matches the client conjunction while armed | it is delivered through the vendor delivery route | bounded to the armed window; the route's own gates drop it (log `0x8A5`/`0x822`/`0x49F`/`0x4B3`) rather than corrupting vendor state |
| the delivery route faults on a split-8 frame (the residual PD8B risk) | page/mask degrade during the armed window only | the fire is attended, recovery armed, power-cycle + PD4 rollback |
| a split-8 frame is D2-accepted (`0x40`) | never touched | this is the PD8 regression guard, proven exhaustively by the model |

### 2.7 Rejected alternatives (ranked)

| design | why not |
| --- | --- |
| PD8: force the split's `==8` to delivery | steals the vendor-consumed D2-accepted frames; 2/2 degraded; retired |
| PD8B: bypass the D2 gate for every D2-rejected frame | no arm window, no frame-class discriminator; 2/2 degraded; cannot separate client from AP |
| D2 + class-nibble test | the class is the same (7) for every frame - no discrimination |
| always-on D2 + FC-subtype test (no arm gate) | would be inert only if the AP's frames never carry a request subtype; the live AP-frame values are [U], and the PD8 lesson says a behavioural change at AP time is the one thing to avoid - the arm gate removes the bet entirely |
| redirect at the delivery route (0xBA07E) instead of the split | the split frames never reach it (PD9); the redirect must happen at/before the split |
| patch the MAC class/config register | host-unwritable (W3/W3-KNOB closed) |

---

## 3. Q3 - the build, the artifact and the KAT

### 3.1 The recipe (one combined recipe on the PD4 base)

| seg | file | CA | len | patch |
| ---: | ---: | ---: | ---: | --- |
| S1 | `0x79D04` | `0xB9D04` | 2 | `cmp r3,#0x10` -> `cmp r3,#0x70` (PD5B Gmgmt#1; carried verbatim) |
| S2 | `0x79D42` | `0xB9D42` | 2 | `cmp r1,#0x10` -> `cmp r1,#0x70` (PD5B Gmgmt#2; carried verbatim) |
| S3 | `0x79D20` | `0xB9D20` | 4 | `bne.w 0xB9EAA` -> `bl 0x1082C0` |
| S4 | `0xC82C0` | `0x1082C0` | 184 | the filter cave (our code; source window RAZ in PD4) |

The builder refuses same-window composition across recipes, so the two PD5B segments are
carried inside this one recipe and the KAT asserts they are byte-identical to
`../wifi-fw-class-patch/PD5B-MGMT.recipe.json`. The cave is OUR code assembled with the
repo toolchain (`build/linux-kbuild/toolchain/.../arm-none-linux-gnueabihf-`) at absolute
link addresses (`-Ttext=0x1082C0`, and the 4-byte site at `-Ttext=0xB9D20`); its source is
[tools/pd11_cave.S](tools/pd11_cave.S) / [tools/pd11_site.S](tools/pd11_site.S).
No vendor bytes are tracked: the recipe carries our patch bytes and window hashes only.

### 3.2 The artifact and the diff census [V]

| item | value |
| --- | --- |
| artifact | `/home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin`, **928,920 B, sha256 `7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e`** |
| builder | `--build` PASS, `--verify` PASS, `--verify-manifest` PASS (`evidence/build.txt`) |
| diff vs PD4 | **173 bytes**, every one inside the four recipe windows |
| diff vs the fired PD5B | **171 bytes**: 3 in the split site + 168 in the cave |
| image header | file `0x00..0x4F` (entry words + reserved exception records) byte-identical to PD4; the handshake page window untouched |
| PD4 cave | `CA 0x108240..0x10827F` byte-identical to PD4 (PD4's own patch is preserved) |

### 3.3 The zero-gap safety proof [V]

* the PD4 zero static-data gap is **entirely zero in the vendor image** over
  `[0x108197, 0x108413)` (636 B; the PD4 lane's 637-byte inclusive window) and PD4
  itself only uses `0x108240..0x10827F`;
* the cave (`0x1082C0..0x108378`), the counters (`0x108380..0x108385`) and the arm cell
  (`0x108390`) all lie in the residual zero region, after PD4's cave;
* a whole-image census finds **no literal word and no branch/ADR target** pointing into
  `[0x1082C0, 0x108391)` in the vendor image or in PD4 - the region is dead data until
  the one BL at `0xB9D20` calls it;
* the cave branches only within itself or to `0xB9EAA`; it contains no BL/BLX/push/pop;
  its only stores are the six counter bytes; it clobbers only r0-r3/r12.

### 3.4 The KAT coverage (181 checks, `--selftest`)

* pins: the vendor/PD4/PD5B/PD11 sha256+len; PD4 rebuilt from the vendor blob + the
  committed PD4 recipe; PD11 rebuilt from PD4 + the PD11 recipe; the PD11 artifact ==
  the recipe output.
* the recipe: 4 windows, the carried PD5B segments byte-identical, the window source
  sha16s, every segment's `expect` decode, no segment touching the protected image
  header.
* the image: the header/exception-record area untouched, the diff census (173 bytes,
  inside the windows), the handshake page untouched, the PD4 cave preserved, the zero-gap
  and reference census.
* the vendor chain: the split compare/branch, the local `bx lr` fall-through, the
  delivery entry and every named gate/log id (`0x984`, `0x6ED`, `0x6FC`, `0x8A5`,
  `0x822`, `0x497`, `0x49F`, `0x4B3`), the rxinfo/desc resolver arithmetic
  (`rxinfo = slot+0xC`, `desc = slot+0x3C` -> MPDU FC byte = `rxinfo+0x30`), the
  vendor's own FC-byte classes (`0xB9C1E`/`0x101D94`).
* the cave: every instruction at its CA, the two literals (counter base and arm cell),
  the branch-target census, the no-call/no-stack/clobber/store census.
* the **total semantic model**: every combination of the 4 route values x 8 D2 values x
  4 FC type values x 16 subtypes x 5 arm values, asserting (a) unarmed == vendor
  exactly, (b) D2-accepted is never redirected (PD8 regression), (c) route != 8 always
  delivered, (d) the redirect set is exactly the 28-point client space, (e) the counter
  semantics.

---

## 4. Q4 - the fire (the witness -> arm two-stage pass)

The full procedure is [FIRE-RECIPE.md](FIRE-RECIPE.md); the one-boot design:

1. **fresh power cycle**, push `FIRMWARE.PD11.bin`, the accepted R5 2.4 load line with
   `fw_path=hi_wifi/FIRMWARE.PD11.bin`, the proven ladder, the interface-before-C2 order,
   the W2 record heads + C2 type 1 (so the delivery route's dest nibble resolves to 0 for
   modules 0..4), then hostapd `cudy-ap-test-he` to AP-ENABLED + a confirmed on-air
   beacon. **Page golden:1 / mask 0 at every step.**
2. **the witness stage (UNARMED)**: read C0..C5 at the power-on, after C2, and after
   AP-ENABLED. These deltas are the live AP-frame answer of Q1. C3/C4 must be 0 (nothing
   can be armed yet). Any non-golden page / nonzero mask -> stop, power-cycle.
3. **arm**: read the arm cell (`0x407C0390` == 0), write `0x5A` via `bar0write3`, read
   back - if the readback is not `0x5A`, STOP (fail-closed: no redirect, image still
   vendor-identical).
4. **the stimulus**: the standard bounded laptop auth burst; then read C0..C5 (C3 delta
   is the redirect count), g1 id13 (`0x40831290`, pre/post delta), g1 id0x14/0x15 (must
   not move), P24, the page/mask, and the log ring.
5. **disarm** (write 0, read back); record. **PASS = g1 id13 delta > 0 with C3 delta > 0
   and page golden:1 / mask 0**; the decision table and abort/rollback are in the fire
   recipe.

---

## 5. Corrections, honest unknowns, what would falsify this report

### 5.1 Corrections to the prior lanes

* **"the split-8 branch is a sink"**: corrected by `wifi-rx-post-class` - it is the
  vendor's management-report consumer (`0xBD6B8`/`0xBD738`, g1 id0x14/0x15 for the
  D2-accepted subset) with an explicit D2-reject drop (log `0x6FC`). The client frames are
  in the drop subset.
* **"PD8B proves the redirect cannot work"**: PD8B proves a *blanket* D2-reject redirect
  is not safe at AP time; it does not prove a frame-class-discriminating, host-armed
  redirect cannot work. PD11 is the discriminating version, and its witness stage
  measures the exact AP-frame classes before any redirect is enabled.
* **"class/D2/dest is the discriminator"** (the mission's candidate list): the class is
  identical for all frames (RC-config stamp 7); D2 separates vendor-consumed from
  vendor-dropped; the dest nibble lives on the delivery side; the decodable split-point
  discriminator is the **MPDU frame-control byte** (`rxinfo+0x30`), which the vendor's own
  receiver already uses for its frame classes.

### 5.2 Honest unknowns ([U])

* The **live AP-start frame classes**: the D2 class and FC subtype mix of the frames that
  traverse the split during the AP start. The witness counters (C0/C1/C2/C5) plus the
  armed C3/C4 provide them in the first PD11 boot; until then this lane's AP column in
  T4 is inference.
* The **arm-cell visibility to the device CPU**: the cell is in the firmware's DRAM
  (host-mapped at `0x407C0390`); whether the device CPU observes a host write to that
  line depends on the device's cache attributes, which this host-only lane cannot test.
  The fire's readback + the C3/C4 counters decide it; if not visible, the follow-up arm
  path must be an uncached/device-IO cell or a firmware-side poll (a new design, not this
  one).
* The **client stimulus subtype composition**: the F1 burst is an `nmcli connect` (scan ->
  probe -> auth -> assoc); the exact mix is not in the committed evidence (P24 gives 11
  frames, not their types). The filter's whitelist covers all four request subtypes; C3/C4
  show the split.
* The **module/dest index** `rxinfo[6]` for split frames, and therefore which delivery
  sub-route a redirected frame would take (ordinary module route vs the module-18
  fan-out). Either is a vendor path and either can only drop (log `0x8A5`/`0x49F`) - a
  redirection that does not deliver is still a safe, informative result.
* **The residual delivery-route fault risk** on split-8 frame content: the arm window
  bounds it to the attended stimulus; the page/mask and P25 staged frame record it.

### 5.3 What would falsify this report

* a PD11 boot whose page is not golden/or whose mask is nonzero **before** arming -> the
  unarmed-equivalence claim is wrong (the cave or the carried compares changed behaviour);
  stop and re-derive;
* C3 > 0 while the arm cell reads 0 -> the arm gate's decode/visibility model is wrong;
* C3 > 0 but g1 id13 stays 0 and the ring shows only delivery-route drops -> the
  redirect target/route needs the module/dest field fixed (the `rxinfo[6]`/dest-nibble
  follow-up), not the split filter;
* an armed-window page/mask degradation -> the residual split-8 delivery risk is real for
  this frame class; the lane moves to the tag/address discriminator (candidate 10);
* a split-8 frame with `D2 == 0x40` being redirected -> the KAT model is wrong (it cannot
  be by construction; the check is the C1 vs C3 counters).

---

## 6. Safety

Read-only static analysis and a local image build; the lane touched no device. The fire
recipe only loads a firmware file: no flash, no partition write, no register write, no
`rmmod`; the only device-RAM writes are the sanctioned createland W2 heads and the PD11
arm byte (both read back). Never write CA `0x400392F0`; never read the RC misc window
`0x10161000`; never write the class config register (the W3 line is closed); never write
the log ring. UART is read-only. Every fire is human-attended with `tools/bench-link.sh`
PASS and the recovery door READY; any page/mask anomaly -> power-cycle, roll back
`fw_path` to `hi_wifi/FIRMWARE.PD4.bin`. No vendor binary, firmware byte or secret leaves
the machine; the artifact and its manifest stay under `/home/shibbityshwab/fwpatch11/`.

## 7. Grades and scope

[V] re-derived here and asserted by the KAT; [V\*] committed lane / bench evidence cited;
[I] inference; [U] needs a device read. The lane built one local artifact
(`/home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin` + manifest) and touched no other
lane.
