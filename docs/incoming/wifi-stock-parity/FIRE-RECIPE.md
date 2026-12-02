# FIRE-RECIPE — the stock-parity rung (`stock_parity=1`)

**Lane:** `wifi-stock-parity` (implemented, built, KATed, pinned 2026-11-28). **This lane never
fires.** The Lead fires under the resident bench procedure: bench link PASS, recovery card
READY, a human at the bench, UART capture read-only. One rung per fresh power-cycled boot; one
load per boot; never `rmmod`. This recipe **inherits every non-negotiable** of
[`../wifi-ap-mlme/FIRE-RECIPE.md`](../wifi-ap-mlme/FIRE-RECIPE.md) H0–H10 (which inherits
`../wifi-state4/`, `../wifi-rx-chan-fix/`, `../wifi-fw-admit/` and `../wifi-mgmt-carrier/`) and
of `AGENTS.md`. Nothing here adds a write to a firmware-owned register: every step is an H2D
config-event frame value/order change. No firmware change.

**What is under test.** Our ladder left two per-VAP firmware-context facts at values/order the
stock never has (`../wifi-stock-diff` REPORT §5): the **bandwidth byte** in both writers of
`mctx[0x12]` (ours 0; the stock's 2 for 2.4/20 MHz, 7 for 80 MHz 5G) and the **VAP-FSM
sequence** (ours: one early `0x0073{1}`; the stock: early `{3}`, then the state-1 transition —
`0x0124` channel re-post + `0x015D` 40 M-intol sync + `0x0073{1}` AP-UP state — immediately
before the `0x0065`). The rung also carries the stock's `0x0124` body[1] channel-width enum.
The bench question: **with the stock's values, does the client's unicast auth get
ACKed/delivered, and then does the association complete?**

---

## 0. Pins (host-side gate — STOP if any differs)

| item | value |
| --- | --- |
| base module (the accepted `wifi-ap-mlme` lineage) | `.text` sha256 `87055ecf079d69a32379db1100ab69527345ea3fbe3a08d494a4e9b4cd79c676` (the accepted `7bd9efa2` artifact's code), 88 params — **do not load that artifact as-is: it is fully stripped (no `.symtab`) and cannot load** |
| the lane module to deploy | **round-250 rebuild (adds the `keepalive_shape` F2 arm: 0=auth response byte-identical default, 1=probe response, 2=beacon; 92 params): `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.ko` 1,834,676 B sha256 `d6fca4739c79fb96f6b0216f1ea66f7dba9becac59729b9b3c868c21e70604a5` (unstripped, loadable), or `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` 521,360 B sha256 `c6536119826fe7fb513962cc804b25fed21e2d2bb3f2af255a59bd1a0514e243` (`strip --strip-debug` only, loadable). **round-236 rebuild (the RX-drain MGMT ESCALATION: drained management MPDUs are handed to the D2H delivery chain - ap_mlme/cfg80211 - per lane wifi-emission-control §86.3; carries `keepalive_ms` + the g0-id6 handler `vap_fix_auto`): `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.ko` 1,833,844 B sha256 `5f82228d73b893f38617e0809f777461ce63da825a55f66c44d89554313d475c` (unstripped, loadable), or `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` 521,044 B sha256 `73fa5acd460eeebdf340867ef68b2b95d7acf8c1823d8846a0860249ac81fa9b` (`strip --strip-debug` only, loadable). The round-215 build (1,833,232 B `340c5633…` / strip-debug 520,840 B `e1a9f99c…`) is the earlier pin. Earlier pins (round-212 517,572 B `d7a310ec…` / 89 params; round-213 keepalive-only 519,512 B `bffce0c5…` / 90 params; the pre-round-213 pins) are historical; see `../wifi-emission-control/sustain-arm/README.md`. **Never** deploy a plain-stripped module (no `.symtab` → loader cannot relocate; that is the `7bd9efa2` failure). |
| module params | **92** (the 88-param lineage + `stock_parity` + `keepalive_ms` + `vap_fix_auto` + `keepalive_shape`), vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, `depends=cfg80211` |
| the rung's version pins | module `.text` `0b897abba51acb3c649ade2b4c01462e6105b1ca9516b377d4925771ba36143a`; patch `428ddc30d40110733fdf22bae0a772a79f3c00659cc97391d34475a4097145cb` (14 files) |
| rollback module | `/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko` 427,868 B sha256 `641518c5…aa3707` (inherited) |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B) — **no firmware change** |
| host gates | `bash tools/build.sh` (61 `CC [M]`, 0 warnings, `ALL GATES PASS`), `bash tools/run-kat.sh` (**116/0**), `bash tools/pin.sh` (**ALL PINS PASS 30/30**) |

Deploy-line sanity (host, before the fire): `modinfo <ko> | grep -c '^parm:'` = **89** and
`modinfo <ko> | grep stock_parity` shows the new parameter; `readelf -S <ko> | grep .symtab`
must be non-empty.

---

## 1. The load line — the accepted MLME H2 line **plus one parameter**

The rung is **one knob** on top of the accepted `wifi-ap-mlme` H2 line: append
**`stock_parity=1`**. Everything else stays byte-for-byte the accepted line (in particular
`beacon_static=1 vap_start_g0=1 vap_set_mac=1 set_mode_event=1 vap_start_fsm_mode=1
vap_state_syn=1 state4_post_start=0 ap_mlme=1 ap_mlme_user_cfg=0`).

```
fw_path=hi_wifi/FIRMWARE.PD13R.bin wifi_block_path=hi_wifi/wifi_block.bin allow_frames=64 frame_gap_ms=100 h2d_send_budget=10 vap_start_first=1 vap_start_mode=1 vap_start_module=0 vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=0 mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0 eapol_rx=1 sta_user_del=0 data_tx=1 data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0 state4_post_start=0 ap_mlme=1 ap_mlme_user_cfg=0 ap_mlme_verbose=1 stock_parity=1
```

(the exact one-line form is in [`evidence/fire-line.txt`](evidence/fire-line.txt); the params
count is **67** and every one exists in the 89-param module — checked by `tools/pin.sh`.)

**Chandef requirement (fail-closed).** The rung maps the **real cfg80211 width** and refuses
every width the stock capture never showed. Configure the hostapd AP being started at
**20 MHz (HT20) for 2.4 GHz** (the stock 2.4 GHz capture) or **80 MHz for 5G**
(`vht_oper_chwidth=1`, the stock 5G capture). A 40/160/20_NOHT chandef makes `start_ap` refuse
`-EOPNOTSUPP` **before any frame** with a dmesg line naming the width — that is intentional
(never a guessed byte), not a bug to work around.

The rung is fail-closed on its flow: with the knobs above it is accepted; a missing
`beacon_static`/`vap_start_g0`/`set_mode_event`/`vap_start_fsm_mode`, an armed state-4 /
order-fix / two-cycle rung, or a `vap_state_syn` outside {0,1,3} makes `start_ap` refuse
`-EINVAL` before any frame (the accepted line's `vap_state_syn=1` is admitted and **superseded**
by the stock's forced `{3}` — logged; it is not silently reinterpreted).

---

## 2. RUNG S1 — stock parity on the 2.4 GHz AP (the whole rung)

One fire, one boot, one load:

1. Bench gates: `tools/bench-link.sh` PASS, `tools/recovery-card.sh` READY, human present,
   UART capture armed (read-only), `tools/check-init-shadow.sh` PASS.
2. Deploy the lane module (either loadable form above; verify its sha256 first) per the
   inherited `../wifi-ap-mlme/FIRE-RECIPE.md` deploy procedure (one load per boot, never
   `rmmod`).
3. Load with the §1 line; run the resident AP start (hostapd 2.4 GHz **HT20** ch6, the same
   config as the accepted campaign).
4. Capture dmesg + UART + the client's auth attempt.

**Readback PASS (in this order):**

| # | line (abridged) | proves |
| ---: | --- | --- |
| 1 | `start_ap stock parity ON: width=1 ("20 MHz HT") -> key-0x0069 body[2] / key-0x0065 body[3] = 2 (mctx[0x12]), key-0x0124 body[1] / key-0x015D body[0] = 1; FSM 3 (early) -> 1 …` | the mapped bytes before any frame |
| 2 | `vap_set_mode: posted … body {10,0,2,0} …` and `vap_set_mode post: … mctx[0x0f]=10 … mctx[0x12]=2 …` | **the bandwidth byte after the mode step** |
| 3 | `vap_state_syn: posted … body {3} …` and `vap_state_syn post: mctx[0x0e]=3 …` | **FSM state 3 early** |
| 4 | `start_ap beacon_static plan (17 steps): … ap_chan_repost 40m_sync vap_state_syn_up vap_start_g0 …` | the stock's order |
| 5 | `ap_chan_repost: posted … body {0,1,6,0} …` + `ap_chan_repost post: … channel=6 band=0 … - the channel context holds this band/channel` | the state-1 channel follow succeeded |
| 6 | `40m_sync: posted … body {1,0,0,0} …` | the `0x015D` 40 M-intol sync |
| 7 | `vap_state_syn_up: posted … body {1} …` + `vap_state_syn_up post: mctx[0x0e]=1 …` | **FSM 3 → 1**, the AP-UP branch ran before the start |
| 8 | `'vap_start_g0' posted (40 B, … body {00,0A,00,02,…})` and `vap_start_g0 post: … mctx[0x0f]=10 … mctx[0x12]=2 … (G12 pass …)` | **`mctx[0x12]=2` after the VAP start** |
| 9 | the accepted beacon/pair/record readbacks of `../wifi-ap-mlme/FIRE-RECIPE.md` unchanged | the rest of the ladder still committed |
| 10 | **the client's unicast auth arrives / hostapd logs it `authenticated`**, then the assoc/4-way/DHCP follow the accepted readbacks | the bench datum |

**PASS → next:** auth admitted → the association per-user family (stock-diff V4) is the next
rung (`ap_mlme_user_cfg=1`; out of scope here). **Auth still absent** → capture the full pack,
power-cycle, and report to the Lead with the readback lines 1–8; the rung is the last known
per-VAP delta in the stock census.

**Hard stop / fail-closed aborts** (the driver refuses before the `0x0065`; do **not** re-run
the same boot — power-cycle and analyse):

* `stock parity REFUSED (-EOPNOTSUPP)`: the chandef width is not 20/80 MHz → fix hostapd.
* `stock parity REFUSED (-EIO): the key-0x0124 re-post did not leave mctx[0x10]=channel/mctx[0x11]=band`
  → the state-1 channel follow did not take; the stock would not post the state sync either.
* `stock parity REFUSED (-EIO): the late key-0x0073 {1} did not store mctx[0x0E]=1`
  → the AP-UP branch did not run.
* `vap_start_g0 REFUSED`: the existing 0x0065 gates (G1..G16) as in the accepted recipe.
* any `start_ap beacon_static REFUSED - stock_parity=… is not a valid stock-parity parameter set`
  → the load line and the knobs disagree (see §1).

---

## 3. What NOT to do (inherited + this lane)

* **Never deploy a plain-stripped module.** The accepted apmlme artifact was fully stripped and
  could not load; deploy this lane's unstripped or `--strip-debug` artifact only (pins in §0).
* **Do not add `state4_post_start=1`, `vap_order_fix=1` or `vap_two_cycle=1` to the parity
  fire** — the rung refuses them by design (the stock's late state is `{1}`, not `{4}`, and the
  parity sequence is the create-first order).
* **Do not chase the refuted deltas** (`../wifi-stock-diff` TABLES T8): `0x00EB` (no caller),
  `0x02EA` (not a stock path), `g2 id 0x18` (runtime ISR), `0x006D` (WAL-only, no g0 row), the
  `0x07E8` 2.4 cali (we already send it), the `0x0000` MAC value (self-consistent both ways).
* **Do not re-run the role write (H14/PD14/PD16/PD17), never `rmmod`, never post a second
  `0x0065`** — the inherited beacon suppressors/teardown paths.
* **No register writes**: the rung is host H2D messages only; the driver's reads of
  `mctx[0x0E]/[0x0F]/[0x10..0x13]/[0x190]` are read-only evidence. Never write CA `0x400392F0`;
  never read the RC misc window `0x10161000`.
* Do not fire without the bench gates; one rung per fresh power-cycled boot.

---

## 4. Fire matrix

| run | configuration | PASS datum | verdict → next |
| ---: | --- | --- | --- |
| **S1** | the accepted MLME H2 line + `stock_parity=1` (one module rebuild already pinned) | readbacks §2 lines 1–8 (`mctx[0x12]=2` after the mode **and** after the VAP start, FSM 3→1, the late channel re-post/`0x015D` before the `0x0065`); **client unicast auth arrives/ACKed** | PASS → stock-diff V4 (assoc per-user family). Auth absent → report the pack; the per-VAP stock census is exhausted |
| NEVER | a second load on the same boot, `rmmod`, a re-post of the role write, a plain-stripped module | — | these are the documented teardown/suppressor paths |
