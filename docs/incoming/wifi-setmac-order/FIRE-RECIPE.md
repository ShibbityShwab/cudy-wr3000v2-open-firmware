# FIRE-RECIPE - the post-bind set_mac: let the firmware write the 2.4 unicast-admission record

**Lane:** `wifi-setmac-order`, host-only build lane, 2026-11-28 (repo ledger clock). **This
lane builds; it does not fire.** The Lead fires. Inherit **every** non-negotiable from the
H1 fire line (`../wifi-vendor-order/FIRE-RECIPE.md`), the R5 5G fire
(`../wifi-two-cycle/FIRE-RECIPE.md`) and `AGENTS.md`: bench link PASS by MAC
`00:e0:4c:68:02:14`, recovery door READY (`tools/recovery-card.sh`, human present, TFTP
armed), UART capture **read-only** to an absolute path, no typing into the tty, never write
CA `0x400392F0`, never read the RC misc window `0x10161000..0x1016FFFF`, never `rmmod`
after the CPU release, one fresh power-cycled boot per rung, no blind flash, `STATUS.md`
names the delivery plan.

## 0. What is under test and the single question

**Question:** with the fired H1 beaconing 2.4 configuration, does the **firmware's own**
unicast-admission writer run - i.e. does the key-0x0000 set_mac worker's `==2` branch call
CA `0xF4744` because the driver now posts that frame **after** the `bind_cycle` opened
`u32[mctx+0x4B0]` - and does the client's unicast AUTH then arrive and authenticate?

**Why it did not before:** the fired `wifi-two-cycle` ladder posts the key-0x0000 frame at
plan step 2; the `bind_cycle` step (which stores `u32[mctx+0x4B0]`) runs at step 12. The
firmware's CA `0xF4744` call is gated on `u32[mctx+0x4B0] != 0` (`wifi-class-route` REPORT
§3.1), so the record branch could never reach the writer. All admission rows seen so far
came from host-side machinery; this rung gives the firmware an open gate.

**The one new knob:** `set_mac_post_bind=1` (default 0 = the two-cycle artifact exactly).

## 1. Pins (STOP if any differs)

| item | value |
| --- | --- |
| **module (this fire)** | `/home/shibbityshwab/setmacorder/artifacts/hi5622_wifi.setmacorder.ko` |
| **sha256** | **`6f57531ee43d1f3fd7e4ea2914f541574b341b6bc0c3eb396bc89b973830d966`** |
| size | **447,728 B** |
| params | **85** (84-param `320cba6c` wifi-two-cycle + `set_mac_post_bind`) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` (depends `cfg80211`) |
| firmware | **unchanged** - the PD4/PD13R research image, 928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| base line | the `wifi-vendor-order` V1 **H1 line** (the beaconing 2.4 config) + the rung deltas below |
| deploy | `rscp.sh` to `/lib/modules/6.18.60/hi5622_wifi.ko`; verify the sha **on the box** before the load |
| rollback | power-cycle (RAM-only module; no flash, no firmware patch in this fire) |

Full pins/proofs: [evidence/07-pins.txt](evidence/07-pins.txt) (**pin: ALL GATES PASS**);
artifact note: [TABLES T1](TABLES.md); the tracked patch reproduces the slim sha
byte-identically ([evidence/08-reproduce.txt](evidence/08-reproduce.txt)).

### The H1 line and the rung deltas (exactly three parameters differ)

The H1 line (`../wifi-vendor-order/FIRE-RECIPE.md` V1, the boot where the role-0 record and
the beacon coexisted) has `set_mac_twice=1 role_temp_write=0 ... vap_add_body6=0
vap_wait_valid=1`. This fire keeps **everything** of it except:

| knob | H1 | this fire | why |
| --- | --- | --- | --- |
| `set_mac_twice` | `1` | **`0`** | the rung replaces the early host double-post (one record writer per boot; the module REFUSES `set_mac_twice=1` together with `set_mac_post_bind=1`) |
| `vap_two_cycle` | absent/0 | **`1`** | the `bind_cycle` step that opens `u32[mctx+0x4B0]` is the two-cycle rung |
| `set_mac_post_bind` | absent/0 | **`1`** | **the rung** |
| `vap_order_fix` | absent/0 | `0` (explicit) | `vap_two_cycle=1` forces it to 0 anyway (logged); written out for the readback loop |

Everything else - `beacon_static=1 vap_set_mac=1 vap_add_body6=0 vap_wait_valid=1
ctx_create_band=1 band5g=1 vap5g=1 mgmt_tx=1 mgmt_filter=1 rx_parse=2 mgmt_rx=0
allow_frames=64 h2d_send_budget=10 ...` - is the H1 line unchanged.

## R0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                    # PASS, the USB-Ethernet by MAC
tools/recovery-card.sh                 # READY (human present, TFTP armed)
tools/uart-capture.sh <absolute path>  # BEFORE the boot, read-only
tools/check-init-shadow.sh             # PASS
tools/fire-preflight.sh                # PASS; STATUS.md names the RAM-only delivery plan
sha256sum /home/shibbityshwab/setmacorder/artifacts/hi5622_wifi.setmacorder.ko
    # expect 6f57531ee43d1f3fd7e4ea2914f541574b341b6bc0c3eb396bc89b973830d966
stat -c %s /home/shibbityshwab/setmacorder/artifacts/hi5622_wifi.setmacorder.ko   # 447728
modinfo -p /home/shibbityshwab/setmacorder/artifacts/hi5622_wifi.setmacorder.ko | grep -c .   # 85
modinfo -p ... | grep '^set_mac_post_bind:'
```

Firmware: the box must carry the PD4/PD13R bytes. The H1 line loads
`fw_path=hi_wifi/FIRMWARE.PD4.bin`; verify **on the box**
`sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD4.bin` = `cfe24bfb…` (the box's
`FIRMWARE.PD13R.bin` is the same 928,920-byte image - if only that name is resident, use it
in `fw_path`; never mix images). A mismatch is STOP.

## R1 - fresh power cycle, deploy, ONE load (no retry)

If `/proc/modules` already lists `hi5622_wifi`, **power-cycle** - never `rmmod`. Then:

```
tools/rscp.sh /home/shibbityshwab/setmacorder/artifacts/hi5622_wifi.setmacorder.ko \
    root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
ssh root@192.168.1.1 'sha256sum /lib/modules/6.18.60/hi5622_wifi.ko'
    # 6f57531ee43d1f3fd7e4ea2914f541574b341b6bc0c3eb396bc89b973830d966
```

**The load line** (the H1 line with the three deltas of section 1; ONE load):

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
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
set_mac_twice=0 role_temp_write=0 vap_order_fix=0 vap_two_cycle=1 \
set_mac_post_bind=1
```

Verify the knobs (STOP if any value differs):

```
for p in set_mac_post_bind vap_two_cycle vap_order_fix vap_set_mac set_mac_twice \
         vap_add_body6 vap_wait_valid ctx_create_band band5g vap5g beacon_static \
         vap_start_g0 rx_parse mgmt_tx mgmt_filter allow_frames; do
    printf '%s=' "$p"; cat /sys/module/hi5622_wifi/parameters/$p; echo
done
# 1 1 0 1 0 0 1 1 1 1 1 1 2 1 1 64
```

Then the inherited H1 boot ladder on endpoint `0000` ONLY (the module does
prepare/upload/verify/seed/hcc_arm/hcc_loop/release itself; release **0x5A5A only**), the
interface add **before** the C2 pair, and the C2 pair with **TYPE 1**:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
iw reg set US
iw phy phy0 interface add wlan0 type __ap
D=/sys/bus/pci/devices/0000:00:00.0
echo 1 > $D/h2d_ctx_create              # TYPE 1 (not 3)
echo 1 > $D/h2d_txq_sync72
cat $D/h2d_status                       # phase=ACTIVE ok=2 timeout=0 refused=0
cat $D/boot $D/status                   # page 0x86807FEF / state 1 / mask 0 (golden)
```

Then the guard AP exactly as the H1 fire (`tools/apstart-guard.sh`: wpad stopped, wlan0
recreated, C2, ONE hostapd, refuse retry): SSID `cudy-ap-test-he`, BSSID
`02:00:68:69:35:01`, **channel 6**, open. Write **no** register other than the inherited
slot-zero write (`bar0write4 0x407D0AEC 0`).

## R2 - the rung (the expected dmesg, in order)

```
# 1. the two banners (the second is the new one)
cfg80211: start_ap: vap_two_cycle=1 - original create-first order + the key-0x0064 bind cycle after the band publish and immediately before the 0x0065
cfg80211: start_ap: set_mac_post_bind=1 - the key-0x0000 set_mac is re-posted AFTER the bind_cycle (u32[mctx+0x4B0]!=0), with a temporary u8[mctx+0x3E9]=2, so the firmware's own CA 0xF4744 unicast-admission writer runs; the mode byte is restored to 0 before the 0x0065

# 2. the plan now names the new step, immediately after bind_cycle and before the 0x0065
cfg80211: start_ap beacon_static=1 plan (16 steps): vap_add vap_set_mac vap_set_mode vap_state_syn desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval bind_cycle vap_set_mac_bind vap_start_g0 band_start ap_vap_start

# 3. the PRE-BIND control datum (vap_wait_valid=1 is expected to TIMEOUT on this line:
#    with vap_add_body6=0 the create-mode byte is 0 by construction; perlink=0 is THE defect)
cfg80211: vap_wait_valid: create-continuation gate TIMEOUT after 500 ms (mctx=0x00119758 vap=0x........ perlink=0x00000000 gate3e9=0; need vap!=0 && perlink!=0 && gate3e9==2)
frame post 'vap_add' ... consumed
frame post 'vap_set_mac' ... consumed            <- the early identity frame (mode 0 = chain-A)
cfg80211: vap_set_mac post: ... gate3e9=0 ...    <- chain-A branch on the identity post
frame post 'vap_set_mode' / 'vap_state_syn' ... consumed
frame post 'desc_table' / 'dfs_mode' / 'ap_chan' ... consumed
cfg80211: 5GHz channel activation: ...            (legacy label; reports the band-0 channel context on this line)
frame post 'ap_ssid' / 'ap_cfg' / 'bcn_interval' ... consumed

# 4. the bind cycle: it must OPEN the gate this rung consumes (COMPLETED = the create's own
#    bind was skipped this boot; "no-op" = the create already bound - both are usable)
cfg80211: bind_cycle pre: module=0 band=0 mctx=0x00119758 b4b8=0x00000000 b4b0=0x00000000 bandobj=0x0015ca08 published=0x........ count=0 entry0=0 (b4b8 host phys 0x407d1c10, b4b0 0x407d1c08; waited N ms) - the key-0x0064 bind was SKIPPED ...
cfg80211: bind_cycle: COMPLETED the key-0x0064 conditional bind - readback b4b8=0x0015ca08 b4b0=0x........ bandobj=0x0015ca08 published=0x........ count=1 entry0=0 (host phys b4b8=0x407d1c10 b4b0=0x407d1c08; the 0x0065 worker's G1 CA 0x463D4 / G2 CA 0x46450 are open) - ...

# 5. THE NEW STEP - the gate values are read and asserted (this is the rung's datum)
cfg80211: set_mac_post_bind pre: module=0 band=0 mctx=0x00119758 vap=0x........ mode3e9=0 b4b0=0x........ b4b8=0x0015ca08 published=0x........ bandobj=0x0015ca08 role=0 (b4b0 host phys 0x407d1c08, mode byte host phys 0x407d1b41; plan 16 steps) - gate open (u32[mctx+0x4B0]!=0, u32[mctx+0x4B8]=bandobj) - opening the temporary mode-2 window and posting the key-0x0000 frame on the record branch
cfg80211: set_mac_post_bind: temporary mode window u8[mctx+0x3e9]=2 open (u32 word 0x........ -> readback 0x........; CA 0x00119b40 host phys 0x407d1b40, saved 0) - the CA 0xF4744 record branch is armed
frame post 'vap_set_mac_bind' ... consumed
cfg80211: set_mac_post_bind: posted g0 id1 key 0x0000 body 02:00:68:69:35:01 AFTER the bind_cycle (36 B, field B=0, mode3e9=2, b4b0=0x........!=0) - the worker's record branch must call the firmware writer CA 0xF4744; out[0]=0x........

# 6. THE PASS DATUM - the firmware's own writer filled the PKTRAM admission table
cfg80211: admission set_mac_post_bind: bitmap=0x........ rows_nonzero=1 first_slot=0 row=00000000/02000009/68693501 (expected flags=0x0009 lo=0x0200 hi=0x68693501, role=0; bucket[0x109]=0x01067260 entry=0x01067260) record=PRESENT (the firmware CA 0xF4744 wrote it) row=MATCH link=OK

# 7. the window closes BEFORE the 0x0065 (a failed restore aborts there)
cfg80211: set_mac_post_bind: create-mode byte RESTORED to gate3e9=0 (write rc=0, readback 0x........; CA 0x00119b40 host phys 0x407d1b40) BEFORE the 0x0065; record=PRESENT

# 8. the existing 0x0065 step, now with both bind words live and the mode byte back to 0
cfg80211: vap_start_g0 pre: mctx=0x00119758 ... b4b8=0x0015ca08 ... perlink=0x........ ...
frame post 'vap_start_g0' ... consumed
...

# 9. hostapd AP-ENABLED, the beacon on air (the H1 line's proof)
```

The sysfs one-liner (read-only):

```
cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status | grep -E 'set_mac_post_bind|vap_two_cycle'
# set_mac_post_bind: param=1 (post-bind-record) two_cycle=1 last_rc=0 posts=1 records=1 refusals=0
# vap_two_cycle: param=1 (two-cycle) order=orig last_rc=0 writes=N noops=M refused=0
```

**STOP/refusal forms are designed behaviour:** the AP start aborts BEFORE the 0x0065 on a
`set_mac_post_bind REFUSED` line (`-EIO` gate not open / mode byte not 0|2 / write or
restore not confirmed). Record the pack and power-cycle; do not retry in the boot.

## R3 - the readbacks (read-only, `bar0read`; sample S-0 after the `set_mac_post_bind`
## lines, S-1 after AP-ENABLED, S-2 one beacon interval later)

Conversion (committed lanes): firmware RAM host phys = `0x40000000 + CA + 0x6B8000`; the
PKTRAM table is directly host-readable at the committed addresses below. If the boot's
`mctx` drifts from the canonical 2.4 value `0x00119758`, use the addresses printed by the
driver's own `bind_cycle pre:` / `set_mac_post_bind pre:` lines (they print the host phys).

| # | read | host phys | PASS on the rung |
| --- | --- | ---: | --- |
| **G2** | `u32[mctx+0x4B0]` (the per-link = the CA 0xF4744 gate) | **`0x407D1C08`** | **non-zero and equal to the band-0 publish** (`0x40816408`) - this is the value the rung exists to open |
| G1 | `u32[mctx+0x4B8]` (band object) | **`0x407D1C10`** | **`0x0015CA08`** (band 0) |
| G0 | band-0 publish `u32[bandobj+0x1A00]` | **`0x40816408`** | **non-zero and equal to G2** |
| **M** | `u32[mctx+0x3E8]` mode word (byte 1 = `u8[mctx+0x3E9]`) | **`0x407D1B40`** (byte `0x407D1B41`) | during the window the driver logs `gate3e9=2`; **after the restore the byte reads 0** |
| **A0** | admission pool row +0 (next bucket link) | **`0x4023F260`** | `0x00000000` (only entry, last node) |
| **A1** | admission row +4 (flags + MAC lo) | **`0x4023F264`** | **`0x02000009`** (VALID, band 0, bit3, role 0; MAC lo `0x0200`) - **THE FIRMWARE-WRITTEN RECORD** |
| **A2** | admission row +8 (MAC hi) | **`0x4023F268`** | **`0x68693501`** (group-reverse MAC hi) |
| **B** | hash bucket `[0x109]` head | **`0x4023EE84`** | **`0x4023F260`** (points at the row) |
| BM | slot bitmap | `0x40865A40` | non-zero (the allocator applied) |
| CA-b0 | band-0 chain-A pair (the early set_mac) | `0x403FA0EC` / `0x403FA0F0` | `0x00000200` / `0x68693501` (H1 datum; the identity path stays) |
| role | per-link role byte `u8[perlink+1]` (H1's suppressor byte) | `0x4082CBF0` (byte 1) | **0** (the H1 vendor value; if it reads 1 the H2 window leaked - stop, power-cycle) |

If the admission row is not at slot 0, use `row CA = 0x01067260 + 12*first_slot` (host phys
`0x4023F260 + 12*slot`) from the driver's own line; the bucket read stays `0x4023EE84` for
the bench MAC and must equal that CA.

Then the **client auth** (the PASS' other half):

| # | read | host phys / source | PASS on the rung |
| --- | --- | --- | --- |
| P8 | producer entry counter `+0xCC0` | **`0x4082D8B0`** (u8) | moves after the auth burst |
| P9 | descriptor-stage counter `+0xCC1` | **`0x4082D8B1`** (u8) | moves with P8 |
| RX | `dmesg \| grep 'rx_parse g1 id13'` | dmesg | a frame with **`subtype=0x0b`** (AUTH) decoded and **delivered** (`rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b`) |
| HP | hostapd log | hostapd `-dd` log | **`IEEE 802.11: authenticated`** for the client MAC |

Auth stimulus (H1 fire): the host as the client, forced - `wpa_supplicant`/NM with
`ap_scan=0`, `bssid 02:00:68:69:35:01`, `scan_freq 2437`; or the phone if the host NIC
cannot TX. One station, MAC recorded. If the parse refuses the arrived auth with
`reason=bad-channel`, the `rx_chan_check` path is the known parser gate (compiled default 1
in this tree; the H1 delivery fix) - record it, do not change the rung in the boot.

## PASS

**PASS = the firmware-written admission record** (A1 `0x02000009`, A2 `0x68693501`, A0
`0x4023F260` link `0x4023EE84` = `0x4023F260`, bitmap set, `record=PRESENT row=MATCH
link=OK`, no host write to the table) **AND the client's auth arrives** (`rx_parse`
subtype `0x0b` delivered, P8/P9 moved) **AND hostapd logs `authenticated`** - with G2
non-zero at the set_mac, the mode byte back to 0 before the 0x0065, the 16-step plan
order, and no `0x25E` after the post-bind post.

## R4 - decision table (one rung per fresh boot; never relax a gate in a boot)

| observation | verdict -> next |
| --- | --- |
| record PRESENT + row MATCH + link OK + auth subtype `0x0b` + hostapd `authenticated` | **THE RUNG PASSES**: the firmware's own writer is the admission path and the ordering was the gap -> next rung = association (`sta_ops=1`) |
| record PRESENT + row MATCH + link OK, but the auth never arrives (P8/P9 stay 0, no g1 id13) | the record is not the admission gate -> the `wifi-class-route` **M2** (SMAC hard comparator) verdict; capture P8/P9, the row, the bucket, the class stamp and hostapd; no host poke, close the axis |
| record PRESENT but `row=mismatch` / `link=mismatch` | the firmware wrote a different row/entry (MAC or slot drift) - capture the raw dwords and the driver's expected values; power-cycle; do **not** host-patch the table in this boot |
| `record=ABSENT after the bounded wait` (rows_nonzero=0) | the worker did not take/apply the record branch (post not consumed or the branch differs) - capture the full dmesg incl. `frame post 'vap_set_mac_bind'`, the fw log ring (`0x25E`?) and the mode-window lines; power-cycle; **do NOT re-post in this boot** |
| `set_mac_post_bind REFUSED (-EIO)` (gate not open / mode byte) | the bind state differs from the assertion - the `bind_cycle pre:` line above it says which; control datum, power-cycle |
| `set_mac_post_bind REFUSED` on the restore (`AP start aborts before the 0x0065`) | the mode byte did not return to 0; power-cycle and capture (a persistent 2 is the beacon suppressor) |
| no beacon but the record is PRESENT and the auth is untestable | the known 2.4 beacon variance / emission lottery - capture, power-cycle, re-roll **once** on a fresh boot (the H1 rule); do not attribute it to the record |
| any page/state/mask anomaly, or `dmesg` shows a firmware log id in the `0x4xx/0x8xx` family after the step | not a rung datum - power-cycle, record, no retry in the boot |

## R5 - rollback / abort

* Rollback = **power-cycle**; the module and every RAM write (the mode window) vanish; the
  firmware is untouched (no patch, no flash in this fire). The box's PD4/PD13R copy is
  intact.
* Abort the boot on: a missing `phy0`, an H2D lane closed/timeout, a refused lane with a
  `bar0write` error, a page/state/mask anomaly, or a second `hi5622_wifi` load attempt -
  power-cycle and report. Never `rmmod` after the CPU release.
* Do **not** combine the rung with `set_mac_twice=1`, `vap_add_body6=2`,
  `vap_order_fix=1`, `band5g=0/vap5g=0` or `ctx_create_band=0`: the module refuses the
  mode/double-post combinations before any frame; the others are a different fire.

## R6 - what the Lead captures (verbatim, one fresh boot)

* the full dmesg around the AP start: the two banners, the 16-step plan line, the
  `vap_wait_valid` line, every `frame post`, the `bind_cycle pre:`/`COMPLETED`/`no-op` line,
  **the whole `set_mac_post_bind`/`admission set_mac_post_bind` block**, the `vap_start_g0`
  lines, `AP-ENABLED`;
* the box-side `bar0read` of R3 (S-0/S-1/S-2): `0x407D1C08`, `0x407D1C10`, `0x40816408`,
  `0x407D1BE8` (and the byte `0x407D1B41` after the restore), `0x4023F260/4/8`,
  `0x4023EE84`, `0x40865A40`, `0x403FA0EC/F0`, `0x4082CBF0`, `0x4082D8B0/B1`;
* the host observer scan (SSID + BSSID + count) and the client stimulus output (its MAC),
  hostapd's `authenticated` line, the `rx_parse`/`g1 id13`/`mgmt delivered` subtype list;
* the page/state/mask before and after, the slot-zero readback, the loaded-module sha on the
  box, and the read-only UART capture (absolute path).

Evidence goes under `build/evidence-bench-gates/<date>-setmacorder/` (gitignored); the
lane's `evidence/` gets the analysis copy. `/tmp` is not evidence.
