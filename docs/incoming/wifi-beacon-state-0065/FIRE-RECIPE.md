# FIRE-RECIPE - the 0x0065 beacon-state verification pass and the corrected host-message fix

**Lane:** wifi-beacon-state-0065. **This lane never fires.** The Lead fires
with the resident bench procedure (bench link PASS, recovery card READY,
human at the bench, UART capture read-only). One change per fire, one rung
per fresh boot, no in-place re-post of a consumed frame. Inherit **all**
non-negotiables from ../wifi-band1-start-send/FIRE-RECIPE.md,
../wifi-band1-start-send-5/FIRE-RECIPE.md and ../wifi-fire-prep/RUNBOOK-R5.md:
recovery armed, UART read-only (never type to the tty), never write CA
0x400392F0, never read the RC misc window 0x10161000..0x1016FFFF, never rmmod
after the CPU release, a page/state/mask anomaly -> power-cycle, no blind
flash.

**What changed (the corrected fix - NOT a reorder):**

1. **G15 (new fail-closed gate, driver side).** After the ap_cfg (0x0127)
   post, poll `u32[VAP+0x10]` (VAP = u32(mctx+0x190)) until it equals the
   staged `beacon_interval` (bounded, 300 ms). Only then may the 0x0065 be
   posted. If it reads 0xFFFFFFFF / 0 / a different value at timeout: STOP
   before the 0x0065 (clean negative, -EIO, power-cycle). This is the
   vendor's synchronous-response wait in host form - the 0x0127's interval
   store (0x84F4A, conditional on body[0]!=0) is the only VAP+0x10 writer,
   so a mismatch means the store did not survive the VAP object's
   finalization.
2. **G16 (new fail-closed gate, driver side).** Pre-0x0065: read
   u32(mctx+0x4B0) (must be nonzero and equal u32(0x15FF70)) and
   u8(perlink+0x6C6) (must be 0 on a fresh VAP). Post-0x0065: re-read
   perlink+0x6B8/+0x6C0/+0x6C4/+0x6C6 at the ctx+0x4B0 record (P14b) - the
   0x0065's only build preconditions are u32(ctx+0x4B0)!=0 and 6C6!=1.
3. **G17 (new read-only evidence).** Read u32(ctx+0x4A0)/u32(ctx+0x49C)/
   u16(ctx+0x4A6)/u8(ctx+0x4F7) after each 0x0065 post: they say which
   0x5F450 outcome ran (published template = success; 0/0 + stale = 100;
   the 0x8B2D half-state) and whether a second 0x0065 tore the template
   down (0x5E95C clears 0x4A0/0x49C).
4. **Single-post the 0x0065.** With vap_start_g0=1, the trailing
   `ap_vap_start` (beacon_vap_start=1, scan.c 2986-3010) must be skipped:
   it re-posts key 0x0065 and, when ctx+0x4A0 is set, its tail runs the
   0x5E95C teardown + 0x971D8 + 0x5F450 rebuild. The vendor posts
   hmac_config_start_vap_event once. (Fire with beacon_vap_start=0, or the
   gate that refuses the trailing post when vap_start_g0 already posted.)
5. **P14b + P16 probes (read-only).** Read the beacon state at BOTH records
   (0x175A18 = the ctx+0x4B0 per-link the 0x0065 writes, and 0x175A18+0xC00
   = the record the R5 fire's P14 probed) and 0x40101220 (bit0 must be 1
   after the 0x0242's 0x4AF0C - the fire never read it).

**Module under test:** the R5-merged module e0f3a2df + the G15/G16/G17 gates
and the single-post change (one new dmesg evidence line per gate; no new
module parameter, no frame byte change). If a re-patched module is not
available for this fire, run the existing e0f3a2df with `beacon_vap_start=0`
and capture the G15/G16/G17 reads through the read helper only (the dmesg
will lack the gate lines; the probes still decide).

## R0 - host preconditions (read-only)

    uname -r                                  # 6.18.60
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko    # the re-patched build, else e0f3a2df...
    modinfo -p /lib/modules/6.18.60/hi5622_wifi.ko | grep -E '^(vap_start_g0|beacon_vap_start|band_start|ap_chan_wait_ms):'
    D=/sys/bus/pci/devices/0000:00:00.0
    cat $D/boot $D/status                     # page 0x86807FEF / state 1 / mask 0

STOP on any mismatch; a fresh power-cycle before the load is required.

## R1 - load (the R5 line with the single-post knob)

    insmod ... hi5622_wifi.ko fw_path=hi_wifi/FIRMWARE.PD4.bin \
        ... beacon_static=1 beacon_vap_start=0 vap_start_g0=1 band5g=1 vap5g=1 \
        ap_chan_wait_ms=300 desc_table=1 dfs_mode=1 band_start=1 \
        band_start_fallback=0 he_caps=1 ba_enable=0 ap_start_mode=0 ...

(beacon_vap_start=0 disables the trailing second 0x0065; everything else is
the accepted R5 line from ../wifi-fire-prep/RUNBOOK-R5.md H1.) Then the
proven boot ladder on endpoint 0000 ONLY, the interface add BEFORE the C2
pair (the clean user_add refusal), the C2 pair with **TYPE 1**, `iw reg set
US`, and the wlan5 __ap interface.

## R2 - the ch40 AP start (unchanged from the R5 recipe)

    cp ../wifi-5ghz-bringup/ladders/hostapd-5ghz-open.conf /tmp/hostapd-5g40.conf
    sed -i 's/^ssid=.*/ssid=cudy-ap-test-5g40/; s/^channel=.*/channel=40/' /tmp/hostapd-5g40.conf
    /usr/sbin/hostapd -dd -t /tmp/hostapd-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

Expected new dmesg lines (in addition to the R5 order lines):

    cfg80211: start_ap beacon_static: ap_cfg staged - G15 poll: VAP+0x10 = 0x00000064 == beacon_interval 100 after N ms
    cfg80211: vap_start_g0 pre: ... perlink=0x00175a18 plink6c6=0 (G16 open) ...
    cfg80211: vap_start_g0 post: ... plink6c6=1 plink6c4=16 (G16 pass - the beacon state exists at the ctx+0x4B0 record)
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (vap_start_g0 already posted the 0x0065 - single-post)

## R3 - the read-only probe pack (verification)

Conversion: firmware RAM phys = 0x40000000 + CA + 0x6B8000; device IO phys =
CA + 0x3B8000. Read with the committed read-only helper.

| # | object | phys | expect on PASS |
| ---: | --- | ---: | --- |
| G15 | u32[VAP+0x10] after ap_cfg | two-step via 0x829458/0x82a504 -> mctx -> +0x190 -> +0x10 | **0x64** (100) before the 0x0065 |
| G16a | u32(mctx+0x4B0) / u32(0x15FF70) | 0x40819C08 / 0x40817F70 | equal, nonzero (0x175A18) |
| P14b | perlink+0x6B8/+0x6C0/+0x6C4/+0x6C6 (ctx+0x4B0 record) | 0x4082E0D0/0x4082E0D8/0x4082E0DC/0x4082E0DE | nonzero / nonzero / **16** / **1** |
| P14c | the +0xC00 record (the R5 fire's P14 base) | 0x4082ECD0/0x4082ECD8/0x4082ECDC | compare with P14b - settles the repoint |
| G17 | ctx+0x4A0/0x49C/0x4A6/0x4F7 | 0x4081BDF8/0x4081BDF4/0x4081BDFE/0x4081BE4F | template published, len <= 0x398 |
| P1 | 0x4010C220 | 0x404C4220 | contains 0x1029 |
| P16 | 0x40101220 | 0x404B9220 | **bit0 = 1** after the 0x0242 (0x4B012) |
| P9 | band1 run-state | 0x40817A40 | u8+1 = 2, u8+4 = 0x00, u32+0x64 = 1 (one start) |
| P12 | RF image two-step | perlink+0x2D8 -> R+0x3A8/0x3AC | 0x01800060 / 0x03E6138A |
| P13 | on-air beacon | 'iw dev OBS scan freq 5200' | **cudy-ap-test-5g40** (the rung) |

**PASS iff** G15 = 0x64, G16a equal/nonzero, P14b = nonzero/nonzero/16/1,
P9 counter advances exactly once per 0x4AF0C start, P1 contains 0x1029,
P16 bit0 = 1, and P13 shows the 5200 MHz beacon; page 0x86807FEF / state 1
/ mask 0 throughout.

## R4 - verdict table (one rung per boot)

| observation | meaning | next single change |
| --- | --- | --- |
| all PASS incl. P13 | the interval survival + single-post was the remaining gap | close the lane; no further change |
| G15 times out (VAP+0x10 != 100 before the 0x0065) | the 0x0127 store does not survive even with the poll - the VAP object is finalized after the staging | STOP before the 0x0065 (clean negative); report the poll values; next = the vendor's per-frame response sync on the 0x0127 itself |
| G16a fails (mctx+0x4B0 == 0 or != u32(0x15FF70)) | the per-link was never bound / was repointed - the 0x0065's only build-skip | STOP before the 0x0065; report both words |
| P14b zero but P14c nonzero | the per-link was repointed to the +0xC00 record and the build landed on the orphan | capture u32(0x15FF70) before/after each step; next = who repoints (band-start path / second 0x0065) |
| P14b = 16/1 but P13 still no beacon | the beacon state now exists and the interval survived - the remaining gap is the firmware-internal cadence/emission gate | hand to the beacon-driver-id probe pack (0x40101220 bit0, CB9, the wheel) - NOT another reorder |
| P16 bit0 == 0 after the 0x0242 | 0x4AF0C did not run its 0x4B012 store | capture the band_start post line + P1/P9 |
| P9 counter advances repeatedly / state1 flips | a second start path is running | capture which frame triggered it; stop |
| any G15/G16 refusal before the wire | clean negative | power-cycle, capture the pack, report - do not relax a gate in this boot |
| page/state/mask anomaly | firmware fault | power-cycle, bench recovery, capture UART |

## R5 - abort rules (inherited + new)

1. One rung per boot; never re-post a consumed frame in the same boot.
2. A G15/G16 refusal must abort BEFORE the 0x0065: no half-started ladder.
3. Never post key 0x0065 twice in one boot (the single-post rule is the fix;
   the second post's 0x5E95C tears the first template down).
4. Never use the 0x0242 forced start (subcmd 2) as a shortcut.
5. Never write CA 0x400392F0; never read the RC misc window; never rmmod.

## R6 - what the Lead captures (host-side, read-only)

* the full plan line and every dmesg line, including the new G15/G16 poll
  lines and the "trailing ap_vap_start SKIPPED" line;
* the G15/G16/G17, P14b/P14c, P1, P16, P9, P12 values and the P13 observer
  scan;
* u32(0x15FF70) and u32(mctx+0x4B0) before AND after the 0x0242 (the repoint
  discriminator);
* the page/state/mask triple and a UART capture (read-only, absolute path).
