# wifi-0127-interval-store - why the 0x0127 ap_cfg's beacon-interval store never lands in VAP+0x10, and the fix

**Lane:** `wifi-0127-interval-store`, 2026-11-28. **HOST-ONLY static decode** of the
pinned vendor Wi-Fi firmware (`/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`,
928,920 B, sha256 `7fc87e20...c3ef311b`, **CA = file offset + 0x40000**) and the stock
vendor host driver (`/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko`,
unstripped). No device contact, no writes, no vendor bytes tracked. Tool:
[tools/wifi_0127_interval_store_re.py](tools/wifi_0127_interval_store_re.py)
`--selftest` **55/55 PASS**; every CA/field/claim below is asserted there.

**One-line result.** The G15 refusal is now decoded instead of hypothesized:
(1) the 0x0127's store (CA 0x84F4A) and the 0x0065/0x0242 readers resolve the **same**
VAP (`u32(ctx+0x190)`, same dispatcher-resolved ctx) - there is no message-layer
pointer swap; (2) the store's only gate is `body[0..3] != 0` and it executed (wire = 100),
yet the image-wide writer inventory proves **no firmware code writes 0xFFFFFFFF into
VAP+0x10** and the fresh-VAP default is 100 - so the surviving record is a
**superseded, never-initialized VAP record**, i.e. the staged value dies in the VAP
object's lifecycle, exactly the class the vendor's per-message synchronous D2H response
wait (`wal_check_and_release_msg_resp`, 41 call sites in the stock driver) absorbs and
our ladder's back-to-back posts expose; (3) the vendor's own chain (firmware table A
"next" column: `0x0124→0x01CF→0x0127→0x0152→0x0129`) and its **key-0x0006
beacon-interval message** (worker 0x8558D writes `VAP+0x10 = body[0]` on *every* AP ctx
plus `band+0xDB8` and the 0xF5A18 device word) are both omitted by our ladder - the
0x0006 is the vendor's real interval staging message (the host mirror is
`mac_mib_set_beacon_period`'s `[vap+0x18C]+0x10`); (4) the fix = the vendor-order
**0x0006 re-stage** behind a bounded **D2H wait-for-ack gate (G18)** with G15 turned
into a self-healing verifier - a vendor-lifecycle repair, not a blind reorder.

## Contents

| file | what |
| --- | --- |
| [README.md](README.md) | this overview |
| [REPORT.md](REPORT.md) | the four questions answered, the decode, the fix |
| [TABLES.md](TABLES.md) | instruction/data pins (firmware + vendor .ko + host gates) |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the next bench pass (G18/G19 + G15 repair), PASS criteria, verdicts |
| [tools/wifi_0127_interval_store_re.py](tools/wifi_0127_interval_store_re.py) | the re-derivation/selftest tool |
| [evidence/](evidence/) | selftest/decode/tables/probes output (regenerable) |

## Regenerate

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-0127-interval-store/tools/wifi_0127_interval_store_re.py --selftest
.provision-venv/bin/python opensource/docs/incoming/wifi-0127-interval-store/tools/wifi_0127_interval_store_re.py --decode
.provision-venv/bin/python opensource/docs/incoming/wifi-0127-interval-store/tools/wifi_0127_interval_store_re.py --tables
.provision-venv/bin/python opensource/docs/incoming/wifi-0127-interval-store/tools/wifi_0127_interval_store_re.py --probes
```

The tool opens the vendor image and the vendor .ko in place (never copies them)
and emits no firmware/module bytes.

## Provenance / inputs

* `../wifi-beacon-state-0065/` (REPORT §2/§4, TABLES T1-T9): the 0x84F4A store, the
  0x46394 build, the 0xFFFFFFFF reading, the "still-finalizing/superseded VAP" hypothesis.
* `../wifi-beacon-fix-0065/` (G15/G16/G17 + single-post; the fire that refused at G15).
* Bench: `build/evidence-bench-gates/2026-11-28-beaconverify/box-state.txt` and
  `build/evidence-bench-gates/2026-11-27-r5-fire/box-state.txt`.
* New here: the g0-id1 dispatch chains (the "next" column), the class-1 H2D
  dispatcher 0x43D58, the ctx resolver arithmetic 0xFE578, the image-wide
  VAP+0x10 writer inventory (encoding-verified), the VAP-record creator 0xFE6BC's
  type gate, the key-0x0006 interval worker, and the stock vendor driver's
  start_ap/response-wait/mib-mirror pins.

**Safety:** read-only loads only; never write CA `0x400392F0`; never read the RC misc
window `0x10160000..0x1016FFFF`; no retries on a failed width; one coherent boot per
tuple. This lane never fires; the Lead fires.
