# A98 - vendor-exact plaintext Ethernet MSDU on the DP TXQ path (supersedes A97)

STATUS: host-only; params stay 110; no new param; no firmware writes. A97 pre-CCMP DP-path change REVERTED (hi5622_data_tx.c restored to the audited A84 state); the DP MSDU-ring post now carries the PLAINTEXT Ethernet frame exactly as the vendor decode requires. The class-5 mirror lane is unchanged (802.11 MPDU + SW-CCMP when data_tx_ccmp=1). Audit read: build/audit/a97-tx-desc-decode.md sha256 a56077a9ad565e139e727f23f211853371c22403bd1da926a017f251000ee598 (verdict 1: REFUTED - vendor data-TX lane expects plaintext 802.3/Ethernet MSDUs, MAC/SMAC encapsulates + CCMPs).

## A97 revert
- hi5622_data_tx.c restored byte-exact to the pre-A97 (A84) file: hdtx_ccmp_build keeps its original mirror-only signature/behavior; A97 counters `dtx_ccmp_*`, the A97 xmit-path crypto branch and the `ccmp_attempt=...` row tail are gone; no shared-crypto-tfm call from the xmit path remains (audit finding B1 resolved by the revert - crypto stays only in the single mirror workqueue as in A84).
- The A97 patch 0066 / report are superseded by this patch 0067 / report.

## A98 change (hi5622_data_tx.c, hdtx_send DP post only)
- hdtx_frame_write(slot->buf, HDTX_FRAME_AREA, HDTX_OWNER, frame, (u32)frame_len, &off): the buffer gets the PLAINTEXT Ethernet frame (DA/SA/ethertype/payload = raw ndo_start_xmit data, prefix [owner u32][16 zero][MSDU]) instead of the host-built 802.11 MPDU.
- hi5622_dp_tx_data_post_user(...) / hi5622_dp_tx_data_post(...) post length = (u16)frame_len; slot->mpdu_len = (u16)frame_len (witness now shows the posted Ethernet length, e.g. ~50 B for ping -s8, not the 68-B 802.11 MPDU).
- TXE encode / ctl word unchanged: dp_txrx_txe_encode(len,0,0,0,2) => len | 0x00200000 matches the vendor hmac_tx_msdu_ring_push ctl (bits21:20=2 AP non-4addr, bit15=0, bits14:12=0 HW encap). The MAC builds FromDS header + Protected bit and runs CCMP with the per-user firmware key context (user+0x310/+0x311 loaded by H2D 0x0078).
- Unchanged: peer gate, protect decision (dec.protect still drives EAPOL-before-auth gating/counters/slot->protect), mirror FIFO enqueue and mirror semantics, TXE/ring/TXQ publish, EAPOL handling, all other lanes and params.

## Verification
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110).
- KAT suite KAT_RC=0 (19/19 blocks); host logic harness 55/55 PASS.
- Patch 0067: 1,508 B, 41 lines, 3 hunks, 1 file (hi5622_data_tx.c); forward/reverse identical + `git apply --check` OK.

## Expected fire evidence
- `data-tx tx: posts=... completed=...` advances with normal AP->STA data; `data-tx last:` / completion witness no longer a 68-B 802.11 MPDU for ping but the Ethernet length (~50 B); monitor should now show FromDS data frames to the client (MAC-built header, Protected bit + CCMP) and client ACKs to our BSSID; client ping should resolve. If posts complete but still no air, re-check the TXE ctl/value on the wire (decode) rather than the buffer type.

## Pins
module 6d3674887f02f3fd6a1251a206641f78d428eac61523445dc342afd3e6353ba3 size 2162204 params 110
deploy f47d37726708f73a218e77a8331a6f85cc289b654300590c8e19fdefba8964d5 size 657632
patch 0067 165c8246122982296d899c3627fdb7213bc5fc085b154d46b80f8f0e5f0acefd size 1508 B lines 41 hunks 3 files 1