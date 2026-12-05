# A30 - the ASSOCIATION-RESPONSE fix patch: response-first ordering, RSNE, AID user id, early cfg80211 notify (all default-off)

STATUS: host-only Phase-A30 deliverable of lane wifi-emission-control, TrackA. It is the
driver-patch lever for the A29 association-response wall (round287-a28: the client
authenticates and the AP MLME answers auths, but the client logs SME Association timed out
and never processes an RX AssocResp). Four gated items on top of the accepted
0002-0013 chain: P-AS1 post the assoc response first, P-AS2 keep the RSNE (EID 48),
P-AS3 pass the assigned AID as the TX-control user id, P-AS4 notify cfg80211 before the
wire posts (+ verbose assoc-request capture). Two NEW module parameters, both default 0,
so the accepted line's wire bytes are unchanged. service.c (A25), the A28
mgmt_ctl_parity path, the F1b image and the tracked firmware are untouched; no fire
script was touched. No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

Pins (full detail in evidence/A30-pins.txt):
- module 1,919,880 B sha256 72f5dc82ba40bcb9155c7bce606387e6d0cac9fb1c3854a4d03df16c725d221f (97 params)
- strip-debug deploy 565,848 B sha256 45958989e14895c41eda9e3505960baf6e111b236ad85b6e4fb88521836d1931
- patch 0014 sha256 e147e92b0ef95d22d6310511671a1b87d082bc5037ceb286e6545e8dfb09ab55, 9,974 B, 258 lines, 14 hunks, 3 files
- KATs 116/116, 87/87, 85/85 (unchanged sources)

## 0. The two new parameters (95 -> 97 total)

| param | default | 0 | 1 |
| --- | --- | --- | --- |
| ap_mlme_assoc_fix (uint, 0644) | 0 | accepted line: response posted after user_add + asoc state 1, no RSNE, cfg80211 notify last | P-AS1 response-first + P-AS2 RSNE kept + P-AS4 cfg80211_new_sta() before the posts |
| assoc_tx_aid (uint, 0644) | 0 | assoc rsp ctl[9..10] = 0x0fff (no per-user context) | ctl[9..10] = the assigned AID (vendor parity) |

The driver-tree build gate was updated EXPECT_PARAMS 95 -> 97 (EXPECT_CC stays 63;
tools/build.sh sha256 22fdcdc8...).  ap_mlme_assoc_fix backs hap_assoc_rsp_fix in the
portable logic unit; assoc_tx_aid backs hi5622_assoc_tx_aid in hi5622_ap_mlme.c.  The
A28 mgmt_ctl_parity parameter is unchanged (same code, same default, same behavior).

## 1. Why: A29 H1/H2/H3 in one paragraph each

- **H1 (rank 1, [V] timing):** the client's association window is 335.9 ms (three assoc
  tries, then ASSOC_TIMED_OUT; client kernel log).  The AP's first assoc response was
  submitted +0.77-0.85 s after the first request / +0.43-0.49 s after the timeout, after
  ~0.58 s of MLME work-item backlog and then 170 ms + 75 ms of gated frame posts
  (user_add -> asoc state 1 -> response).  No frame, however byte-perfect, could be
  accepted in time.  P-AS1 removes the two posts in front of the response; P-AS4 moves
  the hostapd notify before it; the A29 P1 rung line sets FRAME_GAP_MS=20 for the rest.
- **H2 (rank 2, [V code]/[I]):** with A28's mgmt_ctl_parity=1 the assoc subtype is routed
  by the pinned firmware to the class-1 TX-descriptor body (CA 0x604E8), which expects a
  32-byte descriptor the clean-room builder never appends; the vendor's AP assoc sender
  instead leaves ctl[4]=ctl[5]=0 (CA 0x60860 fallback) and fills ctl[9..10] with the
  station user id.  This patch does NOT change the A28 parameter: the A29 fire line runs
  MGMT_CTL_PARITY=0 (rung-only change), and P-AS3 offers the vendor user-id form as an
  optional gated piece.
- **H3 (rank 3, [V code]/[U] client effect):** the built assoc response has no RSNE
  (hap_ie_keep() drops EID 48) and ctl[9..10]=0x0fff even though the station exists.
  P-AS2 keeps the beacon RSNE in the response; P-AS3 optionally sends the AID.

## 2. The exact patch (hi5622_ap_mlme.c, hi5622_ap_mlme_logic.c/.h)

**P-AS1 - post the assoc response first (gated by ap_mlme_assoc_fix).**
hap_handle_assoc() now, when the gate is 1: builds the assoc response, notifies cfg80211
(P-AS4), posts the response (the FIRST wire post of the handler), and only then runs the
existing tail: hap_post_user_add() (g0 id7) -> hap_post_asoc_syn(1) -> hap_post_asoc_syn(3)
-> optional per-user config family -> ASSOCIATED log.  s->associated=true and
hap.assoc_rsp_tx are set at the response post (as before); the failure paths, counters and
rollbacks are preserved (a user_add failure after the response in the gated path also
removes the just-notified host station).  At gate 0 the original order and code path run
unchanged.

**P-AS2 - keep the RSNE (gated by the same parameter).**
hi5622_ap_mlme_logic.h: HAP_IE_RSN 48u; hi5622_ap_mlme_logic.c: hap_ie_keep() returns
hap_assoc_rsp_fix != 0 for EID 48.  Because the beacon IE store (hap_ies_store() ->
hap_build_ap_ies()) uses the same picker, the hostapd beacon's 22-B RSNE is retained at
gate 1 and flows into the assoc response (and, legally, into probe responses too).  The
assoc response grows 136 -> 158 B (IE bytes 106 -> 128), ctl[0] = len-24 = 134 <= the
firmware CPU0 0x91 (145) gate; the g0-id6 post grows 196 -> 218 B.

**P-AS3 - the assigned AID as the TX-control user id (assoc_tx_aid, separate gate).**
hap_tx_mgmt() becomes a wrapper over hap_tx_mgmt_user(..., user_id); the assoc-response
posts (both the gated-first and the default path) pass hi5622_assoc_tx_aid ? aid : 0u.
0 keeps the builder's 0x0fff; 1 writes the AID (1) into ctl[9..10].

**P-AS4 - cfg80211 station notify before the wire posts (gated) + verbose capture.**
In the gated path hap_host_station_add() (cfg80211_new_sta with the request IEs) runs
before the response post, so hostapd is ready for the client's EAPOL the instant the
response lands; at gate 0 it stays at the end as before.  Under the EXISTING verbose
parameter (ap_mlme_verbose=1, no new param) the handler logs
  ap_mlme: ASSOC req <sa> rx_ms=<jiffies ms> mpdu=<len> ies_len=<n> ies[:64]=<hex>
so one dmesg gives the request RX time (the response post time is already in the
frame-post line) and the request IE bytes (hostapd uses them).

## 3. Default-off proof (gate 0 == the accepted line, byte-for-byte)

Source: every behavioural item is inside if (hap_assoc_rsp_fix) or keyed on
hi5622_assoc_tx_aid != 0; the default path keeps the original order and the original
hap_tx_mgmt() wrapper (user_id 0).  The only unconditional addition is the verbose-only
dev_info, which is inert unless ap_mlme_verbose=1 (already a debug knob).

Host harness (evidence/A30-wire-identity.txt): the portable builder chain was compiled
with (A) the pre-edit logic file, (B) the new logic file at gate 0, (C) the new logic
file at gate 1, on a synthetic beacon IE set shaped like the live one (picked length
106 B = the A28 live ie_bytes, SSID/TIM included to prove they are filtered):
- **A == B**: identical IE blob, assoc frame 136 B, ctl[0]=112, g0-id6 wire 196 B,
  user 0x0fff - i.e. the gate-0 chain reproduces the A28 live assoc post exactly
  (round287-a28 dmesg 49.073280: g0 id6 total 196 B, ie_bytes 106);
- **C**: the same bytes with the 22-B RSNE inserted at IE offset 16 -> IE 128 B,
  frame 158 B, ctl[0]=134 (gate PASS), wire 218 B;
- P-AS3: user_id 0 -> ctl[9..10]=ff 0f; user_id 1 -> 01 00 (AID 1), in both paths.

Built module: 97 param entries including ap_mlme_assoc_fix:uint, assoc_tx_aid:uint and
the unchanged mgmt_ctl_parity:uint; hap_assoc_rsp_fix and hi5622_assoc_tx_aid present in
.bss; two clean builds byte-identical (A30-build-determinism.txt).

## 4. Expected observable result in the next fire (A29 sec. 7.3)

1. **dmesg (verbose=1):** the new ASSOC req line, then the response post within
   ~100-200 ms of the request RX (A28: +827 ms; the patch removes the two gated posts
   ahead of the response and the rung line cuts the gap to 20 ms).  At fix=1 the post is
   218 B (the RSNE).
2. **cfg80211_status:** assoc_rsp_tx increments per answered request, user_add=0
   asoc_syn=0 (no post refusals); ap_mlme=1 up=1; tx_status_0x1f3 is supporting only.
3. **Client kernel log (mandatory capture, host is the client):** "wlan0: RX AssocResp
   from 02:00:68:69:35:01 (capab=0x... status=0 aid=1)" then "wlan0: associated"; the
   supplicant proceeds to the WPA 4-way; the box data-tx line (posts/completed) is the
   next-wall indicator.
4. **smac_gate:** entry0 +0x40/+0x114/+0x115 and the tx-q5 queue/credit row, read just
   after the client window (the A28 read was post-window [U]).
5. AP stays AP-UP, no last_err, no H2D refusals; recovery door armed.

PASS/FAIL is decided client-side; the box counters alone cannot prove association.

## 5. Fire plan (A29 sec. 7.5; one attended entry-witness F1b boot)

A29 P1 line, rung parameters (no rebuild for the rung part):
  W=<fresh wave dir> FW_ARG=FIRMWARE.F1b.bin MGMT_CTL_PARITY=0 KEEPALIVE_MS=1000
  KEEPALIVE_SHAPE=0 FRAME_GAP_MS=20 AP_MLME=1 MGMT_FILTER=1 ALLOW_FRAMES=4096
  D2H_KICK_S=2 CLIENT=1 CLIENT_EARLY=1 STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=0
  PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 EMISSION=1
plus THIS module (72f5dc82..., deploy 45958989...) loaded with:
  ap_mlme_assoc_fix=1 assoc_tx_aid=0   (first attempt; assoc_tx_aid=1 is the A/B)
Gates: F1b/box sha match, golden handshake, page_lost=0, mask=0, H2D lane open,
effective params as gated, entry witness (rx_attrib lastauth ts != 0), client reaches
ASSOCIATING, and the new client-kernel-log capture exists.
Capture pack: full dmesg, cfg80211_status (full mgmt: line), smac_gate, tx-q5,
rd_status/rd_dep/hcc_status/h2d_status/rx_attrib/identity, supplicant.log, client.log,
client-kernel.log (journalctl -o short-precise -k over the client window).

- **PASS:** client kernel log contains RX AssocResp from 02:00:68:69:35:01 AND
  "wlan0: associated" (supplicant moves to the WPA 4-way / CONNECTED); AP AP-UP; all
  INVALID gates pass.
- **PARTIAL:** client past authentication but no assoc response in the window; the new
  ASSOC-req rx_ms and response frame-post timestamps split H1 (still late) from H2/H4
  (posted in time, client still no RX -> in-window smac_gate/F1b route check).
- **FAIL:** unchanged ASSOC_TIMED_OUT with the response still posted after the window
  and the INVALID gates passing -> the timing fix did not take (inspect effective
  FRAME_GAP_MS, post refusals, workqueue backlog; P2f dedicated workqueue next).
- **INVALID:** A28 standard INVALID set plus: missing client-kernel-log capture;
  effective params not as gated; no assoc response post in the window; client never
  reached ASSOCIATING.
- **STOP:** any 0xFFFFFFFF firmware-RAM/reg read, PCIe AER/fatal, SError, heartbeat
  stop, panic -> capture, power-cycle, do not retry.

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 95 -> 97; tools/build.sh sha256 22fdcdc8... (A28 was
  59e0e584...).
- Two clean builds: CC=63 warnings=0 errors=0 params=97, vermagic 6.18.60 SMP
  mod_unload ARMv7 p2v8, ALL GATES PASS both; module/deploy artifacts byte-identical.
- KATs (unchanged sources): 116/116, 87/87, 85/85 PASS.
- Patch 0014: 9,974 B, 258 lines, 14 hunks, 3 files; forward apply -> edited tree,
  reverse -> bases, regenerated diff == installed patch, git apply --check OK.
- Scope: only hi5622_ap_mlme.c, hi5622_ap_mlme_logic.c, hi5622_ap_mlme_logic.h changed
  in the tree; all A28/A25 files unchanged (shas in A30-pins.txt).

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current REV2b+W1W2+A28 tree)
    mkdir -p /tmp/a30/snapshot
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_ap_mlme.c /tmp/a30/snapshot/
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_ap_mlme_logic.c /tmp/a30/snapshot/
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_ap_mlme_logic.h /tmp/a30/snapshot/
    sha256sum /tmp/a30/snapshot/*   # see evidence/A30-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=97

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a30/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a30/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 72f5dc82... / 45958989... both times

    # 3. KAT
    OUT=/tmp/a30 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0014 from the pre-edit copies + the edited tree
    cd /tmp/a30
    : > 0014-assoc-rsp-fix.patch
    for f in hi5622_ap_mlme.c hi5622_ap_mlme_logic.c hi5622_ap_mlme_logic.h; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0014-assoc-rsp-fix.patch || true
    done
    sha256sum 0014-assoc-rsp-fix.patch   # e147e92b...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A30-patch-verify.txt)

    # 6. gate-0/gate-1 host harness (see evidence/A30-wire-identity.txt)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| P-AS2 keeps the RSNE and grows the assoc response 136 -> 158 B (ctl[0]=134) | [V] | host harness on the real builders + the beacon picker; byte-insertion assertion |
| gate 0 reproduces the accepted wire (136-B frame, 196-B post, 106 IE B, user 0x0fff) | [V] | harness A==B + A28 live dmesg arithmetic |
| P-AS1 makes the response the first wire post of the handler | [V] | source (response post before user_add/asoc_syn in the gated block) |
| P-AS4 notifies cfg80211 before the response post | [V] | same source block; host-side only |
| P-AS3 writes the AID into ctl[9..10] when enabled | [V] | harness (user 0 -> ff 0f, user 1 -> 01 00) |
| the next fire's response lands inside the 336-ms window | [I] | the removed posts + FRAME_GAP_MS=20; the fire measures it (new rx_ms/post timestamps) |
| the AID equals the firmware hmac user index | [U] | not derivable host-side; assoc_tx_aid kept default-off for the A/B |
| the client would reject a no-RSNE assoc response | [U] | no experiment (client never received one); A29 regrades it as a correctness fix |
| the A28 mgmt_ctl_parity=1 mis-route is fixed by this patch | n/a | it is a RUNG change (MGMT_CTL_PARITY=0), not a patch change; P-AS3 only offers the vendor user-id form |
| the AID/user-id and RSNE changes are otherwise safe (no new device write) | [V] | only host wire bytes/ordering changed; no new register/RAM/mailbox access |

## 9. Risks / scope notes

1. P-AS1 reverses the vendor order (response before user_add).  The A28 auth response
   proves a mgmt response is delivered with no pre-existing firmware user record; the
   post path is unchanged.  Risk LOW-MEDIUM (A29 sec. 7.4).
2. P-AS2 grows the assoc response to 158 B and probe responses by 22 B; both stay inside
   the firmware CPU0 ctl[0] <= 0x91 gate (assoc 134; 164-B probe 140).  The existing
   -ENOSPC rates-only fallback in hap_ies_store() is unchanged; risk LOW.
3. P-AS3 at 1 can mis-index the firmware user table if AID != hmac user index [U]; the
   default is 0 and the first A30 attempt uses 0.
4. The 100-ms inter-frame gap is a rung parameter (FRAME_GAP_MS=20 in the A29 line);
   this patch only removes the two gated posts ahead of the response.
5. This patch does not add the optional dedicated high-priority workqueue (A29 P2f);
   the new rx_ms timestamps will show whether that is still needed.
6. The parallel rung-only A29 retest (MGMT_CTL_PARITY=0 FRAME_GAP_MS=20, no patch) is
   the first lever; if it passes, A30 may be used as the tracked follow-up patch or
   skipped.  If it fails, this patch is the next fire.
7. No new host memory/DMA/firmware-RAM write/mailbox write/rmmod; no fire script edited;
   independent verifier re-audit expected before the fire.

## 10. Evidence map

* evidence/A30-build-gates.txt, A30-build1-gates.out, A30-build2-gates.out - the two clean
  builds and their identical shas (params=95 -> 97)
* evidence/A30-build-determinism.txt - module and deploy artifacts byte-identical (cmp)
* evidence/A30-build1.log, A30-build2.log - raw build logs
* evidence/A30-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A30-patch-verify.txt - patch stats, base/edited shas, forward/reverse/
  regenerate, git apply check, hunk map, scope
* evidence/A30-wire-identity.txt (+ the raw A/B/C harness outputs) - the gate-0/gate-1
  IE/frame/wire identity proof and the P-AS3 user-id bytes
* evidence/A30-readout.txt - the four items as implemented, the expected dmesg/counter/
  client-log observables, and what the fire cannot show
* evidence/A30-pins.txt - all pins, the param/wire tables, risks
* local (gitignored): build/linux-kbuild/a30/
* A29 is the decode this implements; A21/A22/A25/A26/A27/A28 were not edited.

## 7. Staging after the rung-only retest (2026-12-05): parity=1 is required; fire-line B1-B7 + expectation corrections

The 2026-12-05 rung-only retest (MGMT_CTL_PARITY=0) is INVALID for the assoc test: with parity=0 the
client sent 4 auths that all timed out - the A28 auth-TX fix requires `mgmt_ctl_parity=1` (the AP still
posted 3 auth responses and completions occurred, but the client did not receive them). Therefore the
A30 fire keeps **`MGMT_CTL_PARITY=1`** and only adds the assoc-response-side patch:

* **Staged module:** deploy `45958989e14895c41eda9e3505960baf6e111b236ad85b6e4fb88521836d1931`
  (565,848 B, 97 params) is now in the artifacts slot (verified equal to `build/linux-kbuild/a30/
  build1-deploy.ko`); the tree module is `72f5dc82...` (1,919,880 B, 97 params).
* **Wrapper** `ce024b79...`: module pin 45958989 / 565848 B / 97 params; identity capture and gates
  add `ap_mlme_assoc_fix` and `assoc_tx_aid` with expectations (`A28_FIX_EXPECT`, `A28_AID_EXPECT`);
  the A28 validity chain and GATES line include `fix=`/`aid=`; the rung receives both params.
* **Rung** `56fba89b...`: insmod gains `ap_mlme_assoc_fix=$AP_MLME_ASSOC_FIX assoc_tx_aid=
  $ASSOC_TX_AID`; the param proof and the identity gate cover both (sha 45958989, params 97,
  fix==expect, aid==expect).
* **Run line for the fire:** `MGMT_CTL_PARITY=1 FRAME_GAP_MS=20 KEEPALIVE_MS=1000
  KEEPALIVE_SHAPE=0 AP_MLME_ASSOC_FIX=1 ASSOC_TX_AID=0` + the accepted stock-parity env, F1b image,
  one attended entry-witness cold boot.

**B4 expectation correction:** the patch removes only the internal ordering chain (~245 ms of
user_add/asoc_syn work before the response post). It does NOT remove the measured +579 ms
handler-start term from A29 section 3.3 (when the AP MLME first handles the assoc request). A still-late
response is therefore likely ([I]) and is NOT evidence that the patch failed.

**B5 PARTIAL/FAIL operationalization (post-fire analysis):** from the captured dmesg, take the
verbose `ap_mlme: ASSOC req <sa> rx_ms=<n>` line and the first `frame post ap_mlme_assoc_rsp`
timestamp; delta = post - rx. If delta < 320 ms and the client still times out -> PARTIAL-H2 (latency
inside the window; next look at the response frame/validation). If delta >= 320 ms -> PARTIAL-H1/
FAIL-on-latency (the handler-start term dominates; next technique is the D2H/mgmt scheduling path).
No assoc post -> FAIL/INVALID. At fix=1 expect the 218-B wire post (158-B frame with the RSNE).

**B6 AID confound:** at fix=1 the assoc response is posted before user_add, so `assoc_tx_aid=1` may
target a firmware user record that does not exist yet. The clean AID A/B must run with
`ap_mlme_assoc_fix=0`; the first A30 attempt therefore keeps `assoc_tx_aid=0`.

## 8. Measurement correction and reconciliation (a30-verify M2, 2026-12-05)

**Measurement correction (supersedes the B5 rule in section 7).** The verbose `ASSOC req ... rx_ms=`
value is jiffies at `hap_handle_assoc()` ENTRY (`hi5622_ap_mlme.c:759-763`), not the request RX
arrival; therefore `post - rx_ms` excludes the +579 ms handler-start/queue term and would mislabel a
still-late H1 run as H2. The correct analysis uses data already in the captured dmesg:

* total latency = timestamp(`frame post ap_mlme_assoc_rsp`) - timestamp(matching
  `D2H DIRECT ... len=234 hdr g=1 id=13` assoc-RX event), compared to the client window 335.9 ms;
* queue term = `rx_ms` - matching id13 event timestamp;
* internal chain = post timestamp - `rx_ms`.

**Parity=1 disclosure.** The A30 patch does NOT change the A29 H2 routing (parity=1 routes the
assoc-response subtype through the class-1 path). An in-time post with no client `RX AssocResp` is
therefore H2-first, NOT a P-AS1/P-AS2 regression. A31 (per-frame CB: vendor zero-CB for AP-response
subtypes only) is the staged follow-up (D10 / REPORT 317). Expected outcome: auth should reproduce
A28 (parity=1); PASS is possible, PARTIAL-H1/H2 is at least as likely.

**Reconciliation of stale text (superseded by this section):** section 1 note "runs MGMT_CTL_PARITY=0";
section 4 "expected ~100-200 ms"; section 5 fire line with parity=0; section 8 "RUNG change
(MGMT_CTL_PARITY=0)"; section 9 items 6-7 "rung-only first lever" / "no fire script edited"; the
duplicate section-7 numbering; and `evidence/A30-readout.txt:41`. The authoritative run line is the
one in section 7 and REPORT 318: `MGMT_CTL_PARITY=1 FRAME_GAP_MS=20 KEEPALIVE_MS=1000
KEEPALIVE_SHAPE=0 AP_MLME_ASSOC_FIX=1 ASSOC_TX_AID=0`, F1b image, accepted stock-parity env, wave
`round289-a30`.
