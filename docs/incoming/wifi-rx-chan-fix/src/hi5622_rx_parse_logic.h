/* SPDX-License-Identifier: GPL-2.0 */
/*
 * hi5622_rx_parse_logic.h - portable decode of the D2H HCC group-1 id-13
 * "received management frame" message (Hi5622V100 clean-room driver,
 * Cudy WR3000 v2.0; lane wifi-rx-chan-fix, from wifi-rx-payload2).
 *
 * ORIGINAL clean-room code.  No vendor byte is reproduced here: only the
 * derived field offsets / masks that the firmware builder asserts, with the
 * evidence cited per constant in ../LAYOUT.md.
 *
 * THE WIRE LAYOUT (the delivered transport = the F1-closed 375-byte instance
 * and the 2026-11-29 176-byte instance):
 *
 *   +0x00  12  HCC header      hdr[0] group (low nibble) | src/alloc nibble
 *                              hdr[1] dst nibble (high) | alloc (low)
 *                              hdr[2] dst module record +1, hdr[3] +0
 *                              hdr[4:5] total = frame_len + 60 (u16 LE)
 *                              hdr[6:7] id = 13 (u16 LE), hdr[8] [U], hdr[9] dst nibble
 *                              hdr[10:11] tag 0x5a5a
 *   +0x0C  48  RX info        +0x00 u16 payload_len (= frame_len - hdr_len)
 *                              +0x02 u8  802.11 header length
 *                              +0x07 u8  channel byte (0 = the firmware's unset
 *                                        channel on our host-driven boot, NOT a
 *                                        refusal; see the live block below)
 *                              +0x11 u16 frame_len (== total - 60)
 *                              +0x15 u16 route word (bits 2:3 select the route)
 *                              +0x27 s8  RSSI
 *   +0x3C  N   the 802.11 MPDU (N = total - 60)
 *
 * THE LIVE BLOCK that motivated this lane (2026-11-29 17:00 ledger; the
 * refusal line of the h2role module):
 *
 *   hdr = 01 00 00 00 b0 00 0d 00 00 00 5a 5a  -> group 1, dst nibble 0,
 *         total 0x00b0 = 176 = wire_len, id 0x000d = 13, tag 0x5a5a.
 *         The "len 0x0d"/"hdr[4] = the AUTH frame" readings in the ledger are
 *         wrong: hdr[4:5] is the transport total (176) and hdr[6:7] is the
 *         message id (13).  The MPDU starts at payload+48; only its bytes can
 *         carry the frame control (the refusal line did not print them).
 *   info +0x00 = 0x005c = 92 = 116 - 24; +0x02 = 0x18 = 24;
 *         +0x07 = 0x00 (channel byte, UNSET); +0x11 = 0x0074 = 116 =
 *         total - 60; +0x15 = 0x0040 (route bits 2:3 = 0 = host);
 *         +0x27 = 0xaa = -86 dBm.
 *         There is NO 0x06 and NO 0x2437 (and no u16 == 6 or 2437) anywhere
 *         in the 48-byte block: the ch-6 value is NOT transported on this
 *         boot.  The +7 byte is the firmware's per-chip channel cache
 *         (u8[chip+0xD72]) which the firmware's own channel-config path
 *         programs; a host-driven AP start leaves it 0.  Vendor parity: 0
 *         maps to freq 0 and cfg80211 never validates the RX frequency.  The
 *         old strict gate on this byte dropped the client's frame.
 *
 * The host decoder is a portable unit: it never touches a kernel header, so
 * tools/rx_chan_fix_selftest.c exercises exactly this code on the host.
 */
#ifndef _HI5622_RX_PARSE_LOGIC_H
#define _HI5622_RX_PARSE_LOGIC_H


typedef unsigned char		himg2_u8;
typedef unsigned short		himg2_u16;
typedef short			himg2_s16;
typedef signed char		himg2_s8;
typedef unsigned int		himg2_u32;

/* ---- derived wire constants (evidence: ../LAYOUT.md) ------------------- */
#define HIMG2_RX_GROUP		1u	/* hdr[0]&0xF  (builder bfi #1 @0xBA14A) */
#define HIMG2_RX_ID		13u	/* hdr[6] (builder movs #0xD @0xBA150) */
#define HIMG2_HCC_TAG		0x5a5au	/* hdr[10:11] (F1-closed live line) */
#define HIMG2_HCC_HDR_LEN	12u	/* transport header */
#define HIMG2_RX_INFO_LEN	48u	/* RX-info block (vendor cb, 0x30 bytes) */
#define HIMG2_RX_FRAME_OFF	(HIMG2_HCC_HDR_LEN + HIMG2_RX_INFO_LEN) /* 60 */
#define HIMG2_RX_INFO_CHANNEL	7u	/* u8, vendor msg+31 = cb+7 */
#define HIMG2_RX_INFO_FRAME_LEN	17u	/* u16, == total - 60 (vendor msg+41) */
#define HIMG2_RX_INFO_ROUTE	0x15u	/* u16, bits 2:3 select the delivery route */
#define HIMG2_RX_INFO_CLASS	8u	/* class nibble in bits 7:4 */
#define HIMG2_RX_INFO_PAYLOAD	0u	/* u16, frame_len - header_len */
#define HIMG2_RX_INFO_HDRLEN	2u	/* u8, 802.11 header length */
#define HIMG2_RX_INFO_RSSI	39u	/* s8, vendor clamp(100 + raw, 0, 100) */
#define HIMG2_MIN_FRAME_LEN	24u	/* 802.11 header only */
#define HIMG2_MAX_FRAME_LEN	1612u	/* vendor g0-id6 max frame */
#define HIMG2_ROUTE_HOST	0u	/* route word & 0xC == 0  -> host delivery */
#define HIMG2_ROUTE_ALT		4u
#define HIMG2_ROUTE_LOCAL	8u

/* ---- the channel check mode (module param rx_chan_check) --------------- */
#define HIMG2_CHAN_CHECK_OFF	0	/* accept any channel byte (fire bypass) */
#define HIMG2_CHAN_CHECK_STRICT	1	/* a NONZERO byte must be band-plan;
					 * 0 stays "unknown/unset" and is
					 * accepted (the live firmware state) */

/* ---- verdicts ---------------------------------------------------------- */
enum himg2_rx_verdict {
	HIMG2_RX_OK = 0,
	HIMG2_RX_SKIP = 1,	/* not the g1 id13 family: caller ignores it */
	HIMG2_RX_E_ARG = 2,
	HIMG2_RX_E_TAG = 3,	/* tag != 0x5a5a */
	HIMG2_RX_E_TOTAL = 4,	/* hdr total != wire length */
	HIMG2_RX_E_SHORT = 5,	/* total < 60 + 24: cannot hold a frame */
	HIMG2_RX_E_AVAIL = 6,	/* staged payload shorter than total - 12 */
	HIMG2_RX_E_INFO_LEN = 7,/* RX-info +0x11 != total - 60 */
	HIMG2_RX_E_FRAME_LEN = 8,/* frame length outside 24..1612 */
	HIMG2_RX_E_CHANNEL = 9,	/* strict mode only: a NONZERO channel byte is
				 * outside the vendor band plan (an unset 0 byte is
				 * never refused - see the live block above) */
	HIMG2_RX_E_COUNT = 10
};

/* ---- the decoded message ---------------------------------------------- */
struct himg2_rx_frame {
	/* HCC header */
	himg2_u8	group;		/* hdr[0] & 0xF */
	himg2_u8	src_nibble;	/* hdr[0] >> 4  (producer/alloc nibble, [U]) */
	himg2_u8	dst_nibble;	/* hdr[1] >> 4  (0 = host delivery) */
	himg2_u8	alloc_nibble;	/* hdr[1] & 0xF ([U]) */
	himg2_u8	dst_unit;	/* hdr[2] = dst record +1 */
	himg2_u8	dst_module;	/* hdr[3] = dst record +0 */
	himg2_u16	total;		/* hdr[4:5] = frame_len + 60 */
	himg2_u16	msg_id;		/* hdr[6:7] = 13 */
	himg2_u8	hdr8;		/* hdr[8], not written by the builder, [U] */
	himg2_u8	dispatch_idx;	/* hdr[9] = hdr[1] >> 4 */
	himg2_u16	tag;		/* hdr[10:11] = 0x5a5a */
	/* RX info */
	himg2_u16	payload_len;	/* info+0x00 = frame_len - header_len */
	himg2_u8	header_len;	/* info+0x02 = 802.11 header length */
	himg2_u8	channel;	/* info+0x07 (0 = unknown; see channel_known) */
	himg2_u8	channel_known;	/* 1 = freq came from the info channel byte,
				 * 0 = the byte carries no channel (0/unset or an
				 * out-of-band byte under the lenient mode) and the
				 * freq is 0 (vendor parity; never a gate at +0) */
	himg2_u8	class_nibble;	/* info+0x08 bits 7:4 */
	himg2_u16	frame_len;	/* info+0x11 (== total - 60) */
	himg2_u16	route;		/* info+0x15: bits 2:3 = route code */
	himg2_s8	rssi;		/* info+0x27 */
	/* derived */
	himg2_u16	freq;		/* MHz, vendor 2.4/4.9/5 GHz formula */
	/* the 802.11 frame */
	const himg2_u8	*mpdu;		/* payload + 48 */
	himg2_u32	mpdu_len;	/* frame_len */
	himg2_u16	fc;		/* frame control (LE) */
	himg2_u8	proto;		/* fc & 3 */
	himg2_u8	type;		/* (fc >> 2) & 3  (0 mgmt, 2 data) */
	himg2_u8	subtype;	/* (fc >> 4) & 0xF */
	himg2_u8	tods;		/* fc[1] & 1 */
	himg2_u8	fromds;		/* fc[1] & 2 */
	himg2_u8	protected;	/* fc[1] & 0x40 */
	himg2_u8	addr1[6];	/* mpdu + 4  */
	himg2_u8	addr2[6];	/* mpdu + 10 */
	himg2_u8	addr3[6];	/* mpdu + 16 */
	himg2_u16	seq;		/* mpdu + 22 (LE) */
};

/* Decode one delivered message.
 *   hdr/hdr_len  the 12-byte HCC header (hdr_len must be >= 12)
 *   payload      the staged payload (everything after the header)
 *   avail        staged payload bytes available
 *   wire_len     the transport length reported by the ring (node length)
 *   chan_check   HIMG2_CHAN_CHECK_OFF (0) or HIMG2_CHAN_CHECK_STRICT (1)
 * Returns HIMG2_RX_OK on success, HIMG2_RX_SKIP when the message is not the
 * target family (caller ignores it silently), any other verdict on refusal
 * (fail closed - no partial decode is published).
 */
int himg2_rx_parse(const himg2_u8 *hdr, himg2_u32 hdr_len,
		   const himg2_u8 *payload, himg2_u32 avail,
		   himg2_u32 wire_len, int chan_check,
		   struct himg2_rx_frame *out);

/* Verdict -> short stable token for the dmesg evidence line. */
const char *himg2_rx_reason(int verdict);

/* Channel -> centre frequency in MHz, the vendor hmac_rx_mgmt_send_to_host
 * formula (0x4277C: 0 -> no frequency computed, i.e. freq 0; 1..13 ->
 * 2407+5ch; 14 -> 2484; 182..196 -> 4000+5ch; 32..177 -> 5000+5ch).
 * Returns 0 when the byte carries a band-plan channel, 1 when it does not
 * (0/unset or out of band - freq is then 0).  The caller decides whether an
 * out-of-band NONZERO byte is a refusal (rx_chan_check=1) or accepted
 * metadata (rx_chan_check=0); a 0 byte is always "unknown", never a gate.
 */
int himg2_chan_to_freq(himg2_u8 channel, himg2_u16 *freq);

#endif /* _HI5622_RX_PARSE_LOGIC_H */
