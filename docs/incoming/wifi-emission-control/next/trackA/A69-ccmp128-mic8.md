# A69 - CCMP-128 MIC length 16 -> 8 (data-plane blocker)

STATUS: host-only, not fired. Only functional change: the software-CCMP mirror now uses the CCMP-128 8-byte MIC; params stay 110; default data_tx_ccmp=0 byte-identical; firmware/HW key path untouched; no firmware write.

## The bug
A68/A68c built 16-byte MICs (len+24, setauthsize 16). CCMP-128 requires an 8-byte MIC: include/linux/ieee80211.h:1926 IEEE80211_CCMP_MIC_LEN 8 (1929 is CCMP-256). crypto/ccm.c format_input bakes authsize into B0 (*info |= 8*((m-2)/2)), so authsize 16 made M=7; the client CCMP-128 RX rejects those frames below mac80211/HW. Both audits/KAT were self-consistent with 16 and missed it.

## Change
- hi5622_ccmp_logic.h: HCCMP_MIC_LEN 8u (header 8 and 32-B AAD buffer unchanged; assoc = aad+2/be16(aad[0..1])=22 for our non-QoS 3-addr data).
- hi5622_data_tx.c hdtx_ccmp_build: frame 24 hdr + 8 CCMP hdr + payload + 8 MIC = len+16; kmalloc(len+16); bound len+16 > 0x24c -> -EMSGSIZE; sg[2] MIC 8; out_len len+16; crypto_aead_setauthsize(tfm, HCCMP_MIC_LEN)=8; assoc/set_ad unchanged; dmesg now len=<out_total> mic=8 pn=... keyid=... .
- Witness row: added mic=8 and last_hdr=<first 40 bytes of the built frame, hex via %*ph> (read-only); all prior fields kept.

## KAT (A68 14/14)
Known-answer regenerated independently for M=8 (python cryptography AESCCM tag_length=8) over nonce b0[1..13] and assoc aad+2/22: ciphertext+MIC8 = 1d5b55b00e882362a52ed753818187bf4008e0e7be51bc95aaf26eddb2d00402c166d548 (36 B; AAD22 = 0842001122334455aabbccddeeff1122334455660000), re-derived with OpenSSL EVP AES-128-CCM tag 8. Guards: HCCMP_MIC_LEN 8u; IEEE80211_CCMP_MIC_LEN 8 citation (include/linux/ieee80211.h:1926); frame total len+16; setauthsize with HCCMP_MIC_LEN; row mic=8.

## Verification
Two clean builds byte-identical (CC=64 warnings=0 errors=0, ALL GATES PASS, params=110); KATs through A68 14/14; harness 55/55; patch 0057 forward/reverse identical, git apply --check OK; default data_tx_ccmp=0 byte-identical.

## Expected fire evidence (round336)
PASS-FULL retained; package ping both ways: client ping replies/DHCP; tx-witness direct-eapol ccmp>=1 mic=8 pn=... keyid=... last_hdr=<FC 0842 ... CCMP hdr 0x20|keyid>; expected last_len 76 for an ARP frame (24+8+28+8) and 132 for ICMP (24+8+84+8); sta-ops wire data_eth>=... last_et=0x0800/0x0806; A53 W7 client_to_ap>=1 ap_to_client>=1.

## Residual risks
Client CCMP-128 RX replay/PN window must accept the per-key PN sequence; class-5 path must carry the encrypted MPDU unmodified; KAT vector is synthetic (fixed TK/PN/frame) and only proves construction; real key material is whatever the last add_key retained (rekey updates it); multicast uses GTK+default index; the decrypted-vs-injected counters on the client are the next diagnostic if ping still fails with ccmp>=1 mic=8.
