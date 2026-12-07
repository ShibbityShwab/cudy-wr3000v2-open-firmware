# A68 - software CCMP TX for the class-5 mirror

STATUS: host-only, not fired. New default-off param data_tx_ccmp (params 110; default 0 = A67 byte-identical: no key side effects visible, no crypto tfm). Only the mirror copy is encrypted; firmware/HW key path and the original data post unchanged; no firmware write.

## Design: key retention (hi5622_keys.c/h)
Live runtime PTK (pairwise idx0: 16-B TK + peer MAC) and GTK (16-B TK + default key index) + u64 per-key TX PN, mutex-protected; stored on add_key success, deleted on del_key, default index/uni-mcast latched on set_default_key, cleared on remove/stop. Never logged/exported (lengths/indices/PN only). Existing g0 id1 0x0078/0079/007A firmware key posts unchanged.

## Design: CCMP TX (hi5622_ccmp_logic.c/h + hi5622_data_tx.c)
Mirrors mac80211 wpa.c: 8-B CCMP header (byte3 = 0x20|keyid<<6), 22-B AAD (masked FC with retry/PM/MoreData/subtype cleared and Protected set, A1|A2|A3|SC), 16-B B0 nonce (0x01|flags|A2|PN6, L1). In-kernel ccm(aes): setkey(TK16), authsize 16, assoclen 22, cryptlen=payload len, MIC 16. Frame = 24 hdr + 8 CCMP hdr + ciphertext + 16 MIC (len+24 <= 0x24c class-5 bound). PN increments per key. Without key material the mirror is skipped and ccmp_fail counted (never plaintext protected under data_tx_ccmp=1).

## Witnesses
Row: tx-witness direct-eapol: state=... mirrored=N prot=P non_eapol=M ccmp=T fail=F pn=0x... keyid=K last_len=... last_et=0x.... last_dst=... reason=...; ratelimited dmesg data_tx: mirror ccmp encrypted len=... pn=... keyid=... . With data_tx_ccmp=0 no new rows/logs beyond A67.

## Known answer
KAT A68: header/AAD/nonce bytes vs the mac80211 layout + full-frame AES-128-CCM vector (TK 00..0f, PN 1) independently computed with python AESCCM = 1d5b55b00e882362a52ed753818187bf4008e0e7be51bc95aaf26edd075f6578823cc058715b0c9e3047a9d9, re-derived in the KAT with OpenSSL EVP; plus ccm(aes)/authsize/assoclen/fail-closed/key-store/no-write guards.

## Package gate strings to change 109 -> 110 (stager; not edited here)
Rung wrapper (round329-.../assoc-final-fire-lineA.sh): A51_TREE_PARAMS and A51_MOD_PARAMS comparisons "109" (lines ~199/202); A28_MOD_PIN (line ~308), A28_MOD_SIZE 645024 and A28_PARAMS "109" (lines ~312-313); identity PASS echo (line ~352); comment/pin mentions of params 109 (line ~175); any publish_attention/self-test that asserts the tree param count. Replace with params 110 and the new deploy pin.

## Verification
Two clean builds byte-identical (CC=64 warnings=0 errors=0, ALL GATES PASS, params=110); default data_tx_ccmp=0 byte-identical; KATs through A67 + A68 13/13; harness 55/55; patch 0054 forward/reverse identical, git apply --check OK.

## Expected fire evidence (round333)
PASS-FULL retained; after the package ping step: client ping replies/DHCP; direct-eapol ccmp>=1 (protected mirror encrypted+radiated); sta-ops wire data_eth>=... last_et=0x0800/0x0806 (client->AP); A53 W7 client_to_ap>=1 ap_to_client>=1. Risks: client CCMP PN/replay window must accept the per-key sequence; class-5 direct path must carry the encrypted MPDU unmodified; rekey updates the retained key; multicast uses GTK+default index.
