# FIRE-ORDER - the next bench block: one module, one rung, one fresh power-cycled boot

**Lane:** `firepack` (host-only preparation lane), **2026-11-28** (repo clock; host
2026-11-27). **HOST-ONLY:** this document is the commanded sequence only - the Lead
fires with a human at the bench, bench link PASS, recovery door READY and a read-only
UART capture. Artifacts live in the durable firepack
`/home/shibbityshwab/firepack/` (pins in [MANIFEST.md](MANIFEST.md)); the deployed
file on the box is always `/lib/modules/6.18.60/hi5622_wifi.ko`.

**Ledger prior (newest entries win - 2026-11-28):** the RX delivery gate is walked to
the hardware boundary and CLOSED host-side (the class field is host-unwritable, 14:20);
the 5 GHz beacon host side is CLOSED (fire 3, 10:30); the box needs a power-cycle to
clear the last fire's fault and the module on disk is the w3knob build (0e237c62)
(STATUS 4.5). **This block therefore = the two gate rungs as a clean-boot
re-confirmation of the rebuilt artifacts, then the feature rungs that are unfired or
need their recorded PASS re-confirmed on the pinned artifact.** Do not expect either
gate rung to change its verdict: re-firing them is an artifact-identity + clean-boot
record check, not a new hypothesis.

Inherited non-negotiables (BENCH-FACTS / LESSONS / RUNBOOK; every rung below):
recovery door armed (power-off + RESET held through the counter + TFTP READY) before
any fire; UART capture **read-only** to an absolute path (never type to the tty, never
the read-write `3<>` open); bench link PASS; no human at the bench = no fire; never
write CA `0x400392f0`; never read RC misc `0x10161000..0x1016ffff`; **never rmmod after
the CPU release** (a reload is a fresh golden boot); a page/state/mask anomaly or any
UART exception -> physical power-cycle, never an in-boot retry; a consumed frame is
never re-posted; no blind flash.

---

## 0. Host preflight (before any bench action)

    # 1. the pins (offline, host)
    sh /home/shibbityshwab/firepack/verify.sh          # expect: 18/18 match, 0 drift

    # 2. identify the artifact for the rung (example: w3knob)
    cat /home/shibbityshwab/firepack/w3knob/PIN.txt    # sha256 / size / params / vermagic
    FP=/home/shibbityshwab/firepack

    # 3. the bench gates
    tools/bench-link.sh                                 # must PASS (enp195s0f3u1, 192.168.1.88/24)
    tools/recovery-card.sh                              # must say READY (TFTP 69 armed, human present)

    # 4. deploy for the rung (the module is never auto-loaded: autoload=0)
    tools/rscp.sh "$FP/w3knob/hi5622_wifi.ko" \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko

    # 5. box-side identity (the H0 gate of the rung; STOP on any mismatch)
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko       # == PIN.txt sha256
    stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko      # == PIN.txt size
    modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # == PIN.txt params

`192.168.1.1` is our image on the bench link (the newest runbooks). The older lane
recipes that say `192.168.10.1` refer to the vendor LAN; use the address
`tools/bench-link.sh` reports.

**C2 rule (supersedes every older recipe):** the context-create is
`echo 1 > $D/h2d_ctx_create` - **TYPE 1, never 3**. Type 3 (the image loader's old
default) leaves the firmware mask 0x12 and the H2D dispatcher stops acking every frame
after the C2 pair (bench-proven 4/4 boots, ledger 2026-11-27 23:45). Two lane recipes
below (`twt` H4, `app-ie` H2) still print `echo 3` - they predate that lesson; use
TYPE 1 for them too. Keep the lone interface-add **before** the C2 (the clean
`user_add` refusal); posting it in ACTIVE phase faults the firmware.

**Fresh boot per rung** (`STATUS` 4.5): the last fire left a fault; start the block
with a physical power-cycle. One module load per boot, one rung per boot.

---

## 1. The order (12 fresh boots; one module = one boot)

| # | rung | module (firepack) | fire file | AP | ledger prior | status |
| ---: | --- | --- | --- | --- | --- | --- |
| R1 | **A - RX delivery gate (W3)** | `w3knob` | `hi5622_wifi.ko` | 2.4 ch6 | fired 14:20: class field host-unwritable, W3 CLOSED (that boot was degraded) | re-confirm on a clean boot |
| R2 | **B - 5 GHz beacon** | `beaconfix3` | `hi5622_wifi.ko` | 5G ch40 | fired 10:30: every host gate PASS, P13 no beacon (firmware-internal) | re-confirm |
| R3 | **C - monitor R1** | `monitor2` | `hi5622_wifi.ko` | 2.4 (AP at the end) | **never fired** | NEW - 2 boots (no-rmmod split) |
| R4 | **C - 160 MHz width** | `dfs160b` | `hi5622_wifi.ko` | 5G ch36/160 | **never fired** (the sibling dfs160 `ht_bw=1` is the UAPI-defect module - DO NOT fire that one) | NEW - R1a + R1b |
| R5 | **C - app IE** | `app-ie` | `hi5622_wifi.ko` | 2.4 ch6 | fired 09:00: frame posted+consumed, firmware slot empty (appie2: the mirror-before-post is the missing step) | re-confirm the frame pipeline |
| R6 | **C - rate control (corrected C2)** | `rc2` | `hi5622_wifi.activity.ko` | 2.4 ch6 | FIRED PASS 2026-11-26 20:00 (SET+GET, firmware answered) | re-confirm |
| R7 | **C - TWT-enable** | `twt` | `hi5622_wifi.installed.ko` | 2.4 HE ch6 | fired 2026-11-26: TWT enabled host-side | re-confirm |
| R8 | **C - BA TX core** | `ba-tx` | `hi5622_wifi.ko` | 2.4 ch6 | B2 FIRED PASS 2026-11-26 13:00 | re-confirm |
| R9 | **C - BA skeleton B1** | `ba-skeleton` | `hi5622_wifi.ko` | 2.4 ch6 | B1 FIRED PASS 2026-11-27 06:00 | re-confirm |
| R10 | **C - BA skeleton B2** | `ba-skeleton` | `hi5622_wifi.ko` | 2.4 ch6 | B2 PASS on the wired core (ba-tx) | inert/negative control |

**Timeboxed minimum (6 boots, if the block is cut short):** R1 (w3knob, 1) +
R2 (beaconfix3, 1) + R3 (monitor2, 2) + R4 R1a (dfs160b, 1) + R5 (app-ie, 1).
Those are the two gate confirmations, the only never-fired no-write feature rung and
the only never-fired feature rung. R6-R10 are re-confirmations of recorded PASSes.

Every rung ends with the same safety read before the next power-cycle:

    D=/sys/bus/pci/devices/0000:00:00.0
    cat $D/boot $D/status          # page 0x86807FEF / state 1 / mask 0
    cat $D/h2d_status              # phase=ACTIVE ok=2 timeout=0 refused=0

A page/state/mask anomaly -> physical power-cycle, capture, and **do not** continue the
rung; redeploy the prior artifact (rollback matrix) before the next boot.

---

## R1 (A) - w3knob: the RX delivery gate (the fail-closed W3 window write)

**Deploy:** `/home/shibbityshwab/firepack/w3knob/hi5622_wifi.ko`
(388,724 B, sha256 `0e237c62...19d2ae`, 68 params - the beaconfix3 artifact + patch
0004, no new parameter).

1. Fresh power-cycle; deploy; identity check (0.5 above).
2. **Load** (the accepted R5 line, byte-for-byte - no new parameter to add):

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
            allow_unseeded_release=0

3. **Boot ladder** (endpoint 0000 ONLY; release 0x5A5A only):

        D=/sys/bus/pci/devices/0000:00:00.0
        for a in prepare upload verify seed hcc_arm hcc_loop; do echo 1 > $D/$a; sleep 1; done
        echo 1 > $D/release

4. **Interface before C2** (expect the clean refusal line, no write):

        for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
        iw reg set US
        iw phy phy0 interface add wlan0 type __ap
        cat $D/boot $D/status      # 0x86807FEF / 1 / 0

5. **W2 record heads** (the createland preconditions that DO stick; verify with
   `bar0read3`; skip W1 if the D1 gate word @0x40821E90 is the live pointer):

        bar0write3 0x40831758 0x00000000      # k=0
        bar0write3 0x40832298 0x00000001      # k=1 (0xB40 stride)
        bar0write3 0x40832DD8 0x00000002      # k=2
        bar0write3 0x40833918 0x00000003      # k=3
        bar0write3 0x40834458 0x00000004      # k=4

6. **C2 TYPE 1** then **the 2.4 AP** (H3 of W3-KNOB):

        echo 1 > $D/h2d_ctx_create
        echo 1 > $D/h2d_txq_sync72
        cat $D/h2d_status                       # phase=ACTIVE ok=2 timeout=0 refused=0
        ip link set wlan0 up
        sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; \
                s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' \
            /etc/hi5622/hostapd-open-ax.conf
        /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log
        # wait AP-ENABLED; page golden:1 / mask 0 throughout

7. **The decisive read (before any write):**

        bar0read3 0x403B82CC       # expect 0x00004f2e (class nibble 7 => W3 authorized)
                                   # if the nibble is 1: STOP, do not fire the knob

8. **THE FIRE (one echo; the driver's own iATU window write; once per load):**

        echo 1 > $D/w3_class_field
        dmesg | tail -5
        # expect the W3-CLASS-FIELD line with before=0x00004f2e rmw=0x0000432e
        # after=<the driver's own read view>; record it verbatim.

9. **Stimulus + verification (H6):** laptop auth attempt at `cudy-ap-test-he`; then the
   D2H catalogue + counter ladder: host `g1 id13` count pre/post, the P24 dword
   @0x4082D8B0 (+0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE) pre/post, mask CA 0x40008.
   Never re-read the class register with `bar0read3` as the verdict.

**Expected PASS (W3-KNOB):** after nibble 1, host `g1 id13 > 0`, page `golden:1`,
mask 0. **Ledger prior (2026-11-28 14:20):** the driver's window write left the read
view at 0x4f2e and the firmware degraded (mask 0x1a) on a boot where the AP start had
already failed. A clean re-fire either (a) reproduces the same "write view != read
view" line -> the W3 stays closed (record the clean line), or (b) opens the gate ->
the F1 re-test below becomes possible. **Do not re-echo the knob in the same boot**
(the latch refuses; a second echo is not evidence).

**Verdict table:** see `wifi-rx-class-gate/W3-KNOB.md` sec. PASS / verdict. Record:
the dmesg W3-CLASS-FIELD line, the AP-ENABLED line, the pre/post counters, page/mask.

**Rollback:** power-cycle; redeploy `_controls/image3-a717c86d/hi5622_wifi.ko` (the
shipped module) or the prior rung's artifact; verify its pin.

---

## R2 (B) - beaconfix3: the 5 GHz ch40 beacon (the corrected interval gate)

**Deploy:** `/home/shibbityshwab/firepack/beaconfix3/hi5622_wifi.ko`
(386,308 B, sha256 `32b1655c...86fc06`, 68 params).

1. Fresh power-cycle; deploy; identity check.
2. **Load:** the SAME 68-parameter line as R1 step 2 (byte-for-byte - the fix adds no
   parameter).
3. **Boot ladder** = R1 step 3; **interface before C2** = R1 step 4 but add `wlan5`:

        iw phy phy0 interface add wlan5 type __ap
        # dmesg: frame post 'user_add': REFUSED (core phase is not ACTIVE ...)

4. **C2 TYPE 1** = R1 step 6 (`echo 1`, `$D/h2d_txq_sync72`), then:

        ip link set wlan5 up
        sed -i 's/^interface=.*/interface=wlan5/; s/^ssid=.*/ssid=cudy-ap-test-5g40/; \
                s/^hw_mode=.*/hw_mode=a/; s/^channel=.*/channel=40/' \
            /etc/hi5622/hostapd-open-5g40.conf
        /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

5. **Expected dmesg (in order):** the 10-step plan, `ap_cfg` staged, **G15c** line
   (`band+0xdb8=0x00000064 == beacon_interval 100`, CPU 0x15f328), the one
   `bcn_interval` post (G19c), the one `vap_start_g0` post (the ONLY 0x0065), G16 post
   (`b6c4=16 b6c6=1`), G17, `band_start post`, the trailing `ap_vap_start SKIPPED` line.
6. **Probes (H3):** G15c/G19c @0x40817F28 = 0x64; V-ev @0x407D18E8 = 0x01010F18
   (evidence); G16a equal/nonzero; P14b 0x4082E0D0..DE = nonzero/nonzero/**16**/**1**;
   P1 @0x404C4220 contains 0x1029; P16 @0x404B9220 bit0=1; P9 @0x40817A40 counter=1
   state[4]=0x00; **P13 `iw dev OBS scan freq 5200` shows `cudy-ap-test-5g40`**.

**Expected PASS:** all gates above + P13. **Ledger prior (2026-11-28 10:30):** every
host gate PASSed, P14b=16/1, the band1 common timer fired - **P13 showed nothing**; the
lane's own verdict = the residual is firmware-internal (hand to the beacon-driver-id
probe pack, not another reorder). Re-firing records whether the emission variance of
this boot changes that; **a P13 miss is not a new defect and must not trigger another
reorder**. Never post a second 0x0065 or a second 0x0006.

**Rollback:** power-cycle; redeploy `_controls/image3-a717c86d/hi5622_wifi.ko` or the
prior artifact.

---

## R3 (C) - monitor2 R1: the metadata-only monitor channel (never fired)

**Deploy:** `/home/shibbityshwab/firepack/monitor2/hi5622_wifi.ko`
(1,471,772 B, sha256 `8e797417...e94832a`, 65 params - the IMAGE #3 base + `monitor`).

**Honest split (the lane recipe assumes an in-boot reload; the project's
never-rmmod-after-release rule forbids it):** the lane's R1 steps 1-6 reload the module
within one boot. Split them across two fresh boots:

**Boot A - `monitor=0` negatives (no firmware write):**

    insmod /lib/modules/6.18.60/cfg80211.ko
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
        allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 \
        vap_start_first=1 vap_start_mode=1 vap_start_module=0 scan_dwell_ms=60 \
        hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 \
        rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 \
        wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 \
        scan_band_cfg=0 band5g=0 vap5g=0 ap_chan_wait_ms=300 desc_table=0 \
        dfs_mode=0 he_caps=1 ba_enable=0 mgmt_tx=0 mgmt_rx=0 sta_ops=0 \
        eapol_rx=0 sta_user_del=0 data_tx=0 data_tx_peer=1 data_tx_protect=0 \
        data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 \
        rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 monitor=0
    # wiphy wait -> boot ladder -> interface add (pre-C2) -> C2 TYPE 1 -> AP up
    iw dev wlan0 interface add mon0 type monitor        # PASS1: type monitor + radiotap
    ip link set mon0 up
    iw dev mon0 set channel 6                           # expected ERR: -EOPNOTSUPP (monitor=0)

    (This `monitor=0` load line is **derived - the lane gives no explicit insmod line**:
    it is the accepted IMAGE #3 64-parameter profile (app-ie FIRE-RECIPE H1 minus the
    two app_ie parameters) + `monitor=0`. Record it in the runbook if it is used.)

**Boot B - `monitor=1` positives:**

    # same line, last parameter monitor=1; wiphy wait -> ladder -> interface add -> C2 TYPE 1
    iw dev wlan0 interface add mon0 type monitor
    ip link set mon0 up
    iw dev mon0 set channel 6        # PASS2: rc=0 + dmesg 'metadata only - no firmware tune'
    iw dev mon0 set channel 36       # PASS2b
    iw dev mon0 set channel <disabled>  # PASS2c: -EINVAL
    # then start the AP on its normal channel (hostapd unchanged) -> a later set channel = -EBUSY (PASS2d)
    tcpdump -i mon0 -e -c 1          # expected timeout while the F1 is open (negative control)
    # page/mask unchanged: PASS3 (no firmware write occurs in R1)

**Expected PASS:** PASS1 + PASS2/2b/2c + PASS3 + the negative capture control. **R2
(mirror capture) is BLOCKED on the RX gate (F1)** - do not fire it as a PASS claim; it
becomes possible only if R1's W3 re-fire opens the class gate.

**Rollback:** power-cycle; redeploy the prior artifact. No persistent write occurs in
R1 - the monitor netdev disappears with the module.

---

## R4 (C) - dfs160b R1a/R1b: the 160 MHz width selector (never fired)

**Deploy:** `/home/shibbityshwab/firepack/dfs160b/hi5622_wifi.ko`
(383,020 B, sha256 `006a94cf...c0a183`, 68 params = 66 base + `ht_bw` + `dfs_cac`).
**This is the 6.18-UAPI-correct module**; the sibling `dfs160` (task-240) `ht_bw=1`
module pins the pre-5.19 enum and must NOT be fired (ledger 2026-11-27 11:00).

**R1a - `ht_bw=1`, 5G ch36/160:**

    insmod /lib/modules/6.18.60/cfg80211.ko
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
        allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 vap_start_first=1 \
        vap_start_mode=1 vap_start_module=0 vap_add_index=0 vap_start_g0=1 \
        hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 \
        beacon_static=1 beacon_vap_start=1 wpa_keys=1 wpa_key_module=0 \
        sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 scan_band_cfg=0 band5g=1 \
        vap5g=1 ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 \
        band_start_fallback=0 dfs_set=0 ht_bw=1
    # knob readback: 1 1 300 1 1 1 1 0 0 1
    # boot ladder -> wlan5 interface add (pre-C2) -> C2 TYPE 1 -> hostapd:
    iw reg set US
    iw phy phy0 interface add wlan5 type __ap
    ip link set wlan5 up
    cp opensource/docs/incoming/dfs160b/hostapd/hostapd-160.conf /tmp/hostapd-160.conf
    /usr/sbin/hostapd -dd -t /tmp/hostapd-160.conf 2>&1 | tee /tmp/hostapd-160.log

**R1a expected PASS:** D2 `width=5 -> H2D key 0x0124 body[1]=3 (160 MHz)`; D3 the ctx
word `0x00030124` (ch36/band1/bw3); D4 the `ap_chan` frame consumed; D13 page
`0x86807FEF`/state 1/mask 0. D14 (observer sees the 160 MHz beacon) is the T2 jackpot,
gated on G2 - do not mark R1a FAIL for a missing beacon.

**R1b - the control (fresh boot, `ht_bw=0`, same config):** no width-selector line;
ctx word `0x00000124`. This is D5, a hard PASS for the "legacy default" claim.

**Not in this block unless time permits:** R2a/R2b DFS/CAC (ch52, `dfs_cac=1
dfs_set=0`), R2c TDWR, R1c 80 MHz. Those need their own fresh boots and the lane's
`FIRE-RECIPE.md` sec. R2 (the cold CAC fail-closed pack is the PASS there).

**Rollback:** power-cycle; redeploy `_controls/image3-a717c86d/hi5622_wifi.ko` or the
prior artifact. The ARM/pre-0x0065 refusal is fail-closed by design - it is a clean
negative, not a crash.

---

## R5 (C) - app-ie: the vendor IE (0xDD) collection + g0 0x20 post (re-confirm)

**Deploy:** `/home/shibbityshwab/firepack/app-ie/hi5622_wifi.ko`
(364,516 B, sha256 `2a2fff35...263e2`, 66 params = 64 + `app_ie` + `app_ie_type`).

    insmod /lib/modules/6.18.60/cfg80211.ko
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
        allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 \
        vap_start_first=1 vap_start_mode=1 vap_start_module=0 scan_dwell_ms=60 \
        hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 \
        rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 \
        wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 \
        scan_band_cfg=0 band5g=0 vap5g=0 ap_chan_wait_ms=300 desc_table=0 \
        dfs_mode=0 he_caps=1 ba_enable=0 mgmt_tx=0 mgmt_rx=0 sta_ops=0 \
        eapol_rx=0 sta_user_del=0 data_tx=0 data_tx_peer=1 data_tx_protect=0 \
        data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 \
        rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 \
        app_ie=1 app_ie_type=4
    # wiphy wait -> boot ladder -> wlan0 interface add (pre-C2) -> C2 TYPE 1 (never 3)
    # 2.4 GHz AP with the vendor element:
    cp /etc/hi5622/hostapd-wpa2-wpa3.conf /tmp/hostapd-2g-appie.conf
    printf '\nvendor_elements=dd0a00112233617070696521\n' >> /tmp/hostapd-2g-appie.conf
    iw reg set US
    iw phy phy0 interface add wlan0 type __ap
    ip link set wlan0 up
    /usr/sbin/hostapd -B -t -P /var/run/hi5622-hostapd.pid /tmp/hostapd-2g-appie.conf

**Expected PASS:** the plan line ends with `app_ie` after `ap_vap_start`; the
`'app_ie' posted` line (g0 id 0x20, the collected `ie_len`, type 4, mode 0, >=1 vendor
IE, VAP/module=0); the frame size is 23 + the element TLV; AP-ENABLED; page golden.
The `slot(class 4)=vap+...` readback is **recorded evidence, not a PASS gate**:
ledger 2026-11-27 09:00-10:30 proved the slot stays empty for all four classes (the
vendor path is the WEXT `mac_vap_save_app_ie` mirror-before-post, not the AP-start's
posting). Do not claim the on-air 0xDD element from this module.

**Caveat:** the lane recipe prints `echo 3 > $D/h2d_ctx_create`; use **TYPE 1** (the
corrected-C2 rule) - this module has no attestation attr, so verify
`cat $D/h2d_status` = phase ACTIVE / ok=2 / timeout=0 and the page stays golden.

**Rollback:** power-cycle; redeploy the prior artifact.

---

## R6 (C) - rc2: the rate-control SET/GET with the corrected C2 (re-confirm PASS)

**Deploy:** `/home/shibbityshwab/firepack/rc2/hi5622_wifi.activity.ko`
(401,884 B, sha256 `3d43a3cd...e294536`, 67 params; `.text` sha256
`ba81e4b3...2ab7839` is the stable identity). This is the **activity strip** - the
form the lane's fire recipe deploys.

    insmod /lib/modules/6.18.60/cfg80211.ko
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin \
        wifi_block_path=hi_wifi/wifi_block.bin \
        h2d_send_budget=8 rate_ctl=1 rate_ctl_fb=4 rate_ctl_arbitrary=0

    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/prepare ; echo 1 > $D/upload ; echo 1 > $D/verify
    echo 1 > $D/seed ; echo 1 > $D/hcc_arm ; echo 1 > $D/hcc_loop
    echo 1 > $D/release                                   # 0x5A5A ONLY

    # the CORRECTED C2 - do not vary
    echo 1 > $D/h2d_ctx_create                            # TYPE 1
    cat $D/h2d_ctx_attest                                 # valid=1 type=1 ctx190/ctx434 != 0
    echo 1 > $D/h2d_txq_sync72                            # only after the attestation
    cat $D/h2d_status                                     # phase=ACTIVE ok=2 timeout=0

    # 2.4 GHz open AP (wlan0, ch6, hw_mode=g) -> AP-ENABLED
    # then the one SET:
    echo auto > $D/rc_rate_mode
    cat $D/rc_status ; cat $D/rc_log
    echo 1 > $D/rc_rate_mode_get                          # R2: the GET (value 00 = auto)

**Expected PASS:** attestation valid=1/type=1 before the TXQ write; AP-ENABLED; the
`RATE_CTL: sent cfg 401 type SET ...` line + exactly one `RATE_CTL rsp` (g1 id3 syn
0x0101, cfg 401, dev_ret 0, value_len 1); `rc_status` `last_blob=91 01 00 0d 00 00 00
00 01 00 00`; page golden/mask 0. **Ledger prior:** FIRED PASS 2026-11-26 20:00 (the
firmware answered SET and GET; the earlier type-3 C2 defect is fixed by this module's
attestation gate). **Never write `h2d_ctx_create=3`** (the driver refuses it).

**Rollback:** power-cycle; redeploy the prior artifact. A stalled frame is never
re-sent; a second rate message class on the same boot is a STOP.

---

## R7 (C) - twt: the TWT-enable frame on the 2.4 GHz HE AP (re-confirm)

**Deploy:** `/home/shibbityshwab/firepack/twt/hi5622_wifi.installed.ko`
(362,540 B, sha256 `ed13145a...c01f93`, 65 params; `.text` `1d7d6dda...f5eb8e4`).

    insmod /lib/modules/6.18.60/cfg80211.ko
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
        allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 \
        vap_start_first=1 vap_start_mode=1 vap_start_module=0 \
        hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 \
        rx_enable=1 beacon_static=1 beacon_vap_start=1 \
        wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 \
        band_vendor=0 scan_band_cfg=0 \
        band5g=0 vap5g=0 ap_chan_wait_ms=0 desc_table=0 dfs_mode=0 \
        ba_enable=0 he_caps=1 twt=1
    # knob readback: 0 0 0 1 1 1 1 0 0 0
    # boot ladder -> wlan0 interface add (pre-C2) -> C2 TYPE 1 (the recipe's echo 3 is
    # superseded; use TYPE 1) -> hostapd:
    /usr/sbin/hostapd -dd -t opensource/docs/incoming/wifi-ax-he-caps/ladders/hostapd-2g-he.conf \
        2>&1 | tee /tmp/hostapd-2g-he.log

**Expected PASS:** the plan lists `twt` LAST (after `ap_vap_start`); the `'twt' posted`
line reports 29 B, key 0x035D, flags 1, `field_b` = the derived AP-start module context;
the read-back `ctx+0xDA` bits 6/7 = **0x40** (the H5 probe: CPU 0x119832, phys
0x407D1832, mask 0xc0); sysfs `twt:` line `param=1 ... posted=1 refused=0`, `last_rc=0`;
AP-ENABLED without the HE refusal; page golden/mask 0. **Ledger prior:** fired
2026-11-26, TWT enabled host-side. The **agreement** half (H6) stays conditional on the
RX gate - do not claim an on-air TWT result.

**Rollback:** power-cycle; redeploy the prior artifact.

---

## R8 (C) - ba-tx: the BA TX core, `ba_enable=1`, no peer (re-confirm PASS)

**Deploy:** `/home/shibbityshwab/firepack/ba-tx/hi5622_wifi.ko`
(406,168 B, sha256 `234b3d4b...04d841`, 66 params - the R5 base + `ba_enable`).

    modprobe cfg80211 2>/dev/null; iw reg set US 2>/dev/null
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \   # the lane recipe used /root/hi5622_batx.ko
      fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
      allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 \
      vap_start_first=1 vap_start_mode=1 vap_start_module=0 \
      rx_enable=1 beacon_static=1 beacon_vap_start=1 wpa_keys=1 \
      wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 \
      scan_band_cfg=0 band5g=0 vap5g=0 \
      ba_enable=1
    # ladder (prepare..release 0x5A5A) -> wiphy wait -> wlan0 add -> C2 TYPE 1
    # -> the proven 2.4 GHz AP (hostapd-open.proven.conf)

**Expected PASS:** insmod=0; ladder all rc=0; page `golden:1` checked AFTER the boot;
**exactly one** `ba: TX-direction block-ack ARMED (ba_enable=1)` (the dual-endpoint
driver has been observed to log it twice - benign if the status line shows one active
channel); **zero** BA traffic lines (`ba_relay`/`ba_ampdu`/`ba_notify`/`ba_mgmt_tx`,
no addba/relay lines); `$D/cfg80211_status` `ba:` line with `peers=0 active=0
pending=0`, every counter 0, `ba_glue: ap_up=1 ... posts=0`; the 2.4 AP is up; page
still golden at the end. **Ledger prior:** B2 FIRED PASS 2026-11-26 13:00. B3+ (the
real BA session) is BLOCKED on the RX gate - do not attempt it in this block.

**Rollback:** power-cycle before any other module load (one-load rule); redeploy the
prior artifact.

---

## R9/R10 (C) - ba-skeleton: B1 no-regression + B2 fail-closed (re-confirm)

**Deploy:** `/home/shibbityshwab/firepack/ba-skeleton/hi5622_wifi.ko`
(359,992 B, sha256 `78460841...33de02`, 58 params = the 5 GHz-ready base + `ba_enable`).

**R9 - B1 (`ba_enable=0`):**

    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
        allow_frames=32 frame_gap_ms=100 h2d_send_budget=10 \
        vap_start_first=1 vap_start_mode=1 vap_start_module=0 \
        rx_enable=1 beacon_static=1 beacon_vap_start=1 \
        wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 \
        band_vendor=0 scan_band_cfg=0 band5g=0 ba_enable=0
    # ladder -> wlan0 add -> C2 TYPE 1 -> the proven 2.4 AP

PASS: rc=0; the same boot/AP lines as the base module; AP-ENABLED; page
`0x86807FEF`/state 1/mask 0; **no `ba:` line in dmesg** (the core is inert).
**Ledger prior:** B1 FIRED PASS 2026-11-27 06:00.

**R10 - B2 (`ba_enable=1`, fresh boot):** same line with `ba_enable=1`; AP up; 60 s
passive observer capture on the AP channel + dmesg. PASS: AP-ENABLED; page golden;
**zero** 802.11 action/category-3 frames from the AP's BSSID; zero `ba:` dmesg lines;
no exception/hcc timeout. **Ledger prior:** the wired-core equivalent passed on
2026-11-26 (batx); the skeleton is provably inert.

**Rollback:** power-cycle; redeploy the prior artifact; never reload the module twice
or restart hostapd on the same load.

---

## Rollback matrix (any STOP -> power-cycle first, then this table)

| symptom | action |
| --- | --- |
| page != `0x86807FEF` / state != 1 / mask != 0 | physical power-cycle; capture dmesg + UART; **do not** probe further; redeploy the previous artifact |
| firmware exception / OAM line / staging != 0 | power-cycle; capture; report; the rung is a clean negative |
| AP start failed but page golden | capture; the rung's non-AP gates may still be evaluable (record); do not restart hostapd on the same load |
| the rung's load line rejected / wrong param readback | wrong artifact or stale module - power-cycle, redeploy from the firepack, re-check the pin |
| first rung has no AP but page is golden | record; re-fire the rung on the next boot (the 2.4 GHz emission variance is a known boot-to-boot property) |
| any hang/no telnet | recovery door: power-off + RESET held through the counter + TFTP (`tools/recovery-card.sh`); a human is required |
| need to go back to the known image module | redeploy `_controls/image3-a717c86d/hi5622_wifi.ko` (358,544 B, shipped IMAGE #3) |

The module on the box is never removed with `rmmod` after the CPU release; a different
module is a different boot. The flash is never touched in this block (no blind flash, no
slot write): every rung is a module load on the flashed image #3.

---

## Never-do list (inherited, every rung)

1. Never write CA `0x400392f0`. Never read the RC misc window `0x10161000..0x1016ffff`.
2. Never `rmmod` after the CPU release; one module load per boot; a reload is a reboot.
3. Never re-post a consumed frame; never a second `0x0065`; never a second `0x0006`
   (`beaconfix3`); never a second W3 knob echo (it latches).
4. Never `echo 3 > $D/h2d_ctx_create` (the corrected C2 is TYPE 1).
5. Never use the 0x0242 forced start (subcmd 2), never the retired bar0write3 sub-base
   flip, never the `/dev/mem` alias class write (the knob exists because that path does
   not land).
6. Never type to the UART tty; capture read-only to an absolute path.
7. Never flash, never write a kernel slot, never touch the vendor endpoint
   `0001:00:00.0` beyond what the runbook names.
