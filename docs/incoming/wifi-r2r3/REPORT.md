# REPORT - wifi-r2r3: everything behind the auth gate (R2 assoc + R3 data) is already merged; the rungs are load-line only, and the one honest gap is the MAC TXQ consumer

**Lane:** `wifi-r2r3` (host-only preparation lane), **2026-12-01** (repo-ledger clock;
the newest dated `mem-entries.md` entry is the 2026-11-29 18:00 "DEFINITIVE FINAL
STATE" and governs). **HOST-ONLY:** no device contact, no network, no flash. The
Lead fires; a human at the bench, bench link PASS, recovery door READY, UART
capture read-only.

---

## 0. THE ANSWER (one paragraph)

**R2 and R3 need no new module.** The current base - the `wifi-h2-role` module tree
(the double-set_mac tree, itself the F1-closed combined tree + the doublemac delta)
- already carries the `wifi-sta-ops` `cfg80211 .add_station/.change_station/
.del_station` path, the `eapol_rx` data-`netif_rx` delivery, the `wifi-data-tx`
peer-aware `ndo_start_xmit` data path and the `wifi-rx-payload2` `rx_parse`
delivery unit. A clean host rebuild of the current h2role tree (this lane's
[build-r2r3-verify.sh](tools/build-r2r3-verify.sh)) reproduces the fire artifact
**byte-exactly**: `/home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko`
**427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`,
81 params**, 0 warnings/0 errors, `.text` sha `c3a1e498...33110` equal to the
pinned `wifi-h2-role` artifact; the build log shows
`hi5622_sta_ops.o / hi5622_data_tx.o / hi5622_rx_parse.o` compiled and the
unstripped module exports `hi5622_sta_ops_add/change/del/get/dump`,
`hi5622_sta_ops_rx_deliver`, `hi5622_data_tx_xmit`, `hi5622_rx_parse_deliver`,
`hi5622_dp_tx_data_post`, and imports `netif_rx` + `cfg80211_rx_mgmt_ext`. So **R2
= the h2role H2 line with `sta_ops=1`** (one knob) and **R3 = R2 + `eapol_rx=1
data_tx=1`** + the same-boot dp chain (`dp_probe -> dp_setup -> dp_txq_sync/
h2d_txq_addr_sync -> dp_rx_arm -> dp_rx_drain`) + dnsmasq on `wlan0`; the WPA2
variant is the **same R3 line** (`wpa_keys=1` is already in it) with the hostapd
`wpa=2` fixture. The RX half of R3 (client DHCP frames -> `hi5622_sta_ops_rx_deliver`
-> `netif_rx` -> dnsmasq) is implemented and merged; the **TX half (DHCPOFFER ->
`data_tx` -> dp-air MSDU ring/TXQ publish) is merged too but its MAC consumer is
the campaign's known POST-ONLY gap** (EV-278: the host publishes, the MAC device
consumer does not advance `rptr`), so R3's PASS is split: dnsmasq
`DHCPDISCOVER` proves the RX path, while `DHCPOFFER`/the client's lease needs the
TXQ consumer and is expected to stall today. **The precondition for both rungs is
the campaign's open auth gate** (the beacon + role-1 admission record coexistence
and the unicast delivery), not a driver build gap: the newest ledger entry
(2026-11-29 18:00) is exactly that circularity; the sibling `wifi-fw-record-apply`
PD17 route and the h2role temp-write window are the two candidate doors named
here.

---

## 1. What this lane was asked and what it found

| mission item | finding | evidence |
| --- | --- | --- |
| R2: find the `.add_station` (`sta_ops=1`) implementation | **`wifi-sta-ops` lane** (`patches/0001-sta-ops.patch`, on the FINAL ALL-PATCH tree). It was merged into the current base through the doublemac/F1-closed lineage: `hi5622_sta_ops.c` + `hi5622_sta_ops_logic.c` are in the current h2role tree, and `hi5622_cfg80211_ops.c` wires `.add_station -> hi5622_sta_ops_add`. | [source pins](evidence/00-source-pins.txt); symbols in [artifact identity](evidence/03-artifact-identity.txt) |
| verify it compiles against the current h2role tree | **PASS**: a clean copy of `/home/shibbityshwab/h2role/build/tree-h2role` rebuilds the fire artifact byte-exactly (0 warn / 0 err; whole-file sha, size, params, `.text` all equal) | [build run](evidence/build-run.log), [verify](evidence/01-verify.txt) |
| build the combined h2role+sta_ops module "if not already in the h2role build" | **not needed - it is already in the build** (81 params include `sta_ops`/`eapol_rx`/`sta_user_del`/`data_tx*`/`rx_parse`; the build compiles the objects; the artifact is the h2role artifact). This lane's verification build is the reproduction proof, not a new delta. | [build script](tools/build-r2r3-verify.sh), [KAT](tools/kat-r2r3.py) |
| R3: `rx_parse` data->netif path | **implemented** (`hi5622_rx_parse.c` `type==2 -> hi5622_sta_ops_rx_deliver()` -> `netif_rx`), gated by `rx_parse=2` + `eapol_rx=1` + a station-table entry + `authorized` (EAPOL bypasses authorization). The **primary** live data RX is the dp completion ring: `hi5622_dp_rx_drain_store()` calls the same `hi5622_sta_ops_rx_deliver()` per drained frame. | `hi5622_rx_parse.c:168-175`, `hi5622_dp_txrx.c:1490-1492`, `hi5622_sta_ops.c:468` |
| R3: AP->client data TX (`data_tx` knob, dp-air TXQ) | **merged**: `hi5622_data_tx.c` builds the 802.11 FromDS MPDU and posts through `hi5622_dp_tx_data_post()` (MSDU ring -> device-RAM table publish -> TXQ-table publish). **Gap:** the MAC consumer does not advance `rptr` (EV-278, the `dp_tx_frame` POST-ONLY fire) - the TX engine needs MAC/PIE/EQM port setup or a firmware TX-queue start **[U]**. `data_tx` has never been fired. | `hi5622_data_tx.c`, `hi5622_dp_txrx.c:1734`, EVIDENCE-INDEX EV-278 |
| R3: dnsmasq invocation + expected DHCP lines | the box carries dnsmasq; the exact foreground invocation and the `DHCPDISCOVER/OFFER/REQUEST/ACK` log contract are in [R3-DATA.md](R3-DATA.md) sec 4 | wifi-assoc-ladder.md / image rootfs evidence |
| WPA2 prep: `eapol_rx=1` + hostapd `wpa=2` | the h2role line already has `wpa_keys=1` (GTK path); the R3 line turns on `eapol_rx=1`; the `wpa=2` fixture is [fixtures/hostapd-wpa2.conf](fixtures/hostapd-wpa2.conf); the 4-way additionally needs the data TX (same POST-ONLY caveat) | [WPA2.md](WPA2.md) |

## 2. The merge evidence (why "already merged" is a verified statement)

The h2role tree is not a from-scratch tree: its base is
`/home/shibbityshwab/doublemac/build/tree-doublemac` (the wifi-double-setmac build
tree, whose own base is the F1-closed combined tree = the firepack `beaconfix3`
lineage + wifi-vapmac-fire + mgmt-carrier + rx-payload2 + D1). The feat-ures the
R2/R3 missions ask for therefore arrive in the **base**, before the doublemac/H2
deltas:

```
firepack beaconfix3 base (68 params)
  + wifi-vapmac-fire deltas            -> F1-closed e63ebb62 (75 params)
  + mgmt-carrier mgmt_tx/mgmt_filter   -> combined 2d7287df (77 params)
  + D1 vap_add_body6/vap_wait_valid    -> combined-admit 0cbc9e57 (79 params)
  + doublemac set_mac_twice            -> f2d277e9 (80 params)  [sta_ops, eapol_rx,
  + h2role role_temp_write             -> d27174c7 (81 params)   data_tx, rx_parse,
                                                                 mgmt_* all present]
```

The h2role artifact's 81-param list is the machine-checkable proof; the lane's
`wifi-sta-ops` / `wifi-data-tx` / `wifi-rx-payload2` docs are the implementation
provenance. The verification build in this lane re-derives the whole artifact from
the tree, so the claim is not "the docs say so": the compiled objects and the
byte-identical output are on disk ([evidence/](evidence/)).

## 3. The exact gap (what is still missing, stated once)

1. **R2's precondition is the campaign's open auth gate, not this lane.**
   `sta_ops=1` makes `.add_station` succeed, but the client only reaches
   `.add_station` after its unicast auth/assoc frames are admitted and delivered.
   The newest ledger entry (2026-11-29 18:00) records the circularity: the
   role-1 admission record admits the unicast but suppresses the beacon; the
   role-0 record keeps the beacon but the unicast auth never arrives. The two
   candidate doors are already built/pinned: the **h2role temp-write window**
   (this lane's base, `d27174c7`) and the **PD17 arm-gated firmware restore**
   (`wifi-fw-record-apply`, `4fa45dab...`, pairs with the doublemac module
   `f2d277e9`). The R2 line here is the "next boot" line for the moment the auth
   works; it is not a fix for the gate.
2. **R3's TX half is the MAC TXQ consumer [U].** The host publishes correctly
   (EV-278) and the driver builds/posts the MPDU (`data_tx`), but no host-posted
   data frame has ever been observed completed/the lease never receives its
   `DHCPOFFER` unless the MAC consumer advances. This lane does not fabricate a
   PASS: R3-DATA.md defines the split (RX = dnsmasq `DHCPDISCOVER`; TX =
   `DHCPOFFER` + lease + `data_tx` completed counter).
3. **The `rx_parse` channel gate is still the pre-fix form in the h2role tree.**
   The 2026-11-29 17:00 ledger names the parser's `bad-channel` refusal as the
   gate that dropped an arrived auth frame; the fix (channel = optional metadata)
   exists only as a **staged, uncommitted** delta in the `wifi-rx-payload2`
   working tree (`hi5622_rx_parse_logic.c` `30e9d482...`, `hi5622_rx_parse.c`
   `74548dd4...` vs the h2role tree's `a1030d61...` / `7a8aa9b6...`). It was not
   merged here (it is another lane's in-flight work); if the auth arrives but is
   refused `reason=bad-channel`, that delta is the exact next merge. The legacy
   `mgmt_rx=1` path is the alternative delivery route the h2role line
   deliberately does not use (double delivery).

## 4. Rule compliance (this lane)

* Host-only: no router contact, no network, no flash, no `rmmod`; nothing
  written outside `opensource/docs/incoming/wifi-r2r3/` and
  `/home/shibbityshwab/r2r3/` (the h2role/doublemac/firepack trees were **read**).
* No vendor binary bytes in tracked text: only pins/shas/params/log excerpts;
  the `.ko` files live under `/home/shibbityshwab/r2r3/artifacts/` (never
  committed, never `/tmp`).
* No git add/commit/push; no ledger/STATUS edit.
* Python: `.provision-venv/bin/python` for the KAT.

## 5. Honest limits

* The verification build used the host's own OpenWrt 6.18.60 tree/toolchain; the
  stripped artifact is byte-identical, the unstripped form is build-path
  dependent (the debug paths), as documented.
* R2/R3 are **prepared, not fired**: every PASS/decision line here is a fire
  instruction with the ledger's priors, not a bench result. The one measured
  fact in this lane is the reproducibility build; everything else is a pin or a
  carried ledger datum.
* The WPA2 rung's `wpa_passphrase` is a placeholder; the Lead substitutes a
  throwaway on the box only (never committed).
* The box-side sysfs/attribute names are quoted from the source tree
  (`dp_probe`, `dp_setup`, `dp_txq_sync`/`h2d_txq_addr_sync`, `dp_rx_arm`,
  `dp_rx_drain`, `data_tx_probe`, `data_tx_status`); the fire keeps the proven
  endpoints (`0000:00:00.0` only).
