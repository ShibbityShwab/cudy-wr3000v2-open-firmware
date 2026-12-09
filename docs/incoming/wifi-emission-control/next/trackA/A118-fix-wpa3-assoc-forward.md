# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round395 + audit B1; module 03ac22f9)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **03ac22f9...** (2,261,680 B, 111
params); strip-debug deploy **c7dbb3f1...** (700,612 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended six times, sha **ace2f002...**, 69,085 B / 1699 lines / 52 hunks /
8 files, +1196/-66) covers the mode-2 glue and the fire/audit-driven fixes (391 auth-time pre-add, 392
mgmt-TX retry/witness, 393 station lifecycle, 394 TX rate-vector config, 395 per-user config family
completeness, **395 audit B1: band-ctx bodies fail the whole family**).  Read first: the A118 report,
A55f/A55g/A55h/A55j/A96/A99/A103/A110/A111/A112 reports and the six fire records.

## 0. Verdict chain (390 -> 395) and what this amendment fixes

390: SAE auth forwarding worked; the association never reached hostapd -> **ap_mlme=2** (wiphy without
device AP SME, full mgmt forwarding, assoc-IE cache, firmware station context provisioned on hostapd's
station lifecycle, no cfg80211_new_sta).
391: auth-time pre-add refused (status 17) -> host-only accept + assoc-time provisioning.
392: SAE confirm rejected (status 1) + mgmt-TX refusals -> mgmt-TX pre-commit retry + deciders + witness.
393: station lifecycle failed (SET_STATION -16, NEW_STATION -2 from a cleared assoc-IE cache, vlan -2,
handle_assoc_cb aborted, no msg1) -> always-succeed lifecycle.
394: lifecycle green; msg1 posted+fetched+completed but no air: the **0x00E3 rate-vector config was
refused once (-EBUSY) and its one-shot consumed** -> zero TX rate word -> completion without PPDU; fixed
by the retry-safe per-station 0x00E3 + 0x014D per-frame retries.
395 (round395 fire): rate word set, lifecycle clean, **msg1 still no air**: A37 decider
`cfg_posts=5 cfg_refused=2` vs known-good `cfg_posts=6 cfg_refused=0` -> two per-user config bodies
lost to the same transient pre-commit -EBUSY class -> incomplete user record -> MAC fetches/consumes the
EAPOL data nodes without a PPDU; fixed by retrying every per-user cfg body + 0x0077 and the band-ctx
family, with a per-station completeness flag and a fast-path re-add repair from the cached assoc IEs.
**395 audit B1 (this amendment):** the band-ctx family failures (0x2BD/0x320/0x321/0x322) only bumped
`assoc_band_ctx_refused` + `hap.last_err` and did NOT set the function's `first_err`, so a family whose
band-ctx retries were exhausted still returned 0; both callers then set `user_cfg_done = true` and the
rescue was skipped **exactly when the 0x320 TX-user-MAC / 0x322 TID-validity bodies were missing** (the
same no-PPDU class).  A37 `cfg_refused` could stay 0 because band-ctx has its own refused counter.

**Fix (this amendment, fix6b):**
1. every band-ctx failure path calls `hap_band_ctx_note_fail(&first_err, brc)`, which bumps
   `assoc_band_ctx_refused`, records `hap.last_err` **and marks the whole family incomplete**
   (`first_err`), so `hap_post_user_cfg()` returns nonzero;
2. a new `assoc_user_cfg_incomplete` counter counts incomplete families (decider in the
   `user_cfg w:` row as `incomplete=%u`);
3. the completeness gate is unchanged but now effective: `user_cfg_done = true` only on rc==0 (3 sites),
   the **fast-path re-add repair** runs from the cached assoc IEs before hostapd's msg1, and an
   **AUTHORIZED-edge repair** was added for the data phase (both bump `cfg_rescue`);
4. the KAT case "A118-fix6b retry-exhausted band-ctx failure fails the family + triggers the rescue"
   pins all four band-ctx failure sites, the `*first_err` write, the incomplete counter, the success-only
   `s->user_cfg_done = true;` gates (3), and both repair gates.

**The attempt7 descriptor comparison is NOT the blocker** (documented so the next fire does not chase
it): `cc` (desc+0xCC) is the TX rate word (host-SME has the correct 0x0EFF; attempt7 radiated with 0;
round388 radiated with `u328=0x0eff` and `cc:0000`); `e4=0x0004` is the DATA-node signature (A58;
known-good desc-raw samples were mgmt-class nodes of the A60 class-5 direct mirror); `direct-eapol
user=0` is by design for the UNPROTECTED msg1.

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118, ap_mlme=1 | SAE ok, no assoc | dev-SME hostapd never subscribes assoc |
| round391-a118fix | dd4d01d3 | SAE auth status 17 | auth-time pre-add refused |
| round392-a118fix2 | 11eccc77 | SAE confirm rejected (1), mgmt-TX refusals | retry/deciders/witness added |
| round393-a118fix3 | b4b448fe | SAE done, assoc ok, lifecycle failed (SetSTA -16, NewSTA -2, vlan -2) | always-succeed lifecycle |
| round394-a118fix4 | 59b3fb3b | lifecycle green; msg1 posted+fetched+completed; no air | 0x00E3 lost on a transient -EBUSY -> zero rate word |
| round395-a118fix5 | aa3fab70 | rate word set; msg1 still no air; **A37 cfg_posts=5 cfg_refused=2** | 2 per-user cfg bodies lost -> incomplete user record -> no PPDU |
| next (round396/397) | **03ac22f9** | acceptance: A37 cfg_refused=0 (or repaired), msg1 on air, client msg2, hostapd msg3, 4-way, AP-STA-CONNECTED, AUTHORIZED, A69 protected mgmt | section 4 |

## 2. Implementation (patch 0088: 8 files, +1196/-66 lines, 52 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u, gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only ("DEVICE AP SME NOT advertised").
* **hi5622_ap_mlme.c**:
  - mode-2 deliver hook never claims; mgmt forwarded; assoc-IE cache (peek, kept across remove/re-add);
  - host-SME provisioning: fast resume (mask 0x7, no post), mandatory-post -EBUSY retries, user_add ->
    0x07D2 1/3 -> per-user cfg family with **pre-commit retries for all six bodies + the band-ctx family**
    -> per-station 0x00E3 rate-vector (retried) -> 0x014D ctx-init (per-frame retried) -> data_tx_peer_set;
  - **family completeness**: `hap_post_user_cfg()` returns nonzero if ANY per-user or band-ctx body is
    lost after the retries (`hap_band_ctx_note_fail` marks `first_err`; `assoc_user_cfg_incomplete`
    counts), per-station `user_cfg_done`, fast-path re-add repair from the cached assoc IEs, and an
    AUTHORIZED-edge repair (all bump `cfg_rescue`); per-station `rate_cfg_done` with AUTHORIZED rescue;
  - sta_del keeps cache + firmware user (host-only), flush clears on AP down;
  - status rows: `ap-mlme user_cfg w: ... cfg_posts= cfg_refused= cfg_retries= incomplete= band_ctx=...`
    and `ap-mlme host-sme: ... add_fast= add_retries= rate_cfg_ok= rate_cfg_fail= rate_cfg_retries=
    cfg_retries= cfg_rescue=`.
* hi5622_mgmt.c: forwarded assoc IEs cache + rx_assoc_fwd; mgmt-TX pre-commit retry, txerr deciders,
  host-SME forwarded-frame witness.
* hi5622_rx_parse.c: mode 2 skips the rx_parse mgmt duplicate delivery.
* hi5622_sta_ops.c: host-SME always-succeed station lifecycle (auth pre-add host-only; add fast/degraded;
  change find/auto-create/update for VLAN/flags/AID/AUTHORIZED; host-only del) + `sta-ops host-sme:` row.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111;
  ap_mlme=0/1 unchanged.  A KAT case (A68 63/63) exercises the retry-exhausted band-ctx branch model.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; other values unchanged (fix=1 ctl=0 aid=0 dtg=1 dtr=1 nl=1 dtm=2000 gap=20 keepalive=1000/0
stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1 CLIENT_EARLY=1 D2H_KICK_S=2 PAIRB=0
AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1 DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1
DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2 AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5
stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1 wedge_recover=1).  Wrapper deltas: (a) A28 identity
gates expect ap_mlme=2; (b) print the host-sme + sta-ops host-sme rows and the A37/user_cfg w row
(cfg_posts/refused/retries/incomplete); (c) keep the hostapd -dd syslog capture (-s + logread -f);
(d) verify the monitor A50 window (round395's was sparse: 177 frames / 28 AP beacons, A50 RESULT
INVALID - the A69 air witness needs a verified window; the client-side msg1/msg2 evidence is primary).

## 4. Expected first-fire reads (round396/397, in order)

1. SAE completes as round393/394/395 (hostapd: Nothing->Committed, peer-send-confirm 1,
   Committed->Confirmed, Confirmed->Accepted, "RSN: Cache PMK from SAE").
2. Provisioning: **A37 GATES `cfg_posts=6 cfg_refused=0`**; `user_cfg w:` `cfg_posts=6 cfg_refused=0
   cfg_retries=R incomplete=0 band_ctx=4/0`; host-sme row `cfg_retries=R cfg_rescue=0`.  If a transient
   refusal still happens: `incomplete>=1` then **`cfg_rescue>=1`** (the re-add repaired it before msg1)
   - `incomplete>=1 && cfg_rescue==0` is the failure mode to investigate (repair lost too).
3. Rate word: A55 CFG user_32A=0x07 u328=0x0eff -> 1; A55 desc-raw cc:0eff.
4. **EAPOL msg1 on air:** monitor A69 `eapol_to_client>=1 / msg1_131>=1` from a VALID monitor window,
   and client wpa_supplicant logs "EAPOL-Key msg 1/4" and sends msg2.
5. hostapd receives msg2 and sends **"Send EAPOL-Key msg 3/4"**; the 4-way completes: hostapd
   PTKINITDONE / **AP-STA-CONNECTED**, driver change row authorized=1 (A104 repost found=1, staflip=1),
   client **CTRL-EVENT-CONNECTED**, A69 protected mgmt (protected deauth, P bit + host_len+16 MMIE,
   "mgmt TX posted (subtype 0x0c ... robust=1 protected=1 mfp=1)").
6. Failure discrimination: cfg_refused>0 && cfg_rescue=0 -> family still incomplete (the band-ctx or a
   cfg body lost twice); family complete but no air -> A110/A111-shaped deciders in data_tx_status
   (fw-push/fw-node) decide the MAC side; msg1 on air but no msg2 -> client/rate/decodability (A50/A69);
   msg1 never posted by hostapd -> lifecycle regression (sta-ops host-sme row + hostapd log).

## 5. Risks (honest list)

1. The transient -EBUSY class recurs under H2D in-flight pressure; 3x5 ms retries + the re-add/AUTHORIZED
   repair are expected to win (the re-add runs before msg1), but a sustained refusal is visible
   (cfg_refused/incomplete/cfg_rescue) instead of silent.
2. The repairs re-post the per-user cfg family when the first attempt was incomplete (idempotent config
   writes; they never re-post user_add g0/id7 - the A108 duplicate-dispatch hazard is untouched).
3. A69's round395 monitor window was low-quality; the wrapper must verify the monitor before treating
   A69 as the air decider.
4. EAPOL TX class: the unprotected msg1 class is proven identical to the known-good line (A55
   DIRECT-EAPOL last_enq_prot=0, TX COMPLETED protected=0); the attempt7 cc/e4/user deltas are explained
   above (not blockers).
5. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent (bring-up); hostapd -s capture required (CONFIG_DEBUG_FILE off in the box build).

## 6. Tests / verification pins (host-only)

* Three clean builds (two recorded), byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS,
  params=111, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8 (build/audit/a118fix6b/build1.log = build2).
  module   **03ac22f916d61a35de74b8e2b75a971fe294121061f2cddfe64dc201dcbee62d 2261680 B**
  deploy   **c7dbb3f1141ea8bebe8ee466ef68c5fdc03d6c91bed66a50d5a1e5223be9d776  700612 B**
* Built-module checks: "hap_band_ctx_note_fail", "per-user family marked INCOMPLETE",
  "AUTHORIZED per-user family repair", "incomplete=%u band_ctx=" strings present; modinfo parm count 111
  (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 block now **63/63** with the new A118-fix6b guard
  (all four band-ctx failure sites mark first_err, incomplete counter, success-only user_cfg_done gates,
  fast-path + AUTHORIZED repair gates); A56 ctx-init KAT 24/24 unchanged.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 69,085 B, 1699 lines, 52 hunks, 8 files, +1196/-66; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix6b/fwd-rev-check.txt.

## 7. Scope / untouched

Only the 8 driver files (patch 0088) + lane tooling (A68 KAT source) + report/pins/evidence.  No firmware
write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no firewall/box
change, no commit.  Params 111; ap_mlme=0/1 unchanged.

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base patch 0087 67c1f379...
round391 dd4d01d3... 2246184 B; round392 11eccc77... 2248832 B; round393 b4b448fe... 2251340 B;
round394 59b3fb3b... 2255620 B; round395 aa3fab70... 2257600 B
new module  03ac22f916d61a35de74b8e2b75a971fe294121061f2cddfe64dc201dcbee62d 2261680 B 111 params
new deploy  c7dbb3f1141ea8bebe8ee466ef68c5fdc03d6c91bed66a50d5a1e5223be9d776  700612 B
patch 0088  ace2f002d740a1a826e9d193afd184c7d8d0283d543791200feea9e086263bb9 69085 B
            1699 lines 52 hunks 8 files +1196/-66
new file hashes: hi5622_ap_mlme.c b5b18001...3856c3de; hi5622_ap_mlme.h 1ad76209...26ceebecb;
  hi5622_ap_mlme_logic.c 8ccf6b63...39b5bd; hi5622_ap_mlme_logic.h 36c0ae29...7d7969;
  hi5622_cfg80211.c 9569a3e3...15ea378; hi5622_mgmt.c 11c7a298...61f417;
  hi5622_rx_parse.c 59675009...30730c23; hi5622_sta_ops.c 50b3ffb2...1da0ed2b.
KAT 28/28 blocks PASS (A68 63/63; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A55f/A55g/A55h/A55j/A96/A99/A103/A110/A111/A112 reports; A116a sha
b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha f355a650; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on); hostapd 2026.08.07~831364bf.
