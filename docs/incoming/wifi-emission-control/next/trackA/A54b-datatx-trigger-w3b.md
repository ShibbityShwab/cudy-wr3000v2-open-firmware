# A54b - data-tx BA/rate-install provocation trigger + W3B re-derivation

STATUS: host-only. Two driver-side defects from the A54 fire fixed; same default-off param rate_probe (params stay 108); no new param. Wire/other defaults byte-identical.

## 1. Defect 1 - the provocation event
The A54 report's "posted=0" was an evidence-capture artifact: the A54 hook DID post (a33-early/dmesg.txt 66.895/66.947: "frame post 'rate_probe': g0 id10 ... / g0 id11", posted 60-61/4096, and the A54 posted log at 66.967), but the wrapper greps a28/dmesg + window-all only, which start later. The association tail also races hostapd's msg1 on re-assoc. A54b therefore:
- moved the guaranteed trigger into the data-tx module: hi5622_data_tx_peer_set() (called after user_add and before the cfg80211 station notify -> guaranteed before the first EAPOL msg1; process context, so the H2D posts are legal), one-shot, fail-closed, logs the pair result;
- made the first-msg1 path carry the in-window witness (two lines matching the wrapper patterns, incl. "frame post 'rate_probe' ...") and a scheduled late fallback if the pair was not yet posted (ordering violation logged); the msg1 frame is never delayed or aborted;
- removed the A54 ap_mlme hook so it cannot double-post.
- added hi5622_ba_rate_probe_once(): param gate before arming, one_shot set before posting (no retry on error), EALREADY on a second call.
Exact frames unchanged (A54): g0 0x0A 44 B relay payload 03 01 uid16 tid status0 BAW16@0x0C=64 timeout16@0x10=0; g0 0x0B 20 B payload 00 00 00 00 01 00 00 00. Transport tag/length filled by the driver; existing validator/frame_post path only.

## 2. Defect 2 - the W3B semantics (re-derived)
The A54 fire's W3B bytes were NOT misread: the same fire's aligned "bandstage user cls" row shows W(user+0xF0)=0x00000200 -> +0xF1=0x02 and W(user+0xFC)=0x02000000 -> +0xFF=0x02, i.e. TID0 already carried the mode/flag bytes with +0x106/+0xFC/+0x104/+0x103 = 0. So the decode's "f1=0 until host BA install" premise does not hold for that object/run; the writer is other than the host setter (firmware-internal init/BA path; [U]). What IS re-derived/verified:
- the install cells live in the per-user object at user + TID*0x20: +0xF1 (mode, FUN_00095188), +0xFC (clamped A-MPDU), +0xFF (flag 2, handler 0x5FF64), +0x103, +0x104/+0x106 (u16 status / max(1,BAW)) - fw disasm 0x5FF64/0x95188;
- the A54 witness read these as unaligned byte addresses through 4-byte hi5622_fw_ram_read calls; that is replaced with ALIGNED word reads of the bounded user+0xE0..+0x10F region and pure extraction/formating helpers (hi5622_w3b_extract/format in h2d_send_logic.c/h), printing user_ca, uid, f1/ff/fc/104/103/106/ctx18c and the raw 12-word dump. No byte-lane assumption remains; the row now says exactly what each field is and where it was read. req+0x95/req+0xB4 remain unavailable (request object not decoded - never a guessed value).

## 3. Fire plan (round308-a54b)
Line: the A53/A54 line + rate_probe=1 (frozen levers: A49 lineage, stock_bw20_zero=1, AP_MLME_USER_RATE_IE=2) + this module.
Expected witnesses: sooner dmesg "rate_probe BA/rate-install provocation AID 1 posted (data-tx trigger...)" / "frame post 'rate_probe' summary: g0 0x0A 44 B then g0 0x0B 20 B posted"; W3B row with user_ca/raw dump; probe posts counted in data_tx_status "tx-witness probe: sent=1 posts=2 rc=0". If the pair is consumed: W3B +0x106 becomes 0x0040 (max(1,BAW)) and +0xFF=2; if unchanged, the 0x0A was not parsed or the cells are not the install record (the raw dump decides). D1-D5 as in the A54 report; PASS-STEP unchanged (client EAPOL-Key RX>=1 AND msg1 completion>=1). A51 pre-check/MON_verified/C0 fixes remain with the stager.
