/*
 * A54 (2026-12-06) host KAT - the BA/rate-install PROVOCATION lever.
 *
 * Compiles the SAME portable BA core the kernel module compiles
 * (hi5622_ba.c with -DHI5622_BA_HOST_TEST) and asserts:
 *  1. the two vendor-exact direct-id payloads byte-for-byte:
 *       g0 0x0A ADDBA-rsp relay: type=3 subtype=1 uid16 tid status=0 BAW16
 *       at +0x0C, timeout16 at +0x10, amsdu/dialog/policy;
 *       g0 0x0B ampdu start: cmd=0, tid, value16(seq), uid16, flag;
 *  2. the uid/BAW/timeout LE encodings;
 *  3. the 12-B HCC header the BA core wraps (id at +6, tag/length left to the
 *     driver per hi5622_ba.c);
 *  4. the new rate_probe param semantics: 0 = EOPNOTSUPP/no frame
 *     (accepted-line identity), >1 = EINVAL, 1 = enabled;
 *  5. the vendor ORDER (0x0A first, then 0x0B) and fail-closed behavior
 *     (a failed first post stops the pair);
 *  6. the pre-existing ba_enable gate semantics are unchanged
 *     (0 = EOPNOTSUPP, 1 = ok, >1 = EINVAL) and gated builders stay gated.
 *
 * Host-only; no device access.
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_ba.h"

static int passed;
static int failed;

static void check(const char *name, int cond)
{
	if (cond) {
		passed++;
	} else {
		failed++;
		printf("FAIL: %s\n", name);
	}
}

/* the relay payload for uid=1, tid=0, BAW=64, timeout=0, status=0 */
static const u8 relay_ref[HI5622_BA_RELAY_PAYLOAD_LEN] = {
	0x03, 0x01, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00,
	0x00, 0x00, 0x00, 0x00, 0x40, 0x00, 0x00, 0x00,
	0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
};

/* the ampdu-start payload for tid=0, seq=0, uid=1, flag=0 */
static const u8 ampdu_ref[HI5622_BA_AMPDU_PAYLOAD_LEN] = {
	0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
};

struct probe_capture {
	unsigned int n;
	unsigned int failed_at;	/* 1-based post index to fail, 0 = none */
	u8 msg[2][HI5622_BA_RELAY_TOTAL_LEN];
	size_t len[2];
};

static int capture_post(void *ctx, const u8 *msg, size_t len)
{
	struct probe_capture *cap = ctx;

	if (cap->n >= 2u || len > sizeof(cap->msg[0]))
		return -22;
	memcpy(cap->msg[cap->n], msg, len);
	cap->len[cap->n] = len;
	cap->n++;
	if (cap->failed_at && cap->failed_at == cap->n)
		return -5;	/* -EIO */
	return 0;
}

static size_t relay_payload(u8 *payload, u16 uid, u8 tid, u16 baw, u16 to)
{
	struct hi5622_ba_params p;

	memset(&p, 0, sizeof(p));
	p.tid = tid;
	p.baw = baw;
	p.timeout_tu = to;
	return hi5622_ba_build_relay_addba_rsp(payload,
					       HI5622_BA_RELAY_PAYLOAD_LEN,
					       uid, &p);
}

int main(void)
{
	u8 payload[HI5622_BA_RELAY_PAYLOAD_LEN];
	struct hi5622_ba_params p;
	struct hi5622_ba_ops ops;
	struct probe_capture cap;
	u8 hdr[HI5622_BA_RELAY_TOTAL_LEN];
	size_t n;

	/* ---- 1. pre-existing ba_enable semantics unchanged --------------- */
	hi5622_ba_enable = 0u;
	check("ba_enable=0 -> EOPNOTSUPP",
	      hi5622_ba_check_enabled() == HI5622_BA_EOPNOTSUPP);
	check("ba_enable=0 builder still gated",
	      relay_payload(payload, 1u, 0u, 64u, 0u) == 0u);
	hi5622_ba_enable = 1u;
	check("ba_enable=1 -> ok", hi5622_ba_check_enabled() == 0);
	hi5622_ba_enable = 2u;
	check("ba_enable>1 -> EINVAL",
	      hi5622_ba_check_enabled() == HI5622_BA_EINVAL);
	hi5622_ba_enable = 0u;

	/* ---- 2. relay payload byte-exact (ba_enable=1 builder gate) ------ */
	hi5622_ba_enable = 1u;
	n = relay_payload(payload, 1u, 0u, 64u, 0u);
	check("relay payload len 32", n == HI5622_BA_RELAY_PAYLOAD_LEN);
	check("relay payload byte-exact (uid1/tid0/BAW64/timeout0)",
	      memcmp(payload, relay_ref, sizeof(relay_ref)) == 0);
	/* uid/BAW/timeout LE encodings */
	memset(&p, 0, sizeof(p));
	p.tid = 0u;
	p.baw = 64u;
	p.timeout_tu = 0x0010u;
	n = hi5622_ba_build_relay_addba_rsp(payload, sizeof(payload), 0x1234u,
					    &p);
	check("relay uid LE", n == 32u && payload[2] == 0x34u &&
	      payload[3] == 0x12u);
	check("relay BAW LE at +0x0C", n == 32u && payload[0x0c] == 0x40u &&
	      payload[0x0d] == 0x00u);
	check("relay timeout LE at +0x10", n == 32u &&
	      payload[0x10] == 0x10u && payload[0x11] == 0x00u);
	check("relay type/subtype 3/1", n == 32u && payload[0] == 0x03u &&
	      payload[1] == 0x01u);
	check("relay status 0 at +9", n == 32u && payload[9] == 0x00u);

	/* ---- 3. ampdu-start payload byte-exact --------------------------- */
	n = hi5622_ba_build_ampdu_start(payload, sizeof(payload), 0u, 0u, 1u,
					0u);
	check("ampdu payload len 8", n == HI5622_BA_AMPDU_PAYLOAD_LEN);
	check("ampdu payload byte-exact (cmd0/tid0/seq0/uid1/flag0)",
	      memcmp(payload, ampdu_ref, sizeof(ampdu_ref)) == 0);
	n = hi5622_ba_build_ampdu_start(payload, sizeof(payload), 3u, 0x1234u,
					0x5678u, 0u);
	check("ampdu tid/seq/uid LE", n == 8u && payload[1] == 0x03u &&
	      payload[2] == 0x34u && payload[3] == 0x12u &&
	      payload[4] == 0x78u && payload[5] == 0x56u);
	hi5622_ba_enable = 0u;

	/* ---- 4. the 12-B HCC header the BA core wraps -------------------- */
	memset(hdr, 0xaa, sizeof(hdr));
	hi5622_ba_wrap_h2d(hdr, HI5622_BA_RELAY_PAYLOAD_LEN,
			   HI5622_BA_H2D_BA_RELAY, 0u, 0u, 0u);
	check("wrap 0x0A: len 44", 12u + HI5622_BA_RELAY_PAYLOAD_LEN == 44u);
	check("wrap 0x0A: id at +6", hdr[6] == HI5622_BA_H2D_BA_RELAY);
	check("wrap 0x0A: chip/fa/dst zero", hdr[2] == 0u && hdr[3] == 0u &&
	      hdr[9] == 0u);
	check("wrap 0x0A: tag/total left to the driver (zero)",
	      hdr[10] == 0u && hdr[11] == 0u && hdr[4] == 0u && hdr[5] == 0u);
	hi5622_ba_wrap_h2d(hdr, HI5622_BA_AMPDU_PAYLOAD_LEN,
			   HI5622_BA_H2D_AMPDU_TX, 0u, 0u, 0u);
	check("wrap 0x0B: len 20 and id", 12u + 8u == 20u &&
	      hdr[6] == HI5622_BA_H2D_AMPDU_TX);

	/* ---- 5. rate_probe param semantics ------------------------------- */
	hi5622_rate_probe = 0u;
	memset(&cap, 0, sizeof(cap));
	memset(&ops, 0, sizeof(ops));
	ops.ctx = &cap;
	ops.post_h2d = capture_post;
	check("rate_probe=0 -> EOPNOTSUPP",
	      hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u) ==
		      HI5622_BA_EOPNOTSUPP);
	check("rate_probe=0 posts nothing", cap.n == 0u);
	hi5622_rate_probe = 3u;
	check("rate_probe>2 -> EINVAL",
	      hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u) ==
		      HI5622_BA_EINVAL);
	check("rate_probe>2 posts nothing", cap.n == 0u);

	/* ---- 6. order + payloads + uid/BAW at rate_probe=1 --------------- */
	hi5622_rate_probe = 1u;
	memset(&cap, 0, sizeof(cap));
	check("probe rc 0", hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u) == 0);
	check("probe posts two frames", cap.n == 2u);
	check("probe order: 0x0A first",
	      cap.n == 2u && cap.len[0] == 44u &&
	      cap.msg[0][6] == HI5622_BA_H2D_BA_RELAY);
	check("probe 0x0A payload byte-exact",
	      cap.n == 2u &&
	      memcmp(cap.msg[0] + HI5622_BA_HDR_LEN, relay_ref, 0x12u) == 0 &&
	      cap.msg[0][HI5622_BA_HDR_LEN + 0x12u] == 0x01u &&
	      memcmp(cap.msg[0] + HI5622_BA_HDR_LEN + 0x13u, relay_ref + 0x13u,
		     sizeof(relay_ref) - 0x13u) == 0);
	check("probe order: 0x0B second",
	      cap.n == 2u && cap.len[1] == 20u &&
	      cap.msg[1][6] == HI5622_BA_H2D_AMPDU_TX);
	check("probe 0x0B payload byte-exact",
	      cap.n == 2u &&
	      memcmp(cap.msg[1] + HI5622_BA_HDR_LEN, ampdu_ref,
		     sizeof(ampdu_ref)) == 0);
	memset(&cap, 0, sizeof(cap));
	check("probe uid 0x1234 rc 0",
	      hi5622_ba_rate_probe(&ops, 0x1234u, 2u, 64u, 0u) == 0);
	check("probe uid LE in 0x0A",
	      cap.n == 2u && cap.msg[0][12 + 2] == 0x34u &&
	      cap.msg[0][12 + 3] == 0x12u);
	check("probe tid in 0x0A/0x0B",
	      cap.n == 2u && cap.msg[0][12 + 7] == 2u &&
	      cap.msg[1][12 + 1] == 2u);
	check("probe uid LE in 0x0B",
	      cap.n == 2u && cap.msg[1][12 + 4] == 0x34u &&
	      cap.msg[1][12 + 5] == 0x12u);

	/* ---- 7. fail-closed: a failed 0x0A stops the pair ---------------- */
	memset(&cap, 0, sizeof(cap));
	cap.failed_at = 1u;
	check("probe first-post failure propagates",
	      hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u) == -5);
	check("probe fail-closed: only one post", cap.n == 1u);
	/* a failed second post returns the error but the first was sent */
	memset(&cap, 0, sizeof(cap));
	cap.failed_at = 2u;
	check("probe second-post failure propagates",
	      hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u) == -5);
	check("probe second-post: two attempts", cap.n == 2u);

	/* ---- 8. invalid probe arguments ---------------------------------- */
	memset(&cap, 0, sizeof(cap));
	check("probe bad tid rejected",
	      hi5622_ba_rate_probe(&ops, 1u, 8u, 64u, 0u) ==
		      HI5622_BA_EINVAL);
	check("probe bad baw rejected",
	      hi5622_ba_rate_probe(&ops, 1u, 0u, 0u, 0u) ==
		      HI5622_BA_EINVAL);
	check("probe missing callback rejected",
	      hi5622_ba_rate_probe(NULL, 1u, 0u, 64u, 0u) ==
		      HI5622_BA_EINVAL);

	printf("A54 rate-probe KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
