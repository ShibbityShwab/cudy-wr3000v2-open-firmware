# FIRE-RECIPE-PD5C - the arm-gated class fix: open Gclass, stamp class 1, keep the funnel

**Lane:** wifi-rx-post-class. HOST-ONLY lane: this document is the procedure only. The
Lead fires, with a human at the bench, `tools/bench-link.sh` PASS and the recovery door
READY (`tools/recovery-card.sh`). The fire **only loads a firmware file** plus **one
host-window arm write** (the same classic `bar0write3` path the W2 heads use). No flash,
no partition write. One coherent boot per tuple; no retries.

**Goal:** the live class the boot carries is **0/3** (the PD9/PD11 witness counters never
fired with the cave armed, so the frames never reach the split). The **Gclass gate at
`0xB9864` drops class 0/3 with no counter, before the normalization** - so the class-1
stamp at `0xB99CC` cannot run on its own (it is downstream of the drop). PD5C therefore:

1. **opens Gclass - arm-gated** (CA `0xB9864` -> a cave that, unarmed, replicates the
   vendor `{0,3}` drop instruction-for-instruction, and, armed, accepts every class);
2. **stamps the class to 1 - arm-gated** (CA `0xB99CC` -> a cave that, unarmed,
   replicates the vendor pass-through, and, armed, writes the vendor management class 1
   into `rxinfo[8]`, so **both vendor `class==1` compares pass naturally** - no PD5B
   compare is patched);
3. carries the **PD9 delivery-funnel counters** along (8 stage counters), so the same
   boot is decisive even on a negative.

**Before the arm the image is behaviourally identical to PD4** (both caves replicate the
vendor instructions; the counters only count). That is the PD8 lesson applied: nothing
is re-routed at boot/AP time.

**PASS = host g1 id13 > 0 after the arm + the auth stimulus, page golden:1 / mask 0.**
**Negative = read the funnel counters: the first stage that does not move names the
remaining gate.**

## The artifact to push

| item | path / value |
| --- | --- |
| local artifact | `/home/shibbityshwab/fwpatch13/FIRMWARE.PD5C.bin` |
| sha256 / size | **`470dfd536bebc4c698f837b7acfdd2547e2c0caa00fe941894a6c3ef31351c11`** / 928,920 B |
| recipe (tracked) | `opensource/docs/incoming/wifi-rx-post-class/PD5C-FUNNEL.recipe.json` (12 segments) |
| base | PD4 `cfe24bfb...3037b1` |
| box target | `/lib/firmware/hi_wifi/FIRMWARE.PD5C.bin` (ADD it; never overwrite `.PD4.bin` / `.PD5B-MGMT.bin` / `.PD9.bin` / `.bin`) |
| rollback base (already on the box) | `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`, sha256 `cfe24bfb...3037b1` |

## The addresses this fire uses (all identity window: phys = CA + 0x406B8000)

| item | CA | phys | meaning |
| --- | ---: | ---: | --- |
| **arm cell** | 0x108390 | **0x407C0390** | 1 byte; write `0x5A` to arm the class caves |
| funnel counters S0..S7 | 0x108318 | **0x407C0318** | 8 bytes (2 dwords): S0 0x318, S1 0x319, S2 0x31A, S3 0x31B, S4 0x31C, S5 0x31D, S6 0x31E, S7 0x31F |
| delivery log level S0..S7 | - | - | S0 reached the delivery route, S1 passed the ctx gate, S2 passed the enqueue, S3 rxinfo-NULL drop, S4 G8 drop, S5 G7 drop, S6 reached the post, S7 post failed |

## H0 - host preconditions (read-only)

```
uname -r                                            # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                               # page 0x86807FEF / state 1 / mask 0
sha256sum /lib/modules/6.18.60/hi5622_wifi.ko       # the accepted driver - 68 params
modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'
cd /home/shibbityshwab/fwpatch13 && sha256sum FIRMWARE.PD5C.bin
   # 470dfd536bebc4c698f837b7acfdd2547e2c0caa00fe941894a6c3ef31351c11
```

STOP if the sha/size/param count differs. **H1 must start from a fresh power cycle**
(the PD11 fire preceded this one; do not carry its state).

## H1 - fresh power cycle, push, ONE load (no retry)

```
power-cycle the box (recovery door armed, human present)
scp /home/shibbityshwab/fwpatch13/FIRMWARE.PD5C.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD5C.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD5C.bin
    # 470dfd536bebc4c698f837b7acfdd2547e2c0caa00fe941894a6c3ef31351c11
```

**The 2.4 load line = the accepted R5 line, byte-for-byte except `fw_path`:**

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD5C.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
iw reg set US
iw phy phy0 interface add wlan0 type __ap
cat $D/boot $D/status                      # 0x86807FEF / 1 / 0
```

## H2 - the createland preconditions (bar0write3), then C2

```
D=/sys/bus/pci/devices/0000:00:00.0
bar0read3 0x821E90        # D1: open -> skip W1; 0 -> plant W1 = 0x00017028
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

## H3 - the 2.4 AP (cudy-ap-test-he) - UNARMED

```
ip link set wlan0 up
sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
/usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log
```

Wait for `AP-ENABLED` and the 2.4 beacon on air (the host scan sees
`cudy-ap-test-he`), no client. **Page golden:1 / mask 0 throughout - while unarmed the
image runs exactly like PD4.**

## H4 - the pre pack (read-only) + THE ARM

```
bar0read3 0x407C0390      # the arm cell: expect 0x00000000 (unarmed)
bar0read3 0x407C0318      # S0..S3 (may be non-zero: boot/AP frames cross the route)
bar0read3 0x407C031C      # S4..S7
bar0read3 0x4082D8B0      # P24 band0 +0xCC0..+0xCC3
bar0read3 0x4082D8B4      #      +0xCC4..+0xCC7 (+0xCC5 = the G8 counter)
bar0read3 0x4082D8B8      #      +0xCC8..+0xCCB
bar0read3 0x40831290      # P-g1: g1 item[13].stats
bar0read3 0x40829FB4      # P-dest0
bar0read3 0x40829C30      # P-q0 notifier (expect 0x00171E1C)
bar0read3 0x407D081E      # log-ring offset (best effort; valid iff <= 0x650)
bar0read3 0x407D0820      # log-ring count
```

**THE ARM (the only write in this pack):**

```
bar0write3 0x407C0390 0x5A          # one u32 write; the low byte is the arm flag
bar0read3  0x407C0390               # EXPECT 0x0000005A. If it does not read back 0x5A:
                                    #   the arm cell is not host-writable -> STOP (the
                                    #   class caves stay unarmed = PD4 behaviour; no
                                    #   learning), record and roll back.
```

The arm cell is a plain DRAM byte in the PD4 zero gap: the firmware reads it on every
Gclass/stamp pass (a `ldrb`), nothing else touches it. **Arm only after AP-ENABLED, so
the boot/AP frames keep the vendor protection.**

## H5 - the stimulus + the decisive reads

1. The laptop auth burst at the AP (the standard F1 stimulus; bounded 10 x 0.4 s).
2. **THE DECISIVE READ: the host g1 id13 count** (D2H catalogue) and the page/mask.
3. **The funnel deltas** (`0x407C0318` / `0x407C031C`, pre vs post).
4. **The wrong-image check:** g1 id0x14 (20) / id0x15 (21) must stay 0 (no split patch
   is in PD5C; these are the split-8 alternate reports).
5. **The cross-check:** the D2H catalogue **g4 id0** messages are the firmware log
   records (`0x40C70` posts the log ring via `0x102760`; header group 4 / id 0 per
   `0x40C48`; each record has magic `0x17E` at +0 and the **log id at +0xE**). Decode
   the g4 id0 payloads pre/post: they name the gate (`0x984`, `0x8A5`, `0x7D7`,
   `0x48C`, `0x497`, `0x49F`, `0x4B3`, ...).
6. P24 + P-g1 deltas.

## H6 - dispose the arm

The arm cell is in DRAM only; a reboot clears it. No un-arm needed.

## Decision table

| g1 id13 | funnel deltas | conclusion |
| --- | --- | --- |
| **> 0**, golden:1, mask 0 | S0..S2 move, S6 moves | **PASS - the F1 delivers.** The live class was 0/3 and the arm-gated Gclass open + the class-1 stamp is the fix path (as a research image; the clean fix is the vendor class programming) |
| 0 | all S = 0 | the arm did not take (check the arm readback) or the frames still die **before** the delivery route (the pre-class gates S3/S4/S5, the P gates, `0x27`, or Gmgmt#1 with the stamped class) - read the g4 id0 logs |
| 0 | S0 = 0 | same as above: no frame reached the delivery route |
| 0 | S0>0, S1=0 | the module-context gate (`0xFE578` returned 0) |
| 0 | S0>0, S1>0, S2=0 | the enqueue `0x914CC` failed (its log ids 0x7D7/0x7F8/0xD52 name the reason in the g4 id0 records) |
| 0 | S2>0, S3>0, S6=0 | the per-frame rxinfo-NULL gate (0x48C) |
| 0 | S2>0, S4>0, S6=0 | the G8 len cap (0x497; band+0xCC5 also moves) |
| 0 | S2>0, S5>0, S6=0 | G7 (the dest resolver `0xBC524` returned 0) |
| 0 | S6>0, S7>0 | the post failed (0x4B3) |
| 0 | S6>0, S7=0 | the post returned 0: check P-g1 - if `item[13].stats` moved, the NULL-notifier silent exit is the suspect |
| boot not golden / AP fails | - | the class caves are the only new armed code: the image was unarmed before the arm, so a failure BEFORE the arm is not the class patch - record, power-cycle, roll back to PD4 |

## Abort / rollback / safety

* **Rollback is a load-line change** (PD4 stays on the box). The arm cell is volatile.
* While unarmed, PD5C's class machinery replicates the vendor behaviour exactly (KAT
  asserted); the only always-on addition is the PD9 funnel instrumentation (behaviour
  preserving, counters only).
* **Risk of the armed state:** class-0/3 descriptors (which the vendor drops as
  unclassified/invalid) are admitted into the post path for the duration of the test;
  the downstream gates (length, window family, module, dest, post) still validate, and
  the stamp makes every admitted frame carry the vendor management class. This is a
  one-boot diagnostic, not a shippable fix.
* Never write CA `0x400392F0`; never read the RC misc window; do not write the class
  config register (W3 closed); do not write any address except the arm cell.
* One coherent boot per tuple; one load attempt; no retries with another image or value.
* No vendor binary, firmware byte or secret leaves the machine; the artifact and its
  logs stay under `/home/shibbityshwab/fwpatch13/`.
