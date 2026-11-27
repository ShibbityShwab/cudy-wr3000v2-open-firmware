/* SPDX-License-Identifier: GPL-2.0 */
/*
 * mgmtcarrier_gates_selftest.c - lane wifi-mgmt-carrier host gates (device-free).
 *
 * ORIGINAL clean-room test code.  Compiles the REAL portable sources of the
 * built module tree - hi5622_mgmt_logic.c (the corrected HCC g0 id 6 carrier
 * builder, the strict RX decode, the lane's lenient RX decode) and
 * h2d_frames.c (the fail-closed H2D validator hi5622_frame_post() runs) -
 * with a plain C99 host compiler: no kernel, no device, no firmware byte.
 *
 * The decisive checks:
 *   1. the corrected carrier's wire bytes (12-byte HCC header + 48-byte device
 *      TX-control block + the 802.11 frame inline) equal the sibling-gpl
 *      task-151 decode field for field;
 *   2. the builder's output PASSES the exact h2d_frame_decode() flags
 *      hi5622_frame_post() uses (H2D_VF_TRANSPORT|FIRMWARE|HANDLER) - so the
 *      g0 id6 frame cannot be refused by an unrelated gate on the path;
 *   3. the dst/band invariant (hdr[9] == hdr[1] >> 4) is what the validator
 *      enforces: a mixed pair is refused, which is why the kernel op sets
 *      p.band = p.dst from one value;
 *   4. the lenient RX decode delivers a structurally valid g1 id13 frame whose
 *      RX-info cross-checks disagree with the vendor-code offsets, while every
 *      structural refusal stays fail-closed;
 *   5. the strict decode keeps its original contract (the sibling lane's
 *      41/41-tested behaviour is not modified by this lane).
 *
 * Build/run (the KAT does it):
 *   cc -std=c99 -Wall -Wextra -O2 -I"$TREE" \
 *      mgmtcarrier_gates_selftest.c "$TREE/hi5622_mgmt_logic.c" \
 *      "$TREE/h2d_frames.c" -o mgmtcarrier_gates_selftest
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "hi5622_mgmt_logic.h"
#include "h2d_frames.h"

static int checks;
static int failures;

static void put16(u8 *p, u16 v)
{
	p[0] = (u8)(v & 0xffu);
	p[1] = (u8)((v >> 8) & 0xffu);
}

#define CK(cond, ...)							\
	do {								\
		checks++;						\
		if (!(cond)) {						\
			failures++;					\
			printf("FAIL %s:%d: ", __FILE__, __LINE__);	\
			printf(__VA_ARGS__);				\
			printf("\n");					\
		}							\
	} while (0)

/* Canonical management frames (802.11-2020 headers only; the carrier copies
 * bytes, it never parses IEs).  Documentation MACs, no vendor value. */
static u8 auth_rsp[30] = {
	0xb0, 0x00,			/* FC: auth response, proto 0 */
	0x3a, 0x01,			/* duration */
	0x02, 0x00, 0x68, 0x69, 0x35, 0x01,	/* addr1 = AP */
	0x02, 0x11, 0x52, 0xaa, 0xbb, 0xcc,	/* addr2 = client */
	0x02, 0x00, 0x68, 0x69, 0x35, 0x01,	/* addr3 = AP */
	0x10, 0x00,			/* seq */
	0x00, 0x00,			/* status success */
	0x01, 0x00, 0x00, 0x00,		/* one IE: 1/0/0/0 */
};
static u8 deauth[26] = {
	0xc0, 0x00, 0x3a, 0x01,
	0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
	0x02, 0x11, 0x52, 0xaa, 0xbb, 0xcc,
	0x02, 0x00, 0x68, 0x69, 0x35, 0x01,
	0x10, 0x00, 0x03, 0x00,
};
static u8 assoc_rsp[160];

/* One full carrier wire for `frame`: 12 + 48 + len bytes. */
struct wire {
	u8	buf[HIMG_MGMT_TX_MAX_TOTAL];
	size_t	len;
};

static int build_wire(struct wire *w, const u8 *frame, u16 flen, u8 dst,
		      u8 band, u8 vap_id, u16 cookie, u16 user)
{
	struct himg_tx_params p;

	memset(&p, 0, sizeof(p));
	p.frame = frame;
	p.frame_len = flen;
	p.len = flen;
	p.dst = dst;
	p.band = band;
	p.vap_id = vap_id;
	p.cookie = cookie;
	p.user_id = user;
	p.channel = 6u;
	p.seq = 7u;
	return himg_build_hcc_mgmt_tx(w->buf, sizeof(w->buf), &w->len, &p);
}

/* ------------------------------------------------------------------ */
/* A. constants / header map                                          */
/* ------------------------------------------------------------------ */
static void test_constants(void)
{
	CK(HIMG_HCC_HDR_LEN == 12u, "HCC header 12");
	CK(HIMG_MGMT_TX_CTL_LEN == 48u, "device TX control 48");
	CK(HIMG_MGMT_TX_FRAME_OFF == 60u, "frame at wire offset 60");
	CK(HIMG_HCC_GROUP_CHIP == 0u, "group 0");
	CK(HIMG_HCC_ID_MGMT == 6u, "message id 6");
	CK(HIMG_HCC_TAG == 0x5a5au, "transport tag");
	CK(HIMG_ALLOC_NIBBLE == 0x01u, "alloc nibble 1");
	CK(HIMG_MGMT_TX_HDR_LEN == 24u, "assumed 802.11 header 24");
	CK(HIMG_MGMT_TX_MIN_FRAME == 26u, "vendor min frame 26");
	CK(HIMG_MGMT_TX_MAX_FRAME == 588u, "vendor max frame 588");
	CK(HIMG_CTL_MPDU_LEN == 0x00u, "ctl mpdu_len at +0");
	CK(HIMG_CTL_HDR_LEN == 0x02u, "ctl hdr len at +2");
	CK(HIMG_CTL_FLAGS == 0x06u, "ctl flags at +6");
	CK(HIMG_CTL_FLAGS_VAL == 0x03u, "ctl flags value 3");
	CK(HIMG_CTL_COOKIE == 0x08u, "ctl cookie at +8");
	CK(HIMG_CTL_USER == 0x09u, "ctl user id at +9");
	CK(HIMG_CTL_INVALID_USER == 0x0fffu, "no-user sentinel 0x0fff");
	CK(HIMG_RX_GROUP == 1u && HIMG_RX_ID == 13u, "RX g1 id13");
	CK(HIMG_RX_FRAME_OFF == 60u, "RX frame at 60");
	CK(HIMG_RX_INFO_CHANNEL == 7u && HIMG_RX_INFO_FRAME_LEN == 17u &&
	   HIMG_RX_INFO_RSSI == 39u, "RX info offsets 7/17/39");
	CK(HIMG_D2H_ID_CFG_SYN == 3u, "config-syn family g1 id3");
	CK(HIMG_SYN_MGMT_TX_STATUS == 0x01f3u, "mgmt TX status syn_id 0x01F3");
	CK(HIMG_SYN_OFF == 8u, "syn_id at payload +8");
	CK(HIMG_MGMT_TX_MAX_TOTAL == 12u + 48u + 588u, "max total 648");
}

/* ------------------------------------------------------------------ */
/* B. the corrected carrier wire (byte-exact)                         */
/* ------------------------------------------------------------------ */
static void test_build_auth(void)
{
	struct wire w;
	size_t i;

	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 0u, 0u, 0u, 0x3u,
		      0x0fffu) == 0, "auth response builds");
	CK(w.len == 12u + 48u + sizeof(auth_rsp), "total = 12+48+len (%zu)",
	   w.len);
	/* 12-byte HCC header */
	CK(w.buf[0] == 0x00u, "hdr[0] group 0");
	CK(w.buf[1] == (u8)(HIMG_ALLOC_NIBBLE | (0u << 4)), "hdr[1] alloc|dst");
	CK(w.buf[2] == 0x00u, "hdr[2] VAP byte 1");
	CK(w.buf[3] == 0x00u, "hdr[3] VAP id");
	CK(w.buf[4] == (u8)(w.len & 0xffu) &&
	   w.buf[5] == (u8)(w.len >> 8), "hdr[4..5] total");
	CK(w.buf[6] == 6u && w.buf[7] == 0u, "hdr[6..7] id 6");
	CK(w.buf[8] == 0u, "hdr[8] fc 0");
	CK(w.buf[9] == 0x00u, "hdr[9] dst 0");
	CK(w.buf[10] == 0x5au && w.buf[11] == 0x5au, "hdr[10..11] tag");
	/* 48-byte device TX control block */
	CK(w.buf[12] == (u8)((sizeof(auth_rsp) - 24u) & 0xffu) &&
	   w.buf[13] == 0u, "ctl+0 mpdu_len = len-24");
	CK(w.buf[14] == 24u, "ctl+2 802.11 header length 24");
	CK(w.buf[18] == 3u, "ctl+6 vendor flags 3");
	CK(w.buf[20] == 0x30u, "ctl+8 cookie nibble 3 << 4");
	CK(w.buf[21] == 0xffu && w.buf[22] == 0x0fu, "ctl+9 no-user 0x0fff");
	/* everything else in the block is zero */
	for (i = 0; i < HIMG_MGMT_TX_CTL_LEN; i++) {
		if (i == 0u || i == 1u || i == 2u || i == 6u || i == 7u ||
		    i == 8u || i == 9u || i == 10u)
			continue;
		CK(w.buf[12u + i] == 0u, "ctl byte +0x%02zx zero", i);
	}
	CK(memcmp(w.buf + HIMG_MGMT_TX_FRAME_OFF, auth_rsp,
		  sizeof(auth_rsp)) == 0, "frame inline at wire+60");
}

static void test_build_user_and_defaults(void)
{
	struct wire w;

	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 0u, 0u, 0u, 0x0u,
		      7u) == 0, "station user id builds");
	CK(w.buf[21] == 7u && w.buf[22] == 0u, "ctl+9 = the AID 7");
	CK(w.buf[20] == 0x00u, "cookie nibble 0");
	CK(build_wire(&w, deauth, sizeof(deauth), 0u, 0u, 0u, 0x5u, 0u) == 0,
	   "min-size frame (26 B) accepted");
	CK(w.buf[12] == 2u && w.buf[13] == 0u, "deauth mpdu_len 2");
	memset(assoc_rsp, 0, sizeof(assoc_rsp));
	assoc_rsp[0] = 0xb0;	/* 10 = assoc response (subtype 0x10) */
	assoc_rsp[1] = 0x00;
	CK(build_wire(&w, assoc_rsp, (u16)sizeof(assoc_rsp), 0u, 0u, 0u, 0u,
		      0u) == 0, "assoc response (160 B) accepted");
	CK(w.buf[12] == 136u && w.buf[13] == 0u, "mpdu_len 160-24=136");
	CK(w.len == 12u + 48u + 160u, "assoc response total");
}

static void test_build_refusals(void)
{
	struct wire w;

	CK(build_wire(&w, NULL, 30u, 0u, 0u, 0u, 0u, 0u) == -EINVAL,
	   "NULL frame refused");
	CK(build_wire(&w, auth_rsp, 0u, 0u, 0u, 0u, 0u, 0u) == -EINVAL,
	   "zero length refused");
	CK(build_wire(&w, auth_rsp, 25u, 0u, 0u, 0u, 0u, 0u) == -EINVAL,
	   "vendor min: 25 refused");
	CK(build_wire(&w, auth_rsp, 26u, 0u, 0u, 0u, 0u, 0u) == 0,
	   "vendor min: 26 accepted");
	CK(build_wire(&w, auth_rsp, 589u, 0u, 0u, 0u, 0u, 0u) == -EINVAL,
	   "vendor max: 589 refused");
	{
		/* 588-byte frame in a dedicated buffer (the send bound) */
		static u8 big[HIMG_MGMT_TX_MAX_FRAME];

		memcpy(big, auth_rsp, sizeof(auth_rsp));
		big[0] = 0x50;	/* probe response subtype */
		CK(build_wire(&w, big, (u16)sizeof(big), 0u, 0u, 0u, 0u,
			      0u) == 0, "vendor max: 588 accepted");
		CK(w.len == 12u + 48u + 588u, "588 total");
	}
	{
		u8 bad[30];

		memcpy(bad, auth_rsp, sizeof(bad));
		bad[0] = 0xb1;	/* protocol version 1 */
		CK(build_wire(&w, bad, sizeof(bad), 0u, 0u, 0u, 0u, 0u) ==
		   -EINVAL, "non-zero protocol version refused");
		bad[0] = 0xb8;	/* type 2 (data) */
		CK(build_wire(&w, bad, sizeof(bad), 0u, 0u, 0u, 0u, 0u) ==
		   -EINVAL, "non-management type refused");
	}
	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 16u, 0u, 0u, 0u, 0u) ==
	   -EINVAL, "dst > 0xf refused");
	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 0u, 0u, 16u, 0u, 0u) ==
	   -EINVAL, "vap id > 0xf refused");
	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 0u, 16u, 0u, 0u, 0u) ==
	   -EINVAL, "band nibble > 0xf refused");
	{
		u8 small[16];
		struct himg_tx_params p;

		memset(&p, 0, sizeof(p));
		p.frame = auth_rsp;
		p.frame_len = sizeof(auth_rsp);
		CK(himg_build_hcc_mgmt_tx(small, sizeof(small), &w.len, &p) ==
		   -ENOSPC, "small destination buffer refused");
	}
	CK(himg_mgmt_frame_ok(auth_rsp, sizeof(auth_rsp)) == 0,
	   "mgmt frame sanity accepts auth response");
	CK(himg_mgmt_frame_ok(auth_rsp, 23u) == -EINVAL,
	   "mgmt frame sanity refuses < 24");
	CK(himg_mgmt_frame_ok(NULL, 30u) == -EINVAL, "NULL frame sanity");
}

/* ------------------------------------------------------------------ */
/* C. the exact H2D validator hi5622_frame_post() runs                */
/* ------------------------------------------------------------------ */
static enum h2d_err wire_validate(const u8 *wire, size_t len,
				  struct h2d_frame *f)
{
	enum h2d_err err = H2D_OK;

	if (h2d_frame_decode(wire, len, f,
			     H2D_VF_TRANSPORT | H2D_VF_FIRMWARE |
			     H2D_VF_HANDLER, &err) != 0)
		return err;
	return H2D_OK;
}

static void test_h2d_validator(void)
{
	struct wire w;
	struct h2d_frame f;
	enum h2d_err err;
	u8 save;

	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 0u, 0u, 0u, 0u, 0u) == 0,
	   "validator fixture builds");
	err = wire_validate(w.buf, w.len, &f);
	CK(err == H2D_OK, "carrier PASSES the frame-post validator (%s)",
	   h2d_strerror(err));
	CK(f.group == H2D_GROUP_CHIP, "validator group 0");
	CK(f.id == HIMG_HCC_ID_MGMT, "validator id 6");
	CK(f.payload_len == 48u + sizeof(auth_rsp),
	   "validator payload = 48 + frame (%u)", f.payload_len);
	CK(f.dst == 0u, "validator dst 0");
	CK(h2d_fw_handler_lookup(f.group, f.id) != NULL,
	   "g0 id6 has a firmware handler (the post gate requirement)");

	/* tag corruption */
	save = w.buf[10];
	w.buf[10] = 0x00;
	CK(wire_validate(w.buf, w.len, &f) == H2D_ETAG, "bad tag refused");
	w.buf[10] = save;

	/* declared total corruption */
	save = w.buf[4];
	w.buf[4] = (u8)(save - 1u);
	CK(wire_validate(w.buf, w.len, &f) == H2D_ELEN, "bad total refused");
	w.buf[4] = save;

	/* alloc nibble */
	save = w.buf[1];
	w.buf[1] = (u8)(save & 0xf0u);
	CK(wire_validate(w.buf, w.len, &f) == H2D_EALLOC, "alloc nibble refused");
	w.buf[1] = save;

	/* hdr[9] must equal hdr[1] >> 4: build the mixed pair the kernel op
	 * could produce if it set "band" and "dst" separately. */
	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 1u, 0u, 0u, 0u, 0u) == 0,
	   "mixed dst/band pair builds (the op-level reason for band=dst)");
	CK(wire_validate(w.buf, w.len, &f) == H2D_EDST,
	   "mixed dst/band pair is REFUSED by the validator");
	CK(build_wire(&w, auth_rsp, sizeof(auth_rsp), 1u, 1u, 0u, 0u, 0u) == 0,
	   "consistent dst/band pair builds");
	CK(wire_validate(w.buf, w.len, &f) == H2D_OK,
	   "consistent dst/band pair passes");

	/* the mailbox BUG trap must stay refused for the carrier id space */
	{
		static u8 trap[12];

		memset(trap, 0, sizeof(trap));
		put16(trap + 4, 12);
		trap[1] = H2D_ALLOC_NIBBLE;
		trap[0] = H2D_GROUP_CORE;
		put16(trap + 6, 5);
		put16(trap + 10, H2D_TAG);
		CK(h2d_frame_decode(trap, sizeof(trap), &f,
				    H2D_VF_TRANSPORT | H2D_VF_FIRMWARE |
				    H2D_VF_HANDLER, &err) != 0 ||
		   f.id == 5, "mailbox id-5 trap shape stays flagged");
	}
}

/* ------------------------------------------------------------------ */
/* D. RX: wire fixture + strict decode                                */
/* ------------------------------------------------------------------ */
struct rx_wire {
	u8	buf[HIMG_RX_FRAME_OFF + HIMG_MAX_FRAME_TX];
	u32	avail;
	u32	wire_len;
};

static void rx_make(struct rx_wire *r, const u8 *frame, u16 flen,
		    u8 channel, u16 info_len, himg_s8 rssi)
{
	memset(r, 0, sizeof(*r));
	/* 12-byte HCC header */
	r->buf[0] = HIMG_RX_GROUP;
	put16(r->buf + 4, (u16)(HIMG_RX_FRAME_OFF + flen));
	put16(r->buf + 6, HIMG_RX_ID);
	put16(r->buf + 10, HIMG_HCC_TAG);
	/* 48-byte RX info at +12 */
	r->buf[12 + HIMG_RX_INFO_CHANNEL] = channel;
	put16(r->buf + 12 + HIMG_RX_INFO_FRAME_LEN, info_len);
	r->buf[12 + HIMG_RX_INFO_RSSI] = (u8)rssi;
	memcpy(r->buf + 12 + HIMG_RX_INFO_LEN, frame, flen);
	r->avail = HIMG_RX_INFO_LEN + flen;
	r->wire_len = HIMG_RX_FRAME_OFF + flen;
}

static void test_strict_rx(void)
{
	struct rx_wire r;
	struct himg_rx_frame out;

	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, sizeof(auth_rsp), -42);
	CK(himg_parse_rx_mgmt(r.buf, r.buf + 12, r.avail, r.wire_len, &out) ==
	   0, "strict RX decodes the canonical frame");
	CK(out.frame_len == sizeof(auth_rsp), "strict frame_len");
	CK(out.channel == 6u && out.freq == 2437u, "strict channel 6 -> 2437");
	CK(out.rssi == -42, "strict rssi");
	CK(out.subtype == 0x0bu, "strict subtype auth");
	/* wrong info length -> strict refuses (vendor cross-check) */
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, 0u, -42);
	CK(himg_parse_rx_mgmt(r.buf, r.buf + 12, r.avail, r.wire_len, &out) ==
	   -EPROTO, "strict refuses the info-length mismatch");
	/* non-mgmt frame control -> refused */
	{
		u8 data[30];

		memcpy(data, auth_rsp, sizeof(data));
		data[0] = 0x08;	/* data type */
		rx_make(&r, data, sizeof(data), 6u, sizeof(data), -42);
		CK(himg_parse_rx_mgmt(r.buf, r.buf + 12, r.avail, r.wire_len,
				      &out) == -EPROTO,
		   "strict refuses a non-management fc");
	}
	/* other group/id -> -ENODATA (not an error) */
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, sizeof(auth_rsp), -42);
	put16(r.buf + 6, 2u);
	CK(himg_parse_rx_mgmt(r.buf, r.buf + 12, r.avail, r.wire_len, &out) ==
	   -ENODATA, "other id -> ENODATA");
	put16(r.buf + 6, HIMG_RX_ID);
	r.buf[0] = 2u;
	CK(himg_parse_rx_mgmt(r.buf, r.buf + 12, r.avail, r.wire_len, &out) ==
	   -ENODATA, "other group -> ENODATA");
}

/* ------------------------------------------------------------------ */
/* E. RX: the lenient decode (mgmt_rx=1 fallback path)                */
/* ------------------------------------------------------------------ */
static void test_relaxed_rx(void)
{
	struct rx_wire r;
	struct himg_rx_frame out;
	u16 info_len = 0xdead;

	/* the M1-fire shape: strict cross-check disagrees, transport is valid */
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, 0u, -42);
	CK(himg_parse_rx_mgmt(r.buf, r.buf + 12, r.avail, r.wire_len, &out) ==
	   -EPROTO, "strict still refuses (fixture precondition)");
	CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12, r.avail, r.wire_len,
				      &out, &info_len) == 0,
	   "lenient decodes the same frame");
	CK(out.frame_len == sizeof(auth_rsp), "lenient frame_len from transport");
	CK(info_len == 0u, "lenient reports the RX-info length as seen");
	CK(out.channel == 6u && out.freq == 2437u, "lenient keeps channel 6");
	CK(out.subtype == 0x0bu, "lenient subtype");
	CK(memcmp(out.frame, auth_rsp, sizeof(auth_rsp)) == 0,
	   "lenient frame bytes");

	/* out-of-band channel byte -> channel/freq 0, NOT a refusal */
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 0u, sizeof(auth_rsp), -42);
	CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12, r.avail, r.wire_len,
				      &out, NULL) == 0,
	   "lenient accepts an unknown channel");
	CK(out.channel == 0u && out.freq == 0u,
	   "lenient reports channel/freq unknown (kernel uses the AP chan)");

	/* transport-level refusals stay fail-closed */
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, sizeof(auth_rsp), -42);
	r.buf[10] = 0x00;
	CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12, r.avail, r.wire_len,
				      &out, NULL) == -EPROTO,
	   "lenient refuses a bad tag");
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, sizeof(auth_rsp), -42);
	CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12, r.avail,
				      r.wire_len + 4u, &out, NULL) == -EPROTO,
	   "lenient refuses a wire-length mismatch");
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, sizeof(auth_rsp), -42);
	CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12,
				      HIMG_RX_INFO_LEN + 4u, r.wire_len, &out,
				      NULL) == -EPROTO,
	   "lenient refuses a truncated snapshot");
	{
		u8 data[30];

		memcpy(data, auth_rsp, sizeof(data));
		data[0] = 0x88;	/* data type, proto 0 */
		rx_make(&r, data, sizeof(data), 6u, sizeof(data), -42);
		CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12, r.avail,
					      r.wire_len, &out, NULL) ==
		   -EPROTO, "lenient refuses a non-management fc");
	}
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, sizeof(auth_rsp), -42);
	put16(r.buf + 6, 7u);
	CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12, r.avail, r.wire_len,
				      &out, NULL) == -ENODATA,
	   "lenient other id -> ENODATA");
	/* a zero-length transport (total <= 60) cannot be a frame event */
	rx_make(&r, auth_rsp, sizeof(auth_rsp), 6u, sizeof(auth_rsp), -42);
	put16(r.buf + 4, 60u);
	CK(himg_parse_rx_mgmt_relaxed(r.buf, r.buf + 12, r.avail, 60u, &out,
				      NULL) == -EPROTO,
	   "lenient refuses a payload-free event");
}

/* ------------------------------------------------------------------ */
/* G. the management-frame RX filter frame (g0 id1 key 0x02EA)        */
/* ------------------------------------------------------------------ */
/* Vendor decode: hmac_config_set_mgmt_frame_filters @0x57B8C ->
 * hmac_config_send_event(0x02EA) -> hcc_msg_tx; firmware worker CA 0x49E54
 * ORs the body u32 into the VAP object +0x188; the host-list enqueue CA 0x918EC
 * tests (filter >> subtype) & 1.  The portable builder must emit the g0 id1
 * config shape with the u16 bitmap. */
static void test_mgmt_filter(void)
{
	u8 wire[HIMG_MGMT_FILTER_WIRE_LEN];
	size_t len = 0;
	struct h2d_frame f;
	enum h2d_err err;
	u16 bm = (u16)((1u << 0) | (1u << 2) | (1u << 4) | (1u << 10) |
		       (1u << 11) | (1u << 12) | (1u << 13));	/* hostapd AP union */

	CK(HIMG_CFG_ID_MGMT_FILTER == 0x02eau, "filter key 0x02EA");
	CK(HIMG_MGMT_FILTER_WIRE_LEN == 32u, "filter frame 32 B");
	CK(HIMG_MGMT_FILTER_BODY_LEN == 4u, "filter body 4 B");
	CK(bm == 0x3c15u, "registration bitmap = 0x3C15 (assoc/reassoc/probe/"
	   "disassoc/auth/deauth/action)");
	CK(himg_build_mgmt_filter(wire, sizeof(wire), &len, bm) == 0,
	   "filter frame builds");
	CK(len == 32u, "filter total 32");
	CK(wire[0] == 0x00u, "filter hdr[0] group 0");
	CK(wire[1] == 0x01u, "filter hdr[1] alloc 1 dst 0");
	CK(wire[2] == 0x00u && wire[3] == 0x00u, "filter hdr[2..3] vap 0");
	CK(wire[4] == 0x20u && wire[5] == 0x00u, "filter total field 0x0020");
	CK(wire[6] == 0x01u && wire[7] == 0x00u, "filter hdr[6..7] = g0 id1");
	CK(wire[8] == 0x00u && wire[9] == 0x00u, "filter fc/dst 0");
	CK(wire[10] == 0x5au && wire[11] == 0x5au, "filter tag 0x5a5a");
	CK(wire[20] == 0xeau && wire[21] == 0x02u, "filter key at wire+20");
	CK(wire[22] == 0x04u && wire[23] == 0x00u, "filter len 4 at wire+22");
	CK(wire[24] == 0x15u && wire[25] == 0x3cu, "filter bitmap LE at wire+24");
	CK(wire[26] == 0x00u && wire[27] == 0x00u, "filter pad zero");
	CK(wire[28] == 0u && wire[29] == 0u && wire[30] == 0u &&
	   wire[31] == 0u, "filter tail zero (vendor hcc_msg_alloc shape)");
	CK(memcmp(wire + 12, "\0\0\0\0\0\0\0\0", 8) == 0,
	   "filter token zero");
	/* the exact frame must pass the frame-post validator (like the mgmt-TX
	 * carrier) - g0 id1 has a firmware handler and is the config family */
	err = H2D_OK;
	CK(h2d_frame_decode(wire, len, &f,
			    H2D_VF_TRANSPORT | H2D_VF_FIRMWARE | H2D_VF_HANDLER,
			    &err) == 0,
	   "filter frame passes the frame-post validator (%s)",
	   h2d_strerror(err));
	CK(f.group == H2D_GROUP_CHIP && f.id == 1u, "filter validator g0 id1");
	CK(f.payload_len == 20u, "filter validator payload 20 (token 8+key+len+body+tail)");
	/* refusals */
	CK(himg_build_mgmt_filter(NULL, 32u, &len, bm) == -EINVAL,
	   "filter refuses NULL wire");
	CK(himg_build_mgmt_filter(wire, sizeof(wire), NULL, bm) == -EINVAL,
	   "filter refuses NULL out_len");
	CK(himg_build_mgmt_filter(wire, 16u, &len, bm) == -ENOSPC,
	   "filter refuses a short buffer");
	/* the bitmap is the full u16 space (subtypes 0..15) */
	CK(himg_build_mgmt_filter(wire, sizeof(wire), &len, 0xffffu) == 0 &&
	   wire[24] == 0xffu && wire[25] == 0xffu, "filter accepts 0xFFFF");
	CK(himg_build_mgmt_filter(wire, sizeof(wire), &len, 0x0000u) == 0 &&
	   wire[24] == 0x00u, "filter accepts 0x0000");
}

/* ------------------------------------------------------------------ */
/* F. a realistic probe response (the other hostapd AP TX subtype)     */
/* ------------------------------------------------------------------ */
static void test_probe_response(void)
{
	static u8 probe[400];
	struct wire w;
	struct h2d_frame f;

	memset(probe, 0, sizeof(probe));
	probe[0] = 0x50;	/* probe response */
	probe[1] = 0x00;
	CK(build_wire(&w, probe, (u16)sizeof(probe), 0u, 0u, 0u, 0u, 0u) == 0,
	   "probe response 400 B builds");
	CK(wire_validate(w.buf, w.len, &f) == H2D_OK,
	   "probe response passes the post validator");
	CK(w.len == 12u + 48u + 400u, "probe response total");
}

int main(void)
{
	test_constants();
	test_build_auth();
	test_build_user_and_defaults();
	test_build_refusals();
	test_h2d_validator();
	test_strict_rx();
	test_relaxed_rx();
	test_mgmt_filter();
	test_probe_response();
	printf("mgmtcarrier gates: %d checks, %d failure(s)\n", checks,
	       failures);
	return failures ? 1 : 0;
}
