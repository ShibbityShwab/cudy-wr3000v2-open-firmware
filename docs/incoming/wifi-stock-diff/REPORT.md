# REPORT — the stock's 2.4 GHz AP setup: the complete ordered census, the diff, the fix

**Lane:** `wifi-stock-diff` (HOST-ONLY RE, 2026-11-28). No router contact, no build, no
flash, no git. Writes only under this directory and `/home/shibbityshwab/stockdiff/`.
Inputs (read in place): the vendor host module
`rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` (3,564,728 B, sha256
`de78ec07…c5fd9521`), the pinned firmware `FIRMWARE.bin` (928,920 B, CA = file offset +
`0x40000`), **the stock's own H2D capture**
`<repo>/build/wifi-stock-h2d-census/h2d-stock.log` (1129 records, 86.5 s, 332
length-valid frames + 4 stale-head aliases), our `wifi-ap-mlme` build tree
`/home/shibbityshwab/apmlme/tree` and its accepted fire line. Prior lane decodes are
cited where reused. Grades: **[V]** re-derived here, **[V\*]** prior committed decode,
**[I]** inference, **[U]** needs a device read.

---

## 0. THE ANSWER

The stock's AP bring-up is the byte-exact sequence in [TABLES T2](TABLES.md): create
(`0x0064`, 24-B WAL body, `[6]=0`) → **set_mac** (`0x0000`, 8 B) → set mode
(`0x0069`, 4 B) → FSM state 3 (`0x0073`, 1 B) → channel (`0x0124`, 4 B) → SSID
(`0x0005`, 36 B) → AP config (`0x0127`, 156 B) → VAP start (`0x0065`, 12 B) → per-channel
TX cali (`0x07E8`, 1 B), with the FSM **state 1** transition in between posting the
channel message a second time and the 40 M-intolerance sync (`0x015D`). The stock's own
captured 2.4 frames give the exact values:

* `0x0069` = **`{0x0A, 0x00, 0x02, –}`** — protocol **10 (HE)**, band 0, **bandwidth 2**;
* `0x0065` = **`{0x01, 0x0A, 0x00, 0x02, cookie, 0x00000000}`**;
* `0x0124` = **`{0x00, 0x01, 0x06, 0x00}`** — band 0, bandwidth enum **1**, channel 6;
* `0x0073` = **`{3}`** at the start and **`{1}`** at AP-UP (plus `{0}`/`{4}` for other
  VAP roles);
* `0x0127` = interval 100 / DTIM 2 / RSN+WMM IE slots / mode **`0x0A`**;
* `0x0000` = a generated locally-administered MAC (`?? 11 52 ?? ?? ??`), one per VAP.

Our accepted 2.4 ladder sends the same **ids**, carrier, lengths and most body values.
Two things still differ, and both leave the firmware's per-VAP state at values/order the
stock never has:

* **The bandwidth byte.** Both writers of `mctx[0x12]` send **0**: our `0x0069.body[2]`
  is hard-coded 0 (the constant was mislabelled "the vap+0x12 field (0 = AP)"; the
  vendor fills it with `vap[0x12]`, the bandwidth) and our `0x0065.body[3]` is
  hard-coded 0. The stock sends **2** for a 2.4 GHz 20 MHz AP (7 for an 80 MHz 5G VAP)
  in both frames. That is the only remaining *body* delta in the per-VAP context.
* **The VAP-FSM sequence.** The stock's `hmac_config_start_vap_ap` drives
  `hmac_fsm_change_state(3)` → (channel/ACS checks) → `hmac_fsm_change_state(1)`; the
  state-1 transition posts `0x0124` again (channel follow) plus the 40 M-intolerance
  sync `0x015D`, then `0x0073{1}`, and only then the `0x0065`. Our ladder posts a
  single early `0x0073{1}` in the create group, before the channel/SSID/AP config; the
  AP-UP side effects (`0x4F214`/`0x4E4DC`, per-chip message CA `0xB1E60`) therefore run
  against an unconfigured VAP and are never repeated.

The protocol clobber is **not** live: the accepted `wifi-ap-mlme` H2 line carries
`vap_start_fsm_mode=1` (confirmed in
[`../wifi-ap-mlme/FIRE-RECIPE.md`](../wifi-ap-mlme/FIRE-RECIPE.md) and
[`../wifi-state4/REPORT.md`](../wifi-state4/REPORT.md): *"the accepted H1 line carries
vap_start_fsm_mode=1 (derive HE -> 10)"*), so `0x0065.body[1]` is the derived mode 10
and `mctx[0x0F]` stays 10. (An earlier working note in this lane that the knob was
omitted from the accepted line was wrong; it is corrected here.)

The rest of the diff is either downstream of the admission decision (the per-user
association family, the country/descriptor frame, the steady-state MIB keys) or
bench-only extras with no vendor counterpart (`0x0006`, `0x0242`, the C2 create,
`0x02EA`). The previously suspected deltas `0x00EB`, `0x02EA`, `g2 id 0x18`, the
`0x006D` auth-mode message and the `0x07E8` TX cali are **closed** (TABLES T8); the
`0x0101`/PSD family is the stock's `g0 id 2` alg-config, not a PSD register.

---

## 1. Method (what makes this census trustworthy)

1. **Ground truth = the stock's own ring.** The pair-A sampler capture contains the
   whole AP bring-up of the stock image, so no vendor-send body is guessed: every
   "stock 2.4" value in this lane is read from a length-valid frame the stock itself
   posted. The validity split (node length == frame total; aliases folded; torn records
   dropped) is the committed rule of `../wifi-stock-h2d-census` and was re-applied here
   (local tools, `/home/shibbityshwab/stockdiff/tools/`). Counts: 1129 records, 332
   length-valid + 4 stale-head aliases, 26 distinct config keys, 7 non-key families.
2. **Causal order = the vendor driver code**, not the capture's wall clock: the capture
   covers a wifi restart with two AP managers posting into one VAP lifecycle, so
   inter-message order inside a burst is real but the phase order is taken from the
   emitters (`hmac_config_add_vap_sync_all` → `hmac_config_set_mac_addr`;
   `wal_cfg80211_start_ap` → SSID → auth type → AP config → `wal_start_vap`;
   `hmac_config_start_vap_ap` → FSM 3 → channel → FSM 1 → `hmac_config_do_start_vap`
   → `0x0065`).
3. **Body semantics = the firmware workers** (prior committed decodes, cited): CA
   `0x46394` (0x0065), CA `0x839B4` (0x0069), CA `0x841B8` (0x0124), CA `0x84920`
   (0x0073), CA `0x840B4` (0x0000), CA `0x84DA4` (0x0127), CA `0x449E4` (0x0064).
   The 0x0065 field→`mctx` map is the instruction-level decode of
   `../wifi-beacon-state-0065` TABLES §2; our own `hi5622_scan.c` comment states the
   same map (`body[1] → CA 0xD4048 → mctx[0x0F]`).
4. **Our census = the source of the accepted module**, walked in plan order for the
   shipped knob values, not from memory: `hi5622_beacon_plan()` +
   `hi5622_scan.c` step handlers + the builders, with the exact load line of
   `../wifi-ap-mlme/FIRE-RECIPE.md`.

No register is missed by construction: the vendor AP/MLME path is message-only and the
transport/RX-enable register program is the already-replicated one (TABLES T9). The
firmware's own H2D receive census (table A 217 + table B 88 keys) was used as a
completeness check: every key this lane attributes to the AP/assoc path has a table row
and a decoded worker; keys with a table row but no vendor sender on this path are not
"missing" (they belong to other features).

---

## 2. The vendor's 2.4 GHz AP bring-up — the complete ordered sequence

The full table with triggers and bodies is [TABLES T2](TABLES.md). In one block, with
the stock 2.4 values inline:

```
[userspace WAL cmd 0x0064 / hipriv "vap add", 24-B body: type=2, mode byte [6]=0]
 1. g0 id1 0x0064  create            24 B   (worker CA 0x449E4: copies body[6] -> u8[mctx+0x3E9])
 2. g0 id1 0x0000  set_mac            8 B   (worker CA 0x840B4: VAP identity [mctx+0x190];
                                            since mctx[0x3E9]==0 -> SMAC chain-A branch:
                                            CA 0xBD038 pair A + CA 0xBC830 pair B; no record)
 3. (host only) hmac_vap_sync_add
[userspace WAL cmd 0x0069 / mode]
 4. g0 id1 0x0069  set_mode           4 B   stock: {mode 0x0A, band 0x00, bw 0x02, -}
                                            (worker CA 0x839B4 -> mctx[0x0F], [0x11], [0x12]; FSM CA 0xD4048)
[AP start (vendor AP-up path): hmac_config_start_vap -> hmac_config_start_vap_ap]
 5. g0 id1 0x0073  state_syn          1 B   stock: {3}
 5a. g0 id1 0x0124 channel            4 B   stock: {0x00, 0x01, 0x06, 0x00}
         (the state-1 transition: hmac_chan_follow_reset_channel first)
 5b. g0 id1 0x015D 40M-intol sync     4 B   stock 2.4: {0x01,0,0,0}
 5c. g0 id1 0x0073 state_syn          1 B   stock: {1} - the AP-UP branch: 0x4F214/0x4E4DC,
                                            per-chip msg CA 0xB1E60 (only if 5a/5b succeeded)
     ... the AP-config path (hostapd `.start_ap`; userspace-ordered, either side of 5):
 6. g0 id1 0x0124  channel            4 B   (userspace channel config; first in .start_ap)
 7. g0 id1 0x0005  set SSID          36 B   {len, pad2, ssid[33]}
 8. WAL g2 id0 cmd 0x006D auth mode   4 B   WAL envelope only (no g0 row)
 9. g0 id1 0x0127  AP config        156 B   interval 100, DTIM 2, RSN/WMM IE slots, mode 0x0A, start
10. g0 id1 0x0065  VAP start         12 B   stock: {arg 1, mode 0x0A, band 0x00, bw 0x02, cookie, 0}
[per channel / steady state]
11. g0 id1 0x07E8  TX-cali sync       1 B   stock 2.4: {0x00}
12. g0 id1 0x00D8 / 0x0052 / 0x01CF / 0x015D / 0x003C / 0x006F / 0x000B / 0x00EC /
    0x02BD / 0x02C2 / 0x00E8 / 0x011E / 0x07E7 / 0x07D9 / 0x00F7 / 0x0078 / 0x0079 ...
13. non-key: g0 id2 alg (0x0101) / id12 scan / id22 chan-sync / id29 EDCA / id32 app-IE / id36 BSS color

```

Carrier note: the stock capture's length-valid AP frames are all g0 id1 static keys
(the path the vendor daemon drives and our ladder mirrors); the driver's cfg80211
.start_ap path additionally has the WAL g2 id0 envelope form (0x0124/0x0005/0x006D/
0x0127/0x0065) for the same workers. The two set_mac emitters are the VAP-add helper
(used here: one 0x0000 per VAP immediately after the create) and the netdev
ndo_set_mac_address / WAL path (same key, same 8-B body shape).

The userspace→driver chain for these messages is the cfg80211-op map in TABLES T2c
(`.start_ap`/`.change_beacon`/`.stop_ap`/`.add_key`; `.add_virtual_intf`,
`.add_station`, `.change_station` and `.mgmt_frame_register` are stubs, so the VAP
lifecycle and the station record never go through cfg80211). If ACS is configured the
AP-up path also posts the scan-request family (`g0 id 12`) before the FSM state 1; the
stock capture has one 5G scan request, our ladder sends none.

The two exact bodies that decide the per-VAP firmware context are:

* `0x0069` (worker CA `0x839B4`): `body[0]` → `mctx[0x0F]` protocol, `body[1]` →
  `mctx[0x11]` band, `body[2]` → `mctx[0x12]` bandwidth, then the FSM call.
* `0x0065` (worker CA `0x46394`): `body[2]` → `mctx[0x11]`, `body[3]` →
  `mctx[0x12]`, `body[4..7]` → `mctx[0x444]`, **then `CA 0xD4048(ctx, body[1])` which
  writes `mctx[0x0F] = body[1]`**, then the AP branch (`0xBD114`, `mctx[0x0E]=1`,
  per-link beacon-state build).

---

## 3. The vendor's client-authentication/association path

**Auth (receive side) sends no H2D message.** The AP management frame arrives as D2H
`g1 id 0x0D`, the driver's AP FSM (`hmac_ap_up_rx_mgmt`) parses the auth body,
`hmac_encap_auth_rsp` builds the 30-byte open-system response, and
`hmac_tx_mgmt_send_event` puts it on the mgmt-TX carrier (`g0 id 6`). The pre-association
auth node (20 B, `vap+0xBD8` list) is host memory; it is the ticket the assoc path
requires. No firmware message is sent for a received auth frame besides the response TX
[V\* `wifi-vendor-mlme`].

**Association (receive side) sends the per-user family** in this order
([TABLES T5](TABLES.md)): `g0 id 7` (user add, 168-B body) → `0x07D2{1}` →
`0x07D7` (caps) → `0x07D1` (info) → **assoc response TX** → `0x07D3` →
`0x07D2{3}` → `0x07D5` (rates) → `g0 id 8` (alg) → `g0 id 5` (assoc notify) →
`0x07D4` (security port) → `0x07D1` again. The exact bodies are now decoded field by
field (TABLES T5); the leading `u16` is the driver's user id in every one, and the rest
are the user/capability records the firmware's per-user table consumes.

This whole path is **downstream of the admission decision**: if the client's unicast
auth is never ACKed/delivered, none of these frames is ever reached. That is why the
ranking below puts them below the per-VAP mode/bw/FSM deltas even though they are the
largest missing block.

---

## 4. Our ladder — what it sends now

[TABLES T6](TABLES.md) is the full census. The accepted fire line posts, on the 2.4
VAP: `0x0064` (20-B body, `[6]=0`) → `0x0000` (AP netdev MAC, twice) → `0x0069`
`{10,0,0,0}` → `0x0073{1}` (early) → `0x0124` `{0,0,6,0}` → `0x07E8{0}` → `0x0005` →
`0x0127` → `0x0006` → `0x0065` `{0,10,0,0,0,0}` → `0x0242` → (`0x02EA{0x3C15}` at AP-up),
then on a client assoc `g0 id 7` + `0x07D2{1}` + assoc rsp + `0x07D2{3}`, with the rest
of the per-user family gated off by `ap_mlme_user_cfg=0`.

Two observations from the source walk that sharpen the diff:

1. The module **has** `vap_start_fsm_mode` (88-param list confirmed with `modinfo`)
   and **the accepted H2 load line sets it to 1**; the code path exists to stop the
   `0x0065` clobbering `mctx[0x0F]` (*"with `vap_start_fsm_mode=1/5/6/10` carry the
   wireless mode so a set_mode_event posted earlier is not clobbered back to 1"*,
   `hi5622_scan.c`). So `0x0065.body[1]` is the derived mode 10 on the accepted line
   (`../wifi-state4/REPORT.md` states the same). The protocol clobber is therefore
   **not** live; the bandwidth byte is.
2. The `0x0069` dev_info itself prints the body as `{%u,%u,0,0}` — byte 2 is hard-coded
   0; the field is named "cfg / the vap+0x12 field (0 = AP)" in `hi5622_vap_fsm.h`, but
   the vendor's `hmac_set_mode_event` fills it with `vap[0x12]` (the bandwidth, stock
   value 2 for a 2.4 20 MHz AP). The label is wrong; the byte is a bandwidth. The same
   hard-coded 0 is `0x0065.body[3]` (`HI5622_VAP_START_G0_FIELD`), the other writer of
   `mctx[0x12]`.

---

## 5. THE DIFF and the ranked judgement

The full matrix is [TABLES T7](TABLES.md). Ranked by likelihood of the unicast-auth
drop:

1. **The bandwidth byte**: `0x0069.body[2]` and `0x0065.body[3]` are 0; the stock
   sends 2 (2.4 GHz 20 MHz). Both write `mctx[0x12]` — the mode event first, the VAP
   start last — so our final per-VAP context has the field at 0 where the stock's own
   setup puts 2. This is the only remaining *body* delta in the per-VAP context and the
   last writer is the VAP start itself. Rank 1.
2. **`0x0073` sequence/timing** — the stock drives `3 → 1`, and its state-1 transition
   is the one that posts the channel message again and the 40 M-intol sync; the AP-UP
   side effects (`0x4F214`/`0x4E4DC`, per-chip message CA `0xB1E60`) run with a
   configured channel/VAP. Our single early `{1}` runs them too early and never again.
   Rank 2 (the structural delta: an action sequence at the wrong point of the VAP
   lifecycle is at least as likely to gate an enable-like MAC state as a static field).
3. **`0x0124` at AP-UP**: the missing second post from the state-1 transition
   (the stock's channel context is programmed again at AP-UP); its `body[1]` is the
   bandwidth enum (`1` for 2.4 20 MHz) vs our VAP index, though that byte's firmware
   consumer is undecoded [U]. Rank 3.
4. **`0x0127` field rules** (`[0x8B]` gated on bandwidth not band, `[0x93]` start-only,
   interval placement). Beacon content; cannot gate an auth frame's ACK. Rank 4.
5. **The association per-user family** (`0x07D7/0x07D1/0x07D3/0x07D4/0x07D5`,
   `g0 id 8`, `g0 id 5`) — needed to finish the 4-way/DHCP once auth works; bodies are
   now exact (TABLES T5). Rank 5.
6. **The 2.4 country/descriptor frame `0x00F7`** (136-B stock body, both bands) and the
   steady-state 2.4 keys. Rank 6.
7. **The stock-only non-key families** (`g0 id 2` alg/`0x0101`, `id 12`, `id 22`,
   `id 32`, `id 36`). Rank 7.

Refuted/closed (do not chase): `0x00EB` (sender has no caller), `0x02EA` (not a stock
path — our posting is an extra), `g2 id 0x18` (runtime ISR service, not a setup
message, absent from the capture), `0x006D` (WAL-only, not representable on the g0
carrier), `0x07E8` (we send it; 2.4 value matches), the `0x0000` MAC value (self-
consistent either way), the `g0 id 7` body and `0x07D2` (we match).

### Why these and not the others — the causal filter used

The bench signature is: broadcast probe requests arrive and are delivered (host
counters move, `13` frames), the client's **unicast** auth is never ACKed/delivered,
and every host-writable hard-MAC admission surface already measured (record row, SMAC
pair A **and** pair B, RX-enable registers, class word, mode words) does not change it
[V\* ledger 2026-11-28 19:20/19:45/20:20]. A broadcast frame needs no per-address
admission; a unicast one does. So the remaining difference must be a piece of **per-VAP
firmware state that the MAC's receive classification consumes**, set by a host message
we send with the wrong value or at the wrong point of the VAP lifecycle. The census
found exactly four such frames (grouped as the three ranked deltas above) and they
are all in the AP-start block; the per-user
family, the country frame and the steady-state keys set state that is not consulted
for a pre-association unicast frame. That is the basis of the ranking; the byte-exact
values are stock-observed, not inferred.

---

## 6. The fixes (exact) and the fire

[FIRE-RECIPE.md](FIRE-RECIPE.md) is the deliverable. In short:

* **Rung V1 (zero rebuild, fire first):** the accepted `wifi-ap-mlme` load line **plus
  `vap_start_fsm_mode=1`** (or `=10`). Expected new dmesg:
  `vap_start_g0 body[1] FSM argument = the wireless mode 10 (vap_start_fsm_mode=1) - it
  survives this VAP start instead of the historic byte 1`. Readback: `mctx[0x0F]` = 10
  after the `0x0065` (the state-4 post-read line prints `mctx[0x0F]` when
  `state4_post_start=1`; for V1 read it with the existing FW-RAM probe pack). PASS =
  the client's auth arrives/gets ACKed.
* **Rung V2 (code fix, small):** the two bandwidth bytes (`0x0069[2]`, `0x0065[3]` =
  2 for 2.4 20 MHz / 7 for 5G 80 MHz), so `mctx[0x12]` = 2. Readback: the same probe
  pack, `mctx[0x12]` = 2 both after the mode step and after the VAP start.
* **Rung V3 (code fix):** the FSM `0x0073{3}` early + `0x0073{1}` after the channel
  step and immediately before the `0x0065`; and `0x0124.body[1]` = the bandwidth enum
  (`1`/`7`) with the second post from the state-1 path.
* **Rung V4 (code fix):** the assoc-path per-user family bodies (TABLES T5) behind
  `ap_mlme_user_cfg=1` — only after V1–V3 make the auth reach the assoc.

---

## 7. Honest limits

* The capture's inter-message order is the ring-walk order with 10 ms sampling; the
  phase order here is the driver code's. A stock UART capture or a post-trigger H2D
  trace would pin the wall-clock order exactly [U].
* The firmware field→store map for `0x0065`/`0x0069` is a prior instruction-level decode
  [V\*] plus our own source comment; the *consumer* of `mctx[0x0F]`/`mctx[0x12]` beyond
  the VAP FSM is not decoded to a hardware register in this lane [U]. The ranking is
  therefore "the only remaining per-VAP state deltas", not a proven hardware causal
  chain — but the values are stock-exact, so firing them is vendor-parity regardless.
* The stock capture does not contain a client association; the assoc path census is the
  vendor driver's code path [V] and the bodies are exact, but its wall-clock order on a
  real assoc is a code-order decode, not a capture [V/I].
* The `0x0064` create body beyond `[0]/[1]/[4]/[6]` is `[I]` (the WAL body layout);
  the create worker's consumption of `[12..]` is not decoded. The two fields that
  matter (type, mode byte) are stock-exact.
* Our ladder's `set_mac_twice=1` + mode poke is a bench construct with no vendor
  counterpart; it is not ranked as a defect because the H1/H2 fires needed the record,
  but a later rung should test the pure vendor path (body6=0, one set_mac, no record).
* The stock's `0x0073{0}`/`{4}` and `0x0052`/`0x01CF`/`0x03E4` repeats are part of a
  wifi-restart churn in the capture; only the 2.4 AP values were used.

---

## 8. Files

| file | content |
| --- | --- |
| [README.md](README.md) | lane framing, the answer, the ranked fixes |
| [TABLES.md](TABLES.md) | T1 pins, T2 vendor AP-bring-up census, T3 capture census, T4 0x0127 body, T5 assoc path, T6 our census, T7 diff matrix, T8 refuted deltas, T9 registers, T10 reproduction |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the four rungs: exact fixes, load lines, readbacks, stop rules |
| [evidence/](evidence/) | derived evidence (pins, census, body field maps) |
