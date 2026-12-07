# A74b - mirror FIFO locking + depth 16 + N1 UAF fix

STATUS: host-only, mirror pacing/synchronization only; params 110; ntm!=2/ctl!=0 byte-identical; data path/keys/firmware untouched.

## Locking/barriers
Producer hdtx_send: spin_lock_irqsave(&d->lock) around the claim/copy/head-publish/fifo_max/pending update; schedule_work() outside the lock. Consumer hdtx_eapol_mirror_workfn: per iteration spin_lock_irqsave, copy tail entry bytes+len/protected/user into local vars, advance tail modulo HDTX_MIRROR_FIFO_DEPTH, spin_unlock_irqrestore; then hdtx_mirror_post_one() outside the lock. spin_lock_irqsave/spin_unlock_irqrestore order entry bytes before head/tail visibility (acquire/release on Cortex-A9), so no stale/partial MPDU and no double-claimed slot.

## Depth / N1
HDTX_MIRROR_FIFO_DEPTH 16 (one slot reserved by the full test => usable >=8; the drain loop is bounded to 8 per run and reschedules). N1: hdtx_mirror_post_one builds a local 40-byte snapshot of the constructed MPDU right after the ccmp/plaintext frame is chosen and before any kfree_sensitive; last_hdr/last_uni_hdr/last_uni_fc read from that snapshot (no UAF on the ccmp=1 path).

## Expected fire evidence (round341)
During an 8-frame broadcast burst: direct-eapol ... mirror_fifo_max>=2 dropped_mirror_full=0; mcast_prot counts all broadcast posts; once a unicast AP->client frame exists: uni_prot>=1 uni_user=1 last_uni_user=1 last_uni_prot=1 last_uni_fc=0x4208 last_uni_len=116 last_uni_hdr=08 42 ...; monitor fromds_client_prot>=1; client ping replies.

## Verification
Two clean builds identical, ALL GATES PASS, params 110; KATs through A68 16/16 (A67 FIFO/lock/N1 guards updated); harness 55/55; patch 0061 forward/reverse identical + git apply --check OK; default-off byte-identical.
