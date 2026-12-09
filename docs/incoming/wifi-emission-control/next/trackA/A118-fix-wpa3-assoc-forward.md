# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round409/fix17; module 86d2be04)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **86d2be04...** (2,282,768 B, 111 params); strip-debug deploy
**1217e355...** (707,008 B).  NO new module parameter (ap_mlme=2 = host userspace AP-SME mode); params
111; ap_mlme=0/1 paths unchanged.  Patch 0088 (sha **4e85a067...**, 114,235 B / 2762 lines / 83 hunks /
16 files, +1952/-111) covers the mode-2 glue and fixes 391..409.

## 0. Evidence chain and this amendment

Radiation of the direct class-5 EAPOL mirror is BOOT-DEPENDENT: radiating rounds 398/405/407, silent
400/401/402/404/406/408.  Key milestones: round398 (fix7) radiated the first WPA3 msg1; round405
attempt2 (fix13) radiated via the A27 g0-id6 **class fill on the FALLBACK re-post** (A69
eapol_to_client=1, fromds_client=1, min=max=153); round407 (fix15) radiated 2 frames (min=max=155,
QoS fc=0x8802); **round408 (fix16) did NOT radiate** with post_ok=7 post_committed=11 post_retries=5
fallback_reposts=4 ctlfill_initial=5, A69 eapol_to_client=0.  The radiation therefore depends on post
STATE/TIMING, not only on the class fill.

**Fix17 (this amendment):**
1. **Extended bounded re-post sequence.**  After a committed unicast unprotected EAPOL mirror post the
   driver now performs up to **3 re-posts per frame** (the first after the 20 ms event window, then 50 ms
   apart) under a hard **per-fire cap of 6 re-posts total** (`HDTX_MIRROR_REPOST_PER_FRAME=3`,
   `HDTX_MIRROR_REPOST_LATER_MS=50`, `HDTX_MIRROR_FALLBACK_MAX=6`).  Each re-post carries the A27
   ctl fill on the copied wire and is committed-safe: A115 keeps a COMMITTED post from being "retried" -
   these are explicit bounded extra transmissions (documented), duplicates harmless for EAPOL per
   hostapd replay/dedup.  The initial post and the 8x3-8 ms pre-commit retry are unchanged.
2. **Bounded post-time state-correlation deciders** (read-only, rate-limited): the row now carries
   `post_state{inflight,pending,out0,ready_ms,ap_ms}` (frame-post coalescing state, wire-ready poll
   time, ms from AP-ready to the post) and a **4-deep outcome ring** `ring=a,b,c,d` packing
   `seq<<24 | committed<<16 | fill<<8 | 0x01F3 events` for the last posts - the radiating vs silent
   boot comparison can now be made at post time.
3. The 0x01F3 stream stays **diagnostic only** (no demonstrated per-frame completion for the direct
   DATA leg).
4. Bounded/committed-safe: 8-attempt pre-commit retry, 60 ms A107 priority wait, unconditional filled
   fallback (now up to 3/frame, 6/fire), data path unchanged; ap_mlme=0/1 + WPA2 unchanged; params 111.

## 1. Fire evidence summary

| fire | module | radiation | reading |
| --- | --- | --- | --- |
| round398-a118fix7 | 19714a4b | YES (eapol_to_client=2, 153-B) | direct mirror carrier works |
| round400/401/402/404/406/408 | ..16fad579/24725d25/f8e22a7c | NO | boot-dependent post state; fallback fill helped 405 but not 408 |
| round405-a118fix13 | eb1d3de5 | YES via FALLBACK re-post (153-B, ctlfill_posts=4) | A27 class fill is the unlock when the post state cooperates |
| round407-a118fix15 | (fix15) | YES (2 frames, min=max=155, QoS fc=0x8802) | fill + timing |
| round408-a118fix16 | (fix16) | NO (ctlfill_initial=5, fallback_reposts=4) | radiation is state/timing dependent |
| next round409 | **86d2be04** | acceptance: extended re-post sequence + state deciders; msg1 on air in the first window; client msg1/msg2; hostapd msg3; 4-way/AP-STA-CONNECTED/AUTHORIZED found=1/client CTRL-EVENT-CONNECTED | section 4 |

## 2. Implementation (patch 0088: 16 files, +1952/-111 lines, 83 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u; gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split (ap_mlme==1 device AP SME; ap_mlme==2 FULL_AP_CLIENT_STATE only).
* hi5622_ap_mlme.c: host-SME mgmt forwarding + assoc-IE cache; provisioning helper (fast resume,
  pre-commit retries, user_add -> 0x07D2 1/3 -> per-user cfg family with retries for all six bodies +
  band-ctx -> per-station 0x00E3 -> 0x014D); completeness flag + fast-path/AUTHORIZED repair.
* hi5622_mgmt.c/.h + hi5622_mgmt_logic.c/.h: 0x01F3 exact decode + ring + labelled dmesg (diagnostic
  only); portable EAPOL fill/body sanity guard (LLC at frame offset 24, fix14b).
* hi5622_frame_post.c/.h (fix17): read-only `hi5622_frame_post_state_snapshot()` (coalescing state,
  wire-ready poll ms, provider-post gap, ready ok/timeout counters) fed from the bounded wait.
* hi5622_data_tx.c/.h + h2d_send.c: direct class-5 EAPOL mirror - 8-attempt pre-commit retry, 60 ms A107
  wait, rotating cookie, 0x01F3 correlation diagnostics, A27 class fill on the initial post AND every
  re-post, **extended bounded re-post sequence (3/frame, 6/fire)**, post-time state deciders + outcome
  ring, uid/fc/kick deciders, shared `struct hdtx_mirror_diag`.
* No firmware/register writes beyond existing H2D frames; no new parameter; params 111.

## 3. Configs / fire line

hostapd WPA3-SAE config unchanged (key_mgmt=SAE, ieee80211w=2, sae_pwe=0,
psk="CHANGEME-lab-only!").  Fire line = audited A33 line + AP_MLME=2; round398's line (CLIENT_EARLY=1)
is the radiating template.  Wrapper: restrict A69 data census to our BSSID/client; print direct-eapol
post/prio/txdone/txframe/fallback/ctlfill/repost/post_state/ring deciders, a34 eapol{... kick},
data-tx eapol probe_state/peer_drop; keep labelled 0x01F3 dmesg + hostapd -s capture; client-restart
loop covers PMKSA desync.

## 4. Expected first-fire reads (round409, in order)

1. SAE completes; provisioning complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0; rate cfg ok).
2. **Extended re-post + state deciders:** direct-eapol row shows `fallback_reposts` up to 6/fire and
   `repost_later>0` (re-posts beyond the 20 ms window), `ctlfill_initial>=1`, ctlfill_body_bad=0,
   and `post_state{inflight=0x0 pending=0x0 out0=0x00000000 ready_ms=<n> ap_ms=<n>}` plus
   `ring=...` entries (seq/committed/fill/events packed) - compare radiating vs silent boots on these.
3. **EAPOL msg1 on air:** A69 restricted to our BSSID shows the 153-B FromDS EAPOL to the client in the
   first-msg1 window (round405/407 reference); client logs EAPOL-Key msg 1/4 and sends msg2 (wrapper
   restart loop).
4. hostapd receives msg2 -> **msg 3/4**; 4-way completes: hostapd PTKINITDONE / **AP-STA-CONNECTED**,
   change **AUTHORIZED found=1** (A104 repost), client **CTRL-EVENT-CONNECTED**, then A69 protected mgmt.
5. Discrimination: no msg1 on air with all 6 re-posts committed and post_state clean -> post state/timing
   is the remaining wall (compare ring entries across boots; next lever is the H2D post phase/class
   consumer decode, not another retry); post_state inflight/pending nonzero -> coalescing window at the
   post moment; ready_ms near the 200 ms bound -> wire-ready pressure; client ignores received msg1 ->
   PMKSA desync (wrapper loop).

## 5. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **86d2be04a26a81073f561f61428efb912c79c85b522584d389f6d2d2096bccff 2282768 B**
  deploy   **1217e355c6200353f36325bee83fe65864cd65eaab089a6e6b8cd20f57853e6a  707008 B**
* KAT: 28/28 blocks PASS; A68 **73/73** (new A118-fix17 guard: extended bounded re-post sequence
  constants/loop, post-time state deciders, 4-deep outcome ring, frame-post state getter; fix11/12/13
  guards updated to the retained strings), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS (cffd1e64...).
* Patch 0088: 114,235 B, 2762 lines, 83 hunks, 16 files, +1952/-111; forward/reverse identical
  (git apply --check/apply/-R; fwd == new tree, rev == base tree) - build/audit/a118fix17/.

## 6. Scope

Only driver files in patch 0088 + lane tooling + report/pins/evidence.  No firmware write, no register
write, no device/fire contact, no build/linux-kbuild/waves/ change, no firewall/box change, no commit.
Params 111; ap_mlme=0/1 unchanged; data path unchanged.

## 7. Pins

base A118 module 6de1b06c... 2230844 B; prior fix modules as pinned before (fix13 eb1d3de5...,
fix14 f8e22a7c..., fix14b 619c91a7..., fix15/fix16 as delivered).
new module  86d2be04a26a81073f561f61428efb912c79c85b522584d389f6d2d2096bccff 2282768 B 111 params
new deploy  1217e355c6200353f36325bee83fe65864cd65eaab089a6e6b8cd20f57853e6a  707008 B
patch 0088  4e85a0670a125c608bacc570e9a73043c9017f2af7b32e81da10c2bda56d757a 114235 B
            2762 lines 83 hunks 16 files +1952/-111
KAT 28/28 (A68 73/73; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
