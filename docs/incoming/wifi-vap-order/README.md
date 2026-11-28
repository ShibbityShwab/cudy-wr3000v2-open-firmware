# wifi-vap-order - the 0x0064 VAP-create reorder + the G1/G2 bind gate + field B (host-only build lane)

Bounded build lane for the 5G beacon-staging skip named by
[`../wifi-5g-gates/`](../wifi-5g-gates/REPORT.md): the key-0x0065 worker's
**G1** (`u32[mctx+0x4B8] == 0`, CA `0x463D4`, log id `0x51E`) / **G2**
(`u32[mctx+0x4B0] == 0`, CA `0x46450`, log id `0xFA`) pair skips the staging
because the R5 plan posts the key-0x0064 VAP create as **step 1**, before the
5G bring-up publishes `u32[bandobj+0x1A00]`; the create's conditional bind
(CA `0x44BBC`/`0x44BC2`) then stores nothing (its memset CA `0x44A80` wipes
pre-start writes). This lane builds the driver fix (no firmware patch, no
host write):

1. **plan reorder** behind the new fail-closed `vap_order_fix` parameter
   (default 0 = the historic R5 order, proven byte-identical over all 2048
   knob combinations; `=1` posts the create group after
   `desc_table -> dfs_mode -> ap_chan` and before the AP config frames);
2. **bounded G1/G2 bind gate** in the `vap_start_g0` step
   (`u32[mctx+0x4B8] != 0 && u32[mctx+0x4B0] != 0`, 300 ms / 10 ms polls,
   both words + the decision logged, fail closed on timeout);
3. **field B**: `vapscan_vap_start()` now sets
   `gp.field_b = (u8)p->module;` (the g0-id1 dispatcher resolves the worker
   ctx from `hdr[3]`).

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | THE ANSWER, the three changes with the code paths, the dependency chain, the host-test evidence, the pins, the limits |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the exact R5 5G line + `vap_order_fix=1`, the deploy, the readbacks (`0x407D1C10`, `0x407D1C08`, `0x40817F70`, `0x4082E0DC`, `0x401D65E0`, `0x401D66AE`), PASS = `entry1+0x48 != 0` + the 5200 MHz beacon |
| [PROBE-PACK.json](PROBE-PACK.json) | the machine-readable read map + decision rows |
| [patches/0001-wifi-vap-order.patch](patches/0001-wifi-vap-order.patch) | the 6-file source delta against the `tree-rxchanfix` base |
| `tools/` | `host_kat.c` (74 checks), `plan_dump.c` (base-vs-new default plan), `run-kat.sh` (17 gates), `pin.sh` (pins) |
| `evidence/` | the build log (0 warnings / 0 errors), KAT output, pins, 2048-combination default-plan equivalence, section hashes, symbol/param deltas |

**The artifact (stays local, gitignored by policy):**
`/home/shibbityshwab/vaporder/artifacts/hi5622_wifi.vaporder.ko` -
sha256 `1ec0f32e53483d3dda853ed339b5121b96692326ef68ac73250c315caf2ef4ae`,
430,532 B, 83 params, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`.

**Verdict in one line:** the fire rung is the accepted R5 5G line plus
`vap_order_fix=1`; PASS is both bind words live, `entry1+0x48 != 0` and the
ch40 5200 MHz beacon on air - and the same artifact with `vap_order_fix=0`
is the historical R5 order byte-for-byte (the A/B control).

Reproduction (host-only, device-free):

```
bash tools/run-kat.sh     # 17/17 ALL GATES PASS (host KAT 74/74, plan equivalence 2048/2048)
bash tools/pin.sh         # artifact pins + base reproduction
```
