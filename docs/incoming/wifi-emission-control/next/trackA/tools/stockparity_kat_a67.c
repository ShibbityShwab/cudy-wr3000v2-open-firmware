/* A67 (2026-12-07) host KAT - protected-data mirror:
 * gate widened to protected AND unprotected data (same levers), protected
 * counter, dedup/one-pending retained, no writes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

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
int main(void)
{
	char *dt = slurp("hi5622_data_tx.c"), *hd = slurp("h2d_send.c");
	check("files readable", dt && hd);
	if (!dt || !hd) { free(dt); free(hd); return 1; }
	check("protected mirror gate (no !dec.protect)",
	      strstr(dt, "A67/A74: mirror ALL data frames") != NULL &&
	      strstr(dt, "hi5622_data_tx_notify_mode == 2u") != NULL &&
	      strstr(dt, "!hi5622_mgmt_ctl_parity") != NULL &&
	      strstr(dt, "!dec.protect && !d->eapol_mirror_pending") == NULL);
	check("gate still limited to the experiment levers",
	      strstr(dt, "hi5622_data_tx_notify_mode == 2u") != NULL &&
	      strstr(dt, "!hi5622_mgmt_ctl_parity") != NULL &&
	      strstr(dt, "mpdu_len <= sizeof(d->eapol_mirror_fifo[0].mpdu)") != NULL);
	check("A74b FIFO depth 16 + spinlock + N1 snapshot",
	      strstr(dt, "eapol_mirror_fifo[HDTX_MIRROR_FIFO_DEPTH]") != NULL &&
	      strstr(dt, "spin_lock_irqsave(&d->lock, flags)") != NULL &&
	      strstr(dt, "dropped_mirror_full++") != NULL &&
	      strstr(dt, "i < 8; i++") != NULL &&
	      strstr(dt, "memcpy(snap, frame,") != NULL &&
	      strstr(dt, "memcpy(hdtx_mirror.last_hdr, snap") != NULL);
	check("dedup retained", strstr(dt, "hdtx_mirror_dedup_check") != NULL &&
	      strstr(dt, "msecs_to_jiffies(40u)") != NULL);
	check("protected flag captured at queue time",
	      strstr(dt, "e->protected = dec.protect ? 1u : 0u;") != NULL);
	check("protected counter incremented on success",
	      strstr(dt, "if (d->eapol_mirror_protected)") != NULL &&
	      strstr(dt, "hdtx_mirror.mirrored_protected++") != NULL);
	check("row prints prot + non_eapol + fifo",
	      strstr(hd, "tx-witness direct-eapol: state=%s mirrored=%u prot=%u non_eapol=%u") != NULL &&
	      strstr(hd, "mirror_fifo_max=%u dropped_mirror_full=%u") != NULL);
	check("no writes", strstr(dt, "hi5622_fw_ram_write(") == NULL);
	free(dt); free(hd);
	printf("A67 protected-data-mirror KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
