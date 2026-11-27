# wifi-beacon-variance - why the 2.4 GHz AP beacons on only some boots, and the deterministic gated start + the one-boot classifier

**Lane:** `wifi-beacon-variance`, 2026-11-28. **HOST-ONLY**: static analysis of
the committed lanes + the pinned local firmware + host-side builds and
device-free tests. No device was contacted; no fire was run; no vendor bytes
are tracked. **The Lead fires** with [FIRE-RECIPE.md](FIRE-RECIPE.md) or runs
the classifier [PROBE-PACK.md](PROBE-PACK.md).

## The one paragraph

Across today's ~15 boots with the same 2.4 GHz load line and ladder, the 2.4
AP (`cudy-ap-test-he`, ch6) beacons on some boots (PD5/PD5B, PD9 verdict, PD11
attempt 2, the F1-nibble-clean/classgate baselines, the EDCA baseline) and not
on others (PD9 attempt 1, PD11 attempt 1, PD5C attempt 1, the createland pass),
with `AP-ENABLED` logging in **both** classes and the page/mask golden. The
control-plane is therefore fine; the difference is in the **beacon emission
chain**, exactly the class the 5 GHz work closed host-side and lost at the
firmware boundary. The static reason the boot can vary at all is that the 2.4
GHz ladder is the **ungated legacy 5-step plan** (`vap_add ap_chan ap_ssid
ap_cfg ap_vap_start`): in the beaconfix lineage every gate added for 5 GHz is
explicitly a **band-1-only no-post** for band 0 (`hi5622_vap_start_g0_plan`:
"band 0 is a clean no-post"; `hi5622_band_start_plan`: "the band-0 branch has
its own start path"), so on a 2.4 start the host (a) posts the single 0x0065
through the ungated carrier path, (b) **never posts the vendor's green_ap
(0x0242 -> CA 0x4AF0C) MAC-arm step**, (c) never stages or verifies the
band+0xDB8 interval mirror, and (d) never verifies the per-link beacon state
(P14b/G16) or the template (G17). The two host-visible datums from a
non-beaconing boot (the createland pass: band0 CB9 fires 0x7a->0x83 ~9/s =
the cadence runs; `0x40101220 = 0x0b` = the band0 resume bit is set; page
golden, mask 0) place the loss **downstream of the common-timer cadence**, not
in the interval or in host ordering. The fix is the beaconfix gate set
**extended to band 0** (band-generic G15c/G16/G17, the single gated 0x0065,
the vendor 0x0006 re-stage) **plus the vendor green_ap arm for band 0**, built
here as `beaconvar2g` (387,980 B, sha256 `1bcf0758...`, 69 params, 0
warnings); and the deterministic answer for the current image is the
**read-only classifier** that turns any one boot into a class-B (beacon state
absent) / class-A (state present, MAC not armed) / class-C (all host-side
state present -> firmware emission) datum.

## What this lane delivers

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the diagnosis: the per-boot evidence table, the boot-variance mechanism ranking, why the interval-store and double-0x0065 analogues do not apply to 2.4, the fix rationale, honest unknowns |
| [TABLES.md](TABLES.md) | every pinned address/offset/field, the per-boot evidence matrix, the host-phys derivations (incl. the RUNBOOK-0065FIX3 G15c phys-row correction), the probe/verdict table |
| [PROBE-PACK.md](PROBE-PACK.md) | the read-only one-boot 2.4 classifier for the CURRENT image (no new module): the A-F packs, the class-B/A/C decision table |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the `beaconvar2g` fire (**2nd fire, after the first block's C2 fix**): deploy, the accepted load line, the boot ladder, the 2.4 AP start, expected dmesg (all gate lines), the probe pack, PASS = the 2.4 AP beacons on **3 consecutive boots**, verdict table, abort rules |
| [patches/0001-beaconvar-2g.patch](patches/0001-beaconvar-2g.patch) | the driver delta (22 hunks, 7 files, sha256 `a4f8f9ee...`): band-generic plan/precheck/G16/green_ap + the band-arm classifier + the C2 ctx-create band fix (`ctx_create_band`) |
| [tools/apply-beaconvar2g.py](tools/apply-beaconvar2g.py) | the executable form of the patch (13 replacements, fail-closed on drift) |
| [tools/build-beaconvar2g.sh](tools/build-beaconvar2g.sh) | the reproducible host build from the firepack beaconfix3 base tree |
| [tools/kat-beaconvar2g.sh](tools/kat-beaconvar2g.sh) | the artifact KAT: **31/31 PASS** (base pins, patch round-trip, artifact pins, witness strings, parameter-set equality, the device-free gate selftest) |
| [tools/beaconvar2g_gates_selftest.c](tools/beaconvar2g_gates_selftest.c) | the device-free gate test: **76 checks, 0 failures** against the REAL patched sources |
| [tools/beaconvar-2g-probe.sh](tools/beaconvar-2g-probe.sh) | the box-side read-only classifier script (busybox sh + `/root/hi5622-bar0read`) |
| [evidence/](evidence/) | build log, pins, KAT/selftest output, the mock-validated probe run, the source pins |

## The first fire block (2026-11-28) and the C2 root cause it exposed

The first beaconvar2g fire block (3 boots: the recipe line, the clean 2.4 line,
`vap_start_first=0`) was **blocked at G2** on every boot:
`vap_start_g0 pre: ... count=2 entry0=4 ... (G2: band object absent or band VAP
list count != 1)`; hostapd then failed with "Unable to setup interface". G15c
passed (`band+0xdb8 = 0x64`), so the band-0 interval re-stage worked.

**Root cause [V, decoded here from the pinned firmware]:** the boot ladder's
`h2d_ctx_create` (the C2) is itself a **key-0x0064** frame
(`h2d_send_logic.c`: `data[0]=type, data[1]=vap 4, data[4]=user 4`,
`data[0x12]=0` hardcoded). The key-0x0064 worker CA 0x449E4 resolves the band
object from `body[0x12]` (CA 0x44B6C -> CA 0xA4FC8), binds the created module
to it and **appends `body[4]` to that band object's VAP list** (CA 0x44C24
`count+1`, CA 0x44C28 `bandobj[count] = body[4]`). With the hardcoded band 0
the C2 pre-populates the 2.4 GHz list with entry **4**; the AP start's VAP add
then appends entry 0 -> `count=2, entry0=4` - exactly the observed datum. The
5 GHz path never saw it (the C2 binds band 0, the 5 GHz list stayed clean), and
the legacy 2.4 path never checked. The firmware's own band-VAP resolver
CA 0x4AE7C requires **count == 1**, so relaxing G2 alone would not have made
the green_ap arm work.

**Fix:** one new fail-closed module parameter **`ctx_create_band`** (0 = the
historic C2 band 2.4 GHz, 1 = 5 GHz). The 2.4 GHz fire sets it to **1**: the C2
module context is then created/bound on the 5 GHz band object (so the 2.4 GHz
list is left EMPTY for the AP start's single gated VAP add -> `count=1,
entry0=0`), while the C2's own module context + VAP record are still created
(the TXQ-sync precondition is unchanged). 5 GHz fires keep `ctx_create_band=0`
(the default) and are byte-for-byte unaffected. The G2/G3 gate reads were
correct all along - the double bind was in the boot ladder's C2 frame, not in
the plan and not in the read.

## Artifact pins

| item | value |
| --- | --- |
| `beaconvar2g` installed module | **387,980 B** sha256 **`1bcf075891d675e2fbbd148cbea8d2cca7c74683047dca227ebae9ac3c6f7f59`** (local artifact, `/home/shibbityshwab/beaconvar/artifacts/`; never committed) |
| `.ko` unstripped | 1,505,740 B sha256 `54a9d9abfcb574b639b73589a70896ba2547121f761d90e2c8860083e408de8c` |
| params | **69** (the beaconfix3 68 + the one new fail-closed `ctx_create_band`; see the C2 note below) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors |
| device-free gates | 76/76 |
| base tree | firepack `_basetrees/beaconfix3-build` (the beaconfix3 32b1655c source) |
| KAT | 31/31 |

## Reproduce (host-only)

    cd opensource/docs/incoming
    sh wifi-beacon-variance/tools/build-beaconvar2g.sh   # rebuild + re-pin
    sh wifi-beacon-variance/tools/kat-beaconvar2g.sh     # 31/31

The artifact and every build product live under
`/home/shibbityshwab/beaconvar/` (never `/tmp`).

## Safety

Inherited unchanged: host-only; no device contact from this lane; never write
CA `0x400392F0`; never read the RC misc window `0x10161000..0x1016ffff`; never
`rmmod` after the CPU release; one coherent boot per tuple; page/state/mask
anomaly -> power-cycle; no blind flash. The probe pack is read-only by
construction (the committed `bar0read` helper is `O_RDONLY`+`PROT_READ` and
refuses the RC window). The fire is fail-closed: any gate refusal aborts the
start_ap **before** the next frame.
