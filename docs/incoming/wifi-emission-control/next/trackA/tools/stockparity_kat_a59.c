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
	f[36] = 0x02;			/* descriptor */
	f[37] = 0x00; f[38] = 0x8a;	/* key info 0x008A (u16 BE) */
	f[39] = 0x00; f[40] = 0x10;	/* key length 16 (u16 BE) */
	f[48] = 0x01;			/* replay counter u64 BE = 1 */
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
	{
		const u8 *eap = wire + 60 + 32;
		unsigned int i;
		int replay_ok = 1;

		check("EAPOL version/type/len", eap[0] == 0x02 && eap[1] == 0x03 &&
		      eap[2] == 0x00 && eap[3] == 0x5f);
		check("EAPOL descriptor 2", eap[4] == 0x02);
		check("EAPOL key info BIG-ENDIAN 0x008A",
		      eap[5] == 0x00 && eap[6] == 0x8a);
		check("EAPOL key length BIG-ENDIAN 0x0010",
		      eap[7] == 0x00 && eap[8] == 0x10);
		for (i = 9; i < 16; i++)
			if (eap[i] != 0x00)
				replay_ok = 0;
		check("EAPOL replay u64 BE = 1", replay_ok && eap[16] == 0x01);
		check("frame last byte zero", wire[60+130] == 0x00);
	}
	{
		char *d = slurp("hi5622_data_tx.c");

		check("data_tx synthetic msg1 uses the same BE layout",
		      d != NULL && strstr(d, "eap[5] = 0x00;") != NULL &&
		      strstr(d, "eap[6] = 0x88;") != NULL &&
		      strstr(d, "eap[7] = 0x00;") != NULL &&
		      strstr(d, "eap[8] = 0x10;") != NULL);
		free(d);
	}
	{
		const char *n1 = strstr(a, "notified_now = true;");
		const char *c1 = strstr(a, "hap_post_direct_eapol(req.sa, aid);");
		const char *d1 = strstr(a, "STA %pM ASSOCIATED");

		check("direct post after the notify path",
		      n1 && c1 && d1 && n1 < c1 && c1 < d1);
	}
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
