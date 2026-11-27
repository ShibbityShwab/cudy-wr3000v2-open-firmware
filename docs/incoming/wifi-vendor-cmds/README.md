# wifi-vendor-cmds

**Lane:** host-only decode of the **vendor** `hi5622v100_wifi.ko` H2D/HCC command surface for
the AP bring-up (init + AP start + RX enable), diffed against our clean-room `start_ap` plan.

The mission: our stack makes the AP create land, the descriptors start and the client frames
arrive (P24 11/11) - but the firmware never enters the RX delivery route, while the stock vendor
stack on the same chip+board delivers. This lane enumerates what the vendor host actually sends
and names the missing message.

**Result (one line):** the stock's VAP-add path sends `g0 id1` config key **0x0000 set_mac_addr**
(8-byte body: the VAP MAC) immediately after the `0x0064` create; the firmware writes it to
`[ctx+0x190]+0..5`, which is the BSSID source of the firmware beacon and the MAC copied into the
SMAC VAP record at VAP start. Our 10-step plan + C2 + W1/W2 never send it - the most plausible
reason the received client frames are not resolved to the VAP and die behind the no-counter
`Gclass` gate before the split (`../wifi-rx-post-class`, `../wifi-rx-frame-filter`).
See [REPORT.md](REPORT.md) section 0 for the full answer and [FIRE-RECIPE.md](FIRE-RECIPE.md)
for the read-only probe + the exact 36-byte frame.

| file | contents |
| --- | --- |
| [REPORT.md](REPORT.md) | the answer, the three-phase vendor sequence, the diff, the causal model, the actionable frame |
| [TABLES.md](TABLES.md) | T1 vendor sequence, T2 diff, T3 stock counts, T4 VAP-MAC consumers, T5 frame geometry, T6 probe pack, T7 call chains |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the attended probe pack + the one-frame rung + stop rules |
| [tools/vendor_graph.py](tools/vendor_graph.py) | call-graph / sender census over the local `objdump -dr` text |
| [evidence/DECODE-LOG.md](evidence/DECODE-LOG.md) | the fresh tool output every [V] claim rests on |

Host-only: no device contact, no network. The vendor modules and firmware are read in place
(`/home/shibbityshwab/recovery-extract/...`) and the disassembly lives under
`/home/shibbityshwab/vendorcmds/` (host-local, gitignored); no vendor binary or byte enters the
repo - only derived ids/offsets/CAs and decoded instruction text.
