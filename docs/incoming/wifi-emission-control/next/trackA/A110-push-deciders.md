# A110 - corrected station-record witness (mctx derivation) + three read-only DP-push deciders (host)

STATUS: host-only; params 110; no new module param; no firmware writes; no device access in this lane.
Read: build/audit/a110-dp-onair-decode.md sha 129bbb78 (58 lines + extracts 01-03; Q1: the A109 mctx=0 row
is a decider bug; Q2: the DP MSDU is DMA-fetched but never becomes a MAC TX request/PPDU, stop at/after
the firmware per-link class-ring push FUN_000a7044).  Base tree: A109 module bab2a8bd 2,196,316 B /
110 params, patch 0080 2505c575.  Change: patch 0081 over hi5622_data_tx.c (read-only witnesses only).

## 1. Decode verdict this patch implements

Q1 [V] The A109 fw-submit mctx=0x00000000 row was a DECIDER BUG: it did
hi5622_fw_ram_read(0x00119758) (reading the class-0 object word0, which is 0) instead of resolving
mctx = u32[0x00171458] + u16[0x00172504].  The same boot printed mctx=0x00119758, bandobject=0x0015CA08,
perlink=0x00174BF0 and helper=0x010067A8 (83.98 s), and the end-of-fire capture still has them (object at
0x119758, class00 word0=0).  The record IS present: per-VAP link record at perlink+0x150 = 0x010067A8
(only writer: the g0/id1 key-0x0064 VAP-create).  The old +0x190 row read slot id 0x40's slot (legit 0)
and must be labelled as such, never "record missing".

Q2 [V] The device DMA-fetches the host DP MSDU (MSDU cell {0x8447e000,0x29,0x29}, u1t0 w=41 r=41) but
the payload never becomes a MAC TX request/PPDU (the fire air census: only 23 data frames, one 98-B
protected to client, no 132-B ping product).  The firmware submit path FUN_000b89c4 returns 0
unconditionally after FUN_000a7044, so every drop inside the class-ring push is silent.  Highest-value
host-readable gates: band[0x14] (CA 0x15CA1C; if 1, AC0 data nodes are dropped at log 0x2DE), the AC0
per-link ring ctrl indices/doorbell/status (ctrl = perlink+0x410, doorbell CA 0x40044064, status CA
0x4004C024), and the DP MSDU cell delta vs the ring producer.  A109 live values: all pre-push gates green
(pending 0xA44, usermac=client, valid0=1, class=1, band[0xDF0]=1, handler 33x) but the air has no PPDU.

## 2. A110 changes (patch 0081; hi5622_data_tx.c only; line anchors are the new tree)

A. Corrected record witness chain (fw-submit row; :2617-2758)
1. Replaced the fixed-address read with the decode derivation: slot0 = fw(0x00171458) (:2623),
   base = fw(0x00172504) & 0xffff (:2624), mctx = slot0 + base (guard 0x100000..0x217fff);
   bandobj = fw(mctx+0x4B8), perlink_a = fw(mctx+0x4B0), perlink_b = fw(bandobj+0x1A00),
   helper = fw(mctx+0x4AC); b2/b5 from reg_read_ca(helper)/(helper+4) as before;
   off = 4*((b2<=0x1B ? b2 : b2-0x30)+0x54) (valid ids gated 0..0x1B / 0x40..0x4B);
   rec = fw(perlink_a+off); rec190 = fw(perlink_a+0x190) [slot id 0x40]; recb2/recb5 =
   record-object bytes +2/+5 via reg_read_ca(rec)/(rec+4).  All reads are gated by
   windows_programmed/bar0 and fail-safe (0/0xffffffff -> 0), exactly like the existing witness.
2. The fw-submit row keeps every existing field (class, vap_f1, vap_uid, S, station_rec0/1, vap_4ac, ac,
   ring_ctl4/5) and now prints slot0= base= mctx= bandobj= perlink_a= perlink_b= helper= b2= b5= off=
   rec= rec190(slot0x40)= recb2= recb5= (:2733).
   Expected in the next fire (A109/A108 values): slot0=0x00119758 base=0x0 mctx=0x00119758
   bandobj=0x0015CA08 perlink_a==perlink_b=0x00174BF0 helper=0x010067A8 b2=0x00 b5=0x00 off=0x150
   rec=0x010067A8 rec190=0 recb2=0 recb5=0.  PASS = helper!=0 && perlink_a==perlink_b &&
   rec==helper && rec190==0; if helper==0 fall back to rec!=0 with its +2/+5 bytes 0.

B. Three read-only DP-push deciders (new data-tx fw-push row; :2740)
3. D1 scheduler stats: addr = fw(0x001675AC + u8[bandobj+0xD6D]*0x10) (the FUN_0008F120 per-band
   stats base; u8 read from the aligned word at bandobj+0xD6C); prints +0 success counter, +4, +8 and
   the +0xC last-run error bits (1 = submit returned 0/ok, 2 = alloc, 4 = HAL build, 8 = uid->user,
   0x20 = post-miss; log 0x34A/0x34F set no bit) plus dSched = delta across status prints.
4. D2 push gate: band14 = fw(bandobj+0x14) (CA 0x15CA1C; FUN_000a7044 pre-push gate - if 1, AC0 data
   nodes are dropped at log 0x2DE), perlink_pub = fw(bandobj+0x1A00), AC0 ctrl = perlink_a+0x410 with
   u16 consumer (low of ctrl+8) / producer (high of ctrl+8), dProd delta, ctrl base (+0xC), doorbell
   CA (+0x10), status CA (+0x14), the two CA values read via reg_read_ca(0x40044064 / 0x4004C024),
   and band[0xDFD] outstanding + band[0xDF4]/[0xDF8] AC0 list head/tail.
5. D3 read-back-after-fetch: the user1/TID0 DP MSDU-table cell {ring_devva, wptr, rptr} at CA
   0x01060850 + 12*(tid+8*user) = +96, printed as raw dwords plus wptr/rptr low16 and dRptr delta.
6. Deltas use host-memory snapshot fields in struct hi5622_data_tx (d1_sched_prev, d2_prod_prev,
   d3_rptr_prev, bool push_snap_valid; :312-320) updated once per status print; the firmware is only
   read.  No TX/gate behavior, no payload/protect/TXE change, no firmware write, no user_add/0x07D2
   re-post, no new H2D frame.

## 3. Deciders for the next fire (read the dedicated data_tx_status sysfs row)

| decider | field | A110 pass | if it fails |
| --- | --- | --- | --- |
| mctx resolved | fw-submit mctx | 0x00119758 (slot0 0x00119758 + base 0) | derivation/guard wrong |
| record chain | fw-submit perlink_a/perlink_b/helper | a==b=0x00174BF0, helper=0x010067A8 | window/AP state changed |
| record present | fw-submit rec/rec190 | rec==helper (0x010067A8), rec190=0 (slot id 0x40 only) | re-read decode (writer CA 0x44D66) |
| scheduler progress | fw-push D1 sched/dSched/err | dSched>0 across a post or err bit 1; report any other err bit | if dSched=0 and err=0: nothing built (D1/desc path); if err bits: identify stage |
| push gate | fw-push D2 band14 | 0 (open) | if 1: AC0 data dropped at 0x2DE - next lane = writer of band[0x14] |
| ring push | fw-push D2 prod/dProd vs db/st | producer advances >=1 per post; status/consumer follows | producer static = push never happens (D2 gate/drop) |
| MSDU fetch vs request | fw-push D3 rptr/dRptr vs prod | rptr advances with producer static => fetched but no request (push/MAC drop) | if both advance, request reached the ring |
| band list | fw-push head/tail/dfd | head!=tail or dfd>0 right after a post | request never linked |

Expected A109/A108-shaped boot: mctx=0x00119758, bandobj=0x0015CA08, perlink_a==perlink_b=0x00174BF0,
helper=0x010067A8, b2=0, b5=0, off=0x150, rec==helper, rec190=0, recb2=recb5=0; D1 counter delta 0
vs rising per post with possible +0xC error bits; D2 band[0x14] expected 0 or 1; D3 rptr delta vs
producer.  Then A111 fixes the identified stop (band[0x14] writer/class-ring consumer if D2 fails, or
the desc/payload-pointer/ring-full path if D2 shows a producer that never moves).

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module 32cd56f9e0ca501294756bdb98fccbc62a25e16a9179c0e10d285b468130334c size 2200296
  deploy 654d24794a3e89f34bbb964324f089541b8d5a84157d9ac964ec234459bc2a4b size 672496
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: the new fw-submit and fw-push format strings are in the .ko; 110 params, no new
  param.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 34/34 incl. the
  new A110 guard (mctx derivation strings, guard, fw-submit/fw-push formats, D1 base + band[0xD6D],
  band[0x14] line, D3 cell CA, delta expressions, and NO literal 0x00119758 read); the A109 guard was
  updated to the new fw-submit row layout; A106a/A106c/B1/A106c-ii/A107/A108 guards intact.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0081 check: new file (base = A109 tree state), forward/reverse both reproduced byte-identically
  through git apply --check/apply/-R:
  patches/0081-a110-push-deciders.patch sha
  9910786596912f90b227d6e5319a83f40e076f31a7f236a9877e7c3b22504613, 9,102 B, 196 lines,
  3 hunks, 1 file (hi5622_data_tx.c), diffstat +124/-45.

## 5. Scope / untouched

No new module parameter (110), no firmware/device writes, no build/linux-kbuild/waves/ change, no git
commit, no new H2D frame, no TX/gate behavior change, no pre-CCMP/Protected-bit/TXE change, no
user_add/0x07D2 re-post.  Only hi5622_data_tx.c changed (patch 0081); KAT test source
tools/stockparity_kat_a68.c gained the A110 guard and the A109 row-layout update; evidence pin in
evidence/A110-pins.txt.

## 6. Pins

module 32cd56f9e0ca501294756bdb98fccbc62a25e16a9179c0e10d285b468130334c size 2200296 params 110
deploy 654d24794a3e89f34bbb964324f089541b8d5a84157d9ac964ec234459bc2a4b size 672496
base hi5622_data_tx.c 07424d652ddb057c491a2805929b1f23efd7c54e1aec8d8ece9479ca9cc6294d
new  hi5622_data_tx.c cb805251e15e42eb8e6306655ec9cdb0e7acaece1ea633405b50c2d0fb36a96f
patch 0081 9910786596912f90b227d6e5319a83f40e076f31a7f236a9877e7c3b22504613 size 9102 lines 196 hunks 3 files 1
KAT_RC=0 (28/28 blocks; A68 34/34 incl. A110 guard; tools/stockparity_kat_a68.c sha 956f29771f463abdd58ca02f00cc7bf57ffd2ce3260acf9f1746b71b1799f03e)
harness 55/55 PASS
