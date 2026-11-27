# REPORT - the 0x0065 beacon-state post-mortem: why the R5 fire built no live per-link beacon state, and the corrected host message/sequence

**Lane:** wifi-beacon-state-0065, 2026-11-28. **HOST-ONLY**: static decode of
the pinned local firmware; no device contact, no write, no fire. **The Lead
fires.** Companions: [README.md](README.md), [TABLES.md](TABLES.md),
[FIRE-RECIPE.md](FIRE-RECIPE.md),
[tools/wifi_beacon_state_0065_re.py](tools/wifi_beacon_state_0065_re.py),
evidence/.

Grades: **[V]** re-derived here by the committed tool from the pinned
FIRMWARE.bin (324/324 `--selftest` PASS); **[V\*]** bench-measured by the R5
fire (build/evidence-bench-gates/2026-11-27-r5-fire/box-state.txt) or a
committed lane; **[I]** inference; **[U]** needs a device read. CA = file
offset + 0x40000.

## 0. TL;DR (the four questions answered)

1. **What the 0x0065 reads from ctx+0x4AC vs what the 0x0127 stages.** The
   0x0065 worker CA 0x46394 reads `u32(ctx+0x4AC)` as a **pointer to the
   start-helper object** (fire: 0x010067A8, nonzero). The beacon build consumes
   exactly one field of it: `u8(*helper+2)` -> beacon frame+0x2D [V]. The tail
   chain 0x5F450 reads it again for the interval configuration
   0xF5A18(helper, u16(VAP+0x10)) and for 0xB524C(perlink, u8(*helper+2), buf)
   [V]. The 0x0127 ap_cfg worker CA 0x84DA4 stages `VAP+0x10 = u32(body[0])`
   (beacon interval) and `VAP+0x14 = u32(body[4])` (DTIM) - **both stores are
   conditional on the u32 being nonzero** (0x84F3C/0x84F4A) - plus the
   HT/VHT/MD/hidden flags and a terminal 0xF5A18(helper, u16(VAP+0x10)) call
   [V]. **The unmet precondition in the fire: `VAP+0x10` read back as
   0xFFFFFFFF after the 0x0065** - the 0x0127's interval store (the only
   VAP+0x10 writer in this chain) did not survive to the VAP the later workers
   read, so the 0x5F450 template chain and the 0x0242's TBTT divisor both
   consumed garbage (§4, §6).
2. **What state4 is.** `state[4]` = `bandobj+0x14D4` = the **bound-VAP index
   byte** (0xFF = none). It has exactly one writer: the 0x0242 pre-start
   0x4C3FC (0x4C448 on resolver success = u8(resolved ctx) = 0, 0x4C4F0 =
   0xFF on failure) [V]. The 0x0065 never writes it, and the **vendor order
   also clears it only at the green_ap (0x0242)**, not at the start_vap - our
   0x0065 payload/field B is not missing anything for state4 (§3).
3. **What vap+0x10 is.** `VAP+0x10` = the **beacon interval (u32)**; the only
   writer in the chain is the 0x0127 conditional store at 0x84F4A [V]; readers
   are the 0x5F450 tail (u16 -> 0xF5A18) and the 0x4C3FC pre-start (u32 ->
   the state[7] TBTT divisor) [V]. The fire's 0xFFFFFFFF means the staging
   was lost; the 0x0005 SSID worker writes VAP+0x24 (the SSID slot), not
   +0x10 (§4).
4. **Where the per-link beacon state is created and what enables it for
   band1.** Created in the 0x0065 worker at 0x464F2-0x4659A (alloc 280-B
   buffer -> perlink+0x6B8, 92-B descriptor -> perlink+0x6C0, perlink+0x6C4 =
   16, perlink+0x6C6 = 1) plus the template chain 0x5F450/0x5E95C [V]. Its
   only build preconditions are `u32(ctx+0x4B0) != 0` and `u8(perlink+0x6C6)
   != 1` (0x46450-0x464F8) [V]. Band1 enablement comes from the 0x0064 VAP-add
   binding (body[0x12]=1 -> ctx+0x4B0/0x4B8), a consistent field-B ctx, and
   the 0x0127 staging of VAP+0x10/0x14; the 0x0242 only arms the MAC
   (0x4AF0C), it does not create the beacon state [V] (§5).

## 1. The R5 fire facts this lane explains [V\*]

From box-state.txt (the full ladder consumed 0 polls, golden:1, mask 0):
the 0x0065 pre pack (mctx 0x119758, type 2, band 1, ch 40, field 0,
state0 0x00, state1 0, state4 0xFF, count 1, published 0x175A18, b190
0x01010F18, b4ac 0x010067A8, plink6c6 0), the 0x0065 post (mctx[0x0E]=1,
state4 0xFF, vap 0x01010F18, **vap+0x10 = 0xFFFFFFFF**), the 0x0242 post
(state[1]=2, state[4]=0x00, counter 1, vap+0x10 still 0xFFFFFFFF), P1 =
0x1039 (the 0x4010C220 arm + bit4 self-test residue), P14 = all zero at
phys 0x4082ECD0/0x4082ECD8/0x4082ECDC, P12's two-step pointer 0x01004390 at
0x4082E8F0, and no 5200 MHz beacon. Two facts the box-state proves by
themselves, once the decode below is in hand:

* **state[4]=0xFF after the 0x0065 but 0x00 after the 0x0242** pins the
  pre-start chain exactly (§3): the 0x0065's own tail either never reached
  0x4C3FC (0x5F450 nonzero) or reached it while state[0] bit0 was still 0
  (the 0x0242's body[2]==1 sets it first).
* **vap+0x10 = 0xFFFFFFFF after the 0x0065** pins the interval loss (§4):
  the 0x0127's conditional store executed (wire body[0..3] = 100, the
  builder haf_put32(body+0x00, p->beacon_interval) [V\*]), yet the VAP the
  workers read no longer held 100 by the time the 0x0065 ran.

## 2. The 0x0065 worker CA 0x46394, instruction by instruction [V]

All sites asserted by the tool; the decode:

```
r4 = ctx (module ctx from 0xFE578(0, hdr[3])), r5 = body (hdr+24)
463A8/463AE  r8 = 0x961AE(u8(ctx)) = 0xFE578(0, u8(ctx))   ; ctx re-resolve
463D4        sl = u32(ctx+0x4B8) = the band object          ; 0 -> return 100
463EC-463F8  body[2]->mctx+0x11 (band), body[3]->mctx+0x12 (field),
             body[4..7]->mctx+0x444 (the stock vap+0x414 word)
463FC-463FE  0xD4048(ctx, body[1]=1)   ; the VAP FSM "start" transition
             -> mctx[0x0F] = 1 (the 0x0127 had set it to 6 = VHT)
46408-4641A  u8(ctx+4) == 2 (AP type): 0xBD114(ctx, u32(ctx+0x190));
             mctx[0x0E] = 1            ; THE G12 LATCH (type==1 -> = 4)
4641E-46428  r5 = bandobj+0x1A00; published = u32(r5) (log-only gate)
46434-4643C  0xF593C(u32(ctx+0x4AC), u8(ctx+4))
             -> [u32(bandobj+0x2A0)+0x10] |= 1 << (2*u8(*helper+2))
46450-46456  r6 = u32(ctx+0x4B0) = the per-link; == 0 -> log 0xfa and
             SKIP the beacon state entirely (tail continues)
464F2-464F8  u8(perlink+0x6C6) == 1 -> skip (state already exists)
4650A-46530  alloc 0x118 (280 B) buffer (sb) + 0x5C (92 B) descriptor (r7)
46568-46584  desc+0 = 0xE4, desc+4..+0xF = 0xFF
46588        perlink+0x6C4 = 16 (strh)
46590        perlink+0x6C0 = descriptor
46596        perlink+0x6B8 = buffer
4659A        perlink+0x6C6 = 1
465AE-465B2  u32(ctx+0x4AC) != 0 gates the 0x310-B frame build
465CC-465F4  alloc + zero 0x310 (784 B) frame
4660A-4663E  frame header fill (frame+9 = 8, +0xB/+0xC = u8(perlink+0/+1),
             +0x92 |= 0xFFF, +0x22 bits, +0x20 bit7 = 0)
46624-4662A  frame+0x2D = u8(*(ctx+0x4AC)+2)   ; THE ONLY helper field used
46642        0xB7474(frame)
466CE        0xB5290(perlink, buffer, &stk)     ; template
466E8        0xB7208(ctx, frame, 1, 14)         ; build
466F8        0xB3018(perlink, buffer, frame, &stk2, &stk3)  ; queue
4670C-46714  0xEE394(buffer+0x20) -> *perlink+0x6BC  ; aux publish
46460-4647E  tail: VAP+0x58 bit2 = band
4648E-464B0  tail: if u32(ctx+0x4A0) != 0: 0x5E95C (teardown) + 0x971D8
             (band start)      ; NOTE: the gate is +0x4A0, not +0x4AC
             (the driver's G6 reads +0x4AC - the wrong offset, warn-only)
464B4-464BE  0x5F450(ctx); == 0 -> 0x4672E: 0x947E4, 0x8E51A, 0x4E4DC,
             0x4C3FC(bandobj, 1)
```

**The build preconditions are ONLY `u32(ctx+0x4B0) != 0` and
`u8(perlink+0x6C6) != 1`.** The worker does **not** read VAP+0x10 or VAP+0x14
in the build path - so the R5 premise "the 0x0127 must stage the template
before the 0x0065" is only half right: the interval/DTIM feed the **tail
chain 0x5F450** and the **0x0242 divisor**, not the per-link allocs.

## 3. state[4] and the 0x0242 pre-start chain [V]

`state[4] = bandobj+0x14D4` (the driver's G13 byte). Writer inventory in the
whole chain: exactly one - 0x4C3FC:

```
0x4C3FC(bandobj, subcmd): the band pre-start helper
4C404/4C40A/4C412  state[0] bit0 must be 1 (lsls #0x1f -> bmi), else bail
                   (the 0x0242 sync path sets it first: body[2]==1 ->
                   state[0] |= 1 at 4C5EA/4C5F0)
4C424/4C42C        0x581C8(u8(bandobj+0xD6E)) must be nonzero
4C438              0x4AE7C(bandobj) - the resolver (see below)
4C440              NULL -> 4C4E6 failure
4C446-4C448        state[4] = u8(resolved ctx)   ; = 0 for ctx0  <- THE WRITE
4C498-4C49C        r3 = u32(ctx+0x190); r2 = u32(VAP+0x10)   ; the interval
4C49E              cbz r2 -> log + exit WITHOUT state[1]      ; 0xFFFFFFFF
                   passes this check!
4C4A0-4C4C0        state[7] = 2*(interval / (state[5]+state[6]));
                   4C4DC state[1] = 1
4C4E6-4C4F0        failure: 0x4C3AC + state[4] = 0xFF
```

and the 0x0242 sync worker 0x4C524: bandobj = u32(ctx+0x4B8) -> tbb on
body[0] -> subcmd 1: state[0] |= 1, 0x4C3FC(bandobj, 0), 0x4AE7C again, then
gated on state[1] != 0 and mctx[0x0E] == 1: 0x4AF0C(bandobj, &state) ->
state[1] = 2, u32(state+0x64) += 1, 0x4010C220 |= 1|8|0x20|0x1000 (0x1029),
0x4011480C bit0, 0x40101220 |= 1, 0xF5C54(perlink), 0x96DBC; then 0x8F71C.

**Answers:** (a) state4 = the bound-VAP index; the 0x0242 clears it because
its pre-start writes u8(resolved ctx); the 0x0065 does not clear it because
the 0x0065 worker has no store to bandobj+0x14D4 and its own 0x4C3FC call
(only on the 0x5F450==0 path) bails at the state[0]-bit0 gate (state0 was
0x00 at that point). (b) The vendor order clears it at the green_ap too -
`start_vap` (0x0065) then `green_ap` (0x0242) is the stock order, so our
0x0065 payload {00,01,01,00,0,0,0,0,0,0,0,0} is not missing a state4 field.
The resolver 0x4AE7C's gates (count==1, 0xBCD7E(entry0), 0x944DE==1,
0x101890==1, u8(ctx+4)==2, mctx[0x0E] in {1,2,3}) all passed in the fire -
which is exactly why the 0x0242 succeeded while the 0x0065's state4 stayed
0xFF.

## 4. VAP+0x10, the conditional interval store, and the 0xFFFFFFFF [V + I]

The 0x0127 worker CA 0x84DA4 entry:

```
84DA6  r3 = u32(body+4)        ; DTIM
84DB0  bne -> 84F38: VAP+0x14 = u32(body[4])      ; ONLY when != 0
84DB4  r3 = u32(body+0)        ; beacon interval
84DB8  bne -> 84F3E: if u32(body[0]) != 0: VAP+0x10 = u32(body[0])  ; 84F4A
```

The rest of the worker stages mctx+0x18D bit0 (hidden SSID), VAP+0x64 flags,
the RSN/vendor IE copies into the 0x94728 beacon object (resolved from the
0x170E28 default + the u16(ctx+0xACC) table index; the IE staging is
CONDITIONAL on a nonzero resolve - 0x84E30-0x84E32 - and the fire does not
record its result, so it is [U]), VAP+0x34C bit3 / VAP+0x360 bits2-3
(HT/VHT), VAP+0x13A / VAP+0x138 (MDID), then 0xD4048(ctx, body[0x8E]=6) ->
mctx[0x0F]=6, and for band!=0 the tail 0x85344: 0xF5A18(u32(ctx+0x4AC),
u16(VAP+0x10)).

0xF5A18 is the beacon-interval writer: gated on u8(helper+2)<=0xF and
u8(helper+3)==2, it resolves the band (0xF4F48(helper+0, helper+1)) and ORs
u16(interval) into the **device word** [u32(bandobj+0x2A8) + 0x80*idx + 0xC];
interval==0 -> log + skip. So the interval is consumed twice: once by the
0x0127's own 0xF5A18 tail (value 100 - correct) and once by the 0x0065's
0x5F450 chain (value u16(VAP+0x10)).

**The fire's 0xFFFFFFFF.** The wire body[0..3] was 100 (the builder writes
p->beacon_interval [V\*] and the dmesg prints beacon=100), so the 84F4A
store executed. No instruction in the 0x0065 worker or any of its callees
(0x961AE, 0xD4048, 0x94518, 0xBD114, 0xD41AC, 0xF593C, 0x5E95C, 0x971D8,
0x5F450, 0x947E4, 0x8E51A, 0x4E4DC, 0x4C3FC, 0x4AE7C, 0x4AF0C - all
disassembled) stores VAP+0x10; the 0x0005 SSID worker stores VAP+0x24. The
only consistent reading is that **the store did not land in the VAP object
the later workers read**: the VAP object's asynchronous creation/finalization
(memset-0xFF init) completed after our back-to-back posts, or the store hit a
superseded record. This is the exact class the vendor's synchronous
response wait (wal_check_and_release_msg_resp after the channel config and
the beacon config - ../wifi-5ghz-beacon [V\*]) prevents and our ladder omits.
Consequences measured in the fire: the 0x0242's 0x4C3FC computed
state[7] = 2*(0xFFFFFFFF/(state[5]+state[6])) - a garbage TBTT divisor that
still passes the cbz - and the 0x0065's 0x5F450 chain ran 0xF5A18 with
u16 = 0xFFFF (or failed before it). Grade: the store-conditional and
single-writer facts are [V]; the finalization mechanism is [I]; the
discriminator reads are G15/G17 in FIRE-RECIPE [U].

## 5. The per-link beacon state: creation site and the band1 enablers [V]

Creation (all in the 0x0065 worker): 0x464F2-0x4659A (alloc + the four
stores) + 0x465AE-0x46716 (the 0x310-B frame build from ctx+0x4AC, template
0xB5290, build 0xB7208, queue 0xB3018, aux 0xEE394) + the tail chain
0x5F450 (0x5EAE0 fill -> ctx+0x4A0/0x49C/0x4A6 publish -> 0xF5A18(interval)
-> 0x5F254 -> 0xB524C -> 0xF50B4 -> return 0) and its inverse 0x5E95C
(0x95CB0 remove + 0xF4FD8 + clear ctx+0x49C/0x4A0). 0x5F450's failure
returns are 100 (perlink==0), 0x8B2D (ctx+0x49C mismatch / len>0x398) - a
nonzero return is the ONLY 0x0065 outcome that leaves state[4] untouched and
skips the 0x46734 sub-tail (0x8E51A/0x4E4DC/0x4C3FC).

Band1 enablement: (1) the 0x0064 VAP-add binds ctx+0x4B0 = u32(bandobj+0x1A00)
and ctx+0x4B8 = bandobj from body[0x12]=1 (the fire's published = 0x175A18,
bandobject = 0x15E570); (2) every frame must carry the same field-B ctx
(the F1 failure class); (3) the 0x0127 stages VAP+0x10/0x14 for 0x5F450 and
0x4C3FC; (4) the 0x0242's 0x4AF0C arms the MAC (state[1]=2, counter,
0x4010C220 = 0x1029, 0x40101220 bit0) - **the 0x0242 never creates beacon
state**. The per-band cadence/emission verdicts of ../wifi-beacon-driver-id
(common-timer cadence, hardware TBTT over the staged per-link state, the
0x40101220 resume gate) are unchanged; this lane shows 0x4AF0C itself sets
0x40101220 bit0 (0x4B012, |= 1 for band1), so the R5 fire - whose 0x0242 ran
0x4AF0C - should have bit0 set; the fire never read 0x404B9220 [U].

## 6. The double 0x0065 - the self-inflicted teardown [V decode + V\* fire]

The load line has `beacon_vap_start=1` AND `vap_start_g0=1`, and
ap_start_mode=0. The beacon_static path posts the 0x0065 at the vap_start_g0
step (before the 0x0242) and then AGAIN at the trailing `ap_vap_start`
(hi5622_scan.c:2986-3010 -> hi5622_scan_post_vap_start_frame ->
vsf_build_vap_start, VSF_KEY_VAP_START = 0x0065 [V\*]). The dmesg shows both
posts. The vendor posts hmac_config_start_vap_event once.

The second 0x0065's tail: u8(perlink+0x6C6)==1 now (if the first build ran)
-> alloc skipped (state survives) -> but u32(ctx+0x4A0) != 0 (the first
build's template) -> **0x5E95C tears the template down** (0x95CB0 removes it
from the band, ctx+0x49C = 0, ctx+0x4A0 = 0) -> 0x971D8 band start ->
0x5F450 rebuilds; if that rebuild fails (0x8B2D/100), the template is GONE
and state[4]/state[1] keep the 0x0242's marks - which is exactly the fire's
end state (state[1]=2, state[4]=0x00, counter 1, P14 zero at the probed
record). The R5 REPORT's "never start a live VAP twice" guard does not exist
for this combination; the guard that does exist (stop_ap) is a different
path.

## 7. The P14 record arithmetic - the open discriminator [V arithmetic, U]

The fire's P14 reads phys 0x4082ECD0/0x4082ECD8/0x4082ECDC = CA
0x176CD0/0x176CD8/0x176CDC. With the published per-link 0x175A18,
perlink+0x6B8 = 0x1760D0 - so **P14 read the +0xC00 record** (base 0x176618
= 0x175A18 + 0xC00): 0x176CD0 = 0x176618 + 0x6B8, and the P12 two-step
pointer at 0x4082E8F0 = 0x176618 + 0x2D8 = 0x01004390 (a valid-looking heap
pointer) confirms the base is internally consistent, not a typo. Two
readings fit: (a) the publish word u32(0x15FF70) was repointed 0x175A18 ->
0x176618 after the 0x0065 (by the band-start path or the second 0x0065), so
the live per-link is a fresh record the 0x0065 never wrote; or (b) the probe
resolved a second record by construction. The 0x0065 writes the ctx+0x4B0
record (0x175A18). The fire's pre pack never prints ctx+0x4B0, so "perlink
was 0 at the 0x0065" (the only build-skip) is also not excluded. All three
are settled by the G16/P14b reads in FIRE-RECIPE.

## 8. Limits / honest unknowns

* The VAP-object finalization mechanism that wipes the interval store is
  [I]; the reader/writer inventory that proves the store is the only VAP+0x10
  writer is path-scoped to the 0x0065/0x0127/0x0005/0x0242 chain [V], not a
  whole-image proof (the image-wide [rn,#0x10] scan is data-noisy).
* The P14 base identity (repoint vs probe record) is [U].
* Whether the first 0x0065's 0x5F450 succeeded or failed is [U] (ctx+0x4A0/
  0x49C were never read); both outcomes leave state[4]=0xFF.
* The per-link record stride (+0xC00) and the repoint writer are [U]; the
  G16/P14b reads are the cheapest settlement.

## 9. Reproduction

```
./tools/wifi_beacon_state_0065_re.py --selftest   # 324/324 PASS, exit 0
./tools/wifi_beacon_state_0065_re.py --decode     # = evidence/decode.txt
./tools/wifi_beacon_state_0065_re.py --tables     # = evidence/tables.txt
./tools/wifi_beacon_state_0065_re.py --probes     # = evidence/probes.txt
```

The pinned artifacts are local and uncommitted (`--fw` overrides the path).
The tool never emits firmware bytes.
