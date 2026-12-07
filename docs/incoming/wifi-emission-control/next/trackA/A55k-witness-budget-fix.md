# A55k - witness page-budget fix (critical rows can no longer be truncated)

STATUS: host-only. READ-ONLY instrumentation fix: no lever, no new param (params stay 109), no wire/register/firmware write, no timers; default behavior byte-identical. All A55j values/offsets are unchanged - only the emission/paging changed.

## 1. Problem
The A55j witness rows exceeded the h2d_status PAGE_SIZE budget: the later bandstage rows (A55 W3B / w3b-ext / CFG inputs) and the A51 in-run witness row were truncated (A55 CFG unavailable -> CFG_OK=0 -> INVALID). The A55j rows themselves were fine; the emission order/size was not.

## 2. Budget design
Emission order in h2d_status_show is now:
1) h2d_critical_show() - FIRST, short, always fits: W3B FIELD row (user_ca/uid/f1/ff/103/106/fc/104/ctx18c; the raw-dump line is dropped here and remains in the later bandstage copy), w3b-ext row (b18/b1a/b1c/b1d/b20/b21/b40/b44/u50/b7c/u90/u94/u328/b32a/b32d/e/f/ctx4), and tx-witness cfg: user_32A/user_328 (readable from the same resolved user object). Total ~530 B.
2) h2d_witness_show() - the bounded witness block, hard cap H2D_WITNESS_BUDGET=1536 with explicit early-return checks after the desc / txq2 / txq-window groups (never a negative scnprintf size; every write uses PAGE_SIZE - pos): class (~150 B), class2 (~220 B), desc (~300 B, AC0 full + AC1/2/3/5 compact), txq2 (~350 B, FIRST+LAST sample only, fixed AC order), txq-window (~150 B), ringctl-state (~90 B), logstore-window (~140 B).
3) bandstage/live rows fill the remainder (their tail may still truncate on a full page, but the critical rows above are duplicated early and cannot be lost).
Removed: the all-N TXQ2 sample loop and the all-sample row duplication; added reason tokens (slot-record-zero, ctx-init-never-ran, live-idx-st, r=no-tail, band-obj-unresolved, peer-ring-not-bound, hcc-unavailable, no-inwindow-sample, ref-ok-selectors-zero).

## 3. Row order and expected lengths
h2d_status, first rows: header/state lines; then
  tx-witness w3b: user_ca=.. uid=.. f1=.. ff=.. fc=.. 104=.. 103=.. 106=.. ctx18c=.. (~200 B)
  tx-witness w3b-ext: b18=.. b1a=.. b1c=.. b1d=.. b20=.. b21=.. b40=.. b44=.. u50=.. b7c=.. u90=.. u94=.. u328=.. b32a=.. b32d/e/f=.. ctx4=.. (~240 B)
  tx-witness cfg: user_32A=0x.. user_328=0x.... (~90 B)
  tx-witness class: source=.. samples=.. ref=.. i0[...] i1[...] [gate=st0|reason=..] desc=unavailable (..) (~170 B)
  tx-witness class2: src=.. n=.. slot=.. idx=.. alloc=.. scan1=.. st=.. 3c=.. 108=.. 140=.. 32a=.. rate3=.. ac=.. bind=..,..,.. (+reasons) (~220 B)
  tx-witness desc: src=.. n=.. ac0{h= t= cls= cnt= rate= fmt= pl=} ac1{..} ac2{..} ac3{..} ac5{..} (~300 B; reasons inside)
  tx-witness txq2: src=.. n=.. B=.. first=ac0/h/t/n/... ctl=..,..,..,.. db=.. cs=.. last=... (~350 B; reason=band-obj-unresolved/no-inwindow-sample)
  tx-witness txq-window: .. (~150 B), tx-witness ringctl-state: .. (~90 B), tx-witness logstore-window: mode/state/seq/ids (~140 B)
Total critical+witness ~2000 B << PAGE_SIZE; the block is hard-capped at 1536 B and the critical rows alone are ~530 B.

## 4. Guarantee
W3B, w3b-ext, A55 CFG inputs and the A51 in-run witness can no longer be truncated by the witness block: the first two are emitted BEFORE any witness/bandstage row and are recomputed from the same resolved object; the CFG row is emitted in the same early block; the A51 in-run witness/pre snapshot is produced outside this attribute (wrapper/box-out path) and is unaffected. The only data that can truncate now is the tail of the later bandstage copy, which duplicates early-covered fields.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 782a9e23a759cf975798798d12db076fd523614a88479aacd80ae31e53dd4e20 (2,071,892 B); strip-debug deploy 17ad9a284f99a4e4d3c172bdac4a4ec0ab86de91e5de1a73e72c7c07a3660005 (632,364 B).
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24, A55g 17/17, A55h 15/15, A55i 10/10, A55j 12/12 + new A55k 18/18 (budget macro <=2048, order, TXQ2 first+last only, reasons, no writes); host harness 55/55; A55c guard PASS.
- Patch 0039: 14,703 B, 341 lines, 3 hunks, 1 file (h2d_send.c); forward/reverse identical; git apply --check OK.

## 6. Fire plan (round319-a55k)
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module. One attended cold boot, no rmmod, recovery armed. Acceptance: raw a28/h2d_status.txt starts with the W3B/w3b-ext/CFG rows and then the bounded witness block with real values or explicit reasons; A55 CFG row present -> CFG_OK can be 1; the decisive A55j rows (class2/desc/txq2) are present together with the previously truncated rows. Deciders unchanged (D-NOCTX/D-CLASS0/D-CLASSN/D-DESC/D-TXQ2/D-AIR).
