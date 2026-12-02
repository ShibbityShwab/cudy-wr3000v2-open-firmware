// SPDX-License-Identifier: GPL-2.0
/*
 * a6_regwrite_kat.c - host KAT for the TrackA-6 key-0x014D probe builder.
 *   build: gcc -std=c99 -Wall -Wextra -Werror -O2 a6_regwrite_frame.c \
 *                 a6_regwrite_kat.c -o /tmp/a6kat && /tmp/a6kat
 * Pins (all byte-exact):
 *   - the two v1 shot frames for "mac 0x400420f4 0x00000200" /
 *     "mac 0x400420f8 0x68693501" (band-0 chain pair B, module 7);
 *   - one hand-filled HYPOTHETICAL frame for the RC class word
 *     0x400002CC := 0x00000200 (class field = 1) that the policy gate REFUSES,
 *     printed so the report can cite the exact bytes without enabling them;
 *   - every refusal path: forbidden windows, non-allowlisted targets, value
 *     mismatch, module bound, malformed text, corrupt frame, one-shot reuse.
 */
#include "a6_regwrite_frame.h"

#include <stdio.h>
#include <string.h>

static int g_fail;
static int g_pass;

#define KAT_CHECK(name, cond) do {                                      \
	if (cond) { g_pass++; printf("KAT %-46s PASS\n", name); }        \
	else { g_fail++; printf("KAT %-46s FAIL\n", name); }             \
} while (0)

static void hexline(const char *tag, const u8 *b, size_t n)
{
	size_t i;

	printf("%s (%zu B):", tag, n);
	for (i = 0; i < n; i++)
		printf("%s%02x", (i % 16u) ? " " : "\n  ", b[i]);
	printf("\n");
}

static int bytes_eq(const u8 *a, const u8 *b, size_t n)
{
	return memcmp(a, b, n) == 0;
}

/* pair B word 0: "mac 0x400420f4 0x00000200", module 7 -> 54 B */
static const u8 exp_pair_b_w0[54] = {
	0x00, 0x01, 0x00, 0x07, 0x36, 0x00, 0x01, 0x00, 0x00, 0x00, 0x5a, 0x5a,
	0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
	0x4d, 0x01,
	0x1a, 0x00,
	0x6d, 0x61, 0x63, 0x20, 0x30, 0x78, 0x34, 0x30, 0x30, 0x34, 0x32, 0x30,
	0x66, 0x34, 0x20, 0x30, 0x78, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30,
	0x30, 0x00,
	0x00, 0x00, 0x00, 0x00,
};

/* pair B word 1: "mac 0x400420f8 0x68693501", module 7 -> 54 B */
static const u8 exp_pair_b_w1[54] = {
	0x00, 0x01, 0x00, 0x07, 0x36, 0x00, 0x01, 0x00, 0x00, 0x00, 0x5a, 0x5a,
	0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
	0x4d, 0x01,
	0x1a, 0x00,
	0x6d, 0x61, 0x63, 0x20, 0x30, 0x78, 0x34, 0x30, 0x30, 0x34, 0x32, 0x30,
	0x66, 0x38, 0x20, 0x30, 0x78, 0x36, 0x38, 0x36, 0x39, 0x33, 0x35, 0x30,
	0x31, 0x00,
	0x00, 0x00, 0x00, 0x00,
};

/* HYPOTHETICAL (not allowlisted): "mac 0x400002cc 0x00000200" -> 54 B */
static const u8 exp_class_hyp[54] = {
	0x00, 0x01, 0x00, 0x07, 0x36, 0x00, 0x01, 0x00, 0x00, 0x00, 0x5a, 0x5a,
	0x00, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00,
	0x4d, 0x01,
	0x1a, 0x00,
	0x6d, 0x61, 0x63, 0x20, 0x30, 0x78, 0x34, 0x30, 0x30, 0x30, 0x30, 0x32,
	0x63, 0x63, 0x20, 0x30, 0x78, 0x30, 0x30, 0x30, 0x30, 0x30, 0x32, 0x30,
	0x30, 0x00,
	0x00, 0x00, 0x00, 0x00,
};

static void kat_mac_words(void)
{
	static const u8 mac[6] = { 0x02, 0x00, 0x68, 0x69, 0x35, 0x01 };

	KAT_CHECK("mac word0 = MAC[0..1] = 0x0200",
		  a6_rw_mac_word0(mac) == 0x00000200u);
	KAT_CHECK("mac word1 = MAC[2..5] = 0x68693501",
		  a6_rw_mac_word1(mac) == 0x68693501u);
}

static void kat_frames(void)
{
	struct a6_rw_plan p[2];
	u8 wire[A6_RW_MAX_TOTAL];
	size_t n = 0;

	KAT_CHECK("pair_b_plans arm", a6_rw_pair_b_plans(p, 7u) == A6_RW_OK);
	KAT_CHECK("pair_b_w0 frame build",
		  a6_rw_frame_build(&p[0], wire, sizeof(wire), &n) == A6_RW_OK);
	KAT_CHECK("pair_b_w0 total 0x36", n == 54u);
	KAT_CHECK("pair_b_w0 exact bytes", bytes_eq(wire, exp_pair_b_w0, n));
	KAT_CHECK("pair_b_w0 frame_check", a6_rw_frame_check(wire, n) == A6_RW_OK);
	hexline("REF pair_b_w0", wire, n);

	KAT_CHECK("pair_b_w1 frame build",
		  a6_rw_frame_build(&p[1], wire, sizeof(wire), &n) == A6_RW_OK);
	KAT_CHECK("pair_b_w1 total 0x36", n == 54u);
	KAT_CHECK("pair_b_w1 exact bytes", bytes_eq(wire, exp_pair_b_w1, n));
	KAT_CHECK("pair_b_w1 frame_check", a6_rw_frame_check(wire, n) == A6_RW_OK);
	hexline("REF pair_b_w1", wire, n);

	KAT_CHECK("wire key 0x014D at +20", wire[20] == 0x4du && wire[21] == 0x01u);
	KAT_CHECK("wire len 0x1a at +22", wire[22] == 0x1au && wire[23] == 0x00u);
	KAT_CHECK("wire total 0x36 at +4", wire[4] == 0x36u && wire[5] == 0x00u);
	KAT_CHECK("wire hdr[3] = module 7", wire[3] == 0x07u);
	KAT_CHECK("wire group/id = 0/1", wire[0] == 0x00u &&
		  a6_rw_frame_check(wire, n) == A6_RW_OK &&
		  wire[6] == 0x01u && wire[7] == 0x00u);
	KAT_CHECK("wire tag 0x5a5a at +10", wire[10] == 0x5au && wire[11] == 0x5au);
}

static void kat_policy(void)
{
	struct a6_rw_plan p;

	KAT_CHECK("refuse CA 0x400392f0 (never-write mailbox)",
		  a6_rw_plan_init(&p, 0x400392f0u, 0x00000200u, 7u) == A6_RW_EFORBID);
	KAT_CHECK("refuse H2D mailbox page 0x40039010",
		  a6_rw_plan_init(&p, 0x40039010u, 0x00000200u, 7u) == A6_RW_EFORBID);
	KAT_CHECK("refuse RC misc window 0x10161000",
		  a6_rw_plan_init(&p, 0x10161000u, 0x00000200u, 7u) == A6_RW_EFORBID);
	KAT_CHECK("refuse firmware image word 0x0004afc8",
		  a6_rw_plan_init(&p, 0x0004afc8u, 0x00000200u, 7u) == A6_RW_EFORBID);
	KAT_CHECK("refuse NULL/low DRAM target 0x00000000",
		  a6_rw_plan_init(&p, 0x00000000u, 0x00000200u, 7u) == A6_RW_EFORBID);
	KAT_CHECK("refuse non-allowlisted band0 word 0x400420e8",
		  a6_rw_plan_init(&p, 0x400420e8u, 0x00000200u, 7u) == A6_RW_ETARGET);
	KAT_CHECK("refuse RC class word 0x400002cc (v1 not allowlisted)",
		  a6_rw_plan_init(&p, 0x400002ccu, 0x00000200u, 7u) == A6_RW_ETARGET);
	KAT_CHECK("refuse live bank 0x40050000",
		  a6_rw_plan_init(&p, 0x40050000u, 0x00000200u, 7u) == A6_RW_ETARGET);
	KAT_CHECK("refuse band1 pair 0x400620ec",
		  a6_rw_plan_init(&p, 0x400620ecu, 0x00000200u, 7u) == A6_RW_ETARGET);
	KAT_CHECK("refuse value mismatch on allowlisted target",
		  a6_rw_plan_init(&p, A6_RW_TARGET_PAIR_B_W0, 0x00000000u, 7u) ==
		  A6_RW_ETARGET);
	KAT_CHECK("refuse module 0x13 (> module bound) for allowed target",
		  a6_rw_plan_init(&p, A6_RW_TARGET_PAIR_B_W0, A6_RW_PAIR_W0_KNOWN,
				  0x13u) == A6_RW_EARG);
	KAT_CHECK("accept pair A W0", a6_rw_plan_init(&p, A6_RW_TARGET_PAIR_A_W0,
						 A6_RW_PAIR_W0_KNOWN, 7u) == A6_RW_OK);
}

static void kat_text(void)
{
	u32 a = 0u, v = 0u;

	KAT_CHECK("text mac parse",
		  a6_rw_text_validate("mac 0x400420f4 0x00000200", 26u, &a, &v) ==
		  A6_RW_OK && a == 0x400420f4u && v == 0x00000200u);
	KAT_CHECK("text soc group accepted (worker treats it as write)",
		  a6_rw_text_validate("soc 0x400420f4 0x200", 21u, &a, &v) == A6_RW_OK);
	KAT_CHECK("text phy group accepted",
		  a6_rw_text_validate("phy 0x400420f4 0x200", 21u, &a, &v) == A6_RW_OK);
	KAT_CHECK("text uppercase group REFUSED (worker matches lowercase)",
		  a6_rw_text_validate("MAC 0x400420f4 0x200", 21u, &a, &v) ==
		  A6_RW_ETEXT);
	KAT_CHECK("text misaligned target REFUSED",
		  a6_rw_text_validate("mac 0x400420f5 0x200", 21u, &a, &v) ==
		  A6_RW_ETEXT);
	KAT_CHECK("text missing value REFUSED",
		  a6_rw_text_validate("mac 0x400420f4", 15u, &a, &v) == A6_RW_ETEXT);
	KAT_CHECK("text >8 hex digits REFUSED",
		  a6_rw_text_validate("mac 0x400420f4 0x000002000", 27u, &a, &v) ==
		  A6_RW_ETEXT);
	KAT_CHECK("text missing NUL REFUSED",
		  a6_rw_text_validate("mac 0x400420f4 0x200", 19u, &a, &v) ==
		  A6_RW_ETEXT);
	KAT_CHECK("text 16-print group REFUSED (no write path)",
		  a6_rw_text_validate("16 lbl 0x400420f4 0x200", 24u, &a, &v) ==
		  A6_RW_ETEXT);
}

static void kat_frame_check_neg(void)
{
	struct a6_rw_plan p[2];
	u8 wire[A6_RW_MAX_TOTAL];
	size_t n = 0;

	(void)a6_rw_pair_b_plans(p, 7u);
	(void)a6_rw_frame_build(&p[0], wire, sizeof(wire), &n);
	KAT_CHECK("check baseline ok", a6_rw_frame_check(wire, n) == A6_RW_OK);
	wire[10] ^= 0xffu;
	KAT_CHECK("check corrupt tag refused", a6_rw_frame_check(wire, n) != A6_RW_OK);
	wire[10] ^= 0xffu;
	wire[21] = 0x02u;
	KAT_CHECK("check corrupt key refused", a6_rw_frame_check(wire, n) != A6_RW_OK);
	wire[21] = 0x01u;
	wire[4] = 0x37u;
	KAT_CHECK("check total mismatch refused", a6_rw_frame_check(wire, n) != A6_RW_OK);
	wire[4] = 0x36u;
	wire[n - 1u] = 0x01u;
	KAT_CHECK("check nonzero tail refused", a6_rw_frame_check(wire, n) != A6_RW_OK);
	wire[n - 1u] = 0x00u;
	wire[3] = 0x13u;
	KAT_CHECK("check module > bound refused", a6_rw_frame_check(wire, n) != A6_RW_OK);
	wire[3] = 0x07u;
	wire[24] = 'M';
	KAT_CHECK("check corrupt text token refused", a6_rw_frame_check(wire, n) != A6_RW_OK);
}

static void kat_hypothetical_class(void)
{
	struct a6_rw_plan p;
	u8 wire[A6_RW_MAX_TOTAL];
	size_t n = 0;
	static const char t[] = "mac 0x400002cc 0x00000200";

	memset(&p, 0, sizeof(p));
	p.target = 0x400002ccu;
	p.value = 0x00000200u;
	p.module = 7u;
	memcpy(p.text, t, sizeof(t));
	p.text_len = (u16)sizeof(t);
	KAT_CHECK("class hypothetical policy-refused",
		  a6_rw_plan_init(&p, 0x400002ccu, 0x00000200u, 7u) == A6_RW_ETARGET);
	KAT_CHECK("class hypothetical bytes build",
		  a6_rw_frame_build(&p, wire, sizeof(wire), &n) == A6_RW_OK);
	KAT_CHECK("class hypothetical total 0x36", n == 54u);
	KAT_CHECK("class hypothetical exact bytes",
		  bytes_eq(wire, exp_class_hyp, n));
	hexline("REF class_hypothetical", wire, n);
}

static void kat_shot(void)
{
	struct a6_rw_shot s;

	KAT_CHECK("shot param 0 = disarmed",
		  a6_rw_shot_begin(&s, 0u) == A6_RW_OK && s.armed == 0u);
	KAT_CHECK("shot param 0 claim refused", a6_rw_shot_claim(&s) ==
		  A6_RW_EPOLICY);
	KAT_CHECK("shot param 1 = armed",
		  a6_rw_shot_begin(&s, 1u) == A6_RW_OK && s.armed == 1u);
	KAT_CHECK("shot first claim ok", a6_rw_shot_claim(&s) == A6_RW_OK);
	KAT_CHECK("shot second claim refused", a6_rw_shot_claim(&s) ==
		  A6_RW_EPOLICY);
	KAT_CHECK("shot note 1", a6_rw_shot_note(&s) == A6_RW_OK);
	KAT_CHECK("shot note 2", a6_rw_shot_note(&s) == A6_RW_OK);
	KAT_CHECK("shot note 3 refused", a6_rw_shot_note(&s) == A6_RW_EPOLICY);
	KAT_CHECK("shot param 2 refused",
		  a6_rw_shot_begin(&s, 2u) == A6_RW_EPOLICY);
}

int main(void)
{
	kat_mac_words();
	kat_frames();
	kat_policy();
	kat_text();
	kat_frame_check_neg();
	kat_hypothetical_class();
	kat_shot();
	printf("\nKAT SUMMARY: %d passed, %d failed\n", g_pass, g_fail);
	return g_fail ? 1 : 0;
}
