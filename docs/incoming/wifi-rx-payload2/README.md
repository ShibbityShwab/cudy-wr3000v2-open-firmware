# wifi-rx-payload2 (task-250) - decode the D2H g1 id13 delivered-frame payload and parse it to cfg80211

**Lane:** `wifi-rx-payload2`. **HOST-ONLY** - this lane never contacted the
router; the Lead fires. Static analysis of the pinned vendor firmware (read in
place) + the committed bench evidence + host builds. No vendor byte is
tracked.

**The one paragraph.** The F1-closed fire delivered four 375-byte group-1
id-13 messages (`len=375 hdr g=1 id=13 total=0x177 tag=0x5a5a tag=OK len=OK
payload[363]`) and the driver only logged the HCC envelope. This lane decodes
the payload: **12-byte HCC header + 48-byte RX-info block + 802.11 MPDU**
(375 = 12 + 48 + 315), from the firmware's own builder at CA 0xB9780
(delivery half `0xBA0A0-0xBA17A`: `total = frame_len + 0x3C`, `hdr[6] = 13`,
`hdr[1].7:4 = dest nibble`, **0 = host delivery**) and the vendor host decoder
(strip 60, `frame_len` at `data+29 = RX-info+0x11`, channel at `RX-info+7`,
RSSI at `RX-info+39`, frame = `total-60`). It implements the driver-side parse
as a new unit (`hi5622_rx_parse_logic.{c,h}` + `hi5622_rx_parse.{c,h}`) with
**one** call site in `hi5622_hcc_deliver()` and one module param
**`rx_parse`** (0 = off, compiled default = the F1-closed behaviour; 1 =
decode + dmesg evidence line; 2 = decode + delivery to `cfg80211_rx_mgmt()` /
the sta-ops `netif_rx` path), builds it on the current vapmacfire tree
(artifact **411,536 B sha256 `6ad59118…b7ead`**, 76 params, 28/28 gates) and
writes the one-change fire recipe.

## Deliverables

| file | content |
| --- | --- |
| [PAYLOAD-MAP.md](PAYLOAD-MAP.md) | the full offset map (HCC header, 48-byte RX info, MPDU, FCS), the evidence, the grades, the corrections |
| [REPORT.md](REPORT.md) | the answer, what was decoded/implemented, the build + gates, the M1-fire correction, the honest limits |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the F1-closed line + `rx_parse=2`, the deploy/preconditions, the expected dmesg, the PASS/refusal decision table, the stop rules |
| [patches/0002-rx-parse.patch](patches/0002-rx-parse.patch) | the 6-file delta (2 new portable + 2 new glue files, one `hcc.c` call site, one `Kbuild` line) on the vapmacfire tree |
| [src/](src/) | the new sources (the patch is generated from these) |
| [tools/rx_payload_decode.py](tools/rx_payload_decode.py) | the selftest-asserted decode tool: `--selftest` **86/86**, `--layout`, `--demo`, `--hex`/`--hex-file` for a live payload |
| [tools/rx_parse_selftest.c](tools/rx_parse_selftest.c) + [tools/build-rx-parse-host.sh](tools/build-rx-parse-host.sh) | device-free KAT of the portable decoder, **68/68** |
| [tools/build-rxpayload2.sh](tools/build-rxpayload2.sh) | the reproducible build: base reproduction (vapmacfire `e63ebb62…` byte-exact) + the lane patch + strip + pins + all gates, **28/28** |
| [evidence/](evidence/) | the regenerable outputs: decode selftest/layout/demo, the build run, the pins, the sibling gates, the symbol-delta proof |

## Pins (local, never committed)

| item | value |
| --- | --- |
| base (vapmacfire turn 3) | 407,112 B sha256 `e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124`, 75 params |
| **lane artifact** | `/home/shibbityshwab/rxpayload2/artifacts/hi5622_wifi.ko`, **411,536 B**, sha256 **`6ad591187fe53c3796352829635e1ebfd13abe6195a24f23f991fdbfb72b7ead`**, **76 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| unstripped | 1,587,468 B sha256 `c19f2429d6bd36e9a15957d171148896df8fc2655e0c3334364c6c037dd8c6a7` |
| patch | sha256 `84d0b48bf82fd7e13f924adcb022e3bb464bd014c315d8fcc03d98e50b0a887d` |

## Reproduce (host-only, offline)

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-payload2/tools/rx_payload_decode.py --selftest
sh opensource/docs/incoming/wifi-rx-payload2/tools/build-rx-parse-host.sh
sh opensource/docs/incoming/wifi-rx-payload2/tools/build-rxpayload2.sh
```

Build products live under `/home/shibbityshwab/rxpayload2/` (never `/tmp`);
nothing outside this lane's directory and that build root is written.

## Safety / scope

Host-only: no device access, no network, no flash. The vendor firmware is read
in place (CA = file offset + 0x40000) and only derived addresses/offsets are
reported - never a byte. The module delta is read-only with respect to the
device and fail-closed at its default. Inherited hard rules apply to the fire:
recovery armed, physical recovery, never write CA `0x400392F0`, never read the
RC misc window `0x10161000`, one coherent boot per tuple.
