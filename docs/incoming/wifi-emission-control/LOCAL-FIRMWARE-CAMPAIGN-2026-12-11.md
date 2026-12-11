# LOCAL-FIRMWARE CAMPAIGN SHEET - M1 baseline (2026-12-11)

**Purpose:** M1 baseline of the LOCAL-FIRMWARE-COMPLETENESS gate (A1-A5) on the CURRENT deployment, no flashing.
**Package:** A118-fix71b (module `bffe25d5`/2,356,664/121, deploy `9fe0d0bd`/738,200/121, patch 0088 `0a412953`; wave round466-a118fix71b, launcher /tmp/launch-fireA118fix71b.sh).
**Protocol per boot:** host supplicant stop + mt7921e reset + NM unmanaged + bench-link PASS + recovery-card READY; box `sync; reboot -f`; fresh-boot check (uptime<300, module not loaded); audited rung (`timeout 600`); preserve attempt; record A33 gates, A69 monitor, A96 ping (where the rung reports it), mgmt_del, wedge/cls5 signature, dmesg faults; teardown.
**Verdict fields:** AP-dud?, ap_ready, eapol_posts/eapol_tx/msg1, client_eapol_rx, connected, A69 eapol_to_client/fromds_client/prot_data, ping c->AP, ping AP->c, wedge signature, errors.

| # | time (CE) | AP dud? | ap_ready | eapol_posts/tx | msg1 | client_rx | connected | A69 eapol_to_client / fromds / prot_data | ping c->AP | ping AP->c | wedge/cls5 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-11 18:14 CE | no (attempt1, no retry) | 1 | eapol_posts=4 eapol_tx=4 | msg1=4 | 1 | 0 | eapol_to_client=0 fromds=0 prot_data=1 | n/a (rung has no A96 ping step) | n/a | wedge=0/0/0/0 dfdb=0 dfda=0 | AP gate PASS; msg1 posted but NOT on air; client not connected - NOT the WPA2 working configuration |
