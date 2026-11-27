# FIRE-RECIPE - the AP association fire: the combined line (`mgmt_tx=1 mgmt_rx=0 rx_parse=2`) + the W-PD12C slot zero

**Lane:** wifi-mgmt-carrier, 2026-11-29. **This lane never fires.**
The Lead fires with the resident bench procedure: bench link PASS, recovery
card READY, a human at the bench, UART capture read-only. **One rung per
fresh power-cycled boot; one load per boot; no in-place re-post of a consumed
frame.** Inherit **all** non-negotiables from
`../wifi-fire-prep/RUNBOOK-R5.md`, `../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`,
the F1-closed fire (`build/evidence-bench-gates/2026-11-29-F1-CLOSED.txt`) and
`../wifi-rx-fault/FIRE-RECIPE.md`: recovery armed, UART read-only (never write
the tty), never write CA `0x400392F0`, never read the RC misc window
`0x10161000..0x1016ffff`, never touch endpoint `0001:00:00.0`, never `rmmod`
after the CPU release, a page/state/mask anomaly -> power-cycle, no blind
flash. **Never post key 0x0065 twice** and **exactly one key-0x0006 per boot**
(the F1 line's rules, unchanged).

## 0. What is under test, and the question this fire answers

**Module under test (COMBINED):** `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko`

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` (this fire) | **415,996 B** sha256 **`2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3`** |
| params | **77** = the F1-closed 75 + `mgmt_filter` + `rx_parse`; **no base parameter changed** (`mgmt_tx`/`mgmt_rx`/`rx_parse`/`mgmt_filter` default 0) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors (`sh tools/build-combined.sh`); a clean-tree rebuild reproduces the artifact; **no patch conflicts** (the two lane deltas are file-disjoint) |
| device-free gates | **174/174** (this lane) + **68/68** (the sibling `wifi-rx-payload2` parse) - `sh tools/kat-combined.sh` -> **36/36** |
| composition | F1-closed `e63ebb62...444124` (base + wifi-vapmac-fire deltas) + this lane's mgmt delta `1a7d4a4d...` (9 files) + the sibling's rx-parse delta `84d0b48b...` (`patches/COMBINED.md`) |
| single-lane fallback | `artifacts/hi5622_wifi.ko` 411,568 B `cba8b73c...` (76 params = 75 + `mgmt_filter`, no `rx_parse`) |

The source base is the F1-closed `wifi-vapmac-fire` tree (the correct carrier
is already integrated there - see REPORT sec 1) plus **two file-disjoint lane
deltas**: this lane's mgmt-TX/RX delta and the sibling `wifi-rx-payload2`
lane's g1 id13 decoded-frame parse (`rx_parse`), plus **this revision's
management-frame RX filter programming** (`mgmt_filter`). **The question (the
turn-2 bench gate):** the probe exchange already works at scale, but the
unicast pre-association auth frames were never delivered (broadcast probes
pass, unicast auth filtered). With **`mgmt_filter=1`** the driver translates
hostapd's cfg80211 registrations into the vendor device filter (g0 id1 key
`0x02EA`, u16 subtype bitmap; see TABLES T8), with `mgmt_tx=1` (the auth
response posted as the **raw HCC g0 id 6** control message) and
**`rx_parse=2`** (`mgmt_rx=0` keeps this lane's legacy count-only path off so
there is **no double delivery**): **do the auth frames arrive** and does the
client complete **AUTH** (R1) and **ASSOC** (R2, with `sta_ops=1`)?

**Rungs (single variable per fresh boot):**

| rung | load-line delta vs the F1-closed line | tests |
| --- | --- | --- |
| **R0** control | none (`mgmt_tx=0 mgmt_rx=0 rx_parse=0 mgmt_filter=0`) | the combined artifact is inert at the compiled default: the F1-closed behavior, no mgmt TX/RX lines, no filter post |
| **R1** carrier | `mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1` | **the filter programming unblocks the unicast auth RX**, the client frame -> `rx_parse` -> `cfg80211_rx_mgmt`; our auth response -> `himg_build_hcc_mgmt_tx` -> the wire; hostapd logs the client authenticated |
| **R2** association | R1 + `sta_ops=1` | hostapd's `.add_station` -> the per-STA firmware context -> the assoc response -> `AP-STA-CONNECTED` |
| **R3** (optional, not needed for PASS) | R2 + `eapol_rx=1 data_tx=1`, WPA2 fixture | the 4-way handshake (the WPA2 line is a later lane's rung; do not mix it into R1/R2) |

## H0 - host preconditions (read-only, on the host)

    tools/bench-link.sh                      # PASS
    tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
    sha256sum /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko
        # expect 2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3
    stat -c %s /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko   # 415996
    modinfo /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko | grep -c '^parm:'   # 76
    modinfo -p /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko | grep rx_parse   # rx_parse: (uint)
    sh opensource/docs/incoming/wifi-mgmt-carrier/tools/kat-combined.sh    # 36/36 + 174/174 + 68/68
    tools/fire-preflight.sh                  # PASS; STATUS.md names the delivery plan

**No-double-delivery rule (built in):** `mgmt_rx` and `rx_parse` are separate
knobs and the two frame->`cfg80211_rx_mgmt` paths are independently gated.
This fire uses **`mgmt_rx=0` + `rx_parse=2`** - the sibling parse is the ONLY
RX delivery path - and `mgmt_tx=1` for the response. Do not set `mgmt_rx=1`
together with `rx_parse=2`.

STOP if any pin differs (wrong build). A fresh power-cycle before the load is
required (`hi5622.main.autoload=0`; if `/proc/modules` lists `hi5622_wifi`,
reboot - never rmmod). The **firmware stays `FIRMWARE.PD4.bin`** (sha256
`cfe24bfb...037b1`); do **not** flash anything in this fire.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push the module and the
read-only checker:

    tools/rscp.sh /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko \
        root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    tools/rscp.sh opensource/docs/incoming/wifi-mgmt-carrier/tools/mgmtfire-check.sh \
        root@192.168.1.1:/root/mgmtfire-check.sh
    ssh root@192.168.1.1 sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
        # expect 2d7287df...a2fd3 (COMBINED); the rscp above keeps the combined name
        # so the box's /lib/modules/6.18.60/hi5622_wifi.ko is the combined artifact

**THE FIRE LINE = the F1-closed turn-4 line, with the mgmt/parse knobs set**
(the F1-closed values are shown; the rung's only changes are `mgmt_tx`,
`mgmt_rx`, `rx_parse` and, on R2, `sta_ops`). This is the exact line the F1 closure used
(`build/evidence-bench-gates/2026-11-29-F1-CLOSED.txt`) - do not "improve" any
other knob:

    insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
        set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1

Per-rung load lines:

* **R0**: `mgmt_tx=0 mgmt_rx=0 rx_parse=0 mgmt_filter=0 sta_ops=0` (the F1-closed line verbatim);
* **R1**: `mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0`;
* **R2**: `mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=1`.

`mgmt_tx=1` **and `mgmt_filter=1` need the remaining `allow_frames` budget**:
the AP plan posts ~13 frames, each hostapd management-frame registration
change posts one 32-byte filter frame (hostapd registers ~7 subtypes, so ~6-7
posts) and each hostapd response is one more. **Raise `allow_frames=64` on
all non-R0 rungs** (the only sanctioned line edit vs the F1-closed line,
documented as such) - with 32 the budget can exhaust mid-rung after the
filter posts, and a `frame post ... REFUSED (per-load frame budget exhausted)`
line is a clean negative that must be re-rolled, not retried.

Verify the knobs:

    for p in mgmt_tx mgmt_rx rx_parse mgmt_filter sta_ops ctx_create_band \
             vap_set_mac chan_tx_cali set_mode_event vap_start_fsm_mode vap_state_syn; do
        printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
        # R1: 1 0 2 1 0 1 1 1 1 1 1 ; R2: 1 0 2 1 1 1 1 1 1 1 1
        # R0: 0 0 0 0 0 1 1 1 1 1 1

Then the **inherited boot ladder on endpoint 0000 ONLY**
(prepare/upload/verify/seed/hcc_arm/hcc_loop/release, release **0x5A5A
only**), then the interface add **before** the C2 pair, then the C2 pair with
**TYPE 1**:

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                   # exactly phy0
    iw reg set US
    iw phy phy0 interface add wlan0 type __ap
        # dmesg: frame post 'user_add': REFUSED (core phase is not ACTIVE ...) - expected
    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/h2d_ctx_create                 # TYPE 1 (not 3!)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
    cat $D/boot $D/status      # handshake page 0x86807FEF / state 1 / mask 0 (golden)

STOP if `ok != 2`, any gate refuses, or page/state/mask is not golden.

## H2 - the W-PD12C slot zero (the F1-closed line's own step; RAM only)

After the golden boot gate above and **before** the AP plan (before
`ip link set wlan0 up` / hostapd) - the slot must be disarmed or the first
channel-expiry ISR takes the firmware BUG() path:

    bar0write4 0x407D0AEC 0x00000000    # CA 0x118AEC = [0x117C00+0xEEC]; the F1 fire used bar0write3 0x407D0AEC 0
    bar0read4  0x407D0AEC               # verify 0x00000000 before proceeding

Why it is safe: 0 is the ISR's own `cbz r3` no-service path, taken **after**
the IRQ source bit is acked; the image's only writer of the slot is the boot
prelude (CA 0x47D02), which has already run; the write is RAM and reversible
by a power cycle. **Do not write the other two one-shot slots** (`0x408388DC`,
`0x4083542C`). If the box already carries the durable `FIRMWARE.PD12C_PD4`
(sha256 `50fb7ab7...2db46`), the read verifies 0 without a write - record
which form was used.

## H3 - the 2.4 GHz AP start (the rung; hostapd OPEN fixture, ch6)

    ip link set wlan0 up
    sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
    grep -E '^(interface|ssid|hw_mode|channel|beacon_int|dtim_period)=' /etc/hi5622/hostapd-open-ax.conf
        # wlan0 / cudy-ap-test-he / g / 6 / 100 / 2
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-mgmt.log

Expected, in this order (the F1-closed contract + the two mgmt knobs visible):

    cfg80211: start_ap beacon_static=1 plan (14 steps): ...
    cfg80211: vap_add post: ... count=1 ...
    frame post 'vap_set_mac': g0 id1 total 36 B ... posted N/32
    frame post 'vap_set_mode' / 'vap_state_syn' / 'ap_chan' / 'ap_cfg' ...
    cfg80211: vap_start_g0 pre: ... count=1 entry0=0 ...
    frame post 'band_start': ...
    wlan0: AP-ENABLED
    cfg80211: mgmt_stypes advertised (AP rx=0x... tx=0x...)   # at probe, before this

The plan must **not** contain a `mgmt_tx` frame (no hostapd response has been
generated yet). Then the **host observer scan** (the F1-closed emission datum):

    iw dev <OBS> scan freq 2437 2>/dev/null | grep -A2 cudy-ap-test-he    # expect 1 BSS
        # the BSSID must be the posted AP MAC 02:00:68:69:35:01 (the VAP identity
        # post landed; P3b 0x68693501 is its proof).  A different BSSID (e.g. the
        # firmware test pattern 06:05:04:03:02:01) means the client will address
        # its auth to a BSSID hostapd does not own -> stop, that is the VAP-MAC
        # lane's datum, not this carrier's.

Run the read-only pre-check:

    sh /root/mgmtfire-check.sh pre

PASS (pre) = page `0x86807FEF` / state 1 / mask 0 / slot 0; the knobs read
the rung's values; `count=1 entry0=0`; AP-ENABLED; the observer sees the SSID.

**R0 note:** on the control rung, run `pre` and then the same client stimulus;
the PASS is the absence of mgmt lines (`cfg80211_status` mgmt counters all 0,
no `frame post 'mgmt_tx'`, no `rx_parse` line) - that is the "inert at the
default" proof.

## H4 - the client stimulus + the PASS readout

One dedicated test station (phone or laptop), MAC recorded, on the test SSID
only. The AP is **open** (no WPA2 in this fire), so the client authenticates
and (R2) associates without keys. Preferred host-side stimulus:

    # host wlan adapter, open network
    nmcli device wifi connect cudy-ap-test-he                     # NetworkManager
    # or: iw dev <CLIENT> connect cudy-ap-test-he 2437            # iw (open)
    # or: wpa_supplicant -i <CLIENT> -c <open.conf>               # ap_scan=1

A phone/laptop scan alone (no connect) is enough to feed one probe request and
prove the RX delivery; the AUTH needs the connect attempt.

Then read:

    sh /root/mgmtfire-check.sh post          # dmesg markers + counters + verdict
    cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status | grep '^mgmt:'
    dmesg | grep -E "mgmt RX filter|rx_parse|frame post 'mgmt_tx'|mgmt TX posted|sta_ops"
    grep -E "IEEE 802.11: authenticated|IEEE 802.11: associated|AP-STA-CONNECTED|Could not add STA|association failed" /tmp/hostapd-mgmt.log

### PASS - R1 (the corrected carrier is bidirectional)

0. **THE FILTER (the turn-2 gate):** `cfg80211: mgmt RX filter programmed
   (g0 id1 key 0x02EA bitmap 0x....` with the `auth` label in the subtype list
   (hostapd's registration union, expect `0x3C15`-class: assoc/reassoc/
   probe-req/disassoc/auth/deauth/action), `cfg80211_status` `filter_posts >= 1`
   and `filter_bitmap=0x....`; the post itself appears as
   `frame post 'mgmt_filter': g0 id1 total 32 B ...`. If the marker is absent
   or says `mgmt RX filter ... NOT programmed`, the rung cannot deliver auth -
   record the line and stop.
1. **RX (the sibling `rx_parse` path - `mgmt_rx=0` is intentional):**
   `hi5622: rx_parse g1 id13 frame total=... frame_len=... ch=6 ... addr1=...
   addr2=...` (the decoded client frame) **and**
   `hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b ...`
   (or `subtype 0x00` assoc request). The cfg80211 `mgmt:` counters may show
   `delivered=0` - that is this lane's path, OFF at `mgmt_rx=0` - the RX datum
   is the `rx_parse` line. If `rx_parse mgmt not consumed (cfg80211_rx_mgmt
   returned false)` appears instead, hostapd was not yet subscribed (it
   subscribes at AP start; re-check the timing) and no exception is involved.
2. **TX**: `frame post 'mgmt_tx': g0 id6 total ...` **and**
   `cfg80211: mgmt TX posted (subtype 0x0b len ... cookie ... user 0x0fff,
   corrected g0 id6 carrier)`; `cfg80211_status` `mgmt:` `posts >= 1`.
3. **Hostapd**: `wlan0: STA <mac> IEEE 802.11: authenticated`; the client
   reports authenticated (and then fails association at the **failure**
   response, which is expected with `sta_ops=0`: the .add_station op is
   fail-closed - hostapd logs `Could not add STA to kernel driver`).
4. **Safety**: page `0x86807FEF` / state 1 / mask 0 / staging 0; no
   `vector_capture`, no exception; the H2D lane still open.

### PASS - R2 (the association completes)

R1's PASS 1-4 **plus**:

5. `cfg80211_status`: `T1` `posts` advanced for **two** more frames
   (`sta_user_add` g0 id7 180 B + `sta_asoc_syn` g0 id1 cmd 0x7d2) - dmesg
   `sta_ops: STA <mac> added (AID <n> ...)`;
6. `cfg80211: mgmt TX posted (subtype 0x01 ...)` - the assoc response through
   the corrected carrier;
7. hostapd: `wlan0: STA <mac> IEEE 802.11: associated (aid <n>)` /
   `AP-STA-CONNECTED`; client shows connected (e.g. `nmcli device status` ->
   connected, `iw dev <CLIENT> link`).
8. Safety as R1.

The `tx_status_0x1f3` counter may stay 0: the device completion is **not
decoded** (its body layout is `[U]`); the cfg80211 status is the post
consumption by design. If it is > 0, **record the logged raw prefix** - that
is the next lane's decode input.

## H5 - the decision table (one boot per row; never relax a gate in a boot)

| observation | meaning | next |
| --- | --- | --- |
| R0: `rx_parse`/mgmt lines absent, beacon + AP-ENABLED, page golden | the combined artifact is inert at the default (the F1-closed behavior) | run R1 |
| R1: `rx_parse mgmt delivered` >= 1 and `mgmt TX posted` >= 1 and hostapd authenticated | **the corrected carrier works; AUTH PASS** | run R2 |
| R1: `rx_parse g1 id13 frame` present, `mgmt delivered` == 0, `not consumed` > 0 | cfg80211 got the frame but hostapd had no registration yet (timing) - or the frame was addressed elsewhere | record; check the hostapd log and the observer BSSID; do not re-fire blindly |
| R1: `rx_parse g1 id13 refused reason=...` | the parse gate closed on the real bytes; the reason + the raw hex are in the line | record verbatim - that is the next decode input, not a reason to relax a gate |
| R1: no `mgmt RX filter programmed` line | the filter post was refused (lane not ACTIVE / budget / gate) - hostapd's registration succeeded host-side but the firmware filter stays 0, so unicast auth will not be delivered | read the `mgmt RX filter ... NOT programmed` line; if it is a budget refusal, re-roll with `allow_frames=64`; if the lane was not ACTIVE the fire order is wrong (C2 must precede hostapd) |
| R1: filter programmed, but still no `rx_parse` line for the auth (only probes) | the device filter is not sufficient for the unicast auth path | record; the next suspects are the MAC RX address filter and the pre-association user lookup (REPORT sec 3b.4) - do not re-fire the same rung |
| R1: no `rx_parse` line at all | no id-13 frame reached the receive hook on this boot | re-roll the boot once (beacon/plan variance), capture `dmesg | grep 'D2H DIRECT'`; if still 0, the next step is the hcc.c/d2h.c call-site on the box |
| R1: `rx_parse mgmt delivered` >= 1, `mgmt TX posted` == 0, hostapd authenticated but no response attempt logged | hostapd received the frame but did not reply (check its log: SA/BSSID/element checks) | record the hostapd log; do not re-fire the same rung |
| R1: `frame post 'mgmt_tx'` present but `mgmt TX posted` missing | the post gate refused the wire (validator/budget/lane) - read the REFUSED reason in dmesg | if budget -> re-roll with `allow_frames=64`; any other refusal = a clean negative, record |
| R1: everything PASS, client cannot associate | expected without `sta_ops` (the .add_station op is fail-closed) | run R2 |
| R2: `sta_ops: ... NOT posted` | the per-STA firmware context was refused (budget/HCC gate) | record; the association cannot complete this boot; do not retry in the boot |
| R2: `sta_ops: STA ... added` + `mgmt TX posted (subtype 0x01)` but no `associated` in hostapd | the assoc response was posted but not accepted on air | capture the hostapd log + the client state; the next print is the on-air/frame-content question |
| the observer scan's **BSSID** is not `02:00:68:69:35:01` | the VAP identity post did not land this boot; the client addresses a BSSID hostapd does not own (auth/assoc cannot complete) | record; not a carrier datum - hand it to the VAP-MAC/`vap_set_mac` line and re-roll |
| any `mask != 0` / exception / H2D timeout / page anomaly | not a rung datum | power-cycle immediately; record; no retry in the boot |

The three clean-negative shapes are **refused** (post gate), **malformed**
(both decoders), and **no mgmt frame at all**: each is a datum, not a reason
to relax a gate in the same boot.

## H6 - abort rules

1. One rung per fresh boot; never re-post a consumed frame; never `rmmod`.
2. The slot zero must read 0 **before** the AP plan; a non-zero slot -> abort
   the rung (power-cycle) and record it.
3. Never write the other two one-shot slots; never write CA `0x400392F0`;
   never read the RC misc window; never touch endpoint `0001:00:00.0`.
4. `mgmt_tx=1` without `mgmt_rx=1` is allowed (TX-only control) but is **not**
   a rung in this fire; `mgmt_rx=1` without `mgmt_tx=1` is the M1 shape.
5. A client that produced an exception stays disconnected; do not re-attach it
   in the same boot.
6. No flash write in this fire. If a durable slot zero is wanted, use the
   PD12C-PD4 firmware route from `../wifi-rx-fault/FIRE-RECIPE.md` sec 5 - that
   is a flash and needs its own preflight.

## H7 - what the Lead captures

* the full insmod line, the knob readback, `h2d_status`, page/state/mask
  before and after, and the slot-0 verify line;
* the complete hostapd log (`/tmp/hostapd-mgmt.log`) - the AUTH/ASSOC lines
  are the PASS datum;
* dmesg: the plan lines, `count=1 entry0=0`, `vap_set_mac`, `G15c/G16/G17`,
  `AP-ENABLED`, then the filter line (`cfg80211: mgmt RX filter programmed
  (g0 id1 key 0x02EA bitmap 0x....)`) and the mgmt lines (`rx_parse g1 id13 frame`, `rx_parse mgmt
  delivered` / `not consumed` / `refused reason=`, `frame post 'mgmt_tx'`,
  `mgmt TX posted`, `sta_ops`);
* `cat $D/cfg80211_status | grep '^mgmt:'` (the counter line, verbatim);
* the observer scan (`cudy-ap-test-he`), the client state (`nmcli`/`iw link`),
  the client MAC;
* the UART capture (read-only, absolute path).

Evidence goes under `build/evidence-bench-gates/<date>-mgmtcarrier/`
(gitignored); the lane's `evidence/` gets the analysis copy. `/tmp` is not
evidence.

## H8 - rollback

* **Params only:** power-cycle, reload the combined module with
  `mgmt_tx=0 mgmt_rx=0 rx_parse=0 mgmt_filter=0` (the F1-closed behavior). The slot-zero
  write is RAM and is gone after the power cycle; no firmware/module revert
  is needed.
* **Single-lane module fallback:** push
  `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.ko` (sha256
  `cba8b73c...96dbf`, 411,568 B, 76 params, no `rx_parse`) and load the
  single-lane line (`mgmt_tx=1 mgmt_rx=1`).
* **Exact F1-closed artifact:** push
  `/home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko` (sha256
  `e63ebb62...444124`, 407,112 B) and load the F1-closed line.
* **If the box carries the durable PD12C-PD4 firmware:** reload
  `FIRMWARE.PD4.bin` (sha256 `cfe24bfb...037b1`) only via the sanctioned flash
  procedure - not part of this fire.
* The box never needs a recovery cycle for this fire: the only writes are the
  module load and the RAM slot zero.

## H9 - the turn-3 decisive probe: does the unicast auth reach the firmware? (READ-ONLY, no new artifact)

The turn-2 auth-filter fire is closed as a datum: the 0x02EA filter lands with the
auth bit (`bitmap 0x1c15 -> 0x3c15`) and the client's auth still times out with no
`subtype 0x0b`. The address entry is already correct (REPORT sec 3c). This rung
**separates the three remaining doors with one read-only boot** - no new module,
no new image, no register write:

    # deploy once per fresh boot (read-only busybox script; uses the box's bar0read tool)
    tools/rscp.sh opensource/docs/incoming/wifi-mgmt-carrier/tools/authrx-probe.sh \
        root@192.168.1.1:/root/authrx-probe.sh

    # on the SAME boot as the R1/R2 line (any of the turn-2 rungs; mgmt_filter=1):
    sh /root/authrx-probe.sh before > /tmp/authrx-before.txt
    # client auth attempt (hostapd running on ch6; the client tries to authenticate)
    sh /root/authrx-probe.sh after  > /tmp/authrx-after.txt
    diff /tmp/authrx-before.txt /tmp/authrx-after.txt

Read the band0 RX counters (`before` -> `after`):

| counter (host phys) | meaning |
| --- | --- |
| `0x4082D8B0` +0xCC0 | producer entries (the PD9 "P24") |
| `0x4082D8B1` +0xCC1 | **per-descriptor stage - the arrival datum** |
| `0x4082D8B5` +0xCC5 | CRX length-cap drop |
| `0x4082D8BC` +0xCCC | forward-prep fail |
| `0x4082D8BD` +0xCCD | report alloc fail |
| `0x4082D8BE` +0xCCE | msg-alloc / g2id3 post fail |

### Verdict tree (one row is the answer)

| observation | meaning | next |
| --- | --- | --- |
| **A**: +0xCC0/+0xCC1 move during the auth attempt (and, if the PD11 image is loaded, its witness `0x407C0380..` C0/C3 move) | the auth frame arrives on the **vendor local-management split route** (route 8) and is dropped there | **fire PD11** - already built: `/home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin` sha256 `7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e`, KAT 181/181; its recipe (`../wifi-rx-frame-filter/FIRE-RECIPE.md`): witness stage first (unarmed, read-only), then arm `CA 0x108390 = 0x5A` and repeat the auth attempt; PASS = the auth subtype 0x0b arrives + hostapd answers |
| **B**: counters move, no split witness, no `subtype 0x0b` | the frame takes the ordinary route and dies in the delivery chain (class/len/dest) | read +0xCC5/+0xCCC/+0xCCD and the log-ring ids (`0x497`, `0x6FC`, `0x8A5`, `0x822`, `0x49F`) - record the exact gate; do not re-fire the same rung |
| **C**: counters do **not** move | the MAC never hands the frame to the firmware - **a firmware-maintained admission record is missing/wrong** (not a hw ceiling per se, see REPORT sec 3d / TABLES T10) | run the Case C block of `authrx-probe.sh` (already included): **C1** the 12-byte address table at `0x4023F260` (entry `+6..11 = 00 02 01 35 69 68` = `02:00:68:69:35:01`?); **C2** `[vap+0x4B0]` (0 = the set_mac worker's skip condition, fw log `0x25E`); **C3** `[vap+0x4AC/4B4/4B8/0x4/0x522/0x3E9]`; **C4** chain controls `0x403FA0E8/0xFC`; **C5** class `0x403B82CC`; **C6** fw log id `0x25E`. Tree: entry absent + `[vap+0x4B0]==0` -> **host-message fix in the create body** (the lookup `0xFE578(0,msg[1]) -> 0x9438C(vap[1]) -> 0xBC726(msg[4]) -> 0xA4FC8`); entry present but role wrong -> the role comes from `[[vap+0x4B0]+1]` (create body again); entry present and correct -> then the class/chain controls decide (possible ceiling, with C4/C5 as evidence) |

Safety: the probe is read-only (no register write, no frame post, no module
load); it runs on the same boot as the rung, after AP-ENABLED. The page/state/
mask line is printed in every snapshot - abort the rung on any anomaly. Keep
`mgmt_filter=1` in the line (harmless now, and required if case A/B is fixed
and the frame reaches the host enqueue).

### What the Lead captures

* both probe snapshots verbatim (before/after) and the counter deltas;
* the client's auth attempt trace (hostapd log + dmesg);
* if case A: the PD11 witness stage output, then the armed run's result;
* if case C: the class/chain-record reads and the page/state/mask lines.

---


## H10 - the Case-C-2 root cause: the create worker's published-word gate (READ-ONLY probes + the F2 test)

The Case-C probe established the chain: **`[vap+0x4B0] == 0` -> the set_mac
worker (CA `0x840B4`) skips the admission record -> the MAC has no unicast
address entry -> the auth is dropped before any RX counter.** The follow-up
decode (REPORT sec 3e, TABLES T11) pinned *why*: the key-0x0064 create worker
(CA `0x449E4`, AP branch) writes `[vap+0x4B0]` only after four gates, the last
being **G-d: `u32[bandobj+0x1A00] != 0` (the band object's "published word")**.
The plan's AP `vap_add` binds band 0 (2.4 GHz) and is the **first** 2.4 GHz
create in our boot (the C2 binds band 1, `ctx_create_band=1`), so the published
word is still 0 and the store is skipped - the vendor's boot brings both bands
up first, which is the parity gap.

### H10.1 the read-only probe (same boot, after the AP rung; `authrx-probe.sh` CASE C-2 block)

| read | host phys | verdict |
| --- | --- | --- |
| 2.4 GHz published word | `0x40816408` = `u32[0x0015CA08+0x1A00]` | **0 = G-d failed (confirmed hypothesis)**; nonzero = G-a/G-b/G-c failed instead |
| 5 GHz published word | `0x40817F70` = `u32[0x00165B70+0x1A00]` | contrast (the C2's band object) |
| 2.4 GHz band-VAP list count | `0x40814A1A` = `u8[0x0015CA08+0x12]` | must be 1 |
| gate inputs | `[vap+4]`, `[vap+2]`, `[vap+4B4]`, `[vap+4FC/500]` | G-a, G-c arg, G-b bank record |
| fw log | id `0x2CC` | the worker's band-object-resolve failure log |

### H10.2 the F2 test - re-order the create (NO new artifact)

If the 2.4 GHz published word is 0, the record can be made to land by posting a
**second** key-0x0064 create for the AP VAP after the band has been published,
then re-posting the set_mac:

1. bring the AP up exactly as the turn-2 rung (AP-ENABLED, beacon on ch6);
2. restart hostapd (`.start_ap` re-runs the plan: the second `vap_add` for
   module 0 is the create whose G-d now passes - the first one already
   published the band via its append - and the following `vap_set_mac` writes
   the admission record);
3. probe `0x4023F260` for the `00 02 01 35 69 68` entry + `[vap+0x4B0] != 0`;
4. client auth attempt: PASS = subtype `0x0b` arrives + hostapd answers.

Watch: the second create appends module 0 to the 2.4 GHz band-VAP list again
(count 1 -> 2); the green_ap resolver gate (count == 1) is only consulted at the
pre-start, so a post-start re-add should not disturb the running beacon - if the
beacon dies after the re-add, that is the count gate and a clean negative.

### H10.3 the F3 firmware patch (only if the probe confirms the published word is 0 and F2 is blocked)

4-byte patch at the store site CA `0x44BBC`: make the store fall back to the
band object (`r0`) when the published word (`r3`) is zero, so the first 2.4 GHz
create still sets `[vap+0x4B0]` (the set_mac worker then uses
`[bandobj+1]` as the role byte). Fail-closed: the patch touches only the
AP-create path, and the PD12C twin is the durable carrier. Not needed if F2
works.

### H10.4 what the Lead captures

* the CASE C-2 probe block verbatim (published words, count, gate inputs, log);
* if F2: the second `.start_ap` dmesg (`vap_add post: ...`), the admission-table
  entry, `[vap+0x4B0]`, and the client auth result;
* the page/state/mask lines throughout (abort on any anomaly).


## H11 - THE MERGED FIRE: beaconvar2g + admission + mgmt/TX in one module

**What is under test:** the merged artifact
`/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined-admit.ko`
**418,488 B sha256 `0cbc9e57...ead52d3`, 79 params** (the beaconvar2g series is
inside the base; the admission is `vap_add_body6=2` + the PD14 firmware role
fix; the mgmt/TX is this lane's carrier + the sibling rx_parse + the mgmt RX
filter). It reproduces the wifi-fw-admit D1 artifact byte-exactly. No rebuild
during the fire.

**H11.0 pins**

| item | pin |
| --- | --- |
| module | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined-admit.ko` **418,488 B** sha256 **`0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**, 79 params |
| firmware | `/home/shibbityshwab/admitpatch/FIRMWARE.PD14.bin` **928,920 B** sha256 **`47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264`** (the role fix) |
| rollback firmware | `FIRMWARE.PD4.bin` `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| slot zero | W-PD12C `bar0write4 0x407D0AEC 0` + verify 0 (PD14 has no PD12C) |
| tools | `tools/authrx-probe.sh` (READ-ONLY), the guard AP, hostapd open ch6 |
| single variable vs the F1-closed R1 line | the module + firmware + the two D1 knobs + `allow_frames=64` |

**H11.1 the load line** (60 knobs; the F1-closed R1 line + the D1 knobs):

```
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
fw_path=hi_wifi/FIRMWARE.PD14.bin wifi_block_path=hi_wifi/wifi_block.bin allow_frames=64 frame_gap_ms=100 h2d_send_budget=10 vap_start_first=1 vap_start_mode=1 vap_start_module=0 vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 hcc_poll_ms=5 hcc_trace=0 stop_ap_mode=0 mgmt_diag=0 rx_enable=1 rx_refill_wm=75 beacon_static=1 beacon_vap_start=1 wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=0 mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1 sta_ops=0 eapol_rx=0 sta_user_del=0 data_tx=0 data_tx_peer=1 data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0 ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1 vap_add_body6=2 vap_wait_valid=1
```

`ctx_create_band=1` is unchanged (the beaconvar2g series adds no new knob);
`vap_add_body6=2` and `vap_wait_valid=1` are the only new knobs;
`allow_frames=64` is the sanctioned budget edit (the mgmt RX filter posts + the
D1 wait).

**H11.2 PASS (one fresh boot, in this order):**

1. **beacon on air** - the host scan finds `cudy-ap-test-he` (the turn-6
   blocker);
2. **the admission rows** - dmesg `admission post-set_mac: ...` with the
   address-table row `+4..5 = 0x0200000B` (role 1 bit1 + the VAP marker bit3)
   and `+6..11 = 00 02 01 35 69 68`; the `vap_wait_valid` READY line
   (`gate3e9=2`);
3. **the client's auth** - `rx_parse mgmt delivered ... subtype 0x0b` (the
   client's auth arrives) and `frame post 'mgmt_tx'` + `cfg80211: mgmt TX
   posted (subtype 0x0b ...)` (hostapd's answer), hostapd log
   `IEEE 802.11: authenticated`;
4. page `0x86807FEF` / state 1 / mask 0 throughout, no exception.

Read-only probes: `sh /root/authrx-probe.sh after` (the admission table + the
CASE C-2 gate block). Any page/state/mask anomaly -> power-cycle, record, no
retry in the boot.
