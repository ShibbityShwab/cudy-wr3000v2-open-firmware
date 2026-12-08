# A84 - netif_rx / netdev identity witness (rx-eth-wit row)

STATUS: host-only, witness only (no behavior/gate/default change); params 110; firmware untouched. Hard scoped edits (function-local read-modify-write, grep-verified before build).

## Changes
- struct hi5622_cfg80211: rx_eth_devname[16], rx_eth_ifindex, rx_eth_devtype, rx_eth_devflags, rx_eth_hhl, rx_eth_up, rx_eth_nrc_ok, rx_eth_nrc_drop, rx_eth_nrc_other, rx_eth_last_nrc, rx_eth_last_et, rx_eth_last_len.
- hi5622_sta_ops_rx_deliver_eth(): records dev->name/ifindex/type/flags/hard_header_len/netif_running once at delivery; captures nrc = netif_rx(skb) and counts NET_RX_SUCCESS/NET_RX_DROP/other; stores last_nrc/last_et/last_len. The return value and all branches are otherwise unchanged (witness only).
- hi5622_sta_ops_status(): the existing `sta-ops rx-eth-wit:` line is extended (same line) with ` dev=%s if=%d type=%u flags=0x%x hhl=%u up=%u nrc_ok=%u nrc_drop=%u nrc_other=%u last_nrc=%d last_et=0x%04x last_len=%u` after the ring words; all prior fields kept.

## Expected fire evidence (round347)
- nrc_drop>0 -> the kernel backlog dropped the delivered skb (raise backlog/softirq or check netif_rx context).
- nrc_ok>0 with last_et=0x0800 last_len~98 but Icmp InMsgs stays 0 -> the skb reaches netif_rx but the IP stack does not see it; dev=/if=/type=/flags=/hhl=/up= settles the AP netdev identity (e.g. type=ARPHRD_ETHER vs ARPHRD_IEEE80211, up=1, hhl=14, ifindex matching the AP iface).
- last_nrc=NET_RX_SUCCESS(=1) vs NET_RX_DROP(=0) vs other, plus the per-ethertype ring, localize the delivery vs stack boundary.

## Verification
- Two clean builds byte-identical, ALL GATES PASS, params=110; KAT_RC=0 (A68 19/19 incl. A84 guard); harness 55/55; patch 0065 forward/reverse identical + git apply --check OK.

## Pins
module 15e297df10f118e3b3bc54173f1887b8d27721b703f6c623de899769c06dac29 size 2162160 params 110
deploy 5cf9c552768146c0496fda669af6ec36b284f88eb8d0757f30c27db1e3fb0d6b size 657632
patch 0065 fee8b20476fa36cc4571d3b49f4cea1a4757cd115fe043c21c4696e145ddbbae 2644 B lines 89 hunks 5 files 2
KAT A68 tool sha 10efe2cf59e77a9efc0a73f3dd51bc17f5b3fd72f08db8aa556a162d956b9be0