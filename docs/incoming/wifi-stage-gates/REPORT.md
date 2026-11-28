# REPORT - the 0x0065 VAP-start worker's deeper gates: the record creator, which gate skipped band 1, and the boot-safe witness+retry (PD19)

**Lane:** `wifi-stage-gates`, 2026-11-30 (repo-ledger clock). **HOST-ONLY**:
static decode of the pinned image, a device-free KAT (`--selftest` **63/63
PASS**, [evidence/selftest.txt](evidence/selftest.txt)), and a firmware cave
built OUTSIDE every git repository. No device contact, no write, no fire. **The
Lead fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md).

Grades: **[V]** re-derived here from the pinned image by the committed tool;
**[V\*]** a bench datum from a committed lane / the ledger (quoted, not
re-assumed); **[I]** inference; **[U]** needs a device read. **CA = file offset
+ 0x40000** of the pinned `FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`).

Companions: [`../wifi-beacon-stage/`](../wifi-beacon-stage/REPORT.md) (the G0-G5
gate set and PD18), [`../wifi-5g-tbtt/`](../wifi-5g-tbtt/REPORT.md) (the per-link
SMAC control block), [`../wifi-fw-wheel/`](../wifi-fw-wheel/REPORT.md) (the
sub-3 beacon build / the wheel), [`../wifi-beacon-state-0065/`](../wifi-beacon-state-0065/REPORT.md)
(the double-0x0065 tail teardown), [`../wifi-beacon-fix-0065/`](../wifi-beacon-fix-0065/README.md)
(the G15/G16/G17 driver gates and the single-post rule).

---

## 0. THE ANSWER (one paragraph)

The per-link beacon record (`perlink+0x6B8`, whose `+0x20` descriptor part is
what `entry+0x48` points at) is created by **exactly one** site: the key-0x0065
VAP-start worker's G2-gated block, CA `0x464F2..0x4659A` plus the staging tail
`0x46708..0x46714`; a whole-image store census confirms there is no other
creator, and the record is destroyed only by the VAP stop CA `0x87024`. The
block's preconditions are G0 (the ctx re-resolve `0x961AE(u8[mctx]) != 0`), G1
(`u32[mctx+0x4B8] != 0`, the band object), **G2 (`u32[0x961AE(u8[mctx])+0x4B0]
!= 0`, the per-link - note it reads the *re-resolved* ctx, not `mctx`
directly)**, G3 (`u8[perlink+0x6C6] != 1`), and the two static-pool
allocations G4 (`0x118` B) and G5 (`0x5C` B); the frame build after G5 cannot
block the staging because both of its exits rejoin the same staging tail. The
live `entry1+0x116 = 0x01` (2026-11-29 20:00) is a **positive proof that G2 was
open on that boot**: the only `+0x116` writer is the per-band build CA
`0xA3BA8`, and the event-0x1F **sub-3** handler that calls it dereferences
`u32[ctx+0x4B0]` at CA `0x4C2A0`/`0x4C2B4` *before* the build - a zero there is
a data abort, and that boot was golden:1/mask 0. So the 5G skip is **not G2**
(PD18 is a no-op on such a boot and the host-bind write was irrelevant), and
with G3 measured 0 pre-start the skip is **G4/G5 (the allocations)** - or the
state was staged and then cleared, because **the VAP stop CA `0x87024` is the
only clearer of `entry+0x48` *and* `+0x6C4`/`+0x6C6`**, so the observed
all-zero post-state is indistinguishable from "staged then stopped" without a
pre-start sample. The pack ([PROBE-PACK.json](PROBE-PACK.json)) names the gate
in one boot with the firmware's own log ids (`0x517`/`0x51E`/`0xFA`/`0x106`/
`0x10F`), the pre-start gate words, and - cheaply - the PD19 witness bytes.
**The fix shipped here is PD19**: two 4-byte hooks on the two allocation calls
(CA `0x4650A`, `0x46530`) into two 68-byte ARM-GATED CAVES; unarmed each cave
re-executes the identical vendor `bl 0xBF128` with the identical live arguments
and returns into the identical continuation (byte-identical behaviour by
construction), armed it marks a NULL return as `0x41` (G4) / `0x43` (G5) /
`0x4F` (the retry failed) in host-readable bytes and retries the allocation
once. It therefore both **names the gate** and gives a transient pool failure a
second chance. Built on PD4, sha256 **`bde65c3f…7157`**, KAT 63/63, builder
verify + manifest verify PASS. PASS of the campaign rung is unchanged:
`entry1+0x48 != 0` + `perlink+0x6C4 = 0x00010010` + the 5200 MHz beacon on air.

---

## 1. The record creator [V]

The worker's block, in order, with the exact stores:

```
0x46450  ldr.w r6,[r8,#0x4b0]     ; G2: the per-link (r8 = 0x961AE(u8[mctx]))
0x46454  cmp r6,#0 ; 0x46456 bne 0x464F2
0x46458  log 0xFA ; -> 0x46460 (the tail: SKIP the block)
0x464F2  ldrb.w r3,[r6,#0x6c6]    ; G3: state exists?
0x464F6  cmp r3,#1 ; 0x464F8 beq 0x46460   ; ==1 -> SKIP the block
0x464FA  mov.w r3,#0x118 ; r2=4 ; r1=0x104 ; r0=0xCE2 ; 0x4650A bl 0xBF128   ; G4 alloc 280 B -> sb
0x4650E  mov sb,r0 ; 0x46510 cbnz r0,0x46518 ; 0x46512 log 0x106 ; 0x46516 b 0x4645a  ; NULL -> SKIP
0x46518  memset(sb, 0, 0x118)
0x46524  movs r3,#0x5c ; r2=0 ; r1=0x10d ; 0x46530 bl 0xBF128                ; G5 alloc 92 B -> r7
0x46534  mov r7,r0 ; 0x46536 cbnz r0,0x46552 ; 0x46538 log 0x10F ; free(sb) ; 0x46550 b 0x46460  ; NULL -> SKIP
0x46552  memset(r7,0,0x5C) ; memset(r7,0,0x10) ; r7[0]=0xE4 ; r7[4..0xF]=0xFF
0x46588  strh.w r3(=16),[r6,#0x6c4]   ; the record presence marker
0x46590  str.w  r7,[r6,#0x6c0]        ; the 92-B descriptor
0x46596  str.w  sb,[r6,#0x6b8]        ; the 280-B record
0x4659A  strb.w r3(=1),[r6,#0x6c6]    ; "beacon state exists"
0x465A6  0x961AE(u8[mctx]) -> fp ; if fp==0 or u32[fp+0x4AC]==0 -> skip the FRAME only
0x465CA  b 0x46708                    ; the no-frame path REJOINS the staging
0x46708  add.w r0,sb,#0x20 ; 0x4670C bl 0xEE394 ; 0x46710 ldr.w r5,[r6,#0x6bc] ; 0x46714 str r0,[r5]
```

The record content is filled by the template call CA `0xB5290` at `0x466CE`:
`record+8 = u32[src+0xC]`, **`record+0xB4 = translate(u32[src+8])`** (the
beacon frame's device address), **`record+0xB8 = u16[src+0x1C]`** (the frame
length). The SMAC fetch chain is `entry+0x48 -> record+0x20 (device addr) ->
record+0xB4/+0xB8`.

**Creator census [V].** A skip-data whole-image scan of every `str*` to
`[rN,#0x…]` gives: writers of a per-link `+0x6C4` = `{0x46588 (u16 16 next to
`+0x6C0`/`+0x6B8`), 0x87058 (=0 next to the stop frees), 0xE70B0, 0x121A80}`
(the last two are a different object class); writers of `+0x6C6` =
`{0x4659A (=1), 0x8705C (=0)}`; the `+0x48` word has exactly one writer,
`0x46714`, and one clearer, `0x8702A`. So there is no second creator: if
`perlink+0x6C4` is 0 after a start, either the block never reached G4/G5 or a
VAP stop cleared it.

## 2. The gates, instruction by instruction [V]

| gate | CA | test | on fail |
| ---: | ---: | --- | --- |
| G0 | `0x463AE` | `r8 = 0x961AE(u8[mctx])` (= `0xFE578(0,u8[mctx])`) != 0 | log `0x517`, return 100 |
| G1 | `0x463D4` | `u32[mctx+0x4B8]` != 0 (the band object) | log `0x51E`, return 100 |
| **G2** | `0x46450` | **`u32[r8+0x4B0]`** != 0 (the per-link) | log `0xFA`, skip the whole block |
| **G3** | `0x464F2` | `u8[perlink+0x6C6] != 1` | `beq 0x46460`, skip the whole block |
| **G4** | `0x4650A` | `0xBF128(0xCE2,0x104,4,0x118)` != 0 (the 280-B record) | log `0x106`, skip |
| **G5** | `0x46530` | `0xBF128(0xCE2,0x10D,0,0x5C)` != 0 (the 92-B descriptor) | log `0x10F`, free the record, skip |
| (frame) | `0x465A6` | `u32[fp+0x4AC]` != 0 (the start helper) | skips the FRAME only; `0x465CA -> 0x46708` rejoins the staging |

**Two operand corrections over the sibling lane** (both re-derived from the
bytes, KAT-pinned):

1. **G2 reads `r8`, not `mctx`.** `0x463B2 mov r8,r0` right after the G0 call,
   and `0x46450 ldr.w r6,[r8,#0x4b0]`. `r8 = 0xFE578(0, u8[mctx])` - the ctx
   re-resolved by the slot byte stored *inside* the module ctx. The key-0x0064
   create worker's bind writes **its own** ctx: `0x449F2` resolves the entry ctx
   from `body[1]`, `0x44A4E` re-resolves from `body[4]` (`0x961AE(u8[body[4]])`),
   and `0x44BBC/0x44BC2` store into that one. On our fired line
   (`vap_add_index=0`, `vap_start_module=0`) both resolve the same slot, so the
   host write at `0x407D1C08` really is the word G2 reads - but a non-zero
   VAP index would break the identity (see §6).
2. **The dispatcher's ctx is `0xFE578(0, hdr[3])`** (`0x43D72 ldrb r1,[r4,#3];
   0x43D76 bl 0xFE578`, table base CA `0x10C23C`, key at `u16[hdr+0x14]`,
   body = `hdr+0x18`, `0x43DF2 blx r3`). The table is `{u16 key; u16 pad; u32
   worker}`; key `0x64 -> 0x449E5` (create), **`0x65 -> 0x46395` (the start)**,
   `0x67 -> 0x45F75` (VAP stop).

**The G1/G2 words are ephemeral.** The key-0x0064 worker memsets
`0xFE578(0,body[4])+0x490` for `0x6B0` bytes at `0x44A80..0x44AA0` - that range
contains `+0x4B0`, `+0x4B8`, `+0x4A0`, `+0x49C` and `+0x4AC`. A host write of
G1/G2 made *before* a create is wiped by that create; only the bind's own
`0x44BBC/0x44BC2` (conditional on `u32[bandobj+0x1A00] != 0`, else log `0x2CC`
and return `0x8B2D` without a store) re-installs them. This is the exact
ordering hazard of the 2026-11-28 12:00 host-bind fire [V decode; the fire's
ordering is [U]].

**The allocator [V].** `0xBF128` is a static-pool allocator: `group = r2`,
`table = u32[0xBF240] = 0x172134` (a FW-RAM descriptor table - CA `0x172134`
is **outside** the 928,920-byte image, so the pool descriptors are boot-built
RAM, not static bytes); `if u16[table+0x188*group] < size+8 -> return 0`;
then a free-list walk. The record call uses `group 4, size 0x118`; the
descriptor call `group 0, size 0x5C`. The class/groups are **band-symmetric** -
band 0 and band 1 request the same pools - so a *rule* cannot fail only for
band 1; only per-boot pool state (or a preceding clear) can.

## 3. The only clearer of the staging: the VAP stop CA 0x87024 [V]

```
0x87024  ldr.w r3,[r0,#0x6bc] ; 0x87028 cbz r3,0x8702c
0x8702A  str r6(=0),[r3]            ; entry+0x48 = 0        <<< THE ONLY CLEARER
0x8702C  r2 = u32[r5+0x6b8] ; 0x87032..0x8703E  free(record); [r5+0x6B8] = 0
0x87042  r2 = u32[r5+0x6c0] ; 0x87048..0x87054  free(descriptor); [r5+0x6C0] = 0
0x87058  strh.w r6,[r5,#0x6c4]      ; +0x6C4 = 0
0x8705C  strb.w r6,[r5,#0x6c6]      ; +0x6C6 = 0
```

The other candidate, the 0x5E95C teardown reached from the second 0x0065's
tail (`0x4648E`: if `u32[ctx+0x4A0] != 0 -> 0x5E95C + 0x971D8`), reads
`u32[ctx+0x4A0]`, removes the ctx link from the band object and clears
`ctx+0x49C/0x4A0` and one per-user slot word - it **does not touch
`entry+0x48`, `+0x6C4` or `+0x6C6`** (KAT: no such store in
`0x5E95C..0x5E9BC`). So the observed `{+0x48 = 0, +0x6C4 = 0, +0x6C6 = 0}`
post-state has exactly two producers: (a) the block never ran past G2/G3/G4/G5,
or (b) the block ran and a **VAP stop (key 0x0067 -> CA 0x45F74, or the band
teardown that reaches 0x87024)** cleared it afterwards. A single post-start
sample cannot tell them apart; the C0d pre-start read can.

## 4. Why G2 is exonerated: the `+0x116` witness [V + V\*]

- The whole-image census finds exactly one writer of the SMAC entry `+0x116`:
  `0xA3BA8 strb.w r3,[r2,#0x116]`, inside the per-band build CA `0xA3A00`
  (`0xA3AB8 add r3,sb,#0x1A00; 0xA3ABC ldr r2,[r3]; 0xA3ABE ldrh r3,[r6,#0xC];
  0xA3AC0 lsrs #0xA; 0xA3AC2 cmp r2,#0; 0xA3B8C ldrb r2,[r2,#1]; 0xA3BA8
  strb`). The `+0x116` value is `u16[state+0xC] >> 10`, range 0..63.
- The AP-path caller of that build is the event-0x1F **sub-3** handler CA
  `0x4C246`: `0x4C2A0 ldr r3,[r7,#0x4B0]; 0x4C2B4 ldr r2,[r3,#0x2B8]` and the
  frame fill at `0x4C2A0..0x4C2C6` dereferences the per-link repeatedly, then
  `0x4C308 bl 0xA3A00`. A `ctx+0x4B0 == 0` build would load from `0x2B8` and
  abort the CPU (the golden page is lost) - it cannot silently produce
  `+0x116 != 0`.
- The 2026-11-29 20:00 probe [V\*]: `+0x116 = 0x01` on band 1 and `0x00` on
  band 0 (no 2.4 AP that boot), with `+0x48 = 0`, `+0x6C4 dword = 0`,
  golden:1/mask 0. Therefore on that boot **`ctx+0x4B0` was non-zero and
  valid** - G2 was open, and PD18 (a G2 cave) would have done nothing. The
  same witness also says the block *could* have run: it does not prove it did.

**Consequence.** The host-bind fire is not evidence against G2's value; it is
evidence that writing G1/G2 is *not where the failure lives*. The gates left
are G0/G1 (re-run state), **G3**, **G4/G5**, or mechanism (b) above. G3 is
measurably 0 pre-start on the R5 pack (`plink6c6 0` [V\*]; address caveat in
[`../wifi-beacon-state-0065/REPORT.md`](../wifi-beacon-state-0065/REPORT.md) §7
- the P14 family read the `+0xC00` record, so re-read `0x4082E0DE` before
believing it). That leaves **G4/G5** as the ranked gate, with the post-stop
clear as the competing mechanism. The pack decides.

## 5. The fix: PD19 - the gated witness+retry on G4/G5 [V]

House pattern (PD11/PD5C/PD17/PD18): a 4-byte hook into a zero static-data gap
and a cave that behaves like the vendor unless the arm cell says `0x5A`.

| segment | CA | file | len | bytes |
| --- | ---: | ---: | ---: | --- |
| S1 hook G4 | `0x4650A` | `0x650A` | 4 | `c1f045fe` = `bl #0x108198` (was `78f00dfe` = `bl #0xBF128`) |
| S2 hook G5 | `0x46530` | `0x6530` | 4 | `c1f056fe` = `bl #0x1081e0` (was `78f0fafd`) |
| S3 cave1 | `0x108198` | `0xC8198` | 68 | the G4 body + literals `0x00108228`, `0x0010822C` |
| S4 cave2 | `0x1081E0` | `0xC81E0` | 68 | the G5 body + literals `0x00108228`, `0x00108230` |

Cave1 (cave2 identical with `r7`, `0x10D`, `0`, `0x5C`, marker `0x108230`,
continuations `0x46552`/`0x46538`):

```
108198  bl     0xbf128            ; the vendor call, r0..r3 LIVE (0xCE2,0x104,4,0x118)
10819C  mov    sb,r0
10819E  cbnz   r0,0x1081D0        ; success -> b.w 0x46518 (the vendor continuation)
1081A0  ldr    r0,[pc,#0x30]      ; -> arm-byte pointer 0x108228
1081A4  ldrb   r0,[r0]
1081A6  cmp    r0,#0x5a
1081A8  bne    0x1081CC           ; UNARMED -> b.w 0x46512 (the vendor log-0x106 skip)
1081AC  ldr    r1,[pc,#0x2c]      ; -> witness pointer 0x10822C
1081AE  movs   r0,#0x41 ; strb r0,[r1]      ; witness: G4 was reached and failed
1081B2  movw   r0,#0xce2 ; movw r1,#0x104 ; movs r2,#4 ; movw r3,#0x118
1081BC  bl     0xbf128            ; the retry (identical contract)
1081C0  mov    sb,r0 ; cmp r0,#0 ; 0x1081C4 bne 0x1081D0
1081C6  ldr    r1,[pc,#0x10] ; movs r0,#0x4f ; strb r0,[r1]   ; witness: the retry failed
1081CC  b.w    0x46512            ; the vendor failure continuation
1081D0  b.w    0x46518            ; the vendor success continuation (r0/r7 = pointer)
```

**Boot-safety properties.** (i) Unarmed (`u8[0x108228] != 0x5A`, the image
value is 0): the hook runs `bl <cave>`, the cave re-executes the vendor call
with the live arguments and takes the vendor continuation - the only extra
effect is the register/flag state the vendor's own call would have created; the
gate decision and every store are bit-identical. (ii) Armed and the allocation
succeeds: dead code (the first `cbnz`). (iii) Armed and it fails: two bytes are
written in the PD4 zero gap and the same allocator is retried once; a second
failure takes the vendor's own log/free/skip path unchanged. (iv) The cave
writes only its own two witness bytes (`0x10822C`/`0x108230`), never vendor
state. (v) The arm and witness cells are zero in the image; the host writes one
byte to arm.

**Scope/limits.** PD19 cannot make a *deterministically* failing pool
succeed; if both witnesses read `0`, the allocations succeeded and the skip is
NOT G4/G5 - the C0a/C0b/C0d rows and the UART ids then decide (G0/G1, G3, or
the post-stop clear). PD19 is layered freely with PD18/PD11/PD17 (its windows
are below the PD4 stub cave at `0x108240` and clear of PD18's `0x108280`).

## 6. A second finding: the 0x0065 builder never sets header field B [V source]

`vsf_vap_start_defaults()` leaves `p->field_b = 0`, and `vapscan_vap_start()`
(hi5622_vapscan_provider.c) sets only `dst/channel/cfg_a/cfg_b` before
`vsf_build_vap_start()` - so the key-0x0065 frame's `hdr[3]` (the dispatcher's
ctx lookup) is **always 0**, while the key-0x0064 VAP-add sets
`gp.field_b = hi5622_vap_add_index`. With `vap_add_index = 0` (the fired line)
they agree; for any non-zero VAP index the start worker resolves ctx slot 0
while the create bound slot N, and then G1/G2 read a different ctx than the
bind wrote - a silent "host-bind write did not open it" class of failure. The
one-line match (`gp.field_b = (u8)hi5622_vap_add_index;` in `vapscan_vap_start`,
same fail-closed rule as the add) is the host-message fix for that class. This
lane only records it; it ships no driver change.

## 7. What the fire must show

| # | rung | mechanism | PASS |
| --- | --- | --- | --- |
| P0 | read-only gate pack before the 5G AP start (PD4) | `bar0read` only | C0a/C0b/C0c/C0e/C0f recorded; the same-boot band-0 control; the log ids |
| P1 | PD19 **unarmed** + the exact last 5G line | 4 dead bytes | page golden:1/mask 0, AP-ENABLED set identical to PD4, witnesses 0, `entry1+0x48` matches the PD4 outcome |
| P2 | PD19 **armed** (`0x407C0228 = 0x5A`) + the same line | the witness + retry | the witnesses name the gate (see below) and - if G4/G5 was a transient failure - `entry1+0x48 != 0` + `perlink+0x6C4 = 0x00010010` + the 5200 MHz beacon |

P2 decision rows: witness `0x41` -> **G4 (the record alloc) is the skipped gate**;
`0x43` -> **G5 (the descriptor alloc)**; `0x4F` on either -> deterministic pool
failure, not transient; both witnesses `0` with `entry+0x48 != 0` -> the fix is
unnecessary (the allocations always succeed on this boot; the earlier skip was
the post-stop clear or a state race); both `0` with `entry+0x48 == 0` -> G4/G5
exonerated, the skip is G0/G1/G3 or the VAP stop, and the UART ids + C0a/C0b
decide.

## 8. Build, KAT, pins

| item | value |
| --- | --- |
| recipe | [PD19.recipe.json](PD19.recipe.json) (schema `hi5622-fw-patch-recipe/1`, 4 segments) |
| base | PD4 `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`, sha256 `cfe24bfb…037b1` |
| artifact | `/home/shibbityshwab/stagegates/FIRMWARE.PD19.bin`, 928,920 B, sha256 **`bde65c3fe748fac339687d09c32d9a8487b97b97ecad97cf71706ea5d4e77157`** |
| builder | `../wifi-bench-tooling/tools/fw_patch_builder.py --fw <PD4> --allow-other-source --recipe-file PD19.recipe.json --deploy-name FIRMWARE.PD19.bin --build PD19 --out /home/shibbityshwab/stagegates` |
| verify | `--verify` PASS, `--verify-manifest` PASS ([evidence/build.txt](evidence/build.txt)) |
| KAT | `--selftest` **63/63 PASS** - pins, the 6 gate instructions, the dispatcher table, the record stores, the staging chain, the clearer census, the `+0x116` writer census, the create memset, host phys, the cave instructions/literals, the 4-window diff, the recipe round-trip |
| diff | PD19 differs from PD4 only inside the 4 windows (file `0x650A..0x650D`, `0x6530..0x6533`, `0xC8198..0xC81DB`, `0xC81E0..0xC8223`) |
| protected areas | none of the entry words, the exception area, the live handler table or the PD4 windows are touched |

## 9. Honest limits

* **The exact skipped gate is not statically provable from a post-start
  sample.** The decode proves the gate *set* and the census proves the creator
  and the clearer; `+0x116 != 0` proves G2 was open on that boot (a strong
  [I] from [V] instructions + [V\*] reads). Whether the block then failed at
  G4/G5 or was cleared by a stop needs one pre-start sample plus the log ids -
  the pack's job.
* **The VAP-stop reachability from our ladder is [U].** `0x87024` is inside a
  large teardown function (`~0x86C00..0x87060`); its callers are indirect
  (function-pointer/FSM), so this lane cannot exclude a stop in the 5G ladder.
  The C0d pre/post pair is the discriminator.
* **The allocator's pool state is runtime.** The descriptor table
  (`u32[0xBF240] = 0x172134`) lies beyond the image, so G4/G5's capacity is not
  a static fact; the class/groups are band-symmetric [V], per-boot state is
  [U].
* **G0's resolver** `0xFE578` returns `u32[G+4*(0x18C+idx)] + u16[G+0x6DC]`
  with `idx <= 0x12` [V]; its semantics (a module/VAP ctx table) are [I].
* **The 2.4 GHz control matters**: if a 2.4 AP runs in the same boot and its
  record (`perlink0+0x6C4 = 0x00010010`) appears while band 1's does not, the
  allocator is exonerated for that boot (same pools) and the skip is
  band-specific state - which this lane cannot explain without the packs.
* No device was contacted; no image was flashed. The fire is the Lead's.

## 10. Reproduction

```
PY=.provision-venv/bin/python
L=opensource/docs/incoming/wifi-stage-gates
$PY $L/tools/wifi_stage_gates_re.py --selftest    # 63/63 PASS, exit 0
$PY $L/tools/wifi_stage_gates_re.py --decode      # = evidence/decode.txt
$PY $L/tools/wifi_stage_gates_re.py --tables      # = evidence/tables.txt
$PY $L/tools/wifi_stage_gates_re.py --probes      # = evidence/probes.txt
```

The pinned firmware and PD4/PD19 stay local and uncommitted (`HI5622_FW` /
`HI5622_PD4` / `HI5622_PD19` override). The tool never writes an image and never
prints vendor firmware bytes.
