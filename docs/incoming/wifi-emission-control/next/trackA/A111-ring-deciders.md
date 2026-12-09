# A111 - ctrl-pointer consumer witness (D2-corrected) + last-pushed class-node/ring deciders (D4) (host)

STATUS: host-only; params 110; no new module param; no firmware writes; no device access in this lane.
Read: build/audit/a111-mac-ring-decode.md sha 4ab6544d (63 lines + extracts 01-03; verdict: the class-ring
consumer is NOT stalled - live doorbell 0x40044064 == live status 0x4004C024 == 0x8001; A110 ctrl+0x08 is
the pre-last-push snapshot; the stop is MAC-side AFTER descriptor consumption).  Base tree: A110 module
32cd56f9 2,200,296 B / 110 params, patch 0081 99107865.  Change: patch 0082 over hi5622_data_tx.c
(read-only witnesses only).

## 1. Decode verdict this patch implements [V]

- The class-ring consumer advanced: end-of-fire doorbell (CA 0x40044064) == status (CA 0x4004C024) ==
  0x8001.  The A110 ctrl+0x08 word (0x8000) is the consumer shadow BEFORE the last push: FUN_000d1a6c
  refreshes it from the status register only at the START of each push, so cons=prod-1 by construction.
- A110 dProd=65534 is a phase-bit wrap = +6 pushes; init 0/0/0 -> 0x8001 proves N pushes, N mod 8 = 5,
  and the live status proves N consumes.  The ring is drained, not stalled.
- The vendor host sends nothing per publish (no MAC register, no H2D in the data phase); no host
  kick/BA/AC-enable write is missing.  The MAC consumed the AC0 class nodes (sched4=0x24 handler runs,
  err=0, band[0xDFD]=1) yet no protected FromDS data PPDU exists -> the failure is in MAC TX
  processing/format after ring consumption (ranked: per-user TX context/key/BA/rate ineffective; or the
  firmware-built 0x118-B descriptor is rejected; or the MAC AC0 queue is not enabled in hardware).
- Host DP publish/fetch/doorbell are all green; the deciders below separate a MAC-side drop from a
  ring/host issue.

## 2. A111 changes (patch 0082; hi5622_data_tx.c only; line anchors are the new tree)

A. D2-corrected consumer witness (existing data-tx fw-push row; :2698-2719)
1. The doorbell/status CAs are now taken from the ctrl block pointers instead of the literals:
   db = reg_read_ca(fw(ctrl+0x10)) (expect 0x40044064 for AC0),
   st = reg_read_ca(fw(ctrl+0x14)) (expect 0x4004C024),
   drained = ((st & 0xffff) == prod) where prod = high16 of the ctrl+0x08 index word (:2715).
   The two literal CAs are kept as fallback fields (litdb/litst); the row prints
   dbca/stca/db/st/drained/litdb/litst plus the previous cons(shr)/prod/dProd/base/dfd/head/tail.

B. D4-new class-node + ring-token row (new data-tx fw-node row; :2792)
2. dfd = fw(band+0xDFD) (byte in the aligned word at +0xDFC), head = fw(band+0xDF4),
   tail = fw(band+0xDF8).  The AC0 list head IS the last pushed node CA (A110 fire: head==tail==
   0x0101d068, PKTRAM).  When head is in the PKTRAM CA window (0x01000000..0x011DFFFF) the node is read
   read-only: +0x00, +0x0C, +0x20 (HW desc dev-VA), +0x28, +0x2C, +0x33 (status byte, nibble printed
   as nib), +0x34/+0x36/+0x3A (MAC TX stats; unaligned offsets read through the aligned words at
   +0x30/+0x34/+0x38), +0x5C, +0x62 (flags byte), +0xE8 (payload pointer/dev-VA).
3. The 4 host-readable class-ring tokens are read at CA 0x4164CC/0x4164D0/0x4164D4/0x4164D8 (region-1
   window) and printed in the same row (ring{...}).
4. All reads are gated by windows_programmed/bar0 and fail-safe (0 on invalid pointers/range); nothing
   is written to the device or firmware RAM.  Buffer headroom: the rows are appended to the dedicated
   4096-B data_tx_status sysfs buffer (A109 full output was 1,793 B; the new fw-node row is ~0.35 KB, so
   the total stays under 4 KB) - read a28/data_tx_status.txt for the deciders; the cfg80211_status
   embedding may truncate its tail as before.

C. Untouched: no TX/gate/payload/protect/TXE/ring behavior change, no firmware write, no new H2D frame,
   no user_add/0x07D2 re-post.  Params stay 110.

## 3. Deciders for the next fire (P1-P4 separation)

| decider | fields | meaning |
| --- | --- | --- |
| P1 consumer healthy | fw-push prod/st/drained/dfd | post -> prod+1, status follows (drained=1), dfd drains to 0 = consumer healthy; stop is later (P2/P3) |
| P2 MAC processed and rejected the desc | fw-node n33(byte +0x33), n34/n36/n3a change across a post while no air frame appears | MAC processed the class node and rejected/aborted the TX: firmware/MAC-side (next step: firmware-patch proposal to the owner - instrument FUN_000a7044 push / FUN_00091bb4 reaper counters + node+0x33 status nibble in host-readable fw RAM; decode the 0x40044000/0x4004C000 enable+key write sites) |
| P3 MAC never processed the desc | dfd stays >=1, node n33/n34 unchanged, while st follows prod | descriptors drained from the ring but never reached MAC processing: firmware scheduler/MAC queue side |
| P4 ring/host issue | st fails to follow prod (drained=0) | only then a ring/doorbell/host fix is justified |

Supporting expected A110-shaped values: fw-push D2 dbca=0x40044064 stca=0x4004C024 db=st=0x00008001,
drained=1, cons(shr)=0x8000, prod=0x8001, base=0x004164CC, dfd=1, head=tail=0x0101d068; fw-node node=
0x0101d068 with n20 = HW desc dev-VA (nonzero), nE8 = payload dev-VA, n33 status nibble logged.
D1/D3 (scheduler counter/err, MSDU cell wptr/rptr) unchanged from A110 for the cross-check.

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module 20be382a7450cdf9e6fa541b84d336097f69bbbbfd7f34d6a690705f4a4c31b4 size 2202536
  deploy da61e79f27af4ed4cebdb61da7785a7183bea492a55edcf7dc1703c809b20b43 size 673912
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: the new data-tx fw-node format string and the D2-corrected drained fields are in
  the .ko; 110 params, no new param.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 35/35 incl. the
  new A111 guard (ctrl-pointer db/st reads, drained expression, fw-node format, the four ring-token CA
  reads, PKTRAM head range, node +0x33 extraction, +0xE8 read, D2-corrected row fields).  A106a/A106c/
  B1/A106c-ii/A107/A108/A109/A110 guards intact.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0082 check: new file (base = A110 tree state), forward/reverse both reproduced byte-identically
  through git apply --check/apply/-R:
  patches/0082-a111-ring-deciders.patch sha
  a3c58ddf81f4e422b40e139b03ee3357164e5847a39e167d0d497d667372978e, 5,590 B, 98 lines,
  4 hunks, 1 file (hi5622_data_tx.c), diffstat +57/-6.

## 5. Scope / untouched

No new module parameter (110), no firmware/device writes, no build/linux-kbuild/waves/ change, no git
commit, no new H2D frame, no TX/gate behavior change, no pre-CCMP/Protected-bit/TXE change, no
user_add/0x07D2 re-post.  Only hi5622_data_tx.c changed (patch 0082); KAT test source
tools/stockparity_kat_a68.c gained the A111 guard; evidence pin in evidence/A111-pins.txt.

## 6. Pins

module 20be382a7450cdf9e6fa541b84d336097f69bbbbfd7f34d6a690705f4a4c31b4 size 2202536 params 110
deploy da61e79f27af4ed4cebdb61da7785a7183bea492a55edcf7dc1703c809b20b43 size 673912
base hi5622_data_tx.c cb805251e15e42eb8e6306655ec9cdb0e7acaece1ea633405b50c2d0fb36a96f
new  hi5622_data_tx.c 62f112ee13145365740d1c355c05cc3d4e977feeb08113ce5118c3886cf741c1
patch 0082 a3c58ddf81f4e422b40e139b03ee3357164e5847a39e167d0d497d667372978e size 5590 lines 98 hunks 4 files 1
KAT_RC=0 (28/28 blocks; A68 35/35 incl. A111 guard; tools/stockparity_kat_a68.c sha 519ee73d1646634d8fee4568d7b3f668b0a9ebf76f52d555bc65d1ac4a246866)
harness 55/55 PASS
