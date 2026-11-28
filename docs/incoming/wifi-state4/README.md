# wifi-state4 - the vendor's AP-UP state-4 per-VAP start as the LAST state word

**Lane:** `wifi-state4` (HOST-ONLY build lane: builds a module and a host KAT; it never
touches the router). **Written:** 2026-11-28 (repo ledger clock). **The Lead fires.**

**The finding this lane implements** (source: [`../wifi-vendor-ap/REPORT.md`](../wifi-vendor-ap/REPORT.md)
sec. 0 R2 / sec. 2.5, the campaign's 2026-11-28 17:00 ledger entry): the vendor's
**per-VAP RX enable is the H2D g0-id1 key `0x0073` `vap_state_syn` with body `{4}`** - the
AP-UP state whose firmware worker CA `0x84920` runs the **per-VAP start CA `0x971D8`** and
the band start CA `0xB1E60`. Our ladder already posts a `0x0073`, but with **state 1** and
**early**, and the key-`0x0065` VAP-start worker (CA `0x46394` -> the same VAP FSM
CA `0xD4048`) then stores `mctx[0x0E] = 1` by design - so the state byte is always
clobbered back and **the state-4 start never runs**.

**The fix is an ordering one, one new fail-closed parameter, no new frame builder:**

| item | value |
| --- | --- |
| new parameter | **`state4_post_start`** (0444 uint, default **0** = byte-identical) |
| 1 (the rung) | re-posts the **SAME 29-byte key-`0x0073` frame** (the existing `hi5622_vap_state_syn_build` builder) with **body `{4}`** as a **NEW plan step directly AFTER `vap_start_g0` (`0x0065`) and directly BEFORE `band_start` (`0x0242`) / the trailing `ap_vap_start`**; bounded readback `u8[mctx+0x0E] == 4` |
| flow gates (fail-closed) | `beacon_static=1`, `vap_start_g0=1` and `vap_start_fsm_mode != 0` (the `0x0065` body[1] mode byte, i.e. the firmware's large VAP-start path); any other value / a missing flow condition is refused `-EINVAL` before any frame |
| the existing step | the early `vap_state_syn` (state 1) is **unchanged**, still behind its own parameter |
| base | `/home/shibbityshwab/twocycle/build/tree-twocycle` (the fired **two-cycle** 84-param lineage, artifact `320cba6c...`); the base tree is **not modified** |

## THE ARTIFACT (pin + fire)

```
hi5622_wifi.state4.ko
  local path : /home/shibbityshwab/state4/artifacts/hi5622_wifi.state4.ko
  sha256     : 059f07f97d61d36c972731c3c4fb7cdc58b2d1eabe9ef501962faf6e260ca158
  size       : 441,948 B
  params     : 85 (the 84-param two-cycle module + state4_post_start)
  vermagic   : 6.18.60 SMP mod_unload ARMv7 p2v8 ; depends cfg80211
  .text      : f24c63daf0f9598d17a44b7bb4d00028ad117047d7b05461a9864181b66b87e9
  unstripped (not for deploy): hi5622_wifi.state4.unstripped.ko
  sha256     : 853599676aa0e81f366e4cb9f9412f6fae364b257cec22fe18e716aa0c14c2df
  size       : 1,650,924 B
```

Full pins, section hashes, the 84 -> 85 parameter delta and the source delta:
[evidence/pins.txt](evidence/pins.txt). The fire procedure (the accepted **H1 2.4** line
plus the one new knob) is [FIRE-RECIPE.md](FIRE-RECIPE.md); the decode/implementation
report is [REPORT.md](REPORT.md).

## VERIFICATION (host-only, reproducible)

```
# the clean OpenWrt 6.18.60 build (58 CC, 0 warnings, 0 errors)
bash opensource/docs/incoming/wifi-state4/tools/build-state4.sh
# the KAT + the default-inertness proof + the kernel-wiring gates (20 checks)
bash opensource/docs/incoming/wifi-state4/tools/run-kat.sh
# the artifact pins + the tracked-patch reproducibility rebuild
bash opensource/docs/incoming/wifi-state4/tools/pin.sh
```

| gate | result | evidence |
| --- | --- | --- |
| clean build | 58 CC, **0 warnings, 0 errors** | [evidence/02-clean-build.log](evidence/02-clean-build.log) |
| host KAT (the pure changed units, `-Wall -Wextra -Werror`) | **54/54 checks, 0 failures** | [evidence/kat.txt](evidence/kat.txt) |
| run-kat (KAT + plan inertness + wiring) | **ALL GATES PASS (20)** | [evidence/run-kat.txt](evidence/run-kat.txt) |
| default plan vs the unmodified base | **byte-identical over all 8,192 knob combinations** | [evidence/07-plan-equivalence.txt](evidence/07-plan-equivalence.txt) |
| tracked patch on a fresh base copy | rebuilds the **same slim sha256**, 58 CC, 0/0 | [evidence/09-reproduce.txt](evidence/09-reproduce.txt) |
| pins | **pin: ALL GATES PASS** | [evidence/pins.txt](evidence/pins.txt) |

## DELIVERABLES

| item | path |
| --- | --- |
| the lane report (the decode, the implementation, the limits) | [REPORT.md](REPORT.md) |
| the fire procedure (H1 2.4 line + `state4_post_start=1`, readbacks, PASS/FAIL) | [FIRE-RECIPE.md](FIRE-RECIPE.md) |
| the source delta (5 files, applies to the two-cycle tree) | [patches/0001-wifi-state4.patch](patches/0001-wifi-state4.patch) |
| host KAT + plan dumper + runners | [tools/](tools/) |
| evidence | [evidence/](evidence/) |
