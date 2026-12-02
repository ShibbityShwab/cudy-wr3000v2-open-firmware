// SPDX-License-Identifier: GPL-2.0
/*
 * a6_regwrite_frame.c - TrackA-6 key-0x014D reference builder + fail-closed
 * gates.  See a6_regwrite_frame.h for the contract and provenance.
 *
 * Layer split (deliberate, so the policy can be reviewed independently of the
 * bytes):
 *   a6_rw_text_*      the firmware grammar host-side (parse/validate/render)
 *   a6_rw_frame_build the exact HCC g0/id1 config-event bytes
 *   a6_rw_frame_check independent decode/invariant re-check
 *   a6_rw_plan_init   THE POLICY GATE (target allowlist + value allowlist)
 * Production code may only pass plans created by a6_rw_plan_init() to the
 * builder; the KAT deliberately uses a6_rw_frame_build() on a hand-filled plan
 * to print the bytes of hypothetical targets the gate refuses.
 */
#include "a6_regwrite_frame.h"

#include <string.h>

#define A6_RW_ARRAY_SIZE(a)	(sizeof(a) / sizeof((a)[0]))

/* ------------------------------------------------------------------ */
/* little-endian helpers                                               */
/* ------------------------------------------------------------------ */
static u16 a6_get16(const u8 *p)
{
	return (u16)((u16)p[0] | ((u16)p[1] << 8));
}

static u32 a6_get32(const u8 *p)
{
	return (u32)p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) |
	       ((u32)p[3] << 24);
}

static void a6_put16(u8 *p, u16 v)
{
	p[0] = (u8)(v & 0xffu);
	p[1] = (u8)((v >> 8) & 0xffu);
}

/* ------------------------------------------------------------------ */
/* errors                                                              */
/* ------------------------------------------------------------------ */
const char *a6_rw_strerror(enum a6_rw_err err)
{
	switch (err) {
	case A6_RW_OK:		return "ok";
	case A6_RW_EARG:	return "bad argument";
	case A6_RW_ETARGET:	return "target not on the v1 allowlist";
	case A6_RW_EFORBID:	return "target is in a never-write window";
	case A6_RW_EMODULE:	return "hdr[3] outside the module-table bound";
	case A6_RW_ETEXT:	return "body text malformed or too long";
	case A6_RW_EBOUNDS:	return "frame total outside the HCC bounds";
	case A6_RW_EBUFFER:	return "caller buffer too small";
	case A6_RW_EPOLICY:	return "fail-closed gate refused the rung";
	}
	return "unknown";
}

/* ------------------------------------------------------------------ */
/* targets                                                             */
/* ------------------------------------------------------------------ */

/* v1 allowlist: {target, the only value this probe may write}.  The value is
 * part of the allowlist on purpose - the probe is a "restore the known-good
 * chain word" instrument, not a general register editor. */
static const struct {
	u32 target;
	u32 value;
} a6_rw_allow[] = {
	{ A6_RW_TARGET_PAIR_A_W0, A6_RW_PAIR_W0_KNOWN },
	{ A6_RW_TARGET_PAIR_A_W1, A6_RW_PAIR_W1_KNOWN },
	{ A6_RW_TARGET_PAIR_B_W0, A6_RW_PAIR_W0_KNOWN },
	{ A6_RW_TARGET_PAIR_B_W1, A6_RW_PAIR_W1_KNOWN },
};

static int a6_rw_allow_index(u32 target)
{
	unsigned int i;

	for (i = 0; i < A6_RW_ARRAY_SIZE(a6_rw_allow); i++) {
		if (a6_rw_allow[i].target == target)
			return (int)i;
	}
	return -1;
}

int a6_rw_target_allowed(u32 target)
{
	return a6_rw_allow_index(target) >= 0;
}

int a6_rw_target_forbidden(u32 target)
{
	if (target < 0x40000000u)
		return 1; /* firmware image/RAM/ROM/DRAM space (image CA 0x4..0x122C98) */
	if (target == 0x400392f0u)
		return 1; /* the HCC mailbox word the host must never write */
	if (target >= 0x40039000u && target <= 0x40039fffu)
		return 1; /* the whole H2D mailbox/out page (pending/doorbells) */
	if (target >= 0x10160000u && target <= 0x10161fffu)
		return 1; /* the forbidden RC misc window */
	return 0;
}

u32 a6_rw_mac_word0(const u8 mac[6])
{
	return ((u32)mac[0] << 8) | (u32)mac[1];
}

u32 a6_rw_mac_word1(const u8 mac[6])
{
	return ((u32)mac[2] << 24) | ((u32)mac[3] << 16) |
	       ((u32)mac[4] << 8) | (u32)mac[5];
}

/* ------------------------------------------------------------------ */
/* firmware body grammar (0x014D worker CA 0x42284)                    */
/* ------------------------------------------------------------------ */

static int a6_hexval(char c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'a' && c <= 'f')
		return c - 'a' + 10;
	if (c >= 'A' && c <= 'F')
		return c - 'A' + 10;
	return -1;
}

/* Parse the exact worker grammar:
 *   <grp> <sp> <hex> <sp> <hex> [NUL]
 * group in {"soc","mac","phy"} (the worker accepts all three on the write
 * path); hex may carry an optional 0x/0X prefix and 1..8 digits. */
static int a6_text_parse(const char *s, u16 len, u32 *addr, u32 *value)
{
	u16 i = 0;
	u16 n;
	u32 v;

	if (!s || len < 7u || s[len - 1u] != '\0')
		return -1;
	if (!((s[0] == 'm' && s[1] == 'a' && s[2] == 'c') ||
	      (s[0] == 's' && s[1] == 'o' && s[2] == 'c') ||
	      (s[0] == 'p' && s[1] == 'h' && s[2] == 'y')))
		return -1;
	if (s[3] != ' ')
		return -1;
	i = 4u;
	if (s[i] == '0' && (s[i + 1u] == 'x' || s[i + 1u] == 'X'))
		i += 2u;
	n = 0u;
	v = 0u;
	while (i < len && s[i] != ' ' && s[i] != '\0') {
		int d = a6_hexval(s[i]);

		if (d < 0 || n >= 8u)
			return -1;
		v = (v << 4) | (u32)d;
		i++;
		n++;
	}
	if (n == 0u || i >= len || s[i] != ' ')
		return -1;
	if (addr)
		*addr = v;
	i++;
	if (i < len && s[i] == '0' && (s[i + 1u] == 'x' || s[i + 1u] == 'X'))
		i += 2u;
	n = 0u;
	v = 0u;
	while (i < len && s[i] != '\0') {
		int d = a6_hexval(s[i]);

		if (d < 0 || n >= 8u)
			return -1;
		v = (v << 4) | (u32)d;
		i++;
		n++;
	}
	if (n == 0u || i != (u16)(len - 1u))
		return -1;
	if (value)
		*value = v;
	return 0;
}

int a6_rw_text_validate(const char *text, u16 len, u32 *addr, u32 *value)
{
	u32 a = 0u, v = 0u;

	if (a6_text_parse(text, len, &a, &v) != 0)
		return A6_RW_ETEXT;
	if ((a & 3u) != 0u)
		return A6_RW_ETEXT; /* the worker refuses a misaligned target */
	if (addr)
		*addr = a;
	if (value)
		*value = v;
	return A6_RW_OK;
}

/* Render "mac 0x%08x 0x%08x" + NUL.  Exactly 26 bytes for every input. */
static u16 a6_text_render(char *dst, u32 addr, u32 value)
{
	static const char hex[] = "0123456789abcdef";
	u16 i = 0u;
	int shift;

	memcpy(dst, "mac 0x", 6u);
	i = 6u;
	for (shift = 28; shift >= 0; shift -= 4)
		dst[i++] = hex[(addr >> (unsigned int)shift) & 0xfu];
	dst[i++] = ' ';
	dst[i++] = '0';
	dst[i++] = 'x';
	for (shift = 28; shift >= 0; shift -= 4)
		dst[i++] = hex[(value >> (unsigned int)shift) & 0xfu];
	dst[i] = '\0';
	return (u16)(i + 1u);
}

/* ------------------------------------------------------------------ */
/* plan + policy gate                                                  */
/* ------------------------------------------------------------------ */
int a6_rw_plan_init(struct a6_rw_plan *p, u32 target, u32 value, u8 module)
{
	int idx;
	u32 a = 0u, v = 0u;

	if (!p || module > A6_RW_MAX_MODULE)
		return A6_RW_EARG;
	if (a6_rw_target_forbidden(target))
		return A6_RW_EFORBID;
	idx = a6_rw_allow_index(target);
	if (idx < 0)
		return A6_RW_ETARGET;
	if (a6_rw_allow[idx].value != value)
		return A6_RW_ETARGET; /* value allowlist: only the known-good word */
	memset(p, 0, sizeof(*p));
	p->target = target;
	p->value = value;
	p->module = module;
	p->text_len = a6_text_render(p->text, target, value);
	if (a6_rw_text_validate(p->text, p->text_len, &a, &v) != A6_RW_OK)
		return A6_RW_ETEXT;
	if (a != target || v != value)
		return A6_RW_ETEXT; /* render/parse round-trip */
	return A6_RW_OK;
}

int a6_rw_pair_b_plans(struct a6_rw_plan out[2], u8 module)
{
	int rc;

	if (!out)
		return A6_RW_EARG;
	rc = a6_rw_plan_init(&out[0], A6_RW_TARGET_PAIR_B_W0,
			     A6_RW_PAIR_W0_KNOWN, module);
	if (rc != A6_RW_OK)
		return rc;
	rc = a6_rw_plan_init(&out[1], A6_RW_TARGET_PAIR_B_W1,
			     A6_RW_PAIR_W1_KNOWN, module);
	if (rc != A6_RW_OK)
		return rc;
	return A6_RW_OK;
}

/* ------------------------------------------------------------------ */
/* frame build / check                                                 */
/* ------------------------------------------------------------------ */
int a6_rw_frame_build(const struct a6_rw_plan *p, u8 *wire, size_t cap,
		      size_t *out_len)
{
	size_t total;
	u32 addr = 0u, value = 0u;

	if (!p || !wire || !out_len)
		return A6_RW_EARG;
	if (p->module > A6_RW_MAX_MODULE)
		return A6_RW_EMODULE;
	if (p->text_len < 7u || p->text_len > A6_RW_MAX_TEXT)
		return A6_RW_ETEXT;
	if (a6_rw_text_validate(p->text, p->text_len, &addr, &value) != A6_RW_OK)
		return A6_RW_ETEXT;
	if (addr != p->target || value != p->value)
		return A6_RW_ETEXT;
	total = A6_RW_TOTAL((size_t)p->text_len);
	if (total > 0x7ffu)
		return A6_RW_EBOUNDS;
	if (cap < total)
		return A6_RW_EBUFFER;
	memset(wire, 0, total);
	wire[0] = A6_RW_GROUP;
	wire[1] = A6_RW_ALLOC; /* dst 0 */
	wire[2] = 0x00u;	/* field A: the inherited 0x00 family */
	wire[3] = p->module;	/* field B: the AP VAP module/ctx index */
	a6_put16(wire + 4, (u16)total);
	a6_put16(wire + 6, (u16)A6_RW_CARRIER_ID);
	wire[8] = 0x00u;	/* field C */
	wire[9] = 0x00u;	/* dst */
	a6_put16(wire + 10, (u16)A6_RW_TAG);
	/* token: the inherited live g0-id1 pattern, payload word at +4 = 1 */
	wire[16] = 0x01u;
	a6_put16(wire + 20, (u16)A6_RW_KEY);
	a6_put16(wire + 22, p->text_len);
	memcpy(wire + 24, p->text, (size_t)p->text_len);
	/* tail bytes 24+text_len .. +4 stay zero */
	*out_len = total;
	return A6_RW_OK;
}

int a6_rw_frame_check(const u8 *wire, size_t len)
{
	u16 total, id, key, tlen, tag;
	u32 addr = 0u, value = 0u;
	size_t i;

	if (!wire || len < A6_RW_HDR_LEN + A6_RW_TOKEN_LEN + 4u)
		return A6_RW_EARG;
	if (wire[0] != A6_RW_GROUP)
		return A6_RW_ETEXT;
	if ((wire[1] & 0x0fu) != A6_RW_ALLOC || (wire[1] >> 4) != 0u)
		return A6_RW_ETEXT;
	if (wire[2] != 0x00u)
		return A6_RW_ETEXT;
	if (wire[3] > A6_RW_MAX_MODULE)
		return A6_RW_EMODULE;
	tag = a6_get16(wire + 10);
	if (tag != A6_RW_TAG)
		return A6_RW_ETEXT;
	total = a6_get16(wire + 4);
	if (total != (u16)len)
		return A6_RW_EBOUNDS;
	id = a6_get16(wire + 6);
	if (id != (u16)A6_RW_CARRIER_ID)
		return A6_RW_ETEXT;
	if (wire[8] != 0x00u || wire[9] != 0x00u)
		return A6_RW_ETEXT;
	key = a6_get16(wire + 20);
	if (key != (u16)A6_RW_KEY)
		return A6_RW_ETEXT;
	tlen = a6_get16(wire + 22);
	if ((size_t)tlen + 24u + A6_RW_TAIL_LEN != len)
		return A6_RW_ETEXT;
	if (a6_rw_text_validate((const char *)(wire + 24), tlen, &addr, &value) !=
	    A6_RW_OK)
		return A6_RW_ETEXT;
	for (i = 24u + tlen; i < len; i++) {
		if (wire[i] != 0x00u)
			return A6_RW_ETEXT; /* builder tail is deterministic zero */
	}
	/* key workers do not parse the token; the builder writes the inherited
	 * live pattern (u32 at payload+4 == 1).  A decoded capture may carry
	 * another token, so frame_check only requires our builder pattern. */
	if (a6_get32(wire + 16) != 1u)
		return A6_RW_ETEXT;
	return A6_RW_OK;
}

/* ------------------------------------------------------------------ */
/* one-shot fail-closed rung                                           */
/* ------------------------------------------------------------------ */
int a6_rw_shot_begin(struct a6_rw_shot *s, unsigned int parm)
{
	if (!s)
		return A6_RW_EARG;
	memset(s, 0, sizeof(*s));
	s->parm = parm;
	if (parm > A6_RW_PARM_MAX)
		return A6_RW_EPOLICY; /* refuse before any frame is built */
	if (parm == A6_RW_PARM_PAIR_B)
		s->armed = 1u;
	return A6_RW_OK;
}

int a6_rw_shot_claim(struct a6_rw_shot *s)
{
	if (!s)
		return A6_RW_EARG;
	if (!s->armed || s->used)
		return A6_RW_EPOLICY;
	s->used = 1u;
	return A6_RW_OK;
}

int a6_rw_shot_note(struct a6_rw_shot *s)
{
	if (!s)
		return A6_RW_EARG;
	if (s->posted >= 2u)
		return A6_RW_EPOLICY;
	s->posted++;
	return A6_RW_OK;
}
