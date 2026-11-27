# FIRE-RECIPE - PD5B-MGMT: the diagnostic fire (Lead fires)

**Lane:** `wifi-fw-class-patch`, diagnostic B. HOST-ONLY lane: this document is the
procedure only; the Lead fires with a human at the bench, `tools/bench-link.sh` PASS and the
recovery door READY (`tools/recovery-card.sh`) - RUNBOOK. The fire **only loads a firmware
file**: no flash, no partition write, no register write. One coherent boot per tuple; no
retries.

**Goal: answer definitively whether the management `class==1` check is the last gate** on the
RX delivery path, independent of the PD5 template-stamp question. PD5B rewrites **only** the
two compares that reject the live class 7 (`0xB9D04` and `0xB9D42`, `cmp #0x10` → `cmp
#0x70`); it does **not** touch the packer (base = PD4) and it does **not** touch the Gclass
`{0,3}` protection. **PASS = host g1 id13 > 0 after the auth stimulus, page golden:1 / mask 0.**
If frames stay 0 the management class check is not the last gate (see the decision tree).

## The artifact to push

| item | path / value |
| --- | --- |
| local artifact (dash name, the load line below) | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin` |
| sha256 / size | `8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34` / 928,920 B |
| local twin (same bytes; if your bench tooling rejects `-`) | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5B_MGMT.bin` |
| box target | `/lib/firmware/hi_wifi/FIRMWARE.PD5B-MGMT.bin` (ADD it; do not overwrite `FIRMWARE.bin` / `FIRMWARE.PD4.bin` / `FIRMWARE.PD5-CLASS.bin`) |
| rollback base (already on the box) | `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |

**This is a diagnostic image, not a candidate fix:** the rewritten compares accept class 7
only and therefore **reject genuine class-1/2 management frames**. Never run it beyond the
diagnostic boot; roll back to PD4 afterwards.

## H0 - host preconditions (read-only)

```
uname -r                                            # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                               # page 0x86807FEF / state 1 / mask 0
sha256sum /lib/modules/6.18.60/hi5622_wifi.ko       # the accepted driver (unchanged by this fire):
   # W3-KNOB build 0e237c62... (388,724 B) or the beaconfix3 control 32b1655c... (386,308 B)
modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68
cd /home/shibbityshwab/fwpatch && sha256sum FIRMWARE.PD5B-MGMT.bin
   # 8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34
```

STOP if the sha/size/param count differs. The box was left faulted by the W3-KNOB fire
(mask 0x1a) and the PD5 fire followed - **H1 must start from a fresh power cycle**. The image
answers SSH at **192.168.1.1**. Do **not** echo `w3_class_field`; do not write the class
register; no PPD5-1 template-byte check is needed for this fire (PD5B does not patch the
packer - the template byte will read **0x07** on this image, by design).

## H1 - fresh power cycle, push, ONE load (no retry)

```
power-cycle the box (recovery door armed, human present)
scp /home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD5B-MGMT.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD5B-MGMT.bin
    # 8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34
```

**The 2.4 load line = the accepted R5 line, byte-for-byte except `fw_path`:**

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD5B-MGMT.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
hcc_loop/release, release **0x5A5A only**), then **the interface add BEFORE the C2 pair**:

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
# the C2 pair with TYPE 1:
echo 1 > $D/h2d_ctx_create
echo 1 > $D/h2d_txq_sync72
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
bar0read3 0x834458        # N1 EXPECT 0x00000004 = body4 {4,0,0,0}
```

If N1 is not 4: read D1 again; if D1 is open and body4 is still 0, STOP.

## H3 - the 2.4 AP (cudy-ap-test-he)

```
ip link set wlan0 up
sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
/usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log
```

Wait for `AP-ENABLED` and the 2.4 beacon on air (the host scan sees `cudy-ap-test-he`), no
client. Page golden:1 / mask 0 throughout.

## H4 - the decisive read: the auth stimulus + host g1 id13

1. **Baseline:** the host D2H catalogue - assert no g1 id13 in the pre-window.
2. **Burst:** the laptop auth attempt at the AP (the standard F1 stimulus).
3. **THE DECISIVE READ - host g1 id13 (RX mgmt delivery) count > 0?**
   Also record the P24 reads @ BAR0 0x82D8B0 (+0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE:
   expect +0xCC0/+0xCC1 to move, +0xCC5 0) and the host item[13].stats if available.
4. **Page golden / mask:** `cat $D/boot $D/status` + the mask CA 0x40008 read.

Optional discriminator if the delivery is 0: the live descriptor class (the lane's PPD5-2
walk) - if the descriptor class reads **7**, the mgmt compares are reached but the drop is
downstream; if it reads **0**, the drop is Gclass (the frames never reach the mgmt checks);
if unreadable, record as inconclusive.

**PASS = host g1 id13 > 0, page golden:1, mask 0.** Record the full counter/delivery table and
one dated `mem-entries` entry.

## Verdict / decision tree

| observation | conclusion | next |
| --- | --- | --- |
| host g1 id13 > 0, golden:1 mask 0 | **PASS - the management `class==1` check WAS the last gate** (the live class is 7) | the class gate is named; the candidate fix must restore class-1 semantics without the PD5 packer route (re-decode the descriptor class source) |
| g1 id13 = 0, live descriptor class **7**, +0xCC0/+0xCC1 move, mask 0 | the mgmt compares accept 7 but delivery still fails -> the drop is **downstream of the class checks** (S3-S6 routing/window, the fwd-flag path, or the post) | read info[2]/info[4]/`u8[chip+0x5E]` + the fwd byte bit6 (classgate3 decision table); no more class patches |
| g1 id13 = 0, live descriptor class **0** | the frames die at **Gclass** (`{0,3}`) before the mgmt compares - the class check is still the gate but at 0xB9864 | report; an accept-0 Gclass patch is a safety decision for the Lead (it opens unclassified frames) - not built, not authorized |
| g1 id13 = 0, class unreadable | inconclusive (the walk is racy) | record; re-run the read after the stimulus / on the next boot; the delivery delta is the verdict |
| mask != 0 at any point | the RX-path fault | standard abort; record mask + fault frame; no further stimulus; power-cycle |

## Abort / rollback

* **Rollback is a load-line change:** PD5B-MGMT is a **new** file; PD4 stays on the box.
  Reboot / reload the accepted R5 line with `fw_path=hi_wifi/FIRMWARE.PD4.bin`. If
  `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin` was ever overwritten, restore it from
  `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` (sha256 `cfe24bfb...`) and
  power-cycle.
* The flash image is untouched: a firmware fault only needs a power-cycle (recovery armed).
* **Do not write CA `0x400392F0`. Do not read the RC misc window** (host 0x10160000-class /
  firmware 0x4016xxxx). Do not write the class config register `0x400002CC` - the W3 line is
  closed.
* One coherent boot per tuple; one load attempt; no retries with another image or value; a
  failed read is recorded and stops the step. The diagnostic image is retired after the test.
* No vendor binary, firmware byte or secret leaves the machine from this lane; the artifact
  and its logs stay under `/home/shibbityshwab/fwpatch/`.
