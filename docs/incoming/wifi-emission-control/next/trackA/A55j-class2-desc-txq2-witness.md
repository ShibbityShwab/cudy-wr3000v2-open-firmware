# A55j - W-CLASS2 / W-DESC2 / W-TXQ2 read-only witnesses (settle H1 vs H2 vs H3)

STATUS: host-only. READ-ONLY witness-only patch: no lever, no new param (params stay 109), no wire/register/firmware write, no timers/workqueues; default behavior byte-identical. Rows are added to the A55h/A55i in-window snapshot path and emitted BEFORE the bandstage page-filling block.

## 1. Context
A55i proved the data-class descriptor reaches/moves the TXQ list but nothing radiates; the firmware stop point is the per-AC DMA-ring push + producer doorbell inside FUN_000A7044 (CA 0xA7044) - after that the descriptor is in SMAC/DMAC hardware and no firmware path re-validates desc+0xCC (rate) or desc+0xE4 (format). The decoders also found that (b) the A55i W-CLASS read the WRONG rate-context slot (hard-coded idx 0/1 instead of the per-uid slot idx = u8[CPU 0x0014BF24+8*uid+2]), and (c) the live descriptor is the per-AC list TAIL (anchor band+0xDF4+0x14*AC head, band+0xDF8+0x14*AC tail). A55j instruments all three.

## 2. W-CLASS2
Row tx-witness class2: source=.. n=.. slot@BF2C=<u32 CPU 0x0014BF2C> idx=<byte2> alloc=<byte3&8> scan_st1=<count of idx 0..63 with st==1> live[st=.. 3c=.. 7c=.. 108=.. 140=.. 2b9=.. 2ba=.. 2ff=.. 32a=.. rate3=.. ac=.. bind=508/50C/510]. Reasons: slot-record-zero (record 0), ctx-init-never-ran (no st==1 in the scan), live-idx-st=xx (live idx not initialised), no-inwindow-sample. st=(u32[CA 0x0018B34C+0x514*idx+0x30])>>24; +0x2B9/+0x2BA from the +0x2B8 word, +0x2FF from the +0x2FC word, +0x32A from the +0x328 word. Compact rate entry = 3 bytes at ctx+0x360+0x14*ac with ac=u8[CPU 0x10650C] (expect 0 for TID0). Binding words +0x508/+0x50C/+0x510 (expect +0x50C == user CA).

## 3. W-DESC2
Row tx-witness desc: source=.. n=.. per AC 0,1,2,3,5: ac<AC>{h=first t=last cls=.. cnt=.. rate=.. fmt=.. pl=.. 60/61/64=..} or ac<AC>{h=.. t=.. reason=no-tail-or-not-pktram}. first=u32[0x0015CA08+0xDF4+0x14*AC], last=u32[+0xDF8+0x14*AC]; when last is a sane PKTRAM CA (0x01000000..0x011DFFFF) read via hi5622_reg_read_ca: cls=desc+0x0E, cnt=(u16[desc+0x62]>>7)&0x7F (count-1 field), rate=u16[desc+0xCC], fmt=u16[desc+0xE4], pl=u32[desc+0x5C], 60/61/64 bytes.
- Expected A55i state (class-0 data request): cnt=0x3F, cls=0, rate=0x0000, fmt=0x0000. Management-direct nodes normally carry rate=0x0040.

## 4. W-TXQ2 (r0 bug fixed)
Row tx-witness txq2: source=.. n=.. B=<u32[CPU 0x0015E408]> then for EVERY sample (fixed AC order 0,1,2,3,5): s<i>=ac0/<head>/<tail>/<count>/ac1/../ctl=<+0x00,+0x04,+0x08,+0x0C> hp=<host-producer byte> dc=<dev-consumer byte> db=<producer doorbell> cs=<consumer index>. The A55i code read band+0x1A00+0x410 directly (wrong); the fix is B=u32[band+0x1A00] (CPU CA 0x0015E408; expect 0x00174BF0 band0, 0x00175A18 band1) then ctrl=B+0x410+0x28*AC (== CPU 0x00175000+0x28*AC). Reason: band-obj-unresolved when B is out of 0x00100000..0x002FFFFF. The MMIO producer-doorbell (+0x10) and consumer-index (+0x14) pointers are dereferenced read-only via hi5622_reg_read_ca when in 0x40000000..0x4FFFFFFF; 0 prints when unresolved.

## 5. W-LS and sampler
Log-store id filter unchanged at 28 ids - it already carries every id requested (0x2CD/0x2D4/0x2DE/0x2E5/0x2F1/0x309/0x30F/0x317/0x321/0x32C/0x332 plus the earlier set), and logstore-window always prints mode/state/seq/ids. Sampling reuses the A55h/A55i mechanism: capture at the peer bind and at each data/EAPOL msg1 witness, <=16 static snapshots, no timer/workqueue/allocation; rows emitted first in h2d_status.

## 6. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 70eaca2c5afbf11359778579e6a2ba42da30148efb41a05d79b5a2de6b983099 (2,069,836 B); strip-debug deploy b67c75725a6fb6c8a11c2892c4324f002596834fc4b453458b1b3c938bdf6e9b (631,316 B).
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24, A55g 17/17, A55h 15/15, A55i 10/10 + new A55j 12/12 (row formats/reason tokens/wrong-slot scan/descriptor extraction/r0-fix formula/log ids/no-write); host harness 55/55; A55c guard PASS.
- Patch 0038: 8,422 B, 222 lines, 3 hunks, 1 file (h2d_send.c); forward/reverse identical; git apply --check OK.

## 7. Expected raw row shapes (round318-a55j acceptance)
h2d_status (first rows):
  tx-witness class2: source=in-window n=<1..16> slot@BF2C=<hex> idx=<n> alloc=<0|8> scan_st1=<n> live[st=.. 3c=.. 7c=.. 108=.. 140=.. 2b9=.. 2ba=.. 2ff=.. 32a=.. rate3=.. ac=0 bind=..,..,..]
  tx-witness desc: source=in-window n=<N> ac0{h=.. t=.. cls=.. cnt=.. rate=.. fmt=.. pl=.. 60/61/64=..} ac1{..} ac2{..} ac3{..} ac5{..}
  tx-witness txq2: source=in-window n=<N> B=<hex> s0=ac0/<h>/<t>/<n>/ac1/../ctl=..,..,..,.. hp=.. dc=.. db=.. cs=.. s1=...
  (plus the existing class/txq-window/logstore-window/ringctl-state rows from A55h/A55i)
dp_tx_status: tx-witness ringctl-state row remains.

## 8. Fire plan (round318-a55j) and deciders
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module. One attended cold boot, no rmmod, recovery armed.
- D-NOCTX: class2 scan_st1=0 / reason=ctx-init-never-ran or slot-record-zero -> the rate context was never initialised (H1 wrong-slot/invalid context).
- D-CLASS0 vs D-CLASSN: live idx st/selectors; class-0 (rate3=0, no class binding) vs class>=1.
- D-DESC: desc rate/fmt on the class-0 data tail: both 0x0000 (and cnt=0x3F) => the descriptor was built with a zero vector (H1); rate/fmt nonzero but no air => H2/H3.
- D-TXQ2: producer doorbell (db) vs consumer index (cs) and ctrl hp/dc: producer advanced + consumer static => HW never fetched (H2); consumer==producer and count not shrinking => completion lost / no PPDU (H3).
- D-AIR unchanged (131-B FromDS to the client at 2437 in the msg1 window + client EAPOL RX).
