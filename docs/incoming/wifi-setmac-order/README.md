# wifi-setmac-order - the post-bind key-0x0000 set_mac (2.4 GHz, the firmware's own admission writer)

**Lane:** `wifi-setmac-order` (HOST-ONLY build lane, bounded). **Written:** 2026-11-28 (repo
ledger clock). One rung of the 2.4 GHz ladder: give the firmware's unicast-admission writer
CA `0xF4744` the gate state it needs, by posting the key-0x0000 set_mac frame **after** the
`bind_cycle` instead of only before it. Builds, does **not** fire.

**The answer in three lines**

1. The key-0x0000 set_mac worker CA `0x840B4`'s `==2` branch calls the unicast-admission
   writer **CA `0xF4744` only if `u32[mctx+0x4B0] != 0`** (decode: `../wifi-class-route`
   REPORT §3.1). The fired `wifi-two-cycle` ladder posts that frame at plan step 2, while
   the `bind_cycle` step completes `u32[mctx+0x4B0]` at step 12 - so the gate is 0 and the
   record is never written by the firmware.
2. This lane adds **`set_mac_post_bind`** (uint, 0444, default 0): with `=1` the driver
   re-posts the SAME 36-byte frame directly after `bind_cycle`, with the live gate words
   read and asserted (`u32[mctx+0x4B0]!=0`, `u32[mctx+0x4B8]==bandobj`) and the create-mode
   byte `u8[mctx+0x3E9]=2` opened for the post only, then restored to 0 before the 0x0065.
   The firmware's own CA `0xF4744` allocates the PKTRAM slot and links the hash bucket; no
   host write touches the admission table.
3. Fire artifact **`hi5622_wifi.setmacorder.ko`**, sha256
   **`6f57531ee43d1f3fd7e4ea2914f541574b341b6bc0c3eb396bc89b973830d966`**, 447,728 B,
   **85 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`; default 0 is byte-identical
   to the wifi-two-cycle artifact (plan equality over all 4096 knob combinations; clean
   build 0 warnings; host KAT 44/44; tracked patch reproduces the slim sha byte-for-byte).

**Deliverables**

| file | content |
| --- | --- |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | **the fire**: the H1 line + the rung deltas, the expected dmesg in order, the readbacks (`[vap+0x4B0]` at the set_mac, the admission row `0x4023F260/4/8`, the bucket `0x4023EE84`, the auth counters + `rx_parse` subtype `0x0b`), PASS, decision table, rollback |
| [REPORT.md](REPORT.md) | the full story: the firmware path, the ordering defect, the rung, the build, the verification, falsifiers/limits |
| [TABLES.md](TABLES.md) | pins, the parameter contract, the plan order, the gate values, the admission-table addresses/encoding, the refusal surface |
| [PROBE-PACK.json](PROBE-PACK.json) | the fire pack in machine-readable form (`artifact`, `fire_line`, `deltas`, `readbacks`, `pass`) |
| [patches/0001-wifi-setmac-order.patch](patches/0001-wifi-setmac-order.patch) | the 7-file clean-room source delta vs the unmodified wifi-two-cycle tree (Kbuild unchanged; no new object) |
| [tools/setmac_order_kat.c](tools/setmac_order_kat.c) | the device-free KAT: parameter gates, exhaustive 2^14 plan order, the CA `0xF4744` gate values, the admission-row encoding/addresses, the status line |
| [tools/plan_dump.c](tools/plan_dump.c) | the plan enumerator used to prove default inertness against the unmodified tree |
| [tools/run-kat.sh](tools/run-kat.sh) | compiles and runs the KAT + the plan-equivalence proof + the kernel-wiring greps (23 gates) |
| [tools/pin.sh](tools/pin.sh) | pins the artifact, the param delta, the section shas, the source delta and every build/KAT gate |
| [evidence/](evidence/) | build log, artifact pins, KAT output, plan equivalence, reproduction |

**The fire line** (full insmod in [FIRE-RECIPE R1](FIRE-RECIPE.md#r1---fresh-power-cycle-deploy-one-load-no-retry)):
the H1 beaconing 2.4 line with exactly three parameters different -
`set_mac_twice=1` -> **`0`**, plus **`vap_two_cycle=1`** and **`set_mac_post_bind=1`**
(and `vap_order_fix=0`, which `vap_two_cycle=1` forces anyway).

**Regenerate (host-only)**

```
TREE=/home/shibbityshwab/setmacorder/build/tree-setmacorder \
BASE=/home/shibbityshwab/twocycle/build/tree-twocycle \
WORK=/home/shibbityshwab/setmacorder \
    opensource/docs/incoming/wifi-setmac-order/tools/run-kat.sh
TREE=... BASE=... WORK=... opensource/docs/incoming/wifi-setmac-order/tools/pin.sh
```

The build tree and the artifacts live under `/home/shibbityshwab/setmacorder/` (lane work
area; gitignored on the bench side); the tracked patch rebuilds them from the fired
two-cycle tree.

**Provenance / compliance.** Inputs are the fired `wifi-two-cycle` tree/artifact (local) and
the committed lanes `wifi-class-route` (the CA `0xF4744` decode), `wifi-two-cycle` (the
ladder/bind), `wifi-double-setmac` (the temporary mode-window mechanics), `wifi-fw-admit`
(the create-mode byte), `wifi-vendor-order` (the H1 line and the measured role-0 row). No
vendor source, object code, firmware byte, calibration value, MAC or secret is reproduced
in tracked text; the lane's module/artifacts stay local. No router contact, no flash, no
`mem-entries.md`/`STATUS.md` edit, no git action.
