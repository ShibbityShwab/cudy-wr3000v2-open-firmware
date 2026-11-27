/* SPDX-License-Identifier: GPL-2.0 */
/*
 * rx_chan_fix_selftest.c - device-free KAT for the g1 id13 delivered-frame
 * decoder (lane wifi-rx-chan-fix, from wifi-rx-payload2).  Strict C99, no
 * kernel headers.
 *
 * The fixtures are SYNTHETIC: built from the documented wire layout
 * (../LAYOUT.md), never from vendor bytes - except the 48-byte RX-info block,
 * which is LIVE DEVICE OUTPUT quoted by the 2026-11-29 delivery-gate fire
 * (not vendor binary).  The assertions prove the offset arithmetic on the
 * 375-byte F1-closed shape and on the 176-byte live shape, the gate order
 * (fail closed, no partial decode), the channel->frequency table, and the
 * rx_chan_check modes: the live block's unset channel byte (0) is accepted in
 * BOTH modes; a real ch-6 (2437 MHz) frame is accepted in both; a NONZERO
 * out-of-band byte is refused only in strict mode.
 *
 * Build/run: tools/build-rx-chan-fix-host.sh   (prints "N checks, 0 failures")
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

/* The exact 48-byte RX info block of the frame the 2026-11-29 delivery-gate
 * fire delivered (reason=bad-channel log).  This is LIVE DEVICE OUTPUT, not
 * vendor binary: the map now has a regression fixture from it. */
static const unsigned char live_info[48] = {
	0x5c, 0x00, 0x18, 0x00, 0xff, 0xa0, 0x00, 0x00,
	0x11, 0x0e, 0x00, 0x00, 0x00, 0xff, 0x04, 0x03,
	0x00, 0x74, 0x00, 0xff, 0x0f, 0x40, 0x00, 0xea,
	0x08, 0x00, 0x00, 0xff, 0x0f, 0x00, 0x00, 0x00,
	0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xaa,
	0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00
};

/* 176-byte transport = 12 B header + 48 B live RX info + a 116-byte frame.
 * The frame bytes are SYNTHETIC (probe-request shape); the envelope is the
 * live one (total 0xb0, id 13, tag 0x5a5a). */
static void live_fixture(unsigned char *buf)
{
	unsigned char *hdr = buf;
	unsigned char *info = buf + HIMG2_HCC_HDR_LEN;
	unsigned char *mpdu = buf + HIMG2_RX_FRAME_OFF;
	static const unsigned char bssid[6] = { 0x02, 0x00, 0x68, 0x69, 0x35, 0x01 };
	static const unsigned char client[6] = { 0x02, 0x11, 0x22, 0x33, 0x44, 0x55 };

	memset(buf, 0, 176u);
	hdr[0] = 0x01;
	put16(hdr + 4, 176u);			/* total = 0xb0 (the live value) */
	put16(hdr + 6, HIMG2_RX_ID);
	hdr[8] = 0x00;
	hdr[9] = 0x00;
	put16(hdr + 10, HIMG2_HCC_TAG);
	memcpy(info, live_info, sizeof(live_info));
	mpdu[0] = 0x40;				/* probe request */
	mpdu[1] = 0x00;
	memcpy(mpdu + 4, bssid, 6);
	memcpy(mpdu + 10, client, 6);
	memcpy(mpdu + 16, bssid, 6);
	put16(mpdu + 22, 0x0042);
}

static int eq_addr(const unsigned char *a, const unsigned char *b)
{
	return memcmp(a, b, 6) == 0;
}

/* The two rx_chan_check modes under test (the module param values). */
static int p_strict(const unsigned char *hdr, unsigned int hdr_len,
		    const unsigned char *payload, unsigned int avail,
		    unsigned int wire_len, struct himg2_rx_frame *f)
{
	return himg2_rx_parse(hdr, hdr_len, payload, avail, wire_len,
			      HIMG2_CHAN_CHECK_STRICT, f);
}

static int p_off(const unsigned char *hdr, unsigned int hdr_len,
		 const unsigned char *payload, unsigned int avail,
		 unsigned int wire_len, struct himg2_rx_frame *f)
{
	return himg2_rx_parse(hdr, hdr_len, payload, avail, wire_len,
			      HIMG2_CHAN_CHECK_OFF, f);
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
	CK(himg2_chan_to_freq(0, &freq) == 1 && freq == 0u,
	   "channel 0 = unknown (freq 0), never a gate");
	CK(himg2_chan_to_freq(15, &freq) == 1 && freq == 0u,
	   "channel 15 unknown, never a gate");
	CK(himg2_chan_to_freq(31, &freq) == 1 && freq == 0u, "channel 31 unknown");
	CK(himg2_chan_to_freq(178, &freq) == 1 && freq == 0u, "channel 178 unknown");
	CK(himg2_chan_to_freq(197, &freq) == 1 && freq == 0u, "channel 197 unknown");

	/* ---- 3. the 375-byte delivered shape (F1-closed live line) ---- */
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);		/* auth request */
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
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
	CK(f.channel == 6u && f.freq == 2437u && f.channel_known == 1u,
	   "channel 6 -> 2437 MHz (known)");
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
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   f.channel == 11u && f.freq == 2462u, "info+0x07 drives the channel");
	info[0x07] = 6u;
	info[0x27] = (unsigned char)0xb0;	/* -80 */
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   f.rssi == -80, "info+0x27 drives the RSSI (s8)");
	info[0x27] = (unsigned char)0xd6;
	put16(info + 0x11, 100u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_INFO_LEN, "info+0x11 mismatch refused");
	put16(info + 0x11, 315u);

	/* ---- 4b. THE LIVE 176-byte shape: the 2026-11-29 delivered frame ---- */
	memset(buf, 0, sizeof(buf));
	live_fixture(buf);
	CK(p_strict(hdr, 12, hdr + 12, 176u - 12u, 176u, &f) ==
	   HIMG2_RX_OK, "live 176 B shape decodes OK (was: refused bad-channel)");
	CK(f.total == 176u && f.frame_len == 116u,
	   "live shape: total 176, frame_len 116 (= total-60)");
	CK(f.payload_len == 92u && f.header_len == 24u,
	   "live shape: payload_len 92 = 116-24, header_len 24");
	CK(f.channel == 0u && f.freq == 0u && f.channel_known == 0u,
	   "live shape: channel byte 0 -> freq 0 (unknown, not a refusal)");
	CK(f.rssi == -86, "live shape: RSSI -86 dBm (info+0x27 = 0xaa)");
	CK(f.route == 0x0040u && (f.route & 0x000cu) == 0u,
	   "live shape: route word 0x0040 -> host route");
	CK(f.class_nibble == 1u, "live shape: class nibble 1 (info+0x08 = 0x11)");
	CK(f.fc == 0x0040u && f.type == 0u && f.subtype == 4u,
	   "live shape: synthetic frame fc 0x0040 (probe request)");
	CK(f.mpdu_len == 116u && f.mpdu == mpdu, "live shape: MPDU at +60");
	CK(eq_addr(f.addr2, (const unsigned char *)"\x02\x11\x22\x33\x44\x55"),
	   "live shape: addr2 = the client");

	/* The re-derivation of the 2026-11-29 block: the ch-6 value is NOT in
	 * the 48-byte RX info (no 0x06 byte, no u16 == 2437 anywhere); the +7
	 * byte is 0 (the firmware's unset channel cache).  This is the fact the
	 * old strict gate missed. */
	CK(live_info[HIMG2_RX_INFO_CHANNEL] == 0u,
	   "live info+0x07 = 0x00 (the channel byte UNSET, not ch 6)");
	{
		unsigned int i;
		int hit06 = 0, hit2437 = 0;

		for (i = 0; i < HIMG2_RX_INFO_LEN; i++)
			if (live_info[i] == 0x06u)
				hit06 = 1;
		for (i = 0; i + 1u < HIMG2_RX_INFO_LEN; i++) {
			unsigned int v = (unsigned int)live_info[i] |
				((unsigned int)live_info[i + 1u] << 8);

			if (v == 2437u)
				hit2437 = 1;
		}
		CK(!hit06, "live block: no 0x06 byte anywhere");
		CK(!hit2437, "live block: no u16 2437 (0x2437) anywhere");
	}

	/* ---- 5. fail-closed gates (order + verdicts) ---- */
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	hdr[0] = (unsigned char)(2u | 0x20u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_SKIP, "group 2 -> SKIP (not logged)");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	put16(hdr + 6, 12u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_SKIP, "id 12 -> SKIP (not logged)");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	put16(hdr + 10, 0x1111u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_TAG, "tag mismatch refused");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, 374u, &f) ==
	   HIMG2_RX_E_TOTAL, "wire length mismatch refused");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   p_strict(hdr, 11, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_ARG, "short header arg refused");
	CK(p_strict(NULL, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_ARG, "NULL hdr refused");
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, NULL) ==
	   HIMG2_RX_E_ARG, "NULL out refused");

	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	put16(hdr + 4, 80u);			/* total below 84 */
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, 80u, &f) ==
	   HIMG2_RX_E_SHORT, "total < 84 refused");

	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(p_strict(hdr, 12, hdr + 12, 100u, FIX_LEN, &f) ==
	   HIMG2_RX_E_AVAIL, "staged payload truncated refused");

	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 13, FIX_LEN, &f) ==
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
	CK(p_strict(hdr, 12, hdr + 12, 2000u, 1700u, &f) ==
	   HIMG2_RX_E_FRAME_LEN, "frame_len above the window refused");

	/* ---- 5b. the channel-check modes (the module param rx_chan_check) ---- */
	CK(HIMG2_CHAN_CHECK_OFF == 0 && HIMG2_CHAN_CHECK_STRICT == 1,
	   "mode constants: off 0, strict 1");

	/* a real ch-6 frame (2437 MHz) is accepted in BOTH modes */
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_OK && f.channel == 6u && f.freq == 2437u &&
	   f.channel_known == 1u, "strict: real ch-6 frame accepted (2437 MHz)");
	CK(p_off(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_OK && f.channel == 6u && f.freq == 2437u,
	   "off: real ch-6 frame accepted (2437 MHz)");

	/* the live block: the channel byte is 0 (unset) - accepted in BOTH
	 * modes as unknown with freq 0.  THIS was the bad-channel refusal. */
	memset(buf, 0, sizeof(buf));
	live_fixture(buf);
	CK(p_strict(hdr, 12, hdr + 12, 176u - 12u, 176u, &f) ==
	   HIMG2_RX_OK && f.channel == 0u && f.freq == 0u &&
	   f.channel_known == 0u,
	   "strict: live channel byte 0 accepted as unknown (freq 0)");
	CK(p_off(hdr, 12, hdr + 12, 176u - 12u, 176u, &f) ==
	   HIMG2_RX_OK && f.channel == 0u && f.channel_known == 0u,
	   "off: live channel byte 0 accepted as unknown (freq 0)");

	/* a NONZERO out-of-band byte: strict refuses "bad-channel", off accepts */
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	info[0x07] = 200u;
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_CHANNEL, "strict: nonzero out-of-band 200 refused bad-channel");
	CK(p_off(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_OK && f.freq == 0u && f.channel_known == 0u,
	   "off: nonzero out-of-band 200 accepted with freq 0");
	fixture(buf, 315u, 6u, 0xb0u, 0x00u);
	info[0x07] = 15u;			/* the 15..31 band-plan gap */
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_E_CHANNEL, "strict: channel 15 (gap) refused");
	CK(p_off(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_OK, "off: channel 15 accepted");

	/* a valid 5 GHz channel passes strict */
	fixture(buf, 315u, 36u, 0x80u, 0x00u);
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) ==
	   HIMG2_RX_OK && f.channel == 36u && f.freq == 5180u,
	   "strict: 5 GHz ch36 accepted (5180 MHz)");

	/* ---- 6. a data frame decodes too (delivery decision is the glue's) */
	fixture(buf, 315u, 6u, 0x08u, 0x02u);	/* data, FromDS */
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
	   f.type == 2u && f.fromds == 2u, "data frame type 2 decoded");
	fixture(buf, 315u, 36u, 0x80u, 0x00u);	/* beacon on ch36 */
	CK(p_strict(hdr, 12, hdr + 12, FIX_LEN - 12, FIX_LEN, &f) == 0 &&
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
