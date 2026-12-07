# A57 - raw descriptor + radiating-mgmt witness (discriminate G1/G2 vs G3)

STATUS: host-only. READ-ONLY witnesses only: params stay 109, no new param, no lever, no wire/register/firmware write; default behavior byte-identical. The A56 ctx-init row and every A55h..A55m witness remain, critical-first order and the 3800 B total cap hold.

## 1. Context
The A56 lever works (data descriptor rate=0x0EFF, fmt=0x0004, TXQ2 producer/consumer 0x8000) but there is no air. The decode (build/audit/valid-vector-noair-decode.md) says desc+0xE4=0x0004 is a firmware rate-table scalar, not a PHY-format token (radiating mgmt frames carry desc+0xCC/+0xE4 = 0/0), so the remaining candidates are G1 (desc+0x84 rate/TX-vector block), G2 (desc+0xC/+0x1C header fields) and G3 (fetched-without-air/completion loss). A57 captures the RAW descriptor words of the data node and of a captured radiating mgmt node.

## 2. W-DESC-RAW (extend the W-DESC2 row)
For every resolved per-AC tail node, the AC0 data node gets 18 raw 32-bit words via hi5622_reg_read_ca: desc+0x00, +0x04, +0x08, +0x0C (G2), +0x10, +0x1C (G2), +0x40, +0x5C, +0x60, +0x64 (packed +0x62/+0x66), +0x74, +0x84, +0x88, +0x8C, +0x90 (G1 block), +0xCC, +0xE4, +0xE8; AC1 gets a short alternate (+0x00/+0x0C/+0x40/+0xCC). Row suffix: ` raw0=<18 x 8 hex> rawalt1=<4 x 8 hex>`.

## 3. W-DESC-MGMT (radiating mgmt node capture)
Hooked in hi5622_ap_mlme.c hap_tx_mgmt_user() after a successful g0-id6 hi5622_frame_post() (process context). It polls the band0 AC0 anchor head/tail (CPU CA 0x0015D7FC / +4) up to 64 iterations with udelay(20) (~1.3 ms bounded), accepts only a node in PKTRAM 0x01000000..0x011DFFFF, and snapshots the same raw word set (+0x0E/+0x62/+0x66/+0xCC/+0xE4/+0x84..+0x90) via hi5622_reg_read_ca; keeps the LAST capture. Row: `tx-witness desc-mgmt: captured=<0|1> posts=<n> node=<hex> cls=<n> cc=<hex> e4=<hex> raw=<14 x 8 hex>`, or `captured=0 ... raw=nil (reason=no-node-in-window)`. No unbounded wait, no retry, read-only.

## 4. W-TXQ2-ALL
The txq2 row now prints ALL samples (min(n,8), never the 16-snapshot cap) in fixed order: `s<i>:h=<head>/t=<tail>/n<count>/ctl=<0,4,8,C>/db=<doorbell>/cs=<consumer>` so a completion-fetch sequence is visible. Budget-checked (witness budget raised to 1900 B inside the 3800 B total cap).

## 5. Expected rows (round323 acceptance)
`tx-witness desc: ... ac0{... rate=0x0EFF fmt=0x0004} raw0=<18 words> rawalt1=<4 words>` - the G1/G2 words of the data node (rate=0x0EFF/fmt=0x0004 vs an all-zero +0x84/+0x0C/+0x1C block decides G1/G2 vs G3).
`tx-witness desc-mgmt: captured=1 posts>=1 node=<PKTRAM> cls=.. cc=.. e4=.. raw=<14 words>` - a radiating mgmt descriptor for contrast (expected +0xCC/+0xE4 = 0/0, G1 block/header fields nonzero). If captured=0 the window was missed (reason printed); the row still proves the sampler ran (posts>0).
`tx-witness txq2: ... s0..s<k>` - all in-window samples; producer/consumer + count movement distinguishes fetch vs completion.
`tx-witness ctx-init: state=sent posted=8 slot=0c000000 c33=01000000 ...` - A56 lever still confirmed.
All inside the A55m 3800 B total cap; critical rows (w3b/w3b-ext/cfg/cells/ctx-init) still first.

## 6. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 6d7012ce76a34212b795c685a4a8cb92658855d7cd34e095abf8ef3cd4fe1aaf (2,084,372 B); strip-debug deploy 6e113b5a16c55ab9b29e84b63a5e0a28c2fcea78a9c51a429c8640448f37d38d (637,924 B).
- KATs 116/116, 87/87, 85/85, 65/65, 47/47, 40/40, 35/35, A55 27/27, A55f 24/24, A55g 17/17, A55h 15/15, A55i 10/10, A55j 12/12, A55k 18/18, A55m 9/9, A56 24/24 + new A57 14/14 (raw offsets, bounded mgmt sampler 64x20us/PKTRAM/read-only, txq2 all-samples, budget, no writes); host harness 55/55; A55c guard PASS.
- Patch 0042: 9,048 B, 246 lines, 9 hunks, 3 files; forward/reverse identical; git apply --check OK.

## 7. Fire plan (round323-a57)
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this witness module. One attended cold boot, no rmmod, recovery armed.
- Accept: desc raw0 populated with the AC0 data node words (rate 0x0EFF/fmt 0x0004), desc-mgmt captured=1 with a PKTRAM node (or captured=0 + posts>0 + reason), txq2 all in-window samples present, ctx-init state=sent posted=8, total h2d_status <=3800 B. No functional change.
- Deciders: G1 vs G2 from the raw +0x84..+0x90 / +0x0C,+0x1C words of the data node vs the moat mgmt node; G3 if the data node raw block matches a radiating shape (or mgmt differs only below the descriptor) and TXQ2 shows producer advanced/consumer static or fetch-without-completion; then the final fix is chosen from the decode (payload/peer/FUN_000A7044 handoff or TX-FIFO/PHY).
