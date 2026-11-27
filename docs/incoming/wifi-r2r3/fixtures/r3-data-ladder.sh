#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# r3-data-ladder.sh - the R3 box-side data-plane actions (the dp chain, the RX
# drain driver, the data-TX builder self-test, the status readout).
#
# RUN ON THE BOX:
#   tools/rscp.sh opensource/docs/incoming/wifi-r2r3/fixtures/r3-data-ladder.sh \
#       root@192.168.1.1:/root/r3-data-ladder.sh
#   ssh root@192.168.1.1 'sh /root/r3-data-ladder.sh setup'    # once, after AP-ENABLED
#   ssh root@192.168.1.1 'sh /root/r3-data-ladder.sh drain'    # while the client does DHCP
#   ssh root@192.168.1.1 'sh /root/r3-data-ladder.sh probe'    # the host-fed builder self-test
#   ssh root@192.168.1.1 'sh /root/r3-data-ladder.sh status'   # the readout
#
# SAFETY: dp_setup is once per load; a refused action is recorded, never retried
# in the boot; any page/mask anomaly -> power-cycle.  The endpoint is 0000 only.
set -u
D=/sys/bus/pci/devices/0000:00:00.0

[ -d "$D" ] || { echo "FAIL: $D not present" >&2; exit 1; }

case "${1:-}" in
setup)
	cat "$D/dp_probe"                       # one read-only MAC word (probe_ok)
	echo 1 > "$D/dp_setup"                  # E1 rings/table/MAC-reg program (once)
	echo 1 > "$D/h2d_txq_addr_sync"         # == dp_txq_sync: g0 id1 key 0x0320
	cat "$D/dp_status"                      # setup_done=1 txq_sent=1 failed=0
	echo 1 > "$D/dp_rx_arm"                 # read-only validation of the RX bank
	cat "$D/data_tx_status"                 # data-tx: posts=0 completed=0 ...
	;;
drain)
	for i in $(seq 1 300); do
		echo 1 > "$D/dp_rx_drain" 2>/dev/null || { echo "STOP: dp_rx_drain refused at $i" >&2; exit 1; }
		sleep 0.2
	done
	echo "PASS: 300 drain actions issued (300 x 0.2 s = ~60 s)"
	;;
probe)
	echo 1 > "$D/data_tx_probe"             # synthetic EAPOL-Key msg1 through the same ring
	sleep 1
	cat "$D/data_tx_status"
	dmesg | tail -5
	;;
status)
	echo "===== dp_status =====";     cat "$D/dp_status"
	echo "===== data_tx_status ====="; cat "$D/data_tx_status"
	echo "===== cfg80211 (sta-ops/data-tx/mgmt) ====="
	cat "$D/cfg80211_status" | grep -E '^(sta-ops|data-tx|mgmt)'
	echo "===== dmesg tail =====";     dmesg | tail -25
	echo "===== safety (read with the bench read pack, not here) ====="
	echo "page 0x86807FEF / state 1 / mask 0 required; slot 0; any anomaly -> power-cycle"
	;;
*)
	echo "usage: $0 setup|drain|probe|status" >&2
	exit 2
	;;
esac
