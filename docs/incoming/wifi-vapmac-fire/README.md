# wifi-vapmac-fire - the missing vendor `g0 id1 key 0x0000 set_mac_addr` posted right after the VAP create

**Lane:** wifi-vapmac-fire, 2026-11-28. **HOST-ONLY**: this lane never
contacted the router. The Lead fires with [FIRE-RECIPE.md](FIRE-RECIPE.md); a
human is at the bench and owns every step. No vendor binary byte is tracked:
only derived ids, frame geometry, source patches and pinned artifact hashes.

## The one paragraph

The vendor's VAP-add path posts two per-VAP messages, in order: the key-0x0064
VAP create and then the **key-0x0000 `set_mac_addr`** (8-byte body = the VAP
MAC); its firmware worker CA `0x840B4` writes the VAP identity
`[mctx+0x190]+0..5` that the beacon builder (CA `0xA3A9C`) and the key-0x0065
VAP-start worker (CA `0xBD114` -> `mctx+0x494`) consume. Our beacon_static
ladder posts the create but never the MAC, so the firmware VAP identity is
written by nobody - the most plausible reason the F1 client frames resolve to
no VAP and die before delivery. This lane builds the **combined module** that
posts the missing 36-byte frame right after the create, on a fail-closed
`vap_set_mac` parameter, on top of the wifi-beacon-variance series (its
`ctx_create_band` C2 band fix is required for the 2.4 GHz start to pass its
own `count=1` gates). It ships the reproducible build, the artifact pins, the
device-free gate tests, a clean source patch, and the read-only probe pack the
fire's PASS is read against.

## Deliverables

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the answer, the decode basis, the combined-build decision + concurrency note, the driver step, the build/verification evidence, the honest limits |
| [TABLES.md](TABLES.md) | the 36-B frame geometry, the firmware consumers, the step contract, the probe pack with the region-address derivations (and the two sibling-table address corrections), the pins, the dmesg contract |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | deploy, the clean 2.4 load line (`ctx_create_band=1 vap_set_mac=1`), the ladder + C2 + hostapd, expected dmesg, PASS = host `g1 id13 > 0` + `count=1 entry0=0`, the probe pack, the verdict/abort rules |
| [patches/0000-beaconvar-series-snapshot.patch](patches/0000-beaconvar-series-snapshot.patch) | the committed wifi-beacon-variance series (22 hunks / 7 files) as a lane-local snapshot: it reproduces the sibling's artifact `1bcf0758...` byte-exactly |
| [patches/0001-vapmacfire.patch](patches/0001-vapmacfire.patch) | this lane's delta: the key-0x0000 builder, the plan step, the parameter, the post-read evidence |
| [tools/build-vapmacfire.sh](tools/build-vapmacfire.sh) | the reproducible host build (firepack beaconfix3 base + the two patches + the OpenWrt strip) |
| [tools/kat-vapmacfire.sh](tools/kat-vapmacfire.sh) | the artifact KAT: **39/39** |
| [tools/vapmacfire_gates_selftest.c](tools/vapmacfire_gates_selftest.c) | the device-free gate test: **81 checks, 0 failures** against the real patched sources |
| [tools/vapmac-probe.sh](tools/vapmac-probe.sh) | the box-side READ-ONLY P1/P2/P3 probe (busybox sh + `/root/hi5622-bar0read`) |
| [evidence/](evidence/) | pins, KAT/selftest output, the build log, the delta-0 reproduction, the mock probe run |

## Artifact pins

| item | value |
| --- | --- |
| `hi5622_wifi.ko` (combined, installed form) | **393,344 B** sha256 **`7dbb7e2969bec2015ba0d7bcb0ba665f54831d4b8ed5c8b12aa3773b08090f42`** (local artifact, `/home/shibbityshwab/vapmacfire/artifacts/`; never committed) |
| `.ko` unstripped | 1,526,620 B sha256 `1e306ae067e85a4e1434adc86f208fb4e8c6c8d868ad357ece5163f76b8f4c85` |
| params | **70** = the beaconfix3 68 + `ctx_create_band` + `vap_set_mac` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors |
| device-free gates | 81/81 (this lane) + 76/76 (the sibling 2.4 + ctx_create_band regression, against the combined sources) |
| KAT | 39/39 |
| provenance | firepack base + the series snapshot reproduces the sibling artifact `1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59` (387,980 B) byte-exactly |

## Reproduce (host-only)

    cd opensource/docs/incoming
    sh wifi-vapmac-fire/tools/build-vapmacfire.sh   # rebuild + re-pin
    sh wifi-vapmac-fire/tools/kat-vapmacfire.sh     # 39/39

The artifact and every build product live under
`/home/shibbityshwab/vapmacfire/` (never `/tmp`).

## Safety

Inherited unchanged: host-only; no device contact from this lane; never write
CA `0x400392F0`; never read the RC misc window `0x10161000..0x1016ffff`;
never `rmmod` after the CPU release; one coherent boot per tuple;
page/state/mask anomaly -> power-cycle; no blind flash. The fire is
fail-closed: any set_mac or 2.4-extension gate refusal aborts the AP start
**before** the next frame, and the probe pack is read-only by construction.
