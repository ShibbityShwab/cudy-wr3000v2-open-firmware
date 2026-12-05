# A39 - the TX-schedule kick patch: the missing H2D g0 id 0x23 + 0x22 handshake after the data ring push (data_tx_kick, default off)

STATUS: host-only Phase-A39 deliverable of lane wifi-emission-control, TrackA. It implements
the A38 fix for the leading H4 finding: the A37 fire confirmed the per-STA TX context is built
(nrates 0x00 -> 0x0C) but the firmware still never consumes the user-1 ring (u1t0 rptr=0),
because the host never sends the vendor's post-push TX-schedule handshake - H2D g0 id 0x23
(sets vap+0xdf0 schedule enable / vap+0xdf1 request count) then g0 id 0x22 (per-user SMAC bind
+ optional direct request + the FUN_0008F120 scheduler, which builds the per-(user,TID) HAL
request, evaluates the A36 (req+0x22 & 0x3f80) context gate and submits it to the SMAC). One
new module parameter, default 0: **data_tx_kick**. At 1, a one-shot work item sends those two
frames after the first user-keyed DP-ring post + TXQ publish (from process context, never under
the TX spinlock), with one id 0x22 retry after 500 ms if the user-1 cell rptr is still 0; at
most 3 frames per association, through the existing H2D exact-builder gates and per-load budget,
counted fail-closed. Read-only witnesses added: the kick counters and the firmware VAP words
(vap+0xdf0/0xdf1) plus CA 0x001A8478 in h2d_status, and a compact kick state in
data_tx_status. No firmware change, no new MAC registers, no change to the accepted dp_setup
program or the A37 frame bodies. No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched; no fire script edited.

Pins (full detail in evidence/A39-pins.txt):
- module 1,964,788 B sha256 3de9184767bfc361224080a2b18ed11c7aebaef254d694a899a06c5480b803c9 (102 params)
- strip-debug deploy 584,116 B sha256 b0f028f05316a0b80c80c714fb6ab45f71261dda9409346753c86b55d6a906ab
- patch 0018 sha256 2e2736ca16fe9d6bb4aa7c3048bb65d3d5706f588826cd5e81e7e72dd1fe38f2, 21,142 B, 520 lines, 31 hunks, 7 files
- KATs 116/116, 87/87, 85/85 (unchanged host logic units) + a new host frame/gate harness 25/25 PASS
- build gate EXPECT_PARAMS 101 -> 102; tools/build.sh sha256 9eb207ed...

## 0. The parameter and what it does

| param | default | 0 (accepted line) | 1 |
| --- | --- | --- | --- |
| data_tx_kick (uint, 0644) | 0 | no kick is armed, the kick work is never queued, no H2D g0 id 0x23/0x22 frame is built or sent; params count changes only by the inert lever | after the first user-keyed DP-ring post + TXQ publish: H2D g0 id 0x23 payload {01,01,00,00}, then g0 id 0x22 payload {00,00,01,00,01,00,00,00}; one id 0x22 retry after 500 ms iff the user-1 cell rptr is still 0; at most 3 frames per association, counted fail-closed |

Timing/context order (exact):
- Association (AP MLME work item): user_add g0 id7 -> 0x07D2 state-3 sync -> the A37
  user_cfg family (0x07D7/0x07D1/0x07D5/0x07D3/0x07D4 when ap_mlme_user_cfg=1) -> peer ring
  bind + queue-key arm (hi5622_data_tx_peer_set) -> station notify (hostapd starts WPA).
- First user-keyed data post (hostapd's EAPOL-Key msg1 on the A37 peer ring): hdtx_send arms
  the one-shot kick under d->lock and schedules the kick work after the unlock.
- Kick work (process context, system workqueue, never under d->lock):
  pass 0 sends g0 id 0x23 then g0 id 0x22; pass 1 (500 ms later) sends one more id 0x22 iff
  the user-1 cell rptr is still 0.  Re-armed once per association; teardown/AP-down disarms a
  pending retry.

## 1. A38 H4 mapping

| A38 item | verdict in A38 | this patch |
| --- | --- | --- |
| **H4 the host never sends the vendor per-VAP TX-schedule handshake (H2D g0 id 0x23 set + g0 id 0x22 trigger), so no HAL per-(user,TID) request is ever built/submitted** | **LEADING** [V decode / I cause]: id 0x23 handler CA 0x8D4BC writes vap+0xdf0/0xdf1; id 0x22 handler CA 0x8F668 runs the bind, optional direct request and FUN_0008F120 (HAL builder FUN_000B80D8 -> (req+0x22 & 0x3f80) gate -> FUN_000b7474 + FUN_000b89c4 submit); vendor host sends both (hmac_cfg_tx_sched_switch 0x1B8B0, hmac_tx_schedule_notify 0x1B4CC/0x1ADC0); the A37 line sent neither (frames_sent=3) | implemented: two exact H2D frames with the A38 fixed payloads, sent after the first user-keyed post, one-shot + one retry, through the existing exact-builder/gate/budget path; the fire reads frames_sent, the tx_kick dmesg lines, vap+0xdf0/0xdf1, CA 0x001A8478 and the u1t0 cell |
| H2 per-STA context | REFUTED as sole cause; necessary as the gate input [V A37] | stays on in the fire (ap_mlme_user_cfg=1, data_tx_user=1); not changed |
| H5 SMAC bind window 0x564 vs host 0x524 | OPEN, secondary [V offsets / U meaning] | not patched (one idea per fire); the shim is the next fallback if the kick fails |
| H12 HAL builder FUN_000B80D8 body (runtime RAM pointer) | OPEN [U], fallback | not patched; the fire's FAIL branch names it |
| H13 11-28 mgmt-class COMPLETED datum | UNRECONCILED cross-lineage | unchanged; re-opened only if the kick fails |
| H1/H4b/H6/H7/H8/H9/H10/H11 | refuted / instrument-invalid in A38 | untouched |

## 2. The exact frames, carrier and gates

| frame | wire (host harness, A39-host-frames.log) |
| --- | --- |
| H2D g0 id 0x23 (TX-schedule state) | total 16 B: 00 01 00 00 10 00 23 00 00 00 5a 5a | payload 01 01 00 00 |
| H2D g0 id 0x22 (scheduler trigger) | total 20 B: 00 01 00 00 14 00 22 00 00 00 5a 5a | payload 00 00 01 00 01 00 00 00 |

Payload semantics (A38 section 3.5): id 0x23 payload[0] -> vap+0xdf0 schedule enable (1),
[1] -> vap+0xdf1 request count (1), [2] -> VAP index (0; FUN_000a4fc8 requires dst 0 and
index < 2).  id 0x22 payload[0] = VAP index 0, [2] = 1 (force schedule enable for the pass),
[3] = tid 0, [4..5] = user 1 LE (used only by the firmware's direct-request path when CA
0x001A8478 == 1), rest 0.  Both frames use dst 0 (both handlers resolve the VAP through
FUN_000a4fc8, which accepts only dst 0).  The id 0x23 frame is mandatory: FUN_0008F120's loop
bound is vap+0xdf1, so a lone id 0x22 would run a zero-iteration loop.

Carrier/gates: the accepted h2d_send.c path (h2d_build_raw exact frame + strict
transport/firmware/handler/policy validation with H2D_F_EXACT - required because the catalogue
risk classes are BYTE_READ for 0x22 and PTR_DEREF for 0x23, and both handler slots exist in
the committed firmware table), the same SR node/producer commit + coalesced announce + bounded
consumption poll.  New gate rows: the two frames are legal only after this load's ctx_create +
txq_addr hand-off (NEED_TXQ_ADDR), the state frame is once per load
(DUP_TX_SCHED_SWITCH), the trigger at most twice (DUP_TX_SCHED_NOTIFY), and all common
boot/release/latch/phase/lane/liveness/budget/inflight/out0 gates still apply.

Code change (7 files): h2d_send_logic.h/.c add the two enum messages, the fixed payloads, the
two exact builders, the gate rows and the two h2d_live fields; h2d_send.h/.c add
h2d_post_tx_sched_switch()/h2d_post_tx_sched_notify() (called only by the kick work), the
success counters (h2d_tx_sched_switch_sent / _notify_sent), and the read-only h2d_status
"tx_kick:" witness row; hi5622_hcc.h holds the two service counters; hi5622_data_tx.c/.h add
the data_tx_kick parameter, the kick work/state, the peer_set reset, the
hdtx_send arm+schedule, hdtx_kick_work and the status counters, and cancel the work at remove.

## 3. Default-off proof

Source: the kick is armed only inside "if (hi5622_data_tx_kick && tx_bucket == 1 &&
!kick_started)"; the work is queued only when armed; hdtx_kick_work's first statement returns
when the parameter is 0 or the kick is not armed; the two H2D API functions are called only from
that work, and the two new h2d_msg_build cases are reachable only through them.

Built module (evidence/A39-guard-disasm.txt): hi5622_data_tx_kick is .bss 0x3f0 and the
compiler anchor is .LANCHOR0 = 0x3f0 (readelf -r at the hdtx_kick_work entry and hdtx_send):
  hdtx_kick_work 0x30758  ldr r3,[r3] (param); 0x30760 cmp; 0x30768 beq -> RETURN
  hdtx_send 0x30cf0 ldr r3,[r5] (param); 0x30cf8 moveq fp,#0 (need_kick = 0); the post-unlock
            0x30d94 cmp fp,0; 0x30d98 beq -> skip the kick queue_delayed_work_on, then the
            accepted poll queue as before.
The new API functions have exactly three call sites in the whole module, all inside
hdtx_kick_work (0x307fc / 0x30830 / 0x3084c); no other caller passes the new message ids to
h2d_post.  Params 101 -> 102 only adds the inert lever.  The new host harness
(A39-host-frames.log) independently proves the frame bytes and the gate matrix (25/25), and the
two clean builds are byte-identical.

## 4. Expected fire evidence (A38 section 7)

| instrument | A37 fire (before) | expected with data_tx_kick=1 |
| --- | --- | --- |
| h2d_status | budget=8 frames_sent=3; liveness_used=0; phase=ACTIVE; ctx_created=1; txq_addr_sent=1 | frames_sent=5 (or 6 with the retry); tx_kick switch_sent=1 notify_sent=1..2; vap+0xdf0=0x01 vap+0xdf1=0x01 after the kick (before: 0x00/0x00); CA 0x1a8478 recorded |
| dmesg | no kick lines | one "H2D tx_kick_switch" and one/two "H2D tx_kick_notify" lines; no gate refusals |
| data_tx_status | u1t0 wptr=4 rptr=0, completed=0, eapol tx=0, msg1=0 | u1t0 rptr>0, completed>=1, eapol tx>=1, msg1>=1; kick{frames=2 or 3} |
| dp_tx_status | u1t0 {ring,4,0} | u1t0 {ring,4,>0} |
| client | associated, 4-way timeout, zero EAPOL-Key lines | EAPOL-Key RX lines; CTRL-EVENT-CONNECTED on PASS-FULL |

## 5. Fire plan (A38 section 7; one attended entry-witness F1b fire)

Line: the A37 line exactly (wrapper/rung lineage round292-a37; the A37 deploy 3d9b0a6a... is
succeeded by this build) + the A39 module (params 102) + data_tx_kick=1; keep data_tx_user=1
and ap_mlme_user_cfg=1 so the A37 context lever stays on; **h2d_send_budget=8** (A37 used
budget=8 with frames_sent=3; the driver default 4 would refuse the kick by the budget gate).
One cold boot, one module load, no rmmod/reload; recovery door armed, bench link PASS, UART
read-only.  Keep the A28/A30/A33/A35/A37 gates/verdict blocks unchanged.  Owner-side rung fixes
(A38 section 7.1):
1. drop/neutralise the post-association user-0 class-control block (A38 proved it an invalid
   probe); if kept for the record, run it after the kicks and mark it informational;
2. fix the A37 count rule to cfg_posts % 5 == 0 && cfg_refused == 0 (the A37 fire's
   RESULT=INVALID was that rung-rule artifact: 10 posts = 2 x 5);
3. after association + the first EAPOL post sample dp_tx_status u1t0 twice (>=500 ms apart)
   and after the retry window; grep dmesg for the tx_kick lines and h2d_status frames_sent;
4. read CA 0x001A8478 read-only (the firmware direct-request flag) with the rung's reader
   (SKIPPED if refused - do not guess);
5. post-run read pack unchanged + the two u1t0 samples + the kick lines + full dmesg.

- ENTRY WITNESS (mandatory): user-1 cell ring != 0 and wptr >= 1 (CA 0x010608B0);
  ap_mlme_user_cfg posts multiple of 5 with cfg_refused=0 and nrates=0x0C after assoc; the kick
  frames actually sent (h2d_status frames_sent = baseline + 2 (+1) and the dmesg tx_kick
  lines).  No entry witness or no kick frames -> INVALID.
- PASS-STEP: data_tx_status completed >= 1 AND eapol tx >= 1 AND msg1 >= 1 AND the client
  supplicant/kernel log shows an EAPOL-Key RX witness in the same window.
- PASS-FULL: CTRL-EVENT-CONNECTED (4-way completes).
- PARTIAL-TX: u1t0 rptr advances / completed >= 1 but the client shows no EAPOL-Key RX -> the
  next wall is on-air/rate/RX, not the fetch (record, no retry in the same boot).
- FAIL: u1t0 rptr still 0 after the trigger frames and the retry -> H4 refuted as sole cause;
  read CA 0x1A8478 first, then next decode is H5 (shadow-publish the user-1 block at
  table+0x5A4) or H12 (runtime RAM dump of the HAL builder), and re-open the 11-28 mgmt-class
  datum (H13).
- INVALID: any standard A28/A30/A33/A35/A37 gate failure (module sha/size/params=102, F1b
  identity bac39a19..., page golden 0x86807fef/7/2/0xabcd, mask CA 0x400008=0, staging 0),
  AP_START absent, entry witness missing (ring/wptr, nrates, kick frames), class-control
  verdict used as evidence, or a non-empty post-run data_tx_status missing.
- STOP: unchanged from A33/A35/A37 (no reload/reset; a failed table read-back closes the lane;
  page/mask drift -> stop; H2D refusals beyond the liveness stub, heartbeat stop,
  SError/panic -> stop; one completion poll per load).

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 101 -> 102 (EXPECT_CC 63 unchanged); tools/build.sh sha256
  9eb207ed... (the A37 pin was cae473ca...).
- Two clean builds: CC=63 warnings=0 errors=0 params=102, vermagic 6.18.60 SMP mod_unload
  ARMv7 p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- New host frame/gate harness (device-free, compiles the same portable h2d sources): 25/25
  PASS - the two frames are byte-exact (16 B id 0x23 / 20 B id 0x22, dst 0, the A38 payloads),
  dst != 0 is refused, and the gate matrix behaves (needs ctx_create + txq_addr, switch once,
  notify at most 2, common budget).
- Patch 0018: 21,142 B, 520 lines, 31 hunks, 7 files, +282/-2; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff
  reproduces the installed patch; git apply --check OK.
- Scope: exactly h2d_send_logic.c/.h, h2d_send.c/.h, hi5622_hcc.h, hi5622_data_tx.c/.h
  changed; h2d_frames.c/.h and h2d_catalogue.inc untouched (the generated catalogue already
  contains the g0 id 0x22/0x23 handler slots), A28/A30/A32/A34/A37 code and the A37 frame
  bodies untouched, the F1b image / tracked firmware / fire scripts untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current REV2b+W1W2+A28+A30+A32+A34+A37 tree)
    mkdir -p /tmp/a39/snapshot
    cp -p <tree>/{h2d_send_logic.c,h2d_send_logic.h,h2d_send.c,h2d_send.h,hi5622_hcc.h,hi5622_data_tx.c,hi5622_data_tx.h} /tmp/a39/snapshot/
    sha256sum /tmp/a39/snapshot/*   # see evidence/A39-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=102

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a39/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a39/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 3de91847... / b0f028f0... both times

    # 3. KAT
    OUT=/tmp/a39 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0018 from the pre-edit copies + the edited tree
    cd /tmp/a39
    : > 0018-tx-kick.patch
    for f in h2d_send_logic.c h2d_send_logic.h h2d_send.c h2d_send.h hi5622_hcc.h hi5622_data_tx.c hi5622_data_tx.h; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0018-tx-kick.patch || true
    done
    sha256sum 0018-tx-kick.patch   # 2e2736ca...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A39-patch-verify.txt)

    # 6. default-off binary guard check
    #    (see evidence/A39-guard-disasm.txt)

    # 7. host frame/gate harness (device-free)
    #    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree>     #        host_frames_test.c <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    #    (see evidence/A39-host-frames.log)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the A33/A35/A37 line never sends H2D g0 id 0x22/0x23 | [V] | A37 h2d_status frames_sent=3 and driver-tree grep = 0 senders; the new frames are the only senders now |
| the firmware handlers CA 0x8D4BC / 0x8F668 / 0x8F120 implement the decoded state/set/trigger/scheduler path | [V raw decode] | A38 section 3.5 disassembly + Ghidra dump; the HAL builder body itself is [U] (runtime RAM table) |
| the vendor host sends both frames after its TX push/completion | [V module] | A38 section 3.5: hmac_cfg_tx_sched_switch 0x1B8B0, hmac_tx_schedule_notify 0x1B4CC/0x1ADC0, ops table bindings |
| at data_tx_kick=0 the accepted line is unchanged (no frame built/sent) | [V] | source guard + built-module guard branches (param .bss 0x3f0; kick work returns at 0x30768; send arm predicate 0 and the schedule skipped) + identical builds; params 101 -> 102 only adds the lever |
| at 1 the two frames build byte-exactly and pass the inherited H2D policy/gates | [V] | host harness 25/25 (A39-host-frames.log) + source |
| id 0x23 sets vap+0xdf0/0xdf1 and id 0x22 runs the scheduler/HAL-request path | [V raw decode] / [I effect] | A38 decode; the fire's vap+0xdf0/0xdf1 readout and the u1 cell decide the effect |
| the exact payload values (VAP 0, force-enable 1, user 1/tid 0) | [I] | derived from the handler byte reads and the vendor builder structure; the fire decides |
| the HAL builder FUN_000B80D8 will accept the A37 context and build a valid request | [U] | body is a runtime RAM function pointer (not in FIRMWARE.bin); a FAIL with the kick frames confirmed sent points at H12 |
| H4 (missing handshake) is the cause of the frozen rptr | [I] | A38 leading hypothesis; PASS-STEP/PARTIAL-TX/FAIL branches decide |
| the periodic pump FUN_00061F1C is dead code in the pinned image | [V code] | A38 full-image grep (one install, no reader) - not patched, documented |
| H5 (0x564 vs 0x524) / H13 (11-28 datum) | [U] | not patched in this fire (one idea per fire); fallback experiments |
| no on-air capture | [U] limit | PASS-STEP relies on the client's own EAPOL-Key RX witness |

## 9. Risks (A38 section 9 + patch-specific)

1. The trigger payload values are decoded fields, not a captured vendor frame ([I]); a wrong
   VAP index would make the scheduler build for the wrong VAP and still freeze - the fire's u1
   cell is the read.
2. The HAL builder body FUN_000B80D8 is a runtime RAM pointer ([U]); even with the trigger it
   may reject the A37 context and the symptom looks identical (FAIL).  Next step would be H12
   (runtime RAM dump), not another blind body change.
3. H2D policy: both are real firmware receive handlers; the decoded handlers read only fixed
   payload bytes and both frames go through the strict exact builder/validator + gates +
   per-load budget; default-off keeps the accepted line inert.  The standard recovery door and
   STOP rules stay armed.
4. H2D budget / one-frame-per-idea: the fire must run with h2d_send_budget=8 (A37 used 3 of
   8); liveness_used must stay 0 (the rung's 2 s probe is refused, as in A37) or the gate
   refuses with liveness_probe_used.
5. One id 0x22 retry only (500 ms); a third id 0x22 in the same load is refused by the max-2
   gate (counted in kick_err).  A kick at data_tx_user=0 is never armed (it rides the
   user-keyed lane).
6. The dead-pump finding means the periodic pump cannot rescue a failed kick - the only
   host-side lever is this handshake (plus H5/H12 if it fails).
7. No on-air capture: PASS-STEP uses the client's own EAPOL-Key RX witness.

## 10. Evidence map

* evidence/A39-build-gates.txt, A39-build1-gates.out, A39-build2-gates.out - the two clean
  builds (params=102)
* evidence/A39-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A39-build1.log, A39-build2.log - raw build logs
* evidence/A39-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A39-host-frames.log - the device-free 25/25 frame/gate harness output
* evidence/A39-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, scope
* evidence/A39-guard-disasm.txt - built-module default-off guard evidence (param anchor, kick
  work early return, send arm + schedule skip, sole API call sites, read-only witness rows)
* evidence/A39-readout.txt - the parameter, the exact frames/payloads and their A38 provenance,
  the ordering, the witnesses, the expected fire evidence and the fire plan with the rung fixes
* evidence/A39-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a39/
* A38 is the decode this implements; A25/A28/A30/A32/A34/A37 were not edited.

## 9. Round-1 audit (a39-verify) staging fixes and FINAL pins (2026-12-05)

Driver/build/patch side verified GO by the audit (pins reproduced, deploy == strip --strip-debug, default-off
disassembly, the kick frames/payloads/order re-decoded against the F1b image and the vendor module, KATs
and the 25/25 host harness). Staging fixes applied:

1. wrapper host gate params 101 -> **102** (it would have exited 12 before the rung);
2. rung module-sha pin 3d9b0a6a... -> **b0f028f0...** (the 102-param deploy);
3. rung params 101 -> **102**;
4. the A38 verdict now parses the real h2d row keys `switch_sent=`/`notify_sent=` (the old
   `switch=`/`notify=` never matched, so the no-switch INVALID branch was dead); a switch-only
   (notify_sent=0) handshake is now INVALID instead of FAIL;
5. the rung CA read uses the host physical address **0x40860478** (0x40000000 + 0x6B8000 + CA
   0x001A8478) and prints SKIPPED on failure.

Self-tests on the extracted A38 block: switch=0 -> INVALID; switch=1/notify=0 -> INVALID; kick sent +
rptr 0 -> FAIL; kick sent + rptr moved -> PER-USER QUEUE FETCHED; missing sample -> INVALID.

**FINAL staged pins:** wrapper `45dfaf4dc8bd4585cbe3710c4f2eab08132a60e23bb6f523d6d1aa2a99896ce7`,
rung `31fb2b1ea90129f1b59d613179e5fdc44f7c09e4fa7dfc0eaf4b856c3c8d673a`; module `3de91847...`/
deploy `b0f028f0...`/patch 0018 `2e2736ca...` unchanged; wave `round293-a38`.
