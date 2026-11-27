# RUNBOOK-0065FIX2 - the interval-store fix fire: G18 wait-for-ack + the vendor 0x0006 re-stage (G19) + the G15 self-heal on the beaconfix lineage

**Lane:** `wifi-beacon-fix-0065`, patch 2 (`patches/0002-beaconfix-018-g19.patch`),
2026-11-28. **This lane never fires.** The Lead fires with the resident bench
procedure: bench link PASS, recovery card READY, human at the bench, UART
capture read-only. One rung per fresh boot, no in-place re-post of a consumed
frame. Inherit **all** non-negotiables from
`../wifi-beacon-state-0065/FIRE-RECIPE.md`, `../wifi-fire-prep/RUNBOOK-R5.md`
and `RUNBOOK-0065FIX.md` (this fire is their R0-R6/H0-H6 executed with the
new gates) **plus** the `../wifi-0127-interval-store/FIRE-RECIPE.md` F0-F6
rules: recovery armed, UART read-only (never write to the tty), never write
CA 0x400392f0, never read the RC misc window 0x10161000..0x1016ffff, never
rmmod after the CPU release, never touch endpoint 0001:00:00.0, a
page/state/mask anomaly -> power-cycle, no blind flash. **Never post key
0x0065 twice** (the single-post rule), and **exactly one key-0x0006 per
boot** (the re-stage is one bounded attempt, never a loop).

**Module under test:** the host-built beaconfix2 module - the beaconfix
lineage (base control `e23b4fd9` reproduced in this lane) plus the committed
patch `patches/0002-beaconfix-018-g19.patch` (G18/G19/G15-self-heal). **No
new module parameter** - the load line is byte-for-byte the RUNBOOK-0065FIX
H1 line.

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **385,484 B** sha256 **`99b6677ac8460b77963e1be0e16c75d662e6e53532ba4f69ef3be2724bf7e00a`** |
| `.text` | 168,628 B sha256 **`7db3e9a2bb12461ea15cc75945dc555b62a3135b9a599e8d9851be5d7f261ce9`** |
| params | **68 - the parameter set is byte-identical to the beaconfix control e23b4fd9 (no new parameter)** |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build log | **0 warnings, 0 errors** |

The fix (fail-closed, one dmesg line per gate, values printed for the bench):

1. **G18 - the wait-for-ack observation.** After the ap_cfg (0x0127) post,
   the driver polls its existing **direct D2H reader** for the 0x0127's
   chained response (the firmware table-A "next" id **0x0152**, [I]),
   bounded by 300 ms, and prints the H2D pending mailbox word (out0) either
   way. Evidence-only on timeout - G15 remains the fail-closed gate.
2. **G19 - the vendor's interval re-stage.** The vendor's **key-0x0006**
   beacon-interval frame (the ap_cfg family's g0-id1 carrier: 12-B HCC hdr,
   field B = module = 0, token[16] = 0x01, key @20..21 = 0x0006, body_len
   @22..23 = 4, body[0..3] = interval LE, inherited 4-byte 0xFF pad;
   **32 B pad-inclusive** - the intervalstore FIRE-RECIPE's "28 B" counts
   the 24-byte overhead + 4-byte body without the pad; the family rule is
   pad-inclusive, exactly like the 184-B ap_cfg and the 40-B 0x0065) is
   posted **after ap_cfg (and G18) and before the 0x0065**. The worker
   0x8558D writes band+0xDB8, the 0xF5A18 device word and `VAP+0x10 =
   body[0]` on **every AP ctx** - the store lands on the live record even
   after a VAP supersede. A fail-closed post-read checks band+0xDB8 and
   VAP+0x10.
3. **G15 self-heal.** The gate now repairs instead of only refusing:
   first-poll mismatch -> **ONE** 0x0006 re-stage (the G19 frame) ->
   re-poll (bounded 300 ms) -> still wrong -> `-EIO` before the 0x0065.
   Exactly one 0x0006 per boot in either path: a direct G15 pass consumes
   the regular G19 step; a repaired G15 consumes it as the re-stage.
4. **G16/G17 + the single-post rule** from RUNBOOK-0065FIX stay unchanged.

## H0 - host preconditions (read-only)

    uname -r                                  # 6.18.60
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
        # expect 99b6677ac8460b77963e1be0e16c75d662e6e53532ba4f69ef3be2724bf7e00a
    stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko   # 385484
    modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68
    D=/sys/bus/pci/devices/0000:00:00.0
    cat $D/boot $D/status                     # page 0x86807FEF / state 1 / mask 0

STOP if the sha/size/param count differs; a fresh power-cycle before the load
is required. The image answers SSH at **192.168.1.1**.

## H1 - fresh power cycle, deploy, ONE load (no retry)

    scp /tmp/beaconfix2-art/hi5622_wifi.ko root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko

**The load line = the accepted R5 line, byte-for-byte** (no new parameter,
so it is exactly the RUNBOOK-0065FIX H1 line):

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

Then the proven boot ladder on endpoint 0000 ONLY (prepare/upload/verify/seed/
hcc_arm/hcc_loop/release, release **0x5A5A only**), then **the interface add
BEFORE the C2 pair**, then the C2 pair with **TYPE 1**:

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

    ip link set wlan5 up
    sed -i 's/^interface=.*/interface=wlan5/; s/^ssid=.*/ssid=cudy-ap-test-5g40/; s/^hw_mode=.*/hw_mode=a/; s/^channel=.*/channel=40/' /etc/hi5622/hostapd-open-5g40.conf
    grep -E '^(interface|ssid|hw_mode|channel|beacon_int|dtim_period)=' /etc/hi5622/hostapd-open-5g40.conf
        # wlan5 / cudy-ap-test-5g40 / a / 40 / 100 / 2
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

**Expected dmesg, in THIS order** (the RUNBOOK-0065FIX H2 lines + the new
gate lines):

    cfg80211: start_ap beacon_static=1 plan (10 steps): vap_add desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    frame post 'ap_cfg': ... consumed ...
    cfg80211: start_ap beacon_static: AP config posted BEFORE the 0x0065 VAP start / 0x0242 band start (R5): beacon_interval=100 dtim=2 ...
    cfg80211: start_ap beacon_static: ap_cfg staged - G18 wait: D2H resp id=0x0152 seen after N ms (out0=0x...) - the 0x0127 chain settled; G15 poll next
    cfg80211: start_ap beacon_static: ap_cfg staged - G15 poll: VAP+0x10 = 0x00000064 == beacon_interval 100 after N ms (G15 pass - the 0x0127 interval store survived; the 0x0065 may be posted)
    cfg80211: start_ap beacon_static frame 'bcn_interval' posted (32 B, g0 id1 key 0x0006, body {100}) - the vendor's interval message re-stages VAP+0x10 on every AP ctx (worker 0x8558D)
    cfg80211: bcn_interval post: band+0xdb8=0x00000064 VAP+0x10=0x00000064 (expect 100/100)
    cfg80211: vap_start_g0 pre: mctx=0x.. type=2 band=1 ch=40 ... perlink=0x00175a18 pub1=0x00175a18 plink6c6=0 (...; G16 open - the per-link is bound and fresh)
    frame post 'vap_start_g0': g0 id1 total 40 B ... consumed ...   <-- THE ONLY 0x0065
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=1 ... (G12 pass - the 0x0242 band start may be posted)
    cfg80211: vap_start_g0 G16 post: perlink=0x00175a18 b6b8=0x.. b6c0=0x.. b6c4=16 b6c6=1 (G16 pass - the beacon state exists at the ctx+0x4B0 record); P14c record: c6b8=0x.. c6c0=0x.. c6c4=.. c6c6=..
    cfg80211: vap_start_g0 G17: p4a0=0x.. p49c=0x.. p4a6=.. p4f7=.. (the template is published (0x5F450 success))
    frame post 'band_start': ... consumed ...
    cfg80211: band_start post: module=0 ... state[1]=2 state[4]=0x00 counter=1 ...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post; beacon_vap_start=1 is the equivalent load-line knob)

**The G15 miss alternative** (the self-heal path - replace the G15 pass line
above with this pair; everything else identical, still exactly ONE 0x0006):

    cfg80211: start_ap beacon_static: G15 poll miss (VAP+0x10=0xffffffff) - posting the vendor 0x0006 interval re-stage (body=100) once; G15 re-poll next
    cfg80211: start_ap beacon_static frame 'bcn_interval' posted (32 B, g0 id1 key 0x0006, body {100}) - ...      <-- the re-stage IS the G19 frame
    cfg80211: bcn_interval post: band+0xdb8=0x00000064 VAP+0x10=0x00000064 (expect 100/100)
    cfg80211: start_ap beacon_static: ap_cfg staged - G15 poll: VAP+0x10 = 0x00000064 == beacon_interval 100 after N ms (G15 pass - ...)   <-- the re-poll

Exactly **one** `frame post 'bcn_interval'` and **one**
`frame post 'vap_start_g0'` per boot; a second of either is an abort. A G18
timeout line (`G18 timeout after %u ms (out0=0x..); G15 poll next`) is
evidence-only - G15 still decides; record out0 and retry the id from the
captured event on the next boot.

## H3 - the read-only probe pack (verification)

Conversion: firmware RAM phys = `0x40000000 + CA + 0x6B8000`; device IO phys
= `CA + 0x3B8000`. Read with the committed read-only helper.

| # | object | phys | expect on PASS |
| ---: | --- | ---: | --- |
| G15 | `u32[VAP+0x10]` after ap_cfg (+re-stage) | two-step via mctx+0x190 (mctx 0x119758) | **0x00000064** |
| G19 | band+0xDB8 / VAP+0x10 after the 0x0006 | bandobj 0x15E570+0xDB8 | **0x00000064 / 0x00000064** |
| G16a | `u32(mctx+0x4B0)` / `u32(0x15FF70)` | 0x40819C08 / 0x40817F70 | equal, nonzero; re-read BEFORE and AFTER the 0x0242 |
| P14b | perlink+0x6B8/+0x6C0/+0x6C4/+0x6C6 (ctx+0x4B0 record) | 0x4082E0D0/0x4082E0D8/0x4082E0DC/0x4082E0DE | nonzero / nonzero / **16** / **1** |
| P14c | the +0xC00 record (the R5 fire's P14 base) | 0x4082ECD0/0x4082ECD8/0x4082ECDC | compared with P14b (repoint discriminator) |
| G17 | `ctx+0x4A0/0x49C/0x4A6/0x4F7` | 0x4081BDF8/0x4081BDF4/0x4081BDFE/0x4081BE4F | template published, len <= 0x398 |
| P1 | 0x4010C220 | **0x404C4220** | contains **0x1029** |
| P16 | 0x40101220 | **0x404B9220** | **bit0 = 1** after the 0x0242 |
| P9 | band1 run-state (bandobj+0x14D0) | 0x40817A40 | u8+1 = 2, u8+4 = 0x00, u32+0x64 = 1 |
| P12 | RF image two-step | perlink+0x2D8 -> R+0x3A8/0x3AC | 0x01800060 / 0x03E6138A |
| P13 | on-air beacon | `iw dev OBS scan freq 5200` | **cudy-ap-test-5g40** |

**PASS iff** G15 = 0x64 (surviving, directly or after the one re-stage),
G19 = 100/100, G16a equal/nonzero, P14b = nonzero/nonzero/16/1, G17 =
template published, P9 counter = 1 with state[4]=0x00, P1 contains 0x1029,
P16 bit0 = 1, and P13 shows the 5200 MHz beacon; page 0x86807FEF / state 1 /
mask 0 throughout, exactly one 0x0065 and exactly one 0x0006 in dmesg, and
the trailing ap_vap_start SKIPPED line present.

## H4 - verdict table (one rung per boot)

| observation | meaning | next single change |
| --- | --- | --- |
| all PASS incl. P13 | the interval survives + the single 0x0065 was the remaining gap | close the lane |
| G15 passes directly (no re-stage) | the 0x0127's own store survived this boot (the supersede did not fire) | record it; the re-stage is the insurance |
| G15 miss -> one 0x0006 re-stage -> G15 pass | the supersede fired and the vendor's message repaired it - the fix works as designed | proceed; capture the miss line as the discriminator |
| G15 miss -> re-stage -> VAP+0x10 still != 100 | the supersede repeats after the 0x0006 (a live re-initializer) | the driver already refused before the 0x0065; capture band+0xdb8 vs VAP+0x10 and the D2H mailbox; next = identify the re-initializer from the 0x0006->0x0065 window |
| G18 timeout | the D2H response id guess (0x0152) is wrong or the mailbox read differs | evidence-only; G15 still decides; record out0/out1 and retry the id from the captured event |
| G19 post-read refuses (band+0xdb8 or VAP+0x10 != 100 right after the 0x0006) | the re-stage's stores did not land immediately | STOP before the 0x0065 (clean negative); capture both words |
| P14b zero but P14c nonzero | the per-link repoint still fires | hand to the G16/repoint discriminators (u32(0x15FF70) before/after each step) |
| P14b = 16/1 and G15/G19 = 100 but P13 no beacon | the interval is fixed; the remaining gap is the firmware-internal cadence/emission | hand to the beacon-driver-id probe pack - NOT another reorder |
| any -EIO refusal before the 0x0065 | clean negative | power-cycle, capture the pack, report - do not relax a gate in this boot |
| page/state/mask anomaly | firmware fault | power-cycle, bench recovery, capture UART |

## H5 - abort rules (inherited + new)

1. One rung per boot; never re-post a consumed frame in the same boot.
2. Exactly one 0x0006 per boot (the re-stage is a single bounded attempt,
   never a loop); a G15 refusal must abort BEFORE the 0x0065.
3. Never post key 0x0065 twice (the single-post rule).
4. Never use the 0x0242 forced start (subcmd 2) as a shortcut.
5. Never write CA 0x400392f0; never read the RC misc window; never rmmod.

## H6 - what the Lead captures (host-side, read-only)

* the full plan line (10 steps, bcn_interval between ap_cfg and
  vap_start_g0) and every dmesg line: the G18 wait/timeout line, the G15
  poll line(s), the single 0x0006 post + post-read lines, the single 0x0065
  post line, the G16 pre/post + G17 lines and the trailing SKIPPED line;
* the G15/G19/G16a, P14b/P14c, P1, P16, P9, P12 values and the P13 observer
  scan;
* u32(0x15FF70) and u32(mctx+0x4B0) before AND after the 0x0242;
* the D2H mailbox words (out0..out4) around the ap_cfg window (the G18
  evidence);
* the page/state/mask triple and a UART capture (read-only, absolute path).
