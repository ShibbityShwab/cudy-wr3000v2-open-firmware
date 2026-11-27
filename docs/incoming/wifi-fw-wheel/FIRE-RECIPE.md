# FIRE-RECIPE - PD10: the 5 GHz band1 beacon-cadence bootstrap (one attended boot)

**Lane:** wifi-fw-wheel (2026-11-28). **The Lead fires** with a human at the
bench; this lane never fires. **HOST-ONLY build evidence only.**

**Why this fire exists.** 5G Fire A (2026-11-28 17:00, PD6_5G image) settled the
interval (bank1 slot0 low16 = `0x0064` [V\*]) and the drive branch is patched
(S2), yet **P13: no 5200 MHz beacon**. This lane decoded the remaining gate:
the wheel re-arm is the callback's *shared tail*, not the drive block, and the
tail has two exits S2 never touches (CA `0x4C77E` VAP-resolver-0, CA `0x4C784`
`state[0xb]==1`). **PD10** nops both exits (`S5a`, `S5b`; 4 bytes vs PD6_5G),
so the drive block's fall-through reaches CA `0x4B120` and re-arms the deadline
wheel on every common-timer callback; the wheel's expiry action then publishes
event 0x1F sub-3 (the per-slot beacon build/submit) and the next tick's sub-2
re-arms the per-band MAC - the vendor's own **stage/arm alternation**. This
fire proves or disproves that decode with **one** new image and a read-only
probe pack.

**Expected:** `state[0xd]` (the tail insert counter) advances and `state[0x60]`
(the sub-3 beacon-build counter) advances on band1, and **P13 sees
`cudy-ap-test-5g40` on channel 40 (5200 MHz)**. If `state[0xd]` advances but
`state[0x60]` does not, the tail re-armed but the wheel never fired/armed (a
wheel-HAL lane). If both are static **and** the host g2/id9 count is 0, the
callback is not being dispatched and the next patch is the ISR dispatch force
(S7, `REPORT.md` §3 row 5) - **do not stack it blind**. If both advance but
P13 = 0, the beacon is staged/submitted and the residual is downstream of the
submit (a delivery/TX lane).

This fire inherits in full from `../wifi-fw-emission-patch/FIRE-RECIPE-PD6B.md`
(§1 preconditions, §2 ladder, §3 probe discipline, §5.2 transport), from
`../wifi-beacon-state-0065/FIRE-RECIPE.md` and
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`: recovery door armed FIRST; UART
read-only (never write the tty); bench link PASS; never write CA `0x400392f0`;
never read the RC misc window `0x10161000..0x1016ffff`; never touch endpoint
`0001:00:00.0`; a page/state/mask anomaly -> power-cycle; no blind flash; no
`rmmod` after the CPU release; one coherent boot per tuple; exactly one
key-0x0065 and one key-0x0006 per boot; never re-post a consumed frame.

---

## 0. What changed vs the 5G Fire A boot

| item | Fire A (PD6_5G) | this fire |
| --- | --- | --- |
| firmware image | `hi_wifi/FIRMWARE.PD6-5G.bin` (sha256 `6414c5c4…eacc1`) | **`hi_wifi/FIRMWARE.PD10.bin`** (sha256 `b9642722…ee07`) |
| difference | - | **4 bytes vs PD6_5G**: file `0xC77E/7F` and `0xC784/85` (S5a/S5b, both `nop`) |
| module / load line / ladder | the fire-3 module, R5 5G line | **byte-for-byte identical** (only `fw_path` differs) |
| A1-A8 probe pack | executed (baselines below) | **same pack**, plus A9 (the wheel/state machines) and A10 (the dispatch proof) |
| P13 | 0 (no beacon) | **PASS = the 5200 MHz beacon** |
| rollback images | PD4 and PD6-5G in place | unchanged - both stay on the box |

**Baselines from 5G Fire A** (record them again; they are the "unchanged boot"
control): A1 base word `0x40066000`; A3 helper pointer `0x010067A8`; A4 slot0
`0x27100064` (low16 `0x64`); A5 band0 control `0xdf`; A6 state `0x01000219`
(state[1]=2) and CB9 firing; P13 = 0.

## 1. Preconditions (host, read-only) - STOP if any differs

1. `tools/bench-link.sh` **PASS**; recovery door **READY**
   (`tools/recovery-card.sh`); UART capture running read-only to an absolute
   path; no write-enabled TFTP. **No human at the bench = no fire.**
2. A **fresh power-cycle** before the load; **one coherent boot per tuple**.
3. The fire-3 module is deployed and pinned (same checks as
   `../wifi-fw-emission-patch/FIRE-RECIPE-PD6B.md` §1.3): kernel `6.18.60`, the
   module sha256 `32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06`,
   386,308 B, 68 `parm:` lines.
4. The PD10 image is built on the host and pinned:

       sha256sum /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin
       # b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07
       stat -c %s /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin   # 928920

   KAT (host, before the fire): `.provision-venv/bin/python
   opensource/docs/incoming/wifi-fw-wheel/tools/wifi_fw_wheel_re.py --verify-artifact
   /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin` -> `VERIFY PASS`.
5. The image is deployed on the box (same transport as PD6_5G):

       tools/rscp.sh /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin \
           root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD10.bin
       tools/rsh.sh root@192.168.1.1 \
           'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD10.bin; \
            stat -c %s /lib/firmware/hi_wifi/FIRMWARE.PD10.bin'

   STOP if the box values differ. **`FIRMWARE.PD4.bin` (`cfe24bfb…037b1`) and
   `FIRMWARE.PD6-5G.bin` (`6414c5c4…eacc1`) must still be in place** - they are
   the rollback images and must not be overwritten.
6. The read-only helper is deployed: `/root/hi5622-bar0read`
   (`../wifi-bench-tooling/tools/bar0read.c`, sha-verified, PROT_READ-only).
7. The read-path self-check (the two addresses the fire already trusts):
   `bar0read 0x404C4220` -> `0x00001039` (P1) and `bar0read 0x404B9220` ->
   `0x0000000b` (P16). If either differs this boot's view is not the accepted
   one: STOP and power-cycle (no probes).

## 2. The boot ladder (exactly the PD6_5G / Fire A procedure)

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
        # wlan5 / cudy-ap-test-5g40 / a / 40 / 100 / 2   <-- beacon_int MUST stay 100
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

**The load line is the accepted R5 5G line in
`../wifi-fw-emission-patch/FIRE-RECIPE.md` §3, byte-for-byte, with only
`fw_path=hi_wifi/FIRMWARE.PD10.bin`.** Do not edit anything else in the line.
Capture the driver dmesg lines verbatim (the evidence + the A8 controls):
`start_ap beacon_static plan`, `ap_cfg staged - G15c poll: band+0xdb8=…64`,
`vap_start_g0 pre: … perlink=0x00175a18 …`, `frame post 'vap_start_g0': …
consumed`, `vap_start_g0 G16 post: perlink=0x00175a18 … b6c4=16 b6c6=1`,
`vap_start_g0 G17: …`, `frame post 'band_start': … consumed`,
`band_start post: module=0 … state[1]=2 state[4]=0x00 counter=1 …`,
`start_ap beacon_static: trailing ap_vap_start SKIPPED (single-post)`,
`wlan5: AP-ENABLED`.

Page must stay `golden:1`, mask must stay `0`. `VAP+0x10=0xffffffff` is the
expected fire-3 artifact (S1 neutralises it). If G17 is absent or reports
`100`/`0x8B2D`, the template was not published: record and **abort the probes**
(re-fire on a clean boot).

## 3. The probe pack (read-only, after AP-ENABLED; stop on any read fault)

Every read is a u32 unless stated; `bar0read` is READ-ONLY. Addresses are host
phys (`TABLES.md` T11). Sample the counters **twice**, ~1 s apart (the cadence
is ~10/s), and print the deltas.

### A1-A8. the Fire A pack (unchanged; baselines in §0)

    # A1 the live base word
    bar0read 0x4082DCC0                          # expect 0x40066000
    # A2/A3 the helper pointer AND the helper object (the corrected A3!)
    H=$(bar0read 0x407D1C04)                     # the pointer (Fire A: 0x010067a8)
    bar0read $(printf '0x%x' $(( H + 0x406B8000 )))   # u32 = helper[0..3] little-endian
    # A4/A5 the 16 slot words, band1 then band0 (the interval control)
    bar0read 0x4041E00C 0x4041E08C 0x4041E10C 0x4041E18C \
             0x4041E20C 0x4041E28C 0x4041E30C 0x4041E38C \
             0x4041E40C 0x4041E48C 0x4041E50C 0x4041E58C \
             0x4041E60C 0x4041E68C 0x4041E70C 0x4041E78C
    bar0read 0x403FE00C 0x403FE08C 0x403FE10C 0x403FE18C \
             0x403FE20C 0x403FE28C 0x403FE30C 0x403FE38C \
             0x403FE40C 0x403FE48C 0x403FE50C 0x403FE58C \
             0x403FE60C 0x403FE68C 0x403FE70C 0x403FE78C
    # A6 the band1 state words + CB9 (double sample)
    bar0read 0x40817A40 0x40817A44 0x40817A48 0x40817A4C 0x4082E6D0
    # A7 the MAC markers (control)
    bar0read 0x404CC548 0x404CC54C 0x404C8548 0x404C854C
    # A8 the P1/P16 gates again (the P1 word is ALSO the sub-3 reset fingerprint)
    bar0read 0x404C4220 0x404B9220

**Important A3 correction.** Fire A's line "`helper[3] = 0x01`" decoded the
helper *pointer word*; the helper **bytes** come from the second read above
(`0x406B8000 + H`). Record all four bytes. This does not gate PD10 (the
interval is already correct and S3 is not carried), it is documentation for
the interval lane. If `H` is not resolvable to a readable word, record the
fault and continue - do not abort the cadence probes for it.

### A9. the wheel / callback-tail instruments (the PD10 decisives)

    # A9a the counters, sampled TWICE ~1 s apart
    bar0read 0x40817A4D    # state[0xd] band1 (u8 view: low byte): the tail insert counter
    bar0read 0x40817AA0    # state[0x60] band1: the sub-3 beacon-build counter
    bar0read 0x40817AA4    # state[0x64] band1: the MAC-start counter
    bar0read 0x40817A4B    # state[0xb] band1 (u8 view)
    bar0read 0x40815EE3    # state[0xb] band0 (control)
    bar0read 0x40817A74    # state[0x34] band1 (u16: the TBTT interval value)
    bar0read 0x40817AAC    # state[0x6c] band1 (the timing value)
    bar0read 0x40817A90    # state+0x50 record band1 (u64)
    # A9b the deadline wheel and the band1 state node
    bar0read 0x407CFFD8    # wheel head: 0, or a state+0x10 node
    bar0read 0x40817A50 0x40817A54   # the band1 node: count / next
    # A9c the state bytes (the A6 line printed the words; read the bytes too)
    bar0read 0x40817A40    # state[0..3] (expect 0x01000219-shaped)

### A10. the dispatch proof (host-side, no register read)

Count the driver's **g2/id9** D2H messages during a 2 s window while the band1
common timer is firing (one id9 is posted per dispatched slot, CA `0xAEBF6`,
i.e. only after the state-machine callback was actually called). Filter the
dmesg/trace for the id9 receive lines (`hdr[6]=9`). **id9 count > 0 on band1 =
the callback is dispatched and ran**; 0 = the hardware fire bitmap is empty and
no state-machine patch can help (the next patch is S7).

### A11. the host-side scan (P13) - the PASS criterion

From the host (or the second radio): the 5200 MHz observer scan of channel 40
must see **`cudy-ap-test-5g40`**. The 2.4 GHz AP is the control: it must still
be visible (band0 regression check).

## 4. The A9/A10 decision table (record the row before anything else)

| `state[0xd]` | `state[0x60]` | g2/id9 (band1) | P1 `0x4010C220` | verdict / next |
| --- | --- | --- | --- | --- |
| **advances** | **advances** | > 0 | may transiently drop then recover | **S5 executed and the wheel fired**: the sub-3 stage ran. **P13 PASS -> done.** P13 = 0 -> the beacon is staged/submitted and the MAC pair runs: the residual is downstream of the submit (frame content/queue/MAC TBTT): record the build-return logs (`0x42C28` ids `0x454`/`0x45C` in the UART log), A4, the G16/G17 lines, and hand to a delivery/TX lane - **do not stack another cadence patch** |
| advances | static | > 0 | static at `0x1039` | the tail re-armed but the wheel never fired/armed: the residual is the wheel HAL / channel arm (CA `0x41594`/`0x405C8`). Record the wheel head, the band1 node and `state[8]`; a host-timer lane owns the next decode |
| static | static | **0** | static | the callback is **not dispatched** (the bitmap is empty): next patch = **S7** (`uxth r6,r6` -> `movs r6,#1` at CA `0xAEBB4`, `REPORT.md` §3 row 5) - build it in the next host lane, **do not stack blind** |
| static | static | > 0 | static | the callback ran but the tail did not reach CA `0x4B120`: the pre-gates or the drive path differ from the model -> record the A6 state bytes and `state[0xb]`/`state+0x50`; a re-rank lane owns it |
| any | any | any | **permanently dropped from `0x1039`** | sub-3 ran (CA `0xBE294` cleared the enable) but the sub-2 re-arm did not: the stage/arm pairing is broken -> record and hand to the pairing lane (candidate 2 of `REPORT.md` §3 is the related patch family) |
| any | any | any | CB9 static | the common timer is dead: **abort** (not a patch question; power-cycle) |

`state[0xb]`: record both bands. `band0 = 0` + `band1 = 1` is the static model
(band0's wheel validated by the link-timing config; band1's never called);
`band1 = 0` (the Fire A/PD6 datum) means something did call it - record the
`state+0x50` record and `state[0x6c]` value with it. **Neither outcome changes
the S5 verdict** (the patch removes the exit either way).

## 5. PASS / PARTIAL / ABORT

**PASS** = the probe pack is complete **and** `state[0xd]` band1 advances
**and** P13 sees `cudy-ap-test-5g40` at 5200 MHz **and** page `golden:1` /
mask `0` / AP-ENABLED / the 2.4 GHz control beacon still visible.

**PARTIAL (the likely first outcome)** = the probe pack is complete and the
decision-table row is unambiguous but P13 = 0. Record everything (the A9/A10
deltas are the evidence) and hand the row to the next host lane; do not patch
the box again on this boot.

**ABORT immediately if** the page is not `golden:1` / the mask is not 0, the
H2D lane closes, a probe read faults, the box stops answering, the 2.4 GHz
control beacon stops, or the AP does not reach AP-ENABLED. No retries, no
second load, no `rmmod`.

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

Recovery armed first; UART read-only; one load, one 0x0065, one 0x0006; the
probe pack is **read-only** (`bar0read` PROT_READ only); no `rmmod`; no endpoint
`0001:00:00.0`; no CA `0x400392f0` write; no RC misc window read; no blind
flash; page/state/mask anomaly -> power-cycle; the patched image is local
evidence only and the box keeps PD4 + PD6-5G for rollback.

**One-line fire order:** fresh power-cycle -> deploy+pin `FIRMWARE.PD10.bin`
(`b9642722…ee07`) -> the accepted R5 5G load line with
`fw_path=hi_wifi/FIRMWARE.PD10.bin` -> AP-ENABLED -> A1-A8 + **A9 wheel/state
counters (double sample)** + **A10 g2/id9 dispatch count** -> decision table ->
**P13: the 5200 MHz observer scan, PASS = `cudy-ap-test-5g40` on ch40** ->
rollback on any anomaly.
