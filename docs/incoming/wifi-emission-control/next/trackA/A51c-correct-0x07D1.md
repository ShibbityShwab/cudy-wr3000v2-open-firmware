# A51c - value 5: the vendor IE->handle parity (correct 0x07D1 fields, runtime 0x07D5 HT block; no new param, params stay 106)

STATUS: host-only Phase-A51c deliverable of lane wifi-emission-control, TrackA.  The A51c
IE->handle decode (build/audit/a51c-ie-handle-decode.md) refuted the A51b H2 hypothesis and found
the one remaining decoded IE->user-config divergence.  A51c adds VALUE 5 to the existing
ap_mlme_user_rate_ie parameter (values 0-4 byte-identical to the A51b/frozen packages; no new
parameter, params stay 106): the 0x07D5 body keeps the value-2 semantics (VHT/HE zero, mode
IE-derived) but replaces the HT block with the RUNTIME vendor AP-role IE->handle transform, and
the 0x07D1 body becomes the vendor-parity 16-byte body with the IE-derived [2]=ampdu_exp,
[3]=mpdu_spacing and [7]=bw_cap.  A new pure, host-KATed hap_rate_ie_user_cfg() computes the 44-B
HT block and the three fields from the association-request IEs; for our fixture it reproduces the
stock-captured block and the value-2 0x07D5 body (sha 49d5fee7...) exactly, and the value-5 0x07D1
body is sha 69917ea6....  Only the two bodies change; carrier/keys/totals/pad and the H2D validator
are untouched.  No device contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger
untouched; no fire script edit.

Pins (full detail in evidence/A51c-pins.txt):
- module 2,010,112 B sha256 e88159e9dd64d4276d16adfc58e7c92ee6288da202d5c2cf3e08e8f1e53bae42 (106 params, UNCHANGED)
- strip-debug deploy 604,636 B sha256 e66ba96a7f6033e74108988a14041912b26c3318a9fd6e19c1af96b080b62f26
- patch 0026 sha256 f00834b669768789812e36f47a9edb81b9894214497cbff940a74252d6b1a40d, 10,841 B, 262 lines, 7 hunks, 3 files (+196/-4)
- KATs 116/116, 87/87, 85/85 + the extended mode/body/transform KAT 65/65; host frame/gate harness 55/55
- build gate and KAT tool UNCHANGED: EXPECT_PARAMS 106, tools/build.sh sha 722226d1..., tools/run-kat.sh sha fb2917ae...

## 0. The H2 refutation and the remaining divergence

A51b value 2 restored the lane compared with the A51 fire (rptr/msg1 completion came back) but the
client still stayed silent after the association: the lane completes TX, the client decodes nothing.

H2 REFUTED [V].  The vendor host AP-role IE->handle transform (hi5622v100_wifi.ko
hmac_search_ht_cap_ie_ap CA 0x90528 + helpers CA 0x2170C/0x90650/0x907B4/0x2A014/0x90440/0x904B4/
0x90714/0x20850/0x90414) applied to the client's REAL on-air HT Capabilities IE (fixture assoc
request: payload ff0903ffff0000...0000, htcap 0x09FF, AMPDU 0x03) reproduces the stock-captured
44-B HT block ff1e010305007f09ffff + 34x00 BYTE-FOR-BYTE.  In that map HT[3] = p[2]&3 is the
A-MPDU length exponent (3) and HT[4] = max((p[2]>>2)&7, 5) the min MPDU start spacing (5) - they
are not bandwidth.  A51b value 3 (HT[3]=HT[4]=1) was therefore a misdecode and is kept only as the
documented value for reproducibility (it also lowered uE0 to 0x3FFF).

Remaining divergence [V decode].  The only remaining decoded IE->user-transform difference in our
line is outside the 0x07D5 blocks: the 0x07D1 body fields [2]/[3] (our line sends 1/1; the vendor
transform derives amplitude exponent 3 / min spacing 5 from the same user handle bytes) and [7]
(our line sends 3 = HSOP_ASOC_STATE_FT; the vendor sends 1 = the IE-derived user bandwidth cap
(HT[6]>>1)&1 = 1 for this client).  The vendor 0x07D1 builder CA 0x634C4 sources them from
user+0x53/+0x54/+0x3A, and the stock capture shows 03 05 ... 01 for the same MT7922 client.

The A51c report also records a new on-air finding (section 6): our beacon advertises HT40- while
hostapd and the assoc response are HT20.  That is a separate, AP-side format/bandwidth hypothesis
for the silence; if value 5 leaves the lane intact but the client silent, the next step is a
NO-FIRE beacon HT-op / 0x0127 wireless-mode decode, not another user-cfg value.

## 1. A51c mapping

| A51c item | verdict | this patch |
| --- | --- | --- |
| H2 (captured HT block wrong for our fixture) | REFUTED [V] | value 3 stays as documented misdecode; value 5 uses the runtime transform |
| vendor IE->handle transform reproduces the captured 44-B HT block | [V] | implemented as the pure hap_rate_ie_user_cfg() |
| remaining divergence: 0x07D1 [2]/[3]/[7] | [V] decode | value 5 sends ampdu_exp/mpdu_spacing/bw_cap |
| 0x07D5 value-2 body is correct for our fixture (49d5fee7...) | [V] | value 5 = value-2 semantics + runtime HT block (same sha for the fixture) |
| format/bandwidth on-air hypothesis (beacon HT40- vs assoc HT20) | [I]/[U] | not touched; the next no-fire decode if the client stays silent |
| frozen values 0-4 / params 106 | required | unchanged, KAT re-asserted |

## 2. The value-5 bodies (0x07D5 0x90 B, 0x07D1 16 B; carrier/keys/totals/pad unchanged)

0x07D5 value-5 body = AID(2) | HE 58 x 00 | VHT 24 x 00 | runtime HT 44 B | nrates 0x0c |
legacy rates 02 04 0b 0c 12 16 18 24 30 48 60 6c | mode 0x02 | 00 00.  For our fixture the
transformed HT block is ff1e010305007f09ffff + 34x00, so the body is byte-identical to the A51b
value-2 body: sha256 49d5fee74d4a24b85fad80812230528d93a0f442ac447828796f276855f8d89a.  If the
HT Capabilities element is absent/truncated the path falls back to the frozen value-2 block.

0x07D1 value-5 body = 01000305020202010101000100000000 (16 B): [0..1]=AID, [2]=ampdu_exp=3,
[3]=mpdu_spacing=5, [4..6]=mode x3=02 02 02, [7]=bw_cap=1, [8]=[9]=1, [10]=0, [11]=1, trailer 0.
sha256 69917ea692dfb360a96c8e2c36d757ea8f5afd60c365b0dc6fe5569ec539e430.

0x07D3/0x07D7 bodies are the A51b content for every nonzero value (0x07D3 [2]=5, 0x07D7 =
captured 12-B cap blob + AID).  0x07D4/0x0077 unchanged.

Provenance: client HT Cap payload from the on-air fixture assoc request
(analysis/fixture-assoc-ies.txt); transform field map from the A51c report section 1 (vendor host
AP path CA 0x90528 + helpers); 0x07D1 field map from the vendor builder CA 0x634C4 and the stock
capture 0x07D1 body 03 05 ... 01.  Both bodies were independently reconstructed from the raw
fixture IE blob and the report map and match analysis/a51c-bodies.txt exactly.

## 3. The runtime transform (pure, host-KATed)

hap_rate_ie_user_cfg(ies, len, ht44[44], &ampdu_exp, &mpdu_spacing, &bw_cap) in
hi5622_ap_mlme_logic.c:
- find EID 45 with length >= 26 (truncated/no HT Cap -> -ENOENT, outputs zeroed);
- p = payload, H = p[0] | p[1]<<8;
- ht[0..1] = 0x1EFF if H bit11 else 0x0EFF; ht[2]=1; ht[3]=p[2]&3; ht[4]=max((p[2]>>2)&7,5);
  ht[5]=(p[20]>>2)&1; ht[6] = LDPC | 40MHz<<1 | smps_map(H bits2-3)<<2 | GF<<4 | SGI20<<5 |
  SGI40<<6; ht[7] = RX-STBC | Max-AMSDU<<3 | H bit12<<4 | H bit14<<6;
  ht[8..17] = p[3..12] (ht[17]&=0x1F); ht[38..41] = TxBF word from p[21..24] split at bit 15 /
  bit 14; ht[18..37]/[42..43] = 0 (fresh-user preserved fields);
- ampdu_exp=p[2]&3, mpdu_spacing=max((p[2]>>2)&7,5), bw_cap=(H>>1)&1.
For the fixture: ht44 sha256 dc02a852f93d1e5d2918d1500be7bf34ea0ecf2594a96bdcc3dc05b2ef9a0095,
ampdu_exp=3, mpdu_spacing=5, bw_cap=1, mode 0x02 (the existing hap_rate_ie_mode).

## 4. New KAT vectors

The extended KAT (run-kat.sh 4th block) now has 65/65 checks: the A51 27 mode-bit checks, the A51b
23 body-construction checks (values 0-4 still asserted at shas 7ee1ac48/6f3c2c5b/49d5fee7/
2ac73af2/e8217cfa), plus 15 A51c checks: the fixture transform ht44 bytes+sha, ampdu_exp=3,
mpdu_spacing=5, bw_cap=1, mode 0x02, the value-5 0x07D5 body sha 49d5fee7..., the value-5 0x07D1
body sha 69917ea6... (bytes and sha), and the bounds/truncation/op-element negatives (no IE,
HT-operation-only EID 61, VHT-only EID 191, truncated HT Cap len 25 -> -ENOENT with zeroed
outputs).

## 5. Default-off proof

- No new parameter: modinfo stays 106; the build gate EXPECT_PARAMS=106 is unchanged
  (tools/build.sh sha 722226d1... unchanged this round).
- Values 0-4 are byte-identical to the A51b package: the new value-5 branch sites are behind
  cmp #5 tests inside the already-guarded nonzero lever paths (built-module evidence:
  36ec4/36f38/37034 cmp #5; calls at 37060 hap_rate_ie_user_cfg, 37170
  hap_rate_ie_07d5_body_ie, 371dc hap_rate_ie_07d1_body; the values 1-4 and the value-5
  fallback still call the unchanged hap_rate_ie_07d5_body), and the KAT re-asserts all five prior
  body shas.
- At value 0 the accepted wire is byte-identical (legacy 0x07D5/0x07D1 paths untouched).
- No carrier/validator/witness change: h2d_send.c, h2d_frames.c, hi5622_frame_post.c are
  byte-identical to the A51b pins.

## 6. Expected fire witnesses (round304-a51c, value 5)

| witness | expected |
| --- | --- |
| 0x07D1 consumed | u3a word 0x0103 -> 0x0101 (first fire with user+0x3A=1), u3b/u3c=0x01/0x01, u20=0x00020202 |
| 0x07D5 consumed | HT block = transformed 44 B (h2d word-swapped witness ht=03011eff097f00050000ffff...), VHT/HE blocks zero |
| masks | uE0=0x0000FFFF, uE4=0x00000000, uE8=0x00000000 |
| A38 lane | submit >= 1, runs >= 1, state=0x1; u1t0 rptr > 0 |
| A33/data_tx | eapol_posts=4, eapol tx >= 1, msg1 >= 1, msg1 TX completion >= 1 |
| client | EAPOL-Key RX >= 1; PASS-FULL = CTRL-EVENT-CONNECTED (+ ARP) |

## 7. Fire plan (round304-a51c; owner-side)

Line: same A49 line as round300/301/302 (same wrapper/rung/scripts, ch6 HT20 fixture, client
MT7922, A49 band_ctx, data_tx/kick/notify params) + the A51c module (params 106) +
AP_MLME_USER_RATE_IE=5.  One attended cold boot, one module load, no rmmod; recovery door armed,
bench link PASS, verified UART capture; W = build/linux-kbuild/waves/round304-a51c.
RUNG: expect effective 5/5 and params=106 in the A51 GATES row; otherwise INVALID.
ENTRY GATES: A28 valid (client authenticated+associated); switch_sent=1; handler_runs>=1;
submit>=1; cfg_posts % 6 == 0 && cfg_refused == 0; pre snapshot of uE0/uE4/uE8; no SKIPPED
decider; modinfo 106 params; working UART capture.
PASS-STEP: client EAPOL-Key RX >= 1 AND msg1 TX completion >= 1 (the pair is the target).
PASS-FULL: CTRL-EVENT-CONNECTED (+ ARP).
DECIDERS: lane intact (rptr>0, msg1>=1) + client silent -> the remaining wall is on-air
format/bandwidth (report section 6: beacon advertises HT40- while hostapd/assoc response are
HT20); next is a NO-FIRE beacon HT-op / 0x0127 wireless-mode decode, not another user-cfg value.
Lane broken (rptr=0 or msg1=0) -> back out to value 2 (the 0x07D1 change is not safe); no further
user-cfg fires.  INVALID: effective value != 5; u3a != 0x0101; blocks/masks not as above;
cfg_refused; any standard A28/A37/A38/A43/A45/A49 gate failure; SKIPPED decider; no working UART
capture.  STOP: unchanged rules (no reload; panic/SError/page alarm; H2D refusals beyond the
liveness stub).

## 8. Build / KAT / patch verification

- Params stay 106; build gate unchanged (EXPECT_CC 63, EXPECT_PARAMS 106); tools/build.sh and
  tools/run-kat.sh shas unchanged.
- Two clean builds: CC=63 warnings=0 errors=0 params=106, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 plus the extended KAT 65/65 (27 mode + 23 body + 15 A51c).
- Host frame/gate harness: 55/55 PASS (unchanged).
- Patch 0026: 10,841 B, 262 lines, 7 hunks, 3 files, +196/-4; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff reproduces
  the installed patch; git apply --check OK.
- Scope: exactly hi5622_ap_mlme_logic.h/.c (pure transform + value-5 builders) and
  hi5622_ap_mlme.c (value-5 branches + docs) changed; h2d_send.c, h2d_frames.*,
  hi5622_frame_post.c, the A49 band_ctx code, build scripts and all other files unchanged; the
  F1b image / tracked firmware / fire scripts untouched.
- Independent verification: the transform and both value-5 bodies were reconstructed from the raw
  fixture IE blob and the report map with an independent computation; ht44 sha dc02a852..., 0x07D5
  sha 49d5fee7..., 0x07D1 sha 69917ea6... all match analysis/a51c-bodies.txt - no divergence.

## 9. Regeneration commands

    # 0. pre-edit copies + base shas (current A51b tree)
    mkdir -p /tmp/a51c/snapshot
    cp -p <tree>/{hi5622_ap_mlme_logic.h,hi5622_ap_mlme_logic.c,hi5622_ap_mlme.c} /tmp/a51c/snapshot/
    cp -p <lane>/tools/stockparity_kat_user_rate_ie.c /tmp/a51c/snapshot/
    sha256sum /tmp/a51c/snapshot/*   # see evidence/A51c-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=106 (UNCHANGED)

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a51c/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a51c/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect e88159e9... / e66ba96a... both times, 106 params

    # 3. KATs (the 4th block now runs 65 checks)
    OUT=/tmp/a51c bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85 + 65

    # 4. host frame/gate harness (device-free; unchanged harness)
    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>         -o /tmp/a51c/host_frames_test /tmp/a49/host_frames_test.c         <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    /tmp/a51c/host_frames_test   # 55/55

    # 5. regenerate patch 0026 from the pre-edit copies + the edited tree
    cd /tmp/a51c
    : > 0026-a51c-value5.patch
    for f in hi5622_ap_mlme_logic.h hi5622_ap_mlme_logic.c hi5622_ap_mlme.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0026-a51c-value5.patch || true
    done
    sha256sum 0026-a51c-value5.patch   # f00834b6...

    # 6. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A51c-patch-verify.txt)

    # 7. default-off / value-5 branch binary check
    #    (see evidence/A51c-guard-disasm.txt)

## 10. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the vendor AP-role IE->handle transform reproduces the stock-captured 44-B HT block from our client's real HT Cap IE | [V] | report section 1 + independent reconstruction (matches a51c-bodies.txt) |
| HT[3]/HT[4] are A-MPDU exponent / min MPDU spacing, not bandwidth; value 3 was a misdecode | [V] | transform map CA 0x90528/0x2A014 + stock capture |
| the only remaining decoded IE->user divergence is 0x07D1 [2]/[3]/[7] | [V] decode | vendor builder CA 0x634C4 + stock capture |
| value-5 0x07D5 body = 49d5fee7... and 0x07D1 body = 69917ea6... | [V] | KAT + independent reconstruction |
| values 0-4 and params 106 are untouched | [V] | source guards + cmp #5 branches + KAT re-asserted shas + identical builds |
| value 5 fixes the client silence | [U] | exactly what round304-a51c measures |
| the beacon HT40- / assoc HT20 disagreement is the remaining wall if the lane stays intact | [I]/[U] | report section 6; a lane-intact silent fire decides it |
| no on-air capture in this deliverable | [U] limit | PASS-STEP relies on the client EAPOL-Key RX |

## 11. Risks (A51c report sections 5/6/9 + patch-specific)

1. The client silence may be on-air format/bandwidth (report section 6: our beacon advertises
   HT40- while hostapd and the assoc response are HT20).  Value 5 only fixes the remaining
   IE->user-config divergence; a lane-intact fire with a still-silent client means a NO-FIRE
   beacon HT-op / 0x0127 wireless-mode decode, not another user-cfg value.
2. HT[18..37]/[42..43] are the vendor's preserved-zero fields for a fresh user and the TxBF bytes
   implement the decoded fresh-user path; a non-fresh user would inherit runtime bytes this pure
   function does not model.
3. VHT/HE blocks stay zero by design in value 5 (the fixture has no VHT/HE capability IE); a
   client with those IEs would need the VHT/HE transform.
4. Value-5 0x07D1 [7]=bw_cap=1 is IE-derived; our previous 3 was the assoc-state constant, so the
   fire should see u3a 0x0101 for the first time.  A u3a != 0x0101 makes the run INVALID.
5. Value 3 remains the documented A51b misdecode for reproducibility; do not cite it as bandwidth.
6. One fire per value; back out to value 2 (not further user-cfg values) if the lane breaks.

## 12. Evidence map

* evidence/A51c-build-gates.txt, A51c-build1-gates.out, A51c-build2-gates.out - the two clean
  builds (params=106)
* evidence/A51c-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A51c-build1.log, A51c-build2.log - raw build logs
* evidence/A51c-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85 + 65/65)
* evidence/A51c-kat-user-rate-ie.log - the extended KAT output with the A51c vector list
* evidence/A51c-host-frames.log - the unchanged 55/55 harness re-run
* evidence/A51c-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, independent transform/body verification
* evidence/A51c-guard-disasm.txt - the cmp #5 value-5 branch sites, the transform/builder call
  sites, the unchanged values 0-4 paths, the unchanged-image proof
* evidence/A51c-readout.txt - the H2 refutation, the value-5 bodies/fields, the transform, the new
  KAT vectors, default-off proof, expected fire witnesses and the round304-a51c plan/deciders
* evidence/A51c-pins.txt - all pins, verified vectors, risks
* local (gitignored): build/linux-kbuild/a51c/
* The A51c decode, A51b and A51 are the inputs this implements; A28/A30/A32/A34/A37/A39/A41/A43/
  A45/A47/A49 and A51/A51b values 0-4 were not edited.
