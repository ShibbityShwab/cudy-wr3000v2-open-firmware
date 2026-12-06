/*
 * A54b (2026-12-06) host KAT - the data-tx provocation trigger + the W3B
 * aligned-extraction/raw-dump witness.
 *
 * Compiles the SAME portable units the kernel module compiles:
 *   hi5622_ba.c        (-DHI5622_BA_HOST_TEST)
 *   hi5622_w3b_logic.c
 *
 * Asserts:
 *  1. hi5622_ba_rate_probe_once(): one-shot semantics, vendor order
 *     0x0A -> 0x0B, fail-closed (a failed first post stops the pair and is
 *     never retried in the load), rate_probe=0 -> EOPNOTSUPP with no post,
 *     NULL one_shot -> EINVAL;
 *  2. the W3B extraction offsets (+0xF1/+0xFC/+0xFF/+0x103/+0x104/+0x106
 *     from the ALIGNED +0xE0..+0x10F words), including the A54 fire's actual
 *     observed pattern (f1=2, ff=2, 106=0 etc.) and a full-install pattern;
 *  3. the W3B row formatting: user CA/uid, all fields and the raw dump.
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_ba.h"
#include "h2d_send_logic.h"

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

struct probe_cap {
	unsigned int n;
	unsigned int failed_at;	/* 1-based post to fail, 0 = none */
	u8 msg[2][HI5622_BA_RELAY_TOTAL_LEN];
	size_t len[2];
};

static int cap_post(void *ctx, const u8 *msg, size_t len)
{
	struct probe_cap *c = ctx;

	if (c->n >= 2u || len > sizeof(c->msg[0]))
		return -22;
	memcpy(c->msg[c->n], msg, len);
	c->len[c->n] = len;
	c->n++;
	if (c->failed_at && c->failed_at == c->n)
		return -5;	/* -EIO */
	return 0;
}

static void test_trigger(void)
{
	struct hi5622_ba_ops ops;
	struct probe_cap cap;
	unsigned int one_shot = 0u;

	memset(&ops, 0, sizeof(ops));
	ops.ctx = &cap;
	ops.post_h2d = cap_post;

	/* default rate_probe=0: inert, no post, flag untouched */
	hi5622_rate_probe = 0u;
	memset(&cap, 0, sizeof(cap));
	check("rate_probe=0 -> EOPNOTSUPP",
	      hi5622_ba_rate_probe_once(&one_shot, &ops, 1u, 0u, 64u, 0u) ==
		      HI5622_BA_EOPNOTSUPP);
	check("rate_probe=0 posts nothing", cap.n == 0u);
	check("rate_probe=0 leaves one_shot clear", one_shot == 0u);

	/* one-shot pair: 0x0A then 0x0B, then EALREADY without posts */
	hi5622_rate_probe = 1u;
	one_shot = 0u;
	memset(&cap, 0, sizeof(cap));
	check("trigger rc 0",
	      hi5622_ba_rate_probe_once(&one_shot, &ops, 1u, 0u, 64u, 0u) == 0);
	check("one_shot set", one_shot == 1u);
	check("two posts", cap.n == 2u);
	check("order 0x0A first", cap.n == 2u &&
	      cap.len[0] == 44u && cap.msg[0][6] == HI5622_BA_H2D_BA_RELAY);
	check("order 0x0B second", cap.n == 2u &&
	      cap.len[1] == 20u && cap.msg[1][6] == HI5622_BA_H2D_AMPDU_TX);
	check("payload A exact",
	      cap.n == 2u &&
	      cap.msg[0][12] == 0x03u && cap.msg[0][13] == 0x01u &&
	      cap.msg[0][12 + 2] == 0x01u && cap.msg[0][12 + 0x0c] == 0x40u);
	check("payload B exact",
	      cap.n == 2u &&
	      cap.msg[1][12] == 0x00u && cap.msg[1][12 + 1] == 0x00u &&
	      cap.msg[1][12 + 4] == 0x01u);
	memset(&cap, 0, sizeof(cap));
	check("second call -> EALREADY",
	      hi5622_ba_rate_probe_once(&one_shot, &ops, 1u, 0u, 64u, 0u) ==
		      HI5622_BA_EALREADY);
	check("EALREADY posts nothing", cap.n == 0u);

	/* fail-closed: failed first post stops the pair, stays one-shot */
	one_shot = 0u;
	memset(&cap, 0, sizeof(cap));
	cap.failed_at = 1u;
	check("failed first post propagates",
	      hi5622_ba_rate_probe_once(&one_shot, &ops, 1u, 0u, 64u, 0u) == -5);
	check("fail-closed: only one post", cap.n == 1u);
	check("fail-closed: one_shot still set", one_shot == 1u);
	memset(&cap, 0, sizeof(cap));
	check("no retry after failure",
	      hi5622_ba_rate_probe_once(&one_shot, &ops, 1u, 0u, 64u, 0u) ==
		      HI5622_BA_EALREADY &&
	      cap.n == 0u);

	check("NULL one_shot -> EINVAL",
	      hi5622_ba_rate_probe_once(NULL, &ops, 1u, 0u, 64u, 0u) ==
		      HI5622_BA_EINVAL);
	hi5622_rate_probe = 0u;
}

static void test_w3b(void)
{
	u32 raw[HI5622_W3B_WORDS] = { 0u };
	struct hi5622_w3b wb;
	char buf[400];
	int n;

	/* the A54 fire's observed TID0 pattern (from the aligned
	 * "bandstage user cls" row: +0xF0 word 0x00000200, +0xFC word
	 * 0x02000000, all other install fields 0) */
	raw[0] = 0x0000ffffu;	/* +0xE0 uE0 */
	raw[3] = 0x00010000u;	/* +0xEC class row head */
	raw[4] = 0x00000200u;	/* +0xF0 -> +0xF1 = 0x02 */
	raw[7] = 0x02000000u;	/* +0xFC word -> +0xFC=0, +0xFF=0x02 */
	hi5622_w3b_extract(&wb, raw, 0x0015ca08u, 1u, 0x1du);
	check("w3b ca/uid", wb.user_ca == 0x0015ca08u && wb.uid == 1u);
	check("w3b f1 = 0x02 (A54 pattern)", wb.f1 == 0x02u);
	check("w3b ff = 0x02 (A54 pattern)", wb.ff == 0x02u);
	check("w3b fc = 0", wb.fc == 0u);
	check("w3b 104 = 0", wb.f104 == 0u);
	check("w3b 103 = 0", wb.f103 == 0u);
	check("w3b 106 = 0", wb.f106 == 0u);
	check("w3b ctx18c = 0x1d", wb.ctx18c == 0x1du);
	n = hi5622_w3b_format(&wb, buf, sizeof(buf));
	check("w3b format non-empty", n > 0);
	check("w3b format has user_ca/uid",
	      strstr(buf, "user_ca=0x0015ca08") != NULL &&
	      strstr(buf, "uid=1") != NULL);
	check("w3b format has f1/ff",
	      strstr(buf, "f1=0x02") != NULL && strstr(buf, "ff=0x02") != NULL);

	/* full-install pattern: +0xFC = BAW 64, +0x104/+0x106 = 0x40 */
	memset(raw, 0, sizeof(raw));
	raw[4] = 0x00000200u;	/* +0xF1 = 2 */
	raw[7] = 0x02000040u;	/* +0xFC = 0x0040, +0xFF = 2 */
	raw[9] = 0x00400040u;	/* +0x104 = 0x0040, +0x106 = 0x0040 */
	hi5622_w3b_extract(&wb, raw, 0x0015ca08u, 1u, 0u);
	check("w3b full-install f1/ff", wb.f1 == 2u && wb.ff == 2u);
	check("w3b full-install fc 64", wb.fc == 0x0040u);
	check("w3b full-install 104/106",
	      wb.f104 == 0x0040u && wb.f106 == 0x0040u);
	n = hi5622_w3b_format(&wb, buf, sizeof(buf));
	check("w3b format has 106=0x0040",
	      n > 0 && strstr(buf, "106=0x0040") != NULL);
	check("w3b format raw dump row",
	      strstr(buf, "tx-witness w3b-raw:") != NULL);

	/* zero row */
	memset(raw, 0, sizeof(raw));
	hi5622_w3b_extract(&wb, raw, 0xdeadbeefu, 0u, 0u);
	check("w3b zero row", wb.f1 == 0u && wb.ff == 0u && wb.fc == 0u &&
	      wb.f106 == 0u);
	n = hi5622_w3b_format(&wb, buf, sizeof(buf));
	check("w3b zero format", n > 0 && strstr(buf, "f1=0x00") != NULL);
}

int main(void)
{
	test_trigger();
	test_w3b();
	printf("A54b rate-probe/w3b KAT: %d passed, %d failed\n", passed,
	       failed);
	return failed ? 1 : 0;
}
