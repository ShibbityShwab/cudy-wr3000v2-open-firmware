# wifi-rx-create-landing - why the key-0x64 create never lands in the pool body, and the host-side fix

**Lane:** `wifi-rx-create-landing`. **HOST-ONLY static decode** of the pinned vendor
Wi-Fi firmware (`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...c3ef311b`, **CA = file offset + 0x40000**). No device
contact, no writes, no vendor bytes tracked. Tool:
[tools/wifi_rx_create_landing_re.py](tools/wifi_rx_create_landing_re.py) `--selftest`
**39/39 PASS**; every CA/field/value quoted in this lane is asserted there.

**One-line result.** The key-0x64 create's `{id, G1, G2=0, 0}` head write never executes
because **FE6BC's argument gate `cbz r1` (CA 0xFE6C6) refuses**: the worker loads its G
record as `u32[0x169E90]` (0x44A98) and that cell is 0 on every boot - the only writer of
the cell is the boot-create task's store at 0x486A8, and that task itself dies first on an
empty arena ring (its `FE5C0(0x171448)` pop at 0x48554 returns 0 because the create task
runs **before** the arena-init that pushes the ring item at 0x4922E). The rxidx lane's two
suspects are exonerated: the free-check at 0x44A08-0x44A10 **passes** (body4[1]=0 live) and
the arena resolver is fine (the table is filled). The fix is a **firmware-state
precondition via host window writes** - never a payload change, never a firmware patch:
write `u32 @ BAR0 0x821E90 = 0x00017028` (open the G gate) and
`u32 @ BAR0 0x831758+k*0xB40 = 0x0000000k` for k=0..4 (the record heads the builder's
nibbles read), both before the C2 ctx_create; then the C2 lands
**body4 = {4,0,0,0}** and every frame resolves a nibble-0 destination.

## Contents

| file | what |
| --- | --- |
| [REPORT.md](REPORT.md) | the three mission answers, the evidence, the honest gaps |
| [TABLES.md](TABLES.md) | the create-path gate table, the create-desc object map, the writer census |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended read-only pass + the two precondition writes, PASS criteria |
| [tools/](tools/) | `wifi_rx_create_landing_re.py` - the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-create-landing/tools/wifi_rx_create_landing_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-create-landing/tools/wifi_rx_create_landing_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-create-landing/tools/wifi_rx_create_landing_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-create-landing/tools/wifi_rx_create_landing_re.py --probes
```

The tool opens the vendor image in place (never copies it) and emits no firmware bytes.

## Provenance / inputs

* `wifi-rx-idx-field` (38/38): the one-table refutation of destnib C3, the create helper
  0xFE6BC decode, the F1/F2/F3 writer censuses, the N1 discriminator (body4 = 0 post-C2).
* `wifi-rx-dest-nibble` (96/96): the CORRECTIONS - the +0x60000 pool-window fold, the
  ctx(k) = CA 0x179758+k*0xB40 identity, the live N9c read (body18 = 0), the 7/7/4/7
  no-counter drop chain.
* `wifi-h2d-send`: the byte-exact C2 frame (key 0x0064, len 0x14, type 3, vap 4, user 4),
  the g0-id1 dispatcher CA 0x43D58, the ordered create->TXQ contract.
* Bench facts: `build/evidence-bench-gates/2026-11-28-rxidx-pass/box-state.txt` and
  `build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (mem-entries 2026-11-28
  02:30 / 01:00).
