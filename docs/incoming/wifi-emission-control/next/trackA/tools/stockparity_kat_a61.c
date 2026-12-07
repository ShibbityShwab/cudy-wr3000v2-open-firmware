/* A61 (2026-12-07) host KAT - DP RX Ethernet-MSU delivery + bounded early
 * drain: ethertype/EAPOL classification, the eth-vs-802.11 lane split, the
 * early-drain bounds/gating, real-pending log and no-write guards. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "hi5622_sta_ops_logic.h"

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
static void mk(u8 *eth, u16 et, u8 eapol_type)
{
	memset(eth, 0, 140);
	eth[0] = 0x02; eth[1] = 0x11; eth[2] = 0x22;	/* DA */
	eth[6] = 0x02; eth[7] = 0x33; eth[8] = 0x44;	/* SA */
	eth[12] = (u8)(et >> 8); eth[13] = (u8)et;
	eth[14] = 0x02; eth[15] = eapol_type;
}
int main(void)
{
	u8 eth[140];
	char *a_dp = NULL, *a_dt = NULL, *a_sa = NULL;
	char *dp, *dt, *sa;

	check("files readable",
	      (a_dp = slurp("hi5622_dp_txrx.c")) != NULL &&
	      (a_dt = slurp("hi5622_data_tx.c")) != NULL &&
	      (a_sa = slurp("hi5622_sta_ops.c")) != NULL);
	dp = a_dp; dt = a_dt; sa = a_sa;
	if (!dp || !dt || !sa) { free(dp); free(dt); free(sa); return 1; }
	/* classification */
	mk(eth, 0x888e, 0x03);
	check("EAPOL-Key eth MSDU -> pre-auth deliver",
	      hsop_rx_eth_classify(eth, 140, 0) == 1);
	check("EAPOL-Key accepted while unauthorized",
	      hsop_rx_eth_classify(eth, 140, 0) == hsop_rx_eth_classify(eth, 140, 1));
	mk(eth, 0x888e, 0x00);
	check("non-Key EAPOL -> drop", hsop_rx_eth_classify(eth, 140, 1) == 0);
	mk(eth, 0x0800, 0x03);
	check("non-EAPOL authorized -> data deliver",
	      hsop_rx_eth_classify(eth, 140, 1) == 2);
	check("non-EAPOL unauthorized -> drop",
	      hsop_rx_eth_classify(eth, 140, 0) == 0);
	check("short eth -> drop", hsop_rx_eth_classify(eth, 10, 1) == 0);
	/* DP lane split + counters + real pending log */
	check("DP EAPOL eth branch", strstr(dp, "et == 0x888eu") != NULL &&
	      strstr(dp, "hi5622_sta_ops_rx_deliver_eth(t->ctx, pl") != NULL &&
	      strstr(dp, "hi5622_sta_ops_rx_deliver(t->ctx, pl") != NULL);
	check("DP rx_eapol_eth counter", strstr(dp, "rx_eapol_eth") != NULL);
	check("DP real pending log", strstr(dp, "real_pending=%u") != NULL &&
	      strstr(dp, "u32 real_pending = (cw - t->rx_cmp_cons)") != NULL);
	/* early drain bounds/gating */
	check("early drain bounds", strstr(dt, "HDTX_RX_EARLY_ITERS\t120u") != NULL &&
	      strstr(dt, "HDTX_RX_EARLY_MS\t500u") != NULL);
	check("early drain gated ntm==2", strstr(dt, "hi5622_data_tx_notify_mode == 2u") != NULL &&
	      strstr(dt, "hi5622_dp_rx_drain_now(ctx)") != NULL);
	check("early drain cancel on remove",
	      strstr(dt, "cancel_delayed_work_sync(&d->rx_early_drain)") != NULL &&
	      strstr(dt, "cancel_work_sync(&d->rate_probe_work)") != NULL &&
	      strstr(dt, "cancel_work_sync(&d->eapol_mirror_work)") != NULL);
	/* eth delivery function + ratelimited dmesg */
	check("eth delivery function present", strstr(sa, "void hi5622_sta_ops_rx_deliver_eth(") != NULL &&
	      strstr(sa, "net_ratelimit()") != NULL &&
	      strstr(sa, "key_info=0x%04x") != NULL &&
	      strstr(sa, "eth_type_trans(skb, dev)") != NULL);
	check("no writes", strstr(dp, "hi5622_fw_ram_write(") == NULL &&
	      strstr(dt, "hi5622_fw_ram_write(") == NULL &&
	      strstr(sa, "hi5622_fw_ram_write(") == NULL);
	free(dp); free(dt); free(sa);
	printf("A61 rx-eth/early-drain KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
