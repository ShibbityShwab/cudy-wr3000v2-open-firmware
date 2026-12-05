# A35 - the data-class TX completion fix patch: per-STA firmware-user queue key, per-bucket completion accounting, read-only witnesses (all default-off)

STATUS: host-only Phase-A35 deliverable of lane wifi-emission-control, TrackA. It is the
driver-patch lever for the A34 data-class TX completion wall (round290-a33: the data-TX lane
healed and hostapd posted 4 EAPOL-Key msg1 frames, but the device never consumed the
(user 0,TID 0) ring cell - rptr frozen at 0). A34 decoded the parity gap: the vendor queues
every AP unicast data frame on the DESTINATION STATION's firmware user ring/cells and
publishes that user's TXQ block, while the clean-room lane hardcoded user 0/TID 0; the A33
fire created the STA firmware user (AID 1 via user_add g0 id7) but no ring/cell/TXQ block for
user 1 was ever bound. One new module parameter, default 0: **data_tx_user** - at 1, unicast
data to a known station is posted on that station's firmware user through a second, lazily
bound TX MSDU ring set + cells + TXQ block; multicast/unknown peers stay on user 0.  No
firmware change, no new MAC registers, no change to the accepted dp_setup program; the only
new device writes are the user-keyed 12-byte PKTRAM table cells (same table/alias class the
accepted line already writes, read-back verified).  Read-only witnesses added to
data_tx_status / dp_tx_status / dp_rings.  No device contact, no fire, no commit/push;
REPORT/EVIDENCE-INDEX/STATUS/ledger untouched; no fire script edited.

Pins (full detail in evidence/A35-pins.txt):
- module 1,952,416 B sha256 522bcb304079195c6a856f20de3b07b3be397f8a40acbab2af66e16918719f74 (101 params)
- strip-debug deploy 579,240 B sha256 d4db5479e176f686bee802466a4e8ff6611044c2ce211f1152b7ef38e3c7f122
- patch 0016 sha256 ce61a310b3a979c96b14d1ae3bda3685cdfbdd8d498187d25b596f06aad8d808, 44,380 B, 1,317 lines, 32 hunks, 6 files
- KATs 116/116, 87/87, 85/85 (unchanged host logic units)
- build gate EXPECT_PARAMS 100 -> 101; tools/build.sh sha256 cae473ca...

## 0. The parameter

| param | default | 0 (accepted line) | 1 |
| --- | --- | --- | --- |
| data_tx_user (uint, 0644) | 0 | all data posts on (user 0, TID 0); no second ring, no user-1 cell, no user-1 TXQ publish; the AP MLME hook is a no-op | AP unicast data to a KNOWN station posts on that station's firmware user (the AID posted by user_add g0 id7): second TX MSDU ring set, its 8 device-RAM cells, its TXQ per-user block; multicast/unknown peers stay on user 0 |

The peer ring is bound lazily from the AP MLME work item (process context) immediately
after a successful user_add g0 id7, and disarmed on teardown / AP down.  Bind failure is
fail-closed: the lane falls back to user 0 and counts it.

## 1. A34 H1-H9 mapping (what this patch addresses)

| A34 hypothesis | verdict in A34 | this patch |
| --- | --- | --- |
| **H1 queue-key mismatch (primary, accepted as leading)** | accepted [I from V facts]: lane hardcodes user 0; vendor keys data on the destination STA's firmware user (AID 1); no user-1 ring/cell/TXQ block was bound | **implemented**: data_tx_user=1 binds user 1's ring set + writes the 8 {ring,0,0} cells at CA msdu_table_ca+12*(tid+8*user) (user1/tid0 = 0x010608B0 on the A33 table base 0x01060850), publishes the same user's TXQ block (0x524+0x40*user, bitmap table+0x10+user), and posts/polls on that user's cell; the fire's user-1 cell readout is the entry witness |
| **H2 missing per-STA TX/rate context (open, co-primary)** | [I]: ap_mlme_user_cfg=0 means only user_add g0 id7 + two 0x07D2 posts; the per-user config family bodies are [U] | deliberately NOT touched (one idea per fire; A34 8.1 keeps ap_mlme_user_cfg=0). If H1 alone does not complete, H2 is the next one-idea experiment |
| **H3 data-class entry encoding/fetch gate (open, lower)** | partially refuted; cheap A/B control proposed | **no code needed**: the existing sysfs instrument (dp_tx_frame=4 broadcast ARP VAP2/hdr0 on user0, then one dp_tx_complete_poll) is left to the fire plan as documented; this patch adds no new control path |
| **H4 completion route/consumer gap (refuted as cause; secondary host gap accepted)** | tx_ba_info/core-g0-id0 consumer genuinely missing | **read-only witnesses only**: first 4 tx_ba_info dwords are dumped in dp_tx_status; the D2H event consumer is NOT added (secondary gap, next decode if the cell rptr moves but no EAPOL completes) |
| **H5 TXQ publish/doorbell (refuted)** | the same sequence completed a mgmt-class entry | unchanged; the fix publishes the per-user variant of the accepted sequence |
| **H6 F1b firmware regression (refuted)** | no data-class entry was ever attempted by F1b | unchanged; no firmware image touched |
| **H7 pre-MAC-arm posting / boot IPv6 stall (refuted for this fire)** | ap_gate + IPv6 disable already fixed it | unchanged (A32 param at 0 in this fire's line? no - A33 line sets data_tx_ap_gate=1; the A34 fire line keeps it) |
| **H8 role-5 tail TX enables (open, low cost)** | dp_mac_ext not captured, MAC_TAIL refused | NOT enabled; dp_mac_ext stays a read-only capture in the fire read pack (H8 evidence), no new MAC writes |
| **H9 firmware EAPOL classification drop (refuted)** | no EAPOL entry was ever consumed | unchanged |

## 2. The exact patch (6 files)

**hi5622_dp_txrx.c/.h - per-user TX machinery (all lazy, all read/write-verified).**
- New state in struct hi5622_dp_txrx: second ring base/dma, u16 tx_user, bool
  tx_user_bound, per-TID producer arrays (wptr/count/bytes/sn) for the peer user,
  tx_user_binds, tx_user_busy.
- The device-RAM table helpers are generalized to take a user
  (dptx_table_bar0_user / snapshot / publish); the existing wrappers still call
  them with DP_TXRX_TX_USER_DEFAULT, so the accepted user-0 sequence is
  byte-identical.
- hi5622_dp_tx_data_user_bind(ctx, user): validates user (1..0x91), takes the
  dp write gate, allocates one coherent 8x64x8 B ring set, range-checks it against
  the device DMA window, and for each TID writes {ring devva, 0, 0} into the
  12-byte PKTRAM cell at CA table + 12*(tid + 8*user) through the ACP alias,
  reads back all three dwords and refuses on any mismatch (no retry).  Same user
  is idempotent; a different user is refused -EBUSY (tx_user_busy++).  Failure
  never touches the management/HCC path and never marks the dp lane failed.
- hi5622_dp_tx_data_post_user() / _poll_user(): the internal post/poll bodies take
  a user and select that user's ring, arrays and cell; the TXQ publish is the
  existing dp_txrx_txq_publish(table, user, tid, ...) - the vendor per-user block
  and bitmap.  The accepted wrappers pass user 0 (the internal default branch).
- Read-only witnesses: hi5622_dp_tx_cell_snapshot(), _entry_snapshot() (raw 8-byte
  ring entry of the last posted indices), _ba_dump() (first tx_ba_info dwords),
  _bound_user().
- hi5622_dp_txrx_release() frees the peer ring at teardown.

**hi5622_data_tx.c/.h - the lane.**
- data_tx_user param; peer state (peer_user/peer_bound/peer_binds/peer_busy/
  dropped_user_unbound); two completion buckets (0 = user 0, 1 = peer) each with
  its own FIFO of posted slot indices and its own device-rptr baseline; slot
  records bucket/user.
- hdtx_send(): after the peer decision, a KNOWN unicast peer with a nonzero AID
  and an armed peer ring selects tx_user = AID; a free-slot scan (skipping
  quarantined slots) hands out the slot; the target bucket's baseline is
  refreshed while idle; the post uses hi5622_dp_tx_data_post_user(tx_user,...);
  the slot is pushed on that bucket's FIFO.  Unarmed peer: counted fallback to
  user 0 (never a ring write on a guess).  Multicast/unknown: user 0.
- hdtx_poll_user(): per bucket, poll that user's cell, convert the packed rptr
  advance into completions for that bucket's own oldest slots (skb release,
  completed/EAPOL counters, completion log); the bounded timeout is shared by the
  pool with the A32 recover/quarantine or the original latch policy.
- hi5622_data_tx_peer_set(ctx, user): called from the AP MLME work item; binds
  (sleepable) then arms the key under the lane lock; 0 disarms.  First statement
  returns when data_tx_user==0.

**hi5622_ap_mlme.c - three hook calls.** Arm after user_add g0 id7 success;
disarm in hap_handle_teardown; disarm in hi5622_ap_mlme_ap_down.  No other logic
changed; all three calls are no-ops while data_tx_user=0.

**hi5622_dp.c / hi5622_dp_txrx.c readouts.** dp_rings also prints the peer
firmware user's 8 TID cells (or one SKIPPED line); dp_tx_status gains the A34
witness block (peer state, u0t0/u1t0 cells, raw last-posted entries, txba[0..3]);
data_tx_status gains one compact "data-tx a34:" line (peer state + bucket
counts).  All read-only; the heavy rows were kept out of cfg80211_status so its
4096-byte budget is safe (that attr grows by one ~150-byte line).

## 3. Default-off proof

Source: every new behaviour is behind "if (hi5622_data_tx_user)" or behind
hi5622_data_tx_peer_set(), whose first statement returns at 0.  The accepted post
still runs hi5622_dp_tx_data_post() (its own wrapper) whose internal body takes
user 0 and selects the same accepted ring/arrays/cell/publish; the only caller of
the bind machinery (the code that allocates the second ring and writes the eight
cells) is peer_set, past that early return.

Built module (evidence/A35-guard-disasm.txt): the parameter is .bss 0x3fc, reached
as [.LANCHOR0+12] with .LANCHOR0 = 0x3f0 (ap_gate 0x3f0, ap_ready 0x3f4,
data_tx_user 0x3fc).  hdtx_send loads it and with 0 falls through to the accepted
code (non-zero -> peer selection).  hdtx_poll_work loads it at entry and with 0
runs the accepted single-ring body (calling hi5622_dp_tx_data_poll); non-zero
branches to hdtx_poll_user.  hi5622_data_tx_peer_set loads it and returns at 0
before reading ctx->cfg/data_tx, so hi5622_dp_tx_data_user_bind (the only writer
of the user-1 cells) is unreachable.  dptx_data_post_user checks its user argument
and takes the accepted user-0 ring on 0; the accepted wrapper has no user
argument.  Two clean builds produce identical module and deploy bytes.

## 4. Expected fire evidence (A34 section 9.3)

| instrument | A33 fire (before) | expected with data_tx_user=1 |
| --- | --- | --- |
| data_tx_status | posts=4 completed=0 stalled=0 eapol tx=0 msg1=0 | posts>=1 completed>=1 eapol tx>=1 msg1>=1; "data-tx a34: data_tx_user=1 peer_user=1 peer_bound=1" |
| dp_tx_status | user-0 cell {0x8356f000,4,0} | class control: user-0 cell {ring,1,rptr}; fix: "u1t0=ok{ring,>=1,>=1}" and "A34 ring/txba" rows |
| dp_rings | user0 tids 0..7 {ring,0,0} | "peer firmware user 1 tid 0 cell = {ring,wptr,rptr}" with ring in 0x80000000..0x8fffffff, wptr>=1 (ENTRY WITNESS for the validity gate) |
| dmesg | two data_tx recover lines, no EAPOL completion | "data_tx: EAPOL-Key msg1/4 TX COMPLETED (peer ..., ~131 B MPDU, ...)" per completion; no recover line on PASS |
| client supplicant | associated, deauth reason 3 at +10.02 s, zero EAPOL-Key lines | EAPOL-Key RX / 4-Way lines; PASS-FULL = CTRL-EVENT-CONNECTED |
| class control (dp_tx_frame=4 then dp_tx_complete_poll) | not run | COMPLETED = user-0 data-class fetch works (H3 refuted, H1 strengthened); POST-ONLY = H3 also open |

## 5. Fire plan (A34 section 9; one attended ENTRY-WITNESS F1b fire)

Line: the A33 line (wrapper 93da6c7b... lineage) plus the section-2 module and
data_tx_user=1; one cold boot, one module load, no rmmod; recovery door armed,
bench link PASS, UART read-only.  A33 rung gates/verdict block and early
data_tx_status/dp_tx_status snapshots are kept.  Previous gates unchanged
(module sha/size/param count, F1b identity bac39a19..., page golden
86807fef/7/2/abcd, mask CA 0x400008=0, H2D lane, effective params).
Module params = A33 set + data_tx_user=1:
    data_tx=1 data_tx_peer=1 data_tx_protect=0
    data_tx_timeout_ms=2000 data_tx_ap_gate=1 data_tx_recover=1
    ap_mlme=1 ap_mlme_assoc_fix=1 ap_mlme_notify_late=1 assoc_tx_aid=0
    ap_mlme_user_cfg=0   (unchanged; H2 stays out)
    data_tx_user=1       (new; expected param count 101)
Rung additions (owner-side; this patch edits no fire script): add data_tx_user=1
to insmod and to the intent/param gate; run the class control
("echo 4 > dp_tx_frame", then one "echo 1 > dp_tx_complete_poll") after
AP_START=OK and BEFORE the WPA traffic; after the client window capture
data_tx_status, dp_tx_status, dp_txq_table, dp_rings, dp_mac_ext, full dmesg.

- **ENTRY WITNESS (mandatory for a valid read):** the post-run read pack contains
  the user-1 cell (user 1, tid 0) at CA 0x010608B0 with ring != 0, and either
  rptr > 0 (fetch happened) or rptr == 0 with the user-1 TXQ block published
  (fetch did not happen).  No entry witness = INVALID.
- **PASS-STEP:** data_tx_status completed>=1 and eapol tx>=1 and msg1>=1, AND the
  client supplicant/kernel logs an EAPOL-Key RX witness in the same windowed log.
- **PASS-FULL:** CTRL-EVENT-CONNECTED (4-way completes; implies msg1+msg3 completed
  and the RX side delivered msg2/msg4).
- **PARTIAL-TX:** user-1 cell rptr advances / completed>=1 but the client still
  shows no EAPOL-Key RX -> next wall is air/rate/RX, not the ring (record, no
  retry in the same boot).
- **FAIL:** unchanged zero completions on the user-1 cell and no client EAPOL-Key
  line -> H1 refuted as the whole answer; next decode H2 (ap_mlme_user_cfg) or H8
  (dp_mac_ext read, then the opt-in tail writes).
- **INVALID:** any standard A28/A30/A33 gate failure (wrapper-time
  hash/param/identity gates, AP_START, ASSOC_REACHED, windowed client log,
  non-empty post-run data_tx_status), missing entry witness, page/mask/staging
  drift, or the class control not executed/recorded.
- **STOP rules:** no reload/reset in the session; a failed table read-back closes
  the data lane; page golden/mask 0 checked before the class control and before
  teardown; standard A33 STOP set (0xffffffff firmware reads, page loss,
  H2D refusals beyond the liveness stub, heartbeat stop, SError/panic).

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 100 -> 101 (EXPECT_CC 63 unchanged); tools/build.sh
  sha256 cae473ca... (A33 pin was 7515f4ff...).  A28/A30/A32 params unchanged.
- Two clean builds: CC=63 warnings=0 errors=0 params=101, vermagic
  6.18.60 SMP mod_unload ARMv7 p2v8, ALL GATES PASS both; module and deploy
  artifacts byte-identical (cmp).
- KATs: 116/116, 87/87, 85/85 PASS (host logic units unchanged).
- Patch 0016: 44,380 B, 1,317 lines, 32 hunks, 6 files, +948/-69; forward apply on
  fresh pre-edit bases reproduces the edited tree; reverse reproduces the bases;
  regenerating the diff reproduces the installed patch; git apply --check OK.
- Scope: exactly hi5622_ap_mlme.c, hi5622_data_tx.c/.h, hi5622_dp.c,
  hi5622_dp_txrx.c/.h changed; service.c (A25), hi5622_scan.c (A32), the data-tx
  logic unit, the mgmt logic, the F1b image, the tracked firmware and every fire
  script untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current REV2b+W1W2+A28+A30+A32 tree)
    mkdir -p /tmp/a35/snapshot
    cp -p <tree>/{hi5622_ap_mlme.c,hi5622_data_tx.c,hi5622_data_tx.h,hi5622_dp.c,hi5622_dp_txrx.c,hi5622_dp_txrx.h} /tmp/a35/snapshot/
    sha256sum /tmp/a35/snapshot/*   # see evidence/A35-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=101

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a35/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a35/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect 522bcb30... / d4db5479... both times

    # 3. KAT
    OUT=/tmp/a35 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0016 from the pre-edit copies + the edited tree
    cd /tmp/a35
    : > 0016-data-tx-user.patch
    for f in hi5622_ap_mlme.c hi5622_data_tx.c hi5622_data_tx.h hi5622_dp.c hi5622_dp_txrx.c hi5622_dp_txrx.h; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0016-data-tx-user.patch || true
    done
    sha256sum 0016-data-tx-user.patch   # ce61a310...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A35-patch-verify.txt)

    # 6. default-off binary guard check
    #    (see evidence/A35-guard-disasm.txt)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the A33 4-post stall is a queue-key parity gap (A34 H1) | [V] (A34) [I] for the firmware mechanism | A34 capture + vendor decode; this patch is the response, not a re-derivation |
| at data_tx_user=0 nothing new is allocated, written or published | [V] | source + built-module guard branches + two identical builds; A33/A30 fire lines remain reproducible with the param absent/0 |
| at 1 the lane keys unicast data on the station's firmware user ring/cell/TXQ block | [V] | source: bind + user-keyed post/poll/publish; compiler-visible user argument; the fire's user-1 cell is the entry witness |
| the bind writes only the same PKTRAM table cells the accepted dp_setup writes | [V] | bind source (table+12*(tid+8*user), ACP alias, read-back check, range checks) |
| AID == firmware user id for the TX ring key | [I] | user_add builder + authuser ids 0/1; the fire's peer_user/u1t0 readout discriminates |
| the firmware will fetch a correctly-keyed user-1 entry | [I] | A34's parity argument; the fire's cell rptr decides |
| the user-1 TXQ block offset the firmware reads | [U] | host block 0x524+0x40*user vs firmware bind 0x564+0x40*idx (datapath decode); rung dumps the table's first 0x600 bytes so both are visible |
| whether H2 (per-user TX/rate config) is also required | [U] | deliberately out of this fire (ap_mlme_user_cfg=0); FAIL branch names it |
| whether H8 (role-5 tail enables) gates the data engine | [U] | dp_mac_ext stays read-only; not written |
| the D2H core-g0-id0 tx_ba_info completion event is required | [U] | consumer still absent (read-only dump only); PARTIAL-TX branch names it |
| no on-air capture | [U] limit | PASS-STEP relies on the client's own EAPOL-Key RX witness |

## 9. Risks (A34 section 9.4 + patch-specific)

1. AID != firmware user id: the readout (peer_user, u1t0 cell, TXQ user block)
   separates "wrong user number" from "right user, no fetch"; FAIL does not
   regress the accepted line.
2. Second-ring DMA outside the device window: bind refuses (fail-closed), the
   lane falls back to user 0 and counts it; no device write.
3. New cell writes are the accepted PKTRAM class only (same table/ACP alias,
   range-checked user<=0x91 and tid<=7, read-back verified, once per load).
   A read-back mismatch refuses the bind; no retry; the accepted lane is untouched.
4. One peer user per load: a second/different AID is refused -EBUSY and counted;
   the same AID after a re-assoc is idempotent.
5. Runtime toggling of data_tx_user after traffic is unsupported (set at load; a
   mid-flight toggle could strand the per-bucket FIFOs).
6. The per-bucket completion accounting is new code: a slot is freed only from its
   own bucket's FIFO on that ring's rptr advance; the shared timeout path
   quarantines/latches the whole pool exactly like A32.  Independent audit of the
   two-ring bookkeeping is expected before firing.
7. Class control must run before the WPA traffic and on user 0 only (A34's
   non-mixing caution); its verdict is MAC-level only.
8. No on-air capture: PASS-STEP relies on the client's own EAPOL-Key RX witness.

## 10. Evidence map

* evidence/A35-build-gates.txt, A35-build1-gates.out, A35-build2-gates.out - the
  two clean builds and their identical shas (params=101)
* evidence/A35-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A35-build1.log, A35-build2.log - raw build logs
* evidence/A35-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A35-patch-verify.txt - patch stats, base/edited shas, forward/reverse/
  regenerate, git apply, hunk map, scope
* evidence/A35-guard-disasm.txt - built-module default-off guard evidence
  (parameter anchor, hdtx_send/hdtx_poll_work guards, peer_set early return, the
  sole bind call site, internal post user-0 branch)
* evidence/A35-readout.txt - the parameter as implemented, the patch content, the
  witness rows, the default-off proof, the expected fire observables, the fire
  plan parameter set, the class-control decision and the non-goals
* evidence/A35-pins.txt - all pins, parameter table, readout rows, risks
* local (gitignored): build/linux-kbuild/a35/
* A34 is the decode this implements; A25/A28/A30/A32 were not edited.

## 6. Round-1 audit (a35-verify) corrections and FINAL staged pins (2026-12-05)

* **M1/M2 (staging pins fixed):** the wrapper module pin and the rung sha/params gate now both use the
  STRIP-DEBUG DEPLOY `d4db5479...` (579,240 B, 101 params), not the unstripped tree module `522bcb30...`
  (the earlier pin would have failed the gate after the fresh-boot wait).
* **M3 (verdict integration):** the wrapper now consumes the A35 entry witness - it parses the A34
  `A34 data-tx user:` block (`u1t0={ring,wptr,rptr}`), the class-control rc lines and the
  `tx_complete_poll: verdict=` outcome, and emits an `A35 RESULT` (INVALID when the core chain fails or
  the control/witness is missing; FAIL when the user-1 cell rptr is still 0; ENTRY WITNESS OK when the
  rptr moved, with the A33 RESULT as the client-side decider).
* **M4 (post-fire, not this fire):** the `data_tx_recover=0` latch branch of `hdtx_poll_user` walks
  `slot[(head+i)%16]` while the two-ring lane allocates by slot_cursor and frees per bucket - bounded
  leak (<=15 skbs) and stale `used`/`ub[]` on a stall; no double-free/UAF/DMA reuse. Unreachable with
  `data_tx_recover=1` (this fire); fix after the fire.
* **M5 (evidence text):** `build/linux-kbuild/a35/{module,deploy}.ko` are the SUPERSEDED intermediate
  build (`d82ca692...` / `d96e069c...`), not the pinned artifacts; the validated pins are the
  tree/artifacts files and `/tmp/a35/build1/2`.
* **M6:** `dp_rings` is now in the wrapper post-run pack; the "table first 0x600 bytes" claim is
  superseded - `dp_txq_table` prints the user-0 block/flags only, and for user 1 both candidate block
  offsets coincide (0x564).

**FINAL staged pins after M1-M3:** wrapper
`62e04fac442966b4b78eac78477954461ffbc2d171386a20921907f825f242fa`, rung
`20b6228f89e0c3c015c9259d5d470959d3c8e9025a521711f6d730e087d33164`; module
`522bcb30...`/deploy `d4db5479...`/patch `ce61a310...` unchanged; wave round291-a35.

## 7. Round-2 staging fixes (a35-verify F1-F4, 2026-12-05) and FINAL pins

* **F1:** the `tx_complete_poll: verdict=` string is emitted by `dp_tx_status` (not box-out); the
  wrapper now reads `$A28C/dp_tx_status.txt`.
* **F2/F3:** the user-1 cell parse now uses correct sed BRE escapes (`\(` groups, `\1` backrefs) and
  also parses the wptr; the A35 INVALID branch now rejects non-`u1t0=ok` cells (SKIPPED), missing
  rptr/wptr, and wptr=0 (bound-but-not-published), so FAIL is reserved for a published cell whose rptr
  is still 0 (H1 refuted). Parse verified from the staged script on ok/rptr=0/SKIPPED fixtures.
* **F4:** the rung class-control verdict is read from `dp_tx_status` (the `dp_tx_complete_poll` attr is
  write-only), so the operator line is no longer empty.

**FINAL staged pins:** wrapper `8d642478c734cc0415e3c0de63ec9ea5dcf00b06ea935ea5a94a65ec6cd44993`,
rung `304c870dbc9985c118f37a84362225ff055d6c5dd6daaf11a14e5372623eddc9`; module `522bcb30...`/
deploy `d4db5479...`/patch `ce61a310...` unchanged; wave round291-a35.
