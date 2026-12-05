# A41 - the A40 witness-correction and per-push TX-schedule notify patch (data_tx_notify_mode, default off)

STATUS: host-only Phase-A41 deliverable of lane wifi-emission-control, TrackA.  It lands the two
A40 deliverables: (P0) the read-only h2d_status witness correction - the A39 schedule bytes were
read at the WRONG firmware address (the FUN_000A4FC8 VAP-array literal is 0x0015CA08, so the
g0 id 0x23 schedule bytes live at CA 0x0015D7F8/0x0015D7F9, and the per-band scheduler
state/counter block is CA 0x001675AC; the A39 reads of 0x001516B8 were unrelated BSS and are not
evidence that the switch handler failed); and (P1) the vendor per-push notify cadence behind a
new default-off parameter.  data_tx_notify_mode (uint, default 0): 0 = the A39 one-shot
behaviour exactly (switch + one trigger after the first user-keyed post, one 500 ms trigger retry
if the user-1 rptr is still 0); 1 = vendor cadence (switch once per association, then one
g0 id 0x22 trigger after EVERY user-keyed DP-ring post + TXQ publish, vendor-parity payload
bytes [3..5] = 0 unless the firmware direct-request flag CA 0x001A8478 reads as 1, cap 8
notifications per association, stop when the user-1 cell rptr advances, refused frames drained
after 20 ms, bounded).  Both lever changes are inert at data_tx_kick=0; the accepted line is
unchanged.  No firmware change, no new MAC registers; no H5 shadow publish (A40 refuted it as a
host gap).  No device contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger
untouched; no fire script edited.

Pins (full detail in evidence/A41-pins.txt):
- module 1,968,084 B sha256 361f6c0150e80ca57888d623b6cc6f79692766c134c9d7fe8c0c6f52ae57e13e (103 params)
- strip-debug deploy 585,640 B sha256 b29e4d9ab58834d2db4e08018978ce7a32522a62cfae6f4dbe6fc11b5e74fafb
- patch 0019 sha256 f883802f272f9f52803c23520f9debc057396f6e3e99738df1bbf979e35e1e3e, 21,096 B, 464 lines, 21 hunks, 6 files
- KATs 116/116, 87/87, 85/85 + the updated host frame/gate harness 29/29 PASS
- build gate EXPECT_PARAMS 102 -> 103; tools/build.sh sha256 83c79a23...

## 0. P0 - corrected read-only witnesses (no functional change)

A40 section 1 re-derived three literals that the A38/A39 witness read from the wrong objdump
column.  The corrected addresses and their firmware provenance:

| witness | CA | decode | A40 basis |
| --- | --- | --- | --- |
| VAP0 vap+0xdf0 schedule enable | 0x0015D7F8 | u32 word & 0xff | FUN_000A4FC8 ldr literal at CA 0xA4FF4 = 0x0015CA08 (bytes 08 ca 15 00) + VAP index*0x1B68; +0xdf0 |
| VAP0 vap+0xdf1 request count | 0x0015D7F9 | (word >> 8) & 0xff | same object, +0xdf1 |
| scheduler submit count | 0x001675AC | u32 | id 0x22 handler literal at CA 0x8F718 and FUN_0008F120 literal at CA 0x8F428 = 0x001675AC (bytes ac 75 16 00); per-band block = base + 0x10*band |
| id 0x22 handler runs | 0x001675B0 | u32 | block +0x04 (the handler increments it, CA 0x8F6F8-0x8F70A) |
| handler seen flag | 0x001675B4 | u32 | block +0x08 (handler stores 1) |
| scheduler state bits | 0x001675B8 | u32 | block +0x0C: 0x1 submitted, 0x2 alloc fail, 0x4 builder error, 0x8 user-object missing, 0x20 band/peer error; a silent gate skip leaves 0 |
| direct-request flag | 0x001A8478 | u32 | unchanged (the A39 read of 0 is valid: the direct path was OFF) |

The wrong A39 claims (CA 0x001508CA / 0x001516B8 + bytes[2:3]) are removed from the code,
comments and status row.  h2d_status now prints a parse-friendly read-only line:
"tx_kick: switch_sent=.. notify_sent=.. (max ..) | vapsched enable=.. count=.. | sched
submit=.. handler_runs=.. handler_flag=.. state=0x.. | direct_flag=0x.. (read-only; A40
witnesses)", with every value SKIPPED when the windows are not programmed/armed.  This is what
makes the A40 fire classification exact without a new fire idea.

## 1. A40 hypothesis mapping

| A40 item | verdict in A40 | this patch |
| --- | --- | --- |
| **H2R - the H2D handshake ran but the HAL builder gate (req+0x22 & 0x3f80) was 0, so FUN_0008F120 silently skipped submission (class-1 rate-input precheck incomplete/raced)** | **LEADING** [V decode / I cause] | P0 adds the decisive read-only classifier: corrected vap words 1/1 + handler_runs >= 1 + submit == 0 + state == 0 => H2R confirmed.  P1 (per-push) is the only change that can fix the *race* (notify before the user/VAP/rate tables are complete) without guessing H2R fields |
| **H4b - the two H2D frames were sent/committed but never dispatched to the CPU0 handlers** | OPEN, co-leading | the corrected vap words + handler_runs separate it: vap 0/0 and handler_runs 0 => H4b (CPU0 H2D dispatch/announce for group-0 async messages) |
| H3N - notify cadence/one-shot is the sole cause | REFUTED as sole cause (a delivered first notify should have fetched the entries present then) | per-push is still a necessary vendor-parity fix: mode 1 implements it |
| H5H - 0x564+0x40*user is a missing host write / host-table row | REFUTED as host gap [V]: it is the operand of FUN_0004986C SMAC IPC command block; no host writer; no CPU0 reader | not patched; explicitly NO shadow publish (A40 section 6 says it is not recommended) |
| H12O - HAL builder body missing/outside the image | REFUTED [V]: CA 0xEC8A8 installed by boot init CA 0x5B426 | not patched (no host-side change needed) |
| H12E / H6 | LOW / U - builder error or submit-path failure after a valid gate | classified by the state bits (0x4 / 0x1) in the same read pack |
| H13 / H3 | not in path until a request exists | unchanged |
| **H4 (missing H2D handshake) from A38** | A39 fire refuted it as sole cause (kick sent, rptr 0); vendor cadence was one-shot vs per-push | mode 1 fixes the cadence; P0 corrects the read that A39 used to dismiss the handler |

## 2. The exact patch (6 files)

**P0 - h2d_send.c/.h (read-only):** corrected constants and status row (addresses/provenance in
section 0); the new H2D_TX_SCHED_DIRECT_FLAG_CPU macro lives in h2d_send_logic.h so the data
lane can pick the notify shape.  No writes, no new device state, SKIPPED behaviour kept.

**P1 - h2d_send_logic.h/.c:** new exact message H2D_MSG_TX_SCHED_NOTIFY_VENDOR (same g0
id 0x22 frame, 20 B, payload {00,00,01,00,00,00,00,00}) and the existing A39 direct shape
({00,00,01,00,01,00,00,00}) kept as H2D_MSG_TX_SCHED_NOTIFY; both share the same builder
policy (H2D_F_EXACT), dst 0, and the shared gate rows (needs ctx_create + txq_addr, switch once
per load, notify cap raised from 2 to the absolute 8 per load; the mode-specific cadence - 2 in
mode 0, up to 8 in mode 1 - is enforced in the data lane); the notify success counter counts
both shapes.

**P1 - h2d_send.c/.h:** h2d_post_tx_sched_notify_vendor() added next to the switch/notify
APIs (called only by the mode-1 kick work).

**P1 - hi5622_data_tx.c/.h:** data_tx_notify_mode parameter (default 0, only consulted inside
the data_tx_kick=1 kick path); mode-aware arm block in hdtx_send (mode 0 = the A39 one-shot arm
verbatim, mode 1 = increment notify_pending per user-keyed post, capped at 8, skip once
kick_phase == 3 i.e. the fetch advanced); mode-1 kick work block (switch once per association,
then drain pending triggers one per post; stop when the user-1 rptr > 0 or 8 notifications are
sent; the payload shape is chosen from the firmware direct-request flag read via the accepted
RAM-read helper; refused frames stay pending and are re-tried after 20 ms, bounded by 32
passes); per-association reset of all new counters in peer_set; extended data_tx_status a34 row
"kick{param, mode, phase, switch, frames, notifies, pending, retries, err}".  The mode-0 path is
the A39 code, preserved verbatim.

## 3. Default-off proof (both levers)

Source: the arm is inside "if (hi5622_data_tx_kick && tx_bucket == 1)"; the work is queued only
when armed; hdtx_kick_work returns when data_tx_kick is 0 before the mode is consulted; the mode
selects only the A39 block or the A40 block; the four H2D API calls live only inside the work;
the two new message ids are reachable only through those APIs.  Params 102 -> 103 only adds the
inert lever.

Built module (evidence/A41-guard-disasm.txt): .LANCHOR0 = 0x3f0; data_tx_kick = 0x400
([+0x10]), data_tx_notify_mode = 0x404 ([+0x14]).  hdtx_kick_work: 0x31174 loads
[.LANCHOR0+0x10] and 0x31184 branches to the return when 0 - the mode load at 0x311b0 only runs
after that; it then branches to the mode-0 block at 0x312b0 or falls into the mode-1 block at
0x311c0.  hdtx_send: 0x30c3c loads the kick parameter (0 -> need_kick = 0) and the arm path
0x31080 loads [.LANCHOR0+0x14] (0 -> the A39 arm block at 0x31120, else the per-push arm block).
All API call sites are inside hdtx_kick_work (six call sites listed in the guard file); no other
caller passes the new message ids.

## 4. Expected fire evidence (A40 section 7)

| witness | expected if the handshake took effect |
| --- | --- |
| vapsched enable/count (CA 0x0015D7F8) | 1 / 1 (the A39 0/0 was the wrong address and is not evidence) |
| direct_flag (CA 0x001A8478) | recorded (0 expected -> vendor-parity shape used) |
| sched submit (CA 0x001675AC) | >= 1 |
| handler_runs (CA 0x001675B0) | >= 1 |
| handler_flag (CA 0x001675B4) | 1 |
| sched state (CA 0x001675B8) | & 0x1 set (0x0 = silent gate skip -> H2R) |
| h2d_status | frames_sent = baseline 3 + switch 1 + notifies (>= 2); switch_sent = 1; notify_sent >= 2 (proves mode 1 active; < 2 -> INVALID) |
| data_tx_status | kick{mode=1, notifies >= 2}; u1t0 rptr > 0; completed >= 1; eapol tx >= 1; msg1 >= 1 |
| client | EAPOL-Key RX lines; CTRL-EVENT-CONNECTED on PASS-FULL |
| A37 witness | nrates = 0x0C (the per-STA context is still installed) |

## 5. Fire plan (A40 round294-a40; owner-side)

Line: the A39 line exactly (F1b image, round293-a38 rung lineage) + this module (params 103) +
data_tx_kick=1 data_tx_notify_mode=1 data_tx_user=1 ap_mlme_user_cfg=1 h2d_send_budget=8.  One
attended cold boot, one module load, no rmmod/reload; recovery door armed, bench link PASS, UART
read-only; keep the A28/A30/A33/A35/A37/A39 gates/verdict blocks.

- ENTRY WITNESS (mandatory): user-1 cell ring != 0 and wptr >= 1 (CA 0x010608B0);
  switch_sent = 1; the corrected vap0 words read (not SKIPPED); notify_sent >= 2; h2d_status
  frames_sent = baseline + switch + notifies; the tx_kick dmesg lines present; the A37
  cfg_posts rule must be cfg_posts % 5 == 0 && cfg_refused == 0 (the A37 INVALID was that rung
  artifact).
- PASS-STEP: vapsched enable/count = 1/1 AND handler_runs >= 1 AND submit >= 1 AND
  state & 0x1 AND u1t0 rptr > 0 AND completed >= 1 AND eapol tx >= 1 AND msg1 >= 1 AND the
  client log shows an EAPOL-Key RX witness in the same window.
- PASS-FULL: CTRL-EVENT-CONNECTED (4-way completes).
- PARTIAL-TX: rptr/completed advance but no client EAPOL-Key RX -> the next wall is on-air/rate/
  RX, not the fetch (record, no retry in the same boot).
- FAIL classification (the deliverable of the fire):
  * vap enable/count 0/0 AND handler_runs == 0 -> **H4b**: the H2D id 0x23/0x22 frames are not
    reaching the CPU0 handlers; next decode is the CPU0 H2D dispatch/announce for group-0 async
    messages (why g0 id1 works while g0 id22/23 does not).
  * vap 1/1 AND handler_runs == 0 -> **H4b on id 0x22 only** (switch handler ran, trigger did
    not): decode the id 0x22 dispatch and the bind call graph.
  * vap 1/1 AND handler_runs >= 1 AND submit == 0 AND state == 0 -> **H2R confirmed** (silent
    HAL gate skip): P2 decode of the class-1 rate-input population (vap+0x144c, the per-rate
    validity byte, vap+0xdfd+0x14*group, the A37 0x07D5/0x07D1 bodies) - not H5.
  * state & 0x4 -> builder error; & 0x8 -> user-object lookup; & 0x2 -> request pool; & 0x20 ->
    peer/band list (each names its own next decode).
  * submit >= 1 but rptr stays 0 -> the lead moves to the SMAC side (H5/SMAC ITCM command
    handling of the FUN_0004986C block); no host shadow write is proposed.
- INVALID: any standard A28/A30/A33/A35/A37/A39 gate failure; module pin/sha/params mismatch;
  entry witness missing (ring/wptr, switch_sent, corrected vap read, notify_sent >= 2); any
  decisive A40 witness SKIPPED (do not substitute a guess); class-control verdict used as
  evidence.
- STOP: unchanged from A33/A35/A37/A39 (no reload; a failed table read-back closes the lane;
  page/mask drift, SError/panic, H2D refusals beyond the liveness stub -> stop; one completion
  poll per load).

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 102 -> 103 (EXPECT_CC 63 unchanged); tools/build.sh sha256
  83c79a23...
- Two clean builds: CC=63 warnings=0 errors=0 params=103, vermagic 6.18.60 SMP mod_unload
  ARMv7 p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- Host frame/gate harness (device-free, compiles the same portable H2D sources): 29/29 PASS -
  switch unchanged (16 B id 0x23, payload {01,01,00,00}); A39 direct notify (20 B id 0x22,
  payload {00,00,01,00,01,00,00,00}); new vendor-parity notify (payload {00,00,01,00,00,00,
  00,00}); dst != 0 refused; gate needs ctx_create + txq_addr, switch once, notify cap 8
  (mode 1 allows > 2; mode 0 still sends at most 2 by the data lane); budget gate unchanged.
- Patch 0019: 21,096 B, 464 lines, 21 hunks, 6 files, +233/-41; forward apply on fresh pre-edit
  bases reproduces the edited tree; reverse reproduces the bases; regenerating the diff
  reproduces the installed patch; git apply --check OK.
- Scope: exactly h2d_send_logic.c/.h, h2d_send.c/.h, hi5622_data_tx.c/.h changed (hi5622_hcc.h
  unchanged); h2d_frames.c/.h and the generated catalogue untouched; A28/A30/A32/A34/A37/A39
  code and the A37 frame bodies untouched; the F1b image / tracked firmware / fire scripts
  untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current REV2b+W1W2+A28+A30+A32+A34+A37+A39 tree)
    mkdir -p /tmp/a41/snapshot
    cp -p <tree>/{h2d_send_logic.c,h2d_send_logic.h,h2d_send.c,h2d_send.h,hi5622_data_tx.c,hi5622_data_tx.h} /tmp/a41/snapshot/
    sha256sum /tmp/a41/snapshot/*   # see evidence/A41-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=103

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a41/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a41/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 361f6c01... / b29e4d9a... both times

    # 3. KAT
    OUT=/tmp/a41 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0019 from the pre-edit copies + the edited tree
    cd /tmp/a41
    : > 0019-notify-mode.patch
    for f in h2d_send_logic.c h2d_send_logic.h h2d_send.c h2d_send.h hi5622_data_tx.c hi5622_data_tx.h; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0019-notify-mode.patch || true
    done
    sha256sum 0019-notify-mode.patch   # f883802f...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A41-patch-verify.txt)

    # 6. default-off binary guard check
    #    (see evidence/A41-guard-disasm.txt)

    # 7. host frame/gate harness (device-free)
    #    gcc -std=c99 -O2 -Wall -Wextra -Werror -pedantic -I<tree> \
    #        host_frames_test.c <tree>/h2d_send_logic.c <tree>/h2d_frames.c <tree>/hcc_core.c
    #    (see evidence/A41-host-frames.log)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the A39 witness read the wrong CA; the correct VAP schedule bytes are CA 0x0015D7F8/9 and the scheduler block CA 0x001675AC | [V] | A40 section 1/3.3 literal-pool re-derivation + the compiled h2d_status immediates (A41-guard-disasm.txt) |
| the A39 "vap+0xdf0=0x00" is not evidence about the id 0x23 handler | [V] | same; the A39 values belong to unrelated BSS |
| the vendor notify is per ring-push/TX-completion with payload [3..5] = 0 | [V module] | A40 section 4.2: six hmac_check_tx_sched_notify call sites incl. the TX-completion path; 0x1ADC0 memset(8) |
| the direct (user,tid) request path is gated by CA 0x001A8478 | [V raw decode] | id 0x22 handler code; A39 read 0 |
| at data_tx_kick=0 / data_tx_notify_mode=0 the accepted line and A39 behaviour are unchanged | [V] | source guards + built-module two-level guard branches + identical builds; params 103 only adds the lever |
| mode 1 sends switch once + a trigger after every user-keyed post (cap 8, stop on rptr) | [V] | source; the fire notify_sent/h2d frames_sent and the state block decide the effect |
| the corrected witnesses will classify H4b vs H2R without another fire idea | [I] | A40 section 7 decision table; a SKIPPED witness makes the fire INVALID |
| the HAL builder will accept the A37 context and submit | [U] | exactly what round294-a40 measures (submit counter / state bits) |
| H5 as a host gap | [V] refuted | A40 section 2 (SMAC IPC operand; no host writer/reader) - not patched |
| no on-air capture | [U] limit | PASS-STEP relies on the client own EAPOL-Key RX witness |

## 9. Risks (A40 section 7/8 + patch-specific)

1. Notify shape/payload values are decoded fields, not a captured vendor frame; the data lane
   reads CA 0x001A8478 at notify time and uses the direct shape only when it is 1 (both shapes
   are decoded-safe).
2. H2D policy/budget: both frames go through the strict exact builder/validator and the gates;
   the fire must run h2d_send_budget=8 (A37/A39 baseline frames_sent=3; switch + up to 8
   notifies fit) and keep liveness_used=0; refusals are counted and drained, not retried
   blindly.
3. The A40 state block read is the decisive classifier; a SKIPPED read (window/boot state) makes
   the fire INVALID - do not substitute a guess.
4. H2R, if confirmed, is not fixed here: the next decode is the class-1 rate-input population
   (vap+0x144c, the per-rate validity byte, vap+0xdfd+0x14*group bytes, the A37 0x07D5/0x07D1
   bodies), not another H2D message hunt.
5. H4b, if confirmed, points at the CPU0 H2D dispatch/announce for group-0 async messages - the
   carrier that works for g0 id1 is not proven for g0 id22/23.
6. A notify refused by the announce-inflight gate stays pending and is drained after 20 ms; if
   the gate keeps refusing, kick_err records it and the fire notify_sent stays < 2 (INVALID,
   not a FAIL classification).
7. No on-air capture: PASS-STEP uses the client own EAPOL-Key RX witness.

## 10. Evidence map

* evidence/A41-build-gates.txt, A41-build1-gates.out, A41-build2-gates.out - the two clean
  builds (params=103)
* evidence/A41-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A41-build1.log, A41-build2.log - raw build logs
* evidence/A41-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A41-host-frames.log - the device-free 29/29 frame/gate harness output (both notify
  shapes, gate cap 8)
* evidence/A41-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, scope
* evidence/A41-guard-disasm.txt - built-module two-lever default-off guard evidence and the
  corrected-witness compiled immediates
* evidence/A41-readout.txt - P0 corrected addresses/provenance, P1 cadence spec, witnesses,
  expected fire evidence and the fire plan with the H4b/H2R classification table
* evidence/A41-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a41/
* A40 is the decode this implements; A25/A28/A30/A32/A34/A37/A39 were not edited.
## 10. Round-1 audit (a41-verify) staging fixes and FINAL pins (2026-12-05)

The driver/patch/build side and the P0 witnesses / P1 default-off semantics were verified GO. The staged
line had six fixes, all applied and self-tested:

1. wrapper host gate params 102 -> **103** (it would have exited 12 before the rung);
2. rung module-sha pin -> **b29e4d9a...** (the 103-param deploy);
3. rung params 102 -> **103**;
4. the A38 classifier now requires **notify_sent >= 2** (A40 section 7); notify_sent=1 is INVALID;
5. the u1t0 cell must start with `u1t0=ok` (a SKIPPED cell is INVALID, not a FAIL);
6. the FAIL branches were split: **FAIL-H2R** only when handler_runs>=1 and submit==0 and state==0;
   **FAIL-H5** when submit>=1 and rptr==0 (SMAC/queue-state lead); FETCHED when rptr>0; the state bits
   0x2/0x4/0x8/0x20 are named in the H2R message.

Self-test matrix on the extracted block: notify=1 -> INVALID; SKIPPED cell -> INVALID; submit=0/state=0
/rptr=0 -> FAIL-H2R; submit>=1/rptr=0 -> FAIL-H5; rptr>0 -> PER-USER QUEUE FETCHED.

**FINAL staged pins:** wrapper `9e4a00da76cf180feefff77a0164bbbf232ffeb7378b29fb81f14bf2efcf6afa`,
rung `a009b80fda2d2daddd6343e9d5698d6de523992a437ea8d10463742cb01d3d15`; module `361f6c01...`/
deploy `b29e4d9a...`/patch 0019 `f883802f...` unchanged; wave `round294-a40`.

### 10.1 Round-1 re-audit blocker (fix 6b): FAIL-STATE branch

The final `else` had no `state==0` test, so runs>=1/submit=0/rptr=0 with state bits 0x2/0x4/0x8/0x20
printed FAIL-H2R instead of classifying the entered-but-not-submitted builder stage. Fixed by inserting
before the H2R else: `elif [ "${A38_STATE:-0}" != "00000000" ]` -> FAIL-STATE naming the stage bits;
FAIL-H2R is now only when state==0. Self-tested for all five state values (0/0x2/0x4/0x8/0x20).

**FINAL wrapper pin (R1b):** `19fd490213315f4ea7baa6acb361bb1d5af433b99196d67fb37b71638f9d5d5d`; rung
`a009b80f...` unchanged; module `361f6c01...`/deploy `b29e4d9a...`/patch 0019 `f883802f...` unchanged;
wave `round294-a40`.
