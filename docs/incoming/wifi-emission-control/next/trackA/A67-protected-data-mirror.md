# A67 - protected-data mirror (AP->client data through the proven class-5 path)

STATUS: host-only, not fired. Only the mirror gate widens to protected data + counters; same experiment levers (data_tx_notify_mode==2 && mgmt_ctl_parity==0); params 109, no new param, no firmware write; default ntm=1/ctl!=0 byte-identical.

## 1. Why
A66 is validated (third PASS-FULL; RX data plane works: `rx frames=30 eapol=2 delivered=27 bad=3 data_eth=25 last_et=0x0806 last_len=42`), but the TX mirror showed non_eapol=0 because post-key WPA2 data is PROTECTED and the A66 mirror skipped protected frames - so AP->client data (ping replies, ARP) could not radiate. The class-5 direct path is the only proven radiating path for data-type MPDUs.

## 2. Change
hi5622_data_tx.c hdtx_send() mirror gate drops `!dec.protect`:
`ntm==2 && !mgmt_ctl_parity && !eapol_mirror_pending && mpdu_len <= buf`
so BOTH protected and unprotected data frames are mirrored with the SAME MPDU bytes via himg_build_hcc_mgmt_tx_data -> hi5622_frame_post("data_eapol_direct"). The original data-path post is unchanged; the 4-entry/40 ms FNV dedup and one-pending-at-a-time stay; no new param or lever.

## 3. Protected-frame assumption / risk
The MPDU handed to the mirror for post-key data is the mac80211 software-CCMP encapsulated frame (hdtx_build_data_mpdu with protected_frame=1). The mirror relies on the class-5 direct path transmitting that already-encrypted MPDU without firmware re-encryption or key lookup. The A59b/A63/A64 evidence (valid 888E frames radiated and the client answered) supports descriptor pass-through, but protected-data decryption/PN behaviour is [U] until the ping step proves it.

## 4. Counters / row
- hi5622_data_tx.c: `mirrored_protected` (flag `eapol_mirror_protected` set at queue time from dec.protect), `mirrored_non_eapol` (unprotected non-EAPOL), total `mirrored`; last_len/last_et/last_dst unchanged.
- Row: `tx-witness direct-eapol: state=... mirrored=N prot=P non_eapol=M last_len=... last_et=0x.... last_dst=<STA> reason=...` (critical block).
- Dedup semantics unchanged: FNV over the MPDU bytes; protected retries with a new PN are distinct bytes (mirrored), identical retransmits are deduped within 40 ms.

## 5. Expected fire evidence (round332 acceptance)
- PASS-FULL retained (same EAPOL/handshake behaviour);
- after the package ping step: AP<->client ping replies, DHCP; `tx-witness direct-eapol: prot>=1` (protected AP->client data radiated through the mirror) and `non_eapol>=1` (unprotected data, e.g. ARP if it goes out pre-key);
- `sta-ops wire: data_eth>=...` continues to show client->AP delivery; RX delivery unchanged.

## 6. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 4b1b449bfb6412997daaaa1bb57b420f4d23367381fd9d08e13018d9802fd839 (2,112,836 B); strip-debug deploy 0f5005ed8cf661d8a0d6209a666cf8c8ffbdb68aab5297268ab46533006683cb (647,548 B).
- KATs 116/116 .. A66 16/16 + new A67 9/9 (protected gate, experiment-lever-only gating, one-pending, dedup, protected counter, row, no writes); host harness 55/55; A55c guard PASS.
- Patch 0053: 4,560 B, 112 lines, 9 hunks, 2 files; forward/reverse identical; git apply --check OK.

## 7. Fire plan (round332-a67)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0, EAPOL_RX=1, AP_MLME=1. One attended cold boot; after PASS-FULL run the package ping both ways; read `direct-eapol prot=... non_eapol=...` and `sta-ops wire data_eth=...`. If ping fails while prot>=1, the next decode is the protected-MPDU/class-5 (firmware re-encryption or PN) path; if prot=0, the mirror gate/traffic is not being hit.
