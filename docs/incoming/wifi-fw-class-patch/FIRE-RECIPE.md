# FIRE-RECIPE - PD5-CLASS: load the patched firmware, prove the class stamp, deliver the frames (Lead fires)

**Lane:** `wifi-fw-class-patch`. HOST-ONLY lane: this document is the procedure only; the
Lead fires with a human at the bench, `tools/bench-link.sh` PASS and the recovery door
READY (`tools/recovery-card.sh`) - RUNBOOK. The fire **only loads a firmware file**: no
flash, no partition write, no register write. One coherent boot per tuple; no retries.

**Goal:** load `FIRMWARE.PD5-CLASS.bin` with the accepted 2.4 load line and prove that the
patched packer stamps the template class nibble **1** (instead of the chip's power-on
default 7), that received descriptors carry class 1, and that the auth stimulus now delivers
**host g1 id13**. **PASS = host g1 id13 > 0 with page golden:1 / mask 0.**

## The artifact to push

| item | path / value |
| --- | --- |
| local artifact (dash name, the load line below) | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5-CLASS.bin` |
| sha256 / size | `36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125` / 928,920 B |
| local twin (same bytes; use if your bench tooling's patched-name grammar rejects `-`) | `/home/shibbityshwab/fwpatch/FIRMWARE.PD5_CLASS.bin` |
| box target | `/lib/firmware/hi_wifi/FIRMWARE.PD5-CLASS.bin` (ADD it; do not overwrite `FIRMWARE.bin` or `FIRMWARE.PD4.bin`) |
| rollback base (already on the box) | `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin`, sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1` |

The driver's `fw_path` grammar (`FW_PATH_RE = [A-Za-z0-9._-]+\.bin`, relative to
`/lib/firmware`) accepts the dash name. The bench tooling's `PATCHED_FW_NAME_RE` does not -
if the Lead fires through `bench_session.py --fw-path`, use
`hi_wifi/FIRMWARE.PD5_CLASS.bin` (identical bytes; the builder manifest's deploy name).

## H0 - host preconditions (read-only)

```
uname -r                                            # 6.18.60
D=/sys/bus/pci/devices/0000:00:00.0
cat $D/boot $D/status                               # page 0x86807FEF / state 1 / mask 0
sha256sum /lib/modules/6.18.60/hi5622_wifi.ko       # the accepted driver:
   # W3-KNOB build: 0e237c620f47bd693b94e12eeb879650dc645dff29a7c3f5ad16b41de319d2ae (388,724 B)
   # beaconfix3 control: 32b1655c...                      (386,308 B)  - either is fine
modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68
# local artifact:
cd /home/shibbityshwab/fwpatch && sha256sum FIRMWARE.PD5-CLASS.bin
   # 36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125
```

STOP if the sha/size/param count differs. The box was left faulted by the W3-KNOB fire
(mask 0x1a, `mem-entries` 2026-11-28 14:20) - **H1 must start from a fresh power cycle**.
The image answers SSH at **192.168.1.1**. Do **not** echo `w3_class_field` and do not write
the class register: the W3 line is closed; PD5 replaces it.

## H1 - fresh power cycle, push, ONE load (no retry)

```
power-cycle the box (recovery door armed, human present)
scp /home/shibbityshwab/fwpatch/FIRMWARE.PD5-CLASS.bin \
    root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD5-CLASS.bin
ssh root@192.168.1.1 sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD5-CLASS.bin
    # 36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125
```

**The 2.4 load line = the accepted R5 line, byte-for-byte except `fw_path`:**

```
insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
insmod /lib/modules/6.18.60/hi5622_wifi.ko \
    fw_path=hi_wifi/FIRMWARE.PD5-CLASS.bin wifi_block_path=hi_wifi/wifi_block.bin \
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
    # dmesg: frame post 'user_add': REFUSED (core phase is not ACTIVE ...)
cat $D/boot $D/status      # 0x86807FEF / 1 / 0
```

## H2 - the PD5 init-stamp probes (read-only; BEFORE any ladder message)

These are the lane's decisive probes. `bar0read3` = the bench's 32-bit BAR0 read helper
(offsets = phys - 0x40000000); a u32 read returns the little-endian bytes at
`[phys, phys+3]`.

```
# PPD5-1  the template class byte (identity window; fw 0x16FBB8+0x1F -> phys 0x40827BD7)
bar0read3 0x827BD4        # u32 @ phys 0x40827BD4 (4-byte aligned; 0x40827BD7 = byte 3)
   # byte 3 of the word, ((v>>24)&0xFF), = u8[0x40827BD7] = the packed class byte
   # EXPECT 0x01 on PD5 (the patch took). 0x07 = the patch did not take / packer not run.
# PPD5-1b window control (the falsified +0x60000 fold; informational only, NOT a verdict)
bar0read3 0x887BD4        # expect 0xFFFFFFFF (unmapped)
# PPD5-3  informational: the config word the packer reads (READ ONLY - never write it)
bar0read3 0x3B82CC        # expect 0x00004F2E: class field (>>9)&0xF stays 7 (by design;
                          # PD5 fixes the template stamp, not the register)
```

If PPD5-1 reads **0x07** the patch did not take (wrong image/path) and if it reads **0x00**
the packer did not run this boot - **STOP** and record; do not retry with another image. If
the read is not coherent (`0xFF`/`0xFFFFFFFF` - the identity-window [I] fails), record it as
a window miss and **continue**: the verdict is then the live class + the delivery, not this
byte.

## H3 - the createland preconditions (bar0write3 - these DO stick), then C2

```
D=/sys/bus/pci/devices/0000:00:00.0
# D1: the create-desc gate word @ BAR0 0x821E90
bar0read3 0x821E90        # 0x00170E28 / 0x00017028 = OPEN -> skip W1;
                          # 0x00000000 = plant W1 = 0x00017028 (createland fire pattern)
# W2: the five record heads (BAR0 0x831758 + k*0xB40; the +0x60000 fold)
bar0write3 0x40831758 0x00000000      # k=0
bar0write3 0x40832298 0x00000001      # k=1 (stride 0xB40)
bar0write3 0x40832DD8 0x00000002      # k=2
bar0write3 0x40833918 0x00000003      # k=3
bar0write3 0x40834458 0x00000004      # k=4
# verify each head re-reads {k,0,0,0}; byte2 = 0

# the C2 pair with TYPE 1 (not 3):
echo 1 > $D/h2d_ctx_create
echo 1 > $D/h2d_txq_sync72
cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
cat $D/boot $D/status      # 0x86807FEF / 1 / 0
# N1 (the create landed): bar0read3 0x834458 -> EXPECT 0x00000004 = body4 {4,0,0,0}
```

If N1 is not 0x00000004: read D1 again; if D1 is open and body4 is still 0, STOP (do not
retry).

## H4 - the 2.4 AP (cudy-ap-test-he)

```
ip link set wlan0 up
sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
/usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log
```

Wait for `AP-ENABLED`, the 2.4 beacon on air (the host scan sees `cudy-ap-test-he`), no
client. Page golden:1 / mask 0 throughout.

## H5 - the live frame class probe (best effort, racy - record, do not judge alone)

`band0` RX-list walk (the classgate lane's P-class-B):

```
bar0read3 0x82CFD8        # band0+0x3E8 list head @ phys 0x4082CFD8
bar0read3 0x82CF38        # band0+0x348 list head @ phys 0x4082CF38
# if a head value != the head address itself: node = the value (0x11xxxx-class fw address)
#   -> CA = node + 0x60000 (pool fold), phys = 0x40000000 + 0x6B8000 + CA
#   slotbase = pool_table(flavor) + stride*(slot_idx - count)
#     flavor   = ubfx(u8[node+5],1,3)   -> stride = {0x44,0x25C,0x324,0x684}[flavor]
#                tables {0x1048C48,0x1042DE8,0x103B048,0x102ABA8}[flavor] (identity window)
#     slot_idx = u8[node+7]<<4 | u8[node+6]>>4 ; count = the pool's live count field
#   read u8[slotbase+0x1F] -> class nibble = (byte>>4)  EXPECT 1
#   read u8[slotbase+0x1D] -> fwd byte ; bit6 = the forward flag (expect 0 = direct list)
```

If the walk is not coherent (the lists race with the builder), record it and move on: the
**verdict** is the delivery + the template stamp, not this probe.

## H6 - the auth stimulus + the verification

1. **Burst:** the laptop auth attempt at the AP (the standard F1 stimulus).
2. **P24 counters pre/post:** the P24 reads @ BAR0 0x82D8B0
   (+0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE). Expect +0xCC0/+0xCC1 to move (descriptors
   start, the F1 signature was 12/12), +0xCC5 0.
3. **The delivery:** the host D2H catalogue - the g1 id13 (RX mgmt delivery) count
   pre/post; assert no g1 id13 pre-window, count it post. (Also `item[13].stats @ BAR0
   0x831290` if your readback pack has it.)
4. **Page golden + mask:** `cat $D/boot $D/status` and the mask CA 0x40008 read.
5. Record the template stamp (PPD5-1), the live class (PPD5-2 if coherent), the counters and
   the g1 id13 delta verbatim; one dated `mem-entries` entry.

**PASS = host g1 id13 > 0, page golden:1, mask 0.**

## Verdict / decision table

| observation | conclusion | next |
| --- | --- | --- |
| PPD5-1 = 0x01, live class 1, g1 id13 > 0, golden:1 mask 0 | **PASS - the class gate is open and the F1 delivers** | record and close the F1 |
| PPD5-1 = 0x01, live class 1, g1 id13 = 0, +0xCC0/+0xCC1 move, +0xCC5 0, mask 0 | the class is fixed; the residual drop is S3-S6 or the fwd flag | read info[2]/info[4]/`u8[chip+0x5E]` + the fwd byte bit6 (classgate3 decision table) |
| PPD5-1 = 0x01, live class != 1 | the hardware does not derive the descriptor class from the template stamp (the [I] transform is wrong) | STOP: the next decode is the descriptor class source - do not patch the gate blind |
| PPD5-1 != 0x01 | the packer patch did not take / the packer did not run | STOP, record the boot; re-check the loaded sha and the chip-type dispatch; do not loop boots |
| mask != 0 at any point | the RX-path fault (the known stimulus signature) | standard abort: record mask + the fault-frame reads; no further stimulus; power-cycle |
| N1 != 0x00000004 | the create did not land this boot | read D1; STOP (the class patch is not the question) |

## Abort / rollback

* **Rollback is a load-line change:** PD5-CLASS is a **new** file; the PD4 file stays on the
  box. Reboot / reload with the accepted R5 line using
  `fw_path=hi_wifi/FIRMWARE.PD4.bin` (the same line, one token). If
  `/lib/firmware/hi_wifi/FIRMWARE.PD4.bin` was ever overwritten, restore it from
  `/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin` (sha256 `cfe24bfb...`) and
  power-cycle.
* The flash image is untouched: a firmware fault only needs a power-cycle (recovery armed).
* **Do not write CA `0x400392F0`. Do not read the RC misc window** (host 0x10160000-class /
  firmware 0x4016xxxx). Do not write the class config register `0x400002CC` - the W3 line is
  closed; the knob stays unused.
* One coherent boot per tuple; one load attempt; no retries with another value or address; a
  failed read is recorded and stops the step.
* No vendor binary, firmware byte or secret leaves the machine from this lane; the artifact
  and its logs stay under `/home/shibbityshwab/fwpatch/`.
