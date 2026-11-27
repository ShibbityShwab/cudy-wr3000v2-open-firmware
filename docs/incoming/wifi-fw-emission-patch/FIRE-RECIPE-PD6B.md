# FIRE-RECIPE-PD6B - the corrected PD6 fire: the P15b chain probes first, then the conditional PD6B image

**Lane:** wifi-fw-emission-patch, PART II (2026-11-28). **The Lead fires** with a
human at the bench; this lane never fires. **HOST-ONLY build evidence only.**

**Why this fire exists.** The PD6_5G fire (2026-11-28 15:30) applied cleanly
(golden:1/mask 0, R5 5G ladder, AP-ENABLED, 11 frames) and **P13: no 5200 MHz
beacon**. Its own P15 probes came back off-model: `P15a state[0xb] = 0` (decode
expects boot value 1) and `P15b slot 2 = 0x00200001` (the whole-word `0x64` rule
never could pass - the `+0xC` word is a two-u16 read-modify-write word). PART II
of [REPORT.md](REPORT.md) re-derived the chain: the writer's object is the
SMAC/band object **0x175A18** (`0x174BF0+0xE28*band`), `u32(0x175A18+0x2A8)` is
boot-written to **0x40066000**, the per-slot word is at `+0x80*u8(helper+2)+0xC`
and the **slot index comes from the live helper object** (`u32(ctx+0x4AC)`) -
which the PD6 fire never read. The `0x00200001` datum is exactly what an
*active slot whose high half the 0x0064 VAP-add wrote and whose low half no
interval writer touched* looks like, so the most likely cause is that the
interval write never executed (the 0xF5A18 `u8(helper+3) == 2` gate) or landed on
a different slot.

**The two-fire structure:**

* **Fire A (this recipe, first):** one attended boot on the **unchanged
  PD6_5G image** - a corrected, read-only probe pack that settles the helper
  mode/slot and the live base word. No new patch, no new binary.
* **Fire B (conditional, second boot):** only if Fire A shows
  `u8(helper+2) <= 0xF` and `u8(helper+3) != 2`: build and fire **PD6B**
  (PD6_5G + S3: CA `0xF5A26` `beq -> b`, the helper-mode gate made
  unconditional).

Both fires inherit in full from
`../wifi-beacon-fix-0065/RUNBOOK-0065FIX3.md`,
`../wifi-beacon-state-0065/FIRE-RECIPE.md` and
`../wifi-0127-interval-store/FIRE-RECIPE.md` (F0-F7), and from
[FIRE-RECIPE.md](FIRE-RECIPE.md) (the PD6_5G procedure): recovery door armed
FIRST; UART read-only (never write the tty); bench link PASS; never write CA
`0x400392f0`; never read the RC misc window `0x10161000..0x1016ffff`; never
touch endpoint `0001:00:00.0`; a page/state/mask anomaly -> power-cycle; no
blind flash; no `rmmod` after the CPU release; one coherent boot per tuple;
exactly one key-0x0065 and one key-0x0006 per boot; never re-post a consumed
frame.

---

## 0. What changed vs the PD6_5G fire

| item | PD6_5G fire | this fire |
| --- | --- | --- |
| firmware image (Fire A) | `FIRMWARE.PD6-5G.bin` | **identical** (`hi_wifi/FIRMWARE.PD6-5G.bin`, sha256 `6414c5c4…eacc1`) |
| module / load line / ladder | the fire-3 module, R5 5G line | **byte-for-byte identical** |
| P15b | one assumed slot (2), whole-word `0x64` rule | **live helper -> slot; `(word & 0xFFFF) == 0x64`; all 16 slots; band-0 control** |
| new probes | - | A1 live base word; A2/A3 helper pointer + helper bytes; A4/A5 16-slot maps (band1 + band0 control); A6 state words + CB9; A7 MAC markers; A8 G15c/G16/G17 |
| Fire B | - | PD6B image (S1+S2+S3) **only** on the Fire-A decision-table row |

Nothing else changes: same prepared boot, same image, same module, same plan.

## 1. Preconditions (host, read-only) - STOP if any differs

1. `tools/bench-link.sh` **PASS**; recovery door **READY** (`tools/recovery-card.sh`);
   UART capture running read-only to an absolute path; no write-enabled TFTP.
2. A **fresh power-cycle** before the load; **one coherent boot per tuple**.
3. The fire-3 module is deployed and pinned:

       uname -r                                        # 6.18.60
       sha256sum /lib/modules/6.18.60/hi5622_wifi.ko   # 32b1655c822642f7edc10a033ce411b639937d3ba99072b3948e295e6486fc06
       stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko  # 386308
       modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68

4. The image is deployed and pinned **on the box** (Fire A only; Fire B step 5):

       sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD6-5G.bin   # 6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1
       stat -c %s /lib/firmware/hi_wifi/FIRMWARE.PD6-5G.bin  # 928920

   `FIRMWARE.PD4.bin` must still be in place (`cfe24bfb…037b1`) - it is the
   rollback image and must not be overwritten.
5. The read-only helper is deployed: `/root/hi5622-bar0read`
   (`../wifi-bench-tooling/tools/bar0read.c`, sha-verified, PROT_READ-only).
6. The read-path self-check (one address the fire already trusts as healthy):
   `bar0read 0x404C4220` must return `0x00001039` (P1) and
   `bar0read 0x404B9220` must return `0x0000000b` (P16). If either differs this
   boot's view is not the accepted one: STOP and power-cycle (no probes).

## 2. The boot ladder (exactly the PD6_5G / fire-3 procedure)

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
        # wlan5 / cudy-ap-test-5g40 / a / 40 / 100 / 2   <-- beacon_int MUST stay 100 (S1 pins 100)
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

Load line = the accepted R5 5G line in [FIRE-RECIPE.md](FIRE-RECIPE.md) §3,
byte-for-byte, only `fw_path` differs (`hi_wifi/FIRMWARE.PD6-5G.bin`). Capture
these **driver dmesg lines verbatim** (they are part of the evidence, §4 A8):

    start_ap beacon_static plan (10 steps): ...
    ap_cfg staged - G15c poll: band+0xdb8=0x00000064 ...
    vap_start_g0 pre: ... perlink=0x00175a18 ... plink6c6=0
    frame post 'vap_start_g0': ... consumed ...
    vap_start_g0 G16 post: perlink=0x00175a18 b6b8=... b6c0=... b6c4=16 b6c6=1
    vap_start_g0 G17: p4a0=... p49c=... p4a6=... p4f7=... (the template is published)
    frame post 'band_start': ... consumed ...
    band_start post: module=0 bandobject=nonzero state[1]=2 state[4]=0x00 counter=1 ...
    start_ap beacon_static: trailing ap_vap_start SKIPPED (single-post)
    wlan5: AP-ENABLED

Page must stay `golden:1`, mask must stay `0`. `VAP+0x10=0xffffffff` is the
expected fire-3 artifact (S1 neutralises it).

## 3. Fire A - the corrected read-only probe pack (after AP-ENABLED)

Every read is a u32 unless stated; `bar0read` is READ-ONLY. **Stop on any read
fault or page/mask change.** Addresses are host phys (device = CA+0x3B8000,
firmware RAM = CA+0x406B8000; see [TABLES.md](TABLES.md) T14).

### A1. the live base word (does `u32(SMACobj+0x2A8)` still equal the boot value?)

    bar0read 0x4082DCC0        # u32(0x175A18+0x2A8); EXPECT 0x40066000

* `0x40066000` -> the P15b formula `0x4041E00C+0x80*i` is the right one.
* anything else (non-zero) -> **corrected base = that word**: slot i word phys =
  `<A1 value> + 0x3B8000 + 0x80*i + 0xC`; record and use it in A4/A5.
* `0x00000000` -> the SMAC object was never initialised on this boot; abort
  (power-cycle; this is a boot-state anomaly, not a patch question).

### A2. the live helper pointer (the slot's owner)

    bar0read 0x407D1C04        # u32(ctx0+0x4AC), ctx0 = CA 0x119758

Expect a non-zero firmware-RAM pointer (the R5 fire logged `b4ac = 0x010067A8`).
If 0: the 0x0064 VAP-add did not bind a helper on this boot -> the 0x0065
0x5F450 chain cannot publish; record and stop Fire A (Fire B is not indicated).

### A3. the helper bytes (band / slot / mode) - the PD6 fire's missing datum

    H=$(bar0read 0x407D1C04)                       # e.g. 0x010067a8
    bar0read $(printf '0x%x' $(( H + 0x406B8000 )))  # one u32 = helper[0..3]

Decode the word little-endian: `helper[0] = b0`, `helper[1] = b1`,
`helper[2] = b2`, `helper[3] = b3`. **Record all four.**

* `helper[0]` must be 0 (the 0xF4F48 resolver returns NULL otherwise);
* `helper[1]` must be 1 (band 1; 0 = 2.4 GHz -> wrong binding, abort);
* **`helper[2]` = the slot index (0..0xF) the interval writer targets - the
  value the PD6 fire assumed to be 2;**
* **`helper[3]` = the mode the 0xF5A18 gate requires to be exactly 2** (CA
  `0xF5A24/0xF5A26`). If `helper[2] <= 0xF` and `helper[3] != 2`, this alone
  explains the PD6 fire: all three interval writers skipped while the 0x0064
  VAP-add's high-half write (CA 0xF59B4, no mode gate) still landed ->
  **Fire B (the conditional PD6B image) is indicated.**

### A4. the 16 band-1 per-slot words (the actual P15b) - PASS observable is the low half

    bar0read 0x4041E00C 0x4041E08C 0x4041E10C 0x4041E18C \
             0x4041E20C 0x4041E28C 0x4041E30C 0x4041E38C \
             0x4041E40C 0x4041E48C 0x4041E50C 0x4041E58C \
             0x4041E60C 0x4041E68C 0x4041E70C 0x4041E78C

Slot i = the i-th output line. **PASS observable: the line at index
`helper[2]` has `(value & 0xFFFF) == 0x0064`** (the S1-patched 0x0065 write;
the high half is the VAP-add's field and may be anything). The unpatched
0x0065 chain / 0x0127 tail would leave `0xFFFF`; the PD6 fire read slot 2 =
`0x00200001` (`0x20` high half + `0x1` low half = no interval write). Record
all 16 lines - the full map is the evidence.

### A5. the 16 band-0 control words (the working band) - read-path/object control

    bar0read 0x403FE00C 0x403FE08C 0x403FE10C 0x403FE18C \
             0x403FE20C 0x403FE28C 0x403FE30C 0x403FE38C \
             0x403FE40C 0x403FE48C 0x403FE50C 0x403FE58C \
             0x403FE60C 0x403FE68C 0x403FE70C 0x403FE78C

The 2.4 GHz AP beacons on this box and its `VAP+0x10` is 100. **The band-0
active slot must show `(value & 0xFFFF) == 0x64` somewhere in the 16 lines.**
This is the control that validates the whole window/read model:
* band0 shows a `0x64` slot **and** band1's `helper[2]` slot does too -> S1 is
  fine; the residual is beyond the interval (re-rank row 3/6) - record and stop,
  no PD6B;
* band0 shows **no** `0x64` anywhere -> the host read view or the object model
  itself is wrong for both bands; then the PD6 P15b negative is an instrument
  artefact and no firmware patch is indicated (a read-path lane owns it);
* band0 shows `0x64` but band1's helper slot does not -> the band-1 interval
  write path is the residual: Fire B if A3 says `helper[3] != 2`, else a
  band-1-specific decode follows.

### A6. the state machine + the cadence counter (the `state[0xb]=0` anomaly)

    bar0read 0x40817A40 0x40817A44 0x40817A48 0x40817A4C 0x4082E6D0

* `0x40817A40` = state[0..3] (expect `0x01000219`-shaped: state[1]=2);
* `0x40817A48` = state[8..0xb] - **byte 3 (bit 24-31) = state[0xb]**: the PD6
  fire read 0 here (decode boot value is 1, CA 0x48E84). Record it: with S2,
  `state[0xb] = 0` means the callback tail's wheel-node insert is not blocked
  (S2 second-order effect (b) live), which is a cadence observation, not an
  emission trigger;
* `0x40817A4C` = state[0xc..0xf] (`state[0xd]` = the drive counter);
* `0x4082E6D0` = the band-1 CB9 common-timer dword (`0x4082E6D1` = the byte
  counter); sample it twice ~300 ms apart - it must keep advancing ~10/s.

### A7. the MAC marker words (the refuted 0x6101 reading, kept as a control)

    bar0read 0x404CC548 0x404CC54C 0x404C8548 0x404C854C

Expect band1 `0x00006101/0x00006101`, band0 `0x00000101/0x00000101` (the fixed
per-band init markers; the working band is the reference). `0x6101` is **not**
an enable state - see REPORT §11 row 4.

### A8. the host-side dmesg lines

From the load log (Fire-A boot): the G15c, G16, G17 and band_start lines from
§2 verbatim. If G17 is absent or reports a nonzero `0x5F450` return
(`100`/`0x8B2D`), the beacon template was not published on this boot and the
emission chain stops before any hardware gate - record it; Fire B is not
indicated on a G17-failed boot (re-fire on a clean boot first).

## 4. Fire-A decision table

| A1 base | A3 helper | A4 band1 helper slot | A5 band0 control | verdict / next |
| --- | --- | --- | --- | --- |
| `0x40066000` | `[2]<=0xF`, `[3]==2`, `[1]==1` | `(v&0xFFFF)==0x64` | any `0x64` | **S1 verified**: the interval is in the live slot; no PD6B. Residual is beyond the interval -> re-rank row 3/6 (state/wheel + firmware-internal); capture A6/A8 for the next lane |
| `0x40066000` | `[2]<=0xF`, `[3]==2`, `[1]==1` | low16 != `0x64` | **some slot `0x64`** | the write path skipped despite the gate passing -> a *different* 0xF5A18 consumer question (e.g. board/hardware write view); re-probe the exact slot at a second address view; do NOT patch blind |
| `0x40066000` | **`[3] != 2`**, `[2]<=0xF` | low16 != `0x64` | some slot `0x64` | **the mode gate is the PD6 residual -> Fire B (PD6B)** |
| `0x40066000` | `[2] > 0xF` or `[1] != 1` or `[0] != 0` | - | - | the helper object itself is wrong; **no firmware patch helps** (the 0xF5A18 gate correctly rejects) -> host-side helper/ctx binding lane |
| not `0x40066000` | any | recompute A4/A5 with the A1 base | - | use the corrected base; the same decision table applies |
| A5 shows no `0x64` in any band-0 slot | any | any | any | **instrument artefact**: the window/read model is wrong for both bands; stop, no patch, a read-path lane owns it |
| A2 helper = 0, G17 failed, mask/page anomaly, AP not enabled | any | any | any | **abort**: power-cycle; Fire B not indicated |

Record everything with the fire: page/mask, the load log, A1-A8, the P13 scan.

## 5. Fire B - the conditional PD6B image (only on the decision-table row)

### 5.1 Build on the host (local artifact; never committed)

    PY=.provision-venv/bin/python
    B=opensource/docs/incoming/wifi-bench-tooling/tools/fw_patch_builder.py
    $PY $B --fw /home/shibbityshwab/fwpatch5g/FIRMWARE.PD4.bin --allow-other-source \
        --out /home/shibbityshwab/fwpatch5g --recipe-file \
        opensource/docs/incoming/wifi-fw-emission-patch/PD6B.recipe.json \
        --deploy-name FIRMWARE.PD6B.bin --build PD6B

Expected: `928920 B`, sha256
`0aab53ae9b970c87609fc3f625c1e8f7b7efa38e2b8b0061c5dde374a1da41b4`
(S1 2 + S2 2 + S3 1 bytes vs PD4; S3 = file `0xB5A27` only). The KAT
(`--selftest`, 186/186) rebuilds PD6B in memory from the pinned blob + the
committed PD4 recipe and asserts this sha256, the recipe windows, and the
"differs from PD6_5G by exactly one byte" fact.

### 5.2 Deploy and verify on the box (same transport as PD6_5G)

    sha256sum /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6B.bin     # the pin above
    stat -c %s /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6B.bin    # 928920
    tools/rscp.sh /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6B.bin \
        root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD6B.bin
    tools/rsh.sh root@192.168.1.1 \
        'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD6B.bin; \
         stat -c %s /lib/firmware/hi_wifi/FIRMWARE.PD6B.bin'

STOP if the box values differ. Keep PD4 (and PD6-5G) in place - rollback images.

### 5.3 The Fire-B boot

A fresh power-cycle; the same load line with
`fw_path=hi_wifi/FIRMWARE.PD6B.bin`; the same ladder (§2); then the same probe
pack A1-A8. **PASS-observables:**

* A4 at index `helper[2]`: `(value & 0xFFFF) == 0x0064` - **S3 executed** (the
  low half is the interval; the high half the VAP-add's field, unchanged);
* **P13: the 5200 MHz observer scan sees `cudy-ap-test-5g40` on channel 40**
  (external observer / second radio; the 2.4 GHz AP is the observer control);
* page `golden:1`, mask `0`, the AP-ENABLED line, and CB9 still advancing.

If A4 now reads `0x64` but P13 still sees no beacon: the interval write is
closed and the residual is the next firmware-internal candidate (the
`state[0xb]=0`/wheel cadence, REPORT §11 row 3/6); record A6/A8 and stop - do
not stack another patch blind.

## 6. PASS / PARTIAL / ABORT

**PASS (Fire A)** = the probe pack is complete and the decision-table row is
recorded (Fire A is a *decision* fire; its "pass" is the correct row, not the
beacon). **PASS (Fire B)** = A4 low half `0x64` at `helper[2]` **and** P13 sees
`cudy-ap-test-5g40` at 5200 MHz.

**PARTIAL** = package complete but the decision row is ambiguous (e.g. A4
unreadable, A5 no `0x64`): record everything, do not patch, hand to the re-rank.

**ABORT immediately if** the page is not `golden:1` / the mask is not 0, the
H2D lane closes, a probe read faults, the box stops answering, or the 2.4 GHz
control beacon stops. No retries, no second load, no `rmmod`.

## 7. Rollback

    tools/rsh.sh root@192.168.1.1 'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD4.bin'
        # must still be cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1

Power-cycle (human at the bench, recovery door armed), then the usual load line
with `fw_path=hi_wifi/FIRMWARE.PD4.bin` (or `FIRMWARE.PD6-5G.bin` to return to
the PD6 state). The patched images stay in `/lib/firmware/hi_wifi/` as local
bench artifacts; never committed, never flashed to NAND. A hard recovery is the
normal physical card procedure (power-off + RESET through the counter + TFTP);
an agent cannot recover alone.

## 8. Safety summary

Recovery armed first; UART read-only; one load, one 0x0065, one 0x0006; the
probe pack is **read-only** (bar0read PROT_READ only); no `rmmod`; no endpoint
`0001:00:00.0`; no CA `0x400392f0` write; no RC misc window read; no blind
flash; page/state/mask anomaly -> power-cycle; the patched image is local
evidence only and the box keeps PD4 for rollback.

**One-line fire order:** fresh power-cycle -> PD6-5G load (same line/ladder) ->
AP-ENABLED -> **A1-A8 probes** -> decision table -> (if `helper[3] != 2`) build
& fire PD6B -> A4 `(word&0xFFFF)==0x64` at `helper[2]` -> **P13: the 5200 MHz
scan, PASS = the beacon** -> rollback on any anomaly.
