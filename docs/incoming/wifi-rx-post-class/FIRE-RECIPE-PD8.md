# FIRE-RECIPE-PD8 - the split force: does forcing the delivery branch make the F1 deliver?

**Lane:** wifi-rx-post-class. HOST-ONLY lane: this document is the procedure only. The
Lead fires, with a human at the bench, `tools/bench-link.sh` PASS and the recovery door
READY (`tools/recovery-card.sh`). The fire **only loads a firmware file**: no flash, no
partition write, no register write. One coherent boot per tuple; no retries.

**Goal:** one boot answers the question PD5B left open - **is the `0xB9D16`/`0xB9D1E`
destination-split the last gate?** PD8 = the fired PD5B diagnostic **plus** the split
force: the `cmp r3,#8` of the `rxinfo[0x15]` bits 2-3 test becomes `cmp r3,#0xF`, a
value the preceding `and #0xC` mask can never produce, so the `bne.w` at `0xB9D20`
(the delivery route) is **always** taken and the fall-through into the alternate host
report (`0xB9D24` -> the g1 id0x14/0x15 messages at `0xBD738`) is dead.

**PASS = host g1 id13 > 0 after the auth stimulus, page golden:1 / mask 0.**
If g1 id13 stays 0 the split is not the blocker and the log ring names the real drop.

## The artifact to push

| item | path / value |
| --- | --- |
| local artifact | `/home/shibbityshwab/fwpatch8/FIRMWARE.PD8.bin` |
| sha256 / size | `bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd` / 928,920 B |
| recipe (tracked) | `opensource/docs/incoming/wifi-rx-post-class/PD8-SPLIT.recipe.json` |
| base | PD4 `cfe24bfb...3037b1` (the same base the PD5B fire used) |
| delta vs the fired PD5B | **one opcode byte, file `0x79D1E`** (KAT-asserted) |
| box target | `/lib/firmware/hi_wifi/FIRMWARE.PD8.bin` (ADD it; never overwrite `FIRMWARE.bin` / `.PD4.bin` / `.PD5-CLASS.bin` / `.PD5B-MGMT.bin`) |
| rollback base (already on the box) | `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`, sha256 `cfe24bfb...3037b1` |

**This is a diagnostic image, not a shippable fix:** it suppresses the firmware's
alternate host-report route (g1 id0x14/0x15) for split-8 frames and keeps the
non-vendor class-7 acceptance. Retire it after the diagnostic boot; roll back to PD4.

## H0 - host preconditions (read-only)

```
uname -r                                            # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                               # page 0x86807FEF / state 1 / mask 0
sha256sum /lib/modules/6.18.60/hi5622_wifi.ko       # the accepted driver (unchanged):
   # W3-KNOB 0e237c62... (388,724 B) or beaconfix3 32b1655c... (386,308 B) - 68 params
modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68
cd /home/shibbityshwab/fwpatch8 && sha256sum FIRMWARE.PD8.bin
   # bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd
```

STOP if the sha/size/param count differs. **H1 must start from a fresh power cycle**
(the PD5B fire preceded this one; the box must not carry its state).

## H1 - fresh power cycle, push, ONE load (no retry)

```
power-cycle the box (recovery door armed, human present)
scp /home/shibbityshwab/fwpatch8/FIRMWARE.PD8.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD8.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD8.bin
    # bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd
```

**The 2.4 load line = the accepted R5 line, byte-for-byte except `fw_path`:**

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD8.bin wifi_block_path=hi_wifi/wifi_block.bin \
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

Then the proven boot ladder on endpoint 0000 ONLY (prepare/upload/verify/seed/
hcc_arm/hcc_loop/release, release **0x5A5A only**), then **the interface add BEFORE the
C2 pair**:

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

## H4 - the pre pack (read-only; one pass)

1. **P0 baseline:** the host D2H catalogue - ready pair + heartbeat; **record the
   g1 id13 count AND the g1 id0x14 (20) / g1 id0x15 (21) counts** (the alternate
   route's reports; the PD5B boot must be re-checked for them - see the note below).
2. **P-class-A2:** `bar0read3 0x403B82CC` (informational; the class word is unchanged).
3. **P24:** `bar0read3 0x4082D8B0 .. 0x4082D8BC` (band0+0xCC0..0xCCF).
4. **P-g1:** `bar0read3 0x40831290` (item[13].stats).
5. **P-dest0:** `bar0read3 0x40829FB4` (6 words, expect `{0,0x103FB8,0x171B70,0x171E1C,0x171F54,0x171FA8}`).
6. **P-q0:** `bar0read3 0x40829C30` (q0+0xC0 notifier, expect `0x00171E1C`).
7. **P-chip:** `bar0read3 0x40814A66` (u8 chip0+0x5E).
8. **L-ring pre:** `bar0read3 0x407D081E` (u16 log-ring offset; valid iff `<= 0x650`),
   `bar0read3 0x407D0820` (u8 count), then the 0x650-byte ring at
   `0x407D01CE..0x407D081E`. **Record it; it is best-effort** (a window miss is
   recorded, not retried).

## H5 - the stimulus + the decisive read

1. The laptop auth burst at the AP (the standard F1 stimulus; bounded 10 x 0.4 s).
2. **THE DECISIVE READ: host g1 id13 count > 0?** (D2H catalogue.)
3. **The alternate-route check: g1 id0x14 (20) / g1 id0x15 (21) counts.** Under PD8
   these must NOT appear for split-8 frames; if they do, the loaded image is not PD8.
4. Page / mask: `cat $D/boot $D/status` + the mask CA 0x40008 read. Any mask != 0 ->
   standard abort (record mask, no further stimulus, power-cycle).

## H6 - post reads (repeat H4's P24, P-g1, L-ring)

Compute: the g1 id13 delta, the id20/21 deltas, the P24 byte deltas, the P-g1 delta,
and decode the **new records in the log ring** (record magic `0x17E` at +0, log id at
+0xE; the delivery-route ids vs the alternate-route ids).

## Decision table

| g1 id13 | ring (new ids) | conclusion | next |
| --- | --- | --- | --- |
| > 0, golden:1, mask 0 | (no class/split/route drop id) | **PASS - the destination-split WAS the last gate.** The F1 needs the class acceptance AND the delivery-route forced | record; the fix path = PD8's two elements as the research image, or restore class-1 semantics + the vendor's split programming |
| 0 | **0x8A5 / 0x822** | the split was not the blocker: the delivery route fails at the module context / enqueue | report; the classgate3-C6 branch; check P-dest0/P-q0 and the module id (`rxinfo[6]`) |
| 0 | **0x49F** | the split was not the blocker: G7 (dest resolver `0xBC524` returned 0) | report; classgate S6 |
| 0 | **0x497** (+0xCC5 moves) | G8 frame-length cap | not the class; frame-length programming |
| 0 | **0x4B3** | the post `0x102760` failed | re-check P-dest0/P-q0; the D2H channel |
| 0 | **0xA6A** | the class acceptance did not take: the live class is 0/3 (Gclass) | verify the loaded image (sha); branch B2 |
| 0 | **0x984 / 0x6ED** | the PD5B compares did not take (stale image) | verify the loaded image + the boot log fw identity; no further patch |
| 0 | **0x6FC / 0x62F / 0x660** | the alternate route still ran -> the split force did not take (wrong image) OR the frames reach it by another call site | verify the loaded image; stop and re-decode |
| any | ring unreadable (P3 window miss) | inconclusive for the site | fall back to P24 + P-g1 + the id20/21 catalogue; record |

**The note the PD5B readout needs:** because the split-8 route *posts* g1 id0x14/0x15
(not a drop), a PD5B boot with "0 g1 id13" may still have shown `id0x14/0x15 > 0` after
the stimulus. If the PD5B boot's catalogue was not dumped with those ids, the split
hypothesis is not yet excluded - PD8 is the direct test either way.

## Abort / rollback / safety

* **Rollback is a load-line change:** PD8 is a new file; PD4 stays on the box. Reboot
  or reload with `fw_path=hi_wifi/FIRMWARE.PD4.bin`.
* One coherent boot per tuple; one load attempt; no retries with another image or
  value; a failed read is recorded and stops the step.
* Never write CA `0x400392F0`; never read the RC misc window (host 0x10160000-class /
  firmware 0x4016xxxx); do not write the class config register (the W3 line is closed);
  do not write the log ring.
* The diagnostic image is retired after the test: it keeps a non-vendor class
  acceptance and suppresses the alternate reports.
* No vendor binary, firmware byte or secret leaves the machine; the artifact and its
  logs stay under `/home/shibbityshwab/fwpatch8/`.
