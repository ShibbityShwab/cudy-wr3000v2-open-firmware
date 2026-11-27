# FIRE-RECIPE-PD9 - the delivery-funnel instrument: name the drop gate in one boot

**Lane:** wifi-rx-post-class. HOST-ONLY lane: this document is the procedure only. The
Lead fires, with a human at the bench, `tools/bench-link.sh` PASS and the recovery door
READY (`tools/recovery-card.sh`). The fire **only loads a firmware file**: no flash, no
partition write, no register write. One coherent boot per tuple; no retries.

**Goal:** after PD5B (negative: g1 id13 = 0, page golden:1 / mask 0) and PD8 (unsafe:
the unconditional split force degraded the box), PD9 is the **instrument**: PD5B plus a
register-preserving trampoline on eight call sites of the delivery route, each
incrementing a per-stage 8-bit counter and then **tail-calling the original callee**.
Nothing is re-routed - every patched call still calls exactly what it called before,
with the same arguments and return value - so the image behaves like the stable PD5B
and one boot shows **where the host-bound frames stop**.

**PASS (the F1 fix) = host g1 id13 > 0 with page golden:1 / mask 0.**
**The diagnostic result = the eight stage-counter deltas** (the first counter that does
not move names the gate).

## The artifact to push

| item | path / value |
| --- | --- |
| local artifact | `/home/shibbityshwab/fwpatch9/FIRMWARE.PD9.bin` |
| sha256 / size | **`4bdc73b4107f6ae1ed7eb994c350ecfd7f965991969919fab449b62105cdb771`** / 928,920 B |
| recipe (tracked) | `opensource/docs/incoming/wifi-rx-post-class/PD9-FUNNEL.recipe.json` (11 segments) |
| base | PD4 `cfe24bfb...3037b1` (the same base as the PD5B/PD8 fires) |
| delta vs the **stable fired PD5B** | **106 bytes in 9 windows**: the 8 four-byte trampoline sites + the 96-byte cave |
| box target | `/lib/firmware/hi_wifi/FIRMWARE.PD9.bin` (ADD it; never overwrite `.PD4.bin` / `.PD5B-MGMT.bin` / `.PD8.bin` / `.bin`) |
| rollback base (already on the box) | `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`, sha256 `cfe24bfb...3037b1` |

**This is a diagnostic image, not a shippable fix:** it keeps the non-vendor class-7
acceptance (PD5B). Retire it after the diagnostic boot; roll back to PD4.

## What the instrument is (and why it is the safe option)

* **The eight stages** (CA of the site -> what it counts):
  | stage | site | counts |
  | ---: | ---: | --- |
  | S0 | 0xBA07E | frames that **reached the delivery route** (the module-context resolution call) |
  | S1 | 0xBA092 | frames that **passed the module-context gate** (the host-list enqueue call) |
  | S2 | 0xBA0C0 | frames that **passed the enqueue** (the per-frame loop pop) |
  | S3 | 0xBA0DC | **per-frame rxinfo-NULL drops** (log 0x48C) |
  | S4 | 0xBA120 | **G8 len-cap drops** (log 0x497; band+0xCC5 moves too) |
  | S5 | 0xBA13E | **G7 dest-resolver drops** (log 0x49F) |
  | S6 | 0xBA17A | frames that **reached the g1 id13 post** (0x102760) |
  | S7 | 0xBA186 | **post failures** (log 0x4B3) |
* **The cave** is in the PD4 zero static-data gap at CA `0x1082C0` (outside both boot
  memsets; PD4's own cave is at `0x108240` and is not touched). Per call: push the two
  argument registers, `ldrb/adds/strb` one byte of the stage counter, look the original
  callee up in an 8-entry table, pop the arguments, `bx` the callee (tail-call: the
  callee sees the original stack and link register). **The cave never calls anything**,
  so it cannot change the stack alignment the callee sees.
* **The counters** are CA `0x108318..0x10831F` -> **phys `0x407C0318..0x407C031F`**
  (identity window: phys = CA + 0x406B8000). They are bytes; read the two dwords and
  split them: S0 = 0x407C0318, S1 = 0x407C0319, S2 = 0x407C031A, S3 = 0x407C031B,
  S4 = 0x407C031C, S5 = 0x407C031D, S6 = 0x407C031E, S7 = 0x407C031F.

## H0 - host preconditions (read-only)

```
uname -r                                            # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                               # page 0x86807FEF / state 1 / mask 0
sha256sum /lib/modules/6.18.60/hi5622_wifi.ko       # the accepted driver (unchanged):
   # W3-KNOB 0e237c62... (388,724 B) or beaconfix3 32b1655c... (386,308 B) - 68 params
modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68
cd /home/shibbityshwab/fwpatch9 && sha256sum FIRMWARE.PD9.bin
   # 4bdc73b4107f6ae1ed7eb994c350ecfd7f965991969919fab449b62105cdb771
```

STOP if the sha/size/param count differs. **H1 must start from a fresh power cycle**
(the PD8 fires degraded the box; do not carry that state).

## H1 - fresh power cycle, push, ONE load (no retry)

```
power-cycle the box (recovery door armed, human present)
scp /home/shibbityshwab/fwpatch9/FIRMWARE.PD9.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD9.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD9.bin
    # 4bdc73b4107f6ae1ed7eb994c350ecfd7f965991969919fab449b62105cdb771
```

**The 2.4 load line = the accepted R5 line, byte-for-byte except `fw_path`:**

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD9.bin wifi_block_path=hi_wifi/wifi_block.bin \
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

Then the proven boot ladder on endpoint 0000 ONLY (prepare/upload/verify/seed/hcc_arm/
hcc_loop/release, release **0x5A5A only**), then **the interface add BEFORE the C2
pair**:

```
for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
ls /sys/class/ieee80211/                   # exactly phy0
iw reg set US
iw phy phy0 interface add wlan0 type __ap
cat $D/boot $D/status                      # 0x86807FEF / 1 / 0
```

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
echo 1 > $D/h2d_ctx_create            # C2 TYPE 1
echo 1 > $D/h2d_txq_sync72
cat $D/h2d_status                     # phase=ACTIVE ok=2 timeout=0 refused=0
bar0read3 0x834458                    # N1 EXPECT 0x00000004 = body4 {4,0,0,0}
```

If N1 is not 4: read D1 again; if D1 is open and body4 is still 0, STOP.

## H3 - the 2.4 AP (cudy-ap-test-he)

```
ip link set wlan0 up
sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
/usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log
```

Wait for `AP-ENABLED` and the 2.4 beacon on air (the host scan sees
`cudy-ap-test-he`), no client. Page golden:1 / mask 0 throughout.

## H4 - the instrument validation (read-only; before any stimulus)

```
bar0read3 0x407C0318      # S0..S3 (u32)
bar0read3 0x407C031C      # S4..S7 (u32)
```

* **A valid read must not be `0xffffffff`** (that is a window miss: record and stop; the
  instrument is not observable).
* The counters may be **non-zero before the burst** (boot/AP-time frames also cross the
  delivery route); the verdict uses the **pre/post deltas**, not the absolute values.

Then the rest of the pre pack (read-only):

```
bar0read3 0x4082D8B0      # P24 band0+0xCC0..0xCC3
bar0read3 0x4082D8B4      #      +0xCC4..0xCC7 (carries +0xCC5 = the G8 counter)
bar0read3 0x4082D8B8      #      +0xCC8..0xCCB
bar0read3 0x4082D8BC      #      +0xCCD/+0xCCE/+0xCCF (+0xCCC = fwd-prep fail, +0xCCD = report alloc fail)
bar0read3 0x40831290      # P-g1: g1 item[13].stats
bar0read3 0x40829FB4      # P-dest0: 6 words
bar0read3 0x40829C30      # P-q0: q0+0xC0 notifier, expect 0x00171E1C
bar0read3 0x403B82CC      # P-class-A2 (informational)
# the log ring (best effort): offset u16 0x407D081E, count u8 0x407D0820, ring 0x407D01CE..0x407D081E
```

## H5 - the stimulus + the decisive reads

1. The laptop auth burst at the AP (the standard F1 stimulus; bounded 10 x 0.4 s).
2. **THE DECISIVE READ: the eight counter deltas** (repeat `0x407C0318` / `0x407C031C`).
3. **The delivery:** the host g1 id13 count (D2H catalogue); page/mask.
4. **The wrong-image checks:** g1 id0x14 (20) / id0x15 (21) must stay 0 (they are the
   split-8 alternate reports - absent on the PD5B/PD9 lineage; if they appear the box is
   not running PD9).
5. **The cross-check:** the D2H catalogue **g4 id0** messages are the firmware log
   records (`0x40C70` posts the log ring via `0x102760`; the log header is group 4,
   id 0 - `0x40C48`; each record has magic `0x17E` at +0 and **the log id at +0xE**).
   Decode the g4 id0 payloads pre/post: they name the drop with the ids of TABLES T4
   (`0x8A5`, `0x7D7`/`0x7F8`/`0xD52`, `0x48C`, `0x497`, `0x49F`, `0x4B3`).

## H6 - post reads (repeat H4's counter reads + P24 + P-g1)

Compute the deltas: S0..S7, g1 id13, id20/21, P24 bytes, P-g1, and the ring/g4 id0 ids.

## Decision table (deltas over the burst)

| S0 | S1 | S2 | S3 | S4 | S5 | S6 | S7 | conclusion | next |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 0 | - | - | - | - | - | - | - | **no frame reached the delivery route**: the drop is pre-split (S3/S4/S5, the P gates, Gmgmt#1 or Gclass) | the class/PRE diagnostic (instrument the pre-class gates); the split is excluded (no id20/21) |
| >0 | 0 | - | - | - | - | - | - | **the module-context gate** at 0xBA07E dropped (0xFE578 returned 0 - log 0x8A5) | report; the frame's `rxinfo[6]` / the arena table |
| >0 | >0 | 0 | - | - | - | - | - | **the enqueue 0x914CC failed** (its internal log ids 0x7D7/0x7F8/0xD52/0x7E3/0xD32 name the reason via the ring / g4 id0) | report; fix the module state the enqueue needs |
| - | - | >0 | >0 | - | - | 0 | - | **the per-frame rxinfo-NULL gate** (0x48C) | report; the frame node's rxinfo |
| - | - | >0 | - | >0 | - | 0 | - | **G8 len-cap** (0x497; band+0xCC5 also moves) | frame-length programming (not the class) |
| - | - | >0 | - | - | >0 | 0 | - | **G7 dest resolver** (0x49F): `0xBC524(rxinfo[6])` returned 0 | report; the module/dest table |
| - | - | >0 | - | - | - | >0 | **>0** | **the post failed** (0x4B3) | re-check P-dest0/P-q0; the D2H channel |
| - | - | >0 | 0 | 0 | 0 | >0 | 0 | **the post returned 0 but no g1 id13**: the NULL-notifier silent exit (S8) - check P-g1: if `item[13].stats` moved, the message was enqueued and the notifier/wake is the suspect | the wake path (customer0 flag / 0xC2A54) |
| - | - | >0 | - | - | - | >0 | 0 | **the post returned 0 and no id13, P-g1 did NOT move**: the post's group/queue resolver failed before the stats (log 0x189) | P-dest0/P-q0 |
| any | any | any | any | any | any | any | any | **g1 id13 > 0, golden:1/mask 0** | **PASS - the F1 delivers**; record and close the RX gate (the class acceptance + the delivery route are both required) |
| all 0 and P24 (+0xCC0/+0xCC1) moved | | | | | | | | the stimulus reached the MAC but no host-bound frame crossed the delivery route | pre-split diagnostic |

**If the boot is not golden:1 / mask 0 or the AP fails:** the instrument is the suspect
(it is the only new code). Record the mask/page, power-cycle, and fall back to the
*no-patch* reads (the log ring + the g4 id0 decode) on PD5B. Do not re-fire PD9.

## Abort / rollback / safety

* **Rollback is a load-line change:** PD9 is a new file; PD4/PD5B stay on the box.
  Reboot or reload with `fw_path=hi_wifi/FIRMWARE.PD4.bin`.
* The instrument adds **no control-flow change**: every patched call still calls its
  original callee with the same arguments and return value; the only new writes are the
  eight counters at CA 0x108318 (inside the PD4 zero gap, which nothing else reads).
  It does **not** patch the split (`0xB9D1E`) - PD8's unconditional split force is
  absent and remains out of bounds.
* One coherent boot per tuple; one load attempt; no retries with another image or
  value; a failed read is recorded and stops the step.
* Never write CA `0x400392F0`; never read the RC misc window; do not write the class
  config register (W3 closed); do not write the counters or the log ring.
* No vendor binary, firmware byte or secret leaves the machine; the artifact and its
  logs stay under `/home/shibbityshwab/fwpatch9/`.
