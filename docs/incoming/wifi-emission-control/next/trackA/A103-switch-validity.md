# A103 - switch wait/retry (Q1) + cfg 0x322 per-TID validity (Q2) + fw-decide fixes
STATUS: host-only; params 110; no new param; no firmware writes. Decode: build/audit/a102-switch-validity-decode.md sha a027fe80... [V].
## Q1 gate fix (hi5622_data_tx.c hdtx_kick_work)
The g0/id23 -EBUSY was our H2D_GATE_INFLIGHT (core->mbox_inflight=0x8 = HCC_H2D_ID_ETE_ANNOUNCE, errno default -EBUSY), fired because the kick is armed 0-delay from the same xmit that queues the mirror H2D announce; raw h2d_post has no wire-ready wait. Fix: hdtx_wait_wire_ready() (mbox_inflight==0 && pending out[0]==0; 5 ms x <=40) before the switch and before each notify; -EBUSY does not consume kick_attempts; on refusal re-arm HDTX_KICK_DRAIN_MS instead of returning; switch-before-notify kept, one notify per pass, A101 budget exclusion, A102 post-site arming unchanged.
## Q2 correction (a102-switch-validity [V])
Strict-range cfg family min=0x320,max=0x329, handler computes key-0x321: 0x321 = per-(band,vap) USER-MAC writer (case0) - our 0x321 post is what wrote fw-usermac; 0x322 = PER-TID VALIDITY writer (case1) - never sent before; 0x320 matches no record (no-op). Added cfg 0x322 TID0 post after the 0x321 frame (44-B envelope, body[0..1]=22 03 LE, body[12]=0=TID, others 0), label ap_mlme_valid_0x322, fail-closed/continue, counter assoc_band_ctx_322 printed as band_ctx_322 in the ap-mlme user_cfg row; h2d_frames.h H2D_ALG_CFG_VALID 0x0322u, checker admits it with body[12]<=7; 0x320 kept as documented no-op.
## Witness fixes (data_tx_status fw-decide)
fw-pending stride 0x2524 -> 0x252C; fw-usermac CA 0x1A8480+0x380*band+0x1C0*vap+0xA4; validity read as aligned dword at 0x1A8480+0x380*band+0x1C0*vap+0xAC with valid=(v>>16)&0xff (band0/vap0/TID0 = 0x1A852E); class selector 0x1A6C1A unchanged. Fail-safe gating unchanged.
## Tests / pins
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110): module 799885a5...=2,166,524 B; deploy 694ed194...=659,264 B.
- KAT suite KAT_RC=0 (19/19); host harness 55/55 (unknown-key pin moved 0x322->0x323 since 0x322 is now valid).
- Patch 0072: 8,163 B, 210 lines, 12 hunks, 4 files (hi5622_data_tx.c, h2d_frames.h, h2d_frames.c, hi5622_ap_mlme.c); sha 70f4ef38...; forward/reverse identical + git apply --check OK.
## Expected fire evidence
kick row switch=1, notifies one-per-post, no refusal loop (err != -EBUSY); band_ctx_322>=1; fw-decide fw-valid0=1; DTX posts/completed advance; monitor our-BSSID FromDS data (MAC header+Protected+CCMP); client link RX rises; ping both ways.
