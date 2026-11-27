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
| installed `hi5622_wifi.ko` | **407,112 B** sha256 **`e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124`** |
| params | **75** = the beaconfix3 68 + `ctx_create_band` + `vap_set_mac` + `set_mode_event` + `vap_state_syn` + `vap_start_fsm_mode` + `chan_tx_cali` + `plan_chan_first` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors (`tools/build-vapmacfire.sh`); a clean-tree rebuild reproduces the exact artifact |
| device-free gates | this lane 148/148; the sibling 2.4 + ctx_create_band regression 76/76 |
| KAT | 46/46 (`tools/kat-vapmacfire.sh`) |

**The question (turn 4).** The turn-3 fire **worked on the TX side**: the 2.4
AP beacons (host scan sees `cudy-ap-test-he`) and 48 client frames arrive -
but the firmware **faults processing those frames** (mask `0x04000010` = undef,
`g1 id13 = 0`). The turn-4 question: does the per-VAP **mode/state phase**
(`set_mode_event` + `vap_start_fsm_mode` + `vap_state_syn` - already in this
artifact, never fired) give the RX path the per-VAP state it needs, and does
the MAC-landing question resolve (the worker demonstrably consumed our body:
the chain-A band0 word `0x00000200` is the firmware encoding of the posted
MAC; the record readback is under investigation - see
[REPORT.md](REPORT.md) sec 9). The artifact is **unchanged** (`e63ebb62...`):
only the load-line knobs change, so no redeploy beyond the module already on
the box is needed if it is still loaded from the turn-3 fire - but a fresh
power-cycle + reload is required (one boot per rung).

**New in this artifact (turn 2):**

| knob | values | what it posts |
| --- | --- | --- |
| `vap_set_mac` | 0 (default) / 1 | the key-0x0000 set_mac_addr identity (the fix fire's step, unchanged) |
| `vap_state_syn` | 0 (default) / 1..7 | the key-0x0073 vap_state_syn 29-B frame, state = that value; **state 1 is the AP (type-2) up branch** of the worker (0x84A04), 4/7 are the stock's other observed states |
| `set_mode_event` | 0 (default) / 1 / 5 / 6 / 10 | the key-0x0069 set_mode_event 32-B frame; 1 = derive the wireless mode from the beacon IEs (255->10 HE, 191->6 VHT, 45->5 HT), 5/6/10 = explicit mode |
| `vap_start_fsm_mode` | 0 (default) / 1 / 5 / 6 / 10 | the key-0x0065 body[1] FSM argument: 0 keeps the historic byte 1; 1/5/6/10 carry the wireless mode **so the VAP start does not clobber a `set_mode_event` mode back to 1** |
| `chan_tx_cali` (turn 3) | 0 (default) / 1 | the key-0x07E8 chan_tx_cali_sync 29-B frame (body = the AP band), posted once **right after the key-0x0124 channel step** - the stock sends it per channel (n=17) and our plan never did |
| `plan_chan_first` (turn 3) | 0 (default) / 1 | hoists the key-0x0124 channel step (with its chan_tx_cali companion) to directly after the VAP create/identity steps - the stock's start_ap posts the channel message FIRST |

The two new frames go **right after the key-0x0000 set_mac_addr step** (the
vendor's create -> set_mac -> mode -> state order). With all knobs at 0 the
wire bytes are exactly the previous artifact's.

## H0 - host preconditions (read-only, on the host)

    tools/bench-link.sh                     # PASS
    tools/recovery-card.sh                  # READY (UDP 69, recovery.bin)
    sha256sum /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko
        # expect e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124
    stat -c %s /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko   # 407112
    modinfo /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko | grep -c '^parm:'   # 75
    sh opensource/docs/incoming/wifi-vapmac-fire/tools/kat-vapmacfire.sh  # 50/50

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
        # expect e63ebb62...844124

**THE FIRE LINE (turn 4) = the turn-3 line + the per-VAP mode/state phase**
(the vendor's VAP-add messages, already built into this artifact; the full
ladder is in H3):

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
        allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 \
        set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1

Verify the eleven knobs that this fire depends on:

    for p in beacon_static vap_start_g0 band_start band_start_fallback ctx_create_band \
             vap_set_mac chan_tx_cali plan_chan_first set_mode_event vap_start_fsm_mode vap_state_syn; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # 1 1 1 0 1 1 1 0 1 1 1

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

    cfg80211: start_ap beacon_static=1 plan (14 steps): vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    cfg80211: vap_add post: index=0 band=0 ctx=0x00119758 ... vap=0x01010f18 bandobject=0x0015ca08 bandlist_count=1 published=0x... (bound, band VAP list count=1 ...)
    frame post 'vap_set_mac': g0 id1 total 36 B in SR0 slot N ... coalesced announce consumed after N polls; ... posted N/32
    cfg80211: vap_set_mac: posted g0 id1 key 0x0000 body <AP MAC> (36 B, field B=0, ...) - the vendor's post-create identity message, before every later VAP message
    cfg80211: vap_set_mac post: vap=0x01010f18 fw_mac=<AP MAC> ctx494=0x... gate3e9=N smac band0 idx0=0x.../0x... band1=0x.../0x... (match - ...)
    frame post 'vap_set_mode': g0 id1 total 32 B in SR0 slot N ...
    cfg80211: vap_set_mode: posted g0 id1 key 0x0069 body {N,0,0,0} (32 B, field B=0) - the vendor's per-VAP mode sync (the VAP FSM CA 0xD4048 gets the mode; >4 runs the large start path), right after the set_mac_addr step
    cfg80211: vap_set_mode post: mctx[0x0e]=.. mctx[0x0f]=N mctx[0x11]=0 mctx[0x12]=0 (mode landed at mctx+0x0F ...)
    frame post 'vap_state_syn': g0 id1 total 29 B in SR0 slot N ...
    cfg80211: vap_state_syn: posted g0 id1 key 0x0073 body {1} (29 B, field B=0) - the vendor's per-VAP FSM state sync (state 1 = the AP-up branch of the worker), right after the mode step
    cfg80211: vap_state_syn post: mctx[0x0e]=1 mctx[0x0f]=N (state landed at mctx+0x0E ...)
    frame post 'desc_table' ... / 'dfs_mode' ...
    frame post 'ap_chan' ... (32 B, band=0 channel=6)
    cfg80211: start_ap beacon_static frame N/N 'ap_chan' posted (32 B, band=0 channel=6) - vendor order ...
    frame post 'chan_tx_cali': g0 id1 total 29 B in SR0 slot N ...
    cfg80211: chan_tx_cali: posted g0 id1 key 0x07E8 body {0} (29 B, field B=0) - the vendor's per-channel TX calibration sync (worker CA 0x429B0 writes bandobj+0x1D), right after the 0x0124 channel step
    cfg80211: chan_tx_cali post: bandobject=0x... bandobj[0x1D]=0 (the TX-calibration band byte landed)
    frame post 'ap_ssid' / 'ap_cfg'
    cfg80211: start_ap beacon_static: ap_cfg staged - G15c poll: band+0xdb8=0x00000064 == beacon_interval 100 ... (G15c pass ...)
        # OR the self-heal pair (still exactly ONE 0x0006)
    cfg80211: vap_start_g0 pre: ... count=1 entry0=0 ... (the G1..G13 gates are open; G16 open)
    cfg80211: vap_start_g0 body[1] FSM argument = the wireless mode N (vap_start_fsm_mode=1) - it survives this VAP start instead of the historic byte 1
    frame %u/%u 'vap_start_g0' posted (40 B, g0 id1 key 0x0065, field B=0, body {00,0N,00,00,...} ...)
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

## H3 - the turn-3 decision table (one variable per fresh boot)

Every rung is the passed fix-fire load line (H1) with **exactly one** thing
changed. The first pass is single-variable attribution; the combination rungs
come after a rung that moves the emission.

**Turn-4 rung (fire first; existing artifact, keys already built):**

| rung | load-line change | what it tests |
| --- | --- | --- |
| **T4 (the turn-4 fire)** | `chan_tx_cali=1 set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1` | the vendor's per-VAP **mode+state phase** as one semantic step: if the RX undef is a per-VAP state/mode lookup left uninitialized by our ladder, this gives the RX path the vendor's VAP state; it also makes the 0x0065 carry the real mode (the key-0x0065 worker passes body[1] to the same FSM CA 0xD4048) |

Expected: the beacon still emits; the run adds the `vap_set_mode` /
`vap_state_syn` / `body[1] FSM argument` lines. PASS = no `0x04000010`
fault after the auth stimulus and `g1 id13 > 0`; a fault with the crash frame
captured is still a full datum.

**Ladder A - single variable (attribution, if T4 leaves questions):**

| rung | load-line change | what it tests |
| --- | --- | --- |
| **A1 (the Lead's first fire)** | `chan_tx_cali=1` | the per-channel TX calibration sync the stock sends 17x and our plan never did (worker CA 0x429B0 writes `bandobj+0x1D`) |
| A2 | `plan_chan_first=1` | the stock's start_ap order: the key-0x0124 channel message FIRST (before the SSID/AP config/VAP start), instead of after desc_table/dfs_mode |
| A3 | `vap_start_fsm_mode=1` | the key-0x0065 `body[1]` carries the derived wireless mode (10/HE expected) instead of the historic 1 - the minimal FSM-mode correction |
| A4 | `vap_state_syn=1` | the AP-up FSM state notice (already available since turn 2, kept for completeness) |
| A5 | `set_mode_event=1` + `vap_start_fsm_mode=1` | the explicit 0x0069 mode event with the same mode in the VAP start (the clobber-proof pair) |

**Ladder B - combinations (after a ladder-A rung shows a partial move):**

| rung | load-line change | what it tests |
| --- | --- | --- |
| B1 | `chan_tx_cali=1 plan_chan_first=1` | the stock's channel-first order with its calibration companion |
| B2 | `chan_tx_cali=1 plan_chan_first=1 vap_start_fsm_mode=1` | the full TX-side vendor order + FSM mode |
| B3 | B2 + `vap_state_syn=1` | adds the AP-up state notice |

With `plan_chan_first=1` the plan line reads `vap_add vap_set_mac ap_chan
chan_tx_cali desc_table dfs_mode ap_ssid ap_cfg bcn_interval
vap_start_g0 band_start ap_vap_start`; with the default order the channel step
(and its cali companion) stays right after `dfs_mode`. Note that with
`plan_chan_first=1` and `desc_table=1 dfs_mode=1` the two 5G-only extra frames
post **after** the channel message; for a 2.4 start they are inert, and the
minimal variant (`desc_table=0 dfs_mode=0`) is the fallback if the order
change produces a gate refusal.

Both turn-3 knobs are byte-identical to the previous artifact when 0. A bad
value (or `plan_chan_first` without `beacon_static=1`) refuses the AP start
**before any frame**.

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
| P3b (new) | the **second** chain-A word (the 0xBD038 encoding of MAC[2..5]): band0 IO `0x403FA0F0` = `rev16(MAC[2..3])<<16 \| MAC[4]<<8 \| MAC[5]` (for the posted `02:00:68:69:35:01`: **`0x68693501`**) and band1 `0x4041A0F0` (factory `0x04030201`) | proves the key-0x0000 worker consumed our body even when the PKTRAM record readback looks stale |
| P8 (new) | the exception/crash record: mask CA `0x400008` (host `0x40040008`) and the 17-word frame CA `0x40000C..0x40004C` (host `0x4004000C..0x4004004C`); word 15 = `lr_exc`, fault PC ≈ `lr_exc - 8` for an undef | if the mask is nonzero (`0x04000010` = undef), the frame names the faulting site - **capture it verbatim** |
| P7 (new) | the TX-calibration band byte `u8[bandobj+0x1D]` (the word at firmware RAM `0x40814A24` for the bench band0 object `0x0015CA08`) | the AP band (0) once `chan_tx_cali=1` posted, i.e. the key-0x07E8 worker ran |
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
| no beacon, all dmesg lines present, page golden | this rung did not move the emission class | next rung from H3 (ladder A, then the combinations) |
| no beacon + `chan_tx_cali post: ... bandobj[0x1D]` shows the wrong byte / a zero bandobject | the 0x07E8 worker did not land (band-object or dispatch issue) | record the pack; next = the CA 0x429B0/0xBCDC4 path, not another key |
| `plan_chan_first=1` boot with a channel-activation refusal (`5GHz channel activation` / G8) | the hoisted channel post ran before something the old order provided | clean negative: capture; retry the same rung with the minimal 2.4 line (`desc_table=0 dfs_mode=0`) |
| the host scan's **BSSID** is the posted AP MAC (`02:00:68:69:35:01`) | the key-0x0000 write landed; the earlier `fw_mac=06:05:04:03:02:01` readback was a stale PKTRAM read | the MAC question is closed; P3b's `0x68693501` confirms it |
| the host scan's **BSSID** is `06:05:04:03:02:01` | the firmware record really reverted to the band-object factory MAC | capture; the next decode is the band-object MAC path (create worker CA 0x44BCA copies bandobj+0x1E..0x23), not another 0x0000 post |
| `0x04000010` fault again with the mode/state phase | the undef is not the per-VAP mode/state | use the P8 crash frame: fault PC = `lr_exc-8`; decode that site (read-only) before another fire |
| no fault after the auth stimulus + `g1 id13 > 0` | the mode/state phase fixed the RX processing: the F1 line is closed | rotate on 2 more fresh boots; then hand the RX line the PASS |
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
