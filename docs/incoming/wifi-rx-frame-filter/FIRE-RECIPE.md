# FIRE-RECIPE - PD11: the witness stage (unarmed), then the armed redirect

**Lane:** wifi-rx-frame-filter. HOST-ONLY lane: this document is the procedure only. The
Lead fires, with a human at the bench, `tools/bench-link.sh` PASS and the recovery door
READY (`tools/recovery-card.sh`). The fire **only loads a firmware file** and writes one
host-RAM byte (the arm cell): no flash, no partition write, no register write. One
coherent boot per tuple; one load attempt; no retries.

**Goal:** the F1 frames arrive but never enter the delivery route (PD9: P24 `0x0b0b`, all
delivery counters 0); the split-8 route carries the AP's own frames during the AP start
(PD8/PD8B). PD11 = PD5B's class compares + ONE 4-byte split-site patch (`bl` to a cave)
+ the filter cave. It has **two stages in one boot**:

1. **WITNESS (unarmed, default):** the cave counts every frame that traverses the split
   point by class - C0 split-8, C1 D2-accepted (vendor-consumed), C2 D2-rejected (the
   0x6FC drop set), C5 route != 8. The image is behaviour-identical to the vendor
   decision, so reading these counters at the power-on -> after-C2 -> after-AP-ENABLED
   stages **measures the live AP-frame datum** the PD8/PD8B verdict could not provide.
2. **ARMED REDIRECT:** after AP-ENABLED + a confirmed on-air beacon the host writes the
   arm magic (`0x5A`) to the cell at CA `0x108390` (phys `0x407C0390`) and the auth
   stimulus fires. Only a *split-8 + D2-rejected + management-request* frame is then
   handed to the vendor delivery entry `0xB9EAA`; C3 counts the redirects.

**PASS = host g1 id13 delta > 0 with C3 delta > 0 and page golden:1 / mask 0.**
The diagnostic result = the six counter deltas + the g1 id13/id20/id21 catalogue +
the log ring.

## The artifact to push

| item | path / value |
| --- | --- |
| local artifact | `/home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin` |
| sha256 / size | **`7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e`** / 928,920 B |
| recipe (tracked) | `opensource/docs/incoming/wifi-rx-frame-filter/PD11-FILTER.recipe.json` (4 segments) |
| base | PD4 `cfe24bfb...3037b1` |
| delta vs the fired PD5B | **171 bytes**: 3 in the split site (`0x79D20`) + 168 in the cave (`0xC82C0`+) |
| box target | `/lib/firmware/hi_wifi/FIRMWARE.PD11.bin` (ADD it; never overwrite `FIRMWARE.bin` / `.PD4.bin` / `.PD5B-MGMT.bin` / `.PD8.bin` / `.PD9.bin`) |
| rollback base (already on the box) | `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`, sha256 `cfe24bfb...3037b1` |

**Diagnostic image, not a shippable fix:** it keeps the non-vendor class-7 acceptance
(PD5B) and adds a host-armable redirect with a one-byte arm cell. Retire it after the
boot; roll back to PD4.

## What the instrument is (and why it is fail-closed)

* **The site:** `CA 0xB9D20`, the vendor split branch `bne.w 0xB9EAA` -> `bl 0x1082C0`.
  The `and #0xC` / `cmp #8` at `0xB9D1A`/`0xB9D1E` and the whole local path stay vendor
  bytes.
* **The cave:** reproduces the vendor decision exactly - route != 8 -> `b.w 0xB9EAA`
  (the vendor delivery entry); route == 8 -> `bx lr` -> `0xB9D24` (the vendor
  local-management path), unless the arm byte is `0x5A` **and** the frame is
  D2-rejected **and** its 802.11 FC byte 0 is a management request (auth `0xB0`,
  probe-req `0x40`, assoc-req `0x00`, reassoc-req `0x20`), in which case it goes to the
  vendor delivery entry.
* **The arm cell:** `CA 0x108390` (phys `0x407C0390`) is **RAZ in the shipped image**;
  the cave treats anything but `0x5A` as unarmed. A lost/unwritable write therefore
  cannot cause a redirect: C3 stays 0. The fire reads the cell back before the stimulus.
* **The counters:** `CA 0x108380..0x108385` (phys `0x407C0380` / `0x407C0384`, bytes
  C0..C5). The cave's only stores are those six byte increments.

## H0 - host preconditions (read-only)

```
uname -r                                            # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                               # page 0x86807FEF / 7 / 2 / 0xABCD, state 1, mask 0
sha256sum /lib/modules/6.18.60/hi5622_wifi.ko       # the accepted driver (68 params)
modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'
cd /home/shibbityshwab/fwpatch11 && sha256sum FIRMWARE.PD11.bin
   # 7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e
```

STOP if the sha/size/param count differs. **H1 must start from a fresh power cycle**
(the box was last left on a degraded PD8/PD8B boot; do not carry its state).

## H1 - fresh power cycle, push, ONE load (no retry)

```
power-cycle the box (recovery door armed, human present)
scp /home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD11.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD11.bin
   # 7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e
```

**The 2.4 load line = the accepted R5 line, byte-for-byte except `fw_path`:**

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD11.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
    allow_unseeded_release=0
```

Then the proven boot ladder on endpoint `0000` ONLY (prepare/upload/verify/seed/hcc_arm/
hcc_loop/release, release **0x5A5A only**), then **the interface add BEFORE the C2 pair**:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
ls /sys/class/ieee80211/                   # exactly phy0
iw reg set US
iw phy phy0 interface add wlan0 type __ap
cat $D/boot $D/status                      # 0x86807FEF / 7 / 2 / 0xABCD, state 1, mask 0
```

**Stop rule:** if the handshake page is not the golden value here, or the mask is
nonzero, record it and STOP - that is the known boot variance (not PD11; the cave cannot
run before frames flow). Power-cycle and retry once at most; no image or value retries.

## H2 - the createland preconditions (bar0write3), then C2

```
D=/sys/bus/pci/devices/0000:00:00.0
bar0read3 0x821E90        # D1: 0x00170E28/0x00017028 = OPEN -> skip W1;
                          #     0x00000000 = plant W1 = 0x00017028
bar0write3 0x40831758 0x00000000      # W2: the five record heads (k = 0..4)
bar0write3 0x40832298 0x00000001
bar0write3 0x40832DD8 0x00000002
bar0write3 0x40833918 0x00000003
bar0write3 0x40834458 0x00000004
echo 1 > $D/h2d_ctx_create            # C2 TYPE 1 (type 1 only; type 3 breaks the mask)
echo 1 > $D/h2d_txq_sync72
cat $D/h2d_status                     # phase=ACTIVE ok=2 timeout=0 refused=0
bar0read3 0x834458                    # N1 EXPECT 0x00000004 = body4 {4,0,0,0}
```

If N1 is not 4: read D1 again; if D1 is open and body4 is still 0, STOP. (The W2 heads
matter for the delivery side: a created module record has `u8[rec+2]&0xF == 0`, the host
delivery nibble.)

## H3 - the 2.4 AP (cudy-ap-test-he)

```
ip link set wlan0 up
sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
/usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log
```

Wait for `AP-ENABLED` and the 2.4 beacon on air (host scan sees `cudy-ap-test-he`), no
client. **Page golden:1 / mask 0 throughout.** A degraded page here = the AP-phase
variance; STOP and record.

## H4 - STAGE 1: the witness pack (UNARMED, read-only; before any arming)

Read the counters at three points and record each as a tuple:

```
# W-A: right after the ladder, before W2/C2
bar0read3 0x407C0380      # C0 C1 C2 C3 (bytes)
bar0read3 0x407C0384      # C4 C5 + pad
# W-B: after W2/C2 (H2)
# W-C: after AP-ENABLED + beacon (H3)
```
Also read the rest of the pre pack:

```
bar0read3 0x407C0390      # ARM: EXPECT 0x00000000 (unarmed, shipped)
bar0read3 0x4082D8B0      # P24 band0+0xCC0..CC3
bar0read3 0x4082D8B4      #      +0xCC4..CC7 (carries +0xCC5)
bar0read3 0x40831290      # P-g1: g1 item[13].stats
bar0read3 0x403B82CC      # P-class-A2 (informational; class nibble = (v>>9)&0xF)
# the log ring (best effort): off u16 0x407D081E (valid iff <= 0x650), count 0x407D0820,
#   ring 0x407D01CE..0x407D081E
```

**THE WITNESS (this is Q1's live answer; write it down before arming):**

| AP-start delta (unarmed, W-C - W-B) | reading | consequence for the armed stage |
| --- | --- | --- |
| C0 = 0 and C5 = 0 | no frame traverses the split during the AP start on this boot | the PD8B AP-phase degradation was the AP-phase variance, not the split route; the armed fire is low risk |
| C0 > 0, C1 > 0 | the split-8 route carries vendor-**consumed** frames at AP start | the PD8 hazard is real; PD11's D2 guard keeps them vendor-routed (C1 must never move a frame to C3) |
| C0 > 0, C2 > 0 | the split-8 route carries vendor-**dropped** frames at AP start | the PD8B hazard is real; the arm gate keeps them vendor-routed until arming, and the FC subtype test decides the armed window |
| C0 > 0, C5 > 0 | ordinary (route != 8) frames also traverse the split | expected (traffic into the delivery route); informative only |
| C3/C4 != 0 here | impossible unarmed | STOP: the arm cell was not 0 or the loaded image is not PD11 (`sha256sum` the box file) |

C3 and C4 must be **0** for the whole unarmed stage. If they are not, STOP.

## H5 - STAGE 2: arm the filter (only after H3's AP-ENABLED + beacon)

```
bar0read3 0x407C0390            # EXPECT 0x00000000
bar0write3 0x407C0390 0x0000005A
bar0read3 0x407C0390            # EXPECT 0x0000005A
```

**STOP if the readback is not `0x0000005A`** (fail-closed: no redirect; the image stays
vendor-identical). Record it as the arm-path result - a host-visible-but-not-writable
cell means the lane needs an uncached/device-IO arm path, not a re-fire.

## H6 - the stimulus + the decisive reads

1. The laptop auth burst at the AP (the standard F1 stimulus; bounded 10 x 0.4 s).
2. **C0..C5 post** (`0x407C0380` / `0x407C0384`); the deltas.
3. **THE DECISIVE READ: host g1 id13 delta > 0?** (D2H catalogue; P-g1 `0x40831290`).
4. **The split-candidate readout:** g1 id0x14 (20) / g1 id0x15 (21) counts - under PD11
   a redirected D2-rejected frame must not produce id20/21; if they move while C3 does
   not, the frames were D2-accepted and stayed vendor.
5. Page / mask (`cat $D/boot $D/status`). Any mask != 0 or non-golden page: record the
   staged frame (H7), no further stimulus, disarm, power-cycle.
6. **The wrong-image checks:** g1 id0x14/0x15 must not move; the ring must not show
   `0x984`/`0x6ED` (class compares did not take); the box file sha256 must be PD11's.

## H7 - disarm + post reads

```
bar0write3 0x407C0390 0x00000000
bar0read3 0x407C0390            # EXPECT 0x00000000
```

Repeat the H4 pre-pack reads (counters, P24, P-g1, ring) and decode the new log-ring
records (magic `0x17E` at +0, log id at +0xE):

| log id | meaning |
| --- | --- |
| `0x6FC` | the vendor D2 reject ran - the frame stayed on the vendor route |
| `0x63A` / `0x660` | the vendor local consumer ran (D2 == 0x40) |
| `0x8A5` / `0x822` / `0x49F` / `0x4B3` | the delivery route rejected a redirected frame (module ctx / enqueue / G7 / post) |
| `0x984` / `0x6ED` | the class compares did not take (wrong/stale image) |
| `0xA6A` | Gclass rejected the live class before the split |

## Decision table (one boot, one reading)

| observation after the armed stimulus | conclusion | next |
| --- | --- | --- |
| **C3 > 0, g1 id13 delta > 0, page golden:1, mask 0** | **PASS** - the client-origin split-8 frames can be redirected and delivered | record; the F1's frame filter works on the live class; the follow-up is the un-armed subset (deselect/cleanup) and the C4 cases |
| C3 > 0, g1 id13 = 0, ring `0x8A5`/`0x822`/`0x49F`/`0x4B3` | the redirect ran but the vendor delivery route rejected the frames | the named gate is the next decode (module ctx / dest nibble); the split filter is not the blocker |
| C3 = 0, C2 > 0, ring `0x6FC` | the frames reached the filter but were not redirected | the arm write was not observed by the device CPU (cache/visibility) or no client-request subtype was in the D2-reject set; check `C4` and the arm readback; the follow-up is an uncached arm path |
| C3 = 0, C4 > 0 | armed, but every frame failed the management/type test | the FC-byte discriminator needs the live subtype mix (record it; the next design widens or re-keys the whitelist) |
| C0 = 0 and C5 = 0 through the whole boot | no frame traversed the split at all | the stimulus did not reach the split (AP not beaconing / no frames); re-roll a beaconing boot, no new patch |
| C1 moves during the armed window and C3 does not | the frames are D2-accepted and stayed vendor | by design (PD8 regression guard); the split is the vendor's consumption path for these frames |
| id20/21 move after arming | the local consumer ran on a frame the filter should have caught | record; the FC/subtype or D2 model needs re-derivation |
| page degraded / mask != 0 after the AP phase or the stimulus | the known AP-phase variance, or the residual split-8 delivery fault | STOP, record the staged frame, disarm + power-cycle, roll back to PD4 |

## Abort / rollback / safety

* **Rollback is a load-line change:** PD11 is a new file; PD4 stays on the box. Reboot or
  reload with `fw_path=hi_wifi/FIRMWARE.PD4.bin`. The arm cell is cleared by the power
  cycle (the image is RAZ there), and H7's disarm is belt-and-braces.
* One coherent boot per tuple; one load attempt; no retries with another image or value;
  a failed read is recorded and stops the step.
* The only device writes are the sanctioned createland W2 heads and the PD11 arm byte
  (both read back). Never write CA `0x400392F0`; never read the RC misc window
  (`0x10161000`-class); never write the class config register (the W3 line is closed);
  never write the log ring; never write the counters.
* UART is read-only (never write the tty). Never `rmmod` after the CPU release. No blind
  flash, no partition write.
* No vendor binary, firmware byte or secret leaves the machine; the artifact and its logs
  stay under `/home/shibbityshwab/fwpatch11/`.
