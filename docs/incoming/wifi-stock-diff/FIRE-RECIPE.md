# FIRE-RECIPE — vendor-parity bodies for the 2.4 GHz AP start

**Lane:** `wifi-stock-diff`. **This lane never fires.** The Lead fires under the
resident bench procedure: bench link PASS, recovery card READY, a human at the bench,
UART capture read-only. One rung per fresh power-cycled boot; one load per boot; never
`rmmod`. This recipe **inherits every non-negotiable of
[`../wifi-ap-mlme/FIRE-RECIPE.md`](../wifi-ap-mlme/FIRE-RECIPE.md) H0–H10** (which
inherits `../wifi-state4/`, `../wifi-rx-chan-fix/`, `../wifi-fw-admit/` and
`../wifi-mgmt-carrier/`) and of `AGENTS.md`. Nothing here adds a new write to a
firmware-owned register; every rung is an H2D frame-value change.

**What is under test.** Our ladder's per-VAP firmware context is left in a different
state than the stock's by one body value (the bandwidth byte, written by two different
frames) and one ordering rule (the VAP-FSM sequence), plus the AP-UP channel re-post
(REPORT §5). The stock's own captured frames give the vendor-exact values (TABLES
T2/T3). The question: with the vendor's values, does the client's **unicast auth get
ACKed/delivered** (the bench's proven drop), and then does the association complete?

---

## 0. Pins (host-side gate — STOP if any differs)

| item | value |
| --- | --- |
| module (accepted `wifi-ap-mlme`) | `/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko` **332,540 B sha256 `7bd9efa247c3e1078aca12a461ca18a5ecbc9b760c74dbc530b9d348a521aacb`** |
| params | **88** (the 85-param wifi-state4 module + `ap_mlme` + `ap_mlme_user_cfg` + `ap_mlme_verbose`); `vap_start_fsm_mode` is present in this list |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B) — no firmware change |
| rollback module | `/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko` 427,868 B sha256 `641518c5…aa3707` |
| fire line | the accepted `wifi-ap-mlme` H2 load line **unchanged** — it already carries `vap_start_fsm_mode=1`, so `0x0065.body[1]` is the derived mode 10 and `mctx[0x0F]` is not clobbered (V1 adds only the bandwidth-byte patch) |
| stock reference | `build/wifi-stock-h2d-census/h2d-stock.log` (the byte values in TABLES T2/T3) |
| gates | `bash opensource/docs/incoming/wifi-ap-mlme/tools/run-kat.sh` (111/111) and `tools/pin.sh` (ALL PINS PASS) **for V1**; for V2–V4 the updated lane KAT must be re-run and carry new vectors for the changed bodies |

All rungs are small source edits in `/home/shibbityshwab/apmlme/tree` followed by the
lane's normal build + KAT + pin procedure (the lane owns that build; this document
specifies the exact edits). Nothing here needs a firmware change or a new register
write. The load line itself is unchanged.

**KAT vectors to add** (body bytes; the 12-byte HCC header, the inherited 8-byte
preamble, the key/len words and the 4-byte `FF` tail are unchanged from the existing
builders, so only the bodies move):

| frame | 2.4 GHz 20 MHz (channel 6) | 5G 80 MHz | wire total |
| --- | --- | --- | ---: |
| `0x0069` set_mode | `{0A,00,02,00}` | `{0A,01,07,00}` | 32 B |
| `0x0065` VAP start | `{00,0A,00,02,00,00,00,00,00,00,00,00}` (arg 0) or `{01,0A,00,02,...}` (arg 1 — both observed) | `{01,0A,01,07,00,00,00,00,00,00,00,00}` | 40 B |
| `0x0124` channel | `{00,01,06,00}` | `{01,07,24,00}` | 32 B |
| `0x0073` state | `{03}` then `{01}` | same | 29 B each |

The stock capture also shows `0x0124 {00,01,06,00}` with `body[3]` uninitialised and
`0x0069 body[3]` uninitialised — the builders must keep those pad bytes 0 (the firmware
does not read them; the KAT uses 0).

---

## 1. RUNG V1 — the bandwidth byte (`mctx[0x12]` = 2)

**Defect:** both writers of `mctx[0x12]` send 0; the stock sends 2 for a 2.4 GHz
20 MHz AP (7 for an 80 MHz 5G VAP) in both `0x0069[2]` and `0x0065[3]`. Our `0x0069`
dev_info itself prints the body as `{%u,%u,0,0}` — byte 2 is hard-coded; the constant
is mislabelled "the vap+0x12 field (0 = AP)" in `hi5622_vap_fsm.h`. Our `0x0065[3]`
is `HI5622_VAP_START_G0_FIELD` = 0.

Exact edits in `/home/shibbityshwab/apmlme/tree`:

| file | symbol / line | current | required |
| --- | --- | --- | --- |
| `hi5622_vap_fsm.h` | `HI5622_VAP_SET_MODE_CFG` | `0u` ("body[2] = the vap+0x12 field (0 = AP)") | a **bandwidth** enum: **2** for 2.4 GHz 20 MHz, **7** for 5G 80 MHz (stock values); rename e.g. `HI5622_VAP_SET_MODE_BW_20`/`_BW_80` |
| `hi5622_vap_fsm.c` | `hi5622_vap_set_mode_plan()` (~line 82) | `out->cfg = HI5622_VAP_SET_MODE_CFG;` | `out->cfg = bw;` — add a `bw` argument threaded from the cfg80211 channel width at the caller (`hi5622_scan.c` ~line 2789, `hi5622_scan_post_vap_set_mode`) |
| `hi5622_vap_start_g0.h` | `HI5622_VAP_START_G0_FIELD` | `0u` | add a `bw` field to `struct hi5622_vap_start_g0_plan`; the builder writes `body[3] = plan->bw` (`hi5622_vap_start_g0.c` ~line 105) |
| `hi5622_scan.c` | `vap_start_g0` step (~line 5075) | only `vgp.state`/`vgp.band` are set | set `vgp.bw` = 2 (2.4 20 MHz) / 7 (5G 80 MHz) |
| `hi5622_scan.c` | `vap_start_g0 post` dmesg (~line 5143) | prints `mctx[0x0e]/[0x11]` | add `mctx[0x0f]` and `mctx[0x12]` |

**Expected frames (2.4 ch6):** `0x0069` body `{0A,00,02,00}`; `0x0065` body
`{00,0A,00,02,00,00,00,00,00,00,00,00}` (arg 0 is stock-valid; the stock shows both 0
and 1).

**Readback PASS:** `mctx[0x0F]=10` and `mctx[0x12]=2` after the mode step **and** after
the VAP start (the added dmesg words). Auth outcome is the bench datum.

**KAT:** update the lane's vectors for the two bodies and the mode-parameter docs; an
unknown width must still refuse before any frame (fail-closed).

---

## 2. RUNG V2 — the VAP-FSM sequence (`0x0073` 3 → 1) and the AP-UP channel re-post

**Defect:** the stock drives `hmac_fsm_change_state(3)` at the top of
`hmac_config_start_vap_ap`, then `hmac_fsm_change_state(1)`; the state-1 transition
first runs `hmac_chan_follow_reset_channel` (posts `0x0124` + `0x015D`) and only if
that succeeded posts `0x0073{1}`. Our ladder posts one `{1}` in the early create group.

Exact edits:

| file | symbol | current | required |
| --- | --- | --- | --- |
| `hi5622_scan_logic.c` | `hi5622_beacon_plan()` create group (~line 795) | `VAP_STATE_SYN` with the module-param value (shipped 1) | post **state 3** here (vendor `start_vap_ap` top); keep a parameter, default 3 |
| `hi5622_scan_logic.c` | plan, after `VAP_STATE_SYN`/`AP_CHAN` (~line 905) | no late state step | add a **state-1** `VAP_STATE_SYN` step after the channel step and immediately before `VAP_START_G0` |
| `hi5622_scan.c` | the late step poster | the retired `state4_post_start` posts state 4 only | post state 1 (the vendor AP-UP); retire the `{4}` rung (already default 0) |
| `hi5622_scan_logic.c` / `hi5622_scan.c` | the channel step | one post | if the late state-1 post does not itself trigger the vendor's channel-follow on our ladder, add one gated re-post of `0x0124` (same body) right before the late `0x0073{1}`; add the `0x015D {bandwidth,0,0,0}` post (2.4 `{01,0,0,0}`) from the same step |

**Readback PASS:** dmesg shows `0x0073{3}` before the channel step and `{1}` after it,
immediately before the `0x0065`; `mctx[0x0E]` goes 3 → 1 and the `0x0065` keeps it 1.

---

## 3. RUNG V3 — the `0x0124` body[1] and the second post

**Defect:** our `haf_build_body_chan()` writes `body[1] = p->vap_id` (0); the stock
writes the bandwidth enum (1 @ 2.4 20 MHz, 7 @ 80 MHz 5G). The firmware consumer of
`body[1]` is undecoded [U]; `body[0]/[2]/[3]` map to `mctx[0x11]/[0x10]/[0x13]`. This
byte is vendor-parity, not a proven gate.

| file | symbol / line | current | required |
| --- | --- | --- | --- |
| `hi5622_ap_frames.c` | `haf_build_body_chan()` line ~420 | `body[1] = p->vap_id;` | `body[1] = bw_flag;` (1 @ 2.4 20 MHz, 7 @ 80 MHz 5G — the enum the stock also puts in `0x01CF[1]`/`0x015D[0]`); `body[3]` stays 0 |

The second post is V2's step; this rung only fixes the value.

---

## 4. RUNG V4 — the association family (after the auth is admitted)

Only after V1–V3 make the client's auth arrive. The exact bodies are TABLES T5; the
implementation point is `hi5622_ap_mlme.c: hap_post_user_cfg()` (today gated by
`ap_mlme_user_cfg=0` and sending zeros) and the assoc handler around
`hap_handle_assoc()`:

1. `hap_post_user_cfg()` → post **`0x07D7`** (16 B: 12 B capability record + user id at
   `+12`) and **`0x07D1`** (16 B field map, TABLES T5 #4) right after `g0 id 7` +
   `0x07D2{1}` and **before** the assoc response; then `0x07D3` + `0x07D2{3}` after the
   response; then `0x07D5` (144 B) + `g0 id 8` (168-B body) + `g0 id 5` (16-B body) +
   `0x07D4` (8 B) + `0x07D1` again.
2. `g0 id 8` and `g0 id 5` are direct HCC messages (not config events): 180-B and 28-B
   wire frames, header ids 8 and 5 (TABLES T5 #9/#10).
3. `0x0072`/`0x0140` are **not** required: the vendor senders are debug/diag dump
   functions whose body/length come from the caller [U].

The driver does not have the vendor's `user+0x44..0x57`/`0x12..0x17` bitfields for a
station; fill them from the assoc-request IEs it already parses (HT/VHT/HE caps, rates,
QoS) — the field semantics are in TABLES T5. The user id is the driver's own AID handle
(the same one `g0 id 7`/`0x07D2` already use).

**PASS:** after the auth+assoc, hostapd completes the 4-way and dnsmasq hands out a
lease; the `ap-mlme wire:` status line shows `user_add`, `asoc_syn`, `user_cfg`, `host`
counters moving.

---

## 5. Fire matrix (one rung per fresh power-cycled boot)

| run | configuration | PASS datum | verdict → next |
| ---: | --- | --- | --- |
| **V1** | the accepted apmlme H2 line + the bandwidth-byte patch (module rebuild + KAT/pin gates) | `mctx[0x0F]=10`, `mctx[0x12]=2` after the mode step **and** after the VAP start; the client's auth arrives / hostapd *authenticated* | PASS → V4 (assoc family). Auth still absent → V2 |
| **V2** | V1 + the FSM `{3}`→`{1}` sequence (+ the state-1 channel re-post and `0x015D`) | the `0x0073` sequence dmesg; `mctx[0x0E]=3` before the channel, 1 after; auth outcome | PASS → V4; else V3 |
| **V3** | V2 + `0x0124.body[1]` = the bandwidth enum | the `0x0124` body readback; auth outcome | PASS → V4 |
| **V4** | V3 + `ap_mlme_user_cfg=1` and the exact assoc-family bodies | 4-way completes in hostapd; DHCP lease | the 2.4 campaign closes |
| NEVER | re-run the role write (H14/PD14/PD16/PD17), `rmmod`, or a second `0x0065` post | — | these are the documented beacon suppressors/teardown paths |

Readback pack (all rungs): the two existing lines
`cfg80211: vap_set_mode post: mctx[0x0e]=… mctx[0x0f]=… mctx[0x11]=… mctx[0x12]=…` and
`cfg80211: vap_start_g0 post: mctx[0x0e]=… mctx[0x11]=…` (V1 adds `[0x0f]`/`[0x12]`),
plus the accepted record/pair/beacon readbacks of
`../wifi-ap-mlme/FIRE-RECIPE.md` and `../wifi-vendor-order/FIRE-RECIPE.md`.

---

## 6. What NOT to do (refuted deltas — do not spend a boot on them)

* **`0x00EB`** — the emitter has **no caller** in the 2.5.24 module (TABLES T8). Do not
  synthesize it.
* **`0x02EA` mgmt filter** — **not a stock path**; the stock never sends it and the
  vendor's cfg80211 hook is a stub. Our posting is a superset. Do not remove it as a
  "fix", and do not chase it as a missing message.
* **`g2 id 0x18` MAC-ISR status forward** — runtime per-IRQ service, not a setup
  message, absent from the capture. Do not add it as a bring-up rung.
* **`0x006D` auth mode** — WAL envelope only (no g0 table-A row); it cannot ride our
  carrier. Do not fake a g0 key.
* **`0x07E8` TX cali** — we already send it; the 2.4 body value matches the stock's.
  Only the 5G status differs; out of scope for the 2.4 auth.
* **The `0x0000` MAC value** — the stock generates a locally-administered MAC; the
  beacon BSSID and the firmware identity are self-consistent in both stacks. Not a
  delta.
