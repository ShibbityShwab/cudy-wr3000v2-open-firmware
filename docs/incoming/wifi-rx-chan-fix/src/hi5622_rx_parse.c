// SPDX-License-Identifier: GPL-2.0
/*
 * hi5622_rx_parse.c - kernel glue for the D2H HCC group-1 id-13 delivered
 * received-frame decode (Hi5622V100 clean-room driver, Cudy WR3000 v2.0).
 *
 * ORIGINAL clean-room code (lane wifi-rx-chan-fix, from wifi-rx-payload2).
 * The wire layout and every derived offset live in hi5622_rx_parse_logic.c /
 * ../LAYOUT.md.
 *
 * WHY THIS FILE EXISTS: the F1-closed fire (2026-11-29) delivered four
 * 375-byte group-1 id-13 messages but the driver only logged the HCC
 * envelope; the payload lane decoded the 48-byte RX info + MPDU and added the
 * rx_parse knob.  THE 2026-11-29 17:00 REFUSAL ("reason=bad-channel", info+7 =
 * 0x00 on a frame received on ch 6) then proved the channel gate was wrong:
 * the firmware leaves its channel cache unset (0) on our host-driven boot and
 * the strict gate dropped the arrived frame.  This file now passes the
 * rx_chan_check mode to the decoder (0 = off = accept any channel byte, 1 =
 * strict = only a NONZERO out-of-band byte is refused) so a fire can bypass
 * the check immediately if the channel layout is ever uncertain.
 *
 * SAFETY / FAIL-CLOSED: the hook is read-only with respect to the device (the
 * payload is a host buffer already staged by the D2H reader), it never writes
 * a register, never retries, and its trylock never blocks the HCC service
 * thread.  At the compiled default rx_parse=0 the first statement returns, so
 * the module's observable behaviour is exactly the F1-closed artifact's.
 */
#include <linux/etherdevice.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/netdevice.h>
#include <linux/ratelimit.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/types.h>
#include <net/cfg80211.h>

#include "hi5622_driver.h"
#include "hi5622_cfg80211.h"
#include "hi5622_rx_parse.h"
#include "hi5622_rx_parse_logic.h"
#include "hi5622_sta_ops.h"

/* 0 = off (compiled default; the F1-closed behaviour), 1 = decode + dmesg
 * evidence line only, 2 = decode + line + delivery. */
static unsigned int hi5622_rx_parse;
module_param_named(rx_parse, hi5622_rx_parse, uint, 0644);
MODULE_PARM_DESC(rx_parse,
		 "D2H g1 id13 delivered-frame parse: 0=off (default, F1-closed behaviour), 1=decode+log only, 2=decode+log+deliver (mgmt->cfg80211_rx_mgmt, data->sta-ops netif_rx)");

/* 1 = strict channel sanity check (compiled default): a NONZERO RX-info
 * channel byte (+0x07) must be a band-plan channel, else the frame is refused
 * "bad-channel"; an unset 0 byte is the firmware's host-driven state and is
 * accepted as unknown (freq 0) - refusing it was the 2026-11-29 delivery bug.
 * 0 = off: accept any channel byte (freq 0 when it is not band-plan).  This
 * knob is the immediate bypass if the channel offset/layout is ever uncertain;
 * the 2026-11-30 fire passes 0. */
static unsigned int hi5622_rx_chan_check = 1u;
module_param_named(rx_chan_check, hi5622_rx_chan_check, uint, 0644);
MODULE_PARM_DESC(rx_chan_check,
		 "RX-info channel byte check: 1=strict (default; a NONZERO byte must be a band-plan channel, an unset 0 is accepted as unknown), 0=off (accept any channel byte; fire bypass when the channel layout is uncertain)");

struct hi5622_rx_parse_stats {
	u32 frames;		/* g1 id13 messages seen */
	u32 parsed;		/* decoded cleanly */
	u32 refused;		/* envelope/RX-info gate failed (reason logged) */
	u32 chan_unknown;	/* decoded with the channel byte 0/unset */
	u32 delivered_mgmt;	/* cfg80211_rx_mgmt() calls returned true */
	u32 delivered_mgmt_false;/* cfg80211_rx_mgmt() returned false (no listener) */
	u32 delivered_data;	/* handed to the sta-ops netif_rx path */
	u32 other_type;		/* neither mgmt nor data (protocol surprise) */
	u32 rx_busy;		/* cfg80211 lock contention (dropped, no retry) */
	u32 rx_no_wdev;		/* wiphy/AP wdev not up yet */
};

static struct hi5622_rx_parse_stats rx_parse_stats;

static void rx_parse_line(struct device *dev, const struct himg2_rx_frame *f,
			  unsigned int chan_check)
{
	/* THE dmesg evidence line the fire recipe greps for. */
	dev_info_ratelimited(dev,
			     "hi5622: rx_parse g1 id13 frame total=%u frame_len=%u hdr_len=%u payload_len=%u ch=%u chan_known=%u chan_check=%u freq=%u rssi=%d route=0x%04x class=%u fc=0x%04x type=%u subtype=0x%02x seq=0x%04x addr1=%pM addr2=%pM addr3=%pM\n",
			     f->total, f->frame_len, f->header_len,
			     f->payload_len, f->channel, f->channel_known,
			     chan_check, f->freq, (int)f->rssi, f->route,
			     f->class_nibble, f->fc, f->type, f->subtype,
			     f->seq, f->addr1, f->addr2, f->addr3);
}

static void rx_parse_refused(struct device *dev, int verdict,
			     const u8 *hdr, const u8 *payload, u32 avail,
			     u32 wire_len, unsigned int chan_check)
{
	unsigned int fpre = 0;

	rx_parse_stats.refused++;
	/* One line per refusal names the gate AND the raw bytes it saw, so the
	 * next fire's log is decisive without a new instrument. */

	/* the frame control lives at payload + 48; print its first bytes when the
	 * staging area is long enough (a refused envelope may be short) */
	if (avail > HIMG2_RX_INFO_LEN)
		fpre = (avail - HIMG2_RX_INFO_LEN) < 8u ?
			(unsigned int)(avail - HIMG2_RX_INFO_LEN) : 8u;
	dev_info_ratelimited(dev,
			     "hi5622: rx_parse g1 id13 refused reason=%s hdr=%*ph info=%*ph frame=%*ph avail=%u wire_len=%u chan_check=%u\n",
			     himg2_rx_reason(verdict), (int)HI5622_HCC_HDR_LEN,
			     hdr, (int)HIMG2_RX_INFO_LEN, payload,
			     (int)fpre, payload + HIMG2_RX_INFO_LEN, avail,
			     wire_len, chan_check);
}

static void rx_parse_deliver_mgmt(struct hi5622_pci *ctx,
				  const struct himg2_rx_frame *f)
{
	struct hi5622_cfg80211 *c = ctx->cfg;
	struct wireless_dev *wdev = NULL;
	int sig = (f->rssi <= 0 && f->rssi >= -120) ? (int)f->rssi : 0;
	bool ret;
	unsigned int i;

	if (!c || !c->wiphy_registered) {
		rx_parse_stats.rx_no_wdev++;
		return;
	}
	/* trylock only: the HCC service thread must never wait on the cfg80211
	 * lock (teardown/registration hold it for work).  On contention the
	 * frame is dropped and counted - never retried. */
	if (!mutex_trylock(&c->lock)) {
		rx_parse_stats.rx_busy++;
		return;
	}
	for (i = 0; i < HI5622_CFG_MAX_VAPS; i++) {
		if (c->vap_wdev[i] &&
		    c->vap_wdev[i]->iftype == NL80211_IFTYPE_AP) {
			wdev = c->vap_wdev[i];
			break;
		}
	}
	if (!wdev) {
		rx_parse_stats.rx_no_wdev++;
		mutex_unlock(&c->lock);
		return;
	}
	/* The AP wdev is alive while c->lock is held (teardown unregisters the
	 * VAP netdevs under the same lock), so the notification is safe here.
	 * freq 0 is legal here: the vendor's own RX path produces freq 0 when the
	 * RX-info channel byte is 0 (hmac_rx_mgmt_send_to_host 0x4277C), and
	 * cfg80211_rx_mgmt_ext checks only the mgmt_stypes rx bitmap and the
	 * nl80211 frame registrations - the frequency is trace metadata. */
	ret = cfg80211_rx_mgmt(wdev, (int)f->freq, sig,
			       f->mpdu, (size_t)f->mpdu_len, 0);
	mutex_unlock(&c->lock);
	if (ret) {
		rx_parse_stats.delivered_mgmt++;
		dev_info_ratelimited(&ctx->pdev->dev,
				     "hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x%02x ch %u %u MHz rssi %d len %u\n",
				     f->subtype, f->channel, f->freq, sig,
				     f->mpdu_len);
	} else {
		/* cfg80211 returns false when no nl80211 listener wants the
		 * frame (hostapd not subscribed yet) - a fact, not an error. */
		rx_parse_stats.delivered_mgmt_false++;
		dev_info_ratelimited(&ctx->pdev->dev,
				     "hi5622: rx_parse mgmt not consumed (cfg80211_rx_mgmt returned false; no nl80211 frame registration yet) subtype 0x%02x len %u\n",
				     f->subtype, f->mpdu_len);
	}
}

void hi5622_rx_parse_deliver(struct hi5622_pci *ctx, const u8 *hdr,
			     const u8 *payload, u32 avail, u32 wire_len)
{
	struct himg2_rx_frame f;
	unsigned int chan_check;
	int rc;

	/* Compiled default: the F1-closed module's behaviour, byte for byte.
	 * Nothing below this line runs unless the bench passes rx_parse=1/2. */
	if (!hi5622_rx_parse)
		return;
	if (!ctx || !ctx->pdev || !hdr || !payload)
		return;
	chan_check = hi5622_rx_chan_check ?
		(unsigned int)HIMG2_CHAN_CHECK_STRICT :
		(unsigned int)HIMG2_CHAN_CHECK_OFF;
	rc = himg2_rx_parse(hdr, HI5622_HCC_HDR_LEN, payload, avail, wire_len,
			    (int)chan_check, &f);
	if (rc == HIMG2_RX_SKIP)
		return;				/* not the g1 id13 family */
	if (rc != HIMG2_RX_OK) {
		rx_parse_refused(&ctx->pdev->dev, rc, hdr, payload, avail,
				 wire_len, chan_check);
		return;			/* fail closed: no partial delivery */
	}
	rx_parse_stats.frames++;
	rx_parse_stats.parsed++;
	if (!f.channel_known)
		rx_parse_stats.chan_unknown++;
	rx_parse_line(&ctx->pdev->dev, &f, chan_check);
	if (hi5622_rx_parse < 2u)
		return;				/* decode-only rung */
	if (f.type == 0u) {			/* 802.11 management */
		rx_parse_deliver_mgmt(ctx, &f);
	} else if (f.type == 2u) {		/* 802.11 data */
		/* Reuse the wifi-sta-ops RX lane: it owns the 802.11->Ethernet
		 * conversion, the station-table authorization and the eapol_rx
		 * fail-closed gate, then netif_rx() to the AP VAP netdev. */
		hi5622_sta_ops_rx_deliver(ctx, f.mpdu, f.mpdu_len);
		rx_parse_stats.delivered_data++;
		dev_info_ratelimited(&ctx->pdev->dev,
				     "hi5622: rx_parse data frame handed to the sta-ops netif_rx path (eapol_rx gate inside) len=%u addr1=%pM addr2=%pM addr3=%pM\n",
				     f.mpdu_len, f.addr1, f.addr2, f.addr3);
	} else {
		rx_parse_stats.other_type++;
		dev_info_ratelimited(&ctx->pdev->dev,
				     "hi5622: rx_parse frame type %u is neither mgmt nor data - not delivered (fc=0x%04x len=%u)\n",
				     f.type, f.fc, f.mpdu_len);
	}
}
