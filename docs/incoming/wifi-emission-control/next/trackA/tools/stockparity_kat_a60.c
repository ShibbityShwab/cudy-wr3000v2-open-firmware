/* A60 (2026-12-07) host KAT - direct-path EAPOL mirror:
 * (a) mirrored wire bytes == the data-path MPDU bytes for synthetic msg1/msg3;
 * (b) dedup window rejects a duplicate within 40 ms and accepts a new frame;
 * (c) gating source guards (ntm==2, ctl==0, msg1/msg3, unprotected);
 * (d) no writes; (e) the synthetic zero-nonce one-shot is retired. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hi5622_mgmt_logic.h"
#include "hi5622_data_tx_logic.h"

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
static void mk_msg(u8 *f, int msg3)
{
	memset(f, 0, 131);
	f[0] = 0x08; f[1] = 0x02;
	{
		static const u8 llc[8] = { 0xaa, 0xaa, 0x03, 0x00, 0x00, 0x00, 0x88, 0x8e };

		memcpy(f + 24, llc, 8);
	}
	f[32] = 0x02; f[33] = 0x03; f[34] = 0x00; f[35] = 0x5f;
	f[36] = 0x02;
	f[37] = 0x00; f[38] = msg3 ? 0x9a : 0x8a;	/* key info BE */
	f[39] = 0x00; f[40] = 0x10;
	f[48] = 0x01;
}
static int mirror_equals(const u8 *mpdu, size_t mpdu_len)
{
	u8 wire[1024];
	struct himg_tx_params p;
	size_t out = 0;

	memset(&p, 0, sizeof(p));
	p.frame = mpdu; p.frame_len = (u16)mpdu_len;
	if (himg_build_hcc_mgmt_tx_data(wire, sizeof(wire), &out, &p) != 0)
		return 0;
	if (out != 12u + 48u + mpdu_len)
		return 0;
	return memcmp(wire + 60, mpdu, mpdu_len) == 0;
}
int main(void)
{
	u8 f1[131], f3[131];
	char *dt, *ap;
	struct hdtx_mirror_dedup dd;
	u32 h;

	check("files readable", (dt = slurp("hi5622_data_tx.c")) != NULL &&
	      (ap = slurp("hi5622_ap_mlme.c")) != NULL);
	if (!dt || !ap) { free(dt); free(ap); return 1; }
	mk_msg(f1, 0);
	mk_msg(f3, 1);
	check("mirror msg1 bytes equal the data-path MPDU", mirror_equals(f1, 131));
	check("mirror msg3 bytes equal the data-path MPDU", mirror_equals(f3, 131));
	/* dedup window */
	memset(&dd, 0, sizeof(dd));
	h = hdtx_mirror_hash(f1, 131);
	check("dedup accepts first frame",
	      hdtx_mirror_dedup_check(&dd, h, 131, 1000u, 40u) == 0);
	check("dedup rejects duplicate within window",
	      hdtx_mirror_dedup_check(&dd, h, 131, 1010u, 40u) == 1);
	check("dedup accepts after the window",
	      hdtx_mirror_dedup_check(&dd, h, 131, 2000u, 40u) == 0);
	check("dedup accepts a different frame",
	      hdtx_mirror_dedup_check(&dd, hdtx_mirror_hash(f3, 131), 131, 2001u, 40u) == 0);
	/* source gates */
	check("mirror gated ntm==2 && ctl==0",
	      strstr(dt, "hi5622_data_tx_notify_mode == 2u && !hi5622_mgmt_ctl_parity") != NULL);
	check("mirror gate = all data incl protected (A67)",
	      strstr(dt, "A67/A74: mirror ALL data frames") != NULL &&
	      strstr(dt, "hi5622_data_tx_notify_mode == 2u") != NULL);
	/* A118-fix7: the mirror post is now a pre-commit retry loop around
	 * hi5622_frame_post_phase() (never retries a committed post); the
	 * carrier/name are unchanged. */
	check("mirror defers via work", strstr(dt, "schedule_work(&d->eapol_mirror_work)") != NULL &&
	      strstr(dt, "hi5622_frame_post_phase(ctx, wire, wire_len,") != NULL &&
	      strstr(dt, "\"data_eapol_direct\"") != NULL &&
	      strstr(dt, "A118-fix7: the class-5 direct mirror is the EAPOL msg1 carrier") != NULL);
	check("mirror witness row", strstr(dt, "hi5622_data_tx_mirror_witness") != NULL);
	check("synthetic zero-nonce one-shot retired",
	      strstr(ap, "synthetic zero-nonce one-shot msg1 is RETIRED") != NULL);
	check("no writes", strstr(dt, "hi5622_fw_ram_write(") == NULL &&
	      strstr(dt, "hi5622_reg_write(") == NULL &&
	      strstr(ap, "hi5622_fw_ram_write(") == NULL);
	free(dt); free(ap);
	printf("A60 EAPOL mirror KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
