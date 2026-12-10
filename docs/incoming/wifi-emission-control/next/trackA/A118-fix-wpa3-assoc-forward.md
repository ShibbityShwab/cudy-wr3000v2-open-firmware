# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round442/fix42; module 135e4650)

STATUS: host-only driver change (NO firmware/device/box contact; fix42 = READ-ONLY mgmt-delivery
instrumentation only - no writes, no firmware patch, no polling loops).  Base tree = A118 (module
6de1b06c...).  Current module **135e4650...** (2,323,224 B, **params 113**); strip-debug deploy
**fcecaade...** (725,612 B).  NO new params (params 113 unchanged: 111 + the A118-fix41 CLS5 params).
ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **29dcad95...**, 190,256 B / 4536 lines / 101 hunks /
20 files, +3559/-121).

## 0. The mgmt-delivery variability being classified

On AP-up boots the client SAE auth frames reach the air (A69 auth_from_client=15) but hostapd does
NOT always send an auth response (A69 auth_to_client=0) while on other boots it does (auth_to_client
=5-6; e.g. round437 auth_to_client=6 vs auth_from_client=45 and hostapd Message 1/4 flows).  This is
the original mission defect: the firmware does not reliably deliver the client's UNICAST mgmt auth
(subtype 0x0B) to the host, while probe requests (0x04 broadcast) are delivered.  A118 chain evidence:
msg1-complete boot A33 eapol_posts=4 eapol_tx=4 msg1=4 ap_ready=1 client_eapol_rx=1; no-auth boot
A33 eapol_posts=0 msg1=0 auth_to_client=0.

## 1. New READ-ONLY classifier (`mgmt_del:` line, emitted FIRST in mgmt status)

    mgmt_del: seen=%u ok=%u drop=%u cntonly=%u auth=%u rx_ev=%u id13=%u a30=%u p191=%u
              filt=0x%04x fv=%u fp=%u fe=%u ap=%u sme=%u

* seen = parsed mgmt RX frames reaching hi5622_mgmt_deliver(); auth = subtype 0x0b among them;
* ok = handed to cfg80211_rx_mgmt (hostapd-visible); drop = busy/no-AP-wdev/not-registered;
  cntonly = count-only path (mgmt_rx=0);
* rx_ev = legacy mgmt RX decode events; id13 = g1-id13 census events; a30 = auth-SHAPED 30-B
  frames; p191 = the 191-B probe sample;
* filt = cached RX mgmt filter bitmap programmed at AP start (g0 id1 key 0x02EA family),
  fv = filter valid, fp/fe = filter frames posted / errors; ap = ap_mlme param, sme = host-SME active.
All counters are updated per frame on the existing dispatch path (no extra reads/loops); the filter
state is the cached host-side value, no device access.  One sample set is available on every status
read and therefore at AP start (after the AP is up) and after each auth frame if collected promptly.

## 2. Candidate intermittent-delivery gates (analysis; for the report/audit, not implemented)

1. **RX mgmt filter (0x02EA) programming/refresh** - the vendor filter is programmed from
   cfg80211 mgmt-frame registrations; if the registration/filter frame is lost or posted before the
   VAP/AP state is ready, firmware keeps an EMPTY/short pass bitmap and drops unicast auth (/filter
   >> subtype) & 1 == 0) while broadcast probe may still pass via the VAP default.  The filt/fv/fp/fe
   fields discriminate this on auth_to_client=0 vs >=1 boots.
2. **AP-start H2D ordering / host-SME install** - the host-SME mode is entered at AP start; if the
   mgmt RX preconditions (VAP up, mgmt filter, rx-enable) land before/after the firmware expects, the
   delivery path can latch a different state per boot.  Candidate: compare fv/fp vs id13 counters on
   the failing boot (id13 may still be moving = frames hit the wire but the host dispatch path/AP
   state was not ready).
3. **rx_enable/drain gate** - the driver programs an rx-enable gate at AP start (A112/A118 study); a
   boot where the gate write lands before the firmware RX engine is armed would show id13=0 and
   drop/cntonly staying 0 (nothing reached the host path) - the line separates it from a filter drop
   (seen/auth rising but ok/drop pattern wrong).
4. **hostapd registration timing** - if auth frames are delivered to cfg80211 before the AP wdev/
   registration is complete, del_drop (no wdev / not registered) rises; if they arrive after, ok rises.

## 3. Bounded RE-ARM/KICK candidate design (existing H2D families only; implement only after audit)

* **R1 - re-post the RX mgmt filter** (existing g0 id1 key 0x02EA frame family; the same frame the
  driver already builds when mgmt_filter=1) once, bounded, after AP start and again after the first
  auth-shaped id13 frame if the filter state is stale (fv=0 / filt=0).  No new register writes.
* **R2 - re-post the existing per-VAP config family** (the same g0 id1 keys already used at AP
  start) once when fv=0 && id13>0 on the auth path.  Existing frame family only.
* **R3 - H2D liveness kick** (existing HCC liveness carrier, already implemented) once after AP
  start; no new frame type.
* Bound: at most one re-arm per boot/association, only when the classifier shows the stale state,
  committed-safe (A115: never retry a committed post).  Requires owner approval + audit before any
  fire; this patch intentionally contains NO behavior change.

## 4. Expected first-fire reads (round442)

* **auth_to_client=0 boot** vs **auth_to_client>=1 boot** should differ in this line: expected
  signatures to discriminate are (a) filt=0x0000/fv=0 with id13>0 (filter not programmed -> firmware
  drops unicast auth), (b) seen/auth rising but ok=0 and drop>0 (host dispatch drop), (c) id13=0 with
  drop/cntonly=0 (nothing reached the host path = RX-enable/arming gate), (d) cntonly>0 (mgmt_rx=0
  misconfiguration).
* On a healthy auth boot: auth>=1 seen, ok>=1, filt nonzero/fv=1, and the A118 chain proceeds
  (auth response on air, then msg1/msg2 -> hostapd msg3 -> AP-STA-CONNECTED/AUTHORIZED/CONNECTED).
* No behavior change: default boot behaviour identical to fix41 (KAT/status only).

## 5. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=113,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   135e46509443ff91c69eb9005a643f2315b485fe4688a47e47879e0c9ab40177 2323224 B
  deploy   fcecaade32679381d343854f8753bb3ab160ebb52aa1fe805f6d6bc1d68213fe  725612 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix42/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 99/99 (new fix42 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 190,256 B, 4536 lines, 101 hunks, 20 files, +3559/-121; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix42/.

## 6. Pins

new module  135e46509443ff91c69eb9005a643f2315b485fe4688a47e47879e0c9ab40177 2323224 B 113 params
new deploy  fcecaade32679381d343854f8753bb3ab160ebb52aa1fe805f6d6bc1d68213fe  725612 B
patch 0088  29dcad9506b9de1715c90c3ddc8da12c8ea35f70c50463b2dbf3df984e065f9c 190256 B
            4536 lines 101 hunks 20 files +3559/-121
KAT full 28/28 exit 0 (A68 99/99; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A112/A118 mgmt RX study; hi5622_mgmt_logic.c (g0-id1 key 0x02EA filter,
CA 0x918EC host-list enqueue filter test); hcc.c g1-id13 dispatch; fix35 memo sha c5684fd2; fix38 memo
sha dccd8830; D256 (fix41 L3 approval); firmware F1b sha bac39a19; box hostapd full/mbedtls sha
fef44f3b; hostapd 2026.08.07~831364bf.
