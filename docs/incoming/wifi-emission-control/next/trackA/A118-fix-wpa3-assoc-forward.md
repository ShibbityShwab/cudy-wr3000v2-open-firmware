# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round434/fix39; module 5b8f4f06)

STATUS: host-only driver change (NO firmware/device/box contact; fix39 is READ-ONLY instrumentation -
no writes, no firmware patch, no polling loops).  Base tree = A118 (module 6de1b06c...).  Current module
**5b8f4f06...** (2,316,256 B, 111 params); strip-debug deploy **6ca11ddf...** (722,384 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **c717d6e8...**,
176,670 B / 4227 lines / 99 hunks / 20 files, +3276/-119).

## 0. fix38 Test A and this amendment

fix38 decode memo (build/audit/a118fix38-decode.md sha dccd8830): the class-5 direct EAPOL carrier (the
one that radiated in rounds 398/405/407/409/416) does NOT create a FUN_0008F120 HAL/DP node - it
submits via its own chain CA 0xBFE54 -> B8528 -> 0x93C70 -> B7334 -> desc builder CA 0xA7234/B739C ->
CA 0xA7044 class-5 ring push+doorbell.  A radiating-qualifying node requires class==5, flags==0,
len 26..588, node+0xCC==0, node+0xE4==0, node != data tail u32[0x0015D800]; class-5 anchor
0x0015D860, ring ctrl literal 0x001750C8.  The round433 in-window schedlast/mac2 numbers describe the
DP-ring copy only, so they cannot prove the class-5 EAPOL node was fetched/emitted (A112 wedge
signature: per-AC dfd==2 with node+0x33 nibble 0 = MAC consumer never processes the node).

**Fix39 (READ-ONLY, Test A):** a new in-window class-5 carrier sampler is sampled at **each committed
direct EAPOL post** (and refreshed on the bounded late-refresh path), exposed on a new short line
emitted FIRST with the other instrumentation lines:

    data-tx cls5: node=0x%08x tail=0x%08x st=0x%02x f28=0x%08x f2c=0x%08x cons=%u prod=%u
                  db=0x%08x sts=0x%08x dfd=%u cc=%u e4=%u cls=0x%02x len=%u fl=0x%02x
                  ctl=0x%02x/0x%02x/0x%02x qual=%u drn=%u n=%u ev=%u kf=%u kn=%u

Fields: **D1** class-5 anchor 0x0015D860 head (`node`), data tail u32[0x0015D800] (`tail`), node
qualification (`qual`: class==5 && flags==0 && len 26..588 && cc==0 && e4==0 && node != tail);
**D2** node+0x33 status nibble (`st`), node+0x28 (`f28`), node+0x2C (`f2c`); **D3** class-ring ctrl
at perlink+0x410: cons/prod shadow, doorbell CA value (`db`), status CA value (`sts`), drained
(`drn` = (sts&0xffff)==prod); **D4** per-AC dfd (AC0, the A112 2-node cap side); **D6** ctl class
bytes used at submit (`ctl` = ctl[4]/ctl[5]/ctl[7]; the CA 0x60860 fallback stamps ctl[7]=0x50 with
mgmt_ctl_parity=0), 0x01F3 count (`ev`) and kick frames/notifies (`kf`/`kn`).  All reads via
hi5622_fw_ram_read / hi5622_reg_read_ca only; anchors/pointers guarded; no writes, no polling loops;
everything else (fix21-38) unchanged, params 111.

## 1. Expected first-fire reads / classification (round434)

The cls5 line is captured in-window at every committed msg1 direct post.  Classification:
* **(i) D1 absent (no valid node / qual=0) + D3 drained** => the class-5 direct node never entered the
  class-5 ring -> **submit-side** issue (ctl class/parity variant, L3 in the memo);
* **(ii) D1 present (qual=1) + D2 st==0 + D4 dfd==2** => MAC never processed the class-5 node ->
  **P3 / A112 wedge** class (L2 bounded 0x0516 recovery / L5 fw instrumentation);
* **(iii) D2 st==0x7 + f28/f2c set + no air** => MAC processed and rejected/decoded the desc ->
  **P2** (next decode: desc builder CA 0xA7234 rate/desc words +0xCC/+0xE4);
* **(iv) DP copy fetched (m1==m2) but no air** => DP-node fetch/emit gate.
Additional discriminators: `ctl=0x01/0x00/0x50` expected for the data-class direct frame (A27 fill +
fallback stamp); `drn`/cons/prod watch the class-ring controller; `n` shows the sample count;
`ev/kf/kn` track TX-done/kick progress.

## 2. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   5b8f4f06f32355427a3918a4c5766e6793c6c867fb169f04749e0c13cb9f0217 2316256 B
  deploy   6ca11ddf7a0a6766dceccfeb84f8c33a884d82bfd585b70f5452f1c449bb672f  722384 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix39/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 91/91 (new fix39 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 176,670 B, 4227 lines, 99 hunks, 20 files, +3276/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix39/.

## 3. Pins

new module  5b8f4f06f32355427a3918a4c5766e6793c6c867fb169f04749e0c13cb9f0217 2316256 B 111 params
new deploy  6ca11ddf7a0a6766dceccfeb84f8c33a884d82bfd585b70f5452f1c449bb672f  722384 B
patch 0088  c717d6e82b8379ca5b843f7061ebe0ec7e05fdcddebfe8a977c4c15ea28324c2 176670 B
            4227 lines 99 hunks 20 files +3276/-119
KAT full 28/28 exit 0 (A68 91/91; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38-tx-pump-decode; A55j/A59/A60 (class-5 direct path + corrected sampler);
A101/A102/A103; A110/A111 (P1-P4 consumer classification); A112 (+a112-dp-fetch-stall-decode);
A113a; A115; fix35 decode memo sha c5684fd2; fix38 decode memo sha dccd8830; firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
