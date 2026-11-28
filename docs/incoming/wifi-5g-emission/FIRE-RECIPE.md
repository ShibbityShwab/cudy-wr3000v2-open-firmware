# FIRE-RECIPE - wifi-5g-emission: PD10 + two-cycle (the post-stage wheel), the probe pack, the fallbacks

**Lane:** `wifi-5g-emission` (report: [REPORT.md](REPORT.md), read map:
[PROBE-PACK.json](PROBE-PACK.json), tables: [TABLES.md](TABLES.md)). This lane
builds nothing; the Lead fires. One change per fire, one rung per fresh boot,
recovery armed, UART capture read-only to an absolute path. Inherit every
non-negotiable from [`../wifi-two-cycle/FIRE-RECIPE.md`](../wifi-two-cycle/FIRE-RECIPE.md)
and `AGENTS.md`: bench link PASS by MAC `00:e0:4c:68:02:14`,
`tools/recovery-card.sh` READY, human at the bench, no typing into the tty,
never write CA `0x400392F0`, never read the RC misc window
`0x10161000..0x1016FFFF`, never rmmod after the CPU release, a
page/state/mask anomaly means power-cycle, no blind flash, `STATUS.md` names
the delivery plan.

## Deliverables of this lane

| item | value |
| --- | --- |
| firmware | **`FIRMWARE.PD10.bin`** - the already-built wheel patch, sha256 `b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07` (PD4 + S1 + S2 + S5a CA `0x4C77E` + S5b CA `0x4C784`; pinned by `../wifi-fw-wheel/`) |
| module | **the two-cycle module**, sha256 `320cba6c7dd556edd198cf9ede88e630c4619993210ee7938c7863180d4110ac` (437,432 B, 84 params; pinned by `../wifi-two-cycle/`) |
| new parameter | `vap_two_cycle=1` (default 0 = plan byte-identical; already pinned) |
| what it must produce | the wheel insert + ticks (PD10) **on a staged band-1 link** (two-cycle) -> the event-0x1F sub-3 -> the per-slot arm + the SMAC beacon-update command + the `+0x116` stamp -> **the 5200 MHz beacon on air** |

**Why this tuple.** Each half is bench-proven alone and has never been
combined: the PD10 fire ran the wheel and the sub-3 counters but had no
staging (`entry1+0x48 = 0`); the two-cycle fire staged the descriptor
(`entry1+0x48 = 0x0201D1A8`, deterministic, G1/G2 open) but ran the unpatched
firmware whose callback-tail exits keep the wheel unarmed, so the sub-3 never
ran (the live `+0x116` stamp is still 0). The decode says they are the two
halves of the same missing action (REPORT §0/§2).

## R0 - host preconditions (read-only)

    tools/bench-link.sh                    # PASS, the USB-Ethernet by MAC
    tools/recovery-card.sh                 # recovery door READY
    tools/uart-capture.sh start --label 5gemission --timeout 900
    tools/check-init-shadow.sh             # PASS

One fresh boot per sample set; a page/state/mask anomaly is not a datum.

## R1 - deploy (the two pins; verify BEFORE the fresh boot)

Deploy exactly as [`../wifi-two-cycle/FIRE-RECIPE.md`](../wifi-two-cycle/FIRE-RECIPE.md)
R1 does (same scp target, the bench link checked by MAC), with these two files:

    # firmware: the PD10 image -> the fw_path file the load line names
    scp /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin \
        <box>:/lib/firmware/hi_wifi/FIRMWARE.PD10.bin
    # module: the two-cycle artifact -> the configured module path
    scp /home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko \
        <box>:/lib/modules/6.18.60/hi5622_wifi.ko
    ssh <box> 'sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD10.bin \
        /lib/modules/6.18.60/hi5622_wifi.ko'
    # b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07  FIRMWARE.PD10.bin
    # 320cba6c7dd556edd198cf9ede88e630c4619993210ee7938c7863180d4110ac  hi5622_wifi.ko

STOP on any mismatch. Then a fresh power-cycle.

## R2 - load (the accepted R5 5G line + the ONE rung knob)

Load cfg80211 + the module with the accepted R5 5G line of
[`../wifi-two-cycle/FIRE-RECIPE.md`](../wifi-two-cycle/FIRE-RECIPE.md) R1 -
byte for byte - with exactly these two values changed vs the last fired line
(nothing else):

* `fw_path=hi_wifi/FIRMWARE.PD10.bin` (was `FIRMWARE.PD13R.bin`);
* `vap_two_cycle=1` (was 0).

Keep `vap_order_fix=0` and `ctx_create_band=0`; keep `vap_add_body6=0`,
`set_mac_twice=1`, `chan_tx_cali=1`, `set_mode_event=1`, `vap_state_syn=1`,
`band_start=1`, `beacon_static=1`, `band5g=1`, `vap5g=1`.

    for p in band5g vap5g ap_chan_wait_ms beacon_static desc_table dfs_mode \
             band_start band_start_fallback vap_add_index vap_start_module \
             vap_start_g0 vap_set_mac chan_tx_cali set_mode_event \
             vap_state_syn vap_start_fsm_mode ctx_create_band \
             vap_order_fix vap_two_cycle; do
        printf '%s=' "$p"; cat /sys/module/hi5622_wifi/parameters/$p; echo
    done
    # expect 1 1 300 1 1 1 1 0 0 0 1 1 1 1 1 1 0 0 1

Then the proven R5 boot ladder on endpoint 0000 only, the C2 pair
(`h2d_ctx_create=3`, `h2d_txq_sync72=1`, `h2d_status` phase ACTIVE ok=2
timeout=0), and `iw reg set US; iw phy phy0 interface add wlan5 type __ap;
ip link set wlan5 up`. The C2 must precede the AP start. Instance hygiene:
`tools/apstart-guard.sh` stop/status, exactly one hostapd.

## R3 - the ch40 AP start (the rung)

    cp ../wifi-5ghz-bringup/ladders/hostapd-5ghz-open.conf /tmp/hostapd-5g40.conf
    sed -i 's/^ssid=.*/ssid=cudy-ap-test-5g40/; s/^channel=.*/channel=40/' /tmp/hostapd-5g40.conf
    /usr/sbin/hostapd -dd -t /tmp/hostapd-5g40.conf 2>&1 | tee /tmp/hostapd-5g40.log

Expected dmesg (in addition to the two-cycle lines): the
`bind_cycle: COMPLETED` or `no-op` line, the `vap_start_g0 post:
mctx[0x0e]=1 ...`, `band_start post: state[1]=2 state[4]=0x00 counter=1`, and
`AP-ENABLED`. STOP on any refuse form of the bind-cycle line (designed
fail-closed) or any page/mask anomaly.

## R4 - the probe pack (read-only; `bar0read4` / `bar0read1`)

Conversion: firmware RAM phys = `0x40000000 + CA + 0x6B8000`; SMAC DTCM phys
= `0x401C0000 + (CA - 0x400000)`; device IO phys = `CA + 0x3B8000`.

Read the pack **three times**: (1) after AP-ENABLED, (2) after ~1 s, (3)
after ~3 s. The counters are the discriminator (+0x116 is re-stamped every
sub-3 tick).

| # | read | command | PASS |
| --- | --- | --- | --- |
| C0f | `entry1+0x48` | `bar0read4 0x401D65E0` | `0x0201D1A8` (staged; unchanged) |
| W0 | `entry1+0x114` dword | `bar0read4 0x401D66AC` | `0x00000100` -> then non-`0x100` once the stamp lands |
| **W1** | **`entry1+0x116` stamp** | **`bar0read1 0x401D66AE`** | **nonzero at sample 2/3 (the build ran; compare W2). On the pre-fix boot the dword W0 reads 0x00000100 -> W1 = 0 (no bit 16+); if W1 is already nonzero before this fire, a sibling builder ran but the SMAC was never re-notified after the staging - the same fire still applies** |
| W2 | `entry0+0x116` reference | `bar0read1 0x401D6596` | the band-0 value in the same boot |
| S0 | `u16[bandstate1+0x34]` | `bar0read4 0x40817A74` | the interval value the stamp is derived from |
| S1 | `u8[bandstate1+0xD]` | `bar0read1 0x40817A4D` | advances between samples (the wheel insert) |
| S2 | `u32[bandstate1+0x60]` | `bar0read4 0x40817AA0` | advances (the sub-3 tick) |
| K0 | `u8[mctx+0x5C0]` | `bar0read1 0x407D1D18` | `1` = build ready; `2` = the busy gate (FAIL discriminator) |
| K1 | `u32[mctx+0x5C4]` | `bar0read4 0x407D1D1C` | `0` after a completed build |
| P0 | `u32[perlink+0x2B8]` | `bar0read4 0x4082DCD0` | the per-slot pointer |
| P1 | `u32[perlink+0x6BC]` | `bar0read4 0x4082E0D4` | `0x004165E0` (the `+0x48` slot) |
| C0e | `u32[perlink+0x6C4]` | `bar0read4 0x4082E0DC` | `0x00010010` |
| T0 | the sub-3 table gate byte | `bar0read1 0x4082C498` | `<= 1` |
| H0 | the wheel head | `bar0read4 0x407D7FD8` | `state+0x10` (`0x0015FA50`) after the insert |
| A0-A5 | the arm controls | `bar0read4 0x404C4220 / 0x404CC548 / 0x404C480C / 0x404C6150 / 0x404C6154 / 0x404C6158` | `0x1039 / 0x6101 / 0x5 / 0x33 / 0xFF / 0xFF` |
| R0/R1 | run/suspend | `bar0read4 0x404B9220 / 0x404B9208` | bit0 set / bits 1\|4 clear |
| M0-M3 | SMAC doorbell (read-if-visible [U]) | `bar0read4 0x403EE004 / 0x403EE010 / 0x403EE01C / 0x403EE024` | the ack advances on a post |

If the `0x403EExxx` window reads all-ones/0xFFFFFFFF, record "not visible" and
do not treat it as a datum.

**PASS = the observer scan sees the SSID on 5200 MHz:**

    iw dev wlan5 info                     # AP-ENABLED, channel 40
    iw dev OBS scan freq 5200 | grep -A3 cudy-ap-test-5g40

Supporting PASS data: W1 nonzero, K0 = 1, S1 and S2 advancing between
samples, `page golden / mask 0` throughout.

## R5 - the verdict table

| datum | meaning | next |
| --- | --- | --- |
| scan sees the SSID; W1 nonzero; K0=1 | **PASS** - the sub-3 is the missing link; close the 5G emission | record, teardown |
| S1/S2 advance but K0 stays 2, W1 stays 0 | the build gate is taken busy (macair B1): the builder refuses this staged state | capture the UART ids (`0x103` busy / `0x11c` submit / `0x370` enqueue-fail), then Fix 2 below |
| S1/S2 advance, K0=1, W1 nonzero, still no beacon | the hard-MAC fetch/TBTT residual (the documented ceiling) | escalate with the M-pack + the per-link device-descriptor contents; do NOT blind-write MAC registers |
| S1/S2 do not advance | the wheel still not armed: wrong image sha, or the PD10 patch not in effect | re-verify R1; do not re-post frames |
| any page/mask anomaly | the firmware faulted | power-cycle; the boot is not a datum |

## Fix 2 (fallback; keeps PD4/PD13R firmware) - the arm-gated cave at the staging tail

If the Lead wants the fired firmware unchanged, build a cave on PD4/PD13R that
posts the vendor's own sub-3 once per staging. Design (all CAs pinned in
TABLES; the builder supports caves - the PD18 precedent):

* **hook**: CA `0x46708` (the `0x0065` staging tail; vendor instructions
  `add.w r0,sb,#0x20` / `bl CA 0xEE394` / `ldr.w r5,[r6,#0x6BC]` /
  `str r0,[r5]`, 12 bytes) -> replace the first 4 bytes with `bl <cave>`;
* **cave** (unarmed: execute the 4 vendor instructions then `b 0x46460`):
  1. execute the vendor staging tail (the 4 instructions above);
  2. if `u8[<arm word>] == 0x5A`: `band = u8[perlink+1]` (perlink = r6),
     `bandobj = CA 0xA4FC8(0, band)`, `state = bandobj + 0x14D0`,
     `u8[state+8] = 1` (force the odd tick), `CA 0x4ADF8(state)` (the vendor
     publisher -> the event-0x1F sub-3);
  3. `b 0x46460` (the vendor continuation; the armed path runs the vendor's
     4 staging instructions first, so the store is not duplicated or lost);
* arm word: a spare RAM cell in the PD19 pattern (e.g. the committed
  `0x407C02A8`-family), set by the Lead's arm step; unarmed the image is
  byte-identical in behaviour;
* the sub-3's gate list (REPORT §2.2) must hold at the staging point: gate 7
  (`u8[vapctx+0xE] == 1`) is written by the 0x0065 itself just before the
  staging; gate 6 (the band table byte) is live `<= 1` on the staged boot
  (verify with T0 in R4 before arming).

## Fix 4 (host-write diagnostic; not a substitute) - the interval stamp

Only after R4, and only as a discriminating one-byte RMW (revert afterwards):

    V=$(bar0read4 0x401D66AC)              # expect 0x00000100
    STAMP=$(bar0read1 0x401D6596)          # the band-0 reference in the same boot
    bar0write4 0x401D66AC $(( (V & 0xFF00FFFF) | (STAMP << 16) ))
    bar0read4 0x401D66AC                   # verify the byte
    # ... observer scan ...
    bar0write4 0x401D66AC "$V"             # restore

This cannot post the SMAC command and does not arm the per-slot words; a
negative does not refute Fix 1/2. Never write `0x401D65E0` (the staged
descriptor) and never touch `0x4010C220`/`0x4010E150` here (already armed).
