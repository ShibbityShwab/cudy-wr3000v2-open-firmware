#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# mgmtfire-check.sh - the one-shot PASS-marker verifier for the wifi-mgmt-
# carrier association fire (RUN ON THE ROUTER; READ-ONLY - dmesg/sysfs reads
# only, no device register writes, no module load).
#
#   sh /root/mgmtfire-check.sh pre    # after the AP plan reached AP-ENABLED,
#                                     # before the client auth/assoc stimulus
#   sh /root/mgmtfire-check.sh post   # after the client stimulus
#
# The fire's PASS is defined in FIRE-RECIPE.md:
#   pre  : the corrected g0 id6 carrier is enabled + the golden page/mask and
#          the W-PD12C slot zero still hold; hostapd is AP-ENABLED.
#   post : (R1) a client mgmt frame is delivered to cfg80211 (RX) AND our
#          auth response is posted through the g0 id6 carrier (TX);
#          (R2, +sta_ops=1) hostapd reports the STA added and the client
#          completes association.
# This script prints the markers; the operator records them verbatim.
set -u
D=/sys/bus/pci/devices/0000:00:00.0
PHASE=${1:-pre}
FAIL=0

say() { echo "$*"; }
mark() { echo "MARKER $1: $2"; }
need() { # need <label> <count> <min>
	if [ "$2" -ge "$3" ] 2>/dev/null; then
		mark "$1" "PASS ($2 >= $3)"
	else
		mark "$1" "MISSING ($2 < $3)"
		FAIL=1
	fi
}

say "== mgmtfire-check ($PHASE) =="

# ---- 1. page / state / mask (the physical gate) --------------------------
BOOT=$(cat "$D/boot" 2>/dev/null || true)
echo "-- boot page:"
echo "$BOOT" | grep -E "handshake page|state CA|mask CA|staging" | head -4
MASK=$(echo "$BOOT" | grep -oE "mask CA 0x00040008=0x[0-9a-f]+" | cut -d= -f2 | head -1)
[ -n "${MASK:-}" ] || MASK="unknown"
case "$MASK" in
0x00000000) mark mask "PASS (0)" ;;
*) mark mask "NOT GOLDEN ($MASK) - record, do not continue the rung" ;;
esac
if echo "$BOOT" | grep -qi "0x86807fef"; then
	mark page "PASS (0x86807FEF)"
else
	mark page "NOT GOLDEN - record the tuple"
fi
STAGE=$(echo "$BOOT" | grep -oE "staging[^=]*=[^ ]+" | head -1)
say "staging: ${STAGE:-<not printed>}"

# ---- 2. the W-PD12C slot zero must still read 0 --------------------------
SLOT=""
if command -v bar0read4 >/dev/null 2>&1; then
	SLOT=$(bar0read4 0x407D0AEC 2>/dev/null)
elif command -v bar0read3 >/dev/null 2>&1; then
	SLOT=$(bar0read3 0x407D0AEC 2>/dev/null)
fi
say "slot 0x407D0AEC: ${SLOT:-<bar0read tool not on this box - read it with the fire's tool>}"
case "$SLOT" in
*00000000*) mark slot-zero "PASS (0)" ;;
"") mark slot-zero "UNVERIFIED (no read tool output)" ;;
*) mark slot-zero "NOT ZERO - the panic slot is armed; abort the rung" ;;
esac

# ---- 3. the knobs --------------------------------------------------------
MTX=$(cat /sys/module/hi5622_wifi/parameters/mgmt_tx 2>/dev/null || echo "?")
MRX=$(cat /sys/module/hi5622_wifi/parameters/mgmt_rx 2>/dev/null || echo "?")
RXP=$(cat /sys/module/hi5622_wifi/parameters/rx_parse 2>/dev/null || echo "-")
MFL=$(cat /sys/module/hi5622_wifi/parameters/mgmt_filter 2>/dev/null || echo "-")
STX=$(cat /sys/module/hi5622_wifi/parameters/sta_ops 2>/dev/null || echo "?")
say "knobs: mgmt_tx=$MTX mgmt_rx=$MRX rx_parse=$RXP mgmt_filter=$MFL sta_ops=$STX"
MODE=unknown
if [ "$MTX/$MRX/$RXP" = "1/0/2" ]; then
	MODE=combined
	if [ "$MFL" = "1" ]; then
		mark knobs "PASS (combined line + filter: mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1)"
	else
		mark knobs "PASS(partial) - combined line but mgmt_filter=$MFL: the unicast auth RX filter is NOT programmed (turn-2 gate)"
	fi
elif [ "$MTX/$MRX" = "1/1" ]; then
	MODE=single
	mark knobs "PASS (single-lane line: mgmt_tx=1 mgmt_rx=1 mgmt_filter=$MFL)"
elif [ "$MTX/$MRX" = "0/0" ] && [ "$RXP" = "0" -o "$RXP" = "-" ]; then
	MODE=control
	mark knobs "PASS (R0 control: mgmt_tx=0 mgmt_rx=0, the F1-closed default)"
else
	mark knobs "NOT A FIRE LINE (need combined 1/0/2 or single-lane 1/1; rx_parse=$RXP)"
fi

# ---- 4. the plan / carrier markers in dmesg ------------------------------
PRE=$(dmesg | grep -E "vap_start_g0 pre" | tail -1)
case "$PRE" in
*"count=1 entry0=0"*) mark plan-count "PASS (count=1 entry0=0)" ;;
*) mark plan-count "UNKNOWN - record the vap_start_g0 pre line" ;;
esac
dmesg | grep -E "G15c pass|G16|G17 published" | tail -3
if [ -f /tmp/hostapd-mgmt.log ]; then
	APEN=$(grep -c "AP-ENABLED" /tmp/hostapd-mgmt.log 2>/dev/null || true)
else
	APEN=""
fi
if [ -n "$APEN" ] && [ "$APEN" -ge 1 ] 2>/dev/null; then
	mark ap-enabled "PASS (hostapd AP-ENABLED)"
else
	mark ap-enabled "UNKNOWN - read the hostapd log for 'AP-ENABLED'"
fi

FLTPOST=$(dmesg | grep -c "mgmt RX filter programmed")
FLTERR=$(dmesg | grep -c "mgmt RX filter 0x")
say "filter: programmed_lines=$FLTPOST failed_lines=$FLTERR (cfg80211_status filter_posts)"
ST=$(cat /sys/bus/pci/devices/0000:00:00.0/cfg80211_status 2>/dev/null | grep -E '^mgmt: ' | head -1)
say "-- cfg80211_status: ${ST:-<no mgmt line>}"
if [ "$MODE" = "combined" ]; then
	RXDEC=$(dmesg | grep -c "rx_parse g1 id13 frame total=")
	RXDEL=$(dmesg | grep -c "rx_parse mgmt delivered (cfg80211_rx_mgmt)")
	RXNOT=$(dmesg | grep -c "rx_parse mgmt not consumed")
	RXBAD=$(dmesg | grep -c "rx_parse g1 id13 refused")
	say "-- rx_parse counters (dmesg): decoded=$RXDEC delivered=$RXDEL not_consumed=$RXNOT refused=$RXBAD"
else
	RXDEL=$(dmesg | grep -c "cfg80211: mgmt RX delivered")
	RXLEN=$(dmesg | grep -c "mgmt RX delivered by the lenient transport-length decode")
	RXBAD=$(dmesg | grep -c "mgmt RX refused")
	say "-- mgmt counters (dmesg): rx_delivered=$RXDEL (lenient=$RXLEN refused=$RXBAD)"
fi
TXPOST=$(dmesg | grep -c "frame post 'mgmt_tx'")
TXOP=$(dmesg | grep -c "cfg80211: mgmt TX posted")
TXSTAT=$(dmesg | grep -c "mgmt TX completion event observed")
say "-- TX counters (dmesg): tx_post_lines=$TXPOST tx_op_lines=$TXOP tx_status_0x1f3=$TXSTAT"

# cfg80211_status carries the same counters (wifi-mgmt-carrier added the line)
ST=$(cat "$D/cfg80211_status" 2>/dev/null || true)
MG=$(echo "$ST" | grep -E "^mgmt: " | head -1)
say "-- cfg80211_status: ${MG:-<no mgmt line - WRONG ARTIFACT>}"

if [ "$PHASE" = "pre" ]; then
	dmesg | grep -E "mgmt_tx op reached|mgmt TX posted" | tail -2
	mark verdict-pre "AP-ENABLED + the mgmt knobs visible; run the client stimulus"
else
	if [ "$MODE" = "control" ]; then
		# R0: the delta must be inert - no mgmt delivery, no carrier post
		if [ "$RXDEL" -eq 0 ] && [ "$TXOP" -eq 0 ] && [ "$FAIL" = 0 ]; then
			mark verdict-post "PASS(R0) - the artifact is inert at the default (no mgmt RX delivery, no mgmt TX post)"
		else
			mark verdict-post "R0 NOT INERT (rx=$RXDEL tx=$TXOP) - record, do not treat as a datum"
		fi
	else
		need "filter programmed (g0 id1 key 0x02EA)" "$FLTPOST" 1
		need "RX delivery (client frame -> cfg80211)" "$RXDEL" 1
		need "TX carrier (auth response posted)" "$TXOP" 1
	fi
	dmesg | grep -E "frame post 'mgmt_tx'" | tail -3
	dmesg | grep -E "mgmt RX delivered|mgmt TX posted" | tail -4
	# the fault signature this line must not produce
	EXC=$(dmesg | grep -c "vector_capture")
	say "exceptions (vector_capture): $EXC"
	if [ "$MODE" != "control" ]; then
		if [ "$RXDEL" -ge 1 ] && [ "$TXOP" -ge 1 ] && [ "$FAIL" = 0 ]; then
			mark verdict-post "PASS(R1) - the mgmt carrier is bidirectional (RX delivered + TX posted); check the hostapd log for the client's AUTH state"
		else
			mark verdict-post "NOT YET - read the missing markers above (rx=$RXDEL tx=$TXOP mask=$MASK)"
		fi
	fi
fi

say "== end mgmtfire-check ($PHASE) =="
exit 0
