# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round455/fix55; module dcd3a51c)

STATUS: host-only driver change (NO firmware/device/box contact; fix55 = audit-B1 fix on the fix54 V1
deferred path - busy-path no-inline + latest-wins follow-up).  Base tree = A118 (module 6de1b06c...).
Current module **dcd3a51c...** (2,343,240 B, **params 117**); strip-debug deploy **fbfb0c03...**
(732,816 B).  NO new params (117 unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**69832f41...**, 222,020 B / 5248 lines / 106 hunks / 20 files, +4231/-122).

## 0. Round454 audit B1 evidence and this fix

a51-verify round454: hi5622_data_tx_cls5_repost() deferred only when
`hi5622_cls5_rp_delay_ms && !d->cls5_rp_busy`; otherwise it called hdtx_cls5_repost_run() INLINE.
`cls5_rp_busy` is set only inside the worker after it takes the pending buffer, so any new committed
msg1 arriving while the deferred worker was running (or in the clear-pending -> set-busy window)
executed an IMMEDIATE class-5 re-post from the msg1 carrier - violating V1's 'no back-to-back from
the same call stack' and making dfr counts misleading.

**Fix55: busy-path fix with explicit latest-wins semantics.**
1. **No inline re-post when deferred:** when `CLS5_RP_DELAY_MS > 0` the public entry now NEVER calls
   hdtx_cls5_repost_run() from the msg1 carrier.  The inline path exists only when
   `CLS5_RP_DELAY_MS == 0` (fix53 semantics byte-identical).
2. **Latest-wins follow-up:** the MPDU is always copied into the single pending buffer under
   `d->lock` (latest msg1 wins).  If the buffer was already pending (queued or the worker is running),
   the overwrite is counted as ONE bounded follow-up (`cls5_rp_follow++`) instead of a silent drop or
   an inline re-post; the worker runs at most **2 bounded passes** per work item (current + one
   follow-up), no loops.
3. **Honest dfr counters:** `defer` = schedules accepted, `defer_run` = worker runs,
   `follow` = latest-wins follow-ups stored; cls5h now ends with **`dfr=%u/%u/%u`** so a fire can
   verify scheduled/run counts with NO inline re-posts.
4. Bounds unchanged: single work item, MPDU kmalloc copy (no lifetime race), min(delay,20) ms,
   committed-safe A115 additional bounded transmission, existing g0-id6 family only, no new register
   addresses/writes, INIT_WORK + cancel_work_sync, pending under d->lock.  CLS5_CTL7 stamping still
   only on the re-post.  params 117.

## 1. Expected first-fire reads (round455)

* **CLS5_MGMT_CLASS=1 + WEDGE_RECOVER=1 + WEDGE_WHEN=1 + CLS5_CTL7=1 + CLS5_RP_DELAY_MS=5:**
  cls5h keeps `st>=nrp>=1`, `rpctl=01/00/50`, and shows `dfr=<scheduled>/<run>/<follow>` with
  `run == scheduled` (each accepted schedule ran once) and **NO inline re-posts** when the worker was
  busy; follow-ups are visible in the third counter.
* Then the decisive question: do `cls5q` pre/post ring words / `ev` delta / `cls5` anchor node
  (`rw=1`) move?  YES => class-5 submit entered -> **A69 eapol_to_client>=1** (0x888e PPDU) ->
  client msg1/msg2 -> hostapd msg3 -> 4-way.  Still flat => cadence is not the blocker either ->
  **A112-4 firmware-side instrumentation** next.
* **Defaults 0:** byte-identical to fix53 (inline path, `dfr=0/0/0`).

## 2. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=117;
  module dcd3a51c1a75abb63d236226bf5ec4a9a9a546dd83c065695e1efb8a69c608ff 2343240 B,
  deploy fbfb0c03c7a045c7e7123ab85478d4d96140fd8f295cd597ee306b3b73859a8c 732816 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix55/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 112/112 (new fix55 guard: busy-path no-inline + latest-wins follow-up + counters; fix54 clause
  adjusted), A60 PASS, A56 24/24; harness 55/55.
* Patch 0088: 222,020 B, 5248 lines, 106 hunks, 20 files, +4231/-122; fwd/rev identical
  (build/audit/a118fix55/).

## 3. Pins

new module  dcd3a51c1a75abb63d236226bf5ec4a9a9a546dd83c065695e1efb8a69c608ff 2343240 B 117 params
new deploy  fbfb0c03c7a045c7e7123ab85478d4d96140fd8f295cd597ee306b3b73859a8c  732816 B
patch 0088  69832f413547ddac2973e870545dc7a7b32c07ef6a560d3aae98dc5abf09d3e9 222020 B
            5248 lines 106 hunks 20 files +4231/-122
KAT full 28/28 exit 0 (A68 112/112; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A59/A60/A112 decodes; fix43 memo sha ab0b2808; fix51 decode memo sha
df8b0a6b; D256/D258/D259/D261/D264 owner approvals; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
