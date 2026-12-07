# A68b - CCMP AAD 32-byte layout (per independent audit)

STATUS: host-only, not fired. Changed only the CCMP AAD buffer/assoclen for the software-CCMP mirror (A68) and regenerated the KAT vector; params stay 110; default data_tx_ccmp=0 byte-identical; firmware/HW key path untouched; no firmware write.

## Change
- hi5622_ccmp_logic.c/h: HCCMP_AAD_LEN 22 -> 32. hccmp_aad() builds: aad[0..1]=be16(hdrlen-2) (24-B header -> 00 16), aad[2..3]=masked FC LE (retry/PM/MoreData/subtype cleared, Protected set; 0x08 0x42), aad[4..21]=A1|A2|A3, aad[22]=seq_ctrl&0x0f, aad[23]=0, aad[24]=qos_tid (0 non-QoS), aad[25..31]=0.
- hi5622_data_tx.c: unchanged (assoc sg entry + aead_request_set_ad use HCCMP_AAD_LEN, now 32 -> assoclen=32). setkey 16/authsize 16/cryptlen=payload, frame 24+8+payload+16, len+24<=0x24c, PN++ per key, fail-closed without key unchanged.
- KAT: known-answer vector regenerated independently (python cryptography AESCCM, not from the implementation):
  AAD32 = 00160842001122334455aabbccddeeff11223344556600000000000000000000
  B0/nonce = 0100aabbccddeeff000000000001 (b0[0]=0x01, flags 0x00, A2, PN=1)
  ciphertext+MIC = 1d5b55b00e882362a52ed753818187bf4008e0e7be51bc95aaf26eddc638c01ff6f9d7db447dbe9f89df5fda
  KAT asserts the 32-byte AAD bytes, aad[0..3]=00 16 08 42, seq/tid/zero tail, the nonce, and re-derives the vector with OpenSSL EVP AES-128-CCM.

## AUDIT-vs-KERNEL-SOURCE WARNING [V]
Kernel 6.18.60 net/mac80211/aes_ccm.h lines 21-28 call aead_encrypt(tfm, b_0, aad + 2, be16_to_cpup((__be16 *)aad), data, data_len, mic): assoc buffer = aad+2 and assoclen = be16(aad[0..1]) = hdrlen-2 = 22 for a 24-B header. On that reading the A68 22-byte assoc (masked FC|A1|A2|A3|SC) already matched mac80211, and the new 32-byte/assoclen=32 layout will NOT authenticate against a kernel-mac80211 client. Implemented exactly as directed (32-B AAD + assoclen=32) but this contradiction is recorded before firing: verify which client stack/layout is authoritative (source file/line above).

## Verification
- Two clean builds byte-identical (CC=64 warnings=0 errors=0, ALL GATES PASS, params=110): module 0a9113f3df32e31efdd11b679a735acfe13855466680fe9a2e3e0417fba95f41 size 2,139,868 B; deploy a10146b532f0cc271444ea40a4949c44305169ec59d5e6074fd09a05e2b06232 size 652,500 B.
- KATs: all through A67 9 + A68 13/13 (layout + regenerated vector + construction + guards); harness 55/55.
- Patch 0055: 2,386 B, 58 lines, 2 hunks, 2 files (hi5622_ccmp_logic.c/h); forward/reverse identical; git apply --check OK.
- Default data_tx_ccmp=0 byte-identical.

## Expected fire evidence (round334)
PASS-FULL retained; package ping both ways: client ping replies/DHCP; tx-witness direct-eapol ccmp>=1; sta-ops wire data_eth>=... last_et=0x0800/0x0806. If the client still fails MIC while ccmp>=1, re-check the audit-vs-source AAD discrepancy first.
