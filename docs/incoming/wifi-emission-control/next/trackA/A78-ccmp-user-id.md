# A78 - ccmp=1 mirror uses the STA firmware user id

STATUS: host-only, one-line behavior change (+KAT/report); params 110; ntm!=2/ctl!=0 byte-identical; firmware untouched.

## Change
hi5622_data_tx.c hdtx_mirror_post_one: p.user_id = d->eapol_mirror_user (was 0u when data_tx_ccmp==1). Unicast gets the bound STA user in BOTH modes so the SMAC keeps the Protected bit and transmits the already-encrypted A68c/A69 bytes as-is; multicast keeps user 0 (0x0FFF). Fail-closed ccmp builder, snapshots, FIFO, dedup, A70 plaintext path unchanged.

## Expected air evidence (round344)
DATA_TX_CCMP=1: unicast CCMP frame len 98 (24 hdr + 8 CCMP hdr + 50 payload + 8 MIC + 8? per class-5 len+? verify: A69 builder out_len = mpdu_len+16; ICMP plaintext 82 -> 98) with FC 0x4208 (Protected SET), CCMP ExtIV bit set, keyid 0; monitor fromds_client_prot>=1; client should now decrypt and reply to ping. If the SMAC double-encrypts, the air length would be 114 (98+16) and FC still 0x4208 - that is the failure signature to watch.

## How to distinguish
len 98 + extiv=1 -> host bytes transmitted as-is (success path); len 114 -> SMAC re-encrypted (revert to user 0 and reconcile with firmware key context); len 98 but FC 0x0208 -> Protected bit still cleared (user id not picked up for the ccmp path).

## Verification
Two clean builds identical, ALL GATES PASS, params 110; KATs through A68 17/17 (A70/A78 user-id guard updated); harness 55/55; patch 0063 forward/reverse identical + git apply --check OK; default-off byte-identical.
