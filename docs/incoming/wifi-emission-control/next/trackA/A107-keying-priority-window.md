# A107 - H2D priority (quiet) window for the AUTHORIZED station-keying family (host)

STATUS: host-only; params 110; no new module param; no firmware writes; no device access in this lane.
Read first: round380-a106c attempt4 fire (build/linux-kbuild/waves/round380-a106c/fire.log +
a28/dmesg.txt, a28/h2d_status.txt, a28/cfg80211_status.txt; VALID A33 PASS-FULL), A106c decode
build/audit/a106-class5-quarantine-decode.md sha eff31c8e, A106a/A106b/A106c reports, A106c-ii patch 0077
sha 6e553e90. Base tree: A106c-ii module d9ae3bef 2,184,976 B / 110 params. Change: patch 0078 over
hi5622_driver.h, hi5622_ap_mlme.c, hi5622_data_tx.c, hi5622_keepalive.c.

## 1. Fire facts that motivated A107 (round380-a106c attempt4)

[V] The A106c-ii AUTHORIZED hook works: ap-mlme wire hook{change=3 auth=1 on=3 found=1 repost=1
staflip=1} - hostapd delivers AUTHORIZED, the station is found, both triggers call, one-shot de-dup.
But the keying sequence lost the H2D announce slot: user_add (g0/id7) was posted and its announce read
as consumed at t=95.09 s (dmesg:80), then at t=96.01 s a frame post found "wire not ready within 200 ms
(core_inflight=0x8 pending=0x0 out[0]=0x00000008 gap_ok=1)" (dmesg:103); the mirror data_eapol_direct
was REFUSED at 96.04 (dmesg:105), keepalive REFUSED at 96.13 (dmesg:106), and the next keying subframe
asoc_syn failed fast -100 at 96.14 (dmesg:107) -> h2d[pub=92 done=91 coal=0 to=1 closed=1]
(h2d_status.txt), auth_repost=2/0 fail=1 lane_closed=1 last_err=-100 mask=0x1. A106a is confirmed
(coal=0): the closure is a genuine device announce-consumption stall, but non-essential H2D posters
(mirror EAPOL, keepalive, probe responses) were competing for the single announce slot in the same
window and won it between the keying subframes.
[V] DP pool at that point: posts=19 completed=3 timeouts=8 recovered=8 quarantined=16 free=0
reclaimed=0 qcount=16 dropped_quarantined=0 failed=0 u1t0 w=13 r=3 - the device never consumes because
there is no station record/TX context yet; the A107 fix targets the H2D ordering, not the pool.

## 2. A107 changes (patch 0078; line anchors are the new tree)

A. Priority-window state - hi5622_driver.h
1. struct hi5622_pci gains: atomic_t h2d_priority (:105; 0 = window off, 1 = held), unsigned long
   h2d_priority_j (entry jiffies), u32 h2d_priority_entries  (window open count), u32 h2d_priority_long
   (leaves observed > 300 ms) and the skip counters u32 prio_skipped_mirror / prio_skipped_keepalive /
   prio_skipped_probe (:105-111).
2. Helper prototypes (:122-124, implemented in hi5622_ap_mlme.c):
   hi5622_h2d_priority_enter(ctx, reason), hi5622_h2d_priority_leave(ctx),
   hi5622_h2d_priority_active(ctx).  Only the AUTHORIZED re-post workfn enters/leaves; every other H2D
   poster tests active() and defers with a counted skip.

B. Window semantics - hi5622_ap_mlme.c
3. enter (:654): entries++, stamp jiffies, atomic_set(1); one-shot dev_info on the first entry
   ("H2D priority window opened (ap-mlme-auth-repost) - non-essential H2D posts are deferred ...").
4. leave (:667): atomic_xchg(0); if it was held, a hold > HAP_PRIO_LONG_MS (300 ms, :652) increments
   h2d_priority_long and logs a one-shot dev_info; double-leave/ap_down release is a no-op.
5. active (:684): true only while held AND less than HAP_PRIO_MAX_MS (500 ms, :651) since entry - the
   window hard-expires after ~half a second even if the owner stalls, so suppression can never last
   longer than that (leave still counts/logs the long hold).  No lock is taken on the read path.

C. Non-essential posters deferred with counted skips
6. EAPOL class-5 mirror (hi5622_data_tx.c hdtx_mirror_post_one, :1022-1031): while active() the mirror
   post is skipped (ctx->prio_skipped_mirror++), the pending copy dropped (hdtx_mirror.reason = 6 =
   deferred by the A107 window); the data path/ring/TXQ posts are not touched (the mirror is a
   diagnostic class-5 duplicate only).
7. Keepalive (hi5622_keepalive.c hi5622_keepalive_fn, :57-65): while active() the periodic keep-alive
   post is skipped (prio_skipped_keepalive++), the cadence is kept by re-scheduling.
8. AP-MLME probe responses (hi5622_ap_mlme.c hap_handle_probe_req, :1445-1451): while active() the
   probe response is skipped (prio_skipped_probe++) - the client retries the probe.
9. Essential posts are never suppressed (no checks are added on their paths): cfg 0x320/0x321/0x322,
   txq_sync, the station-keying family itself (g0/id7 user_add + the two 0x07D2 asoc_syn) and the
   g0/id22 DP fetch notify.  A106a frame_post commit rules, mirror wire content, protect/peer logic,
   cfg posts, notify cadence and the DP pool/reclaim are unchanged.

D. AUTHORIZED re-post sequencing - hap_auth_repost_workfn (hi5622_ap_mlme.c)
10. The A106b +200 ms first-attempt delay is dropped to 0 (:849-852): post at the AUTHORIZED edge while
    the wire is healthy.  <=6 attempts, 200/400/800 ms + 0..50 ms jitter backoff, posted_mask and the
    lane_closed fail-fast are kept.
11. A107: the first hap_wait_wire_ready() (A106a conditions: no mbox_inflight/mbox_pending, out[0]==0,
    !h2d_lane_closed, 100 x 10 ms) stays OUTSIDE the window because that wait may take up to 1 s; when
    ready, the window is entered, the three missing subframes are posted back-to-back by
    hap_auth_repost_subframes (:701-731, workfn :763-771) and the window is left on every path.
12. Each subframe is preceded by its own hap_wait_wire_ready() and hi5622_frame_post() itself blocks
    until its announce is consumed before returning (frame_post.c step 4: reads out[0] after the
    commit and polls up to 200 x 5 ms, returning -ETIMEDOUT/-ENETDOWN if it never clears), so the next
    subframe always starts from a consumed announce.  A mid-sequence -ENETDOWN takes the existing
    lane-closed fail-fast path (auth_repost_lane_closed=1, fail++, pending=0, one warning).
13. Window release in all paths: success, failure (backoff), mid-sequence lane close, and
    hi5622_ap_mlme_ap_down() force-releases it after cancel_delayed_work_sync (:2504).

E. Diagnostics
14. ap-mlme wire row appends prio=0x%x entries=%u long=%u skip{mirror=%u ka=%u probe=%u} (:2606,
    args :2626-2631), so the next fire shows whether the window was held and what it deferred.
15. data-tx tx row appends prio_skip_mirror=%u (:2473).

## 3. Deciders for the next fire

| decider | source row | A107 pass | if it fails |
| --- | --- | --- | --- |
| hook repost/staflip | ap-mlme wire row | repost=1 staflip=1 (as in round380) | hook delivery changed |
| auth_repost attempts/ok/fail/mask/lane_closed | ap-mlme wire row | mask=0x7, ok>=1, fail=0, lane_closed=0 | read last_err (device stall during window => next lever D2H/announce decode) |
| prio window | ap-mlme wire row | entries>=1, prio=0x0 at read time, long=0 | window not held/never left |
| skip counters | ap-mlme wire row + data-tx tx row | mirror/ka/probe skips > 0 if those posters fired inside the window; 0 is fine if none fired | suppression sites broken |
| h2d closed/to | h2d_status.txt | closed=0 to=0, out[0]=0 | announce consumer stalled at that moment (device-side) |
| fw-submit station record | data-tx fw-submit row | station_rec0 S+0x190 nonzero after AUTHORIZED | firmware binding missing -> data plane |
| data plane | A93/A95/D2H rows | FromDS Protected CCMP on air, client link RX rises, ping both ways | next lane (data-plane/AUTHORIZED ordering) |

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module cdb1c9adf754359774ae2b96464e04971e92ee710732f4a32b774f00f957e31b size 2192112
  deploy 7de12c7cea33b5f33e47940e5278463e7a419fa9546871b8429cb268fc71ca7e size 668456
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: hi5622_h2d_priority_enter/leave/active symbols present; the window-open log,
  the prio wire-row fields and the data-tx prio_skip_mirror field strings are in the .ko.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 31/31 incl. the
  new A107 guard (window state + helper prototypes, enter/leave definition counts, one enter call and
  two leave calls = workfn + ap_down, subframe helper, delay 0, probe/keepalive/mirror skip sites,
  prio wire-row format).  Existing A106a/A106c/B1 guards intact.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness; frame_post rules untouched).
- Patch 0078 check: new file (base = A106c-ii tree state), forward/reverse both reproduced
  byte-identically through git apply --check/apply/-R:
  patches/0078-a107-keying-priority-window.patch sha
  a67656afcd6c134fad8a4787a85c579eac7c1692a08aa99f7ada6a2ac1640778, 11,709 B, 285 lines,
  14 hunks, 4 files (hi5622_driver.h, hi5622_ap_mlme.c, hi5622_data_tx.c, hi5622_keepalive.c),
  diffstat +155/-19.

## 5. Expected fire evidence (A107)

ap-mlme wire: hook{change>=1 auth>=1 on>=1 found>=1 repost=1 staflip=1} then auth_repost mask=0x7
ok>=1 fail=0 lane_closed=0; prio window entries>=1, long=0, skip counters showing the deferred mirror/
keepalive/probe posts; h2d closed=0 to=0 out[0]=0x0; then the data-tx fw-submit row station_rec0
S+0x190 nonzero and the data plane (FromDS Protected CCMP, client link RX rise, ping both ways).
If the lane still closes during the held window, the announce-consumption stall is device-side at that
moment (A106a coal=0 confirmed) and the next lever is the D2H-stall / announce-consumer decode.

## 6. Scope / untouched

Patch 0078 touches hi5622_driver.h (window state + helper prototypes), hi5622_ap_mlme.c (window
enter/leave/active + re-post sequencing + probe skip + wire row), hi5622_data_tx.c (mirror skip +
counter) and hi5622_keepalive.c (keepalive skip).  No new module parameter (110), no firmware/device
writes, no build/linux-kbuild/waves/ change, no git commit; A106a frame_post commit rules, cfg posts,
notify cadence, mirror wire content, protect/peer logic and the DP pool/reclaim are unchanged.  KAT test
source tools/stockparity_kat_a68.c gained the A107 guard.  Evidence pin in evidence/A107-pins.txt.

## 7. Pins

module cdb1c9adf754359774ae2b96464e04971e92ee710732f4a32b774f00f957e31b size 2192112 params 110
deploy 7de12c7cea33b5f33e47940e5278463e7a419fa9546871b8429cb268fc71ca7e size 668456
base hi5622_data_tx.c f8a802e0a11f853fcf0eb712cd68c10b7e9ce84e73fec2723f638d22a9f2f988
base hi5622_ap_mlme.c afcc4618e6a5c3cc5d9e23bafcbcb4e12d35caafd396f9f04fa504f4c0fdaed7
base hi5622_driver.h 2ca446343a0578d809b127c94f8ce132a38cd7d2aa70f4d0ddf9cb0c6a9848d6
base hi5622_keepalive.c 2025501f725295347a47f638bdf6a5b00228237876535deaeb527d2e8e9d7107
new  hi5622_data_tx.c 8e5dcadae64c5f72a023759bf0a0f1b79533a4d2a63f080e50ad6a6cca87f23f
new  hi5622_ap_mlme.c a7072e05c346232a8cea0ae5ff127a4a51abc779c3556d9a638b64fb0d2bbc08
new  hi5622_driver.h df50978d9996d7d2142bc8e77344584d86a5071d57fda1b9f831443f9af92f20
new  hi5622_keepalive.c bc33757c45c3f67c8e03eb87480f616604c247c33ff865b8d36b366dc26386f3
patch 0078 a67656afcd6c134fad8a4787a85c579eac7c1692a08aa99f7ada6a2ac1640778 size 11709 lines 285 hunks 14 files 4
KAT_RC=0 (28/28 blocks; A68 31/31 incl. A107 guard; tools/stockparity_kat_a68.c sha 297e3cd892cb5ae472e62b37fec98bf8ecb086372d0ea9cda9e2671906b3d924)
harness 55/55 PASS
