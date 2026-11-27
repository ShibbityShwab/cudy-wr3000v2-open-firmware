# FIRE-RECIPE - the interval-store fix fire: G18 wait-for-ack + the vendor 0x0006 re-stage + the G15 self-heal

**Lane:** wifi-0127-interval-store, 2026-11-28. **This lane never fires.** The
Lead fires with the resident bench procedure: bench link PASS, recovery card
READY, human at the bench, UART capture read-only. One rung per fresh boot,
no in-place re-post of a consumed frame. Inherit **all** non-negotiables from
`../wifi-beacon-state-0065/FIRE-RECIPE.md` and `../wifi-beacon-fix-0065/RUNBOOK-0065FIX.md`
(this fire is their R0-R6/H0-H6 executed with the new gate): recovery armed,
UART read-only, never write CA 0x400392F0, never read the RC misc window
0x10161000..0x1016FFFF, never rmmod after the CPU release, never touch
endpoint 0001:00:00.0, a page/state/mask anomaly -> power-cycle, no blind
flash. Never post key 0x0065 twice (the single-post rule).

**Module under test:** the beaconfix module e23b4fd9 (381,972 B, sha256
e23b4fd98cd8112b057a0abbb78b36aa46a8f2e119127fde33788c3510993e47, 68 params)
plus ONE new patch (three files, no new module parameter, no change to any
existing wire frame):

1. **G18** (hi5622_scan.c, after the ap_cfg post): poll the D2H readback for
   the 0x0127's response event - the firmware chain id **0x0152** (TABLES T1
   [I]) - bounded by HI5622_VAP_START_G0_WAIT_MS (300 ms). Print the mailbox
   state either way; timeout is evidence-only (G15 is the fail-closed gate).
   dmesg line: `cfg80211: start_ap beacon_static: ap_cfg staged - G18 wait:
   D2H resp id=0x%04x seen after %u ms (out0=0x%08x) - the 0x0127 chain
   settled; G15 poll next` (or `... G18 timeout after %u ms (out0=0x%08x);
   G15 poll next`).
2. **G19** (new builder + plan step): post the vendor's key-**0x0006**
   beacon-interval frame - the same g0-id1 carrier/header as the ap_cfg
   frame (12-byte HCC hdr, fb = module = 0, token[16] = 0x01, key @20..21 =
   0x0006, body_len @22..23 = 4, body[0..3] = beacon_interval LE, then the
   4-byte 0xFF pad) - placed **after ap_cfg (and G18) and before the
   0x0065**. dmesg lines:
   `cfg80211: start_ap beacon_static frame 'bcn_interval' posted (28 B, g0
   id1 key 0x0006, body {100}) - the vendor's interval message re-stages
   VAP+0x10 on every AP ctx (worker 0x8558D)` and the post-read
   `cfg80211: bcn_interval post: band+0xdb8=0x%08x VAP+0x10=0x%08x
   (expect 100/100)`.
3. **G15 repair**: replace the mismatch->refuse with mismatch -> one G19
   re-stage -> re-poll 300 ms -> mismatch -> -EIO. New dmesg lines:
   `cfg80211: start_ap beacon_static: G15 poll miss (VAP+0x10=0x%08x) -
   posting the vendor 0x0006 interval re-stage (body=100) once; G15 re-poll
   next` and the existing PASS/REFUSED lines unchanged.

Optional (same fire, second boot if needed): key 0x0007 {dtim LE} right
after the 0x0006 for VAP+0x14 (the DTIM twin, [I]).

## F0 - host preconditions (read-only)

    uname -r                                  # 6.18.60
    sha256sum /lib/modules/6.18.60/hi5622_wifi.ko   # the re-patched build (beaconfix+G18/G19)
    stat -c %s /lib/modules/6.18.60/hi5622_wifi.ko
    modinfo /lib/modules/6.18.60/hi5622_wifi.ko | grep -c '^parm:'   # 68 (no new param)
    D=/sys/bus/pci/devices/0000:00:00.0
    cat $D/boot $D/status                     # page 0x86807FEF / state 1 / mask 0

STOP if the sha/size/param count differs; a fresh power-cycle before the load
is required. The image answers SSH at **192.168.1.1**.

## F1 - deploy + load (the accepted R5 line, byte-for-byte, with the
single-post knobs)

    scp /tmp/intervalstore-art/hi5622_wifi.ko root@192.168.1.1:/lib/modules/6.18.60/hi5622_wifi.ko
    insmod /lib/modules/6.18.60/hi5622_wifi.ko fw_path=hi_wifi/FIRMWARE.PD4.bin \
        wifi_block_path=hi_wifi/wifi_block.bin allow_frames=32 frame_gap_ms=100 \
        h2d_send_budget=10 vap_start_first=1 vap_start_mode=1 vap_start_module=0 \
        vap_add_index=0 vap_start_g0=1 scan_dwell_ms=60 hcc_poll_ms=5 hcc_trace=0 \
        stop_ap_mode=0 mgmt_diag=0 rx_enable=1 rx_refill_wm=75 beacon_static=1 \
        beacon_vap_start=1 wpa_keys=1 wpa_key_module=0 sta_join=0 ht_mode=0 vht_cap=0 \
        band_vendor=0 scan_band_cfg=0 band5g=1 vap5g=1 ap_chan_wait_ms=300 desc_table=1 \
        dfs_mode=1 band_start=1 band_start_fallback=0 he_caps=1 ba_enable=0 mgmt_tx=0 \
        mgmt_rx=0 sta_ops=0 eapol_rx=0 sta_user_del=0 data_tx=0 data_tx_peer=1 \
        data_tx_protect=0 data_tx_timeout_ms=200 txq_publish=1 cfg80211_auto=1 \
        ap_start_mode=0 rd_ab_write=0 hcc_cece_mode=0 allow_unseeded_release=0

Then the proven boot ladder on endpoint 0000 ONLY, the interface add BEFORE
the C2 pair (the clean user_add refusal), the C2 pair with **TYPE 1**, `iw
reg set US`, and the wlan5 __ap interface (RUNBOOK-0065FIX H1).

## F2 - the ch40 AP start and the expected dmesg (in THIS order)

    ip link set wlan5 up
    sed -i 's/^interface=.*/interface=wlan5/; s/^ssid=.*/ssid=cudy-ap-test-5g40/; s/^hw_mode=.*/hw_mode=a/; s/^channel=.*/channel=40/' /etc/hi5622/hostapd-open-5g40.conf
    /usr/sbin/hostapd -dd -t /etc/hi5622/hostapd-open-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

    cfg80211: start_ap beacon_static=1 plan (10 steps): vap_add desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    frame post 'ap_cfg': ... consumed ...
    cfg80211: start_ap beacon_static: ap_cfg staged - G18 wait: D2H resp id=0x0152 seen after N ms (out0=0x...) - the 0x0127 chain settled; G15 poll next
    cfg80211: start_ap beacon_static: ap_cfg staged - G15 poll: VAP+0x10 = 0x00000064 == beacon_interval 100 after N ms (G15 pass ...)   <- or the G15-poll-miss + re-stage pair
    cfg80211: start_ap beacon_static frame 'bcn_interval' posted (28 B, g0 id1 key 0x0006, body {100}) - the vendor's interval message ...
    cfg80211: bcn_interval post: band+0xdb8=0x00000064 VAP+0x10=0x00000064 (expect 100/100)
    frame post 'vap_start_g0': ... consumed ...   <-- THE ONLY 0x0065
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 ... (G12 pass)
    cfg80211: vap_start_g0 G16 post: perlink=... b6c4=16 b6c6=1 (G16 pass - P14b 16/1)
    frame post 'band_start': ... consumed ...
    cfg80211: band_start post: module=0 ... state[1]=2 state[4]=0x00 counter=1 ...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (single-post)

Exactly **one** `frame post 'vap_start_g0'` per boot; the G15 PASS line must
show **0x00000064** before the 0x0065 (whether directly or after the one
bounded re-stage).

## F3 - the read-only probe pack (verification)

Conversion: firmware RAM phys = `0x40000000 + CA + 0x6B8000`; device IO phys
= `CA + 0x3B8000`. Read with the committed read-only helper.

| # | object | phys / path | expect on PASS |
| ---: | --- | ---: | --- |
| G15 | u32[VAP+0x10] after ap_cfg (+re-stage) | two-step via mctx+0x190 (mctx 0x119758) | **0x00000064** |
| G19 | band+0xDB8 / VAP+0x10 after the 0x0006 | bandobj 0x15E570+0xDB8 | **0x00000064 / 0x00000064** |
| G16a | u32(mctx+0x4B0) / u32(0x15FF70) | 0x40819C08 / 0x40817F70 | equal, nonzero |
| P14b | perlink+0x6B8/+0x6C0/+0x6C4/+0x6C6 (ctx+0x4B0 record) | 0x4082E0D0/0x4082E0D8/0x4082E0DC/0x4082E0DE | nonzero / nonzero / **16** / **1** |
| P14c | the +0xC00 record (the R5 fire's P14 base) | 0x4082ECD0/0x4082ECD8/0x4082ECDC | compared with P14b (repoint discriminator) |
| P1 | 0x4010C220 | 0x404C4220 | contains **0x1029** |
| P16 | 0x40101220 | 0x404B9220 | **bit0 = 1** after the 0x0242 |
| P9 | band1 run-state (bandobj+0x14D0) | 0x40817A40 | u8+1 = 2, u8+4 = 0x00, u32+0x64 = 1 |
| P13 | on-air beacon | `iw dev OBS scan freq 5200` | **cudy-ap-test-5g40** |

**PASS iff** G15 = 0x64 (surviving), G19 = 100/100, G16a equal/nonzero,
P14b = nonzero/nonzero/16/1, P9 counter = 1 with state[4]=0x00, P1 contains
0x1029, P16 bit0 = 1, and P13 shows the 5200 MHz beacon; page 0x86807FEF /
state 1 / mask 0 throughout, exactly one 0x0065 in dmesg, and the trailing
ap_vap_start SKIPPED line present.

## F4 - verdict table (one rung per boot)

| observation | meaning | next single change |
| --- | --- | --- |
| all PASS incl. P13 | the interval survives + the single 0x0065 was the remaining gap | close the lane |
| G15 passes directly (no re-stage) | the 0x0127's own store survived this boot (supersede did not fire) | record it; the re-stage is the insurance |
| G15 miss -> one 0x0006 re-stage -> G15 pass | the supersede fired and the vendor's message repaired it - the fix works as designed | proceed; capture the miss line as the discriminator |
| G15 miss -> re-stage -> VAP+0x10 still != 100 | the supersede repeats after the 0x0006 (a live re-initializer) | STOP before the 0x0065; capture band+0xdb8 vs VAP+0x10 and the D2H mailbox; next = identify the re-initializer from the 0x0006->0x0065 window |
| G18 timeout | the D2H response id guess (0x0152) is wrong or the mailbox read differs | evidence-only; G15 still decides; record out0/out1 and retry the id from the captured event |
| P14b zero but P14c nonzero | the per-link repoint still fires | hand to the G16/repount discriminators (u32(0x15FF70) before/after each step) |
| P14b = 16/1 and G15/G19 = 100 but P13 no beacon | the interval is fixed; the remaining gap is the firmware-internal cadence/emission | hand to the beacon-driver-id probe pack - NOT another reorder |
| any -EIO refusal before the 0x0065 | clean negative | power-cycle, capture the pack, report - do not relax a gate in this boot |
| page/state/mask anomaly | firmware fault | power-cycle, bench recovery, capture UART |

## F5 - abort rules (inherited + new)

1. One rung per boot; never re-post a consumed frame in the same boot.
2. Exactly one 0x0006 per boot (the re-stage is a single bounded attempt,
   never a loop); a G15 refusal must abort BEFORE the 0x0065.
3. Never post key 0x0065 twice (the single-post rule).
4. Never use the 0x0242 forced start (subcmd 2) as a shortcut.
5. Never write CA 0x400392F0; never read the RC misc window; never rmmod.

## F6 - what the Lead captures (host-side, read-only)

* the full plan line and every dmesg line, including the G18 wait line, the
  G15 poll line(s), the 0x0006 post + post-read lines, the single 0x0065
  post line and the trailing SKIPPED line;
* the G15/G19/G16a, P14b/P14c, P1, P16, P9 values and the P13 observer scan;
* u32(0x15FF70) and u32(mctx+0x4B0) before AND after the 0x0242;
* the D2H mailbox words (out0..out4) around the ap_cfg window (the G18
  evidence);
* the page/state/mask triple and a UART capture (read-only, absolute path).

## F7 - THE CORRECTED RE-FIRE (supersedes F2-F4's G15/G19 gating)

Added 2026-11-28 after the beacon fire 2 post-mortem (REPORT §8 / TABLES
T11-T13, 90/90 selftest). The fire proved the 0x0006's band+0xDB8 write
LANDS (0x64) while the G15/G19 VAP+0x10 read returns 0xFFFFFFFF - a PCIe
unmapped-read artifact: the VAP record (firmware-CPU 0x01010F18) is
OUTSIDE the host's firmware-RAM window (region 5: BAR0 0x6B8000..0x8CFFFF,
size 0x218000), and the helper's stale range check (0x107FFFF) silently
reads beyond it. The store landed on the record; the gate never read it.
Everything else in this recipe (F0/F1, the single-0x0065 rule, the abort
rules) stays; only the interval gate's READ ADDRESS and gating change.

### F7a - the corrected gates (three small source changes, no new param)

1. **G15c (corrected interval gate, replaces the G15 VAP+0x10 poll).**
   After the ap_cfg post: poll `u32[band+0xDB8]` where
   `bandobj = fw_ram_read(mctx + 0x4B8)` (= 0x15E570) and the field is at
   CPU **0x15F328** - the worker 0x8558D's unconditional store, host-
   readable, fire-proven 0x64. Bounded by
   HI5622_VAP_START_G0_WAIT_MS. Fail-closed ONLY on band+0xDB8 != interval.
   Print the VAP pointer (`u32[0x1198E8]`, expect 0x01010F18) and
   VAP+0x10 (expect 0xFFFFFFFF - the artifact) as EVIDENCE ONLY; never
   gate on them. dmesg:
   `cfg80211: start_ap beacon_static: ap_cfg staged - G15c poll: band+0xdb8=0x%08x == beacon_interval %u (CPU 0x15f328) after %u ms (G15c pass); VAP ptr=0x%08x VAP+0x10=0x%08x (evidence-only - the VAP record 0x0101xxxx is outside the host firmware-RAM window)`
2. **G19c (corrected post-read).** The vendor 0x0006 re-stage stays
   (vendor-faithful, exactly one per boot); its post-read gates on
   band+0xDB8 == interval only; VAP+0x10 stays evidence-only. dmesg:
   `cfg80211: bcn_interval post: band+0xdb8=0x%08x (gate, expect %u) VAP+0x10=0x%08x (evidence-only) VAP ptr=0x%08x`
3. **G15 self-heal re-scoped.** The one bounded re-stage now triggers on a
   band+0xDB8 miss (not a VAP+0x10 miss); still exactly one 0x0006 per
   boot, still -EIO before the 0x0065 if the band mirror cannot be made to
   read 100.

### F7b - the expected dmesg (in THIS order)

    cfg80211: start_ap beacon_static plan (10 steps): vap_add desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval vap_start_g0 band_start ap_vap_start
    frame post 'ap_cfg': ... consumed ...
    cfg80211: start_ap beacon_static: ap_cfg staged - G15c poll: band+0xdb8=0x00000064 == beacon_interval 100 (CPU 0x15f328) after N ms (G15c pass); VAP ptr=0x01010f18 VAP+0x10=0xffffffff (evidence-only - ...)
    frame post 'bcn_interval': ... consumed ...
    cfg80211: bcn_interval post: band+0xdb8=0x00000064 (gate, expect 100) VAP+0x10=0xffffffff (evidence-only) VAP ptr=0x01010f18
    frame post 'vap_start_g0': ... consumed ...   <-- THE ONLY 0x0065
    cfg80211: vap_start_g0 post: mctx[0x0e]=1 ... (G12 pass)
    cfg80211: vap_start_g0 G16 post: perlink=... b6c4=16 b6c6=1 (G16 pass - P14b 16/1)
    frame post 'band_start': ... consumed ...
    cfg80211: start_ap beacon_static: trailing ap_vap_start SKIPPED (single-post)

### F7c - the corrected probe pack (verification)

| # | object | phys / path | expect on PASS |
| ---: | --- | ---: | --- |
| G15c | u32[band+0xDB8] after ap_cfg (bandobj 0x15E570 -> CPU 0x15F328) | **0x00000064** |
| G19c | u32[band+0xDB8] after the 0x0006 | **0x00000064** |
| V-ev | u32[ctx+0x190] (CPU 0x1198E8) - the VAP ptr | 0x01010F18 (stable) |
| V-ev2 | u32[CPU 0x01010F28] - VAP+0x10 | 0xFFFFFFFF (window artifact; NOT a firmware value; never gates). Optional corrected read (evidence-only, NEW viewport): device 0x02210F28, expect 0x64 [U] |
| G12 | mctx[0x0e] after the single 0x0065 | 1 |
| P14b | perlink+0x6C4/+0x6C6 | **16 / 1** |
| P13 | on-air beacon | `iw dev OBS scan freq 5200` shows **cudy-ap-test-5g40** |

**PASS iff** G15c = 0x64, G19c = 0x64, exactly one 0x0065 in dmesg, G12
mctx[0x0e]=1, P14b = 16/1, and P13 shows the 5200 MHz beacon; page
0x86807FEF / state 1 / mask 0 throughout and the trailing ap_vap_start
SKIPPED line present. The VAP+0x10 = 0xFFFFFFFF evidence line is EXPECTED
on PASS (it is the corrected explanation, not a failure).

### F7d - corrected verdict rows (replace the F4 rows about VAP+0x10)

| observation | meaning | next single change |
| --- | --- | --- |
| G15c/G19c = 100, single 0x0065, P14b 16/1, P13 beacon | the interval survives at the readable mirror and the single 0x0065 was the remaining gap | close the lane |
| VAP+0x10 = 0xffffffff WITH band+0xdb8 = 100 | EXPECTED - the out-of-window artifact (T11e); evidence only | proceed; never a refusal on its own |
| band+0xdb8 != 100 after the (one) re-stage | a REAL store failure at the readable mirror | STOP before the 0x0065; capture band+0xDB8, the VAP ptr and the D2H mailbox |
| VAP ptr != 0x01010f18 at the readback | the record was re-bound (a real pointer change) | STOP; capture the pointer before/after each plan step |
| P14b zero but the rest pass | the per-link repoint still fires | hand to the G16/repoint discriminators |
| P14b = 16/1 and G15c/G19c = 100 but P13 no beacon | the interval is fixed; the remaining gap is the firmware-internal cadence/emission | hand to the beacon-driver-id probe pack - NOT another reorder |
| page/state/mask anomaly | firmware fault | power-cycle, bench recovery, capture UART |
