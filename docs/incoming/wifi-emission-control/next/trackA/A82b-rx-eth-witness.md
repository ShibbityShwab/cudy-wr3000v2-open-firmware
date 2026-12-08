# A82b - read-only RX eth witness ring (sta-ops wire row)

STATUS: host-only, witness only (no behavior/gate/default change); params 110; firmware untouched. Delivered after the A82 abort with hard read-modify-write edits + symbol grep checks.

## Design
- `struct hi5622_cfg80211` (hi5622_cfg80211.h): `u32 rx_eth_ring[8]; u8 rx_eth_ring_n; u32 rx_eth_et[5];`
- `hi5622_sta_ops_rx_deliver_eth()` at entry (after the ethertype computation, under the existing `c->lock`): `rx_eth_ring[n & 7] = (et << 16) | (len & 0xffff); n++; rx_eth_et[bucket(et)]++;` with bucket 0=0x888e, 1=0x0800, 2=0x0806, 3=0x86dd, 4=other. No return/branch changed.
- `hi5622_sta_ops_status()` appends one bounded line after the existing `sta-ops wire:` row:
  `sta-ops rx-eth-wit: n=%u et[e=0x888e=%u i=0x800=%u a=0x806=%u i6=0x86dd=%u o=%u] ring=<8 x %08x oldest..newest>`
  (existing row fields unchanged; ring words encode ethertype<<16 | length, storage order rotated by rx_eth_ring_n so the newest is last).

## Expected fire evidence (round345/346)
During the client->AP ping: if the client IPv4 ICMP echo MSDUs reach the driver, the new row shows `i=0x800` increase and a ring word ~`0x08000070` (et 0x0800, len ~112) as the newest entry; then the kernel Icmp InEchos should rise. If `i=0x800` stays 0 and no 0x0800 ring word appears, the firmware/DP ring never delivered the client ICMP echo (RX decrypt/flit/upstream path). If the MSDU appears in the ring but kernel Icmp InEchos stays 0, the netif_rx/stack path is the suspect. The existing `sta-ops wire:` counters (rx frames/eapol/data_eth/bad) remain cross-checks.

## Verification
- Edits applied as single-file read-modify-write with symbol greps: grep_sta_ops=4, grep_cfg=2, grep_row=1.
- Two clean builds byte-identical, ALL GATES PASS, params=110; KATs KAT_RC=0 (A68 18/18 incl. A82 guard); harness 55/55.
- Patch 0064 (2 files, 3 hunks) forward/reverse identical + `git apply --check` OK.

## Pins
module 16ed38d384cd59d24cc2322aa502c913189d72e7577673460529e5cd8bfa60b6 size 2157940 params 110
deploy 96a8000d722f849060fbdb35cf8ca92eda21559d36bac41d1f16740fdc1cf839 size 657052
patch 0064 5ea9942014b89f8e7bf34abbbbc0dc70f0fb88069a21be45cdcb445954662521 1832 B lines 63 hunks 3 files 2
KAT A68 tool sha 027c055edc6ec05fd040515321d52ec37c2d5cdc352c91084fc63359095a1ec5