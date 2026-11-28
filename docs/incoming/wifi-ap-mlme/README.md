# README — wifi-ap-mlme: the clean-room AP MLME in the driver

**Lane:** `wifi-ap-mlme` (HOST-ONLY build lane; the Lead fires). 2026-11-28/29 (repo
ledger clock). No router contact, no network, no git; writes only under
`opensource/docs/incoming/wifi-ap-mlme/` and `/home/shibbityshwab/apmlme/`. No vendor
bytes in tracked text — addresses, message ids and derived values only.

**What this lane is**: the build the `wifi-vendor-mlme` decode asked for (`GAPS.md` §2):
the vendor answers the client's AP **auth and assoc inside its own driver** and only then
creates the station record; our clean-room driver had the transport but none of that, so a
client's auth was never answered. This lane implements that MLME — FSM, mgmt RX dispatch,
in-driver auth/assoc termination, station record, EAPOL-as-data — behind **one fail-closed
parameter `ap_mlme`** (default 0 = the base tree's behaviour).

## Documents

| file | contents |
| --- | --- |
| [REPORT.md](REPORT.md) | the answer, the design, the four implementation-critical findings (transport-lock queue, hostapd `device_ap_sme`, assoc IEs on `cfg80211_new_sta`, mgmt-filter bits), the vendor mapping, the limits and the next rungs |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the H0-H8 fire: deploy, the exact 66-param load line, the readbacks, the PASS, the failure signatures, rollback |
| [patches/0001-wifi-ap-mlme.patch](patches/0001-wifi-ap-mlme.patch) | the tracked source delta (10 files: 4 new + 6 modified) |
| [evidence/](evidence/) | machine evidence: clean-build log (60 CC, 0 warnings), KAT (111 checks), pins, `.text` hash, params diff, fire-line validation, source audit, reproduction |
| [tools/](tools/) | the lane tools: `apmlme_kat.c` + `run-kat.sh` (host KAT), `mk-patch.sh` (regenerate the patch), `pin.sh` (re-check the pins) |

## THE ANSWER (one paragraph)

The AP MLME is built and pinned: `ap_mlme=1` makes the driver decode the D2H `g1 id 0x0d`
management events (the same delivered frames the `rx_parse` lane decodes), run them
through the vendor's 4-state × 5-event AP FSM (state 1 = AP-UP), and answer the client's
**AUTH** (the exact 30-byte open-system response, `hmac_encap_auth_rsp` equivalent) and
**ASSOC** (assoc response with the AP's own beacon IE set — rates/HT/VHT/HE/WMM,
`hmac_mgmt_encap_asoc_rsp_ap` equivalent) in the driver, then post the station record
(`g0 id 7` user_add + `g0 id 1 key 0x07D2` asoc-state 1→3) and notify cfg80211
(`cfg80211_new_sta` with the assoc-request IEs) so hostapd runs the 4-way. EAPOL and data
stay on the existing `rx_parse=2` → sta-ops netif path to hostapd, and hostapd-authorizes
the peer through the relaxed `.change_station`. The wiphy advertises device AP SME only
when `ap_mlme=1`, which is what makes hostapd wait for `NEW_STATION` instead of trying to
run the AP SME itself. Default `ap_mlme=0` is byte-inert: no queue, no work, no frame, no
wiphy bit change.

## Pins

| item | value |
| --- | --- |
| fire module | `/home/shibbityshwab/apmlme/artifacts/hi5622_wifi.apmlme.ko` — **332,540 B**, sha256 `7bd9efa247c3e1078aca12a461ca18a5ecbc9b760c74dbc530b9d348a521aacb` |
| params | **88** = the 85-param wifi-state4 lineage + `ap_mlme` + `ap_mlme_user_cfg` + `ap_mlme_verbose` |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` ; depends `cfg80211` |
| .text | `87055ecf079d69a32379db1100ab69527345ea3fbe3a08d494a4e9b4cd79c676` (189,300 B) |
| patch | sha256 `a6e2e438a1843b096dd5e485b540c1a660b57b150b2bb24b5797525a0aaadd6a`, 10 files, 2,290 lines |
| base | `/home/shibbityshwab/state4/build/tree-state4` (the wifi-state4 85-param tree) |
| reproduction | fresh base + patch → clean build → strip: **identical slim bytes** (`7bd9efa2…`) |
| build | clean OpenWrt 6.18.60 tree, 60 CC, **0 warnings / 0 errors** |

## Fire line (the accepted H1 2.4 line + the new knobs)

`… beacon_static=1 … vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 rx_chan_check=0
state4_post_start=0 eapol_rx=1 data_tx=1 ap_mlme=1 ap_mlme_user_cfg=0 ap_mlme_verbose=1`
— the full 66-parameter line and every readback is in [FIRE-RECIPE.md](FIRE-RECIPE.md).
