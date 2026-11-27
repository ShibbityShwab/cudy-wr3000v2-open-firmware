# NEXT BENCH BLOCK (2026-11-28) - the consolidated fire order

One fresh power-cycle per rung, never `rmmod`, recovery door armed, every fire attended.
All three phases are staged on disk; nothing needs building.

## Phase 1 - the 2.4 determinism gate (`beaconvar2g`)

Deploy `/home/shibbityshwab/beaconvar/artifacts/hi5622_wifi.ko` (sha `88efb005...5060`) and
run the PD5B R5 load line with `fw_path=hi_wifi/FIRMWARE.PD4.bin` (FIRE-RECIPE in
`../wifi-beacon-variance/FIRE-RECIPE.md`), the ch6 hostapd. **PASS = the AP beacons on 3
consecutive boots** + the gate lines + the arm evidence (`0x40108214=0xF`).
Until this passes, the RX rungs are non-deterministic (the AP beacon is the stimulus
precondition). If a boot classifies B or A, run `sh /root/beaconvar-2g-probe.sh` and record.

## Phase 2 - the RX class verdict (`PD5C`)

On a Phase-1-passing boot: deploy `FIRMWARE.PD5C.bin` (`470dfd53...51c11`, staged on the box)
on the 2.4 load line, ladder + W2 + C2 TYPE 1 + AP, then arm `0x407C0390 = 0x5A` (read back),
the auth stimulus. **PASS = g1 id13 > 0** (the class fix delivers; the F1 closes). A negative
names the next gate from the funnel counters at `0x407C0318/0x407C031C`
(`../wifi-rx-post-class/FIRE-RECIPE-PD5C.md`, decision table at line 184). Unarmed = PD4
behaviour (boot-safe).

## Phase 3 - the feature rungs (this pack's FIRE-ORDER.md)

w3knob (RX gate re-confirm) -> beaconfix3 (5G) -> monitor2 R1 (two boots) -> dfs160b
R1a/R1b -> app-ie -> rc2 -> twt -> ba-tx B2 -> ba-skeleton B1/B2. Each rung's load line,
expected PASS and rollback are in `FIRE-ORDER.md`.

## Optional - the 5G M-pack re-confirm

On any 5G boot: `PD10` (`b9642722`) + the R5 5G line -> `bar0read3 0x404C6150` (expect the
TRX triplet `0x33`); the residual is the SMAC hard-MAC TBTT/descriptor fetch
(`../wifi-fw-macair/FIRE-RECIPE.md`).

## Rollback everywhere

Reload the base firmware line (`fw_path=hi_wifi/FIRMWARE.PD4.bin`) and power-cycle; restore
the module from the firepack. No flash, no partition writes.

## Phase 0 (NEW, supersedes the older order) - THE FIX FIRE (the combined module)

Deployed: `/lib/modules/6.18.60/hi5622_wifi.ko` sha `7dbb7e29...0f42` (393,344 B, 70 params =
beaconfix3 68 + `ctx_create_band` + `vap_set_mac`). The load line = the PD5B R5 line with
`fw_path=hi_wifi/FIRMWARE.PD4.bin` + **`ctx_create_band=1 vap_set_mac=1`**, interface before C2,
C2 TYPE 1, ch6 hostapd, the auth stimulus.

PASS markers: the `vap_start_g0 pre` line shows **`count=1 entry0=0`** (not `count=2 entry0=4`),
exactly one `cfg80211: vap_set_mac: posted g0 id1 key 0x0000 body <wlan0 MAC>` line, AP-ENABLED,
the host scan sees `cudy-ap-test-he`, and after the auth burst **host `g1 id13 > 0`** with page
`0x86807FEF`/state 1/mask 0. That is the F1 closure (the live client's frames on our stack).

If the pre line still shows `count=2 entry0=4` the C2 band didn't take; if `vap_set_mac` is
missing the param didn't apply; if the scan is empty the beacon variance applies (fall back to
Phases 1-3). Rollback: restore the previous module from the firepack and the PD4 firmware line.
