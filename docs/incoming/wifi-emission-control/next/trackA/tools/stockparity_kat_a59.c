/* A59 (2026-12-07) host KAT - direct-path EAPOL msg1 builder + corrected
 * class-5 identity filter + one-shot gate source guards. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hi5622_mgmt_logic.h"
#include "hi5622_ap_mlme_logic.h"

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }
static char *slurp(const char *p)
{
	FILE *f = fopen(p, "rb"); char *b; long n;
	if (!f) return NULL;
	fseek(f, 0, SEEK_END); n = ftell(f); fseek(f, 0, SEEK_SET);
	b = malloc((size_t)n + 1);
	if (!b || fread(b, 1, (size_t)n, f) != (size_t)n) { free(b); fclose(f); return NULL; }
	b[n] = 0; fclose(f); return b;
}
static void mk_data_frame(u8 *f)
{
	memset(f, 0, 131);
	f[0] = 0x08; f[1] = 0x02;
	{
		static const u8 llc[8] = { 0xaa, 0xaa, 0x03, 0x00, 0x00, 0x00, 0x88, 0x8e };

		memcpy(f + 24, llc, 8);
	}
	f[32] = 0x02; f[33] = 0x03; f[34] = 0x00; f[35] = 0x5f;
	f[36] = 0x02; f[37] = 0x8a; f[38] = 0x00; f[39] = 0x10; f[40] = 0x00;
	f[41] = 0x01;
}
int main(void)
{
	u8 frame[200], wire[1024];
	struct himg_tx_params p;
	size_t out = 0;
	char *a = slurp("hi5622_ap_mlme.c");
	unsigned int i, ok;

	check("ap_mlme.c readable", a != NULL);
	mk_data_frame(frame);
	memset(&p, 0, sizeof(p));
	p.frame = frame; p.frame_len = 131; p.band = 0; p.vap_id = 0;
	p.user_id = 0;
	ok = himg_build_hcc_mgmt_tx_data(wire, sizeof(wire), &out, &p) == 0;
	check("data builder accepts a 131-B data frame", ok);
	check("wire len 12+48+131", out == 191u);
	check("frame starts at wire+60", wire[60] == 0x08 && wire[61] == 0x02);
	check("LLC 888e", wire[60+24] == 0xaa && wire[60+31] == 0x8e &&
	      wire[60+30] == 0x88);
	check("EAPOL msg1 header", wire[60+32] == 0x02 && wire[60+33] == 0x03 &&
	      wire[60+35] == 0x5f && wire[60+37] == 0x8a &&
	      wire[60+39] == 0x10 && wire[60+41] == 0x01);
	/* type gate: mgmt frame rejected, too-short rejected */
	frame[0] = 0xb0;
	check("builder rejects mgmt-type frame",
	      himg_build_hcc_mgmt_tx_data(wire, sizeof(wire), &out, &p) != 0);
	frame[0] = 0x08;
	p.frame_len = 20;
	check("builder rejects short frame",
	      himg_build_hcc_mgmt_tx_data(wire, sizeof(wire), &out, &p) != 0);
	/* corrected class-5 identity */
	check("class-5 tuple accepted", hap_mgmt_desc_ok(0x00a4u, 5u, 0u, 0u, 0u) == 1);
	check("data node 0x02000000 rejected",
	      hap_mgmt_desc_ok(0u, 0u, 2u, 0u, 0u) == 0);
	check("data tuple cc/e4 rejected",
	      hap_mgmt_desc_ok(131u, 0u, 0u, 0x0effu, 0x0004u) == 0);
	/* one-shot/gate source guards */
	if (a) {
		check("ntm==2 gate", strstr(a, "hi5622_data_tx_notify_mode != 2u") != NULL);
		check("ctl-parity gate", strstr(a, "hi5622_mgmt_ctl_parity") != NULL);
		check("one-shot guard", strstr(a, "hap.direct_eapol_guard") != NULL);
		check("40ms dedup", strstr(a, "msecs_to_jiffies(40u)") != NULL);
		check("direct post name", strstr(a, "ap_mlme_eapol_probe") != NULL);
		check("class-5 scan anchors",
		      strstr(a, "0x0015ca08u + 0xdf4u + 0x14u * c") != NULL &&
		      strstr(a, "hap_mgmt_class_scan") != NULL);
	}
	check("direct row contract",
	      strstr(a, "hap_post_direct_eapol(req.sa, aid)") != NULL);
	check("no writes", strstr(a, "hi5622_fw_ram_write(") == NULL &&
	      strstr(a, "hi5622_reg_write(") == NULL);
	for (i = 0; i < 1u; i++) { }
	free(a);
	printf("A59 direct-eapol/class5 KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
