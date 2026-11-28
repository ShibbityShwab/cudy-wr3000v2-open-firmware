# FUNCTION-MAP.md — the vendor MLME function map (addresses, sizes, roles)

Pinned module `rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko` (3,564,728 B,
sha256 `de78ec07…c5fd9521`). **All addresses are module section-relative** (ET_REL,
`sh_addr = 0`); Ghidra address = module address + 0x10000 for `.text`.
Full extracted table: `evidence/function-map.txt`; call edges: `evidence/callgraph.txt`.
`FUN_*` rows are **symbol-less statics** (called with a plain `bl`, no relocation) —
identified from their own vendor log tags (§1.2 of REPORT).

---

## 1. FSM core

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x968a4` | 472 | `hmac_fsm_init` | fills AP/STA op tables (`.bss`), installs all handlers |
| `0x966d8` | 460 | `hmac_fsm_change_state(vap, st)` | the only state writer; chan-follow on AP-UP; sends `0x0073` |
| `0x96a7c` | 236 | `hmac_fsm_call_func_ap(vap, type, arg)` | `AP_TABLE[state*5+type]` |
| `0x96b68` | 256 | `hmac_fsm_call_func_sta(vap, type, arg)` | `STA_TABLE[state*13+type]` |
| `0x966d0` | 8 | `hmac_fsm_null_fn` | `return 0` |
| `0x2a32c` | 72 | `mac_vap_state_change(vap, st)` | sets the state byte (`vap+0xfb6`) |
| `0x968a4`… | | AP table `@0x290da8` (Ghidra), STA table `@0x290df8` | see `FSM.md` / `evidence/fsm-tables.txt` |

## 2. AP-UP state handlers (the `hmac_ap_up_*` family)

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x4e790` | 10212 | **`hmac_ap_up_rx_mgmt(vap, netbuf)`** | the AP-UP mgmt dispatcher: subtype switch (auth/assoc/reassoc/deauth/disassoc/probe/action), blacklist, DFX log, host forward for probe/action |
| `0x4ce4c` | 124 | `hmac_ap_up_misc(vap, ev)` | misc/DFS event: `ev.subevent==2` → `hmac_dfs_ap_up_radar_handler` |
| `0x4cdd0` | 124 | `hmac_ap_wait_start_misc(vap, ev)` | same for state 3 (AP-WAIT-START) |
| `0x4bc60` | 3612 | `hmac_ap_up_update_sta_user(...)` | capability negotiation for the assoc: HT/VHT/HE/160M/NSS checks, writes user caps, calls `0x07D7`/`0x07D1`, QoS/UAPSD/SMPS/11n-TXBF updates, returns 802.11 status |
| `0xc9318` | 416 | `hmac_ap_up_update_multiap_cap` | MultiAP capability caching |
| `0x4cec8` | 244 | `hmac_ap_clean_bss(vap)` | down path: walks users, sends disassoc (reason 8), nl assoc-fail, starts disassoc timers |
| `0x4cc2c` | 420 | `hmac_mgmt_timeout_ap` | per-user mgmt timeout (auth/assoc timers, 60 s on add-station path) |

## 3. Auth path (AP)

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x4dc50` | ~2300 | **`FUN_0005dc50`** (module `0x4dc50`) | **auth-request handler** (unnamed static): RSSI gate, PMF/protected check, CAC gate, auth-alg dispatch (open/shared/FT/SAE/vendor), encap + TX, auth-node add |
| `0xa03dc` | 3460 | `hmac_encap_auth_rsp` | builds the auth response body (alg/seq specific) |
| `0x9ed90` | — | `hmac_encap_auth_rsp_seq1` | shared-key challenge (seq 1) |
| `0x9ee68` | — | `hmac_encap_auth_rsp_seq3` | shared-key result (seq 3) |
| `0x9fd7c` | — | `hmac_encap_auth_rsp_get_user_idx` | pick/create the user slot for the auth (may call `hmac_user_add`) |
| `0xa0204` | — | `hmac_encap_auth_rsp_get_user` | existing-user lookup for the auth |
| `0x4db14` | 316 | `hmac_ap_auth_chip_exist_user_proc(vap, netbuf, ok)` | adds the pre-association auth node when the auth succeeded |
| `0x4d504` | 972 | `hmac_ap_add_exist_user_auth_node(vap, mac, len, result)` | 20-B node alloc + list insert + capacity check |
| `0x4da00` | 276 | `hmac_ap_find_exist_user_auth_node` | MAC lookup (bounded list walk) |
| `0x4d8d0` | 304 | `hmac_ap_delete_exist_user_auth_node` | remove + free |
| `0x4d31c` | 456 | `hmac_exist_node_auth_timeout_ap` | node-expiry timer |
| `0xa44a4` | 604 | `hmac_ft_ap_up_rx_auth_req` | 802.11r FT auth request |
| `0x4b35c` | 120 | `hmac_mgmt_update_auth_mib` | auth MIB counters |
| `0x403ac` | 368 | `hmac_mgmt_reset_psm` | reset power-save state after the auth |

## 4. Assoc path (AP)

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x4e598` | 504 | `hmac_ap_assoc_check_chip_exist_user_proc(vap, mac, len, &user_idx)` | the admission gate: requires an auth node with result 1, then **`hmac_user_add`** + asoc_state 1 + `0x07D2` |
| `0x4d11c` | ~820 | **`FUN_0005d11c`** (module `0x4d11c`) | **`hmac_send_assoc_rsp`** (unnamed static): `hmac_mgmt_encap_asoc_rsp_ap` + TX + on-success asoc_state 3 / `0x07D3` / `0x07D2` |
| `0x9f148` | 2632 | `hmac_mgmt_encap_asoc_rsp_ap` | the assoc-response IE builder (40+ `mac_set_*_ie` setters: caps, AID, rates, HT/VHT/HE, WMM, MBO, RRM, MultiAP, 11r MLME, timeout/callback, BSS-color, 4-addr, 256-QAM, PFM, NAR gain) |
| `0x4ca7c` | 240 | `hmac_ap_save_user_assoc_req` | stores the raw assoc-request IEs on the user record |
| `0xa4700` | 164 | `hmac_ft_ap_up_rx_assoc_req` | 802.11r FT assoc |
| `0xaa4c8` | 728 | `hmac_start_sa_query` | PMF SA-Query on a rejected/tearing-down assoc |
| `0xaa48c` | 60 | `hmac_pmf_check_err_code` | PMF status |
| `0xaf27c` | 4 | `hmac_up_rx_bar` | BlockAckReq stub on this path |
| `0x4b1a0` | 444 | `hmac_handle_connect_rsp_ap` | `g0 id 5` host notification (association complete) |
| `0x4af80` | 544 | `hmac_handle_disconnect_rsp_ap` | teardown notification |
| `0x4cfcc` | — | **`FUN_0005cfcc`** (module `0x4cfcc`) | **`hmac_ap_rx_deauth_or_disassoc_filter`** (unnamed static): PMF/DA validation before `hmac_user_del` |
| `0xc6fdc` | 1756 | `hmac_multiap_handle_topo_change` | MultiAP topology events around every admission step |
| `0xb3330` | 932 | `hmac_blacklist_filter_process` | blacklist gate before the subtype dispatch |

## 5. Station record (the `hmac_user` object)

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x8eb34` | 1620 | `hmac_user_add(vap, mac, &user_idx)` | **creates the record** + guard checks + `g0 id 7` + post-proc |
| `0x8ddf0` | 144 | `hmac_add_user_init` | `hmac_user_alloc` + `mac_user_init` + PFM init |
| `0x8e878` | 700 | `hmac_add_user_post_proc` | list-link, counters, `hmac_user_init`, hslink notify, `hmac_user_sync_add` |
| `0x9e624` | — | `hmac_user_add_notify_alg` | `g0 id 8` (HT/VHT/HE handles) |
| `0xa5aa4` | 960 | `hmac_config_add_sta_node` | **WAL add-station** (private ioctl path): find/replace user, `hmac_user_add`, `0x07D2`, 60 s mgmt timer |
| `0x12d188` | 152 | `wal_config_add_sta_node` | WAL wrapper (`entry` log) |
| `0x1048f0` | 8 | `wal_cfg80211_add_station` | **`return 0` stub** (stock cfg80211 add_station!) |
| `0x8f2f4` | 648 | `hmac_config_add_user` | older WAL add-user path: `0x00B2` + `hmac_user_add_notify_alg` |
| `0x73668` | 172 | `hmac_config_set_mac_addr` | `0x0000` set_mac sender |
| `0x15b710`/`0x15bf84` | 352 | `hmac_config_add_vap_mac_addr` | VAP-MAC message chain |
| `0x15c6b8` | 676 | `hmac_config_add_vap_sync_all` | `0x0064` VAP create |

## 6. Per-user config senders (what the firmware learns about a station)

| addr | size | name | message |
| ---: | ---: | --- | --- |
| `0x63338` | 200 | `hmac_config_user_asoc_state_syn` | `0x07D2` (4 B) |
| `0x63580` | 264 | `hmac_config_user_info_syn` | `0x07D1` (16 B) |
| `0x634a4` | 220 | `hmac_config_user_rate_info_syn` | `0x07D5` (0x90 B) |
| `0x63400` | 164 | `hmac_config_user_cap_syn` | `0x07D7` (16 B) |
| `0x63688` | 312 | `hmac_config_user_mpdu_info_depth` | `0x07D3` (4 B) |
| `0x63938` | 192 | `hmac_init_user_security_port` | `0x07D4` (8 B) |
| `0x639f8` | 104 | `hmac_user_set_asoc_state` | `mac_user_set_asoc_state` + `0x07D2` |
| `0xa4200` | 68 | `hmac_init_security` | security bootstrap |
| `0x57238` | 388 | `hmac_config_send_event(vap,key,len,body)` | the `g0 id1` carrier |
| `0x6714c` | — | `FUN_0006714c` = `hmac_config_alloc_event` | header build + `hcc_msg_alloc(len+0x10)` |

## 7. AP start / state entry points

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x16d8c0` | 640 | `hmac_config_start_vap_ap` | AP start: `(vap,3)` → checks → `(vap,1)` |
| `0x16ce48` | 468 | `hmac_config_change_vap_state` | forced state → `(vap,1)` |
| `0x15decc` | 1924 | `hmac_config_down_vap` | down → `(vap,0)` |
| `0x15b7fc` | 184 | `hmac_config_start_vap_event` | `0x0065` (12 B) |
| `0x15b8b4` | 248 | `hmac_set_mode_event` | `0x0069` (4 B) |
| `0x76f64` | 344 | `hmac_chan_follow_reset_channel` | `0x0124` (4 B) on the AP-UP edge |
| `0x48214` | 340 | `hmac_start_bss_in_available_channel` | `(vap,1)` + `0x0065` + BSSID + SME stub |
| `0x48368` | 156 | `hmac_chan_start_bss` | `0x07E8` TX cali + `hmac_sta_sync_vap` + start |
| `0x1403b0` | 544 | `hmac_start_all_bss_of_band` | per-band start loop |
| `0x98d74` | 4 | `hmac_send_rsp_to_sme_ap` | **no-op stub** (cfg80211 start_ap response is not sent from here) |
| `0x46dac` | 280 | `hmac_chan_tx_cali_sync` | `0x07E8` |

## 8. Mgmt RX ingress

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x49fe0` | 488 | `hmac_rx_process_mgmt_event` | D2H `g1 0x0d` handler: prefix strip, VAP resolve, hsan report, notify, FSM call |
| `0x49c38` | 176 | `hmac_rx_event_pre_process` | event prefix → netbuf |
| `0xda86c` | 1224 | `hmac_rx_mgmt_hsan_rpt` | HSAN/DFX reporting |
| `0x49a38` | 512 | `hmac_rx_mgmt_frame_notify` | WEXT "Manage.<subtype>" event (observability) |
| `0x49f30` | 176 | `hmac_rx_process_mgmt_event_proc` | mode dispatch: AP → `call_func_ap(0)`, STA → `call_func_sta(0)` |
| `0x42464` | 808 | `hmac_send_mgmt_to_host` | `g0 id 9` to host userspace |
| `0x4278c` | 104 | `hmac_rx_mgmt_send_to_host` | action-frame forward |
| `0x40394` | 24 | `hmac_tx_mgmt_send_event` | mgmt TX (auth/assoc responses go on air here) |
| `0x49060` | 68 | `hmac_tx_mgmt_frame_notify_func` | TX notify hook |

## 9. EAPOL / data path (no MLME)

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x33094` | 116 | `mac_is_eapol_key_ptk(eapol)` | EAPOL-Key + pairwise-bit detector |
| `0x28750` | 132 | `hmac_is_eapol_key_ptk_4_4(skb)` | "this is message 4/4" detector (used on TX completion) |
| `0x29d90` | — | `hmac_tx_msdu_dscr_free` | TX completion: sets `bit_eapol_key_4_4_tx_succ` |
| `0x1638` | 408 | `hmac_user_add_key` | STA-mode PTK install gated by that bit; else `hdpp_config_send_event(vap,0x78,0x44)` |
| `0xa3910` | 1260 | `hmac_config_11i_add_key` | AP key install from `cfg80211 add_key` (WAL) |
| `0x23564` | 176 | `mac_get_data_type_from_8023` | ethertype → data_type (`1 = EAPOL`) |
| `0x119e8` | 740 | `hmac_rx_process_data_event` | RX data ring pop (D2H data is *not* an HCC event) |
| `0x10a68` (Ghidra `FUN_00020a68`) | — | `hmac_rx_complete_ring_proc` | MSDU ring → list |
| `0x111c0` (Ghidra `FUN_000211c0`) | — | data bridge (log tags `hmac_send_data_to_bridge`) | eth_type_trans, PN check, VIP classify, netif/bridge delivery; named 64-B wrapper at `0x1175c` |
| `0x13a28` | 364 | `hmac_rx_vip_frame_type_report` | EAPOL classification + VIP queue + notify hook |
| `0x13840` | 488 | `hmac_rx_vip_frame_log_print` | `[CON][RX_EAPOL]` / `[CON][RX_VIP_FRAME]` logs |
| `0x490a4` | 80 | `hmac_key_data_frame_notify_func` | calls the registered `oal_data_frame_notify_reg` callback |
| `0xf6ac` | 344 | `hmac_rx_filter_frame_encrypt` | encryption filter (EAPOL exempt) |
| `0xe428` | 460 | `hmac_rx_ucast_wlan_to_wlan_proc` | never forwards EAPOL STA→STA |

## 10. Teardown / firmware-initiated

| addr | size | name | role |
| ---: | ---: | --- | --- |
| `0x53788` | 484 | `hmac_mgmt_deauth_msg_process` | D2H `hdpp g2 0x1b`: host sends deauth |
| `0x413f8` | 456 | `hmac_del_user_msg_process` | D2H `hdpp g2 0x23`: firmware deletes a user (`hmac_user_del`) |
| `0x4a5bc` | — | `hmac_mgmt_send_disasoc_deauth_event` | D2H `g1 0x14/0x15` |
| `0x9d928` | — | `hmac_del_user_post_proc` | post-delete (state change to 4 for STA) |
| `0x18eb34`… | | (see `hmac_user_del` in `evidence/function-map.txt`) | record free |

---

`FUN_*` note for the FSM table dispatch: `hmac_fsm_call_func_ap`'s decompiled table
access is `(_LANCHOR0)[state*5+type]`; the tables are not in `.rodata` and are only
written by `hmac_fsm_init`, so **the table content is exactly what §1/FSM.md lists** — no
runtime data read is needed to reconstruct them.
