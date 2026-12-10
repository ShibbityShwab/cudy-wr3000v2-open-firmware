# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round463/fix65; module 7ed2c3ee)

STATUS: host-only driver change (NO firmware/device/box contact; fix65 = R3 bounded one-shot liveness
kick + read-only A27 routing-state sample behind NEW default-0 param MGMT_R3, D283).  Base tree = A118
(module 6de1b06c...).  Current module **7ed2c3ee...** (2,353,760 B, **params 121**); strip-debug
deploy **38bf888a...** (736,960 B).  params 121 = 120 + MGMT_R3 (default 0).  ap_mlme=0/1 + WPA2
unchanged.  Patch 0088 (sha **0dee3795...**, 239,594 B / 5610 lines / 107 hunks / 20 files,
+4586/-122).

## 0. D282 evidence and the R3/R2 rationale

Round462 fix64 fire on the TARGET NO-AUTH boot class: mgmt_del seen=17 ok=17 drop=0 cntonly=0 auth=0
rx_ev=17 id13=17 a30=0 p191=0 filt=0x3c15 fv=1 fp=7 fe=0 ap=2 sme=1 ctl=00/00/00 ap_posts=0
cls5_rp=0/0/0/0 rearm=0/0/0/0; A33 eapol_posts=0 msg1=0 ap_ready=1; A69 eapol_to_client=0, auth_to_client=0
vs auth_from_client=3.  The RX mgmt filter is VALID and 17 mgmt frames are delivered, but ZERO auth
(subtype 0x0B) frames reach the host => **firmware-side frame-class routing of 0x0B**, not the filter.
R1/R2 (filter/config re-post) are therefore NOT applicable (D282); R3 = one bounded H2D mgmt-family
TX liveness kick after AP start, which is the stock supervisor's own keep-alive mechanism.

## 1. Fix65 - MGMT_R3 (NEW param, DEFAULT 0)

* **NEW module param `MGMT_R3`** (uint 0644, default **0**; params 121).
* When `MGMT_R3=1` and the AP start sequence has completed (**`hi5622_data_tx_ap_ready`**), issue
  **ONE bounded H2D liveness kick** after AP start through the SAME proven g0-id6 family the driver's
  mgmt keepalive uses (`himg_build_hcc_mgmt_tx` benign 30-B auth-response-class frame with the AP's
  own addr as SA/BSSID, `hi5622_frame_post(..., "mgmt_r3_kick", ...)`), then take **ONE read-only**
  bounded sample of the A27 mgmt-class routing state (per-link SMAC window byte
  **perlink+0x115**, staged descriptor **perlink+0x40**, and the 0x01F3 count before/after) - to
  distinguish 'firmware received the 0x0B frame but did not deliver it' from 'never received'.
* **Bounds:** one bounded frame per boot total (`r3_done` one-shot latch), committed-safe A115
  additional bounded transmission, existing family/poster only, no loops/new register addresses.
* **Deciders:** the mgmt_del first line now ends with
  **`r3=%u/%u/%u/%u w=0x%02x/0x%08x`** = attempts/ok/fail/done + w115/w40; dmesg prints the R3 kick
  line with rc/state/ev counter.  Existing `rearm=`, auth counters, filt/fv, cls5* all unchanged.
* **Defaults 0 are byte-identical to fix64** (no call effect, no frames; KAT clause).

## 2. Expected first-fire reads (round463)

* **MGMT_R3=1 (no-auth boot class):** mgmt_del `r3=1/1/0/1 w=0x.. /0x........` + dmesg R3 kick line;
  if the kick restores the firmware TX-supervisor/route, auth frames start reaching the host ->
  **auth>=1**, A69 `auth_to_client>=1`, and the boot becomes a msg1 boot (A33 `msg1>=1`) -> the WPA3
  lane can proceed (carrier lane/CLS5 if enabled);
  if auth stays 0 => the liveness kick alone is insufficient -> the A27 routing-state sample (w115/w40)
  and the auth_to_client vs from_client contrast next: firmware-side 0x0B routing/class handling
  (firmware-patch decision, owner approval) or another emission/delivery lane;
* **Healthy fv=1 boots:** control deciders unchanged (r3 disabled or 0/0/0/0 when MGMT_R3=0);
* **Default 0:** byte-identical to fix64.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=121;
  module 7ed2c3ee4a151ec885135181f896cb9cde0449f1e85ab4a6d4912a98820e767a 2353760 B,
  deploy 38bf888a539407b24dfaf1de872910f972116607963d0c9439285b583687087e 736960 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix65/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 120/120 (new fix65 guard: R3 one-shot scoping + routing-read passivity + inertness), A60 PASS,
  A56 24/24; harness 55/55.
* Patch 0088: 239,594 B, 5610 lines, 107 hunks, 20 files, +4586/-122; fwd/rev identical
  (build/audit/a118fix65/).
* build.sh EXPECT_PARAMS updated 120 -> 121 (A118-fix65 MGMT_R3; comment records the reason).

## 4. Pins

new module  7ed2c3ee4a151ec885135181f896cb9cde0449f1e85ab4a6d4912a98820e767a 2353760 B 121 params
new deploy  38bf888a539407b24dfaf1de872910f972116607963d0c9439285b583687087e  736960 B
patch 0088  0dee3795bb486320aace7acf3bca9c323002857548874c555295cb178b0a9ae2 239594 B
            5610 lines 107 hunks 20 files +4586/-122
KAT full 28/28 exit 0 (A68 120/120; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode sections 3.1-3.6 [V]; fix42 mgmt-delivery classifier;
D256/D258/D259/D261/D264/D267/D270/D283 approvals; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
