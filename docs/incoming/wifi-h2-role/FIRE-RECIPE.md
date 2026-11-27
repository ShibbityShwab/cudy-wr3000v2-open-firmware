# FIRE-RECIPE - H2: the temp per-link role byte 1 for the second set_mac, restored to 0 before the AP start/beacon build (PD4 firmware unchanged)

**Lane:** `wifi-h2-role`, 2026-11-30 (repo-ledger clock). **This lane never
fires.** The Lead fires with the resident bench procedure: bench link PASS,
recovery card READY, a human at the bench, UART capture read-only.
**One rung per fresh power-cycled boot; one load per boot; never `rmmod`.**

**What is under test:** can the driver build the **full-role admission record**
(role bits `0x000B` = role 1, the MAC) with the key-0x0000 `set_mac` **while the
per-link role byte `u8[per-link+1]` - the beacon suppressor the beacon build
reads at CA `0xA3B8C` - is 0 again before the AP start**, so the same boot has
the record **and** the 2.4 GHz beacon **and** the client's unicast admission?
The H1 fire proved the split (record role 0x09 + beacon on air; auth still
timed out) [V\*: ledger `2026-11-29 15:40`]; H3 proved a restore **after** the
AP start is too late [V\*: ledger `2026-11-29 15:15`]. **H2** moves the
write/restore window into the existing `set_mac_twice` step of the
wifi-double-setmac module; the firmware stays **PD4 /
`FIRMWARE.PD13R.bin`** - **no firmware patch**.

## 0. Pins (the host-side gate - STOP if any differs)

| item | value |
| --- | --- |
| **module (fire this)** | `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` **427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`** |
| params | **81** = the wifi-double-setmac 80 + `role_temp_write` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (928,920 B) - **no firmware patch** |
| rollback module (H1/D1 line) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` 423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`, 80 params (load with the same line **without** `role_temp_write`; the old module would fail the load with "unknown parameter") |
| **fire line** | the F1-closed R1 line with `fw_path=hi_wifi/FIRMWARE.PD13R.bin` + **`vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 role_temp_write=1`** |
| pre-AP RAM write | **the slot zero ONLY**: `0x407D0AEC = 0` (read back). **NO host role write** - the driver does the role window itself |
| pre-AP read-only checks | `0x4082CBF0` byte 1 **must be 0x00**; `0x40816408` **must be 0x00174BF0** |
| PASS | the beacon on air (host scan `cudy-ap-test-he` / BSSID `02:00:68:69:35:01`) + the admission row `+4..5 = 0x000B` (role 1, MAC `00 02 01 35 69 68`) + the H2 restore line (`byte=0 ... record=PRESENT`) + the box readback `0x4082CBF1 = 0` + the client auth subtype `0x0b` + hostapd `authenticated` |

Deploy the module over the usual path (`/lib/modules/6.18.60/hi5622_wifi.ko`)
and the firmware as `/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin`; verify the
shas **on the box** before the load. A refused/absent artifact is STOP - do
not rebuild at the bench.

## H0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                      # PASS
tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
sha256sum /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko
    # expect d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c
stat -c %s /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko   # 427528
modinfo /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko | grep -c '^parm:'   # 81
sha256sum /home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin
    # expect cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1
tools/fire-preflight.sh                  # PASS; this fire's RAM-only delivery plan
.provision-venv/bin/python opensource/docs/incoming/wifi-h2-role/tools/kat-h2role.py
    # expect PASS (all checks)
```

The fire is RAM-only (module load + one RAM write); **no flash, no NAND slot
write**; the recovery card is armed because the bench rules require it, not
because this fire changes persistent state.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push and verify:

```
tools/rscp.sh /home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko \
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
    # expect d27174c7...f35c (module) and cfe24bfb...037b1 (firmware)
```

If `/proc/modules` already lists `hi5622_wifi`, **power-cycle** - never
`rmmod`.

## H2 - the load line (the F1-closed R1 line + the three doublemac knobs + role_temp_write; only `fw_path` + these knobs differ)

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
    vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 role_temp_write=1
```

**Do not** set `vap_add_body6=2` (the driver refuses it with
`set_mac_twice=1`), **do not** set `vap_wait_valid=1` (its pre-set_mac gate
expects `gate3e9 == 2`, which this route keeps 0 by design), and **do not**
write `0x4082CBF0` from the shell (the driver refuses a nonzero pre-route role
byte; see H3b).

Knob readback (must be these values):

```
for p in vap_add_body6 vap_wait_valid set_mac_twice role_temp_write vap_set_mac \
         ctx_create_band chan_tx_cali mgmt_filter rx_parse; do
    printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
    # 0 0 1 1 1 1 1 1 2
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
                                           #   (the driver refuses a nonzero pre-route role byte;
                                           #    if it is not 0 -> power-cycle, do not fire)
bar0read4  0x40816408                      # published per-link pointer: MUST be 0x00174BF0
```

**Do NOT write `0x4082CBF0` (no host role write).** The old doublemac recipe
wrote byte 1 = 1 here (every role-1 boot lost the beacon); the H1 fire omitted
it and got the beacon back; H2 replaces exactly that host write with the
driver's temporary window. If `0x40816408` is not `0x00174BF0`, the
boot's published per-link differs from the bench geometry: **stop** (the
driver's save/restore address would still be the live per-link, but the bench
geometry would not be the one this lane is pinned to). Never write
`0x40816408`/`0x40816409` (the published-pointer slot, not the role byte).

## H4 - the guard AP (one hostapd, ch6, open) and the host scan

```
sh /root/apstart-guard.sh start
grep -E 'AP-ENABLED|beacon|Unable' /var/log/hostapd-ap.log
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
dmesg | tail -120          # the H6 contract lines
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

## H5 - the client auth stimulus (one station, MAC recorded)

One dedicated station on the open test SSID only (a scan alone only sends a
probe request - it does not exercise the unicast auth):

```
nmcli device wifi connect cudy-ap-test-he
# or: iw dev <CLIENT> connect cudy-ap-test-he 2437
```

Then the read-only probe packs:

```
sh /root/authrx-probe.sh post 2>&1 | tee /root/authrx-post.txt
```

The auth frames are the client's unicast subtype `0x0b`; the box-side delivery
datum is `rx_parse ... subtype 0x0b` (or `mgmt delivered ... 0x0b`) and
hostapd's `IEEE 802.11: authenticated`.

## H6 - THE PASS READOUT (in this order; one fresh boot)

**1. Safety first.** Page `0x86807FEF` / state 1 / mask 0 / slot 0 / no
`vector_capture`; any anomaly -> power-cycle, record, no retry in the boot.

**2. The dmesg contract** (`dmesg | grep -E "start_ap beacon_static=1 plan|vap_add post:|frame post 'vap_set_mac|vap_set_mac:|vap_set_mac post:|set_mac_twice|role_temp_write|admission set_mac_twice-post2|AP-ENABLED|mgmt RX filter"`), in this order (full table: [TABLES.md](TABLES.md) T3):

1. the plan line (`14 steps`, includes `vap_add vap_set_mac ...`);
2. `frame post 'vap_add'` + `cfg80211: vap_add post: ... ctx=0x... perlink=0x00174bf0 ... published=0x00174bf0`;
3. `frame post 'vap_set_mac'` + `cfg80211: vap_set_mac: posted g0 id1 key 0x0000 body 02:00:68:69:35:01`;
4. `cfg80211: vap_set_mac post: ... gate3e9=0 ... (match)` (the first call, body6=0);
5. `cfg80211: set_mac_twice: first set_mac chain-A OBSERVED ... +0xEC=0x00000200 +0xF0=0x68693501 ... gate3e9=0`;
6. **`cfg80211: role_temp_write: saved u8[per-link+1]=0 and set it to 1 for the second set_mac (per-link=0x00174bf0 ... role byte host phys 0x4082cbf1; published per-link=0x00174bf0) - the record's role bits will be the full 0x000B`**;
7. `cfg80211: set_mac_twice: mode byte write u8[mctx+0x3e9]=2 (... gate3e9=2 ...)`;
8. `frame post 'vap_set_mac_2'` + `cfg80211: set_mac_twice: posted g0 id1 key 0x0000 a SECOND time ... gate3e9=2 ... out[0]=0x00000000`;
9. **`cfg80211: admission set_mac_twice-post2: bitmap=0x... rows_nonzero=1 first_slot=0 row=<ptr>/0200000B/68693501`** - **the record, role 1 (`+4..5 = 0x000B`)**;
10. **`cfg80211: role_temp_write: RESTORED u8[per-link+1]=0 (saved 0, write rc=0, readback word 0x... byte=0; ...) BEFORE the AP start/beacon build ... record=PRESENT`** - **the restore before the AP start**;
11. `cfg80211: set_mac_twice post2: ... gate3e9=2 ...`;
12. `cfg80211: set_mac_twice: create-mode byte restored to gate3e9=0 (... ) ... record=PRESENT`;
13. the rest of the plan + `AP-ENABLED` + the mgmt RX filter line.

**3. The beacon (the decisive air datum).** The host observer scan sees
`cudy-ap-test-he` with BSSID `02:00:68:69:35:01` (see H4). Record the count.

**4. The box-side readbacks** (read immediately after `AP-ENABLED`; the record
table can be re-read after the plan, the chain-A words are the early dmesg
datum):

```
bar0read4 0x4023F260          # row slot0 word0 (0 before the plan; the list next ptr after)
bar0read4 0x4023F264          # +4..7: expect 0x0200000B (low half 0x000B = ROLE 1 + marker; H1 read 0x02000009)
bar0read4 0x4023F268          # +8..11: expect 0x68693501 (MAC 00 02 01 35 69 68)
bar0read4 0x40865A40          # allocator bitmap: bit 0 set for slot 0
bar0read4 0x403FA0EC          # band0 chain-A +0xEC: expect 0x00000200
bar0read4 0x403FA0F0          # band0 chain-A +0xF0: expect 0x68693501
bar0read1 0x407D1B41          # mode byte after the plan: expect 0 (restored)
bar0read1 0x4082CBF1          # THE H2 DATUM: the role byte after AP-ENABLED: MUST be 0 (restored by the driver)
bar0read4 0x4082CBF0          # the per-link word: byte 1 = 0, the rest unchanged
bar0read4 0x40816408          # published per-link: 0x00174BF0 (unchanged)
```

**5. The auth door.** The client's auth is delivered: `subtype 0x0b` in the box
dmesg (rx_parse / mgmt delivery) and/or hostapd `IEEE 802.11: authenticated` in
`/var/log/hostapd-ap.log`. On the PD4 firmware with the full-role record
(0x000B) + the restored byte 0 + the beacon, this is the final Case-C door.

**PASS (this fire, one fresh boot, in this order):** (i) the dmesg contract
lines 1-13 above - in particular line 6 (save 0 + write 1), line 9 (record
`0x000B` + MAC), line 10 (restore `byte=0 ... record=PRESENT`); (ii) the beacon
on air (scan, BSSID `02:00:68:69:35:01`); (iii) the box readbacks agree - above
all `0x4082CBF1 = 0` after AP-ENABLED; (iv) the client auth subtype `0x0b` +
hostapd `authenticated`; (v) golden page/state/mask and slot 0 throughout.

## H7 - decision matrix (one row per fresh boot; never relax a gate in a boot)

| observation | verdict | next |
| --- | --- | --- |
| record `+4..5=0x000B` + MAC + chain-A + **role byte 0 after AP-ENABLED** + **beacon on air** + auth `0x0b`/authenticated | **H2 IS CLOSED** - the full-role admission record and the beacon coexist in one boot with the PD4 firmware, no patch | rotate the same rung on 2 more fresh boots; then hand the association/delivery rung the PASS |
| record `0x000B` + restored 0 + **beacon absent** (reproduce on a second fresh boot) | the role byte is not the only suppressor / the window itself breaks something (the role 1 read by another consumer during the second post, or the beacon build's timing) | record the lines; next split = the same module with `role_temp_write=0` (H1 line: record 0x0009 + beacon) to isolate the window, then the data-path index consumers |
| record `0x000B` + beacon on air, **auth still dropped** | the beacon/admission coexistence is solved; the Case-C residual is the MAC RX class/route, not the role bits | record the subtype/counter readout; hand it to the RX line (class word `0x403B82CC`, chain controls `0x403FA0E8`/`0xFC`) |
| `role_temp_write REFUSED - the pre-route u8[per-link+1] is N` | the boot had a leftover role write (H3b/shell) - the datum is invalid by construction | power-cycle; re-run H3b with no role write |
| `role_temp_write: the role-byte restore did NOT confirm` | the restore did not land; the AP start was aborted by the driver | power-cycle; record the line; the boot is not a beacon datum |
| save line absent, record `0x0009` (role 0) | the role write did not reach the record build (the record was applied before/without it) | record verbatim; do not re-post; next = the first-post completion / worker dispatch |
| `chain-A NOT OBSERVED`, record present, no beacon | the first call did not run the chain-A branch (timing/worker) | record verbatim; do not re-post; next = the 200 ms first-post wait |
| record absent (`rows_nonzero=0`) but the second post went out | the record branch did not apply (allocator/apply) | record the bitmap and the second-worker line; next = the `0xF4744`/allocator probe, not another post |
| `vap_add REFUSED` / H2D lane closed (`-16`) / AP plan aborted | an earlier post timed out; the lane is closed for this boot | power-cycle; record; no retry in the boot |
| beacon absent with every readback right, the `role_temp_write=0` control also absent | the physical beacon lottery [V\*: ledger 12:50/13:10] | rotate on a fresh boot; do not attribute it to this delta |
| any mask/exception/page anomaly | not a rung datum | power-cycle; record; capture the exception record read-only |

## H8 - rollback (RAM-only; no flash, no recovery cycle)

Power-cycle. The module push is file-only; to restore the H1 line, re-push
`/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko`
(`f2d277e9...`, 80 params) and load the same R1 line **without**
`role_temp_write` (the H1/D1 module does not know it - `insmod` would fail with
"unknown parameter"). The firmware is unchanged (`FIRMWARE.PD13R.bin` = PD4);
the slot and role RAM writes vanish on the power cycle.

## H9 - abort rules (inherited + new)

1. One rung per fresh power-cycled boot; one load per boot; never `rmmod`;
   never re-post a consumed frame; never post the key-0x0000 frame a **third**
   time.
2. Never write CA `0x400392F0`; never read the RC misc window
   `0x10161000..0x1016ffff`; never touch endpoint `0001:00:00.0`; never write
   `0x40816408`/`0x40816409`.
3. **Never write `0x4082CBF0` from the shell on this fire** - the driver owns
   the role window; a nonzero pre-route byte makes the driver refuse.
4. Never set `vap_add_body6=2` with `set_mac_twice=1`; never set
   `vap_wait_valid=1` on this route.
5. If a `role_temp_write` line says REFUSED or the restore did not confirm, the
   AP start aborts: **power-cycle**, record the lines, no retry in the boot.
6. A page/state/mask anomaly -> power-cycle; never relax a gate in a boot.
7. The only device writes of the delta are the two driver u32 firmware-RAM RMWs
   of `u32[per-link]` (write 1 + restore 0) and the pre-existing mode-byte
   RMWs; the host performs only the slot-zero write. If the dmesg per-link
   differs from `0x174bf0`, the **printed host phys is the address** - never
   hand-compute a different one.

## H10 - what the Lead captures

* the full dmesg around the AP start (verbatim): the plan line, every
  `frame post` / `vap_add` / `vap_set_mac` / `set_mac_twice` / `role_temp_write`
  / `admission` line, the mgmt filter line, `AP-ENABLED`;
* the host observer scan output (SSID + BSSID + count, twice if needed);
* the box-side readbacks of H6.4 - above all **`0x4082CBF1` after
  AP-ENABLED** (MUST be 0), the admission row and the chain-A words;
* the client auth stimulus output, `authrx-probe.sh post`, hostapd's
  `authenticated` line, the RX subtype list;
* page/state/mask before and after; slot 0; the UART capture
  (read-only, absolute path); on any failure the handshake page/mask and the
  loaded-module identity.

Evidence goes under `build/evidence-bench-gates/<date>-h2role/` (gitignored);
the lane's `evidence/` gets the analysis copy. `/tmp` is not evidence.
