# A99 - H2D cfg id 0x0320: per-(band,vap) TX-user MAC (the A98 decode data-plane fix, F1)

STATUS: host-only; params stay 110; no new param; no firmware writes. Read first: build/audit/a98-ap-data-context-decode.md sha256 cb0d0f89591a1f0f992fd2c64c2b5df9447fcd34531876883b2eafc0dd0d80bd (139 lines) + extracts 01-06. F2 (g0/id22 notify cadence) intentionally NOT implemented - secondary lever only if F1 alone does not radiate.

## Decode finding [V]
The firmware data-TX assembler FUN_000ef2a8 resolves the request uid by reading the per-(band,vap) current TX-user MAC at CA 0x1A8480 + band*0x380 + vap*0x1C0 + 0xA4; the ONLY writer of that field is H2D g0/id2 type-0x101 cfg id 0x0320 (firmware handler case0 CA 0x66972: memcpy(field, body+0x0A, 6)). Our line posted the STA MAC under cfg id 0x0321 instead (H2D_ALG_CFG_MAC), whose case1 handler CA 0x66998 is the per-TID slot writer and ignores body[0x0A..0x0F] as a MAC. Result: uid lookup fails -> firmware logs 0x113d and aborts before building a TX request; the DP MSDU-table rptr still advances, so host "completed" rises while nothing is transmitted (A98 fire: posts 42->44 completed 32->34; monitor only EAPOL; client RX flat). All other objects were verified present/consumed by the decode (user_add g0/id7 body, TXQ publish, 0x0078 key ctx, rate word 0x0EFF/fmt 0x0004); band_ctx=4/0 proved only 0x2BD+0x321 were posted per association.

## Change
- h2d_frames.h: new `#define H2D_ALG_CFG_USERMAC 0x0320u` with the decode citation comment.
- h2d_frames.c h2d_check_alg_cfg(): admit cfg id 0x320 with the SAME wire envelope/validation as 0x2BD/0x321 (g0/id2 type 0x0101, body_len 16, total 0x2C, prefix/body/pad shape); body[0x0A..0x0F] = the 6-byte STA MAC. 0x321 admission unchanged.
- hi5622_ap_mlme.c (same per-association block, gated by hi5622_ap_mlme_band_ctx): after the 0x2BD selector post and BEFORE the 0x321 post, ONE new frame: label `ap_mlme_user_mac`, what "ap_mlme_band_ctx 0x320"-style post via hap_post_band_ctx() with cfg id H2D_ALG_CFG_USERMAC, body[0..1]=0x0320 LE, body[2]=0 (action=set), body[0x0A..0x0F]=the same `sta` MAC used by 0x321. Fail-closed/continue exactly like 0x321 (count assoc_band_ctx_refused + dev_warn, assoc never aborted); on success assoc_band_ctx++ and new witness counter assoc_band_ctx_320++.
- Witness: existing per-association ap-mlme user_cfg row now prints `band_ctx_320=%u` appended after band_ctx=%u/%u (A49 GATES band_ctx count rises accordingly: now 3 posts per association, e.g. 4 -> 6 for two associations; the new counter shows the 0x320 posts specifically).
- Unchanged: payload/ctl/user_add/0x0078/0x07D5/TXQ publish, no pre-CCMP, DP post shape from A98, all other lanes, params (110).

## Tests
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110).
- KAT suite KAT_RC=0 (19/19 blocks, incl. new A99 source guard for the 0x320 define/admission/post/witness); host harness A49 55/55 PASS.
- Patch 0068: 3,363 B, 85 lines, 6 hunks, 3 files (h2d_frames.h, h2d_frames.c, hi5622_ap_mlme.c); forward/reverse identical + `git apply --check` OK.

## Expected fire evidence
- A49 GATES row: band_ctx count +1 per association and `band_ctx_320>=1` (the new 0x320 user-MAC post accepted; no refused errors).
- data_tx_status posts/completions still advance; monitor should now show OUR-BSSID FromDS data frames (MAC-built header + Protected + CCMP) during box pings; client link RX rises; box ping replies / ping both ways.
- If 0x320 posts but still no air: implement F2 (g0/id22 notify cadence: one after every TXQ publish/completion) as the next lever; the decode ranks F1 first, F2 second.

## Diff summary
1. h2d_frames.h: + H2D_ALG_CFG_USERMAC 0x0320 define (comment cites decode).
2. h2d_frames.c: h2d_check_alg_cfg() accepts key 0x320 (same envelope; MAC at body+0x0A).
3. hi5622_ap_mlme.c: + assoc_band_ctx_320 counter; + one hap_post_band_ctx() 0x320 post (label ap_mlme_user_mac) between 0x2BD and 0x321; row appends band_ctx_320=%u.

## Pins
module 48c01d0d89d7430ed26baeba70b57c4496f813e2acf05b3bf5c645a1e52dcbbe size 2163368 params 110
deploy 435e7c49d15d3c2347d5a25e7dcc53323ad0b097c194e33783749922cc843fcb size 658060
patch 0068 543ec108c5f6a8f391eaa202ba0b39331994fcb4b3450b856ceb3a454501b0ca 3363 B lines 85 hunks 6 files 3