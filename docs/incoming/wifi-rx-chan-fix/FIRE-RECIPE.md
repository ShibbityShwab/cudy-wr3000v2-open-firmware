# FIRE-RECIPE - the channel-gate fix: H1 rung + `rx_chan_check=0 rx_parse=2`

**Lane:** `wifi-rx-chan-fix`. **This lane never fires.** The Lead fires with
the resident bench procedure: bench link PASS, recovery card READY, a human at
the bench, UART capture read-only. **One rung per fresh power-cycled boot; one
load per boot; never `rmmod`.**

**What is under test:** the 2026-11-29 17:00 delivery gate. On the H1 rung
(the role-0 record + the beacon + the arrived frames) with `rx_parse=2` the
driver decoded a delivered g1 id13 message and **refused it
`reason=bad-channel`** because the RX-info channel byte (+0x07) is `0x00` on a
frame received on ch 6. The fix makes the channel optional metadata and adds
the `rx_chan_check` bypass. **Question for this boot:** does the arrived
frame now decode and reach `cfg80211_rx_mgmt()` / hostapd, with the beacon and
the record unchanged? [LAYOUT.md](LAYOUT.md), [REPORT.md](REPORT.md).

## 0. Pins (the host-side gate - STOP if any differs)

| item | value |
| --- | --- |
| **module (fire this)** | `/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko` **427,868 B sha256 `641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707`** |
| params | **82** = the h2role 81 + `rx_chan_check` (default 1 = strict) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B) - **no firmware patch** |
| rollback module | `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` 427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`, 81 params (the pre-fire state; it has the old bad-channel gate) |
| fire line | the H1 line (the doublemac/d1 recipe's F1-closed R1 line + `vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1`, **no** host role write) **+ `rx_chan_check=0`** (`rx_parse=2` is already in the line) |
| pre-AP RAM write | **the slot zero ONLY**: `0x407D0AEC = 0` (read back). **NO host role write** |
| pre-AP read-only checks | `0x4082CBF0` byte 1 **must be 0x00**; `0x40816408` **must be 0x00174BF0** |
| PASS | the decode line for the arrived g1 id13 frame (**`fc=0x00b0` / `subtype=0x0b`**) + `hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b …` + the beacon on air + the role-0 record `+4..5 = 0x0009`, page golden / state 1 / mask 0 |

Deploy the module over the usual path (`/lib/modules/6.18.60/hi5622_wifi.ko`)
and the firmware as `/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin`; verify the shas
**on the box** before the load. A refused/absent artifact is STOP - do not
rebuild at the bench.

## H0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                      # PASS
tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
sha256sum /home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko
    # expect 641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707
stat -c %s /home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko   # 427868
modinfo /home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko | grep -c '^parm:'   # 82
sha256sum /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin
    # expect cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1
tools/fire-preflight.sh                  # PASS; this fire's RAM-only delivery plan
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-chan-fix/tools/decode_live.py --selftest
sh opensource/docs/incoming/wifi-rx-chan-fix/tools/build-rx-chan-fix-host.sh | tail -2   # 89 checks, 0 failures
```

STOP if any pin differs. The fire is RAM-only (module load + one RAM write);
**no flash, no NAND slot write**; the recovery card is armed because the bench
rules require it, not because this fire changes persistent state.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push and verify:

```
tools/rscp.sh /home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko \
    root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
tools/rscp.sh /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin
tools/rscp.sh opensource/docs/incoming/wifi-mgmt-carrier/tools/authrx-probe.sh \
    root@192.168.1.1:/root/authrx-probe.sh
tools/rscp.sh tools/apstart-guard.sh \
    root@192.168.1.1:/root/apstart-guard.sh

ssh root@192.168.1.1 \
    'sha256sum /lib/modules/6.18.60/hi5622_wifi.ko \
              /lib/firmware/hi_wifi/FIRMWARE.PD13R.bin'
    # expect 641518c5...3707 (module) and cfe24bfb...037b1 (firmware)
```

If `/proc/modules` already lists `hi5622_wifi`, **power-cycle** - never
`rmmod`.

## H2 - the load line (the H1 line; the ONE change is `rx_chan_check=0`)

```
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
    mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0 eapol_rx=0 sta_user_del=0 data_tx=0 \
    data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 \
    cfg80211_auto=1 ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 \
    allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 \
    set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 \
    vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0
```

Notes:
* `rx_chan_check=0` is the lane's fix, **the only change vs the H1 line**;
  `rx_parse=2` was already in it. Do **not** set `role_temp_write=1` (this is
  the H1 rung; the H2 window is a different lane).
* Do **not** set `vap_add_body6=2` (the driver refuses it with
  `set_mac_twice=1`), **do not** set `vap_wait_valid=1` (its pre-set_mac gate
  expects `gate3e9 == 2`, kept 0 by design), and **do not** write
  `0x4082CBF0` from the shell.
* Every `key=` in this line exists in the 82-param artifact (validated
  host-side).

Knob readback (must be these values):

```
for p in vap_add_body6 vap_wait_valid set_mac_twice role_temp_write vap_set_mac \
         ctx_create_band chan_tx_cali mgmt_filter rx_parse rx_chan_check; do
    printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
    # 0 0 1 0 1 1 1 1 2 0
```

## H3 - the golden boot ladder (unchanged) and the golden gate

Run the **proven boot ladder on endpoint `0000` ONLY** exactly as the
F1-closed fire ([../wifi-fw-admit/FIRE-RECIPE.md](../wifi-fw-admit/FIRE-RECIPE.md)
H3, inherited from `../wifi-mgmt-carrier/FIRE-RECIPE.md` H1): prepare / upload
/ verify / seed / hcc_arm / hcc_loop / release **0x5A5A only**. No command in it
changes for this fire. Then the golden gate:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
ls /sys/class/ieee80211/                   # exactly phy0
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                      # page 0x86807FEF / state 1 / mask 0 (golden)
```

STOP if the page/state/mask is not golden, any gate refused, or the load line's
second frame budget is not 64.

## H3b - the pre-AP RAM write: the slot zero ONLY (NO role write!)

**Only one write.** All of it is RAM-only and power-cycle-reversible; the
address is the firmware-RAM window (`host phys = 0x40000000 + 0x6B8000 + CA`).

```
bar0write4 0x407D0AEC 0x00000000           # W-PD12C slot zero (PD4 has no durable write)
bar0read4  0x407D0AEC                      # MUST read 0x00000000

bar0read4  0x4082CBF0                      # the per-link word: byte 1 (bits 8-15) MUST be 0x00
                                           #   (H1 rung: the role byte stays 0 throughout)
bar0read4  0x40816408                      # published per-link pointer: MUST be 0x00174BF0
```

**Do NOT write `0x4082CBF0` (no host role write).** The H1 fire proved the
role-0 record + the beacon coexist; this rung must not change that. If
`0x40816408` is not `0x00174BF0`, the boot's published per-link differs from
the bench geometry: **stop**. Never write `0x40816408`/`0x40816409`.

## H4 - the guard AP (one hostapd, ch6, open) and the host scan

```
sh /root/apstart-guard.sh start
grep -E 'AP-ENABLED|beacon|Unable' /var/log/hostapd-ap.log
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
dmesg | tail -120          # the contract lines
```

The guard does the sanctioned whole start: wpad stop, `wlan0` recreate type
`__ap`, the **C2 pair type 1 AFTER the interface add**, then ONE hostapd
(`/etc/hi5622/hostapd-open-ax.conf`, ch6, `cudy-ap-test-he`, open, beacon_int
100, dtim 2). It refuses to retry a wedged start.

Then the **host observer scan** (the PASS datum - run it before the client
traffic; scan twice if the first scan starts before the AP is enabled):

```
iw dev <OBS> scan freq 2437 2>/dev/null | grep -A2 cudy-ap-test-he    # expect 1 BSS
    # BSSID MUST be 02:00:68:69:35:01
```

A different BSSID means the VAP identity post did not land -> STOP (not a
datum for this route). A missing SSID is the beacon datum (see the matrix).

## H5 - the client auth stimulus (the arrived frame)

One dedicated station on the open test SSID only:

```
nmcli device wifi connect cudy-ap-test-he
# or: iw dev <CLIENT> connect cudy-ap-test-he 2437
```

Then the read-only probe packs:

```
sh /root/authrx-probe.sh post 2>&1 | tee /root/authrx-post.txt
```

## H6 - expected dmesg (the markers, verbatim)

The decode line for every delivered g1 id13 frame (one per frame) - note the
new `chan_check=0` and `chan_known=…`, and `ch=0`/`freq=0` when the firmware's
channel cache is unset (the live case):

    hi5622: rx_parse g1 id13 frame total=176 frame_len=116 hdr_len=24 payload_len=92 ch=0 chan_known=0 chan_check=0 freq=0 rssi=-86 route=0x0040 class=1 fc=0x00b0 type=0 subtype=0x0b seq=0x… addr1=… addr2=… addr3=…

and the delivery (rx_parse=2, management frame):

    hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b ch 0 0 MHz rssi -86 len 116

(or, if no nl80211 listener is registered yet:
`hi5622: rx_parse mgmt not consumed (cfg80211_rx_mgmt returned false; no nl80211 frame registration yet) subtype 0x0b len 116` -
then check hostapd is AP-ENABLED and has subscribed.)

A refusal is now a full datum because the line prints the MPDU too:

    hi5622: rx_parse g1 id13 refused reason=… hdr=… info=… frame=<fc bytes> avail=… wire_len=… chan_check=0

## 7. PASS / FAIL

**PASS (all parts):**
1. the beacon on air (host scan sees `cudy-ap-test-he`, BSSID `02:00:68:69:35:01`)
   and the H1 record (`+4..5 = 0x0009` + MAC `00 02 01 35 69 68`),
2. at least one `hi5622: rx_parse g1 id13 frame … fc=0x00b0 … subtype=0x0b …`
   line for the arrived auth, **and**
3. at least one `hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b …`
   line (and/or hostapd starts its AUTH handling),
4. page golden `0x86807FEF…`, state 1, mask 0, no exception, no
   `rx_parse … refused` line.

**A refusal line is a full datum, not a failed boot** - record it; each reason
maps onto one concrete follow-up:

| `refused reason=` | meaning | next |
| --- | --- | --- |
| `bad-channel` | strict mode only, and this fire passes 0 - so this can only appear if the byte is nonzero out-of-band under a different knob state | check the knob readback (`rx_chan_check=0`) and the printed `info=`; the fire is decisive only with 0 |
| `info-len!=total-60` | the frame-length field is not at +0x11 in this build | the printed `info=` bytes decide the real offset |
| `frame-len-out-of-window` | frame_len outside 24..1612 | record; a 12-bit mask artifact would need a new map |
| `payload-truncated` | the staged payload is shorter than total-12 | record `avail` vs `total` (the reader is staging less than the message) |
| `tag-mismatch` / `total!=wire-len` | the D2H reader's buffer/offset convention differs from the ring node | record the printed header |
| decode OK but `mgmt not consumed …` | the frame reached cfg80211 but no nl80211 listener | check hostapd AP-ENABLED + the frame-type registration |
| the only delivered frame has `subtype != 0x0b` | the arrived 116-byte frame is **not** the auth | record it (that is what the refusal line could not show); the auth is still missing - a different datum |

**FAIL/stop:** any firmware exception, page/mask change, or a `frame post`
timeout -> record dmesg + counters, power-cycle. Do not retry in the same
boot.

**Optional decode-only control** (no-delivery first boot): same line with
`rx_parse=1` (keep `rx_chan_check=0`) - PASS = the decode line(s) only, no
cfg80211 line. It is a separate boot (one load per boot).

## 8. Safety

The module delta is **read-only with respect to the device**: it decodes a
host buffer the D2H reader already staged, never writes a register, never
retries, and its cfg80211 lock is a trylock (the HCC service thread cannot be
blocked). At the compiled default `rx_parse=0` the hook returns before reading
a byte; `rx_chan_check` only matters when `rx_parse >= 1`. The build gates
prove the delta touches only the 4 g1-id13 parse files and leaves
`hi5622_hcc_deliver` (the one call site) byte-size identical. Inherited rules
unchanged: never write CA `0x400392F0`; never read the RC misc window
`0x10161000`; one coherent boot per tuple; UART read-only; recovery is
physical; the box is power-cycled between rungs.

## 9. Rollback

The previous module is the h2role pin `d27174c7…` (427,528 B, 81 params); push
it back, power-cycle, done. It fails the load if `rx_chan_check` is still on
the line (unknown parameter) - drop the knob on the rollback load. The
firmware and the AP plan are unchanged by this rung, so no other rollback is
needed.
