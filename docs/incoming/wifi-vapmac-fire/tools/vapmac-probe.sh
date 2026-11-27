#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# vapmac-probe.sh - the wifi-vapmac-fire READ-ONLY probe pack (P1/P2/P3) for
# the key-0x0000 set_mac_addr fire.  Run ON THE BOX (busybox sh) after the 2.4
# AP start (hostapd AP-ENABLED) and the host observer scan.
#
# It reads, never writes: bar0read is the committed PROT_READ-only helper
# (wifi-bench-tooling/tools/bar0read.c, deployed at /root/hi5622-bar0read).
# Never touch the RC misc window; never write CA 0x400392F0 - this script has
# no write path at all.
#
# Usage (on the box):   sh /root/vapmac-probe.sh 2>&1 | tee /tmp/vapmac-probe.log
# The Lead copies the output into the lane evidence; /tmp is transport only.
#
# Address convention (the six inbound regions of the HI5622, hi5622_contract.h):
#   host BAR0 physical base             = 0x40000000
#   region 5 firmware RAM  (CPU 0..0x217fff, BAR0 0x6b8000):
#       host phys = 0x406B8000 + CPU
#   region 3 device IO     (CA 0x40000000..0x4011ffff, BAR0 0x3b8000):
#       host phys = 0x403B8000 + (CA - 0x40000000)
#   region 2 PKTRAM_NOACP  (CA 0x01000000..0x01d7ffff, BAR0 0x01d8000):
#       host phys = 0x401D8000 + (CA - 0x01000000)
# The VAP record pointer (u32[mctx+0x190]) is a PKTRAM CA (0x01010f18 on the
# bench), so its MAC bytes are read through the PKTRAM window - NOT through the
# firmware-RAM helper, whose stale range check sends 0x0101xxxx into the dead
# zone (the wifi-0127-interval-store REPORT C2 artifact; the driver's
# hi5622_scan_vap_set_mac_probe uses hi5622_reg_read_ca() for the same reason).
set -u
R=${VMAC_READER:-/root/hi5622-bar0read}
MCTX=${VMAC_MCTX:-0x00119758}
APIF=${VMAC_APIF:-wlan0}
probe_fail=0

dword() { # dword <host-phys> -> "0x........" or READFAULT
	v=$("$R" "$1" 2>/dev/null) || { echo "READFAULT"; probe_fail=1; return 1; }
	echo "$v"
}
fw() { printf '0x%08x' $((0x406B8000 + $1)); }
io() { printf '0x%08x' $((0x403B8000 + $1)); }
pk() { printf '0x%08x' $((0x401D8000 + ($1 - 0x01000000))); }
byte() { echo $(( ($1 >> (8 * $2)) & 0xFF )); }
num() { case "$1" in 0x*|[0-9]*) echo $(( $1 )) ;; *) echo 0 ;; esac; }
# mac6 <w0> <w1> -> aa:bb:cc:dd:ee:ff (bytes 0..3 from w0, 4..5 from w1)
mac6() {
	printf '%02x:%02x:%02x:%02x:%02x:%02x' \
		"$(byte "$1" 0)" "$(byte "$1" 1)" "$(byte "$1" 2)" \
		"$(byte "$1" 3)" "$(byte "$2" 0)" "$(byte "$2" 1)"
}

echo "== vapmac-fire probe (READ-ONLY): the key-0x0000 VAP-identity pack =="
D=/sys/bus/pci/devices/0000:00:00.0
echo "boot: $(cat $D/boot 2>/dev/null) / state $(cat $D/status 2>/dev/null) / mask $(cat $D/status_mask 2>/dev/null)"
echo "module sha: $(sha256sum /lib/modules/6.18.60/hi5622_wifi.ko 2>/dev/null | cut -d' ' -f1)"
echo "module knobs: vap_set_mac=$(cat /sys/module/hi5622_wifi/parameters/vap_set_mac 2>/dev/null) ctx_create_band=$(cat /sys/module/hi5622_wifi/parameters/ctx_create_band 2>/dev/null)"
APMAC=$(cat /sys/class/net/$APIF/address 2>/dev/null)
echo "P4 host AP netdev MAC ($APIF): ${APMAC:-<absent>}"

# ---------------------------------------------------------------- mctx + VAP
m190=$(dword "$(fw $((MCTX + 0x190)))")        # the VAP record pointer
mgate=$(dword "$(fw $((MCTX + 0x3E8)))")       # u8[mctx+0x3E9] = the SMAC branch gate
m494=$(dword "$(fw $((MCTX + 0x494)))")        # the 0x0065 worker's MAC copy
echo
echo "A. module ctx 0x$(printf '%06x' $MCTX):"
echo "   A1 u32[mctx+0x190] VAP pointer = $m190  (0 = the 0x0064 create did not bind; the 0x0000 worker would fault)"
echo "   A2 u8[mctx+0x3E9]            = $(byte "$mgate" 1)  (2 = the SMAC device-chain-A MAC branch is enabled)"
echo "   A3 u32[mctx+0x494] first word = $m494  (the 0x0065 VAP-start MAC copy; zero before the VAP start)"

if [ "$m190" = "READFAULT" ] || [ $(( $(num "$m190") )) -eq 0 ]; then
	echo
	echo "B. VAP identity: UNRESOLVED (A1 zero/READFAULT) - the key-0x0064 create never bound a VAP; stop"
	vmac=""
	vm0=0; vm1=0
else
	vm0=$(dword "$(pk $(( $(num "$m190") + 0 )))")
	vm1=$(dword "$(pk $(( $(num "$m190") + 4 )))")
	echo
	echo "B. VAP record CA $m190 (PKTRAM window):"
	if [ "$vm0" = "READFAULT" ] || [ "$vm1" = "READFAULT" ]; then
		echo "   B1 P1 VAP MAC = UNREADABLE (window fault)"
		vmac=""
	else
		vmac=$(mac6 "$vm0" "$vm1")
		echo "   B1 P1 VAP body MAC  = $vmac   [u32 $vm0 / $vm1]"
		if [ -n "$APMAC" ] && [ "$vmac" = "$APMAC" ]; then
			echo "        -> MATCHES the host AP netdev MAC: the key-0x0000 identity landed"
		elif [ -n "$APMAC" ]; then
			echo "        -> differs from the host AP netdev MAC: the key-0x0000 write did NOT land (or the worker skipped this record)"
		fi
	fi
fi

# ------------------------------------------------- FSM state/mode words (Rung 2/3)
fsm0c=$(dword "$(fw $((MCTX + 0x0C)))")   # +0x0E state (byte2) / +0x0F FSM mode (byte3)
fsm10=$(dword "$(fw $((MCTX + 0x10)))")   # +0x11 band (byte1) / +0x12 cfg (byte2)
echo
echo "D. Rung 2/3 FSM words (mctx=$MCTX):"
echo "   D1 u32[mctx+0x0C] = $fsm0c  (mctx[0x0E] state = $(byte "$fsm0c" 2), mctx[0x0F] FSM argument = $(byte "$fsm0c" 3))"
echo "   D2 u32[mctx+0x10] = $fsm10  (mctx[0x11] band = $(byte "$fsm10" 1), mctx[0x12] cfg = $(byte "$fsm10" 2))"
echo "   D3 verdict: mctx[0x0E]=$(byte "$fsm0c" 2) (1 = started after the event; the 0x0065 sets it to 1 again) / mctx[0x0F]=$(byte "$fsm0c" 3) (the FSM argument: the wireless mode when vap_start_fsm_mode is on, else 1)"

# ------------------------------------- turn-3 TX-calibration band byte (P7)
mband=$(dword "$(fw $((MCTX + 0x4B8)))")   # the band object pointer
if [ "$mband" = "READFAULT" ] || [ $(( $(num "$mband") )) -eq 0 ]; then
	btxc=""
	echo
	echo "E. turn-3 TX-cali band byte (P7): band object UNRESOLVED (mctx+0x4B8 zero)"
else
	btxcw=$(dword "$(fw $(( $(num "$mband") + 0x1C )))")   # +0x1D is byte1
	btxc=$(byte "$btxcw" 1)
	echo
	echo "E. turn-3 TX-cali band byte (P7): bandobject=$mband u32[+0x1C]=$btxcw"
	echo "   E1 u8[bandobj+0x1D] = $btxc  (written by the key-0x07E8 worker CA 0x429B0; expect the AP band 0 when chan_tx_cali=1 posted)"
fi

# ---------------------------------------------------------- SMAC chain A
# The key-0x0000 worker's chain-A writer CA 0xBD038 writes TWO words per
# chain slot: [base+idx*0x80+0xEC] = rev16(MAC[0..1]) and
# [base+idx*0x80+0xF0] = rev16(MAC[2..3])<<16 | MAC[4]<<8 | MAC[5].
# The second word is at +0xF0 (NOT +0xF4 - that is the 0xBC830 slot, which the
# type-2 second call only writes when its helper guard passes).
s0ec=$(dword "$(io $((0x400420EC - 0x40000000)))")
s0f0=$(dword "$(io $((0x400420F0 - 0x40000000)))")
s0f4=$(dword "$(io $((0x400420F4 - 0x40000000)))")
s1ec=$(dword "$(io $((0x400620EC - 0x40000000)))")
s1f0=$(dword "$(io $((0x400620F0 - 0x40000000)))")
s1f4=$(dword "$(io $((0x400620F4 - 0x40000000)))")
echo
echo "C. P3 SMAC device-chain-A per-chain MAC registers (idx0):"
echo "   C1 band0 0x400420EC/0x400420F0/0x400420F4 = $s0ec / $s0f0 / $s0f4"
echo "   C2 band1 0x400620EC/0x400620F0/0x400620F4 = $s1ec / $s1f0 / $s1f4"
echo "   C4 P3b decode: for a posted MAC o0 o1 o2 o3 o4 o5 the key-0x0000 writer makes"
echo "       +0xEC = rev16(o0|o1<<8) and +0xF0 = rev16(o2|o3<<8)<<16 | o4<<8 | o5;"
echo "       e.g. body 02:00:68:69:35:01 -> +0xEC = 0x00000200, +0xF0 = 0x68693501"
echo "   C3 verdict: $([ "$s0ec" = "0x00000000" ] && echo "band0 zero" || echo "band0 written") / $([ "$s1ec" = "0x00000000" ] && echo "band1 zero" || echo "band1 written") (a zero pair + A2 != 2 is the decoded conditional: the chain-A branch did not run)"

# ----------------------------------- exception / crash record (P8, Rung RX)
# The firmware's crash path stages a host-visible record: the vector mask at
# CA 0x400008 and a 17-word context frame at CA 0x40000C..0x40004C (region-0
# alias: host phys = 0x40000000 + CA).  Frame layout [V, wifi-fw-ready-gate
# sec 10]: r0..r12, sp, lr, lr_exc, spsr.  An UNDEF (mask bit4) means the
# firmware executed a bad address; the faulting return is frame word 15
# (lr_exc, CA 0x400048) and the fault PC is lr_exc-8.
EXMASK=$(dword 0x40040008)
echo
echo "F. exception/crash record (P8):"
echo "   F0 mask CA 0x400008 = $EXMASK  (bit4 = undef; 0x04000010 = undef + marker)"
if [ "$EXMASK" = "0x00000000" ] || [ "$EXMASK" = "READFAULT" ]; then
	echo "   F1 no exception recorded in this boot"
else
	set -- $("$R" 0x4004000c 0x40040010 0x40040014 0x40040018 0x4004001c \
		    0x40040020 0x40040024 0x40040028 0x4004002c 0x40040030 \
		    0x40040034 0x40040038 0x4004003c 0x40040040 0x40040044 \
		    0x40040048 0x4004004c 2>/dev/null)
	i=0
	for w in $*; do
		case $i in
		13) nm="sp" ;; 14) nm="lr" ;; 15) nm="lr_exc(fault PC ~ val-8)" ;; 16) nm="spsr" ;;
		*) nm="r$i" ;;
		esac
		echo "   F1 frame[$i] $nm = $w"
		i=$((i + 1))
	done
fi

echo
if [ "$probe_fail" != 0 ]; then
	echo "PROBE RESULT: at least one READ FAULT - record it, do not retry"
else
	echo "PROBE RESULT: all reads completed (read-only; nothing was written)"
fi
