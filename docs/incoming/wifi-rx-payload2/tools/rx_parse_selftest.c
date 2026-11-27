/* SPDX-License-Identifier: GPL-2.0 */
/*
 * rx_parse_selftest.c - device-free KAT for the g1 id13 delivered-frame
 * decoder (lane wifi-rx-payload2).  Strict C99, no kernel headers.
 *
 * The fixture is SYNTHETIC: it is built from the documented wire layout
 * (../PAYLOAD-MAP.md), never from vendor bytes.  The assertions prove the
 * decoder's offset arithmetic on the 375-byte shape the F1-closed fire
 * delivered (12-byte HCC header + 48-byte RX info + 315-byte MPDU), the gate
 * order (fail closed, no partial decode) and the channel->frequency table.
 *
 * Build/run: tools/build-rx-parse-host.sh   (prints "N checks, 0 failures")
 */
#include <stdio.h>
#include <string.h>

#include "../src/hi5622_rx_parse_logic.h"

static int checks, failures;

#define CK(cond, name) do {						\
	checks++;							\
	if (cond) {							\
		printf("PASS %s\n", (name));				\
	} else {							\
		failures++;						\
		printf("FAIL %s  (%s:%d)\n", (name), __FILE__, __LINE__); \
	}								\
} while (0)

/* ---- the synthetic fixture builder (documented layout only) ----------- */
#define FIX_LEN 375u

static void put16(unsigned char *p, unsigned v)
{
	p[0] = (unsigned char)(v & 0xffu);
	p[1] = (unsigned char)((v >> 8) & 0xffu);
}

static void fixture(unsigned char *buf, unsigned frame_len, unsigned channel,
		    unsigned char fc0, unsigned char fc1)
{
	unsigned char *hdr = buf;
	unsigned char *info = buf + HIMG2_HCC_HDR_LEN;
	unsigned char *mpdu = buf + HIMG2_RX_FRAME_OFF;
	static const unsigned char bssid[6] = { 0x02, 0x00, 0x68, 0x69, 0x35, 0x01 };
	static const unsigned char client[6] = { 0x02, 0x11, 0x22, 0x33, 0x44, 0x55 };

	memset(buf, 0, FIX_LEN);
	/* HCC header: group 1, dst nibble 0 (host), id 13, total, tag. */
	hdr[0] = (unsigned char)(HIMG2_RX_GROUP | 0x20);	/* src nibble [U] */
	hdr[1] = 0x00;						/* dst nibble 0 */
	hdr[2] = 0x00;						/* dst record +1 */
	hdr[3] = 0x12;						/* dst record +0 = module 18 */
	put16(hdr + 4, HIMG2_RX_FRAME_OFF + frame_len);		/* total */
	put16(hdr + 6, HIMG2_RX_ID);
	hdr[8] = 0x00;
	hdr[9] = (unsigned char)(hdr[1] >> 4);			/* dispatch idx */
	put16(hdr + 10, HIMG2_HCC_TAG);

	/* 48-byte RX info (the firmware-normalized block). */
	put16(info + 0x00, 0x00);		/* payload length (24 hdr: 0) */
	info[0x02] = 0x18;			/* 802.11 header length */
	info[0x04] = 0x01;
	info[0x07] = (unsigned char)channel;
	info[0x08] = 0x10;			/* class nibble 1 */
	info[0x09] = 0x00;
	put16(info + 0x11, frame_len);		/* frame length (the builder read) */
	put16(info + 0x13, 0x0000);
	put16(info + 0x15, 0x0000);		/* route word: 0 = host delivery */
	info[0x27] = (unsigned char)0xd6;	/* -42 dBm */
	put16(info + 0x28, 0x0000);

	/* 802.11 MPDU: auth request shape. */
	mpdu[0] = fc0;
	mpdu[1] = fc1;
	memcpy(mpdu + 4, bssid, 6);		/* addr1 */
	memcpy(mpdu + 10, client, 6);		/* addr2 */
	memcpy(mpdu + 16, bssid, 6);		/* addr3 */
	put16(mpdu + 22, 0x1234);		/* sequence control */
}

static int eq_addr(const unsigned char *a, const unsigned char *b)
{
	return memcmp(a, b, 6) == 0;
}

int main(void)
{
	unsigned char buf[4096];
	struct himg2_rx_frame f;
	unsigned char *hdr = buf;
	unsigned char *info = buf + HIMG2_HCC_HDR_LEN;
	unsigned char *mpdu = buf + HIMG2_RX_FRAME_OFF;
	unsigned short freq;

	/* ---- 1. the layout constants (the offset map) ---- */
	CK(HIMG2_HCC_HDR_LEN == 12u, "layout: transport header 12 B");
	CK(HIMG2_RX_INFO_LEN == 48u, "layout: RX info 48 B");
	CK(HIMG2_RX_FRAME_OFF == 60u, "layout: MPDU starts at +60");
	CK(HIMG2_RX_GROUP == 1u, "layout: HCC group 1");
	CK(HIMG2_RX_ID == 13u, "layout: message id 13");
	CK(HIMG2_HCC_TAG == 0x5a5au, "layout: HCC tag 0x5a5a");
	CK(HIMG2_RX_INFO_CHANNEL == 7u, "layout: channel at info+0x07");
	CK(HIMG2_RX_INFO_FRAME_LEN == 17u, "layout: frame_len at info+0x11");
	CK(HIMG2_RX_INFO_ROUTE == 0x15u, "layout: route word at info+0x15");
	CK(HIMG2_RX_INFO_RSSI == 39u, "layout: RSSI at info+0x27");
	CK(HIMG2_RX_FRAME_OFF == HIMG2_HCC_HDR_LEN + HIMG2_RX_INFO_LEN,
	   "layout: 60 == 12 + 48");

	/* ---- 2. channel -> frequency (vendor formula) ---- */
	CK(himg2_chan_to_freq(1, &freq) == 0 && freq == 2412u, "freq ch1 2412");
	CK(himg2_chan_to_freq(6, &freq) == 0 && freq == 2437u, "freq ch6 2437");
	CK(himg2_chan_to_freq(13, &freq) == 0 && freq == 2472u, "freq ch13 2472");
	CK(himg2_chan_to_freq(14, &freq) == 0 && freq == 2484u, "freq ch14 2484");
	CK(himg2_chan_to_freq(36, &freq) == 0 && freq == 5180u, "freq ch36 5180");
	CK(himg2_chan_to_freq(165, &freq) == 0 && freq == 5825u, "freq ch165 5825");
	CK(himg2_chan_to_freq(184, &freq) == 0 && freq == 4920u, "freq ch184 4920");
	CK(himg2_chan_to_freq(0, &freq) != 0, "refuse channel 0");
	CK(himg2_chan_to_freq(15, &freq) != 0, "refuse channel 15");
	CK(himg2_chan_to_freq(31, &freq) != 0, "refuse channel 31");
	CK(himg2_chan_to_freq(178, &freq) != 0, "refuse channel 178");
	CK(himg2_chan_to_freq(197, &freq) != 0, "refuse channel 197");

	/* ---- 3. the 375-byte delivered shape (F1-closed live line) ---- */
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);		/* auth request */
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_OK, "375 B decode OK");
	CK(f.total == 375u, "total 0x177");
	CK(f.msg_id == 13u, "id 13");
	CK(f.group == 1u, "group 1");
	CK(f.dst_nibble == 0u, "dst nibble 0 = host delivery");
	CK(f.dispatch_idx == 0u, "hdr[9] = hdr[1]>>4 = 0");
	CK(f.dst_module == 0x12u, "hdr[3] = dst module 0x12");
	CK(f.frame_len == 315u, "frame_len 315 = 375 - 60");
	CK(f.mpdu_len == 315u, "MPDU length 315");
	CK(f.mpdu == mpdu, "MPDU pointer = payload + 48");
	CK(f.channel == 6u && f.freq == 2437u, "channel 6 -> 2437 MHz");
	CK(f.rssi == -42, "RSSI -42 dBm");
	CK(f.class_nibble == 1u, "class nibble 1");
	CK(f.route == 0u, "route word 0 = host route");
	CK(f.fc == 0x00b0u, "frame control 0x00b0");
	CK(f.type == 0u, "type 0 = management");
	CK(f.subtype == 11u, "subtype 11 = authentication");
	CK(f.protected == 0u && f.tods == 0u && f.fromds == 0u,
	   "no protected/ToDS/FromDS bits");
	CK(f.seq == 0x1234u, "sequence control 0x1234");
	CK(f.hdr8 == 0u, "hdr[8] recorded (not written by the builder)");
	CK(f.src_nibble == 2u, "hdr[0]>>4 src nibble recorded");
	{
		static const unsigned char bssid[6] =
			{ 0x02, 0x00, 0x68, 0x69, 0x35, 0x01 };
		static const unsigned char client[6] =
			{ 0x02, 0x11, 0x22, 0x33, 0x44, 0x55 };

		CK(eq_addr(f.addr1, bssid), "addr1 = BSSID");
		CK(eq_addr(f.addr2, client), "addr2 = client");
		CK(eq_addr(f.addr3, bssid), "addr3 = BSSID");
	}

	/* ---- 4. field isolation: each byte of the wire drives its field ---- */
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	info[0x07] = 11u;
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   f.channel == 11u && f.freq == 2462u, "info+0x07 drives the channel");
	info[0x07] = 6u;
	info[0x27] = (unsigned char)0xb0;	/* -80 */
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   f.rssi == -80, "info+0x27 drives the RSSI (s8)");
	info[0x27] = (unsigned char)0xd6;
	put16(info + 0x11, 100u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_INFO_LEN, "info+0x11 mismatch refused");
	put16(info + 0x11, 315u);

	/* ---- 5. fail-closed gates (order + verdicts) ---- */
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	hdr[0] = (unsigned char)(2u | 0x20u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_SKIP, "group 2 -> SKIP (not logged)");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	put16(hdr + 6, 12u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_SKIP, "id 12 -> SKIP (not logged)");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	put16(hdr + 10, 0x1111u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_TAG, "tag mismatch refused");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, 374u, &f) ==
	   HIMG2_RX_E_TOTAL, "wire length mismatch refused");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   himg2_rx_parse(hdr, 11, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_ARG, "short header arg refused");
	CK(himg2_rx_parse(NULL, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_ARG, "NULL hdr refused");
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, NULL) ==
	   HIMG2_RX_E_ARG, "NULL out refused");

	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	put16(hdr + 4, 80u);			/* total below 84 */
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, 80u, &f) ==
	   HIMG2_RX_E_SHORT, "total < 84 refused");

	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, 100u, FIX_LEN, &f) ==
	   HIMG2_RX_E_AVAIL, "staged payload truncated refused");

	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 13, FIX_LEN, &f) ==
	   HIMG2_RX_E_AVAIL, "one byte short of the MPDU refused");

	/* frame_len above the 1612-byte window: build a big enough staging
	 * area so the availability gate passes and the window gate fires. */
	memset(buf, 0, 2048);
	hdr[0] = (unsigned char)(HIMG2_RX_GROUP | 0x20);
	put16(hdr + 4, 1700u);
	put16(hdr + 6, HIMG2_RX_ID);
	put16(hdr + 10, HIMG2_HCC_TAG);
	info[0x07] = 6u;
	put16(info + 0x11, 1640u);
	CK(himg2_rx_parse(hdr, 12, hdr + 12, 2000u, 1700u, &f) ==
	   HIMG2_RX_E_FRAME_LEN, "frame_len above the window refused");

	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	info[0x07] = 0u;
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_CHANNEL, "channel 0 refused");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	info[0x07] = 200u;
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_CHANNEL, "channel 200 refused");

	/* ---- 6. a data frame decodes too (delivery decision is the glue's) */
	fixture(buf, 315u, 6u, 0x08u, 0x02u);	/* data, FromDS */
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   f.type == 2u && f.fromds == 2u, "data frame type 2 decoded");
	fixture(buf, 315u, 36u, 0x80u, 0x00u);	/* beacon on ch36 */
	CK(himg2_rx_parse(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   f.subtype == 8u && f.freq == 5180u, "beacon on ch36 -> 5180 MHz");

	/* ---- 7. verdict tokens (the dmesg reason strings) ---- */
	CK(strcmp(himg2_rx_reason(HIMG2_RX_OK), "ok") == 0, "reason ok");
	CK(strcmp(himg2_rx_reason(HIMG2_RX_E_TAG), "tag-mismatch") == 0,
	   "reason tag-mismatch");
	CK(strcmp(himg2_rx_reason(HIMG2_RX_E_CHANNEL), "bad-channel") == 0,
	   "reason bad-channel");

	printf("\n%d checks, %d failures\n", checks, failures);
	return failures ? 1 : 0;
}
