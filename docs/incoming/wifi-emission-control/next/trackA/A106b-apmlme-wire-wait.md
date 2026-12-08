# A106b - ap_mlme AUTHORIZED re-post: A106a-condition wire wait, bounded backoff, posted_mask

STATUS: host-only; params 110; no new param; no firmware writes. A106a (frame_post TOCTOU) unchanged.

## Changes (hi5622_ap_mlme.c only)
1. hap_wire_ready now also requires !core->mbox_pending and !core->h2d_lane_closed (same condition family as A106a frame_post wait); hap_wait_wire_ready returns -ENETDOWN immediately on lane_closed and waits 100 x 10 ms (HZ-honest) instead of 40 x 5 ms.
2. Workfn: first attempt scheduled at +200 ms; at most 6 attempts; backoff 200/400/800 ms (capped) + 0..50 ms jitter via get_random_u32()%51; on -ENETDOWN stop immediately (record auth_repost_lane_closed/last_err, no retries); counters attempts/ok/fail/last_aid and dev_info OK after N kept.
3. posted_mask (bit0 user_add g0/id7, bit1 0x07D2 ASSOC, bit2 0x07D2 FT): retries only attempt missing bits, never re-post a committed subframe; wire row prints mask=0x%x lane_closed=%u; reset in ap_down.
4. Locking: hap.lock only for state copy/flags - the wire wait and the three posts run without hap.lock (builders do not take it); one-shot semantics unchanged.

## Pins
module 0c79507692f427fe5094fdd35ebc00ee46b6dcc0ae0e77493c3a82ec9a921550 size 2179728 params 110
deploy 5117ef7de5513b03736c2a64b587ffa31345f0f5713f4e90ad22714ed3c1e2f5 size 663940
patch 0076 aff6946ed519bf7a318eaaabe51232486cb340b16c6c7af57926c66e99adac55 6020 B lines 186 hunks 9 files 1 (hi5622_ap_mlme.c)
KAT_RC=0 (19/19); harness 55/55; two builds byte-identical; CC warnings 0

## Expected fire evidence
frame_post coalesced=0 timeout=0 and h2d closed=0 (A106a); auth_repost attempts small (<=6) with ok>=1 and posted_mask=0x7, or lane_closed=1 if device-side; then A106c (DP quarantine reclaim) next.

## Note
A106b does not add a KAT source guard this round (A106a guard + full suite remain green); harness 55/55 unchanged.