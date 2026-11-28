# FIRE-RECIPE - wifi-two-cycle: the original create-first order + the key-0x0064 bind cycle

**Lane:** `wifi-two-cycle` (report: [REPORT.md](REPORT.md), read map:
[PROBE-PACK.json](PROBE-PACK.json)). This lane builds, it does **not** fire.
The Lead fires. One change per fire, one rung per fresh boot, recovery armed,
UART capture read-only. Inherit every non-negotiable from
[`../wifi-band1-start-send-5/FIRE-RECIPE.md`](../wifi-band1-start-send-5/FIRE-RECIPE.md)
(the accepted R5 5G ladder) and `AGENTS.md`: bench link PASS by MAC
`00:e0:4c:68:02:14`, `tools/recovery-card.sh` READY, human at the bench, UART
capture read-only to an absolute path, no typing into the tty, never write
CA `0x400392F0`, never read the RC misc window `0x10161000..0x1016FFFF`,
never rmmod after the CPU release, a page/state/mask anomaly means
power-cycle, no blind flash, `STATUS.md` names the delivery plan.

## Deliverables of this lane

| item | value |
| --- | --- |
| firmware | **unchanged** (the PD4/PD13R image the R5 line loads; PD13R = PD4 bytes - it keeps the vendor's conditional bind gate, which is exactly the gate this rung completes after the publish) |
| module | the new artifact below (drop-in replacement of the 83-param `1ec0f32e` vap-order module) |
| new parameter | `vap_two_cycle=1` (default 0 = no bind cycle, plan byte-identical) |
| what it must clear | the 0x0065 worker's G1 `u32[mctx+0x4B8]` / G2 `u32[mctx+0x4B0]` gates (log ids `0x51E` / `0xFA`) -> the staging store `entry1+0x48` -> the 5200 MHz beacon |

### The artifact (fire this)

```
hi5622_wifi.twocycle.ko
  local path : /home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko
  sha256     : 320cba6c7dd556edd198cf9ede88e630c4619993210ee7938c7863180d4110ac
  size       : 437,432 B
  params     : 84 (the 83-param vap-order module + vap_two_cycle)
  vermagic   : 6.18.60 SMP mod_unload ARMv7 p2v8
  depends    : cfg80211
  .text      : 9184ea60ad0b2e3a048611c9728d69cca49e19d770a8d98b79ca36fec02259e3
```

Pins + the param delta: [evidence/04-pins.txt](evidence/04-pins.txt).

## R0 - host preconditions (read-only)

    tools/bench-link.sh                    # PASS, the USB-Ethernet by MAC
    tools/recovery-card.sh                 # recovery door READY
    tools/uart-capture.sh <absolute path>  # BEFORE the boot, read-only
    tools/check-init-shadow.sh             # PASS

One fresh boot per sample set; a page/state/mask anomaly is not a datum.

## R1 - deploy + load (the R5 5G line + the ONE new knob)

Upload the module (verify the sha on the box BEFORE the fresh boot):

    scp /home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
    # 320cba6c7dd556edd198cf9ede88e630c4619993210ee7938c7863180d4110ac

STOP on any mismatch. Then a fresh power-cycle, and insmod the accepted R5
5G line with exactly TWO rung preconditions and ONE new knob:
`vap_order_fix=0` (explicit - the rung forces it anyway and logs the force),
`ctx_create_band=0` (correct for a 5G rung: the C2 context-create must NOT
pre-populate the 5 GHz band-VAP list, which the plan's single VAP add owns;
the beacon-variance lane's own rule), and the new `vap_two_cycle=1`:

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
        mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0 eapol_rx=0 \
        sta_user_del=0 data_tx=0 data_tx_peer=1 data_tx_protect=0 \
        data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 \
        rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 \
        ctx_create_band=0 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 \
        vap_start_fsm_mode=1 vap_state_syn=1 vap_add_body6=0 \
        vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0 \
        vap_order_fix=0 vap_two_cycle=1

Verify every knob (there is exactly ONE new one; STOP if any value differs):

    for p in band5g vap5g ap_chan_wait_ms beacon_static desc_table dfs_mode \
             band_start band_start_fallback vap_add_index vap_start_module \
             vap_start_g0 vap_set_mac chan_tx_cali set_mode_event \
             vap_state_syn vap_start_fsm_mode ctx_create_band \
             vap_order_fix vap_two_cycle; do
        printf '%s=' "$p"; cat /sys/module/hi5622_wifi/parameters/$p; echo
    done
    # 1 1 300 1 1 1 1 0 0 0 1 1 1 1 1 1 0 0 1

Then the proven R5 boot ladder on endpoint 0000 ONLY (the module does
prepare/upload/verify/seed/hcc_arm/hcc_loop/release itself; release
**0x5A5A only**), the C2 pair (`h2d_ctx_create=3`, `h2d_txq_sync72=1`,
`h2d_status` phase ACTIVE ok=2 timeout=0), and the 5 GHz AP interface:

    iw reg set US
    iw phy phy0 interface add wlan5 type __ap
    ip link set wlan5 up

The C2 **must** precede the AP start (it is part of the accepted R5 ladder;
it is the boot-side context create). Instance hygiene: stop wpad and check
for exactly one hostapd (`tools/apstart-guard.sh` stop/status, then this
rung's own hostapd).

## R2 - the ch40 AP start (the rung)

    cp ../wifi-5ghz-bringup/ladders/hostapd-5ghz-open.conf /tmp/hostapd-5g40.conf
    sed -i 's/^ssid=.*/ssid=cudy-ap-test-5g40/; s/^channel=.*/channel=40/' /tmp/hostapd-5g40.conf
    /usr/sbin/hostapd -dd -t /tmp/hostapd-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

### Expected dmesg (the new lines first)

```
# 1. the rung banner (order_fix is already 0, so the info form):
cfg80211: start_ap: vap_two_cycle=1 - original create-first order + the key-0x0064 bind cycle after the band publish and immediately before the 0x0065

# 2. the plan now lists ONE extra step, and the create group is STILL first:
cfg80211: start_ap beacon_static=1 plan (15 steps): vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval bind_cycle vap_start_g0 band_start ap_vap_start
frame post 'vap_add' / 'vap_set_mac' / 'vap_set_mode' / 'vap_state_syn' ... consumed   <- step 1..4, the 0x0124 channel worker's ctx exists
frame post 'desc_table' / 'dfs_mode' / 'ap_chan' ... consumed
cfg80211: 5GHz channel activation: firmware channel context programmed after N ms (word=0x01000128)
frame post 'ap_ssid' / 'ap_cfg' ... consumed
frame post 'bcn_interval' ... consumed

# 3. THE BIND CYCLE pre state (the decisive line), then one of the two actions:
cfg80211: bind_cycle pre: module=0 band=1 mctx=0x00119758 b4b8=0x........ b4b0=0x........ bandobj=0x0015e570 published=0x........ count=U entry0=U (b4b8 host phys 0x407d1c10, b4b0 0x407d1c08; waited N ms) - <verdict>

   (a) the create's bind was SKIPPED in this boot:
cfg80211: bind_cycle: COMPLETED the key-0x0064 conditional bind - readback b4b8=0x0015e570 b4b0=0x00175a18 bandobj=0x0015e570 published=0x00175a18 count=1 entry0=0 (host phys b4b8=0x407d1c10 b4b0=0x407d1c08; the 0x0065 worker's G1 CA 0x463D4 / G2 CA 0x46450 are open) - the key-0x0064 bind was SKIPPED ...

   (b) the create's bind ALREADY ran in this boot (a clean no-op, no device write):
cfg80211: bind_cycle: no-op - the key-0x0064 conditional bind already ran in this boot (b4b8=0x0015e570 b4b0=0x00175a18 count=1 entry0=0); no device write, the 0x0065 proceeds with the live words

# 4. the existing 0x0065 step, now with both bind words live:
cfg80211: vap_start_g0 pre: mctx=0x00119758 type=2 band=1 ch=40 ... b4b8=0x0015e570 ... perlink=0x00175a18 pub=0x00175a18 plink6c6=0 (...; G16 open ...)
frame post 'vap_start_g0' ... consumed ...      <- 0x0065, field B=0
cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=1 ... (G12 pass ...)
frame post 'band_start' ... consumed
cfg80211: start_ap beacon_static: 'ap_vap_start' posted after ap_cfg ... / trailing ap_vap_start SKIPPED (single-post)
```

**STOP (do not post the 0x0065) is the designed behaviour** for the refuse
forms of the bind-cycle line (`-EIO` inconsistent bind/list state,
`-ENODEV`, `-EINVAL`); the AP start aborts before the frame with the pack in
dmesg. Record it and power-cycle.

Everything else is the accepted R5 ladder (ap_chan activation wait, the AP
config before the 0x0065, the G15c/G16/G17 lines).

### The sysfs one-liner (read-only)

    cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status | grep vap_two_cycle
    # vap_two_cycle: param=1 (two-cycle) order=orig last_rc=0 writes=N noops=M refused=0

(one of `writes`/`noops` is 1 after a successful start; `last_rc=0`.)

## R3 - the readbacks (read-only, `bar0read`)

Conversion (committed lanes): firmware RAM phys = `0x40000000 + CA + 0x6B8000`;
SMAC DTCM phys = `0x401C0000 + (CA - 0x400000)`. The addresses below are the
R5 boot's objects (`mctx = 0x00119758`, band object `0x0015E570`, per-link
`0x00175A18`). If the boot's ctx drifts, the driver's own `bind_cycle pre:`
line prints the live values.

| # | read | host phys | CA | PASS on the rung |
| --- | --- | ---: | ---: | --- |
| G1 | `u32[mctx+0x4B8]` (band object) | **0x407D1C10** | 0x119C10 | **= 0x0015E570** |
| G2 | `u32[mctx+0x4B0]` (per-link) | **0x407D1C08** | 0x119C08 | **= 0x00175A18** |
| C0c | band-1 publish `u32[bandobj+0x1A00]` | **0x40817F70** | 0x15FF70 | **nonzero and equal to G2** |
| C0k | band-1 VAP list count byte `u8[bandobj+0x12]` (read the dword, byte 2) | **0x40816580** | 0x15E580 | **1** |
| C0l | band-1 VAP list entry0 byte `u8[bandobj+0]` (read the dword, byte 0) | **0x40816570** | 0x15E570 | **0** (the module index) |
| C0e | per-link `+0x6C4` dword (u16 +0x6C4 / u8 +0x6C6) | **0x4082E0DC** | 0x1760DC | **`0x00010010`** (u16 = 16, u8 = 1: the 0x0065 built the beacon state) |
| C0f | `entry1+0x48` (the staging store) | **0x401D65E0** | 0x4165E0 | **!= 0** - **THE PASS DATUM** |
| P13 | on-air beacon | `iw dev OBS scan freq 5200` | - | **the ch40 SSID (the beacon on air)** |

Also read the controls of the accepted rung: `0x4010C220` band-1 arm word
(`0x1029`), page/state/mask (`/sys/bus/pci/devices/0000:00:00.0/boot` etc.)
golden.

### PASS

**PASS = the `bind_cycle` line present and consistent AND `entry1+0x48 != 0`
at S-1 (0x401D65E0) AND the ch40 5200 MHz beacon on air**, with G1/G2 as
above, the publish == G2, count=1/entry0=0, plan order as above, G12 pass,
G16 open, and **no `0x51E` / `0xFA`** log ids in the UART capture after the
0x0065. Note which form the bind-cycle line took: `COMPLETED` = the create's
bind was skipped (the G1/G2 theory confirmed and fixed); `no-op` = the bind
was already live (see the verdict table).

Samples: **S-0** at the `bind_cycle pre:`/`vap_start_g0 pre:` step (the
driver's own dmesg marks it), **S-1** after AP-ENABLED, **S-2** one beacon
interval later. All C0x reads are `bar0read`; nothing is written by the
readback.

## R4 - verdict table (one rung per fresh boot)

| observation | meaning | next single change |
| --- | --- | --- |
| bind_cycle **COMPLETED**, G1/G2/publish/count/entry as above, `entry1+0x48 != 0`, P13 beacon | **the G1/G2 skip theory is confirmed**: completing the create's bind after the publish opened the 0x0065 staging and the 5200 beacon is on air | close the lane; record the pins; the durable form is the firmware-side publish ordering (not a host-write rung) |
| bind_cycle **no-op** (b4b8/b4b0 already live), `entry1+0x48 != 0`, P13 beacon | the create's bind was never the skip on this boot; the original order + a live bind stages and beacons | close the lane; the rung is a control for the G1/G2 theory |
| bind_cycle **no-op**, G1/G2 live, `entry1+0x48 = 0` | **G1/G2 are exonerated**: the skip is downstream of the bind (the 0x0065 worker's later gates/the record build; the 12:00/12:45 fires' finding) | STOP; capture the full `vap_start_g0 pre:`/post pack + the UART ids; next decode is the worker tail after G2 (not another order change) |
| bind_cycle **COMPLETED**, then a `vap_start_g0 REFUSED` G-gate line (G5/G7/G8/G9/G11/G13/G16) | the bind completion opened G1/G2 but another pre-gate is closed on this boot | capture the full pre pack; do not relax a gate in this boot; report which gate |
| bind_cycle **REFUSED -EIO** (inconsistent bind/list state) | the double-bind signature (`count=2` / `entry0=4`): the C2 pre-populated the 5 GHz band-VAP list | reload with `ctx_create_band=0` (as in R1); do not patch the list from the host |
| bind_cycle **REFUSED** `-EAGAIN` (publish still 0 after 100 ms) | the band-1 publish word is dead on this boot (the boot/channel task never published it) - no host frame can fix that | STOP; capture the `bind_cycle pre:` line and the boot UART; this is a clean negative |
| 0x0065 posted, G12 fail | the 0x0065 event did not take effect (mctx[0x0E] not 1) | capture the post pack; power-cycle |
| `entry1+0x48 != 0` but no P13 beacon | the beacon state was staged but not emitted (the pre-existing emission frontier) | STOP; capture the staging pack, the TBRL/wheel evidence and the UART; not another order change |
| fault / non-golden page / mask != 0 | stop, power-cycle, record; not a datum | - |

### Control run (optional, same artifact)

The same artifact with `vap_two_cycle=0` is the historical R5 order with the
bind cycle OFF (byte-identical plan and frames - the default-inertness proof
is in [evidence/07-plan-equivalence.txt](evidence/07-plan-equivalence.txt),
4096/4096 combinations). A control boot with `vap_two_cycle=0` must reproduce
the failing signature (`entry1+0x48 = 0`); it costs one boot and pins the A/B.

## Stop rules

* read-only until the module load; the only writes in the rung are the module
  file on the box and the ONE gated firmware-RAM bind completion (only when
  the create skipped; RAM-only, undone by a power-cycle);
* never write the SMAC DTCM table (`0x401D6xxx`), the per-link objects or the
  entry words; never read the RC misc window;
* one fresh boot per sample set; **no AP restart inside a boot** (the single
  0x0065-dispatch rule; the trailing `ap_vap_start` must stay skipped);
* any read fault / page anomaly -> stop, power-cycle, record;
* keep every other load-line parameter exactly as in R5 (plus the two rung
  preconditions `vap_order_fix=0`, `ctx_create_band=0`): the lane's claim is
  that the ONE new knob is the only experimental difference.
