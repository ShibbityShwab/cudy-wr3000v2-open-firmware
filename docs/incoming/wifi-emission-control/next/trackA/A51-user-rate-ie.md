# A51 - the captured vendor per-user RATE/PHY context bodies behind a default-off lever (ap_mlme_user_rate_ie, params 105 -> 106)

STATUS: host-only Phase-A51 deliverable of lane wifi-emission-control, TrackA.  Strategy-B step 4:
it ports the operator's stock-boot WPA2-client-session reference bodies (the first ground truth for
the firmware's 0x07D5 per-user rate/PHY context) into the user-cfg family behind a new default-off
parameter.  At ap_mlme_user_rate_ie=1 the four bodies carry the captured vendor content in the
same carrier/keys/totals/pad: 0x07D5 = the captured 0x90-B body verbatim (HE 58 B / VHT 24 B / HT
44 B handle blocks) with our AID, the IE-derived nrates/rates and the IE-derived protocol-mode
byte; 0x07D1 = the captured vendor shape; 0x07D3 body[2]=5; 0x07D7 = the captured 12-B cap blob.
The mode byte is derived from the association-request IEs (HT EID 45 -> 0x02, VHT EID 191 ->
0x04, HE EID 255 + ext 35 -> 0x08) and host-KATed.  At 0 the accepted line is byte-identical (no
mode derivation, no captured body; the pre-A51 body paths are kept verbatim).  No h2d_frames.c
validator/carrier change, no new message family, no firmware RAM write, no new MAC register, no
fire-script edit; no device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

Pins (full detail in evidence/A51-pins.txt):
- module 2,003,040 B sha256 0962d1d34a9694c187bcf1e74902fc6bb9ee75ea4e0b1c3ac4f3ef91030745e0 (106 params)
- strip-debug deploy 602,588 B sha256 a369a022bc9d8df7a52c0e715c6d96171bb74618cd732ea48a604e5d1493387c
- patch 0024 sha256 119fbcf1c24658b18e032e301cc38cb60091a61d76ecb59bd1711cd47e9e0aab, 10,886 B, 247 lines, 7 hunks, 3 files (+161/-16)
- KATs 116/116, 87/87, 85/85 + the new A51 mode-bit KAT 27/27; host frame/gate harness 55/55
- build gate EXPECT_PARAMS 105 -> 106; tools/build.sh sha256 722226d1...
- tools/run-kat.sh sha256 fb2917ae... (4th KAT block); new KAT source
  next/trackA/tools/stockparity_kat_user_rate_ie.c sha256 6c95d935...

## 0. Why this build (A49 fire + Strategy-B stock reference, B-step3)

A49 (round298-a48) was valid and confirmed the A48 lever at the message/cell level: band_ctx
installed (sel 0->1, bmac = STA MAC), the class-1 builder submitted (state leaves 0x20), the DP
ring rptr advanced (rptr=3), the EAPOL msg1 TX was ring/DMA-completed three times - yet the client
still sent no EAPOL-Key RX, so the 4-way never started.  The operator's Strategy-B step-2 capture
is the first stock-boot WPA2-client-session H2D reference of a WORKING session (wpa_state=COMPLETED,
live data; build/stock-session/capture, sampler sha256 017b7773..., 1,913 frames).  B-step3
(build/audit/B-step3-stock-session-parity.md) decodes it and refutes the "missing data-path message"
hypothesis: the reference posts no extra per-STA TXQ/BA/credit host message in the assoc window and
ZERO g0-id2 frames (the A48/A49 vendor-push assumption for 0x2BD/0x321 is refuted as vendor
behaviour; the A49 writes remain valid firmware writes and stay in the line).  The surviving gap is
the CONTENT of keys we already send: the vendor's 0x07D5 body carries real HE/VHT/HT handle blocks
and a protocol-mode byte; ours posts zero handles and mode 0.  The vendor bodies are captured
verbatim (vendor_bodies.tsv ts 186616-186619, layout in vendor_07d5_layout.txt), which makes this
lever cheap and message-minimal.

## 1. A50/A36/A46/A51 mapping

| item | verdict | this patch |
| --- | --- | --- |
| A50: A48 band_ctx cells installed, builder submits, ring advances, msg1 TX completes, client silent | [V] fire | the lever stays; not parity evidence for the rate/PHY content |
| B-step3: no missing data-path message; vendor posts no per-STA TXQ/BA/credit frame | [V] capture | no new message family is added |
| B-step3: zero g0-id2 frames in the vendor reference (A48/A49 vendor-push assumption refuted) | [V] capture | A49 band_ctx kept (valid firmware writes) but not claimed as parity |
| A36 section 3.5 / A46 Stage 2: our 0x07D5 handle blocks are zero and 0x07D1/protocol fields differ | [V] driver + witness | captured bodies replace them at param=1 |
| H-rate-context-content survives with ground truth | [I] high | exactly what round300-a51 measures |
| alternative RX/data-ring branch if still silent | open | the FE450/FE48C/FE504 IE->handle decode is the next host-only step |

## 2. The exact bodies (capture provenance)

Capture: build/stock-session/capture/analysis/vendor_bodies.tsv (ts 186616-186619),
vendor_07d5_layout.txt; parity diff in parity.tsv.  Wire frames are g0/id1 on the same carrier our
line uses (12-B HCC header + 8-B token + key + len + body + 4-B pad; our pad 0xff is kept - it is
the accepted A49 line's carrier, the vendor's own tail bytes are not part of this lever).

0x07D5 (wire 172 B, body 0x90 B): captured verbatim, then:
  [0..1] = AID (vendor 00 00), [0x80] = IE nrates, [0x81..0x8C] = IE legacy rates, [0x8D] = mode.
  Captured [0x02..0x3C) HE handle block 58 B:
    01000108001e000002304e096dc0b3060e3f00fafffaff0000000000000000191cc771ff02890f0000000000000000000000ff0e000000000000
  Captured [0x3C..0x54) VHT handle block 24 B:
    000000000000000004000000000000000000000000000000
  Captured [0x54..0x80) HT handle block 44 B:
    ff1e010305007f09ffff00000000000000000000000000000000000000000000000000000000000000000000
  Captured [0x80]=0x0c, [0x81..0x8D)=02 04 0b 0c 12 16 18 24 30 48 60 6c, [0x8D]=0x0a (vendor
  HE-session encoding), [0x8E..0x90)=00 00.

0x07D1 (wire 44 B, body 16 B): captured vendor body 00 00 | 03 05 | 0a 0a 0a | 01 | 01 01 00 01 |
00 00 40 c4.  A51 body = AID | 01 01 | mode x3 | 03 | 01 01 00 01 | 00 00 00 00: bw=1 is kept for
our 20 MHz HT20 fixture (vendor 3/5 is its 40 MHz HE session), [7]=3 is our existing assoc-state
value (vendor 1 is a second variable), the trailer residue 40 c4 is not decoded and stays zero.
Audit F4: the 0x07D1 trailer VARIES across captured frames (40 c4, 82 9d 39 c3) -> stale memory; the
0x07D7 [14..15]=58 c3 is likewise dropped (both [U], disclosed here).

0x07D3 (wire 32 B, body 4 B): vendor 00 00 05 00 -> A51 AID + body[2]=5.

0x07D7 (wire 44 B, body 16 B): vendor [0..11] = 02 14 40 00 00 00 00 00 00 00 00 00, uid at
[12..13] (vendor 00 00; A51 writes the AID).  Our accepted line posts zeros there.

Mode byte (same value to 0x07D1 [4..6] and 0x07D5 [0x8D]): derived by the new host-KATed
hap_rate_ie_mode() from the association-request IEs the driver already holds:
0x02 = HT Capabilities (EID 45), 0x04 = VHT (EID 191), 0x08 = HE Capabilities (EID 255 +
extension ID 35), OR-combined, bounds-safe on truncated/unknown elements.  The A49 fixture
(hostapd-wpa2-ht20, he_caps=0) derives 0x02 [I]; the vendor's own 0x0a is the vendor encoding for
its 40 MHz HE session, not this mapping.

All other frames/keys/order/lengths unchanged; the shared carrier builder hap_post_cfg_frame() is
untouched, so there is no validator/gate change (h2d_frames.c and hi5622_frame_post.c are
byte-identical to the A49 pins).  Fail-closed per post (existing family accounting; the association
is never aborted).

## 3. Default-off proof

- The parameter surface grows by exactly one entry: 106 params (build gate EXPECT_PARAMS=106,
  modinfo confirms: ap_mlme_user_rate_ie:uint); all earlier parameters unchanged.
- ap_mlme_user_rate_ie is consulted only inside hap_post_user_cfg(), which runs only at
  ap_mlme_user_cfg=1.  At 0 the mode helper is never called (guard 0x367e0: ldr [hap+0x478], cmp 0,
  moveq mode=0, bne -> bl hap_rate_ie_mode at 0x36ab8) and all four body cases take their pre-A51
  path (guards at 0x368e4, 0x36914, 0x36978, 0x36998 - A51-guard-disasm.txt).  The captured arrays
  are read-only .rodata constants (.rodata+0x2cc0 holds the 0x90-B body).
- No carrier/key/length/pad/validator change; h2d_frames.c and h2d_send.c are byte-identical to
  the A49 pins; nothing in the accepted line's post bytes changes at 0.
- Two clean builds are byte-identical; the A41/A49 host frame/gate harness is unchanged (55/55).

## 4. Expected fire evidence (round300-a51)

| witness | expected if the captured bodies are the missing input |
| --- | --- |
| pre-load h2d_status | the A49 zero cells captured first: user+0x20 = 0x00, HT blocks zero |
| post-load h2d_status user+0x20 | 0x02 (the 0x07D5 worker CA 0x83F4C copies body[0x8D] to user+0x20) |
| post-load user blocks | HT block non-zero / the captured bytes (was all zero) |
| sched/tx_kick | builder submit >= 1 (state no longer 0x20 - the A49 result should hold) |
| dp ring | rptr > 0 and still advancing (A49: rptr=3) |
| data_tx_status | eapol msg1 TX completion continues (A49: ring/DMA-completed x3) |
| client | EAPOL-Key RX of msg1 then msg2 sent; PASS-FULL = CTRL-EVENT-CONNECTED |

## 5. Fire plan (round300-a51; owner-side)

Line: the A49 line (module lineage 7d989f... + A49 patch 0023) + this module (params 106) +
ap_mlme_user_rate_ie=1; FW F1b, ch6, HT20 fixture, client MT7922 14:ac:60:46:83:9d; params as the
A49 line: ap_mlme=1 user_cfg=1 sta_vap_info=2 band_ctx=1 assoc_fix=1 notify_late=1 kick=1 data_tx=1
data_tx_user=1 allow_frames=4096 gap_ms=20 keepalive_ms=1000; W =
build/linux-kbuild/waves/round300-a51; one attended cold boot, one module load, no rmmod;
recovery door armed, bench link PASS, verified UART capture.
ENTRY GATES (A49 post-fire precedent; audit F1/F2): A28 valid (client authenticated+associated);
switch_sent=1; handler_runs>=1; submit>=1; cfg_posts % 6 == 0 && cfg_refused == 0; no SKIPPED
decider; no read fault/page alarm; working UART capture; modinfo 106 params; the pre-load
h2d_status captures the A49 zero cells (user+0x20=0x00, HT blocks zero). notify_sent is RECORDED,
not a gate: the valid A49 run had notify_sent=0 with submit=5825/handler_runs=3 (BENCH-LOG row 30).
Free 0x07D1-consumed witness: u3b/u3c expected 0x01/0x01 (A49 was 0x00/0x00; firmware
0x87C54 -> FE4B4 -> user+0x3B/0x3C; audit F3).
PASS-STEP: client EAPOL-Key RX of msg1 and msg2 sent (supplicant.log/client-kernel.log) + one msg1
TX completion box-side.
PASS-FULL: CTRL-EVENT-CONNECTED + ARP reply.
FAIL-INTERPRETABLE (read-only post pack):
  (i) any NONZERO u20 (0x02 expected; PARTIAL-INTERPRETABLE when it differs - audit F1) and HT
      blocks non-zero, client still silent -> the rate/format installer needs IE-derived handles;
      next decode FE450/FE48C/FE504 (CA 0xFE450/0xFE48C/0xFE504) - no
      fire.
  (ii) cells still zero (u20=0x00, HT blocks zero) -> the firmware did not consume our bodies
      (length/order/direction); A51b adjusts only that.
  (iii) msg1 TX stops completing -> regression outside the lever; STOP and compare with the A49
      a28 cells.
INVALID: params != 106 or the family refused; any standard A28/A30/A33/A35/A37/A41/A43/A45/A47/A49
gate failure; a SKIPPED decider; no working UART capture.
STOP: unchanged A33/A35/A37/A39/A41/A43/A45/A49 rules (no reload; page/mask drift, SError/panic,
H2D refusals beyond the liveness stub -> stop; one completion poll per load).
Crash/reset: the functional result is unreadable; re-run the A44 section 4.3 A/B arms before further
decode.

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 105 -> 106 (EXPECT_CC 63 unchanged); tools/build.sh sha 722226d1...
- Two clean builds: CC=63 warnings=0 errors=0 params=106, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS plus the new A51 mode-bit KAT 27/27 (run-kat.sh 4th block;
  compiles the same portable hi5622_ap_mlme_logic.c the module compiles).
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness; no validator/carrier change).
- Patch 0024: 10,886 B, 247 lines, 7 hunks, 3 files, +161/-16; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff reproduces
  the installed patch; git apply --check OK.
- Scope: exactly hi5622_ap_mlme_logic.h/.c (the pure mode helper) and hi5622_ap_mlme.c (param,
  captured constants, mode derivation, four body replacements) changed; h2d_frames.*,
  hi5622_frame_post.c, h2d_send.*, the A49 band_ctx code and all data_tx/dp files unchanged; the
  F1b image / tracked firmware / fire scripts untouched.
- Tooling deliverables outside the tree patch: tools/build.sh (gate 106), tools/run-kat.sh (4th
  KAT block), next/trackA/tools/stockparity_kat_user_rate_ie.c (new KAT, 27 checks).  The three
  existing KATs are unchanged.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current A49 tree)
    mkdir -p /tmp/a51/snapshot
    cp -p <tree>/{hi5622_ap_mlme_logic.h,hi5622_ap_mlme_logic.c,hi5622_ap_mlme.c} /tmp/a51/snapshot/
    sha256sum /tmp/a51/snapshot/*   # see evidence/A51-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=106

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a51/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a51/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 0962d1d3... / a369a022... both times

    # 3. KATs (the new mode KAT is run-kat.sh's 4th block)
    OUT=/tmp/a51 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85 + 27

    # 4. host frame/gate harness (device-free; unchanged harness)
    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>         -o /tmp/a51/host_frames_test /tmp/a49/host_frames_test.c         <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    /tmp/a51/host_frames_test   # 55/55

    # 5. regenerate patch 0024 from the pre-edit copies + the edited tree
    cd /tmp/a51
    : > 0024-user-rate-ie.patch
    for f in hi5622_ap_mlme_logic.h hi5622_ap_mlme_logic.c hi5622_ap_mlme.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0024-user-rate-ie.patch || true
    done
    sha256sum 0024-user-rate-ie.patch   # 119fbcf1...

    # 6. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A51-patch-verify.txt)

    # 7. default-off / mode-helper / captured-body binary check
    #    (see evidence/A51-guard-disasm.txt)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the vendor reference session posts no missing data-path message and zero g0-id2 frames | [V] | B-step3 capture (sampler sha 017b7773..., 1,913 frames) |
| the vendor 0x07D5 body carries the quoted HE/VHT/HT handle blocks and mode byte | [V] | vendor_bodies.tsv ts 186619 / vendor_07d5_layout.txt |
| the A49 zero cells are our zero-handle/mode-0 bodies | [V] | driver source + A49 fire witness |
| our line's accepted line at param 0 is byte-identical | [V] | source guards + built-module branches + build gate/params + identical builds |
| the mode derivation mapping (45->0x02, 191->0x04, 255+35->0x08) | [V] | logic source + 27/27 host KAT |
| the A49 HT20 fixture derives mode 0x02 | [I] | hostapd-wpa2-ht20.conf expectation; the fire's user+0x20 witness decides |
| the captured handle blocks are accepted by the firmware installer under our 20 MHz HT20 session | [U] | exactly what round300-a51 measures; the blocks are the same client's 40 MHz HE capture |
| the IE->handle transform (FE450/FE48C/FE504) semantics | [U] | not decoded; it is the next host-only step if the cells turn non-zero but the client stays silent |
| the captured bodies fix the 4-way | [U] | fire result |
| no on-air capture | [U] limit | PASS-STEP relies on the client EAPOL-Key RX |

## 9. Risks (B-step3 section 7 + patch-specific)

1. The captured handle blocks are the same MT7922 client's 40 MHz HE session while our fixture is
   20 MHz HT20; the bw/protocol adaptation inside the blocks is [I].  If the installer rejects
   them, the FE450/FE48C/FE504 IE->handle decode is the next host-only step (no fire).
2. The mode 0x02 expectation for the A49 HT20 fixture is [I]; the fire's user+0x20 witness decides.
3. The captured 0x07D5 [0x80..0x8C] are overwritten with our IE-derived nrates/rates (they already
   match the capture); no other byte is touched.
4. The 0x07D1 trailer residue (vendor 40 c4 / 82 9d 39 c3 across frames = stale memory) is not
decoded and stays zero; the 0x07D7 [14..15]=58 c3 is dropped ([U]); [7]=3 keeps our
   existing assoc-state value.
5. The A49 band_ctx lever stays in the line (its g0-id2 vendor-push assumption is refuted but the
   writes are valid and A50 confirmed them); it must not be cited as parity evidence.
6. If the client stays silent while u20=0x02 and the HT blocks are non-zero, the next hypothesis is
   the IE->handle transform, not a new message - do not fire a missing-message guess.

## 10. Evidence map

* evidence/A51-build-gates.txt, A51-build1-gates.out, A51-build2-gates.out - the two clean builds
  (params=106)
* evidence/A51-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A51-build1.log, A51-build2.log - raw build logs
* evidence/A51-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85 + 27/27)
* evidence/A51-kat-user-rate-ie.log - the new mode-bit KAT output and mapping
* evidence/A51-host-frames.log - the unchanged 55/55 harness re-run
* evidence/A51-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, tooling deliverables, scope
* evidence/A51-guard-disasm.txt - the five default-off guards, the mode-helper call, the captured
  .rodata body, the unchanged-image proof
* evidence/A51-readout.txt - the B-step3 framing, the exact bodies with capture provenance, the mode
  derivation, expected fire evidence and the round300-a51 plan/deciders
* evidence/A51-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a51/
* A50/B-step3/A36/A46 are the decodes this implements; A28/A30/A32/A34/A37/A39/A41/A43/A45/A47/A49
  were not edited.
