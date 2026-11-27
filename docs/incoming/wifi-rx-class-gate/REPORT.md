# REPORT - the class-nibble gate 0xB9864, the dest0-record wiring, and the named fix

**Lane:** wifi-rx-class-gate. **HOST-ONLY static decode** of the pinned
`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin` (928,920 B,
sha256 `7fc87e20...c3ef311b`; **CA = file offset + 0x40000**). Companions:
[README.md](README.md), [TABLES.md](TABLES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/](tools/), [evidence/](evidence/). Tool: --selftest **34/34 PASS**; every
CA/field/value below is asserted there. Bench facts are cited from
`build/evidence-bench-gates/2026-11-28-f1-nibble-clean/box-state.txt` (mem-entries
2026-11-28 11:50 - the newest dated entry) and not re-fired.

Grades: [V] re-derived here, [V*] committed earlier lane / bench, [I] inference,
[U] needs a device read.

---

## 0. Verdict (one paragraph)

The F1-nibble-clean pass closed every gate the prior lanes owned: the create landed
(body4 = {4,0,0,0}), the 19 pool heads resolve byte2 = 0 (the host dest nibble), the
builder demonstrably RUNS (+0xCC0/+0xCC1 = 12/12), the len-cap counter +0xCC5 stayed 0,
and still no g1 id13 - so the drop is one of the builder's remaining **no-counter** gates.
This lane decodes them to the last instruction and eliminates all but one. The dest0
record is **not** broken: its live `word0 = 0x00000000` is the *by-design* destination-start
index (the per-dest init writes `[dest0] = sl = map[0x103FB8+0] = 0` at 0x47E10), and the
fields the post actually reads - `[+4] = 0x00103FB8` (the hcc map), `[+8] = 0x00171B70`
(queue array), `[+0x10] = 0x00171F54` (group array) - are written by the same init that
creates the HCC threads that demonstrably serve every working H2D message. The queue/
notifier is **not** broken: g1 → q0 → customer0 "HCC TX Thread" → ETE → D2H is the exact
path of the g1 id3 config replies the host already receives. The one gate left standing is
the **class nibble**: `0xB9864` reads `u8[0x40CCE(frame)-0x1D] >> 4` (the high nibble of
the frame node's `rxinfo[0x13]`) and drops the **whole descriptor** - log `0xA6A`,
return `0x8B2D`, **no counter** - unless it is 1 or 2 (and the mgmt path then requires
**exactly 1** at `0xB9CFE`). No CPU instruction writes that byte per frame (machine
census); the nibble is stamped from the MAC RX class config word (device-IO
`0x400002C4` bits 12-15), read once by the init-time template packer `0x46FC0` into the
record at fw `0x16FBB8` - a word the firmware never writes and our clean-room host never
programs, so our boot leaves it at the reset default and every auth frame arrives class
0/3. **The missing field is the class byte.** The fix is a host-window precondition write
in the createland W1/W2 pattern (never a firmware patch): the read-only probe first
proves the live class byte is 0/3, then the approval-gated **W3** writes class 1
(`0x00001000`) to the config register once, write-only, never read back.

---

## Q1. What 0xB9864 checks, what the auth frames carry, why they fail

### 1.1 The gate, instruction-level [V]

The Gsel/Gclass block (0xB9816-0xB98B2, all asserted):

```
0xB981C  0x40CCE(frame)          r0 = the descriptor base (= slotbase+0x3C)
0xB9820  ldrb r7,[r0,#-0x1F]     the forward-flag byte   (= u8[slotbase+0x1D] = rxinfo[0x11])
0xB982A  ldrb r4,[r0,#-0x1D]     the class byte          (= u8[slotbase+0x1F] = rxinfo[0x13])
0xB982E  ubfx r7,r7,#6,#1        forward flag = bit6
0xB9832  lsrs r4,r4,#4           class nibble = the HIGH nibble
0xB9834  cbz  r7 -> 0xB9858      flag 0: direct list (0x102662 -> the sp+0xA0 list)
0xB983E  bl 0xB2CF4              flag 1: forwarded prep; fail -> log 0xA5D, 0x8B2D
0xB9864  cmp  r4,#3
0xB9866  beq  0xB989A            nibble == 3  -> DROP-ALL
0xB9868  cbz  r4,0xB989A         nibble == 0  -> DROP-ALL
0xB989A  log(0xA6A, nibble); 0xC510A frees the list; return 0x8B2D   (NO COUNTER)
```

So: **drop-all iff the nibble ∈ {0, 3}; pass iff ∈ {1, 2}** among the values the
producers can emit. (The literal comparison would also accept 4..15, but no writer in the
image can emit them - the only nibble sources are the 4-bit config field and the 2-class
MAC stamp; the "must be 1/2" reading of rxdisp2 is confirmed for the producible range.)

The byte's home: `0x40CCE(frame) = 0x409EA(frame)+0x3C` and the rxinfo block sits at
`0x40CBA(frame) = +0xC`, so `desc-0x1D = slotbase+0x1F = rxinfo+0x13` (asserted
arithmetic: 0x3C-0x1D = 0xC+0x13). The descriptor region is the **upper half of the
node's 48-byte RX-info block** (slotbase+0x1C..+0x3B).

### 1.2 The mgmt path needs exactly 1 [V]

After the normalization re-packs `rxinfo[8] = (u8[desc-0x1D]>>4)<<4 | bit4(u8[desc-0x1F])`
(0xB99CC-0xB99E8 - a *preserve*, not a create), the chip-manager fan-out path (class byte
`info[4] > 0x1B`) checks at 0xB9CFE:

```
0xB9CFE  ldrb r2,[r5,#8]         rxinfo[8]
0xB9D00  and  r3,r2,#0xF0
0xB9D04  cmp  r3,#0x10
0xB9D06  beq  0xB9D16            pass iff the class nibble == 1
0xB9D08  log(0x984)  -> free node, no counter
```

So an **auth (management) frame must carry class nibble 1**: 0 fails Gclass outright,
2 passes Gclass but dies at 0xB9CFE, 3 dies at Gclass.

### 1.3 Who writes the byte - and what our boot's frames carry [V + I]

* The normalization **preserves** the nibble from the raw descriptor bytes; it never
  invents it (asserted field map).
* **No CPU instruction stores to `slotbase+0x1F` anywhere in the RX frame path** - the
  machine census covers the builder 0xB9780-0xBA1C8, the decoder 0xBA1C8-0xBA4A4, the
  producer 0xB53A4-0xB549C, the post 0x102744-0x102818 and the resolver 0xBC524-0xBC55C
  and finds zero `strb #0x1F` sites. The +0x1F byte stores this lane identified in the
  real code are record/object inits (band records at 0x45424/0x48A88/0x4B578, a PPDU
  record at 0x4F668) plus the **init-time template packer** and its variant
  (0x47110/0x4758C) - none of them a pool-node descriptor writer.
* The template packer (0x46FC0-0x4712A, part of the SMAC RX init family 0x46C00-0x474A0)
  packs a 0x30-byte RX-descriptor config record at **fw 0x16FBB8** from the RC config
  register block whose base literal is **0x40000280**:
  `[0x16FBB8+0x1F] = ubfx(u32[0x40000280+0x44], 12, 4) = ubfx(u32[0x400002C4], 12, 4)`
  (asserted: 0x4710A/0x4710C/0x47110 + the two literals). The firmware **only reads** this
  register block (no store into the 0x4016xxxx RC-misc family, and no store targeting the
  base); the vendor host modules hold no literal for it either (local scan) - so the word
  is programmed by the vendor's RC/host setup that our clean-room boot does not run, and
  our boot sees the **reset default**.

**Why the frames fail:** with the config word at the reset default, the MAC stamps the
received frames' descriptor class byte 0 (unclassified) or 3 (invalid/control) - Gclass
drops the descriptor whole with log 0xA6A and no counter, exactly the F1 signature
(descriptors START 12/12, zero deliveries, +0xCC5 0, mask 0). The value is a received-frame
property our ladder never configured - not firmware state, not the queue.

---

## Q2. The path from nibble-0 to g1 id13 - and every silent no-counter death [V]

### 2.1 The build (0xBA144-0xBA172)

With the dest nibble resolved to 0, the per-frame loop builds the g1 id13 exactly as
rxdisp2 decoded: `hdr[0] group nibble = 1` (0xBA144/0xBA14A, sb=1 from 0xBA0AA),
`hdr[6] = 13` (0xBA150), `hdr[4] = frame_len+0x3C` (0xBA146/0xBA156),
`hdr[1] bits7:4 = u8[dest+2]` / `hdr[2] = u8[dest+1]` / `hdr[3] = u8[dest]`
(0xBA15C-0xBA172), MPDU copy 0x4BDCE, post 0x102760 at 0xBA17A.

### 2.2 The enqueue (0x102760 + 0x102744 + 0x1024CE)

```
hdr[9] = hdr[1]>>4                                   (0x102782-0x102788)
dest rec = 0x171B6C + 0x448 + 0x18*hdr[9]            (0x10279A-0x1027AA)
group = hdr[0]&0xF                                   (0x1027AC-0x1027B0)
0x102744(dest_rec, group):  [dest+4]!=0, [dest+0x10]!=0,
                            [[dest+4]+0x10] > group  -> group_rec = [dest+0x10]+0xC*group
item[13].stats++  (id 13 < max id 40)                (0x1027BA-0x1027CC)
qidx = [group_rec+8] = 0 (g1 -> q0)                  (0x1027CE)
queue = [dest+8] + 0xE4*qidx  ([[dest+4]+8] > qidx)  (0x1024CE)
lock(queue+0xC); 0x102662(msg, queue+0x40); unlock   (0x1027E0-0x1027F6)
notifier = [queue+0xC0] = customer0 (0x171E1C)
  customer0+0x48 = 1 (atomic 0x1024BC); 0xC2A54(customer0+4)   -> wake
"HCC TX Thread" (entry 0xC515F) drains q0 -> ETE deposit -> d2h notify 6
```

### 2.3 Where it can still die with no counter (the complete silent surface)

| # | site | condition | signature |
| --- | ---: | --- | --- |
| S1 | 0xB9864 | class nibble ∈ {0,3} | log 0xA6A, whole descriptor, no counter |
| S2 | 0xB9CFE | mgmt path class nibble != 1 | log 0x984, per-node, no counter |
| S3 | 0xB9A84 | info[2] > frame_len | log 0x9A4, per-node, no counter |
| S4 | 0xB9A9A/0xB9B30 | info[4] outside the window family ([chip+0x5E] selects) | logs 0x9F5/0x9EE, no counter |
| S5 | 0xB9B72 | 0x961AE(0x12) fails (chip-manager record missing) | log 0x384, no counter |
| S6 | 0xBA134 | dest = 0xBC524(idx) == 0 (idx > 0x12 or empty entry) | log 0x49F, no counter |
| S7 | 0xBA17A | 0x102744/0x1024CE fail ([dest+4]/[dest+0x10]/bounds) | post 0x8B2D -> log 0x4B3, free, no counter |
| S8 | 0x102814 | q0+0xC0 notifier NULL | post returns **0** (success!) - the msg sits in q0 forever, no log, no counter |

**S7/S8 are impossible on our boot:** the dest0 record fields are static-init (Q3 below),
the group/map bounds (7 > 1, 3 > 0) are static, and a NULL q0 notifier cannot coexist with
the delivered g1 id3 replies (same q0/customer0). With the nibbles clean, only **S1-S6**
(descriptor content) remain - and of those, S1/S2 are the class byte.

---

## Q3. Which field is missing - and the named fix

**The class byte is the missing field.** The other two candidates are exonerated:

* **dest0 record content: not it.** The bench note flagged `word0 = 0x00000000` as
  suspicious - it is the **programmed value**: 0x47E10 stores `sl` (the map's dest-start
  = 0) into `[instance+0x448]` = dest0 word0, and 0x47DF8/0x47E3C/0x47E4E/0x47E60 store
  `[+4] = 0x00103FB8` (map; `[map+8]=3` n_queues, `[map+0x10]=7` n_groups),
  `[+8] = 0x00171B70` (queue array), `[+0xC] = 0x00171E1C` (customer array),
  `[+0x10] = 0x00171F54` (group array) - all asserted. The same init creates the three HCC
  threads; the bench's P20b (q1 notifier 0x171E84 EXACT) and the working H2D prove it ran.
* **queue/notifier: not it.** q0+0xC0 = customer0 is installed by the bind loop (0x48100)
  of the same init; g1 → q0 → customer0 "HCC TX Thread" → ETE → D2H is the path of the
  working g1 id3 config replies.

**The fix - a host-window precondition write (the createland W1/W2 pattern), never a
firmware patch.** The class nibble's only in-image source is the config word the init
packer consumes: device-IO **0x400002C4** bits 12-15 (base 0x40000280, +0x44). The
firmware never writes it; our host never programs it; on a stock boot the vendor host
stack programs it ([I] - the vendor .ko holds the device-IO window base 0x3B8000, and
no other writer exists in the scanned artifacts). Therefore:

1. **Probe first (read-only, no write):** read the packed template byte
   `u8[fw 0x16FBB8+0x1F]` at **phys 0x40887BD7** (the byte IS the packed nibble - the
   packer writes `ubfx(u32[0x400002C4],12,4)` there) and the live frame node's class
   byte (the band RX-list walk, FIRE-RECIPE). If the template reads 0/3, the class
   config is confirmed missing. (Never read the register itself - it is in the RC config
   block; the template RAM read carries the same information safely.)
2. **Then W3 (approval-gated, write-only, never read back):** write
   **`u32 0x00001000` to phys 0x403B82C4** (device-IO 0x400002C4; bits 12-15 = 1 = mgmt
   class), once, before the AP plan / the auth stimulus, exactly like createland's
   W1/W2 - and, if the Lead prefers zero new register classes, first try re-running the
   firmware's SMAC RX init path (the 0x46C00-0x474A0 family) so the packer re-reads the
   word after any host-side RC setup. Never read the register back; verify only through
   the D2H catalogue + the counter ladder.

---

## 4. Corrections to the bench notes

* **"dest0 word0 = 0 (the wiring candidate)" is not a defect** - it is the destination
  start index, written by the per-dest init; the wiring fields the post reads are the
  static map/queue/group pointers asserted in TABLES T2.
* **The class-nibble gate is exactly `{0,3} -> drop-all`** (cmp #3/beq + cbz), so the
  rxdisp2 "must be 1/2" reading is instruction-precise for the producible range, and the
  mgmt path adds an exact `== 1` check (0xB9CFE) that was not in the earlier matrices.
* **The class byte's writer is outside the CPU path** - matching the rxidx lane's
  non-CPU-writer finding for the pool heads; the init packer's source (0x400002C4) is the
  concrete config word, and it is **host-programmed**, which is why the vendor-stock boot
  (with the vendor host stack) never shows this drop.

## 5. What would falsify this report

* P-class-A/B read a class nibble 1 or 2 while frames still do not deliver -> the class
  gate is exonerated; re-check S3-S6 (read info[4]/chip+0x5E live) and the P-g1 stats.
* P-g1 item[13].stats moves with no delivery -> the drop is post-build (TX thread/ETE) -
  re-check the dest0/q0 reads and the D2H channel.
* A W3 write with no delivery change AND a moved P-g1 stats -> the class config register
  is not the live lever (the template is init-time-only); revert to the message route.
* A bench read of u8[slotbase+0x1F] that differs from P-class-A on a quiet boot -> the
  per-frame stamp has a second writer; the stepwise re-read names it.

## 6. Safety

Read-only loads only; no writes anywhere in the probe; never write CA 0x400392F0; never
read the RC misc window (host 0x10160000-class / firmware 0x4016xxxx); W3 is
approval-gated, write-only, never read back; no retries on a failed width; one coherent
boot per tuple; P0/ready-pair before the class pass. This lane touched no device.

---

## 7. CORRECTIONS (2026-11-28 12:40, the classgate3 corrective lane - live classgate-pass
data + the chip-type-3 re-derivation; tool --selftest now 49/49 PASS)

The classgate pass (`build/evidence-bench-gates/2026-11-28-classgate-pass/box-state.txt`,
mem-entries 2026-11-28 12:10 - the newest dated entry) read live: the config word
u32 @ phys 0x403B82C4 = **0x7298**, the template probe u8 @ phys 0x40887BD7 = 0xff
(dword 0xffffffff), and the dest0 record = {0, 0x103FB8, 0x171B70, 0x171E1C, 0x171F54,
0x171FA8}. The W3 did NOT fire (correctly - the probe gate failed). This section corrects
the model with those data plus a re-derivation of the packer's chip-type dispatch. Every
claim below is asserted by the tool's CORR/CORR2 checks.

### C1 - Q1 answer: nothing writes 0x400002C4 on our boot; 0x7298 is the chip's own
power-on value, and its bits are template fields, not a "reset 0/3 default" [V + I]

The writer census over every candidate:

* **The firmware init chain never writes it.** The only literal slots in the image that
  reference the RC config block are the six 0x40000280 bases (0x40D84/0x40DE8/0x41374/
  0x45918/0x4719C/0x4761C) plus two 0x400002A8 chip-id slots (0x411D4, used at
  0x40EFA/0x41078) - all eight sites are READS (asserted instruction-by-instruction; the
  only stores in their windows go to stack/other objects, and the 0x41086 store writes
  0x40005018 = the status area, not the block). No `movw/movt #0x4000` pair forms any
  address in 0x40000280-0x40000300, no literal slot holds 0x400002C4, and the image
  contains no dword 0x7298 anywhere.
* **The boot ROM never writes it.** The 16 KiB ROM dump (rom16k.bin) contains no
  reference to 0x40000280/0x400002C4/0x400002CC/0x400002A8 or to the value 0x7298.
* **The vendor module does not write it on our boot** - it is not even loaded - and it
  has **no register-offset reference to 0x82C4 or 0x82CC anywhere in its data sections**
  (.data/.rodata/.rodata.str1.4 census = 0 hits). The dead lane's "dump table @0x279B28"
  and "access row @0x2A8DA0" are **misreads of ELF bookkeeping** (both file offsets sit
  inside .symtab per the ELF32 section table). The module does carry the ALG config
  machinery (`g_ast_alg_cfg_process_info_table`, 414 entries; the "always_tx" item with
  its analyzer handler `alg_cfg_args_analysis_always_tx` @0x14D62C), so a vendor-stock
  boot *may* reprogram RC-config words through the name-addressed ALG path [U] - but on
  **our** boot no writer exists.

**Conclusion: 0x7298 is the chip's own power-on/hardware default** (presumably
efuse/strap-derived inside the SoC), identical on every boot that does not run the vendor
host stack. The original lane's "our boot leaves it at the reset default with the class
nibble 0/3" was wrong twice: the default is **0x7298**, and (C3) on our chip the class
byte does not come from this word at all.

The full 0x7298 field map (via the packer's template map, all asserted):

| bits | live | template field | what a flip changes |
| --- | --- | --- | --- |
| 0-3 | 8 | [0x16FBB8+1] (slot+1) | slot header byte 1 nibble |
| 4-7 | 9 | [0x16FBB8+2] (slot+2) | slot header byte 2 nibble |
| 8-11 | 2 | [0x16FBB8+0x15] = rxinfo[9] (**ALL chip types**) and [0x16FBB8+0x27] = rxinfo[0x1B] (type-1 only) | rxinfo field nibbles |
| 12-15 | 7 | [0x16FBB8+5] = slot+5 = the pool {class,flavor} byte = **7 = {class 1, flavor 3}** (ALL types); the class byte ONLY on chip-type 1 | bit12 = pool class; bits 13-14 = pool flavor (flavor 3 = pool 0x102ABA8, stride 0x684 - the 0x680-cap pool G8 matches) |

The set bits are **{3, 4, 7, 9, 12, 13, 14}** - bit 11 (0x800) is NOT set; the
classgate-pass note's "3/4/7/11/13/14" has a slip (11 for 9).

### C2 - Q2 answer: the template byte lives at fw 0x16FBB8+0x1F, IDENTITY window -
phys 0x40827BD7 (BAR0 0x827BD7); the folded probe was a window miss [V]

The packer's r1 = 0x16FBB8 is a literal used directly (0x46F86, slot 0x471A0); the
record's byte 0 = u8(efuse_chip_id) = 0x86 (0x46F88-0x46F8A), and the 0x723CE sanity
gate reads u8[0x16FBB8] and returns 0 iff it is non-zero - pinning the record's RUNTIME
identity address. The class byte is [0x16FBB8+0x1F] (main 0x47110 / variant 0x4758C),
the fwd-flag byte [0x16FBB8+0x1D] (variant 0x475CA). The correct host conversion is
identity: 0x406B8000 + 0x16FBB8 + 0x1F = **0x40827BD7**. 0x16FBB8 sits between the
live-pinned identity reads P21 chip0+0x1A00 (CA 0x15E408 -> 0x174BF0) and P20b q1+0xC0
(CA 0x171D14 -> 0x171E84 EXACT, 2026-11-27 21:00 ledger), so the window is proven live.
The lane's +0x60000 fold (0x40887BD7) extrapolated the pool-table rule (fw literal
0x119758 -> runtime 0x179758) onto the template - **falsified live**: the folded address
reads 0xffffffff (unmapped), so the classgate pass's 0xff tells us nothing about the
template value. The identity byte is still unread [U].

### C3 - THE correction the model needs: on our chip (type 3) the class byte comes from
0x400002CC bits 9-12, NOT from 0x400002C4 bits 12-15 [V]

The packer dispatches on the chip type (0x40D60: u8[u32[0x400002A8]] - {2,0x34}->1,
{5,0x85}->2, else->3; 0x470B0/0x470B4/0x470B6). Our unit's efuse_chip_id = 0x186
(device-measured, wifi-firmware-re) -> u8 = 0x86 -> **type 3** -> the 0x4752C variant
runs for every type != 1, and the type-1 tail (0x470BA-0x4712A, which holds the
0x4710A-0x47110 store of 0x400002C4 bits 12-15 into +0x1F) is **skipped**. The variant
stamps instead:

```
[0x16FBB8+0x1F] = ubfx(u32[0x400002CC], 9, 4)   (0x47586-0x4758C) - the CLASS byte
[0x16FBB8+0x1D] = ubfx(u32[0x400002CC], 1, 4)   (0x475C4-0x475CA) - the fwd-flag byte
[0x16FBB8+0x1E] = ubfx(u32[0x400002CC], 5, 4)   (0x475CC-0x475D2)
[0x16FBB8+0x1C] = ubfx(u32[0x400002C8],13,3)|(u32[0x400002CC]&1)<<3 (0x475B2-0x475C2)
[0x16FBB8+0x20] = ubfx(u32[0x400002CC],13,3)|(u32[0x400002D0]&1)<<3 (0x4752C-0x4753C)
```

So the live 0x7298's bits 12-15 = 7 stamp **template+5 (the pool {class,flavor} byte =
{1,3})** - not the class byte. The actual live class nibble is **u32[0x400002CC] bits
9-12, which the classgate pass never read** [U]. (The template packs the nibble in the
byte's LOW half while the builder reads the HIGH half of the slot byte - the MAC's
per-slot stamping places it, the lane's standing no-CPU-writer model; either way the
lever value is unambiguous: the config nibble must be 1, matching the vendor-stock
observed class 1.)

### C4 - Q3 answer: the corrected W3 is the RMW on 0x400002CC; the 0x1298-to-0x400002C4
write is REFUTED [V]

* **Corrected W3 (the class lever):** read u32 @ phys 0x403B82CC (P-class-A2, decisive,
  before any write); if the class nibble (v>>9)&0xF != 1, write
  **u32 (v & ~0x1E00) | 0x0200 -> phys 0x403B82CC** - sets bits 9-12 = 1 (the mgmt-pass
  value at 0xB9CFE), preserves bits 1-4 (the fwd-flag source) and all other fields.
  Approval-gated, write-only, never read back; verify only via the D2H catalogue + the
  counter ladder.
* **The mission's RMW 0x1298 -> 0x403B82C4 is REFUTED by the field semantics:** the
  arithmetic (0x7298 & ~0xF000) | 0x1000 = 0x1298 is right, but bits 12-15 of 0x400002C4
  are the pool {class,flavor} field on ALL chip types. The write would flip template+5
  from 7 ({class 1, flavor 3} - pool 0x102ABA8/0x684) to 1 ({class 1, flavor 0} - pool
  0x1048C48/0x44): the slot resolver (0x409EA/0x408F8) would index the WRONG pool, and
  the class byte (fed by 0x400002CC on our chip) would be untouched. **Never fire it.**
* The original whole-word W3 0x1000 was doubly wrong: it cleared bits 3/4/7/9/13/14
  (template+1/+2/+0x15 fields) AND targeted a non-class field on chip-type 3.

### C5 - dest0 word5 is 0x171FA8, not "BSS 0, skipped" [V]

The live 6-word record {..., 0x171FA8} is the programmed value: the 4th per-dest offset
is 0 (not 3), so 0x47E64-0x47E70 stores instance+4*(0+0x10F) = 0x171B6C+0x43C =
0x171FA8 = the group-array end (0x171F54 + 7*0xC). The original TABLES row "skipped
(default)" was wrong; everything else about the dest0 wiring stays as decoded.

### C6 - what would falsify this correction

* P-class-A2 reads a class nibble 1 while frames still do not deliver -> the class gate
  is exonerated on this boot; re-check S3-S6 (info[2]/info[4]/chip+0x5E) and the fwd-flag
  byte bits (the same read exposes them: 0x400002CC bits 1-4).
* The W3 write on 0x400002CC with no delivery change AND a moved P-g1 stats -> the
  template is init-time-only and the packer consumed the old value (a fresh boot with the
  write before the SMAC RX init family, or the message route).
* The identity template byte 0x40827BD7 reads a value whose low half != (u32[0x403B82CC]
  >> 9) & 0xF on a quiet boot -> the template/slot mapping or a second writer; stop and
  re-derive (never judge the fix on this byte alone).
* A live read of 0x403B82C4 that differs from 0x7298 with no host write -> a hidden
  writer exists; re-open C1's census.
