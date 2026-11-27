# FIRE-RECIPE - the combined `set_mac_addr` fire: one 2.4 GHz AP start with the key-0x0000 identity write, PASS = host `g1 id13 > 0`

**Lane:** wifi-vapmac-fire, 2026-11-28. **This lane never fires.** The Lead
fires with the resident bench procedure: bench link PASS, recovery card READY,
a human at the bench, UART capture read-only. **One rung per fresh
power-cycled boot; no in-place re-post of a consumed frame; one load per
boot.** Inherit **all** non-negotiables from
`../wifi-fire-prep/RUNBOOK-R5.md`, `../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`
and `../wifi-fw-class-patch/FIRE-RECIPE-PD5B.md`: recovery armed, UART
read-only (never write the tty), never write CA `0x400392F0`, never read the
RC misc window `0x10161000..0x1016ffff`, never touch endpoint
`0001:00:00.0`, never `rmmod` after the CPU release, a page/state/mask anomaly
-> power-cycle, no blind flash. **Never post key 0x0065 twice** (the
single-post rule) and **exactly one key-0x0006 per boot**.

## 0. What is under test, and what question the fire answers

**Module under test.** `/home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko`
- the combined host build: the wifi-beacon-variance series (the band-generic
2.4 GHz gated start + the `ctx_create_band` C2 band fix) **plus this lane's
key-0x0000 `set_mac_addr` post**:

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **393,344 B** sha256 **`7dbb7e2969bec2015ba0d7bcb0ba665f54831d4b8ed5c8b12aa3773b08090f42`** |
| `.text` | 170,100 B sha256 `2fce8c5b2cb9249c8ea3edd9bd7b48207df9dd46d9b8179d7e7c8a7cf1c8d74d` |
| params | **70** = the beaconfix3 68 + `ctx_create_band` (the sibling's C2 fix) + `vap_set_mac` (this lane) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors (`tools/build-vapmacfire.sh`) |
| device-free gates | this lane 81/81; the sibling 2.4 extension + ctx_create_band regression 76/76 |
| KAT | 39/39 (`tools/kat-vapmacfire.sh`) |
| provenance | the wifi-beacon-variance series snapshot in this build env reproduces the sibling's own artifact `1bcf0758...6f7f59` (387,980 B) byte-exactly - the combined module is that binary + this step |

**The question.** The 2.4 GHz AP start with the gated vendor order + the C2
band fix reaches `AP-ENABLED` and `count=1 entry0=0`; the F1 client frames
still die before delivery (`g1 id13 = 0`) with the page golden. This fire adds
the one vendor message our ladder never posted - the per-VAP MAC - and asks:
**does the firmware VAP identity write make the received frames resolve to
the VAP and enter the delivery route?**

**The primary fire line (Lead-specified) is the wifi-beacon-variance accepted
load line + its `ctx_create_band=1` + this lane's `vap_set_mac=1`.** The
earlier beaconvar2g R5-line load (band5g=1 without the C2 band fix)
double-bound the 2.4 GHz VAP list (count=2, G2 blocked); the `ctx_create_band`
fix makes the C2 key-0x0064 create bind the **5 GHz** band object so the 2.4
list stays empty for the AP start. Do not mix the two: with
`ctx_create_band=1` the primary line is the tested configuration.

## H0 - host preconditions (read-only, on the host)

    tools/bench-link.sh                     # PASS
    tools/recovery-card.sh                  # READY (UDP 69, recovery.bin)
    sha256sum /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko
        # expect 7dbb7e2969bec2015ba0d7bcb0ba665f54831d4b8ed5c8b12aa3773b08090f42
    stat -c %s /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko   # 393344
    modinfo /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko | grep -c '^parm:'   # 70
    modinfo /home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko | grep -E 'vap_set_mac|ctx_create_band'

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
        # expect 7dbb7e29...08090f42

**The load line = the wifi-beacon-variance accepted line + `ctx_create_band=1`
+ `vap_set_mac=1`** (fw_path = the base PD4 firmware; the fire's variable is
the module only):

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
        allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1

Verify the six knobs that this fire depends on:

    for p in beacon_static vap_start_g0 band_start band_start_fallback ctx_create_band vap_set_mac; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # 1 1 1 0 1 1

**Variant B (the minimal 2.4-control line), only as the second fire if the
primary is negative or the Lead wants the minimal ladder:** the R5 line with
`band5g=0 vap5g=0 desc_table=0 dfs_mode=0` (a 7-step 2.4 plan) + the same
`ctx_create_band=1 vap_set_mac=1`. Note the history: `band5g=1` **without**
`ctx_create_band=1` is the configuration that double-bound the VAP list
(count=2, G2 refused) - never fire it.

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

**Expected dmesg, in THIS order** (the combined plan + the 2.4 extension +
this lane's step):

    cfg80211: start_ap beacon_static=1 plan (11 steps): vap_add vap_set_mac desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    cfg80211: vap_add post: index=0 band=0 ctx=0x00119758 ... vap=0x01010f18 bandobject=0x0015ca08 bandlist_count=1 published=0x... (bound, band VAP list count=1 ...)
    frame post 'vap_set_mac': g0 id1 total 36 B in SR0 slot N devva 0x... producer 0x... -> 0x..., coalesced announce consumed after N polls; ... posted N/32
    cfg80211: vap_set_mac: posted g0 id1 key 0x0000 body <AP MAC> (36 B, field B=0, body {MAC[6],00,00} + 4x ff tail) - the vendor's post-create identity message, before every later VAP message
    cfg80211: vap_set_mac post: vap=0x01010f18 fw_mac=<AP MAC> ctx494=0x... gate3e9=N smac band0 idx0=0x.../0x... band1=0x.../0x... (match - ...)
    cfg80211: vap_add post readback ... / the VAP-object readback line
    frame post 'desc_table' ... (68 B, key 0x00F7)          <-- band5g=1 line only
    frame post 'dfs_mode' ... (29 B, key 0x01F7)            <-- band5g=1 line only
    frame post 'ap_chan' ... (32 B, band=0 channel=6)
    frame post 'ap_ssid' / 'ap_cfg'
    cfg80211: start_ap beacon_static: ap_cfg staged - G15c poll: band+0xdb8=0x00000064 == beacon_interval 100 ... (G15c pass ...)
        # OR the self-heal pair (still exactly ONE 0x0006):
        #   G15c poll miss ... - posting the vendor 0x0006 interval re-stage (body=100) once
        #   frame 'bcn_interval' posted (32 B, g0 id1 key 0x0006, body {100})
    cfg80211: vap_start_g0 pre: mctx=0x... type=2 band=0 ch=6 ... count=1 entry0=0 published=0x... ... (the G1..G13 gates are open; G16 open ...)
    frame %u/%u 'vap_start_g0' posted (40 B, g0 id1 key 0x0065, field B=0, body {00,01,00,00,...} (body[2] = the band))   <-- THE ONLY 0x0065
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=0 ... (G12 pass ...)
    cfg80211: vap_start_g0 G16 post: ... (G16 pass - the beacon state exists at the ctx+0x4B0 record)
    cfg80211: vap_start_g0 G17: p4a0=... (the template is published (0x5F450 success))
    frame %u/%u 'band_start' posted (33 B, g0 id1 key 0x0242, subcmd=1 sync start, field B=0)
    cfg80211: band_start post: ... state[1]=2 state[4]=0x00 counter=1 ...
    cfg80211: start_ap band arm evidence (band=0): ...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post; ...)
    wlan0: AP-ENABLED

**The set_mac line is the one new line; everything else is the
wifi-beacon-variance contract (do not relax it in this boot).**

Then the **auth stimulus** (the same F1 burst that produced P24 `0x0b0b`):
the client/`nmcli` auth attempt against `cudy-ap-test-he`, and the D2H
catalogue delta read (`g1 id13` count). The host observer scan is separate
(read-only):

    iw dev <OBS> scan freq 2437 2>/dev/null | grep -c cudy-ap-test-he

**PASS (the fire's PASS):**

1. the dmesg contract above, in order, including
   `frame post 'vap_set_mac'` and `vap_set_mac: posted g0 id1 key 0x0000 body <mac>`;
2. `count=1 entry0=0` in the `vap_start_g0 pre` line (the C2 band fix holds);
3. page/state/mask golden `0x86807FEF` / 1 / 0 throughout (no fault);
4. after the auth stimulus: **host `g1 id13 > 0`** (or the PD9 delivery-route
   counters move off 0) - the frames now enter the delivery route instead of
   dying at `Gclass`.

**Secondary PASS (even without delivery):** the post-read line says
`match`, the box probe P1 reads the AP MAC at the VAP record, `mctx+0x494`
becomes the AP MAC after the 0x0065, P3 becomes nonzero when
`gate3e9 == 2`, and the host scan's BSSID equals the AP MAC.

## H3 - the read-only probe pack (run after the AP start; no writes, one boot)

Run the deployed script on the box; it needs the committed
`/root/hi5622-bar0read` (O_RDONLY + PROT_READ, refuses the RC misc window):

    ssh root@192.168.1.1 sh /root/vapmac-probe.sh 2>&1 | tee /tmp/vapmac-probe.log

| # | object | expected |
| ---: | --- | --- |
| A1/P1 | `u32[mctx+0x190]` = the VAP record CA, then its 6 bytes (PKTRAM `0x401E8F18/0x401E8F1C` for the bench `0x01010F18`) | equals the host `wlan0` MAC after the post (`match`) |
| A2 | `u8[mctx+0x3E9]` | 2 = the SMAC chain-A branch is enabled (the conditional) |
| A3/P2 | `u32[mctx+0x494]` first word (firmware RAM `0x407D1BEC`) | the AP MAC's first 4 bytes after the 0x0065 (zero before it) |
| P3 | SMAC chain-A idx0: band0 IO `0x403FA0EC/0x403FA0F4`, band1 `0x4041A0EC/0x4041A0F4` | nonzero iff A2 == 2 |
| P4 | host AP netdev MAC (`cat /sys/class/net/wlan0/address`) | the frame body value (the `vap_set_mac: posted ... body` line) |
| P5 | host scan BSSID for the SSID | the AP MAC once the identity lands |

The dmesg line check is the primary verification of the frame:
`grep "vap_set_mac: posted g0 id1 key 0x0000 body"` must show **exactly one**
line per boot, with the body equal to `cat /sys/class/net/wlan0/address`, and
the sysfs status line `vap_set_mac: param=1 (post) ... posted=1`.

## H4 - the verdict table (one boot per row; never relax a gate in a boot)

| observation | meaning | next |
| --- | --- | --- |
| PASS on 3 consecutive fresh boots | the identity write closed the gap: the frames resolve to the VAP and enter delivery | close the lane, re-run the RX line (PD11/PD9) and hand the F1 line a PASS |
| the full dmesg contract but `g1 id13` still 0 | the identity landed but delivery did not move: the VAP-identity model is sufficient-but-not-causal, or a later route gate (0xBA07E/0xBA092/0xBA134, `rxinfo[6]`/dest wiring) is the residual | capture the pack; next = the delivery-route gates, not another 0x0000 |
| `vap_set_mac post: ... mismatch` | the worker did not land the identity on the VAP record (or the record is not the one the create bound) | capture the post line + box probe; next = the CA 0x840B4 dispatch / the 0x0064 ctx |
| `vap_set_mac post: ... unreadable` | the new region-2 read path did not resolve the VAP record (a read-path question, not a frame question) | use the box probe P1; if P1 matches, the fire is still valid - record the read-path finding |
| `gate3e9 != 2` and P3 zero | the decoded conditional: the SMAC chain-A write branch was not taken | not a failure of the frame; the next decode is the 0x3E9 writer |
| `vap_set_mac REFUSED - the firmware VAP object ... is still zero after 100 ms` | the 0x0064 create never bound a VAP in time; the frame was NOT sent (fail closed, no fault) | clean negative; capture the vap_add post line and the boot class; next = the VAP-add/bind timing lane |
| `vap_set_mac REFUSED - the AP netdev address is all zero / multicast` | the netdev address was not usable; the frame was NOT sent | capture `ip link`; next = the cfg80211 address lane |
| any G15c/G12/G16/band_start refusal, or `ok != 2`, or page/state/mask anomaly | the 2.4 extension's own contract failed - the fire is not a set_mac datum | power-cycle; do not relax a gate in this boot |
| any -EIO refusal / engine timeout | clean negative | power-cycle; capture; no retry |

## H5 - abort rules (inherited + new)

1. One rung per fresh boot; never re-post a consumed frame in the same boot.
   The key-0x0000 frame is posted **once** per boot (the one-frame budget
   applies; `allow_frames=32` covers the ladder + it).
2. Never post key 0x0065 twice; exactly one key-0x0006 per boot;
   `band_start_fallback` stays 0.
3. Never fire the `vap_set_mac=1` line on a module whose sha/size/params do
   not match H0; never fire the old `band5g=1` line without
   `ctx_create_band=1`.
4. Never write CA `0x400392F0`; never read the RC misc window; never `rmmod`
   after the CPU release; never touch endpoint 0001:00:00.0; the probe pack is
   read-only and a read fault is recorded, not retried.
5. A `vap_set_mac` refusal aborts the AP start **before any AP frame** by
   construction - treat the boot as a clean negative and capture it; do not
   retry the same boot.

## H6 - what the Lead captures

* the full plan line and every dmesg line in H2 (verbatim), especially the
  `frame post 'vap_set_mac'` line, the `vap_set_mac: posted ... body` line and
  the `vap_set_mac post:` line;
* the `vap_add post:` line (`count=...`), the `vap_start_g0 pre:` line
  (`count=1 entry0=0`), the G15c/G12/G16/G17 lines, the band-arm evidence
  line, the trailing SKIPPED line and `AP-ENABLED`;
* the auth stimulus output and the `g1 id13` / PD9 counter readout (the PASS
  datum);
* the probe pack output (`/root/vapmac-probe.sh`) and the host observer scan;
* the page/state/mask triple before and after the AP start;
* the UART capture (read-only, absolute path) and, on any failure, the
  handshake page/mask and the rollback module state.

Evidence goes under `build/evidence-bench-gates/<date>-vapmac/` (gitignored);
the lane's `evidence/` gets the analysis copy. `/tmp` is not evidence.

## H7 - rollback

Reboot (the change is one H2D frame on an opt-in parameter; there is no
register write and no firmware patch). To re-establish the previous baseline,
power-cycle and load the wifi-beacon-variance module
(`/home/shibbityshwab/beaconvar/artifacts/hi5622_wifi.ko`, sha
`1bcf0758...6f7f59`) with its own recipe and `ctx_create_band=1`.
