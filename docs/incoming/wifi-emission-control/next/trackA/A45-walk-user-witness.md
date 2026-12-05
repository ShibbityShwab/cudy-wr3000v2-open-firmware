# A45 - the A44 witness completion: walk-user binding chain, corrected 0x0077 target, in-window log-store dump (witness-only, params stay 104)

STATUS: host-only Phase-A45 deliverable of lane wifi-emission-control, TrackA.  A witness-only
rebuild of the A43 module: it corrects and extends the read-only h2d_status witness set so the
next fire can read (a) the 0x0077 effect on the CLASS/INTERFACE object the firmware worker
actually writes (the A43 addresses were the band object and could never move), (b) the
class->user binding chain and the resolved user id (the A44 decider: the class-1 walk is resolving
a user whose firmware rate row is empty, while user 1's row is live), and (c) an in-window dump of
the firmware log-store chunk payload, where the failure log ids (filler/scheduler/0x0077 worker)
name the exact failing stage.  No functional code changes: params stay 104, every lever
(data_tx_kick, data_tx_notify_mode, ap_mlme_user_cfg, ap_mlme_sta_vap_info 0/1/2, A28/A30/A32/
A34/A37/A39/A41/A43) is untouched, only h2d_send.c changed, all additions are read-only and
SKIPPED-gated.  No firmware change, no new MAC register, no H5 shadow publish, no fire script edit.
No device contact, no fire, no commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched.

Pins (full detail in evidence/A45-pins.txt):
- module 1,989,840 B sha256 f2b8cbe56c1b22951a6bf25b886e9f3c5bf28eabf7ad8ee003fd7dcdee99c302 (104 params, UNCHANGED)
- strip-debug deploy 596,976 B sha256 3e8bb7f7a647fd72ff16eaeddcba7870d2dbac3e8253de98b797faa9217e9f8b
- patch 0021 sha256 3e00e6ecd9f39348e4cc1a0ced783ab88a7109c6401479dc53e40993385b0f9a, 14,501 B, 394 lines, 3 hunks, 1 file (+371/-0, pure append)
- KATs 116/116, 87/87, 85/85 + the unchanged host frame/gate harness re-run 29/29 PASS
- build gate unchanged: EXPECT_PARAMS 104, tools/build.sh sha256 195222a5...

## 0. Why this fire (A44 decode, A43 valid run)

A43 fired a valid run: the 0x0077 frame was posted (dmesg 32 B, cfg_posts=12, refused=0) but the
HAL class-1 data sub-builder still failed both passes (state=0x20, submit=0, u1t0 rptr=0).  A44
re-derived the captured values:

- The zeros are the GOOD state: all eight per-band validity bytes are 0, so walk pass 1 can never
  accept (it needs valid==1); pass 2 needs only FUN_000EE49C(user,class) != 0.  The four group
  counters 0 pass the <2 flow-control gate.  vap+0x144c=0 removes only the pass-1 fallback (pass 2
  never reads it).  d6f=0x12 is the scheduler band-failure class index, not a walk input.  The
  user-object fields satisfy the user-stage checks (type 2/state 1 class 0, band pointer correct,
  nrates 0x0C).
- DECISIVE: the captured per-user rows show user 1's class-0 rate input LIVE (row word 0x189 /
  0x20c = 131 B x the 3/4 EAPOL msg1 posts) while user 0's row is all zero.  The filler sets the
  req+0x22 gate before its late checks, so a resolved user 1 would have submitted.  It did not,
  so the class-1 walk is resolving a different, empty-row user - leading: user 0 via
  class_obj+0xF8 (A44 section 3).
- WITHDRAWN: the "0x0077 did not land" reading.  A43 read the band object (CA 0x0015CA08+0x3e0);
  the 0x0077 worker writes the CLASS/INTERFACE object selected by the frame hdr[3] = hap.vap_id =
  0 (CA 0x00119758+0x3e0).  The frame was posted; its effect is unmeasured, not negative.

A45 therefore builds no functional guess: it completes the witness set (the A44 Fire A loop) and
keeps the already-built ap_mlme_sta_vap_info=2 sub-lever for the same boot.

## 1. A44 hypothesis mapping

| A44 item | verdict in A44 | this patch |
| --- | --- | --- |
| state 0x20 = CA 0x8F120 band-failure after the class-1 sub-builder wrote status[0]=2 (both passes) | [V] raw decode | unchanged; the new witnesses name the failing input |
| zeros (band valid bytes / group counts / vap144c / d6f) | [V] decoded: good state / pass-1-only / in-range class index | kept as the A43 rows (pass-1 evidence) |
| user 1 row live, user 0 row empty, filler pre-gate early | [V] captured rows + raw decode | new walkrow row prints the RESOLVED uid's row, not only u0/u1 |
| the walk resolves a different user (leading user 0 via class_obj+0xF8) | [I, high confidence] | new walkuser/walkrow chain measures the resolved uid directly |
| 0x0077 target misaddressed (band object vs class/interface object) | [V correction] | new "bandstage svi" row on the class/interface object 0 + AID row |
| the 0x0077 effect is unmeasured | [V] | corrected witness measures it; the A43 band row is kept but labelled |
| in-window log-store read (A14 12) as additional failure evidence | [I]/[U] | driver-side bounded chunk dump added; host-side >= 1 Hz poll remains rung work |
| H2R-1 confirmed in the narrowed form "walk-resolved user's row is empty" | [I] | the fire's resolved-uid row decides it |

## 2. The exact patch (h2d_send.c only; 371 added lines, 0 removed)

Carrier/context: the A43 P0 band-stage witness helper and the A40 tx_kick row are unchanged; the
new rows are appended inside the same SKIPPED-gated block (h2d_send.c).  All reads go through
hi5622_fw_ram_read (fw RAM) and hi5622_reg_read_ca (PKTRAM, six-region CA translator); no write
helper call exists in the code path (A45-guard-disasm.txt).

P0a - corrected 0x0077 target ("bandstage svi"): class/interface object 0 resolved through the same
class table as the firmware (class_obj = u32[0x170E28+0x630+4*idx] + u16[0x170E28+0x6DC];
FUN_000FE578(0,0) = CA 0x00119758, A44 section 2.1).  Fields: +0x3e0 u16 AID, +0x3e2 u16 user id,
+0x3e4 u8 uapsd, +0x18c u8 flag (body[3] bit0 -> bit1), and the AID row word at
CA 0x01064260 + 0x50*uid + 8 bits[10:0] with uid = u16[user object +0x18] (the worker's source).
The A43 band-object vap3e0 row stays as pass-1 evidence.

P0b - class->user binding chain ("bandstage walkuser" + "bandstage walkrow"): band+0 (u8 class-list
entry), band+0x12 (u8 count), device CA 0x00170E28+0 (u8 compare byte); per candidate (first two
printed): class object CA, +4 type, +0x0E state u16, +0xf1 byte, +0xF8 u16, +0x3E2 u16, +0x10 u16,
+0x4B8 band pointer; resolved uid per FUN_001028F4 (type!=1 -> class+0xF8, alternate the +0x10
hash-list node; type==1 -> class+0x3E2).  The resolved uid's firmware rate row
CA 0x00167E78+0x40*uid (cnt/sn/8 rate words) and its user object fields (+0x18/+0x1c/+0x20/+0x28
and the class-0 section +0xEC/+0xF0) follow, read-only.

P0c - in-window firmware log-store chunk dump ("logstore"): A14 section 12 layout.  Triage words:
head CA 0x00117C00+0x5B4, tail +0x5B8, current chunk +0x5BC, no-free-slot +0x5C8, last seq +0x5CC,
flush mode +0x000; state = empty | list | cur | list+cur (empty = head == sentinel 0x001181B4 and
current == 0).  Chunk record 0x14 B: +0 msg CA, +4 idx, +8 cap u16, +0xA woff u16, +0xC/+0x10 list
links; chunk pool CA 0x001180EC...; payload CA = 0x010030B0 + 0x25C*((u8[msg+7]<<4)|(u8[msg+6]>>4)
- u16[0x117CFC]); records start at offset 12: magic u16 0x017E, len +4 (0x19..0x80), seq +6, log id
+0x0E, arg +0x14.  Bounded to 2 chunks and 4 records, SKIPPED-gated.  Log ids that name the
failure: filler 0x1099/0x109d/0x10a3/0x10aa/0x1016/0x105a/0x1077/0x1080; scheduler 0x25d/0x179/
0x1135/0x113d; 0x0077 worker 0xbce/0xbd4; config handler 0xa1e/0xa2c/0xa36/0xa3f.
LIMIT (A14 12/12.9): the store is a streaming transport - a flushed chunk is gone; A43 read it
empty (head=tail=sentinel, cur=0), so the dump is additional evidence, not a replacement for the
witnesses.  The host-side >= 1 Hz poll through the family/kick window (A44 Fire A) remains rung work.

## 3. Default-off / witness-only proof

- The parameter surface is unchanged: 104 params (build gate EXPECT_PARAMS=104 unchanged,
  modinfo confirms), no parameter added or removed; every functional lever and the
  ap_mlme_sta_vap_info=0/1/2 semantics are untouched.
- Exactly one tree source file changed: h2d_send.c.  hi5622_ap_mlme.c is byte-identical to the A43
  pin (sha 86001600...); h2d_send_logic.*, h2d_frames.*, hi5622_hcc.h and all data_tx/dp files are
  unchanged.  tools/build.sh is unchanged (sha 195222a5...).
- The additions are read-only: inside h2d_status_show the block calls hi5622_fw_ram_read 80 times
  and no write helper (hi5622_fw_ram_write / hi5622_write32 / writel call count = 0); the outlined
  PKTRAM reader h2d_bs_pk_read calls hi5622_reg_read_ca exactly twice (unaligned-safe) and
  range-checks CA 0x01000000..0x011dffff.  A45-guard-disasm.txt lists the compiled immediates for
  the class table (0x1458/0x17), device compare (0x0e28/0x17), log store (0x7c00/0x11), sentinel
  (0x81b4/0x11), payload pool (0x30b0/0x100 + 0x25c), AID row (0x4268/0x106 + mla 0x50) and the
  user-object uid source (+0x18), and the new witness label strings.
- Every section prints a SKIPPED prefix when the window is not programmed/armed or an object cannot
  be resolved; a SKIPPED decider makes the fire INVALID, never a value.
- PAGE_SIZE budget: the A43 h2d_status text was 2,298 B; the new lines add <= ~1,310 B worst case
  (3,608 B < 4,096 B), and the empty-store case adds ~130 B.  scnprintf is bounded regardless.

## 4. Expected fire evidence (round296-a44)

| witness | expected / meaning |
| --- | --- |
| bandstage walkuser | band0/n/devcmp plus the candidate class fields; resolved uid |
| bandstage walkrow uid | the resolved uid's rate row: empty (leading: uid 0) vs live |
| bandstage svi class0+0x3e0 | class/interface object AID: 1 after the 0x0077 landed |
| bandstage svi class0+0x3e2 | the uid the 0x0077 worker wrote |
| bandstage svi aidrow bits | AID row bits[10:0] == 1 when the worker ran |
| bandstage svi 3e4/18c | uapsd 0 / flag byte (body[3] bit0 = 0) |
| logstore state | empty | list | cur | list+cur; with records: log ids naming the failure |
| tx_kick / sched rows | switch_sent=1, notify_sent>=2, handler_runs>=1, submit, state=0x20 |
| rows u0/u1 (A43) | u0 empty, u1 live (pass-1/row evidence, unchanged) |
| sched submit / u1t0 cell | >= 1 and rptr > 0 on PASS-STEP |
| data_tx_status | completed >= 1, eapol tx >= 1, msg1 >= 1 |
| client | EAPOL-Key RX lines; CTRL-EVENT-CONNECTED on PASS-FULL |

## 5. Fire plan (round296-a44; owner-side)

Line: the A43 line exactly (F1b image, round295 lineage) + this witness-only module (params 104) +
ap_mlme_sta_vap_info=2 (the pre-built A43 sub-lever; A44 says pair it with the witness completion -
value 2 changes only the 0x07D1 body[2]/[3] bandwidth parity and keeps six family posts per
association) + h2d_send_budget=8.  One attended cold boot (uptime < 60 s preferred), one module
load, no rmmod; recovery door armed, bench link PASS; keep every A28/A30/A33/A35/A37/A41/A43
gate/verdict block.

RUNG STAGING (fire-script edits, owner-side, NOT done here - A44 section 5):
- the A33 gate must accept AP_MLME_STA_VAP_INFO in {1,2} (currently hard-coded to 1 at
  assoc-final-fire-lineA.sh:31) and the W case list must add round296-a44;
- the UART capture start must be fail-closed and stale-safe: stop any stale capture first, verify
  the new capture file is non-empty and owns the pidfile, fail the wrapper if the capture did not
  start, raise the timeout to >= 600 s, and keep the same pid for the whole run (A44 4.3.4).
  Do not read the functional result of a run whose UART capture did not start.

ENTRY WITNESS (mandatory): A28 valid (client authenticated+associated); switch_sent=1;
notify_sent>=2; handler_runs>=1; cfg_posts % 6 == 0 && cfg_refused == 0; one
"frame post 'ap_mlme_sta_vap_info'" dmesg line (32 B) per association; no SKIPPED decider; no read
fault/page alarm; UART capture non-empty and same-pid throughout.

PASS-STEP: submit >= 1 AND u1t0 rptr > 0 AND data_tx completed >= 1 AND eapol tx >= 1 AND
msg1 >= 1 AND the client shows an EAPOL-Key RX witness.
PASS-FULL: CTRL-EVENT-CONNECTED.
PARTIAL-TX: rptr/completed advance but no client EAPOL-Key RX -> next wall on-air/rate/RX (record,
no retry in the same boot).
FAIL classification (witness deciders):
  (i) resolved uid != 1 (leading 0) AND its rate row empty -> H2R-1-walk-user confirmed; next
      decode = the class->user binding writer (class_obj+0xf8/+0x3e2 and the 0x07D7/0x07D2/
      user_add path), host-only A46 decode, no fire.
  (ii) resolved uid's row nonzero AND the class/band objects valid -> the filler pre-gate differs
      at runtime; next decode = the filler (a)-(d) inputs, using the log-store ids
      (0x1099/0x109d/0x10a3/0x10aa/0x1016/0x105a/0x1077/0x1080) as the pointer.
  (iii) class0+0x3e0 == AID 1 (0x0077 landed) and the walk still fails -> the class-1 path is not
      the only reader; re-read the class selector CA 0x001A6C18+4*band.
  extra: state == 0 -> silent gate skip (different class path); state & 0x4 builder error /
      & 0x8 user object / & 0x2 request pool.
  crash/reset -> the functional result is unreadable; run the A44 section 4.3 A/B arms
      (round296-a44b with ap_mlme_sta_vap_info=0, then a44c with the witnesses off), all with the
      fixed UART capture.
INVALID: any standard A28/A30/A33/A35/A37/A41/A43 gate failure; module pin/sha/params mismatch
  (params must still be 104); entry witness missing; any decisive witness SKIPPED; a run without a
  working UART capture.
STOP: unchanged from A33/A35/A37/A39/A41/A43 (no reload; failed table read-back closes the lane;
  page/mask drift, SError/panic, H2D refusals beyond the liveness stub -> stop; one completion
  poll per load).

## 6. Build / KAT / patch verification

- Build gate UNCHANGED: EXPECT_CC=63, EXPECT_PARAMS=104 (witness-only); tools/build.sh sha
  195222a5...
- Two clean builds: CC=63 warnings=0 errors=0 params=104, vermagic 6.18.60 SMP mod_unload ARMv7
  p2v8, ALL GATES PASS both; module and deploy artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- Host frame/gate harness: re-run unchanged (no h2d message/param change) - 29/29 PASS.
- Patch 0021: 14,501 B, 394 lines, 3 hunks, 1 file, +371/-0 (pure append inside h2d_send.c);
  forward apply on the fresh pre-edit copy reproduces the edited tree; reverse reproduces the
  base; regenerating the diff reproduces the installed patch; git apply --check OK.
- Scope: exactly h2d_send.c changed; hi5622_ap_mlme.c, data_tx/dp files, h2d logic/frames files,
  hi5622_hcc.h and tools/build.sh are byte-identical to the A43 pins; the F1b image / tracked
  firmware / fire scripts untouched.

## 7. Regeneration commands

    # 0. pre-edit copy + base sha (current A43 tree)
    mkdir -p /tmp/a45/snapshot
    cp -p <tree>/h2d_send.c /tmp/a45/snapshot/
    sha256sum /tmp/a45/snapshot/*   # see evidence/A45-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=104 (UNCHANGED)

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a45/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a45/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect f2b8cbe5... / 3e8bb7f7... both times

    # 3. KAT
    OUT=/tmp/a45 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0021 from the pre-edit copy + the edited tree
    cd /tmp/a45
    : > 0021-walk-user-witness.patch
    diff -u --label a/h2d_send.c --label b/h2d_send.c snapshot/h2d_send.c /home/shibbityshwab/stockparity/tree/h2d_send.c >> 0021-walk-user-witness.patch || true
    sha256sum 0021-walk-user-witness.patch   # 3e00e6ec...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A45-patch-verify.txt)

    # 6. read-only / default-off binary check
    #    (see evidence/A45-guard-disasm.txt)

    # 7. host frame/gate harness (device-free regression)
    #    (see evidence/A45-host-frames.log)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the A43 zeros are the good state; pass 1 is structurally dead (all valid bytes 0) and pass 2 needs only FUN_000EE49C != 0 | [V] | A44 section 3 raw decode + the A43 captures; refuted by a nonzero valid byte in a re-read |
| user 1 class-0 row is live (0x189/0x20c) and user 0 row is empty | [V] | A44 double capture (crashed + valid re-fire), rows u1/u0 in the A43 witness pack |
| the filler sets req+0x22 before its late checks, so a resolved user 1 would have submitted | [V] | A44 raw CA 0xEE4D4/FUN_000EE4D4 decode |
| the 0x0077 worker writes the class/interface object selected by hdr[3]=vap_id, not the band object | [V] | A44 2.1 (config handler CA 0x43D58 -> FUN_000FE578, worker CA 0x83E70); A43 misaddressed witness withdrawn |
| the walk resolves a user whose row is empty (leading user 0) | [I, high confidence] | inferred from submit=0 + live u1 row; the new walkuser/walkrow row is the direct decider |
| params stay 104 and every functional lever is untouched | [V] | build gate unchanged, modinfo 104, only h2d_send.c changed, ap_mlme sha unchanged, identical two-build artifacts |
| the new witness blocks are read-only | [V] | source + disassembly (80 fw-RAM reads, 2 PKTRAM reads, 0 write helpers, no write call sites) |
| the resolved-uid rule (type!=1 -> class+0xF8/node +0x10, type==1 -> +0x3E2) is the walk's FUN_001028F4 | [I] | A44 section 3 decode; the fire can re-derive from the printed chain if the branch differs |
| the log-store dump can show the in-window failure ids | [I] | A14 12 layout is code-verified; the store is a streaming transport (A43 read it empty), so it is additional evidence only |
| the 0x0077 effect (class0+0x3e0 == AID) will be measurable | [U] before this fire | the corrected svi row measures it; a SKIPPED decider is INVALID |
| the pass-2 success / submit >= 1 / 4-way completion | [U] | exactly what round296-a44 measures |
| no on-air capture | [U] limit | PASS-STEP relies on the client EAPOL-Key RX witness |

## 9. Risks (A44 section 5/6 + patch-specific)

1. The resolved-uid rule is decoded, not executed: if FUN_001028F4 takes a different branch the
   printed uid can differ.  The chain fields are printed so the fire can re-derive it, and a wrong
   uid shows up as a row/object mismatch rather than a silent pass.
2. The log store is a streaming transport (A14 12/12.9); a flushed chunk is gone and the dump can
   be legitimately empty (A43 saw head=tail=sentinel, cur=0).  It supplements, never replaces,
   the witness deciders; the host-side >= 1 Hz poll remains the A44 rung recommendation.
3. The rung must accept AP_MLME_STA_VAP_INFO=2 (A33 gate hard-coded to 1) and must make the UART
   capture fail-closed, stale-safe and >= 600 s (A44 4.3.4).  This patch does not edit fire scripts.
4. The 0x07D5 HE/VHT/HT handle blocks remain zero (proven host gap); only the 0x07D1 bw parity
   sub-lever (svi=2) is exercised.  If the witnesses point at the filler pre-gate, the next decode
   is those blocks from the assoc IEs, not another H2D message hunt.
5. A SKIPPED witness makes the fire INVALID - capture h2d_status early (family window) and after
   the client window so the log-store state is sampled at more than one point.
6. No on-air capture: PASS-STEP uses the client own EAPOL-Key RX witness.

## 10. Evidence map

* evidence/A45-build-gates.txt, A45-build1-gates.out, A45-build2-gates.out - the two clean builds
  (params=104, build gate unchanged)
* evidence/A45-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A45-build1.log, A45-build2.log - raw build logs
* evidence/A45-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A45-host-frames.log - the device-free harness regression run (29/29)
* evidence/A45-patch-verify.txt - patch stats, base/edited shas, forward/reverse/regenerate,
  git apply, hunk map, witness-only scope
* evidence/A45-guard-disasm.txt - read-only call counts, compiled immediates for every corrected
  address, witness strings, PAGE_SIZE budget
* evidence/A45-readout.txt - the A44 framing, the three P0 witness blocks with provenance, the
  log-store layout, expected fire evidence and the fire plan with the (i)/(ii)/(iii) FAIL
  classification
* evidence/A45-pins.txt - all pins, witness format, risks
* local (gitignored): build/linux-kbuild/a45/
* A44 is the decode this implements; A25/A28/A30/A32/A34/A37/A39/A41/A43 were not edited.
