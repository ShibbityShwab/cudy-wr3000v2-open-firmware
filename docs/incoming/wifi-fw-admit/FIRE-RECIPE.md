# FIRE-RECIPE - the F3 admission fire: PD13-ADMIT + the F1-closed R1 line + the slot zero + the guard AP + the client auth

**Lane:** wifi-fw-admit, 2026-11-29. **This lane never fires, never contacts the
router.** The Lead fires, attended, with the resident bench procedure: bench
link PASS, recovery card READY, a human at the bench, UART capture **read-only**
(never write the tty). Inherit **all** non-negotiables verbatim from
[../wifi-mgmt-carrier/FIRE-RECIPE.md](../wifi-mgmt-carrier/FIRE-RECIPE.md)
(which inherits `../wifi-fire-prep/RUNBOOK-R5.md`,
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md` and the F1-closed fire
`build/evidence-bench-gates/2026-11-29-F1-CLOSED.txt`), including: one rung per
**fresh power-cycled boot**, one module load per boot, no in-place re-post of a
consumed frame, **never `rmmod`**, never write CA `0x400392F0`, never read the
RC misc window `0x10161000..0x1016ffff`, never touch endpoint
`0001:00:00.0`, no blind flash, and a page/state/mask anomaly -> power-cycle,
record, no retry in the boot.

**This fire changes exactly ONE variable vs the F1-closed R1 fire: the firmware
image (`fw_path` = PD13 instead of PD4).** The module (the combined F1-closed +
mgmt-carrier + rx-parse artifact) and every module parameter stay byte-for-byte
the F1-closed R1 line.

## 0. The question, the single delta, the artifacts

**The question (Case C):** does the F3 create-worker bind put a nonzero
`[vap+0x4B0]` in place, so the `g0 id1 key 0x0000` set_mac worker writes the
**12-byte unicast-admission record** into the MAC address table at
`0x4023F260`, and does the MAC then **admit the client's unicast auth frames**
instead of dropping them before the RX counters?

| item | pin |
| --- | --- |
| **firmware under test** | `/home/shibbityshwab/admitpatch/FIRMWARE.PD13-ADMIT.bin` **928,920 B** sha256 **`d08d8c5e0db45c488a2cee47f4b5b4d4996e81f6ba03f6d9774e594ca80a4408`** (PD4 + the F3 windows; twin `FIRMWARE.PD13ADMIT.bin`, identical bytes) |
| module (unchanged by this lane) | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko` **415,996 B** sha256 **`2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3`**, 77 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| slot zero | W-PD12C: host BAR0 u32 write **0** to phys **`0x407D0AEC`** (CA `0x118AEC`), after the golden gate and before the AP plan; verify the read-back 0. **PD13 does not contain the durable PD12-C**, so this RAM step is mandatory |
| rollback firmware | `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (the PD4 image, `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin`) |
| probe/AP tools (inherit) | `../wifi-mgmt-carrier/tools/authrx-probe.sh` (READ-ONLY; includes the CASE C table block), `tools/apstart-guard.sh` (the guard AP) |
| load line | the F1-closed R1 line (§H2): `mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1`, everything else the F1-closed values |

PASS (one fresh boot) = **the admission-table entry + the auth delivered +
hostapd answered** (§H6). The record alone is PARTIAL (the MAC class/route
would be the next gate); the auth alone cannot be judged without the record
read.

## H0 - host preconditions (read-only, on the host)

```
tools/bench-link.sh                      # PASS
tools/recovery-card.sh                   # READY (UDP 69, recovery.bin)
sha256sum /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko
    # expect 2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3
sha256sum /home/shibbityshwab/admitpatch/FIRMWARE.PD13-ADMIT.bin
    # expect d08d8c5e0db45c488a2cee47f4b5b4d4996e81f6ba03f6d9774e594ca80a4408
stat -c %s /home/shibbityshwab/admitpatch/FIRMWARE.PD13-ADMIT.bin      # 928920
stat -c %s /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko  # 415996
modinfo /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko | grep -c '^parm:'  # 77
tools/fire-preflight.sh                   # PASS; the delivery plan is this fire's RAM-only form
```

STOP if any pin differs. **No flash, no slot write to the NAND, no module
rebuild.** If a *host* tool insists on the `PATCHED_FW_NAME_RE` grammar
(`[A-Z0-9_]`, no `-`), use the identical-bytes twin
`/home/shibbityshwab/admitpatch/FIRMWARE.PD13ADMIT.bin`; the module's own
`fw_path` grammar accepts the hyphen form.

## H1 - fresh power cycle, deploy, ONE load (no retry)

Power-cycle the box; wait for SSH at **192.168.1.1**. Push and verify on the
box:

```
tools/rscp.sh /home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko \
    root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
tools/rscp.sh /home/shibbityshwab/admitpatch/FIRMWARE.PD13-ADMIT.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD13-ADMIT.bin
tools/rscp.sh opensource/docs/incoming/wifi-mgmt-carrier/tools/authrx-probe.sh \
    root@192.168.1.1:/root/authrx-probe.sh
tools/rscp.sh tools/apstart-guard.sh \
    root@192.168.1.1:/root/apstart-guard.sh

ssh root@192.168.1.1 \
    'sha256sum /lib/modules/6.18.60/hi5622_wifi.ko \
              /lib/firmware/hi_wifi/FIRMWARE.PD13-ADMIT.bin'
    # expect 2d7287df... (module) and d08d8c5e... (PD13 firmware)
```

The module is loaded fresh in this boot (`hi5622.main.autoload=0`; if
`/proc/modules` already lists `hi5622_wifi`, **power-cycle** - never `rmmod`).

## H2 - the load line (the F1-closed R1 line, only `fw_path` changed)

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD13-ADMIT.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
```

Knob readback (must be the R1 values):

```
for p in mgmt_tx mgmt_rx rx_parse mgmt_filter sta_ops ctx_create_band \
         vap_set_mac chan_tx_cali set_mode_event vap_start_fsm_mode vap_state_syn; do
    printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
    # 1 0 2 1 0 1 1 1 1 1 1
```

**No-double-delivery rule:** `mgmt_rx=0` + `rx_parse=2` (the sibling parse is
the ONLY frame->`cfg80211_rx_mgmt` path), `mgmt_tx=1` (hostapd's answer),
`mgmt_filter=1` (the host registration translation, needed for the auth
subtype). Do not set `mgmt_rx=1` with `rx_parse=2`.

## H3 - the inherited golden boot ladder (no manual interface/C2 step)

Run the **proven boot ladder on endpoint `0000` ONLY** exactly as the F1-closed
fire (`prepare/upload/verify/seed/hcc_arm/hcc_loop/release`, release **0x5A5A**
only) - inherited from
[../wifi-mgmt-carrier/FIRE-RECIPE.md](../wifi-mgmt-carrier/FIRE-RECIPE.md) H1
and `../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md` H1; no command in it changes
for this fire (the firmware on disk is PD13, the module load line is §H2).
After the ladder, verify the golden page and STOP if it is not golden:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
ls /sys/class/ieee80211/                   # exactly phy0
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status      # handshake page 0x86807FEF / state 1 / mask 0 (golden)
```

Do **not** do a manual `iw ... interface add` / `h2d_ctx_create` here: the guard
AP (§H4) performs the interface add **before** the C2 pair (TYPE 1) as one
sanctioned step - a C2 before the interface returns "Resource busy", and a
stacked start wedges the driver's AP state (the ledger's 2026-11-29 04:45 rule).
The only extra step before the AP plan is the RAM slot zero below.

**H3b - the slot zero (RAM only, after the golden gate, before the AP plan).**
PD13 is the PD4 image + the F3 windows; it does **not** contain PD12-C, so the
boot prelude's BUG stub is still stamped in the channel-expiry slot:

```
bar0write4 0x407D0AEC 0x00000000    # CA 0x118AEC = [0x117C00+0xEEC]
bar0read4  0x407D0AEC               # MUST read 0x00000000 before proceeding
```

0 is the ISR's own `cbz r3` no-service path (the IRQ source bit is acked
first); the write is RAM, reversible by a power cycle. **Do not write the
other two one-shot slots** (`0x408388DC`, `0x4083542C`). A non-zero read-back
-> abort the rung (power-cycle) and record it.

## H4 - the guard AP (ch6, open, one hostapd)

```
sh /root/apstart-guard.sh start
cat /var/log/hostapd-ap.log | grep -E 'AP-ENABLED|beacon|Unable'
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0 (set by the guard's C2 pair)
```

The guard does the whole sanctioned start: stop `/etc/init.d/wpad` + `wifi
down`, kill every hostapd, recreate `wlan0` type `__ap`, the **C2 pair type 1**
after the interface add, then ONE hostapd (`/etc/hi5622/hostapd-open-ax.conf`,
ch6 SSID `cudy-ap-test-he`, open, beacon_int 100, dtim 2 - the same fixture as
the F1-closed fire). It prints `PASS: one hostapd, the AP is up` and refuses to
retry a wedged start (a wedged AP state needs a fresh boot).

Expected in dmesg, in this order (the F1-closed contract + the F3 sites):

```
cfg80211: start_ap beacon_static plan (14 steps): ...
cfg80211: vap_add post: ... count=1 ... band=0 bandobject=0x0015ca08 ... published=0x00174bf0
frame post 'vap_set_mac': g0 id1 total 36 B ... posted N/64
cfg80211: vap_start_g0 pre: ... count=1 entry0=0 ...
wlan0: AP-ENABLED
cfg80211: mgmt RX filter programmed (g0 id1 key 0x02EA bitmap 0x.... auth ...)
```

Then the host observer scan (on the host bench adapter):

```
iw dev <OBS> scan freq 2437 2>/dev/null | grep -A2 cudy-ap-test-he    # expect 1 BSS
    # the BSSID must be 02:00:68:69:35:01; a different BSSID = the VAP-MAC
    # identity post did not land -> STOP (the client would address a BSSID
    # hostapd does not own; not a PD13 datum).
```

Read-only pre-check on the box, then the client stimulus:

```
sh /root/authrx-probe.sh pre > /tmp/authrx-pre.txt
```

PASS (pre) = page `0x86807FEF` / state 1 / mask 0 / slot 0; the R1 knobs; the
filter-programmed line; AP-ENABLED; the observer sees the SSID.

## H5 - the client auth stimulus (one station, MAC recorded)

One dedicated station (phone/laptop/host wlan adapter), MAC recorded, on the
open test SSID only:

```
# on the host wlan adapter (open network):
nmcli device wifi connect cudy-ap-test-he
# or: iw dev <CLIENT> connect cudy-ap-test-he 2437
# or: wpa_supplicant -i <CLIENT> -c <open.conf>       # ap_scan=1
```

One connect attempt is enough; a scan alone only feeds a probe request (it does
not exercise the unicast auth). Then:

```
sh /root/authrx-probe.sh post > /tmp/authrx-post.txt
diff /tmp/authrx-pre.txt /tmp/authrx-post.txt
```

## H6 - THE DECISIVE READS (read-only)

### (a) THE ADMISSION RECORD - the F3 deliverable

The 12-byte MAC address table, PKTRAM host phys **`0x4023F260`** (`CA
0x01067260`), 128 slots; entry layout (TABLES T4):

```
for n in 0 1 2 3 4 5 6 7; do
    printf 'n=%s +0..3 ' $n; bar0read4 $((0x4023F260 + 12*n))
    printf 'n=%s +4..7 ' $n; bar0read4 $((0x4023F260 + 12*n + 4))
    printf 'n=%s +8..11 ' $n; bar0read4 $((0x4023F260 + 12*n + 8))
done
```

**PASS-A:** an entry with bytes **`00 02 01 35 69 68` at +6..+11** (the bench
MAC `02:00:68:69:35:01`; `+8..11` = the `0x68693501` rev16-pair), and a
nonzero `+4..5` (bit3 = the VAP marker; bits1-2 = the role). Record the exact
`+4..5` value: `(role << 1) | 8 | ((u16[vap+0x522] & 0xFFF) << 4)`.

In dword terms the expected entry reads: **`+0..3 = 0x00000000`,
`+4..7 = 0x02000008`-class** (byte4..5 = the u16 with bit3 set, byte6 = `00`,
byte7 = `02` = MAC[0..1] big-endian), **`+8..11 = 0x68693501`**. Any slot n
may hold it (the allocator is CA `0xB073A`); identify ours by the MAC field.

### (b) THE PRECISE ROLE / BAND-OBJECT READS (the PD13 signature)

```
bar0read4 0x40814A08    # the 2.4 GHz band object (expect the 0x0015CA08-class value)
bar0read4 0x40816408    # the 2.4 GHz published word (base-path value; live 0x00174BF0)
bar0read4 0x40817F70    # the 5 GHz published word (contrast; live 0x00175A18)
bar0read4 0x4082CBF0    # the base-path per-link context (published 0x174BF0)
bar0read4 0x40814A18    # bandobj+0x10..0x13 (list count at +0x12)

# byte extracts (bar0read1 where the box has it, else mask the aligned dword):
#   u8[0x40814A09] = (u32[0x40814A08] >> 8) & 0xFF   = u8[bandobj+1]  = the role byte PD13 uses
#   u8[0x4082CBF1] = (u32[0x4082CBF0] >> 8) & 0xFF   = u8[published+1] = the role byte the base path would use
#   u8[0x40814A1A] = (u32[0x40814A18] >> 16) & 0xFF  = u8[bandobj+0x12] = the 2.4 GHz band-VAP list count (expect 1)
bar0read1 0x40814A09    # = bar0read4 0x40814A08 >> 8 ; record it (the PD13 role byte)
bar0read1 0x4082CBF1    # = bar0read4 0x4082CBF0 >> 8 ; the base-path role byte
bar0read1 0x40814A1A    # = bar0read4 0x40814A18 >> 16 ; the band-VAP list count
```

If the record lands with role bits 0, `u8[0x40814A09]` is the reason (TABLES T6
row 6) - record both role bytes.

### (c) THE CLIENT'S AUTH DELIVERY (the Case-C door)

```
dmesg | grep -E 'rx_parse|mgmt RX|mgmt TX|mgmt RX filter|frame post'
cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status | grep '^mgmt:'
```

**PASS-B:** `rx_parse g1 id13 frame total=... frame_len=... addr1=02:00:68:69:35:01
addr2=<client> ...` with **subtype `0x0b`** and/or
`rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b`; the cfg80211 `mgmt:`
counters as the cross-check. The **arrival datum**: the band0 counters at
`0x4082D8B0` (+0xCC0) / `0x4082D8B1` (+0xCC1) must MOVE across the auth attempt
(the Case-C signature was: they do not move). The probe script prints them.

### (d) HOSTAPD'S ANSWER

```
dmesg | grep -E "frame post 'mgmt_tx'|mgmt TX posted"
grep -E 'IEEE 802.11: authenticated|IEEE 802.11: associated|Could not add STA' \
    /var/log/hostapd-ap.log
```

**PASS-C:** `frame post 'mgmt_tx': g0 id6 ...` + `cfg80211: mgmt TX posted
(subtype 0x0b ...)` and hostapd logging `IEEE 802.11: authenticated`. (With
`sta_ops=0` the association will still fail at `.add_station` - that is
expected; the PASS is the AUTH.)

### (e) THE GATE LOG - only if the record is absent

The firmware log ring (the sibling `wifi-rx-post-class` L-ring convention):
offset u16 `0x407D081E` (valid iff `<= 0x650`), count u8 `0x407D0820`, ring
`0x407D01CE..0x407D081E`; records carry magic `0x17E` at +0, the **log id u16
at +0x0E**, the arg at +0x14.

```
bar0read2 0x407D081E ; bar0read1 0x407D0820
# dump the ring dwords 0x407D01CE .. 0x407D081E and scan the record ids:
#   0x25E  set_mac worker skip ([vap+0x4B0] == 0)
#   0x2CC  create G-c or G-d failed (band object / published word)  <- expected only if PD13 never ran the bind
#   0x1F9  the create helper 0xFE6BC REFUSED (before the gate block; PD13 cannot run)
#   0x2C5  G-b advisory only (not a blocker)
#   0x235 / 0x2E4  the post-store re-check saw a zero published word
#   0x414 / 0x41B / 0xCD / 0xD3  the create argument chain never resolved
```

### (f) SAFETY (every snapshot)

```
cat $D/boot | grep -E 'handshake page|state CA|mask CA'   # 0x86807FEF / 1 / 0
bar0read4 0x407D0AEC                                      # 0 (the slot zero holds)
dmesg | grep -c vector_capture                            # 0
```

### What the Lead captures

* the whole insmod line, the knob readback, `h2d_status`, page/state/mask
  before and after, the slot read-back;
* the hostapd log (`/var/log/hostapd-ap.log`) and the client MAC;
* dmesg: the plan lines, `vap_add`, `vap_set_mac`, `AP-ENABLED`, the filter
  line, then the `rx_parse` / `mgmt TX posted` / `mgmt_tx` lines;
* `/tmp/authrx-pre.txt` and `/tmp/authrx-post.txt` verbatim (the counter
  deltas + the CASE C table block);
* the (a)/(b)/(e) reads verbatim; the observer scan; the client state;
* the UART capture (read-only, absolute path).

Evidence goes under `build/evidence-bench-gates/<date>-fw-admit/` (gitignored);
the lane's `evidence/` gets the analysis copy. `/tmp` is not evidence.

## H7 - the decision (one row per fresh boot; details in TABLES T6)

| observation | verdict | next |
| --- | --- | --- |
| record present + auth `0x0b` delivered + hostapd answered | **F3 PASS - the Case-C admission gate is closed** | record; next rung R2 (`+sta_ops=1`) for association |
| record present, counters do not move, no auth `0x0b` | the record is not sufficient; the MAC RX class/route decides | next firmware lane: class word `0x403B82CC`, chain controls `0x403FA0E8`/`0x403FA0FC` |
| record absent + log `0x1F9` | the create helper refused before the gate block - PD13 never ran | host-message fix (the create body/args); decode `0xFE6BC` |
| record absent + log `0x2CC` | G-c failed (the kept gate) | host-message fix (the create body's band selector) |
| record absent + log `0x25E` and no create log | the set_mac resolved another VAP object, or the create worker path was not the one posted | re-open the worker mapping / the VAP identity; do not re-fire the same boot |
| record present, role bits 0 | the record exists but the role byte is 0 (`u8[0x40814A09]`) | the next patch targets the role source; do not relax a gate |
| no `mgmt RX filter programmed` line | the R1 line's filter path did not program | re-roll the boot with the R1 line; the auth result is not a datum |
| any mask/exception/page anomaly | not a rung datum | power-cycle immediately; record; no retry in the boot |

## H8 - rollback

* **Reparameterize (no revert needed):** power-cycle; the slot zero is RAM and
  is gone; reload the module with `fw_path=hi_wifi/FIRMWARE.PD4.bin` and the
  **same** F1-closed R1 line (or the R0 control line
  `mgmt_tx=0 mgmt_rx=0 rx_parse=0 mgmt_filter=0`). The PD4 image is the
  deployed research firmware (`cfe24bfb...`); it stays on disk on the box.
* **Exact F1-closed behavior:** the combined module is already the F1-closed
  artifact (`e63ebb62...` base + the lane deltas); loading it at its compiled
  defaults = the F1-closed artifact. Optionally push
  `/home/shibbityshwab/vapmacfire/artifacts/hi5622_wifi.ko`
  (`e63ebb62...`, 407,112 B) for the byte-exact F1-closed module.
* **No flash, no recovery cycle is needed for this fire:** the only writes are
  the module load, the firmware file (a file copy, not a flash), and the RAM
  slot zero. The NAND slots are untouched. If a future fire wants the durable
  slot zero, use the PD12C-PD4 firmware route from
  [../wifi-rx-fault/FIRE-RECIPE.md](../wifi-rx-fault/FIRE-RECIPE.md) sec 5 -
  that is a flash and needs its own preflight, and it is **not** this fire.

## H9 - abort rules (inherited, unchanged)

1. One rung per fresh boot; never re-post a consumed frame; never `rmmod`;
   never load twice.
2. The slot must read 0 **before** the AP plan; otherwise abort and
   power-cycle.
3. Never write the other two one-shot slots; never write CA `0x400392F0`;
   never read the RC misc window; never touch endpoint `0001:00:00.0`.
4. `mgmt_rx` and `rx_parse` are mutually exclusive delivery paths - this fire
   uses `mgmt_rx=0 rx_parse=2`. Do not mix.
5. No flash write in this fire. A page/state/mask anomaly, a mask != 0, a
   `vector_capture`, or an H2D timeout = power-cycle, record, no retry in the
   boot.
6. UART is READ-ONLY; capture with `tools/uart-capture.sh` to an absolute
   path.

---

## H10 - THE REVERT FIRE + the ordering/apply probe pack (supersedes H5-H7 for the next fire)

**PD13 is REJECTED.** Fire attempt 1 faulted during the AP start (page
`0xC42302E9/0x0/0x1B9000/0x1B9F38`, mask **`0x04000018`** = SVC + data abort,
golden:0) - PD13 was the only change. Do **not** fire `FIRMWARE.PD13-ADMIT.bin`
again. The revert artifact is **`FIRMWARE.PD13R.bin`**, which restores the
ORIGINAL gate+store and is **byte-identical to the working PD4 baseline**
(928,920 B sha256 **`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`**;
recipe [PD13R-REVERT.recipe.json](PD13R-REVERT.recipe.json), manifest
`/home/shibbityshwab/admitpatch/manifest-PD13R.json`; evidence
[evidence/revert-verify.txt](evidence/revert-verify.txt)). Firing
`FIRMWARE.PD4.bin` directly is equivalent.

**This fire changes NO firmware behavior.** Its purpose is to capture the four
read-only data sets that the Case-C/C-2 fires never captured, and thereby
select candidate A/B/C/D of [ORDERING-ANALYSIS.md](ORDERING-ANALYSIS.md) sec 5.
See that file for why PD13 faulted ([mctx+0x4B0] is the module-context
per-link pointer, consumed by the per-link data/event path) and why the
`[vap+0x4B0]`/`0x25E` story was based on the wrong object.

**H10.0 pins** (in addition to H0): the module is unchanged
(`2d7287df...`, 415,996 B, 77 params); the firmware under test is
`FIRMWARE.PD13R.bin` = `cfe24bfb...` *or* `FIRMWARE.PD4.bin` (identical bytes);
`fw_path=hi_wifi/FIRMWARE.PD13R.bin` (push it under that name) or
`fw_path=hi_wifi/FIRMWARE.PD4.bin`. The slot zero (W-PD12C, `bar0write4
0x407D0AEC 0`) is still mandatory (PD13R = PD4, no durable PD12-C).

**H10.1 the fire:** H1 (deploy), H2 (the F1-closed R1 line, `fw_path` swapped),
H3 (ladder + golden page + slot zero), H4 (guard AP) exactly as above. Then do
NOT need the client auth for the root-cause data, but run it anyway (H5) and
record the outcome - it must be the case-C baseline (auth dropped, table
empty).

**H10.2 THE PROBE PACK (read-only; capture verbatim).**

**P1 - the driver's own dmesg lines (they carry the gate values):**

```
dmesg | grep -E "start_ap beacon_static=1 plan|vap_add post:|vap_set_mac post:|bcn_interval post:|AP-ENABLED|mgmt RX filter"
```

* `vap_add post:` - record `ctx=`, `perlink=` (= `[mctx+0x4B0]`), `vap=`,
  `bandobject=`, `bandlist_count=`, `published=`. `perlink` nonzero proves the
  bind ran; it is the value the set_mac gate reads.
* `vap_set_mac post:` - record **`gate3e9=`** (u8 `[mctx+0x3E9]`),
  `ctx494=`, `fw_mac=`, `smac band0/band1`. **`gate3e9` at this point is the
  candidate-A discriminator** (`0x840E4` branch).

**P2 - the firmware log ring** (the L-ring convention; see
`../wifi-rx-post-class/TABLES.md` T4 and `../wifi-rx-fault/PROBES.md` P-F7):

```
bar0read2 0x407D081E      # u16 write offset, valid iff <= 0x650
bar0read1 0x407D0820      # u8 record count
# dump the ring 0x407D01CE .. 0x407D081E (0x650 B) and scan the record ids:
#   0x25E  set_mac skip ([mctx+0x4B0]==0 at the worker)          -> candidate B
#   0x2CC / 0x1F9  create G-c/G-d fail / create helper refused    -> create never completed
#   0x235 / 0x2E4  the create post-store published-word zero
#   0x0Fxx-class  any 0xF4744/0xB073A apply/allocator failure id -> candidate C
```

If the ring cannot be read (window miss), record that and rely on P3/P4.

**P3 - the admission table** (PKTRAM host phys `0x4023F260`, 12-byte rows,
128 slots). Read it **twice**: right after the dmesg `vap_set_mac post:` line
appears (or immediately after the guard's `apstart-guard start` returns) and
again after the client attempt:

```
for n in 0 1 2 3 4 5 6 7; do
    printf 'n=%s +0..3 ' $n; bar0read4 $((0x4023F260 + 12*n))
    printf 'n=%s +4..7 ' $n; bar0read4 $((0x4023F260 + 12*n + 4))
    printf 'n=%s +8..11 ' $n; bar0read4 $((0x4023F260 + 12*n + 8))
done
```

Expected on the reverted baseline: all zero (case-C). A row with
`+6..11 = 00 02 01 35 69 68` would mean the record IS applied and then
lost/overwritten (candidate D) - note WHEN it disappears.

**P4 - the allocator bitmap** (CA `0x001ADA40` = FW-RAM host phys
**`0x40865A40`**, 16 B = 128 slots, bit set = used):

```
bar0read4 0x40865A40
bar0read4 0x40865A44
bar0read4 0x40865A48
bar0read4 0x40865A4C
```

Expected: all free (`0x00000000`) if 0xF4744 never ran; any set bits mean slots
were allocated (the apply ran - candidate C/D). Correlate the set-bit index
with the table row index (bit = slot).

**P5 - the mctx fields directly** (compute from the `ctx=` printed in P1;
FW-RAM mapping: host phys = `0x40000000 + 0x6B8000 + CA`):

```
# with MCTX = the dmesg ctx value (e.g. 0x00119758):
bar0read4 $((0x406B8000 + MCTX + 0x4B0))   # the per-link pointer (expect 0x00174BF0-class, nonzero)
bar0read4 $((0x406B8000 + MCTX + 0x190))   # the VAP object CA (expect 0x01010F18-class)
bar0read4 $((0x406B8000 + MCTX + 0x4B8))   # the band object CA (expect 0x0015CA08-class)
bar0read4 $((0x406B8000 + MCTX + 0x3E8))   # the u32 holding [mctx+0x3E9] (byte1 = gate3e9)
```

**P6 - safety** as H6(f): page/state/mask golden, slot 0, no
`vector_capture`.

**H10.3 the decision** (TABLES T6/T8 + ORDERING-ANALYSIS sec 5):

| P2/P3/P4 observation | candidate | next artifact |
| --- | --- | --- |
| ring has `0x25E`, `gate3e9 == 2`, bitmap free, table zero | B (skip fired despite the readback) | driver wait on `[mctx+0x4B0]`+`[mctx+0x3E9]` (D1.2) |
| ring has no `0x25E`, `gate3e9 != 2` (or a create `0x1F9`/`0x2CC`) | A (create incomplete/refused) | driver wait on `[mctx+0x3E9]==2` (D1.2) |
| bitmap has set bits, table zero | C (allocator ran/apply ran but row gone) | D1.1 probe + the PKTRAM-overwrite investigation |
| table row appears then disappears (P3 twice) | D (record written then overwritten) | driver plan re-order (D2) |
| table row present + auth delivered | **unexpected on the reverted baseline** - the F1 line's behavior changed with no firmware delta; record and re-check | - |

**H10.4 rollback:** none needed - PD13R is the PD4 image; a power-cycle
returns to the baseline. The PD13 artifact stays pinned only as the rejected
fire-1 record.

**H10.5 abort rules:** as H9. Additionally: do not re-fire PD13; do not
hand-edit the PD13R image; if the P1 `vap_add post:` line shows
`perlink=0x00000000` *and* `published=0`, the bind did not run in that boot -
record it and stop (the next step is the create-body decode, not this pack).

---

## H11 - THE D1 FIRE: the create-body byte 6 + the create-continuation wait + the admission probes

**What is under test:** the Lead's PD13R probe proved branch A
(`gate3e9=0`, `ctx494=0`). [D1-VAPWAIT.md](D1-VAPWAIT.md) implements the
host-side fix: the key-0x0064 VAP-create **body byte 6 = 2** (the firmware
continuation copies it to `u8[mctx+0x3E9]`; the set_mac worker's `==2` branch
is the admission-record branch) plus the bounded wait for that byte to be
observed before the key-0x0000 frame, plus read-only admission-table/bitmap
probes. No firmware change; the image stays the PD13R (= PD4) revert.

**H11.0 pins** (in addition to H0):

| item | pin |
| --- | --- |
| **D1 module (installed `hi5622_wifi.ko`)** | `/home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko` **418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**, **79** params |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb...037b1` (unchanged; push/verify as H1) |
| new knobs | `vap_add_body6=2` (the create body byte; 0 = off), `vap_wait_valid=1` (0 = off); both `0444`, default-inert |
| rollback module | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined.ko` 415,996 B sha256 `2d7287df...a2fd3` (77 params) |

**H11.1 deploy:** power-cycle; push the D1 module over the usual path and
verify:

```
tools/rscp.sh /home/shibbityshwab/admitpatch/artifacts/hi5622_wifi.vapwait.ko \
    root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
ssh root@192.168.1.1 sha256sum /lib/modules/6.18.60/hi5622_wifi.ko \
    /lib/firmware/hi_wifi/FIRMWARE.PD13R.bin
    # expect 0cbc9e57... (module) and cfe24bfb... (firmware)
```

**H11.2 the load line = the H2 (F1-closed R1) line + the two D1 knobs.** The
line already carries `vap_set_mac=1`; append `vap_add_body6=2
vap_wait_valid=1` (do not change any other knob):

```
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    <the exact H2 line, all 48 knobs>  vap_add_body6=2 vap_wait_valid=1
```

Knob readback (add the two):

```
for p in vap_add_body6 vap_wait_valid vap_set_mac mgmt_filter rx_parse; do
    printf '%s=' $p; cat /sys/module/hi5622_wifi/parameters/$p; done
    # 2 1 1 1 2
```

**H11.3 the ladder + slot zero + guard AP + client auth:** exactly H3, H3b
(`bar0write4 0x407D0AEC 0`), H4 and H5. The D1 code adds no wire frame and no
writes; the only behavior change is the create body byte 6 and the wait.

**H11.4 THE PASS READOUT (in this order):**

1. **THE WAIT LINE** - `cfg80211: vap_wait_valid: create-continuation gate
   READY after N ms (mctx=0x... vap=0x... perlink=0x... gate3e9=2; need
   vap!=0 && perlink!=0 && gate3e9==2)`. This proves the create-body fix
   landed and the continuation completed before the set_mac frame.
   (`TIMEOUT` with `gate3e9=0` means the body byte did not reach the create
   worker - record it and stop; do not re-fire the same boot.)
2. **THE ADMISSION RECORD** - `cfg80211: admission post-set_mac: bitmap=...
   rows_nonzero=1 first_slot=N row=d0/d1/d2` with the row bytes
   `+6..11 = 00 02 01 35 69 68` (e.g. `row=00000000/02000008/68693501` for
   role 0). Then `cfg80211: admission post-ap:` must still show
   `rows_nonzero>=1` (if it goes back to 0, the record was overwritten after
   the plan = the candidate-D re-order case).
3. **THE AUTH DOOR** - `rx_parse g1 id13 frame ...` with `subtype 0x0b`
   and/or `rx_parse mgmt delivered ... subtype 0x0b`; `frame post
   'mgmt_tx'` + `cfg80211: mgmt TX posted (subtype 0x0b ...)`; hostapd
   `IEEE 802.11: authenticated`.
4. **the chain-A risk line** - the `vap_set_mac post:` dmesg now reports
   `smac band0 idx0=.../...`; with body6=2 the set_mac call takes the
   admission-record branch and **skips the chain-A encoder calls**. Record
   the words: if the auth still fails with the record present, the chain-A /
   SMAC path is the next gate (the 0x0065 VAP-start worker CA 0xBD114 is the
   vendor's other chain-A writer; our plan posts 0x0065).
5. **safety** - as H6(f): page `0x86807FEF`/state 1/mask 0, slot 0, no
   `vector_capture`.

**H11.5 decision table:**

| observation | verdict | next |
| --- | --- | --- |
| wait READY (gate3e9=2) + admission row + auth 0x0b + hostapd authenticated | **D1 PASS - the admission door is closed** | record; next rung R2 (`+sta_ops=1`) for the association |
| wait READY + row post-set_mac + row 0 post-ap | the record is written and then overwritten after the plan | candidate D: re-order the set_mac step after the AP start (D2) |
| wait READY + no row + bitmap bits set | the record branch ran but the apply/allocator failed | read the bitmap slot index vs the table row; next probe is the 0xF4744 path |
| wait READY + no row + bitmap 0 | the set_mac worker skipped the record branch anyway | record `vap_set_mac post:` gate3e9/smac verbatim; re-open the worker decode |
| wait TIMEOUT (gate3e9 stays 0) | the create body byte 6 did not reach the worker (key/frame decode) | record the `vap_add post:` line and the frame; do not relax the wait |
| record + no auth delivery (counters do not move) | the record is not sufficient; the MAC RX class/route decides | next firmware lane: class word `0x403B82CC`, chain controls `0x403FA0E8`/`0xFC` |
| any mask/exception/page anomaly | not a rung datum | power-cycle, record, no retry in the boot |

**H11.6 rollback:** power-cycle; reload the combined module `2d7287df` with
the F1-closed R1 line **without** `vap_add_body6`/`vap_wait_valid` (their
defaults 0 = the current behavior). The firmware is unchanged (PD13R = PD4);
no flash, no recovery cycle.

**H11.7 abort rules:** as H9; additionally: never set `vap_add_body6` to a
value other than 0 or 2 (the builder refuses any other value before a frame);
do not combine the D1 knobs with a different plan order; one fresh boot per
rung.

---

## H12 - THE ROLE FIRE: PD14 (role=1 + chain-A continuation) + the D1 module

**What is under test:** the D1 fire wrote the admission record but its role
bits were 0 (`+4..5 = 0x0009`) and the auth dropped. [ROLE-FIX.md](ROLE-FIX.md)
traces the role to `u8[[mctx+0x4B0]+1]` (the per-link/bank role byte; the boot
publisher CA `0x48A70-0x48A7E` clamps it to 2 and stores it at
`bandobj+0xD70`, the attach flag the 0x01F7 worker needs == 1) - our boot
leaves it 0. **PD14** patches the set_mac role read to 1 and continues into
the SMAC chain-A encoder after the record apply (restoring what body6=2
bypassed).

**H12.0 pins:** firmware `/home/shibbityshwab/admitpatch/FIRMWARE.PD14.bin`
**928,920 B sha256 `47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264`**
(recipe [PD14-ROLE.recipe.json](PD14-ROLE.recipe.json), manifest
`manifest-PD14.json`; changed bytes `0x4415C` `43->01`, `0x4415D` `78->23`,
`0x44168` `f5->ff`); module = the D1 `
hi5622_wifi.vapwait.ko` **418,488 B sha256 `0cbc9e57...ad52d3`**, 79 params.

**H12.1 deploy:** power-cycle; push the D1 module + `FIRMWARE.PD14.bin` to
`/lib/firmware/hi_wifi/` and verify both shas; load the F1-closed R1 line with
`fw_path=hi_wifi/FIRMWARE.PD14.bin` and `vap_add_body6=2 vap_wait_valid=1`;
knob readback; the ladder; the slot zero (`bar0write4 0x407D0AEC 0`); the
guard AP; the client auth - exactly H11.1-H11.3.

**H12.2 PASS readout:** (1) the D1 wait line READY with `gate3e9=2`;
(2) `admission post-set_mac:` row `d1` = **`0x0200000A`** (or `0x0200000B` with
the allocator's bit0) - the role bits (bits1-2) nonzero; (3) the
`vap_set_mac post:` `smac band0/1` words programmed (chain-A ran; compare with
the pre-D1 fires' `0x68693501/0x00000200`-class values); (4) `rx_parse g1 id13
... subtype 0x0b` delivered and `mgmt TX posted (subtype 0x0b)`; hostapd
`IEEE 802.11: authenticated`; (5) page/state/mask golden, no
`vector_capture`.

**H12.3 decision:** role nonzero + chain-A programmed + auth delivered -> the
admission door is closed; record and move to R2 (`+sta_ops=1`). Role nonzero
but no auth -> the MAC RX class/route is the next gate (`0x403B82CC`,
`0x403FA0E8`/`0xFC`) - a clean negative. Role still 0 (the patch did not
land) -> verify the firmware sha and the load line. If role 2 is wanted
instead, rebuild PD14 with `02 23` in window 1 (the builder re-verifies).

**H12.4 rollback:** re-push `FIRMWARE.PD13R.bin` (= PD4 `cfe24bfb...`) and
reload with the same module line (the D1 knobs can stay; the PD4 firmware
without the role patch restores the D1 fire behavior). No flash, no recovery
cycle.

**H12.5 abort rules:** as H9/H11; one fresh boot per rung; do not mix PD14
with a different module build; never rmmod.

---

## H13 - THE PD15 FIRE (role-only; the beacon-absence discriminator)

**Pins:** firmware `/home/shibbityshwab/admitpatch/FIRMWARE.PD15.bin`
**928,920 B sha256 `eb4692b819259db7dd60529c9b4fbabdd6f8d0d8f999a202574a1ada170166de`**
(recipe [PD15-ROLEONLY.recipe.json](PD15-ROLEONLY.recipe.json), manifest
`manifest-PD15.json`; role window kept, PD14 window 2 reverted); module = the
D1 `hi5622_wifi.vapwait.ko` `0cbc9e57...` 79 params.

**Fire:** as H12 but `fw_path=hi_wifi/FIRMWARE.PD15.bin`, same knobs
`vap_add_body6=2 vap_wait_valid=1`, same ladder/slot-zero/guard AP.

**Readout order (the beacon first):**
1. **host observer scan** `iw dev <OBS> scan freq 2437` must see
   `cudy-ap-test-he` / BSSID `02:00:68:69:35:01` (the PD14 boots: 0). Hostapd
   `AP-ENABLED`; beacon-int 100.
2. the D1 wait line READY (`gate3e9=2`); `admission post-set_mac` /
   `post-ap` rows `+4..5 = 0x000B`, MAC `00 02 01 35 69 68`.
3. `smac band0/1` in the `vap_set_mac post:` line (record path's expected
   chain-A state), then the client auth: subtype `0x0b` + hostapd
   `IEEE 802.11: authenticated`.
4. safety: page/mask golden, slot 0, no `vector_capture`.

**Verdict:** beacon + role rows + auth -> **PD15 is the winner**. Beacon
absent with the role rows present -> the role/0x3E9 path affects the beacon;
next split = `vap_add_body6=0` + the role firmware, or the body6/0x0065 plan
ordering. **Rollback:** re-push `FIRMWARE.PD13R.bin` (= PD4).

---

## H14 - THE HOST-ROLE-WRITE FIRE (the clean PD4 path: beacon + admission without a firmware role patch)

**Why:** PD14 = admission complete but beacon absent (2/2); PD15 = role-only
firmware -> H2D lane closes early (2/2, a regression). PD13R/PD4 = beacon on
air, admission rows empty (role 0). The role is a **per-link context byte**
read by the set_mac worker at CA `0x8415C` (`ldrb r3,[r0,#1]`,
`r0=[mctx+0x4B0]`) - and it is in the host-readable/writable firmware-RAM
window. Write it after the golden gate and before the AP start: the record
then gets role 1 **without any firmware change**, keeping the PD4 beacon.

**H14.0 the CORRECT address (critical - the Lead's 0x40816409 is wrong).**
The per-link pointer `[mctx+0x4B0] = 0x174BF0`; the role byte is
`u8[0x174BF0+1]` = FW-RAM host phys **`0x406B8000 + 0x174BF1 = 0x4082CBF1`**
(byte 1 of the u32 at **`0x4082CBF0`**). **Do NOT write `0x40816409`** - that
is CA `0x15E409` = the second byte of the *published-word slot*
`bandobj+0x1A00` (where the boot publisher stores the per-link pointer
`0x174BF0`), i.e. writing it corrupts the bind value, not the role.

**H14.1 pins:** firmware = `FIRMWARE.PD13R.bin` = PD4
`cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` (**no
PD14/PD15**); module = the D1 `hi5622_wifi.vapwait.ko`
`0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3` (79
params), line with `vap_add_body6=2 vap_wait_valid=1` (needed for the record
branch; the role now comes from the host byte).

**H14.2 the fire:** H3 ladder + golden page, then the slot zero
(`bar0write4 0x407D0AEC 0`) **and the role byte**:

```
bar0read4 0x4082CBF0                 # the per-link word; byte1 is the role
bar0write4 0x4082CBF0 <v & ~0xFF00 | 0x0100>   # RMW: byte1 = 1 (AP role)
bar0read4 0x4082CBF0                 # verify byte1 == 1 (0x....01..)
bar0read4 0x40816408                 # confirm the published pointer is UNCHANGED (0x00174BF0)
```

then the guard AP + client auth exactly as H11/H12.

**H14.3 PASS:** (1) the beacon - host scan sees `cudy-ap-test-he` / BSSID
`02:00:68:69:35:01` (restored: PD4 firmware); (2) the D1 wait line READY
(`gate3e9=2`); (3) `admission post-set_mac`/`post-ap` rows with `+4..5 =
0x000B` (role 1) and MAC `00 02 01 35 69 68`; (4) the client's auth subtype
`0x0b` delivered + hostapd `IEEE 802.11: authenticated`; (5) golden
page/mask, slot 0, no `vector_capture`. If the role byte reads back 1 but the
record still shows role 0, the set_mac worker read the byte before our write
(timing) or another path rewrote it - record the readbacks and stop.
**Rollback:** power-cycle (the write is RAM; nothing else changed).

**H14.4 safety:** a single RMW u32 write to a live firmware-RAM field - the
same class as the W-PD12C slot write (RAM-only, reversible by power-cycle),
NOT a flash. One write, verified by read-back, before the AP plan; never
write `0x40816408`/`0x40816409`.
