# COMBINED - the association module: this lane's mgmt-TX/RX delta + the sibling g1 id13 parse

**Status:** host-built and pinned by `tools/build-combined.sh` (**0 warnings,
0 errors**, clean-tree rebuild reproduces the pins). Not fired by this lane.

## Composition (apply order; each delta sha-pinned by the build script)

| # | delta | sha256 | files |
| ---: | --- | --- | --- |
| base | `/home/shibbityshwab/firepack/_basetrees/beaconfix3-build` | - | the F1-closed source |
| 0/1 | `../wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch` + `0001-vapmacfire.patch` | `f1fbf86f...` / `983434ed...` | base + these two rebuilds the F1-closed artifact `e63ebb62...444124` (407,112 B, 77 params) |
| 2 | `patches/0001-mgmt-carrier-association.patch` (this lane) | `1a7d4a4d...` | 9 files: h2d_frames.h, hi5622_cfg80211.c, **hi5622_cfg80211_ops.c**, hi5622_frames_api.h, hi5622_mgmt.c/.h, hi5622_mgmt_logic.c/.h, hi5622_vapscan_provider.c (TX carrier + RX filter programming) |
| 3 | `../wifi-rx-payload2/patches/0002-rx-parse.patch` (sibling lane) | `84d0b48b...` | 6 files: hcc.c, Kbuild, hi5622_rx_parse.c/.h, hi5622_rx_parse_logic.c/.h |

**No conflicts:** the two lane deltas are **file-disjoint** (the sibling patch
touches `hcc.c`/`Kbuild` + 4 new files; this lane touches 8 other files), and
`build-combined.sh` applies both cleanly in the order this lane -> sibling.
The combined-tree source pins (15 files) are asserted in the build script and
the KAT; the 4 integrated rx-parse files are byte-identical to
`../wifi-rx-payload2/src/`.

## Combined artifact pins

| item | value |
| --- | --- |
| `hi5622_wifi.combined.ko` (installed form) | **415,996 B** sha256 **`2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3`** |
| unstripped | 1,599,152 B sha256 `a9392ad68631c6eb8fd6ee8e59f20a572ac6e9a0a4e6e79cbe0221714dbe1527` |
| params | **77** = the F1-closed 75 + `mgmt_filter` + `rx_parse`; **no base parameter changed/removed** (KAT-checked against the single-lane artifact) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors; clean-tree rerun reproduces the pin |
| gates | this lane **174/174** + the sibling's **68/68** (both run in `tools/kat-combined.sh`) |
| KAT | **36/36** |
| single-lane artifact (unchanged) | `artifacts/hi5622_wifi.ko` 411,568 B `cba8b73c...` (this lane only, 76 params) |

## The knob rule (no double delivery)

`mgmt_tx` and `rx_parse` are separate knobs and the two RX delivery paths are
independently gated: this lane's mgmt path delivers only behind `mgmt_rx=1`
(sibling-parse lane delivers only behind `rx_parse>=2`). The combined fire
uses **`mgmt_tx=1 mgmt_rx=0 rx_parse=2`** - the corrected TX carrier on, the
sibling parse as the ONLY frame->`cfg80211_rx_mgmt` path.

## Build + verify

    cd opensource/docs/incoming
    sh wifi-mgmt-carrier/tools/build-combined.sh    # -> artifacts/hi5622_wifi.combined.ko
    sh wifi-mgmt-carrier/tools/kat-combined.sh      # 36/36 + 174/174 + 68/68

## The squashed record

`patches/0002-combined-vs-f1-closed.patch` (sha256
`969f03de0a8c740129d2cfd416b6b16e201a3f494bef1ac3fc5744cee5ac9a7c`, 15 files)
is the **record** of the full delta F1-closed source -> combined tree; it
applies with `patch -p1` to the F1-closed tree (dry-run checked). It is not
used by the build (the build applies the two original lane patches by sha, so
each lane's provenance stays intact).
