# REPORT - the 5G beacon-staging skip: the 0x0065 worker's pre-allocation gates, the gate it is NOT (G0/G3), and the create-bind gate (G1/G2) that is left

**Lane:** `wifi-5g-gates`, HOST-ONLY reverse-engineering lane (no device
contact, no write, no fire; the Lead fires). Deliverables:
[PROBE-PACK.json](PROBE-PACK.json) (read-only, one fresh boot),
[FIRE-RECIPE.md](FIRE-RECIPE.md) (the host-write fix rung + the durable driver
fix), `evidence/` (the Ghidra deck: the worker, the dispatcher, the two ctx
resolvers, the create worker's bind, the `mctx[0]` write, the staging
translate, the event-0x1F caller, the stop clearer).

Grades: **[V]** re-derived this lane from the pinned image/decompiler deck;
**[V\*]** a committed lane's bench datum (quoted, not re-assumed); **[I]**
inference; **[U]** needs a device read. CA = file offset + `0x40000` of the
pinned `FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`). FW-RAM host phys =
`0x40000000 + CA + 0x6B8000`; SMAC DTCM host phys = `0x401C0000 + (CA - 0x400000)`.

Companions: [`../wifi-stage-gates/`](../wifi-stage-gates/REPORT.md) (the gate
set + PD19), [`../wifi-beacon-state-0065/`](../wifi-beacon-state-0065/REPORT.md)
(the per-link state / double-post), [`../wifi-vap-start-gates/`](../wifi-vap-start-gates/REPORT.md)
(the worker's action list), [`../wifi-h2d-send/REPORT-G0ID1-HANDLER.md`](../wifi-h2d-send/REPORT-G0ID1-HANDLER.md)
(the g0 id1 demux), [`../wifi-irq-unmask/REPORT-PD4.md`](../wifi-irq-unmask/REPORT-PD4.md)
(E8/E9: the ctx table), [`../wifi-vendor-order/`](../wifi-vendor-order/REPORT.md)
(the vendor's order/emitter).

---

## 0. THE ANSWER (one paragraph)

The 0x0065 worker `FUN_00046394` is **dispatched** and its two hard refusals
are **not** the observed skip: **G0 cannot fail** (the boot fills all 19 module
contexts, so `0x961AE(u8[mctx])` always re-resolves to a live pointer) and
**G3 cannot have skipped on the observed post-state** (`+0x6C6 = 1` implies a
280-B record was created and the staging tail **always** runs after the record,
and the staging translate `0xEE394` can never return 0 - so `entry1+0x48 = 0`
contradicts a set G3 latch). What is left is **G1** (`u32[mctx+0x4B8] == 0`,
CA `0x463D4`, log id **`0x51E`**, `return 100`) or its co-located twin **G2**
(`u32[r8+0x4B0] == 0`, CA `0x46450`, log id **`0xFA`**, skip to the tail):
both words are the **same conditional bind** of the key-0x0064 VAP-add (CA
`0x44BBC`/`0x44BC2`, gated on `u32[bandobj+0x1A00] != 0`, else log `0x2CC`
and `return 0x8B2D` **without a store**), they are adjacent stores on one path,
and the create's own memset (`ctx+0x490`, `0x6B0` B, CA `0x44A80`) wipes them
first. The driver's known `field_b` bug (the key-0x0065 builder never sets
`hdr[3]`; it defaults 0) is **not** the fired-line cause because
`vap_add_index = 0` makes the create's module index and the start's `hdr[3]`
agree - it is the general-case silent killer for any non-zero VAP index and
must still be fixed. **The cheapest fix is a small driver order/gate change,
not a firmware patch**: run the plan's key-0x0064 `vap_add` **after** the
band-1 bring-up step that publishes `u32[bandobj+0x1A00]` (today it is plan
step 1, before `desc_table`/`dfs_mode`/`ap_chan`), and add a fail-closed
`u32[mctx+0x4B8] != 0` wait before the 0x0065 post (plus the one-line
`gp.field_b = p->module`). A host-write-only rung is **not** executable: the
create's `ctx+0x490` memset wipes any pre-start write and the whole plan is
posted inside one `start_ap` call, so there is no userspace window between the
create and the 0x0065. The probe pack confirms the mechanism in one fresh
boot; the driver patch is the fix.

---

## 1. Task 1 - the exact gates, log ids and the path to the staging tail [V]

Deck: [`evidence/worker-0x46394-listing.txt`](evidence/worker-0x46394-listing.txt)
(instruction listing, CA `0x46394..0x467C8`, body 1060 B). The worker is the
table-A row-2 handler `{key 0x0065, worker 0x46395}` reached from the g0 id1
demux `FUN_00043D6C` with `(mctx, u8[hdr+0x16], hdr+0x18)`.

```
46394  r4 = mctx (the dispatcher's 0xFE578(0,hdr[3])) ; r5 = body
463A8  save mctx[0x0E]
463AE  bl 0x961AE ; r8 = mctx re-resolve          <- G0
463B4  cbnz r0 -> 463D4 ;  else log 0x517 ; return 100
463D4  r10 = u32[mctx+0x4B8]                       <- G1
463D8  cmp r10,#0 ; bne 463EC ; else log 0x51E ; return 100
463EC  body[2]->mctx[0x11] ; body[3]->mctx[0x12] ; u32[body+4]->mctx[0x444]
463FC  bl 0xD4048(mctx, body[1])     ; the VAP FSM start transition
46404  bl 0x94518(mctx)              ; the MAC VAP start
46408  mctx[4]==2 ? bl 0xBD114(mctx,u32[mctx+0x190]) ; mctx[0x0E]=1   ; the G12 latch
4641C  bl 0xD41AC(mctx)
46426  u32[r10+0x1A00] -> log-only 0x363/0x36C, else r10[0x13BC]=0xFF (log 0x374)
46434  bl 0xF593C(u32[mctx+0x4AC], mctx[4])
46440  reread u32[r10+0x1A00] -> log-only 0x36C/0x374
46450  r6 = u32[r8+0x4B0]  (r8 = G0's return = mctx when mctx[0]==hdr[3])   <- G2
46454  cmp r6,#0 ; bne 464F2 ; else log 0xFA ; b 46460   (skip the block, keep the tail)
464F2  r3 = u8[r6+0x6C6]                           <- G3
464F6  cmp r3,#1 ; beq 46460                        (SILENT skip; no log id)
464FA  r3=0x118 r2=4 r1=0x104 r0=0xCE2 ; bl 0xBF128  <- G4   (log 0x106 on fail)
46518  memset ; r3=0x5C r2=0 r1=0x10D ; bl 0xBF128    <- G5   (log 0x10F on fail)
46552  memset(desc,0x5C) ; memset(desc,0x10) ; desc[0]=0xE4 ; desc[4..0xF]=0xFF
46588  perlink[0x6C4]=16 (u16) ; 46590 perlink[0x6C0]=desc
46596  perlink[0x6B8]=record  ; 4659A perlink[0x6C6]=1        (the "state exists" latch)
465A6  r7 = 0x961AE(mctx[0]) ; if 0 or u32[r7+0x4AC]==0 -> skip the FRAME only (b 46708)
465CC  alloc+zero 0x310 frame ; fill ; 0xB5290(template) ; 0xB7208(build) ; 0xB3018(queue)
46704  bl 0xBF24C(0xCE2,0xC3,frame)
46708  add.w r0,record,#0x20
4670C  bl 0xEE394            ; CPU->device address (NEVER returns 0 - see section 3)
46710  r5 = u32[perlink+0x6BC]   ; the boot slot = &entry[i]+0x48
46714  str r0,[r5]           ; **entry+0x48 = translate(record+0x20)**
46716  b 46460
46460  the tail: VAP+0x58 bit2 <- the band field; mctx[0x0F]==10 -> 0xFDCE4
4648E  if u32[mctx+0x4A0] != 0: 0x5E95C (teardown) + 0x971D8 (band start)
464B4  bl 0x5F450(mctx) ; if 0 -> 0x947E4/0x8E51A/0x4E4DC/0x4C3FC(bandobj,1); return 100-family
46734  ... the sub-tail: 0x8E51A, 0x4E4DC, 0x4C3FC, 4 logs, return 0
```

**Log ids (exact, [V]):** G0 `0x517`; G1 `0x51E`; G2 `0xFA`; G4 `0x106`;
G5 `0x10F`; plus the log-only warnings `0x363`/`0x36C`/`0x374` (band publish)
and `0x541`/`0x54F` (post-staging). G3 has **no log id** - it is the only
silent skip in the block.

**The two resolver facts that re-rank the gates [V]** (deck:
[`evidence/resolvers-0x961ae-0xfe578.txt`](evidence/resolvers-0x961ae-0xfe578.txt)):

* `0x961AE(x)` is a tail-call wrapper: `r0=0; r1=x; b 0xFE578`, i.e.
  `0x961AE(x) == 0xFE578(0, x)`.
* `0xFE578(0, idx)` = `0x170E28 + u16[G+0x6DC] + u32[G+(0x18C+idx)*4]`
  (G = 0x170E28), and the boot init fills **all 19** context pointers
  (`0x119758 + k*0xB40`) and zeroes the bodies [V\* E9 of the irq-unmask lane].
  It can only return 0 for `idx > 0x12`. `mctx[0]` is the **module index**:
  the create helper CA `0xFE6BC` does `*param_1 = param_3` with
  `param_3 = body[4]` (deck:
  [`evidence/create-helper-0xfe6bc-mctx0.txt`](evidence/create-helper-0xfe6bc-mctx0.txt)).
  So G0 re-resolves the *same* slot the dispatcher just resolved: **G0 cannot
  fail on a created or pristine ctx** (the pristine slot is still a live
  pointer). The `0x517` path is a boot-corruption canary, not the skip.

**The two bind words are one store pair [V]** (deck:
[`evidence/create-bind-0x44bbc.txt`](evidence/create-bind-0x44bbc.txt), from
the key-0x0064 create worker `FUN_000449E4`):

```
44B70  r0 = 0xA4FC8(mctx[2], body[0x12])   ; the band object
44B76  r1 = r0 + 0x1A00 ; r3 = u32[r1]      ; the published per-link
44B7C  cbnz r3, 44BBC ; else log 0x2CC ; return 0x8B2D   (NO STORE)
44BBC  str.w r3,[r4,#0x4b0]   ; G2's word = the per-link
44BC0  ldr r3,[sp,#0x10]      ; the band object (saved)
44BC2  str.w r0,[r4,#0x4b8]   ; G1's word = the band object
44BC6  str.w r3,[r4,#0x4b4]
```

`+0x4B0` and `+0x4B8` are written **adjacently on one path**, after the
create's memset of `ctx+0x490` for `0x6B0` B (CA `0x44A80`). So in the normal
case **G1 and G2 pass or fail together**: if G1 is 0 the worker returns 100
before G2 is even read; G2 can only be the skip if `r8 != mctx`, i.e.
`mctx[0] != hdr[3]` (the field-B mismatch, section 2).

---

## 2. Task 2 - the dispatcher, `hdr[3]`/field B, our 0x0065 vs the vendor's [V]

Deck: [`evidence/dispatcher-0x43d6c-listing.txt`](evidence/dispatcher-0x43d6c-listing.txt).

```
43D6C  bl 0x409EA(0x43D58's arg)     ; hdr = hcc_msg_get_hdr_validate(msg)
43D72  r1 = u8[hdr+3]                ; **FIELD B**
43D76  bl 0xFE578(0,r1)              ; mctx = the module ctx for field B
43D7A  if 0 -> log 0xA1E, return 100
43D90  key = u16[hdr+0x14] ; scan table A (CA 0x10C23C, 217 x 8 B) then table B
43DCE  worker = u32[entry+4] ; 0 -> log 0xA36, return 1000
43DEC  r2 = hdr+0x18 ; r1 = u8[hdr+0x16] ; blx worker(mctx, subkey, body)
43DF4  worker != 0 -> log 0xA3F (worker rc, key), return rc
```

Consequences, exact:

1. **The dispatcher reads `hdr[3]` (field B)**, and only that byte, to pick the
   worker's `mctx`. The key is `u16[hdr+0x14]`, the sub-key `u8[hdr+0x16]`, the
   body `hdr+0x18`. This matches the committed g0-id1 decode (the h2d-send
   lane's captured frame had `hdr[3] = 0x04`).
2. **The create worker ignores the dispatcher's `mctx`**: `FUN_000449E4`
   resolves its own parent ctx from `body[1]` and its bind ctx from `body[4]`
   (`0xFE578(0,body[1])`, then `0x961AE(body[4])`). So field B cannot break
   the *add*; it only breaks the *start*, which uses `mctx` directly.
3. **Our key-0x0065 builder never writes field B**: `vapstart_frames.c`
   `vsf_vap_start_defaults()` leaves `field_b = 0` and `vapscan_vap_start()`
   sets only `dst`/`channel` (the provider validates `p->module` and then
   **does not use it** in the g0 branch). The add builder is the one that
   carries the VAP index (`gp.field_b = hi5622_vap_add_index` in the fired
   R5 lineage). The vendor's own internal 0x0065 post carries the VAP/module
   index of the started VAP (its emitter `hmac_config_start_vap_event` is
   per-VAP; the vendor's WAL path is per-VAP by construction - the
   [`../wifi-vendor-order/`](../wifi-vendor-order/REPORT.md) decode). So the
   **difference is exactly one field**: ours is always 0, the vendor's is the
   started VAP's index.
4. **On the fired line the value coincides**: `vap_add_index = 0` and
   `vap_start_module = 0` (`FIRE-RECIPE.md` load line of
   [`../wifi-band1-start-send-5/`](../wifi-band1-start-send-5/FIRE-RECIPE.md)),
   so the create binds ctx 0 and the start resolves ctx 0. **Field B is not
   the cause of the fired skip** - it is a latent bug that turns into a
   *guaranteed* G1 skip (log `0x51E`) for any VAP whose index is non-zero:
   the start resolves a pristine ctx whose `+0x4B8` is 0. That is the
   "host-bind write did not open it" failure class the stage-gates lane
   flagged; our lane's contribution is the exact instruction-level mechanism.

**"Not dispatched at all"?** Ruled out [V] *conditional on the frame being
posted*: the demux's three drop arms are (a) `0xFE578(0,hdr[3]) == 0` -
impossible for `hdr[3] <= 0x12` per section 1; (b) key not in table A/B - the
tables are static and fully populated (`0x65` is row 2 of table A); (c)
`worker == 0` - row 2's worker is `0x46395`, non-zero. If the driver posts the
frame on the g0 id1 carrier, the worker runs. The single open transport
question is whether the host frame reaches the g0-id1 handler at all; the same
carrier demonstrably delivered the key-0x0064 create earlier in the same boot
(the pre packs show the create's effects), so the transport is exonerated.
The only way to see "no worker" is a frame the driver never posted - which the
`vap_start_g0` step's own dmesg contradicts.

---

## 3. Task 2b - which gate actually skipped: the hard exclusions [V]

The live datum is `entry1+0x48 = 0` with the PD19 witness cells 0/0
(`+0x48` = the staging tail's only store, CA `0x46714`; only clearer
`0x8702A`). The lane's new static results:

**(a) The staging translate never returns 0 [V].**
`FUN_000EE394` (deck:
[`evidence/staging-translate-0xee394.txt`](evidence/staging-translate-0xee394.txt))
is a pure CPU->device window translation: it either adds `0x1000000` /
`0x1200000` or returns the argument unchanged. **`entry+0x48 == 0` therefore
implies the staging tail never ran**, not that it staged a zero.

**(b) G3 cannot be the skip [V].** The only writer of `perlink+0x6C6 = 1` is
CA `0x4659A`, which lies after the two allocations and is **always followed by
the staging tail** (both the frame path at `0x46704` and the no-frame path at
`0x465CA` rejoin `46708`). With (a): `+0x6C4 = 0x10`/`+0x6C6 = 1` implies
`entry+0x48 != 0`. The observed `entry+0x48 == 0` therefore **excludes G3** -
the `+0x6C6` byte must be 0 on the failing boot. (The VAP stop `0x87024` is
the only other writer and it clears `+0x48`, `+0x6C4`, `+0x6C6` together.)

**(c) G0 cannot be the skip [V]** - section 1 (the ctx table is fully
populated; `0x961AE` is the dispatcher's own resolve with the module index).

**(d) The `+0x116` witness that was used to exonerate G2 is unreliable [V/I].**
The event-0x1F sub-3 build `0xA3A00` is the only `+0x116` writer, and it does
`u16[bandstate+0xC] >> 10` (range 0..63 per the stage-gates census), but it is
**gated on `u8[ctx+0x0E] == 1`** first (CA `0x4C232`, deck:
[`evidence/event1f-build-0x4c082.txt`](evidence/event1f-build-0x4c082.txt)) -
that latch is the 0x0065 worker's G12 write at `0x4641A`, so the witness *is*
a "worker ran past G1" proof if it is real. Two caveats this lane adds:
(i) the value `0x100` is **outside the writer's documented 0..63 range**, so
`+0x116 = 0x100` is not a valid stamp (a byte read at `0x401D66AE`, a dword
window or a pre-existing SMAC default all produce a non-stamp value);
(ii) even a real stamp only proves `ctx(state[4])+0x4B0 != 0` **at event
time**, not at the 0x0065's time. The `+0x116` row must be re-read as a
**byte at `0x401D66AE`** before it is used again.

**(e) Therefore the pre-allocation skip is G1 (log `0x51E`) or G2 (log
`0xFA`) - the create-bind pair.** Ranked:
1. **G1 is the most likely [I high]**: the key-0x0064 create's bind is
   *conditional* on the band object's published word (`u32[bandobj+0x1A00]`)
   at create time, and the R5 ladder posts the plan's `vap_add` as step 1 -
   before the 5G bring-up steps (`desc_table`, `dfs_mode`, `ap_chan`) that
   make the band object live. A skipped bind logs `0x2CC`, returns `0x8B2D`,
   and our driver never reads the create's response; the 0x0065 then hits
   `u32[mctx+0x4B8] == 0` -> log `0x51E` -> `return 100`, no allocations, no
   staging. This also explains the earlier host-bind fire: the host wrote the
   pair **before** the create, and the create's `ctx+0x490` memset wiped it.
   The create's *early* writes do not prove the bind: `ctx+0x190` and
   `ctx+0x4AC` are written by the create helper/the create continuation even
   when the bind at `0x44BBC` is skipped (that is why the R5 pre pack's
   `b190`/`b4ac` non-zero values are consistent with G1), and the G12 latch
   (`ctx+0x0E = 1`) is only written **after** G1 - so a failed bind also
   explains why the event-0x1F build cannot have produced a real `+0x116`
   stamp (section 3d).
2. **G2 (log `0xFA`) is the co-located alternative [I]** if
   `mctx[0] != hdr[3]` (field B mismatch on a non-zero VAP index, or the
   dispatcher resolved a different slot than the create bound). Same bind
   store, same fix.
3. G3 excluded by (b); G0 excluded by (c); "never dispatched" ruled out by
   section 2.

**What the pre packs already show.** The R5 fire's pre pack
(`../wifi-beacon-state-0065/REPORT.md` §1) read `mctx = 0x119758`,
`published = 0x175A18`, `mctx[0x4AC] = 0x010067A8`, `mctx[0x190] != 0`,
`plink6c6 = 0` - all at the **0x0065 step**, i.e. *after* the plan's create.
The two words the worker reads are `mctx[0x4B0]`/`[0x4B8]`; the fire never
printed them. That is the missing row, and it is C0a/C0b of the probe pack.

---

## 4. The cheapest fix: a driver order/gate change (no firmware patch)

**Why a host write cannot be the fix [V].** The two bind words can only be set
between the plan's key-0x0064 `vap_add` and its key-0x0065 `vap_start_g0`, and
both frames are posted inside the driver's one `start_ap` call. A host write
before `start_ap` is wiped by the create's own `memset(ctx+0x490, 0, 0x6B0)`
(CA `0x44A80`), which is exactly why the 2026-11-28 12:00 host-bind fire
failed. There is no userspace window, so the fix is in the driver plan, not a
BAR0 write.

**Fix (3 small source changes; build with the lane's existing module build
script, no `fw_patch_builder` required):**

1. **Order (the core fix):** in `hi5622_beacon_plan()` (the fired R5 lineage's
   `hi5622_scan_logic.c`), move the `VAP_ADD` step from position 1 to
   **after `CHAN` (the 0x0124 `ap_chan`)** and immediately before
   `VAP_START_G0`, so the key-0x0064 create runs **after** the 5G bring-up has
   published the band object (`u32[bandobj+0x1A00] != 0`). The start_ap post
   grouping must move with it (the `vap_add` post site follows the same phase
   as the `vap_start_g0` post). This is a 1-line enum/order change plus the
   post-site move - the same class as the R5 reorder patch.
2. **Gate:** in the `vap_start_g0` precheck (the fired module's
   `hi5622_vap_start_g0_precheck` G-set), add a hard
   **`u32[mctx+0x4B8] != 0 && u32[mctx+0x4B0] != 0`** gate with a short
   bounded retry (e.g. 300 ms, `-EAGAIN` on timeout) so the 0x0065 can never
   be posted against an unbound ctx. The driver already reads FW-RAM for G5
   (`mctx+0x190`) and G14 (`perlink+0x6C6`); these two words are the same
   read path (host phys `0x407D1C10` / `0x407D1C08`).
3. **Field B (vendor parity, the general-case fix):** in `vapscan_vap_start()`
   (g0 branch) set `gp.field_b = (u8)p->module;` and fail closed on
   `p->module > VSF_MODULE_MAX`; keep one module-index source for both the
   add (`gp.module`, `gp.parent`) and the start (`gp.field_b`), never two
   globals. Without this, any non-zero VAP index makes the start resolve a
   pristine ctx and fail G1 with `0x51E` even after (1) and (2).

**Why not a firmware patch.** The skipped condition is a *vendor conditional
bind* whose condition is a host-order precondition the driver created
(create before the band publish). Patching the worker's gate would hide a
driver state bug and would have to re-create the vendor bind by hand. A
gate-witness cave (PD20) is only warranted if C0a/C0b show the bind
**present** and the worker still skips; nothing in the static decode needs it
now, and this lane builds no firmware patch.

**What the fix must show (probe pack):** `entry1+0x48 != 0`,
`perlink+0x6C4` dword = `0x00010010`, the 5200 MHz beacon on air, and no
`0x51E` in the UART capture.

---

## 5. The probe pack and the fire rung

[`PROBE-PACK.json`](PROBE-PACK.json) lists every read (address, width, expected
on a healthy boot, decision row). [`FIRE-RECIPE.md`](FIRE-RECIPE.md) is the
attended rung: fresh boot, the exact R5 line, read-only S-0/S-1/S-2 samples,
then the driver-fix build rung. The rows that decide everything:

| row | read | host phys | decision |
| --- | --- | ---: | --- |
| C0b | `ctx+0x4B8` (G1) | `0x407D1C10` | 0 at S-0 -> **G1 is the skip**; == band object -> G1 open |
| C0a | `ctx+0x4B0` (G2) | `0x407D1C08` | 0 with C0b != 0 (not produced by the bind pair) -> ctx mismatch (field B); 0 with C0b 0 -> the bind never ran |
| C0c | band-1 publish word | `0x40817F70` | 0 -> the band object was not published when the create ran -> G1 by construction |
| C0e | band-1 per-link `+0x6C4`/`+0x6C6` dword | `0x4082E0DC` | `0x00010010` -> state exists (but then C0f must be != 0); 0 -> G3 open, as section 3(b) predicts |
| C0f | `entry1+0x48` | `0x401D65E0` | the staging datum; must be != 0 after a successful 0x0065 |
| C0g | `entry1+0x116` **byte** | `0x401D66AE` | byte in 0..63 -> the sub-3 build ran (G2/G1 open at event time); 0x100/0x01 -> not a stamp |
| C0i | the UART log ids | - | `0x51E` -> G1; `0xFA` -> G2; `0x517` -> G0; `0x106`/`0x10F` -> G4/G5 |

**PASS of the fix** = C0b != 0 and C0a != 0 at S-0, `entry1+0x48 != 0` at S-1,
`perlink+0x6C4` dword = `0x00010010`, the 5200 MHz beacon on air, and no
`0x51E` id.

---

## 6. Limits and reproduction

* **G1 vs G2 is not statically decidable** from the post-state alone: both are
  the same bind pair. C0a/C0b/C0c decide it in one boot. This is a *ranked*
  answer, not a proof.
* The `+0x116` witness is downgraded here (section 3d): the stage-gates lane's
  "G2 was open" inference rests on a value outside the writer's range and on a
  time not equal to the 0x0065's. Re-read it as a byte.
* The vendor's internal 0x0065 emitter address (`0x114E10` in the
  vendor-order lane) does **not** decompile coherently in the pinned image
  (the deck's `0x114E10` is not the WAL builder); the vendor's per-VAP field-B
  value is therefore **[I]** from the emitter call graph, not a byte-level
  decode. The *dispatcher* side (`hdr[3]`) is [V].
* No device was contacted; no write, no fire, no patch built.
* **Reproduction** (host-only; dump already prepped at `/tmp/ghfw/dump.c`):
  ```
  ghidra-headless /tmp/ghfw proj -import /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin \
    -processor ARM:LE:32:v7 -loader BinaryLoader -loader-baseAddr 0x40000 \
    -scriptPath "$PWD/tools/ghidra" -postScript DumpFuncs.java /tmp/ghfw/dump.c -deleteProject
  # one function (4th arg), after the first import:
  ghidra-headless /tmp/ghfw proj -import <fw> -processor ARM:LE:32:v7 -loader BinaryLoader \
    -loader-baseAddr 0x40000 -scriptPath /home/shibbityshwab/ghidra5g/tools \
    -postScript ForceDecomp.java /home/shibbityshwab/ghidra5g/out/pass1.txt 0x46394
  ```
  The Ghidra deck used here: `/home/shibbityshwab/ghidra5g/out/pass1.txt`,
  `pass2.txt`, `pass3.txt`, `fe6bc.txt`; the excerpts committed under
  [`evidence/`](evidence/) are the listing/decompiler text for each cited CA.
