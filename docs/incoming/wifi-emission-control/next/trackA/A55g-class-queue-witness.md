# A55g - read-only class/queue witnesses (no lever)

STATUS: host-only. READ-ONLY witnesses only: no new config key, no H2D frame, no register/firmware write, no new param (params stay 109), default behavior byte-identical. This is the round315-a55g witness patch the payload/handoff decode asked for before choosing any rate lever.

## 1. Corrections context (build/audit/a55f-next-lever-decode.md)
The A55f F1 rate-word conclusion was likely a NO-OP: FUN_000D6326 returns 0 for PHY class 0 at CA 0xD640A BEFORE the user+0x328 return (0xD6474-0xD6482); the filler computes class = DAT_000EE84C[FUN_000E5820(uid,TID)] (CA 0xEE6AA; table CA 0x10BB5E = 00 00 00 00 00 01 02 01 02 01 03 01 02, ids 0-4 -> class 0); class 0 also clears req+0x95 bit6 (0xEE710-0xEE724) so FUN_000ED394 never runs and req+0xB4=0. The A55f fire witnessed only user_32A/u328, never the class or req+0xA0 - so the rate-vector hypothesis is NOT refuted. The class is the next open item to measure, hence WITNESS-ONLY.

## 2. W-CLASS (read-only, aligned, bounded)
Row tx-witness class: in h2d_status. For idx 0 and 1 of the STATIC rate-context array (FUN_000E1030 returns CPU CA 0x0018B34C + 0x514*idx; FUN_000E106C requires u8[ctx+0x33]==1):
- +0x33 status (byte), +0x3C, +0x108, +0x140 (u32 block selectors), +0x508 (u32 band table ptr);
- +0x2B9/+0x2BA (bytes of the +0x2B8 word), +0x2CC, +0x2FF (byte 3 of the +0x2FC word), +0x304, +0x32A (byte 2 of the +0x328 word) - the FUN_000CF110 case inputs.
The 6-byte rate descriptor at the selected block requires the FUN_000CF110 pointer transform, which the decode did NOT resolve; the row therefore prints the raw block selectors and desc=unavailable (explicitly, no guessed format byte). If the context is unreadable the row degrades to unavailable/SKIPPED. The fire analyst maps the raw bytes: format 5/6/10 -> class 1/2/3; 0-4 -> class 0.

## 3. W-TXQ (queue/DMA state sampling)
Row tx-witness txq-state: samples= n, moved(cnt/list/ring)= flags, first/last snapshots. Per sample (band0 = CPU CA 0x0015CA08): per class c=0..3 count u8[band+0xDFD+0x14c] (aligned word at +0xDFC, byte 1), list head u32[band+0xDF4+0x14c], tail u32[band+0xDF8+0x14c], and the FUN_000A7044 handoff object words 0..4 at band+0x1A00+0x410+0x28c. Sampling: one read-only sample per h2d_status read, bounded to H2D_TXQ_MAX_SAMPLES=16; no timer/workqueue (no async lifetime risk); moved flags compare every sample against the first. A descriptor that reached the handoff shows a nonzero count/list and/or ring-word movement during the msg1 posts.

## 4. W-LS (log-store) and W-RING
- The W4 id filter now carries the 21 A55f ids plus the decode data-path ids 0x2CD/0x2D4/0x2DE/0x2E5/0x2F1/0x309/0x30F (28 total); the existing logstore row prints hits, and a new tx-witness logstore-ids: row lists them. A new tx-witness logstore-state: row ALWAYS prints mode/state/seq/ids so an empty store with mode=0 cannot read as no-gate-fired. All read-only.
- W-RING: hi5622_dp_tx_ringctl() (read-only) returns the peer user1/TID0 host MSDU ring entries 0..7 ctl byte7 & 0xE0 (the device processed magic; devva 0x84078000, 8-B entries), printed as tx-witness ringctl: u1t0=... in dp_tx_status (deposit proof independent of rptr). It returns unavailable when the peer ring is not bound; no writes.

## 5. Default-off / no-write proof
Params stay 109; no new param, no config key, no wire frame, no register/firmware write. The A55g KAT source guard asserts h2d_send.c contains no hi5622_fw_ram_write(/hi5622_reg_write( and the row labels/indices above; the A55c runtime-gate guard still passes. Two clean builds are byte-identical (module b498045bd13b864459ce3892de8bc86773c981f3e23091967ddbb30266752d72, deploy 46a80c3607861ea2f59290752602354030404fb078cff29b4a6dfa3a1d405f93), so the default line is unchanged.

## 6. Verification
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24 + new A55g 17/17 (b1d extraction/format + source guard for rows/offsets/bounds/no-write); host frame/gate harness 55/55.
- Patch 0035: 11,962 B, 318 lines, 14 hunks, 5 files; forward/reverse identical; git apply --check OK.

## 7. Fire plan (round315-a55g) and deciders
Line: frozen A55f package (module/deploy/pins per fire.log, urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this read-only witness module. One attended cold boot, no rmmod, recovery door armed, monitor state 4 required for D-AIR.
- D-CLASS: W-CLASS idx0/idx1 status and raw selectors/bytes -> the runtime class for (uid1,TID0). Class 0 (format 0-4) vs >=1 (5/6/10) decides whether the F1 rate-word path can ever matter.
- D-GATE: any hit in the 28-id store, or logstore mode/state plus D-QUEUE movement -> the filler/handoff gate fired (C2 confirmed); fix that gate.
- D-QUEUE: W-TXQ count/list/ring movement during the msg1 posts -> the descriptor reached the FUN_000A7044 handoff; no movement + no abort id + no air -> a drop below the handoff (next: MAC descriptor/TX-FIFO consumer decode).
- D-AIR unchanged: 131-B FromDS to the client at 2437 in the msg1 window + client EAPOL RX. D-CFG (F1 consumed: user_32A bits0+2 mask, u328=0x0EFF) and the A55f gate block unchanged.
