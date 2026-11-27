# firepack evidence - the build logs of the 2026-11-28 rebuild

All logs are text, host-only, no device contact, no network. Every build ran the
committed lane script from its pinned base tree; a script only reaches `PASS` when its
own source/artifact sha gates hold (they fail closed on any drift).

| log | what it proves |
| --- | --- |
| `builds/chain-1-cascade-to-beaconfix2.log` | the full chain cascade: IMAGE #3 base control **a717c86d** (358,544 B, 64 params) -> fireprep R5-merged **e0f3a2df** (376,556 B) -> beaconfix **e23b4fd9** (381,972 B) -> beaconfix2 **99b6677a** (385,484 B); 0 warnings / 0 errors each |
| `builds/chain-2-beaconfix3.log` | beaconfix3 **32b1655c** (386,308 B, 68 params, `.text` 8254ed43) - the 5 GHz beacon rung artifact |
| `builds/chain-3-w3knob.log` | the beaconfix3 **control gate re-verified** (32b1655c) then w3knob **0e237c62** (388,724 B, 68 params, `.text` cff07545) + the full host suite (623 beaconfix3 checks L1-L6 + 1977 w3knob model checks, 0 failures) |
| `builds/dfs-1-relax.log` | the dfs lineage: R5 **24f7221b** -> dfs-set **1b47f0da** -> dfs-order **a5ec150c** -> dfs-relax **6c50d796**, with the ORDER byte-offset check and the host suites |
| `builds/dfs-2-160b.log` | dfs160b **006a94cf** (383,020 B, 68 params, `.text` 5e14008f) + host selftest 269/269 |
| `builds/monitor2-build-srcpath.log` | monitor2 **8e797417** (1,471,772 B, 65 params) at the lane's documented build path `WORK=/tmp/monitor2-work/src` (whole-file sha is build-path dependent) |
| `builds/monitor2-build.log` | the first monitor2 build at `/tmp/monitor2-work` (same source; different path => different whole-file sha, identical code) |
| `builds/monitor2-host-selftest.txt` | monitor2 host selftest 34/34 |
| `builds/rc2-build.log` | rc2 activity **3d43a3cd** (401,884 B, 67 params) + the three host suites (37+25+76 checks) |
| `builds/twt-build.log` | twt installed **ed13145a** (362,540 B, 65 params, `.text` 1d7d6dda) and the merged base reconstruction proving the IMAGE #3 `.text` 494ccd42 |
| `builds/twt-host-selftest.txt` | twt host suites: 54/54 model + 12/12 plan-order + 62/62 Python xcheck |
| `builds/ba-tx-build.log` | ba-tx **234b3d4b** (406,168 B, 66 params, `.text` 70259123) + 211 + 225 + 99 host checks |
| `builds/ba-skeleton-build.log` | ba-skeleton **78460841** (359,992 B, 58 params) + the inert-core check |
| `builds/ba-skeleton-host-selftest.txt` | ba-skeleton host selftest 183/183 |
| `builds/app-ie-build.log` | app-ie **2a2fff35** (364,516 B, 66 params, `.text` c1ad1379) + 55/55 host selftest |
| `VERIFY.txt` | `sh /home/shibbityshwab/firepack/verify.sh` - 18/18 artifacts/controls match their pin, 0 drift |
| `MANIFEST.tsv` | the machine-readable pin table (name, lane, fire file, sha256, size, params, vermagic, `.text`, status) |

The per-artifact `PIN.txt` files (in `/home/shibbityshwab/firepack/<name>/`) carry the
full provenance: lineage, build command, fire document and expected PASS.
