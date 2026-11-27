# FIRE-NOTE-PD8B - the conditional split test: reroute only the frames the vendor local path rejects

**Lane:** wifi-rx-post-class. **HOST-ONLY lane: this is the fire procedure only.** The Lead
fires with a human at the bench, `tools/bench-link.sh` PASS and the recovery door READY
(`tools/recovery-card.sh`). The fire **only loads a firmware file**: no flash, no partition
write, no register write. One coherent boot per tuple; one load attempt; no retries.

**Read this first - not the primary next step.** PD8B is the *conditional* replacement for the
retired PD8, for the case where a live split test is still wanted. The recommended first fire
is **read-only**: PD5B (or PD4) + the full host D2H catalogue (g1 id13 **and** g1 id0x14/0x15)
+ a decoded log ring - see [PD8-BOOT-SAFETY.md](PD8-BOOT-SAFETY.md) section 4. That pass costs
zero patch risk and decides whether the split hypothesis is even live. Do not fire PD8 again.

**Why PD8B is the safe conditional:** the vendor split at `CA 0xB9D1E` (`cmp r3,#8`) is
**unchanged**, so a split-8 frame still enters the vendor's local management-consumption path.
The single edit is the D2-reject edge: `CA 0xB9D54` `bne.w 0xB9E9E` (vendor: `log 0x6FC` then
drop) becomes `bne.w 0xB9EAA` (delivery entry). A frame is rerouted only when it
(a) selected the split (dest bits 2-3 == 8), (b) passed the two class compares, and (c) has the
D2 field bits 4-6 != `0x40` - i.e. **the vendor path itself rejected it**. Every frame the
vendor consumes locally (`D2 == 0x40`) keeps its vendor route. That removes the PD8 side
effect (stealing vendor-consumed management frames during the boot/AP window).

## The artifact to push

| item | path / value |
| --- | --- |
| local artifact | `/home/shibbityshwab/fwpatch8/FIRMWARE.PD8B.bin` |
| sha256 / size | `55de6153bde8f568f91ea18933829ae47821fee9ebea36799195b3100b5f48e2` / 928,920 B |
| recipe (tracked) | [PD8B-CONDITIONAL.recipe.json](PD8B-CONDITIONAL.recipe.json) |
| base | PD4 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |
| delta vs the fired PD5B | **one byte, file `0x79D56`** (the retargeted branch byte; KAT-asserted) |
| delta vs PD8 | the PD8 split-force byte `0x79D1E` is **reverted** to the vendor `cmp r3,#8`; the D2 branch is retargeted |
| box target | `/lib/firmware/hi_wifi/FIRMWARE.PD8B.bin` (ADD it; never overwrite `FIRMWARE.bin` / `.PD4.bin` / `.PD5B-MGMT.bin` / `.PD8.bin`) |
| rollback base (on the box) | `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`, sha256 `cfe24bfb...3037b1` |

**Diagnostic image, not a shippable fix.** Retire it after the boot; roll back to PD4.

## H0 - host preconditions (read-only)

```
uname -r                                             # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                                # page 0x86807FEF/7/2/0xABCD, state 1, mask 0
sha256sum /lib/modules/6.18.60/hi5622_wifi.ko        # the accepted driver (unchanged; 68 params)
cd /home/shibbityshwab/fwpatch8 && sha256sum FIRMWARE.PD8B.bin
   # 55de6153bde8f568f91ea18933829ae47821fee9ebea36799195b3100b5f48e2
```

STOP if the sha/size/param count differs. **H1 must start from a fresh power cycle** (the box
was last left on a degraded PD8 boot - do not carry its state).

## H1 - fresh power cycle, push, ONE load

```
power-cycle the box (recovery door armed, human present)     # clears the degraded state
scp /home/shibbityshwab/fwpatch8/FIRMWARE.PD8B.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD8B.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD8B.bin
   # 55de6153bde8f568f91ea18933829ae47821fee9ebea36799195b3100b5f48e2
```

**The 2.4 load line = the accepted R5 line, byte-for-byte except `fw_path`** (same line as
[FIRE-RECIPE-PD8.md](FIRE-RECIPE-PD8.md); the only change is the firmware file):

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD8B.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
cat $D/boot $D/status                      # MUST still be 0x86807FEF / 7 / 2 / 0xABCD, state 1, mask 0
```

**Stop rule:** if the handshake page is not the golden value here, or the mask is nonzero,
record it and STOP - that is the known boot variance (not PD8B; PD8B's split edit cannot run
before frames flow). Power-cycle and retry once at most; no image or value retries.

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
echo 1 > $D/h2d_ctx_create            # C2 TYPE 1 (type 1 only; type 3 breaks the mask - LESSONS)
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

Wait for `AP-ENABLED` and the 2.4 beacon on air (host scan sees `cudy-ap-test-he`), no client.
**PD8B's expected boot/AP behaviour is the PD5B behaviour**: golden page:1 / mask 0 throughout
and the AP enables. A degraded page here = the AP-phase variance; STOP and record.

## H4 - the pre pack (read-only; one pass)

1. **P0 catalogue baseline:** the host D2H catalogue - ready pair + heartbeat; **record the
   g1 id13 count AND the g1 id0x14 (20) / g1 id0x15 (21) counts.** This is the datum the PD5B
   readout missed; without it the split hypothesis is not decidable.
2. **Delivery-route readiness (the preconditions the Post and the queue need):**
   `bar0read3 0x40829FB4` (dest0 record 6 words; expect
   `{0, 0x103FB8, 0x171B70, 0x171E1C, 0x171F54, 0x171FA8}`),
   `bar0read3 0x40829C30` (q0+0xC0 notifier; expect `0x00171E1C`),
   `bar0read3 0x403B82CC` (RC class word, informational).
3. **P24:** `bar0read3 0x4082D8B0 .. 0x4082D8BC` (band0+0xCC0..0xCCF).
4. **P-g1:** `bar0read3 0x40831290` (item[13].stats).
5. **L-ring pre:** `bar0read3 0x407D081E` (u16 offset; valid iff `<= 0x650`),
   `bar0read3 0x407D0820` (count), then the ring at `0x407D01CE..0x407D081E`.
6. **P25 (if anything faults):** the mask word `0x6F8008` and the staged 17-word frame
   `0x6F800C..0x6F804C` - its word15 gives the fault PC and word16 the SPSR.

If any delivery-route readiness read is missing/zero, record and continue read-only (PD8B's
reroute is bounded, but a missing q0 route means a PASS is impossible - the frame would be
parked). No retries, no writes.

## H5 - the stimulus + the decisive read

1. The laptop auth burst at the AP (the standard F1 stimulus; bounded 10 x 0.4 s).
2. **THE DECISIVE READ: host g1 id13 count > 0?**
3. **The split-candidate readout: g1 id0x14 (20) / g1 id0x15 (21) counts** (the pre/post
   delta). Under PD8B a rerouted D2-reject frame must NOT produce id20/21 (it went to the
   delivery route instead); if id20/21 move, the frames were consumed by the vendor local path
   before the D2 gate - that is a result too (the split is the vendor's own consumption).
4. Page / mask: `cat $D/boot $D/status`. Any mask != 0 or page not golden: record the mask
   and the staged frame (H4.6), no further stimulus, power-cycle.

## H6 - post reads

Repeat H4.1-H4.5. Compute the g1 id13 / id20 / id21 deltas, the P24 byte deltas and decode the
**new log-ring records** (magic `0x17E` at +0, log id at +0xE):

| new log ids | meaning |
| --- | --- |
| `0x6FC` | the D2 gate rejected the frame - impossible under PD8B for a rerouted frame (the branch was retargeted); its presence means the loaded image is not PD8B |
| `0x63A` / `0x660` | the vendor local path consumed the frame (`0xBD738` messages) - the frame was D2-accepted and by design **not** rerouted |
| `0x822` / `0x8A5` / `0x49F` / `0x4B3` | the delivery route rejected/failed the rerouted frame (enqueue / module / G7 / post) |
| `0x984` / `0x6ED` | the class compares did not take (stale/wrong image) |
| `0xA6A` | Gclass rejected the live class (0/3) before the split |

## Decision table (one boot, one reading)

| observation after the stimulus | conclusion | next |
| --- | --- | --- |
| g1 id13 > 0, golden:1, mask 0 | **PASS** - a D2-rejected split frame can deliver | record; the split is *a* real gate for that subset; the remaining F1 work is the accepted subset |
| g1 id13 = 0, id20/21 move, ring `0x63A`/`0x660` | the stimulus frames are vendor-local (D2 == `0x40`); PD8B by design did not touch them | the split is the vendor's own consumption path - no safe split force exists; the F1's host-delivery problem is the descriptor dest/D2 field (firmware-internal) |
| g1 id13 = 0, ring `0x822`/`0x8A5`/`0x49F`/`0x4B3` | the delivery route rejected the rerouted frames | the named gate is the next decode (the delivery-route gates, not the split) |
| g1 id13 = 0, ring `0x6FC` | the loaded image is not PD8B (or the split force did not take) | verify the loaded fw sha; stop |
| page degraded / mask != 0 after the AP phase | the known AP-phase variance (or a PD8B side effect - unlikely: only a vendor drop path changes) | STOP, record the staged frame, power-cycle, roll back to PD4 |
| page not golden at H1 end | boot variance (before any frame) | STOP, power-cycle, retry once at most |

## Abort / rollback / safety

* **Rollback is a load-line change:** PD8B is a new file; PD4 stays on the box. Reboot or
  reload with `fw_path=hi_wifi/FIRMWARE.PD4.bin`.
* One coherent boot per tuple; one load attempt; no retries with another image or value; a
  failed read is recorded and stops the step.
* Never write CA `0x400392F0`; never read the RC misc window (host `0x10160000`-class /
  firmware `0x4016xxxx`); do not write the class config register (the W3 line is closed); do
  not write the log ring.
* Retire the diagnostic image after the test (it keeps a non-vendor class acceptance).
* No vendor binary, firmware byte or secret leaves the machine; the artifact and its logs stay
  under `/home/shibbityshwab/fwpatch8/`.
