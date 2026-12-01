# sustain-arm - the driver TX keep-alive (round 213): the emission-continuity experiment

**Lane:** `wifi-emission-control` (the emission-continuity milestone after round 212).
**Status: BUILT + STAGED, not yet fired.** Host-only build; the fire is human-attended.

## Why

Round 212 proved the corrected LINE A rung starts a real AP on a class-C cold boot and that it
**radiates** (`AP_START=OK`, `cudy-ap-test` ch 6, -29..-35 dBm on 5 consecutive scans) - but only
for a bounded **~11 s start burst**, then silence (`../REPORT.md` §236). The campaign's decoded
model: the firmware's MAC-start/arm supervisor is **TX-event driven**; the stock's own beacon
submissions keep it alive, while our stack sends no TX events after the AP start, so the burst
dies. This arm supplies those TX events from the driver.

## What

The driver-side keep-alive (originally this lane's round-82 design, rescued from the
association-line build tree): a delayed work posts one benign 30-B auth-response-shaped mgmt frame
through the proven `hi5622_frame_post()` g0/id6 carrier every `keepalive_ms` while the AP is up.

* new source: `hi5622_keepalive.c/.h` (kernel-only; no model/device writes);
* wiring (see `0001-driver-tx-keepalive.patch`): `hi5622_keepalive_init()` in the PCI probe,
  `hi5622_keepalive_start(ctx)` right after a committed `start_ap` (`ap_started = true`),
  `hi5622_keepalive_stop()` in the host-side `stop_ap` and in the remove path;
* one new module parameter: **`keepalive_ms`** (0 = off = the round-212 behavior; the bench uses
  **5000** - shorter than the observed ~11 s burst so the deadline is bridged from the start);
* posts count against the `frame_post` budget, so the rung raises **`allow_frames`** from 64 to
  **4096** (with `frame_gap_ms=100` unchanged).

**ROUND 215 addition - the g0-id6 handler VAP-array fix** (`0002-driver-vap-array-fix.patch`):
the firmware mgmt-TX handler resolves the AP VAP by `hdr[3]` through the runtime global object's
id-0 array entry and **drops the frame when the entry is NULL** (the association line's decoded
and hardware-verified fix: EV-391/392/395). The stockparity tree lacked it, so the keepalive
frames (and the in-driver auth/assoc responses the client milestone needs) would be dropped at
the handler. Ported as `hi5622_scan_emission_vap_array_fix()` + the **`vap_fix_auto`** parameter
(default **1**; the write is the accepted gated firmware-RAM class with a readback, skipped when
the entry already matches, and undone by a power-cycle): it runs inside `start_ap` after the VAP
object becomes valid, exactly like the association line. The fire passes `VAP_FIX_AUTO=1`.

## Build (host-only; applied to the local stockparity tree)

```
tree   /home/shibbityshwab/stockparity/tree   (base: the stock-parity lane tree)
build  OUT=<wave> bash /home/shibbityshwab/stockparity/tools/build.sh
       -> EXPECT_CC 62, EXPECT_PARAMS 91 (hi5622_keepalive.o + keepalive_ms + vap_fix_auto)
result CC=62 warnings=0 errors=0; KAT 116/116 PASS; default-identity PASS
```

| artifact (round-215 build: keepalive + vap-array fix) | size | sha256 |
| --- | --- | --- |
| `hi5622_wifi.stockparity.ko` (unstripped) | 1,833,232 B | `340c56334564ff17fb66a9b4b9948c0f1e85d610ffbeb9d07d6b6ff36b25a6e0` |
| `hi5622_wifi.stockparity.strip-debug.ko` (**deployed**) | 520,840 B | `e1a9f99c4e31321abee8b9364b0a668570fed0a7b9750900f23a7a51a8a23503` |

91 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, `.symtab` present (loadable).
Build log: `build/linux-kbuild/waves/round215-vapfix-build/02-clean-build.log` (local).
Historical artifacts archived locally: the round-212 module (`d7a310ec…`, 517,572 B) in
`waves/round213-keepalive-build/round212-…ko`; the round-213 keepalive-only module (`bffce0c5…`,
519,512 B) in `waves/round215-vapfix-build/round213-keepalive-…ko`.

## Fire recipe (one human-attended cold boot)

```
bash build/assoc-final-fire-lineA.sh      # arms the recovery door, deploys, waits
# cold power-cycle the router while it waits (wall off ~5 s, on, no RESET)
```

The wrapper now passes `KEEPALIVE_MS=5000 ALLOW_FRAMES=4096 FRAME_GAP_MS=100 VAP_FIX_AUTO=1`
and uses a
**filtered ch-6 scan loop** (`iw scan freq 2437`, ~0.33 s/scan, sampled every ~1.5 s for ~3 min)
so the burst stop is timed to ~1 s instead of ~9 s. `KEEPALIVE_MS=0` reproduces the round-212
baseline exactly.

## Expected observables

* `frame post 'keepalive'`: g0 id6, 30-B 802.11 body, every ~5 s in the rung/UART dmesg
  (`posted N/4096`);
* `AP_START=OK`, `CLASS C`;
* the scan log's `cudy-ap-test` sightings should now persist **beyond the round-212 ~11 s
  window** (the BSS `last seen` age staying small across the run) - the sustained-emission result;
* if posts appear but the air still stops at ~11 s, the TX-event/deadline model is falsified and
  the residual moves to the firmware-internal gates (the SMAC beacon-update/TRX/descriptor
  candidates).

## Safety

No flash, no rmmod, one module load per boot, read-only UART; the fire wrapper refuses to run
unless the recovery door is READY and marks a run INVALID when the AP does not start.
