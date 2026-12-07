/* A66 (2026-12-07) host KAT - data-plane extensions:
 * (A) TX mirror of ALL unprotected data frames (ntm==2/ctl==0) with dedup;
 * (B) RX eth whitelist (EAPOL/IPv4/ARP/IPv6) + non-EAPOL delivery counters;
 * no-write / default-off guards. */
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
static void mk(u8 *eth, u16 et)
{
	memset(eth, 0, 140);
	eth[0] = 0x00; eth[6] = 0x02; eth[12] = (u8)(et >> 8); eth[13] = (u8)et;
	eth[14] = 0x01; eth[15] = 0x03;
}
int main(void)
{
	char *dt = slurp("hi5622_data_tx.c"), *dp = slurp("hi5622_dp_txrx.c"),
	     *so = slurp("hi5622_sta_ops.c"), *hd = slurp("h2d_send.c");
	u8 eth[140];
	check("files readable", dt && dp && so && hd);
	if (!dt || !dp || !so || !hd) { free(dt); free(dp); free(so); free(hd); return 1; }
	/* A66-A mirror gate: all unprotected data, no EAPOL-msg restriction */
	check("mirror gate = all data incl protected (A67)",
	      strstr(dt, "A67: mirror ALL data frames") != NULL &&
	      strstr(dt, "hi5622_data_tx_notify_mode == 2u && !hi5622_mgmt_ctl_parity &&") != NULL);
	check("mirror dedup retained",
	      strstr(dt, "hdtx_mirror_dedup_check") != NULL &&
	      strstr(dt, "msecs_to_jiffies(40u)") != NULL);
	check("mirror non-EAPOL counter + ethertype",
	      strstr(dt, "mirrored_non_eapol") != NULL &&
	      strstr(dt, "last_etype") != NULL);
	/* A66-B whitelist */
	check("RX whitelist ethertypes",
	      strstr(dp, "et == 0x888eu || et == 0x0800u ||") != NULL &&
	      strstr(dp, "et == 0x0806u || et == 0x86ddu") != NULL);
	check("non-EAPOL whitelisted -> deliver_eth, others old path",
	      strstr(dp, "hi5622_sta_ops_rx_deliver_eth(t->ctx, pl") != NULL &&
	      strstr(dp, "hi5622_sta_ops_rx_deliver(t->ctx, pl") != NULL);
	check("RX data-eth counters", strstr(dp, "rx_data_eth") != NULL &&
	      strstr(dp, "rx_last_et") != NULL);
	/* classifier behaviour unchanged for the whitelisted classes */
	mk(eth, 0x0800);
	check("IPv4 authorized -> data deliver",
	      hsop_rx_eth_classify(eth, 135, 1) == 2);
	check("IPv4 unauthorized -> drop", hsop_rx_eth_classify(eth, 135, 0) == 0);
	mk(eth, 0x0806);
	check("ARP authorized -> data deliver", hsop_rx_eth_classify(eth, 135, 1) == 2);
	mk(eth, 0x86dd);
	check("IPv6 authorized -> data deliver", hsop_rx_eth_classify(eth, 135, 1) == 2);
	mk(eth, 0x888e);
	check("EAPOL still pre-auth (unchanged)",
	      hsop_rx_eth_classify(eth, 135, 0) == 1);
	/* delivered non-EAPOL counters + rows */
	check("delivered data_eth counters",
	      strstr(so, "c->sta_ops_rx_data_eth++") != NULL &&
	      strstr(so, "c->sta_ops_rx_last_et = et;") != NULL);
	check("sta-ops wire row extension",
	      strstr(so, "data_eth=%u last_et=0x%04x last_len=%u") != NULL);
	check("mirror witness row extension",
	      strstr(hd, "non_eapol=%u ccmp=%u fail=%u pn=0x%08x keyid=%u user=%u mic=8 uni_prot=%u uni_user=%u uni_nouser=%u mcast_prot=%u last_uni_user=%u last_uni_prot=%u last_uni_fc=0x%04x last_uni_len=%u last_uni_hdr=%*ph last_len=%u last_et=0x%04x") != NULL);
	check("no writes", strstr(dt, "hi5622_fw_ram_write(") == NULL &&
	      strstr(dp, "hi5622_fw_ram_write(") == NULL &&
	      strstr(so, "hi5622_fw_ram_write(") == NULL);
	free(dt); free(dp); free(so); free(hd);
	printf("A66 data-plane KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
