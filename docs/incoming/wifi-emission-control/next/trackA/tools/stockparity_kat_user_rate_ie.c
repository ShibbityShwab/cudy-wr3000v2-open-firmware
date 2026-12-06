// SPDX-License-Identifier: GPL-2.0
/* A51 (2026-12-06) host KAT: the per-user rate/PHY protocol-mode derivation
 * (hi5622_ap_mlme_logic.c hap_rate_ie_mode()).
 *
 * HOST-ONLY, device-free.  Asserts the exact mapping decided in the B-step3
 * parity report / A51 task: HT Capabilities (EID 45) -> 0x02, VHT (EID 191)
 * -> 0x04, HE (EID 255 + extension ID 35) -> 0x08, OR-combined; plus the
 * bounds-safe behaviour on truncated/unknown elements and the A49-association
 * fixture expectation 0x02 (hostapd-wpa2-ht20, he_caps=0).  Compiles the SAME
 * portable source the kernel module compiles.
 */
#include <errno.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>

#include "hi5622_ap_mlme_logic.h"

static int checks_total;
static int checks_fail;

static void check(const char *name, int cond)
{
	checks_total++;
	if (!cond) {
		checks_fail++;
		printf("FAIL: %s\n", name);
	}
}

static void run(const char *name, const u8 *ies, u32 len, u8 want)
{
	u8 got = hap_rate_ie_mode(ies, len);

	checks_total++;
	if (got != want) {
		checks_fail++;
		printf("FAIL: %s (got 0x%02x want 0x%02x)\n", name, got, want);
	}
}


/* ===== A51b: compact SHA-256 (self-contained, host test only) ===== */
struct sha256_ctx {
	uint32_t h[8];
	uint64_t len;
	uint8_t buf[64];
	size_t n;
};

static const uint32_t sha256_k[64] = {
	0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu,
	0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u,
	0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u,
	0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
	0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u,
	0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
	0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
	0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
	0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u,
	0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u, 0x1e376c08u,
	0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu,
	0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
	0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u,
};

static uint32_t sha_ror(uint32_t x, unsigned int n)
{
	return (x >> n) | (x << (32u - n));
}

static void sha256_block(struct sha256_ctx *c, const uint8_t *p)
{
	uint32_t w[64], a, b, d, e, f, g, h, t1, t2;
	unsigned int i;

	for (i = 0; i < 16u; i++)
		w[i] = ((uint32_t)p[i * 4u] << 24) |
		       ((uint32_t)p[i * 4u + 1u] << 16) |
		       ((uint32_t)p[i * 4u + 2u] << 8) | (uint32_t)p[i * 4u + 3u];
	for (i = 16u; i < 64u; i++) {
		uint32_t s0 = sha_ror(w[i - 15u], 7) ^ sha_ror(w[i - 15u], 18) ^
			      (w[i - 15u] >> 3);
		uint32_t s1 = sha_ror(w[i - 2u], 17) ^ sha_ror(w[i - 2u], 19) ^
			      (w[i - 2u] >> 10);

		w[i] = w[i - 16u] + s0 + w[i - 7u] + s1;
	}
	a = c->h[0]; b = c->h[1]; d = c->h[3]; e = c->h[4];
	f = c->h[5]; g = c->h[6]; h = c->h[7];
	/* c->h[2] is kept separate to keep the classic register naming short */
	{
		uint32_t cc = c->h[2];

		for (i = 0; i < 64u; i++) {
			uint32_t s1 = sha_ror(e, 6) ^ sha_ror(e, 11) ^
				      sha_ror(e, 25);
			uint32_t ch = (e & f) ^ ((~e) & g);
			uint32_t s0 = sha_ror(a, 2) ^ sha_ror(a, 13) ^
				      sha_ror(a, 22);
			uint32_t maj = (a & b) ^ (a & cc) ^ (b & cc);

			t1 = h + s1 + ch + sha256_k[i] + w[i];
			t2 = s0 + maj;
			h = g; g = f; f = e; e = d + t1;
			d = cc; cc = b; b = a; a = t1 + t2;
		}
		c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d;
		c->h[4] += e; c->h[5] += f; c->h[6] += g; c->h[7] += h;
	}
}

static void sha256_hex(const void *data, size_t len, char out[65])
{
	static const char hx[] = "0123456789abcdef";
	const uint8_t *p = data;
	struct sha256_ctx c = {
		.h = { 0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
		       0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u },
		.len = 0, .n = 0,
	};
	uint8_t tail[128];
	size_t i, pad, total = len;

	while (len >= 64u) {
		sha256_block(&c, p);
		p += 64; len -= 64u;
		c.len += 512u;
	}
	memcpy(c.buf, p, len);
	c.len += (uint64_t)len * 8u;
	pad = (len < 56u) ? 56u - len : 120u - len;
	memset(tail, 0, sizeof(tail));
	memcpy(tail, c.buf, len);
	tail[len] = 0x80u;
	{
		uint64_t bits = (uint64_t)total * 8u;
		unsigned int k;

		for (k = 0; k < 8u; k++)
			tail[len + pad + k] = (uint8_t)(bits >> (56u - 8u * k));
	}
	for (i = 0; i < len + pad + 8u; i += 64u)
		sha256_block(&c, tail + i);
	for (i = 0; i < 8u; i++) {
		unsigned int k;

		for (k = 0; k < 4u; k++) {
			uint8_t v = (uint8_t)(c.h[i] >> (24u - 8u * k));

			out[i * 8u + k * 2u] = hx[v >> 4];
			out[i * 8u + k * 2u + 1u] = hx[v & 0x0fu];
		}
	}
	out[64] = 0;
}

static int hex2bin(const char *hex, u8 *out, size_t cap)
{
	size_t n = strlen(hex);
	size_t i;

	if ((n % 2u) != 0u || (n / 2u) > cap)
		return -1;
	for (i = 0; i < n / 2u; i++) {
		unsigned int v = 0;
		int k;

		for (k = 0; k < 2; k++) {
			char ch = hex[i * 2u + (size_t)k];

			v <<= 4;
			if (ch >= '0' && ch <= '9')
				v |= (unsigned int)(ch - '0');
			else if (ch >= 'a' && ch <= 'f')
				v |= (unsigned int)(ch - 'a' + 10);
			else
				return -1;
		}
		out[i] = (u8)v;
	}
	return (int)(n / 2u);
}

static void run_rate_body(unsigned int value, u8 mode, const u8 *rates,
			  const char *want_sha, const char *want_hex,
			  const char *name)
{
	u8 body[0x90], exp[0x90];
	char sha[65];
	int n = hex2bin(want_hex, exp, sizeof(exp));

	memset(body, 0, sizeof(body));
	hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, rates, mode, value);
	sha256_hex(body, sizeof(body), sha);
	checks_total++;
	if (n != (int)sizeof(body) || memcmp(body, exp, sizeof(body)) != 0 ||
	    strcmp(sha, want_sha) != 0) {
		checks_fail++;
		printf("FAIL: %s (sha=%s want=%s)\n", name, sha, want_sha);
	}
}

int main(void)
{
	/* single-element IE probes (id, len, body) */
	static const u8 ssid[] = { 0x00, 0x04, 'C', 'u', 'd', 'y' };
	static const u8 ht[] = { 45, 26,
		0x2d, 0x1a, 0xef, 0x09, 0x03, 0xff, 0xff, 0, 1, 2, 3, 4,
		5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18 };
	static const u8 vht[] = { 191, 12,
		0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0a,
		0x0b, 0x0c };
	static const u8 he_cap[] = { 255, 21, 35,
		0x0d, 0x0e, 0x0f, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16,
		0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e, 0x1f, 0x20,
		0x21 };
	static const u8 he_op[] = { 255, 10, 36,
		0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09,
		0x0a };
	static const u8 vht_op[] = { 192, 5, 1, 2, 3, 4, 5 };
	static const u8 ht_op[] = { 61, 22,
		1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17,
		18, 19, 20, 21, 22 };
	/* realistic A49 fixture: SSID + rates + ext rates + HT cap + RSN */
	static const u8 assoc_ht20[] = {
		0x00, 0x0c, 'C', 'u', 'd', 'y', '-', '1', 'C', '7', '3', 0, 0, 0,
		0x01, 0x04, 0x82, 0x84, 0x8b, 0x96,
		0x32, 0x04, 0x0c, 0x12, 0x18, 0x24,
		45, 26, 0x2d, 0x1a, 0xef, 0x09, 0x03, 0xff, 0xff, 0, 1, 2, 3,
		4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18,
		48, 18, 0x1c, 0x00, 0x00, 0x0f, 0xac, 0x04, 0x01, 0x00, 0x00,
		0x0f, 0xac, 0x04, 0x01, 0x00, 0x00, 0x0f, 0xac, 0x02 };
	/* realistic 40 MHz HE-like blob: HT + VHT + HE cap */
	static const u8 assoc_he40[] = {
		0x00, 0x04, 'A', 'P', '0', '1',
		45, 26, 0x2d, 0x1a, 0xef, 0x09, 0x03, 0xff, 0xff, 0, 1, 2, 3,
		4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18,
		191, 12, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09,
		0x0a, 0x0b, 0x0c,
		255, 21, 35, 0x0d, 0x0e, 0x0f, 0x10, 0x11, 0x12, 0x13, 0x14,
		0x15, 0x16, 0x17, 0x18, 0x19, 0x1a, 0x1b, 0x1c, 0x1d, 0x1e,
		0x1f, 0x20, 0x21 };
	/* truncated body: HT header says 26 B, only 4 present */
	static const u8 trunc_body[] = { 45, 26, 1, 2, 3, 4 };
	/* truncated header: a lone element id with no length byte */
	static const u8 trunc_hdr[] = { 0x01, 0x04, 0x82, 0x84, 0x8b, 0x96, 45 };
	/* truncated ext element: HE ext header says 21 B, only 3 present */
	static const u8 trunc_he[] = { 255, 21, 35, 1, 2, 3 };
	u8 buf[128];

	/* no IE chain */
	run("NULL chain", NULL, 0, 0x00);
	run("NULL with length ignored", NULL, 12, 0x00);
	run("empty chain", buf, 0, 0x00);

	/* single capabilities */
	run("SSID only", ssid, sizeof(ssid), 0x00);
	run("HT cap only -> 0x02", ht, sizeof(ht), 0x02);
	run("VHT cap only -> 0x04", vht, sizeof(vht), 0x04);
	run("HE cap only -> 0x08", he_cap, sizeof(he_cap), 0x08);
	run("HT operation only (EID 61) -> 0x00", ht_op, sizeof(ht_op), 0x00);
	run("VHT operation only (EID 192) -> 0x00", vht_op,
	    sizeof(vht_op), 0x00);
	run("HE operation ext 36 -> 0x00", he_op, sizeof(he_op), 0x00);
	memcpy(buf, he_op, sizeof(he_op));
	run("ext 255 non-HE ext id -> 0x00", buf, sizeof(he_op), 0x00);

	/* combinations */
	memcpy(buf, ht, sizeof(ht));
	memcpy(buf + sizeof(ht), vht, sizeof(vht));
	run("HT+VHT -> 0x06", buf, sizeof(ht) + sizeof(vht), 0x06);
	memcpy(buf, ht, sizeof(ht));
	memcpy(buf + sizeof(ht), he_cap, sizeof(he_cap));
	run("HT+HE -> 0x0a", buf, sizeof(ht) + sizeof(he_cap), 0x0a);
	memcpy(buf, vht, sizeof(vht));
	memcpy(buf + sizeof(vht), he_cap, sizeof(he_cap));
	run("VHT+HE -> 0x0c", buf, sizeof(vht) + sizeof(he_cap), 0x0c);
	memcpy(buf, ht, sizeof(ht));
	memcpy(buf + sizeof(ht), vht, sizeof(vht));
	memcpy(buf + sizeof(ht) + sizeof(vht), he_cap, sizeof(he_cap));
	run("HT+VHT+HE -> 0x0e", buf,
	    sizeof(ht) + sizeof(vht) + sizeof(he_cap), 0x0e);

	/* realistic associations */
	run("A49 HT20 assoc fixture -> 0x02", assoc_ht20,
	    sizeof(assoc_ht20), 0x02);
	run("40 MHz HE-like assoc -> 0x0e", assoc_he40,
	    sizeof(assoc_he40), 0x0e);
	memcpy(buf, ht, sizeof(ht));
	memcpy(buf + sizeof(ht), ht, sizeof(ht));
	run("duplicate HT caps -> 0x02", buf, 2u * sizeof(ht), 0x02);

	/* bounds-safe truncation */
	run("truncated HT body keeps prior walk -> 0x00", trunc_body,
	    sizeof(trunc_body), 0x00);
	memcpy(buf, vht, sizeof(vht));
	memcpy(buf + sizeof(vht), trunc_body, sizeof(trunc_body));
	run("VHT then truncated HT body -> 0x04", buf,
	    sizeof(vht) + sizeof(trunc_body), 0x04);
	run("truncated ext HE -> 0x00", trunc_he, sizeof(trunc_he), 0x00);
	memcpy(buf, ht, sizeof(ht));
	memcpy(buf + sizeof(ht), trunc_hdr, sizeof(trunc_hdr));
	run("HT then truncated header -> 0x02", buf,
	    sizeof(ht) + sizeof(trunc_hdr), 0x02);
	memcpy(buf, he_cap, sizeof(he_cap));
	memcpy(buf + sizeof(he_cap), trunc_hdr, sizeof(trunc_hdr));
	run("HE then truncated header -> 0x08", buf,
	    sizeof(he_cap) + sizeof(trunc_hdr), 0x08);

	/* bit values are the A51 mapping (not the vendor's own 0x0a encoding) */
	check("HT bit is 0x02", (hap_rate_ie_mode(ht, sizeof(ht)) & 0x02) != 0);
	check("VHT bit is 0x04",
	      (hap_rate_ie_mode(vht, sizeof(vht)) & 0x04) != 0);
	check("HE bit is 0x08",
	      (hap_rate_ie_mode(he_cap, sizeof(he_cap)) & 0x08) != 0);
	check("three-bit combo is 0x0e",
	      hap_rate_ie_mode(assoc_he40, sizeof(assoc_he40)) == 0x0e);


	/* ===== A51b: 0x07D5 body construction for values 0..4 ===== */
	{
		static const u8 body_rates[12] = {
			0x02, 0x04, 0x0b, 0x0c, 0x12, 0x16,
			0x18, 0x24, 0x30, 0x48, 0x60, 0x6c
		};
		static const u8 cap_he[58] = {
			
			0x01, 0x00, 0x01, 0x08, 0x00, 0x1e, 0x00, 0x00, 0x02, 0x30, 0x4e, 0x09, 
			0x6d, 0xc0, 0xb3, 0x06, 0x0e, 0x3f, 0x00, 0xfa, 0xff, 0xfa, 0xff, 0x00, 
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x19, 0x1c, 0xc7, 0x71, 0xff, 
			0x02, 0x89, 0x0f, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 
			0x00, 0x00, 0xff, 0x0e, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 
		};
		static const u8 cap_vht[24] = {
			
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x04, 0x00, 0x00, 0x00, 
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 
		};
		static const u8 cap_ht[44] = {
			
			0xff, 0x1e, 0x01, 0x03, 0x05, 0x00, 0x7f, 0x09, 0xff, 0xff, 0x00, 0x00, 
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 
		};
		u8 body[0x90];
		unsigned int v;
		const char *sha[5] = {
			"7ee1ac48ff2361eb3344998b2fdf9eac65f41980db14a8949b823ffc6a25ee77",
			"6f3c2c5bdac038d797e370bfb9800dd94264f521c5ac648a2e7cd6ecdef9725c",
			"49d5fee74d4a24b85fad80812230528d93a0f442ac447828796f276855f8d89a",
			"2ac73af2ca0521b0c39662a98456f60f58a12049981a5a3239dabba2fe408446",
			"e8217cfa6a10a0a6c31a418abd615c737753c8e8b7241bf4d6678aa3758f0fb0"
		};
		const char *hex[5] = {
			"01000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000c02040b0c121618243048606c000000",
			"010001000108001e000002304e096dc0b3060e3f00fafffaff0000000000000000191cc771ff02890f0000000000000000000000ff0e000000000000000000000000000004000000000000000000000000000000ff1e010305007f09ffff000000000000000000000000000000000000000000000000000000000000000000000c02040b0c121618243048606c020000",
			"010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000ff1e010305007f09ffff000000000000000000000000000000000000000000000000000000000000000000000c02040b0c121618243048606c020000",
			"010000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000ff1e010101007f09ffff000000000000000000000000000000000000000000000000000000000000000000000c02040b0c121618243048606c020000",
			"01000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000c02040b0c121618243048606c020000"
		};

		for (v = 0u; v <= 4u; v++)
			run_rate_body(v, 0x02u, body_rates, sha[v], hex[v],
				      v == 0u ? "A51b v0 (A49 control)" :
				      v == 1u ? "A51b v1 (frozen A51)" :
				      v == 2u ? "A51b v2 (mode-aware)" :
				      v == 3u ? "A51b v3 (v2+HT bw)" :
				      "A51b v4 (blocks-zero control)");

		/* frozen A51 (value 1) reproduces all three captured blocks */
		hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, body_rates, 0x02u, 1u);
		check("v1 keeps captured HE",
		      memcmp(body + 2u, cap_he, sizeof(cap_he)) == 0);
		check("v1 keeps captured VHT",
		      memcmp(body + 0x3c, cap_vht, sizeof(cap_vht)) == 0);
		check("v1 keeps captured HT",
		      memcmp(body + 0x54, cap_ht, sizeof(cap_ht)) == 0);

		/* mode-aware gating: value 2 with mode 0x06 keeps VHT, zero HE */
		hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, body_rates, 0x06u, 2u);
		check("v2 mode 0x06 keeps VHT captured",
		      memcmp(body + 0x3c, cap_vht, sizeof(cap_vht)) == 0);
		check("v2 mode 0x06 zeroes HE",
		      body[2] == 0u && body[0x3b] == 0u);
		/* mode 0x0e keeps both; mode 0x0a keeps HE, zero VHT */
		hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, body_rates, 0x0eu, 2u);
		check("v2 mode 0x0e keeps VHT",
		      memcmp(body + 0x3c, cap_vht, sizeof(cap_vht)) == 0);
		check("v2 mode 0x0e keeps HE",
		      memcmp(body + 2u, cap_he, sizeof(cap_he)) == 0);
		check("v2 mode 0x0e mode byte",
		      body[0x8d] == 0x0eu);
		hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, body_rates, 0x0au, 2u);
		check("v2 mode 0x0a keeps HE",
		      memcmp(body + 2u, cap_he, sizeof(cap_he)) == 0);
		check("v2 mode 0x0a zeroes VHT",
		      body[0x3c] == 0u && body[0x53] == 0u);
		/* value 3 HT[3]/HT[4] and captured HT bytes around them */
		hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, body_rates, 0x02u, 3u);
		check("v3 HT[3]=0x01", body[0x57] == 0x01u);
		check("v3 HT[4]=0x01", body[0x58] == 0x01u);
		check("v3 HT head captured",
		      body[0x54] == 0xffu && body[0x55] == 0x1eu &&
		      body[0x56] == 0x01u);
		/* value 4 forces the mode byte 0x02 and zeroes the blocks */
		hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, body_rates, 0x0eu, 4u);
		check("v4 mode byte forced 0x02", body[0x8d] == 0x02u);
		check("v4 blocks zero",
		      body[2] == 0u && body[0x3b] == 0u && body[0x3c] == 0u &&
		      body[0x53] == 0u && body[0x54] == 0u && body[0x7f] == 0u);
		/* unknown value >4 behaves as the mode-aware body (value 2) */
		hap_rate_ie_07d5_body(body, 0x0001u, 0x0cu, body_rates, 0x02u, 9u);
		check("v9 behaves as v2", body[0x8d] == 0x02u &&
		      body[2] == 0u && body[0x3c] == 0u &&
		      body[0x54] == 0xffu);
		/* AID and rates are written in every value */
		hap_rate_ie_07d5_body(body, 0x1234u, 0x0cu, body_rates, 0x02u, 2u);
		check("aid written", body[0] == 0x34u && body[1] == 0x12u);
		check("nrates/rates written",
		      body[0x80] == 0x0cu &&
		      memcmp(body + 0x81, body_rates, 12u) == 0);
	}


	/* ===== A51c: vendor IE->handle transform + value-5 bodies ===== */
	{
		static const u8 assoc_ie[146] = {
			0x00, 0x0c, 0x63, 0x75, 0x64, 0x79, 0x2d, 0x61, 0x70, 0x2d, 0x74, 0x65,
			0x73, 0x74, 0x01, 0x08, 0x02, 0x04, 0x0b, 0x16, 0x0c, 0x12, 0x18, 0x24,
			0x32, 0x04, 0x30, 0x48, 0x60, 0x6c, 0x21, 0x02, 0x00, 0x16, 0x30, 0x14,
			0x01, 0x00, 0x00, 0x0f, 0xac, 0x04, 0x01, 0x00, 0x00, 0x0f, 0xac, 0x04,
			0x01, 0x00, 0x00, 0x0f, 0xac, 0x02, 0x0c, 0x00, 0x2d, 0x1a, 0xff, 0x09,
			0x03, 0xff, 0xff, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x7f, 0x0a, 0x04, 0x00, 0x0a, 0x02, 0x01, 0x40, 0x00, 0x40, 0x00, 0x01,
			0xff, 0x02, 0x89, 0x0f, 0x46, 0x05, 0x70, 0x00, 0x00, 0x00, 0x00, 0x3b,
			0x1c, 0x54, 0x51, 0x53, 0x54, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79,
			0x7a, 0x7b, 0x7c, 0x7d, 0x7e, 0x7f, 0x80, 0x81, 0x83, 0x84, 0x85, 0x86,
			0x00, 0x82, 0x80, 0x87, 0x85, 0xdd, 0x07, 0x00, 0x50, 0xf2, 0x02, 0x00,
			0x01, 0x00,
		};
		static const u8 v5_rates[12] = {
			0x02, 0x04, 0x0b, 0x0c, 0x12, 0x16,
			0x18, 0x24, 0x30, 0x48, 0x60, 0x6c
		};
		static const u8 v5_ht[44] = {
			0xff, 0x1e, 0x01, 0x03, 0x05, 0x00, 0x7f, 0x09, 0xff, 0xff, 0x00, 0x00,
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
		};
		static const u8 v5_d1[16] = {
			0x01, 0x00, 0x03, 0x05, 0x02, 0x02, 0x02, 0x01,
			0x01, 0x01, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00
		};
		/* negatives: HT operation only (EID 61), VHT only (EID 191), a
		 * truncated HT Cap element (len 25) and no IE at all. */
		static const u8 ht_op_only[24] = {
			61, 22, 0x06, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00
		};
		static const u8 vht_only_ie[16] = {
			191, 12, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00
		};
		static const u8 trunc_ht[20] = {
			45, 25, 0x2c, 0x00, 0x03, 0xff, 0xff, 0x00,
			0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
			0x00, 0x00, 0x00, 0x00
		};
		u8 ht44[44], body[0x90], d1[16];
		u8 exp = 0xaa, sp = 0xaa, bw = 0xaa;
		char sha[65];
		int rc;

		rc = hap_rate_ie_user_cfg(assoc_ie, sizeof(assoc_ie), ht44,
					  &exp, &sp, &bw);
		check("v5 user_cfg rc", rc == 0);
		check("v5 ht44 bytes",
		      memcmp(ht44, v5_ht, sizeof(v5_ht)) == 0);
		check("v5 ampdu_exp 3", exp == 3u);
		check("v5 mpdu_spacing 5", sp == 5u);
		check("v5 bw_cap 1", bw == 1u);
		check("v5 fixture mode 0x02",
		      hap_rate_ie_mode(assoc_ie, sizeof(assoc_ie)) == 0x02u);
		sha256_hex(ht44, sizeof(ht44), sha);
		check("v5 ht44 sha",
		      strcmp(sha, "dc02a852f93d1e5d2918d1500be7bf34ea0ecf2594a96bdcc3dc05b2ef9a0095") == 0);

		hap_rate_ie_07d5_body_ie(body, 0x0001u, 0x0cu, v5_rates, 0x02u,
					 ht44);
		sha256_hex(body, sizeof(body), sha);
		check("v5 0x07D5 sha (=v2)",
		      strcmp(sha, "49d5fee74d4a24b85fad80812230528d93a0f442ac447828796f276855f8d89a") == 0);

		hap_rate_ie_07d1_body(d1, 0x0001u, exp, sp, 0x02u, bw);
		sha256_hex(d1, sizeof(d1), sha);
		check("v5 0x07D1 sha",
		      strcmp(sha, "69917ea692dfb360a96c8e2c36d757ea8f5afd60c365b0dc6fe5569ec539e430") == 0);
		check("v5 0x07D1 bytes", memcmp(d1, v5_d1, sizeof(d1)) == 0);

		rc = hap_rate_ie_user_cfg(NULL, 0u, ht44, &exp, &sp, &bw);
		check("v5 NULL IE -> ENOENT", rc == -ENOENT);
		check("v5 NULL zeroed", ht44[0] == 0u && exp == 0u &&
		      sp == 0u && bw == 0u);
		rc = hap_rate_ie_user_cfg(ht_op_only, sizeof(ht_op_only), ht44,
					  &exp, &sp, &bw);
		check("v5 HT-op-only -> ENOENT", rc == -ENOENT);
		rc = hap_rate_ie_user_cfg(vht_only_ie, sizeof(vht_only_ie), ht44,
					  &exp, &sp, &bw);
		check("v5 VHT-only -> ENOENT", rc == -ENOENT);
		rc = hap_rate_ie_user_cfg(trunc_ht, sizeof(trunc_ht), ht44,
					  &exp, &sp, &bw);
		check("v5 truncated HT -> ENOENT", rc == -ENOENT);
	}

	printf("A51 user-rate-ie mode KAT: %d passed, %d failed\n",
	       checks_total - checks_fail, checks_fail);
	return checks_fail ? 1 : 0;
}
