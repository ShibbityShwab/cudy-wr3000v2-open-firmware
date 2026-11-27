# W3-KNOB - the fail-closed window-write knob for the corrected W3 (Lead fires)

**Lane:** wifi-rx-class-gate (the knob extension; the classgate3 corrections
49/49 stay the model). **HOST-ONLY lane:** this document is the procedure
only; the Lead fires with a human at the bench, bench link PASS and the
recovery door READY (RUNBOOK). The fire uses the new driver knob - the write
goes through the **driver's own BAR0 + endpoint-iATU window mapping** (the
same path the firmware upload and every mailbox write use), **never
/dev/mem**. The bench's `/dev/mem` alias write (`bar0write3` @ phys
0x403B82CC) returned rc=0 but the read view stayed 0x4F2E - that write cannot
be confirmed to land; the knob writes through the driver's window and prints
the before/after from the driver's own read path.

**Goal:** fire the corrected W3 once, through the driver window, and verify
delivery. **PASS = host frames (g1 id13) > 0 with page golden:1 / mask 0.**

## The knob (patch 0004-w3-class-field.patch)

* sysfs **write-only** attr `w3_class_field` on the endpoint 0000 transport
  group (`/sys/bus/pci/devices/0000:00:00.0/w3_class_field`).
* The fire: `echo 1 > $D/w3_class_field` reads the live u32 @ device-IO CA
  **0x400002CC** (BAR0 0x3B82CC) through the driver's region-checked read
  path, computes the RMW **(v & ~0x1E00) | 0x0200** (bits 9-12 -> 1 = the
  mgmt class pass; bits 1-4 = the fwd-flag source and every other field
  preserved), and writes it through the driver's own region-checked write
  path (`hi5622_reg_write_ca` -> `writel` into the BAR0+iATU window).
* **Bounded, fail-closed, once per load:** only the token `1` is accepted;
  the windows must be programmed; the live read must be nonzero; after the
  fire every further write refuses with `-EBUSY` ("already fired once this
  load"). No new module parameter (68 stay). Every gate prints its name and
  the values in dmesg; the success line prints before/after, where **after is
  the driver's own read view**.

Artifact pins (local evidence only, never committed):

| artifact | value |
| --- | --- |
| installed `hi5622_wifi.ko` | **388,724 B** sha256 **`0e237c620f47bd693b94e12eeb879650dc645dff29a7c3f5ad16b41de319d2ae`** |
| `.text` | 169,312 B sha256 **`cff0754577a188df69095589d85ba3b5cf1019aba03191e2fc14369f4b754b80`** |
| params | **68** (set byte-identical to the beaconfix3 control - no new parameter) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211, license GPL |
| warnings | **0** warnings, 0 errors |

Control gate: the beaconfix3 artifact **32b1655c** (386,308 B, 68 params)
reproduced byte-exactly before the patch (see
[evidence/w3knob-control-gate.txt](evidence/w3knob-control-gate.txt)); the
whole chain a717c86d -> e0f3a2df -> e23b4fd9 -> 99b6677a -> 32b1655c
reproduced on this host.

Host tests ([tools/run-w3knob-host-tests.sh](tools/run-w3knob-host-tests.sh),
all device-free): the existing beaconfix3 suite **623 checks** (L1 297 + L2
110 + L3 37 + L4 43 + L5 87 + L6 49, 0 failures) + NEW
[tools/w3knob_model_test.py](tools/w3knob_model_test.py) **1977 checks** (the
RMW model: live 0x4F2E -> 0x432E, nibble/fwd arithmetic, the 16-nibble and
random sweeps, the mask algebra, the BAR0 window arithmetic; the refuse-rule
ladder: input gate, windows gate, once-per-load gate, zero-read gate, mapping
gate, exactly one driver window write, the after-view warning; the source
contract: WO attr, constants, BUILD_BUG_ON family, struct latch, gate order,
never-/dev/mem, 68 params, the module witness strings).

## Regenerate

    tools/build-w3knob.sh && tools/run-w3knob-host-tests.sh
    # output: /tmp/w3knob-build (tree) + /tmp/w3knob-art (installed .ko)
    # control gate: re-verifies 32b1655c first (rebuilds it via the
    # beaconfix3 lane script when absent); fails closed on any drift.

## H0 - host preconditions (read-only)

    uname -r                                  # 6.18.60
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko
        # expect 0e237c620f47bd693b94e12eeb879650dc645dff29a7c3f5ad16b41de319d2ae
    stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko   # 388724
    modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68
    D=/sys/bus/pci/devices/0000:00:00.0
    cat $D/boot $D/status                     # page 0x86807FEF / state 1 / mask 0

STOP if the sha/size/param count differs; a fresh power-cycle before the load
is required. The image answers SSH at **192.168.1.1**.

## H1 - fresh power cycle, deploy, ONE load (no retry)

    scp /tmp/w3knob-art/hi5622_wifi.ko root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko

**The 2.4 load line = the accepted R5 line, byte-for-byte** (no new parameter,
so it is exactly the intervalstore F1 / RUNBOOK-0065FIX H1 line):

    insmod /lib/modules/6.18.60/cfg80211.ko       # if not already loaded
    insmod /lib/modules/6.18.60/hi5622_wifi.ko \
        fw_path=hi_wifi/FIRMWARE.PD4.bin wifi_block_path=hi_wifi/wifi_block.bin \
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

Then the proven boot ladder on endpoint 0000 ONLY (prepare/upload/verify/seed/
hcc_arm/hcc_loop/release, release **0x5A5A only**), then **the interface add
BEFORE the C2 pair** (the clean user_add refusal):

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                   # exactly phy0
    iw reg set US
    iw phy phy0 interface add wlan0 type __ap
        # dmesg: frame post 'user_add': REFUSED (core phase is not ACTIVE ...)
    cat $D/boot $D/status      # 0x86807FEF / 1 / 0

## H2 - the createland preconditions via bar0write3 (THOSE DID STICK), then C2

The W2 record heads are planted with the bench's `bar0write3` **before the C2
pair** (the createland pass proved these writes land and their readback
verifies; the pool-RAM window is fine through /dev/mem - only the device-IO
class register is the suspect, and the knob takes that one over):

    D=/sys/bus/pci/devices/0000:00:00.0
    # W2: the five record heads (BAR0 0x831758+k*0xB40; the +0x60000 fold)
    bar0write3 0x40831758 0x00000000      # k=0
    bar0write3 0x40832298 0x00000001      # k=1 (0xB40 stride)
    bar0write3 0x40832DD8 0x00000002      # k=2
    bar0write3 0x40833918 0x00000003      # k=3
    bar0write3 0x40834458 0x00000004      # k=4
    # verify each head re-reads {k,0,0,0} and byte2 = 0 (bar0read3)
    # D1: u32 @ 0x40821E90 - the create-desc gate word:
    #   0x00017028 (or the boot-task's live 0x00170E28) = the G gate is OPEN
    #   (the createland pass saw it open; W1 is then SKIPPED - do not write
    #    the literal over a live pointer).  0x00000000 = plant W1 = 0x00017028.

Then the C2 pair with **TYPE 1** (the createland order: W2 heads -> C2):

    echo 1 > $D/h2d_ctx_create                 # TYPE 1 (not 3!)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status          # phase=ACTIVE ok=2 timeout=0 refused=0
    cat $D/boot $D/status      # 0x86807FEF / 1 / 0
    # N1 (the create landed): bar0read3 0x40834458 -> EXPECT 0x00000004
    #   = body4 {4,0,0,0} (the createland FIRE-RECIPE pin, BAR0 0x834458).
    #   If 0x00000000: read D1 again; if D1 is open and body4 is still 0, STOP.

## H3 - the 2.4 AP (cudy-ap-test-he)

    ip link set wlan0 up
    sed -i 's/^interface=.*/interface=wlan0/; s/^ssid=.*/ssid=cudy-ap-test-he/; s/^hw_mode=.*/hw_mode=g/; s/^channel=.*/channel=6/' /etc/hi5622/hostapd-open-ax.conf
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-ax.conf 2>&1 | tee /tmp/hostapd-he.log

Wait for `AP-ENABLED`, the 2.4 beacons on air (the host scan sees
cudy-ap-test-he), no client. Page golden:1 / mask 0 throughout.

## H4 - the decisive read (P-class-A2, before any write)

    bar0read3 0x403B82CC      # u32[device-IO 0x400002CC]; expect 0x00004f2e
        # class nibble (v>>9)&0xF = 7 (!= 1 -> the W3 is authorized)
        # fwd nibble   (v>>1)&0xF = 7 (preserved by the RMW)

If the nibble is 1: the class is fine on this boot - STOP, do not fire the
knob (the drop is elsewhere; the classgate3 decision table).

## H5 - THE FIRE (one echo, the driver's own window write)

    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/w3_class_field
    dmesg | tail -5

**Expected dmesg (the gate prints its name + the values):**

    hi5622_wifi 0000:00:00.0: W3-CLASS-FIELD: before=0x00004f2e (class nibble 7, fwd nibble 7) rmw=0x0000432e written to device-IO CA 0x400002cc via BAR0 0x3b82cc (the driver's own iATU window) after=0x0000432e (class nibble 1) (W3-CLASS-FIELD fired once; verify via the D2H catalogue + the counter ladder - never re-write)

The **after** is the driver's own read view. If the after nibble is **not 1**
(the line then carries the `- WARNING: ... write view != read view` suffix):
record and stop, do not re-write (the knob latches; a second echo refuses).

**Refuse lines (each is fail-closed evidence, not an error to retry):**

    W3-CLASS-FIELD: REFUSED - input '%.8s' is not the single token 1 ...    # anything but '1'
    W3-CLASS-FIELD: REFUSED - the endpoint iATU windows are not programmed yet ...
    W3-CLASS-FIELD: REFUSED - the knob already fired once this load ...  # once-per-load
    W3-CLASS-FIELD: REFUSED - the device-IO read view @ CA 0x400002cc is 0x00000000 ...
    W3-CLASS-FIELD: REFUSED - CA 0x400002cc is not host-visible through the six inbound regions

A refused fire writes nothing and does not consume the once-per-load latch
(except the success fire itself).

## H6 - the stimulus + the verification (visible side only)

1. **Burst:** the laptop auth attempt at the AP (the standard F1 stimulus).
2. **The D2H catalogue + the counter ladder:** the host g1 id13 (RX mgmt
   delivery) count pre/post; the P24 dword @ 0x4082D8B0 (+0xCC0/+0xCC1/+0xCCC/
   +0xCCD/+0xCC5/+0xCCE) pre/post; the mask CA 0x40008 read.
3. **Never read the written register back** with bar0read3 as the verdict (the
   knob already printed the driver's own after view once); the verdict is the
   delivery + the counters.

## PASS / verdict

**PASS = host g1 id13 > 0, page golden:1, mask 0.** Record the dmesg
W3-CLASS-FIELD line verbatim, the pre/post counters, and close the F1.

| observation | conclusion | next |
| --- | --- | --- |
| after nibble 1, g1 id13 > 0, golden:1 mask 0 | **PASS - the class gate is open through the driver window and the F1 delivers** | record and close |
| after nibble 1, g1 id13 = 0, +0xCC0/+0xCC1 move, mask 0 | the class passes; the drop is S3-S6 or the fwd flag | read info[2]/info[4]/chip+0x5E live (classgate3 decision table) |
| after nibble != 1 (the warning suffix) | the register write-view != read-view even through the driver's iATU window | record and stop (the classgate3 C6 falsifier); no re-write, no second echo |
| any refuse line | the knob did not fire (name the gate from the line) | fix the named precondition (windows/C2 order) on the NEXT boot; never re-echo this load |
| mask != 0 at any point | the RX-path fault | the standard abort (record the mask + P25/P26 reads; no further stimulus) |

## Abort / safety

* Never write CA 0x400392F0; **never read the RC misc window** (host
  0x10160000-class / firmware 0x4016xxxx). The RC CONFIG block reads
  (0x40000280-0x40000300 incl. 0x403B82CC) are safe (live-pinned).
* The class register write is the knob's alone: **do not bar0write3 the class
  register** (that path could not be confirmed to land - the knob exists
  because of it). The W2 pool-RAM writes via bar0write3 stay (they DID stick).
* One coherent boot per tuple; one knob fire per load; a refused fire is not
  retried with another value or address.
* No vendor binary, firmware byte or secret leaves the machine from this lane.
