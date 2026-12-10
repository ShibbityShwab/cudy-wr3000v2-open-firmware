# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round426/fix34; module 0a176893)

STATUS: host-only driver change (NO firmware/device/box contact; fix34 is READ-ONLY instrumentation -
no writes, no firmware patch, no polling).  Base tree = A118 (module 6de1b06c...).  Current module
**0a176893...** (2,302,924 B, 111 params); strip-debug deploy **2ffa890c...** (716,752 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **c3b34c53...**,
152,696 B / 3684 lines / 97 hunks / 20 files, +2750/-119).

## 0. fix33 result: the bandobj/mctx gate is NOT the silent-boot discriminator

fix33 sampled the mctx/bandobj gate at each committed direct post.  On SILENT boots the whole gate
family is already in the ARMED state:

| sample | e2e | mac (fix33) |
| --- | --- | --- |
| smoke | e2e{ring=0/3 done=0 ev=16} | mac{arm=2 g12=1 gate=0x05010000 cnt=14} |
| fire attempt1 | e2e{ring=0/2 done=0 ev=15} | mac{arm=2 g12=1 gate=0x05010000 cnt=42} |

(arm=2 = MAC started, g12=1 = the 0x0242 may arm, A2 gate word 0x05010000, start counter live.)  So the
DATA-class EAPOL emission suppression is DOWNSTREAM of the bandobj gate - MAC TXQ/DDM scheduler /
class-ring state.

**Fix34 (READ-ONLY):** a new sampler reads the next decode layer down once per committed direct post
using ONLY the existing A110/A111 decode words (hi5622_fw_ram_read / hi5622_reg_read_ca - no writes, no
polling, about 20 reads per post):
* perlink = u32[mctx+0x4B0], publish = u32[bandobj+0x1A00] (bind/publish words);
* per-band scheduler stats at CA 0x001675AC + (u8[bandobj+0xD6C]>>8)*0x10: success counter and the
  last-run error bits (1 submit ok, 2 alloc, 4 HAL build, 8 uid->user, 0x20 post-miss);
* MAC ring controller at perlink+0x410: consumer/producer shadow (+8), doorbell CA (+0x10, read via
  hi5622_reg_read_ca), status CA (+0x14 -> drained = ST low16 == producer), plus the literal
  doorbell/status words 0x40044064 / 0x4004C024;
* band AC0 outstanding count (u32[bandobj+0xDFC]>>8)&0xff and AC0 node status nibble
  (u32[node+0x30]>>24)&0xff (node = u32[bandobj+0xDF4]);
* DP u1t0 MSDU-table cell words m1/m2 at CA 0x01060850+100/+104 (published wptr / device rptr).
mctx resolved as u32[0x171458] + u16[0x172504] (A110 formula).  Exposed as its own short status line
(keeps the direct-eapol row bounded):

    data-tx mac2: per=0x%08x pub=0x%08x sch=0x%08x/0x%02x cons/prod=%u/%u drn=%u dfd=%u
                  st=0x%08x db=0x%08x n33=%u m1=0x%08x m2=0x%08x

Everything else unchanged (fix21-33 behavior), params 111; the green_ap arm still posts via
hi5622_frame_post_phase (29-call-site census kept).

## 1. Exact new decider fields (data-tx mac2 line)

per u32[mctx+0x4B0] (per-link bind); pub u32[bandobj+0x1A00] (band publish); sch per-band scheduler
success counter / last-run error bits; cons/prod MAC ring consumer/producer shadow; drn drained
(ST == producer); dfd band AC0 outstanding count; st/db literal status/doorbell words; n33 AC0 node
status nibble; m1/m2 DP u1t0 cell published wptr / device rptr.
Plus the existing e2e{ring,done,ev} and mac{arm,g12,gate,cnt} on the direct-eapol row and the txclass
boot-class line.

## 2. Expected first-fire reads (round426)

1. Each boot prints "data-tx mac2: ..." for the direct EAPOL post(s); compare a radiating vs silent
   boot: expect divergence in sch error bits / consumer-producer / drn / dfd / n33 / m1/m2 even though
   mac{arm=2 g12=1 ...} is identical.
2. If mac2 is identical too, the gate is below these words (MAC HW TXQ/DDM scheduler state not in the
   current host-readable map) - next round: targeted decode of the class-5 announce-timeout/quarantine
   family.
3. On a radiating boot: A69 eapol_to_client>=1 (153-B FromDS; round416 min=max=155) -> client msg 1/4
   + msg2 -> hostapd msg 3/4 -> AP-STA-CONNECTED / AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   0a176893d18b71eab44e0bf3c88383d552b89f777a863c4b679dc35c12ca78f4 2302924 B
  deploy   2ffa890c551110fa11fb4c38580b8e5d7f2f3243609a9cf62387b4aed4ed1468  716752 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix34/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 84/84 (new fix34 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 152,696 B, 3684 lines, 97 hunks, 20 files, +2750/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix34/.

## 4. Pins

new module  0a176893d18b71eab44e0bf3c88383d552b89f777a863c4b679dc35c12ca78f4 2302924 B 111 params
new deploy  2ffa890c551110fa11fb4c38580b8e5d7f2f3243609a9cf62387b4aed4ed1468  716752 B
patch 0088  c3b34c53d7340b646194d0b5a91eee4ac620e40b4fd3b531a8dc5b727ae5d896 152696 B
            3684 lines 97 hunks 20 files +2750/-119
KAT full 28/28 exit 0 (A68 84/84; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; wifi-band1-start TABLES T1/T2/T5 (CA 0x4AF0C, key 0x0242); a110-dp-onair-decode;
a111-mac-ring-decode; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
