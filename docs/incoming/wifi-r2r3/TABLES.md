# TABLES - wifi-r2r3: pins, params, symbols, paths, and the DHCP contract

All facts here are **[V]** (re-derived/asserted by this lane's host build, KAT or
direct inspection of the current h2role tree) or **[V\*]** (a bench datum carried
from a committed lane / the ledger). No vendor byte is reproduced.

## T1 - artifact and firmware pins

| item | value |
| --- | --- |
| **the module (R2/R3/WPA2)** | `/home/shibbityshwab/r2r3/artifacts/hi5622_wifi.r2r3.ko` **427,528 B sha256 `d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c`**, **81 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`, depends `cfg80211` |
| its identity | **byte-identical to the `wifi-h2-role` fire artifact** `/home/shibbityshwab/h2role/artifacts/hi5622_wifi.h2role.ko` |
| unstripped (never fire) | `.../hi5622_wifi.r2r3.unstripped.ko` 1,621,956 B sha256 `72693aa8638457541b92133bc4745a5b0f18821898c27c048bba5b1dc4c01dac` (build-path dependent) |
| `.text` sha (path-independent identity) | `c3a1e498a3f5b5ccddd2953f1a857bff84769ef6e2a0c1079f99049795e33110` |
| firmware | `FIRMWARE.PD13R.bin` = PD4 **928,920 B sha256 `cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1`** (no patch) |
| rollback/coexistence module (sibling PD17 line) | `/home/shibbityshwab/doublemac/artifacts/hi5622_wifi.doublemac.ko` 423,896 B sha256 `f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b`, **80 params** (no `role_temp_write`) |
| sibling PD17 firmware | `/home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin` 928,920 B sha256 `4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9` (37 B vs PD4; `wifi-fw-record-apply` lane) |
| base tree (compiled here) | `/home/shibbityshwab/h2role/build/tree-h2role` (107 source files; pins in [evidence/00-source-pins.txt](../evidence/00-source-pins.txt)) |
| kernel / toolchain | Linux 6.18.60 under `/home/shibbityshwab/openwrt-lab-upstream-target/...`; gcc 14.4.0 musl-eabi (arm-openwrt-linux-muslgnueabi-) |
| shipped-image control | firepack `_controls/image3-a717c86d/hi5622_wifi.ko` 358,544 B (64 params) - the last-resort rollback |

## T2 - the R2/R3 parameters (all present in the 81-param artifact) [V]

| param | default | R2 | R3/WPA2 | role |
| --- | ---: | ---: | ---: | --- |
| `sta_ops` | 0 | **1** | **1** | the cfg80211 `.add/change/del/get/dump_station` family; fail-closed at 0 |
| `eapol_rx` | 0 | 0 | **1** | delivers received data frames to the AP netdev via `netif_rx` (EAPOL always, other data only for an authorized station) |
| `sta_user_del` | 0 | 0 | 0 | the g0 id9 user_del on `.del_station` (not part of R2/R3) |
| `data_tx` | 0 | 0 | **1** | peer-aware `ndo_start_xmit` -> MSDU ring -> TXQ publish |
| `data_tx_peer` | 1 | 1 | 1 | require a station-table entry for unicast |
| `data_tx_protect` | 0 | 0 | 0 | Protected bit: 0 = authorized peers/group only, 1 = force set, 2 = force clear |
| `data_tx_timeout_ms` | 200 | 200 | 200 | bounded TX completion; on expiry the lane closes for the load |
| `rx_parse` | 0 | 2 | 2 | 2 = decode + deliver (g1 id13 mgmt -> cfg80211, data -> sta-ops netif_rx) |
| `mgmt_tx` | 0 | 1 | 1 | the corrected g0 id6 mgmt TX carrier (the auth/assoc responses) |
| `mgmt_rx` | 0 | 0 | 0 | legacy delivery path - **off, to avoid double delivery with `rx_parse=2`** |
| `mgmt_filter` | 0 | 1 | 1 | the `.update_mgmt_frame_registrations` -> g0 id1 key 0x02EA filter |
| `role_temp_write` | 0 | 1 | 1 | the H2 per-link role window (record 0x000B + beacon) |
| `set_mac_twice` | 0 | 1 | 1 | the doublemac second key-0x0000 set_mac post |
| `vap_add_body6` / `vap_wait_valid` | 0/0 | 0 | 0 | the D1 knobs - deliberately 0 on the H2 route |
| `wpa_keys` | 0 | 1 | 1 | the GTK/key ops (0x0078/0x0079/0x007A) |
| `allow_frames` | - | 64 | 64 | the frame budget (13 AP plan + ~7 filters + 2/sta + responses) |

## T3 - the merged symbols in the fire artifact [V]

    T hi5622_sta_ops_init / _add / _change / _del / _get / _dump
    T hi5622_sta_ops_rx_deliver / _status
    T hi5622_data_tx_init / _xmit / _status / _probe_store
    T hi5622_rx_parse_deliver
    T hi5622_dp_tx_data_post / hi5622_dp_tx_arm_store / hi5622_dp_rx_drain_store
    U netif_rx, cfg80211_rx_mgmt_ext, dma_alloc_attrs

(`nm` of the unstripped artifact; see [evidence/03-artifact-identity.txt](../evidence/03-artifact-identity.txt).)

## T4 - where the R2/R3 code lives in the current tree [V]

| concern | file | line (tree) |
| --- | --- | --- |
| `.add_station` op wiring | `hi5622_cfg80211_ops.c` | ~385-416 |
| the station lifecycle + RX delivery | `hi5622_sta_ops.c` | `hi5622_sta_ops_add` ~255; `hi5622_sta_ops_rx_deliver` 468 |
| the RX deliverability rule | `hi5622_sta_ops_logic.c` | `hsop_rx_deliverable` 513 |
| the g1 id13 parse + data hand-off | `hi5622_rx_parse.c` | 140-183 (deliver 168-175) |
| the dp completion-ring drain -> sta-ops | `hi5622_dp_txrx.c` | 1336 (drain), 1490-1492 (deliver) |
| the data TX builder/poster | `hi5622_data_tx.c` | xmit/build/post ~280-340; `hi5622_dp_tx_data_post` at `hi5622_dp_txrx.c:1734` |
| the dp chain attrs | `hi5622_dp.c` | `dp_probe`/`dp_setup`/`dp_txq_sync`(=/`h2d_txq_addr_sync`)/`dp_rx_arm`/`dp_rx_drain` (attrs ~900-950) |
| the sysfs status | `hi5622_cfg80211.c` | `cfg80211_status`, `data_tx_status`, `data_tx_probe` |

## T5 - the key source pins of the verified tree [V]

(from [evidence/00-source-pins.txt](../evidence/00-source-pins.txt); the h2role
delta gate is `hi5622_scan.c = ae689da1...a356`)

| file | sha256 |
| --- | --- |
| `hi5622_sta_ops.c` | `439456a51affb64b7226365746c06e8500ed25c92a13c2934a867b583c809bc8` |
| `hi5622_data_tx.c` | `2bc0aa826d29ec1815a86771016a74a9f90928df8d8318c51d40bdea6c44f8a1` |
| `hi5622_rx_parse.c` | `7a8aa9b6489c9a076c4f09c77e42aa489030b338de34acef61bab3a48c294df4` (the **pre-fix** channel gate - see REPORT sec 3.3) |
| `hi5622_cfg80211_ops.c` | `04a284f2c2e3a65cf627894bd2e4393eeaf443bbd0992c07e94d0678428e2645` |
| `hi5622_dp_txrx.c` | `76da6d4b3bd5ad6e165656bb9c9ade5a9ed6ef1df97a2dcf810bd0a2638b6d6e` |
| the staged unmerged channel fix (another lane, NOT in this tree) | `hi5622_rx_parse_logic.c` `30e9d482...` / `hi5622_rx_parse.c` `74548dd4...` (wifi-rx-payload2 working tree) |

## T6 - box-side paths, attributes, addresses

| item | value |
| --- | --- |
| module target | `/lib/modules/6.18.60/hi5622_wifi.ko` |
| firmware target | `/lib/firmware/hi_wifi/FIRMWARE.PD13R.bin` |
| device endpoint | `0000:00:00.0` (**only**; never endpoint `0001:00:00.0`) |
| boot ladder | `$D/prepare upload verify seed hcc_arm hcc_loop` then `$D/release` = `0x5A5A` |
| C2 | `$D/h2d_ctx_create` = **TYPE 1** (never 3), then `$D/h2d_txq_sync72` |
| AP start | `/root/apstart-guard.sh start [conf]` (wpad stop, wlan0 recreate, C2, one hostapd, ch6) |
| slot zero | `bar0write4 0x407D0AEC 0x00000000` (RAM; verify by read) |
| role byte (read-only check) | `bar0read4 0x4082CBF0` byte 1 must be 0x00; `bar0read4 0x40816408` = `0x00174BF0` |
| admission row readback (R2 precondition) | `bar0read4 0x4023F264` low half `0x000B`; `bar0read4 0x4023F268` = `0x68693501` |
| the dp chain | `$D/dp_probe` (cat) -> `dp_setup` -> `h2d_txq_addr_sync`(=`dp_txq_sync`) -> `dp_rx_arm` -> `dp_rx_drain` |
| the data TX self-test | `echo 1 > $D/data_tx_probe`; read `$D/data_tx_status` |
| the AP open fixture | `/etc/hi5622/hostapd-open-ax.conf` (the guard default): ssid `cudy-ap-test-he`, ch6, HE, open |
| the AP BSSID | `02:00:68:69:35:01` (the VAP identity; a different BSSID = the VAP-MAC post did not land) |
| the WPA2 fixture | `/etc/hi5622/hostapd-wpa2-r2r3.conf` (pushed from [fixtures/hostapd-wpa2.conf](../fixtures/hostapd-wpa2.conf); box-only throwaway PSK) |
| dnsmasq | `/usr/sbin/dnsmasq` (the image carries the package); run per [R3-DATA.md](R3-DATA.md) sec 4 |
| safety | page `0x86807FEF` / state 1 / mask 0; anything else -> power-cycle |

## T7 - the DHCP log contract (the R3 evidence) [V\*: assoc-ladder]

| line | half | means |
| --- | --- | --- |
| `DHCPDISCOVER(wlan0) <client MAC>` | RX | the client's broadcast data frame reached the host stack (PASS-R3-RX) |
| `DHCPOFFER(wlan0) 10.77.0.10 <client MAC>` | TX | the offer was built and (if the lease completes) flown |
| `DHCPREQUEST(wlan0) 10.77.0.10 <client MAC>` | RX | the client's request reached the host |
| `DHCPACK(wlan0) 10.77.0.10 <client MAC>` | TX | the lease completes (PASS-R3-TX) |
| `no address range available ... via wlan0` | - | dnsmasq started before `10.77.0.1/24` was on wlan0; restart in order |
| dnsmasq silent | - | no frame reached wlan0 (RX path/authorization) or the interface is down |

## T8 - the governing ledger entries (newest wins)

| entry | content that binds this lane |
| --- | --- |
| **2026-11-29 18:00** | the definitive final state: probe delivered, unicast auth never arrives; the record/beacon circularity -> R2/R3 are conditional on the auth gate |
| 2026-11-29 17:00 | the delivery gate = our own `rx_parse` channel check (`reason=bad-channel`); the fix was the rx-payload2 channel offset/check (still staged, not merged here) |
| 2026-11-29 16:30 | the H2 fire mechanics perfect, beacon absent (the record's role bits) |
| 2026-11-29 15:40 | H1: role byte 0 throughout -> record (0x09) + beacon coexist; the auth still timed out |
| 2026-11-27 10:30 (EV-278) | the dp-air `dp_tx_frame` POST-ONLY: host publishes, the MAC consumer does not advance `rptr` **[U]** |
