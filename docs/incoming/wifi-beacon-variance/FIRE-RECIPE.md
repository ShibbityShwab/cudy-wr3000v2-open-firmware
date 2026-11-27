# FIRE-RECIPE - the `beaconvar2g` 2.4 GHz gated-start fire: PASS = the AP beacons on 3 consecutive boots

**Lane:** wifi-beacon-variance, 2026-11-28. **This lane never fires.** The Lead
fires with the resident bench procedure: bench link PASS, recovery card READY,
human at the bench, UART capture read-only. **One rung per fresh power-cycled
boot; no in-place re-post of a consumed frame; one load per boot.** Inherit
**all** non-negotiables from `../wifi-fire-prep/RUNBOOK-R5.md`,
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md` and
`../wifi-fw-class-patch/FIRE-RECIPE-PD5B.md`: recovery armed, UART read-only
(never write the tty), never write CA `0x400392F0`, never read the RC misc
window `0x10161000..0x1016ffff`, never touch endpoint `0001:00:00.0`, never
`rmmod` after the CPU release, a page/state/mask anomaly -> power-cycle, no
blind flash. **Never post key 0x0065 twice** (the single-post rule) and
**exactly one key-0x0006 per boot** (the interval re-stage is one bounded
attempt, never a loop).

## 0. What is under test, and what question the fire answers

**Module under test.** `/home/shibbityshwab/beaconvar/artifacts/hi5622_wifi.ko`
- the host-built `beaconvar2g` (the beaconfix3 tree + the 2.4 GHz extension):

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **387,980 B** sha256 **`1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59`** |
| `.text` | 169,144 B sha256 `e04e56489eee3f83f03bf028e3ecbac83b2348f23e6aa39afb909d40674ad6e0` (re-derive with the objcopy one-liner; the whole-file sha is the primary pin) |
| params | **69** - the beaconfix3 68 + the one new fail-closed `ctx_create_band` (see H1) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors (`tools/build-beaconvar2g.sh`) |
| device-free gates | 76/76 (`tools/beaconvar2g_gates_selftest.c`) |
| KAT | 31/31 (`tools/kat-beaconvar2g.sh`) |

**The question.** The 2.4 GHz AP start (identical load line/ladder) beacons on
some boots and not on others. `beaconvar2g` makes the 2.4 start the gated
vendor order: the single gated 0x0065 (G15c/G16/G17 + the one 0x0006 re-stage),
then the vendor green_ap (0x0242 -> CA 0x4AF0C) MAC arm - and it prints the
band-arm classifier. The fire answers: **does the gated band-0 start reach
"AP beacons" on 3 consecutive boots?**

**The regression is also testable in passing**: for band 1 the module's
behaviour is unchanged by construction (the plans post for band 1 exactly as
the beaconfix3 control did; G16 pre compares against the same 0x15FF70 value
because the band-1 publish word is that word). A 5 GHz beaconfix3 stop-fire is
NOT part of this recipe; if the Lead wants the control, re-run
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md` after the 2.4 block.

## H0 - host preconditions (read-only, on the host)

    tools/bench-link.sh                     # PASS
    tools/recovery-card.sh                  # READY (UDP 69, recovery.bin)
    sha256sum /home/shibbityshwab/beaconvar/artifacts/hi5622_wifi.ko
        # expect 1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59
    stat -c %s /home/shibbityshwab/beaconvar/artifacts/hi5622_wifi.ko   # 387980
    modinfo /home/shibbityshwab/beaconvar/artifacts/hi5622_wifi.ko | grep -c '^parm:'   # 69

STOP if any pin differs (wrong build). A fresh power-cycle before the load is
required (`hi5622.main.autoload=0`; if `/proc/modules` lists `hi5622_wifi`,
reboot - never rmmod).

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push the rebuilt module
and the probe script:

    tools/rscp.sh /home/shibbityshwab/beaconvar/artifacts/hi5622_wifi.ko \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    tools/rscp.sh opensource/docs/incoming/wifi-beacon-variance/tools/beaconvar-2g-probe.sh \
        root@192.168.1.1:/root/beaconvar-2g-probe.sh
    ssh root@192.168.1.1 sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
        # expect 1bcf0758...6f7f59

**The load line = the accepted R5 line from FIRE-RECIPE-PD5B, byte-for-byte
except `fw_path`** (the base PD4 firmware; the fire's variable is the module
only):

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
        allow_unseeded_release=0 ctx_create_band=1

**`ctx_create_band=1` is REQUIRED for a 2.4 GHz fire** (the second-fire fix
from the first block): the C2 `h2d_ctx_create` frame is itself a key-0x0064
frame whose band selector byte would otherwise bind/append the created module
(entry 4) to the 2.4 GHz band VAP list, making the AP start's VAP add the
SECOND entry - count=2, which the firmware resolver CA 0x4AE7C (count must be
1) and the driver G2 gate both refuse. With `ctx_create_band=1` the C2 binds
the 5 GHz band object instead, the 2.4 GHz list stays empty, and the AP start
is the single entry (count=1, entry0=0). 5 GHz fires keep the default 0.

Verify the five knobs that this fire depends on:

    for p in beacon_static vap_start_g0 band_start band_start_fallback ctx_create_band; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # 1 1 1 0 1

**Note (the plan-ordering gap, constant across the observed boots):** with
`desc_table=1 dfs_mode=1`, a **2.4** start also posts the two 5G-only
configuration frames (0x00F7 / 0x01F7) before the 0x0124 channel post. The
PD5B line was accepted with them and the variance was observed with them, so
they are kept for comparability. The clean 2.4 variant (`desc_table=0
dfs_mode=0`, a 7-step 2.4 plan) is the **second fire** if the first is
negative or if the Lead wants the minimal ladder.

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

## H2 - the 2.4 GHz AP (the rung)

    ip link set wlan0 up
    sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
    grep -E '^(interface|ssid|hw_mode|channel|beacon_int|dtim_period)=' /etc/hi5622/hostapd-open-ax.conf
        # wlan0 / cudy-ap-test-he / g / 6 / 100 / 2
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log

**Expected dmesg, in THIS order** (the beaconfix3 gate lines + the 2.4
extension; the plan log prints the 10-step R5 plan, the bcn_interval/
vap_start_g0/band_start steps are now EXECUTED for band 0, and the trailing
ap_vap_start is SKIPPED):

    cfg80211: start_ap beacon_static=1 plan (10 steps): vap_add desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    cfg80211: start_ap beacon_static: VAP-object readback=... - continuing the vendor order
    cfg80211: start_ap beacon_static module ctx readback: slot0=0x00119758 ... chan=0x05000006 (channel=6 band=0 field=0 valid=5) vap=0x01010f18 perlink=0x00174bf0 bandobject=0x0015ca08
    cfg80211: start_ap beacon_static band publish words: band0=0x00174bf0 (live bank0 0x00174bf0) band1=0x00175a18 ...
    frame post 'desc_table': ... (68 B, key 0x00F7)        <-- the 5G-only frame, see the note
    frame post 'dfs_mode': ... (29 B, key 0x01F7)
    frame post 'ap_chan': ... (32 B, band=0 channel=6)
    frame post 'ap_ssid' / 'ap_cfg' (the provider sequence)
    cfg80211: start_ap beacon_static: ap_cfg staged - G18 wait: ... (evidence-only)
    cfg80211: start_ap beacon_static: ap_cfg staged - G15c poll: band+0xdb8=0x00000064 == beacon_interval 100 (CPU 0x15d7c0) after N ms (G15c pass ...)
        # OR the self-heal pair (still exactly ONE 0x0006):
        #   G15c poll miss (band+0xdb8=0x...) - posting the vendor 0x0006 interval re-stage (body=100) once
        #   frame 'bcn_interval' posted (32 B, g0 id1 key 0x0006, body {100})
        #   bcn_interval post: band+0xdb8=0x00000064 ...
        #   G15c poll: ... (G15c pass - repaired by the ONE 0x0006 re-stage)
    cfg80211: vap_start_g0 pre: mctx=0x00119758 type=2 band=0 ch=6 ... state4=0x.. count=1 entry0=0 published=0x00174bf0 ... perlink=0x00174bf0 pub=0x00174bf0 plink6c6=0 (... gate text; G16 open ...)
        # THE SECOND-FIRE PASS MARKER: count=1 entry0=0.  A "count=2 entry0=4"
        # line is the first-block symptom -> the C2 band selector was not 1
        # (check cat /sys/module/hi5622_wifi/parameters/ctx_create_band), or a
        # pre-existing latch/scan posted a second VAP add - abort, power-cycle.
    cfg80211: start_ap beacon_static frame %u/%u 'vap_start_g0' posted (40 B, g0 id1 key 0x0065, field B=0, body {00,01,00,00,...} (body[2] = the band))   <-- THE ONLY 0x0065
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=0 state1=.. state4=0x.. vap=0x01010f18 vap+0x10=0xffffffff (G12 pass - the 0x0242 band start may be posted; the VAP+0x10 value is the expected window artifact, evidence only)
    cfg80211: vap_start_g0 G16 post: perlink=0x00174bf0 b6b8=0x... b6c0=0x... b6c4=16 b6c6=1 (G16 pass - the beacon state exists at the ctx+0x4B0 record); P14c record: c6b8=... 
    cfg80211: vap_start_g0 G17: p4a0=0x... p49c=0x... p4a6=... p4f7=... (the template is published (0x5F450 success))
    cfg80211: start_ap beacon_static frame %u/%u 'band_start' posted (33 B, g0 id1 key 0x0242, subcmd=1 sync start, field B=0)
    cfg80211: band_start post: module=0 bandobject=nonzero state[1]=2 state[4]=0x00 counter=1 vap=0x01010f18 vap+0x10=0xffffffff (...)
    cfg80211: start_ap band arm evidence (band=0): run 0x40101220=0x0000000b susp 0x40101208=0x00000000 | band0: en 0x40108214=0x0000000f start 0x4011080C=0x00000001 trx 0x4010820C=0x... self 0x40108228=0x00000f00 pulse 0x4011051C/20=0x000000ff/0x000000ff | band1: en 0x4010C220=0x00001039 mode 0x40114548=0x00006101 trx 0x4010E150=0x00000033 start 0x4011480C=0x...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post; ...)
    wlan0: AP-ENABLED

Then the on-air check from the **host** (the box cannot prove its own
emission):

    iw dev <OBS> scan freq 2437 2>/dev/null | grep -c cudy-ap-test-he    # expect 1

**PASS (per boot)** = the `AP-ENABLED` line + exactly one `frame post
'vap_start_g0'` + exactly one `frame post 'bcn_interval'` + the G15c pass +
the G12 pass + the G16 pass (b6c4=16 b6c6=1) + the G17 published + the
`band_start post: state[1]=2 state[4]=0x00 counter=1` line + the trailing
SKIPPED line + page `0x86807FEF`/state 1/mask 0 throughout + the host scan
sees `cudy-ap-test-he`.

**THE FIRE'S PASS = PASS on 3 consecutive fresh power-cycled boots.**

Also capture the classifier (it is the same words as the arm-evidence line;
run it for the record and for the failed boots):

    ssh root@192.168.1.1 sh /root/beaconvar-2g-probe.sh 2>&1 | tee /tmp/bv2g-probe.log

## H3 - the verdict table (one boot per row; never relax a gate in a boot)

| observation | meaning | next |
| --- | --- | --- |
| the full PASS + the host scan sees the BSS | the gated band-0 order + the green_ap arm reaches on-air | rotate the same recipe on 2 more fresh boots; if 3/3, close the lane and re-run the RX line |
| G2 REFUSED with count=2 entry0=4 | the C2 ctx-create bound band 0 (its band selector was 0) | check `ctx_create_band` = 1 in the load line; if it is 1 and the line persists, a scan/latch posted a second VAP add - abort, power-cycle, capture the pre line |
| G16 pre REFUSED (perlink/pub mismatch, 6C6 stale) | the 0x0064 bind did not run or the state is stale | clean negative; capture the pack; the same boot class as old class-B; next = the bind/publish wait lane (read band+0x1A00 at the vap_add) |
| G15c miss + the ONE 0x0006 re-stage + G15c pass | the band mirror had not been staged; the vendor message repaired it | proceed (this is the designed behaviour) |
| G15c still != 0x64 after the re-stage | the 0x0006 worker did not reach band 0 | clean refusal before the 0x0065; capture both words; next = the 0x0006 band-0 decode |
| G12 FAIL (mctx[0x0e] != 1 after the 0x0065) | the 0x0065 event did not take effect | capture the pre/post packs and power-cycle; do not post the 0x0242 |
| G16 post REFUSED (b6c6 != 1 / b6b8/b6c0 zero) | the per-link beacon state did not land | clean negative; the class-B datum; next = the 0x5F450/0x5E95C outcome lane |
| the arm-evidence line shows state[1]=2/counter=1 but D1 != 0xF or the host scan sees no BSS | the green_ap arm ran but the emission is still lost | class C candidate; capture the F-pack + the UART log ids and hand to the emission lane (wifi-fw-macair M4b) |
| the arm-evidence line shows state[1]=0 / state[4]=0xFF after the band_start post | the 0x4AE7C resolver refused band 0 | capture `A8/B3/B4/B8` from the probe pack; next = the resolver's band-0 gate decode |
| page/state/mask anomaly | firmware fault | power-cycle, recovery, capture the UART; roll back to the previous accepted module (beaconfix3 `32b1655c` or the image module `a717c86d`) |
| any -EIO refusal | clean negative | power-cycle; capture the pack; report - do not relax a gate in this boot |

## H4 - abort rules (inherited + new)

1. One rung per fresh boot; never re-post a consumed frame in the same boot.
2. Exactly one key-0x0006 per boot (the G15c repair is a single bounded
   attempt, never a loop); exactly one key-0x0065 (the trailing ap_vap_start
   is skipped by the single-post rule - a second 0x0065 is an abort).
3. Never post key 0x0065 twice; never use the 0x0242 forced start (subcmd 2)
   as a shortcut; `band_start_fallback` stays 0.
4. Never write CA `0x400392F0`; never read the RC misc window; never `rmmod`
   after the CPU release; never touch endpoint 0001:00:00.0.
5. A read fault in the probe pack is recorded, not retried; no writes in the
   probe path.

## H5 - what the Lead captures

* the full plan line and every dmesg line in H2 (verbatim), the `band arm
  evidence` line, the AP-ENABLED line, and the trailing SKIPPED line;
* the host observer scan output (the BSS count and the SSID/channel);
* the probe pack output (`/root/beaconvar-2g-probe.sh`) for the record;
* the page/state/mask triple before and after the AP start;
* the UART capture (read-only, absolute path) and, on any failure, the
  handshake page/mask and the rollback module state.

Evidence goes under `build/evidence-bench-gates/<date>-beaconvar/` (gitignored);
the lane's `evidence/` gets the analysis copy. `/tmp` is not evidence.
