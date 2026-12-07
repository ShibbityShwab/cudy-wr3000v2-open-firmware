/* A55g (2026-12-07) host KAT - the read-only class/queue witness vectors:
 *  - W3B-ext b1d (user+0x1D) extraction/format;
 *  - source guard: the four witness rows/labels exist, the sampling bound is
 *    <= 64, and the witness code performs no writes (no fw/register write
 *    helper appears in h2d_send.c).
 * Run from the tree root (run-kat.sh does cd "$TREE").
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "h2d_send_logic.h"

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }

static char *slurp(const char *p, size_t *len)
{
	FILE *f = fopen(p, "rb");
	char *b;
	size_t n;

	if (!f)
		return NULL;
	fseek(f, 0, SEEK_END);
	n = (size_t)ftell(f);
	fseek(f, 0, SEEK_SET);
	b = malloc(n + 1);
	if (!b) { fclose(f); return NULL; }
	if (fread(b, 1, n, f) != n) { free(b); fclose(f); return NULL; }
	b[n] = 0;
	fclose(f);
	if (len)
		*len = n;
	return b;
}

static void test_b1d(void)
{
	struct hi5622_w3b_ext e;
	char buf[400];

	hi5622_w3b_ext_extract(&e, 0x00020001u, 0x0000ff00u, 0u, 0u, 0u, 0u,
			       0u, 0u, 0u, 0u, 0u, 0u);
	check("b1d from w1c byte1", e.b1d == 0xffu);
	check("b1c from w1c byte0", e.b1c == 0x00u);
	hi5622_w3b_ext_format(&e, buf, sizeof(buf));
	check("format has b1d", strstr(buf, "b1d=0xff") != NULL);
	hi5622_w3b_ext_extract(&e, 0u, 0x00001d00u, 0u, 0u, 0u, 0u, 0u, 0u,
			       0u, 0u, 0u, 0u);
	check("b1d 0x1d", e.b1d == 0x1du);
}

static void test_source_guard(void)
{
	char *h = slurp("h2d_send.c", NULL);
	char *d = slurp("hi5622_dp_txrx.c", NULL);
	char *hl, *dl;

	check("h2d_send.c readable", h != NULL);
	check("hi5622_dp_txrx.c readable", d != NULL);
	if (!h || !d) { free(h); free(d); return; }
	check("W-CLASS row", strstr(h, "tx-witness class:") != NULL);
	check("W-CLASS CA 0x0018b34c", strstr(h, "0x0018b34cu") != NULL);
	check("W-CLASS graceful unavailable",
	      strstr(h, "desc=unavailable") != NULL);
	check("W-TXQ row", strstr(h, "tx-witness txq-state:") != NULL);
	check("W-TXQ bounded samples <=64",
	      strstr(h, "H2D_TXQ_MAX_SAMPLES") != NULL &&
	      atoi(strstr(h, "H2D_TXQ_MAX_SAMPLES") + 20) <= 64);
	check("W-LS state row", strstr(h, "tx-witness logstore-state:") != NULL);
	check("W-LS 7 new ids", strstr(h, "0x02cdu") != NULL &&
	      strstr(h, "0x030fu") != NULL);
	/* no-write proof: the witness file uses no firmware/register write */
	check("W no fw write in h2d_send.c",
	      strstr(h, "hi5622_fw_ram_write(") == NULL &&
	      strstr(h, "hi5622_reg_write(") == NULL);
	check("W-RING row in dp_txrx", strstr(d, "tx-witness ringctl:") != NULL);
	check("W-RING accessor", strstr(d, "hi5622_dp_tx_ringctl(") != NULL);
	check("W-RING byte7 mask", strstr(d, "0xe0u") != NULL);
	free(h); free(d);
	(void)hl; (void)dl;
}

int main(void)
{
	test_b1d();
	test_source_guard();
	printf("A55g witness KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
