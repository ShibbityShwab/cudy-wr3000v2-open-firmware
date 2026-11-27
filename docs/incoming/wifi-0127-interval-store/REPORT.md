# REPORT - the 0x0127 interval-store post-mortem: same record, superseded VAP, and the vendor's own re-stage message the ladder omits

**Lane:** wifi-0127-interval-store, 2026-11-28. **HOST-ONLY**: static decode of
the pinned local firmware + the stock vendor host driver; no device contact, no
write, no fire. **The Lead fires.** Companions: [README.md](README.md),
[TABLES.md](TABLES.md), [FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/wifi_0127_interval_store_re.py](tools/wifi_0127_interval_store_re.py),
evidence/.

Grades: **[V]** re-derived here by the committed tool from the pinned
FIRMWARE.bin and the vendor hi5622v100_wifi.ko in place (55/55 `--selftest`
PASS); **[V\*]** bench-measured (box-state.txt of the 2026-11-28 beaconverify
and 2026-11-27 R5 fires) or a committed lane; **[I]** inference; **[U]** needs
a device read. CA = file offset + 0x40000. Firmware RAM phys =
`0x40000000 + CA + 0x6B8000`; device IO phys = `CA + 0x3B8000`.

## 0. TL;DR (the four questions answered)

1. **Which VAP record - same object, no pointer swap.** [V] The 0x0127's
   stores (0x84F38/0x84F46-0x84F4A) and the 0x0065/0x0242 readers
   (0x4640E-0x46414, 0x5F556-0x5F55C, 0x4C498-0x4C49E) resolve the VAP
   **identically**: `VAP = u32(ctx+0x190)`. Every worker's ctx comes from the
   single g0-id1 dispatcher 0x43D58 (registered as the H2D class-1 consumer
   at 0x10CD08) as `ctx = 0xFE578(0, u8(msg+3))`, and `msg+3` = the HCC
   header's fb byte = the host's `module` field = `s->user_id` = **0 for
   every frame of the ladder** [V\*]. The host's mctx (0x119758) is proven to
   be the same record the firmware's ctx(0) resolves to: the G12 latch
   (mctx[0x0E]=1 after the 0x0065) is the firmware's own 0x46418-0x4641A
   store, visible through the host's read [V+V\*]. So the 0xFFFFFFFF the
   host read is **not** a ctx/VAP-pointer mismatch: it is the *record itself*
   that changed - a VAP-object supersede, not a message-layer swap.
2. **The 0x84F4A condition and why the write dies.** [V] The store's only
   gate is `u32(body[0]) != 0` (0x84DB4/0x84DB6/0x84DB8, re-checked at
   0x84F40-0x84F42): no VAP-state gate, no lock, no NULL check on
   u32(ctx+0x190). The wire body[0..3] = 100, so the store executed [V\*].
   The image-wide writer inventory (encoding-verified scan) contains exactly
   five VAP+0x10 writers - 0x84F4A (0x0127), 0x85624 (key 0x0006), 0x62F7E
   (u16 body+0x12), 0x8FD0E (D2H event u16), 0xFE8FE (fresh-VAP default 100) -
   and **none of them can write 0xFFFFFFFF**, nor does any 0xFF memset of the
   VAP exist. A fresh VAP record always reads 100 (0xFE8FE). Therefore
   `VAP+0x10 = 0xFFFFFFFF` = the record at ctx+0x190 was **superseded by a
   never-initialized record** after the 0x0127's store; the wipe is
   timing-stable (>= 300 ms per G15, >= 440 ms per the R5 read), i.e. it is
   the asynchronous VAP-object finalization the vendor's synchronous
   response-wait absorbs and our ladder's back-to-back posts expose.
3. **The vendor's synchronous response-wait.** [V] The stock driver's
   start_ap (wal_cfg80211_start_ap v0x10342C) runs chan_dfs_check_resume ->
   send_ssid -> set_auth_mode -> fill_beacon_param -> post 0x0127
   (write_msg -> wal_send_cfg_event) -> wal_start_vap (0x0065); every message
   goes through a send + wait + `wal_check_and_release_msg_resp` (41 call
   sites in the .ko) - the per-message D2H msg-response wait our ladder omits
   (it waits only for the H2D ring-consume ack, "consumed after 0 polls").
   The firmware's dispatch tables carry a **"next" column** (8-byte rows
   {key, 0, worker, next}): `0x0124->0x01CF->0x0127->0x0152->0x0129` and
   `0x0006->0x0068`, `0x0007->0x000B` - the firmware's own chained
   follow-up events the vendor's response covers.
4. **The fix.** [V decode; I placement] Post the vendor's own **key-0x0006
   beacon-interval message** (body[0..3] = beacon_interval) after the ap_cfg,
   behind a bounded **D2H wait-for-ack gate (G18)**, and make G15 a
   self-healing verifier (mismatch -> one 0x0006 re-stage -> re-poll ->
   refuse). The 0x0006 worker (0x8558D) writes `VAP+0x10 = body[0]` on
   **every AP-typed ctx** in the band (plus band+0xDB8 and the 0xF5A18 device
   word), so the store lands on whichever record is current *after* the
   supersede - this is the vendor's own second interval message (the host
   mirror is mac_mib_set_beacon_period's `[vap+0x18C]+0x10`), placed at the
   vendor's position, not a blind reorder. The optional twin 0x0007 stages
   VAP+0x14 (DTIM).

## 1. The bench facts this lane explains [V\*]

Beaconverify fire (2026-11-28): after the ap_cfg (0x0127, body[0..3]=100)
was posted and consumed, G15 polled VAP+0x10 = 0xFFFFFFFF for 300 ms and
refused -EIO before the 0x0065. R5 fire (2026-11-27): vap+0x10 = 0xFFFFFFFF
at the 0x0065 post (440 ms after the ap_cfg) and again at the 0x0242 post;
the 0x0242's pre-start 0x4C3FC computed the garbage TBTT divisor
`2*(0xFFFFFFFF/(state[5]+state[6]))`. Both boots: page golden, mask 0, no
fault - so the 0x0127's NULL-VAP crash path never fired and the worker did
run; the value the readers see is simply a different (never-written) record.

## 2. Q1 - the record identity: one ctx, one VAP, both sides [V]

* **The dispatcher** 0x43D58 is the g0-id1 entry (class-1 consumer table row
  at 0x10CD08 = {id 1, 0, 0x43D59} [V]). It resolves `ctx = 0xFE578(0,
  u8(msg+3))` (0x43D72-0x43D76), matches the key at msg+0x14 against tables
  A 0x10C23C (217 rows) / B 0x103BF8 (88 rows), calls the row's worker with
  `(ctx, u8(msg+0x16), body = msg+0x18)` (0x43DEC-0x43DF2), and emits **no**
  D2H completion itself - the function's only calls are the worker blx and
  logging [V].
* **msg+3 = the HCC header fb byte** = the host's `module` field
  (haf_hcc_hdr: `buf[3] = fb; ... p->module`), and every ap-frame builder
  sets `p->module = (u8)s->user_id` - one value for the whole plan; the
  bench plan posts "field B=0" [V\*]. So every worker in the ladder got the
  same ctx(0) record.
* **The host's mctx is the same record**: the R5 dmesg prints
  `slot0=0x00119758 base=0x00000000 ctx=0x00119758`; the G12 latch
  (mctx[0x0E]=1 after the 0x0065) is the firmware's 0x46418-0x4641A store -
  the host read the firmware's own write through its pointer [V\*].
* **Both sides use u32(ctx+0x190)**: writer 0x84F46-0x84F4A; readers
  0x4640E-0x46414 (0xBD114(ctx, u32(ctx+0x190))), 0x5F556-0x5F55C
  (0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10))), 0x4C498-0x4C49C
  (u32(ctx+0x190) -> u32(VAP+0x10)) [V].
* **The 0x0064 does not re-create the VAP for an AP ctx**: 0xFE6BC's type
  gate (ctx+4 = u8(*param3), 0xFE6EC-0xFE6EE) sends type 2 (AP) to the
  0xFE804 branch which sets flags but never allocates/repoints ctx+0x190
  (the VAP create 0xFE7D4-0xFE7E4 requires 1<<type & 0x58, i.e. type
  3/4/6, then u8(ctx+4) in {1,2,3} - type 3 only) [V]. The 0x0064's
  failure path (0x44ACA-0x44ADE) frees the old VAP and nulls ctx+0x190;
  its success tail is 0x44AF2 [V].

Conclusion: by construction the 0x0127's 100 landed in the same VAP record
the readers (and G15) use. The 0xFFFFFFFF therefore proves a **record
supersede in the VAP object lifecycle** - the record pointer was replaced by
a fresh, never-initialized record after the store, and the writers above
never ran against it.

## 3. Q2 - the store condition and the writer inventory [V]

The store (from the worker entry 0x84DA5, r4 = ctx, r5 = body):

```
84DA6  ldr  r3,[r5,#4]        ; DTIM
84DAE  cmp  r3,#0
84DB0  bne  0x84F38           ; DTIM != 0: VAP+0x14 = DTIM
84DB4  ldr  r3,[r5]           ; interval
84DB6  cmp  r3,#0
84DB8  bne  0x84F3E           ; interval != 0: check + store
...
84F38  ldr.w r2,[r0,#0x190]   ; VAP = u32(ctx+0x190)   (r0 = ctx)
84F3C  str  r3,[r2,#0x14]     ; VAP+0x14 = DTIM
84F3E  ldr  r3,[r5]
84F40  cmp  r3,#0
84F42  beq  0x84DBC           ; re-check before the store
84F46  ldr.w r2,[r4,#0x190]   ; VAP again
84F4A  str  r3,[r2,#0x10]     ; VAP+0x10 = interval   <- THE STORE
```

**The only gate is `u32(body[0]) != 0`** (twice). No VAP-state read, no
lock, and no NULL check on the VAP pointer (a NULL VAP would fault - the
fires never faulted). The wire body[0..3] = 100 [V\*], so the store
executed.

The whole-image writer inventory (TABLES T6): five real `[.,#0x190]+0x10`
writers, none of which is fed by an `mvn` (0xFFFFFFFF) constant, plus no
0xFF memset of the VAP record anywhere in the image [V]. The fresh-VAP
creator 0xFE6BC zero-fills the 0x3A8 record and sets VAP+0x10 = 100
(0xFE8CE/0xFE8FE) [V]. Hence a record that reads 0xFFFFFFFF was never
initialized by the creator and never written by any writer - it is a
**superseded record** (allocator 0xFF poison), and the G15/R5 timing (>= 300
ms / >= 440 ms stable) shows the supersede is not a transient the 300 ms
poll could out-wait. The wipe is not a second writer and not a failed
conditional: it is the record swap the vendor's synchronous response-wait
absorbs (the vendor proceeds to the next message only after the firmware's
D2H response, which arrives after the finalizer; our ladder posts
back-to-back on the ring-consume ack).

## 4. Q3 - the vendor's synchronous response-wait [V decode, I event id]

The stock driver (unstripped, symbols + 21,970 symtab entries):

* `wal_cfg80211_start_ap` v0x10342C: chan_dfs_check_resume ->
  `wal_send_set_ssid_event` (0x1034E4) -> `wal_cfg80211_set_auth_mode`
  (0x10350C) -> `wal_cfg80211_fill_beacon_param` (0x103588) -> builds the
  0x0127 msg (movw #0x127, len 0x9C at 0x1035A8-0x1035B4) ->
  `wal_cfg80211_start_ap_write_msg` (0x1035B8) [V].
* `wal_cfg80211_start_ap_write_msg` v0x103340: memcpy_s -> 
  `wal_send_cfg_event` -> **`wal_start_vap`** (the 0x0065, posted right after
  the 0x0127) [V].
* `wal_check_and_release_msg_resp` v0x109370: the per-message D2H
  msg-response waiter - **41 call sites** across the config paths (one per
  message family); each vendor config call = send + wait-for-D2H-response +
  check-and-release [V].
* `mac_mib_set_beacon_period` v0x2A3BC: `[vap+0x18C]+0x10 = *period` - the
  host-side MIB mirror of VAP+0x10 the stock hostapd sets **before**
  start_ap; the firmware-side sibling of this MIB family is the key-0x0006
  interval message [V + I].
* The firmware's dispatch tables carry the vendor chains in their "next"
  column: `0x0124->0x01CF->0x0127->0x0152->0x0129`, `0x0006->0x0068`,
  `0x0007->0x000B`, `0x0064->0x0065`, `0x0242->0x0243` [V]. The 0x0127's
  chained follow-up is **0x0152** (worker 0x400E1) - the event the vendor's
  response covers; our ladder posts none of the chain and waits for none of
  it.

Our ladder's omission, concretely: the host posts the next frame the moment
the H2D ring-consume ack lands ("consumed after 0 polls") - the dispatcher's
worker blx runs inline, but the firmware's *asynchronous* VAP-object
finalization (and its chained follow-up events) is not covered by that ack;
the vendor's D2H response wait is what covers it, and the ladder has no
equivalent.

## 5. Q4 - the fix (host-side, minimal, vendor-lifecycle)

Three changes on the beaconfix lineage (e23b4fd9), no new module parameter,
no frame byte change to existing frames, one new frame type:

1. **G18 - the wait-for-ack gate.** After the ap_cfg post, poll the D2H
   readback for the 0x0127's response (the table-A chain id **0x0152**,
   [I]) bounded by HI5622_VAP_START_G0_WAIT_MS (300 ms), then run G15.
   This is the host form of wal_check_and_release_msg_resp; the mailbox
   state is printed even on timeout (evidence-only on timeout, fail-closed
   via G15).
2. **G19 - the vendor's interval re-stage.** Post the **key-0x0006**
   beacon-interval frame (g0-id1 carrier, 24-byte overhead + 4-byte body
   {interval LE}, fb = module = 0, key 0x0006, body_len 4). The worker
   0x8558D writes band+0xDB8 = interval, the 0xF5A18 device word, and
   `VAP+0x10 = interval` on **every AP-typed ctx** of the band - the store
   lands on the record that is current *after* any supersede. Optional
   twin: key 0x0007 for DTIM (VAP+0x14).
3. **G15 repair (self-healing verifier).** Change the refusal logic from
   "mismatch -> -EIO" to "mismatch -> one G19 re-stage -> re-poll 300 ms ->
   mismatch -> -EIO". Bounded (one repair attempt), never a blind loop;
   the gate still refuses cleanly before the 0x0065 if the store cannot be
   made to survive.

New dmesg lines (exact strings in FIRE-RECIPE F2):

```
cfg80211: start_ap beacon_static: ap_cfg staged - G18 wait: D2H resp 0x0152 seen after N ms (mailbox out0=0x..) - the 0x0127 chain settled; G15 poll next
cfg80211: start_ap beacon_static: G15 poll miss (VAP+0x10=0x%08x) - posting the vendor 0x0006 interval re-stage (body=100) once; G15 re-poll next
cfg80211: start_ap beacon_static frame 'bcn_interval': g0 id1 key 0x0006 body {100} posted+consumed; post-read band+0xdb8=0x%08x VAP+0x10=0x%08x
cfg80211: start_ap beacon_static: ap_cfg staged - G15 poll: VAP+0x10 = 0x00000064 == beacon_interval 100 after N ms (G15 pass - the interval store survived; the 0x0065 may be posted)
```

The 0x0006 sits **after** ap_cfg (and its G18 wait) and **before** the
0x0065 - the vendor's interval message at the vendor's position in the
object lifecycle. This is not a reorder of the existing 9 steps; it adds the
vendor's own missing message and turns the fail-closed gate into a
self-healing one.

## 6. Limits / honest unknowns

* The exact finalizer that supersedes the VAP record is [I]/[U]: the writer
  inventory proves it is not a VAP+0x10 store and not a 0xFF memset reachable
  through a `[.,#0x190]` load in the same function; candidates are the
  firmware's chained events (0x0152/0x0129 workers, the per-link publish
  machinery) and a record swap reachable only through pointer arguments.
  The G19 re-stage is robust to all of them by construction (it re-writes
  whatever record is live).
* The D2H response id 0x0152 for the 0x0127 is the table-A "next" reading
  [I]; G18 captures the mailbox state as evidence either way and never
  gates alone (G15 remains the fail-closed gate).
* The 0x0007 body semantics (DTIM broadcast) is [I] (worker 0x85511's
  VAP+0x14 store); it is optional in the recipe.
* The host module-table stride question (host reads slots at index*4, the
  firmware's resolver uses lsl #1) is harmless at idx 0 (all bench frames use
  module 0) but is recorded in TABLES T3 as a latent [U] for idx != 0.
* Whether the vendor's own 0x0006/0x0007 messages also carry a response-wait
  in the stock boot is [I]; the recipe treats the 0x0006 like every other
  post (consume ack + G15 re-poll).

## 7. Reproduction

```
./tools/wifi_0127_interval_store_re.py --selftest   # 55/55 PASS, exit 0
./tools/wifi_0127_interval_store_re.py --decode     # = evidence/decode.txt
./tools/wifi_0127_interval_store_re.py --tables     # = evidence/tables.txt
./tools/wifi_0127_interval_store_re.py --probes     # = evidence/probes.txt
```

The pinned artifacts are local and uncommitted (`--fw`/`--ko` override the
paths). The tool never emits firmware or module bytes.

## 8. CORRECTIONS - the beacon fire 2 post-mortem: the 0xFFFFFFFF was never a firmware value

Added 2026-11-28 after the beacon fire 2 (beaconfix2 99b6677a, G18/G19/G15
self-heal). Grades: **[V]** re-derived by the extended tool (90/90
`--selftest` PASS); **[V\*]** bench-measured (box-state.txt of the 2026-11-27
R5 fire, the 2026-11-28 beaconverify and beaconfire2 fires, and the bench
uart captures). These corrections supersede the pre-fire hypotheses where
they conflict; everything else above stands.

### C1. The record identity, finally pinned: ONE stable VAP record at firmware-CPU 0x01010F18 [V+V\*]

The R5 fire's own readbacks name the record [V\*]:

* `module ctx readback ... slot0=0x00119758 base=0x00000000 ctx=0x00119758
  ... vap=0x01010f18 perlink=0x00175a18 bandobject=0x0015e570` (after
  ap_chan, before ap_cfg);
* `vap_start_g0 pre: mctx=0x00119758 type=2 ... count=1 entry0=0
  published=0x00175a18 ... b190=0x01010f18` (after ap_cfg);
* `vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=1 ... vap=0x01010f18
  vap+0x10=0xffffffff` (after the 0x0065);
* `band_start post: ... vap=0x01010f18 vap+0x10=0xffffffff` (after the
  0x0242).

The VAP pointer `u32(ctx+0x190)` = **0x01010F18 is STABLE across the whole
fire** (4 reads, before the ap_cfg through after the band start) - there is
NO record supersede, NO pointer swap, NO lifecycle wipe. The same pointer
appears in other boots' `vap_add post: ... vap=0x01010f18 bandlist_count=1
published=0x00175a18` lines [V\*]. The bench's ctx(0) (0x119758) is type 2
and the band's VAP list is exactly `[0]` - so the 0x0006 worker's loop
gates (0x855CE count, 0x855EA entry 0, 0x85614-0x85618 type==2, 0x8561C
body!=0) ALL pass, and its store `u32(u32(ctx0+0x190)+0x10) = 100` EXECUTED
on this record. Q3's answer: **the write went to the gate's read target
itself** (the same address expression `u32(ctx+0x190)+0x10` = firmware-CPU
0x01010F28) - the write landed; it is the READ that never reached the
record.

### C2. The gate's 0xFFFFFFFF is a PCIe unmapped-read artifact [V + V\*]

The G15/G19 gate reads the pointer fine (CPU offset 0x1198E8 - in the
host's firmware-RAM window) but dereferences it through
`hi5622_fw_ram_read(0x01010F28)`: the helper's nominal mapping
(BAR base 0x6B8000 + cpu, range check cpu <= 0x107FFFF from
CPU_HI 0x217FFFF - CPU_LO 0x100000, hi5622_contract.h) sends the read to
BAR0 offset **0x16C8F28** - beyond the actually-programmed firmware-RAM
window (region 5: PCI BAR0 0x6B8000..0x8CFFFF -> device CA 0x1200000,
size 0x218000). The
endpoint does not decode the address and PCIe returns the **all-ones
pattern 0xFFFFFFFF** for the unmapped read. The helper's range check is
stale: it accepts cpu offsets up to 0x107FFFF (16.5 MB) while the real
window is only 0x218000 (2.1 MB); everything in (0x218000, 0x107FFFF] is a
dead zone that returns 0xFFFFFFFF instead of refusing.

The clincher is the asymmetry INSIDE one gate call [V\*]: the beaconfire2
G19 post-read printed `band+0xdb8=0x00000064 VAP+0x10=0xffffffff` - the
band read (CPU 0x15F328, in-window) returned the worker's real 100 while
the VAP read (CPU 0x01010F28, dead zone) returned all-ones. Same helper,
same call shape, different address classes: the window boundary, not the
record, produces the two values. This also explains the timing-stability
(>= 300 ms / >= 440 ms, every boot): an unmapped read always returns
all-ones; no race was ever involved.

### C3. Corrections to the pre-fire conclusions

* **(a) REPORT §0/§2 "same record, no pointer swap"** - half right: there
  IS no firmware-side pointer swap (C1), but the gate's read never reached
  the record. The "record that changed" inference was wrong; the read path
  changed (address class), not the record.
* **(b) REPORT §3 "superseded, never-initialized record / allocator 0xFF
  poison / the vendor's response-wait absorbs the wipe"** - RETRACTED. The
  0xFFFFFFFF was never a firmware value; no supersede, no poison, no
  lifecycle absorber is needed to explain the fires. The writer inventory
  (no writer can emit 0xFFFFFFFF) was right and pointed here all along:
  the value came from the HOST's PCIe read, not from the record.
* **(c) TABLES T7 "the VAP create requires type 3 only"** - WRONG. The
  creator's type-1/2 branch 0xFE804 falls through (0xFE890 `b 0xFE7CA`) to
  the shared create tail: `u8(ctx+4)-1 <= 2 -> 0xFE7D4` - ctx types 1, 2
  AND 3 all allocate the 0x3A8 record and set ctx+0x190 (and VAP+0x10 =
  100). The bench's C2-T1 / plan-vap_add(type 2) creates therefore do
  produce the VAP record - consistent with C1.
* **(d) README/TABLES "the host mirror is mac_mib_set_beacon_period's
  [vap+0x18C]+0x10"** - clarified and re-scoped. The .ko's
  `hmac_config_set_bintval` (v0x749B8) is the host twin of the 0x0006
  worker: it walks the host's own band list (`u8(band+0x12)` count,
  `u8(band+2*i)` entries, the SAME `u8(ctx+4)==2` gate at
  0x74A8C-0x74A94) resolving ctxs through the host's OWN table
  (`g_st_mac_res`, offset 2*(idx+0x15A)) and calls
  `mac_mib_set_beacon_period(ctx, period)` = `u32(host_ctx+0x18C)+0x10 =
  period` - a **HOST-side mac_vap/mib record**, NOT the firmware's
  VAP+0x10, and not readable from the firmware side (the firmware-side
  ctx+0x18C..0x18E are byte FLAGS, creator 0xFE816-0xFE860, not a
  pointer).
* **(e) TABLES T6 "five VAP+0x10 writers"** - true at the u32-store scale;
  the wide scan (800-insn window) additionally finds BYTE/HALFWORD writers
  at VAP+0x10 (e.g. 0xE1E52 `strb #0xff`), so "no code can write
  0xFFFFFFFF" must be read as "no u32 writer and no plausible byte
  sequence in the fire's window". Irrelevant to these fires: the gate
  never read the record (C2).

### C4. The corrected verifier (G15c/G19c) and the corrected read addresses

* **Primary gate read (corrected):** `u32[band+0xDB8]` = the worker's
  unconditional band store, read at CPU offset **0x15E570 + 0x0DB8 =
  0x15F328** (host-readable, fire-proven 0x00000064). This replaces the
  VAP+0x10 value as the interval-survival gate.
* **VAP+0x10:** the firmware-side field lives at firmware-CPU
  0x01010F28 (record 0x01010F18 = device 0x02210F18, device = firmware-
  CPU + 0x1200000 [V]) - **NOT host-readable as-programmed**: device
  0x02210F18 sits just ABOVE the ACP window's device range [0x2000000,
  0x21DFFFF] and is covered by NONE of the six inbound viewports; the
  helper's stale range check lets the read fall into the dead zone (PCI
  BAR0+0x16C8F28 -> all-ones). Read it as EVIDENCE ONLY (print the
  pointer 0x01010F18 from CPU 0x1198E8 - readable - and expect the
  0xFFFFFFFF artifact); it must NOT gate. **The corrected VAP+0x10 read
  address = device 0x02210F28** - reachable only through a NEW inbound
  viewport (e.g. device base 0x2200000; host-side iATU programming). The
  primary gate therefore stays on the readable mirror band+0xDB8;
  the VAP+0x10 read is optional evidence, [U] until fired.
* **The 0x0006 re-stage (G19c) stays** - it is the vendor's interval
  message and its band+0xDB8 store is the host-verifiable confirmation.

### C5. Reproduction

The extended tool asserts every pin above: `--selftest` = **90/90 PASS**
(the pre-correction asserts stay; the new M sections add the 0x0006 full
dereference, the 0x0064 band-list add, the creator's shared tail and the
ctx+0x18C flag bytes, the .ko host twin, the T6 byte-store caveat, the
bench evidence lines and the address-class arithmetic).
