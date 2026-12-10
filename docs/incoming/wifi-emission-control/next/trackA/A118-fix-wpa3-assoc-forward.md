# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round435/fix39b; module efeefa3e)

STATUS: host-only driver change (NO firmware/device/box contact; fix39b is READ-ONLY instrumentation -
no writes, no firmware patch, no polling loops).  Base tree = A118 (module 6de1b06c...).  Current module
**efeefa3e...** (2,316,932 B, 111 params); strip-debug deploy **051d97e6...** (722,568 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **ee72c378...**,
178,064 B / 4266 lines / 99 hunks / 20 files, +3315/-119).

## 0. Audit B1 evidence (round434) and this amendment

a51-verify round434: the fix39 class-5 D1/D2 sampler read
`node = u32[0x0015D860]` `hi5622_fw_ram_read(0x0015D860)` and only decoded when
`node >= 0x01000000 && node < 0x01200000`; the smoke line showed `node=0x0015d860` (the anchor
address itself), so the D1/D2 block was skipped: st/f28/f2c/cc/e4/cls/len/fl were all zero and
qual=0, and only D3/D4/D6 were sampled.  The P3/P4 inference from cons/prod was therefore not
supported by a decoded D1 node.

**Fix39b (READ-ONLY) - correct anchor/node decode, mirroring the proven A59 sampler
(`hap_mgmt_desc_sample()`, hi5622_ap_mlme.c):**
1. the class-5 **anchor is firmware RAM**: `head = hi5622_fw_ram_read(0x0015D860)`,
   `tail = hi5622_fw_ram_read(0x0015D864)` (A = 0x0015CA08 + 0xDF4 + 0x14*5) and the data tail
   `dt = hi5622_fw_ram_read(0x0015D800)`;
2. the **node pointer is a PKTRAM CA** (0x01000000..0x011DFFFF): node = tail if it lies in that
   window, else head; otherwise **not decodable** -> `dec=0`, `nd++` (clear marker instead of a
   silent zero-fill);
3. node fields via `hi5622_reg_read_ca` (PKTRAM CA): +0x0C (len/class/flags), +0xCC, +0xE4,
   +0x30 (-> +0x33 status nibble), +0x28, +0x2C;
4. qualification unchanged: class==5 && flags==0 && len 26..588 && node+0xCC==0 && node+0xE4==0 &&
   node != data tail;
5. D3 (class-ring ctrl perlink+0x410 cons/prod/doorbell/status/drained), D4 (per-AC dfd) and D6
   (ctl class bytes + 0x01F3 + kick frames/notifies) kept; line still emitted FIRST; one sample set
   per committed direct EAPOL post + one on the bounded late refresh; everything else (fix21-39)
   unchanged, params 111.

## 1. Exact changed line format (emitted FIRST)

    data-tx cls5: node=0x%08x head=0x%08x tailp=0x%08x dt=0x%08x st=0x%02x f28=0x%08x f2c=0x%08x
                  cons=%u prod=%u db=0x%08x sts=0x%08x dfd=%u cc=%u e4=%u cls=0x%02x len=%u fl=0x%02x
                  ctl=0x%02x/0x%02x/0x%02x qual=%u dec=%u nd=%u drn=%u n=%u ev=%u kf=%u kn=%u

`head`/`tailp` = fw-RAM anchor words (0x0015D860/+4), `dt` = data tail (0x0015D800),
`node` = decoded PKTRAM CA (0 when not decodable), `dec` = decodable flag, `nd` = not-decodable
sample count.

## 2. Expected first-fire cls5 reads (round435) / classification

* **Decodable anchor:** `head`/`tailp` nonzero firmware-RAM words; if `tailp` (or `head`) lies in
  0x01000000..0x011DFFFF -> `node` = that CA and `dec=1`; D1 qualification then decides
  node presence (class==5, flags==0, len 26..588, cc==0, e4==0, node != dt).
* **(i)** `dec=1 node!=dt but qual=0` or `dec=0 nd>0` + D3 drained => the class-5 direct node never
  entered the class-5 ring -> **submit-side** issue (L3 variant in the fix38 memo);
* **(ii)** `qual=1 st==0 dfd==2` => MAC never processed the class-5 node -> **P3 / A112 wedge**
  (L2 bounded 0x0516 recovery / L5 fw instrumentation);
* **(iii)** `st==0x7` + f28/f2c set + no air => MAC processed/rejected the desc -> **P2** (next decode:
  desc builder CA 0xA7234 rate/desc words +0xCC/+0xE4);
* **(iv)** DP copy fetched (m1==m2) but no air => DP-node fetch/emit gate.
* Expected `ctl=0x01/0x00/0x50` for the data-class direct frame; `drn`/`cons`/`prod` watch the
  class-ring controller; `ev/kf/kn` track TX-done/kick progress.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   efeefa3ef4176f06f370562b7fbf3b1b7514852b56b4c9da9869391ad1ff8cfc 2316932 B
  deploy   051d97e61162fbcc868591600fc2a3adc98e48e86d1a6df8c4029f5e7119b357  722568 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix39b/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 92/92 (adjusted fix39 guard + new fix39b guard), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 178,064 B, 4266 lines, 99 hunks, 20 files, +3315/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix39b/.

## 4. Pins

new module  efeefa3ef4176f06f370562b7fbf3b1b7514852b56b4c9da9869391ad1ff8cfc 2316932 B 111 params
new deploy  051d97e61162fbcc868591600fc2a3adc98e48e86d1a6df8c4029f5e7119b357  722568 B
patch 0088  ee72c378eea01f7fdff5db428db752365e92f5c79343c61bd004f8e1a244c58c 178064 B
            4266 lines 99 hunks 20 files +3315/-119
KAT full 28/28 exit 0 (A68 92/92; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38-tx-pump-decode; A55j/A59/A60 (class-5 direct path + corrected sampler,
hap_mgmt_desc_sample()); A101/A102/A103; A110/A111 (P1-P4); A112 (+a112-dp-fetch-stall-decode); A113a;
A115; fix35 memo sha c5684fd2; fix38 memo sha dccd8830; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
