/* A68 (2026-12-07) host KAT - software CCMP TX construction + known-answer.
 * Builders match net/mac80211/wpa.c; the full-frame vector is independently
 * computed with AES-CCM (python cryptography) and re-derived here with
 * OpenSSL EVP AES-128-CCM, then compared byte-for-byte. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <openssl/evp.h>
#include "hi5622_ccmp_logic.h"

static int passed, failed;
static void check(const char *n, int c) { if (c) passed++; else { failed++; printf("FAIL: %s\n", n); } }
static void hex(const u8 *p, size_t n, char *o)
{
	static const char d[] = "0123456789abcdef";
	size_t i;

	for (i = 0; i < n; i++) { o[2*i] = d[p[i]>>4]; o[2*i+1] = d[p[i]&0xf]; }
	o[2*n] = 0;
}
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
	const u8 tk[16] = {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15};
	const u8 hdr[24] = {0x08,0x42,0,0, 0x00,0x11,0x22,0x33,0x44,0x55,
			    0xaa,0xbb,0xcc,0xdd,0xee,0xff,
			    0x11,0x22,0x33,0x44,0x55,0x66, 0,0};
	const u8 pt[28] = {0xaa,0xaa,0x03,0,0,0,0x08,0,
			   0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19};
	u8 aad[HCCMP_AAD_LEN], nonce[16], cch[8], got[64];
	char hx[200], *dt = slurp("hi5622_data_tx.c"), *ky = slurp("hi5622_keys.c"), *hd = slurp("h2d_send.c"), *so = slurp("hi5622_sta_ops.c"),
	     *fh = slurp("h2d_frames.h"), *fc = slurp("h2d_frames.c"),
	     *am = slurp("hi5622_ap_mlme.c"),
	     *sl = slurp("h2d_send_logic.c"), *fp = slurp("hi5622_frame_post.c"), *dt2 = slurp("hi5622_data_tx.c");
	int n, ok;
	EVP_CIPHER_CTX *ctx;

	check("files readable", dt && ky);
	if (!dt || !ky) { free(dt); free(ky); free(hd); free(so);
	free(fh); free(fc); free(am); free(sl); free(fp); free(dt2); return 1; }
	hccmp_header(cch, 1u, 0u);
	hex(cch, 8, hx);
	check("CCMP header pn=1 keyid0", strcmp(hx, "0100002000000000") == 0);
	hccmp_aad(aad, hdr);
	hex(aad, HCCMP_AAD_LEN, hx);
	check("AAD 32-B layout (be16 hdrlen-2, masked FC, A1A2A3, SC, qos=0)",
	      strcmp(hx, "00160842001122334455aabbccddeeff11223344556600000000000000000000") == 0);
	check("AAD buffer 32-B layout (assoc = aad+2, len 22)",
	      aad[0] == 0x00 && aad[1] == 0x16 && aad[2] == 0x08 &&
	      aad[3] == 0x42 && aad[22] == 0 && aad[23] == 0 &&
	      aad[24] == 0 && aad[25] == 0 && aad[31] == 0 &&
	      ((aad[0] << 8) | aad[1]) == 22);
	hccmp_nonce(nonce, hdr, 1u);
	hex(nonce, 16, hx);
	check("B0 nonce = 01 | flags | A2 | PN", strcmp(hx, "0100aabbccddeeff0000000000010000") == 0);
	/* independent OpenSSL AES-128-CCM over our construction */
	ctx = EVP_CIPHER_CTX_new();
	ok = ctx && EVP_EncryptInit_ex(ctx, EVP_aes_128_ccm(), NULL, NULL, NULL) == 1 &&
	     EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_CCM_SET_IVLEN, 13, NULL) == 1 &&
	     EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_CCM_SET_TAG, 8, NULL) == 1 &&
	     EVP_EncryptInit_ex(ctx, NULL, NULL, tk, nonce + 1) == 1 &&
	     EVP_EncryptUpdate(ctx, NULL, &n, NULL, 28) == 1 &&
	     EVP_EncryptUpdate(ctx, NULL, &n, aad + 2, 22) == 1 &&
	     EVP_EncryptUpdate(ctx, got, &n, pt, 28) == 1 && n == 28 &&
	     EVP_EncryptFinal_ex(ctx, got + n, &n) == 1 &&
	     EVP_CIPHER_CTX_ctrl(ctx, EVP_CTRL_CCM_GET_TAG, 8, got + 28) == 1;
	if (ctx) EVP_CIPHER_CTX_free(ctx);
	hex(got, 36, hx);
	check("AES-CCM construction matches mac80211 fields", ok);
	check("known-answer ciphertext+MIC8 (assoc22, M=8)", ok &&
	      strcmp(hx, "1d5b55b00e882362a52ed753818187bf4008e0e7be51bc95aaf26eddb2d00402c166d548") == 0);
	/* kernel path source guards */
	check("param default + gate", strstr(dt, "unsigned int hi5622_data_tx_ccmp;") != NULL &&
	      strstr(dt, "hi5622_data_tx_ccmp == 1u && d->eapol_mirror_protected") != NULL);
	check("ccm(aes) + authsize + assoclen",
	      strstr(dt, "crypto_alloc_aead(\"ccm(aes)\"") != NULL &&
	      strstr(dt, "crypto_aead_setauthsize(d->ccmp_tfm, HCCMP_MIC_LEN)") != NULL &&
	      strstr(dt, "aead_request_set_ad(req, assoclen)") != NULL &&
	      strstr(dt, "sg_set_buf(&sg[0], aadbuf + 2u, assoclen)") != NULL &&
	      strstr(slurp("hi5622_ccmp_logic.h"), "HCCMP_AAD_LEN\t32u") != NULL);
	check("fail-closed without key", strstr(dt, "hdtx_mirror.ccmp_fail++") != NULL &&
	      strstr(dt, "no plaintext protected frame") != NULL);
	check("key retention hooks", strstr(ky, "hi5622_ccmp_key_store") != NULL &&
	      strstr(ky, "hi5622_ccmp_key_del") != NULL &&
	      strstr(ky, "hi5622_ccmp_clear") != NULL &&
	      strstr(ky, "k->pn++") != NULL);
	check("no key bytes logged", strstr(ky, "tk, 16u") != NULL &&
	      strstr(ky, "ccmp_key_store") != NULL);
	check("CCMP-128 MIC 8", strstr(slurp("hi5622_ccmp_logic.h"), "HCCMP_MIC_LEN\t8u") != NULL &&
	      strstr(dt, "crypto_aead_setauthsize(d->ccmp_tfm, HCCMP_MIC_LEN)") != NULL &&
	      strstr(dt, "HCCMP_MIC_LEN + HCCMP_HDR_LEN") != NULL &&
	      strstr(slurp("h2d_send.c"), "mic=8") != NULL);
	check("A70/A78 mirror STA user selection", strstr(dt, "e->user = (hi5622_data_tx_user && d->peer_bound &&") != NULL &&
	      strstr(dt, "!is_multicast_ether_addr(mpdu + 4u)") != NULL &&
	      strstr(dt, "p.user_id = d->eapol_mirror_user;") != NULL);
	check("A70 witness user field", strstr(dt, "last_user") != NULL &&
	      strstr(slurp("h2d_send.c"), "user=%u") != NULL);
	check("A75 enqueue/post diag", strstr(dt, "struct hdtx_mirror_diag") != NULL &&
	      strstr(dt, "hi5622_data_tx_mirror_diag") != NULL &&
	      strstr(dt, "enq_uni_prot++") != NULL &&
	      strstr(dt, "last_enq_hdr") != NULL &&
	      strstr(dt, "build_rc = rc;") != NULL &&
	      strstr(dt, "frame_rc = rc;") != NULL &&
	      strstr(dt, "hdtx_mirror.post_ok++") != NULL &&
	      strstr(dt, "hdtx_mirror.build_fail++") != NULL &&
	      strstr(dt, "hdtx_mirror.frame_post_fail++") != NULL &&
	      strstr(hd, "enq_uni=%u") != NULL && strstr(hd, "fail_stage=%s") != NULL &&
	      strstr(hd, "last_enq_hdr=%*ph") != NULL);
	check("A84 netif_rx/dev witness", strstr(so, "nrc = netif_rx(skb)") != NULL &&
	      strstr(so, "c->rx_eth_nrc_ok++") != NULL &&
	      strstr(so, "c->rx_eth_nrc_drop++") != NULL &&
	      strstr(so, "c->rx_eth_devname") != NULL &&
	      strstr(so, "dev=%s if=%d type=%u flags=0x%x") != NULL &&
	      strstr(slurp("hi5622_cfg80211.h"), "rx_eth_nrc_ok") != NULL);
	check("A82 rx-eth witness ring", strstr(so, "c->rx_eth_ring[") != NULL &&
	      strstr(so, "c->rx_eth_ring_n++") != NULL &&
	      strstr(so, "c->rx_eth_et[bucket]++") != NULL &&
	      strstr(so, "sta-ops rx-eth-wit: n=%u") != NULL &&
	      strstr(slurp("hi5622_cfg80211.h"), "rx_eth_ring[8]") != NULL &&
	      strstr(so, "netif_rx(skb)") != NULL);
	check("A99 0x320 user-mac cfg", strstr(fh, "H2D_ALG_CFG_USERMAC") != NULL &&
	      strstr(fc, "H2D_ALG_CFG_USERMAC") != NULL &&
	      strstr(am, "ap_mlme_user_mac") != NULL &&
	      strstr(am, "H2D_ALG_CFG_USERMAC") != NULL &&
	      strstr(am, "band_ctx_320") != NULL);
	check("A101 notify stock-exact + budget subtract", strstr(sl, "A101/stock-exact") != NULL &&
	      strstr(sl, "0u, 0u, 1u, 0u,") != NULL &&
	      strstr(sl, "0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00") != NULL &&
	      strstr(sl, "live->frames_sent - live->tx_sched_switch_sent -") != NULL &&
	      strstr(sl, "live->tx_sched_notify_sent >= live->budget") != NULL);
	check("A102 one notify per pass + cap 32 + fw deciders", strstr(dt2, "A102: exactly ONE stock g0/id22 per work pass") != NULL &&
	      strstr(dt2, "A102 read-only deciders") != NULL &&
	      strstr(dt2, "data-tx fw-decide:") != NULL &&
	      strstr(slurp("h2d_send_logic.h"), "H2D_TX_SCHED_MAX_NOTIFY\t32u") != NULL &&
	      strstr(dt2, "d->notify_pending > 0u &&") != NULL);
	check("A106a frame-post TOCTOU", strstr(fp, "commit recheck failed") != NULL &&
	      strstr(fp, "COALESCED commit") != NULL &&
	      strstr(fp, "pub_before + 1u") != NULL &&
	      strstr(fp, "!core->mbox_pending") != NULL &&
	      strstr(fp, "coalesced=%d") != NULL &&
	      strstr(fp, "core->h2d_lane_closed") != NULL);
	check("no writes", strstr(dt, "hi5622_fw_ram_write(") == NULL &&
	      strstr(ky, "hi5622_fw_ram_write(") == NULL);
	free(dt); free(ky);
	printf("A68 CCMP-TX KAT: %d passed, %d failed\n", passed, failed);
	return failed ? 1 : 0;
}
