/* A65 (2026-12-07) host KAT - EAPOL version-1 acceptance in the DP RX eth
 * classifier (the client's real msg2 is 01 03 00 75 ...). */
#include <stdio.h>
#include <string.h>
#include "hi5622_sta_ops_logic.h"

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }
static void mk(u8 *eth, u8 ver, u8 type)
{
	memset(eth, 0, 140);
	eth[0] = 0x00; eth[1] = 0x0b; eth[2] = 0x86; eth[3] = 0x01; eth[4] = 0x2a; eth[5] = 0x00;
	eth[6] = 0x10; eth[7] = 0x7b; eth[8] = 0x44; eth[9] = 0xaa; eth[10] = 0xbb; eth[11] = 0xcc;
	eth[12] = 0x88; eth[13] = 0x8e;
	eth[14] = ver; eth[15] = type;
	eth[16] = 0x00; eth[17] = 0x75;
}
int main(void)
{
	u8 eth[140];

	mk(eth, 0x01, 0x03);
	check("EAPOL version 1 + type 3 accepted", hsop_rx_eth_classify(eth, 135, 0) == 1);
	mk(eth, 0x02, 0x03);
	check("EAPOL version 2 + type 3 accepted", hsop_rx_eth_classify(eth, 135, 0) == 1);
	mk(eth, 0x00, 0x03);
	check("EAPOL version 0 rejected", hsop_rx_eth_classify(eth, 135, 0) == 0);
	mk(eth, 0x03, 0x03);
	check("EAPOL version 3 rejected", hsop_rx_eth_classify(eth, 135, 0) == 0);
	mk(eth, 0x01, 0x02);
	check("EAPOL type 2 rejected (not Key)", hsop_rx_eth_classify(eth, 135, 0) == 0);
	mk(eth, 0x01, 0x04);
	check("EAPOL type 4 rejected (not Key)", hsop_rx_eth_classify(eth, 135, 0) == 0);
	mk(eth, 0x01, 0x03);
	eth[12] = 0x08; eth[13] = 0x00;
	check("non-EAPOL authorized still data-deliver",
	      hsop_rx_eth_classify(eth, 135, 1) == 2);
	check("non-EAPOL unauthorized dropped", hsop_rx_eth_classify(eth, 135, 0) == 0);
	mk(eth, 0x01, 0x03);
	check("short frame dropped", hsop_rx_eth_classify(eth, 10, 1) == 0);
	check("EAPOL pre-auth independent of authorized",
	      hsop_rx_eth_classify(eth, 135, 0) == hsop_rx_eth_classify(eth, 135, 1));
	printf("A65 EAPOL-version1 KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
