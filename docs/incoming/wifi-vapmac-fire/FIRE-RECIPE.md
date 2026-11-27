# FIRE-RECIPE - the Rung 2/3 `vap_state_syn` fire: one 2.4 GHz AP start, PASS = the AP beacons (host scan sees `cudy-ap-test-he`), then the fix fire's `g1 id13 > 0`

**Lane:** wifi-vapmac-fire, 2026-11-28 (turn 2). **This lane never fires.** The
Lead fires with the resident bench procedure: bench link PASS, recovery card
READY, a human at the bench, UART capture read-only. **One rung per fresh
power-cycled boot; no in-place re-post of a consumed frame; one load per
boot.** Inherit **all** non-negotiables from
`../wifi-fire-prep/RUNBOOK-R5.md`, `../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`
and `../wifi-fw-class-patch/FIRE-RECIPE-PD5B.md`: recovery armed, UART
read-only (never write the tty), never write CA `0x400392F0`, never read the
RC misc window `0x10161000..0x1016ffff`, never touch endpoint
`0001:00:00.0`, never `rmmod` after the CPU release, a page/state/mask anomaly
-> power-cycle, no blind flash. **Never post key 0x0065 twice** (the
single-post rule) and **exactly one key-0x0006 per boot**.

## 0. What is under test, where the line stands, and what this fire answers

**The fix fire fired and its RX markers ALL PASSED** [V\*]: `count=1 entry0=0`
in the `vap_start_g0 pre` line, the `vap_set_mac` line posted, G15c / G16 / G17
pass, the band-0 MAC arm `0x40108214 = 0xF`. **The VAP identity fix works.**
But the 2.4 GHz AP does **not** beacon on that boot (host scan = 0), so the
client cannot auth and the delivery measurement (`g1 id13`) is blocked - the
boot is **CLASS C**: the per-link beacon state exists, the MAC is armed, every
host-side step completed, and nothing is emitted.

**Module under test.** `/home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko`
- the combined build (the wifi-beacon-variance series + this lane's identity
post) **plus the turn-2 Rung 2/3 extension**: the two per-VAP messages the
stock sends and our ladder never did, and the key-0x0065 FSM-mode correction:

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **402,872 B** sha256 **`6d39436f483154ebd08c16252b14cb4b24964df53d2715fca409086e6a395828`** |
| params | **73** = the beaconfix3 68 + `ctx_create_band` + `vap_set_mac` + `set_mode_event` + `vap_state_syn` + `vap_start_fsm_mode` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors (`tools/build-vapmacfire.sh`); a clean-tree rebuild reproduces the exact artifact |
| device-free gates | this lane 148/148; the sibling 2.4 + ctx_create_band regression 76/76 |
| KAT | 46/46 (`tools/kat-vapmacfire.sh`) |

**The question.** Does telling the firmware the VAP's mode/FSM state (the
vendor's `0x0069 set_mode_event` and `0x0073 vap_state_syn`, both sent per VAP
by the stock and both missing from our plan) make the 2.4 GHz AP **beacon** on
a boot? If yes, the next step is the same boot's auth stimulus and `g1 id13`.

**New in this artifact (turn 2):**

| knob | values | what it posts |
| --- | --- | --- |
| `vap_set_mac` | 0 (default) / 1 | the key-0x0000 set_mac_addr identity (the fix fire's step, unchanged) |
| `vap_state_syn` | 0 (default) / 1..7 | the key-0x0073 vap_state_syn 29-B frame, state = that value; **state 1 is the AP (type-2) up branch** of the worker (0x84A04), 4/7 are the stock's other observed states |
| `set_mode_event` | 0 (default) / 1 / 5 / 6 / 10 | the key-0x0069 set_mode_event 32-B frame; 1 = derive the wireless mode from the beacon IEs (255->10 HE, 191->6 VHT, 45->5 HT), 5/6/10 = explicit mode |
| `vap_start_fsm_mode` | 0 (default) / 1 / 5 / 6 / 10 | the key-0x0065 body[1] FSM argument: 0 keeps the historic byte 1; 1/5/6/10 carry the wireless mode **so the VAP start does not clobber a `set_mode_event` mode back to 1** |

The two new frames go **right after the key-0x0000 set_mac_addr step** (the
vendor's create -> set_mac -> mode -> state order). With all knobs at 0 the
wire bytes are exactly the previous artifact's.

## H0 - host preconditions (read-only, on the host)

    tools/bench-link.sh                     # PASS
    tools/recovery-card.sh                  # READY (UDP 69, recovery.bin)
    sha256sum /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko
        # expect 6d39436f483154ebd08c16252b14cb4b24964df53d2715fca409086e6a395828
    stat -c %s /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko   # 402872
    modinfo /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko | grep -c '^parm:'   # 73
    sh opensource/docs/incoming/wifi-vapmac-fire/tools/kat-vapmacfire.sh  # 46/46

STOP if any pin differs (wrong build). A fresh power-cycle before the load is
required (`hi5622.main.autoload=0`; if `/proc/modules` lists `hi5622_wifi`,
reboot - never rmmod).

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push the module and the
probe script:

    tools/rscp.sh /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    tools/rscp.sh opensource/docs/incoming/wifi-vapmac-fire/tools/vapmac-probe.sh \
        root@192.168.1.1:/root/vapmac-probe.sh
    ssh root@192.168.1.1 sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
        # expect 6d39436f...395828

**THE FIRE LINE = the previous (passed) load line + `vap_state_syn=1`:**

    insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
        allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 \
        vap_start_first=1 vap_start_mode=1 vap_start_module=0 \
        vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 \
        hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 \
        rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 \
        wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 \
        scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 \
        dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=0 \
        mgmt_tx=0 mgmt_rx=0 sta_ops=0 eapol_rx=0 sta_user_del=0 data_tx=0 \
        data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 \
        cfg80211_auto=1 ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 \
        allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 vap_state_syn=1

Verify the seven knobs that this fire depends on:

    for p in beacon_static vap_start_g0 band_start band_start_fallback ctx_create_band vap_set_mac vap_state_syn; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # 1 1 1 0 1 1 1

Then the proven boot ladder on endpoint 0000 ONLY (prepare/upload/verify/seed/
hcc_arm/hcc_loop/release, release **0x5A5A only**), then **the interface add
BEFORE the C2 pair**, then the C2 pair with **TYPE 1**:

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                   # exactly phy0
    iw reg set US
    iw phy phy0 interface add wlan0 type __ap
        # dmesg: frame post 'user_add': REFUSED (core phase is not ACTIVE ...) - no device write
    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/h2d_ctx_create                 # TYPE 1 (not 3!)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
    cat $D/boot $D/status      # boot page 0x86807FEF / state 1 / mask 0 (golden)

STOP if `ok != 2`, any gate refuses, or page/state/mask is not golden.

## H2 - the 2.4 GHz AP start (the rung)

    ip link set wlan0 up
    sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
    grep -E '^(interface|ssid|hw_mode|channel|beacon_int|dtim_period)=' /etc/hi5622/hostapd-open-ax.conf
        # wlan0 / cudy-ap-test-he / g / 6 / 100 / 2
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log

**Expected dmesg, in THIS order** (the plan is now 12 steps; the only new lines
are the `vap_state_syn` pair - everything else is the fix fire's contract):

    cfg80211: start_ap beacon_static=1 plan (12 steps): vap_add vap_set_mac vap_state_syn desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    cfg80211: vap_add post: index=0 band=0 ctx=0x00119758 ... vap=0x01010f18 bandobject=0x0015ca08 bandlist_count=1 published=0x... (bound, band VAP list count=1 ...)
    frame post 'vap_set_mac': g0 id1 total 36 B in SR0 slot N ... coalesced announce consumed after N polls; ... posted N/32
    cfg80211: vap_set_mac: posted g0 id1 key 0x0000 body <AP MAC> (36 B, field B=0, ...) - the vendor's post-create identity message, before every later VAP message
    cfg80211: vap_set_mac post: vap=0x01010f18 fw_mac=<AP MAC> ctx494=0x... gate3e9=N smac band0 idx0=0x.../0x... band1=0x.../0x... (match - ...)
    frame post 'vap_state_syn': g0 id1 total 29 B in SR0 slot N ...
    cfg80211: vap_state_syn: posted g0 id1 key 0x0073 body {1} (29 B, field B=0) - the vendor's per-VAP FSM state sync (state 1 = the AP-up branch of the worker), right after the mode step
    cfg80211: vap_state_syn post: mctx[0x0e]=1 mctx[0x0f]=N (state landed at mctx+0x0E; the later key-0x0065 VAP start sets mctx[0x0E]=1 again by design)
    frame post 'desc_table' ... / 'dfs_mode' ... / 'ap_chan' ...
    frame post 'ap_ssid' / 'ap_cfg'
    cfg80211: start_ap beacon_static: ap_cfg staged - G15c poll: band+0xdb8=0x00000064 == beacon_interval 100 ... (G15c pass ...)
        # OR the self-heal pair (still exactly ONE 0x0006)
    cfg80211: vap_start_g0 pre: ... count=1 entry0=0 ... (the G1..G13 gates are open; G16 open)
    frame %u/%u 'vap_start_g0' posted (40 B, g0 id1 key 0x0065, field B=0, body {00,01,00,00,...} ...)
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=0 ... (G12 pass ...)
    cfg80211: vap_start_g0 G16 post: ... (G16 pass ...)
    cfg80211: vap_start_g0 G17: ... (the template is published (0x5F450 success))
    frame %u/%u 'band_start' posted (33 B, g0 id1 key 0x0242, subcmd=1 sync start, field B=0)
    cfg80211: band_start post: ... state[1]=2 state[4]=0x00 counter=1 ...
    cfg80211: start_ap band arm evidence (band=0): ... band0: en 0x40108214=0x0000000f ...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (...)
    wlan0: AP-ENABLED

Then the **host observer scan** (the PASS datum for this rung; run it from the
host/observer, not from the box):

    iw dev <OBS> scan freq 2437 2>/dev/null | grep -c cudy-ap-test-he    # expect 1

**PASS (this fire's PASS, in this order):**

1. the dmesg contract above, in order, including `frame post 'vap_state_syn'`
   and `vap_state_syn: posted g0 id1 key 0x0073 body {1}` and
   `vap_state_syn post: mctx[0x0e]=1 ... (state landed ...)`;
2. `count=1 entry0=0` in the `vap_start_g0 pre` line, page/state/mask golden
   `0x86807FEF` / 1 / 0 throughout;
3. **the 2.4 AP beacons: the host observer scan sees `cudy-ap-test-he`** (the
   real PASS - the CLASS C boot becomes class A/B);
4. **then the delivery datum**: with the client able to auth (the same F1 auth
   stimulus), the host `g1 id13 > 0` (or the PD9 counters move).

If the beacon appears but `g1 id13` stays 0, the fire has still fixed the
emission class - record it and hand the delivery residual to the RX line.

## H3 - the Rung 2/3 decision table (one variable per fresh boot)

Fire the base line (H1) with **exactly one** of these changes per boot, in this
order; each rung answers one decode question. Never combine two rungs.

| rung | load-line change | what it tests |
| --- | --- | --- |
| **R2/3-a (the Lead's first fire)** | `vap_state_syn=1` | the AP-up FSM state notice (worker 0x84A04, the only state branch for a type-2 VAP) |
| R2/3-b | `vap_state_syn=4` | the stock's state-4 transition (for an AP type-2 it only sends the per-chip message) |
| R2/3-c | `vap_state_syn=7` | the stock's state-7 transition (same) |
| R2/3-d | `set_mode_event=1` + `vap_start_fsm_mode=1` | the derived wireless mode (expected 10/HE for the open-ax 2.4 config) both in the 0x0069 frame and in the 0x0065 body[1], so the VAP start does not clobber it |
| R2/3-e | `vap_start_fsm_mode=1` alone | **the minimal decode correction**: the 0x0065 body[1] carries the mode instead of the historic 1 (the cheapest single-variable test of the FSM-mode hypothesis) |
| R2/3-f | `set_mode_event=10` + `vap_start_fsm_mode=10` | the explicit HE mode, bypassing the IE derivation if R2/3-d's derivation is refused |
| R2/3-g | `set_mode_event=1` alone | isolation control: the 0x0069 mode is written but the 0x0065 will overwrite it with 1 (expected inert if the clobber analysis is right) |

The decoded reason `vap_start_fsm_mode` exists: the key-0x0065 worker passes its
`body[1]` to the same VAP FSM CA 0xD4048 that the 0x0069 worker calls, and the
FSM stores the argument at `mctx+0x0F` - so a mode posted earlier is replaced
by the VAP start's byte unless the VAP start carries the same mode. The vendor
emitter sends `vap+0x0F` in both frames; we send the historic 1.

The one-time `vap_start_fsm_mode` acceptance note: with the knob at 0 the
artifact is byte-identical to the class-C build's 0x0065 frame; with 1/5/6/10
it writes the wireless mode - a single byte, no structural change, and the
G1..G17 gates are untouched.

## H4 - the read-only probe pack (run after the AP start; no writes, one boot)

Run the deployed script on the box; it needs the committed
`/root/hi5622-bar0read` (O_RDONLY + PROT_READ, refuses the RC misc window):

    ssh root@192.168.1.1 sh /root/vapmac-probe.sh 2>&1 | tee /tmp/vapmac-probe.log

| # | object | expected |
| ---: | --- | --- |
| A1/P1 | `u32[mctx+0x190]` = the VAP record CA, then its 6 bytes (PKTRAM `0x401E8F18/0x401E8F1C` for the bench `0x01010F18`) | equals the host `wlan0` MAC (`match`) |
| A2 | `u8[mctx+0x3E9]` | 2 = the SMAC chain-A branch is enabled |
| A3/P2 | `u32[mctx+0x494]` (firmware RAM `0x407D1BEC`) | the AP MAC's first 4 bytes after the 0x0065 |
| P3 | SMAC chain-A idx0: band0 IO `0x403FA0EC/0x403FA0F4`, band1 `0x4041A0EC/0x4041A0F4` | nonzero iff A2 == 2 |
| P4 | host AP netdev MAC | the frame body value |
| P5 | host scan BSSID for the SSID | **the PASS datum**: the BSSID exists on a beaconing boot |
| P6 (new) | the FSM words: the `u32` at firmware RAM **`0x407D1764`** (`mctx+0x0C`: byte2 = `mctx[0x0E]` state, byte3 = `mctx[0x0F]` FSM mode) and the `u32` at **`0x407D1768`** (`mctx+0x10`: byte1 = `mctx[0x11]` band, byte2 = `mctx[0x12]` cfg) | `mctx[0x0E]` = 1 after the event; `mctx[0x0F]` = the FSM argument (the mode if `vap_start_fsm_mode` is on, else 1) |

The dmesg line checks: exactly one `vap_set_mac` line, exactly one
`vap_state_syn` line per boot, with the sysfs status
`vap_set_mac: param=... posted=1` and `vap_fsm: set_mode=... state_syn=1 (post)
... posted=1`.

## H5 - the verdict table (one boot per row; never relax a gate in a boot)

| observation | meaning | next |
| --- | --- | --- |
| the AP beacons (host scan sees the SSID) + the dmesg contract | the FSM mode/state notice closed the CLASS C gap | rotate the same rung on 2 more fresh boots; then run the auth stimulus and read `g1 id13`; if 3/3 beacon, the emission class is closed |
| beacon yes, `g1 id13` still 0 | emission fixed, delivery still blocked | keep the module/rung; hand the delivery residual to the RX line (PD9/PD11 route gates) |
| no beacon, all dmesg lines present, page golden | this state value did not move the emission class | next rung from H3 (state 4 -> 7 -> the mode rungs) |
| no beacon + `vap_state_syn post: ... state did NOT land at mctx+0x0E` | the 0x0073 worker did not run (dispatch or VAP-object issue) | record the pack; next = the CA 0x84920 dispatch, not another state |
| no beacon + `vap_set_mode post: ... mode did NOT land at mctx+0x0F` | the 0x0069 worker did not run | record; the next decode is the FSM/CA 0x839B4 dispatch |
| `set_mode_event=1` refused (`-ENOENT`, "the wireless mode cannot be derived") | the beacon template carries no HT/VHT/HE IE | use an explicit `set_mode_event=5/6/10` (R2/3-f) |
| any gate refusal / `ok != 2` / page-state-mask anomaly | not a Rung 2/3 datum | power-cycle; do not relax a gate in this boot |
| any -EIO / engine timeout | clean negative | power-cycle; capture; no retry |

## H6 - abort rules (inherited + new)

1. One rung per fresh boot; never re-post a consumed frame; the key-0x0065 is
   still posted exactly once and the key-0x0006 exactly once.
2. Exactly one of the H3 knobs changes per boot; an invalid `set_mode_event` /
   `vap_state_syn` / `vap_start_fsm_mode` value is refused **before any frame**
   by construction (the gate section runs before the first post) - treat that
   boot as a clean negative.
3. `vap_start_fsm_mode != 0` requires `vap_start_g0=1`; a refused combination
   means nothing was sent.
4. Never post key 0x0065 twice; never use the 0x0242 forced start; never fire
   the old `band5g=1` line without `ctx_create_band=1`.
5. Never write CA `0x400392F0`; never read the RC misc window; never `rmmod`
   after the CPU release; the probe pack is read-only and a read fault is
   recorded, not retried.

## H7 - what the Lead captures

* the full plan line and every dmesg line in H2 (verbatim), especially the
  `vap_set_mac`, `vap_state_syn` and `vap_state_syn post` lines and the
  `vap_start_g0 body[1] FSM argument` line when `vap_start_fsm_mode` is on;
* `count=1 entry0=0` in the `vap_start_g0 pre` line, the G15c/G12/G16/G17
  lines, the band-arm evidence line and `AP-ENABLED`;
* **the host observer scan** (the PASS datum: the SSID and BSSID) - run it
  twice if the first scan starts before the AP is up;
* the auth stimulus output and the `g1 id13` / PD9 counter readout;
* the probe pack output (`/root/vapmac-probe.sh`);
* page/state/mask before and after; the UART capture (read-only, absolute
  path); on any failure the handshake page/mask and the rollback module state.

Evidence goes under `build/evidence-bench-gates/<date>-vapmac-r23/`
(gitignored); the lane's `evidence/` gets the analysis copy. `/tmp` is not
evidence.

## H8 - rollback

Reboot (the change is up to three H2D frames on opt-in parameters; no register
write, no firmware patch). To re-establish the class-C baseline, power-cycle
and load `/home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko` with
`vap_state_syn=0 set_mode_event=0 vap_start_fsm_mode=0` (the previous artifact
`7dbb7e29...` is byte-equal on the wire with those knobs at 0).
