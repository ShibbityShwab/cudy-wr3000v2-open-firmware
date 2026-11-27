# FIRE-RECIPE - the attended PD6_5G 5 GHz beacon fire (the Lead fires)

**Lane:** wifi-fw-emission-patch. **One attended fire on a fresh boot**, the
fire-3 module (beaconfix3, unchanged) + the **PD6_5G** firmware image, the
accepted R5 5 GHz ladder, then the 5200 MHz observer scan. **PASS = the
`cudy-ap-test-5g40` beacon is visible on air.** This lane never fires: the Lead
runs the procedure with a human at the bench.

Everything below inherits in full from
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`,
`../wifi-beacon-state-0065/FIRE-RECIPE.md` and
`../wifi-0127-interval-store/FIRE-RECIPE.md` (F0-F7):
recovery door armed FIRST, UART read-only (never write to the tty), bench link
PASS, never write CA `0x400392f0`, never read the RC misc window
`0x10161000..0x1016ffff`, never touch endpoint `0001:00:00.0`, a page/state/mask
anomaly -> power-cycle, no blind flash, no `rmmod` after the CPU release, one
coherent boot per tuple, exactly **one** key-0x0065 per boot, exactly **one**
key-0x0006 per boot, never post a consumed frame again.

## 0. What changed vs the fire-3 runbook

Only the firmware image: `fw_path=hi_wifi/FIRMWARE.PD4.bin` -> **`hi_wifi/FIRMWARE.PD6-5G.bin`**.
The module, the load line, the ladder, the C2 TYPE 1 pair and the ch40 hostapd
step are **byte-for-byte** the fire-3 runbook (the module was not rebuilt).
PD6_5G has two 2-byte firmware changes ([TABLES.md](TABLES.md) T1):
S1 keys the last per-band SMAC interval write to 100 TU; S2 lets the common-timer
callback's band-drive block run from the live `state[1]=2`.

## 1. Preconditions (host, read-only)

1. `tools/bench-link.sh` **PASS** and the recovery door **READY**
   (`tools/recovery-card.sh`); UART capture running read-only
   (`tools/uart-capture.sh`, absolute path); no write-enabled TFTP server.
2. A **fresh power-cycle** before the load (the fire-3 boot semantics).
3. The fire-3 module is still the deployed one; verify on the box:

       uname -r                                  # 6.18.60
       sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
           # expect 32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06
       stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko   # 386308
       modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68

   If the module is absent, rebuild it with
   `../wifi-beacon-fix-0065/tools/build-beaconfix3.sh` and re-check the pins
   (artifact `386,308 B`, `.text` sha256 `8254ed43…897b`, 68 params, 0 warnings).

## 2. Deploy the PD6_5G image by hand (no builder/bench-tool on the box)

The artifact is **local only**; push it with the project transport and verify the
sha256 **on the box** before the load:

    # host
    sha256sum /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin
        # 6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1
    stat -c %s /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin
        # 928920
    tools/rscp.sh /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin \
        root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD6-5G.bin
    tools/rsh.sh root@192.168.1.1 \
        'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD6-5G.bin; \
         stat -c %s /lib/firmware/hi_wifi/FIRMWARE.PD6-5G.bin'

STOP if the box sha/size differs from the pins. Keep `FIRMWARE.PD4.bin` in
place - it is the rollback image and must not be overwritten.

## 3. ONE load (no retry), the accepted R5 5G line

**The load line is the accepted R5 5G line byte-for-byte** (the fire-3 module
adds no parameter); only `fw_path` changes:

    insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD6-5G.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
        allow_unseeded_release=0

Verify the knobs (expect `1 1 300 1 1 1 1 0 0 0 1 1 0 1 0`):

    for p in band5g vap5g ap_chan_wait_ms beacon_static desc_table dfs_mode \
             band_start band_start_fallback vap_add_index vap_start_module \
             vap_start_g0 he_caps ba_enable beacon_vap_start ap_start_mode; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done

## 4. The boot ladder (endpoint 0000 ONLY) + interface-before-C2 + C2 TYPE 1

prepare/upload/verify/seed/`hcc_arm`/`hcc_loop`/release **0x5A5A only**, then:

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                   # exactly phy0
    iw reg set US
    iw phy phy0 interface add wlan5 type __ap
        # dmesg: 'user_add' REFUSED (core phase is not ACTIVE ...) - the clean pre-C2 refusal
    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/h2d_ctx_create                 # TYPE 1 (never 3)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
    cat $D/boot $D/status      # 0x86807FEF / 1 / 0

## 5. The ch40 AP start (the rung)

    ip link set wlan5 up
    sed -i 's/^interface=.*/interface=wlan5/; s/^ssid=.*/ssid=cudy-ap-test-5g40/; \
            s/^hw_mode=.*/hw_mode=a/; s/^channel=.*/channel=40/' \
        /etc/hi5622/hostapd-open-5g40.conf
    grep -E '^(interface|ssid|hw_mode|channel|beacon_int|dtim_period)=' \
        /etc/hi5622/hostapd-open-5g40.conf
        # wlan5 / cudy-ap-test-5g40 / a / 40 / 100 / 2   <-- beacon_int MUST stay 100 (S1 pins 100)
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

**Expected dmesg (the fire-3 lines, unchanged):**

    cfg80211: start_ap beacon_static plan (10 steps): vap_add desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    cfg80211: start_ap beacon_static: AP config posted BEFORE the 0x0065 VAP start / 0x0242 band start (R5): beacon_interval=100 dtim=2 ...
    cfg80211: start_ap beacon_static: ap_cfg staged - G15c poll: band+0xdb8=0x00000064 == beacon_interval 100 (CPU 0x15f328) after N ms (G15c pass ...); VAP ptr=0x01010f18 VAP+0x10=0xffffffff (evidence-only ...)
    cfg80211: start_ap beacon_static frame 'bcn_interval' posted (32 B, g0 id1 key 0x0006, body {100}) ...
    cfg80211: vap_start_g0 pre: mctx=0x.. type=2 band=1 ch=40 ... perlink=0x00175a18 pub1=0x00175a18 plink6c6=0 (G16 open)
    frame post 'vap_start_g0': g0 id1 total 40 B ... consumed ...   <-- THE ONLY 0x0065
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=1 ... (G12 pass)
    cfg80211: vap_start_g0 G16 post: perlink=0x00175a18 b6b8=0x.. b6c0=0x.. b6c4=16 b6c6=1 (G16 pass)
    cfg80211: vap_start_g0 G17: p4a0=0x.. p49c=0x.. p4a6=.. p4f7=.. (the template is published)
    frame post 'band_start': ... consumed ...
    cfg80211: band_start post: module=0 bandobject=nonzero state[1]=2 state[4]=0x00 counter=1 ...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (single-post)
    wlan5: AP-ENABLED

The `VAP+0x10=0xffffffff` evidence-only value is EXPECTED (it is exactly the
artifact S1 neutralises); the page must stay `golden:1` and the mask `0`.

## 6. Probes (read-only; after AP-ENABLED)

Use the deployed read-only helper (`/root/hi5622-bar0read`); every read is a
u32 unless stated. **Stop and roll back on any read fault or page/mask change.**

| probe | phys | expected / meaning |
| --- | ---: | --- |
| **P9 / S2 target** | 0x40817A40 | band1 state word0: `0x01000219` = state[1]=2, state[4]=0x00. With S2 the drive runs while state stays 2; if it reads `…0319` (state[1]=3) the event-0x1F path fired - also valid |
| **P15a / S2** | 0x40817A4B | u8 state[0xb]: expect `0x01` (boot value; the re-arm gate). If `0x00`, the wheel node may be live - record it |
| **P15b / S1** | 0x4041E00C + 0x80*i, i=0..15 | the 16 per-band SMAC slot interval words (band1 `[u32(bandobj+0x2A8)+0x80*i+0xC]`). **PASS-expected: the active slot reads `0x00000064` (100)**; unpatched it would read `0x0000FFFF` |
| **P15c / suspend** | 0x404B9208 | `0x40101208` suspend word. Expect 0 (band1 not suspended). Non-zero bit0/bit2 = the MAC is suspended -> a follow-up lane patches the suspend writer |
| **P14b** | (driver G16 line) | per-link `b6c4=16 b6c6=1` (the beacon state still exists) |
| **P16** | 0x404B9220 | `0x40101220` = `0x0b` (bit0 band1 resume) |
| **P1** | 0x404C4220 | `0x4010C220` = `0x1039` (band1 SMAC enable, healthy) |
| **P12** | 0x4082E8F0 | the two-step per-link pointer (fire-3 value 0x01004390) |
| **P13 = PASS** | 5200 MHz observer scan | **`cudy-ap-test-5g40` visible on channel 40** (external observer/USB adapter or the second radio; NOT a router-side scan). The 2.4 GHz AP may be used as the control that the observer is working |

Also sample the band1 CB9 counter (`0x4082E6D1`) twice ~300 ms apart: it must
still advance (~10/s) - the common timer must keep firing with PD6_5G.

## 7. Verdict

**PASS** = P13 sees `cudy-ap-test-5g40` at 5200 MHz. Record together: P9/P15a
(state machine), P15b (the interval word), the G15c/G16/G17 lines, P16/P1/P14b,
page `golden:1`/mask 0, and the hostapd AP-ENABLED line.

**PARTIAL (informative, not PASS)** = no beacon but P15b reads `0x64` (S1 landed)
and/or the P9/P15a values show the state machine moved (S2 landed). Capture the
full probe set; that boot then discriminates which gate is still missing
(next: P15c suspend word, the per-link descriptor path CA `0x46394`, the wheel
action CA `0x4B148`).

**ABORT immediately if** the page is not `golden:1` / the mask is not 0, the
H2D lane closes, the box stops answering, or the 2.4 GHz control beacon stops.
No retries, no second load, no `rmmod`.

## 8. Rollback (restore PD4)

    tools/rsh.sh root@192.168.1.1 'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD4.bin'
        # must still be cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1
    # power-cycle the box (human at the bench, recovery door armed), then the
    # usual load line with fw_path=hi_wifi/FIRMWARE.PD4.bin - or re-push PD4
    # only if it is missing/damaged and only with the recovery door armed.

The PD6_5G image stays in `/lib/firmware/hi_wifi/` as a local bench artifact; it
is never committed and never flashed to NAND. If the box needs a hard recovery,
the normal physical recovery card procedure applies (power-off + RESET through
the counter + TFTP); an agent cannot recover alone.

## 9. Safety summary

Recovery armed first; UART read-only; one load, one 0x0065, one 0x0006; no
`rmmod`; no endpoint `0001:00:00.0`; no CA `0x400392f0` write; no RC misc window
read; no blind flash; page/state/mask anomaly -> power-cycle; the patched image
is local evidence only and the box keeps PD4 for rollback.

**One-line fire order:** fresh power-cycle -> push `FIRMWARE.PD6-5G.bin`
(sha256 `6414c5c4…eacc1`) -> one load with the accepted R5 5G line ->
interface-before-C2 -> C2 TYPE 1 -> ch40 hostapd (`beacon_int=100`) -> probes
P9/P15a/P15b/P15c/P14b/P16/P1/P12 -> **P13 the 5200 MHz scan: PASS = the beacon
visible** -> rollback to PD4 on any anomaly.
