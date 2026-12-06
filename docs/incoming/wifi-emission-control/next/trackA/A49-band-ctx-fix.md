# A49 - the A48 fix: the missing HCC group 0 / id 2 band-context channel (ap_mlme_band_ctx, default off, params 104 -> 105)

STATUS: host-only Phase-A49 deliverable of lane wifi-emission-control, TrackA.  It lands the A48
functional lever behind a new default-off parameter: after the user-cfg family on association the
driver posts the two decoded HCC group 0 / id 2 internal-type-0x101 host cfg-param frames that are
the ONLY writers of the two A47-decider cells - cfg-param 0x2BD (per-band selector
u8[CA 0x1A6C18+4*idx+2] = 1, the default class that routes TXQ requests to the class-1 band/data
sub-builder FUN_000EF2A8) and cfg-param 0x321 (the per-band block's 6-byte MAC at
CA 0x1A8480+0x380*chip+0x1C0*band+0xA4 so the walk's fast path memcmp(class+0xF1, block6,6) can
match and resolve class+0xF8 = 1).  The H2D safety layer gains the matching fail-closed structural
allowlist for the family (h2d_check_alg_cfg/H2D_EALG/h2d_frame_is_alg_cfg, applied for group 0 /
id 2 in addition to the existing static handler slot).  At ap_mlme_band_ctx=0 the accepted line
is byte-identical (no g0-id2 frame, the validator only affects a pair the accepted line never
sends); the param is consulted only inside hap_post_user_cfg() (ap_mlme_user_cfg=1).  No firmware
RAM write, no new MAC register, no fire script edit; no device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

Pins (full detail in evidence/A49-pins.txt):
- module 1,999,612 B sha256 d050a7f8dcc59b68df3d1263525e74060d7ee5ede7704c46e1350b5e6770a357 (105 params)
- strip-debug deploy 601,760 B sha256 7d989fd6f8effc94f5de0bd8199f5ceba373bf4259b80e63919823f976a81138
- patch 0023 sha256 3d5a8fc2f0f15d8d22ecff5881b1f724a01dd80dd6b3f896577924bc97a0c8d6, 15,695 B, 348 lines, 16 hunks, 4 files (+224/-4)
- KATs 116/116, 87/87, 85/85 + host frame/gate harness 55/55 PASS (29 A41 + 26 new g0-id2 shape cases)
- build gate EXPECT_PARAMS 104 -> 105; tools/build.sh sha256 f620f2e1...

## 0. Why this build (A48 decode, A47 fire)

A47's valid fire was the first live read of the two cells: selector bytes 00 00 00 02 (byte +2 =
0) and bmac = 00:00:00:00:00:00, while class0+0xF1..F6 = the client MAC and +0xF8 = 1.  A48
decoded that neither cell can be written by any message family our line emits:

- the selector u8[CA 0x1A6C18+4*idx+2] is the default sub-builder class of the TX request builder
  CA 0xEC8A8; 1 = class 1 = the band/data sub-builder FUN_000EF2A8 (the walk).  Its only writer is
  the firmware host-cfg-param handler CA 0xEC7E8, sub-key 0x2BD (body[2]==0 set, body[0xA] value).
- the per-band 6-byte MAC/flag/rate block CA 0x1A8480+0x380*chip+0x1C0*band+0xA4 (CA 0x1A8524 for
  this fire) is installed by handler CA 0x66920, sub-key 0x321 (body[0xA..0xF] -> block+0xA4);
  0x322/0x323 set the flag and one rate entry, 0x324 clears entries.
- both handlers are reached only through the firmware HCC group 0 / id 2 message handler
  CA 0xD6068, which reads the internal type u16 at hdr+0x14 (payload+8), dispatches type 0x0101
  through table CA 0x106EFC to CA 0xD5FA6, whose 12-byte range table CA 0x106D64 maps
  0x2BC-0x2C0 -> CA 0xEC7E8 and 0x320-0x329 -> CA 0x66920.  The vendor host builds exactly these
  frames in hmac_config_alg_send_event (CA 0x60BB8: prefix = 8 caller bytes + u16 type + u16
  body_len, then the body).
- our line sent no g0-id2 frame at all, so both cells stayed zero-initialised: the A47 sel=0 /
  bmac=0 is the missing host input, not a walk defect (A48 H-BANDCTX, primary [I] high).

The fix is deliberately the minimal two known writes; nothing else in the walk/filler/rate path is
changed.

## 1. A48 mapping

| A48 item | verdict in A48 | this patch |
| --- | --- | --- |
| selector = default sub-builder class; 1 = class 1 = FUN_000EF2A8 (walk) | [V] raw decode | cfg-param 0x2BD body[0xA]=1 writes it (param =1) |
| selector's only writer CA 0xEC7E8, sub-key 0x2BD (range 0x2BC-0x2C0) | [V] literal census | frame A targets it; no other write path |
| per-band block's only writer CA 0x66920, sub-key 0x321 (range 0x320-0x329) | [V] literal census | frame B carries the STA MAC; no 0x322 (known-fields-only) |
| both reached only through HCC g0-id2 -> type 0x101 -> range tables | [V] raw decode | new builder posts the exact 44-byte g0-id2 wire |
| vendor host builder hmac_config_alg_send_event CA 0x60BB8 | [V] vendor objdump | header/prefix layout mirrored byte-for-byte |
| our line sends no g0-id2 frame | [V] driver + fire evidence | gated by the new default-off param; at 0 still none |
| the vendor runtime pushes 0x2BD/0x321 per association | [I] high | the fire's dmesg + decider rows measure it |
| the g0-id2 header byte 3 context lookup (CA 0xBC5D6) and the pad byte are safe | [U] | mirrored from the proven g0-id1 frames; first refusal = STOP |
| A46 Stage-2 IE parity can fix the walk by itself | [I] low/medium | not built; only if sel=1/bmac=MAC and the walk still fails |

## 2. The exact patch (4 files; 224 added lines, 4 format lines changed)

hi5622_ap_mlme.c: the new ap_mlme_band_ctx parameter (unsigned int, 0644, default 0); the builder
hap_post_band_ctx(); the two posts at the end of hap_post_user_cfg() (after the family loop, i.e.
after the 0x07D5/0x0077 posts), fail-closed and once per association; two new counters
assoc_band_ctx / assoc_band_ctx_refused shown as band_ctx=posts/refused in the existing
ap-mlme user_cfg w: status row (cfg_posts stays 6/association, so the A46 rung rule is unchanged).

Frame shape (44 B = 12 HCC header + 12 prefix + 16 body + 4 pad):

| bytes | content | provenance |
| --- | --- | --- |
| hdr[0] | 0 (group 0) | A48 sec. 3 |
| hdr[1] | H2D_ALLOC_NIBBLE (0x01: alloc 1, dst 0) | proven g0-id1 carrier |
| hdr[2] | 0 | A48 sec. 7 |
| hdr[3] | vap_id (0) | mirrors the proven g0-id1 frames; the g0-id2 lookup CA 0xBC5D6 is [U] |
| hdr[4..5] | total u16 = 44 | A48 sec. 7 |
| hdr[6..7] | 2 (HCC id) | A48 sec. 3 |
| hdr[8..9] | 0 | A48 sec. 7 |
| hdr[10..11] | 0x5A5A tag | proven carrier |
| prefix[0..7] | 0 (two caller words; ignored by the type-0x101 path) | A48 sec. 3 |
| prefix[8..9] | 0x0101 (internal type, read at hdr+0x14) | A48 sec. 3 |
| prefix[10..11] | 16 (body_len, read at hdr+0x16) | A48 sec. 7 |
| body[0..1] | 0x02BD or 0x0321 (cfg-param id) | A48 sec. 2/7 |
| body (0x2BD) | [2]=0 action=set, [0xA]=1 selector class 1 | A48 sec. 1/7 |
| body (0x321) | [0xA..0xF] = STA MAC | A48 sec. 2/7 |
| tail[4] | 0xFF inherited tail | proven g0-id1 pad value [I] for id 2 ([U]) |

h2d_frames.h/.c: the H2D_ALG_* constants (id 2, type 0x0101, prefix 12, pad 4, cfg-param
0x2BD/0x321, body 16), H2D_EALG, the structural shape allowlist h2d_check_alg_cfg() and the
predicate h2d_frame_is_alg_cfg().  h2d_check_semantics() applies it for group 0 / id 2 in
addition to the existing static handler slot (CA 0xD6069): payload >= 28 B, type 0x0101, body_len
16, payload_len == 12+16+4, body cfg-param id in {0x2BD (set direction only, selector 0..7),
0x321}; anything else is refused with H2D_EALG before the wire.  This is the "same pattern as the
WAL family validator" (fail-closed structural envelope) - but unlike WAL the family keeps its
generic handler gate.

hi5622_frame_post.c: the alg predicate call and the ALG_G0_CFG handler-risk label in the existing
success line; the handler gate, budget and gap logic are unchanged.

Budget interaction: the two frames per association go through hi5622_frame_post and consume the
provider-frame allowance hi5622_allow_frames (fire line 4096, default 16) plus FRAME_GAP_MS
(20 ms) - two associations = 4 posts.  They do NOT consume the h2d_send h2d_send_budget=8 lane
(that lane's frames_sent is unchanged).  The allow_frames default of 16 still covers two
associations; the A48 line uses 4096.

## 3. Default-off proof

- The parameter surface gains exactly one entry: 105 params (build gate EXPECT_PARAMS=105,
  modinfo confirms), all earlier parameters unchanged.
- ap_mlme_band_ctx is consulted only inside hap_post_user_cfg(), which itself is called only from
  the existing if (hi5622_ap_mlme_user_cfg) site.  At 0 no g0-id2 wire is built and no frame is
  posted (built-module guard: hap_post_user_cfg loads [hap+0x47c] = CA 0x890, compares 0 and
  branches over the whole post block to the function return; the block contains exactly the two
  hap_post_band_ctx calls; A49-guard-disasm.txt).
- The validator change is fail-closed for a (group, id) pair the accepted line never sends; every
  other frame's accept/reject decision is unchanged (the predicate call is read-only).
- The accepted line therefore remains byte-identical on the wire at defaults; the only new
  default-path effects are the read-only predicate call and shape validation for g0/id2.

## 4. Expected fire evidence (round298-a48)

| witness | expected if H-BANDCTX is right |
| --- | --- |
| dmesg | two "frame post 'ap_mlme_band_ctx 0x2BD'" / "'... 0x321'" lines per association, g0 id2 total 44 B, handler risk=ALG_G0_CFG |
| ap_mlme status | band_ctx=2/0 per association, cfg_posts still 6/association |
| decider2 sel (CA 0x1A6C18+4*idx+2) | 0x01 (was 0x00) |
| decider bmac | 14:ac:60:46:83:9d (the STA MAC; was all zero) |
| decider flag (block+0xAA) | 0x00 (no 0x322 sent) |
| bctx hash | 0x06 (= sum(MAC) & 0xF), corroboration only |
| cf1/f8 | unchanged (client MAC / 1) |
| tx_kick state/submit | no 0x20 -> submit >= 1 (or a new state code) |
| data lane | u1t0 rptr > 0, completed >= 1, eapol tx >= 1, msg1 >= 1 |
| client | EAPOL-Key RX lines; CTRL-EVENT-CONNECTED on PASS-FULL |

## 5. Fire plan (round298-a48; owner-side)

Line: the A47 line byte-for-byte (module d776407f line: ap_mlme=1 user_cfg=1 verbose=1
assoc_fix=1 notify_late=1 svi=2, kick=1 ntm=1 dtm=2000, uc=1, allow_frames=4096, gap_ms=20,
h2d budget 8) + this module (params 105) with ap_mlme_band_ctx=1.  One attended cold boot, one
module load, no rmmod; recovery door armed, bench link PASS, working fail-closed UART capture;
W = build/linux-kbuild/waves/round298-a48.
ENTRY WITNESS (mandatory): A28 valid (client authenticated+associated); switch_sent=1;
notify_sent>=2; handler_runs>=1; cfg_posts % 6 == 0 && cfg_refused == 0 (band_ctx posts are
counted separately); two ap_mlme_band_ctx dmesg lines per association; band_ctx=2/0; no SKIPPED
decider; no read fault/page alarm; working UART capture.
PASS-STEP: builder submit >= 1 AND u1t0 rptr > 0 AND data_tx completed >= 1 AND eapol tx >= 1 AND
msg1 >= 1 AND the client shows an EAPOL-Key RX witness.
PASS-FULL: CTRL-EVENT-CONNECTED.
PARTIAL-TX: rptr/completed advance but no client EAPOL-Key RX -> next wall on-air/rate/RX (record,
no retry in the same boot).
DECIDER TABLE (A48 section 8):
- sel 0x01, bmac = STA MAC, state not 0x20 -> H-BANDCTX confirmed.
- sel stays 0 and bmac stays 0 -> the g0-id2 type-0x101 frame did not dispatch: re-decode the
  header byte 3 context lookup (CA 0xBC5D6) and the type field; no functional retry.
- sel=1/bmac=MAC but state still 0x20 -> the walk ran and failed in its own pass-2/uid path; the
  next lever is A46 Stage-2 IE parity (0x07D1/0x07D5 HE/VHT/HT handles); do not retry in the same
  boot.
- state == 0 -> silent gate skip; state & 0x4 -> builder error; & 0x8 -> user error; & 0x2 ->
  request pool; unexpected nonzero block+0xAA -> a 0x322-like frame landed; stop and re-decode.
FAIL/INVALID/STOP: unchanged A28/A30/A33/A35/A37/A41/A43/A45/A47 gates; module pin/params
mismatch (must be 105), any decisive SKIPPED witness, no working UART capture = INVALID.  FIRST
g0-id2 H2D refusal / desync = STOP (new message family, one observation per load - do not send
the probe twice).  Crash/reset -> the functional result is unreadable; re-run the A44 section 4.3
A/B arms before further decode.
Stage 2 (IE parity, params 105 -> 106) is conditional and NOT part of this deliverable: only
"sel=1/bmac=MAC but the walk still fails" authorises it.

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 104 -> 105 (EXPECT_CC 63 unchanged); tools/build.sh sha f620f2e1...
- Two clean builds: CC=63 warnings=0 errors=0 params=105, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- Host frame/gate harness: 55/55 PASS - the A41 29 checks plus 26 new A49 cases: the exact two
  44-B g0-id2 wires are accepted by h2d_frame_decode(HANDLER) and identified by
  h2d_frame_is_alg_cfg(), and every mutation is refused fail-closed (wrong internal type, body
  length, declared total, unknown cfg-param 0x322, 0x2BD get direction, selector 8, bad tag, bad
  alloc nibble, hdr[9] dst mismatch).
- Patch 0023: 15,695 B, 348 lines, 16 hunks, 4 files, +224/-4 (the 4 removals are the grep-able
  status/handler-log format lines gaining the counters and the ALG_G0_CFG label); forward apply on
  fresh pre-edit bases reproduces the edited tree; reverse reproduces the bases; regenerating the
  diff reproduces the installed patch; git apply --check OK.
- Scope: exactly h2d_frames.h/.c, hi5622_frame_post.c, hi5622_ap_mlme.c changed; the generated
  catalogue, h2d_send.*, h2d_send_logic.*, data_tx/dp files, hi5622_hcc.h untouched; the F1b
  image / tracked firmware / fire scripts untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current A47 tree)
    mkdir -p /tmp/a49/snapshot
    cp -p <tree>/{h2d_frames.h,h2d_frames.c,hi5622_frame_post.c,hi5622_ap_mlme.c} /tmp/a49/snapshot/
    sha256sum /tmp/a49/snapshot/*   # see evidence/A49-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=105

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a49/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a49/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect d050a7f8... / 7d989fd6... both times

    # 3. KAT
    OUT=/tmp/a49 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. host frame/gate harness (device-free)
    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>         -o /tmp/a49/host_frames_test /tmp/a49/host_frames_test.c         <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    /tmp/a49/host_frames_test   # 55/55

    # 5. regenerate patch 0023 from the pre-edit copies + the edited tree
    cd /tmp/a49
    : > 0023-band-ctx.patch
    for f in h2d_frames.h h2d_frames.c hi5622_frame_post.c hi5622_ap_mlme.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0023-band-ctx.patch || true
    done
    sha256sum 0023-band-ctx.patch   # 3d5a8fc2...

    # 6. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A49-patch-verify.txt)

    # 7. default-off / builder binary check
    #    (see evidence/A49-guard-disasm.txt)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| selector = default sub-builder class; 1 = class 1 = FUN_000EF2A8 | [V] | A48 raw decode CA 0xEC8A8-0xEC95C + class table CA 0x11674C |
| selector's only writer is CA 0xEC7E8 (0x2BD); block's only writer CA 0x66920 (0x321) | [V] | A48 literal/PC-relative census + raw decode |
| both are reached only through HCC g0-id2 -> type 0x101 -> range tables | [V] | A48 raw decode CA 0xD6068/0xD5FA6 + tables |
| the vendor host builds the same envelope in hmac_config_alg_send_event | [V] | A48 vendor-module objdump CA 0x60BB8 |
| our line sent no g0-id2 frame before this patch | [V] | driver builders + catalogue + A47 fire frames |
| the new frame shape is accepted by the validator and refused on mutation | [V] | host harness 26/26 A49 cases + source |
| at ap_mlme_band_ctx=0 the accepted line is byte-identical | [V] | source guard + built-module branch over the post block + build gate/params checks |
| the vendor runtime pushes 0x2BD/0x321 per STA association (this is the exact missing input) | [I] high | consumers/writers [V]; the assoc-time producer is not decoded here |
| the g0-id2 header byte 3 context lookup (CA 0xBC5D6) accepts vap_id 0 | [U] | first A48 fire; a refusal/garbage selector overturns it and is a STOP |
| the 4-byte pad value on a g0-id2 frame | [U] | inherited 0xff from the proven g0-id1 carrier; not decoded for id 2 |
| selector=1 + block MAC=STA MAC flips the walk/submit | [U] | exactly what round298-a48 measures |
| the A46 Stage-2 IE parity is the next lever if the walk still fails | [I] low/medium | it writes neither new cell; it fills user HT/VHT/HE blocks only |
| no on-air capture | [U] limit | PASS-STEP relies on the client EAPOL-Key RX witness |

## 9. Risks (A48 section 7/8/9 + patch-specific)

1. The g0-id2 handler's hdr[3] context lookup (CA 0xBC5D6) is decoded but unmeasured; the builder
   mirrors the proven g0-id1 frames (vap_id 0).  A refusal, desync or garbage selector makes the
   first fire a STOP; the fail-closed counters and dmesg lines make it visible.
2. That the vendor pushes 0x2BD/0x321 per association is [I] high, not [V]; the fire's decider
   rows decide it rather than a second guess.
3. The 4-byte pad value for a g0-id2 frame is [U]; the builder uses the proven g0-id1 inherited
   tail value 0xff.
4. Only 0x2BD + 0x321 are sent - no 0x322 (its rate-word semantics are [U]; pass 2 does not need
   the pass-1 validity byte).  Pass-1 validity bytes remain 0 and will stay 0.
5. The two posts consume hi5622_allow_frames (default 16; fire line 4096) and FRAME_GAP_MS, not
   the h2d_send h2d_send_budget lane; keep allow_frames >= 8 and gap_ms at the decoded spacing.
6. A first-fire refusal/desync of the new g0-id2 family is a STOP (one observation per load -
   never send the probe twice).
7. The param is only effective with ap_mlme_user_cfg=1 (the family context); a fire line with
   band_ctx=1 but user_cfg=0 would send nothing and must be treated as INVALID.

## 10. Evidence map

* evidence/A49-build-gates.txt, A49-build1-gates.out, A49-build2-gates.out - the two clean builds
  (params=105)
* evidence/A49-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A49-build1.log, A49-build2.log - raw build logs
* evidence/A49-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A49-host-frames.log - the 55/55 frame/gate harness (29 A41 + 26 A49 g0-id2 cases)
* evidence/A49-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, scope
* evidence/A49-guard-disasm.txt - the default-off guard, the two-post block, the 44-B builder and
  the validator/gate rows
* evidence/A49-readout.txt - the A48 framing, the exact frame table, the allowlist rows, the
  budget interaction, expected fire evidence and the fire plan with the decider table
* evidence/A49-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a49/
* A48 is the decode this implements; A25/A28/A30/A32/A34/A37/A39/A41/A43/A45/A47 were not edited.
