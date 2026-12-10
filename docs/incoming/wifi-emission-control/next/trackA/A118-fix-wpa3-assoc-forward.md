# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round458/fix60; module 3c95e793)

STATUS: host-only driver change (NO firmware/device/box contact; fix60 = D270 Option A carrier-lane
variant behind NEW default-0 param CLS5_LANE).  Base tree = A118 (module 6de1b06c...).  Current module
**3c95e793...** (2,347,512 B, **params 119**); strip-debug deploy **8dfc3187...** (734,520 B).
params 119 = 118 + CLS5_LANE (default 0).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**88b9aaa4...**, 229,840 B / 5407 lines / 106 hunks / 20 files, +4390/-122).

## 0. D270 Option A rationale

round457 cls5qd fire: g0-id6 mirror/post fallback NOT taken (queue words bandobj+0xD78..0xD84
identical pre/post, credit/window/desc zero, 0x01F3 ev flat 14/14) even though V5 ctl[4]=0x00
(rpctl=00/00/50) was wire-verified => host-side emission lane through the g0-id6 mirror/post family is
EXHAUSTED (V1/V2/V5 negative).  CONTRAST: round437-a118fix39d RADIATED (A69 eapol_to_client=2
min=max=155 FromDS + hostapd RSN Message 1/4 PMKID x3) via the fix37c publish-first mgmt-class
carrier path; round439 attempt3 decoded a class-5 node.  D270 (owner, standing continue): Option A -
re-test that carrier lane with a DATA-SHAPE body/EAPOL payload, no firmware patch, no new register
addresses.

## 1. Fix60 - CLS5_LANE carrier-lane variant (NEW param, DEFAULT 0)

* **NEW module param `CLS5_LANE`** (uint 0644, default **0**; params 119).
* When `CLS5_LANE=1` AND `CLS5_MGMT_CLASS=1`, the deliberate per-committed-msg1 emission uses the
  **PROVEN fix37c publish-first mgmt-class carrier path** (the round437 radiation path): the public
  L3' entry returns the SAME committed msg1 MPDU to
  `hi5622_mgmt_tx_eapol_host_sme(ctx, mpdu, len, 0u)` - the fix22 g0-id6 mgmt carrier with the
  fix37b publish-first ordering - as ONE bounded additional frame per committed msg1.  It carries the
  committed msg1 MPDU itself (EAPOL-Key 1/4 shape: ethertype 0x888e, FromDS data header
  f=0x08/0x02, AP BSSID/client addresses from the msg1 frame), committed-safe per A115 (additional
  bounded transmission, never a retry of the committed post), existing carrier functions only, no new
  register addresses/writes/loops.
* **Defaults 0 (CLS5_LANE=0 and/or CLS5_MGMT_CLASS=0) are byte-identical to fix59** (KAT clause).
* **Instrumentation:** counters `cls5_lane_posts/ok/fail`; cls5h now tags the lane used with
  **`ln=%u`** (0 = mirror/fallback lane, 1 = carrier lane) at the end of the line; posted fc/ctl remain
  on cls5h (and on the msg-carrier dmesg/summary).  All cls5q/cls5qd sampling stays; cls5p/cls5_rp
  unchanged.

## 2. Expected first-fire reads (round458)

Fuel: CLS5_MGMT_CLASS=1 WEDGE_RECOVER=1 (+WEDGE_WHEN=1) **CLS5_LANE=1**:
* cls5h `ln=1` on the carrier-lane re-posts; `cls5_lane_posts/ok` advance (one bounded carrier frame
  per committed msg1); posted fc/ctl as expected (the msg1 carrier wire: ctl=01/00/00 per the round443
  mgmt_del evidence; the lane re-post re-uses the proven carrier builder);
* then **A69 eapol_to_client>=1** (0x888e PPDU on air; 155-B FromDS expected as round437) + hostapd
  **RSN Message 1/4** => the carrier lane emits; then client msg1/msg2 -> hostapd msg3 -> 4-way
  (AUTHORIZED/CONNECTED);
* if no air: cls5h `ln=1` + cls5q/cls5qd show which firmware route the carrier frame takes (the
  existing instrumentation now covers both lanes); the carrier frame itself is wire-verified by the
  earlier rounds (round443 mgmt_del ctl/accepted posts).
* **Defaults 0:** byte-identical to fix59 (ln=0, mirror lane, no new behavior).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=119;
  module 3c95e7938c56845321cbd5df318108fed1dc91a82686080bad522e8fce7d39c9 2347512 B,
  deploy 8dfc318752df438ff21256a50ee75498c7483d389eff48f36e0c68a75369de2f 734520 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix60/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 115/115 (new fix60 guard: lane scoping + inertness), A60 PASS, A56 24/24; harness 55/55.
* Patch 0088: 229,840 B, 5407 lines, 106 hunks, 20 files, +4390/-122; fwd/rev identical
  (build/audit/a118fix60/).
* build.sh EXPECT_PARAMS updated 118 -> 119 (A118-fix60 CLS5_LANE; comment records the reason).

## 4. Pins

new module  3c95e7938c56845321cbd5df318108fed1dc91a82686080bad522e8fce7d39c9 2347512 B 119 params
new deploy  8dfc318752df438ff21256a50ee75498c7483d389eff48f36e0c68a75369de2f  734520 B
patch 0088  88b9aaa4a4b89de5e50eb812a52fe6a45ed4347e2994b9f4721d35e4bd1f52b9 229840 B
            5407 lines 106 hunks 20 files +4390/-122
KAT full 28/28 exit 0 (A68 115/115; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27 sections 3.1-3.6 [V]; A28; A29; A59/A60; fix56 memo sha 4945c090;
fix58 memo sha 3d85b810; round457 cls5qd evidence; round437 radiation reference; D256/D258/D259/D261/
D264/D267/D270 approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
