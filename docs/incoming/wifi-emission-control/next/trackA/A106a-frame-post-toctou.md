# A106a - frame-post commit-coalescing TOCTOU fix (host) - A106a-fix amended

STATUS: host-only; params 110; no new param; no firmware writes. Decode: build/audit/a106-class5-quarantine-decode.md sha eff31c8e (extracts 03/08); audit B1 read: build/audit/round379-a106b-verify.md.

## Audit B1 fix (A106a-fix)
Original 0075 compared core->mbox_publishes to pub_before AFTER mutex_unlock(&h->lock). The publish increments mbox_publishes in hcc_mbox_publish under h->lock, but 58 frame_post call sites run in independent contexts (mirror, A40/A102 kick, A106b auth-repost, ap-mlme posts): poster B could commit between A's unlock and compare, making A see pub_before+2 and falsely report COALESCED (-EIO/warn/bad). Fix: capture pub_after = core->mbox_publishes under the SAME h->lock immediately after hcc_core_sr_commit, and use the captured in-lock delta (pub_after != pub_before + 1) only after the unlock. All other A106a conditions unchanged (lane-closed -ENETDOWN, !mbox_pending wait, four-condition recheck, step-4 path, status line, KAT guard); A106b untouched.

## Changes (hi5622_frame_post.c only)
1. hi5622_frame_wait_ready: -ENETDOWN on h2d_lane_closed; ready condition !mbox_inflight && !mbox_pending && out0==0 && gap_ok.
2. Commit block: four-condition TOCTOU recheck before publishing (out0/inflight/pending/lane_closed) -> no publish, frames_bad++, warn, -ENETDOWN/-EBUSY.
3. Publish parity (A106a-fix): pub_before captured before hcc_core_sr_commit; pub_after captured under the same h->lock right after it; in-lock delta must be exactly +1 or coalesced++ (one-shot warn, -EIO).
4. Step-4: out0 + lane_closed -> warn + -ENETDOWN.
5. Status line prints coalesced=%d (timeout unchanged).
6. KAT A68 guard: four-condition recheck, publishes-delta check, lane-closed paths, coalesced field.

## Tests / pins
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110): module e25ac63980e493e73a57852f43fb4d858592575a2475ac9449c219b7b405cdcc size 2179772; deploy aea703816af9aa4d4efe4c956e7d12c598dcbf81264fd163ff1227e464685ca9 size 663948.
- KAT suite KAT_RC=0 (19/19 incl. A106a guard); host harness 55/55.
- Patch 0075 (amended, same file): 4903 B, 138 lines, 8 hunks, 1 file (hi5622_frame_post.c); sha eddebd1815290772ab893e9af788259ab2400a2b80be3789f374b65477bda4a2; forward/reverse identical + git apply --check OK.

## Expected fire evidence
frame_post coalesced=0 timeout=0; h2d closed=0; no false coalesced -EIO/warns under concurrent posters. A106b timing/backoff and A106c quarantine reclaim follow as separate packages. Decisive split: lane dies with coalesced=0 -> device-side (firmware mailbox consumer, next lane firmware announce decode); coalesced>0 -> host rule still wrong.

## Pins
module e25ac63980e493e73a57852f43fb4d858592575a2475ac9449c219b7b405cdcc size 2179772 params 110
deploy aea703816af9aa4d4efe4c956e7d12c598dcbf81264fd163ff1227e464685ca9 size 663948
patch 0075 eddebd1815290772ab893e9af788259ab2400a2b80be3789f374b65477bda4a2 4903 B lines 138 hunks 8 files 1