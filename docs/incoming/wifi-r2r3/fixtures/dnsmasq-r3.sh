#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# dnsmasq-r3.sh - the R3 DHCP server on the box: ONE foreground dnsmasq bound
# to the AP VAP, DHCP only (no DNS), logging every DHCP packet.
#
# RUN ON THE BOX (host-only repo: this file is text to push; the Lead runs it):
#   tools/rscp.sh opensource/docs/incoming/wifi-r2r3/fixtures/dnsmasq-r3.sh \
#       root@192.168.1.1:/root/r3-dnsmasq.sh
#   ssh root@192.168.1.1 'sh /root/r3-dnsmasq.sh'
#
# Contract: 10.77.0.1/24 on wlan0, leases 10.77.0.10-99 (2 min), gateway+DNS
# option 10.77.0.1, --port=0 (no DNS listener).  The stock LAN dnsmasq is
# stopped first so port 67 and the log are deterministic (the next power cycle
# restores it).  dnsmasq must start AFTER the address is on the interface.
set -u
IF=wlan0
AP_IP=10.77.0.1
RANGE=10.77.0.10,10.77.0.99,255.255.255.0,2m
LOG=/var/log/r3-dnsmasq.log

command -v dnsmasq >/dev/null 2>&1 || { echo "FAIL: dnsmasq not found on the box" >&2; exit 1; }
ip link show "$IF" >/dev/null 2>&1 || { echo "FAIL: $IF does not exist (AP not started)" >&2; exit 1; }
ip addr add "$AP_IP/24" dev "$IF" 2>/dev/null || true
if ! ip -4 addr show "$IF" | grep -q "inet $AP_IP"; then
	echo "FAIL: $AP_IP is not on $IF - stopping" >&2
	exit 1
fi
/etc/init.d/dnsmasq stop 2>/dev/null || true
# the AP VAP is not in a firewall zone: stop fw4 for the DHCP test (RAM only,
# the next power cycle restores it) - otherwise UDP 67 from the client is dropped
/etc/init.d/firewall stop 2>/dev/null || true
: > "$LOG"
echo "PASS: one foreground dnsmasq on $IF ($AP_IP, leases 10.77.0.10-99, DHCP only); log $LOG"
echo "      expect: DHCPDISCOVER -> DHCPOFFER -> DHCPREQUEST -> DHCPACK for the client MAC"
exec /usr/sbin/dnsmasq --no-daemon \
	--interface="$IF" --except-interface=lo \
	--dhcp-range="$RANGE" \
	--dhcp-option=3,"$AP_IP" --dhcp-option=6,"$AP_IP" \
	--log-queries --log-dhcp --port=0 2>&1 | tee -a "$LOG"
