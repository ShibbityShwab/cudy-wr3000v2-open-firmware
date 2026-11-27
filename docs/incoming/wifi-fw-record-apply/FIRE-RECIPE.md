# FIRE-RECIPE - PD17 (arm-gated per-link restore) and the host-side rungs: the record + the beacon in one boot

**Lane:** `wifi-fw-record-apply`, 2026-11-30 (repo-ledger clock). **This lane
never fires.** The Lead fires with the resident bench procedure: bench link
PASS, recovery card READY, a human at the bench, UART capture read-only.
**One rung per fresh power-cycled boot; one firmware load per boot; never
`rmmod`.** The four rungs (C0-C3) are independent boots - pick by what is being
proven, do not stack them in one boot.

**What is under test:** the final discriminator (`mem-entries.md` 2026-11-29
14:45) left the admission record and the 2.4 GHz beacon mutually exclusive
through the record route. The decode ([REPORT.md](REPORT.md)) shows the record
apply CA `0xF4744` writes only the admission database; the record route's
*persistent* beacon-path delta is the host role write `u8[per-link+1]=1`
(host phys `0x4082CBF1`), which the beacon build itself reads (CA `0xA3B8C` ->
per-VAP table CA `0x00416480 + 0x118*u8[perlink+1]`). **PD17** restores that
byte after the apply inside the same worker call, armed by a host-written cell;
unarmed it is behaviour-identical to PD4.

## 0. Pins (the host-side gate - STOP if any differs)

| item | value |
| --- | --- |
| **PD17 firmware (C0/C3)** | `/home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin` **928,920 B sha256 `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9`** |
| manifest | `/home/shibbityshwab/recordapply/artifacts/manifest-PD17.json` (`verified: true`) |
| **PD4 firmware (C1/C2)** | `/home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin` or `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` = `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| module (all rungs, unchanged) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` 423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`, **80 params** |
| arm cell (C3 only) | FW-RAM host phys **`0x407C03E0`** = `0x0000005A` (read back) |
| saved cell (C3 only) | FW-RAM host phys **`0x407C03E4`** = the pre-route `u8[0x4082CBF1]` (expected 0) |
| role word (C1b/C2/C3) | FW-RAM host phys **`0x4082CBF0`**, byte 1 = 1; the byte's pre-route value is saved first |
| slot zero | `0x407D0AEC = 0` (W-PD12C; keep from the proven line) |
| read-only post-checks | admission row `0x4023F260/4/8`; bitmap `0x40865A40`; per-link role byte `0x4082CBF0`; band-0 chain-A `0x403FA0EC/F0` |
| rollback | power-cycle; re-push the PD4 image; RAM writes vanish on the cycle |

Deploy over the usual path (`/lib/modules/6.18.60/hi5622_wifi.ko` and the
firmware as `/lib/firmware/hi_wifi/FIRMWARE.PD17.bin`); verify the shas **on
the box** before the load. A refused/absent artifact is STOP - do not rebuild
at the bench.

## H0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                      # PASS
tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
sha256sum /home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin
    # expect 4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9
sha256sum /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko
    # expect f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b
stat -c %s /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko   # 423896
modinfo /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko | grep -c '^parm:'   # 80
tools/fire-preflight.sh                  # PASS; this fire's RAM-only delivery plan
.provision-venv/bin/python opensource/docs/incoming/wifi-fw-record-apply/tools/kat_pd17.py
    # expect 106/106 PASS
```

The fire is RAM-only (module load + RAM writes); **no flash, no NAND slot
write**; the recovery card is armed because the bench rules require it.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push and verify:

```
tools/rscp.sh /home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko \
    root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
tools/rscp.sh /home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD17.bin
tools/rscp.sh opensource/docs/incoming/wifi-mgmt-carrier/tools/authrx-probe.sh \
    root@192.168.1.1:/root/authrx-probe.sh
tools/rscp.sh tools/apstart-guard.sh \
    root@192.168.1.1:/root/apstart-guard.sh
ssh root@192.168.1.1 'sha256sum /lib/modules/6.18.60/hi5622_wifi.ko \
    /lib/firmware/hi_wifi/FIRMWARE.PD17.bin'
```

If `/proc/modules` already lists `hi5622_wifi`, **power-cycle** - never `rmmod`.

## H2 - the load line (the F1-closed R1 line with the doublemac knobs)

The same line for every rung; only `fw_path` differs (C1/C2 use the PD4 image).

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD17.bin wifi_block_path=hi_wifi/wifi_block.bin \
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

Knob readback: `vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 vap_set_mac=1
ctx_create_band=1 chan_tx_cali=1 mgmt_filter=1 rx_parse=2`.

Never set `vap_add_body6=2` (the record branch on the first call) and never set
`vap_wait_valid=1` on this route.

## H3 - the golden boot ladder and the golden gate (unchanged)

Run the proven boot ladder on endpoint `0000` ONLY exactly as the F1-closed fire
([../wifi-fw-admit/FIRE-RECIPE.md](../wifi-fw-admit/FIRE-RECIPE.md) H3): prepare /
upload / verify / seed / hcc_arm / hcc_loop / release **0x5A5A only**. Then:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
ls /sys/class/ieee80211/                   # exactly phy0
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                      # page 0x86807FEF / state 1 / mask 0 (golden)
```

STOP if the page/state/mask is not golden or any gate refused.

## H3b - the pre-AP RAM writes (after the golden gate, BEFORE the guard AP)

### C0 (PD17 unarmed, no role write - the boot-safety rung)

```
bar0write4 0x407D0AEC 0x00000000           # slot zero
bar0read4  0x407D0AEC                      # MUST read 0x00000000
bar0read4  0x407C03E0                      # arm cell: MUST read 0 (unarmed)
bar0read4  0x4082CBF0                      # per-link word; byte 1 MUST be 0 (no role write)
```

### C1 (PD4, doublemac route WITHOUT the role write - the discriminator)

```
bar0write4 0x407D0AEC 0x00000000           # slot zero; read back 0
bar0read4  0x4082CBF0                      # byte 1 MUST be 0
```

### C1b/C2 (`C1b` = reproduce the failing line; `C2` = the host-side fix)

```
bar0write4 0x407D0AEC 0x00000000
V=$(bar0read4 0x4082CBF0)                  # save BEFORE the role write
SAVED=$(( (V >> 8) & 0xFF ))               # expect 0
bar0write4 0x4082CBF0 $(( (V & ~0xFF00) | 0x0100 ))   # byte 1 = 1 (role, for the record)
bar0read4  0x4082CBF0                      # byte 1 MUST be 0x01
# C1b: stop here.  C2: the restore is done AFTER the guard AP start (below).
```

### C3 (PD17 armed + role write + saved cell)

```
bar0write4 0x407D0AEC 0x00000000
V=$(bar0read4 0x4082CBF0)                  # byte 1 = the pre-route value (expect 0)
SAVED=$(( (V >> 8) & 0xFF ))
bar0write4 0x4082CBF0 $(( (V & ~0xFF00) | 0x0100 ))   # role = 1 for the record
bar0read4  0x4082CBF0                      # byte 1 == 0x01
bar0write4 0x407C03E4 $SAVED               # saved cell = the pre-route byte (expect 0)
bar0read4  0x407C03E4                      # MUST equal SAVED
bar0write4 0x407C03E0 0x0000005A           # arm the cave
bar0read4  0x407C03E0                      # MUST read 0x0000005A
```

Do **not** write `0x40816408/0x40816409` (the published-pointer slot, not the
role byte); do not write a value other than `0x5A` to the arm cell (any other
value = unarmed = no restore, not a fault).

## H4 - the guard AP (one hostapd, ch6, open) and the host scan

```
sh /root/apstart-guard.sh start
grep -E 'AP-ENABLED|beacon|Unable' /var/log/hostapd-ap.log
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
dmesg | tail -80           # the H6 contract lines
```

**C2 only** - the shell restore, immediately after the guard start returns (a
single RAM RMW; the beacon repeats every interval so a late restore still
proves the mechanism):

```
V=$(bar0read4 0x4082CBF0)
bar0write4 0x4082CBF0 $(( V & ~0xFF00 ))   # byte 1 = 0
bar0read4  0x4082CBF0                      # byte 1 MUST be 0x00
```

Then the host observer scan (the PASS datum - run it before the client traffic):

```
iw dev <OBS> scan freq 2437 2>/dev/null | grep -A2 cudy-ap-test-he    # expect 1 BSS
    # BSSID MUST be 02:00:68:69:35:01
```

A different BSSID means the VAP identity post did not land -> STOP. A missing
SSID is the beacon datum: scan twice (the first scan can start before the AP is
enabled).

## H5 - the auth stimulus (one station, MAC recorded)

```
nmcli device wifi connect cudy-ap-test-he
# or: iw dev <CLIENT> connect cudy-ap-test-he 2437
sh /root/authrx-probe.sh post 2>&1 | tee /tmp/authrx-post.txt
```

The box-side delivery datum is `rx_parse ... subtype 0x0b` (or
`mgmt delivered ... 0x0b`) and hostapd's `IEEE 802.11: authenticated`.

## H6 - the readouts (in this order; one fresh boot)

**1. Safety first.** Page `0x86807FEF` / state 1 / mask 0 / slot 0 / no
`vector_capture`; any anomaly -> power-cycle, record, no retry in the boot.

**2. The dmesg contract** (`dmesg | grep -E "start_ap beacon_static=1 plan|vap_add post:|frame post 'vap_set_mac|vap_set_mac:|vap_set_mac post:|set_mac_twice|admission set_mac_twice-post2|AP-ENABLED|mgmt RX filter"`):
the plan line; `vap_add post:`; `vap_set_mac post:` (`gate3e9=0`); the first
set_mac chain-A observed; the mode-byte poke readback; the second post;
**`admission set_mac_twice-post2: ... row=.../<role word>/68693501`**; the
restore to `gate3e9=0`; `AP-ENABLED`.

**3. The beacon.** The host observer scan: `cudy-ap-test-he` with BSSID
`02:00:68:69:35:01`, count it.

**4. The box-side readbacks** (immediately after `AP-ENABLED`):

```
bar0read4 0x4023F260          # row slot0 word0 (chain next ptr after the plan)
bar0read4 0x4023F264          # +4..7: 0x0200000B (role 1) or 0x02000009 (role 0)
bar0read4 0x4023F268          # +8..11: expect 0x68693501 (MAC 00 02 01 35 69 68)
bar0read4 0x40865A40          # bitmap: bit 0 set
bar0read4 0x4082CBF0          # THE PER-LINK WORD: byte 1 MUST be 0 on a PASS
                                     #   (C0/C1: untouched; C2: restored; C3: restored by the cave)
bar0read4 0x403FA0EC          # band-0 chain-A +0xEC: expect 0x00000200
bar0read4 0x403FA0F0          # +0xF0: expect 0x68693501
bar0read1 0x407D1B41          # mode byte after the plan: expect 0 (restored)
bar0read1 0x40816408          # published per-link pointer: 0x00174BF0 (unchanged)
```

## H7 - decision matrix (one row per fresh boot; never relax a gate in a boot)

| observation | verdict | next |
| --- | --- | --- |
| C0: page golden, AP-ENABLED, beacon on air, row role 0, per-link byte 0 | **PD17 is boot-safe** (unarmed = power-on) | C1 |
| C1: record present (`0x0009`) + **beacon on air** | **the role write was the beacon suppressor**; the record and the beacon coexist host-side | keep C1 as the line; the auth rung decides whether the role bits are needed at all |
| C1: record present + beacon absent | the role byte is exonerated too; the suppressor is the plan geometry/`0xF4744` timing | C1b, then the `set_mac_twice=0` control |
| C1b: record `0x000B` + beacon absent | reproduces the matrix; the byte is the pinned confounder | C2/C3 |
| C2: record `0x000B` + per-link byte 0 + **beacon on air** | the host-side fix (restore after the record) works with no firmware change | H2 driver delta as the production line; auth |
| C3: record `0x000B` + per-link byte 0 + **beacon on air** | the PD17 firmware fix works | keep PD17; auth on the same boot |
| C3: record present + beacon absent, per-link byte read back 0 | the per-link byte is exonerated; the record apply/timing is the remainder | the next split (REPORT sec 7 last par.) |
| record absent (`rows_nonzero=0`) | the second post did not apply (lane/allocator) | record the readbacks; power-cycle; treat as lane failure |
| `vap_add REFUSED` / H2D lane closed (`-16`) / AP plan aborted | an earlier post timed out | power-cycle; record; no retry in the boot |
| beacon absent on a rung whose readbacks are all correct, and the paired control also absent | the physical beacon lottery [V\*: ledger 12:50/13:10] | rotate on a fresh boot; do not attribute it to the rung |
| any mask/exception/page anomaly | not a rung datum | power-cycle, record, read-only exception read |

## H8 - rollback (RAM-only; no flash, no recovery cycle)

Power-cycle. The module push is file-only; to restore the D1 line, re-push
`/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko`
(`0cbc9e57...`, 79 params) and load the R1 line without `set_mac_twice`. The
firmware rollback is `/home/shibbityshwab/admitpatch/FIRMWARE.PD13R.bin` = PD4
`cfe24bfb...` (or the box's copy). All RAM writes vanish on the power cycle.

## H9 - abort rules (inherited + new)

1. One rung per fresh power-cycled boot; one load per boot; never `rmmod`;
   never re-post a consumed frame (the key-0x0000 frame is posted exactly twice
   by the module, never a third time by hand).
2. Never write CA `0x400392F0`; never read the RC misc window
   `0x10161000..0x1016ffff`; never touch endpoint `0001:00:00.0`; never write
   `0x40816408`/`0x40816409`.
3. Never set `vap_add_body6=2` with `set_mac_twice=1`; never set
   `vap_wait_valid=1` on this route.
4. The only device writes of these rungs are the firmware-RAM u32 RMWs named in
   H3b/H4 (`0x407D0AEC`, `0x4082CBF0`, `0x407C03E0`, `0x407C03E4`). If a
   readback differs, power-cycle; do not hand-compute a different address.
5. A page/state/mask anomaly -> power-cycle; never relax a gate in a boot.
6. Evidence goes under `build/evidence-bench-gates/<date>-recordapply/`
   (gitignored); the lane's `evidence/` gets the analysis copy. `/tmp` is not
   evidence.

## H10 - what the Lead captures

* the full dmesg around the AP start (verbatim): the plan line, every
  `frame post` / `vap_set_mac` / `set_mac_twice` / `admission` line, the mgmt
  filter line, `AP-ENABLED`;
* the host observer scan output (SSID + BSSID + count, twice if needed);
* the box-side readbacks of H6.4 - above all **`0x4082CBF0` byte 1 after
  AP-ENABLED** (the suppressor candidate) and the admission row;
* the auth stimulus output, `authrx-probe.sh post`, hostapd's `authenticated`
  line, the RX subtype list;
* the UART capture (read-only, absolute path), page/state/mask before and
  after, slot 0; on any failure the handshake page/mask and the loaded-module
  identity.
