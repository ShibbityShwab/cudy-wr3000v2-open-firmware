# A112 - witness-gated DP enable (one 64-B probe), firmware 2-node in-flight cap, D5/D2b/D4b deciders (host)

STATUS: host-only; params 110; no new module param; no firmware/device writes; no register writes; no extra
id22 beyond the per-post cadence; no txq_addr_sync re-send; no keying re-post.  Read:
build/audit/a112-dp-fetch-stall-decode.md sha 6fb9181e (66 lines + extracts 01-03; verdict: the DP fetch
engine is NOT internally stalled - it is flow-controlled by a 2-node per-AC class-ring in-flight cap
(u8[band+0xDFD+0x14*AC] < 2 in the TXQ assembler CA 0xEF2A8); in wedge boots the MAC/HW consumer never
processes the first DP-data-class nodes, dfd sticks at 2, rptr freezes; no host notify/register kick
restarts it).  Base tree: A111 module 20be382a 2,202,536 B / 110 params, patch 0082 a3c58ddf.  Change:
patch 0083 over hi5622_data_tx.c (+ small hook in hi5622_ap_mlme.c and the public prototype in
hi5622_data_tx.h).  A112-fix (audit build/audit/round386-a112-verify.md sha b42edf63, NO-GO B1/B2 + N2):
the probe PASS decision is now fail-closed (explicit after_snapshot_ok + after values initialized to the
before values) and the probe frame is always unprotected; everything else is unchanged.

## 1. Decode verdict this patch implements

- [V] The wedge is back-pressure from the firmware 2-node per-AC class-ring cap, not a fetch bug: in the
  wedge boot dfd(AC0)=2, MSDU cell rptr frozen at 2/12, class-ring producer 0x8001 vs status 0x0003
  (drained=0), node +0x33 nibble 0x0 and +0x28/+0x2C zero = the MAC never processed the node.
- [V] Healthy boots show status==doorbell==producer (drained=1), node +0x33 nibble 0x7, +0x28/+0x2C set,
  rptr==wptr, and the ping/air success.
- [V] No host-side post-publish action is missing (no register/notify/ring write restarts the MAC
  consumer; the only dfd reset is a full band/VAP teardown or MAC re-init).  Therefore A112 = AVOID and
  DETECT: prove the DP lane with ONE minimal probe before any user-data burst, and while unproven cap
  host DP in-flight at the firmware's own 2-node bound so the 16-slot pool can never fill/quarantine.

## 2. The probe state machine (hi5622_data_tx.c)

1. State: dp_probe_state = NA (0, not armed) / PENDING (1) / PASSED (2) / FAILED (3); one-shot per
   load/association.  Fields for D5 (rptr/dfd/prod/status before+after, elapsed, counters) live in
   struct hi5622_data_tx (:333-346).
2. Hook (documented choice): hi5622_ap_mlme_authorized_republish() calls
   hi5622_data_tx_dp_probe_kick(c->ctx, mac, aid) at the AUTHORIZED edge (hi5622_ap_mlme.c:834), before
   the hap lock; the kick records the station MAC/AID, sets PENDING and schedules the probe work after
   HDTX_DP_PROBE_DELAY_MS = 300 ms (after the 4-way has settled, before the A53/A96 traffic burst).
   This is a small hook in the existing AP-MLME peer path; no new frame family and no wire-content
   change.  A second AUTHORIZED call is a no-op (state != NA) and data_tx_user=0 boots never arm it.
3. Probe work (hdtx_dp_probe_workfn :1778):
   - if no peer bound/snapshot invalid -> FAILED (no post); AP-down/peer_set(0) cancels the work and
     returns the state to NA so the next AP start can probe once.
   - waits <= 100 ms for dfd == 0; dfd >= HDTX_DP_PROBE_CAP (2) is the WEDGE and fails WITHOUT any post
     (one-post rule: the probe must keep dfd < 2 by itself).
   - then posts EXACTLY ONE 64-B plaintext MSDU on the DP lane uid1/TID0 through the normal publish path
     (hdtx_send with the internal probe marker diagnostic == 2: normal slot alloc, hi5622_dp_tx_data_post_user,
     TXQ publish and the normal per-post g0/id22 notify; the class-5 mirror enqueue is skipped for the
     probe only).  Frame = 14-B Ethernet header (DA = the AUTHORIZED client MAC, SA = AP) + 50 zero bytes,
     ethertype 0x0800, never protected/CCMP'd.
   - polls read-only <= 100 ms (10 x 10 ms) on the exact decoded cells: u1t0 MSDU cell rptr
     (reg_read_ca 0x010608B8), AC0 dfd (fw(band+0xDFC)>>8, band resolved through slot0+base -> mctx ->
     mctx+0x4B8), class-ring producer (fw(ctrl+8) high u16, ctrl = perlink+0x410) and the class-ring
     status register (reg_read_ca(fw(ctrl+0x14))).
   - PASS = rptr advanced by >=1 AND dfd == 0 AND status == producer -> state PASSED, dp_probe_pass++,
     dev_info.  Any other outcome -> state FAILED, dp_probe_fail++ (dp_probe_nofetch++ when the post could
     not even be committed), dev_warn -> the boot is marked invalid for DP data.
4. Counters: dp_probe_posts/pass/fail/nofetch, dp_probe_cap_drop (pending cap), dp_probe_drop (data posts
   dropped after FAILED), dp_probe_ms and the before/after witness values.

## 2b. A112-fix (audit round386 B1/B2/N2)

10. B1 [NO-GO fixed]: hdtx_dp_probe_workfn() used ra/da/pa/sa = 0 and updated them only on a
    SUCCESSFUL after snapshot, so an all-failed after-poll could evaluate the final condition on
    defaults ((u16)(0-rb) >= 1 with rb != 0 and da==0/sa==pa trivially true) and declare PASS without a
    proven fetch.  Now the after values are initialized to the before values right before the post
    (ra=rb, da=db, pa=pb, sa=sb), a successful after snapshot updates them and sets
    after_ok = true, and PASS requires `posted && after_ok && (u16)(ra-rb) >= 1 && da == 0 && sa == pa`.
    An all-failed after poll leaves after == before, after_ok false -> FAILED (nofetch/fail counters).
11. B2 [NO-GO fixed]: on the dfd>=2 wedge/no-post path (and any failed read) the fw-probe after-columns
    now print the frozen before values (dfd 2->2, status unchanged, dRptr 0), not 2->0/0->0.
12. N2: the probe frame is NEVER protected regardless of the data_tx_protect module setting - in
    hdtx_send the probe (diagnostic == 2) forces dec.protect = 0 before the builder, so the descriptor
    and the publish are plaintext by construction (not by fire-line luck).

## 3. The in-flight cap (hi5622_data_tx.c, hdtx_send :1432-1451)

5. While state != PASSED and the user-keyed lane is on: state FAILED drops every non-probe DP post early
   with dp_probe_drop++ (the boot's MAC cannot transmit DP data; no slot is consumed, no quarantine
   ratchet); state PENDING/NA caps host DP in-flight at HDTX_DP_PROBE_CAP = 2 (the firmware per-AC
   class-ring bound) with dp_probe_cap_drop++.  The probe post itself (diagnostic == 2) is exempt.
6. Once the probe PASSES the cap is removed and all existing DP/TXQ/publish semantics are unchanged
   (same builders, ring publishes, notify cadence, mirror for real frames; params 110).

## 4. Deciders (read-only; all gated by windows_programmed/bar0 and fail-safe)

7. data-tx fw-probe (D5, :3124): state posts pass fail nofetch cap_drop drop ms peer_user
   rptr->rptr dRptr dfd->dfd prod->prod st->st.
8. data-tx fw-push2 (D2b, :3115): band scheduler bytes en=[0xDF0], cnt=[0xDF1], band[0x12]; per-AC
   AC0..3 dfd + list head/tail; and the u0t0 MSDU cell at CA 0x01060850 as the control lane.
9. data-tx fw-node2 (D4b, :3109): walks the SECOND AC0 list node (head->+0x00 next pointer, PKTRAM or
   fw-RAM address kind) with +0x00/+0x04/+0x0C/+0x20/+0x28/+0x2C/+0x30->+0x33 nibble/+0x34/+0x36/
   +0x38->+0x3A/+0x5C/+0x62/+0xE8.  Existing fw-submit/fw-push/fw-node rows are unchanged.
   The dedicated 4096-B data_tx_status buffer holds the rows (read a28/data_tx_status.txt; the
   cfg80211_status embedding may truncate the tail as before).

## 5. Expected next-fire signatures

PASS boot: fw-probe state=2 pass=1 fail=0 nofetch=0 (a VALID after snapshot set after_ok); rptr x->x+1,
dfd 0->0, status==prod after; probe never protected; fw-push2
AC0123 healthy; then the A53/A96 data burst proceeds and the ping/air path is unchanged from A111.
WEDGE boot: fw-probe state=3 fail=1 (or nofetch=1, posts=0), after == before (rptr unchanged,
dfd 2->2, status frozen, dRptr 0), never a PASS on unproven defaults;
dp_probe_drop > 0 for user data and dp_probe_posts <= 1; no 16-slot pool fill/quarantine (pool stays
intact, quarantined <=1 from the single probe slot); device stays quiet for data -> fast, clean dud
classification and repeatability measurement.  If the probe keeps failing on re-runs, the wedge is
boot-dependent MAC-side (A110/A111 open candidate: per-user TX context/key/BA/rate or HW descriptor
content) and the next lever is the firmware-patch proposal in A112-4 (host-readable push/reap counters
+ node +0x33 status nibble), not a host kick.

## 6. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module c8c4e074d0e78d035bb95d32649edff587f02e62931f9d4c5c3d7fffe97beddb size 2215128
  deploy eec9f57a24c9ed77c1dafd2d32f7890b21575e9746a6a89389e7ff35c0fb3e09 size 679308
  (strip-debug form keeps .symtab/.strtab; no .debug_*).
- Built-module checks: the fw-probe/fw-push2/fw-node2 format strings and the DP-probe messages are in the
  .ko; 110 params, no new param; hi5622_data_tx_dp_probe_kick symbol present.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 36/36 incl. the
  new A112/A112-fix guard (probe/cap defines, diagnostic==2, one-post call count, dfd>=cap wedge
  pre-check, PASSED/FAILED transitions, cap/drop counters, fw-probe/fw-push2/fw-node2 rows, kick
  prototype + AP-MLME hook, after_snapshot_ok + initialized after values, forced probe protect=0, and
  the preserved A60 mirror gate string).  A106a/A106c/B1/A106c-ii/A107/A108/A109/A110/A111
  guards intact (A60 13/13).
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0083 check: new file (base = A111 tree state), forward/reverse both reproduced byte-identically
  through git apply --check/apply/-R:
  patches/0083-a112-dp-fetch-gate.patch sha
  43820e739dcbf73b37d60cfd19ac7f2127ecdccb89886e27a10788da73a92e3c, 20,090 B, 488 lines,
  15 hunks, 3 files (hi5622_data_tx.c, hi5622_data_tx.h, hi5622_ap_mlme.c), diffstat +369/-2.

## 7. Scope / untouched

No new module parameter (110), no firmware/device writes, no register writes to 0x40044064/0x4004C024/
0x004164CC or firmware RAM, no extra id22 beyond the normal per-post cadence, no txq_addr_sync re-send,
no keying re-post, no pre-CCMP/Protected-bit on the probe payload, no other lane/param change.  Files:
hi5622_data_tx.c, hi5622_data_tx.h (kick prototype) and hi5622_ap_mlme.c (AUTHORIZED hook) only.
KAT test source tools/stockparity_kat_a68.c gained the A112 guard; evidence pin in evidence/A112-pins.txt.

## 8. Pins

module c8c4e074d0e78d035bb95d32649edff587f02e62931f9d4c5c3d7fffe97beddb size 2215128 params 110
deploy eec9f57a24c9ed77c1dafd2d32f7890b21575e9746a6a89389e7ff35c0fb3e09 size 679308
base hi5622_data_tx.c 62f112ee13145365740d1c355c05cc3d4e977feeb08113ce5118c3886cf741c1
base hi5622_data_tx.h 3799a5ff8564f701857445fc61dd3be4253ac1c967f52420363e746b3d7f2e83
base hi5622_ap_mlme.c c7d4cb0f0701b8c62f09994d1d8244eef1aab4c830471fb7ba0896373fc572b8
new  hi5622_data_tx.c fca5f523d41db8631ae5cbd8fc7f3a8e1340d1f6407753611523b60e9d038cb5
new  hi5622_data_tx.h fff9cd5753fe1f45dc5b3b5f14747314ed698852e77dbb5df5be896c4e08b762
new  hi5622_ap_mlme.c 70574a994d7555fae018422cd964cd0ba2fba51d1c5bd4795db115f4bf276f1f
patch 0083 43820e739dcbf73b37d60cfd19ac7f2127ecdccb89886e27a10788da73a92e3c size 20090 lines 488 hunks 15 files 3
KAT_RC=0 (28/28 blocks; A68 36/36 incl. A112+A112-fix guard; tools/stockparity_kat_a68.c sha 48cc8f59b8ad7fc1de32a3494ee78080a7ef6f115a09fd1fdac09f2819c092b0)
harness 55/55 PASS
