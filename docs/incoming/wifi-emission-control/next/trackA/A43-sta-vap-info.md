# A43 - the A42 band-stage witnesses and the vendor-parity 0x0077 sta_vap_info_syn (ap_mlme_sta_vap_info, default off)

STATUS: host-only Phase-A43 deliverable of lane wifi-emission-control, TrackA.  It lands the two
A42 deliverables: (P0) the read-only band-stage witness set that names which HAL class-1
rate-walk input is zero (the candidate list A42 section 3 could not measure), and (P1) the one
vendor assoc-window frame our line never sent - the 4-byte g0 id1 key 0x0077
sta_vap_info_syn {AID, uapsd=0, txopps=0}, posted immediately after the 0x07D5 inside the
existing ap_mlme_user_cfg family, plus an optional 0x07D1 bandwidth-parity sub-lever.  The new
parameter ap_mlme_sta_vap_info (uint, 0644, default 0) keeps the accepted line byte-identical
at 0 (no 0x0077 post, 0x07D1 body[2]/[3] stay 0), and value 1/2 only acts inside the family,
which itself is only reachable when ap_mlme_user_cfg=1.  No firmware change, no new MAC
register, no H5 shadow publish, no HT/VHT/HE handle-block guess (that is the A43 decode if the
witnesses point there).  No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched; no fire script edited.

Pins (full detail in evidence/A43-pins.txt):
- module 1,976,744 B sha256 cff6d1763d2c909628a3e7fecf8a71aa8fac921b86830d2d135ed19c1693c99c (104 params)
- strip-debug deploy 590,320 B sha256 adc7786da0c02ca4f56bf323ec5917fc142d5bb88f0865aa7392118c212b769e
- patch 0020 sha256 2f1f2a920a6c19199d530d174cc649463da8b2810b5e3a7c3c4844ed47406c11, 15,620 B, 387 lines, 8 hunks, 2 files
- KATs 116/116, 87/87, 85/85 + the (unchanged) host frame/gate harness re-run 29/29 PASS
- build gate EXPECT_PARAMS 103 -> 104; tools/build.sh sha256 195222a5...

## 0. P0 - read-only band-stage witnesses (no functional change)

A42 decoded that the A41 fire stopped at the CA 0x8F120 band-failure branch (state=0x20) after
the class-1 data sub-builder (CA 0xEF2A8) failed its 8-class rate-context walk in both passes and
wrote status[0]=status[1]=2.  The walk can only fill the (req+0x22 & 0x3f80) gate from
firmware-internal tables, so A42 listed the unmeasured zero candidates.  h2d_status now reads
them (all via hi5622_fw_ram_read, SKIPPED when the windows are not programmed/armed; h2d_status
is already captured in the fire read pack, so the tight cfg80211_status budget is untouched):

| row | CA / decode | A42 basis |
| --- | --- | --- |
| vap144c | CA 0x0015DE54, low byte | VAP rate-family state read at CA 0xEF368-0xEF374 (must be 1..3 for the pass-1 fallback) |
| d6f | CA 0x0015D774, byte 3 | vap+0xd6f, the band byte the scheduler builder passes (A42 section 2.3) |
| grp0..3 | CA 0x0015D804 + 0x14*g, byte 1 = vap+0xdfd+0x14g | per-AC queued-request count (< 2 required) |
| vap3e0 / 3e2 / 3e4 / 18c | CA 0x0015CDE8 (low16 AID, high16 +0x3e2), 0x0015CDEC, 0x0015CB94 | the 0x0077 worker fields (AID, uapsd, flag) |
| band valid+words | CA 0x001A852C + 8*r (word0 byte 2 = valid byte CA 0x001A852E + 8*r) | the per-(chip,band,class) validity byte the walk tests |
| firmware rows u0/u1 | CA 0x00167E78 + 0x40*user (cnt at row+0, sn at row+0x10, rates at row+0x20+4r) | the per-user rate rows FUN_000EE49C reads (chip object 0x00167954 + 0x524 + ...) |
| user aid=1 | meta CA 0x00171510 (count@+0, stride@+4, base@+0x14, bitmap ptr 0x00171518+8; bit 1 required): +0x18/1c/20/24/28, +0x3a/3b/3c/3d, HT 44 B @+0x50, VHT 24 B @+0x7C, HE 58 B @+0x94, per-class 0xEC/0xF0/0xF8/0xFC r0..r7 | the A37/0x07D5 user object and FUN_000EE4D4 pre-checks |
| group counter block | CA 0x001675AC (+0x10*band) already printed by the A41 tx_kick row | scheduler submit/runs/flag/state |

Each section prints an ok/SKIPPED prefix; a SKIPPED decider makes the fire INVALID (never a
guess).  The helper is read-only: objdump shows only hi5622_fw_ram_read calls in the block, no
write helper exists.

## 1. A42 hypothesis mapping

| A42 item | verdict in A42 | this patch |
| --- | --- | --- |
| state 0x20 = CA 0x8F120 band-failure after the class-1 sub-builder wrote status[0]=2 (both passes) | [V] raw decode | unchanged; the P0 witnesses classify which walk input failed |
| **proven host gap 1: the 0x07D5 HE/VHT/HT handle blocks are posted ZERO** | [V] (vendor setters copy verbatim; our bodies zero) | not guessed here (layouts undecoded - the A43 decode if the witnesses point there); the P0 user HT/VHT/HE rows now show their firmware side |
| **proven host gap 2: the 0x07D1 bandwidth/protocol fields are posted ZERO** | [V] | **implemented as the value-2 sub-lever**: body[2]/[3] = 1/1 (vendor bw parity) so one boot can separate it |
| **proven host gap 3: the vendor 0x0077 sta_vap_info_syn is NEVER posted** | [V] (grep = 0 senders; vendor sends it right after the 0x07D5) | **implemented at value 1/2**: post g0 id1 key 0x0077 len 4 {AID, 0, 0} after the 0x07D5 with its own dmesg marker |
| H2R-1 per-STA rate context empty | leading [I]; the band valid bytes/rate rows are the deciders | P0 rows name it |
| H2R-3 VAP rate-family state (vap+0x144c) | open [I] | P0 row names it |
| H2R-4 AC flow control (group counts >= 2) | open [I] | P0 row names it |
| H2R-5 user per-class helper early-return | open [I] | P0 per-class 0xEC..0xFC rows name it |
| H5 shadow publish | refuted [V] | not patched (explicitly not recommended) |

## 2. P1 - the 0x0077 frame and the 0x07D1 bw sub-lever (the exact patch)

Carrier: the proven g0 id1 config-event shape (hdr[12] token[8] key[2] len[2] body[len] pad[4]),
factored into hap_post_cfg_frame() and re-used unchanged for the five A37 family frames.

0x0077 body (4 B): [0..1] = AID little-endian, [2] = uapsd 0, [3] = txopps 0.  Provenance:
vendor builder CA 0x63704 (hmac_config_sta_vap_info_syn, body = {AID, uapsd, txopps}); firmware
worker CA 0x083E70 copies body[0..1] into vap+0x3e0 and the per-user AID row at
CA 0x01064260+0x50*user+8, body[2] into vap+0x3e4, and body[3] bit0 into vap+0x18c bit1 (the
zero tail is decoded-safe).  Order: immediately after the 0x07D5 post, matching the vendor
hmac_process_assoc_rsp_user_sync sequence (cap -> info -> rate -> sta_vap_info).  Post marker:
"frame post 'ap_mlme_sta_vap_info'" with total 32 B (carrier total = 28 + len; this corrects
A42's "48 B" note) - distinct from the 0x07D3 frame which has the same 32-byte length.

0x07D1 bw parity (value 2 only): body[2] = cur bw = 1 and body[3] = avail bw = 1 for the 20 MHz
AP (vendor builder CA 0x634C4 sources them from user+0x53/0x54; the stock band-config bodies use
bw=1; A36's "0 = 20 MHz" was unproven).  Value 1 posts 0x0077 only, so the two A42 sub-causes
can be separated in one boot.

Fail-closed: every post (including 0x0077) counts success in assoc_user_cfg or refusal in
assoc_user_cfg_refused, logs a dev_warn on refusal, and the association is never aborted.  The
new parameter is only consulted inside hap_post_user_cfg(), which is only called from the
existing "if (hi5622_ap_mlme_user_cfg)" site, so the accepted line at 0 is byte-identical.

NOTE for the rung: with ap_mlme_sta_vap_info=1/2 each association now posts SIX family frames
(the five + 0x0077), so the A37/A42 count rule must be cfg_posts % 6 == 0 (with cfg_refused == 0).
A rung still using % 5 would mark a valid run INVALID.

## 3. Default-off proof

Source: no 0x0077 path and no bw write exist outside the two parameter tests; the family is
reached only through the existing ap_mlme_user_cfg guard.  Built module
(evidence/A43-guard-disasm.txt): ap_mlme_sta_vap_info = hap+0x470 (0x884).
  34880: ldr r3,[r4,#0x470]; cmp #1; movwhi #0x101 -> only >= 2 sets the 0x07D1 bw bytes;
  3489c: ldr r3,[r4,#0x470]; cmp #0; beq -> skips the 0x0077 body build and post entirely;
  35c78: the single bl hap_post_user_cfg call site (inside the ap_mlme_user_cfg guard).
hap_post_user_cfg itself is the only caller of hap_post_cfg_frame with the "ap_mlme_sta_vap_info"
marker.  Params 103 -> 104 only adds the inert lever.  The P0 witness is read-only.

## 4. Expected fire evidence (A42 section 7, round295-a42)

| witness | expected if the missing input was the cause |
| --- | --- |
| bandstage rows u1 / rate words | become nonzero where the per-STA rate rows were empty |
| bandstage band valid bytes (CA 0x001A852E+8r) | 1 for some class r |
| vap144c (CA 0x0015DE54) | 1..3 if the VAP rate-family state was the zero |
| vap3e0 (CA 0x0015CDE8) | equals the client AID (00 01) after the 0x0077 post |
| vap18c (CA 0x0015CB94) | recorded (bit1 comes from 0x0077 body[3] bit0 = 0) |
| user blocks / per-class 0xEC..0xFC | name whether the user rate context is empty |
| sched submit (CA 0x001675AC) | >= 1 (then u1t0 rptr > 0) |
| u1t0 cell (CA 0x010608B0) | {ring, >= 1, > 0} |
| data_tx_status | completed >= 1, eapol tx >= 1, msg1 >= 1 |
| dmesg | one "frame post 'ap_mlme_sta_vap_info'" (32 B) per association |
| client | EAPOL-Key RX lines; CTRL-EVENT-CONNECTED on PASS-FULL |

## 5. Fire plan (round295-a42; owner-side)

Line: the A41 line exactly (F1b image, round294 lineage) + this module (params 104) +
data_tx_kick=1 data_tx_notify_mode=1 data_tx_user=1 ap_mlme_user_cfg=1
ap_mlme_sta_vap_info=1 h2d_send_budget=8.  (A42's report suggested value 2; this round uses 1
so the 0x0077 frame is the only functional delta; value 2 is the next A/B if the witnesses still
show zero bw-dependent inputs.)  One attended cold boot, one module load, no rmmod/reload;
recovery door armed, bench link PASS, UART read-only; keep every A28/A30/A33/A35/A37/A41
gate/verdict block.

- ENTRY WITNESS (mandatory): u1t0 ring != 0 and wptr >= 1; switch_sent=1; notify_sent >= 2;
  handler_runs >= 1; corrected A40 witnesses present and not SKIPPED; every band-stage row not
  SKIPPED; cfg_posts % 6 == 0 && cfg_refused == 0; one
  "frame post 'ap_mlme_sta_vap_info'" line per association.  A SKIPPED decider -> INVALID.
- PASS-STEP: submit >= 1 AND u1t0 rptr > 0 AND completed >= 1 AND eapol tx >= 1 AND msg1 >= 1
  AND the client log shows an EAPOL-Key RX witness in the same window.
- PASS-FULL: CTRL-EVENT-CONNECTED.
- PARTIAL-TX: rptr/completed advance but no client EAPOL-Key RX -> the next wall is on-air/
  rate/RX (record, no retry in the same boot).
- FAIL classification (from the P0 witnesses):
  * rows u1 == 0 for all 8 classes AND band valid bytes 0 -> H2R-1 (per-STA rate context
    empty): the A43 decode target is the 0x07D5 HT/VHT/HE handle layouts from the assoc IEs +
    the per-band valid-entry writer.
  * band valid bytes 1 for some class AND rows 0 AND vap144c == 0 -> H2R-3 (VAP rate-family
    state): decode the writer of vap+0x144c.
  * group counters >= 2 -> H2R-4 flow control: re-run with the AC queues drained (no kick
    during the family window) before any further decode.
  * user per-class 0xEC/0xF0/0xF8/0xFC nonzero/garbage -> H2R-5 helper early-return: decode the
    user rate-class installer.
  * state == 0 -> the different class path: re-read the class selector from CA 0x001A6C18.
  * state & 0x4 builder error / & 0x8 user object / & 0x2 request pool.
  * submit >= 1 and rptr 0 -> the SMAC/queue side (H5/H6); no host shadow write.
- INVALID: any standard gate failure; module pin/sha/params mismatch; entry witness missing;
  any decisive witness SKIPPED; class-control verdict used as evidence.
- STOP: unchanged from A33/A35/A37/A39/A41 (no reload; failed table read-back closes the lane;
  page/mask drift, SError/panic, H2D refusals beyond the liveness stub -> stop; one completion
  poll per load).

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 103 -> 104 (EXPECT_CC 63 unchanged); tools/build.sh sha256
  195222a5...
- Two clean builds: CC=63 warnings=0 errors=0 params=104, vermagic 6.18.60 SMP mod_unload
  ARMv7 p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- Host frame/gate harness: re-run unchanged (the A42 change adds no h2d message id) - 29/29
  PASS.
- Patch 0020: 15,620 B, 387 lines, 8 hunks, 2 files, +281/-36; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff
  reproduces the installed patch; git apply --check OK.
- Scope: exactly h2d_send.c (P0 witness) and hi5622_ap_mlme.c (P1 parameter/family) changed;
  h2d_send_logic.*, h2d_frames.*, hi5622_hcc.h and all A25..A41 files untouched; the F1b image
  / tracked firmware / fire scripts untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current REV2b+...+A41 tree)
    mkdir -p /tmp/a43/snapshot
    cp -p <tree>/h2d_send.c <tree>/hi5622_ap_mlme.c /tmp/a43/snapshot/
    sha256sum /tmp/a43/snapshot/*   # see evidence/A43-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=104

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a43/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a43/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect cff6d176... / adc7786d... both times

    # 3. KAT
    OUT=/tmp/a43 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0020 from the pre-edit copies + the edited tree
    cd /tmp/a43
    : > 0020-band-stage-sta-vap-info.patch
    for f in h2d_send.c hi5622_ap_mlme.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0020-band-stage-sta-vap-info.patch || true
    done
    sha256sum 0020-band-stage-sta-vap-info.patch   # 2f1f2a92...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A43-patch-verify.txt)

    # 6. default-off binary guard check
    #    (see evidence/A43-guard-disasm.txt)

    # 7. host frame/gate harness (device-free regression)
    #    (see evidence/A43-host-frames.log)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| state 0x20 is the CA 0x8F120 band-failure branch after the class-1 walk wrote status[0]=2 | [V] | A42 raw decode; overturned only by a runtime dump showing another writer |
| the 0x07D5 HE/VHT/HT blocks and the 0x07D1 bw/protocol fields are posted zero; the vendor 0x0077 frame was never sent | [V] | A42 section 3/4.1 + A41 fire pack; vendor builder CAs 0x633E8/0x634C4/0x63704 |
| at ap_mlme_sta_vap_info=0 the accepted line is byte-identical | [V] | source + built-module guards (34880/3489c) + identical builds; params 103 -> 104 only adds the lever |
| at 1 the 0x0077 frame is posted after the 0x07D5 with the {AID,0,0} body | [V] | source + the single call-site/hap_post_cfg_frame marker disassembly; the fire dmesg line is the wire proof |
| the zero body tail (uapsd/txopps) is decoded-safe | [I] | the firmware worker only consumes body[0..1], [2] and [3] bit0 (A42 raw decode); a wrong nonzero would change VAP flags |
| the 0x0077 install makes the class-1 rate walk succeed (H2R-1/H2R-3 etc.) | [I] | this fire's P0 witnesses decide; the frame alone is one of three proven gaps |
| which of the A42 candidate inputs is actually zero | [U] before this fire | the P0 rows measure it; a SKIPPED row is INVALID, not a value |
| the HT/VHT/HE handle-block layouts and the per-band valid-entry writer | [U] | A43 decode if the witnesses point there (not guessed here) |
| H5 as a host gap | [V] refuted | A40/A42; no shadow publish |
| no on-air capture | [U] limit | PASS-STEP relies on the client EAPOL-Key RX witness |

## 9. Risks (A42 section 7/8 + patch-specific)

1. The 0x0077 body tail bytes are zero by decode ([V] layout, [I] acceptance); bytes[2]/[3] = 0
   are safe zeros (the worker only reads them).
2. The family posts are attempted in vendor order but not gated on the previous frame success
   (our fail-closed family semantics).  A refused 0x07D5 makes the 0x0077 AID/user mapping less
   meaningful; the dmesg "NOT posted" lines and cfg_refused make this visible.
3. The 0x07D5 HE/VHT/HT handle blocks remain ZERO in this fire: their layouts are the A43
   decode target.  If the P0 rows show the user rate rows/per-class sections empty, the next
   decode is those blocks from the assoc IEs, not another H2D message hunt.
4. The family post count becomes SIX per association at ap_mlme_sta_vap_info=1/2, so the rung
   count rule must be cfg_posts % 6 == 0; a rung still using % 5 would mark a valid run INVALID.
5. A SKIPPED band-stage row makes the classification INVALID - capture h2d_status after the
   family posts and again after the client window.
6. No on-air capture: PASS-STEP uses the client own EAPOL-Key RX witness.

## 10. Evidence map

* evidence/A43-build-gates.txt, A43-build1-gates.out, A43-build2-gates.out - the two clean
  builds (params=104)
* evidence/A43-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A43-build1.log, A43-build2.log - raw build logs
* evidence/A43-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A43-host-frames.log - the device-free harness regression run (29/29)
* evidence/A43-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, scope
* evidence/A43-guard-disasm.txt - the two parameter guards (0x07D1 bw at >=2, 0x0077 at !=0),
  the single family call site, and the P0 witness compiled immediates
* evidence/A43-readout.txt - the P0 witness table, the P1 frame/bw spec with provenance, the
  post-count rule correction, expected fire evidence and the fire plan with the witness-based
  FAIL classification
* evidence/A43-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a43/
* A42 is the decode this implements; A25/A28/A30/A32/A34/A37/A39/A41 were not edited.

## 9. Round-1 audit (a43-verify) staging fixes and FINAL pins (2026-12-05)

The A43 deliverable itself was verified GO (module/deploy/patch, P0 witness addresses + read-only +
SKIPPED gating + compiled immediates, P1 default-off guards 0x34880/0x3489c and single call site
0x35c78, vendor 0x63704 + firmware 0x83E70 0x0077 provenance, KATs + 29/29 harness, A41->A43 delta is
exactly patch 0020). The staged line had three blocking stale pins and one diagnostic sed bug, all fixed:

1. wrapper host gate params 103 -> **104** (would have aborted exit 12 before the rung);
2. rung module-sha pin -> **adc7786d...** (would have failed the box gate after insmod);
3. rung params 103 -> **104**;
4. A43_VAP sed had a duplicated literal that never matched -> fixed to
   `s/.*bandstage vap: \([^|]*\).*/\1/p` (the GATES vap field now prints values).

Self-tests: A43 block marks BAND-STAGE WITNESSES PRESENT with a realistic witness line and INVALID with
any SKIPPED (14 skipped -> INVALID).

**FINAL staged pins:** wrapper `6e1f1307b8f4dce0aeb926a55acebcfec066fc4da95b1615ad02af6fcdb921b5`,
rung `34218750746c4dc0a78eb450da3ff00814da5dfe2f15b657bd1758add4feec43`; module `cff6d176...`/
deploy `adc7786d...`/patch 0020 `2f1f2a92...` unchanged; wave `round295-a42`.
