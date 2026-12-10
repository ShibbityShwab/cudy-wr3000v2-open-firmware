# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round440/fix40; module 6bb6c4de)

STATUS: host-only driver change (NO firmware/device/box contact; fix40 is READ-ONLY instrumentation -
no writes, no firmware patch, no polling loops).  Base tree = A118 (module 6de1b06c...).  Current module
**6bb6c4de...** (2,319,264 B, 111 params); strip-debug deploy **509dd909...** (723,672 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **538ca315...**,
183,458 B / 4381 lines / 99 hunks / 20 files, +3430/-119).

## 0. Round439 Test-A evidence and the P2 desc decode

Round439 fire attempt 3 (audited fix39f package, module 69b200e8): healthy AP + msg1 4/4 boot produced
the FIRST decoded cand=1 node with populated D2 markers:
`data-tx cls5: node=0x0101d068 head=0x0015d860 tailp=0x0015d860 dt=0x0101d068 cand=1 st=0x71
f28=0x01d32957 f2c=0x01d20a9f cons=2 prod=3 db=0x00000003 sts=0x00000003 dfd=1 cc=3839 e4=4
cls=0x00 len=0 fl=0x02 ctl=0x01/0x00/0x00 qual=0 dec=1 nd=3 drn=1 n=11 np=6 nl=5 ev=17 kf=5 kn=4`;
A69 eapol_to_client=0 (prot_data=7 fromds=7 to_client=0), client unassociated (auth timeouts).
Reading: the class ring is drained (db==sts==prod==3) with cons=2 one behind, dfd=1, and the decoded
PKTRAM node's status words are NONZERO (P2-style touched node) - but the `+0x0C` decode gives
cls=0x00 / len=0 / fl=0x02, which does NOT match the A59/0x118 layout (u16 len, bits16-23 class,
bits24-31 flags; a class-5 node should read len 26..588, class 5, flags 0).  So either the dt node is
NOT the class-5 EAPOL node (it is the data-tail/DP node - expected, since dt is the data tail) or the
desc fields for that node live elsewhere.

**Fix40 (READ-ONLY):**
1. **+0x0C layout verification** is captured by exposing the raw descriptor-builder words of the
   decoded node: `+0x00/+0x04/+0x08/+0x10/+0x1C/+0x40` (A59/A57 raw offsets) plus `+0x28/+0x2C`
   (already in cls5) and `+0xCC/+0xE4` (already read).  On the round439 node the +0x0C word is
   `cls=0x00 len=0 fl=0x02` => per the A59 layout this is **not a 0x118 class-5 desc node**; the new
   words show whether the mark lives at another offset (`w00/w04/w08/w10/w1c/w40`).
2. **P2 vs P3 decidable:** the desc words + `+0xCC/+0xE4` + D2 (`st/+0x33`, f28/f2c) are all on the
   cls5/cls5d lines; P2 = node touched (st/f28/f2c set, +0x33 nibble 0x7x) but no air; P3 = st==0 /
   untouched while dfd>=1; P4 = ring not drained (st fails to follow prod).
3. **Bounded ONE-STEP class-5 ring walk** (new `cls5d` fields): anchor/ring words
   `A5 = 0x0015CA08+0xDF4+0x14*5 = 0x0015D860` read via fw-RAM (ran/rh = u32[A5], rt = u32[A5+4]);
   if rt or rh lies in the PKTRAM CA window (0x01000000..0x011DFFFF) and differs from the data tail,
   that node's fields are decoded once (`rw=1, r0, rst, rcls, rlen, rfl, rcc, re4`) - so the identity
   of the actually-queued class-5 node is visible next to the dt candidate.
4. Everything from fix39f unchanged: cls5 line FIRST, np/nl/n contract, cand/dec/nd markers, qual=0
   for cand=1, read-only, one sample per committed direct EAPOL post + one on the bounded late
   refresh, params 111.

## 1. Exact new line (emitted SECOND, right after cls5; both before gate2)

    data-tx cls5d: w00=0x%08x w04=0x%08x w08=0x%08x w10=0x%08x w1c=0x%08x w40=0x%08x f28=0x%08x
                   f2c=0x%08x rw=%u ran=0x%08x rh=0x%08x rt=0x%08x r0=0x%08x rst=0x%02x
                   rcls=0x%02x rlen=%u rfl=0x%02x rcc=%u re4=%u

`w00..w40` = raw descriptor-builder words of the decoded node; `f28/f2c` = node +0x28/+0x2C;
`rw` = 1 if a class-5 ring node was decoded (one-step walk); `ran/rh/rt` = anchor word / ring head /
ring tail; `r0` = decoded class-5 ring node; `rst/rcls/rlen/rfl/rcc/re4` = its fields.

## 2. Expected first-fire reads (round440) / classification

* `cls5d rw=1` with `r0` in PKTRAM and `rcls=5 rlen 26..588 rfl=0 rcc=0 re4=0` => the class-5
  EAPOL node IS queued in the ring: compare `rst` (0/0x7) and dfd to split P3 (never processed) vs P2
  (processed/rejected; then w00..w40 decode the desc/rate words to see why the MAC dropped it).
* `rw=0` (rt/rh stay at the anchor 0x0015D860) => no class-5 node in the ring: submit-side (L3)
  evidence regardless of the dt node's fields; the dt node's non-zero st/f28/f2c then describe the
  DP/data-tail node only.
* dt node on the round439 pattern: `w0c cls=0 len=0 fl=0x02` confirms it is not a 0x118 class-5
  desc node; w00/w04/w08/w10/w1c/w40 identify the actual descriptor layout for the P2 decode.
* Contract holds: `np` = committed direct EAPOL posts, `nl <= np`, `n = np + nl`.
* Then Test A classification -> lever L2 (bounded 0x0516 wedge recovery), L3 (mgmt-class ctl[5]
  variant) or L4 (option-B direct (user,tid) id0x22 when CA 0x1A8478==1) with owner approval + audit.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   6bb6c4de42030a0394ce67a72a72dee8148ed00dbce16a9e52b9a7c51c989000 2319264 B
  deploy   509dd909092e8a25f41c7cb904e9620f06a71af7ca982fbd5a903e760d8e7b72  723672 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix40/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 97/97 (new fix40 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 183,458 B, 4381 lines, 99 hunks, 20 files, +3430/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix40/.

## 4. Pins

new module  6bb6c4de42030a0394ce67a72a72dee8148ed00dbce16a9e52b9a7c51c989000 2319264 B 111 params
new deploy  509dd909092e8a25f41c7cb904e9620f06a71af7ca982fbd5a903e760d8e7b72  723672 B
patch 0088  538ca3151a0f50787a121a0664c028b703d5fa19a34ef49ac24eeab7179042d7 183458 B
            4381 lines 99 hunks 20 files +3430/-119
KAT full 28/28 exit 0 (A68 97/97; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38-tx-pump-decode; A55j/A57/A59/A60 (class-5 direct path, raw desc offsets,
corrected sampler); A101/A102/A103; A110/A111 (P1-P4); A112 (+a112-dp-fetch-stall-decode); A113a;
A115; fix35 memo sha c5684fd2; fix38 memo sha dccd8830; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
