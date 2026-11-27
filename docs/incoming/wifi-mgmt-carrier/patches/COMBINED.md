# COMBINED - the association module: this lane's mgmt-TX/RX delta + the sibling g1 id13 parse

**Status:** host-built and pinned by `tools/build-combined.sh` (**0 warnings,
0 errors**, clean-tree rebuild reproduces the pins). Not fired by this lane.

## Composition (apply order; each delta sha-pinned by the build script)

| # | delta | sha256 | files |
| ---: | --- | --- | --- |
| base | `/home/shibbityshwab/firepack/_basetrees/beaconfix3-build` | - | the F1-closed source |
| 0/1 | `../wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch` + `0001-vapmacfire.patch` | `f1fbf86f...` / `983434ed...` | base + these two rebuilds the F1-closed artifact `e63ebb62...444124` (407,112 B, 75 params) |
| 2 | `patches/0001-mgmt-carrier-association.patch` (this lane) | `d68756e5...` | 8 files: h2d_frames.h, hi5622_cfg80211.c, hi5622_frames_api.h, hi5622_mgmt.c/.h, hi5622_mgmt_logic.c/.h, hi5622_vapscan_provider.c |
| 3 | `../wifi-rx-payload2/patches/0002-rx-parse.patch` (sibling lane) | `84d0b48b...` | 6 files: hcc.c, Kbuild, hi5622_rx_parse.c/.h, hi5622_rx_parse_logic.c/.h |

**No conflicts:** the two lane deltas are **file-disjoint** (the sibling patch
touches `hcc.c`/`Kbuild` + 4 new files; this lane touches 8 other files), and
`build-combined.sh` applies both cleanly in the order this lane -> sibling.
The combined-tree source pins (14 files) are asserted in the build script and
the KAT; the 4 integrated rx-parse files are byte-identical to
`../wifi-rx-payload2/src/`.

## Combined artifact pins

| item | value |
| --- | --- |
| `hi5622_wifi.combined.ko` (installed form) | **414,136 B** sha256 **`bbe3e0914112f1d63c94af3da0d4281083535e1337a4c52e28837d3d74ebb1c0`** |
| unstripped | 1,594,904 B sha256 `fbdddd053e9e55dbc79e1a515fd906593668fa01736f15523885c1a0d1882d90` |
| params | **76** = the F1-closed 75 + `rx_parse`; **no base parameter changed/removed** (KAT-checked against the single-lane artifact) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors; clean-tree rerun reproduces the pin |
| gates | this lane **147/147** + the sibling's **68/68** (both run in `tools/kat-combined.sh`) |
| KAT | **33/33** |
| single-lane artifact (unchanged) | `artifacts/hi5622_wifi.ko` 409,708 B `4bbe0adb...` (this lane only, 75 params) |

## The knob rule (no double delivery)

`mgmt_tx` and `rx_parse` are separate knobs and the two RX delivery paths are
independently gated: this lane's mgmt path delivers only behind `mgmt_rx=1`
(sibling-parse lane delivers only behind `rx_parse>=2`). The combined fire
uses **`mgmt_tx=1 mgmt_rx=0 rx_parse=2`** - the corrected TX carrier on, the
sibling parse as the ONLY frame->`cfg80211_rx_mgmt` path.

## Build + verify

    cd opensource/docs/incoming
    sh wifi-mgmt-carrier/tools/build-combined.sh    # -> artifacts/hi5622_wifi.combined.ko
    sh wifi-mgmt-carrier/tools/kat-combined.sh      # 33/33 + 147/147 + 68/68

## The squashed record

`patches/0002-combined-vs-f1-closed.patch` (sha256
`3b1076423c5e969bacaec599b18cf118930f87e1145b66f1d8bf8d31b5f93716`, 14 files)
is the **record** of the full delta F1-closed source -> combined tree; it
applies with `patch -p1` to the F1-closed tree (dry-run checked). It is not
used by the build (the build applies the two original lane patches by sha, so
each lane's provenance stays intact).
