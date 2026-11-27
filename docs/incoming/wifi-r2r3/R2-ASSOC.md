# R2 - THE ASSOC (the `sta_ops=1` knob): hostapd's `.add_station` -> the per-STA firmware context

**Rung line:** `sh tools/fireline.sh r2` (= the h2role H2 line with **`sta_ops=1`**,
the single variable). **Module:** `/home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko`
(`d27174c7...`, 81 params). **No new build.** The commanded sequence, gates and
rollback are in [FIRE-ORDER.md](FIRE-ORDER.md); this file is the what/why.

## 1. Where the implementation lives (and how it got into the current base)

| piece | lane provenance | current tree file | artifact proof |
| --- | --- | --- | --- |
| `.add_station / .change_station / .del_station / .get_station / .dump_station` ops | `wifi-sta-ops` (task-149), `patches/0001-sta-ops.patch` | `hi5622_cfg80211_ops.c` (the ops table) -> `hi5622_sta_ops.c` | `nm`: `hi5622_sta_ops_add/change/del/get/dump` (`T`) |
| the stationary station table + the RX conversion (`hsop_*`) | `wifi-sta-ops` | `hi5622_sta_ops_logic.c/.h` | compiled object + `netif_rx` import |
| the params | `wifi-sta-ops` | `hi5622_sta_ops.c` | `modinfo -p`: `sta_ops`, `eapol_rx`, `sta_user_del` |
| the wire builders (g0 id7 user_add 180 B; g0 id1 cmd 0x7d2 asoc-syn 32 B; WAL kick 0x00d0 48 B; g0 id9 user_del 24 B) | `wifi-sta-ops` decode (vendor host module + PD4) | same | the strings `sta_user_add`/`sta_asoc_syn`/`sta_kick`/`sta_user_del` in the module |

The merge chain: firepack `beaconfix3` base -> wifi-vapmac-fire (F1-closed
`e63ebb62`) -> mgmt-carrier + rx-payload2 (combined `2d7287df`) -> D1
(`0cbc9e57`) -> doublemac (`f2d277e9`) -> h2role (`d27174c7`). The sta-ops delta
arrived with the **F1-closed combined tree**, i.e. it is not part of the H2
delta: `sta_ops=1` is purely a load-line switch on the current artifact.

**Verification (this lane, host-only):** the current h2role tree was copied and
rebuilt against the OpenWrt 6.18.60 tree; the output is **byte-identical** to
the fire artifact (0 warnings, 0 errors, `hi5622_sta_ops.o` compiled, 81 params)
- [evidence/01-verify.txt](../evidence/01-verify.txt) and
[evidence/build-run.log](../evidence/build-run.log). See [REPORT.md](../REPORT.md)
sec 2.

## 2. What the driver does when hostapd adds the station

```
hostapd: client assoc request delivered (rx_parse -> cfg80211_rx_mgmt)
  -> hostapd accepts -> nl80211 NEW_STATION
  -> cfg80211 .add_station -> hi5622_sta_ops_add(wiphy_priv, dev, mac, params)
       checks: sta_ops=1, valid MAC, the AP VAP dev, aid in 1..0xfff,
               no existing entry (dup -> -EEXIST)
       posts  frame 'sta_user_add':  g0 id7, 180 B  (body: u16 AID, MAC[6],
                                       user type 2, RSSI +100)  [firmware per-user ctx]
       posts  frame 'sta_asoc_syn':   g0 id1 cmd 0x07d2, 32 B
                                       (body: u16 AID, u8 state=1, pad)
       records the host station table (authorized/authenticated/associated
               from the cfg80211 flags)
  -> returns 0 -> hostapd sends the assoc response (mgmt_tx=1, g0 id6)
  -> client associates -> hostapd AP-STA-CONNECTED
  -> .change_station (hostapd sets authorized=1 for the open network)
       host-side flag mirror only (no extra firmware message - [U]),
       logs 'sta_ops: CHANGE_STATION ... authorized=1'
```

The firmware consumer of cmd `0x07d2` is the PD4 worker CA `0x83e25` (writes
`firmware user+0x3d = state`); the `g0 id7` user_add is the per-user context the
MAC data path needs later (R3). The decoded facts (addresses, layouts) are in
`../wifi-sta-ops/TABLES.md` T1-T5 - not repeated here.

## 3. The PASS readout (in order; one fresh boot)

1. **Safety:** page `0x86807FEF` / state 1 / mask 0 / slot 0; `h2d_status`
   `phase=ACTIVE ok=2 timeout=0 refused=0`; no exception.
2. **The two posts** (they consume 2 of `allow_frames=64`; hostapd's response is
   another):
   `frame post 'sta_user_add': g0 id7 total 180 B ... posted` and
   `frame post 'sta_asoc_syn': g0 id1 total 32 B ... posted`.
3. **The station record:**
   `sta_ops: STA <mac> added (AID <n>, vap 0, band 0): firmware context committed (g0 id7 user_add 180 B + g0 id1 cmd 0x7d2 asoc state 1); host station table=1`.
4. **`cfg80211_status`:** the `sta-ops:` line `sta_ops=1 eapol_rx=0
   sta_user_del=0 stations=1 added=1 ... refused=0` and the `sta-ops wire:` line
   `user_add=1 asoc_syn=1 kick=0 user_del=0; rx frames=0 ...; xmit_dropped=0`.
5. **hostapd** (`/var/log/hostapd-ap.log`):
   `wlan0: STA <mac> IEEE 802.11: associated (aid <n>)` and `AP-STA-CONNECTED`.
6. **The client:** connected; `iw dev <CLIENT> link` shows the AP BSSID
   `02:00:68:69:35:01`; `sta_ops: CHANGE_STATION <mac>: authorized=1 ...`.

If (2)-(4) are present but (5) is not, the firmware context committed and the
assoc response did not land on air - record the hostapd log and the client
state; this is not an R2 param problem.

## 4. The fail-closed (control) shape

With the **base** line (`sta_ops=0`, `sh tools/fireline.sh base`) the same
stimulus must log, once, on the box:

    hi5622: .add_station reached - fails closed (sta_ops=0; see docs/incoming/wifi-sta-ops/)
    hostapd: wlan0: STA <mac> IEEE 802.11: Could not add STA to kernel driver

and `cfg80211_status` `stations=0`. That is the R2 control (it also proves the
rung's single variable is `sta_ops`). **Do not use the control boot for the R2
PASS** - one rung per boot.

## 5. Why R2 may not be reachable yet (the campaign gate, stated honestly)

`.add_station` is only called after the client's unicast **auth** and **assoc
request** reach hostapd. The newest ledger entry (2026-11-29 18:00) pins the
circularity that blocks that:

* the unicast frames need the MAC admission record with **role 1** (`row+4..5 =
  0x000B`) to pass the MAC address lookup;
* the role-1 record (or the per-link role byte 1) suppresses the 2.4 GHz beacon,
  so the client cannot see/associate in the first place;
* the role-0 record keeps the beacon but the unicast auth is dropped.

The R2 line is the **next boot** line for whichever route opens that gate:

* the **h2role** temp-write window (the base artifact of this lane, `d27174c7`),
  fired with the H2 line; or
* the sibling **PD17** route (`wifi-fw-record-apply`): the doublemac module
  `f2d277e9` (80 params, same R2/R3 knobs) + `FIRMWARE.PD17.bin`
  `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9`; the R3
  shape of that line is `sh tools/fireline.sh pd17` (the KAT validates its
  parameter names against the doublemac artifact).

Neither route changes the R2 code or line: they only change whether the client
ever reaches `.add_station`. If the auth still drops, the delivery gate named by
the 2026-11-29 17:00 entry (the `rx_parse` channel refusal) is the next merge -
see [REPORT.md](../REPORT.md) sec 3 item 3.

## 6. Rollback / abort

* Abort on any page/state/mask anomaly, a refused post, or an H2D lane close:
  power-cycle, record, no retry in the boot.
* Rollback is params-only: power-cycle and load the base h2role line
  (`sta_ops=0`); no module/firmware change is needed. The full matrix is in
  [FIRE-ORDER.md](FIRE-ORDER.md) sec 7.
