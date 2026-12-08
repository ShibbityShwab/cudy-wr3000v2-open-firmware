# A106c - DP slot-pool quarantine reclaim + cap/bookkeeping + wire-ready fail-fast (host; A106c-fix audit B1 amended)

STATUS: host-only; params 110; no new module param; no firmware writes; no device access in this lane.
Read first: build/audit/a106-class5-quarantine-decode.md sha eff31c8e (extracts 05/06 data_tx pool anchors,
07 coupling, 08 A1-A5/B1-B6/C1-C3), A106a-frame-post-toctou.md sha 98d6cc3a (A106a-fix), A106b-apmlme-wire-wait.md
sha 5653c789; A106b fire evidence build/linux-kbuild/waves/round379-a106b/ (frame_post coalesced=0 confirmed;
DTX0/DTX1 posts=6 completed=2 dropped(peer)=30->32, timeouts=2 recovered=2 quarantined=4 free=16). Base tree:
A106a-fix+A106b, tree module e25ac639 2,179,772 B / 110 params, patch 0075/0076. Change: hi5622_data_tx.c only.
A106c-fix (2026-12-08, audit build/audit/round380-a106c-verify.md sha 47be785a, NO-GO item B1): the reclaim
count now goes through a domain-validated wrapper so the positive dp_txrx_idx_count() error codes can never be
read as a distance; KAT error vectors added. Everything else is unchanged from the audited A106c content.

## 1. What changed (hi5622_data_tx.c, patch 0077; new-tree line anchors)

A. Bookkeeping (A106c-i-1)
1. struct hdtx_bucket (:243): + u8 qcount (:247, quarantined slots of this bucket) + u32 last_wptr (:249) (the
   published wptr read from the device table in the same poll that reads rptr; witness for u1t0_w).
   struct hi5622_data_tx (:274): + u32 reclaimed, u32 dropped_quarantined, u32 kick_starved (:309-311)
   next to d->quarantined (:308), which stays the sum of both buckets' qcount.
2. HDTX_QUARANTINE_MAX = 8u (:124, half the 16-slot pool).
3. Quarantine site A - user-keyed lane (hdtx_poll_user recover, cap :1740-1746):
   nq = all used slots found (both buckets); if d->quarantined + nq > MAX then
   extra = d->quarantined + nq - MAX, d->dropped_quarantined += extra and a one-shot dev_warn
   ("quarantine cap reached ... lane failed closed"), qn = nq - extra slots actually marked.
   Per marked slot: qs->quarantined = true, d->ub[qs->bucket].qcount++ (:1758), qn++; d->quarantined += qn.
   The overflow slots are NOT marked quarantined (mark only qn): their DMA buffers are still
   device-owned, so the lane fails closed (d->failed = true, :1762) and every later send is refused -
   the overflow slot can never be handed out again (no UAF). The net-stack skbs are returned for both
   the quarantined and the overflow slots (nfreed accounting unchanged).
4. Quarantine site B - default (data_tx_user=0) lane (hdtx_poll_work recover, cap :1957-1963):
   same cap/bookkeeping with bucket 0 (d->ub[0].qcount, :1976), same fail-closed overflow rule.
5. The recover log prints the actually-quarantined count (qn), not the found count (nq); the slot list
   still lists every found slot so a capped event is visible in dmesg.

B. Status witnesses (A106c-i-1 item 4)
6. free = HDTX_POOL_DEPTH - in_flight - quarantined, clamped >= 0 (:2452-2453; status fn :2431; was
   pool - in_flight, which printed free=16 while 4 slots were quarantined in the A106b fire).
7. data-tx tx row appends: reclaimed=%u qcount=%u dropped_quarantined=%u u1t0_w=%u u1t0_r=%u
   (:2466) - qcount = ub[0].qcount + ub[1].qcount; u1t0_w/u1t0_r are the real user-1 ring wptr/rptr
   from the last poll (bucket last_wptr/last_rptr, updated under d->lock in hdtx_poll_user; reset on
   peer bind); reclaimed is the reclaim counter below.
8. data-tx a34 kick row appends starved=%u (:2508) - notifications retired by a closed H2D lane.

C. Wire-ready fail-fast (A106c-i-1 item 5, A106 decode C1)
9. hdtx_wire_ready (:2064-2076): returns false when core->h2d_lane_closed (the core's 1000 ms bound
   closes the lane permanently; out[0] is device-owned and no host action can clear it).
10. hdtx_wait_wire_ready (:2078-2092): tests h2d_lane_closed on EVERY loop and returns -ENETDOWN
    immediately, instead of spinning the 40 x 5 ms bound (A105: 35.6 s of dead waits).
11. hdtx_kick_work (:2107-2119, function :2094) before the mode-1 wait: if the lane is closed then
    d->kick_starved += d->notify_pending; d->notify_pending = 0; d->kick_phase = 3;
    d->kick_err = -ENETDOWN; one-shot warn; return - no 20 ms drain, no re-arm of a dead cadence.

D. Proof-based reclaim (A106c-i-2; the ONLY un-quarantine path) + A106c-fix B1
12. hdtx_idx_count(w, r) (:484-520, function :493) - A106c-fix (audit B1) validated count wrapper.
    dp_txrx_idx_count() (dp_txrx.c:174-208) reports argument/format errors as POSITIVE small codes:
    DP_TXRX_EARG=2, DP_TXRX_EFORMAT=4 (the enum also carries ESHORT=1, EBOUNDS=3, EBUSY=5, EUNKNOWN=6).
    Those values are numerically indistinguishable from a legitimate distance of 2 or 4, so a value
    comparison against the error enum is not a safe test (it would both miss errors and reject valid
    distances). The wrapper therefore does NOT compare values: it validates the packed producer/
    consumer domain first - idx >= depth, same-phase consumer overtake, different-phase distance>depth
    (exactly the helper's EARG/EFORMAT inputs) -> -ERANGE - and then requires the helper's return to be
    inside [0, DP_TXRX_TX_RING_DEPTH] (any unexpected/positive error code -> -ERANGE). After domain
    validation the helper cannot take an error branch, so a non-negative return is a distance.
13. hdtx_reclaim_bucket(d, b, w, r) (:522 function): if bk->qcount == 0 return 0;
    pending = hdtx_idx_count(w, r) (:531); fail closed on pending < 0 (count error) or pending >
    bk->count (:536); otherwise every quarantined slot of bucket b has been device-consumed:
    clear their flags (:544), n = bk->qcount, bk->qcount = 0, d->quarantined -= n (:549),
    d->reclaimed += n (:550) (defensive clamp: never underflow d->quarantined). Runs under d->lock.
    (Pre-fix the raw dp_txrx_idx_count() return was used directly: a positive EFORMAT=4 error passed
    the "pending < 0 || pending > bk->count" gate whenever bk->count >= 4 and could clear device-owned
    flags - audit B1.)
14. Single call site (:1696) in the hdtx_poll_user bucket loop, after that bucket's completion pop,
    with the (w, r) just returned by the existing hi5622_dp_tx_data_poll_user() call for the bucket
    (no extra device access). Buckets are polled when bk->count || bk->qcount (:1629) and the poll is
    re-armed while d->quarantined > 0 (:1812), so a quarantine-only pool keeps sampling the device rptr
    until the proof fires.
15. No other code writes slot->quarantined (KAT guard asserts exactly one "s->quarantined = false;",
    one helper definition and one call site).

## 2. The reclaim proof (why this cannot free a device-owned buffer) + the B1 error domain

[V] A bucket's quarantined slots are all OLDER than its live FIFO: the recover event that quarantined
them emptied that bucket's FIFO and reset its count/rptr baseline, and every later post to the bucket
is newer. The device consumes a TX ring strictly in order, so with pending = published_wptr -
device_rptr (packed phase-aware count, depth 64) the number of still-outstanding frames is exactly
pending; the live (non-quarantined) frames of the bucket are bk->count of them (they are the newest).
If pending <= bk->count then no quarantined frame can still be outstanding, i.e. the device is provably
past every quarantined buffer -> clearing their flags cannot race a DMA read/write. w/r are read from
the device table entry; the host never writes the rptr.

[V] A106c-fix (audit B1) error domain: only a non-negative hdtx_idx_count() result is a distance.
Any packed pair that would make dp_txrx_idx_count() return an error is rejected as negative before the
call (domain check) and any out-of-range return after it is also rejected, so "pending < 0" in the
reclaim gate now means "count error" and is true for every EARG/EFORMAT input. The three inputs that
produce EFORMAT at depth 64 are covered: (a) producer/consumer index >= 64, (b) same phase and
producer index < consumer index, (c) phases differ and producer index > consumer index (distance >
depth). EARG at depth 64 is unreachable (bad depth only), but is still excluded by construction.

[V] KAT vectors (tools/stockparity_kat_a68.c, 4 new checks; the A68 KAT now also links dp_txrx.c so the
vectors call the REAL dp_txrx_idx_count()): (a) the positive error values exist and collide with valid
distances - EARG=2/EFORMAT=4 returned by the helper, while the same values 2 and 4 are legitimate
distances; (b) the exact B1 shape is reproduced - the pre-fix gate accepts EFORMAT=4 when live>=4
(old_gate4 == 1), while the wrapper maps the same packed pairs to negative and the reclaim gate returns
0 for (idx>=depth), (consumer overtake) and (distance>depth); (c) valid distances are still accepted and
reclaimable, including the colliding 2 and 4, the full-ring 64 and the phase-wrap pair, and
pending>live still holds. The A68 source guard also pins the kernel wrapper text (one
dp_txrx_idx_count() call in the file, one wrapper, one reclaim call, four -ERANGE rejects).

[V] Frozen-binary check: the wrapper is inlined into hdtx_poll_user in the built module (cross objdump
around the dp_txrx_idx_count call): tst against 0x7fc0 (idx>=depth), phase/index compare before the
call, then cmp #64 and cmp bk->count after it, and both failures branch past the flag-clear loop -
i.e. the compiled reclaim really refuses the error domain.

## 3. Deciders for the next fire (no new module param)

| decider | source row | A106c pass | if it fails |
| --- | --- | --- | --- |
| free (true) | data_tx row, new formula | free = 16 - in_flight - quarantined (never 16 while quarantined>0) | status math wrong |
| quarantined/reclaimed/dropped_quarantined | data_tx tx row | quarantined returns to 0 after a recover; reclaimed >= nq of that recover; dropped_quarantined=0 | reclaim proof not firing (check dp u0t0/u1t0 rptr) |
| qcount | data_tx tx row (+ per-bucket buckets{0:c/q,1:c/q}) | 0 after reclaim | which ring is stuck |
| u1t0_w/u1t0_r | data_tx tx row | real user-1 wptr/rptr (rptr tracks wptr as frames complete) | user ring not polled |
| starved | data_tx a34 kick row | 0 on a healthy lane; >0 only after a closed lane, with no 20 ms retry storm | kick retirement path broken |
| quarantine cap line | dmesg one-shot dev_warn | absent | pool was about to be fully device-owned; read failed=1 |
| recovered nq | dmesg recover lines | small (1-2) and later reclaimed | over-claiming the pool |
| frame_post coalesced / h2d closed | cfg80211/hcc status (A106a/b) | 0 / 0 | unchanged lane rules |

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module ffc47b03724d2341c54ab02e98eff3890b3b0d162a48f5e6b55b8efeb56da187 size 2183036
  deploy 1a3b3463d948f4261fa0ccf6973f3563c645ad5c191f4dc110019ad978700747 size 665356
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module string check: "quarantine cap reached", "TX-schedule notify cadence retired",
  "reclaimed=%u qcount=%u", "u1t0_w=%u" each present in the .ko; B1 wrapper is inlined into
  hdtx_poll_user (cross-objdump disassembly check, see section 2).
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed in every block, all compiles -Werror
  clean), A68 KAT 28/28 including the A106c-fix B1 error-domain vectors and source guard
  (tools/stockparity_kat_a68.c sha b00e816c; the local suite compile line for A68 now also links
  $TREE/dp_txrx.c, no block added). Existing A106c source guard still green.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness; A106c touches no h2d/frame builder).
- Reclaim predicate semantics host C99 check (dp_txrx.c is device-free): valid/error ring cases PASS
  (B1: EARG/EFORMAT inputs -> negative -> no reclaim; distances 0/2/4/64 -> reclaim only if <= live).
- Patch 0077 amended in place (A106c base -> A106c-fix), forward/reverse both reproduced
  byte-identically through git apply --check/apply/-R:
  patches/0077-a106c-dp-quarantine-reclaim.patch sha
  e80ac8727f4d8e25a7a9e8819e7ae2f81e6505357517bc66b077c363548a4516, 15,531 B, 382 lines,
  27 hunks, 1 file (hi5622_data_tx.c), diffstat +168/-14.

## 5. Expected fire evidence (A106c)

data-tx row: free>0 while quarantined>0; after a recover, quarantined drops back to 0 and
reclaimed>=nq with qcount=0; dropped_quarantined=0; u1t0_w/u1t0_r move with the user-1 ring.
The cap dev_warn and failed=1 must NOT appear in a healthy fire. Class-5 side unchanged: frame_post
coalesced=0 timeout=0, h2d closed=0; if the lane still closes, the A106 decode decision tree applies
with the DP counters now separating "lane dead" from "pool ratchet".

## 6. Scope / untouched

hi5622_data_tx.c only (patch 0077). No module param added (110), no firmware/device writes, no
build/linux-kbuild/waves/ change, no git commit. KAT test source tools/stockparity_kat_a68.c gained the
A106c/A106c-fix source guards and the B1 error vectors (test file, not part of the driver patch); the
local suite script's A68 compile line links dp_txrx.c for those vectors. Evidence pin in
evidence/A106c-pins.txt.

## 7. Pins

module ffc47b03724d2341c54ab02e98eff3890b3b0d162a48f5e6b55b8efeb56da187 size 2183036 params 110
deploy 1a3b3463d948f4261fa0ccf6973f3563c645ad5c191f4dc110019ad978700747 size 665356
base hi5622_data_tx.c 0d0cd465c1315cad7adf8fe0562e59093b405e3e4f516900b950be4d5a97d611
new  hi5622_data_tx.c d533c65fdfd53f8824db7d0f1f27fb0155da29b7b0b02a3926be166d2e57df3e
patch 0077 e80ac8727f4d8e25a7a9e8819e7ae2f81e6505357517bc66b077c363548a4516 size 15531 lines 382 hunks 27 files 1
KAT_RC=0 (28/28 blocks; A68 28/28 incl. A106c + A106c-fix B1 guards/vectors; tools/stockparity_kat_a68.c sha b00e816c)
harness 55/55 PASS
