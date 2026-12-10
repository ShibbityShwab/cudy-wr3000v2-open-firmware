# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round437/fix39d; module b00435b6)

STATUS: host-only driver change (NO firmware/device/box contact; fix39d is READ-ONLY instrumentation -
no writes, no firmware patch, no polling loops).  Base tree = A118 (module 6de1b06c...).  Current module
**b00435b6...** (2,317,272 B, 111 params); strip-debug deploy **e4233932...** (722,708 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **8f1db274...**,
179,390 B / 4293 lines / 99 hunks / 20 files, +3342/-119).

## 0. Round436 fix39c smoke evidence and this amendment

Round436 cls5 line (module f920ecc0, healthy-boot-in-progress):
`data-tx cls5: node=0x00000000 head=0x0015d860 tailp=0x0015d860 dt=0x0101cf48 st=0x00 f28=0 f2c=0
cons=32770 prod=32771 db=0x00008003 sts=0x00008003 dfd=1 cc=0 e4=0 cls=0x00 len=0 fl=0x00
ctl=0x01/0x00/0x00 qual=0 dec=0 nd=12 drn=1 n=12 np=6 nl=6 ev=13 kf=5 kn=4`.
Findings: (a) the cls5 line is FIRST and the np/nl/n contract counters work (np=6 post samples,
nl=6 late refreshes, n=12); (b) head/tailp read as 0x0015d860 (the anchor address itself ->
self-referential) so the tailp/head candidates are not decodable; (c) **dt = u32[0x0015D800] =
0x0101cf48 IS in the PKTRAM CA window** (0x01000000..0x011DFFFF) and is a real node pointer - the
decode only tried tailp/head and missed it.

**Fix39d (READ-ONLY):**
1. **Addressing verified against the proven A59 sampler** (`hap_mgmt_desc_sample()`,
   hi5622_ap_mlme.c): anchors are `A(c) = 0x0015CA08 + 0xDF4 + 0x14*c`, head = u32[A], tail =
   u32[A+4] via `hi5622_fw_ram_read`; c=5 -> head 0x0015D860, tail 0x0015D864; the class-0 data tail
   is u32[0x0015D800] (= A(0)+4); node pointers live in PKTRAM CA 0x01000000..0x011DFFFF and node
   fields are read via `hi5622_reg_read_ca` (+0x0C len/class/flags, +0xCC, +0xE4, +0x30->+0x33 st,
   +0x28, +0x2C).  No address/space change was needed - only the candidate list was incomplete.
2. **dt added as a node candidate:** the decode now tries **dt (u32[0x0015D800]) -> tailp -> head**,
   picking the first that lies in the PKTRAM CA window; when one decodes it sets node/dec=1 and
   evaluates the existing qualification gate (class==5 && flags==0 && len 26..588 && node+0xCC==0 &&
   node+0xE4==0 && node != dt); otherwise dec=0/nd++ and the candidate values stay on the line.
3. **cand marker exposed** (0=none, 1=dt, 2=tailp, 3=head) so the classification is unambiguous.
4. Read-only (`hi5622_fw_ram_read`/`hi5622_reg_read_ca`), no writes/polling; the cls5 line stays
   FIRST; np/nl/n counters unchanged; one sample per committed direct EAPOL post + one on the bounded
   late refresh; everything else (fix21-39c) unchanged, params 111.

## 1. Exact new line format (FIRST in data_tx_status)

    data-tx cls5: node=0x%08x head=0x%08x tailp=0x%08x dt=0x%08x cand=%u st=0x%02x f28=0x%08x f2c=0x%08x
                  cons=%u prod=%u db=0x%08x sts=0x%08x dfd=%u cc=%u e4=%u cls=0x%02x len=%u fl=0x%02x
                  ctl=0x%02x/0x%02x/0x%02x qual=%u dec=%u nd=%u drn=%u n=%u np=%u nl=%u ev=%u kf=%u kn=%u

`cand` = which candidate produced `node` (0=none, 1=dt, 2=tailp, 3=head); the rest as before.

## 2. Expected first-fire reads (round437)

* If `dt` is the only decodable word (as in round436): `cand=1 dec=1 node=dt`, and the D2 fields
  (st/f28/f2c) now report the PKTRAM node's processed markers; qualification is evaluated with the
  documented rule (note: `node != dt` is by design false for the dt candidate, so the EAPOL-class
  node is only `qual=1` when it is reached through tailp/head, i.e. the class-5 ring itself).
* If tailp/head decode: `cand=2/3` and the class-5 node fields decide P2 vs P3 (st==0 => MAC never
  processed; st==0x7 => processed).
* `cand=0 nd>0` on a healthy boot => the class-5 ring anchor still self-references (firmware keeps
  the anchor as the only pointer) - the dt node is then the classification datum (DP/data tail vs
  class-5 EAPOL node identity).
* Sampling contract from round436 to hold: `np` = committed direct EAPOL posts, `nl <= np`,
  `n = np + nl`.
* Then the fix38 Test-A classification: (i) node not decodable / qual=0 + D3 drained => submit-side;
  (ii) qual=1 st==0 dfd==2 => P3/A112 wedge; (iii) st==0x7 + f28/f2c set + no air => P2 MAC rejected/
  decoded desc; (iv) DP copy fetched (m1==m2) but no air => DP-node fetch/emit gate.  Levers L2/L3/L4
  after classification (owner approval + audit).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   b00435b66c617e48062e3c6a77f8c906d84ae843673d8540c1ca01c277a7fac7 2317272 B
  deploy   e4233932c8801ec6411d8833406b1ae7650d84a3ca6f7dec738f8e45b85e6722  722708 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix39d/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 94/94 (new fix39d guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 179,390 B, 4293 lines, 99 hunks, 20 files, +3342/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix39d/.

## 4. Pins

new module  b00435b66c617e48062e3c6a77f8c906d84ae843673d8540c1ca01c277a7fac7 2317272 B 111 params
new deploy  e4233932c8801ec6411d8833406b1ae7650d84a3ca6f7dec738f8e45b85e6722  722708 B
patch 0088  8f1db2749d7d9b67aae1fbf3bebc95bd0fd2f089ef5896aad5dcbec60ba60aec 179390 B
            4293 lines 99 hunks 20 files +3342/-119
KAT full 28/28 exit 0 (A68 94/94; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38-tx-pump-decode; A55j/A59/A60 (class-5 direct path + corrected sampler
hap_mgmt_desc_sample); A101/A102/A103; A110/A111 (P1-P4); A112 (+a112-dp-fetch-stall-decode); A113a;
A115; fix35 memo sha c5684fd2; fix38 memo sha dccd8830; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
