# evidence - wifi-beacon-variance (host-only, reproducible)

| file | content |
| --- | --- |
| `build.log` | the reproducible build (`tools/build-beaconvar2g.sh`): 0 warnings, 0 errors |
| `KAT.txt` | `tools/kat-beaconvar2g.sh`: **31 PASS, 0 FAIL** (the C2 `ctx_create_band` checks included) |
| `gates-selftest.txt` | the device-free gate selftest: **76 checks, 0 failures** (incl. the C2 frame's band byte) |
| `PINS.txt` | artifact / .text / patch / patched-file / pristine-base / tool pins |
| `probe-mock-healthy.txt` | the probe script against the healthy mock (class C: the state + arm + mirror present) |
| `probe-mock-classB.txt` | the probe script against the class-B mock (+0x6C6 = 0 -> class B) |
| `mock-reader.sh`, `mock-reader-classB.sh` | the test-only mock readers (not a device model; host validation of the probe script) |

Reproduce (host-only):

    sh tools/build-beaconvar2g.sh        # rebuild + re-pin (reproduces 1bcf0758)
    sh tools/kat-beaconvar2g.sh          # 31/31
    BV2G_READER=evidence/mock-reader.sh sh tools/beaconvar-2g-probe.sh

The probe mocks are host-side test aids: they model the *word layout* of a
healthy and a class-B boot. The real values come from the box
([PROBE-PACK.md](../PROBE-PACK.md)).
