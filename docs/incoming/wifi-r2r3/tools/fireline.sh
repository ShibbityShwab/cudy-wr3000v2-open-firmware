#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# tools/fireline.sh - print the exact insmod line for an r2r3 rung.
#
#   sh tools/fireline.sh r2        # the association rung
#   sh tools/fireline.sh r3        # the data/DHCP rung
#   sh tools/fireline.sh wpa2      # the WPA2 variant (same line, wpa=2 fixture)
#   sh tools/fireline.sh pd17      # the sibling PD17 coexistence route
#   sh tools/fireline.sh base      # the h2role H2 line (control)
#
# HOST-ONLY: prints text; never contacts the router.
set -eu
LANE=$(cd "$(dirname "$0")/.." && pwd)
. "$LANE/fixtures/fire-lines.env"

case "${1:-}" in
r2)   LINE=$R2_LINE;   MOD="hi5622_wifi.r2r3.ko (81 params)" ;;
r3)   LINE=$R3_LINE;   MOD="hi5622_wifi.r2r3.ko (81 params)" ;;
wpa2) LINE=$R3W_LINE;  MOD="hi5622_wifi.r2r3.ko (81 params) + the wpa=2 hostapd fixture" ;;
pd17) LINE=$PD17_R3_LINE; MOD="hi5622_wifi.doublemac.ko (80 params, f2d277e9) + FIRMWARE.PD17.bin" ;;
base) LINE=$BASE_LINE; MOD="hi5622_wifi.r2r3.ko (81 params) - the H2 control line" ;;
*)
	echo "usage: $0 r2|r3|wpa2|pd17|base" >&2
	exit 2
	;;
esac

echo "# module: $MOD"
echo "insmod /lib/modules/6.18.60/hi5622_wifi.ko \\"
echo "    $LINE"
