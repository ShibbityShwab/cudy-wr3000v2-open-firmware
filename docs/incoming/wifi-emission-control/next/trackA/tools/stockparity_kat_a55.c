/*
 * A55 (2026-12-07) host KAT - the F5b probe-body parity (AMSDU bit) + the
 * rate_probe=1/2 semantics + the W3B-ext row extraction/formatting.
 *
 * Compiles the SAME portable units the kernel module compiles:
 *   hi5622_ba.c (HI5622_BA_HOST_TEST), h2d_send_logic.c (+ h2d_frames/hcc_core)
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_ba.h"
#include "h2d_send_logic.h"

static int passed, failed;
static void check(const char *n, int c)
{
	if (c) passed++; else { failed++; printf("FAIL: %s\n", n); }
}

struct cap {
	unsigned int n;
	u8 msg[2][64];
	size_t len[2];
};

static int cap_post(void *ctx, const u8 *msg, size_t len)
{
	struct cap *c = ctx;

	if (c->n >= 2u || len > sizeof(c->msg[0]))
		return -22;
	memcpy(c->msg[c->n], msg, len);
	c->len[c->n] = len;
	c->n++;
	return 0;
}

static void test_probe(void)
{
	struct hi5622_ba_ops ops;
	struct cap cap;
	unsigned int once;
	int n;

	memset(&ops, 0, sizeof(ops));
	ops.ctx = &cap;
	ops.post_h2d = cap_post;

	/* rate_probe=2: install-only 0x0A, AMSDU bit set (vendor parity) */
	hi5622_rate_probe = 2u;
	memset(&cap, 0, sizeof(cap));
	n = hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u);
	check("p2 rc 0", n == 0);
	check("p2 one post (no 0x0B)", cap.n == 1u);
	check("p2 post is 0x0A 44 B", cap.n == 1u && cap.len[0] == 44u &&
	      cap.msg[0][6] == HI5622_BA_H2D_BA_RELAY);
	check("p2 relay payload[0]=3/[1]=1", cap.n == 1u &&
	      cap.msg[0][12] == 0x03u && cap.msg[0][13] == 0x01u);
	check("p2 AMSDU bit payload[0x12]=1", cap.n == 1u &&
	      cap.msg[0][12 + 0x12] == 0x01u);
	check("p2 uid LE", cap.n == 1u && cap.msg[0][12 + 2] == 0x01u &&
	      cap.msg[0][12 + 3] == 0x00u);
	check("p2 tid 0", cap.n == 1u && cap.msg[0][12 + 7] == 0u);
	check("p2 BAW 64 LE", cap.n == 1u && cap.msg[0][12 + 0x0c] == 0x40u);

	/* rate_probe=1: full pair, same AMSDU bit */
	hi5622_rate_probe = 1u;
	memset(&cap, 0, sizeof(cap));
	n = hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u);
	check("p1 rc 0", n == 0);
	check("p1 pair order/len", cap.n == 2u && cap.len[0] == 44u &&
	      cap.len[1] == 20u && cap.msg[1][6] == HI5622_BA_H2D_AMPDU_TX);
	check("p1 AMSDU bit set", cap.n == 2u && cap.msg[0][12 + 0x12] == 1u);

	/* 0 = inert; >2 = EINVAL; one-shot forms */
	hi5622_rate_probe = 0u;
	memset(&cap, 0, sizeof(cap));
	check("p0 EOPNOTSUPP", hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u) ==
	      HI5622_BA_EOPNOTSUPP && cap.n == 0u);
	hi5622_rate_probe = 3u;
	memset(&cap, 0, sizeof(cap));
	check("p3 EINVAL", hi5622_ba_rate_probe(&ops, 1u, 0u, 64u, 0u) ==
	      HI5622_BA_EINVAL && cap.n == 0u);
	hi5622_rate_probe = 2u;
	once = 0u;
	memset(&cap, 0, sizeof(cap));
	check("once p2 rc 0", hi5622_ba_rate_probe_once(&once, &ops, 1u, 0u, 64u, 0u) == 0);
	check("once p2 one post", cap.n == 1u && once == 1u);
	check("once second -> EALREADY", hi5622_ba_rate_probe_once(&once, &ops, 1u, 0u, 64u, 0u) == HI5622_BA_EALREADY && cap.n == 1u);
	hi5622_rate_probe = 0u;
}

static void test_ext(void)
{
	struct hi5622_w3b_ext e;
	char buf[400];
	int n;

	hi5622_w3b_ext_extract(&e, 0x00020001u, 0x00000000u, 0x00020202u,
			       0x00u, 0x00000000u, 0x04020c01u, 0x0011ff00u,
			       0x000000ffu, 0x00000000u, 0x00000000u,
			       0x00000000u, 0x00u);
	check("ext b18/b1a", e.b18 == 0x01u && e.b1a == 0x02u);
	check("ext b20/b21", e.b20 == 0x02u && e.b21 == 0x02u);
	check("ext u50", e.u50 == 0x0c01u);
	check("ext b7c bytes", e.b7c[0] == 0x00u && e.b7c[1] == 0xffu &&
	      e.b7c[2] == 0x11u && e.b7c[3] == 0x00u);
	check("ext u90/u94", e.u90 == 0x000000ffu && e.u94 == 0u);
	n = hi5622_w3b_ext_format(&e, buf, sizeof(buf));
	check("ext format non-empty", n > 0);
	check("ext format labels", strstr(buf, "tx-witness w3b-ext:") != NULL &&
	      strstr(buf, "b18=0x01") != NULL &&
	      strstr(buf, "u50=0x0c01") != NULL);

	hi5622_w3b_ext_extract(&e, 0x00020001u, 0x00000001u, 0x00020202u,
			       0x00u, 0x00u, 0x00u, 0x00u, 0x00u, 0x00u,
			       0x001a0040u, 0x00000000u, 0x1du);
	check("ext b1c", e.b1c == 0x01u);
	check("ext b32a", e.b32a == 0x1au);
	check("ext ctx4", e.ctx4 == 0x1du);
	hi5622_w3b_ext_extract(&e, 0x00020001u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,
			       0u, 0u, 0x00000000u, 0u);
	check("ext b32d/e/f zero", e.b32d == 0u && e.b32e == 0u &&
	      e.b32f == 0u);
}

int main(void)
{
	test_probe();
	test_ext();
	printf("A55 probe-parity/w3b-ext KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
