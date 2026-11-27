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
no VAP and die before delivery. **The fix fire confirmed it**: with the
identity post the RX markers all passed (`count=1 entry0=0`, G15c/G16/G17,
the band-0 MAC arm `0x40108214 = 0xF`), but the 2.4 AP did not beacon - a
CLASS C boot - so this lane's turn 2 adds the two per-VAP VAP-mode/FSM-state
messages the stock also sends and we never did (`0x0069 set_mode_event`,
`0x0073 vap_state_syn`), plus the key-0x0065 `body[1]` FSM-mode correction
that stops our own VAP start from clobbering a posted mode back to 1. The
module is the combined build on top of the wifi-beacon-variance series (its
`ctx_create_band` C2 band fix is required for the 2.4 GHz start to pass its
own `count=1` gates). Turn 3 adds the last two TX-side vendor diffs: the
per-channel `0x07E8 chan_tx_cali_sync` the stock sends 17x and we never did,
and the stock's channel-FIRST start order (`plan_chan_first`). It ships the
reproducible build, the pin set, the device-free gate tests, the clean source
patches and the read-only probe pack the fire's PASS is read against.

## Deliverables

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the answer, the decode basis, the combined-build decision + concurrency note, the driver step, the build/verification evidence, the honest limits |
| [TABLES.md](TABLES.md) | the 36-B frame geometry, the firmware consumers, the step contract, the probe pack with the region-address derivations (and the two sibling-table address corrections), the pins, the dmesg contract |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | deploy, the clean 2.4 load line (`ctx_create_band=1 vap_set_mac=1 vap_state_syn=1`), the ladder + C2 + hostapd, expected dmesg, PASS = the 2.4 AP beacons (host scan) then `g1 id13 > 0`, the Rung 2/3 decision table, the probe pack, the verdict/abort rules |
| [patches/0000-beaconvar-series-snapshot.patch](patches/0000-beaconvar-series-snapshot.patch) | the committed wifi-beacon-variance series (22 hunks / 7 files) as a lane-local snapshot: it reproduces the sibling's artifact `1bcf0758...` byte-exactly |
| [patches/0001-vapmacfire.patch](patches/0001-vapmacfire.patch) | this lane's delta (12 files): the key-0x0000 identity post, the Rung 2/3 key-0x0069 set_mode_event and key-0x0073 vap_state_syn posts, the key-0x0065 body[1] FSM-mode field, and (turn 3) the key-0x07E8 chan_tx_cali post plus the plan_chan_first order change, the plan steps and the post-read evidence |
| [tools/build-vapmacfire.sh](tools/build-vapmacfire.sh) | the reproducible host build (firepack beaconfix3 base + the two patches + the OpenWrt strip) |
| [tools/kat-vapmacfire.sh](tools/kat-vapmacfire.sh) | the artifact KAT: **39/39** |
| [tools/vapmacfire_gates_selftest.c](tools/vapmacfire_gates_selftest.c) | the device-free gate test: **177 checks, 0 failures** against the real patched sources |
| [tools/vapmac-probe.sh](tools/vapmac-probe.sh) | the box-side READ-ONLY P1/P2/P3 probe (busybox sh + `/root/hi5622-bar0read`) |
| [evidence/](evidence/) | pins, KAT/selftest output, the build log, the delta-0 reproduction, the mock probe run |

## Artifact pins

| item | value |
| --- | --- |
| `hi5622_wifi.ko` (combined, installed form, **turn 3**) | **407,112 B** sha256 **`e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124`** (local artifact, `/home/shibbityshwab/vapmacfire/artifacts/`; never committed) |
| superseded | turn 2: 402,872 B `6d39436f...`; turn 1 (the CLASS C fix build): 393,344 B `7dbb7e29...` - wire-identical with the newer lane knobs at 0 |
| `.ko` unstripped | 1,557,116 B sha256 `6954e70363a85d277717e09caf5eb85bb7a46badf291013367558ac3383e90be` |
| params | **75** = the beaconfix3 68 + `ctx_create_band` + `vap_set_mac` + `set_mode_event` + `vap_state_syn` + `vap_start_fsm_mode` + `chan_tx_cali` + `plan_chan_first` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors; a clean-tree rebuild reproduces the exact artifact |
| device-free gates | 177/177 (this lane) + 76/76 (the sibling 2.4 + ctx_create_band regression) |
| KAT | 50/50 |
| provenance | firepack base + the series snapshot reproduces the sibling artifact `1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59` (387,980 B) byte-exactly |

## Reproduce (host-only)

    cd opensource/docs/incoming
    sh wifi-vapmac-fire/tools/build-vapmacfire.sh   # rebuild + re-pin
    sh wifi-vapmac-fire/tools/kat-vapmacfire.sh     # 50/50

The artifact and every build product live under
`/home/shibbityshwab/vapmacfire/` (never `/tmp`).

## Safety

Inherited unchanged: host-only; no device contact from this lane; never write
CA `0x400392F0`; never read the RC misc window `0x10161000..0x1016ffff`;
never `rmmod` after the CPU release; one coherent boot per tuple;
page/state/mask anomaly -> power-cycle; no blind flash. The fire is
fail-closed: any set_mac or 2.4-extension gate refusal aborts the AP start
**before** the next frame, and the probe pack is read-only by construction.
