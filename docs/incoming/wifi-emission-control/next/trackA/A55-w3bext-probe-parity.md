# A55 - W3B-ext witness + F5b probe-body parity (AMSDU bit) + rate_probe=2 install-only

STATUS: host-only. Witness/read-only additions + two minimal probe fixes; params stay 108 (no new param); default rate_probe=0 = the accepted A54b line byte-identical; data-tx trigger placement (peer_set, before the cfg80211 notify/msg1) unchanged.

## 1. Corrections context (datatx-air decode, round308-a54b)
(1) The C0 broadcast data was invalid: the W6 ping went out br-lan while wlan0 is a separate __ap netdev with no bridge, so its ARP never reached ndo_start_xmit - every data_tx post in the load was an EAPOL msg1 retry and there is no data-class control.
(2) The 0x0A install WAS consumed (+0xFF=2 only writer = 0x0A handler CA 0x600BE; +0xF1=2 via setter CA 0x95188; ctx18c=0x1D -> mode 2), but 0x0A wrote +0x106=BAW=0x40 and our own 0x0B start then wrote +0x106=seq=0 and clamped +0xFC=0 - so +0xFC/+0x106 are unusable install fingerprints in the A54 pair mode.
(3) Real probe-body parity gap: our relay sent payload[18]=AMSDU=0 while the vendor builder sends the ADDBA AMSDU bit; the firmware stores it at user+0x103 (handler CA 0x600BA) and gates FUN_0008D024 on it.
(4) Likely rate defect: req+0xA0 = FUN_000D6326(...)&0x3fff (entry gates u8[row+0xFE], u8[row+0x103], user+0x32A bits; class==0 -> 0); class from FUN_000E5820(uid,u8[user+0xEC+0x20*TID]) -> band descriptor -> DAT_000EE84C; req+0x95 bit6/req+0xB4 only if class!=0 && +0xF1==2; a zero rate word is submitted rateless while the ring entry is consumed. Vendor working msg1 had +0xF1=0/no 0x0A/0x0B and radiated; prime suspects req+0xA0=0 and/or urie=2 divergence (user+0x3A=0x03).

## 2. W3B-ext witness (read-only, bounded, aligned reads only)
New row tx-witness w3b-ext: in h2d_status from the resolved user object:
- user+0x18/+0x1A/+0x1C/+0x20/+0x21/+0x40/+0x44 bytes;
- u16 user+0x50; the four +0x7C bytes; u32 user+0x90 and +0x94;
- u16 user+0x328 -> byte +0x32A; word +0x32C -> bytes +0x32D/+0x32E/+0x32F;
- per-chip context byte ctx[4] at CA 0x0011975C (class-0 object CA 0x00119758 + 4; [I] FUN_000961AE(0)).
All values are aligned 4-byte hi5622_fw_ram_read words; the existing +0xE0..+0x10F raw dump and f1/ff/fc/104/103/106/ctx18c rows stay. A TXQ-table raw dump for the peer user/TID0 (tx-witness txq: u1t0 block[0..11]=...) is added to dp_tx_status from the existing host txq table (read-only DRAM). Rows degrade to unavailable/SKIPPED.

## 3. Probe fixes (default-off param unchanged)
- F5b parity: the 0x0A relay payload[0x12] AMSDU bit is now 1 (vendor builder hmac_mgmt_rx_addba_rsp CA 0x45A94; firmware CA 0x600BA -> user+0x103). Rest of the 44-B frame and the 0x0B 20-B frame unchanged.
- rate_probe=2 = post ONLY the 0x0A 44-B install (no 0x0B start) so the fire reads the true install state: +0xF1=2, +0xFF=2, +0x103=1, +0xFC/+0x106 = handler install values (existing 0 / max(1,BAW); BAW=64 -> 0x40); rate_probe=1 keeps the 0x0A+0x0B pair (0x0B overwrites +0x106 with seq=0 and clamps +0xFC); rate_probe=0 = accepted line; >2 = EINVAL. One-shot per load (flag set before posting), fail-closed; trigger placement unchanged.
- No firmware patch; req+0x95/req+0xB4 not forced; no host wire change beyond the AMSDU bit; no new register writes.

## 4. Default-off proof
rate_probe=0: data-tx trigger call site skipped (unchanged A54b guard), no probe frame built, witness rows read-only. Params 108 (EXPECT_PARAMS=108 unchanged; build.sh sha 617c31e7); KATs 116/87/85/65/47/40/35 + new A55 27/27; harness 55/55; two identical builds (module 32559009..., deploy 8ab833f5...); patch 0031 forward/reverse identical, git apply OK.

## 5. Expected fire witnesses (round309-a55)
rate_probe=2 (clean install fingerprint): f1=0x02, ff=0x02, +0x103=0x01 (AMSDU parity), +0xFC/+0x106 = the handler install values (0 / 0x0040 at BAW=64) with no 0x0B overwrite; raw +0xE0..+0x10F dump and txq user block recorded; req+0xA0/req+0x95/req+0xB4 remain unavailable.
rate_probe=1 (pair control): 0x0A install then 0x0B start -> +0x106 becomes the start seq (0) and +0xFC clamped (the A54 interpretation).
Fire line: A54b lineage + rate_probe=1 or 2 + AP_MLME_USER_RATE_IE=5 (decode F5a). Run value 2 first, value 1 as the pair control. PASS-STEP unchanged: client EAPOL-Key RX>=1 AND msg1 completion>=1; D1-D5 unchanged.
