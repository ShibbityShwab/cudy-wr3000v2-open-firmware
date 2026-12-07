# A60 - mirror REAL hostapd EAPOL frames through the class-5 direct path (route to PASS-FULL)

STATUS: host-only, not fired. The only behavior addition: with data_tx_notify_mode==2 && mgmt_ctl_parity==0, every REAL unprotected EAPOL-Key msg1/msg3 that the data-TX path posts is ALSO mirrored through the class-5 mgmt direct path (same MPDU bytes). Default ntm=1 -> byte-identical, no mirror. params 109, no new param, no firmware change.

## 1. Why
The A59b direct-path experiment achieved PASS-STEP: the client's supplicant received our 131-B EAPOL-Key msg1 over the air (log: `WPA: RX EAPOL-Key - hexdump(len=99): 02 03 00 5f 02 00 8a 00 10 ... 01`) and sent msg2 (`WPA: Sending EAPOL-Key 2/4`). The class-5 direct path carries data-type EAPOL frames. The remaining step is to get the REAL hostapd msg1 (correct ANonce) and msg3 to the client the same way so the 4-way completes.

## 2. Mirror point
In hi5622_data_tx.c hdtx_send(), after hdtx_build_data_mpdu() succeeds and before the MSDU ring post: when ntm==2, ctl_parity==0, the frame is unprotected EAPOL msg1/msg3 and no mirror is pending, the SAME MPDU bytes are copied into the data_tx struct and a work item is scheduled (ndo_start_xmit is atomic; hi5622_frame_post is sleepable). The work builds the g0-id6 wire with himg_build_hcc_mgmt_tx_data() (DATA type gate) and posts hi5622_frame_post(ctx, wire, len, "data_eapol_direct", NULL). The original data-path post is unchanged, so completions continue.

## 3. Dedup and one-shot
FNV-1a hash of (len, bytes) checked against a 4-entry ring with a 40 ms jiffies window: a hostapd retry with the same frame within 40 ms is skipped (dup counter), a new frame (new replay/ANonce) is mirrored. At most one pending mirror at a time; no retries.

## 4. Retirements
The A59 synthetic zero-nonce one-shot msg1 is RETIRED (hap_post_direct_eapol now returns immediately; the A59b experiment proved the path, and its zero ANonce confuses the 4-way). The `tx-witness direct-eapol:` row now reports the mirror: `state=mirrored|skipped|none mirrored=<n> last_len=<n> last_dst=<STA> reason=<n>` (reason 0 ok, 2 dedup, 3 post-failed, 4 hdr-failed). The corrected class-5 sampler, desc-raw, txq2 all-samples, ctx-init and all other rows are unchanged.

## 5. Expected sequence (round325 acceptance)
hostapd posts msg1 through the data path -> data path post unchanged + mirror posted via class-5 direct -> client receives real msg1 (ANonce) -> client sends msg2 -> hostapd validates and posts msg3 -> mirror posts msg3 -> client sends msg4 -> `CTRL-EVENT-CONNECTED` / client connected=1 (PASS-FULL).
Expected rows: `tx-witness direct-eapol: state=mirrored mirrored>=1 last_len=131 last_dst=<STA> reason=0`; `tx-witness desc-mgmt: captured=1 ... class=5 ...` (path still healthy); `tx-witness desc-raw/txq2/ctx-init` unchanged.

## 6. Deciders
- PASS-FULL: client supplicant `CTRL-EVENT-CONNECTED` / connected=1 and the 4-way completes (msg1/msg2/msg3/msg4 in the client log; msg2/msg4 RX on the AP side).
- PASS-STEP retained: msg2 arrives (client RX msg1) but no completion.
- FAIL variants: (i) msg2 arrives but hostapd rejects MIC/key info -> diagnostic rows: direct-eapol mirror count/len, client log key-info; (ii) msg3 not mirrored (mirror count stays 1) -> check the msg3 data-path post/gate; (iii) client ignores the mirrored msg1 (no msg2) while A59b's synthetic msg1 worked -> the difference is the real ANonce/seq (compare mirrored last_len and the client hexdump).

## 7. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module f6a7a9a38504dbe96f64a2dc219188be8438f7d874f89384ecd964b8d3e91ae2 (2,099,348 B); strip-debug deploy 93c0b0427b6cb34c36db25be62aa319932c4ac5d7e9a4aef03ead2f85588aa1a (642,656 B).
- KATs 116/116 .. A59 26/26 + new A60 13/13 (mirror wire bytes == data-path MPDU for msg1/msg3, dedup rejects duplicate within 40 ms / accepts after and for a new frame, gates/one-shot retirement/no-write source guards); host harness 55/55; A55c guard PASS.
- Patch 0046: 8,901 B, 275 lines, 10 hunks, 5 files; forward/reverse identical; git apply --check OK.

## 8. Fire plan (round325-a60)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0. One attended cold boot, no rmmod, recovery armed, monitor on the AP channel. Accept: mirror row state=mirrored mirrored>=1, client 4-way completion / CTRL-EVENT-CONNECTED (PASS-FULL), A59b PASS-STEP retained otherwise. Risks: mirror ordering vs data post (client may see the mirrored msg1 while the original data-ring copy is still pending - harmless if only one radiates); hostapd retries deduped by hash; the mirror uses the data-path seq/replay bytes unchanged.
