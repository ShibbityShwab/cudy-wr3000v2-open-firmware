# A65 - EAPOL version-1 acceptance (final one-line fix on the PASS-FULL path)

STATUS: host-only, not fired. One-line semantic fix in the DP RX eth classifier (accept EAPOL version 1 OR 2 with type 3); everything else unchanged: params 109, no new param, no firmware write; default byte-identical.

## 1. The one-line defect
The A64 fire reached the new Ethernet delivery lane with the client's real msg2 but dropped it: `sta-ops rx eth: drop reason=not-eapol et=0x888e len=135 (A63)`. The classifier required `eth[14] == 0x02` (EAPOL version 2), while the client supplicant's msg2 starts `01 03 00 75 ...` - EAPOL version 1, which is valid on the wire and common for WPA2 clients.

## 2. Fix (hi5622_sta_ops_logic.c)
`if (len >= 16u && (eth[14] == 0x01u || eth[14] == 0x02u) && eth[15] == 0x03u) return 1;`
with a comment noting version 1 is the common WPA2 supplicant version and version 2 is also valid. No other branch changes: non-EAPOL data still requires an authorized station; short frames still drop; EAPOL-Key remains pre-auth.

## 3. KAT (new A65 10/10)
Version 1 + type 3 accepted; version 2 + type 3 accepted; version 0 rejected; version 3 rejected; type 2 rejected; type 4 rejected; non-EAPOL authorized -> data-deliver (kind 2); non-EAPOL unauthorized -> drop; short frame dropped; EAPOL pre-auth independent of the authorized flag.

## 4. Expected fire timeline (round330 acceptance)
`data_tx: early rx window start ntm=2` at AP start (~47 s) -> `early rx arm ok` -> `sta-ops: station added ...` -> `early rx_drain ok` -> client msg2 arrives -> `sta-ops rx eth: EAPOL-Key delivered pre-auth eapol_type=3 key_info=0x010a` (now accepted, version 1) -> hostapd received 2/4 -> msg3 mirror -> received 4/4 -> `CTRL-EVENT-CONNECTED` (A33 connected=1 = PASS-FULL).

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 724640ff70bb6d49776635a301cbf15be6ee8ef643d9258d5e26480174a1490d (2,111,436 B); strip-debug deploy 3db50c758568175e8d551a12c24ba8f8186f598bcf20001b9fe2fb687f3ed6ad (646,996 B).
- KATs 116/116 .. A64 7/7 + new A65 10/10; host harness 55/55; A55c guard PASS.
- Patch 0051: 657 B, 17 lines, 1 hunk, 1 file; forward/reverse identical; git apply --check OK.

## 6. Fire plan (round330-a65)
Same line as A64: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0, EAPOL_RX=1, AP_MLME=1. One attended cold boot, recovery armed. Accept: the timeline above; PASS-FULL = CTRL-EVENT-CONNECTED / A33 connected=1.
