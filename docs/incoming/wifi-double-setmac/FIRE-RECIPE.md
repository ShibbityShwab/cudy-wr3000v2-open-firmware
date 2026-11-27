# FIRE-RECIPE - the HOST-MESSAGE BOTH-BRANCH fire: key-0x0000 set_mac twice, host mode-byte poke between them, PD4 firmware unchanged

**Lane:** `wifi-double-setmac`, 2026-11-30 (repo-ledger clock). **This lane
never fires.** The Lead fires with the resident bench procedure: bench link
PASS, recovery card READY, a human at the bench, UART capture read-only.
**One rung per fresh power-cycled boot; one load per boot; never `rmmod`.**

**What is under test:** with the create body byte 6 = 0 (the beaconing
configuration), can the driver post the key-0x0000 `set_mac` **twice** - the
first call writing the SMAC chain-A per-chain MAC words (the branch every
beaconing boot ran), a **host firmware-RAM write of the create-mode byte
`u8[mctx+0x3E9] = 2` between the two posts**, the second call writing the
12-byte unicast admission record - and then **restore the mode byte to 0**, so
the same boot has the admission record **and** the chain-A words **and** the
body6=0 mode, with the **PD4 (PD13R) firmware unchanged**? This is the route
the ledger's 2026-11-29 13:45 entry names after PD13/14/15/16 all failed
[V\*]. The module is the D1 module + the `set_mac_twice` delta
([REPORT.md](REPORT.md), [TABLES.md](TABLES.md)).

## 0. Pins (the host-side gate - STOP if any differs)

| item | value |
| --- | --- |
| **module** | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` **423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`** |
| params | **80** = the D1 79 + `set_mac_twice` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B) - **no firmware patch** |
| rollback module | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko` 418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`, 79 params |
| fire line | the F1-closed R1 line with `fw_path=hi_wifi/FIRMWARE.PD13R.bin` + **`vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1`** (H2) |
| pre-AP RAM writes | slot zero `0x407D0AEC = 0` **and** role RMW `0x4082CBF0` byte 1 = 1 (H3b) |
| PASS | the beacon on air + the second post's readback (`gate3e9=2`) + the admission row (`+4..5 = 0x000B`, MAC) + the chain-A words (`0x403FA0EC/F0 = 0x00000200/0x68693501`) + the client auth (`0x0b`, hostapd `authenticated`) |

Deploy the module over the usual path (`/lib/modules/6.18.60/hi5622_wifi.ko`)
and the firmware as `/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin`; verify the
shas **on the box** before the load. A refused/absent artifact is STOP - do
not rebuild at the bench.

## H0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                      # PASS
tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
sha256sum /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko
    # expect f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b
stat -c %s /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko   # 423896
modinfo /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko | grep -c '^parm:'   # 80
sha256sum /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin
    # expect cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1
tools/fire-preflight.sh                  # PASS; this fire's RAM-only delivery plan
.provision-venv/bin/python opensource/docs/incoming/wifi-double-setmac/tools/kat-doublemac.py
    # expect 53/53 PASS
```

STOP if any pin differs. The fire is RAM-only (module load + two RAM writes);
**no flash, no NAND slot write**; the recovery card is armed because the bench
rules require it, not because the fire changes persistent state.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push and verify:

```
tools/rscp.sh /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko \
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
    # expect f2d277e9...326b (module) and cfe24bfb...037b1 (firmware)
```

If `/proc/modules` already lists `hi5622_wifi`, **power-cycle** - never
`rmmod`.

## H2 - the load line (the F1-closed R1 line; only `fw_path` + the three knobs differ)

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
    vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1
```

The changed/added knobs vs the F1-closed R1 line: `fw_path=hi_wifi/FIRMWARE.PD13R.bin`
(PD4), and the three D1/lane knobs `vap_add_body6=0 vap_wait_valid=0
set_mac_twice=1`. Every other knob is the passed R1 set. Do **not** set
`vap_wait_valid=1` (its pre-set_mac gate expects `gate3e9 == 2`, which this
route keeps 0 by design: it would time out and add 500 ms) and do **not** set
`vap_add_body6=2` (the driver refuses the combination).

Knob readback (must be these values):

```
for p in vap_add_body6 vap_wait_valid set_mac_twice vap_set_mac \
         ctx_create_band chan_tx_cali mgmt_filter rx_parse; do
    printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
    # 0 0 1 1 1 1 1 2
```

## H3 - the golden boot ladder (unchanged), the golden gate, then the two RAM writes

Run the **proven boot ladder on endpoint `0000` ONLY** exactly as the
F1-closed fire ([../wifi-fw-admit/FIRE-RECIPE.md](../wifi-fw-admit/FIRE-RECIPE.md)
H3, inherited from `../wifi-mgmt-carrier/FIRE-RECIPE.md` H1): prepare / upload
/ verify / seed / hcc_arm / hcc_loop / release **0x5A5A only**. No command in
it changes for this fire. Then the golden gate:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
ls /sys/class/ieee80211/                   # exactly phy0
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                      # page 0x86807FEF / state 1 / mask 0 (golden)
```

STOP if the page/state/mask is not golden, any gate refused, or the load line's
second frame budget is not 64.

**H3b - the two pre-AP RAM writes (after the golden gate, BEFORE the AP plan).**
Both are RAM-only and power-cycle-reversible; the addresses are the
firmware-RAM window (`host phys = 0x40000000 + 0x6B8000 + CA`).

```
bar0write4 0x407D0AEC 0x00000000           # W-PD12C slot zero (PD4 has no durable write)
bar0read4  0x407D0AEC                      # MUST read 0x00000000

bar0read4  0x40816408                      # published per-link pointer (expect 0x00174BF0)
bar0read4  0x4082CBF0                      # V = the per-link word; byte 1 is the role
V=$(bar0read4 0x4082CBF0)
bar0write4 0x4082CBF0 $(( (V & ~0xFF00) | 0x0100 ))   # RMW: byte 1 = 1 (AP role)
bar0read4  0x4082CBF0                      # byte 1 (bits 8-15) MUST be 0x01
bar0read4  0x40816408                      # still 0x00174BF0 (the role write must not touch it)
```

Do **not** write `0x40816408` / `0x40816409` (the Lead's earlier
`0x40816409` note is the published-word slot, not the role: writing it
corrupts the per-link bind pointer) [V\*: ROLE-FIX H14]. If
`0x40816408` is not `0x00174BF0`, the boot's published per-link differs from
the bench geometry: **stop** (the role address would be wrong).
If `bar0read4` prints decimal, the shell arithmetic still works; if it prints
`0x...`, bash `$(( ))` accepts it.

## H4 - the guard AP (one hostapd, ch6, open) and the host scan

```
sh /root/apstart-guard.sh start
grep -E 'AP-ENABLED|beacon|Unable' /var/log/hostapd-ap.log
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
dmesg | tail -80           # the H6 contract lines
```

The guard does the sanctioned whole start: wpad stop, `wlan0` recreate type
`__ap`, the **C2 pair type 1 AFTER the interface add**, then ONE hostapd
(`/etc/hi5622/hostapd-open-ax.conf`, ch6, `cudy-ap-test-he`, open, beacon_int
100, dtim 2). It refuses to retry a wedged start.

Then the **host observer scan** (the PASS datum - run it before the client
traffic):

```
iw dev <OBS> scan freq 2437 2>/dev/null | grep -A2 cudy-ap-test-he    # expect 1 BSS
    # BSSID MUST be 02:00:68:69:35:01
```

A different BSSID means the VAP identity post did not land -> STOP (not a
datum for this route). A missing SSID is the beacon datum (see the matrix);
scan twice if the first scan starts before the AP is enabled.

## H5 - the client auth stimulus (one station, MAC recorded)

One dedicated station on the open test SSID only (a scan alone only sends a
probe request - it does not exercise the unicast auth):

```
nmcli device wifi connect cudy-ap-test-he
# or: iw dev <CLIENT> connect cudy-ap-test-he 2437
```

Then the read-only probe packs:

```
sh /root/authrx-probe.sh post 2>&1 | tee /tmp/authrx-post.txt
```

The auth frames are the client's unicast subtype `0x0b`; the box-side
delivery datum is `rx_parse ... subtype 0x0b` (or `mgmt delivered ... 0x0b`)
and hostapd's `IEEE 802.11: authenticated`.

## H6 - THE PASS READOUT (in this order; one fresh boot)

**1. Safety first.** Page `0x86807FEF` / state 1 / mask 0 / slot 0 / no
`vector_capture`; any anomaly -> power-cycle, record, no retry in the boot.

**2. The dmesg contract** (`dmesg | grep -E "start_ap beacon_static=1 plan|vap_add post:|frame post 'vap_set_mac|vap_set_mac:|vap_set_mac post:|set_mac_twice|admission set_mac_twice-post2|AP-ENABLED|mgmt RX filter"`), in order:

1. the plan line (`14 steps`, includes `vap_add vap_set_mac ...`);
2. `frame post 'vap_add'` + `cfg80211: vap_add post: ... ctx=0x...` (the live
   mctx; historically `0x00119758`) and `bandobject=`/`published=`;
3. `frame post 'vap_set_mac'` + `cfg80211: vap_set_mac: posted g0 id1 key
   0x0000 body 02:00:68:69:35:01`;
4. **`cfg80211: vap_set_mac post: ... gate3e9=0 ... (match)`** (the first
   call: the body6=0 configuration);
5. **`cfg80211: set_mac_twice: first set_mac chain-A OBSERVED ... (band0
   +0xEC=0x00000200 +0xF0=0x68693501, expected 0x00000200/0x68693501) -
   mctx=0x... gate3e9=0`** - the beacon-side identity path ran;
6. **`cfg80211: set_mac_twice: mode byte write u8[mctx+0x3e9]=2 (u32 word
   ... -> readback ... gate3e9=2; the byte u8[mctx+0x3e9] is host phys
   0x... )`** - the poke + readback (the byte phys is `0x407D1B41` for the
   historical mctx; use the printed value if the mctx differs);
7. `frame post 'vap_set_mac_2'` + **`cfg80211: set_mac_twice: posted g0 id1
   key 0x0000 a SECOND time ... gate3e9=2 ... out[0]=0x00000000`**;
8. **`cfg80211: admission set_mac_twice-post2: bitmap=0x... rows_nonzero=1
   first_slot=0 row=.../0200000B/68693501`** - the record, role 1
   (`+4..5 = 0x000B`), MAC `00 02 01 35 69 68` at `+6..11`;
9. **`cfg80211: set_mac_twice post2: ... gate3e9=2 ...`** (the second
   worker's readback);
10. **`cfg80211: set_mac_twice: create-mode byte restored to gate3e9=0 ...
    record=PRESENT`** - the body6=0 mode is back for the later steps;
11. the rest of the plan (`vap_set_mode` / `vap_state_syn` / ... / `AP-ENABLED`
    + the mgmt RX filter line).

**3. The beacon (the decisive air datum).** The host observer scan sees
`cudy-ap-test-he` with BSSID `02:00:68:69:35:01` (see H4). Record the count.

**4. The box-side readbacks** (read immediately after `AP-ENABLED`; the record
table can be re-read after the plan, the chain-A words are the early dmesg
datum):

```
bar0read4 0x4023F260          # row slot0 word0 (0 before the plan; the list next ptr after)
bar0read4 0x4023F264          # +4..7: expect 0x0200000B (role 1 + marker; low half 0x000B)
bar0read4 0x4023F268          # +8..11: expect 0x68693501 (MAC 00 02 01 35 69 68)
bar0read4 0x40865A40          # allocator bitmap: bit 0 set for slot 0
bar0read4 0x403FA0EC          # band0 chain-A +0xEC: expect 0x00000200
bar0read4 0x403FA0F0          # band0 chain-A +0xF0: expect 0x68693501   <-- the key word
bar0read4 0x403FA0F4          # +0xF4: secondary (has read 0 before; not a failure)
bar0read1 0x407D1B41          # mode byte after the plan: expect 0 (restored)
bar0read4 0x4082CBF0          # role word: byte 1 = 1
bar0read4 0x40816408          # published per-link: 0x00174BF0 (unchanged)
```

**5. The auth door.** The client's auth is delivered: `subtype 0x0b` in the
box dmesg (rx_parse / mgmt delivery) and/or hostapd `IEEE 802.11:
authenticated` in `/var/log/hostapd-ap.log`. On the PD4 firmware with the
record + role + chain-A all present this is the Case-C door.

**PASS (this fire, one fresh boot, in this order):** (i) the dmesg contract
lines 1-11 above - in particular line 4 `gate3e9=0`, line 5 chain-A
`+0xEC/F0 = 0x00000200/0x68693501`, line 6 `gate3e9=2` write readback, line 8
record `+4..5 = 0x000B` + MAC, line 10 restore to 0 `record=PRESENT`; (ii) the
beacon on air (scan, BSSID `02:00:68:69:35:01`); (iii) the box-side R5/R6/R7/R8
readbacks agree; (iv) the client auth subtype `0x0b` + hostapd
`authenticated`; (v) golden page/state/mask and slot 0 throughout.

## H7 - decision matrix (one row per fresh boot; never relax a gate in a boot)

| observation | verdict | next |
| --- | --- | --- |
| record `+4..5=0x000B` + MAC + chain-A `+0xF0=0x68693501` + **beacon on air** + auth `0x0b`/authenticated | **THE HOST-MESSAGE ROUTE IS CLOSED** - admission and beacon coexist with the PD4 firmware, no firmware patch | rotate the same rung on 2 more fresh boots; then hand the association/delivery rung the PASS |
| record + chain-A + restored 0, **beacon absent** (reproduce on a second fresh boot) | the record apply (`0xF4744`) or the poke window is the suppressor; the chain-A is exonerated (it ran on every beaconing boot [V\*]) | the single-variable control is the same module with **`set_mac_twice=0`** (chain-A + body6=0, no record): if that boot beacons, the record/poke is the suppressor and the next split is the record apply |
| record + chain-A + beacon, auth still dropped | the admission+identity doors are open; the Case-C residual is the MAC RX class/route | record the subtype/counter readout; hand it to the RX line (class word `0x403B82CC`, chain controls `0x403FA0E8`/`0xFC`) |
| `chain-A NOT OBSERVED` (line 5), record present, no beacon | the first call did not run the chain-A branch (timing/worker) | record verbatim; do not re-post; next = the first-post completion (the 200 ms wait) and the worker dispatch |
| write readback is not 2 / second post refused | the poke did not land (mctx/phys/window) | record mctx + printed phys + readback; power-cycle; do not hand-write and retry in the boot |
| record absent (`rows_nonzero=0`) but the second post went out | the record branch did not apply (allocator/apply) | record the bitmap and the second-worker line; next = the `0xF4744`/allocator probe, not another post |
| `vap_add REFUSED` / H2D lane closed (`-16`) / AP plan aborted | an earlier post timed out; the lane is closed for this boot | power-cycle; record; no retry in the boot |
| beacon absent with every readback right, `set_mac_twice=0` control also absent | the physical beacon lottery [V\*: the ledger's 12:50/13:10 entries] | rotate on a fresh boot; do not attribute it to this delta |
| any mask/exception/page anomaly | not a rung datum | power-cycle; record; capture the exception record read-only |

## H8 - rollback (RAM-only; no flash, no recovery cycle)

Power-cycle. The module push is file-only; to restore the D1 line, re-push
`/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko`
(`0cbc9e57...`, 79 params) and load the **same R1 line without the
`set_mac_twice` knob** (the D1 module does not know it - `insmod` would fail
with "unknown parameter"). `vap_add_body6=0 vap_wait_valid=0` are its
defaults. The firmware is unchanged (`FIRMWARE.PD13R.bin` = PD4); the slot and
role RAM writes vanish on the power cycle.

## H9 - abort rules (inherited + new)

1. One rung per fresh power-cycled boot; one load per boot; never `rmmod`;
   never re-post a consumed frame; never post the key-0x0000 frame a **third**
   time.
2. Never write CA `0x400392F0`; never read the RC misc window
   `0x10161000..0x1016ffff`; never touch endpoint `0001:00:00.0`; never write
   `0x40816408`/`0x40816409`.
3. Never set `vap_add_body6=2` with `set_mac_twice=1`: the driver refuses the
   combination before any frame (the first frame would already take the record
   branch). Never set `vap_wait_valid=1` on this route (it expects
   `gate3e9=2` before the first frame and would time out by design).
4. If the second post is refused or the write readback fails, the AP start
   aborts: **power-cycle**, record the lines, no retry in the boot (the mode
   byte is left at 2 by the refusal path only if even the best-effort restore
   failed; a power cycle is the reset).
5. A page/state/mask anomaly -> power-cycle; never relax a gate in a boot.
6. The only device writes of the delta are the two u32 firmware-RAM RMWs
   (host phys `0x407D1B40` / byte `0x407D1B41` for the historical mctx); if the
   dmesg mctx differs, the printed host phys is the address - **never**
   hand-compute a different one.

## H10 - what the Lead captures

* the full dmesg around the AP start (verbatim): the plan line, every
  `frame post`/`vap_add`/`vap_set_mac`/`set_mac_twice`/`admission` line, the
  mgmt filter line, `AP-ENABLED`;
* the host observer scan output (SSID + BSSID + count) - run it twice if the
  first starts before the AP is enabled;
* the box-side readbacks of H6.4 (`0x4023F260/4/8`, `0x40865A40`,
  `0x403FA0EC/F0/F4`, `0x407D1B41`, `0x4082CBF0`, `0x40816408`);
* the client auth stimulus output, `authrx-probe.sh post`, hostapd's
  `authenticated` line, and the RX subtype list;
* page/state/mask before and after; slot 0; the UART capture
  (read-only, absolute path); on any failure the handshake page/mask and the
  loaded-module identity.

Evidence goes under `build/evidence-bench-gates/<date>-doublemac/`
(gitignored); the lane's `evidence/` gets the analysis copy. `/tmp` is not
evidence.
