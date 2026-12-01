#ifndef _HI5622_KEEPALIVE_H
#define _HI5622_KEEPALIVE_H
#include "hi5622_driver.h"
int hi5622_keepalive_init(void);
int hi5622_keepalive_start(struct hi5622_pci *ctx);
void hi5622_keepalive_stop(void);
#endif
