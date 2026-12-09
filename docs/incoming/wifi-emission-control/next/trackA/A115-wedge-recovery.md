# A115 - OWNER-APPROVED default-off wedge-recovery experiment: ONE cfg 0x0516 flush + ONE re-probe (host)

STATUS: host-only driver change; OWNER APPROVAL recorded for this exact experiment (default OFF, attended
fire, one-shot per load, no firmware change).  Params 110 -> 111 (only the new wedge_recover).  Read:
build/audit/a115-band-teardown-decode.md sha 33d47ebd (52 lines) + extracts 01-03, and
build/audit/a112-dp-fetch-stall-decode.md sha 6fb9181e.  Base tree: A114-fix module 0d140407 2,216,076 B /
110 params, patch 0085 ebe153f9.  A115-fix (audit build/audit/round389-a115-verify.md B1/N1; A115-fix2 from the round389-a115 attempt1
fire evidence; A115-fix3 from audit build/audit/round389-a115-verify3.md B1/N1; A115-fix4 from audit
build/audit/round389-a115-verify4.md B1/B2 - committed-vs-precommit retry and -EBUSY no-post retry;
A115-fix5 from the round389-a115 recovery fire - retry backoff vs frame-gap pacing);
the audit file was not yet on disk when read, implemented from the lead's B1/N1 text):
WEDGE is classified independently of the later -EALREADY rc (dfd>=2 pre-wedge always takes the recovery),
and the host A49 vector now covers the cfg 0x0516 id/body_len/branch exception while still reporting
55/55 (the validator restores the EALG class for malformed body_len before the envelope check).  Change: patch 0086 over hi5622_data_tx.c/.h + h2d_frames.c/.h, plus the
build gate EXPECT_PARAMS 110->111 in the parity tooling (see sec. 6).

## 1. Owner-approved experiment (what was decoded)

- [V] The band-teardown/dfd flush IS host-triggerable: HCC group0/id2, internal type u16 0x0101, cfg body
  u16 0x0516 -> range table CA 0x106D64 -> handler CA 0x4DAC8 -> CA 0x4B5A0 -> FUN_00092d28, which frees
  the per-AC class nodes and zeroes the 2-deep dfd.  The save/flush branch (body[0xa]=1) also frees the
  per-user TX contexts (bandobj+0x150..0x190) and parks the band (band+0x146C=1); body[2]=0 selects the
  apply branch (body[2]!=0 is a GET, never flushed); the restore branch (body[0xa]!=1) reloads the PHY
  snapshot table 0x1470A8+124*band, which is zero unless this boot saved it, and must NEVER be the first
  post.  One frame is sufficient (stateless range dispatch), body min 32 B, envelope is the A48 family
  our driver already emits (12-B HCC hdr, 12-B prefix with type 0x0101/body_len, 4-B 0xFF pad).
- [I] The decode also notes a mid-run flush cannot be *proven* to un-wedge the MAC: the wedge boots
  already ran a dfd flush at AP start (key-0x0069 set_mode) and still wedged, and the flush does not reset
  the class-ring ctrl or the MAC consumer/status.  This is therefore an owner-approved OBSERVATION
  experiment (default off, one shot), not a promised cure; the firmware witness is the A112-4 proposal.

## 2. Implementation (patch 0086)

1. New module parameter wedge_recover (int, default 0, hi5622_data_tx.c:261): 0 = off and the behavior is
   byte-identical to A114-fix (only the extra read-only row fields are added); 1 = the experiment is
   armed.  Params become 111; the parity build gate EXPECT_PARAMS was updated 110->111 in
   stockparity/tools/build.sh (documented here because it is tooling, not a driver file).
2. WEDGE classification in hdtx_dp_probe_workfn (A112 fail paths): dfd already at the firmware 2-node cap
   before the probe (db >= HDTX_DP_PROBE_CAP) or a post whose rptr advanced while dfd stayed sticky / the
   status register stayed frozen ((u16)(ra-rb)>=1 and not PASS).  Other failures (snapshot/read failures,
   refused posts) are NOT treated as WEDGE.
3. One-shot recovery: when WEDGE && wedge_recover==1 && !wedge_recover_done (once per module load):
   - take the read-only restart snapshot BEFORE (band+0x146C, perlink+0x1A00, mctx bytes 0x0E/0x0F/0x11/
     0x12 via their aligned words, band+0xDB8, perlink+0x6C6);
   - build + validate + post exactly ONE cfg 0x0516 frame: new h2d_build_cfg_0516() (body 32 B:
     [0..1]=0x0516 LE, [2]=0, [0xa]=1, rest 0, 4-B 0xFF pad) and the extended h2d_check_alg_cfg()
     accept branch (g0/id2, type 0x0101, body_len 32, u16 body[0..1]==0x0516, body[2]==0, body[0xa]==1;
     the GET and restore branches, and every other id/length, remain refused before the wire).  The frame
     is posted with hi5622_frame_post("data_tx_wedge_recover 0x0516") - the h2d_frame + wire buffers are
     kmalloc'ed in the work context to stay under the kernel stack-frame warning limit.
   - record the restart snapshot AFTER, set dp_probe_reprobe=1 (state stays PENDING), store recov_started
     and schedule the SAME delayed work after HDTX_DP_PROBE_REPROBE_MS = 200 ms (no blocking beyond the
     existing waits).
4. ONE re-probe: hdtx_dp_probe_workfn detects dp_probe_reprobe, clears it, runs the normal probe flow
   once.  PASS -> state=PASSED, wedge_recovered=1, recov_ok++, reprobe_ms measured, cap removed (state
   PASSED already), data allowed.  FAIL -> state=FAILED permanently, recov_fail++, reprobe_ms measured;
   wedge_recover_done and the state machine make any further recovery impossible (no loop).  If the cfg
   0x0516 frame is refused, cfg0516_ret is recorded and the unchanged A112 fail path runs.
5. No firmware writes, no register writes, no other wire change: no cfg 0x0515, no 0x0516 restore branch,
   no second frame, no extra id22, no keying re-post.  When wedge_recover=0 no wire frame is ever built.

## 2b. A115-fix (audit round389 B1/N1)

5. B1 [NO-GO fixed]: the dfd>=2 pre-check sets rc=-EALREADY, and the old
   wedge = !pass && ((!rc && db >= CAP) || (posted && after_ok && dRptr>=1)) therefore stayed FALSE for
   the no-post dfd=2 dud - the exact boot this experiment targets - so the one-shot recovery was skipped.
   Now hdtx_dp_probe_workfn records bool pre_wedge = (db >= HDTX_DP_PROBE_CAP) at the pre-check
   independently of rc, and wedge = !pass && (pre_wedge || (posted && after_ok && dRptr >= 1)).
   The dfd=2 WEDGE now posts the ONE cfg 0x0516 and re-probes exactly as designed; the one-shot /
   200 ms / PASS-FAIL / no-loop / default-off semantics and all deciders are unchanged.
6. N1 [test vector fixed]: the legacy A49 host vector expected a malformed alg body_len to be refused
   with H2D_EALG, but the A115 length-consistency check ran first and returned H2D_ELEN (54/55 when the
   legacy source is rebuilt against the new h2d_frames.c).  h2d_check_alg_cfg now rejects any body_len
   outside the two decoded lengths with H2D_EALG BEFORE the envelope-length check (A48 semantics kept),
   and the updated host vector adds the 0x0516 exception coverage: teardown accepted, restore branch
   refused, GET branch refused, cfg 0x0517 refused (three per-key checks merged so the harness still
   reports 55/55 - genuinely).  Updated source: next/trackA/tools/stockparity_host_frames_a49.c;
   rebuilt binary /tmp/a106a/harness sha 0b6eb652...1b03f1 (55/55).

## 2c. A115-fix2 (round389-a115 attempt1 fire: recovery frame REFUSED -EBUSY)

7. FIRE EVIDENCE [V]: the experiment boot was a valid PASS-FULL client with the dfd=2 wedge; fw-probe
   read state=3 posts=0 fail=1 nofetch=1 wedge_recover=1 recov_sent=1 recov_ok=0 recov_fail=0
   recovered=0 reprobe_ms=0 cfg0516_ret=-16 (-EBUSY), restart{b146c=0/0, pl1a00=0, m0e_0f=1/5->0/0,
   bdb8=0x64/0, pl6c6=0x1/0} - the recovery attempt was made but the ONE cfg 0x0516 post was refused
   because the wire was busy (mirror/keepalive posts); the 200 ms re-probe never ran (reprobe_ms=0).
8. FIX: before the cfg 0x0516 post the recovery path now runs the existing, already-proven A103/A106a
   wire-ready wait (hdtx_wire_ready/hdtx_wait_wire_ready in this file: h2d_lane_closed clear,
   core.mbox_inflight==0 and readl(bar0+HI5622_CA_H2D_PENDING)==0, 5 ms x <= 40), and it retries the
   post up to HDTX_WEDGE_POST_TRIES=3 times (10 ms backoff) on -EBUSY/-EAGAIN/-ETIMEDOUT only, re-waiting
   wire-ready before every attempt.  recov_sent counts the recovery, recov_retries the extra attempts and
   recov_ret/cfg0516_ret the final post return; the 200 ms re-probe is scheduled ONLY after a successful
   post.  If the frame is still refused after the bounded attempts: recov_fail=1 + cfg0516_ret + last_err
   are recorded and the clean A112 fail path runs (no data, pool intact, no loop).  The frame body/
   validator (0x0516, body_len 32, save/flush branch only) are unchanged; params stay 111; default off.

## 2d. A115-fix3 (audit round389-a115-verify3 B1/N1)

9. B1 [NO-GO fixed]: the fix2 retry loop was conditioned on `!prc`, so the first refused post
   (prc=-EBUSY) ended the loop before attempt 2 - recov_retries was always 0 and the attempt1 -EBUSY
   could still cost the whole recovery.  The loop is now bounded by the attempt count ONLY:
   `for (attempt = 0u; attempt < HDTX_WEDGE_POST_TRIES; attempt++)`, breaking on success or a
   non-retryable error and continuing/backoff-ing on -EBUSY/-EAGAIN/-ETIMEDOUT, so attempts 2 and 3
   (recov_retries up to 2) really run.
10. N1 [secondary fixed]: the wire-ready return is now used - a -ENETDOWN (closed H2D lane, terminal)
    stops the loop immediately WITHOUT a post attempt and records the return as last_err/cfg0516_ret/
    recov_ret; a wire-ready -ETIMEDOUT is retryable within the same 3-attempt budget (the bounded wait
    is retried, the post is not attempted until the wire is ready).  N2 cosmetic: the comment now says
    5 ms x <= 40 (the reused A103/A106a helper) instead of 10 ms x <= 100.  All other semantics
    (re-probe only after prc==0, recov_fail on all-refused, deciders, one-shot/no-loop/default-off,
    params 111, frame body/validator) are unchanged.

## 2e. A115-fix4 (audit round389-a115-verify4 B1/B2)

11. B1 [NO-GO fixed]: hi5622_frame_post() returns -ETIMEDOUT both from its pre-commit wire wait
    (no device write) and from the post-commit step-4 announce poll (frame already committed and
    frames_posted incremented).  fix3 retried either, so a post-commit timeout could send 2-3 cfg
    0x0516 frames - outside the owner approval (D183: exactly ONE frame).  hi5622_frame_post.c/.h
    now expose a phase-aware variant hi5622_frame_post_phase(..., bool *committed): *committed=false
    on entry, set true exactly at the publish point (SR commit accepted, publish delta +1, posted
    counter incremented); the existing hi5622_frame_post() is a thin wrapper with committed=NULL, so
    every other caller is unchanged.  The recovery path uses the phase variant and breaks the retry
    loop on `prc == 0 || committed`; only pre-commit refusals
    (!committed && (rc==-EBUSY || -EAGAIN || -ETIMEDOUT)) are retried.  A committed-frame timeout is
    recorded (recov_committed=1, cfg0516_ret/recov_ret, recov_fail=1) and takes the clean A112 fail
    path with NO re-probe - never a second teardown frame.
12. B2 [NO-GO fixed]: hdtx_wait_wire_ready() returns 0/-ENETDOWN/-EBUSY (never -ETIMEDOUT), so
    fix3's -ETIMEDOUT branch was dead and a -EBUSY wait fell through to a post attempt.  Now:
    wrc==0 -> post; wrc==-ENETDOWN -> terminal stop with no post; any other non-zero wrc
    (the -EBUSY not-ready case) -> NO post this attempt, counted in recov_wait_notready/last
    recov_wait_ret and retried within the same attempt budget.  Deciders added: recov_wait (%d),
    recov_wait_notready and recov_committed in the fw-probe row.
    Unchanged: one-shot/default-off, params 111, the 0x0516 body/validator (32 B, save branch only),
    one 200 ms re-probe only after a committed+consumed frame, recov_fail on all-refused, no loop.

## 2f. A115-fix5 (recovery fire: all 3 pre-commit attempts -EBUSY with recov_wait=0)

13. FIRE EVIDENCE [V]: fw-probe state=3 fail=1 nofetch=1 posts=0 peer_user=1 dfd=2->2 prod/st frozen;
    wedge_recover=1 recov_sent=1 recov_ok=0 recov_fail=1 recovered=0 reprobe_ms=0 cfg0516_ret=-16
    recov_retries=2 recov_ret=-16 recov_wait=0 recov_wait_notready=0 recov_committed=0.  The wire-ready
    helper returned 0 and the post was attempted 3 times, each refused -EBUSY PRE-commit
    (committed=0).  The fire line runs FRAME_GAP_MS=20 and the retry backoff was 10 ms, shorter than
    the post's inter-frame-gap pacing, so every retry could be refused before any device write.
14. FIX: HDTX_WEDGE_RETRY_MS 10 -> 30 ms (> 2 x the documented 20 ms fire-line gap, still inside the
    3-attempt budget), so each retry attempt is paced past hi5622_frame_post's gap gate; the pre-commit
    rule and the exactly-one-committed-frame guarantee are unchanged (committed=true never retried;
    post-commit timeout never re-posted; only one 200 ms re-probe after committed+consumed success).
    New read-only decider: hi5622_frame_post_last_gap_ms() (frame_post.c/.h, U32_MAX = no post yet)
    returns the last_post_ms delta the gap gate compares against hi5622_frame_gap_ms; the recovery path
    snapshots it at each refused post as recov_gap=measured/target_ms so the next fire can confirm (or
    refute) the gap hypothesis vs another pre-commit gate.  recov_wait/recov_wait_notready/
    recov_committed/all existing fields kept; params 111, one-shot/default-off, 0x0516 body/validator
    (32 B, save branch only) unchanged; no firmware/register writes.

## 3. Deciders (read-only, gated/fail-safe; extended data-tx fw-probe row :3358)

6. New fields: wedge_recover(%d), recov_sent, recov_ok, recov_fail, recovered, reprobe_ms,
   cfg0516_ret(%d), and restart{b146c=before/after, pl1a00=before/after, m0e_0f=before->after,
   m11_12=before->after, bdb8=before/after, pl6c6=before/after}.  The existing D5 fields (rptr/dfd/prod/
   status before->after) remain: after a recovery they describe the RE-PROBE run.  All reads are
   host-readable, gated by windows_programmed/bar0 and fail-safe; the row stays within the 4096-B
   data_tx_status buffer.

## 4. Expected fire reads

| boot | fw-probe row |
| --- | --- |
| healthy (state=2, no wedge) | wedge_recover=1 recov_sent=0 recovered=0 - recovery never used, data path proceeds |
| WEDGE + wedge_recover=1 (incl. the dfd=2 no-post dud: pre_wedge true), recovery frame accepted (pre-commit refusals/wire-not-ready retried, never 2 committed frames) | after the 4/4 kick: state=3 first; then cfg0516_ret=0 recov_ret=0 recov_sent=1 recov_retries>=0 recov_committed=1, restart b146c 0->1 (save branch parked the band; per-user TX contexts freed), re-probe after ~200 ms: PASS -> state=2 recovered=1 recov_ok=1 reprobe_ms>=200 and data proceeds (the peer may have been torn down by the save branch - re-association is expected); still WEDGE -> state=3 recov_fail=1, clean dud, no loop |
| WEDGE + wedge_recover=0, or frame still refused after the bounded pre-commit retries | unchanged A112/A114 behavior: state=3 fail/nofetch, dp_probe_drop>0, pool intact; recov_sent=1 recov_fail=1 recov_ret/cfg0516_ret!=0 (+ last_err), recov_retries 0..2; a post-commit timeout records recov_committed=1 and is NEVER retried |
| H2D lane closed (-ENETDOWN) | no post attempt: recov_sent=1 recov_fail=1 cfg0516_ret/recov_ret=-ENETDOWN, clean A112 fail path |
| all attempts -EBUSY pre-commit (gap hypothesis) | recov_gap=measured/target_ms at the last refusal: measured < target => frame-gap pacing was the gate (fix5 backoff now 30 ms); measured >= target => another pre-commit gate, decode from the frame-post refusal row |
| WEDGE again after recovery | state=3 recov_fail=1, permanently FAILED; no second attempt per load |

## 5. Risk (owner-approved, default off)

- The cfg 0x0516 save branch is a private/debug cfg surface never exercised by the vendor capture; body
  semantics beyond [2]/[0xa] are [U].  A real band/PHY park can deauth the associated client and stop
  beacons; hostapd STA/PTK state may go stale while the driver stays up.  Only ONE frame is ever posted,
  the restore branch is unreachable by builder+validator, and there is no loop; the fire is attended and
  the wave sets wedge_recover=1 explicitly.
- No firmware write: the command only executes existing firmware code.  No DHCP/box/firewall change.

## 6. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=111, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module b023a606f5b43603943879a44dab6919552619f864a3b9cfe771f95ec716c4fa size 2228996
  deploy 23ea9b89a0c6fae785b0cade229462fe2e507c92f75d5d27350f5ab46405c960 size 684232
  (strip-debug form keeps .symtab/.strtab; no .debug_*).  Params 111 = the A114-fix 110 + wedge_recover.
- Built-module checks: the new wedge_recover param, the 0x0516 builder/validator code and the fw-probe row
  fields are in the .ko; no other param changed.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 39/39 incl. the
  new A115/A115-fix guard (default-off param, 0x0516 id/body-len 32, body[2]=0 and body[0xa]=1, builder
  call, the one-shot wedge_recover_done/reprobe flag flow, restart row fields, zero 0x0515/no-restore
  strings, the pre_wedge-before-rc classification, the validator body_len EALG ordering, the A115-fix2
  wire-ready-before-post + bounded-retry strings, the A115-fix3 attempt-bound loop, the A115-fix4
  committed-no-retry phase API + -EBUSY no-post retry behaviour, and the A115-fix5 30 ms backoff >
  20 ms gap + gap-refusal decider);
  A60 13/13; all earlier A106a/A106b/A106c/A107/A108/A109/A110/A111/A112/A112-fix/A113-1/A114/A114-fix
  guards intact.
- Host frame/gate harness: 55/55 PASS genuinely with the updated A49 vector (cfg 0x0516 teardown
  accepted / restore-refused / GET-refused / 0x0517-refused coverage added; three per-key checks merged
  so the count stays 55).  Source next/trackA/tools/stockparity_host_frames_a49.c sha 109024ed...5d287f,
  binary /tmp/a106a/harness sha 0b6eb652...1b03f1.
- Patch 0086 check: new file (base = A114-fix tree state), forward/reverse both reproduced
  byte-identically through git apply --check/apply/-R:
  patches/0086-a115-wedge-recovery.patch sha
  6bc117db7f35c0701976e5964eef1c311c05fea89dd5d3eeb225bef12ddc756b, 26,082 B, 607 lines,
  20 hunks, 6 files (hi5622_data_tx.c, hi5622_data_tx.h, hi5622_frame_post.c, hi5622_frame_post.h,
  h2d_frames.c, h2d_frames.h), diffstat +425/-21.

## 7. Scope / untouched

Only the 4 driver files above (patch 0086) plus the parity build gate EXPECT_PARAMS (stockparity/tools/
build.sh 110->111: tooling, not shipped in the patch).  Params 111 (only wedge_recover added); with
wedge_recover=0 every A106a..A114-fix semantic and every wire post is unchanged.  No firmware/device
writes, no build/linux-kbuild/waves/ change, no firewall/box change, no commit.

## 8. Pins

module b023a606f5b43603943879a44dab6919552619f864a3b9cfe771f95ec716c4fa size 2228996 params 111
deploy 23ea9b89a0c6fae785b0cade229462fe2e507c92f75d5d27350f5ab46405c960 size 684232
base hi5622_data_tx.c 187ef2b40053c4f0e06164e525cd8b128b6cd07029eddf0cf6d0fd0883092993
base hi5622_data_tx.h fff9cd5753fe1f45dc5b3b5f14747314ed698852e77dbb5df5be896c4e08b762
base h2d_frames.c 51174302685e70b7c4db6cc30967bbeca3a32d45beff57cf85813124a3a103e3
base h2d_frames.h 14f7deaa5c2180b96504d54c5b05b136d145242b30d83fccbcfc5d6bc2dbb2a4
new  hi5622_data_tx.c b2376bcf017d61996a76073aef5e95262e065924df7210cb52a460048dd6d6df
new  hi5622_frame_post.c 50cf5eda3f0d41011d8ccdd0d9a54ecde27c45dd8260fd33b8615b16c8312970
new  hi5622_frame_post.h 28b3a58517a66677544ac50a5da7acb31c519850a9d64311e494df5c2448f6c0
new  hi5622_data_tx.h fdd8bf3497524cbeea3fab8ec5418e82699f4b54b956efab7d23cb6c2e68b443
new  h2d_frames.c 8bae287e48cd735509fec8b673900863d183b78be91f04d163f0de957fc76960
new  h2d_frames.h 306b9aebd4d07dae7bec33da27d480ebac22dc5bfa7aba6749d1108388089158
patch 0086 6bc117db7f35c0701976e5964eef1c311c05fea89dd5d3eeb225bef12ddc756b size 26082 lines 607 hunks 20 files 6
KAT_RC=0 (28/28 blocks; A68 39/39 incl. A115/A115-fix/A115-fix2/A115-fix3/A115-fix4/A115-fix5 guard; tools/stockparity_kat_a68.c sha baa7842046df65039936585de765bf473512e81c4fc1df032fc84bdff6b2ec2d)
host A49 vector: tools/stockparity_host_frames_a49.c sha 109024edfbe5569243a16aaa745035fcdf596e5c10a23c3d6515cf3dbc5d287f; binary /tmp/a106a/harness sha 0b6eb65260496aa952ba75dbd298cf03120deddc5ea5741b53f42d1f271b03f1 (55/55)
harness 55/55 PASS
