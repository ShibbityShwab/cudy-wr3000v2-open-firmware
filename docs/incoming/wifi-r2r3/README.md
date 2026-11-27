# wifi-r2r3 - the post-auth rungs, prepared: R2 (the ASSOC, `sta_ops=1`) and R3 (the DATA/DHCP, `eapol_rx=1 data_tx=1` + dp-air) + the WPA2 variant

**Lane:** `wifi-r2r3` (host-only preparation lane), **2026-12-01** (repo-ledger
clock; the newest dated `mem-entries.md` entry is the 2026-11-29 18:00
"DEFINITIVE FINAL STATE" and governs). **HOST-ONLY:** no device contact, no
network, no flash. The Lead fires; a human at the bench, bench link PASS,
recovery door READY, UART read-only. Write scope: this directory +
`/home/shibbityshwab/r2r3/`.

## The one paragraph

The R2 (`cfg80211 .add_station`, the `sta_ops=1` knob) and R3 (the data path:
the client's DHCP in, the AP's data out) implementations are **already merged
in the current h2role module tree** - they arrive through the F1-closed combined
base (`wifi-sta-ops`, `wifi-data-tx`, `wifi-rx-payload2` were stacked before the
doublemac/H2 deltas). A clean host rebuild of the current h2role tree reproduces
the fire artifact **byte-exactly**: `/home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko`
**427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`,
81 params** (0 warnings, 0 errors, `hi5622_sta_ops.o`/`hi5622_data_tx.o`/
`hi5622_rx_parse.o` compiled; `.text` identical). Therefore **no new module is
needed**: R2 = the h2role H2 line with `sta_ops=1`; R3 = R2 + `eapol_rx=1
data_tx=1` + the same-boot dp chain (`dp_probe -> dp_setup -> dp_txq_sync ->
dp_rx_arm -> dp_rx_drain`) + dnsmasq on `wlan0`; the WPA2 variant is the same
R3 line (`wpa_keys=1` is already in it) with the `wpa=2` hostapd fixture. The
RX half of R3 is implemented and passable (client DHCP frames -> sta-ops
`netif_rx` -> dnsmasq `DHCPDISCOVER`); the AP->client TX half is merged but its
MAC consumer is the known **POST-ONLY** gap (EV-278: the host publishes, the MAC
does not advance `rptr`), so `DHCPOFFER`/the lease is expected to stall today
and the R3 PASS is split honestly. R2/R3 are conditional on the campaign's open
**auth gate** (beacon + role-1 admission record + unicast delivery; newest
ledger 2026-11-29 18:00) - this lane prepares the next boot, it does not claim
to close that gate.

## Pins

| item | value |
| --- | --- |
| **the module (R2/R3/WPA2)** | `/home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko` **427,528 B sha256 `d27174c7...f35c`, 81 params**, byte-identical to the `wifi-h2-role` fire artifact; `.text` `c3a1e498...33110` |
| firmware | `FIRMWARE.PD13R.bin` = PD4 `cfe24bfb...037b1` (unchanged) |
| rollback module | `hi5622_wifi.doublemac.ko` `f2d277e9...326b` (80 params) |
| sibling coexistence route | `FIRMWARE.PD17.bin` `4fa45dab...baccb9` + the doublemac module (`wifi-fw-record-apply`) |
| build provenance | the current `/home/shibbityshwab/h2role/build/tree-h2role`, rebuilt in this lane ([tools/build-r2r3-verify.sh](tools/build-r2r3-verify.sh); [evidence/](evidence/)) |
| full tables | [TABLES.md](TABLES.md) |

## Deliverables

| file | content |
| --- | --- |
| [FIRE-ORDER.md](FIRE-ORDER.md) | **the commanded sequence**: the common boot, R2, R3, R3W, the decision/gate table, the rollback matrix, the never-do list, **the one-line fire order** |
| [R2-ASSOC.md](R2-ASSOC.md) | R2: the `.add_station` implementation/provenance, the sequence, the expected dmesg + hostapd + `cfg80211_status` lines, the fail-closed control, the campaign-gate caveat |
| [R3-DATA.md](R3-DATA.md) | R3: both RX entry points, the data TX path + the POST-ONLY gap (EV-278), the dp chain, **the exact dnsmasq invocation and the DHCP log contract**, the split PASS |
| [WPA2.md](WPA2.md) | the WPA2 variant: `eapol_rx=1` + `wpa_keys=1`, the 4-way sequence, the `wpa=2` fixture, PASS/decision |
| [REPORT.md](REPORT.md) | **THE ANSWER**, the merge evidence, the exact gaps, the rule compliance, the honest limits |
| [TABLES.md](TABLES.md) | pins, params, symbols, tree paths, box paths/addresses, the DHCP contract, the governing ledger entries |
| [fixtures/hostapd-open-ax.conf](fixtures/hostapd-open-ax.conf) | the open HE AP fixture the R2/R3 rungs use (box content) |
| [fixtures/hostapd-wpa2.conf](fixtures/hostapd-wpa2.conf) | the WPA2-PSK/CCMP fixture (placeholder PSK; box-only substitution) |
| [fixtures/dnsmasq-r3.sh](fixtures/dnsmasq-r3.sh) | the box-side DHCP server (one foreground instance on `wlan0`, DHCP only) |
| [fixtures/r3-data-ladder.sh](fixtures/r3-data-ladder.sh) | the box-side dp chain / drain / TX-probe / status actions |
| [fixtures/fire-lines.env](fixtures/fire-lines.env) | **the canonical R2/R3/WPA2/PD17 insmod lines** |
| [tools/fireline.sh](tools/fireline.sh) | print the exact insmod line for a rung |
| [tools/build-r2r3-verify.sh](tools/build-r2r3-verify.sh) | the host-only verification build (the current h2role tree -> byte-identical artifact) |
| [tools/kat-r2r3.py](tools/kat-r2r3.py) | the device-free KAT (pins, params, single-variable discipline, symbols, docs, fixtures, no-binary) |

## Reproduce (host-only, offline)

    # 1. the verification build (writes only under /home/shibbityshwab/r2r3/)
    sh opensource/docs/incoming/wifi-r2r3/tools/build-r2r3-verify.sh

    # 2. the KAT
    .provision-venv/bin/python opensource/docs/incoming/wifi-r2r3/tools/kat-r2r3.py

    # 3. the rung lines
    sh opensource/docs/incoming/wifi-r2r3/tools/fireline.sh r2
    sh opensource/docs/incoming/wifi-r2r3/tools/fireline.sh r3
    sh opensource/docs/incoming/wifi-r2r3/tools/fireline.sh wpa2

The artifact and every build product live under `/home/shibbityshwab/r2r3/`
(never `/tmp`); the lane tracks only text (pins, logs, fixtures, tools).

## Scope / safety

Writes only under `opensource/docs/incoming/wifi-r2r3/` and
`/home/shibbityshwab/r2r3/`. The h2role / doublemac / firepack trees were read,
never written. No `git add/commit/push`, no `mem-entries.md`/`STATUS.md` edit, no
repo tooling change. No vendor binary byte, no calibration data, no secret. The
fired module is RAM-only; every rung is reversible by a power cycle; no flash,
no slot write, no `rmmod` after the release.

**Commit message suggestion (for the Lead):**
`wifi-r2r3: the post-auth rungs prepared - the h2role tree verified to carry the merged sta_ops + eapol_rx + data_tx + rx_parse paths byte-exactly (R2 = the H2 line + sta_ops=1, R3 = + eapol_rx=1 data_tx=1 + the dp chain + dnsmasq, WPA2 = the same line + the wpa=2 fixture), the DHCP contract and the POST-ONLY TX gap documented, the fixtures/tools/KAT`
