# A71 - unicast-protected mirror witness

STATUS: host-only, witness-only (no behavior/gate change), params 110, firmware untouched.

## Fields
hdtx_mirror: uni_prot_posts, uni_prot_with_user, uni_prot_no_user, mcast_prot_posts, last_uni_user, last_uni_protect, last_uni_len, last_uni_fc, last_uni_hdr[40], last_uni_valid. Populated at each successful mirror post (built MPDU): unicast+protected counters and last snapshot; multicast+protected counter; last_hdr now populated on the data_tx_ccmp=0 path too.

## Row
tx-witness direct-eapol: ... user=%u mic=8 uni_prot=%u uni_user=%u uni_nouser=%u mcast_prot=%u last_uni_user=%u last_uni_prot=%u last_uni_fc=0x%04x last_uni_len=%u last_uni_hdr=<40B hex> ...

## Expected fire evidence (round338)
A71 row: direct-eapol ... uni_prot>=1 uni_user>=1 uni_nouser=0 last_uni_user=1 last_uni_prot=1 last_uni_fc=0x4208 last_uni_len=116 last_uni_hdr=08 42 ... (plaintext protected to client) for the box->client ICMP during the pings; if uni_prot=0 the ping frames are not reaching the mirror/protected path.

## Verification
Two clean builds identical, ALL GATES PASS, params 110; KATs through A68 16/16 (unchanged behavior), harness 55/55; patch 0059 forward/reverse identical + git apply --check OK.
