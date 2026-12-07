# A59 - direct-path EAPOL msg1 experiment + corrected class-5 witness

STATUS: host-only, not fired. The only behavioral addition is the ONE-SHOT direct-path EAPOL msg1 post gated by the existing data_tx_notify_mode==2 (default 1 -> byte-identical, no post); everything else is read-only witness. params stay 109; no new module_param; no firmware change.

## 1. Direct EAPOL experiment (single behavior change)
At the association tail, AFTER the existing cfg80211 notify path, when data_tx_notify_mode==2 AND mgmt_ctl_parity==0: build ONE 131-B data-type MPDU and post it through the mgmt g0-id6 direct-frame path:
- 24-B 802.11 header: FC 08 02 (data subtype 0, FromDS), dur 0, addr1=STA, addr2=addr3=BSSID, seq 0;
- 8-B LLC/SNAP: aa aa 03 00 00 00 88 8e;
- 99-B EAPOL-Key msg1: version 2, type 3, length 0x5F, descriptor 2, key info 0x008A, key length 16, replay 1, zero ANonce (the data_tx synthetic msg1 body is all-zero on this bench).
Builder chain: hap_build_direct_eapol -> himg_build_hcc_mgmt_tx_data (new: same g0-id6 builder as mgmt, type gate DATA: len 26..588, frame[0]&3==0, ((frame[0]>>2)&3)==2) -> hi5622_frame_post(ctx, wire, 191, "ap_mlme_eapol_probe"). With mgmt_ctl_parity=0 the firmware handler takes the CA 0x60860 fallback body for any frame, stamps ctl[7]=0x50, sets class 5 and submits via FUN_000BFE54 -> B8528 -> 93C70 -> B7334 -> A7234/B739C (desc+0x0C = frame_len) -> A7044 class-5 list/ring/doorbell -> the 131-B MPDU should radiate at the legacy rate (desc+0xCC/+0xE4=0, like the auth responses).
One shot per association (guard), 40 ms dedup, no retry; dmesg line; witness row `tx-witness direct-eapol: state=sent|skipped posted=<0|1> len=131 dst=<STA> reason=<n>` in the critical block.
Default behavior: data_tx_notify_mode=1 -> the function returns immediately; no frame, no new wire behavior.

## 2. Corrected class-5 sampler (always-on, read-only)
The decode correction: the 0x118 node length is at desc+0x0C (u16 len, bits16-23 class/link type, bits24-31 flags), and the mgmt direct link is CLASS 5 (anchor 0x0015D860, class-5 ring ctrl CA 0x001750C8) - the previous sampler polled class-0 anchors and read +0x66, so it caught nothing. Now, after each successful g0-id6 post (same hook as A58), poll ALL class anchors A(c)=0x0015CA08+0xDF4+0x14*c for c=0,1,2,3,5 every ~20 us (bounded ~20 ms max). A node qualifies as a radiating mgmt node iff class==5 && flags==0 && len 26..588 && read_ca(node+0xCC)==0 && read_ca(node+0xE4)==0 && node != current data tail (u32[0x0015D800]). Keep the LAST qualifying node; the last non-data node is kept as lastother. Row:
`tx-witness desc-mgmt: captured=<0|1> posts=<n> qual=<n> node=<hex> len=<n> class=<n> flags=<n> cc=<w> e4=<w> g2=0c:<w>,1c:<w> g1=84:<w>,88:<w>,8c:<w>,90:<w> lastother=<node>/<len>/c<class>/f<flags>/<cc>/<e4>` (or lastother=none reason=no-mgmt-node).

## 3. Expected rows (round324 acceptance)
`tx-witness direct-eapol: state=sent posted=1 len=131 dst=<STA> reason=0` when ntm==2 (state=none at default 1).
`tx-witness desc-mgmt: captured=1 posts>=1 qual>=1 node=<PKTRAM> len=26..588 class=5 flags=0 cc=0000 e4=0000 g2=.. g1=.. lastother=..` for a captured radiating mgmt node; otherwise captured=0 with posts/qual + lastother + reason=no-mgmt-node.
Plus unchanged: desc-raw critical row, ctx-init state=sent posted=8, txq2 all-samples; total h2d_status <=3800 B, critical rows first.

## 4. PASS-STEP / deciders
- PASS-STEP: the monitor sees the 131-B 888e data MPDU from the AP BSSID at the AP channel in the msg1 window AND/OR the client logs EAPOL-Key RX>=1 / msg2 within ~2 s -> the direct-path experiment works, 4-way starts, route to PASS-FULL.
- FAIL: no 888e PPDU while class-5 mgmt traffic is proven (desc-mgmt captured=1/qual>=1 and mgmt frames radiate) -> the direct data path is dead (firmware/desc field difference on the data leg); next decode is the data-vs-mgmt ctl/descriptor diff on this path.
- Risks: the 131-B frame has a zero ANonce (not a valid handshake crypto - if it radiates the client may log msg1 RX but not complete the 4-way until a real nonce is supplied); the mgmt fallback body path is class-5; mgmt_ctl_parity!=0 disables the experiment (state=skipped reason=1); the sampler's 20 ms window can still miss a very short-lived node (lastother + posts still prove the poll ran).

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 51225317d74b24ddc5a9e9831b0128a50a4d29fd35ca2eb72ce03a395c8bda26 (2,097,644 B); strip-debug deploy 4558cfac6074a24e9b2490811dfe16aa2f4443620b221ac4c8248bcb06de1eb6 (642,140 B).
- KATs: 116/116 .. A58 16/16 + new A59 19/19 (builder type gate + 131-B/LLC/888e/EAPOL byte shape, class-5 identity acceptance/rejection including the 0x02000000 data node, one-shot/gates/dedup source guards, no writes); host harness 55/55; A55c guard PASS.
- Patch 0044: 17,876 B, 479 lines, 15 hunks, 7 files; forward/reverse identical; git apply --check OK.

## 6. Fire plan (round324-a59)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, with DATA_TX_NOTIFY_MODE=2 and MGMT_CTL_PARITY=0 in the rung. One attended cold boot, no rmmod, recovery armed, monitor on the AP channel with the client scanning. Accept: direct-eapol state=sent posted=1; desc-mgmt captured=1 class=5 (or captured=0 with posts/qual + reason); the on-air decider above.
