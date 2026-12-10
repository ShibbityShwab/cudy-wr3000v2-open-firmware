# WPA3-SAE LANE - FINAL REPORT (clean-room hi5622 driver on luofu v2 / Cudy WR3000 v2)

**Status:** CLOSED as an honest documented negative for on-air 4-way completion; all host-side levers implemented, audited and wire-verified negative; the WPA3 bring-up positives and the proven TX data-plane result stand as separate deliverables.
**Date:** 2026-12-13. **Driver:** A118-fix61 - module `5c6aae73`/2,347,804 B/119 params, deploy `1377d1bb`/734,652 B/119, patch 0088 `e18e8fa0` (231,025 B, 5,428 lines, 106 hunks, 20 files), full KAT 28/28 exit 0 (TrackA-5 stock_setmac_once 87/87, A68 116/116, A60 13/13, A56 24/24), harness 55/55.
**Decision:** D276 (close the host-side WPA3 emission lane; no firmware patch without explicit owner approval).

## 1. What the lane PROVED (positives)

* **Host-SME AP path works:** ap_mlme=2 bring-up; client SAE auth+assoc on healthy boots; hostapd posts RSN Message 1/4 (A33 eapol_posts=4 eapol_tx=4 msg1=4 on msg1-complete boots; the fix37c publish-first ordering is verified and the scheduler submits in-window).
* **The carrier CAN radiate:** round437-a118fix39d produced A69 eapol_to_client=2 (min=max=155 B, FromDS) + hostapd RSN Message 1/4 PMKID x3 - the only observed on-air emission of EAPOL in this lane; that boot lacked client station context.
* **Class-5 structures decode:** round439 attempt 3 first decoded a class-5 node (cls5 cand=1 dec=1 st=0x71 f28/f2c populated); fix40's ring walk found cls5d rw=0 = submit-side signature.
* **The intermittent firmware->host 0x0B delivery defect (the original mission target) is instrumented and characterised:** fix42 mgmt_del - healthy boots seen=17 ok=17 drop=0 auth=2-5 filt=0x3c15 fv=1; no-auth boots deliver the 17 mgmt frames but ZERO auth frames reach the host (auth_to_client=0 vs auth_from_client=15), which gate-crashes the SAE association before msg1 can exist.

## 2. What the lane could NOT do (the documented negative chain)

All three host-side levers were implemented, independently audited, and **wire-verified in-vivo**; each left the class-5 emission chain flat:

| Lever | Param | Fire evidence | Result |
|---|---|---|---|
| V2 class-selector stamp | CLS5_CTL7 (ctl[7]=0x50 on L3' re-post) | round453: cls5h st=4 rpctl=01/00/50 | chain flat (cls5q pre==post, db/sts 0, ev 15/15) |
| V1 deferred cadence | CLS5_RP_DELAY_MS (guarded one-shot work item) | round455: cls5h dfr=4/4/0, all stamped, no inline re-posts | chain flat |
| V5 fallback route | CLS5_CTL4 (ctl[4]=0x00/ctl[5]=0x00) | round456: cls5h rpctl=00/00/50 | chain flat |
| per-class queue probe | fix59 cls5qd (band+0xD78..D84, credit, window, desc) | round457: identical pre/post, ev 14/14 | **CA 0x60860 fallback NOT taken** |
| Option A carrier lane | CLS5_LANE (guarded fix37c carrier, msg1 MPDU body) | rounds459: fires 1-5, sticky hls=1 each, 0x888e on air ZERO | **5/5 silent** |

**Conclusion:** the g0-id6 keepalive/direct-post handler does not route host-posted data frames into the class-5 queue manager (CA 0xBFE54) regardless of ctl[7]/ctl[4] or cadence; the host-side emission lane through this driver/firmware family is exhausted.

## 3. Firmware decode (why: the route selector)

Firmware g0-id6 handler CA 0x601FC-0x608B8; **route selector `ctl[4]`** at 0x602B4-0x602B6 (`cmp r3,#1 / bne.w 0x60860`):

* `ctl[4] != 1` -> **CA 0x60860 fallback** (forces ctl[7] class 5, auth-user pre-sync) -> queue manager **CA 0xBFE54** -> class-5 enqueue `[band+0xD78]` -> drain CA 0xB889E -> publish CA 0xB8820 -> submit wrapper CA 0xB8528. This is the leg the cls5q/cls5qd samplers watch and the A59b PASS-STEP that radiated (parity=0 => ctl[4]=0).
* `ctl[4] == 1` -> class dispatch on ctl[5]: class 0 -> 0x60332, class 1 -> 0x604E8, class 2 -> 0x60774, classes 3/4 -> 0x60860, class 5 -> 0x60332; classes 0/5 share the direct per-class TX-descriptor path (stages a descriptor at `[r8+r9*32+0xFC..0x104]`) - NOT the CA 0xBFE54 queue manager.

Our frames carried ctl[4]=0x01 (A27 fill); V5 set ctl[4]=0 on the deliberate re-post and the wire was verified - yet even then the fallback chain did not move (cls5qd identical pre/post, ev flat), i.e. the handler branch is not reached from host-posted frames of this family.

## 4. Deliverables / evidence anchors

* Driver package: A118-fix61 (pins in section header; report `next/trackA/A118-fix-wpa3-assoc-forward.md` sha `3f27cd2d`, pins `1af232f1`, both lab-PSK-redacted).
* Waves: round459-a118fix61 (manifest `7c70c6a0`, audited GO), plus round456/457/458 for the V5/cls5qd/option-A chain.
* Evidence: `round459-a118fix61/prior-fire/lane-ran-hls1-no-air`, `lane-ran-silent-2/3/4/5`; `round457-a118fix59/prior-fire/cls5qd-fallback-not-taken`; `round456-a118fix57/prior-fire/v5-ctl4-on-wire-chain-flat`; `round455-a118fix55/prior-fire/v1-cadence-verified-still-flat`; `round453-a118fix53/prior-fire/v2-stamp-confirmed-chain-still-flat`; `round450-a118fix50/prior-fire/hyp1-push-never-happens`; `round447-a118fix47/prior-fire/l2-wedge-ok-dfd2to0-noair`.
* Decode memos: `build/audit/a118fix51-decode.md` (`df8b0a6b`), `a118fix56-decode.md` (`4945c090`), `a118fix58-decode.md` (`3d85b810`); audit reports `build/audit/round45*-verify.md`.
* Records: REPORT 597-617 (this lane), EVIDENCE-INDEX EV-775..EV-789, DECISIONS D261-D276, BENCH-LOG rows 216-236.

## 5. Relationship to the proven TX data-plane deliverable

The original TX data-plane mission target is PROVEN separately: round385-a111 attempt7 (module 20be382a) - A33 PASS-FULL, A96 ping 2/2, A69 prot_to_client=39; deliverable `next/trackA/TX-DATA-PLANE-PROOF.md` sha `4f534a02` (repeatability caveat: class-5 direct carrier is boot-intermittent). The WPA3 lane's negatives above do not weaken that result; they localise the remaining gap to the firmware g0-id6 handler route.

## 6. Open items (owner-only)

1. OpenWrt PR-1 (D188/D191): real legal name/e-mail for the kernel DCO Signed-off-by + MAINTAINERS entry; owner approval of the v2 30-patch posted form; one attended Path-B bootstrap install on inactive pair B (recovery armed) + platform_do_upgrade rollback test. Rebuilt L0 image 6,267,199 B sha 27d2b9fe (deterministic, never booted, NOT FLASHABLE).
2. Optional firmware-patch route for the WPA3 emission lane: explicitly out of scope without owner approval.
3. Optional further fire-hunting remains possible (round437-class radiating boots are rare), but no host-side lever remains to change the outcome.
