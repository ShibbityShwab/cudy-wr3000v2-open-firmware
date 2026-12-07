# A55c - rate_probe call-site gate fix (value 2 still never armed)

STATUS: host-only. Only the two remaining call-site conditions in hi5622_data_tx.c are changed; params stay 108 (no new param); default 0 = accepted line byte-identical; no wire/parameter/register/firmware change; witnesses unchanged/read-only; trigger placement unchanged.

## 1. Root cause [V]
The A55b fire (round310-a55b) had a VALID AP + client associated (A52 PASS/VALID-AP=1, msg1 posted 4x) but still reported tx-witness probe: sent=0 posts=0 with rate_probe=2. The A55b fix covered the two INNER gates (hdtx_rate_probe_do / hdtx_rate_probe_msg1) but not the two CALL SITES that invoke them:
- hi5622_data_tx.c:482 in hi5622_data_tx_peer_set(), after the "unicast data queue key armed" log:  if (hi5622_rate_probe == 1u) hdtx_rate_probe_do(d, user);  -> with value 2 the guaranteed pre-msg1 post never ran.
- hi5622_data_tx.c:681 in hdtx_send(), before the msg1 witness:  if (hi5622_rate_probe == 1u && is_eapol && eapol.msg == HDTX_EAPOL_MSG_1) hdtx_rate_probe_msg1(...);  -> the msg1 witness/late-fallback never ran for value 2.
So all four runtime gates must accept 1 AND 2: :482 (peer_set call site), :533 (do), :599 (msg1), :681 (msg1 call site).

## 2. Why the A55b guard missed it
The A55b guard only counted the inner "rate_probe != 1u" form (and required >=2 gates with the >2u form). The two call sites used the positive "== 1u" form, which that guard did not look for, so the stale comparisons survived the guard AND the fire.

## 3. Fix (minimal; no other change)
- :482 peer_set call site:
    if (hi5622_rate_probe == 0u || hi5622_rate_probe > 2u) {
        /* rate_probe off/invalid: no provocation at the peer binding */
    } else {
        hdtx_rate_probe_do(d, user);
    }
- :681 first-msg1 call site:
    if (!(hi5622_rate_probe == 0u || hi5622_rate_probe > 2u) && is_eapol &&
        eapol.msg == HDTX_EAPOL_MSG_1)
        hdtx_rate_probe_msg1(d, peer_found && csta ? csta->aid : 0u);
With this, all four runtime gates accept 1 and 2 (0 = skip, >2 refused by hi5622_ba_rate_probe/once, unchanged); the one-shot flags, msg1 witness + scheduled late fallback, value-aware summary text, and the trigger placement (peer_set after user_add and before the cfg80211 notify/msg1) are unchanged.

## 4. Strengthened guard (run-kat.sh)
The A55b guard block is replaced by the A55c runtime-gate guard: it strips comment lines, then fails if ANY runtime rate_probe ==/!= 1u gate remains in hi5622_data_tx.c, or if fewer than four gates carry the 0-skip/>2-refuse form. It also asserts all four known gates accept both 1 and 2. Result this build: PASS - 0 bare ==/!= 1u runtime gates; 4/4 gates accept values 1 and 2.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=108. Module 57ca55d40c7f57b03ebf0761101a9b2163cd1174ef1bec1f20d3b77f25df3bf6 (2,039,056 B); strip-debug deploy de420aac29b219cfee151c9fa4a6f66f3ef1e78e39112a3ecf747bafd8d0b960 (616,284 B).
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27 unchanged; A55c strengthened guard PASS; host frame/gate harness 55/55.
- Patch 0033: 988 B, 24 lines, 2 hunks, 1 file (hi5622_data_tx.c); base 80a18e169d6ac678eb5e0316ffa11b55e3cfc38ec78d9baae9e9e0c6307b8865 -> edited f50a0281768126ce8875f65d853248918f991dd4a4cd5bad9f07cdf6211dc43a; forward/reverse identical; git apply --check OK.
- Default-off proof: rate_probe=0 makes both call sites skip (no provocation), the accepted line is byte-identical; no device writes/register/firmware/wire change; witnesses read-only.

## 6. Fire plan (round311-a55c, owner-side)
Line: the A55b package + this module (params 108); fire line unchanged (A54b/A55 lineage + rate_probe=2 first + AP_MLME_USER_RATE_IE=5 per decode F5a; the package A51/A52 gate must expect urie=5 - see the A55b report section 3).
Expected with rate_probe=2: the peer_set trigger now runs (data_tx dmesg: "rate_probe BA/rate-install provocation AID 1 posted (data-tx trigger, one-shot; posts=1)", value-2 summary "g0 0x0A 44 B install only (no 0x0B)"), data_tx_status tx-witness probe sent=1 posts=1 rc=0, and W3B/W3B-ext f1=0x02, ff=0x02, +0x103=0x01, +0x106=0x0040, +0xFC=0. Then rate_probe=1 as the pair control. PASS-STEP unchanged: client EAPOL-Key RX>=1 AND msg1 completion>=1.
