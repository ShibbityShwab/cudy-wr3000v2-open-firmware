# FIRE-RECIPE - the post-start key-0x0073 body-{4} ordering fix on the H1 2.4 line

**Lane:** `wifi-state4` (report: [REPORT.md](REPORT.md), read map above). **This lane never
fires.** The Lead fires with the resident bench procedure: bench link PASS, recovery card
READY, a human at the bench, UART capture read-only. **One rung per fresh power-cycled boot;
one load per boot; never `rmmod`.**

**What is under test:** the vendorap lane's decisive ordering fix. With the accepted
**H1 2.4** configuration (the beacon + the role-0 record + `set_mac_twice`, the
**`rx_chan_check`-fixed** delivery path) plus the ONE new knob **`state4_post_start=1`**, the
driver re-posts the vendor's **AP-UP `vap_state_syn` body `{4}`** (the same 29-byte
key-`0x0073` frame, the existing builder) **after** the key-`0x0065` VAP start and **before**
the `0x0242` band start / the trailing `ap_vap_start`, and verifies `u8[mctx+0x0E] == 4`.
The question for this boot: **does the client's unicast AUTH arrive at the MAC and reach
`cfg80211`/hostapd** (the state-4 per-VAP start is the vendor's per-VAP RX enable), on a boot
that has the beacon and the role-0 record?

Inherit every non-negotiable of
[`../wifi-rx-chan-fix/FIRE-RECIPE.md`](../wifi-rx-chan-fix/FIRE-RECIPE.md) H0-H10 (the H1
line's own procedure), which inherits
[`../wifi-fw-admit/FIRE-RECIPE.md`](../wifi-fw-admit/FIRE-RECIPE.md) and
[`../wifi-mgmt-carrier/FIRE-RECIPE.md`](../wifi-mgmt-carrier/FIRE-RECIPE.md) H1, and
`AGENTS.md`: bench link PASS by MAC `00:e0:4c:68:02:14`, recovery READY, human present, UART
capture read-only to an absolute path, no typing into the tty, never write CA `0x400392F0`,
never read the RC misc window `0x10160000..0x1016FFFF`, never `rmmod`, a
page/state/mask anomaly means power-cycle, no blind flash. **The fire is RAM-only** (module
load + one RAM write): no flash, no NAND slot write.

## 0. Pins (the host-side gate - STOP if any differs)

| item | value |
| --- | --- |
| **module (fire this)** | `/home/shibbityshwab/state4/artifacts/hi5622_wifi.state4.ko` **441,948 B sha256 `059f07f97d61d36c972731c3c4fb7cdc58b2d1eabe9ef501962faf6e260ca158`** |
| params | **85** = the 84-param two-cycle module + `state4_post_start` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` ; depends `cfg80211` |
| .text | `f24c63daf0f9598d17a44b7bb4d00028ad117047d7b05461a9864181b66b87e9` |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B) - **no firmware patch** |
| rollback module | `/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko` 427,868 B sha256 `641518c5bece5b2a8e14c835ad2da4385697b7c54eabd4b6538ad711f9aa3707`, 82 params (the last accepted H1 module) |
| fire line | **the H1 2.4 line** (the doublemac/D1 F1-closed R1 line + `vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1` + `rx_chan_check=0`, `rx_parse=2`, **no host role write**) **+ `state4_post_start=1`** |
| pre-AP RAM write | **the slot zero ONLY**: `0x407D0AEC = 0` (read back). **NO host role write.** |
| pre-AP read-only checks | `0x4082CBF0` byte 1 **must be 0x00**; `0x40816408` **must be 0x00174BF0** |
| PASS | `mctx[0x0E] = 4` after the `0x0065` + the RX counters move on the client's auth + a delivered `g1 id13` frame with **subtype `0x0b`** (`cfg80211_rx_mgmt`) + hostapd **`authenticated`** + the beacon on air + the role-0 record `+4..5 = 0x0009`, page golden / state 1 / mask 0 |

Upload the module over `/lib/modules/6.18.60/hi5622_wifi.ko` and the firmware over
`/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin`; verify the shas **on the box** before the load.
A refused/absent artifact is STOP - do not rebuild at the bench.

## H0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                      # PASS
tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
tools/uart-capture.sh <absolute path>    # BEFORE the boot, read-only
tools/fire-preflight.sh                  # PASS; this fire's RAM-only delivery plan
sha256sum /home/shibbityshwab/state4/artifacts/hi5622_wifi.state4.ko
    # expect 059f07f97d61d36c972731c3c4fb7cdc58b2d1eabe9ef501962faf6e260ca158
stat -c %s /home/shibbityshwab/state4/artifacts/hi5622_wifi.state4.ko   # 441948
modinfo /home/shibbityshwab/state4/artifacts/hi5622_wifi.state4.ko | grep -c '^parm:'   # 85
sha256sum /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin
    # expect cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1
# the lane's own host gates (the artifact and the line are validated host-side):
bash opensource/docs/incoming/wifi-state4/tools/run-kat.sh   # ALL GATES PASS (20)
bash opensource/docs/incoming/wifi-state4/tools/pin.sh       # pin: ALL GATES PASS
```

STOP if any pin differs.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push and verify:

```
tools/rscp.sh /home/shibbityshwab/state4/artifacts/hi5622_wifi.state4.ko \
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
    # expect 059f07f9...0ca158 (module) and cfe24bfb...037b1 (firmware)
```

If `/proc/modules` already lists `hi5622_wifi`, **power-cycle** - never `rmmod`.

## H2 - the load line (the H1 line; the ONE change is `state4_post_start=1`)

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
    vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0 \
    state4_post_start=1
```

Notes:
* `state4_post_start=1` is **the only change vs the accepted H1 line**. Every other knob is
  the H1 set, including `vap_start_fsm_mode=1` (the mode byte the new gate needs),
  `vap_state_syn=1` (the early state-1 step stays - it is unchanged), `rx_chan_check=0`
  (the delivery fix), and `vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1`.
* Do **not** set `role_temp_write=1` and do **not** write `0x4082CBF0` (this is the H1 rung;
  the role-0 record must coexist with the beacon). Do **not** set `vap_add_body6=2` (the
  driver refuses it with `set_mac_twice=1`), **do not** set `vap_wait_valid=1`.
* Do **not** set `vap_two_cycle=1` for the 2.4 AP (it is the 5G staging rung; its default 0
  is the historic create-first order this line was accepted on).
* If the load is refused for `state4_post_start` (unknown parameter), the box still has the
  old module: power-cycle and re-deploy; do not drop the knob (the rung is the knob).

Knob readback (must be these values; `state4_post_start=1` is the new one):

```
for p in band5g vap5g ap_chan_wait_ms beacon_static desc_table dfs_mode \
         band_start band_start_fallback vap_add_index vap_start_module \
         vap_start_g0 vap_set_mac chan_tx_cali set_mode_event \
         vap_state_syn vap_start_fsm_mode ctx_create_band vap_order_fix \
         vap_two_cycle vap_add_body6 vap_wait_valid set_mac_twice \
         rx_chan_check rx_parse state4_post_start; do
    printf '%s=' "$p"; cat /sys/module/hi5622_wifi/parameters/$p; echo
done
    # 1 1 300 1 1 1 1 0 0 0 1 1 1 1 1 1 1 0 0 0 0 1 0 2 1
```

## H3 - the golden boot ladder and the golden gate

Run the **proven boot ladder on endpoint `0000` ONLY** exactly as the F1-closed fire
([`../wifi-fw-admit/FIRE-RECIPE.md`](../wifi-fw-admit/FIRE-RECIPE.md) H3, inherited from
[`../wifi-mgmt-carrier/FIRE-RECIPE.md`](../wifi-mgmt-carrier/FIRE-RECIPE.md) H1):
`prepare/upload/verify/seed/hcc_arm/hcc_loop/release`, release **0x5A5A only**. No command
in it changes for this fire. Then:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
ls /sys/class/ieee80211/                   # exactly phy0
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                      # page 0x86807FEF / state 1 / mask 0 (golden)
```

Do **not** do a manual `iw ... interface add` / `h2d_ctx_create` here: the guard AP (H4)
performs the interface add **before** the C2 pair (TYPE 1) as one sanctioned step.

STOP if the page/state/mask is not golden, any gate refused, or the load line's second
frame budget is not 64.

## H3b - the pre-AP RAM write: the slot zero ONLY (NO role write)

```
bar0write4 0x407D0AEC 0x00000000           # W-PD12C slot zero (PD4 has no durable write)
bar0read4  0x407D0AEC                      # MUST read 0x00000000

bar0read4  0x4082CBF0                      # the per-link word: byte 1 (bits 8-15) MUST be 0x00
                                           #   (H1 rung: the role byte stays 0 throughout)
bar0read4  0x40816408                      # published per-link pointer: MUST be 0x00174BF0
```

**Do NOT write `0x4082CBF0`** (no host role write) and never write
`0x40816408`/`0x40816409`. If the pre-AP read-only checks fail, **stop** (the boot's
geometry differs; the record readback in H7 would not be comparable).

## H4 - the guard AP (one hostapd, ch6, open) and the host scan

```
sh /root/apstart-guard.sh start
grep -E 'AP-ENABLED|beacon|Unable' /var/log/hostapd-ap.log
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
dmesg | tail -160          # the contract lines (H6)
```

The guard does the sanctioned whole start: wpad stop, `wlan0` recreate type `__ap`, the
**C2 pair type 1 AFTER the interface add**, then ONE hostapd
(`/etc/hi5622/hostapd-open-ax.conf`, ch6, `cudy-ap-test-he`, open, beacon_int 100, dtim 2).
It refuses to retry a wedged start.

Then the **host observer scan** (the beacon datum - run it before the client traffic; scan
twice if the first scan starts before the AP is enabled):

```
iw dev <OBS> scan freq 2437 2>/dev/null | grep -A2 cudy-ap-test-he    # expect 1 BSS
    # BSSID MUST be 02:00:68:69:35:01
```

The beacon is the H1 rung's known per-boot variance; the `state4` rung is judged on the
AUTH arrival + delivery, but the beacon datum is recorded (a beaconing boot is required for
the host-as-client path).

## H5 - the client auth stimulus (one station, open SSID only)

```
nmcli device wifi connect cudy-ap-test-he
# or: iw dev <CLIENT> connect cudy-ap-test-he 2437
```

Then the read-only probe packs:

```
sh /root/authrx-probe.sh post 2>&1 | tee /root/authrx-post.txt
bar0read4 0x4082D8B0        # the RX producer/descriptor dword (band 0 +0xCC0): byte0 =
                            #   producer, byte1 = descriptor.  H1 baseline 0x00330B11.
```

Record `0x4082D8B0` **before** the auth attempt (right after H4) and **after** it. H1's
datum: `0x00330B11` (producer 17 vs descriptor 11) with the auth dropped.

## H6 - expected dmesg (the new markers first, verbatim)

**1. the plan (15 steps - the rung's ordering contract):**

    cfg80211: start_ap beacon_static=1 plan (15 steps): vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval vap_start_g0 vap_state_syn4 band_start ap_vap_start

**2. the `0x0065` G12 latch (unchanged):**

    cfg80211: vap_start_g0 post: mctx[0x0e]=1 mctx[0x11]=0 ... (G12 pass - the 0x0242 band start may be posted)

**3. THE NEW STEP - the post-start key-0x0073 body {4}:**

    cfg80211: vap_state_syn4: posted g0 id1 key 0x0073 body {4} (29 B, field B=0) - the vendor's AP-UP per-VAP start state, AFTER the key-0x0065 VAP start (...) and BEFORE the 0x0242 band start / ap_vap_start; the state-4 worker branch runs the per-VAP start CA 0x971D8 + the band start CA 0xB1E60

**4. the readback (the decisive ordering datum):**

    cfg80211: vap_state_syn4 post: mctx[0x0e]=4 mctx[0x0f]=10 after <N> ms (state 4 landed at mctx+0x0E; the key-0x0065 set mctx[0x0E]=1 by design - this readback is the LAST state word)

`mctx[0x0f]` is the mode byte the `0x0065` body[1] carried (`vap_start_fsm_mode=1` ->
the derived HE mode **10**). A state-4 readback that does **not** land aborts the sequence
`-EIO` **before** the `0x0242` (that is the fail-closed path, not a crash):

    cfg80211: vap_state_syn4 REFUSED (-EIO): mctx[0x0E] is not 4 after 300 ms ...
    cfg80211: vap_state_syn4 post: mctx[0x0e]=... mctx[0x0f]=... after 300 ms (state 4 did NOT land at mctx+0x0E)

**5. the `0x0242` band start (diagnostic on this rung - see below):**

    cfg80211: band_start post: module=0 bandobject=nonzero state[1]=<..> state[4]=<..> ... (<guard verdict>)

**Expected interplay:** the firmware's `0x0242` pre-start resolver CA `0x4AE7C` is decoded
to require `mctx[0x0E] in {1,2,3}`; the state-4 sync leaves `4`, so this line may read
`state[4]=0xFF` (the resolver's refusal). **That is expected on the state-4 rung, not a
driver failure**: the vendor does not send `0x0242` at all - the state-4 branch runs its own
per-VAP start + band start (CA `0x971D8`/`0xB1E60`), which is exactly the mechanism this
rung asks for. Record the line; do not treat it as STOP.

**6. the H1 markers (the same boot):** the beacon, the role-0 admission record readback
(`+4..5 = 0x0009`), the set_mac/set_mac_twice lines, and - the PASS lines - the delivered
`g1 id13` auth:

    hi5622: rx_parse g1 id13 frame total=... frame_len=... ch=0 chan_known=0 chan_check=0 freq=0 rssi=... route=... class=... fc=0x00b0 type=0 subtype=0x0b seq=0x... addr1=... addr2=... addr3=...

    hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b ...

and hostapd's:

    wlan0: STA <mac> IEEE 802.11: authenticated

## H7 - the independent readbacks (BAR0, read-only)

```
# u8[mctx+0x0E] (state) and u8[mctx+0x0F] (mode): one u32 at mctx+0x0C
bar0read4 0x407D1764
    # mctx = CA 0x00119758 -> host phys 0x407D1758 (the two-cycle PROBE-PACK geometry).
    # For PASS: (val >> 16) & 0xff == 0x04 (the state-4 store);
    #           (val >> 24) & 0xff == the mode byte (0x0A = HE 10 on the H1 line)
bar0read4 0x407D1C10        # G1 u32[mctx+0x4B8] (the band object) - nonzero
bar0read4 0x407D1C08        # G2 u32[mctx+0x4B0] (the per-link)    - nonzero

# the RX counters on the client auth (the H1 harness for the arrived-frame datum)
bar0read4 0x4082D8B0        # byte0 = producer, byte1 = descriptor; H1 baseline 0x00330B11
bar0read4 0x4082D8A8        # the other-source counter (+0xCC8), optional context
```

A different geometry (the driver's own lines print the live `mctx=0x...`) means the boot
moved: use the `mctx` from the `vap_start_g0 pre:` line and redo the arithmetic
(`mctx + 0x0C`, `+0x4B0`, `+0x4B8`).

The role-0 admission record (the H1 datum, **must stay role 0**): the H1 probe pack's
`perlink` row `+4..5 = 0x0009` + the MAC, and `0x4082CBF0` byte 1 = `0x00` after the start
(the H1 fire's readback).

## H8 - PASS / FAIL and the decision table

**PASS (all parts):**
1. the plan line is the **15-step** plan with `vap_state_syn4` between `vap_start_g0` and
   `band_start`;
2. `mctx[0x0E] = 4` (the driver line **and** `bar0read4 0x407D1764` agree);
3. the beacon is on air and the role-0 record is present (`+4..5 = 0x0009`);
4. **the client's unicast AUTH arrives** - a `g1 id13` line with `subtype=0x0b` **and** the
   `cfg80211_rx_mgmt` delivery line, with the RX producer/descriptor dwords moved from the
   pre-auth baseline (`0x4082D8B0`);
5. hostapd reports the station **`authenticated`**;
6. page golden `0x86807FEF`, state 1, mask 0, no exception.

| outcome | meaning | next |
| --- | --- | --- |
| (2)+(4)+(5) | **PASS - the ordering was the decisive vendor gate; the state-4 per-VAP start is the per-VAP RX enable.** | make `state4_post_start=1` the released default; retire the role-1/record-role route and the PD firmware patches; fold the H1 line + the knob into the next module |
| the state-4 readback fails (`mctx[0x0E] != 4`) | the `0x0073` worker did not consume the post-start frame (queue/worker state, or the create type) | record the full pack (`vap_start_g0 pre/post`, `vap_state_syn4`, `band_start` lines) and power-cycle; next = the CA `0x84920` branch decode for the create type; **do not retry in the boot** |
| `mctx[0x0E]=4` but the auth still drops (counters do not move) | the state byte landed but the state-4 branch did not open the RX admission on this create type | rung 2: the same line with **`band_start=0`** (pure vendor parity - the stock sends no `0x0242`; isolates the state-4 path from the resolver interplay); then the create-type/`0x3E9` decode |
| the beacon is absent this boot | the state-4 sync's `0x0242` interaction (H6.5) or the H1 variance | record `band_start post:` `state[4]`; rung 2 (`band_start=0`) decides whether the state-4 path restores the arm; do not call it a failed artifact |
| `rx_parse ... refused reason=...` for the auth | the frame arrived but the parser refused it | the H1 recipe's refusal table applies unchanged (with `rx_chan_check=0` a `bad-channel` should not appear) |

**FAIL/stop:** any firmware exception, page/mask change, an H2D `frame post` timeout, or a
refused load -> record dmesg + counters, power-cycle. Do not retry in the same boot.

## H9 - the controls (separate boots, one load each)

1. **The byte-identical control (worth one boot):** the same artifact with
   **`state4_post_start=0`** (every other knob as H2). This is the accepted H1 line
   byte-for-byte from the module side (the plan line is the 14-step one; no body-{4}
   frame). It proves the artifact's default path on the same build and gives the A/B pair:
   H1 control vs H1 + the state-4 step.
2. **Rung 2 (isolation):** the same line with `band_start=0` (keep `state4_post_start=1`).
   The vendor's AP start sends no `0x0242`; this isolates the state-4 per-VAP start from
   the resolver interplay. Fire it when H8's table says the primary rung's `0x0242` may have
   been skipped and the beacon/auth answer is ambiguous.

## H10 - rollback / abort

* Rollback = re-deploy the last accepted H1 module
  (`/home/shibbityshwab/rxchanfix/artifacts/hi5622_wifi.rxchanfix.ko`, sha `641518c5...`,
  82 params) and power-cycle. The firmware is unchanged by this rung, so no other rollback
  is needed. No flash.
* ABORT (power-cycle, no further writes): page not `golden:1`; `mask != 0`; an H2D lane
  timeout; the H2D status `refused != 0`; the `vap_state_syn4` fail-closed `-EIO`; the AP
  not AP-ENABLED; any firmware exception. Never write CA `0x400392F0`; never read the RC
  misc window; never `rmmod`.
* What to capture for the report: the full dmesg (H6), `$D/boot`/`$D/status`,
  `0x407D1764` + `0x407D1C10`/`0x407D1C08`, `0x4082D8B0`/`0x4082D8A8` before/after,
  `/root/authrx-post.txt`, the hostapd log, the observer scan, and the role-0 record
  readback.
