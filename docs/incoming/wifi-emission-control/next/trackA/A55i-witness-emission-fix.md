# A55i - witness emission fix (rows must reach the RAW snapshots) + MON diagnostic note

STATUS: host-only. READ-ONLY. No new param (params stay 109), no lever, no H2D frame, no register/firmware write, no timers; default behavior byte-identical.

## 1. Diagnosis (why the payload/rows were missing in the A55h fire)
The A55h sampler DID run (raw a28/h2d_status contained source=in-window samples=5 and the CA 0x001198E4 sanity ref read nonzero, so the read mapping worked). But the four witness rows were emitted AFTER h2d_bandstage_show(). The bandstage block alone nearly fills PAGE_SIZE (the A55g fire had already shown the page saturated by bandstage); with the A55h rows appended, only the first short class header fit at the end of the page: the idx0/idx1 payload was truncated and the txq-window/logstore-window/ringctl-state rows printed into a zero-length remainder (invisible). So this was a page-budget/ordering bug, not a resolver bug.

## 2. Fix
- Ordering: h2d_witness_show() now runs BEFORE h2d_bandstage_show() in h2d_status_show, i.e. the dense witness rows are the first rows of the attribute (the same snapshot path as the working w3b/w3b-ext rows). They therefore always fit.
- Class row: single delimited line: tx-witness class: source=in-window|post-run samples=N ref=<hex> idx0[st=.. 3c=.. 108=.. 140=.. 508=.. g=+0x2B8,+0x2CC,+0x2FC,+0x304,+0x328] idx1[...] + one of: gate=st0 (both status bytes 0), reason=read-mapping-unavailable (ref reads 0), reason=ref-ok-selectors-zero (mapping works, block reads 0), or reason=no-inwindow-sample/window-not-programmed; ended by desc=unavailable (rate_ctx descriptor layout not decoded; raw selectors shown). No header-only form exists.
- W-TXQ: tx-witness txq-window: source=... samples=N moved=0/1 first{c=... ht=...} last{... r0=...} or reason=no-inwindow-sample/window-not-programmed. Sampled per window from band0 CA 0x0015CA08: count u8[band+0xDFD+0x14c], head/tail at band+0xDF4/+0xDF8+0x14c, FUN_000A7044 object words at band+0x1A00+0x410+0x28c.
- W-LS: tx-witness logstore-window: source=... samples=N mode=0x.. state=empty|list|cur|list+cur seq=0x.... ids=<hits> or reason=hcc-unavailable; ALWAYS printed (mode=0/empty is printed, not omitted).
- W-RINGCTL: in h2d_status (ringctl-state: source/samples/masks/deposit=seen|none or reason) AND in dp_tx_status (tx-witness ringctl-state: source=in-window samples=N <masks> deposit=.. or reason=not-sampled-window). Bytes: peer user1/TID0 host MSDU ring devva 0x84078000, 8-B entries, byte 7 & 0xE0 via hi5622_dp_tx_ringctl().

## 3. MON diagnostic (item 3) - constraint limitation
The fire MON row is produced by the WRAPPER (build/linux-kbuild/waves/.../assoc-final-fire-lineA.sh), not by the driver tree. This phase is restricted to writing the tree and explicitly forbidden from editing fire scripts, so the MON input printout (flags rc, chan rc, readback, radiotap, beacon-state, prefire-state) could NOT be added here. Stager action: append those six inputs to the existing MON row line in the wrapper (no logic change); the driver has no MON-state input to print. This is flagged so the round317 report does not expect a driver-side MON change.

## 4. Verification
- Builds: two clean builds byte-identical (CC=63 warnings=0 errors=0, ALL GATES PASS, params=109). Module 863ea57169ce6db80ad7442f8e5f9216696f5c35a657118b9f20d534489d9469 (2,061,360 B); strip-debug deploy d4fdb54ce20ec8f0ab93bb8e0839e123e09d9cd50923342c4cdf1862490a7008 (626,756 B).
- KATs: 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24, A55g 17/17, A55h 15/15 + new A55i 10/10; host harness 55/55; A55c runtime-gate guard PASS.
- Patch 0037: 3,719 B, 101 lines, 5 hunks, 3 files (h2d_send.c, hi5622_dp_txrx.c/h); forward/reverse identical; git apply --check OK.

## 5. Expected RAW row shapes on the next green lane (acceptance criterion)
h2d_status (first rows, before bandstage):
  tx-witness class: source=in-window samples=<1..16> ref=<hex, nonzero expected> idx0[st=.. 3c=.. 108=.. 140=.. 508=.. g=..,..,..,..,..] idx1[...] [gate=st0 | reason=ref-ok-selectors-zero | reason=read-mapping-unavailable] desc=unavailable (...)
  tx-witness txq-window: source=in-window samples=<N> moved=<0|1> first{c=..,..,..,.. ht=..,..} last{c=..,..,..,.. ht=..,.. r0=..,..,..,..,..}
  tx-witness logstore-window: source=in-window samples=<N> mode=0x.. state=<empty|list|cur|list+cur> seq=0x.... ids=<id:arg,...|none>
  tx-witness ringctl-state: source=in-window samples=<N> <up to 8 masks> deposit=<seen|none>
dp_tx_status:
  tx-witness ringctl-state: source=in-window samples=<N> <masks> deposit=<seen|none>
When no sample exists each corresponding row prints source=post-run/window-not-programmed/not-sampled-window + reason, never silence.

## 6. Fire plan (round317-a55i)
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this read-only emission-fix module. One attended cold boot, no rmmod, recovery armed, monitor state 4 for D-AIR. Acceptance: the raw a28/h2d_status.txt and a28/dp_tx_status.txt contain the four rows above with real values or explicit reasons (the A55h failure mode - header-only/silent rows - is gone). Deciders unchanged: D-CLASS (format class 0 vs >=1 from raw selectors/gate words), D-GATE (28-id hits / logstore state / queue movement), D-QUEUE (handoff reached vs drop below), D-AIR. Stager: add the MON input printout to the wrapper MON row (section 3).
