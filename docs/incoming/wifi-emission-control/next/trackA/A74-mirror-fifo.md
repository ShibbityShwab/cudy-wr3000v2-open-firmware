# A74 - mirror FIFO depth 8 (bursts fully posted)

STATUS: host-only, mirror pacing only; params stay 110; ntm!=2/ctl!=0 unchanged; data-path post unchanged; firmware untouched.

## Design
The one-pending mirror slot became a depth-8 ring FIFO: entry {mpdu[HDTX_MPDU_MAX], len, protected, user}. hdtx_send enqueues when room (updates hdtx_mirror.fifo_max high-water), schedules eapol_mirror_work; when full it increments hdtx_mirror.dropped_mirror_full and never overwrites unposted entries. hdtx_eapol_mirror_workfn drains up to 8 entries per run into the existing scratch fields and calls hdtx_mirror_post_one() (old work body: FNV dedup, A70 user selection, A68c/A69 CCMP mic=8, A71 stats/last_uni witness) per entry, rescheduling if entries remain. New single-signature getter hi5622_data_tx_mirror_extras(fifo_max, dropped_full). No key/firmware changes.

## Row
tx-witness direct-eapol: ... (all A71 fields unchanged) ... mirror_fifo_max=%u dropped_mirror_full=%u

## Expected fire evidence (round340)
During the broadcast-ARP burst: direct-eapol ... mirror_fifo_max>=2 dropped_mirror_full=0 (burst fully posted); mcast_prot counts all broadcast posts; once a unicast AP->client frame exists: uni_prot>=1 uni_user=1 last_uni_user=1 last_uni_prot=1 last_uni_fc=0x4208 last_uni_len=116 last_uni_hdr=08 42 ...; client ping replies if the user-id lever works.

## Verification
Two clean builds identical, ALL GATES PASS, params 110; KATs through A68 16/16; harness 55/55; patch 0060 forward/reverse identical + git apply --check OK; default-off byte-identical.
