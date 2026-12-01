// SPDX-License-Identifier: GPL-2.0
/*
 * hi5622_keepalive.c - the driver-side TX keep-alive (lane wifi-emission-control
 * round 82).  The firmware's MAC-start/arm supervisor is TX-event driven with a
 * 40000-unit deadline; the stock's own beacon submissions keep it alive.  The
 * bench proved a canned mgmt frame every ~15 s keeps the BSS on air, so the
 * driver now does it itself: a delayed work posts one benign auth frame through
 * the proven g0/id6 carrier while the AP is started.
 */
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/pci.h>
#include <linux/workqueue.h>

#include "hi5622_driver.h"
#include "hi5622_frame_post.h"
#include "hi5622_mgmt_logic.h"
#include "hi5622_keepalive.h"
#include "hi5622_cfg80211.h"

static struct delayed_work hi5622_keepalive_work;
static struct hi5622_pci *hi5622_keepalive_ctx;
static unsigned int hi5622_keepalive_ms;
module_param_named(keepalive_ms, hi5622_keepalive_ms, uint, 0644);
MODULE_PARM_DESC(keepalive_ms,
		 "driver TX keep-alive: post one benign mgmt frame every N ms while the AP is up (0=off default; the bench uses 10000-15000)");

static void hi5622_keepalive_fn(struct work_struct *w)
{
	struct hi5622_pci *ctx = hi5622_keepalive_ctx;
	struct hi5622_cfg80211 *c;
	u8 frame[30];
	himg_u8 wire[512];
	size_t wire_len = 0;
	struct himg_tx_params hp;
	struct wireless_dev *wdev;

	(void)w;
	if (!ctx || !ctx->cfg)
		return;
	c = ctx->cfg;
	if (!c->wiphy || !c->vap_wdev[0] || !c->vap_dev[0])
		return;
	wdev = c->vap_wdev[0];
	memset(frame, 0, sizeof(frame));
	frame[0] = 0xB0;				/* auth response */
	frame[4] = 0x02; frame[9] = 0x01;		/* DA 02:00:00:00:00:01 */
	memcpy(frame + 10, c->vap_dev[0]->dev_addr, ETH_ALEN);
	memcpy(frame + 16, c->vap_dev[0]->dev_addr, ETH_ALEN);
	frame[24] = 0x00; frame[27] = 0x02;
	memset(&hp, 0, sizeof(hp));
	hp.frame = frame;
	hp.frame_len = sizeof(frame);
	hp.band = 0;
	hp.vap_id = 0;
	hp.dst = 0;
	hp.cookie = (u16)(jiffies & 0x0f);
	hp.user_id = 0;
	if (himg_build_hcc_mgmt_tx(wire, sizeof(wire), &wire_len, &hp) == 0)
		(void)hi5622_frame_post(ctx, wire, wire_len, "keepalive", NULL);
	if (hi5622_keepalive_ms)
		schedule_delayed_work(&hi5622_keepalive_work,
				      msecs_to_jiffies(hi5622_keepalive_ms));
}

int hi5622_keepalive_start(struct hi5622_pci *ctx)
{
	if (!hi5622_keepalive_ms || !ctx)
		return 0;
	hi5622_keepalive_ctx = ctx;
	cancel_delayed_work_sync(&hi5622_keepalive_work);
	schedule_delayed_work(&hi5622_keepalive_work,
			      msecs_to_jiffies(hi5622_keepalive_ms));
	dev_info(&ctx->pdev->dev, "keepalive: driver TX keep-alive started (%u ms)\n",
		 hi5622_keepalive_ms);
	return 0;
}

void hi5622_keepalive_stop(void)
{
	cancel_delayed_work_sync(&hi5622_keepalive_work);
	hi5622_keepalive_ctx = NULL;
}

int hi5622_keepalive_init(void)
{
	INIT_DELAYED_WORK(&hi5622_keepalive_work, hi5622_keepalive_fn);
	return 0;
}
