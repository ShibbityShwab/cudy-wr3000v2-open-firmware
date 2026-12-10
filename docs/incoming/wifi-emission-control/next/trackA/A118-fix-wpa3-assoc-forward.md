# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round428/fix36b; module 5b7ea749)

STATUS: host-only driver change (NO firmware/device/box contact; fix36b is READ-ONLY instrumentation -
no writes, no firmware patch, no polling).  Base tree = A118 (module 6de1b06c...).  Current module
**5b7ea749...** (2,306,592 B, 111 params); strip-debug deploy **0f23024a...** (718,348 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **15596175...**,
158,759 B / 3826 lines / 98 hunks / 20 files, +2885/-119).

## 0. Round427 truncation evidence and this amendment

Round427 fix36 smoke: the direct-post mac2 sample was all-zero (`sch=0x0/0x00 cons/prod=0/0 drn=1
dfd=0 m1=0 m2=0`) BUT the post-run `a28/data_tx_status.txt` showed the counters had MOVED
(`sch=0x00000b6a/0x01 cons/prod=0/2 drn=0 dfd=2 m1=0x4 m2=0x3`) while A69 eapol_to_client=0; and the
new fix36 `gate2` line was **absent from the capture** (grep count 0) because the long
txclass/mac2 explanatory suffixes consume the data_tx_status buffer before it.

**Fix36b (READ-ONLY):**
1. **Emit the short instrumentation lines FIRST** in `hi5622_data_tx_status()` (before the long
   txclass/mac2 rows), so they can never be truncated out of a capture; the duplicated gate2 emission
   that used to sit after mac2 is removed.
2. **New LAST-SCHED snapshot:** a second read-only sample is taken at the msg1/TX-done point (after the
   bounded re-posts of the direct EAPOL post), stored in a small struct
   (`g2s_n/sch0/scherr/cons/prod/drn/dfd/m1/m2/ev/ms`) and emitted on its own short line so the fire can
   compare the direct-post sample (often zeros) with the post-run scheduler state in one capture.
3. Everything read-only (`hi5622_fw_ram_read` / `hi5622_reg_read_ca`), one read-set per existing
   sample point, no writes, no polling; everything else unchanged (fix21-36 behavior), params 111;
   29-call-site census kept.

## 1. Exact new/changed line formats (emitted FIRST in data_tx_status)

    data-tx gate2: en=%u cnt=%u pend=0x%08x/0x%08x val=0x%02x cls=0x%02x df=0x%08x ac=0x%02x
    data-tx schedlast: n=%u sch=0x%08x/0x%02x cons/prod=%u/%u drn=%u dfd=%u m1=0x%08x m2=0x%08x ev=%u ms=%u

* gate2 = the fix36 direct-post classification (vap+0xDF0/0xDF1 schedule enable/count, per-(uid,TID)
  pending bytes, per-TID validity, class selector, direct flag, band AC0 dfd) sampled at the committed
  direct post.
* schedlast = the SAME scheduler/ring words sampled again at the msg1/TX-done point (n = sample count,
  ms = age of the snapshot, ev = 0x01F3 count); `n>=1` proves the second point ran.
The long txclass/mac2 rows keep their explanatory suffixes (they are now after the short lines).

## 2. Expected first-fire reads (round428)

1. The capture now always contains `data-tx gate2: ...` and `data-tx schedlast: n>=1 ...` as the FIRST
   data-tx lines.
2. **Silent-boot classification (round427 pattern):** gate2 direct-post sample zeros/partial
   (`sch=0/0, cons/prod=0/0`) vs `schedlast` showing the counters moved
   (`sch=0x.../0x01 cons/prod=0/2 drn=0 dfd=2 m1=0x4 m2=0x3`) => the scheduler **does** submit/fetch
   after the direct post (the earlier zeros were a sampling-point artifact), so the gate is NOT "no
   scheduler at all": classify case 2 vs direct-carrier accounting from `en/cnt/pend/val/df` in gate2
   and the schedlast movement (if schedlast submits but no air, the direct post's frame is not in the
   per-(uid,TID) TXQ the fetch consumes, or the fetch/consume timing is after the msg1 window).
3. **Radiating boot:** same fields with the scheduler/ring counters advancing and A69
   eapol_to_client>=1 (153-B FromDS) in the same window; then client msg 1/4 + msg2 -> hostapd msg 3/4
   -> AP-STA-CONNECTED / AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED.
4. Next step after this (last planned instrumentation-only change): the bounded behavior fix (owner
   approval + audit) - case 2 -> order the g0 id 0x22 trigger after the TXQ publish (or the direct
   (user,tid) id 0x22 variant when CA 0x1A8478==1); direct-carrier accounting -> put the class-5 direct
   EAPOL frame into the per-(uid,TID) TXQ accounting (or carry it via the mgmt TX path with the
   data-shape body).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   5b7ea7499e628f2b535e7fed2568ae39bd23b508d5687d197071d1f6a2128cb9 2306592 B
  deploy   0f23024ab39592e32e70aab0cf8aff3d4488dafec587a1c97c54ae3f812cef1e  718348 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix36b/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 86/86 (new fix36b guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 158,759 B, 3826 lines, 98 hunks, 20 files, +2885/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix36b/.

## 4. Pins

new module  5b7ea7499e628f2b535e7fed2568ae39bd23b508d5687d197071d1f6a2128cb9 2306592 B 111 params
new deploy  0f23024ab39592e32e70aab0cf8aff3d4488dafec587a1c97c54ae3f812cef1e  718348 B
patch 0088  1559617587ce420d0d1f36898158f9879b188449e509df4d0b552422f2df30e2 158759 B
            3826 lines 98 hunks 20 files +2885/-119
KAT full 28/28 exit 0 (A68 86/86; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A38-tx-pump-decode; A101/A102/A103; A110/A111/A112
read-only deciders; fix35 decode memo build/audit/a118fix35-decode.md sha c5684fd2; firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
