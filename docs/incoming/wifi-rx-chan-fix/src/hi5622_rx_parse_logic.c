// SPDX-License-Identifier: GPL-2.0
/*
 * hi5622_rx_parse_logic.c - portable decoder for the D2H HCC group-1 id-13
 * delivered-frame message (lane wifi-rx-chan-fix, from wifi-rx-payload2).
 *
 * ORIGINAL clean-room code.  Pure C99, no kernel headers: the host selftest
 * (tools/rx_chan_fix_selftest.c) executes THIS file.  Every offset is a
 * derived constant with the evidence cited in ../LAYOUT.md; the decisive
 * derivations are:
 *   - the firmware builder at CA 0xBA0A0-0xBA17A (wifi-rx-crx-gating T1,
 *     re-read by wifi-rx-payload2): total = frame_len + 0x3C, hdr[0] group 1,
 *     hdr[6] id 13, hdr[4:5] total, and the payload IS the node's in-place
 *     48-byte RX info at node+0xC followed by the MPDU at node+0x3C;
 *   - the vendor host decoder (wifi-ap-mgmt T5): strip 60 bytes, 48-byte RX
 *     info from data+12, u16 frame_len at data+29 (= info+0x11), channel at
 *     info+7, s8 RSSI at info+39, and the frame handed to cfg80211_rx_mgmt is
 *     exactly frame_len = total - 60 bytes;
 *   - the 2026-11-29 176-byte live block (the ledger's bad-channel refusal):
 *     info+7 = 0x00 on a frame received on ch 6, with no 0x06 / 0x2437
 *     anywhere in the block.  The strict gate on this byte was the delivery
 *     bug; the channel is optional metadata (a 0 byte is the firmware's
 *     unset cache), never a hard gate at 0.
 */
#include "hi5622_rx_parse_logic.h"

static himg2_u16 hg2_get16(const himg2_u8 *p)
{
	return (himg2_u16)((himg2_u16)p[0] | ((himg2_u16)p[1] << 8));
}

const char *himg2_rx_reason(int verdict)
{
	switch (verdict) {
	case HIMG2_RX_OK:		return "ok";
	case HIMG2_RX_SKIP:		return "skip";
	case HIMG2_RX_E_ARG:		return "bad-arg";
	case HIMG2_RX_E_TAG:		return "tag-mismatch";
	case HIMG2_RX_E_TOTAL:		return "total!=wire-len";
	case HIMG2_RX_E_SHORT:		return "total<84";
	case HIMG2_RX_E_AVAIL:		return "payload-truncated";
	case HIMG2_RX_E_INFO_LEN:	return "info-len!=total-60";
	case HIMG2_RX_E_FRAME_LEN:	return "frame-len-out-of-window";
	case HIMG2_RX_E_CHANNEL:	return "bad-channel";
	default:			return "unknown";
	}
}

int himg2_chan_to_freq(himg2_u8 channel, himg2_u16 *freq)
{
	himg2_u32 f;

	if (!freq)
		return -1;
	if (channel >= 1u && channel <= 13u)
		f = 2407u + 5u * (himg2_u32)channel;
	else if (channel == 14u)
		f = 2484u;
	else if (channel >= 182u && channel <= 196u)
		f = 4000u + 5u * (himg2_u32)channel;
	else if (channel >= 32u && channel <= 177u)
		f = 5000u + 5u * (himg2_u32)channel;
	else {
		/* 0 = the firmware's unset channel on a host-driven boot
		 * (u8[chip+0xD72] = 0; the vendor host maps it to freq 0), and
		 * out-of-band bytes are not trusted here - both are "unknown".
		 * Whether an out-of-band NONZERO byte is a refusal is the
		 * caller's rx_chan_check decision, never a parse-constant. */
		*freq = 0;
		return 1;
	}
	*freq = (himg2_u16)f;
	return 0;
}

int himg2_rx_parse(const himg2_u8 *hdr, himg2_u32 hdr_len,
		   const himg2_u8 *payload, himg2_u32 avail,
		   himg2_u32 wire_len, int chan_check,
		   struct himg2_rx_frame *out)
{
	const himg2_u8 *mpdu;
	himg2_u32 frame_len;
	himg2_u16 total, id, tag, info_len, freq;
	himg2_u8 ch;

	if (!hdr || !payload || !out || hdr_len < HIMG2_HCC_HDR_LEN)
		return HIMG2_RX_E_ARG;

	/* Family filter first: every other D2H frame is not ours and must be
	 * ignored without a log (hi5622_hcc_deliver sees every frame). */
	if ((hdr[0] & 0x0Fu) != HIMG2_RX_GROUP)
		return HIMG2_RX_SKIP;
	id = hg2_get16(hdr + 6);
	if (id != HIMG2_RX_ID)
		return HIMG2_RX_SKIP;

	/* ---- the envelope gates (every one closes hard) ---- */
	tag = hg2_get16(hdr + 10);
	if (tag != HIMG2_HCC_TAG)
		return HIMG2_RX_E_TAG;
	total = hg2_get16(hdr + 4);
	if ((himg2_u32)total != wire_len)
		return HIMG2_RX_E_TOTAL;
	if ((himg2_u32)total < (himg2_u32)HIMG2_RX_FRAME_OFF +
				 (himg2_u32)HIMG2_MIN_FRAME_LEN)
		return HIMG2_RX_E_SHORT;
	if (avail < (himg2_u32)total - HIMG2_HCC_HDR_LEN)
		return HIMG2_RX_E_AVAIL;

	/* ---- the RX-info cross-check (vendor hmac_rx_event_pre_process) --- */
	frame_len = (himg2_u32)total - HIMG2_RX_FRAME_OFF;
	info_len = hg2_get16(payload + HIMG2_RX_INFO_FRAME_LEN);
	if ((himg2_u32)info_len != frame_len)
		return HIMG2_RX_E_INFO_LEN;
	if (frame_len < HIMG2_MIN_FRAME_LEN || frame_len > HIMG2_MAX_FRAME_LEN)
		return HIMG2_RX_E_FRAME_LEN;
	/* The channel is optional metadata, never a hard gate at 0: the live
	 * 2026-11-29 delivered block carried info+0x07 = 0 (the firmware's
	 * per-chip channel cache is unset under our host-driven channel setup)
	 * and the old unconditional refusal here dropped the client's frame.
	 * Vendor parity: a 0 channel means freq 0
	 * (hmac_rx_mgmt_send_to_host skips the frequency computation on ch==0),
	 * and cfg80211 never validates the RX frequency.  The strict mode
	 * (rx_chan_check=1) only refuses a NONZERO byte outside the band plan -
	 * a real ch-6 frame (whether the byte is 6 or the unset 0) is accepted. */
	ch = payload[HIMG2_RX_INFO_CHANNEL];
	if (himg2_chan_to_freq(ch, &freq) != 0) {
		if (chan_check == HIMG2_CHAN_CHECK_STRICT && ch != 0u)
			return HIMG2_RX_E_CHANNEL;
		freq = 0;
	}

	/* ---- decode (nothing is published before every gate passed) ------- */
	out->group = (himg2_u8)(hdr[0] & 0x0Fu);
	out->src_nibble = (himg2_u8)(hdr[0] >> 4);
	out->dst_nibble = (himg2_u8)(hdr[1] >> 4);
	out->alloc_nibble = (himg2_u8)(hdr[1] & 0x0Fu);
	out->dst_unit = hdr[2];
	out->dst_module = hdr[3];
	out->total = total;
	out->msg_id = id;
	out->hdr8 = hdr[8];
	out->dispatch_idx = hdr[9];
	out->tag = tag;

	out->payload_len = hg2_get16(payload + HIMG2_RX_INFO_PAYLOAD);
	out->header_len = payload[HIMG2_RX_INFO_HDRLEN];
	out->channel = ch;
	out->channel_known = (himg2_u8)(freq != 0u);
	out->class_nibble = (himg2_u8)(payload[HIMG2_RX_INFO_CLASS] >> 4);
	out->frame_len = (himg2_u16)frame_len;
	out->route = hg2_get16(payload + HIMG2_RX_INFO_ROUTE);
	out->rssi = (himg2_s8)payload[HIMG2_RX_INFO_RSSI];
	out->freq = freq;

	mpdu = payload + HIMG2_RX_INFO_LEN;
	out->mpdu = mpdu;
	out->mpdu_len = frame_len;
	out->fc = hg2_get16(mpdu);
	out->proto = (himg2_u8)(out->fc & 3u);
	out->type = (himg2_u8)((out->fc >> 2) & 3u);
	out->subtype = (himg2_u8)((out->fc >> 4) & 0x0Fu);
	out->tods = (himg2_u8)(mpdu[1] & 1u);
	out->fromds = (himg2_u8)(mpdu[1] & 2u);
	out->protected = (himg2_u8)(mpdu[1] & 0x40u);
	out->seq = hg2_get16(mpdu + 22);
	{
		int i;

		for (i = 0; i < 6; i++) {
			out->addr1[i] = mpdu[4 + i];
			out->addr2[i] = mpdu[10 + i];
			out->addr3[i] = mpdu[16 + i];
		}
	}
	return HIMG2_RX_OK;
}
