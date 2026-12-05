# A33 - the WPA2 4-way data-TX fix patch: AP-start gate, timeout quarantine/recovery, late station notify (all default-off)

STATUS: host-only Phase-A33 deliverable of lane wifi-emission-control, TrackA. It is the
driver-patch lever for the A32 EAPOL/data-TX wall (round289-a30: the client authenticates
and associates, hostapd starts the WPA PTK state machine, but its EAPOL-Key msg1 never
reaches the air because the AP data-TX lane had already latched stalled=1 at boot, before
the AP band was armed). Three new module parameters, all default 0, plus read-only
counters: **P1 data_tx_ap_gate** (do not seed the data MSDU ring before start_ap commits),
**P2 data_tx_recover** (quarantine a timed-out slot set and keep the lane usable instead of
latching stalled), **P3 ap_mlme_notify_late** (notify cfg80211/hostapd only after the
firmware per-STA context posts), and the P4 readout counters. No firmware/F1b change, no new
device writes, no change to the management carriers or the A30 assoc-response ordering;
A28/A30 behaviour is untouched at its defaults. No device contact, no fire, no
commit/push; REPORT/EVIDENCE-INDEX/STATUS/ledger untouched; no fire script edited.

Pins (full detail in evidence/A33-pins.txt):
- module 1,926,092 B sha256 db7dff6f305b04d0aca6f344316abe7f1d263208b5a56ffefaad62d82900590f (100 params)
- strip-debug deploy 568,600 B sha256 26f35a680ad19ba6b2e72f37bf07711f65cfffc468683611d66905dbcfa74487
- patch 0015 sha256 07ef49156fa6b56c7c64fbabed273ee587856a5e3f914e38f8edf841165cf236, 16,698 B, 404 lines, 19 hunks, 4 files
- KATs 116/116, 87/87, 85/85 (unchanged sources)
- build gate EXPECT_PARAMS 97 -> 100; tools/build.sh sha256 7515f4ff...

## 0. The three parameters (97 -> 100 total)

| param | default | 0 (accepted line) | 1 |
| --- | --- | --- | --- |
| data_tx_ap_gate (uint, 0644) | 0 | no gate; data frames may seed the ring before start_ap (current behaviour) | hdtx_send() refuses data frames (counted in dropped_preattach, -EAGAIN, zero ring writes) until start_ap has committed the AP; cleared on stop_ap |
| data_tx_recover (uint, 0644) | 0 | first bounded completion timeout latches stalled=1 for the module load | the timeout quarantines the stuck in-flight slots (their DMA buffers are never reused nor freed for the load), returns their skbs, keeps the lane usable; recovered/quarantined counters and one rate-limited log |
| ap_mlme_notify_late (uint, 0644) | 0 | current order: cfg80211_new_sta() before the wire posts when ap_mlme_assoc_fix=1 | cfg80211_new_sta() after the firmware user_add + asoc-state-1/3 posts (hostapd's first msg1 cannot precede the firmware per-STA context) |

P4 (counter-only): data_tx_status (also inside cfg80211_status) gains
ap_ready in line 1, dropped preattach/stalled in the tx line, recovered/quarantined in
the timeout line, and a posts counter in the eapol line.  The stalled-branch refusal
counter (dropped_stalled) is unconditional - it is the diagnostic the A32 decode found
missing.

## 1. A32 H1-H3 mapping (and H8)

| A32 item | what it says | this patch |
| --- | --- | --- |
| **H1 (accepted)** | the data-TX lane self-closed before the 4-way: two pre-AP IPv6 MLD/DAD frames were posted before hostapd's start_ap armed the band, the bounded 200 ms completion timeout set stalled=1, and hdtx_send() then refused every later frame with -EIO silently | **P1** refuses (and counts) those pre-AP frames so the ring is not seeded; **P2** makes a timeout non-fatal and visible (quarantine + counters) instead of latching the lane; **P4** exposes the post/completed/EAPOL counters so the fire can see whether hostapd's msg1 actually posts after start_ap |
| **H2 (refuted)** | hostapd never learned of the association / never started the 4-way | unchanged; the fix leaves the A30 assoc path/notify/response exactly as accepted (P3 only moves WHEN the existing notify happens, gated) |
| **H3 (refuted, code)** | hostapd used control-port-over-nl80211 (no .tx_control_port op) | unchanged; the AF_PACKET -> ndo_start_xmit path is the one P1/P2 gate and recover, and the fire reads the same data-tx counters |
| **H8 (open [U])** | hostapd's first msg1 could be built before the firmware per-STA context (user_add g0 id7 / 0x07D2 state 3) | **P3** (ap_mlme_notify_late=1) moves cfg80211_new_sta() after those posts, so the WPA start cannot precede the firmware context; with the parameter at 0 the A30 order is unchanged |

The patch also deliberately does not fold in the P4 honest-group-key hint fix (A32 sec.
9.1: one idea per fire) or the optional dedicated workqueue (A29 P2f).

## 2. The exact patch (4 files: hi5622_data_tx.c/.h, hi5622_scan.c, hi5622_ap_mlme.c)

**P1 data_tx_ap_gate (hi5622_data_tx.c, hi5622_scan.c, hi5622_data_tx.h).**
New unsigned int hi5622_data_tx_ap_gate (default 0) and bool
hi5622_data_tx_ap_ready + setter.  hi5622_scan_op_start_ap() sets the flag true right
after the "start_ap committed" path (post band-arm / VAP-readback wait); the top of
hi5622_scan_op_stop_ap() clears it.  In hdtx_send(), immediately after the 802.3
parse:
    if (hi5622_data_tx_ap_gate && !hi5622_data_tx_ap_ready) {
            d->dropped_preattach++;
            return -EAGAIN;          /* nothing written to the ring */
    }
At the default 0 the branch is inert.  The frame is dropped/accounted by
hi5622_data_tx_xmit exactly as any other refused frame (NETDEV_TX_OK to the stack).

**P2 data_tx_recover (hi5622_data_tx.c).**
New unsigned int hi5622_data_tx_recover (default 0).  The poll timeout branch keeps
the shipped latch body in the else arm; with the parameter 1 it instead walks the
in-flight slots (FIFO order through the new hdtx_next_slot() which skips quarantined
slots), returns the skbs, marks each slot quarantined (DMA buffer never reused/freed
for the load), adds to d->quarantined, increments d->recovered and d->timeouts, resets
in_flight/head/tail and logs one rate-limited line naming each quarantined slot's
eapol_msg/da/mpdu_len.  hdtx_send() slot selection and the completion head advance use
hdtx_next_slot() (identical to (idx+1) % DEPTH when nothing is quarantined); the
capacity check is DEPTH - quarantined so a fully quarantined pool fails closed via
dropped_full.  The failed/stalled branch now increments d->dropped_stalled always
(counter only).

**P3 ap_mlme_notify_late (hi5622_ap_mlme.c).**
New unsigned int hi5622_ap_mlme_notify_late (default 0).  In the
hap_assoc_rsp_fix path the pre-response-post notify is now guarded by
!hi5622_ap_mlme_notify_late; the existing tail notify point (the same
s->host_notified guard) becomes unconditional on rsp_posted, so with the parameter 1
cfg80211_new_sta() runs after hap_post_user_add() + hap_post_asoc_syn(1) +
hap_post_asoc_syn(3), just before the ASSOCIATED log.  The association response still
posts first (A29 P-AS1 preserved); at the default 0 the accepted A30 order is
unchanged (gated path notifies before the posts; default path notifies at the end).

**P4 readout (hi5622_data_tx.c status lines).**  data_tx_status (included in
cfg80211_status already) prints ap_ready, dropped preattach/stalled, recovered,
quarantined and eapol posts.  Read-only; no device access added; well under the
4096-byte cfg80211_status buffer.

## 3. Default-off proof (gate 0 == the accepted line)

Source: all behaviour is inside the three parameter tests; the parameters are BSS
zero.  P1 adds no read/write when 0.  P2's else arm is the shipped latch body
verbatim and hdtx_next_slot() is the accepted arithmetic when nothing is quarantined.
P3's condition with the parameter 0 is the A30 condition (host_notified already true
in the gated path, so the tail notify is the same no-op; in the default path the tail
notify is the original point).  The only unconditional additions are counters and the
stalled-branch count.

Built module (A33-guard-disasm.txt): hdtx_send loads .LANCHOR1 (=&hi5622_data_tx_recover
at .bss 0x3f0; the three variables are contiguous recover 0x3f0 / ap_gate 0x3f4 /
ap_ready 0x3f8), tests [.+4] (ap_gate) and branches to the main path at 0x30118 when
it is 0 - only a non-zero gate reaches the ap_ready test and the drop path 0x306e0
(dropped_preattach field 0x34c ++; mvn #10 = -EAGAIN).  hdtx_poll_work loads
.LANCHOR1 and branches on data_tx_recover to 0x2fef4, which is the original latch
path (timeouts field 0x33c ++; stalled byte 0x303 = 1).  hi5622_data_tx_ap_ready_set
writes the byte at LANCHOR1+8 (ap_ready).

## 4. Expected dmesg / counter evidence in the next fire (A32 sec. 10.2)

| instrument | A30 (before) | expected with the fix |
| --- | --- | --- |
| data-tx status | posts=2 completed=0 stalled=1 eapol tx=0 | posts>=3 completed>=1 stalled=0 ap_ready=1; dropped(preattach=2-3 stalled=0 ...); eapol posts>=1 tx>=1 msg1>=1; recovered/quarantined only if the data class itself fails |
| AP dmesg (early snapshot) | the data-tx stall line was evicted from the ring | "data_tx: dropped_preattach=N" at link-up; "data_tx: EAPOL-Key msg1/4 TX COMPLETED (peer 14:ac:60:46:83:9d, ~131 B MPDU, protected=0 ...)" at association; no stalled line |
| dp_tx_status | not captured before | live MSDU table wptr == device rptr for the EAPOL entry; completion_pending=0 |
| client supplicant | no EAPOL-Key lines at all | EAPOL-Key RX / key-handshake lines (msg1 received) |
| client kernel | associated then deauth reason 3 at +10.004 s | no lone 10 s deauth before a reply, or CTRL-EVENT-CONNECTED (PASS-FULL) |
| hostapd counters | key_del pairwise (PTK start) then DEL_STATION reason 15 at +4.62 s | key_add pairwise=1 on PASS-FULL; DEL_STATION reason 15 still on PARTIAL-RX |

## 5. Fire plan (A32 sec. 10; one attended entry-witness F1b fire)

Same accepted A30 line plus:
    data_tx=1 data_tx_peer=1 data_tx_protect=0
    data_tx_timeout_ms=2000   (DATA_TX_TIMEOUT_MS=2000)
    data_tx_ap_gate=1         (DATA_TX_AP_GATE=1)
    data_tx_recover=1         (DATA_TX_RECOVER=1)
    ap_mlme_notify_late=1     (AP_MLME_NOTIFY_LATE=1)
and the rung (owner-side; this patch does not edit fire scripts):
- disable IPv6 on wlan0 before "ip link set wlan0 up"
  (echo 1 > /proc/sys/net/ipv6/conf/wlan0/disable_ipv6) so the box's own MLD/DAD data
  frames never exist - belt to the P1 gate;
- make data_tx_timeout_ms a wrapper variable (the current line hardcodes 200);
- add the two read-only early snapshots (after AP_START=OK: dmesg | grep data_tx /
  data_tx_status / dp_tx_status; about 15 s into the client phase: full dmesg to
  a28/dmesg-early.txt + data_tx_status/dp_tx_status/cfg80211_status);
- reduce the client control-command noise in the handshake window (one scan + one
  reassociate, then poll "iw dev wlan0 link");
- keep the client kernel window capture.
Gates unchanged: F1b image bac39a19..., module sha/size/param-count match, golden
handshake 86807fef/7/2/abcd, page_lost=0, mask CA 0x400008=0, H2D lane open, effective
params as gated (including the three new ones), entry witness present
(rx_attrib band0 lastauth ts != 0).  If the entry witness is absent the boot is
INVALID for this test - do not read a FAIL from it.

- **PASS-STEP (the graded A32 PASS):** the client supplicant logs an EAPOL-Key RX
  event (msg1) after association, and/or the client kernel shows no lone 10 s deauth
  before a reply; on the box "data_tx: EAPOL-Key msg1/4 TX COMPLETED ..." and
  data-tx eapol posts>=1 tx>=1 msg1>=1 with completed>=1.  The TX wall is down.
- **PASS-FULL:** client CTRL-EVENT-CONNECTED / hostapd PTKINITDONE (pairwise key_add
  after the 4-way): both directions work, the last wall is gone.
- **PARTIAL (new wall named):** hostapd's msg1 is posted after the AP is up
  (posts increments after start_ap, last_eapol_msg=1, dropped_preattach>0, stalled=0)
  but never completes (completed=0, a recovered/timeout increment for that slot, no
  client EAPOL-Key RX) -> the FromDS data-class TX completion is the wall (A32 sec.
  10.4 staged decode).
- **PARTIAL-RX (new wall named):** client logs EAPOL-Key RX (msg1) and sends msg2, but
  the box shows eapol msg1>=1 while dp_rx_capture captures=0 / sta-ops rx eapol=0 and
  hostapd retries to reason-15 -> the data-ring RX write is the wall (A32 sec. 10.5).
- **FAIL:** unchanged 10 s deauth and no post after start_ap (all frames refused by
  dropped_preattach/gate) -> the gate flag is wrong or notify-late starved hostapd;
  inspect effective params, dropped_*, and whether hi5622_data_tx_ap_ready was set.
  Fail-closed, not a hardware event.
- **INVALID:** missing entry witness; no client-kernel window; effective params not as
  gated; module/F1b sha mismatch; client never reached ASSOCIATING/Associated; or the
  standard A28 INVALID set.
- **STOP:** any 0xffffffff firmware-RAM/register read, page golden loss / mask != 0,
  H2D refusals beyond the known liveness stub, heartbeat stop, SError/panic -> capture,
  power-cycle, do not retry.  Recovery door armed before the fire.

## 6. Build / KAT / patch verification

- Build gate: EXPECT_PARAMS 97 -> 100; tools/build.sh sha256 7515f4ff...
  (previous A30 pin 22fdcdc8...).  A28/A30 params unchanged and still present.
- Two clean builds: CC=63 warnings=0 errors=0 params=100, vermagic 6.18.60 SMP
  mod_unload ARMv7 p2v8, ALL GATES PASS both; module/deploy artifacts byte-identical
  (cmp).
- KATs (unchanged sources): 116/116, 87/87, 85/85 PASS.
- Patch 0015: 16,698 B, 404 lines, 19 hunks, 4 files, +202/-28 lines; forward apply
  on fresh pre-edit bases reproduces the edited tree, reverse reproduces the bases,
  regenerating the diff reproduces the installed patch, git apply --check OK.
- Scope: exactly hi5622_ap_mlme.c, hi5622_data_tx.c, hi5622_data_tx.h, hi5622_scan.c
  changed; service.c (A25), hi5622_mgmt_logic.c/hi5622_mgmt.c (A28), the data-tx logic
  unit, the F1b image, the tracked firmware and every fire script untouched.

## 7. Regeneration commands

    # 0. pre-edit copies + base shas (current REV2b+W1W2+A28+A30 tree)
    mkdir -p /tmp/a33/snapshot
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_ap_mlme.c /tmp/a33/snapshot/
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_data_tx.c /tmp/a33/snapshot/
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_data_tx.h /tmp/a33/snapshot/
    cp -p /home/shibbityshwab/stockparity/tree/hi5622_scan.c /tmp/a33/snapshot/
    sha256sum /tmp/a33/snapshot/*   # see evidence/A33-pins.txt

    # 1. build gate: tools/build.sh EXPECT_PARAMS=100

    # 2. clean build TWICE
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a33/build1
    bash /home/shibbityshwab/stockparity/tools/build.sh /tmp/a33/build2
    sha256sum /home/shibbityshwab/stockparity/tree/hi5622_wifi.ko
    sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
    # expect db7dff6f... / 26f35a68... both times

    # 3. KAT
    OUT=/tmp/a33 bash /home/shibbityshwab/stockparity/tools/run-kat.sh   # 116/87/85

    # 4. regenerate patch 0015 from the pre-edit copies + the edited tree
    cd /tmp/a33
    : > 0015-eapol-tx-fix.patch
    for f in hi5622_ap_mlme.c hi5622_data_tx.c hi5622_data_tx.h hi5622_scan.c; do
      diff -u --label a/$f --label b/$f snapshot/$f /home/shibbityshwab/stockparity/tree/$f >> 0015-eapol-tx-fix.patch || true
    done
    sha256sum 0015-eapol-tx-fix.patch   # 07ef4915...

    # 5. verify forward + reverse + regeneration identity + git apply
    #    (see evidence/A33-patch-verify.txt)

    # 6. default-off binary guard check
    #    (see evidence/A33-guard-disasm.txt)

## 8. Honest status [V]/[I]/[U]

| claim | grade | basis / would be overturned by |
| --- | --- | --- |
| the data-tx lane was stalled before the 4-way (A32 H1) | [V] (A32) | round289 counters + hostapd state-machine timing; this patch is the response, not a re-derivation |
| P1 makes the pre-AP frames countable and removes them from the ring | [V] | source + built-module guard branch (drop path 0x306e0) + the counter readout |
| P2 quarantines timed-out slots and never reuses their DMA buffers | [V] | source: slot selection/completion walk skip quarantined slots; capacity DEPTH - quarantined; the module compiles clean |
| the gate/recover branches are inert at the default parameters | [V] | source + built-module disassembly (param 0 takes the original branches) |
| P3 moves hostapd's WPA start after the firmware per-STA context | [V] | source ordering (notify after user_add + asoc state 1/3); host-side only |
| the fire will show msg1 posted and completed | [I] | the P1/P2 mechanism; the fire decides (PASS-STEP/PARTIAL sections) |
| whether the FromDS data-class ring/TXQ consumer services a post-start data entry | [U] | only the fire's data-tx counters + dp_tx_status settle it (PARTIAL branch) |
| whether the data-ring RX delivers msg2/msg4 | [U] | unexercised, not proven broken (A32 sec. 5); PARTIAL-RX branch |
| a truly-late quarantined completion being clamped onto a live slot | [U] | bounded residual risk of the shipped P2 design (A32 accepted); P1/P3 should prevent the timeout |
| the AID/firmware-context dependence of hostapd's msg1 (A32 H8) | [U] | neutralised by P3 rather than proven; hostapd's 1 s retries give a natural A/B |

## 9. Risks / scope notes

1. P1 flag never set -> every data frame refused (fail-closed, no device write),
   diagnosed by dropped_preattach>0 / ap_ready=0; fix the flag point and re-fire.
2. P2 quarantine math: quarantined DMA buffers are never reused/freed for the load; a
   fully quarantined pool fails closed via dropped_full; late completions of
   quarantined entries are absorbed by the existing adv > in_flight clamp and the
   idle baseline refresh, with the bounded ambiguity noted above.  Independent audit
   is required before firing (A32 sec. 10.3); if in doubt fire with data_tx_recover=0
   first (P1 alone removes the known trigger and the rung IPv6 suppression removes
   the frames).
3. P3 delays hostapd's WPA start by roughly 0.5 s; the client budget is 10 s and the
   assoc response stays first, so there is no client-side race.
4. The rung/capture changes of A32 sec. 9.2 (IPv6 disable, timeout variable, early
   snapshots, client-noise reduction) are owner-side and are NOT implemented in this
   host-only patch; no fire script was edited.
5. A28/A30 default behaviour is unchanged; their fire lines remain reproducible with
   the new parameters at 0.  Independent verifier re-audit is expected before firing.

## 10. Evidence map

* evidence/A33-build-gates.txt, A33-build1-gates.out, A33-build2-gates.out - the two
  clean builds and their identical shas (params=97 -> 100)
* evidence/A33-build-determinism.txt - module and deploy artifacts byte-identical
* evidence/A33-build1.log, A33-build2.log - raw build logs
* evidence/A33-kat.txt - full run-kat.sh output (116/116, 87/87, 85/85)
* evidence/A33-patch-verify.txt - patch stats, base/edited shas, forward/reverse/
  regenerate, git apply, hunk map, scope
* evidence/A33-guard-disasm.txt - built-module default-off guard evidence (P1/P2
  param loads and the original-branch targets; P3 source-level note)
* evidence/A33-readout.txt - the three parameters as implemented, the default-off
  proof, the expected fire observables and the fire plan parameter set
* evidence/A33-pins.txt - all pins, parameter table, readout rows, risks
* local (gitignored): build/linux-kbuild/a33/
* A32 is the decode this implements; A21/A22/A25-A30 were not edited.

## 10. Audit corrections (a33-verify M8) and final staged pins (2026-12-05)

* **P1 counter visibility:** `dropped_preattach` is only visible through `data_tx_status`
  (`dropped(preattach=)`); the driver does NOT log a dmesg `data_tx: dropped_preattach=` line
  (P1 counting is silent). Read the counter, not dmesg.
* **Expected early counts with the IPv6 belt:** the rung disables IPv6 on wlan0 before netdev-up, so
  the pre-AP IPv6 frames are removed -> `dropped_preattach` should be **0** (0-3 only if the belt
  fails) and `data-tx posts` should be >= 1 (hostapd EAPOL msg1), not 2-3.
* **PASS-STEP is the strict form:** the client must show an EAPOL-Key RX witness (supplicant
  EAPOL-Key/4-Way lines or the kernel EAPOL line) AND the windowed client-kernel log must be valid;
  the earlier "and/or no lone 10 s deauth" alternative is withdrawn. PARTIAL-RX is the split when
  the box counters show msg1 posted+completed but the client RX witness is absent.
* This report is 272 lines at commit time (the brief said 269).

**Final staged fire-line pins (after the a33-verify M1-M9 staging fixes):** wrapper
`cea320a1b67ab5bbf6594aa37fc72fa31e8afd81d74f0f7bf7698c959bd37752`, rung
`b53493e7e103a3cb794db2205b3a7da3b65c3bef65abbe13a50c06742818b712`. The earlier recorded wrapper
pin `a0c44b96...` was a pre-edit hash and is superseded (the staged wrapper now includes the complete
17-value intent guard, the A33 verdict block, the dp_tx_status captures, the F1b deploy, the
one-scan client window, the exact-fired-scripts preservation, and the guard moved above the recovery
door).
## 11. Staging re-audit round 2 (a33-verify B1-B8): corrections and FINAL staged pins

* **B1 (blocker fixed):** the wrapper A33 parser now matches the driver emitted line
  `data-tx eapol: posts=%u tx=%u msg1=%u msg3=%u ...` (the earlier `eapol posts=` pattern never
  matched, so PASS-STEP/PARTIAL branches were unreachable and a valid PASS-STEP would have printed
  FAIL). Parse self-test against a synthetic status: posts=4 tx=4 msg1=1 msg3=1 ap_ready=1
  stalled=0 preattach=0 recovered=0 quarantined=0.
* **B2:** PASS-STEP and PARTIAL require `msg1 >= 1` and `eapol tx >= 1` (the P2 late-completion clamp
  can counterfeit completion counters, so the msg1 requirement plus the client EAPOL-Key RX witness
  are required for PASS-STEP).
* **B3:** the A33 INVALID gate now also requires `AP_START=OK`, the client having reached association
  (`ASSOC_REACHED=1`), a windowed client log, and a non-empty POST-RUN `data_tx_status` capture; the
  boot snapshot is diagnostics only.
* **B4 (definition honesty):** the branch formerly labelled PARTIAL-RX (box completed, client RX witness
  ABSENT) is renamed **PARTIAL-UNCONFIRMED**; the true RX-wall split needs the client EAPOL-Key RX
  witness plus captured RX counters (not in the current pack). The contradictory PARTIAL-RX wording in
  section 5 and the earlier section 10 note is superseded by this section.
* **B5 (guard completeness):** the wrapper guard now also requires `AP_MLME=1 PAIRB=0 AUTHGATE=0
  STOCK_SETMAC_ONCE=0` (the AUTHGATE=1 firmware RMW, PAIRB=1 pair-B write and STOCK_SETMAC_ONCE=1
  identity-path changes can no longer slip through). The earlier "complete 17-value" claims are
  superseded: the guard now checks 25 values.
* **B6 (docs):** the withdrawn PASS-STEP "and/or no lone 10 s deauth" alternative in section 5 is
  superseded by the strict form in section 10 (client EAPOL-Key RX witness + valid windowed log); this
  section resolves the duplicate `## 10` headings; the report line count is now 300+.
* **B8 (visibility):** the A33 GATES line now prints eapol_posts, eapol_tx, msg1, msg3, ap_ready,
  stalled, preattach, recovered and quarantined.

**FINAL staged pins for the fire:** wrapper
`93da6c7b0d5f83e1a790c415d154b02130501c176a7be8747c0addf29902b9fc`, rung
`b53493e7e103a3cb794db2205b3a7da3b65c3bef65abbe13a50c06742818b712` (unchanged in this round).

## 12. Round-3 audit note (a33-verify) - GO with doc-only corrections

* **B6 physical state:** the duplicate `## 10` headings and the section-5 PASS-STEP "and/or no lone
  10 s deauth" alternative are NOT edited in place; they remain as history. Section 11 SUPERSEDES them
  (this is a supersede-not-edit, matching the report style).
* **B2 wording correction:** the `msg1>=1` and `eapol tx>=1` requirement applies to **PASS-STEP and
  PARTIAL-UNCONFIRMED**; **PARTIAL-TX** requires `eapol posts>=1` (no msg1 requirement).
* **Pin supersede:** `cea320a1...` (the intermediate wrapper pin) is SUPERSEDED by `93da6c7b...`;
  `a0c44b96...` (the pre-edit pin) was already annotated superseded.
* Wrapper size at fire time: 48,051 B.
