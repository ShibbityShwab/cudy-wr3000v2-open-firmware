# decode log - vendor_graph.py fresh runs (2.5.24 hi5622v100_wifi.ko sha256 22fa789a...)

## parse
functions: 4243
insns: 365426
relocs: 63513

## callers of the VAP-add chain
## callers of hmac_config_add_vap_sync_all
  hmac_config_add_vap @ 0x15c0e8 (callsite 0x15c288)
## callers of hmac_config_add_vap_mac_addr
  hmac_config_add_vap_sync_all @ 0x15be44 (callsite 0x15bf30)
## callers of hmac_config_set_mac_addr
  wal_config_set_mac_addr @ 0x12bd54 (callsite 0x12bd78)
  hmac_config_add_vap_mac_addr @ 0x15b710 (callsite 0x15b834)
## callers of hmac_config_set_beacon
## callers of hmac_config_set_channel
  wal_config_set_channel @ 0x12aab0 (callsite 0x12ab14)
## callers of hmac_config_set_country

## callers of the cfg80211 start_ap emitters
## callers of wal_send_set_ssid_event
  wal_cfg80211_start_ap @ 0x10342c (callsite 0x1034e4)
  wal_ioctl_set_essid @ 0x11ad58 (callsite 0x11ae80)
  wal_ioctl_priv_set_essid @ 0x11cfa8 (callsite 0x11d090)
## callers of wal_cfg80211_set_auth_mode
  wal_cfg80211_start_ap @ 0x10342c (callsite 0x10350c)
  wal_cfg2io_set_beacon @ 0x106e9c (callsite 0x106f3c)
## callers of wal_start_vap
  wal_cfg80211_start_ap_write_msg @ 0x103340 (callsite 0x10339c)
## callers of wal_send_cfg_event
  hwifi_config_init_ini_country @ 0x1558 (callsite 0x1638)
  hwifi_config_init_ini_country @ 0x1558 (callsite 0x1b2c)
  wal_hipriv_iot_enhance_mode @ 0x1f10 (callsite 0x2174)
  wal_vap_start_xmit @ 0xff9bc (callsite 0xffcf8)
  wal_cfg80211_del_vap @ 0xffef4 (callsite 0xfff70)
  wal_cfg80211_add_key @ 0x1007f4 (callsite 0x1009a8)
  wal_cfg80211_get_key @ 0x100b44 (callsite 0x100c74)
  wal_cfg80211_remove_key @ 0x100d98 (callsite 0x100ec4)
  wal_cfg80211_set_default_key @ 0x100ffc (callsite 0x1010e0)
  wal_cfg80211_set_default_mgmt_key @ 0x101198 (callsite 0x101270)
  wal_cfg80211_set_auth_mode @ 0x10137c (callsite 0x1013c0)
  wal_cfg80211_change_beacon @ 0x1018a4 (callsite 0x101990)
  wal_cfg80211_stop_ap @ 0x101ba4 (callsite 0x101c40)
  wal_cfg80211_get_station @ 0x102504 (callsite 0x102690)
  wal_cfg80211_chan_dfs_check_resume @ 0x102b44 (callsite 0x102f38)
  wal_cfg80211_start_ap_write_msg @ 0x103340 (callsite 0x10338c)
  wal_cfg80211_set_pmksa @ 0x10396c (callsite 0x103a3c)
  wal_cfg80211_set_pmksa @ 0x10396c (callsite 0x103bb0)
  wal_cfg80211_del_pmksa @ 0x103c28 (callsite 0x103cf8)
  wal_cfg80211_flush_pmksa @ 0x103e08 (callsite 0x103e74)
  wal_cfg80211_get_channel @ 0x104028 (callsite 0x1043d4)
  wal_cfg80211_set_power_mgmt @ 0x104ea4 (callsite 0x104fa0)
  wal_cfg80211_set_blacklist_mode @ 0x106318 (callsite 0x10637c)
  wal_cfg80211_blacklist_add @ 0x1063d8 (callsite 0x106450)
  wal_cfg80211_blacklist_clr @ 0x1064e0 (callsite 0x10653c)
  wal_cfg2io_set_beacon @ 0x106e9c (callsite 0x107138)
  wal_ioctl_set_mgmt_frame_cap_info @ 0x107980 (callsite 0x1079f4)
  wal_ioctl_set_mgmt_frame_cap_info @ 0x107980 (callsite 0x107b00)
  wal_ioctl_set_mgmt_frame_cap_info @ 0x107980 (callsite 0x107c20)
  wal_cfg_a4_sta_del @ 0x107ca8 (callsite 0x107d2c)
  wal_cfg_a4_neigh_del @ 0x107ddc (callsite 0x107e6c)
  wal_hipriv_rssi_limit @ 0x107f1c (callsite 0x108018)
  wal_ioctl_get_reg_domain @ 0x1083f8 (callsite 0x108454)
  wal_hipriv_set_txpower @ 0x1086b8 (callsite 0x108784)
  wal_hipriv_set_txpower @ 0x1086b8 (callsite 0x108918)
  wal_ioctl_disassoc_sta @ 0x108c78 (callsite 0x108e00)
  wal_hipriv_set_mode @ 0x109a24 (callsite 0x109b8c)
  wal_ioctl_sync_get_no_rsp @ 0x10afac (callsite 0x10b024)
  wal_hipriv_set_mcsax @ 0x10c994 (callsite 0x10ce3c)
  wal_io2cfg_get_chan_info @ 0x10d6c4 (callsite 0x10d718)
  wal_io2cfg_get_chan_info @ 0x10d6c4 (callsite 0x10d7e4)
  wal_ioctl_get_param_char @ 0x10db18 (callsite 0x10dc34)
  wal_ioctl_get_param_char @ 0x10db18 (callsite 0x10e0bc)
  wal_ioctl_start_fbt_scan @ 0x10f0d8 (callsite 0x10f1a8)
  wal_ioctl_get_sta_11k_ability @ 0x10f27c (callsite 0x10f2e4)
  wal_ioctl_set_sta_bcn_request @ 0x10f3e0 (callsite 0x10f450)
  wal_ioctl_set_stay_time @ 0x10f574 (callsite 0x10f5e4)
  wal_ioctl_set_white_lst_ssidhiden @ 0x10f8c0 (callsite 0x10f944)
  wal_ioctl_process_vendor_req_cmd @ 0x1112f0 (callsite 0x111594)
  wal_ioctl_process_vendor_req_cmd @ 0x1112f0 (callsite 0x1116bc)
  wal_ioctl_process_vendor_req_cmd @ 0x1112f0 (callsite 0x111a78)
  wal_ioctl_pm @ 0x1123dc (callsite 0x112470)
  wal_ioctl_set_access_event @ 0x1124b0 (callsite 0x112538)
  wal_ioctl_set_wps_status @ 0x112594 (callsite 0x11261c)
  wal_hipriv_set_beacon_ext_ie @ 0x112678 (callsite 0x112884)
  wal_ioctl_get_fast_aging @ 0x11305c (callsite 0x11312c)
  wal_hipriv_get_beacon_rate @ 0x1133b0 (callsite 0x113490)
  wal_ioctl_get_eqmode @ 0x113760 (callsite 0x1137cc)
  wal_ioctl_get_dieid @ 0x1138e0 (callsite 0x113994)
  wal_ioctl_get_chipid @ 0x113b88 (callsite 0x113bf4)
  wal_ioctl_get_param_char_process @ 0x113d0c (callsite 0x113f34)
  wal_hipriv_green_ap @ 0x114268 (callsite 0x114300)
  wal_hipriv_multiap_tool @ 0x1148f8 (callsite 0x1149a8)
  wal_hipriv_multiap_sr_enable @ 0x114a38 (callsite 0x114ae8)
  wal_ioctl_set_ns_cfg @ 0x114d14 (callsite 0x114db0)
  wal_start_vap @ 0x114e10 (callsite 0x114e68)
  wal_kick_sta @ 0x114f50 (callsite 0x114fe0)
  wal_hipriv_set_freq @ 0x11543c (callsite 0x115580)
  oal_net_device_change_mtu @ 0x115714 (callsite 0x11576c)
  oal_net_device_change_mtu @ 0x115714 (callsite 0x11587c)
  wal_netdev_open_ext @ 0x115a08 (callsite 0x115aac)
  wal_netdev_open_ext @ 0x115a08 (callsite 0x115c3c)
  wal_netdev_open_ext @ 0x115a08 (callsite 0x115e40)
  wal_netdev_set_mac_addr @ 0x116094 (callsite 0x1165a8)
  wal_netdev_set_mac_addr @ 0x116094 (callsite 0x116c94)
  hmac_encap_down_vap_msg @ 0x116ed0 (callsite 0x116f00)
  wal_ioctl_set_vendor_ie @ 0x11820c (callsite 0x118298)
  wal_ioctl_set_mlme @ 0x118368 (callsite 0x11843c)
  wal_ioctl_add_sta_node @ 0x11853c (callsite 0x1185d8)
  wal_ioctl_set_priv_scan_param_check @ 0x1186a4 (callsite 0x118958)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x119aec)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x119cc0)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x119dcc)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x119f90)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x11a284)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x11a3e8)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x11a894)
  wal_net_device_ioctl @ 0x1195b4 (callsite 0x11ac4c)
  wal_ioctl_get_essid @ 0x11af5c (callsite 0x11afa8)
  wal_ioctl_get_bss_type @ 0x11b08c (callsite 0x11b0d0)
  wal_ioctl_get_freq @ 0x11b15c (callsite 0x11b1a0)
  wal_ioctl_get_param_no_wait @ 0x11b56c (callsite 0x11b5c8)
  wal_set_ap_max_user @ 0x11bd10 (callsite 0x11bd94)
  wal_config_mac_filter @ 0x11be60 (callsite 0x11c050)
  wal_ioctl_set_param @ 0x11c944 (callsite 0x11ca24)
  wal_ioctl_set_wme_params @ 0x11ce10 (callsite 0x11cf20)
  wal_ioctl_get_stru_param @ 0x11d220 (callsite 0x11d2a0)
  wal_ioctl_get_stru_param @ 0x11d220 (callsite 0x11d39c)
  wal_ioctl_getcountry @ 0x11d780 (callsite 0x11d7f4)
  wal_ioctl_set_param_char @ 0x11d8c0 (callsite 0x11dadc)
  wal_ioctl_set_freq @ 0x11dce4 (callsite 0x11dda0)
  wal_ioctl_set_txpower @ 0x11de74 (callsite 0x11df54)
  wal_ioctl_set_wme_mu_edca_params @ 0x11e050 (callsite 0x11e138)
  wal_ioctl_priv_get_essid @ 0x11e200 (callsite 0x11e24c)
  wal_ioctl_get_assoc_list @ 0x11e330 (callsite 0x11e3ac)
  wal_ioctl_priv_get_mode @ 0x11e548 (callsite 0x11e594)
  wal_ioctl_set_hwaddr @ 0x11e658 (callsite 0x11e8d4)
  wal_ioctl_setmac @ 0x11ea64 (callsite 0x11eb70)
  wal_ioctl_priv_set_mode @ 0x11ff84 (callsite 0x120168)
  wal_ioctl_set_char_message_handle @ 0x120854 (callsite 0x120914)
  wal_ioctl_config_block_sta_ns @ 0x120fa4 (callsite 0x121030)
  wal_ioctl_get_wse_sw @ 0x121b50 (callsite 0x121bb4)
  wal_ioctl_get_wse_sw @ 0x121b50 (callsite 0x121d04)
  hwifi_config_send_tx_power @ 0x1221bc (callsite 0x122234)
  hwifi_config_send_tx_power_limit @ 0x1222c4 (callsite 0x122340)
  wal_regdomain_update @ 0x1226f0 (callsite 0x12290c)
  wal_regdomain_update_for_dfs @ 0x122b14 (callsite 0x122c00)
  wal_main_init @ 0x12386c (callsite 0x123a74)
  wal_send_scan_abort_msg @ 0x124ba4 (callsite 0x124c0c)
  wal_cfg80211_start_req @ 0x127a84 (callsite 0x127b04)
  wal_cfg80211_start_req @ 0x127a84 (callsite 0x127b4c)
  wal_send_set_ssid_event @ 0x1280ac (callsite 0x128118)
  wal_tx_mgmt_proc @ 0x1281a0 (callsite 0x12828c)
  wal_pcie1_link_down_work @ 0x128f18 (callsite 0x128ff8)
  wal_pcie1_link_down_work @ 0x128f18 (callsite 0x129104)
  wal_atcmsrv_ioctl_get_rx_pckg @ 0x12a0c0 (callsite 0x12a174)
  wal_atcmsrv_ioctl_set_hw_addr @ 0x12a3ec (callsite 0x12a45c)
  wal_hipriv_dfs_radartool @ 0x12f99c (callsite 0x12fa48)
  wal_hipriv_wds_vap_mode @ 0x12fb44 (callsite 0x12fbf0)
  wal_hipriv_wds_vap_show @ 0x12fd10 (callsite 0x12fd5c)
  wal_hipriv_wds_sta_add @ 0x12fde0 (callsite 0x13009c)
  wal_hipriv_wds_node_add @ 0x130114 (callsite 0x13026c)
  wal_hipriv_wds_sta_del @ 0x13035c (callsite 0x130478)
  wal_hipriv_wds_sta_age @ 0x130554 (callsite 0x1305ec)
  wal_hipriv_fast_aging_cfg @ 0x130698 (callsite 0x13082c)
  wal_hipriv_set_beacon_rate @ 0x1309a0 (callsite 0x130aa8)
  wal_hipriv_trc_cfg @ 0x130e14 (callsite 0x130f3c)
  wal_hipriv_car_cfg @ 0x131008 (callsite 0x1311c4)
  wal_hipriv_twt_enable @ 0x131634 (callsite 0x131710)
  wal_hipriv_mbo_enable @ 0x131840 (callsite 0x131900)
  wal_hipriv_set_mbo_switch @ 0x1319e0 (callsite 0x131b34)
  wal_hipriv_set_gas_comback_delay @ 0x131c50 (callsite 0x131d64)
  wal_hipriv_set_start_log @ 0x131df4 (callsite 0x131ec8)
  wal_hipriv_blacklist_add @ 0x131f7c (callsite 0x1320bc)
  wal_hipriv_blacklist_del @ 0x13219c (callsite 0x1322dc)
  wal_hipriv_get_blacklist_mode @ 0x132404 (callsite 0x132478)
  wal_hipriv_blacklist_clr @ 0x132568 (callsite 0x1325d4)
  wal_hipriv_set_blacklist_aging @ 0x1326a8 (callsite 0x132828)
  wal_hipriv_dhcp_req_disable_switch @ 0x132a94 (callsite 0x132b60)
  wal_hipriv_m2u_tid_set @ 0x132c14 (callsite 0x132cac)
  wal_hipriv_m2u_snoop_on @ 0x132d60 (callsite 0x132e40)
  wal_hipriv_m2u_add_deny_table @ 0x132f1c (callsite 0x132fdc)
  wal_hipriv_m2u_del_deny_table @ 0x13306c (callsite 0x13312c)
  wal_hipriv_m2u_cfg_deny_table @ 0x1331bc (callsite 0x13329c)
  wal_hipriv_m2u_show_snoop_table @ 0x133378 (callsite 0x133410)
  wal_hipriv_m2u_show_snoop_deny_table @ 0x1334c4 (callsite 0x133560)
  wal_hipriv_igmp_packet_xmit @ 0x133614 (callsite 0x133930)
  wal_hipriv_bsd @ 0x133a64 (callsite 0x133b10)
  wal_hipriv_set_isolation_type @ 0x133c54 (callsite 0x133d64)
  wal_hipriv_m2u_frequency_on @ 0x133f14 (callsite 0x133fb0)
  wal_hipriv_m2u_adaptive_on @ 0x134064 (callsite 0x134190)
  wal_hipriv_set_oma @ 0x134294 (callsite 0x1343f4)
  wal_hipriv_proxysta_switch @ 0x1344d8 (callsite 0x13458c)
  wal_hipriv_set_dev_hiex_acc_enable @ 0x134920 (callsite 0x134a94)
  wal_hipriv_add_bcn_country_ie @ 0x134b98 (callsite 0x134ce4)
  wal_hipriv_11k_set_neighbor @ 0x134f20 (callsite 0x1351fc)
  wal_hipriv_send_radio_meas_req @ 0x135420 (callsite 0x135580)
  wal_hipriv_set_11k_switch @ 0x135c6c (callsite 0x135d0c)
  wal_hipriv_query_stat_info @ 0x135dc0 (callsite 0x135e60)
  wal_hipriv_enable_11k_stat @ 0x135f18 (callsite 0x135fbc)
  wal_hipriv_11v_tx_request @ 0x136070 (callsite 0x136328)
  wal_hipriv_11v_set_request_info @ 0x136478 (callsite 0x136628)
  wal_hipriv_11v_set_neighbor @ 0x136704 (callsite 0x136974)
  wal_hipriv_11v_cfg_wl_mgmt @ 0x136abc (callsite 0x136b5c)
  wal_hipriv_11v_cfg_bsst @ 0x136c38 (callsite 0x136cd8)
  wal_hipriv_11v_tx_query @ 0x136db4 (callsite 0x136f70)
  wal_hipriv_get_unassoc_sta_rssi @ 0x1370a4 (callsite 0x137330)
  wal_hipriv_speedtest_opt @ 0x137464 (callsite 0x1375cc)
  wal_hipriv_get_rx_traffic_sleep @ 0x141bbc (callsite 0x141bf4)
  wal_hipriv_neighb_ap_scan @ 0x141c50 (callsite 0x141ca4)
  wal_hipriv_get_tx_data_cnt @ 0x141e5c (callsite 0x141e9c)
  wal_hipriv_get_probe_rsp_cnt @ 0x141f4c (callsite 0x141f8c)
  wal_hipriv_2040_coext_info @ 0x14203c (callsite 0x1420d0)
  wal_sta_info_proc_open @ 0x14231c (callsite 0x1423f4)
  wal_hipriv_del_vap @ 0x14247c (callsite 0x1425c0)
  wal_hipriv_rx_fcs_info @ 0x142b94 (callsite 0x142c74)
  wal_hipriv_ampdu_tx_on @ 0x142e70 (callsite 0x142f24)
  wal_hipriv_set_rx_resp_wait_time @ 0x143040 (callsite 0x1431f4)
  wal_hipriv_set_rx_traffic_sleep @ 0x14331c (callsite 0x143414)
  wal_hipriv_set_multiuser_balance @ 0x1434f0 (callsite 0x143594)
  wal_hipriv_txmsdu_fifo @ 0x143648 (callsite 0x143788)
  wal_hipriv_enable_pmf @ 0x143830 (callsite 0x143918)
  wal_hipriv_amsdu_start @ 0x143958 (callsite 0x143ad4)
  wal_hipriv_hide_ssid @ 0x143bb8 (callsite 0x143c48)
  wal_hipriv_set_bfer_support @ 0x143cd4 (callsite 0x143d8c)
  wal_hipriv_set_bfee_support @ 0x143e78 (callsite 0x143f3c)
  wal_hipriv_authrsp_timeout @ 0x144050 (callsite 0x144104)
  wal_hipriv_amsdu_tx_on @ 0x1441bc (callsite 0x144250)
  wal_hipriv_kick_user @ 0x1442dc (callsite 0x14446c)
  wal_hipriv_beacon_chain_switch @ 0x144540 (callsite 0x14462c)
  wal_hipriv_ext_twt_ie_switch @ 0x1446e8 (callsite 0x1447b0)
  wal_hipriv_enable_2040bss @ 0x14483c (callsite 0x14491c)
  wal_hipriv_custom_test @ 0x1449a0 (callsite 0x144b04)
  wal_hipriv_set_ap_user_aging_time @ 0x144b58 (callsite 0x144be0)
  wal_hipriv_set_chip_max_user @ 0x144c6c (callsite 0x144d38)
  wal_hipriv_add_country_switch @ 0x144e1c (callsite 0x144eb0)
  wal_hipriv_set_2040_coext_support @ 0x144f64 (callsite 0x145024)
  wal_hipriv_del_user @ 0x1450b0 (callsite 0x1451bc)
  wal_hipriv_add_user @ 0x145288 (callsite 0x1454b8)
  wal_hipriv_set_regdomain_pwr @ 0x14557c (callsite 0x14561c)
  wal_hipriv_send_cfg_without_data @ 0x1459c0 (callsite 0x145a18)
  wal_hipriv_send_cfg_uint32_data @ 0x145a74 (callsite 0x145b34)
  wal_ioctl_sync_get_with_param @ 0x145be4 (callsite 0x145c68)
  wal_vap_info_seq_show_sec @ 0x146dfc (callsite 0x146eb8)
  wal_hilink_ioctl_get_channel_usage @ 0x147188 (callsite 0x147250)
  wal_hipriv_add_vap @ 0x147554 (callsite 0x1479f8)
  wal_hipriv_add_vap @ 0x147554 (callsite 0x147af8)
  wal_hipriv_alg_cfg @ 0x1481f4 (callsite 0x1482d4)
  wal_hipriv_set_edca_param @ 0x148438 (callsite 0x148594)
  wal_hipriv_get_edca_param @ 0x1486bc (callsite 0x148768)
  wal_hipriv_set_txop_limit @ 0x14884c (callsite 0x148940)
  wal_hipriv_get_txop_limit @ 0x148a4c (callsite 0x148af8)
## callers of wal_alloc_cfg_event
  wal_netdev_set_mac_addr @ 0x116094 (callsite 0x116158)
  wal_send_cfg_event @ 0x126c98 (callsite 0x126d24)
  wal_wlan_cfg_module_process_entry @ 0x1276b8 (callsite 0x127858)

## key instructions: vendor add_vap_sync_all (create 0x0064 -> mac 0x0000 -> hmac_vap_sync_add)
## hmac_config_add_vap_sync_all @0x0015be44 section .text
  15be44 push     {r4, r5, r6, r7, r8, r9, sl, lr}
  15be48 mov      r6, r3
  15be4c mov      r3, #0
  15be50 sub      sp, sp, #24
  15be54 strb     r3, [r6]
  15be58 ldrb     r4, [r0, #2]
  15be5c ldrb     r7, [r2, #4]
  15be60 cmp      r4, r3
  15be64 bne      15bfcc <hmac_config_add_vap_sync_all+0x188>
  15be68 mov      r0, r4
  15be6c mov      r5, r2
  15be70 mov      r9, r1
  15be74 bl       304d8 <mac_res_get_mac_chip>   ; -> mac_res_get_mac_chip
  15be78 movw     ip, #0
  15be7c movt     ip, #0
  15be80 cmp      r0, #0
  15be84 cmpne    ip, #0
  15be88 moveq    r0, #1
  15be8c movne    r0, #0
  15be90 beq      15bff8 <hmac_config_add_vap_sync_all+0x1b4>
  15be94 cmp      r7, #18
  15be98 bhi      15c04c <hmac_config_add_vap_sync_all+0x208>
  15be9c add      r3, r7, #344	; 0x158
  15bea0 add      r3, r3, #2
  15bea4 ldr      r8, [ip, r3, lsl #2]
  15bea8 cmp      r8, #0
  15beac beq      15c01c <hmac_config_add_vap_sync_all+0x1d8>
  15beb0 mov      r2, r9
  15beb4 add      r9, r8, #4000	; 0xfa0
  15beb8 add      r9, r9, #8
  15bebc mov      r3, r5
  15bec0 mov      r0, r9
  15bec4 mov      r1, #100	; 0x64
  15bec8 ldrb     sl, [r8, #4008]	; 0xfa8
  15becc bl       5717c <hmac_config_send_event>   ; -> hmac_config_send_event
  15bed0 subs     r4, r0, #0
  15bed4 bne      15c070 <hmac_config_add_vap_sync_all+0x22c>
  15bed8 ldrb     r3, [r8, #3951]	; 0xf6f
  15bedc cmp      r3, #1
  15bee0 beq      15bf58 <hmac_config_add_vap_sync_all+0x114>
  15bee4 ldrb     r3, [r8, #4009]	; 0xfa9
  15bee8 movw     r2, #1490	; 0x5d2
  15beec str      r3, [sp, #16]
  15bef0 movw     r3, #3976	; 0xf88
  15bef4 mov      r0, r7
  15bef8 movw     r1, #0
  15befc movt     r1, #0
  15bf00 ldrh     r3, [r8, r3]
  15bf04 str      r3, [sp, #12]
  15bf08 ldrb     r3, [r5, #5]
  15bf0c str      r3, [sp, #8]
  15bf10 ldrb     r3, [r5]
  15bf14 str      r3, [sp, #4]
  15bf18 movw     r3, #827	; 0x33b
  15bf1c str      r1, [sp]
  15bf20 mov      r1, #117	; 0x75
  15bf24 bl       0 <oam_warning_log4>
  15bf28 mov      r1, r5
  15bf2c mov      r0, r8

## vendor start_ap order (wal_cfg80211_start_ap @0x10342c)
  103484 bl       102c7c <wal_cfg80211_chan_dfs_check_resume+0x138>
  1034ac bl       0 <memset_s>
  1034c8 bl       0 <memcpy_s>
  1034e4 bl       1280ac <wal_send_set_ssid_event>   ; -> wal_send_set_ssid_event
  10350c bl       10137c <wal_cfg80211_set_auth_mode>   ; -> wal_cfg80211_set_auth_mode
  103528 bl       0 <memset_s>
  10353c movw     r2, #0
  10356c movw     r3, #437	; 0x1b5
  103574 movw     r2, #1270	; 0x4f6
  103578 bl       0 <oam_warning_log3>
  103588 bl       10156c <wal_cfg80211_fill_beacon_param>   ; -> wal_cfg80211_fill_beacon_param
  1035a8 movw     r3, #295	; 0x127
  1035b8 bl       103340 <wal_cfg80211_start_ap_write_msg>   ; -> wal_cfg80211_start_ap_write_msg
  1035e4 movw     r2, #0
  1035f4 movw     r3, #503	; 0x1f7

NOTE: the channel-config WAL cmd 0x0124 is sent from the unnamed helper at 0x102c7c (called at 0x103484, FIRST):
  102f04  mov  r2, #292        ; 0x0124 = the WAL channel command
  102f08  mov  r3, #4          ; body_len 4
  102f14  strh r2, [sp, #44]  ; staged {cmd 0x0124, len 4, body}
  102f48  strh r3, [sp, #46]
  102f38  bl   wal_send_cfg_event

## the vendor add-vap chain (hmac_config_add_vap_sync_all)
  15be4c mov      r3, #0
  15be54 strb     r3, [r6]
  15be58 ldrb     r4, [r0, #2]
  15be5c ldrb     r7, [r2, #4]
  15be74 bl       304d8 <mac_res_get_mac_chip>   ; -> mac_res_get_mac_chip
  15be78 movw     ip, #0
  15be7c movt     ip, #0
  15be88 moveq    r0, #1
  15be8c movne    r0, #0
  15bec4 mov      r1, #100	; 0x64
  15bec8 ldrb     sl, [r8, #4008]	; 0xfa8
  15becc bl       5717c <hmac_config_send_event>   ; -> hmac_config_send_event
  15bed8 ldrb     r3, [r8, #3951]	; 0xf6f
  15bee4 ldrb     r3, [r8, #4009]	; 0xfa9
  15bee8 movw     r2, #1490	; 0x5d2
  15bef0 movw     r3, #3976	; 0xf88
  15bef8 movw     r1, #0
  15befc movt     r1, #0
  15bf08 ldrb     r3, [r5, #5]
  15bf10 ldrb     r3, [r5]
  15bf18 movw     r3, #827	; 0x33b
  15bf20 mov      r1, #117	; 0x75
  15bf24 bl       0 <oam_warning_log4>
  15bf30 bl       15b710 <hmac_config_add_vap_mac_addr>   ; -> hmac_config_add_vap_mac_addr
  15bf38 bl       92e4c <hmac_vap_sync_add>   ; -> hmac_vap_sync_add
  15bf40 moveq    r3, #1
  15bf44 strbeq   r3, [r6]
  15bf60 mov      r2, #8
  15bf64 bl       755a4 <hmac_config_set_max_user>   ; -> hmac_config_set_max_user
  15bf6c ldrb     r2, [r5]
  15bf78 bl       30988 <mac_band_del_vap>   ; -> mac_band_del_vap
  15bf7c ldrb     r3, [r5]
  15bf80 movw     r0, #1490	; 0x5d2
  15bf8c movweq   r2, #906	; 0x38a
  15bf98 movw     r1, #841	; 0x349
  15bfa0 mov      r3, #1
  15bfa4 bl       0 <oal_mem_free>
  15bfa8 ldrb     r0, [r8, #4010]	; 0xfaa
  15bfb0 bl       95958 <hmac_res_free_mac_vap>   ; -> hmac_res_free_mac_vap
  15bfbc mov      r2, #0
