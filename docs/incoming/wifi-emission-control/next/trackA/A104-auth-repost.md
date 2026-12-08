# A104 - submit-binding witness + after-AUTHORIZED station/user keying re-post

STATUS: host-only; params 110; no new param; no firmware writes. Decode read: build/audit/a103-submit-decode.md sha 302be244f73716d793ba74c17c8cbeb04e507eb5813005fe6a1a9c5ce4505b8a [V].

## Decode finding (summary)
All class-1 assembler/HAL pre-loop gates are satisfied by A103 (pending=0xA44, valid0=1, usermac correct, AC0-flow=0, class byte lane=1, +0xDF0/+0xDF1 applied) and the MAC class-descriptor ring/doorbell works (direct-EAPOL radiates). The drop is the pre-submit per-station BINDING lookup FUN_000961b6 (CA 0x8F392): it needs req+0x2D in 0x40..0x4B and a NONZERO station record at smacobj(0x174BF0)+0x150+4*(req+0x2D-0x30); a correct cfg-0x321 user-MAC at 0x1A8524 does not create it -> returns 0 -> log 0x34A -> no submit. Second candidate: uid->user (logs 0x113D/0x1135).

## Change 1: read-only fw-submit witnesses (hi5622_data_tx.c data_tx_status)
New line (gated by windows_programmed && bar0, fail-safe): `data-tx fw-submit: class=0x%08x/%u vap_f1=0x%08x vap_uid=0x%08x/0x%08x S=0x%08x station_rec0=0x%08x station_rec1=0x%08x vap_4ac=0x%08x ac=0x%02x ring_ctl4=0x%08x ring_ctl5=0x%08x` - reads: class 0x1A6C18 (class=(v>>16)&0xff, expected 1); 0x15CAF8 (vap role/f1); 0x15CAFC/0x15CB00 (uid); S=0x15E408 then S+0x190/S+0x194 (station record deciders, 0xdeadbeef if S invalid); 0x15CEB4 (VAP+0x4AC, low byte); 0x175010/0x175014 (raw ring ctl[4]/[5]).

## Change 2: after-AUTHORIZED re-post (one-shot per station)
- hi5622_ap_mlme.c: new `hi5622_ap_mlme_authorized_republish(c, mac, aid)` - on hostapd AUTHORIZED it re-posts the vendor station/user keying family exactly as at association: g0/id7 user_add (hap_post_user_add) + the two 0x07D2 asoc-state syncs (hap_post_asoc_syn ASSOC then FT), AID from the host station table, band/VAP from the hap context. One-shot per station (hap.auth_repost_done/mac, reset on ap_down/del teardown); counters auth_repost_attempts/ok/fail + last aid; dev_info on success / dev_warn on failure; never aborts, no duplicate posts.
- hi5622_cfg80211_ops.c hi5622_cfg11_change_station: after hi5622_sta_ops_change succeeds, when hi5622_ap_mlme && params->sta_flags_set & STA_FLAG_AUTHORIZED (and mask set), look the station up (hsop_sta_find) and call the republish helper; missing station -> dev_dbg and no crash. The assoc-time posts are unchanged.
- hi5622_ap_mlme.c ap-mlme wire row now also prints `auth_repost=%u/%u fail=%u aid=%u`.

## Tests / pins
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110): module 1d68cc6923e83999a72db1264756ff81b8e09e821b21cc653756e21dc1a18860 size 2171116; deploy 46cb89e823cb65d4d4284e83c5c243f88ba8a32ee8c91d56fae55fc33c445bb3 size 661080.
- KAT suite KAT_RC=0 (19/19); host harness 55/55.
- Patch 0073: 7212 B, 188 lines, 8 hunks, 4 files (hi5622_data_tx.c, hi5622_ap_mlme.c, hi5622_ap_mlme.h, hi5622_cfg80211_ops.c); sha a57b0e8675b412f7477411496f7470011fc4b9a28ffb36fa730f1ebabffcdd4c; forward/reverse identical + git apply --check OK.

## Expected fire evidence
- fw-submit row before/after: station_rec0 (S+0x190) 0 -> nonzero after auth_repost ok>=1 (proves the binding record was created); class=.../1; vap_4ac byte+2 shows AC-flow state; ring ctl4/5 visible.
- ap-mlme row auth_repost=1/1 (attempt/ok) after hostapd AUTHORIZED; dmesg "AUTHORIZED re-post ... OK".
- If fixed: submit counter moves per data post; monitor FromDS Protected CCMP data to the client; client link RX rises; ping both ways.
- If S+0x190 stays 0 after auth_repost ok: the witness proves the decode and the next lever is the smacobj station-table creation itself (not the keying frames).

## Pins
module 1d68cc6923e83999a72db1264756ff81b8e09e821b21cc653756e21dc1a18860 size 2171116 params 110
deploy 46cb89e823cb65d4d4284e83c5c243f88ba8a32ee8c91d56fae55fc33c445bb3 size 661080
patch 0073 a57b0e8675b412f7477411496f7470011fc4b9a28ffb36fa730f1ebabffcdd4c 7212 B lines 188 hunks 8 files 4