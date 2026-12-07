# A66 - data-plane validation: mirror-all TX + RX eth whitelist + traffic witnesses

STATUS: host-only, not fired. Both extensions ride the existing experiment gates (data_tx_notify_mode==2 && mgmt_ctl_parity==0); params 109, no new param, no firmware write; protected frames untouched; default ntm=1/ctl!=0 byte-identical.

## 1. A) TX: class-5 direct mirror of ALL unprotected data
In hi5622_data_tx.c hdtx_send, after hdtx_build_data_mpdu succeeds, the mirror gate changed from `is_eapol && !protect && (msg1||msg3)` to **`ntm==2 && !mgmt_ctl_parity && !dec.protect && !pending && mpdu_len <= buf`** - every unprotected data frame (EAPOL msg1/msg3 AND ordinary data such as ping replies/ARP) is mirrored through the proven class-5 path with the SAME MPDU bytes (himg_build_hcc_mgmt_tx_data -> hi5622_frame_post 'data_eapol_direct'). The original data-path post is unchanged; the 4-entry/40 ms FNV dedup and one-pending-at-a-time behaviour are kept; **protected frames are never mirrored** (no key-material path).
Mirror counters: mirrored_non_eapol (MPDU LLC ethertype at +30/+31 != 0x888E), last ethertype, last length, last destination.

## 2. B) RX: eth lane whitelist for ordinary data
In hi5622_dp_txrx.c the DP RX eth branch now routes ethertypes **0x888E (EAPOL), 0x0800 (IPv4), 0x0806 (ARP), 0x86DD (IPv6)** to hi5622_sta_ops_rx_deliver_eth; the classifier keeps EAPOL pre-auth (kind 1) and non-EAPOL authorized-only (kind 2). Every other payload keeps the old 802.11 escalation/delivery byte-for-byte.

## 3. Witness rows
- `tx-witness direct-eapol: state=... mirrored=N non_eapol=M last_len=... last_et=0x.... last_dst=<STA> reason=...` (critical block);
- `sta-ops wire: ... rx frames=... eapol=... delivered=... dropped=... bad=... data_eth=M last_et=0x.... last_len=...; ...`
- plus the DP counters rx_data_eth/rx_last_et/rx_last_len (read-only).

## 4. Expected next-fire evidence (round331 acceptance)
- `tx-witness direct-eapol: mirrored>=... non_eapol>=1 last_et=0x0800/0x0806` (AP->client ping/ARP radiated through the class-5 mirror);
- `sta-ops wire: ... data_eth>=1 last_et=0x0800/0x0806 (or 0x86dd)` (client->AP data delivered to the AP netdev);
- package traffic step: `ping <client>` replies and/or DHCP exchange visible in the client/AP logs; PASS = ping succeeds (or DHCP lease obtained) while A66 counters are non-zero.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module f1d1e60aeb0bb0ddd07163dc9af8b01bc0e070812c977dc0821d8af08c234f65 (2,112,496 B); strip-debug deploy 9724e6c58119a295ad61d7596ea68199289ff88eeddc3fc7722febc1a3f29715 (647,444 B).
- KATs 116/116 .. A65 10/10 + new A66 16/16 (mirror-all gate, dedup retained, RX whitelist, classifier IPv4/ARP/IPv6 authorized/unauthorized, counters/rows, no writes); host harness 55/55; A55c guard PASS.
- Patch 0052: 7,290 B, 188 lines, 12 hunks, 5 files; forward/reverse identical; git apply --check OK.

## 6. Fire plan (round331-a66)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0, EAPOL_RX=1, AP_MLME=1. One attended cold boot; after PASS-FULL add the package data step (ping client<->AP, DHCP) and read the two new counters. Risks: only unprotected frames are mirrored (WPA2 data after key install is protected via the normal data path - not mirrored); the mirror uses the data-path MPDU bytes (seq/addresses unchanged); non-QoS ethertype offset assumption (mirror counters informational only); RX delivery still requires an authorized station (hostapd .change_station).
