# A106c - DP slot-pool reclaim/cap/status/wire-fast + AUTHORIZED hook witness + second trigger (host; A106c-fix B1 + A106c-ii)

STATUS: host-only; params 110; no new module param; no firmware writes; no device access in this lane.
Read first: build/audit/a106-class5-quarantine-decode.md sha eff31c8e (extracts 05/06 data_tx pool anchors,
07 coupling, 08 A1-A5/B1-B6/C1-C3), A106a-frame-post-toctou.md sha 98d6cc3a (A106a-fix), A106b-apmlme-wire-wait.md
sha 5653c789, A106c verify build/audit/round380-a106c-verify.md sha 47be785a (NO-GO B1, fixed here), and the
round380-a106c attempt1 fire (build/linux-kbuild/waves/round380-a106c/: failed=1 from the 8-slot cap,
quarantined=8, dropped_quarantined=2, reclaimed=0; ap-mlme wire auth_repost=0/0). Base tree: A106a-fix+A106b
(module e25ac639 2,179,772 B / 110 params, patches 0075/0076). Change now: hi5622_data_tx.c +
hi5622_cfg80211_ops.c + hi5622_ap_mlme.c + hi5622_sta_ops.c (patch 0077).

## 1. A106c-ii changes (round380 fire)

A. Cap relax - hi5622_data_tx.c
1. HDTX_QUARANTINE_MAX = HDTX_POOL_DEPTH (16u) (:126; was 8u).  A slot is either used or
   quarantined, so d->quarantined + nq <= HDTX_POOL_DEPTH: with the bound equal to the pool depth the
   cap cannot trip in the normal wedged case (round380 tripped the old 8-slot cap while the firmware
   still owned the frames because the station binding record was missing).
2. Both quarantine sites keep the counted bound as a safety net and NO LONGER set d->failed:
   - site A (user-keyed, hdtx_poll_user recover): bound :1737-1751, marking :1760, d->quarantined += qn :1763;
   - site B (default lane, hdtx_poll_work recover): bound :1955-1969, marking :1976, += qn :1979.
   The overflow branch is unreachable by construction (comment says so explicitly); if it were ever hit,
   the excess is counted in dropped_quarantined and EVERY device-owned buffer is still marked quarantined
   (tracked, never handed out) - the lane is not failed.  The "quarantine bound exceeded ... keeping every
   buffer tracked" one-shot warn replaces the old "lane failed closed" warn.
3. free = POOL - in_flight - quarantined (:2450), reclaimed/qcount/dropped_quarantined counters, the
   validated hdtx_idx_count reclaim, wire-ready fail-fast and kick retire are unchanged (A106c/A106c-fix).

B. AUTHORIZED hook witness - hi5622_cfg80211_ops.c + hi5622_ap_mlme.c
4. Six read-only u32 counters, defined in hi5622_ap_mlme.c (:311-316) and incremented by the cfg80211
   .change_station hook / the second trigger (extern declarations in hi5622_cfg80211_ops.c and
   hi5622_sta_ops.c; no header change):
   change_calls (every call), change_auth (params->sta_flags_set & sta_flags_mask hold
   NL80211_STA_FLAG_AUTHORIZED), change_on (the hi5622_ap_mlme parameter is on), change_found
   (hsop_sta_find returned the station with an AID), hook_republish_calls (re-post requests made by
   the existing change_station hook), staflip_republish_calls (re-post requests made by the second
   trigger).
5. hi5622_cfg11_change_station (:404-440) increments calls/on/auth before any gate (a refused or
   skipped call is visible too), and found/republish at the point the A104 hook calls
   hi5622_ap_mlme_authorized_republish(c, mac, st->aid) (:435-439).  The ap-mlme wire row appends
   hook{change=%u auth=%u on=%u found=%u repost=%u staflip=%u} (:2519) - this separates "hostapd never
   called change_station", "no AUTHORIZED bit in set/mask", "ap_mlme off", "station/AID not found" and
   "re-post requested" in one line.

C. Second AUTHORIZED trigger - hi5622_sta_ops.c
6. hi5622_sta_ops_change (:329-382) snapshots s->authorized before hsop_sta_update (:353) and, on the
   0 -> 1 AUTHORIZED edge with s->aid set and hi5622_ap_mlme on, calls
   hi5622_ap_mlme_authorized_republish(c, mac, s->aid) after c->lock is released (:371-380),
   incrementing staflip_republish_calls.  The existing change_station hook is kept.  No duplicate posts:
   the edge test stops repeated change_station calls from re-arming, and the A104/A105 re-post's own
   one-shot (auth_repost_done per station) + pending coalescing de-dups the two call sites.

## 2. A106c changes (unchanged content, updated line anchors; patch 0077)

A. Bookkeeping: struct hdtx_bucket (:245) + u8 qcount (:249, quarantined slots of the bucket) + u32
   last_wptr (:252, real user-ring wptr witness); struct hi5622_data_tx (:276) + reclaimed (:311),
   dropped_quarantined (:312), kick_starved (:313) next to d->quarantined; d->quarantined stays the sum
   of both buckets' qcount; recover logs the actually-quarantined count.
B. Status: free = POOL - in_flight - quarantined clamped >= 0 (:2450); tx row appends
   reclaimed qcount dropped_quarantined u1t0_w u1t0_r (:2464); a34 kick row appends starved (:2506).
C. Wire-ready fail-fast: hdtx_wire_ready (:2062) false on core->h2d_lane_closed; hdtx_wait_wire_ready
   (:2076) -ENETDOWN every loop iteration; hdtx_kick_work (:2092, lane block :2105-2118) retires the
   mode-1 notify cadence on a closed lane (kick_starved += notify_pending; pending=0; phase=3; one-shot
   warn; no 20 ms spin).
D. Proof-based reclaim (ONLY un-quarantine path): hdtx_idx_count(w, r) (:486-522, fn :495) validates the
   packed producer/consumer domain first (idx >= depth; same-phase consumer overtake; different-phase
   distance>depth -> -ERANGE) and then requires the helper return inside [0, depth] -> any
   dp_txrx_idx_count() error must become negative (A106c-fix B1: the helper returns POSITIVE EARG=2 /
   EFORMAT=4, colliding with valid distances 2/4; no value comparison is used).  hdtx_reclaim_bucket
   (:524) fails closed on pending < 0 or pending > bk->count, else clears every quarantined flag of the
   bucket (:546), n = bk->qcount, qcount=0, d->quarantined -= n (:551), d->reclaimed += n (:552).
   One call site (:1698) in the hdtx_poll_user bucket loop with the (w, r) already returned by
   hi5622_dp_tx_data_poll_user; buckets polled when count||qcount (:1631); rearm while quarantined > 0
   (:1812).  No other code writes slot->quarantined (KAT guard: exactly one).

## 3. The reclaim proof + the B1 error domain (short)

[V] Quarantined slots of a bucket are all OLDER than its live FIFO (the recover event emptied the FIFO
and every later post is newer); the device consumes a ring in order, so if the validated un-consumed
count <= bk->count no quarantined frame can still be device-owned -> clearing flags cannot race DMA.
[V] A106c-fix B1: only a non-negative hdtx_idx_count() result is a distance; every dp_txrx_idx_count()
error input (idx>=64, same-phase overtake, diff-phase distance>64; EARG only via bad depth) is rejected
as negative before/after the call, so pending < 0 in the reclaim gate means "count error" and keeps the
slots quarantined.  The frozen .ko has the wrapper inlined into hdtx_poll_user (cross objdump: tst
0x7fc0, phase/index compare, cmp #64, cmp bk->count, both failures branch past the flag clear).

## 4. Deciders for the next fire (no new module param)

| decider | source row | A106c-ii pass | if it fails |
| --- | --- | --- | --- |
| failed | data_tx header row | 0 (the cap can no longer fail the lane) | cap/bound branch still failing the lane |
| free | data_tx header row | 16 - in_flight - quarantined (never 16 while quarantined>0) | status math wrong |
| quarantined/qcount/reclaimed | data_tx tx row | quarantined <= 16, qcount tracks the buckets, reclaimed >= nq after the device consumes | reclaim proof not firing |
| dropped_quarantined | data_tx tx row | 0 (bound == pool depth cannot trip) | bound logic wrong |
| u1t0_w/u1t0_r | data_tx tx row | real user-1 wptr/rptr | user ring not polled |
| hook change/auth/on/found | ap-mlme wire row | change>0 and auth>0 and on>0 and found>0 after hostapd authorizes | read which counter is 0 |
| hook repost/staflip + auth_repost attempts/ok/mask | ap-mlme wire row | repost>0 or staflip>0 -> auth_repost attempts 1..6, ok=1, mask=0x7 | hook fired but re-post failed (read last_err) |
| fw-submit S+0x190 | data_tx fw-submit row | nonzero station record after AUTHORIZED | firmware binding missing |
| frame_post coalesced / h2d closed | cfg80211/hcc status | 0 / 0 | unchanged lane rules |

## 5. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module d9ae3bef4f01aab710d48c3df06f97b13cbaf255af6a28c46a58c1d128e96076 size 2184976
  deploy 0a2b1600269969fb39f1890ca6db9a7ea5c2b4079f7176b5c72c84853685aee3 size 666104
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: the hook row "hook{change=%u auth=%u on=%u found=%u repost=%u staflip=%u}" and the
  cap "quarantine bound exceeded" string are present; the 6 witness globals are in .symtab.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, all compiles -Werror clean), A68 KAT
  30/30 incl. the A106c-fix B1 vectors and the new A106c-ii guards (cap relax: pool-depth bound + no
  d->failed assignment; hook witness + second-trigger source guard; single un-quarantine path).
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0077 amended in place, now 4 files (A106c + A106c-fix + A106c-ii): base = A106b tree state
  (data_tx 0d0cd465; the other three files' A106b state saved before editing), forward/reverse both
  reproduced byte-identically through git apply --check/apply/-R:
  patches/0077-a106c-dp-quarantine-reclaim.patch sha
  6e553e908185fddedbc4a61b4dde0864bcae68b910c1450b874161d897675df2, 21,746 B, 518 lines, 37 hunks,
  4 files (hi5622_data_tx.c, hi5622_ap_mlme.c, hi5622_cfg80211_ops.c, hi5622_sta_ops.c),
  diffstat +225/-15.

## 6. Expected fire evidence (A106c-ii)

data-tx header row failed=0 even in the wedged case; quarantined <= pool; dropped_quarantined=0;
qcount follows the buckets; reclaimed fires once the device rptr proves consumption (in the wedged
case reclaimed may stay 0 - correct, the frames are not complete).  ap-mlme wire row:
hook{change>0 auth>0 on>0 found>0} once hostapd authorizes, then repost/staflip>0 and
auth_repost attempts 1..6/ok=1/mask=0x7; the data-tx fw-submit row should show S+0x190 nonzero after
AUTHORIZED and the box pings should then pass the peer gate.  Class-5: frame_post coalesced=0
timeout=0, h2d closed=0.

## 7. Scope / untouched

Driver files: hi5622_data_tx.c (A106c + A106c-fix + A106c-ii cap relax), hi5622_cfg80211_ops.c,
hi5622_ap_mlme.c, hi5622_sta_ops.c (A106c-ii A/B/C).  patch 0077 covers all four.  No module param
added (110), no firmware/device writes, no build/linux-kbuild/waves/ change, no git commit.  KAT test
source tools/stockparity_kat_a68.c gained the A106c/A106c-fix/A106c-ii guards and B1 vectors; the local
suite script's A68 compile line links $TREE/dp_txrx.c for the vectors.  Evidence pin in
evidence/A106c-pins.txt.

## 8. Pins

module d9ae3bef4f01aab710d48c3df06f97b13cbaf255af6a28c46a58c1d128e96076 size 2184976 params 110
deploy 0a2b1600269969fb39f1890ca6db9a7ea5c2b4079f7176b5c72c84853685aee3 size 666104
base hi5622_data_tx.c 0d0cd465c1315cad7adf8fe0562e59093b405e3e4f516900b950be4d5a97d611
new  hi5622_data_tx.c f8a802e0a11f853fcf0eb712cd68c10b7e9ce84e73fec2723f638d22a9f2f988
new  hi5622_ap_mlme.c afcc4618e6a5c3cc5d9e23bafcbcb4e12d35caafd396f9f04fa504f4c0fdaed7
new  hi5622_cfg80211_ops.c 84f83d83b472dd7cc258eceb9315fcc2b173928fcadd8c3a5787c817a4b39715
new  hi5622_sta_ops.c d6809d238c812eb0a53a7da547aab81f33e24f1905b6c7a00407c80c5c09d1f1
patch 0077 6e553e908185fddedbc4a61b4dde0864bcae68b910c1450b874161d897675df2 size 21746 lines 518 hunks 37 files 4
KAT_RC=0 (28/28 blocks; A68 30/30 incl. A106c-fix B1 + A106c-ii guards; tools/stockparity_kat_a68.c sha aedae768ff92d3f193d4fa3252d58667fec9a3738f2c719d3fcc38a8cd99b0ca)
harness 55/55 PASS
