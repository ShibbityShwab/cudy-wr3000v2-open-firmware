# RUNBOOK-0065FIX - the beacon-state fix fire: G15/G16/G17 gates + the single 0x0065 on the R5-merged lineage

**Lane:** `wifi-beacon-fix-0065`, 2026-11-28. **This lane never fires.** The
Lead fires with the resident bench procedure: bench link PASS, recovery card
READY, human at the bench, UART capture read-only. One rung per fresh boot,
no in-place re-post of a consumed frame. Inherit **all** non-negotiables from
`../wifi-beacon-state-0065/FIRE-RECIPE.md` (this lane's fire is its R0-R6
executed), `../wifi-fire-prep/RUNBOOK-R5.md` and the band1-start-send
FIRE-RECIPEs: recovery armed, UART read-only (never write to the tty), never
write CA 0x400392f0, never read the RC misc window 0x10161000..0x1016ffff,
never rmmod after the CPU release, never touch endpoint 0001:00:00.0, a
page/state/mask anomaly -> power-cycle, no blind flash.

**Module under test:** the host-built beaconfix module - the R5-merged
lineage (the fireprep port, base control `e0f3a2df` reproduced in this lane)
plus the committed patch `patches/0001-beaconfix-0065-gates.patch`:

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **381,972 B** sha256 **`e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47`** |
| `.text` | 167,604 B sha256 **`9c1498232b7e899267fcaa8e2287a14793a4e14f00455d7d7b2a7ecbd22883bf`** |
| params | **68 - the parameter set is byte-identical to the R5-merged control (no new parameter)** |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build log | **0 warnings, 0 errors** |

The fix (fail-closed, one dmesg line per gate, values printed for the bench):

1. **G15** - after the ap_cfg (0x0127) post, poll `u32[VAP+0x10]` until it
   equals the staged `beacon_interval` (bounded 300 ms). A mismatch
   (0xFFFFFFFF / 0 / drift) refuses with `-EIO` BEFORE the 0x0065: no frame,
   no write.
2. **G16 pre** - before the 0x0065: `u32(mctx+0x4B0)` must be nonzero and
   equal `u32(0x15FF70)`, and `u8(perlink+0x6C6)` must be 0. Refuses `-EIO`.
3. **G16 post (P14b/P14c)** - after the 0x0065: re-read
   `perlink+0x6B8/+0x6C0/+0x6C4/+0x6C6` at the ctx+0x4B0 record and the
   +0xC00 record; `+0x6C4 == 16` / `+0x6C6 == 1` must hold at the ctx+0x4B0
   record or the 0x0242 is refused `-EIO`.
4. **G17** - read `ctx+0x4A0/0x49C/0x4A6/0x4F7` after EACH 0x0065 post
   (evidence; which 0x5F450/0x5E95C outcome ran).
5. **Single-post** - with `vap_start_g0=1` the carrier's trailing
   `ap_vap_start` (the second 0x0065 whose tail runs the 0x5E95C teardown)
   is **skipped** in-driver. `beacon_vap_start=0` is the equivalent load-line
   knob: the driver prints the SKIPPED line either way, and exactly ONE
   `frame post 'vap_start_g0'` line may appear per boot.

## H0 - host preconditions (read-only)

    uname -r                                  # 6.18.60
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
        # expect e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47
    stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko   # 381972
    modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68
    modinfo -p /lib/modules/6.18.60/hi5622_wifi.ko | grep -E '^(vap_add_index|vap_start_g0|band_start|band_start_fallback|he_caps|ba_enable|beacon_vap_start|ap_start_mode):'
    D=/sys/bus/pci/devices/0000:00:00.0
    cat $D/boot $D/status                     # page 0x86807FEF / state 1 / mask 0

STOP if the module sha/size/param count differs (wrong build) or the chip
state is not healthy. A fresh power-cycle before the load is required. The
image answers SSH at **192.168.1.1** (image #3 acceptance).

## H1 - fresh power cycle, deploy, ONE load (no retry)

    scp /tmp/beaconfix-art/hi5622_wifi.ko root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko

**The load line = the accepted R5 line from `../wifi-fire-prep/RUNBOOK-R5.md`
H1, byte-for-byte** (`beacon_vap_start=1` stays; the in-driver single-post
gate skips the trailing second 0x0065 - the SKIPPED dmesg line is the wire
proof). The equivalent knob, if the SKIPPED line is ever absent, is
`beacon_vap_start=0` with everything else identical:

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

Verify the knobs (the R5 rung + the single-post pair):

    for p in band5g vap5g ap_chan_wait_ms beacon_static desc_table dfs_mode \
             band_start band_start_fallback vap_add_index vap_start_module \
             vap_start_g0 he_caps ba_enable beacon_vap_start ap_start_mode; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # 1 1 300 1 1 1 1 0 0 0 1 1 0 1 0

STOP if any value differs. Then the proven boot ladder on endpoint 0000 ONLY
(prepare/upload/verify/seed/hcc_arm/hcc_loop/release, release **0x5A5A
only**), then **the interface add BEFORE the C2 pair**, then the C2 pair with
**TYPE 1** (the bench lesson: type 3 leaves mask 0x12 and kills the H2D
dispatch; type 1 keeps mask 0/golden; the pre-C2 interface add gets the clean
user_add refusal instead of a firmware fault):

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                   # exactly phy0
    iw reg set US
    iw phy phy0 interface add wlan5 type __ap
        # dmesg: frame post 'user_add': REFUSED (core phase is not ACTIVE ...)
    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/h2d_ctx_create                 # TYPE 1 (not 3!)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
    cat $D/boot $D/status      # 0x86807FEF / 1 / 0

## H2 - the ch40 AP start (the rung)

    # the wlan5 interface was already created before the C2 pair (above):
    ip link set wlan5 up
    cp /etc/hi5622/hostapd-open.conf /etc/hi5622/hostapd-open-5g40.conf
    sed -i 's/^interface=.*/interface=wlan5/; s/^ssid=.*/ssid=cudy-ap-test-5g40/; s/^hw_mode=.*/hw_mode=a/; s/^channel=.*/channel=40/' /etc/hi5622/hostapd-open-5g40.conf
    grep -E '^(interface|ssid|hw_mode|channel|beacon_int|dtim_period)=' /etc/hi5622/hostapd-open-5g40.conf
        # wlan5 / cudy-ap-test-5g40 / a / 40 / 100 / 2
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

**Expected dmesg, in THIS order (the R5 order lines + the new gate lines):**

    cfg80211: start_ap beacon_static=1 plan (9 steps): vap_add desc_table dfs_mode ap_chan ap_ssid ap_cfg vap_start_g0 band_start ap_vap_start
    frame post 'ap_cfg': ... consumed ...
    cfg80211: start_ap beacon_static: AP config posted BEFORE the 0x0065 VAP start / 0x0242 band start (R5): beacon_interval=100 dtim=2 ...
    cfg80211: start_ap beacon_static: ap_cfg staged - G15 poll: VAP+0x10 = 0x00000064 == beacon_interval 100 after N ms (G15 pass - the 0x0127 interval store survived; the 0x0065 may be posted)
    cfg80211: vap_start_g0 pre: mctx=0x.. type=2 band=1 ch=40 ... perlink=0x00175a18 pub1=0x00175a18 plink6c6=0 (...; G16 open - the per-link is bound and fresh)
    frame post 'vap_start_g0': g0 id1 total 40 B ... consumed ...   <-- THE ONLY 0x0065
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=1 ... (G12 pass - the 0x0242 band start may be posted)
    cfg80211: vap_start_g0 G16 post: perlink=0x00175a18 b6b8=0x.. b6c0=0x.. b6c4=16 b6c6=1 (G16 pass - the beacon state exists at the ctx+0x4B0 record); P14c record: c6b8=0x.. c6c0=0x.. c6c4=.. c6c6=..
    cfg80211: vap_start_g0 G17: p4a0=0x.. p49c=0x.. p4a6=.. p4f7=.. (the template is published (0x5F450 success))
    frame post 'band_start': ... consumed ...
    cfg80211: band_start post: module=0 ... state[1]=2 state[4]=0x00 counter=1 ...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post; beacon_vap_start=1 is the equivalent load-line knob)

Exactly **one** `frame post 'vap_start_g0'` per boot; a second one is an
abort (the second 0x0065's tail runs the 0x5E95C teardown).

## H3 - the read-only probe pack (verification)

Conversion: firmware RAM phys = `0x40000000 + CA + 0x6B8000`; device IO phys
= `CA + 0x3B8000`. Read with the committed read-only helper.

| # | object | phys | expect on PASS |
| ---: | --- | ---: | --- |
| G15 | `u32[VAP+0x10]` after ap_cfg | two-step via mctx+0x190 | **0x64** (100) before the 0x0065 (the driver gate; capture the poll line) |
| G16a | `u32(mctx+0x4B0)` / `u32(0x15FF70)` | 0x40819C08 / 0x40817F70 | equal, nonzero (0x175A18); re-read both BEFORE and AFTER the 0x0242 (the repoint discriminator) |
| P14b | `perlink+0x6B8/+0x6C0/+0x6C4/+0x6C6` (ctx+0x4B0 record) | 0x4082E0D0/0x4082E0D8/0x4082E0DC/0x4082E0DE | nonzero / nonzero / **16** / **1** |
| P14c | the +0xC00 record (the R5 fire's P14 base) | 0x4082ECD0/0x4082ECD8/0x4082ECDC | compare with P14b - settles the repoint |
| G17 | `ctx+0x4A0/0x49C/0x4A6/0x4F7` | 0x4081BDF8/0x4081BDF4/0x4081BDFE/0x4081BE4F | template published, len <= 0x398 |
| P1 | 0x4010C220 | **0x404C4220** | contains **0x1029** (0 = never armed; 0x1039 = TRX probe value, NOT a start) |
| P16 | 0x40101220 | **0x404B9220** | **bit0 = 1** after the 0x0242 (the 0x4AF0C 0x4B012 store; the R5 fire never read it) |
| P9 | band-1 run-state (bandobj 0x15E570+0x14D0) | 0x40817A40 | u8+1 = 2, u8+4 = **0x00** (not 0xFF), u32+0x64 = **1** (exactly one start) |
| P12 | RF image two-step | perlink+0x2D8 -> R+0x3A8/0x3AC | 0x01800060 / 0x03E6138A |
| P13 | on-air beacon | `iw dev OBS scan freq 5200` | **cudy-ap-test-5g40** (the rung) |

**PASS iff** G15 = 0x64, G16a equal/nonzero, P14b = nonzero/nonzero/16/1,
G17 = template published, P9 counter = 1 with state[4]=0x00, P1 contains
0x1029, P16 bit0 = 1, and P13 shows the 5200 MHz beacon; page 0x86807FEF /
state 1 / mask 0 throughout, and exactly one 0x0065 in dmesg.

## H4 - verdict table (one rung per boot)

| observation | meaning | next single change |
| --- | --- | --- |
| all PASS incl. P13 | the interval survival + single-post was the remaining gap | close the lane; no further change |
| G15 times out (`VAP+0x10 != 100` before the 0x0065) | the 0x0127 store does not survive even with the poll - the VAP object is finalized after the staging | STOP before the 0x0065 (clean negative); report the poll values; next = the vendor's per-frame response sync on the 0x0127 itself |
| G16 pre refuses (perlink == 0 or != u32(0x15FF70) or 6c6 != 0) | the per-link was never bound / was repointed / is stale - the 0x0065's only build-skip | STOP before the 0x0065; report both words |
| G16 post refuses (P14b not nonzero/nonzero/16/1) | the 0x0065 posted but the beacon state did not land at the ctx+0x4B0 record | the driver already refused the 0x0242 (-EIO); capture the G16/G17 lines and power-cycle |
| P14b zero but P14c nonzero | the per-link was repointed to the +0xC00 record and the build landed on the orphan | capture u32(0x15FF70) before/after each step; next = who repoints (band-start path / second 0x0065) |
| P14b = 16/1 but P13 still no beacon | the beacon state exists and the interval survived - the remaining gap is the firmware-internal cadence/emission gate | hand to the beacon-driver-id probe pack (0x40101220 bit0, CB9, the wheel) - NOT another reorder |
| P16 bit0 == 0 after the 0x0242 | 0x4AF0C did not run its 0x4B012 store | capture the band_start post line + P1/P9 |
| P9 counter advances repeatedly / state1 flips | a second start path is running | capture which frame triggered it; stop |
| any G15/G16 refusal before the wire | clean negative | power-cycle, capture the pack, report - do not relax a gate in this boot |
| page/state/mask anomaly | firmware fault | power-cycle, bench recovery, capture UART |

## H5 - abort rules (inherited + new)

1. One rung per boot; never re-post a consumed frame in the same boot.
2. A G15/G16 refusal must abort BEFORE the 0x0065: no half-started ladder.
3. Never post key 0x0065 twice in one boot (the single-post rule is the fix;
   the second post's 0x5E95C tears the first template down). The dmesg must
   show exactly one `frame post 'vap_start_g0'` and the trailing SKIPPED line.
4. Never use the 0x0242 forced start (subcmd 2) as a shortcut.
5. Never write CA 0x400392f0; never read the RC misc window; never rmmod.

## H6 - what the Lead captures (host-side, read-only)

* the full plan line and every dmesg line, including the G15 poll line, the
  G16 pre/post lines, the G17 line and the "trailing ap_vap_start SKIPPED"
  line (plus the single 0x0065 post line);
* the G15/G16/G17, P14b/P14c, P1, P16, P9, P12 values and the P13 observer
  scan;
* u32(0x15FF70) and u32(mctx+0x4B0) before AND after the 0x0242 (the repoint
  discriminator);
* the page/state/mask triple and a UART capture (read-only, absolute path).
