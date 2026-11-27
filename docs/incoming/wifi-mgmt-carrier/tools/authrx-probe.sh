#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# authrx-probe.sh - the decisive READ-ONLY unicast-auth RX probe for the
# wifi-mgmt-carrier association line (RUN ON THE ROUTER; bus + /dev/mem reads
# only - no register write, no module load, no frame post).
#
#   sh /root/authrx-probe.sh before   > /tmp/authrx-before.txt
#   # ... client auth attempt (hostapd running, mgmt_filter=1) ...
#   sh /root/authrx-probe.sh after    > /tmp/authrx-after.txt
#
# It answers THE question the 0x02EA filter fire left open: does the unicast
# auth frame reach the firmware RX stage at all?
#   * +0xCC0 (band0 entries) and +0xCC1 (per-descriptor stage) MOVING during
#     the auth attempt  -> the frame reached the firmware; the drop is inside
#     the delivery/split routing (see FIRE-RECIPE H9 -> the PD11 route fix).
#   * NO movement         -> the MAC hardware never handed the frame over
#     (MAC RX class/route programming, firmware-internal - the chain-A address
#     entry is already correct; see the FIRE-RECIPE H9 verdict tree).
#
# Addresses (host phys, all previously used by the PD9/PD11/F1 fires):
#   band0 object     0x4082CBF0   (CA 0x174BF0)
#   +0xCC0           0x4082D8B0   producer entries
#   +0xCC1           0x4082D8B1   per-descriptor stage  (the arrival datum)
#   +0xCC5           0x4082D8B5   CRX cap drop
#   +0xCCC           0x4082D8BC   forward-prep fail
#   +0xCCD           0x4082D8BD   report alloc fail
#   +0xCCE           0x4082D8BE   g2id3 post/msg-alloc fail
#   SMAC chain-A idx0 band0: 0x403FA0EC / 0x403FA0F0 / 0x403FA0F4 (the VAP
#     MAC address entry; P3b: 0x403FA0F0 = rev16(MAC[2..3])<<16|MAC[4]<<8|MAC[5])
#   PD11 witness counters (only when the PD11 image is loaded):
#     0x407C0380..0x407C0385 (6 bytes: C0 split-8, C1 D2==0x40, C2 D2!=0x40,
#     the client-mgmt-request / forced counters - see wifi-rx-frame-filter T6)
set -u
PHASE=${1:-before}
D=/sys/bus/pci/devices/0000:00:00.0

say() { printf '%s\n' "$*"; }
rd() { # rd <label> <phys>
	for t in bar0read4 bar0read3 bar0read; do
		if command -v "$t" >/dev/null 2>&1; then
			v=$("$t" "$2" 2>/dev/null)
			printf '%-22s %s = %s\n' "$1" "$2" "${v:-<unreadable>}"
			return 0
		fi
	done
	printf '%-22s %s = <no bar0read tool on this box>\n' "$1" "$2"
}

echo "== authrx-probe ($PHASE) $(date 2>/dev/null) =="
echo "-- page/state/mask (safety) --"
cat "$D/boot" 2>/dev/null | grep -E "handshake page|state CA|mask CA" | head -3
echo "-- knobs --"
for p in mgmt_tx mgmt_rx rx_parse mgmt_filter sta_ops; do
	printf '%s=' "$p"; cat /sys/module/hi5622_wifi/parameters/$p 2>/dev/null || echo "?"; done
echo "-- RX arrival / delivery counters (band0, 32-bit-aligned dwords; byte order LE) --"
rd "dword @0x4082D8B0 (+0xCC0..C3)" 0x4082D8B0
rd "dword @0x4082D8B4 (+0xCC4..C7)" 0x4082D8B4
rd "dword @0x4082D8B8 (+0xCC8..CB)" 0x4082D8B8
rd "dword @0x4082D8BC (+0xCCC..CF)" 0x4082D8BC
say "  byte map: +0xCC0=entries, +0xCC1=descriptor stage (THE arrival datum),"
say "            +0xCC5=cap drop, +0xCCC=fwd-prep fail, +0xCCD=rpt alloc, +0xCCE=msg alloc/post"
echo "-- MAC address entry (SMAC chain-A idx0, band0) --"
rd "chainA word0"         0x403FA0EC
rd "chainA MAC[2..5]"     0x403FA0F0
rd "chainA word2"         0x403FA0F4
echo "-- PD11 witness (0 = image not loaded / no split traffic; LE bytes of the two dwords) --"
rd "dword @0x407C0380 (C0..C3)" 0x407C0380
rd "dword @0x407C0384 (C4..C7)" 0x407C0384
say "  byte map: C0=split-8, C1=D2==0x40 vendor-consumed, C2=D2!=0x40, C3=client-mgmt-req,"
say "            C4=forced-delivery, C5=arm magic"
# ---- CASE C additions (the MAC address-table admission record) ----
# The set_mac_addr worker (fw CA 0x840B4) applies the 12-byte MAC address-table
# record via CA 0xF4744 only when [vap+0x3E9]==2 AND [vap+0x4B0]!=0.
# Table base: fw CA 0x01067260 = host phys 0x4023F260, 12-byte entries, up to
# 128 slots (16-byte allocation bitmap).  Entry layout (CA 0xF4744):
#   +0..3  0 (not written by this path)
#   +4..5  u16: bits1-2 = role ([[vap+0x4B0]+1]), bit3 = 1 (the VAP-address
#          record marker), bits4-15 = u16[vap+0x522] & 0xFFF
#   +6..7  MAC[0..1] big-endian (for 02:00:68:69:35:01 -> bytes 00 02)
#   +8..11 MAC[2..5] rev16-pair encoding (0x68693501 -> LE bytes 01 35 69 68)
# The unicast auth DA is admitted by THIS table; broadcast needs no entry -
# exactly the Case-C asymmetry.
echo "-- CASE C: the MAC address-table admission record (look for our VAP MAC) --"
n=0
while [ $n -lt 16 ]; do
	rd "addr-entry $n" "$(printf 0x%08x $((0x4023F260 + 12 * n)))"
	n=$((n + 1))
done
say "  EXPECT our MAC entry bytes +6..11 = 00 02 01 35 69 68 (02:00:68:69:35:01);"
say "  NO such entry = the unicast admission record was never applied (Case C fix path)."
echo "-- CASE C: the VAP object fields the record depends on --"
VCA=$(dmesg 2>/dev/null | grep -oE 'vap=0x0[0-9a-f]{7}' | tail -1 | cut -d= -f2)
if [ -n "${VCA:-}" ]; then
	VOFF=$((0x40000000 + 0x6B8000 + VCA))
	say "  VAP CA $VCA -> fwram base $(printf 0x%08x $VOFF)"
	rd "vap+0x004 type"   "$(printf 0x%08x $((VOFF + 0x004)))"
	rd "vap+0x190 ident"  "$(printf 0x%08x $((VOFF + 0x190)))"
	rd "vap+0x3E9 chainA" "$(printf 0x%08x $((VOFF + 0x3E8)))"
	rd "vap+0x4AC rec"    "$(printf 0x%08x $((VOFF + 0x4AC)))"
	rd "vap+0x4B0 rec"    "$(printf 0x%08x $((VOFF + 0x4B0)))"
	rd "vap+0x4B4 rec"    "$(printf 0x%08x $((VOFF + 0x4B4)))"
	rd "vap+0x4B8 band"   "$(printf 0x%08x $((VOFF + 0x4B8)))"
	rd "vap+0x522 word"   "$(printf 0x%08x $((VOFF + 0x520)))"
	say "  [vap+0x4B0] == 0 is the set_mac worker's skip condition (it logs 0x25e)."
else
	say "  (no 'vap=0x...' in dmesg - pass the VAP CA the driver printed)"
fi
echo "-- CASE C-2: THE CREATE-WORKER GATE (CA 0x449E4, AP branch; the reason [vap+0x4B0]==0) --"
# The key-0x0064 create worker stores [vap+0x4B0]/[vap+0x4B8] (CA 0x44BBC) only
# after ALL of these gates (CA 0x44B10-0x44B7C):
#   G-a [vap+4] == 2          (the AP-mode branch; obj[4] = the create type)
#   G-b [sp+0x10] != 0        (the create helper's ctx/publish record)
#   G-c A4FC8([vap+2], body[0x12]) != 0  (vap[2] must be 0; body[0x12] = band:
#                              0 = 2.4 GHz, 1 = 5 GHz; returns bandobj = table+0x1B68*band)
#   G-d u32[bandobj+0x1A00] != 0         (the band object's PUBLISHED word)
# and only THEN: [vap+0x4B0] = [bandobj+0x1A00], [vap+0x4B8] = bandobj.
# The 2.4 GHz band object = the A4FC8(0,0) result (the lead's dmesg: 0x0015ca08);
# its published word is at 0x40816408.  Read it, and the 5 GHz one (0x1B68
# further: 0x15ca08+0x1B68+0x1A00 -> 0x40817F70) for the contrast.
if [ -n "${VCA:-}" ]; then
	rd "vap+0x002 (G-c arg)"  "$(printf 0x%08x $((VOFF + 0x002)))"
	rd "vap+0x004 (G-a type)" "$(printf 0x%08x $((VOFF + 0x004)))"
	rd "vap+0x4FC (G-b srce)" "$(printf 0x%08x $((VOFF + 0x4FC)))"
	rd "vap+0x500 (G-b srce)" "$(printf 0x%08x $((VOFF + 0x500)))"
else
	say "  (VAP CA missing - G-a/G-b probes skipped)"
fi
rd "band2g+0x12 (list cnt)" 0x40814A1A
rd "band2g pubword +0x1A00" 0x40816408
rd "band5g pubword +0x1A00" 0x40817F70
say "  band2g = A4FC8(0,0) = 0x0015ca08 (host base 0x40814a08); band5g = +0x1B68"
say "  published word == 0 -> the band object was never published => the create"
say "  worker's store was gated off => [vap+0x4B0] stays 0 => set_mac skips the"
say "  admission record => unicast auth dropped (the Case-C mechanism)."
echo "-- CASE C: the class word + chain controls --"
rd "RC class 0x403B82CC"  0x403B82CC
rd "chainA ctl 0x403FA0E8" 0x403FA0E8
rd "chainA ctl 0x403FA0FC" 0x403FA0FC
echo "-- the g1 id13 / delivery traces in dmesg (last 6) --"
dmesg 2>/dev/null | grep -E "rx_parse g1 id13|mgmt RX delivered|mgmt RX filter" | tail -6
echo "== end authrx-probe ($PHASE) =="
exit 0
