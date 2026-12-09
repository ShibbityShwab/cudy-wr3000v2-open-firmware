# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round419/fix27; module a519ff2d)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **a519ff2d...** (2,292,552 B, 111 params); strip-debug deploy
**76ca9e7a...** (711,916 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **790f231f...**, 136,125 B / 3290 lines / 94 hunks / 20 files, +2377/-119).

## 0. Client-association evidence and this amendment

The next wall is CLIENT ASSOCIATION: on client-assoc-failing boots the client kernel's auth/assoc
attempts time out while the hostapd mgmt TX paths work - A69 shows **auth_from_client=20 vs
auth_to_client=2** and **assocresp_to_client=0** (the AP's auth/assoc responses mostly do not reach the
client, even though the driver commits/posts them and hostapd gets ack=1).  This is a partial-DELIVERY
problem, the same shape the fix17 extended bounded re-posts converted for the EAPOL mirror.

**Fix27:** bounded DELIVERY DUPLICATION of the host-SME MGMT TX frames that decide a first association:
* after a **successful committed** auth-response (subtype 0x0b) or assoc-response (0x00/0x01/0x10) post,
  the driver re-posts the **same wire copy (same seq_ctrl)** up to **2 extra times**, 5-10 ms apart;
* committed-safe: these are explicit bounded additional transmissions of an already-committed frame -
  the normal path never re-commits after A115 committed (a committed announce-poll failure counts and
  stops);
* gated to **ap_mlme=2 host-SME** (`hap_mlme_host_sme`) and those subtypes only; a hard per-frame cap
  of 2 (no unbounded loop);
* deciders on their own compact status line (emitted first):

      mgmt_dup: posts=%u skip=%u fail=%u

  (posts = additional committed re-posts, skip = host-SME mgmt frames outside the first-assoc subtypes,
  fail = re-post refused) plus a rate-limited dmesg line.
Everything else stays: A27 fill, host-SME gate, body-sanity guards, bounded 3-attempt pre-commit
retries, A115 committed-safe, EAPOL carriers user=0 (fix22/23/24), fix17 re-posts, start_ap G18
retry/txclass (fix26), parity/params 111, no extra firmware/register writes.

## 1. Expected first-fire reads (round419, repeat fires)

1. **`mgmt_dup: posts>0 skip=... fail=0`** during the first-association window (auth response 0x0b and
   assoc response subtypes); dmesg "host-SME mgmt delivery duplication subtype=0x..".
2. **A69 shift:** `auth_to_client` rises towards `auth_from_client` (was 2 vs 20) and
   **`assocresp_to_client>0`**; the client kernel stops timing out its auth/assoc attempts.
3. Client associates -> hostapd processes the assoc (hostapd_new_assoc_sta, EAPOL msg1) -> the WPA3 chain
   (radiating boot): A69 eapol_to_client>=1 (153-B FromDS), client EAPOL-Key msg 1/4 -> msg2 -> hostapd
   msg 3/4 -> AP-STA-CONNECTED, AUTHORIZED found=1, client CTRL-EVENT-CONNECTED.
4. Discrimination: mgmt_dup_posts=0 => no committed auth/assoc response was seen (check the mgmt TX
   posts row / subtype gate); fail>0 => the H2D gate refused the duplicates (coalescing window, expected
   transiently); duplicates present but delivery still low => the loss is beyond the H2D post (MAC/air,
   compare the fix26 txclass boot-class deciders).

## 2. Implementation (patch 0088: 20 files, +2377/-119 lines, 94 hunks)

* hi5622_mgmt.c (fix27): duplication block in the committed-success path of .mgmt_tx (2 extra posts of
  the same wire, 5-10 ms spacing, subtype/host-SME gated), deciders `mgmt_dup_posts/skip/fail`, own
  compact status line + rate-limited dmesg; all earlier mgmt features unchanged.
* hi5622_scan.c/.h (fix26): bounded start_ap G18 config retry + counters; data_tx txclass line.
* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host-SME mode glue (fixes 1..17).
* hi5622_mgmt_logic.h/.c: per-frame ctl_fill builder, guards, 0x01F3 decode; mgmt_fill/mgmt_eapol lines;
  mgmt-path EAPOL carrier (user=0 per fix24).
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h + hi5622_frames_api.h +
  hi5622_vapscan_provider.c: class-5 mirror, re-posts, state/txclass deciders, ctl_fill passthrough.
* No new parameter; params 111; no extra firmware/register writes beyond the bounded duplication.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **a519ff2d734ac82b3d4bda01e5e32c0d1117dbcdc01e1606008a46d37498c5da 2292552 B**
  deploy   **76ca9e7ab4506b3e5d897af27ea1d15c162fc15e011334d23801aaac7c5671c2  711916 B**
* KAT: 28/28 blocks PASS; A68 **79/79** (new A118-fix27 guard: duplication bounded to 2, host-SME +
  subtype gated, same-wire re-post, committed-safe stop, deciders/line), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 136,125 B, 3290 lines, 94 hunks, 20 files, +2377/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix27/.

## 4. Pins

new module  a519ff2d734ac82b3d4bda01e5e32c0d1117dbcdc01e1606008a46d37498c5da 2292552 B 111 params
new deploy  76ca9e7ab4506b3e5d897af27ea1d15c162fc15e011334d23801aaac7c5671c2  711916 B
patch 0088  790f231f1821b8c3b3edcb15d67afa44869e4b8315b0d01c8375e6907c077885 136125 B
            3290 lines 94 hunks 20 files +2377/-119
KAT 28/28 (A68 79/79; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
