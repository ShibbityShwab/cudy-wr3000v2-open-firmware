# A61 - DP RX EAPOL Ethernet-MSU delivery + early bounded RX drain (route to PASS-FULL)

STATUS: host-only, not fired. Behavior change limited to (i) EAPOL Ethernet-MSDUs from the DP RX rings now delivered to the AP netdev pre-authorization, and (ii) a data_tx_notify_mode==2-gated bounded early drain. params 109, no new param, no firmware change; at defaults (eapol_rx=0 / ntm=1) byte-identical.

## 1. The diagnosed bug
The client's 4 EAPOL msg2 frames were DMA'd into the small-ring slots and their completions were published and consumed (drained 4/4), but the driver fed the already-stripped Ethernet MSDUs (DA=AP BSSID, SA=client, ethertype 0x888E, payload_len=135) to the 802.11 parser: it read the Ethernet DA's first bytes as FC=0x0002 -> type 0 -> !is_data -> bad++ -> no netif_rx ('rx frames=4 eapol=0 delivered=0 bad=4'). Also the drain ran at ~155 s while the 4-way is at 53-57 s (station deleted at 57.59 s).

## 2. Fix 1: Ethernet-MSU delivery (EAPOL pre-auth)
New hi5622_sta_ops_rx_deliver_eth(ctx, eth, len) + pure hsop_rx_eth_classify(): len>=14, ethertype at +12; EAPOL MSDUs (0x888E and EAPOL type 3 at eth+15) are delivered PRE-authorization; other data only for an authorized station. Delivery chain: DP drain (buffer payload at +0x28) -> eth branch in hi5622_dp_txrx.c -> hi5622_sta_ops_rx_deliver_eth -> netdev_alloc_skb/eth_type_trans/netif_rx on the existing c->sta_ops_ap_dev (the same AP netdev the previous 802.11 delivery used; hostapd reads it) -> counters sta_ops_rx_frames/eapol/delivered/bad + net_ratelimited dmesg with eapol_type and key_info (eth+19 BE). EAPOL MSDUs do NOT enter the 802.11 parser; every non-EAPOL frame keeps the old mgmt escalation + 802.11 delivery byte-for-byte.

## 3. Fix 2: early bounded RX drain
With data_tx_notify_mode==2 (default 1 = off), after the peer binding the data_tx module schedules a bounded delayed work: call the existing hi5622_dp_rx_drain_now(ctx) (fail-closed drain store) every 500 ms for up to 120 iterations (~60 s), then stop; single instance; cancelled in hi5622_data_tx_remove together with poll/kick/rate_probe/mirror works. The no-new-completion log now prints the REAL pending (cmp_wptr-cmp_cons) instead of the latched status bit.

## 4. Expected rows (round326 acceptance)
- `sta-ops wire: ... rx frames>=2 eapol>=2 delivered>=2 dropped=0 bad=0`;
- dmesg `sta-ops rx eth: EAPOL-Key delivered pre-auth eapol_type=3 key_info=0x010a/0x030a ...`;
- hostapd got msg2 (2/4) -> sent msg3 -> got msg4 -> `CTRL-EVENT-CONNECTED`; data-tx eapol msg3>=1; `tx-witness direct-eapol: state=mirrored mirrored>=5 ...`;
- A33 `connected=1` = PASS-FULL; PASS-STEP retained if msg2 arrives but no completion.

## 5. Deciders / risks
- PASS-FULL: client CTRL-EVENT-CONNECTED / connected=1 and 4-way complete. PASS-STEP retained: msg2 now delivered (eapol>=2) but no completion.
- Diagnostic variants: if eapol=0 still, check the eth branch/ethertype and the early-drain log; if eapol>=2 delivered but bad>0, check skb/netif path; if msg3 not mirrored, check data_tx mirror count.
- Risks: kzalloc/skb in the RX drain is process context (drain invoked from the work / sysfs) - safe; the eth delivery reuses the existing netif_rx path under c->lock; dedup/gates unchanged; default paths untouched.

## 6. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 5c1faa0ff0b83f972861f7ddd6eaf55fd3651747863673537fdb249c03ec1c09 (2,104,632 B); strip-debug deploy 74119c63a2d1d1c00b599fd1a4e85907ca69c412cb6ff623fbfc9bc94529396a (644,508 B).
- KATs 116/116 .. A60 13/13 + new A61 15/15 (ethertype/EAPOL classification incl. pre-auth, unauth drop, short frame; DP eth-vs-802.11 lane split; real pending log; early-drain bounds/gating/cancel; no writes); host harness 55/55; A55c guard PASS.
- Patch 0047: 11,489 B, 300 lines, 17 hunks, 7 files; forward/reverse identical; git apply --check OK.

## 7. Fire plan (round326-a61)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0, EAPOL_RX=1. One attended cold boot, no rmmod, recovery armed. Accept: the expected rows above; PASS-FULL = CTRL-EVENT-CONNECTED / A33 connected=1.
