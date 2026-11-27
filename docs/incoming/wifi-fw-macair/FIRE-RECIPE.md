# FIRE-RECIPE - wifi-fw-macair: the read-only M1-M5 probe pass (one attended boot, plus one approval-gated write test)

**Lane:** wifi-fw-macair (2026-11-28). **The Lead fires** with a human at the
bench; this lane never fires. **HOST-ONLY build evidence only.**

**Why this fire exists.** The PD10 fire (2026-11-28 18:45) proved the 5 GHz
generation chain runs (the wheel re-arms, `state[0x60]` advances, the MAC enable
`0x4010C220 = 0x1039`, `0x40101220 = 0x0b`, the band-1 common timer fires) and
**P13 still shows no 5200 MHz beacon**. The remaining path is the SMAC hard-MAC
emission over the staged per-link beacon state. This lane's decode found the one
band-1 TX-enable state no committed fire has ever read - the **TRX enable
triplet `0x4010E150 = 0x33`, `0x4010E154 = 0xFF`, `0x4010E158 = 0xFF`**, written
only by the SMAC enable/disable-TRX message processor CA `0xE8520` - and ships
a read-only probe pack that names the gate in one boot.

**Expected:** the M-pack reads a complete band-1 picture. If
`0x404C6150 == 0x00000033` (and `0x54 == 0xFF`, `0x58 == 0xFF`) the TRX gate is
open and the residual is downstream (the SMAC TBTT/descriptor fetch). If it is
anything else, the gate is **named**: the enable/disable-TRX message never ran
for band 1. The optional approval-gated W-M1 host write is then the cheap
confirmation. **This fire is not expected to produce a beacon by itself**; it is
a naming pass.

Inherited in full from `../wifi-fw-wheel/FIRE-RECIPE.md` (§1 preconditions, §2
ladder, §3 probe discipline, §6 rollback), from
`../wifi-fw-emission-patch/FIRE-RECIPE-PD6B.md` and
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`: recovery door armed FIRST; UART
read-only (never write the tty); bench link PASS; never write CA `0x400392f0`;
never read the RC misc window `0x10161000..0x1016ffff`; never touch endpoint
`0001:00:00.0`; a page/state/mask anomaly -> power-cycle; no blind flash; no
`rmmod` after the CPU release; one coherent boot per tuple; exactly one key
`0x0065` and one key `0x0006` per boot; never re-post a consumed frame.

---

## 0. What changed vs the PD10 fire boot

| item | PD10 fire | this fire |
| --- | --- | --- |
| firmware image | `hi_wifi/FIRMWARE.PD10.bin` (`b9642722…ee07`) | **unchanged** - the probe pack adds no image |
| module / load line / ladder | the fire-3 module, R5 5G line | **byte-for-byte identical** |
| probe pack | A1-A11 | **M1-M5** (this lane; all read-only except the optional W-M1) |
| P13 | 0 | **record only** (not a PASS criterion; no patch is expected to light it) |
| rollback images | PD4 / PD6-5G in place | unchanged |

**Baselines to re-record (the unchanged-boot controls):** P1 `0x404C4220 =
0x1039`; P16 `0x404B9220 = 0x0b`; P9 `state[0x01000219]`-shaped; band1 CB9
firing ~9/s; `state[0xd]` and `state[0x60]` advancing; P13 = 0.

## 1. Preconditions (host, read-only) - STOP if any differs

1. `tools/bench-link.sh` **PASS**; recovery door **READY**
   (`tools/recovery-card.sh`); UART capture running read-only to an absolute
   path; no write-enabled TFTP. **No human at the bench = no fire.**
2. A **fresh power-cycle** before the load; **one coherent boot per tuple**.
3. The fire-3 module is deployed and pinned (same checks as
   `../wifi-fw-emission-patch/FIRE-RECIPE-PD6B.md` §1.3): kernel `6.18.60`, the
   module sha256 `32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06`,
   386,308 B, 68 `parm:` lines.
4. The PD10 image is on the host and pinned:

       sha256sum /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin
       # b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07
       stat -c %s /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin   # 928920
       .provision-venv/bin/python \
           opensource/docs/incoming/wifi-fw-macair/tools/wifi_fw_macair_re.py \
           --verify-artifact /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin
       # -> 476/476 PASS, VERIFY PASS

5. The image is already deployed on the box from the PD10 fire; verify it:

       tools/rsh.sh root@192.168.1.1 \
           'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD10.bin; \
            stat -c %s /lib/firmware/hi_wifi/FIRMWARE.PD10.bin'

   STOP if it differs (re-deploy with the PD10 recipe's transport). **PD4
   (`cfe24bfb…037b1`) and PD6-5G (`6414c5c4…eacc1`) must both still be in
   place** - they are the rollback images.
6. The read-only helper is deployed: `/root/hi5622-bar0read`
   (`../wifi-bench-tooling/tools/bar0read.c`, sha-verified, PROT_READ-only).
7. The read-path self-check: `bar0read 0x404C4220` -> `0x00001039` and
   `bar0read 0x404B9220` -> `0x0000000b`. If either differs, this boot's view
   is not the accepted one: STOP and power-cycle (no probes).

## 2. The boot ladder (exactly the PD10 / Fire A procedure)

prepare/upload/verify/seed/`hcc_arm`/`hcc_loop`/release **0x5A5A only**, then:

    for i in $(seq 1 30); do [ -e /sys/class/ieee80211/phy0 ] && break; sleep 1; done
    ls /sys/class/ieee80211/                       # exactly phy0
    iw reg set US
    iw phy phy0 interface add wlan5 type __ap      # clean pre-C2 refusal (expected)
    D=/sys/bus/pci/devices/0000:00:00.0
    echo 1 > $D/h2d_ctx_create                     # TYPE 1 (never 3)
    echo 1 > $D/h2d_txq_sync72
    cat $D/h2d_status                              # phase=ACTIVE ok=2 timeout=0 refused=0
    cat $D/boot $D/status                          # 0x86807FEF / 1 / 0
    ip link set wlan5 up
    sed -i 's/^interface=.*/interface=wlan5/; s/^ssid=.*/ssid=cudy-ap-test-5g40/; \
            s/^hw_mode=.*/hw_mode=a/; s/^channel=.*/channel=40/' \
        /etc/hi5622/hostapd-open-5g40.conf
    grep -E '^(interface|ssid|hw_mode|channel|beacon_int|dtim_period)=' \
        /etc/hi5622/hostapd-open-5g40.conf
        # wlan5 / cudy-ap-test-5g40 / a / 40 / 100 / 2
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

**The load line is the accepted R5 5G line in
`../wifi-fw-emission-patch/FIRE-RECIPE.md` §3, byte-for-byte, with
`fw_path=hi_wifi/FIRMWARE.PD10.bin`.** Capture the driver dmesg lines verbatim
(the G15c/G16/G17 controls and the A8 state): `start_ap beacon_static plan`,
`ap_cfg staged - G15c poll: band+0xdb8=…64`, `vap_start_g0 pre/G16/G17`,
`frame post 'vap_start_g0' … consumed`, `band_start post: … state[1]=2
state[4]=0x00 counter=1 …`, `start_ap beacon_static: trailing ap_vap_start
SKIPPED`, `wlan5: AP-ENABLED`.

Page must stay `golden:1`, mask must stay `0`. `VAP+0x10=0xffffffff` is the
expected fire-3 artifact (S1 neutralises it). If a G17 is absent or reports
`100`/`0x8B2D`, the template was not published: record and **abort the probes**
(re-fire on a clean boot).

## 3. The probe pack (read-only, after AP-ENABLED; stop on any read fault)

All reads are `bar0read` (READ-ONLY, 32-bit). The machine-readable form is
[PROBE-PACK.json](PROBE-PACK.json); the host-phys derivation is
[TABLES.md](TABLES.md) T11.

### M1 - THE NAMED GATE: the band-1 TRX enable triplet (+ band-0 controls)

    bar0read 0x404C6150        # 0x4010E150: 0x00000033 = TRX enabled
    bar0read 0x404C6154        # 0x4010E154: 0x000000ff
    bar0read 0x404C6158        # 0x4010E158: 0x000000ff
    # band-0 controls (the working 2.4 GHz side):
    bar0read 0x404C020C        # 0x4010820C: band0 TRX config word
    bar0read 0x404C0228 0x404C022C   # 0x40108228/2C: band0 self-test, low12 == 0xF00

### M2 - the self-test readbacks and the MAC block status

    bar0read 0x404C4238 0x404C423C   # 0x4010C238 == 0x1039, 0x4010C23C == 0x39
    bar0read 0x404CC548 0x404CC54C   # 0x40114548/54C: 0x6101 (init-table value)
    bar0read 0x404CC51C 0x404CC520   # 0x4011451C/20: 0xFF after the pulse
    bar0read 0x404C851C 0x404C8520   # band0 controls: 0xFF

### M3 - the known gates, re-read in the same boot (controls)

    bar0read 0x404B9220        # P16 0x40101220 (expect 0x0b)
    bar0read 0x404B9208        # 0x40101208: the suspend latch
    bar0read 0x404C4220        # P1 0x4010C220 (expect 0x1039)
    bar0read 0x404C0214        # 0x40108214 band0 (expect 0x0f)

### M4 - the live per-link beacon chain (two-step)

    bar0read 0x40816408        # P0 = u32(0x15E408) = the band0 per-link CA
    bar0read 0x40817F70        # P1 = u32(0x15FF70) = the band1 per-link CA
    bar0read 0x40815ED8 0x40817A40   # the two band states (controls)

Then, **using the returned CA bytes as a firmware-RAM address** (`phys =
CA + 0x406B8000`), read for each band:

    P+0x2B8        # the per-slot arm record pointer
    P+0x11D        # the band byte (0 / 1)
    P+0x125        # the beacon-submit flag (0 after a successful command)
    P+0x6B8        # the staged frame buffer / device address
    P+0x6BC        # the aux
    P+0x6C0        # the 92-byte descriptor / device address
    P+0x6C4        # expect 16
    P+0x6C6        # expect 1 (the beacon state exists)

If the per-link values are NOT firmware-RAM CAs but `0x0100xxxx`-style
device-window values, **do not** add `0x406B8000`: record them, and record the
`P` word itself, then stop the chain for that band. The `slot = u32(P+0x2B8)`
target is read the same way (print the pointer first; if it is a device
address, record it and do not dereference through the RAM window).

### M4b - the build-state discriminator (the `state[0x60]` trap)

`state[0x60]` advances on the busy path too, so it is not proof of a build. Read
the **build-return log ids** from the UART/hostapd capture during the probe
window:

| log id | meaning |
| --- | --- |
| `0x103` | sub-3 took the "already busy" skip (`ctx+0x5C0 == 2`) - the build did NOT run |
| `0x11c` | the build succeeded and the submit is being made |
| `0x370` | the builder's enqueue failed (frame freed, no submit) |
| `0x12d` | the SMAC command post failed (CA `0xF5E74`) |
| `0x0f2`/`0xff` | the mailbox channel/lock path rejected the command |

If the capture shows `0x103` repeating, the whole emission chain is starved at
the build-state gate and no M1 interpretation is valid on that boot: record and
hand to the cadence lane. (The `ctx+0x5C0` word itself is only readable if the
UART log exposes the message-context record pointer; it is a runtime pointer,
not a static address - [U].)

### M5 - the SMAC-message delivery path

    bar0read 0x407D0AE4 0x407D0AE8   # wheel+0xEE4/0xEE8: 0x000461B7 / 0x000467D9
    bar0read 0x407C30E4              # the static SMAC processor entry 2: 0x000E8521
    bar0read 0x40838844              # the RAM dispatcher table entry 2

If the wheel callbacks read their installed values, the mailbox ISR path is
installed. If `0x40838844` reads `0x000E8521`, the dispatcher's type-2 entry is
the enable/disable-TRX worker (the [I] linkage of REPORT.md §7 is then [V*]).

### M6 - the host-side scan (record only)

From the host (or the second radio): the 5200 MHz observer scan of channel 40.
Record whether `cudy-ap-test-5g40` appears and that the 2.4 GHz control beacon
is still visible. **P13 is not a PASS criterion for this fire.**

## 4. The decision table (record the row before anything else)

### 4.1 M1 = the named gate

| M1 `0x404C6150/54/58` | meaning | next |
| --- | --- | --- |
| `0x33` / `0xFF` / `0xFF` | the band-1 TRX enable ran | **B4**: the silence is downstream of the TRX in the SMAC hard-MAC. Record M2/M4/M5, then the next lane is the per-link device descriptor contents (M4's `+0x6B8/+0x6BC/+0x6C0` vs the band-0 working copy) and the SMAC TBTT. **Do not stack another cadence patch.** |
| any other value (typically `0`) | the enable/disable-TRX message never ran for band 1 - **the gate is NAMED** | go to §4.3 (the approval-gated W-M1 write test) if the Lead approves; otherwise a firmware lane must force the triplet (a cave patch, out of this lane's scope) or find the message producer |
| read fault | - | abort the probe pass (no retries) |

### 4.2 the supporting rows

| M2 | meaning | next |
| --- | --- | --- |
| `0x4010C238 == 0x1039` and `0x4010C23C == 0x39` | the band-1 SMAC block latched its self-test (healthy) | continue with the M1 row |
| either differs | the band-1 SMAC block did not pass the self-test on this boot (the boot function would have logged 0x2FE/0x305) | the boot-init sequence did not complete: record the UART log ids and hand to the boot lane; no host fix |
| `0x4010E158` reads `0xFF` while `0x4010E150` is not `0x33` | an inconsistent TRX state (partial enable) - record it | treat as "gate named" (M1 row 2) and note the partial state |

| M4 | meaning | next |
| --- | --- | --- |
| band1 per-link `+0x6C6 == 1` and `+0x6B8/+0x6C0` non-zero | the beacon state is staged (matches the beaconfire3 G16 datum) | continue with the M1 row |
| `+0x6C6 != 1` or the per-link pointer differs from the VAP start's published one | the beacon state is not staged on this boot | a beacon-state (0x0065) lane, not the emission |
| `slot = u32(P+0x2B8)` is 0 or unreadable | the per-slot arm record is not wired | record and hand to the wheel lane |

| M5 | meaning | next |
| --- | --- | --- |
| `0x407D0AE4/0x407D0AE8` = `0x461B7`/`0x467D9` and `0x40838844` = `0xE8521` | the SMAC message path and the enable-TRX entry are installed | the M1 row is decisive |
| the wheel callbacks are 0 or differ | the mailbox ISR path is not installed on this boot | record; hand to the SMAC-message lane; do not patch |

### 4.3 the optional W-M1 test (approval-gated; read-only pass first)

**Only if** M1 shows the triplet closed, the Lead approves a write, and the
page is `golden:1`/mask `0`. This is the same class as the prior W3 attempts:
a host write to a region-3 device word with a read-back, no firmware change.

    # W-M1: enable the band-1 TRX, in order, with read-backs
    bar0write 0x404C6150 0x00000033
    bar0read  0x404C6150                     # expect 0x33
    bar0write 0x404C6154 0x000000ff
    bar0read  0x404C6154                     # expect 0xff
    bar0write 0x404C6158 0x000000ff
    bar0read  0x404C6158                     # expect 0xff

* **The write path is the approved region-3 write *mechanism* the classgate W3
  fires used (a `/dev/mem` alias or the driver's own iATU window write - the
  Lead picks the one the module exposes), one word at a time; never a blind
  64-bit write; never any other register.** Note the two prior W3 results: the
  class-field register rejected both mechanisms while the boot-kick fire's
  `0x40114568` host write stuck - so **a write that does not read back is a
  valid negative**, not a failure to retry.
* ABORT immediately if a page/mask anomaly appears, if a read-back differs
  after a write, the AP drops, or the box stops answering -> power-cycle.
* After the triplet, re-run the **M6** scan: if `cudy-ap-test-5g40` appears,
  the gate is confirmed and the host has a workaround (report it; do not
  repeat the write in the same boot); if not, the SMAC still gates and the
  next lane is the SMAC TBTT/descriptor decode - **do not patch blind**.
* This write changes no persistent state (a power-cycle resets it); the box
  remains recoverable through the normal recovery door.

## 5. PASS / PARTIAL / ABORT

**PASS (the naming pass)** = the M1-M5 pack is complete **and** the M1 row is
unambiguous (open vs closed) **and** the supporting M2/M4/M5 rows are recorded
**and** page `golden:1` / mask `0` / AP-ENABLED throughout.

**PARTIAL** = the pack is complete but a supporting row is anomalous (e.g. a
read fault on one word): record the row and hand it to the next lane; do not
patch the box on this boot.

**ABORT immediately if** the page is not `golden:1` / the mask is not `0`, the
H2D lane closes, a probe read faults, the box stops answering, the 2.4 GHz
control beacon stops, the AP does not reach AP-ENABLED, or the UART build log
shows `0x103` repeating (the build-state gate - the M1 reading would not be
interpretable). No retries, no second load, no `rmmod`.

## 6. Rollback

    tools/rsh.sh root@192.168.1.1 'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD4.bin \
        /lib/firmware/hi_wifi/FIRMWARE.PD6-5G.bin'
        # PD4 cfe24bfb…037b1, PD6-5G 6414c5c4…eacc1 must both still match

Power-cycle (human at the bench, recovery door armed), then the usual load line
with `fw_path=hi_wifi/FIRMWARE.PD4.bin` (the golden rollback) or
`hi_wifi/FIRMWARE.PD6-5G.bin` (the previous research state). The patched images
stay in `/lib/firmware/hi_wifi/` as local bench artifacts; never committed,
never flashed to NAND. A hard recovery is the normal physical card procedure
(power-off + RESET through the counter + TFTP); an agent cannot recover alone.

## 7. Safety summary

Recovery armed first; UART read-only; one load, one 0x0065, one 0x0006; **the
M-pack is read-only** (`bar0read` PROT_READ only); the only write in this
recipe is the explicitly approval-gated W-M1 triplet (three words,
read-back-verified, power-cycle-reset); no other register is ever written; no
`rmmod`; no endpoint `0001:00:00.0`; no CA `0x400392f0` write; no RC misc window
read; no blind flash; page/state/mask anomaly -> power-cycle; the images are
local evidence only and the box keeps PD4 + PD6-5G for rollback.

**One-line fire order:** fresh power-cycle -> pin `FIRMWARE.PD10.bin`
(`b9642722…ee07`, self-test + verify PASS) -> the accepted R5 5G load line with
`fw_path=hi_wifi/FIRMWARE.PD10.bin` -> AP-ENABLED -> **M1** `0x404C6150/54/58`
(the named gate) + M2/M3/M4/M4b/M5 -> decision table -> **only if M1 is closed
and the Lead approves**: W-M1 (`0x33`/`0xFF`/`0xFF`) + the M6 scan -> rollback
on any anomaly.
