# FIRE-RECIPE — the in-driver AP MLME on the accepted H1 2.4 line

**Lane:** `wifi-ap-mlme` (report: [REPORT.md](REPORT.md)). **This lane never fires.** The
Lead fires with the resident bench procedure: bench link PASS, recovery card READY, a human
at the bench, UART capture read-only. **One rung per fresh power-cycled boot; one load per
boot; never `rmmod`.** Inherit every non-negotiable of
[`../wifi-state4/FIRE-RECIPE.md`](../wifi-state4/FIRE-RECIPE.md) H0-H10 (which inherits
`../wifi-rx-chan-fix/`, `../wifi-fw-admit/` and `../wifi-mgmt-carrier/`) and `AGENTS.md`.

**What is under test:** the driver now answers the client's AP **auth** and **assoc**
in-driver (vendor parity) instead of waiting for a hostapd SME that cannot run. The
question for this boot: **does the client's auth get a RESPONSE, then the assoc, then the
4-way (hostapd) and DHCP (dnsmasq)** — all on a boot that still carries the accepted
beacon + admission-record mechanics?

## 0. Pins (host-side gate — STOP if any differs)

| item | value |
| --- | --- |
| **module (fire this)** | `/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko` **332,540 B sha256 `7bd9efa247c3e1078aca12a461ca18a5ecbc9b760c74dbc530b9d348a521aacb`** |
| params | **88** = the 85-param wifi-state4 module + `ap_mlme` + `ap_mlme_user_cfg` + `ap_mlme_verbose` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` ; depends `cfg80211` |
| .text | `87055ecf079d69a32379db1100ab69527345ea3fbe3a08d494a4e9b4cd79c676` (189,300 B) |
| patch | `opensource/docs/incoming/wifi-ap-mlme/patches/0001-wifi-ap-mlme.patch` sha256 `a6e2e438a1843b096dd5e485b540c1a660b57b150b2bb24b5797525a0aaadd6a` |
| base | `/home/shibbityshwab/state4/build/tree-state4` (the wifi-state4 tree) |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B) — **no firmware patch** |
| rollback module | the last accepted H1 module `/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko` (427,868 B sha256 `641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707`) — state4's own rollback; do not mix it with the state4 knob |
| fire line | **the accepted H1 2.4 line** (the doublemac/D1 F1-closed R1 line + `vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1` + `rx_chan_check=0`, `rx_parse=2`, no host role write) with **`state4_post_start=0`** (the `{4}` correction) and **`ap_mlme=1`** (+ `eapol_rx=1 data_tx=1`) |
| PASS | the client's **auth gets a RESPONSE** (`iw connect` reaches *authenticated* / the client says "authentication" done), then **associated**, then the **4-way completes in hostapd**, then **DHCP** from dnsmasq |

Upload the module over `/lib/modules/6.18.60/hi5622_wifi.ko` and the firmware over
`/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin`; verify the shas **on the box** before the
load. A refused/absent artifact is STOP — do not rebuild at the bench.

## H0 — host preconditions (read-only, on the host)

```
tools/bench-link.sh                      # PASS
tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
tools/uart-capture.sh <absolute path>    # BEFORE the boot, read-only
tools/fire-preflight.sh                  # PASS; this fire's RAM-only delivery plan
sha256sum /home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko
    # expect 7bd9efa247c3e1078aca12a461ca18a5ecbc9b760c74dbc530b9d348a521aacb
stat -c %s /home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko   # 332540
modinfo /home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko | grep -c '^parm:'   # 88
sha256sum /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin
    # expect cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1
# the lane's own host gates (they re-derive every pin):
bash opensource/docs/incoming/wifi-ap-mlme/tools/run-kat.sh   # 111/111 + default identity PASS
bash opensource/docs/incoming/wifi-ap-mlme/tools/pin.sh       # ALL PINS PASS
```

STOP if any pin differs.

## H1 — fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push and verify:

```
tools/rscp.sh /home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko \
    root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
tools/rscp.sh /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin
tools/rscp.sh opensource/docs/incoming/wifi-mgmt-carrier/tools/authrx-probe.sh \
    root@192.168.1.1:/root/authrx-probe.sh
tools/rscp.sh tools/apstart-guard.sh \
    root@192.168.1.1:/root/apstart-guard.sh

ssh root@192.168.1.1 \
    'sha256sum /lib/modules/6.18.60/hi5622_wifi.ko \
              /lib/firmware/hi_wifi/FIRMWARE.PD13R.bin'
    # expect 7bd9efa2...521aacb (module) and cfe24bfb...037b1 (firmware)
```

If `/proc/modules` already lists `hi5622_wifi`, **power-cycle** — never `rmmod`.

## H2 — the load line (the accepted H1 2.4 line + the MLME knobs)

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD13R.bin wifi_block_path=hi_wifi/wifi_block.bin \
    allow_frames=64 frame_gap_ms=100 h2d_send_budget=10 \
    vap_start_first=1 vap_start_mode=1 vap_start_module=0 \
    vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 \
    hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 \
    rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 \
    wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 \
    scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 \
    dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=0 \
    mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0 eapol_rx=1 sta_user_del=0 data_tx=1 \
    data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 \
    cfg80211_auto=1 ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 \
    allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 \
    set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 \
    vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0 \
    state4_post_start=0 ap_mlme=1 ap_mlme_user_cfg=0 ap_mlme_verbose=1
```

Notes:

* **`ap_mlme=1` is the whole lane.** `ap_mlme_user_cfg=0` keeps the per-user family (only
  partly decoded) off; `ap_mlme_verbose=1` gives one dmesg line per handled frame (the
  readout below is greppable either way).
* **`state4_post_start=0`**: the `{4}` hypothesis was corrected by the vendor decode —
  the vendor's AP-UP state is `{1}` and the H1 line itself is the accepted vendor-
  approximate start. Do not set the state4 knob.
* **`eapol_rx=1 data_tx=1`** are the only other changes vs the accepted H1 line: they
  open the existing EAPOL/data netif RX path and the proven dp TX path so hostapd's 4-way
  can run. Keep `data_tx_peer=1`, `data_tx_protect=0`, `txq_publish=1`, `wpa_keys=1`.
* **`sta_ops=0` stays**: hostapd's `.change_station` is served by the MLME's relaxed gate
  (no station-ops ladder needed); `.add_station` stays fail-closed.
* **`allow_frames=64`** budget accounting: the AP-start ladder uses ~15–17 provider
  posts, the MLME's filter post 1, then ~5 per client (g0 id7, 0x07D2×2, assoc rsp, auth
  rsp) → one or two clients fine; a third client could exhaust the budget (counted in
  `frame post` status).
* **latency**: `frame_gap_ms=100` means the auth response takes ~100–200 ms and the assoc
  response ~300–400 ms after the request (the post path waits for the previous announce
  and the gap). That is inside the clients' auth/assoc timers on the bench; if a client's
  assoc times out while `assoc_rsp_tx` increments, **rung 1b** is the same line with
  `frame_gap_ms=20` (the gap is a safety gate, not a vendor requirement).
* If the load is refused for `ap_mlme` (unknown parameter), the box still has the old
  module: power-cycle and re-deploy; do not drop the knob (the rung is the knob).

Knob readback (must be these values; the last four are new):

```
for p in band5g vap5g ap_chan_wait_ms beacon_static desc_table dfs_mode \
         band_start band_start_fallback vap_add_index vap_start_module \
         vap_start_g0 vap_set_mac chan_tx_cali set_mode_event \
         vap_state_syn vap_start_fsm_mode ctx_create_band vap_order_fix \
         vap_two_cycle vap_add_body6 vap_wait_valid set_mac_twice \
         rx_chan_check rx_parse state4_post_start \
         ap_mlme ap_mlme_user_cfg ap_mlme_verbose eapol_rx data_tx; do
    printf '%s=' "$p"; cat /sys/module/hi5622_wifi/parameters/$p; echo
done
    # 1 1 300 1 1 1 1 0 0 0 1 1 1 1 1 1 1 0 0 0 0 1 0 2 0 1 0 1 1 1
```

## H3 — the golden boot ladder (inherit)

Run the `wifi-state4` H3 flow unchanged (golden boot page/state/mask, slot zero
`0x407D0AEC = 0` ONLY — **no host role write**, the pre-AP read-only checks
`0x4082CBF0` byte1 = 0 and `0x40816408` = `0x00174BF0`, then the hostapd AP start).
The AP start must still commit (the ladder's own readbacks are the state4 recipe's).
Then the MLME arms itself at the end of a committed `start_ap`; on success the console
prints, in order:

```
cfg80211: DEVICE AP SME advertised (ap_mlme=1): hostapd device_ap_sme mode - ...
ap_mlme: AP VAP 'wlan0' UP (slot 0, vap id 0, AP, ch <N>, bssid <MAC>, privacy 1, <n> beacon IE bytes): FSM 3 -> 1 (vendor AP-UP state 1); auth/assoc are answered in-driver
ap_mlme: mgmt-subtype filter posted (g0 id1 key 0x02EA, bits 0x3c15 = assoc/reassoc/probe-req/disassoc/auth/deauth/action)
```

Hostapd must log `nl80211: Setup AP(wlan0) - device_ap_sme=1` (this is the gate that
proves the wiphy bits took). If it says `device_ap_sme=0`, STOP: the module did not load
with `ap_mlme=1` or the wiphy flags did not apply.

## H4 — the client test (one client, one attempt)

Use the real client (a phone / the host's `iw` — the mt7921e has been flaky all session,
so the phone is the primary). Watch the console **and** the counters.

```
D=/sys/bus/pci/devices/0000:00:00.0        # resolve from /sys/class/ieee80211/phy0/device
grep -E 'ap-mlme' $D/cfg80211_status
```

Expected evidence, in order:

1. `ap_mlme: AUTH <client> alg 0 seq 1 -> open 30 B posted (TX 1)` — the 30-byte auth
   response went through `hi5622_frame_post` (frame-post counters increment).
2. On the client: the auth completes (wpa_supplicant/iw: *authenticated*; the phone stops
   retrying auth).
3. `ap_mlme: STA <client> ASSOCIATED (AID <n>, <n> IE bytes, new admission): user_add
   g0 id7 + 0x07D2 1->3 + assoc rsp posted, cfg80211 notified ...`
4. hostapd: `STA <client> IEEE 802.11: associated` and the WPA state machine starting
   (msg 1/4 … msg 4/4), then `AP-STA-CONNECTED` / `authorized`.
5. `ap-mlme wire: auth_rsp_tx>=1 assoc_rsp_tx>=1 ... noauth=0 tx_refused=0 last_err=0`
   and `cfg80211_new_sta` was consumed (hostapd saw NEW_STATION).
6. DHCP: the client gets a lease from dnsmasq (the AP netdev bridged as the accepted H1
   line leaves it) and traffic flows both ways.

## H5 — PASS

**PASS = all of:**

* the client's **auth gets a response** from our driver (`auth_rsp_tx` ≥ 1 and the client
  reports authenticated; the `g1 id13` RX counters move across the auth);
* the client is **associated** (`assoc_rsp_tx` ≥ 1, AID assigned, hostapd's NEW_STATION
  path logged);
* **hostapd completes the 4-way** (authorized; `.change_station` accepted — no
  `-EOPNOTSUPP` for the station);
* **DHCP** lease via dnsmasq and one data frame each way;
* every pre-existing gate still holds (golden boot/page/state/mask, beacon on air,
  admission record present, no firmware fault, H2D lane not closed).

Partial results are useful and must be recorded: `auth_rsp_tx` alone proves the MLME
half; assoc alone proves the station-record half.

## H6 — failure signatures (what to do instead of guessing)

| signature | reading | next rung |
| --- | --- | --- |
| no `ap_mlme:` UP line after a committed start_ap | the start_ap refused/the ladder aborted; or `ap_mlme` not 1 | check the param readback, state4 H3 ladder |
| hostapd `device_ap_sme=0` | the wiphy bits were not applied (wrong module / ap_mlme=0) | re-deploy the pinned module |
| `rx_queued`/`rx_parsed` stay 0 while the client retries auth | the firmware is not delivering the mgmt frames to the host | check the 0x02EA post in dmesg, the `g1 id13` frame counters, the RX route/class; then **rung 3** (FSM wire `{3}→0x0124→{1}`) |
| `rx_auth` increments but `auth_rsp_tx=0` and `tx_refused>0` (`last_err`) | the g0 id6 mgmt carrier was refused by the frame-post gate (lane closed / budget / mbox) | read `frame post` status + `hcc_status`; **rung 1b** (`frame_gap_ms=20`) or the budget |
| `auth_rsp_tx`>0 but the client still times out | the auth response is on the transport but not on air (the g0 id6 carrier/TX-control user field is [I]) | record the `0x01F3`/cfg-syn counters; next build = the AID-in-ctl variant |
| `assoc_noauth>0` | the auth node was missed/expired (auth succeeded on a different boot/station, or >60 s gap) | re-run the client auth; check the auth handler line |
| `assoc_rsp_tx`>0 but hostapd never logs NEW_STATION | `cfg80211_new_sta` was not consumed — most often the wiphy bits (§2.2) | verify `device_ap_sme=1`; check `assoc_host` counter |
| hostapd NEW_STATION but no WPA msg1 | the assoc IEs did not ride the event | check the station add line + hostapd debug for "Could not parse elements" |
| 4-way starts but stalls | EAPOL RX/TX path (data plane), not the MLME | `eapol_rx=1`, `data_tx=1` readback; the sta-ops RX counters |
| auth+assoc+4-way OK but no DHCP | the firmware data path for the admitted user (rates/caps) | **rung 2** `ap_mlme_user_cfg=1` (per-user family) |

## H7 — rung 2: the per-user config family (only if the station is admitted but data is blocked)

Same line, `ap_mlme_user_cfg=1`. The MLME then also posts
`0x07D7`/`0x07D1`/`0x07D5`/`0x07D3`/`0x07D4` with the decoded user id and zero elsewhere
(the bodies are [U]; this is a bench experiment, one rung, fresh boot, and record whether
EAPOL/DHCP starts flowing). If it does not, the next build is the firmware-side worker
decode of those five bodies, not another guess.

## H8 — rollback / stop

* The fire is RAM-only (module load + the slot-zero write): no flash, no slot write.
* Rollback = power-cycle and load the previous module (`rxchanfix` artifact, 82 params) —
  a fresh boot is required; never `rmmod`.
* STOP the session on: a firmware fault (new page/mask signature), golden boot failure,
  the H2D lane closing, any attempt to write outside the pinned slot-zero word, or the
  client's auth succeeding while the console shows no `auth_rsp_tx` (that would mean a
  second speaker answered — investigate before touching the line again).
