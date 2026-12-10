# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round441/fix41; module 4aaf908b)

STATUS: host-only driver change (NO firmware/device/box contact; fix41 = READ-ONLY submit-path decoders
+ ONE bounded behavior option behind a NEW module parameter, DEFAULT OFF = byte-inert).  Base tree =
A118 (module 6de1b06c...).  Current module **4aaf908b...** (2,322,296 B, **params 113**); strip-debug
deploy **dac9eb95...** (725,068 B).  params 113 = 111 + **CLS5_MGMT_CLASS** + **CLS5_MGMT_CLS** (both
default 0; owner approval recorded in D256 before firing).  ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **3731acdc...**, 188,096 B / 4479 lines / 100 hunks / 20 files, +3521/-119).

## 0. Round440 evidence: rw=0 submit-side signature

Round440 fire attempt 4 (audited fix40 module 6bb6c4de): HEALTHY msg1 boot (A33 eapol_posts=4
eapol_tx=4 msg1=4 msg3=0 ap_ready=1 stalled=0 preattach=0 recovered=1 client_eapol_rx=1; A69
ap_beacons=183 fromds=3 prot_data=3 eapol_to_client=0; auth_to_client=5 vs auth_from_client=62;
client not associated) produced:

    cls5:  node=0x0101cf48 head=0x0015d860 tailp=0x0015d860 dt=0x0101cf48 cand=1 st=0x71
           f28=0x01cd6ecd f2c=0x01cc641e cons=32770 prod=32771 db=0x8003 sts=0x8003 dfd=1
           cc=3839 e4=4 cls=0x00 len=0 fl=0x02 ctl=0x01/0x00/0x00 qual=0 dec=1 nd=4 drn=1
           n=11 np=6 nl=5 ev=15 kf=5 kn=4
    cls5d: w00=0x0101ce28 w04..w40=0 f28=0x01cd6ecd f2c=0x01cc641e rw=0 ran=0x0015d860
           rh=0x0015d860 rt=0x0015d860 r0=0 ...

On a boot where msg1 posts/tx COMPLETED the class-5 ring walk finds NO class-5 node (rw=0;
anchor/head/tail stay at 0x0015D860) and the dt node's descriptor words are mostly zero.  rw=0 has
reproduced on three healthy/quiet boots (fire1, fire2, fire4).  That is the fix40 submit-side
signature: our direct-EAPOL posts do NOT create a class-5 direct ring node even though the mgmt-path
EAPOL carrier posts/completes msg1.

## 1. (A) READ-ONLY submit-path decoders added (data-tx cls5p: line, emitted after cls5/cls5d)

Decoded chain (fix38 memo): class-5 direct submit CA 0xBFE54 -> B8528 -> 0x93C70 -> B7334 -> desc CA
0xA7234/B739C -> CA 0xA7044 push+doorbell; ring ctrl literal 0x001750C8 (A59).  The new line exposes,
one sample set per committed direct post (plus the bounded late refresh):

* ring ctrl raw words ctrl=w0/w4/w8/wC/w10 at 0x001750C8 (fw-RAM read; no writes);
* anchor adjacent words anchor=w8/wC/w10 at 0x0015D868/+C/+10 (identity/queue side);
* host carrier counters: posts = EAPOL msg1 posts seen by the mgmt carrier, applied = posts with the
  L3 override applied, parity (mgmt_ctl_parity), mode (data_tx_notify_mode);
* ctl class bytes ctl=ctl4/ctl5/ctl7 of the posted EAPOL wire (data-class = 01/00/50; with the L3
  override = 01/<CLS5_MGMT_CLS>/50) - the read-only answer to which ctl byte selects the class-5
  direct path and what our posts carry.

Analysis from code/decode: the fix22 mgmt-path carrier (himg_build_hcc_mgmt_tx_data with
hp.ctl_fill=1, parity=0 -> the CA 0x60860 fallback body stamps ctl[7]=0x50 and class 5) is the
carrier that posts msg1; the class-5 direct ring push (CA 0xA7044) is entered through that same
g0-id6 handler, but on our boots the class-5 anchor/head/tail remain at the anchor value (rw=0), i.e.
either the push is gated by a ring-ctrl/per-link state we do not arm, or the descriptor never
qualifies for that ring.  The cls5p words make that decideable next fire (ctrl words vs anchor
adjacent words vs ctl class).

## 2. (B) L3 bounded class experiment - NEW module params, DEFAULT OFF

* CLS5_MGMT_CLASS (uint, 0644, default 0) - experiment enable; CLS5_MGMT_CLS (uint, 0644, default 0)
  - the MGMT class value written to ctl[5].
* When enabled, the fix22 mgmt-path EAPOL carrier (hi5622_mgmt_tx_eapol_host_sme) posts unicast EAPOL
  msg1 with the proven A27 fill class bytes ctl[4]=0x01, ctl[5]=CLS5_MGMT_CLS while the EAPOL DATA
  bytes stay intact (the body-sanity guard ran before the override; only ctl bytes change), so the
  mgmt queue (which provably radiates) carries the EAPOL payload.
* Bounded: only EAPOL msg1 posts, one post per msg1, no loops, no new register writes beyond the
  existing post path, parity=0 A27 fill as already proven.
* Default 0 is provably inert: both params are zero-initialised and the override is inside
  if (hi5622_cls5_mgmt_class); the wire is byte-identical to fix40 when disabled (KAT clause).
* Counters: mgmt_eapol: ... cls5=<posts>/<applied> (posts seen / override applied).

## 3. Exact new line format

    data-tx cls5p: ctrl=0x%08x/0x%08x/0x%08x/0x%08x/0x%08x anchor=0x%08x/0x%08x/0x%08x
                   posts=%u applied=%u parity=%u mode=%u ctl=%02x/%02x/%02x

(and the existing mgmt_eapol: row gains cls5=%u/%u.)

## 4. Expected first-fire reads (round441)

* CLS5_MGMT_CLASS=0 (default): everything identical to fix40 (byte-inert); the new cls5p line shows
  posts>=1 applied=0 ctl=01/00/50 and the ring ctrl/anchor words - the raw submit-path state for the
  rw=0 signature.
* CLS5_MGMT_CLASS=1 [CLS5_MGMT_CLS=0/1]: applied>=1 ctl=01/<cls>/50; expectation: either A69
  eapol_to_client>=1 (the mgmt queue radiates the EAPOL payload - then client msg1/msg2 -> hostapd
  msg3 -> AP-STA-CONNECTED/AUTHORIZED/CONNECTED) or a new cls5p diagnostic showing the ring words
  change (the push path is entered but gated) - both outcomes classify the submit-side gate.
* Contract: np = committed direct EAPOL posts, nl <= np, n = np + nl.

## 5. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=113,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   4aaf908b3f34b3c57d264201b3535670c90481bfeb1bb6e68dd815cc165171f6 2322296 B
  deploy   dac9eb9509ba0ad692dfccb30075235bd5b15b65e24ccafd49e25e2a6f156faf  725068 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix41/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 98/98 (new fix41 guard incl. default-off inertness), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 188,096 B, 4479 lines, 100 hunks, 20 files, +3521/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix41/.
* build.sh EXPECT_PARAMS updated 111 -> 113 (A118-fix41 params; comment records the reason).

## 6. Pins

new module  4aaf908b3f34b3c57d264201b3535670c90481bfeb1bb6e68dd815cc165171f6 2322296 B 113 params
new deploy  dac9eb9509ba0ad692dfccb30075235bd5b15b65e24ccafd49e25e2a6f156faf  725068 B
patch 0088  3731acdc6da7235f71700af3a498288439d40bd66bd75ddd108d60bda944ed59 188096 B
            4479 lines 100 hunks 20 files +3521/-119
KAT full 28/28 exit 0 (A68 98/98; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38-tx-pump-decode; A55j/A57/A59/A60; A101/A102/A103; A110/A111 (P1-P4);
A112 (+a112-dp-fetch-stall-decode); A113a; A115; fix35 memo sha c5684fd2; fix38 memo sha dccd8830;
D256 (owner approval for the L3 param-gated experiment); firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
