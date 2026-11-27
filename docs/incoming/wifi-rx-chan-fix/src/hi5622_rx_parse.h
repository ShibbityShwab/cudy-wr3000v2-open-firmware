/* SPDX-License-Identifier: GPL-2.0 */
/*
 * hi5622_rx_parse.h - kernel glue for the D2H HCC group-1 id-13 delivered
 * received-frame decoder (lane wifi-rx-chan-fix, from wifi-rx-payload2).
 *
 * The portable decode lives in hi5622_rx_parse_logic.c (host-tested); this
 * header only declares the delivery hook that hi5622_hcc_deliver() calls for
 * every frame on both receive paths.
 *
 * Fail-closed contract:
 *   rx_parse=0 (compiled default)  the hook returns before it reads a byte:
 *                                  no log, no counter, no cfg80211 call, no
 *                                  skb - the module behaves exactly like the
 *                                  F1-closed artifact;
 *   rx_parse=1                     decode the message and emit ONE dmesg
 *                                  evidence line per delivered frame
 *                                  (FC/len/channel/RSSI/addr1-3), never
 *                                  deliver;
 *   rx_parse=2                     as 1, plus delivery: management frames go
 *                                  to cfg80211_rx_mgmt() for the AP wdev,
 *                                  802.11 data frames go to the existing
 *                                  sta-ops netif_rx path (eapol_rx gate).
 *
 * Channel contract (the 2026-11-29 bad-channel fix):
 *   rx_chan_check=1 (compiled default)
 *                                  strict: a NONZERO RX-info channel byte
 *                                  (info+0x07) must be a band-plan channel;
 *                                  an unset 0 byte is accepted as unknown
 *                                  (freq 0) - the firmware leaves its channel
 *                                  cache at 0 on our host-driven boot, and
 *                                  refusing it was the delivery bug;
 *   rx_chan_check=0                off: accept any channel byte (freq 0 when
 *                                  it is not band-plan).  The immediate fire
 *                                  bypass if the channel layout is uncertain.
 */
#ifndef _HI5622_RX_PARSE_H
#define _HI5622_RX_PARSE_H

#include <linux/types.h>

struct hi5622_pci;

/* Called by hi5622_hcc_deliver() after the scan and legacy-mgmt hooks.  Never
 * blocks the service thread (trylock), never writes a device register and
 * never retries. */
void hi5622_rx_parse_deliver(struct hi5622_pci *ctx, const u8 *hdr,
			     const u8 *payload, u32 avail, u32 wire_len);

#endif /* _HI5622_RX_PARSE_H */
