# A108 - resume-only AUTHORIZED re-post (no duplicate user_add) + staged fault-PC decider (host)

STATUS: host-only; params 110; no new module param; no firmware writes; no device access in this lane.
Read: build/audit/a108-h2d-stall-decode.md sha 49bc9c0d (97 lines; verdict: dead firmware, not ring/DP),
A107 report/keying-priority-window + round381-a107 fire, A106a/b/c lineage.  Base tree: A107 module
cdb1c9ad 2,192,112 B / 110 params, patch 0078 a67656af.  Change: patch 0079 over hi5622_ap_mlme.c and
hcc_core_kernel.c.

## 1. Decode verdict this patch implements (from a108-h2d-stall-decode.md, [V])

- The stuck ETE_ANNOUNCE/out[0]=0x8 is the AUTHORIZED repost's OWN ap_mlme_asoc_syn (g0/id1 cmd 0x07D2)
  publish, not the user_add: the user_add announce was consumed (the dispatcher clears out[0] BEFORE
  dispatch), and the asoc_syn step-4 then waits out the 1 s bound.
- The firmware H2D consumer (PD4 boot-task poller -> dispatcher CPU 0xC18AC) never returned from the
  immediately preceding DUPLICATE g0/id7 user_add dispatch: ~70-110 ms later the device raises a DABT+UND
  cascade (vector mask 0x18 -> 0x1a) and stops all D2H/heartbeat output for the load.  No D2H-service
  change or supported host re-arm can unblock a dead poller; only a reload/power-cycle resets it.
- Root trigger: the assoc path ALREADY posts the station-keying family (user_add + 0x07D2 state 1/3),
  and the A104/A105 AUTHORIZED hook re-posted the whole family, i.e. a SECOND g0/id7 user_add whose
  handler is not idempotent (fault sites [I] inside CPU 0x9832C: NULL ctx+0x190 deref at 0x98758/0x98766,
  admission apply 0x989F4, per-user loop 0x989FE-0x98A24, existing-user delta 0x98684->0x988FA).
- The exact fault PC was [U] because the driver captured the staged 17-word vector context read-only
  (hcc_core.c hcc_d2h_capture_vector) but only logged the mask.  A108-2 logs it for the next fire.

## 2. A108 changes (patch 0079; line anchors are the new tree)

A. Resume-only AUTHORIZED re-post - hi5622_ap_mlme.c
1. struct hap_sta_entry gains u8 fw_keying_mask (:233): bit0 = g0/id7 user_add committed, bit1 =
   0x07D2 state 1 committed, bit2 = 0x07D2 state 3 committed.  hap_sta_alloc() already zeroes the entry
   (memset) so a new station starts unposted; teardown (hap_sta_find purge) now also clears it (:516).
2. The assoc path records each successful subframe: |= 0x1 after the user_add success (:2077), |= 0x2
   after the 0x07D2 state-1 success (:2093), |= 0x4 after the 0x07D2 state-3 success (:2127).
3. hi5622_ap_mlme_authorized_republish() (:823) is now resume-only: under hap.lock it looks the station
   up with the same station-table path (hap_sta_find by MAC, AID checked too, :841-843) and starts from
   stored = fw_keying_mask & 0x7.  If stored == 0x7 (:849) it records the one-shot outcome
   (auth_repost_ok++, auth_repost_done=1, pending=0, last_aid, mask=0x7, mac) and returns 0 after
   dev_info "AUTHORIZED re-post %pM AID %u skipped - station keying already posted at assoc (mask=0x7);
   no duplicate user_add" - NO delayed work, NO wire post, NO priority window.
4. For a genuinely partial station the workfn still resumes only the missing bits: the pending mask
   starts at stored (:876) and hap_auth_repost_subframes() already posts only unset bits, so a station
   whose assoc state-1/state-3 post failed still recovers that subframe (and never re-posts user_add
   when bit0 is set).  <=6 attempts/backoff/posted_mask/lane-closed fail-fast and the A107 window are
   unchanged; with a full resume the workfn is never scheduled.
   Expected wire decider: auth_repost attempts=0 ok=1 fail=0 mask=0x7 lane_closed=0 (attempts stays 0
   because no workfn runs), and no new frame_post commit across CHANGE_STATION.

B. Staged fault-PC decider - hcc_core_kernel.c
5. hcc_d2h_capture_vector() stays exactly as is in the portable hcc_core.c (read-only capture of
   HCC_VECTOR_WORDS=17 words from FW RAM CPU 0x4000C; vector_frame[15]=PC, [16]=SPSR, [13]=SP, [14]=LR,
   [0..3]=r0-r3; vector_mask from CA 0x400008).  hi5622_hcc.c does not exist; the capture lives in the
   device-free core, so the log site is the kernel adapter that owns the dev/event path and embeds the
   same hcc_core: hcc_core_kernel.c.
6. hcc_kernel_vector_warn() (:56-67): when the captured mask has the DABT (0x10) or UND (0x02) bits it
   prints one shot (dev_warn_once): "hcc-core: FATAL VECTOR mask=0x%08x PC=0x%08x SPSR=0x%08x SP=0x%08x
   LR=0x%08x r0..r3=0x%08x,..." from the already-captured vector_frame; called on
   HCC_EVENT_VECTOR_CAPTURE (:74-75) before the log-limit gate so it cannot be dropped.  One-shot,
   read-only, no device writes, no behavior change; new counter/param: none.

## 3. Deciders for the next fire

| decider | source row | A108 pass | if it fails |
| --- | --- | --- | --- |
| auth_repost attempts/ok/fail/mask/lane_closed | ap-mlme wire row | attempts=0 ok=1 fail=0 mask=0x7 lane_closed=0 | duplicate/wrong-mask resume still posting |
| resume log | dmesg | "AUTHORIZED re-post ... skipped - station keying already posted at assoc (mask=0x7); no duplicate user_add" once | station table mask not set at assoc |
| H2D commits across AUTHORIZED | dmesg frame_post / cfg80211 posted counter | NO new ap_mlme_user_add/asoc_syn commit after CHANGE_STATION (posted stays at the assoc value) | duplicate still committed |
| vector captures | dmesg | no new "FATAL VECTOR" / vector_capture after AUTHORIZED; mask CA 0x40008 stays 0x00/0x08 (no 0x10/0x02) | fault still occurs -> read the new FATAL VECTOR PC line |
| fault PC (if logged) | dmesg FATAL VECTOR | PC in 0x98xxx = hmac_user_add; elsewhere = the 0x07D2 worker (handler CA [U]) | report the captured PC/SPSR |
| firmware alive | h2d_status / dmesg | h2d closed=0 to=0 out[0]=0x0; heartbeat/D2H continues to the end of the load | device-side fault independent of the duplicate |
| DP pool | data_tx row | free > 0 (lane never closed, so no quarantine ratchet) | lane closed again |
| station record | data-tx fw-submit row | station_rec0 S+0x190 readable (nonzero, or zero-but-firmware-alive => next lever is record creation) | - |

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module 848b305ff17466a631702105b954d6b837f50fab8a7b16344473aeb77a979b3c size 2193776
  deploy de047004f333ec3c1ee4e98aa7902d476f12049d59d0d5800a7ffac7b436bf6d size 669188
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: the resume-only log string and the FATAL VECTOR format string are in the .ko;
  no new module params (110).
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 32/32 incl. the
  new A108 guard (fw_keying_mask field + exactly 3 bit-set sites + teardown reset + stored-mask lookup
  + stored==0x7 skip path + "no duplicate user_add" message + mask=stored; fault-PC helper, DABT/UND
  bits, vector_frame PC read, event-hook call).  A106a/A106c/B1/A106c-ii/A107 guards intact.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0079 check: new file (base = A107 tree state), forward/reverse both reproduced byte-identically
  through git apply --check/apply/-R:
  patches/0079-a108-repost-resume-only.patch sha
  31cfcdf832fad8a0ba765b1c946d0d0039a1aebf704baed8189834f2838a84af, 5,381 B, 147 lines,
  9 hunks, 2 files (hi5622_ap_mlme.c, hcc_core_kernel.c), diffstat +64/-3.

## 5. Scope / untouched

No new module parameter (110), no firmware/device writes, no build/linux-kbuild/waves/ change, no git
commit.  A107 priority window/skips, A106a frame_post commit rules, A106b retry policy (kept for genuine
partial failures), A106c pool/reclaim/status and the cfg posts/notify cadence/mirror wire content are
unchanged.  Only hi5622_ap_mlme.c and hcc_core_kernel.c changed (patch 0079).  KAT test source
tools/stockparity_kat_a68.c gained the A108 guard; evidence pin in evidence/A108-pins.txt.

## 6. Pins

module 848b305ff17466a631702105b954d6b837f50fab8a7b16344473aeb77a979b3c size 2193776 params 110
deploy de047004f333ec3c1ee4e98aa7902d476f12049d59d0d5800a7ffac7b436bf6d size 669188
base hi5622_ap_mlme.c a7072e05c346232a8cea0ae5ff127a4a51abc779c3556d9a638b64fb0d2bbc08
base hcc_core_kernel.c fff957cfe1bd0caf77b451612f73000b950f950427fecd146ccff2f54f921d4b
new  hi5622_ap_mlme.c c7d4cb0f0701b8c62f09994d1d8244eef1aab4c830471fb7ba0896373fc572b8
new  hcc_core_kernel.c 39e8c5627210b101c54a85ef3fb2e47b1a154b70ae41af5407430248b1e40fc6
patch 0079 31cfcdf832fad8a0ba765b1c946d0d0039a1aebf704baed8189834f2838a84af size 5381 lines 147 hunks 9 files 2
KAT_RC=0 (28/28 blocks; A68 32/32 incl. A108 guard; tools/stockparity_kat_a68.c sha 21638c454ea21a065e1e8951cf8522398edad77ec90d8092c2c35deb7f8e14d2)
harness 55/55 PASS
