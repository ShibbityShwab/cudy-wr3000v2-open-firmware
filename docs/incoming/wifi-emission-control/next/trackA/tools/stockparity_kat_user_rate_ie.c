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

	printf("A51 user-rate-ie mode KAT: %d passed, %d failed\n",
	       checks_total - checks_fail, checks_fail);
	return checks_fail ? 1 : 0;
}
