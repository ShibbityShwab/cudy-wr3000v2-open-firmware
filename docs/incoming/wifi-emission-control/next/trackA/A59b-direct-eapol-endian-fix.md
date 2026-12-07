# A59b - direct-path EAPOL msg1 endianness fix (audit blocker)

STATUS: host-only, not fired. Audit-driven correctness fix only: the direct-EAPOL experiment's EAPOL-Key header fields are now written BIG-ENDIAN exactly like the pre-existing synthetic msg1 in hi5622_data_tx.c. No other behavior change: one-shot gate data_tx_notify_mode==2 && mgmt_ctl_parity==0, 40 ms dedup, no retries, params 109, no firmware change, class-5 sampler unchanged.

## 1. Defect
The A59 builder wrote the EAPOL-Key header little-endian: key info 0x8A00 (descriptor version 0 - invalid), key length 0x1000 (4096), replay 0x0100000000000000. The pre-existing synthetic msg1 in hi5622_data_tx.c writes them big-endian (eap[5]=0x00,eap[6]=0x88; eap[7]=0x00,eap[8]=0x10), which is correct, and the A59 KAT repeated the wrong bytes (19/19 on a malformed frame).

## 2. Fix (exact corrected bytes)
Frame offset 32 = eap[0]. Corrected EAPOL-Key header:
- eap[0..3] = 02 03 00 5f (version 2, type 3, length 0x5F) - unchanged;
- eap[4] = 02 (RSN descriptor) - unchanged;
- eap[5..6] = 00 8a (key info 0x008A, u16 BE);
- eap[7..8] = 00 10 (key length 16, u16 BE);
- eap[9..16] = 00 00 00 00 00 00 00 01 (replay counter u64 BE = 1).
So **eap[4..16] = 02 00 8a 00 10 00 00 00 00 00 00 00 01**. The 32-B ANonce (eap[17..48]) remains zero as documented (crypto caveat unchanged: the frame is structurally valid msg1-shaped but not a real handshake).
Call placement: the one-shot post now runs AFTER the `if (!s->host_notified)` cfg80211 notify block (moved), matching the specified send point and the comment.

## 3. KAT changes
- The KAT's synthetic frame is built with the BE fields and the builder output is asserted field-by-field at the EAPOL offsets: eap[0..3]=0203005f, eap[4]=02, eap[5..6]=008a, eap[7..8]=0010, eap[9..16]=0000000000000001, frame last byte 0, wire length 191, frame starts at wire+60, LLC 888e;
- cross-check of the hi5622_data_tx.c synthetic msg1 source layout (eap[5]=0x00/eap[6]=0x88/eap[7]=0x00/eap[8]=0x10) proving the same BE convention;
- call-placement source guard (notified_now=true -> hap_post_direct_eapol -> ASSOCIATED log);
- type-gate/one-shot/no-write guards retained. Result: 26/26.

## 4. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module c670e3d4d7e693adcbe4ba57ffd03734e38c4c15e7cc72beed05e114e8dcab53 (2,097,668 B); strip-debug deploy 16a3c491524347598fb9d20b4e7f2fd346e0fe74167113ca143e981482545d6b (642,144 B).
- KATs 116/116 .. A58 16/16 + A59 26/26 (corrected BE vector); host harness 55/55; A55c guard PASS.
- Patch 0045: 2,112 B, 50 lines, 3 hunks, 1 file (hi5622_ap_mlme.c); forward/reverse identical; git apply --check OK.

## 5. Fire plan (unchanged round324-a59)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0. Now the emitted 131-B MPDU carries a valid RSN key-info (0x008A, desc version 2), key length 16 and replay 1, so a passing/failing on-air result distinguishes the direct-path hypothesis from a malformed frame.
- PASS-STEP: monitor sees the 131-B 888e data MPDU from the AP BSSID at the AP channel in the msg1 window and/or client logs EAPOL-Key RX>=1 / msg2 within ~2 s.
- FAIL: no 888e PPDU while class-5 mgmt traffic is proven radiating (desc-mgmt captured=1/qual>=1) -> direct data path dead; decode the data-vs-mgmt descriptor/ctl diff next.
- Risks unchanged: zero ANonce (no full handshake), mgmt_ctl_parity!=0 disables the experiment, short-lived node may still escape the sampler window (posts/qual/lastother prove the poll ran).
