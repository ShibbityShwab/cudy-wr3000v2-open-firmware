# wifi-two-cycle - the original create-first order + the key-0x0064 second (bind) cycle

Host-only build lane (2026-11-28). No device contact by this lane; the Lead
fires. Report: [REPORT.md](REPORT.md). Fire recipe:
[FIRE-RECIPE.md](FIRE-RECIPE.md). Read map:
[PROBE-PACK.json](PROBE-PACK.json).

**The problem.** The 5G AP start has a dependency loop, measured on the bench
(ledger 2026-11-28 15:10): the key-0x0124 channel worker needs the module
context the key-0x0064 VAP create makes, so moving the create AFTER `ap_chan`
(the `vap_order_fix=1` reorder) deadlocks the channel activation (`word=0`,
the driver refuses the AP); posting the create FIRST lets the channel work,
but the create's conditional bind (CA 0x44BBC/0x44BC2, gated on
`u32[bandobj+0x1A00]`) is skipped when the band object is published later, so
the 0x0065 worker's G1/G2 gates (CA 0x463D4 log 0x51E / CA 0x46450 log 0xFA)
skip the beacon staging.

**The fix.** Keep the ORIGINAL create-first order and add ONE new fail-closed
parameter `vap_two_cycle` (default 0 = plan byte-identical): with
`vap_two_cycle=1` the ladder forces `vap_order_fix=0` (logged) and inserts a
second, minimal **bind cycle** - a no-frame kernel step, `bind_cycle`, after
the 0x0006 interval re-stage and immediately before `vap_start_g0` - which
completes the exact vendor bind stores (`u32[mctx+0x4B0] =
u32[bandobj+0x1A00]`, `u32[mctx+0x4B8] = bandobj`, plus the band-VAP list
entry) through the existing gated firmware-RAM write helper, ONLY when the
create demonstrably skipped its bind; the already-bound state is a logged
no-op with no device write, and every inconsistent state fails closed before
the 0x0065. A full second key-0x0064 create was rejected: its own memset /
create helper / list append would destroy the 0x0124 channel state and the
VAP object (see REPORT §2).

| item | value |
| --- | --- |
| artifact (local, gitignored) | `/home/shibbityshwab/twocycle/artifacts/hi5622_wifi.twocycle.ko` - 437,432 B, sha256 `320cba6c…10ac`, 84 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| source delta | [patches/0001-wifi-two-cycle.patch](patches/0001-wifi-two-cycle.patch) - 2 new files (`hi5622_bind_cycle.{c,h}`) + 4 modified (`Kbuild`, `hi5622_scan.c`, `hi5622_scan_logic.{c,h}`) |
| build | the fired lineage's 6.18.60 KDIR + gcc-14.4.0 musl: 58 objects, **0 warnings / 0 errors** |
| host KAT | **50/50** checks + **16/16** runner gates; default plan == the unmodified base plan over **4096/4096** knob combinations; `pin: ALL GATES PASS` |
| evidence | [evidence/](evidence/) - build, KAT, inertness proof, pins, parameter delta |

Regeneration (host-only, from this directory):

    tools/run-kat.sh      # the host KAT + the plan-equivalence diff + the source-wiring gates
    tools/pin.sh          # the artifact pins (expects /home/shibbityshwab/twocycle)

No vendor byte is reproduced in this lane. The compiled test binaries and the
2 x 4096-row plan dumps stay local in `/home/shibbityshwab/twocycle/evidence/`.
