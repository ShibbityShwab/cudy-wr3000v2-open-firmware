# A75 - mirror enqueue/post diagnostics (witness only)

STATUS: host-only, read-only instrumentation; params 110; no behavior/gate/default change; keys/firmware untouched.

## Fields (struct hdtx_mirror_diag, single getter hi5622_data_tx_mirror_diag)
enq_uni_prot, enq_mcast_prot, enq_unprot (incremented on successful FIFO enqueue by class, under the existing ring spinlock); post_ok, build_fail, frame_post_fail, fail_first_rc, fail_stage (1=build, 2=frame_post, 3=other; updated in hdtx_mirror_post_one, which runs single-instance on the mirror workqueue - no concurrency, documented); last_enq_user, last_enq_prot, last_enq_len, last_enq_hdr[40], last_enq_valid (snapshot at enqueue time, before the MPDU leaves the TX context); N1 rule respected: the post-time witness snapshot stays before any free.

## Row (appended to tx-witness direct-eapol)
enq_uni=%u enq_mcast=%u enq_unprot=%u post_ok=%u build_fail=%u post_fail=%u fail_rc=%d fail_stage=%s last_enq_user=%u last_enq_prot=%u last_enq_len=%u last_enq_hdr=<40B hex> (all prior A71/A74/A74b fields kept).

## Decision rule
enq_uni>0 and (build_fail>0 or post_fail>0) -> the unicast frames reach the mirror FIFO but the per-entry build/frame_post fails (read fail_rc/fail_stage). enq_uni=0 -> unicast protected frames never reach the mirror capture (capture gate/context). post_ok>0 for unicast plus enq_uni>0 -> the mirror posts them; then the remaining question is the A70 user/CCMP wire context.

## Verification
Two clean builds identical, ALL GATES PASS, params 110; KATs through A68 16/16 + A75 source guards (KAT_RC=0); harness 55/55; patch 0062 forward/reverse identical + git apply --check OK; default-off byte-identical.
