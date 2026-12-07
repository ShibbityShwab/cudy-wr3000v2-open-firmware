# A58 - guaranteed desc-raw critical row + radiating-mgmt identity filter

STATUS: host-only. READ-ONLY witnesses only: params stay 109, no lever, no new param, no wire/register/firmware write; default behavior byte-identical. All existing A55h..A57 witnesses (incl. the A56 ctx-init row and A57 txq2 all-samples) and the A55m budget (critical first, witness cap 1900 B, total 3800 B) are retained.

## 1. Problem being fixed
The A57 fire's W-DESC raw0 words were missing from the raw h2d_status dump (the desc row was truncated / raw0 suffix lost), and the A57 mgmt sampler captured the DATA node (node=0101cf48, cc=0EFF e4=0004) because the identity filter was too weak (only PKTRAM range + not-the-data-tail-at-start).

## 2. desc-raw (dedicated CRITICAL row, guaranteed)
`tx-witness desc-raw: ac0 g2=0c:<w>,1c:<w> g1=84:<w>,88:<w>,8c:<w>,90:<w> cc:<w> e4:<w> len66:<w> cnt62:<w> aux5c:<w>`
AC0 tail = u32[CPU 0x0015D800] (band0 anchor +0xDF8); if it is not a sane PKTRAM CA: `tx-witness desc-raw: ac0 reason=no-tail (AC0 tail not a PKTRAM node)`. All words read via hi5622_reg_read_ca (read-only); row ~200 B and placed in the critical block BEFORE the witness block and bandstage, so the A55m total clamp can never drop it.

## 3. Radiating-mgmt identity filter (desc-mgmt)
After each successful g0-id6 mgmt post (hap_tx_mgmt_user, process context) poll the band0 AC0 head/tail (0x0015D7FC/+4) up to 64 x udelay(20us) (~1.3 ms, never unbounded/retried). A node is accepted ONLY when:
- frame length (desc+0x66) is 90..251, AND
- desc+0xCC == 0, AND
- desc+0xE4 == 0, AND
- node != the current AC0 data tail (u32[0x0015D800]).
Data tuples (131 B, cc=0x0EFF, e4=0x0004) are rejected by construction. Keep the LAST qualifying node; count posts and qual separately; also remember the LAST non-data node seen as a fallback. Row:
`tx-witness desc-mgmt: captured=<0|1> posts=<n> qual=<n> node=<hex> len=<n> cc=<w> e4=<w> g2=0c:<w>,1c:<w> g1=84:<w>,88:<w>,8c:<w>,90:<w> lastother=<node>/<len>/<cc>/<e4>|none`
with `... lastother=none reason=no-mgmt-node` when nothing qualified.

## 4. Expected rows (round324 acceptance)
`tx-witness desc-raw: ac0 g2=0c:00000000,1c:00000000 g1=84:...,88:...,8c:...,90:... cc:0eff e4:0004 len66:0083 cnt62:3f aux5c:...` (the G1/G2 words of the real data node - the discriminator).
`tx-witness desc-mgmt: captured=1 posts>=1 qual>=1 node=<PKTRAM> len=90..251 cc=0000 e4=0000 g2=... g1=... lastother=...` for a captured radiating mgmt node; otherwise `captured=0 qual=0 ... lastother=<node>/... reason=no-mgmt-node` (still shows the last non-data node).
Plus unchanged: `tx-witness ctx-init: state=sent posted=8 ...`, `tx-witness txq2: ... s0..s<k>`, and the whole critical block.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 41a76edb0aa1431600a40a9bece101daba8c16583ff8537a1ae260c968334972 (2,087,572 B); strip-debug deploy 09242f8a303aeb5565e0806e088a5c9dae85e9215bc1633c7c3d423eeb8b8f2a (639,476 B).
- KATs 116/116 .. A57 14/14 + new A58 15/15 (desc-raw critical-order/labels, filter logic: data tuple rejected / mgmt tuple accepted / bad len and nonzero cc/e4 rejected, sampler bounded 64x20us, qual+lastother tracked, no writes); host harness 55/55; A55c guard PASS.
- Patch 0043: 9,759 B, 260 lines, 7 hunks, 5 files; forward/reverse identical; git apply --check OK.

## 6. Fire plan (round324-a58)
Line: frozen A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this witness module. One attended cold boot, no rmmod, recovery armed.
- Accept: desc-raw row present in the critical block with the AC0 data-node G1/G2 words; desc-mgmt captured=1 with a qualifying mgmt node (or captured=0 with posts/qual counts + lastother, proving the sampler ran and the filter state); txq2 all-samples present; ctx-init still state=sent posted=8; total h2d_status <=3800 B.
- Deciders: G1 vs G2 from the data node's +0x84..+0x90 vs +0x0C/+0x1C compared with the mgmt node; G3 if the data node looks like a radiating shape and TXQ2 shows producer advanced/consumer static or fetch-without-completion. The final fix follows from that comparison.
