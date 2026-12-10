# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round438/fix39e; module 5b454261)

STATUS: host-only driver change (NO firmware/device/box contact; fix39e is READ-ONLY instrumentation -
no writes, no firmware patch, no polling loops).  Base tree = A118 (module 6de1b06c...).  Current module
**5b454261...** (2,317,300 B, 111 params); strip-debug deploy **d9a86593...** (722,708 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **5a18fa69...**,
179,812 B / 4299 lines / 99 hunks / 20 files, +3348/-119).

## 0. Round437 audit B1 (fix39d) and this amendment

a51-verify round437: fix39d selected `node = datalast` (cand=1) when the data-tail word is in PKTRAM,
but the node-field block was entered only if `(node && node != datalast)` - false by construction for
cand=1 - so it took the `else { c5_nd++; }` path: node fields never read, dec=0, nd incremented.  The
smoke confirmed it: `node=0x0101d068 dt=0x0101d068 cand=1 qual=0 dec=0 nd=12` with all D1/D2 fields
zero.

**Fix39e (READ-ONLY):** the cand=1 (dt) candidate is the **selected** node and is now decoded
unconditionally: the guard is `(node && (node != datalast || c5_cand == 1u))`, so the
`node != datalast` exclusion now applies only to the tailp/head fallbacks (cand 2/3) - where it was
intended to avoid treating the data tail as a ring node.  For cand=1 the node fields are read at dt via
`hi5622_reg_read_ca` (+0x0C len/class/flags, +0xCC, +0xE4, +0x30 -> +0x33 nibble, +0x28, +0x2C),
`dec=1` is set (the pointer is PKTRAM-valid and the reads decode), and the existing qualification gate
is evaluated (class==5, flags==0, len 26..588, node+0xCC==0, node+0xE4==0, node != dt).  **Note:** the
gate requires `node != dt`, so for the dt candidate `qual` stays 0 **by definition** - that is the
documented semantics; dec=1 plus the D2 markers are the Test-A datum.  cand=2/3 decode as before.
Everything else unchanged (fix21-39d): cls5 line FIRST, literal np/nl/n sampling contract, read-only,
one sample per committed direct EAPOL post + one on the bounded late refresh, params 111.

## 1. Line format (unchanged; cand=1 semantics now meaningful)

    data-tx cls5: node=0x%08x head=0x%08x tailp=0x%08x dt=0x%08x cand=%u st=0x%02x f28=0x%08x f2c=0x%08x
                  cons=%u prod=%u db=0x%08x sts=0x%08x dfd=%u cc=%u e4=%u cls=0x%02x len=%u fl=0x%02x
                  ctl=0x%02x/0x%02x/0x%02x qual=%u dec=%u nd=%u drn=%u n=%u np=%u nl=%u ev=%u kf=%u kn=%u

`cand=1` now yields `node=dt dec=1` with the D2 markers populated; `qual=0` for cand=1 is expected
by design (node == dt).  `cand=2/3` (tailp/head) still require node != datalast and can produce
`qual=1`.

## 2. Expected first-fire cls5 reads (round438, priority: radiating boot + client association)

* `cand=1 dec=1 node=dt` on the round436/437 pattern: D2 markers (st/f28/f2c) now report the data-tail
  node's processed state; if `st==0` while dfd==2 the A112 wedge class (P3) applies to the node the
  firmware does track; if `st==0x7` + f28/f2c set and no air, the node was processed (P2 guard).
* `cand=2/3` and `qual=1`: class-5 ring node present - classify P2 vs P3 from D2 (st==0x7 vs 0) and
  D4 (dfd==2).
* `cand=0 nd>0`: anchor/tail self-references persist; the dt node remains the only classification
  datum - and the absence of a class-5 ring node is itself the submit-side (L3) evidence.
* Contract check: `np` = committed direct EAPOL posts, `nl <= np`, `n = np + nl`.
* Then Test A classification -> lever L2 (bounded 0x0516 wedge recovery), L3 (mgmt-class ctl[5]
  variant) or L4 (option-B direct (user,tid) id0x22 when CA 0x1A8478==1) with owner approval + audit.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   5b4542611b9f33a000b980af03487690cf0a0c025bd70f5e05acd510e87c982b 2317300 B
  deploy   d9a8659309696abaeca7a0e6605bbb1c028a98b221e9bb1795c72545684f058f  722708 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix39e/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 95/95 (new fix39e guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 179,812 B, 4299 lines, 99 hunks, 20 files, +3348/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix39e/.

## 4. Pins

new module  5b4542611b9f33a000b980af03487690cf0a0c025bd70f5e05acd510e87c982b 2317300 B 111 params
new deploy  d9a8659309696abaeca7a0e6605bbb1c028a98b221e9bb1795c72545684f058f  722708 B
patch 0088  5a18fa6994dee2a72ee7eafeffc097eed2e977b8823c6c2aac8bd50d4963fe98 179812 B
            4299 lines 99 hunks 20 files +3348/-119
KAT full 28/28 exit 0 (A68 95/95; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38-tx-pump-decode; A55j/A59/A60 (class-5 direct path + corrected sampler);
A101/A102/A103; A110/A111 (P1-P4); A112 (+a112-dp-fetch-stall-decode); A113a; A115; fix35 memo sha
c5684fd2; fix38 memo sha dccd8830; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b;
hostapd 2026.08.07~831364bf.
