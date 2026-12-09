# A114 - second, hostapd-independent DP-probe kick at the EAPOL 4-way completion (host)

STATUS: host-only; params 110; no new module param; no firmware/register writes; hi5622_data_tx.c only
(no AP-MLME republish logic change).  Base tree: A113-1 module 0a6943b5 2,215,692 B / 110 params, patches
0083 (A112-fix) + 0084 (A113-1).  Change: patch 0085 over hi5622_data_tx.c.  A114-fix (audit
build/audit/round388-a114-verify.md sha a67d6615, NO-GO B1): the probe path now bypasses ONLY the
hostapd-dependent AUTHORIZATION decision (still requiring a known and bound peer); normal user data
stays gated on authorization.

## 1. Finding this patch fixes (round387-a113 attempt3)

- The client completed the 4-way (A33 msg1=1 msg3=1 connected=1) but the A112 DP-fetch probe never ran:
  fw-probe state=0 (NA), dp_probe_user=0, and the ap-mlme wire row read
  hook{change=4 auth=0 on=4 found=0 repost=0 staflip=0} - i.e. hostapd on the box never delivered an
  AUTHORIZED change_station that boot and the sta_ops authorized edge did not fire either.  Both existing
  A112/A114-1 kick paths hang off that AUTHORIZED edge, so hi5622_data_tx_dp_probe_kick() was never called:
  the probe stayed NA, the A112 cap kept host DP in-flight at the 2-node bound, and the boot was not
  gated/classified - the data path could not proceed.
- The probe must not depend on hostapd AUTHORIZED: the host-visible 4-way completion (the PTK-done-like
  EAPOL accounting that already drives the eapol row's 4_4_like counter) is the second, independent
  trigger.

## 2. A114 changes (patch 0085; hi5622_data_tx.c only; line anchors are the new tree)

1. Factor the one-shot kick into a locked helper hdtx_dp_probe_kick_locked(d, mac, user) (:1884-1900):
   the caller holds d->lock; it records the peer MAC/AID, marks PENDING and schedules the 300-ms probe
   work.  It accepts AID 0 (the probe resolves the peer from the recorded MAC; the AID is only the
   user-ring hint) and is de-duped by dp_probe_state (NA -> PENDING happens exactly once).
2. The existing public hi5622_data_tx_dp_probe_kick() (AUTHORIZED-edge hook in hi5622_ap_mlme.c) is now a
   thin locked wrapper around that helper; its old AID-nonzero rejection is dropped (AID 0 tolerated).
   No AP-MLME republish logic is changed.
3. SECOND TRIGGER: in both TX-completion accounting sites that detect the vendor 4/4-like EAPOL frame
   (hdtx_poll_user :2005 and the second completion path :2240), after d->eapol_4_4_like++ the first
   transition (eapol_4_4_like == 1) calls hdtx_dp_probe_kick_locked(d, slot->da, slot->user) with the
   peer MAC and the slot's user/AID (0 tolerated).  The helper is called with the bucket lock already
   held, so scheduling is atomic-safe; the existing one-shot state machine makes the two triggers
   idempotent (whichever fires first wins, the other is a no-op).
4. No other behavior change: the cap still applies from the moment the probe is kicked (late kick simply
   caps later posts), the probe post path, one-post rule, dfd>=2 pre-check, deciders, and the A112-fix
   fail-closed PASS logic are unchanged.  Data posts are gated exactly as before (state PENDING/NA cap,
   FAILED drop), so a boot where the probe is kicked but the station is still host-side unauthorized
   fails fast (state=3) - the correct clean dud classification for a boot whose driver data gate would
   drop user data anyway.

## 2b. A114-fix (audit round388 B1)

5. B1 [NO-GO fixed]: hdtx_dp_probe_post() uses hdtx_send(..., diagnostic=2).  The old decision passed
   peer_required=hi5622_data_tx_peer (1) and is_eapol=0 for the probe, so an existing but UNAUTHORIZED
   peer returned HDTX_EUNAUTH and the probe work got posts=0 -> nofetch=1 -> state=FAILED - exactly on
   the hostapd-misses-AUTHORIZED boot this trigger targets.  Now the decide call uses
   `(diagnostic == 1 || is_probe) ? 0u : hi5622_data_tx_peer` and `is_eapol || is_probe`, i.e. the probe
   (and the sysfs diagnostic frame) skip only the authorization decision; an explicit check right after
   the decision,
       if (is_probe && (!peer_found || !d->peer_bound)) return -ENOENT;
   keeps the probe fail-closed for an unknown/unbound DA.  Normal user data keeps peer_required =
   data_tx_peer (authorization still required), probe protect stays forced 0, the mirror skip, one-post
   rule, dfd>=2 pre-check, cap, fail-closed PASS and all deciders are unchanged.

## 3. Expected next-fire reads

| boot | fw-probe row | meaning |
| --- | --- | --- |
| hostapd misses AUTHORIZED, client completes 4-way | state becomes 1 (pending) then 2/3, peer_user set (may be 0 if the accounting slot had no user), posts=1 (the probe now passes the gate because the peer exists/bound) | the second kick fired and the probe actually posted; pass => DP lane proven, data proceeds; fail => honest wedge signature (after==before, pool intact) |
| healthy boot (AUTHORIZED edge also fires) | state=2 pass=1, posts=1, rptr +>=1, dfd->0, status==producer | unchanged A112 behavior; first of the two triggers wins |
| wedge boot | state=3 fail=1/nofetch=1, after==before (dfd 2->2, status frozen), dip_probe_drop>0, pool intact | unchanged A112-fix fail-closed signature |
| no 4-way completion and no AUTHORIZED | state stays NA, cap at 2, eapol row shows msg1/msg3/4_4_like | pre-probe boot (client never keyed) - unchanged |

## 4. Tests / pins (host-only)

- Two clean builds (tools/build.sh x2, separate OUT dirs) byte-identical, ALL GATES PASS, CC=64
  warnings=0, params=110, vermagic 6.18.60 SMP mod_unload ARMv7 p2v8:
  module 0d1404070ffbce1f551b8ab84992af69c4cbdc66f461c392ea11f70186c26803 size 2216076
  deploy c06236f16a0bbcff6dfd4ba4647d06127d3580bd6d72c90bc5e29d2ab393619b size 679676
  (strip-debug form keeps .symtab/.strtab; no .debug_* sections).
- Built-module checks: the A114 kick helper/trigger code is in the .ko; 110 params, no new param.
- KAT suite: KAT_RC=0, all 28 run-kat.sh blocks PASS (0 failed, -Werror clean), A68 KAT 38/38 incl. the
  new A114/A114-fix guard (locked helper prototype/wrapper, both eapol_4_4_like==1 trigger sites,
  slot->da/slot->user kicks, AID-0 tolerance = no "!user" rejection, the probe authorization-bypass
  expression, the explicit peer_found/peer_bound check, and the preserved normal-data gate).  A106a/A106c/B1/A106c-ii/A107/A108/A109/A110/
  A111/A112+A112-fix/A113 guards intact; A60 13/13.
- Host frame/gate harness: 55/55 PASS (unchanged A49 harness).
- Patch 0085 check: new file (base = A113-1 tree state), forward/reverse both reproduced byte-identically
  through git apply --check/apply/-R:
  patches/0085-a114-eapol-probe-kick.patch sha
  ebe153f9db6ff0ea869091635fba39883e27f8b3bd967b92e06a1d708d840eb2, 5,003 B, 124 lines,
  4 hunks, 1 file (hi5622_data_tx.c), diffstat +56/-17.

## 5. Scope / untouched

No new module parameter (110), no firmware/device writes, no build/linux-kbuild/waves/ change, no git
commit, no AP-MLME republish logic change, no other file touched.  Only hi5622_data_tx.c changed (patch
0085); KAT test source tools/stockparity_kat_a68.c gained the A114 guard; evidence pin in
evidence/A114-pins.txt.

## 6. Pins

module 0d1404070ffbce1f551b8ab84992af69c4cbdc66f461c392ea11f70186c26803 size 2216076 params 110
deploy c06236f16a0bbcff6dfd4ba4647d06127d3580bd6d72c90bc5e29d2ab393619b size 679676
base hi5622_data_tx.c fca5f523d41db8631ae5cbd8fc7f3a8e1340d1f6407753611523b60e9d038cb5
new  hi5622_data_tx.c 187ef2b40053c4f0e06164e525cd8b128b6cd07029eddf0cf6d0fd0883092993
patch 0085 ebe153f9db6ff0ea869091635fba39883e27f8b3bd967b92e06a1d708d840eb2 size 5003 lines 124 hunks 4 files 1
KAT_RC=0 (28/28 blocks; A68 38/38 incl. A114/A114-fix guard; tools/stockparity_kat_a68.c sha f3b7216a86b6d9b1de9d38c8fd55c8c0e6aa83af8707ce44bed1289bd95235fc)
harness 55/55 PASS
