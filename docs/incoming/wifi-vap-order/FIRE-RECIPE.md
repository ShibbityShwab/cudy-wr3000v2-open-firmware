# FIRE-RECIPE - wifi-vap-order: the 0x0064 VAP-create reorder + the G1/G2 bind gate + field B

**Lane:** `wifi-vap-order` (report: [REPORT.md](REPORT.md), read map:
[PROBE-PACK.json](PROBE-PACK.json)). This lane builds, it does **not fire**.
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
| firmware | **unchanged** (the PD4/PD13R image the R5 line loads) |
| module | the new artifact below (drop-in replacement of the `641518c5` fire module) |
| new parameter | `vap_order_fix=1` (default 0 = the historic R5 order, byte-identical) |
| what it must clear | the 0x0065 worker's G1 `u32[mctx+0x4B8]` / G2 `u32[mctx+0x4B0]` gates (log ids `0x51E` / `0xFA`) -> the staging store `entry1+0x48` -> the 5200 MHz beacon |

### The artifact (fire this)

```
hi5622_wifi.vaporder.ko
  local path : /home/shibbityshwab/vaporder/artifacts/hi5622_wifi.vaporder.ko
  sha256     : 1ec0f32e53483d3dda853ed339b5121b96692326ef68ac73250c315caf2ef4ae
  size       : 430,532 B
  params     : 83 (the base fire module's 82 + vap_order_fix)
  vermagic   : 6.18.60 SMP mod_unload ARMv7 p2v8
  depends    : cfg80211
  .text      : 70b02429a237e64b9197d14606fbcc8a87fd7a5330f213f0cbbcd63e68049312
```

Pins + the base-reproduction proof: [evidence/pins.txt](evidence/pins.txt).
The parameter delta is exactly `vap_order_fix`; nothing was dropped
(`evidence/params-base.txt` vs `params-new.txt`).

## R0 - host preconditions (read-only)

    tools/bench-link.sh                    # PASS, the USB-Ethernet by MAC
    tools/recovery-card.sh                 # recovery door READY
    tools/uart-capture.sh <absolute path>  # BEFORE the boot, read-only
    tools/check-init-shadow.sh             # PASS

One fresh boot per sample set; a page/state/mask anomaly is not a datum.

## R1 - deploy + load (the unchanged R5 5G line + vap_order_fix=1)

Upload the module (verify the sha on the box BEFORE the fresh boot):

    scp /home/shibbityshwab/vaporder/artifacts/hi5622_wifi.vaporder.ko \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
    # 1ec0f32e53483d3dda853ed339b5121b96692326ef68ac73250c315caf2ef4ae

STOP on any mismatch. Then a fresh power-cycle, and insmod the accepted R5
line with the ONE new knob appended (`vap_order_fix=1`; everything else is
byte-for-byte the last fired R5 line):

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
        ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 \
        vap_start_fsm_mode=1 vap_state_syn=1 vap_add_body6=0 \
        vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0 \
        vap_order_fix=1

Verify every knob (there is exactly ONE new one; STOP if any value differs):

    for p in band5g vap5g ap_chan_wait_ms beacon_static desc_table dfs_mode \
             band_start band_start_fallback vap_add_index vap_start_module \
             vap_start_g0 vap_set_mac chan_tx_cali set_mode_event \
             vap_state_syn vap_start_fsm_mode vap_order_fix; do
        printf '%s=' "$p"; cat /sys/module/hi5622_wifi/parameters/$p; echo
    done
    # 1 1 300 1 1 1 1 0 0 0 1 1 1 1 1 1 1

Then the proven boot ladder on endpoint 0000 ONLY (the module does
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
# 1. the plan now shows the create group AFTER the channel bring-up:
cfg80211: start_ap beacon_static=1 plan (14 steps): desc_table dfs_mode ap_chan chan_tx_cali vap_add vap_set_mac vap_set_mode vap_state_syn ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start

# 2. the frames post in that order (ap_chan/txcali first, then the create group):
frame post 'ap_chan' / 'chan_tx_cali' ... consumed
frame post 'vap_add' ... consumed              <- 0x0064, AFTER ap_chan
cfg80211: vap_add post: ... bandlist_count=1 published=0x... (the bind ran)
frame post 'vap_set_mac' / 'vap_set_mode' / 'vap_state_syn' ... consumed
cfg80211: start_ap beacon_static: vap_order_fix=1 - key-0x0064 VAP create group posted AFTER desc_table/dfs_mode/ap_chan and BEFORE the AP config frames ...

# 3. the bounded G1/G2 bind gate, both words + the decision:
cfg80211: vap_start_g0 bind gate: start b4b8=0x... b4b0=0x... - waiting up to 300 ms for BOTH bind words (vap_order_fix=1; G1/u32[mctx+0x4B8] CA 0x463D4, G2/u32[mctx+0x4B0] CA 0x46450)
cfg80211: vap_start_g0 bind gate: b4b8=0x... b4b0=0x... after N ms -> OPEN - both bind words are live (the 0x0064 create bound the band object and the per-link)

# 4. the pre pack now prints b4b8 in addition to b190/perlink:
cfg80211: vap_start_g0 pre: mctx=0x... type=2 band=1 ch=40 ... b190=0x... b4b8=0x... ... perlink=0x... pub=0x... plink6c6=0 (...)
frame post 'vap_start_g0' ... consumed ...      <- 0x0065, field B=0 (module 0; body[1] = the derived wireless mode because vap_start_fsm_mode=1)
cfg80211: vap_start_g0 post: mctx[0x0e]=1 ... (G12 pass ...)
frame post 'band_start' ... consumed
cfg80211: start_ap beacon_static: 'ap_vap_start' posted after ap_cfg ... / trailing ap_vap_start SKIPPED (single-post)
```

Everything else is the accepted R5 ladder (ap_chan activation wait, AP
config before the 0x0065, G15c/G16/G17 lines).

## R3 - the readbacks (read-only, `bar0read`)

Conversion (committed lanes): firmware RAM phys = `0x40000000 + CA +
0x6B8000`; SMAC DTCM phys = `0x401C0000 + (CA - 0x400000)`. The addresses
below are the R5 boot's objects (`mctx = 0x00119758`, band object
`0x0015E570`, per-link `0x00175A18`). If the boot's ctx drifts, the driver's
own `vap_start_g0 ... mctx=0x...` line gives the live values; the dmesg
prints the same words.

| # | read | host phys | CA | PASS on the fix |
| --- | --- | ---: | ---: | --- |
| G1 | `u32[mctx+0x4B8]` (band object) | **0x407D1C10** | 0x119C10 | **!= 0** (expect the band object, e.g. `0x0015E570`) |
| G2 | `u32[mctx+0x4B0]` (per-link) | **0x407D1C08** | 0x119C08 | **!= 0** (expect `0x00175A18`) |
| C0c | band-1 publish `u32[bandobj+0x1A00]` | **0x40817F70** | 0x15FF70 | **!= 0**, and equal to G2 |
| C0e | per-link `+0x6C4` dword (u16 +0x6C4 / u8 +0x6C6) | **0x4082E0DC** | 0x1760DC | **`0x00010010`** (u16 = 16, u8 = 1: the 0x0065 built the beacon state) |
| C0f | `entry1+0x48` (the staging store) | **0x401D65E0** | 0x4165E0 | **!= 0** - **THE PASS DATUM** |
| C0g | `entry1+0x116` byte | **0x401D66AE** | 0x4166AE | evidence only: 0..63 = the sub-3 build ran; `0x100`/`0x01` = not a stamp |
| P13 | on-air beacon | `iw dev OBS scan freq 5200` | - | **the ch40 SSID (the beacon on air)** |

Also read the controls of the accepted rung: `0x4010C220` band-1 arm word
(`0x1029`), page/state/mask (`/sys/bus/pci/devices/0000:00:00.0/boot` etc.)
golden.

### PASS

**PASS = `entry1+0x48 != 0` at S-1 (0x401D65E0) AND the ch40 5200 MHz
beacon on air**, with G1/G2 both non-zero, C0c non-zero and equal to G2,
C0e = `0x00010010`, plan order as above, bind gate OPEN, G12 pass, and **no
`0x51E` / `0xFA`** log ids in the UART capture after the 0x0065.

Samples: **S-0** at the `vap_start_g0 pre:`/bind-gate step (the driver's own
dmesg marks it), **S-1** after AP-ENABLED, **S-2** one beacon interval
later. All C0x reads are `bar0read`; nothing is written.

## R4 - verdict table (one rung per fresh boot)

| observation | meaning | next single change |
| --- | --- | --- |
| plan shows the new order, bind gate **OPEN**, G1/G2/C0c/C0e as above, `entry1+0x48 != 0`, P13 beacon | **the create-bind/G1 theory was right**: the 0x0065 built the beacon state and the 5200 beacon is on air | close the lane; record the pins |
| bind gate **CLOSED** (`b4b8`/`b4b0` still 0 after 300 ms) | the key-0x0064 conditional bind did not run even after the reorder: `u32[bandobj+0x1A00]` was still 0 at create time (the ap_chan step did not publish it on this boot, or the create resolved another band object) | clean negative, NO 0x0065 was posted (fail closed). Capture G1/G2/C0c and the `vap_add post:` line. Next: a *pre-create* bounded wait for C0c (0x40817F70), not another reorder |
| bind gate OPEN, then a `vap_start_g0 REFUSED` G-gate line (`G2/G4/G9/G10/G11/G13/G16`) | the reorder worked but a later pre-gate is closed on this boot | capture the full `vap_start_g0 pre:` pack; do not relax a gate in this boot; report which gate |
| 0x0065 posted, G12 pass, `entry1+0x48` still 0 | G1/G2 were open and the staging tail still did not run -> the skip is one of the worker's later gates (G3 `+0x6C6`, G4/G5 allocations) | STOP; capture G16 post / G17 / `perlink+0x6C4/+0x6C6` and hand back to the gate decode |
| `entry1+0x48 != 0` but no P13 beacon | the beacon state was staged but the firmware/hardware emission chain still does not put it on air (the pre-existing PD19/PD10 frontier) | STOP; capture the staging pack, the wheel/TBTT evidence and the UART; not another order change |
| G16 post refuses (`+0x6C4/+0x6C6` wrong), or a sequence abort | the 0x0065 build landed elsewhere / the VAP state is stale | capture the abort line and the post pack; power-cycle |
| fault / non-golden page / mask != 0 | stop, power-cycle, record; not a datum | - |

### Control run (optional, same artifact)

The same artifact with `vap_order_fix=0` is the historical R5 order
(byte-identical plan and frames - the default-inertness proof is in
`evidence/plan_base.txt` vs `plan_new.txt`, 2048/2048 combinations). A
control boot with `vap_order_fix=0` must reproduce the failing signature
(`entry1+0x48 = 0`); it costs one boot and pins the A/B.

## Stop rules

* read-only until the module load; the only write in the rung is the module
  file on the box (no RAM host writes, no firmware writes);
* never write the SMAC DTCM table (`0x401D6xxx`), the per-link objects or the
  entry words; never read the RC misc window;
* one fresh boot per sample set; **no AP restart inside a boot** (the single
  0x0065-dispatch rule);
* any read fault / page anomaly -> stop, power-cycle, record;
* keep every other load-line parameter exactly as in R5 - the lane's whole
  claim is that the ONE new knob (plus the source reorder behind it) is the
  only difference.
