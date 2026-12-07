# A55h - in-window witness capture (fix the A55g zero/unavailable rows)

STATUS: host-only. READ-ONLY witnesses only: no lever, no new param (params stay 109), no H2D frame, no register/firmware write, no timers/workqueues; default behavior byte-identical. The goal is that the next green-lane fire POPULATES the class/queue rows (or states the exact failing precondition).

## 1. What was wrong (A55g fire, per row)
The A55g rows were only read from the POST-RUN h2d_status, after the lane/window teardown: W-CLASS read all zeros (idx0/idx1 st=0x00, selectors 0), W-TXQ/W-LS printed SKIPPED/unavailable, RINGCTL printed zeros. The contexts (rate_ctx, band queues, logstore, peer ring) are only valid/alive DURING the association+msg1 window, so post-run reads cannot witness them.

## 2. Sampler design (bounded, read-only, clean lifetime)
New hi5622_h2d_witness_capture(ctx) in h2d_send.c, called: (a) from the data-tx peer-binding path (process context, after user_add and before the cfg80211 notify/msg1) and (b) from the first-EAPOL-msg1 witness path (atomic; only MMIO reads - no sleeps, no allocation). It stores up to H2D_WITNESS_MAX_SAMPLES=16 snapshots in one static array; after 16 entries it stops. There is no timer/workqueue and no allocation, so teardown/unload is unchanged and there is no use-after-free path. Rows print source=in-window with the sampled values when a snapshot exists, else source=post-run with the explicit reason.

## 3. W-CLASS debug/fix
Read path verified: same helper (hi5622_fw_ram_read, aligned 4-byte words) as the WORKING W3B ctx4 read at CA 0x0011975C. The row now also samples that reference CA as a mapping sanity check (ref=...): if ref==0 the row prints reason=read-mapping-unavailable (so an all-zero read cannot be confused with a zero context). Base/stride kept from the decode (DAT_000E1068 = CPU CA 0x0018B34C, stride 0x514, idx 0/1; +0x33 status gate FUN_000E106C). If both status bytes are 0 the row prints gate=st0 explicitly. The 6-byte rate descriptor still requires the undecoded FUN_000CF110 pointer transform, so the row prints the raw block selectors + desc=unavailable (no guessed format byte). Field set: +0x33 st, +0x3C/+0x108/+0x140/+0x508 selectors, +0x2B8/+0x2CC/+0x2FC/+0x304/+0x328 gate words.

## 4. W-TXQ / W-LS / W-RINGCTL fixes
- W-TXQ: a new tx-witness txq-window row prints source/samples plus first/last per-class count/head/tail and ring0 words from the in-window samples + moved flag. Per sample: band0 CPU CA 0x0015CA08; count u8[band+0xDFD+0x14c] (aligned word +0xDFC, byte 1), head u32[band+0xDF4+0x14c], tail u32[band+0xDF8+0x14c], FUN_000A7044 object words 0..4 at band+0x1A00+0x410+0x28c. When no sample exists the row states reason=no-inwindow-sample/window-not-programmed.
- W-LS: the sample also captures the log-store head/tail/cur/nofree/seq/mode and the bounded 28-id hit string (same reader as the existing row); the new tx-witness logstore-window row ALWAYS prints mode/state/seq/hits (mode=0/empty is printed as such, not as no-gate), with reason=hcc-unavailable when ctx->hcc is NULL/not armed. The existing post-run logstore rows stay.
- W-RINGCTL: the ctl byte7 & 0xE0 is sampled IN-WINDOW from the peer user1/TID0 host MSDU ring (devva 0x84078000, 8-B entries) via hi5622_dp_tx_ringctl(); the new tx-witness ringctl-state row prints the sampled per-entry masks, deposit=seen/none, or reason=peer-ring-not-bound-at-sample / no-inwindow-sample / window-not-programmed. The existing dp_tx_status ringctl row stays.

## 5. Row contracts on a green lane
- W-CLASS: source=in-window samples>=1 ref!=0 and idx0/idx1 st/selectors/gate words; gate=st0 if the +0x33 gate is 0; read-mapping-unavailable if the reference read fails.
- W-TXQ: source=in-window with samples, moved flag, first/last count/head/tail/ring0.
- W-LS: source=in-window mode/state/seq/hits (always printed).
- W-RINGCTL: source=in-window per-entry byte7&0xE0 + deposit=seen/none.
All rows degrade to an explicit reason; no row can be all-zeros without a reason.

## 6. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module dbb65af57f0a59a6974f19a784c00a9f30cc3989af48da2b00a406fd631fa930 (2,059,136 B); strip-debug deploy 8c5d206a6b5ffad89915653d505bc6698d5a9fe2817e5309716bdf2d9047b8a1.
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24, A55g 17/17 + new A55h 15/15 (sampler/source/reasons/rows/bounds/lifetime/no-write); host harness 55/55; A55c runtime-gate guard PASS.
- Patch 0036: 11,512 B, 310 lines, 8 hunks, 3 files; forward/reverse identical; git apply --check OK.

## 7. Fire plan (round316-a55h)
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this read-only window-witness module. One attended cold boot, no rmmod, recovery door armed, monitor state 4 for D-AIR. Capture points: the data-tx peer bind (assoc) and every msg1 (up to 16 samples). Expected on a green lane: W-CLASS source=in-window samples>=1 with idx0/idx1 status+selectors; W-TXQ source=in-window with counts/lists/ring0 (movement during msg1 posts -> descriptor reached the handoff); W-LS source=in-window mode/state/seq/hits; W-RINGCTL source=in-window with deposit=seen/none. Deciders: D-CLASS (format 0-4 class 0 vs 5/6/10 class>=1 from the raw selectors/gate words), D-GATE (28-id hits / logstore state / queue movement), D-QUEUE (handoff reached vs drop below), D-AIR unchanged. If a row still says post-run/no-inwindow-sample, the capture points did not run (report which capture point was reached via the existing msg1/peer-bind lines) - it will not silently read as zeros.
