/* A55f (2026-12-07) host KAT - the default-off F1 rate-vector config-key
 * builder (key 0x00E3) + body mapping + one-shot gate + the W3B-ext u328.
 * Compiles the same portable units the kernel module compiles:
 *   hi5622_ap_mlme_logic.c, h2d_send_logic.c (+ h2d_frames.c/hcc_core.c).
 */
#include <stdio.h>
#include <string.h>

#include "hi5622_ap_mlme_logic.h"
#include "h2d_send_logic.h"

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }

static const u8 mac[6] = { 0x14, 0xac, 0x60, 0x46, 0x83, 0x9d };

static void test_container(void)
{
	u8 body[20], wire[192], expect[48];
	unsigned int i;
	size_t n;

	hap_build_rate_vector_body(body, mac);
	check("body[0..3]=0", body[0] == 0 && body[1] == 0 && body[2] == 0 && body[3] == 0);
	check("body[4..9]=MAC", memcmp(body + 4, mac, 6) == 0);
	check("body[10..14]=0", body[10] == 0 && body[14] == 0);
	check("body[0x0F]=1", body[0x0f] == 1);
	check("body[0x10..11]=FF 0E", body[0x10] == 0xff && body[0x11] == 0x0e);
	check("body[0x12]=1", body[0x12] == 1);
	check("body[0x13]=0", body[0x13] == 0);

	/* the exact 48-B container for key 0x00E3 (proven g0-id1 carrier; the
	 * 4-B trailer is the fixed 0xff pad, there is NO CRC) */
	memset(expect, 0, sizeof(expect));
	expect[1] = 0x01; expect[4] = 48; expect[6] = 0x01;
	expect[10] = 0x5a; expect[11] = 0x5a; expect[16] = 0x01;
	expect[20] = 0xe3; expect[22] = 0x14;
	memcpy(expect + 24, body, 20);
	memset(expect + 44, 0xff, 4);
	n = hap_build_cfg_event(wire, sizeof(wire), 0x00e3u, body, 20, 0);
	check("cfg len 48", n == 48u);
	check("cfg bytes byte-exact", memcmp(wire, expect, 48) == 0);

	/* the same container for the accepted key 0x07D5 body (0x90 B): 172 B,
	 * trailer pad 0xff - proving the F1 container is the accepted shape. */
	memset(body, 0, sizeof(body));
	{
		u8 big[0x90];

		memset(big, 0, sizeof(big));
		n = hap_build_cfg_event(wire, sizeof(wire), 0x07d5u, big, 0x90u, 1u);
		check("0x07D5-shape len 172", n == 172u);
		check("0x07D5-shape key/len", wire[20] == 0xd5 && wire[21] == 0x07 &&
		      wire[22] == 0x90 && wire[23] == 0x00);
		check("0x07D5-shape hdr id 1", wire[6] == 1u && wire[1] == 1u &&
		      wire[10] == 0x5a && wire[11] == 0x5a);
		for (i = 0; i < 4u; i++)
			check("0x07D5-shape pad 0xff", wire[172u - 4u + i] == 0xffu);
	}
	check("bad body_len rejected", hap_build_cfg_event(wire, sizeof(wire),
	      0xe3u, body, 0, 0) == 0u);
}

static void test_gate(void)
{
	unsigned int sent = 0u;

	check("param 0 -> skip", hap_rate_vector_cfg_gate(0u, &sent) == 1 &&
	      sent == 0u);
	check("param 2 -> invalid", hap_rate_vector_cfg_gate(2u, &sent) == -22 &&
	      sent == 0u);
	check("fresh param 1 -> post", hap_rate_vector_cfg_gate(1u, &sent) == 0 &&
	      sent == 1u);
	check("second call -> skip", hap_rate_vector_cfg_gate(1u, &sent) == 1);
	check("NULL sent -> invalid", hap_rate_vector_cfg_gate(1u, NULL) == -22);
}

static void test_ext_u328(void)
{
	struct hi5622_w3b_ext e;
	char buf[400];

	hi5622_w3b_ext_extract(&e, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,
			       0x00000effu, 0u, 0u);
	check("ext u328 = 0x0EFF", e.u328 == 0x0effu);
	hi5622_w3b_ext_format(&e, buf, sizeof(buf));
	check("ext format u328", strstr(buf, "u328=0x0eff") != NULL);
}

int main(void)
{
	test_container();
	test_gate();
	test_ext_u328();
	printf("A55f rate-vector-cfg KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
