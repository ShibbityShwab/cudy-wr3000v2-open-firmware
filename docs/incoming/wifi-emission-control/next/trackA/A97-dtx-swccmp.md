# A97 - software CCMP for the stock DP TXQ path (pre-encrypted Protected MPDUs)

STATUS: host-only, driver change behind the existing `data_tx_ccmp=1` lever; params stay 110; no new module_param; no firmware writes; mirror semantics unchanged (mirror FIFO keeps the PLAINTEXT MPDU).

## Why
A96 fire: normal DATA TXQ posts+completes box->client data MPDUs but the MAC never transmits them (DTX posts 37->39, completed 31->32, protected 35->37, dropped(peer)=0; monitor only the 2 EAPOL frames). The vendor driver runs under mac80211, which performs CCMP in software, so the stock DP TXQ/msdu_dscr path receives ALREADY-encrypted MPDUs (Protected bit set) and transmits the bytes as-is. Our clean-room path posted PLAINTEXT P=1 MPDUs, which the MAC silently dropped. A97 therefore pre-encrypts protected MPDUs for the DP TXQ path with the already-validated hdtx_ccmp_build() crypto.

## Changes (hi5622_data_tx.c only)
- hdtx_ccmp_build() refactor: `(struct hi5622_data_tx *d, const u8 *mpdu, u16 len, u8 **out_frame, u16 *out_len, u64 *out_pn, u8 *out_keyid)`; internals unchanged (24-B header copy, hccmp_header 8-B CCMP hdr, payload, 8-B MIC via HCCMP_MIC_LEN, hccmp_aad/hccmp_nonce, hi5622_ccmp_tx_prepare(mpdu+4, tk, &keyid, &pn), d->ccmp_tfm ccm(aes)). The mirror caller passes the mirror FIFO entry explicitly (NULL pn/keyid) and keeps identical behavior/witness.
- hdtx_send(): after hdtx_build_data_mpdu() and after the mirror FIFO enqueue (mirror keeps plaintext), when `dec.protect && hi5622_data_tx_ccmp != 0`: attempt++, build encrypted frame, ok++/last_len/last_pn/last_keyid on success; on build failure fail++ and return -ENOKEY (fail closed, no plaintext fallback). `xmit_mpdu/xmit_len` then feed hdtx_frame_write() (which memcpys the MPDU into the slot buffer; the encrypted buffer is freed immediately after that call) and the TXQ post length; slot->mpdu_len records the posted (encrypted) length. Unicast (PTK idx0) and multicast (GTK/default key index) both use hi5622_ccmp_tx_prepare; EAPOL is normally unprotected so unchanged.
- Unchanged: mirror path/counters, peer gate, protect decision, TXE encode, ring/TXQ publish, all other lanes, param set (reuses data_tx_ccmp=1).

## Counter row (appended to the existing data-tx tx row, single line)
`data-tx tx: ... probes=%u ccmp_attempt=%u ccmp_ok=%u ccmp_fail=%u ccmp_last_len=%u ccmp_last_pn=0x%08x ccmp_keyid=%u`
Counters `dtx_ccmp_attempt/ok/fail/last_len/last_pn/last_keyid` live in the existing `struct hi5622_data_tx` definition in hi5622_data_tx.c (the struct is file-local; deviation from "hi5622_data_tx.h" wording - same practical effect, row printed from the same file).

## Verification
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110): module f591e8c5... 2,163,380 B; deploy c9c35517... 658,076 B; patch 0066 5,959 B 159 lines 11 hunks 1 file; forward/reverse identical + `git apply --check` OK.
- KAT suite KAT_RC=0 (all 19 blocks PASS incl. A66/A67/A68); host harness 55/55.

## Expected fire evidence
`data-tx tx: ... ccmp_attempt>=N ccmp_ok>=N ccmp_fail=0 ccmp_last_len=<plaintext mpdu+16> ccmp_last_pn=0x... ccmp_keyid=0` for box->client protected data; monitor should now show box->client Protected MPDUs (FC P=1, CCMP ExtIV) on air instead of only EAPOL; client ping replies expected if the hypothesis is right. If ccmp_fail>0: no key material retained for the peer (check the key store/witness); if on-air frames appear but the client does not decrypt, compare the air length/FC with the mirror evidence (an extra SMAC encryption would show +16 B).

## Pins
module f591e8c57a2d4adfba78ce1768ad6c4206f424e28fccf610bcb3437281aeb804 size 2163380 params 110
deploy c9c355172f6b5ab4f9241f361ef7b03708db0944476938eb7370637f621460ef size 658076
patch 6d1331af3fd57507c5d57efab7ab1b12046a9a9442571cb9a247e9b2d63bf087 5959 B lines 159 hunks 11 files 1 (hi5622_data_tx.c)