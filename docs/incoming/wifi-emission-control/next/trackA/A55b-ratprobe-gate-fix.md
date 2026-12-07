# A55b - rate_probe caller-gate fix (value 2 never armed)

STATUS: host-only. Only the two data-tx caller gates + the witness/summary text are changed; params stay 108 (no new param), default 0 = accepted line byte-identical; no wire/parameter/register/firmware change; witnesses read-only; trigger placement unchanged.

## 1. Root cause [V]
The A55 fire (round309-a55 attempt 2) had a valid AP + client associated (auth_posts=35, assoc_ok=1, beacon HT20 PASS, prefire PASS) and the peer bind ran ("data_tx: unicast data queue key armed on the station firmware user 1"), but the probe never armed: data_tx_status dts sent=0 posts=0 and no rate_probe dmesg lines.
In the A55 module, hi5622_data_tx.c had two CALLER-SIDE gates that still only allowed value 1:
- :533 hdtx_rate_probe_do():  if (!d || !d->c || !d->c->ctx || hi5622_rate_probe != 1u) return;
- :592 hdtx_rate_probe_msg1(): if (!d || hi5622_rate_probe != 1u || d->rate_probe_reported) return;
With rate_probe=2 (install-only, the A55 F5b mode) both returned immediately, so neither the peer_set trigger nor the first-msg1 witness/fallback could ever post. The A55 KAT tested hi5622_ba_rate_probe_once()/hi5622_ba_rate_probe() semantics but NOT these caller gates, so the regression was not caught. (The A55-edited tree sha was 746736c1acc2d6b24a0d49b7440193908b548c9d251fabd4c51806421b781e1a; the stale guards were the A54b-era lines carried through A55 unchanged.)

## 2. Fix (minimal)
- hdtx_rate_probe_do(): gate is now  if (!d || !d->c || !d->c->ctx || hi5622_rate_probe == 0u || hi5622_rate_probe > 2u) return;
- hdtx_rate_probe_msg1(): gate is now  if (!d || hi5622_rate_probe == 0u || hi5622_rate_probe > 2u || d->rate_probe_reported) return;
  => rate_probe=0 skips (accepted line), 1 and 2 arm, >2 is refused by hi5622_ba_rate_probe/once (unchanged EINVAL).
- The success summary is value-aware: value 2 logs "g0 0x0A 44 B install only (no 0x0B)"; value 1 logs "g0 0x0A 44 B then g0 0x0B 20 B". The one-shot flags, the first-msg1 witness + scheduled late fallback, and the trigger placement (peer_set, after user_add and before the cfg80211 notify/msg1) are unchanged.
- Static/KAT guard added to run-kat.sh: fails the KAT run if any "rate_probe != 1u" guard remains in hi5622_data_tx.c, or if fewer than two caller gates accept 1 and 2. Result this build: PASS (0 stale guards, 2 gates).

## 3. Second blocker (package; no code change here)
The fired package hardcodes the A51/A52 expectation: build/linux-kbuild/waves/round309-a55/assoc-final-fire-lineA.sh line 346 sets A28_URIE_EXPECT=$AP_MLME_USER_RATE_IE, but the A51/A52 gate comparators (and the GATES text) are written for the value 2 body lever (e.g. the A51 urie_expect check is [ "$A28_URIE_EXPECT" = "2" ], and the A52 lever/gate block compares rate_ie_expect=2). The fire line is AP_MLME_USER_RATE_IE=5, so the run was reported A51 GATES gate_fail: urie_value=5 urie_effective=5 urie_expect=5 and A52 RESULT INVALID (fire.log lines 120/154) despite a perfectly valid AP/assoc run. Stager fix: the A51/A52 import/gate block must expect the fired lever value (5), not the hardcoded 2 (and the GATES text should print the fired value).

## 4. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=108. Module 291bf3be39eeee621c6f931c93e5f04c8242f948679865ace0fe8205a8446ddd (2,039,056 B); strip-debug deploy c2ebbc230b7d7791064f5b4bcbc6990424eda6a338128c93a26486050edd10af (616,276 B).
- KATs 116/87/85/65/47/40/35 + A55 27/27 unchanged; A55b caller-gate static guard PASS; host frame/gate harness 55/55.
- Patch 0032: 1,994 B, 46 lines, 4 hunks, 1 file (hi5622_data_tx.c); base 746736c1acc2d6b24a0d49b7440193908b548c9d251fabd4c51806421b781e1a -> edited 80a18e169d6ac678eb5e0316ffa11b55e3cfc38ec78d9baae9e9e0c6307b8865; forward/reverse identical; git apply --check OK.
- Default-off proof: rate_probe=0 makes both caller gates return before any post (the accepted line is byte-identical); the witness code and the trigger placement are untouched; no wire/param/register/firmware change.

## 5. Fire plan (round310-a55b, owner-side)
Line: the A55 line (A54b lineage + rate_probe=1 or 2 + AP_MLME_USER_RATE_IE=5 per decode F5a) with this module (params 108). Run rate_probe=2 first (clean install fingerprint): expect the peer_set dmesg "rate_probe BA/rate-install provocation AID 1 posted (data-tx trigger, one-shot; posts=1)" (value-2 text: install only), the data_tx_status row sent=1 posts=1 rc=0, and W3B/W3B-ext f1=0x02, ff=0x02, +0x103=0x01, +0x106=0x0040, +0xFC=0; then rate_probe=1 as the pair control (0x0B overwrites +0x106 with seq=0 and clamps +0xFC - the A54 interpretation). PASS-STEP unchanged: client EAPOL-Key RX>=1 AND msg1 completion>=1. The package A28_URIE_EXPECT/rate_ie_expect must be 5 for the run to gate PASS (see section 3).
