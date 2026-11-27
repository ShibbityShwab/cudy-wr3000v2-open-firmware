# FIRE-RECIPE - the g1 id13 delivered-frame parse (rx_parse=2)

**Lane:** wifi-rx-payload2. **Status:** host-built and pinned, **NOT fired by
this lane** - the Lead fires with a human at the bench; recovery is physical.
**One boot, one rung.** The question: does the delivered 375-byte
group-1 id-13 message decode into the 48-byte RX info + a 315-byte 802.11 MPDU
and reach `cfg80211_rx_mgmt()`?

Pins (local, never committed):
`/home/shibbityshwab/rxpayload2/artifacts/hi5622_wifi.ko`, **411,536 B**,
sha256 **`6ad591187fe53c3796352829635e1ebfd13abe6195a24f23f991fdbfb72b7ead`**,
76 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`.

## 1. The fire line = the F1-closed line + ONE change

The proven line from `../wifi-vapmac-fire/FIRE-RECIPE.md` (turn 4) - the
F1-closed insmod line on module `e63ebb62…` - with exactly one change:
**`rx_parse=2` added and `mgmt_rx` kept 0** (the legacy mgmt path must stay off
so the new parse is the only delivery path):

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
        allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 \
        set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 rx_parse=2

## 2. Preconditions and deploy (read these before any write)

1. **Module identity first** (this is also the M1-fire lesson - the M1 boot may
   have run a stale .ko): upload the pinned file and verify on the box
   *before* the load:

        sha256sum /lib/modules/6.18.60/hi5622_wifi.ko     # 6ad59118…b7ead
        size 411536 ; modinfo -p ... | grep -c '^parm:'   # 76
        # and: modinfo -p ... | grep rx_parse
        # ==> "rx_parse: (uint)"

   If the sha differs, STOP: the box is running the wrong module and the boot
   says nothing about this build.
2. Golden boot state before the load: page `0x86807FEF/7/2/0xABCD`, state 1,
   mask 0; recovery door READY (`tools/recovery-card.sh`); human at the bench.
3. The W-PD12C slot zero, exactly as in the F1-closed fire (the boot prelude
   stamps it with the BUG stub). After the golden gate and **before the AP
   plan** (the sibling `../wifi-rx-fault/FIRE-RECIPE.md` §2 is the durable
   form):

        bar0write4 0x407D0AEC 0x00000000    # CA 0x118AEC, BAR0 0x7D0AEC
        bar0read4  0x407D0AEC               # must read 0 (was 0x000C19D7)

   Without this the first channel-expiry panics (`mask 0x04000010`).
4. Deploy exactly as the F1-closed fire: `FIRMWARE.PD4.bin` (sha
   `cfe24bfb…3037b1`) + the wifi block, one boot per rung, no retry after a
   refused/failed frame.

## 3. Ladder (unchanged from the F1-closed fire)

Boot ladder (prepare/upload/verify/seed/hcc_arm/hcc_loop/release, release
`0x5A5A` only) -> `iw reg set US` -> `iw phy phy0 interface add wlan0 type
__ap` -> the C2 pair with **TYPE 1** (`echo 1 > $D/h2d_ctx_create; echo 1 >
$D/h2d_txq_sync72`) -> hostapd on **channel 6** (the F1-closed AP; the beacon
must be ON AIR and the host scan must see the SSID) -> then the **client
stimulus**: the test client (phone/laptop) authenticates to that SSID; the
proven stimulus is a forced auth attempt (wpa_supplicant `ap_scan=0` +
`bssid` + `scan_freq 2437`) or a normal client connect attempt.

The F1-closed fire delivered 4 frames from the client stimulus - the minimum
PASS needs one.

## 4. Expected dmesg (the markers, verbatim)

Direct-reader envelope (the F1-closed marker, unchanged):

    D2H DIRECT dr0[…]: node=0x… len=375 hdr g=1 id=13 rsrc=0 dst=0 total=0x177 tag=0x5a5a tag=OK len=OK …

New in this fire - the per-frame decode line (one per delivered frame):

    hi5622: rx_parse g1 id13 frame total=375 frame_len=315 hdr_len=24 payload_len=291 ch=6 freq=2437 rssi=<negative> route=0x0000 class=<n> fc=0x… type=0 subtype=0x… seq=0x… addr1=… addr2=… addr3=…

New - delivery (rx_parse=2, management frame):

    hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x… ch 6 2437 MHz rssi <n> len 315

and hostapd starts handling the auth request (its reply attempt fails with
`-EOPNOTSUPP` while `mgmt_tx=0` - expected, not a failure of this rung). If the
frame was decoded but cfg80211 returned false (hostapd not subscribed yet):

    hi5622: rx_parse mgmt not consumed (cfg80211_rx_mgmt returned false; no nl80211 frame registration yet) …

## 5. PASS / FAIL

**PASS (both parts):**
1. at least one `hi5622: rx_parse g1 id13 frame total=… frame_len=315 …`
   line, **and**
2. at least one `hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt)` line
   (and/or hostapd's AUTH handling starts), **and**
3. page golden `0x86807FEF…`, state 1, mask 0, no exception, no
   `rx_parse … refused` line.

**A refusal line is a full datum, not a failed boot** - record it; each reason
maps onto one concrete follow-up:

| `refused reason=` | meaning | next |
| --- | --- | --- |
| `tag-mismatch` | `hdr[10:11] != 0x5a5a` | the D2H reader's buffer/offset convention differs from the ring node - record the printed header; re-check the node data offset |
| `total!=wire-len` | `hdr[4:5] != node_len` | the ring node length is not the message total - record both |
| `total<84` | total < 60+24 | not a frame event; record |
| `payload-truncated` | staged payload < total-12 | the direct reader stages a shorter snapshot than the message; record `avail` vs `total` |
| `info-len!=total-60` | RX-info +0x11 != total-60 | the frame-length field is not at +17 in this build - the printed `info=` bytes decide the real offset |
| `frame-len-out-of-window` | frame_len outside 24..1612 | record; if it is e.g. a 12-bit mask artifact, the byte map needs the new evidence |
| `bad-channel` | channel byte 0/out-of-band | record the `info=` bytes; the channel source may be a different byte on this band |
| `mgmt not consumed …` (no delivery line) | the frame reached cfg80211 but no nl80211 listener | check hostapd is in AP-ENABLED and has registered the frame type |

**FAIL/stop:** any firmware exception, page/mask change, or a `frame post`
timeout -> record dmesg + counters, power-cycle. Do not retry in the same
boot.

**Optional decode-only control** (if the Lead prefers a no-delivery first
boot): same line with `rx_parse=1` - PASS = the decode line(s) only, no
cfg80211 line. It is a separate boot (one load per boot).

## 6. Safety

The module delta is **read-only with respect to the device**: it decodes a
host buffer the D2H reader already staged, never writes a register, never
retries, and its cfg80211 lock is a trylock (the HCC service thread cannot be
blocked). At the compiled default `rx_parse=0` the hook returns before reading
a byte; the build gates prove no base knob changed and only
`hi5622_hcc_deliver()` grew (the one call). Inherited rules unchanged: never
write CA `0x400392F0`; never read the RC misc window `0x10161000`; one
coherent boot per tuple; UART read-only; recovery is physical; the box is
power-cycled between rungs.

## 7. Rollback

The previous module (`e63ebb62…`, 407,112 B) is the base pin; re-upload it and
power-cycle. The firmware and the AP plan are unchanged by this rung, so no
other rollback is needed.
