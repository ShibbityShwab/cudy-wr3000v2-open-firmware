# A105 - deferred + retried after-AUTHORIZED station re-post (wire-ready discipline)

STATUS: host-only; params 110; no new param; no firmware writes. A104 fire diagnosis: the AUTHORIZED re-post ran synchronously in cfg80211 .change_station through hi5622_frame_post and timed out (-110/ETIMEDOUT) while the HCC/H2D announce from the 4-way/EAPOL mirror traffic was still inflight (dmesg "AUTHORIZED re-post ... FAILED (-110)"; auth_repost=1/0 fail=1 aid=1; user_add=0 asoc_syn=0 at that point).

## Change (hi5622_ap_mlme.c only)
- The re-post is now DEFERRED: hi5622_ap_mlme_authorized_republish() only records (mac, aid), inits a delayed_work once, sets pending, and schedule_delayed_work(0) - no post in the cfg80211 context, no blocking.
- New hap fields: auth_repost_aid, struct delayed_work auth_repost_work, inited/pending/tries flags.
- Workfn hap_auth_repost_workfn(): bounded A103 wire-ready wait (hap_wire_ready: ctx->hcc->hcc.core.mbox_inflight==0 && readl(bar0+hi5622_io_bar0(HI5622_CA_H2D_PENDING))==0; hap_wait_wire_ready: 5 ms x <= 40, returns -ETIMEDOUT), then posts user_add + 0x07D2 ASSOC + 0x07D2 FT; on any failure/-110/-EBUSY it records last_err and re-schedules after 50 ms, bounded to 40 attempts; only the final failure increments auth_repost_fail (with dev_warn); success increments ok, one-shot done, dev_info with attempt count. hap.lock is not held across... (it is held during the posts: the builders use hap.ctx/vap_id but do not take hap.lock; the work is the only poster and change_station only schedules under the lock, so no recursive deadlock - same pattern as the assoc path).
- ap_down: resets done/pending/tries and cancel_delayed_work_sync(&hap.auth_repost_work) outside the hap.lock section.
- Includes: <linux/io.h>, hi5622_hcc.h (same condition fields as A103).
- Unchanged: assoc-time posts, cfg 0x320/0x321/0x322, txq_addr, DP/notify/mirror/protect/peer, fw-submit + fw-decide witness rows, params.

## Tests / pins
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110): module 5810594ae165c290516dd9deed435d43762ac494953dbc202a1e40486d9e8d2d size 2176372; deploy 809582407c418d3f7f3da54847057e0598d22ef71d8d20678aea05566f120560 size 662200.
- KAT suite KAT_RC=0 (19/19); host harness 55/55.
- Patch 0074: 5852 B, 195 lines, 6 hunks, 1 file (hi5622_ap_mlme.c); sha bfa5440ff3cadc7369c89a9e2c55e3ed267b056e006d72808d05b94ea9782ba7; forward/reverse identical + git apply --check OK.

## Expected fire evidence
auth_repost attempts rising (some retries), ok>=1 with fail=0 after the wire drains; dmesg "AUTHORIZED re-post ... OK after N attempt(s)"; fw-submit station_rec0 (S+0x190) nonzero; submit counter moving per data post; monitor FromDS Protected CCMP data; client link RX rises; ping both ways.

## Side observation to watch
A104 fire showed DP slot pool full drops (dropped_full 18->20, quarantined=16) - not changed here (DP logic untouched); watch in the next fire whether the pool recovers once TX submits.

## Pins
module 5810594ae165c290516dd9deed435d43762ac494953dbc202a1e40486d9e8d2d size 2176372 params 110
deploy 809582407c418d3f7f3da54847057e0598d22ef71d8d20678aea05566f120560 size 662200
patch 0074 bfa5440ff3cadc7369c89a9e2c55e3ed267b056e006d72808d05b94ea9782ba7 5852 B lines 195 hunks 6 files 1