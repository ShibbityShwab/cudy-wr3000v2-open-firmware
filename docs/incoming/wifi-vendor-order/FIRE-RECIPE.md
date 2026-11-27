# FIRE-RECIPE - the role-0 fire: the vendor's own per-link value, the record, and the beacon in one boot

**Lane:** `wifi-vendor-order`, 2026-11-30 (repo-ledger clock). **This lane never
fires.** The Lead fires with the resident bench procedure: bench link PASS,
recovery card READY, a human at the bench, UART capture **read-only**. **One
rung per fresh power-cycled boot; one load per boot; no in-place re-post of a
consumed frame.** Inherit **all** non-negotiables from
`../wifi-fire-prep/RUNBOOK-R5.md`, `../wifi-mgmt-carrier/FIRE-RECIPE.md`, the
F1-closed fire (`build/evidence-bench-gates/2026-11-29-F1-CLOSED.txt`) and
`../wifi-rx-fault/FIRE-RECIPE.md`: recovery armed, never write the tty, never
write CA `0x400392F0`, never read the RC misc window `0x10161000..0x1016ffff`,
never touch endpoint `0001:00:00.0`, never `rmmod` after the CPU release, a
page/state/mask anomaly -> power-cycle (no retry in the boot), no blind flash.
**Never post key `0x0065` twice** and **exactly one key-`0x0006` per boot** (the
F1 line's rules, unchanged).

## 0. What is under test and the single question

**Question:** with the per-link index byte left at the **vendor's own value 0**
(no host role write, no H2 temp window) and the admission record built with
**role 0** from the same set_mac series, do the 2.4 beacon **and** the client's
unicast auth coexist in one boot? If yes, the circularity recorded in the
2026-11-29 18:00 ledger entry is closed with a value the vendor actually has,
and the "role 1" requirement is retired.

**Why this is the vendor's state:** the stock create carries the firmware mode
byte 0 (`hipriv body[6] = 0`) and the vendor host never writes
`u8[per-link+1]`; a fresh boot's per-link is the zero-filled boot bank record
([REPORT.md](REPORT.md) sec 3). The record's role bits are that same index and
the MAC admission lookup matches the MAC only, so index 0 is correct for a
single-VAP 2.4 AP.

**Artifacts (all host-side; nothing rebuilt during the fire):**

| item | pin |
| --- | --- |
| firmware (unchanged) | `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (= the box's `FIRMWARE.PD13R.bin`) |
| module (this fire) | `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` 427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`, **81 params** |
| alternative (no role window at all) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` 423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`, 80 params |
| slot zero | W-PD12C `bar0write4 0x407D0AEC 0` then read back 0 (PD4 has no PD12C) - keep it, it is the panic-stub disarm the F1 closure used |
| host client | the host wlan0 with `wpa_supplicant`/NM forced at BSSID `02:00:68:69:35:01`, freq 2437, `ap_scan=0` |

**The two deltas vs the failed H2 fire (ledger 2026-11-29 16:30):**
`role_temp_write=0` (**not 1**; the H2 module then performs no role write at
all) and the fixed frame parser (`rx_parse=2` from the `wifi-rx-payload2`
delta, already in the h2role/doublemac base) or the legacy `mgmt_rx=1`
delivery. **No H14 host role write, no PD14/PD16/PD17 firmware.**

## H0 - host preconditions (read-only)

    tools/bench-link.sh                       # PASS
    tools/recovery-card.sh                    # READY (UDP 69, recovery.bin)
    sha256sum /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko
        # expect d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c
    stat -c %s /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko   # 427528
    modinfo -p /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko | grep -c . # 81 params
    modinfo -p /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko | grep role_temp_write
    tools/fire-preflight.sh                   # PASS; STATUS.md names the delivery plan

The firmware stays PD4; **do not flash anything in this fire.** The module is
pushed to the box and loaded once; `hi5622.main.autoload=0` and a fresh
power-cycle are required (if `/proc/modules` lists `hi5622_wifi`, reboot -
never rmmod).

## H1 - fresh power cycle, deploy, ONE load

Power-cycle; wait for SSH at **192.168.1.1**. Push the module:

    tools/rscp.sh /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    ssh root@192.168.1.1 sha256sum /lib/modules/6.18.60/hi5622_wifi.ko

**V0 (control, optional but recommended - one boot):** the F1-closed R1 line
with the *combined* module (no `set_mac_twice`): `vap_add_body6=0`, no role
write, `mgmt_tx=1 mgmt_filter=1 allow_frames=64 rx_parse=2` (or `mgmt_rx=1
rx_parse=0`). Expected: beacon on air, `gate3e9=0`, chain-A words set, **no
admission row**, the auth not delivered - the case-C reproduction that shows
the record is needed. Then power-cycle for V1 (a module change needs a new
boot).

**V1 (the decisive fire)** - the load line = the H11 line of
`../wifi-mgmt-carrier/FIRE-RECIPE.md` with **three** changes:

```
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
allow_frames=64 frame_gap_ms=100 h2d_send_budget=10 vap_start_first=1 \
vap_start_mode=1 vap_start_module=0 vap_add_index=0 vap_start_g0=1 \
scan_dwell_ms=60 hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 \
rx_enable=1 rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 \
wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 scan_band_cfg=0 \
band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 \
band_start_fallback=0 he_caps=1 ba_enable=0 mgmt_tx=1 mgmt_rx=0 rx_parse=2 \
mgmt_filter=1 sta_ops=0 eapol_rx=0 sta_user_del=0 data_tx=0 data_tx_peer=1 \
data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 \
ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 \
ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 \
vap_start_fsm_mode=1 vap_state_syn=1 vap_add_body6=0 vap_wait_valid=1 \
set_mac_twice=1 role_temp_write=0
```

* the three changes vs H11: `vap_add_body6=0` (the vendor mode byte),
  `set_mac_twice=1 role_temp_write=0` (the record series with **no** role
  write), and `fw_path` PD4 (no PD14 role fix);
* `allow_frames=64` is the sanctioned budget edit (the filter posts + the D1
  wait);
* if the parse path refuses the arrived auth with `reason=bad-channel`, re-roll
  **V2** (a new boot) with `rx_parse=0 mgmt_rx=1` (the legacy delivery proven
  in the R1 fire) - do not set `mgmt_rx=1` together with `rx_parse=2`.

Verify the knobs:

    for p in set_mac_twice role_temp_write vap_add_body6 vap_wait_valid \
             mgmt_tx mgmt_rx rx_parse mgmt_filter ctx_create_band vap_set_mac \
             chan_tx_cali set_mode_event vap_state_syn; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # V1: 1 0 0 1 1 0 2 1 1 1 1 1 1
        # V2: 1 0 0 1 1 1 0 1 1 1 1 1 1

Then the inherited boot ladder on endpoint `0000` only
(prepare/upload/verify/seed/hcc_arm/hcc_loop/release, release **0x5A5A only**),
the interface add **before** the C2 pair, the C2 pair with **TYPE 1**:

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    iw reg set US
    iw phy phy0 interface add wlan0 type __ap
    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/h2d_ctx_create              # TYPE 1 (not 3)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status                       # phase=ACTIVE ok=2 timeout=0 refused=0

**No host role write.** Do **not** run any `bar0write4 0x4082CBF0 ...` (the
H14 write). The slot-zero write (`bar0write4 0x407D0AEC 0`) is the only host
write before the AP.

## H2 - the guard AP (one hostapd, channel 6, open), then the readbacks

Use the resident `tools/apstart-guard.sh` exactly as the F1-closed fire did
(wpad stop, `wifi down`, wlan0 recreate, C2, ONE hostapd, refuse retry), SSID
`cudy-ap-test-he`, BSSID `02:00:68:69:35:01`, ch6, open. Then, in this order:

1. **the mode byte and the record** - dmesg `vap_set_mac post:` (expect the
   chain-A post with `gate3e9=0`), the `set_mac_twice` READY line, the
   admission readback (the module's `admission post-set_mac` line): row
   `+4..5 = 0x0009` (role bits 0 + the VAP marker bit3, the in-use bit0) and
   `+6..11 = 00 02 01 35 69 68`; the record **present**;
2. **the per-link byte** - `bar0read4 0x4082CBF0` -> byte 1 **0** (the vendor
   value); if it reads 1, the H2 window leaked - stop, power-cycle;
3. **the chain-A words** - `bar0read4 0x403FA0EC` = `0x00000200`,
   `0x403FA0F0` = `0x68693501` (the first set_mac's `!=2` branch);
4. **the beacon on air** - host `iw dev wlan0 scan` finds
   `cudy-ap-test-he`, BSSID `02:00:68:69:35:01` (the turn-6 blocker);
5. **the auth** - the host client forced at the BSSID/freq, `ap_scan=0`; watch
   `dmesg | grep -E 'rx_parse|g1 id13|mgmt delivered'` for subtype `0x0b` and
   the hostapd log for `IEEE 802.11: authenticated`.

Read-only probes only (`bar0read`); never write a register other than the
documented slot zero.

## H3 - PASS/FAIL

| observation | verdict -> next |
| --- | --- |
| beacon on air + row `0x0009` + byte 0 + chain-A set | **the vendor state is reproduced**; the record + beacon coexist -> then the auth rung |
| the above **and** the auth subtype `0x0b` delivered + hostapd `authenticated` | **THE CIRCULARITY IS CLOSED** (role 0 is the vendor's value; no role-1 record, no firmware patch) -> next = R2 association (`sta_ops=1`) |
| beacon + record, auth frames arrive but the parser refuses | our parse channel check (V2: the legacy `mgmt_rx=1` path) - not an admission failure |
| beacon + record, the auth never arrives (P24 stays 0) | the RX route/split-8 line (`../wifi-rx-post-class`, the PD9/PD8B finding) - the admission row is exonerated by this boot |
| no beacon with byte 0 | not a role datum: check the interval path (`VAP+0x10 == 0x64`), `chan_tx_cali`, the slot zero, and the known 2.4 beacon-variance; power-cycle and re-roll once |
| any page/state/mask anomaly | not a rung datum - power-cycle, record, no retry in the boot |

## H4 - rollback / abort

* Rollback = power-cycle (RAM-only module + firmware); the box's PD4 copy is
  intact (`FIRMWARE.PD13R.bin`).
* No flash, no firmware patch in this fire; if the Lead decides to flash any
  PD image first, follow `RUNBOOK.md` and the fire preflight, not this note.
* Abort the boot on: a missing `phy0`, an H2D lane closed/timeout, a refused
  lane with a `bar0write` error, or any exception mask - power-cycle and
  report; never re-post a consumed frame.
