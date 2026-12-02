# FALLBACK-ARMS - the ranked next arms if the keepalive does not sustain the emission

**Lane:** `wifi-emission-control`, round 216 (host-only planning; no device action).
**Use:** after the next fire's RUN VERDICT. Read **F0 first** - a missing arm is a staging defect,
not a firmware finding.

## The decision tree (from the fire's verdict)

| fire result | reading | next |
| --- | --- | --- |
| `KEEPALIVE POSTS = 0` / no `start_ap vap-array fix:` line / `RUN INVALID` | the arm did not run | **F0** (fix staging, re-fire; not a firmware datum) |
| posts present, `AP_START=OK`, sightings persist across the window | **sustained** | milestone 3: the client association (the same fire's client line + a tuned fire if needed) |
| posts present, `AP_START=OK`, air still dies ~11 s | the TX-event/deadline model is falsified | **F1**, then **F2**, then **F3/F4**, with **F5** quantifying class variance |
| `CLASS A` (state exists, MAC not armed) on a cold boot | the class-A early-return documented in the variance lane (CA 0x4AF2C) | **F5** (and the variance lane's `beaconvar2g` module as the deterministic arm) |

## F0 - staging check (no rebuild, no fire needed)

Confirm from the fire's `box-out.log`/`fire.log`:
* `param keepalive_ms=<n>` and `param vap_fix_auto=1` lines (the rung's param proof);
* `frame post 'keepalive'` lines with `posted N/4096` (the keepalive posts);
* `start_ap vap-array fix: ... (rc=0 readback ...)` (the handler fix landed);
* the preflight lines (`preflight: keepalive_ms=1 vap_fix_auto=1 param(s) present`).
If any is missing, the next step is a staging fix + one re-fire - do not record a firmware result.

## Round-217 datum (the current starting point)

The combined arm (keepalive 5000 ms + the VAP-array fix) was fired on a class-C cold boot: the
emission window went from **~11 s to ~54-57 s** of continuous on-air activity (39 consecutive
scans), with the AP answering scans throughout, the VAP-array fix landing, and 43-52 keepalive
posts; the posts continued past the stop, and the post-window firmware snapshot still read fully
armed (only the D2/D4/D5 start-settling fields changed). So the arm **extended** the window but
did not sustain it: the next continuity experiment is F1, and the client association now has a
~54-57 s window to use (the round-218 wrapper timing fix starts the client inside it).

## The deadline-model test now built into every fire (round 219)

The lane's supervisor decode (§54/§55) has the MAC-start/arm machine writing a **40000-unit
deadline to the band object's `+0x1544`** and re-running on every frame TX submission (and on the
mgmt-TX completion). The rung now carries a **read-only machine-timeline sampler**: every ~1.5 s
across the emission window it prints `state` (+0x14D0), `s4` (+0x14D4), `ctr` (+0x64), `mir`
(+0xDB8), `deadline` (+0x1544) and `p1540`. The addresses are band-object CA 0x0015CA08 ->
host phys 0x40814A08; verified read-only on the post-fire boot (state 0x219, counter 0xF1=241,
mirror 0x64, deadline word readable = 0x5785 idle). **Interpretation:** if `deadline` is
refreshed/advanced by the 5 s keepalive posts, F1 density should extend the window; if it is set
once and runs down to the ~57 s stop, the bound IS the deadline and F1 cannot help (go to F3/F4).

**Round-221 CORRECTION (supersedes the round-220 text that stood here):** `FUN_0010338c` is a
**64-bit division** (`udiv64`; `FUN_001033c8` is its division core, `FUN_00103538/560` are clz
helpers), so the machine's call is **`now / 40000`** and the stored `+0x1544` is a **coarse
timestamp of the machine's last run**, not a scheduled deadline. The sampler trace therefore
reads: **advancing** during the window and the dead period = the machine keeps running (residual =
the MAC/TX gate); **frozen at the stop** = the machine stopped being invoked. See lane §245.

## F1 - keepalive density variants (no rebuild; one cold boot each)

The wrapper exposes the arm as env, so no artifact change is needed:

```
KEEPALIVE_MS=2000 CLIENT=0 bash build/assoc-final-fire-lineA.sh   # denser event stream
KEEPALIVE_MS=1000 CLIENT=0 bash build/assoc-final-fire-lineA.sh   # denser still
```

Rationale: if the supervisor's deadline is shorter than 5 s (or counts a different event), a
denser post stream should extend the window. Evidence: posts at the new cadence + the sighting
window length in `scan.log` (the post-window classifier snapshot adds the firmware side).
Decision: the window tracking `KEEPALIVE_MS` = the deadline model holds; tune to the longest
interval that sustains (fewer posts = less overhead).

## F2 - the keepalive frame shape/subtype (one rebuild + one cold boot) - **BUILT (round 250) [V]**

**Status: BUILT and plumbed (2026-12-02).** The driver's keepalive now takes **`keepalive_shape`**:
`0` = the historic 30-B auth response (byte-identical default), `1` = a probe response (fc 0x50,
broadcast, the fixed fields), `2` = a **beacon** (fc 0x80, broadcast + the 12-byte fixed fields).
Built: CC=62, warnings=0, **params=92**, ALL GATES PASS - module
`hi5622_wifi.stockparity.strip-debug.ko` **521,360 B** sha256
`c6536119826fe7fb513962cc804b25fed21e2d2bb3f2af255a59bd1a0514e243` (unstripped `d6fca473…`
1,834,676 B); the `wifi-stock-parity/FIRE-RECIPE.md` pins are updated. Fire:
`KEEPALIVE_SHAPE=2 KEEPALIVE_MS=5000` (the rung's insmod takes `keepalive_shape=$KA_SHAPE`; the
wrapper passes it with a fail-closed shape preflight, exit 9 on a stale artifact). Expected
observable: the scan-observed emission window length vs the shape-0 baseline (~57 s); the
rung's post-window snapshot for any firmware-state change. A shape-0 fire is behaviourally
identical to the round-236 module.

The pre-build analysis follows.


If F1 fails, the posts may be consumed but not counted as the supervisor's TX events (the
firmware may require a *transmitted* frame, not a submitted one). The keepalive frame is a 30-B
auth-response shape (0xB0) with DA `02:00:00:00:00:01`; the handler's auth branch matches
`payload+0x30 & 0xFC == 0xB0`, so it should be accepted now that the vap-array fix landed.
Variant options, in order: (a) a beacon-shaped/subtype-0x08 frame, (b) a probe-response shape
(0x50), (c) a data/null frame. Each is a `hi5622_keepalive.c` frame-content change + rebuild
(pins + the fail-closed preflights already handle a new artifact); the rung's post-window
snapshot shows any firmware-state change.

## F3 - the SMAC beacon-update command pair (decode + driver rebuild; larger)

The lane's decode found the firmware's two beacon-state builders (`FUN_000F5E74` command word
`0x40201`, `FUN_000F4AA4` command word `0x40605`) posting the SMAC mailbox with the band + a
100-unit interval. If the host could post the equivalent g0/id1 frames (or drive the same
mailbox), the SMAC beacon state would be refreshed independently of the MAC supervisor. Needs:
the command-body decode, a builder in the driver, a new arm + rebuild. The lane `wifi-fw-macair`
carries the decode basis (EV-382/393).

## F4 - the firmware-side lines (local firmware patches; one cold boot each)

The earlier campaign built local research-firmware variants for this path, e.g.
`FIRMWARE.PD22-WHEELDRIVE.bin` (the sub-3 drive patch; sha `ca9aaa05…` was the wheel-drive build)
and the PD28 SMAC-gate patch (`FIRMWARE.PD28-SMACGATE.bin` sha `7a17ff6b`). These are local,
gitignored, sha-pinned artifacts; deploying one is a firmware change on the fire's boot (the
wrapper's `FW_ARG` already supports it). Use only if F1-F3 are exhausted: they change the device's
own code, so the record must state the firmware sha and the patch provenance.

## F5 - boot-class variance (cold-boot batch; no rebuild)

The corrected rung records `CLASS A/B/C` and the emission every fire. If the keepalive result is
inconclusive, run N cold boots of the same arm and tally: class C + emission? class A + no
emission? The variance lane's `beaconvar2g` module (the gated band-0 arm + the 0x0242 post) is the
deterministic class-A fix; the 2026-11-29 client session measured class A on some cold cycles.
This arm costs only cold boots.

## F6 - ROM/JTAG (out of the host bench scope)

The documented external boundary: if every host arm and the firmware lines fail, the remaining
access path is ROM/JTAG (no host-writable route). Not a bench-campaign arm; named for completeness.

## Rules

One change per fire; a missing arm is F0; every fire records `AP_START / CLASS / sightings /
keepalive posts / vap-array fix` (the RUN VERDICT); a `RUN INVALID` is never a negative; the
recovery door is armed and a human is at the bench for every fire.
