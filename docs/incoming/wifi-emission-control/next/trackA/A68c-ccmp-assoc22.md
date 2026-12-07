# A68c - CCMP assoc = aad+2 / be16(aad[0..1]) (22 B for non-QoS)

STATUS: host-only, not fired. Resolves the A68b audit-vs-kernel contradiction: keep the mac80211 32-byte AAD BUFFER, but authenticate only aad+2 with length be16(aad[0..1]) (22 for our non-QoS 3-address data header). Params stay 110; default data_tx_ccmp=0 byte-identical; firmware/HW key path untouched; no firmware write.

## Layout (32-B buffer, ccmp_gcmp_aad)
aad[0..1]=be16(len_a=22 for non-QoS 3-addr; 24 with QoS, +6 with A4); aad[2..3]=masked FC LE (retry/PM/MoreData cleared, subtype b4-b6 cleared for data, Protected set = 08 42 here); aad[4..21]=A1|A2|A3; aad[22]=seq_ctrl byte0 & 0x0f (frag; sequence masked); aad[23]=0; aad[24]=qos_tid (0); aad[25..31]=0. The authenticated assoc = aad+2, length be16(aad[0..1]).

## Kernel-source citations
- Client host: /lib/modules/7.3.1-1-cachyos/build/net/mac80211/aes_ccm.h - ieee80211_aes_ccm_encrypt/_decrypt call aead_encrypt/decrypt(tfm, b_0, aad + 2, be16_to_cpup((__be16 *)aad), ...): assoc pointer aad+2, assoclen = be16(aad[0..1]).
- Build tree copy: <linux>/net/mac80211/aes_ccm.h lines 21-28 (same); <linux>/net/mac80211/wpa.c ccmp_gcmp_aad() lines 319-361 builds the 32-B buffer as above.

## Change
- hi5622_ccmp_logic.c/h: keep HCCMP_AAD_LEN 32; hccmp_aad() general (len_a 22/24/+6 for QoS/A4; qos_tid at aad[24] non-A4 or aad[30] A4; tail zeroed).
- hi5622_data_tx.c: assoc sg = aadbuf+2 with assoclen = be16(aadbuf[0..1]); aead_request_set_ad(req, assoclen). setkey16/authsize16/cryptlen=payload, frame 24+8+payload+16, len+24<=0x24c, PN++ per key, fail-closed unchanged.
- KAT: independent vector regenerated with python cryptography AESCCM over the 22-B assoc: ciphertext+MIC = 1d5b55b00e882362a52ed753818187bf4008e0e7be51bc95aaf26edd075f6578823cc058715b0c9e3047a9d9 (AAD22 = 0842001122334455aabbccddeeff1122334455660000); layout KAT asserts aad[0..1]=00 16 (len 22), masked FC 08 42, seq/tid/zero tail, and the set_ad assoc22 source guard; OpenSSL EVP re-derives the vector with assoc aad+2/22.

## Verification
- Two clean builds byte-identical (CC=64 warnings=0 errors=0, ALL GATES PASS, params=110).
- KATs through A67 9 + A68 13/13 (assoc22 vector/layout); harness 55/55.
- Patch 0056: files hi5622_ccmp_logic.c/h + hi5622_data_tx.c; forward/reverse identical; git apply --check OK.
- Default data_tx_ccmp=0 byte-identical.

## Expected fire evidence (round335)
PASS-FULL retained; package ping both ways: client ping replies/DHCP; tx-witness direct-eapol ccmp>=1; sta-ops wire data_eth>=... last_et=0x0800/0x0806; A53 W7 client_to_ap>=1 ap_to_client>=1.
