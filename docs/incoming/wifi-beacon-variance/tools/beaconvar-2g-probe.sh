#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-only
# beaconvar-2g-probe.sh - the wifi-beacon-variance READ-ONLY 2.4 GHz boot
# classifier.  Run ON THE BOX (busybox sh) after the 2.4 AP start (hostapd
# AP-ENABLED) and after the host observer scan, on ANY of the current modules
# (the stock image module, the EDCA module fc674e57, the R5-merged e0f3a2df,
# the beaconfix3 32b1655c or the new beaconvar2g 1bcf0758).
#
# It reads, never writes: bar0read is the committed PROT_READ-only helper
# (wifi-bench-tooling/tools/bar0read.c, deployed at /root/hi5622-bar0read).
# Never touch the RC misc window; never write CA 0x400392F0 - this script has
# no write path at all.
#
# Usage (on the box):   sh /root/beaconvar-2g-probe.sh 2>&1 | tee /tmp/bv2g-probe.log
# The Lead copies the output into the lane evidence; /tmp is transport only.
#
# Address convention (committed lanes):
#   firmware-RAM host phys = 0x406B8000 + CPU CA
#   device-IO  host phys   = 0x403B8000 + CA   (CA = 0x40xxxxxx - 0x40000000)
#   mctx slot0 = 0x00119758 (boot table, constant across boots)
#   band0 band object = 0x0015CA08 / band1 = 0x0015E570 (boot, constant)
# Every band-dependent address below is DERIVED from the live pointers
# (u32[mctx+0x4B0] per-link, u32[mctx+0x4B8] band object) - nothing is
# assumed beyond the two boot table slots.
set -u
R=${BV2G_READER:-/root/hi5622-bar0read}
MCTX=0x00119758
FWBASE=0x406B8000
probe_fail=0

rd() { # rd <host-phys> ; prints the word or reflects a read fault
	v=$("$R" "$1" 2>/dev/null) || { echo "READFAULT:$1"; probe_fail=1; return 1; }
	echo "$v"
}
dword() { # dword <host-phys> -> "0x........" or READFAULT
	v=$("$R" "$1" 2>/dev/null) || { echo "READFAULT"; probe_fail=1; return 1; }
	echo "$v"
}
fw() { printf '0x%08x' $((FWBASE + $1)); }
io() { printf '0x%08x' $((0x403B8000 + $1)); }
# byte <dword-word> <n>   byte 0..3 of a 0x%08x word (little endian)
byte() { echo $(( ($1 >> (8 * $2)) & 0xFF )); }
u16()  { echo $(( $1 & 0xFFFF )); }
num()  { case "$1" in 0x*|[0-9]*) echo $(( $1 )) ;; *) echo 0 ;; esac; }
bit()  { echo $(( ( $(num "$1") >> $2 ) & 1 )); }

echo "== beaconvar-2g probe (READ-ONLY): the 2.4 GHz boot classifier =="
echo "boot: $(cat /sys/bus/pci/devices/0000:00:00.0/boot 2>/dev/null) / state $(cat /sys/bus/pci/devices/0000:00:00.0/status 2>/dev/null)"
echo "module sha: $(sha256sum /lib/modules/6.18.60/hi5622_wifi.ko 2>/dev/null | cut -d' ' -f1)"

# ---------------------------------------------------------------- A. mctx
mtype=$(dword "$(fw $((MCTX + 0x04)))")      # +0x04 type byte (byte0)
m0c=$(dword "$(fw $((MCTX + 0x0C)))")        # +0x0E (byte2) / +0x0F (byte3)
m10=$(dword "$(fw $((MCTX + 0x10)))")        # +0x10 ch / +0x11 band / +0x12 field / +0x13 valid
mlink=$(dword "$(fw $((MCTX + 0x4B0)))")     # the per-link (G16 pre)
mbank=$(dword "$(fw $((MCTX + 0x4B4)))")     # the bank context
mband=$(dword "$(fw $((MCTX + 0x4B8)))")     # the band object
mvap=$(dword "$(fw $((MCTX + 0x190)))")      # the VAP record pointer
mb440=$(dword "$(fw $((MCTX + 0x440)))")     # the RF-programme enable byte (byte0)
mb4a0=$(dword "$(fw $((MCTX + 0x4A0)))")     # the template buffer (G17)
mb49c=$(dword "$(fw $((MCTX + 0x49C)))")     # the template aux (G17)
mb4a6=$(dword "$(fw $((MCTX + 0x4A6)))")     # the template length (G17)
mb4ac=$(dword "$(fw $((MCTX + 0x4AC)))")     # the start-helper pointer

echo
echo "A. module ctx (mctx=$MCTX):"
echo "   A1 mctx+0x04 type word      = $mtype   (type byte = $(byte "$mtype" 0), expect 2 = AP)"
echo "   A2 mctx+0x0C word           = $m0c   (mctx[0x0E] G12 byte = $(byte "$m0c" 2), expect 1 after the 0x0065)"
echo "   A3 mctx+0x10 chan word      = $m10   (channel=$(byte "$m10" 0) band=$(byte "$m10" 1) field=$(byte "$m10" 2) valid=$(byte "$m10" 3); band byte expect 0 = 2.4 GHz)"
echo "   A4 mctx+0x190 VAP pointer   = $mvap  (expect 0x01010f18; nonzero = the 0x0064 VAP add ran)"
echo "   A5 mctx+0x4B0 per-link      = $mlink (G16 PRE: MUST be nonzero and equal u32(bandobj+0x1A00))"
echo "   A6 mctx+0x4B4 bank          = $mbank"
echo "   A7 mctx+0x4B8 band object   = $mband (expect 0x0015ca08 = band0; 0x0015e570 = band1!)"
echo "   A8 mctx+0x440 b440 word     = $mb440 (b440 byte = $(byte "$mb440" 0); G9 band-1 RF-enable, evidence for band0)"
echo "   A9 mctx+0x4A0/0x49C/0x4A6   = $mb4a0 / $mb49c / $mb4a6 (G17: all zero = template never published)"
echo "   A10 mctx+0x4AC helper       = $mb4ac (expect 0x010067a8)"

# ------------------------------------------------------- B. band object
if [ "$mband" != "READFAULT" ] && [ $((mband)) -ne 0 ]; then
	bp=$(printf '0x%08x' $((FWBASE + $(num "$mband"))))
	bcnt=$(dword "$(printf '0x%08x' $((bp + 0x10)))")    # +0x12 count byte (byte2)
	bstate=$(dword "$(printf '0x%08x' $((bp + 0x14D0)))") # state[0..3]
	bstate4=$(dword "$(printf '0x%08x' $((bp + 0x14D4)))") # state[4] byte0
	bcnt64=$(dword "$(printf '0x%08x' $((bp + 0x64)))")   # +0x64 counter (byte0)
	bpub=$(dword "$(printf '0x%08x' $((bp + 0x1A00)))")   # the bind publish word (G4)
	bdb8=$(dword "$(printf '0x%08x' $((bp + 0xDB8)))")    # the 0x0006 interval mirror (G15c)
	bd6e=$(dword "$(printf '0x%08x' $((bp + 0xD6C)))")    # +0xD6E band-id gate byte (byte2)
	bec8=$(dword "$(printf '0x%08x' $((bp + 0xEC8)))")    # band-up flag (byte0)
	b2a0=$(dword "$(printf '0x%08x' $((bp + 0x2A0)))")    # the SMAC status window pointer
	b2a8=$(dword "$(printf '0x%08x' $((bp + 0x2A8)))")    # the device-word base pointer
	bcb9=$(dword "$(printf '0x%08x' $((bp + 0xCB8)))")    # +0xCB9 common-timer fire counter (byte1)
	bcc2=$(dword "$(printf '0x%08x' $((bp + 0xCC0)))")    # +0xCC2 event-processor counter (byte2)
	echo
	echo "B. band object 0x$(printf '%x' $mband):"
	echo "   B1 publish u32(bandobj+0x1A00) = $bpub  (G4/G16: MUST equal the per-link A5; 0 = the 0x0064 bind did not run)"
	echo "   B2 VAP-list count byte +0x12   = $(byte "$bcnt" 2)  (G2: expect 1)"
	echo "   B3 state+0x14D0 word           = $bstate  (state[0]=$(byte "$bstate" 0) state[1]=$(byte "$bstate" 1) state[2]=$(byte "$bstate" 2) state[3]=$(byte "$bstate" 3); state[1]==2 = CA 0x4AF0C armed)"
	echo "   B4 state[4] (+0x14D4 byte0)    = $(byte "$bstate4" 0)  (0x00 = the 0x4C3FC pre-start bound this VAP; 0xFF = it never ran)"
	echo "   B5 counter +0x64               = $(byte "$bcnt64" 0)  (1 after the 0x0242 green_ap arm)"
	echo "   B6 interval mirror +0xDB8      = $bdb8  (G15c: written only by the vendor key-0x0006 worker; 100 = 0x64)"
	echo "   B7 band-id +0xD6E              = $(byte "$bd6e" 2)  (G10: 0 = the 0x4C3FC band-id gate passes)"
	echo "   B8 band-up +0xEC8              = $(byte "$bec8" 0)  (G11: 1 = normal)"
	echo "   B9 SMAC status window +0x2A0   = $b2a0"
	echo "   B10 device-word base +0x2A8    = $b2a8"
	echo "   B11 CB9 timer counter (+0xCB9) = $(byte "$bcb9" 1)  (wrapping byte: sample twice -> the fire rate)"
	echo "   B12 +0xCC2 event counter       = $(byte "$bcc2" 2)"
	cb9a=$(byte "$bcb9" 1)
else
	echo
	echo "B. band object: UNRESOLVED (A7 zero/READFAULT) - the 0x0064 VAP add never bound a band; stop"
	bpub=0; bstate=0; bstate4=0; bcnt64=0; bdb8=0; bd6e=0; bec8=0; b2a0=0; b2a8=0; cb9a=0; p6c4=0; p6c6=0
fi

# ------------------------------------------------------- C. per-link state
if [ "$mlink" != "READFAULT" ] && [ $((mlink)) -ne 0 ]; then
	pp=$(printf '0x%08x' $((FWBASE + $(num "$mlink"))))
	p6b8=$(dword "$(printf '0x%08x' $((pp + 0x6B8)))")
	p6c0=$(dword "$(printf '0x%08x' $((pp + 0x6C0)))")
	p6c4=$(dword "$(printf '0x%08x' $((pp + 0x6C4)))")   # +0x6C4 u16 (byte0-1) / +0x6C6 u8 (byte2)
	p6bc=$(dword "$(printf '0x%08x' $((pp + 0x6BC)))")
	p11d=$(dword "$(printf '0x%08x' $((pp + 0x11C)))")   # +0x11D band byte (byte1)
	p2b8=$(dword "$(printf '0x%08x' $((pp + 0x2B8)))")   # the per-slot arm record pointer
	c6b8=$(dword "$(printf '0x%08x' $((pp + 0xC00 + 0x6B8)))")
	c6c6=$(dword "$(printf '0x%08x' $((pp + 0xC00 + 0x6C4)))")
	echo
	echo "C. per-link 0x$(printf '%x' $mlink) (the 0x0065 beacon state):"
	echo "   C1 +0x6B8 frame buffer     = $p6b8  (G16 post: MUST be nonzero)"
	echo "   C2 +0x6C0 descriptor       = $p6c0  (G16 post: MUST be nonzero)"
	echo "   C3 +0x6C4/+0x6C6 word      = $p6c4  (+0x6C4 = $(u16 "$p6c4") expect 16; +0x6C6 = $(byte "$p6c4" 2) expect 1)"
	echo "   C4 +0x6BC aux              = $p6bc"
	echo "   C5 +0x11D band byte        = $(byte "$p11d" 1)  (0 = the 2.4 GHz link)"
	echo "   C6 +0x2B8 per-slot record   = $p2b8"
	echo "   C7 +0xC00 record +0x6B8/6C6 = $c6b8 / $(byte "$c6c6" 2)  (the R5 fire's P14c compare record)"
else
	echo
	echo "C. per-link: ABSENT (A5 zero) - the 0x0065 beacon-state build was SKIPPED (ctx+0x4B0 == 0); no 2.4 beacon can exist this boot"
	c6b8=0
fi

# ------------------------------------------------------- D. MAC/TX arm words
d0en=$(dword "$(io 0x108214)")   # 0x40108214 band0 MAC enable (expect 0xF after 0x4AF0C)
d0start=$(dword "$(io 0x11080C)") # 0x4011080C band0 MAC-start bit (bit0)
d0trx=$(dword "$(io 0x10820C)")  # 0x4010820C band0 TRX config (PHY CA 0x9F628 writer)
d0self=$(dword "$(io 0x108228)") # 0x40108228 band0 self-test readback (low12 0xF00)
d0plo=$(dword "$(io 0x11051C)")  # 0x4011051C reset-pulse readback (0xFF)
d0phi=$(dword "$(io 0x110520)")  # 0x40110520
d0mask=$(dword "$(io 0x10C220)") # 0x4010C220 band1 control (0x1039 healthy)
d1mode=$(dword "$(io 0x114548)") # 0x40114548 band1 MAC block (0x6101 init value)
d1trx=$(dword "$(io 0x10E150)")  # 0x4010E150 band1 TRX triple (0x33 = enabled)
run=$(dword "$(io 0x101220)")    # 0x40101220 run/resume (bit1 = band0)
susp=$(dword "$(io 0x101208)")   # 0x40101208 suspend latch
echo
echo "D. band arm words (device IO, read-only):"
echo "   D1 0x40108214 band0 MAC enable  = $d0en    (expect 0x0000000f after the CA 0x4AF0C arm)"
echo "   D2 0x4011080C band0 MAC-start   = $d0start (bit0 = 1)"
echo "   D3 0x4010820C band0 TRX config  = $d0trx    (CA 0x9F628 PHY config word)"
echo "   D4 0x40108228 band0 self-test   = $d0self   (low12 expect 0xF00)"
echo "   D5 0x4011051C/20 reset pulse    = $d0plo/$d0phi (expect 0xFF/0xFF)"
echo "   D6 0x4010C220 band1 control     = $d0mask   (0x1039 = healthy; band1 reference)"
echo "   D7 0x40114548 band1 MAC block   = $d1mode   (0x6101 = init-table value; band1 reference)"
echo "   D8 0x4010E150 band1 TRX enable  = $d1trx    (0x33 = enabled; band1 reference)"
echo "   D9 0x40101220 run word          = $run      (bit1 = band0 resume; bit0 = band1)"
echo "   D10 0x40101208 suspend word     = $susp     (2.4G bits 2/8 clear)"

# ------------------------------------------------------- E. the host scan
echo
echo "E. on-air check (run from the HOST, not the box):  iw dev <OBS> scan freq 2437 | grep -c cudy-ap-test"
echo "   record the BSS count; the box cannot prove its own emission."

# ------------------------------------------------------- F. the verdict
echo
echo "== F. VERDICT (the 2.4 boot classifier) =="
case "$mband" in
READFAULT) echo "   F0 SMOKE: a firmware-RAM read faulted - the module/ACP window is not up; re-run after the AP start"; exit 2 ;;
esac
if [ "$(num "$mband")" -ne 0 ] && [ "$mlink" != "READFAULT" ] && [ "$(num "$mlink")" -ne 0 ]; then
	if [ "$(num "$p6c4")" -ne 0 ] && [ "$(byte "$p6c4" 2)" = "1" ]; then
		STATE=EXISTS
	else
		STATE=MISSING
	fi
else
	STATE=MISSING
fi
ST4=-1
ST1=-1
[ "$bstate4" != "READFAULT" ] && ST4=$(byte "$bstate4" 0)
[ "$bstate" != "READFAULT" ] && ST1=$(byte "$bstate" 1)
MC6=$(byte "$(num "$p6c4")" 2) 2>/dev/null || MC6=0
[ "$p6c4" = "READFAULT" ] && MC6=0
echo "   F1 per-link/beacon-state: $STATE  (+0x6C6 = $MC6, expect 1)"
if [ "$ST4" = "0" ]; then echo "   F2 pre-start bound-VAP (state[4]): 0 = BOUND"; else echo "   F2 pre-start bound-VAP (state[4]): $ST4 = the 0x4C3FC pre-start did NOT bind"; fi
echo "   F3 MAC start marker (state[1]): $ST1  (2 = CA 0x4AF0C ran)"
echo "   F4 band0 MAC enable 0x40108214: $d0en (0xF = armed)"
echo "   F5 run word 0x40101220 bit1:   $(bit "$run" 1)  (1 = band0 resumed)"
echo "   F6 band0 TRX 0x4010820C:        $d0trx"
if [ "$STATE" = "MISSING" ]; then
	echo "   => CLASS B (beacon-state ABSENT): the 0x0065 skipped/failed the per-link build (ctx+0x4B0 zero or 0x5F450 failed). The beaconvar2g G16 gates turn this into a clean -EIO at the start_ap with the values above."
elif [ "$ST1" != "2" ] || [ "$(num "$d0en")" != "15" ] 2>/dev/null; then
	echo "   => CLASS A (state exists, MAC NOT armed): the boot-time arm never ran. The stock green_ap (key 0x0242 -> CA 0x4AF0C) is the missing host step; the beaconvar2g module posts it for band 0."
elif [ "$bdb8" != "READFAULT" ] && [ "$(num "$bdb8")" -eq 100 ]; then
	echo "   => CLASS C (state + arm + interval mirror all present, no beacon on air): the residual is the firmware emission path (the SMAC beacon-update/TRX/descriptor gates of wifi-fw-macair) - capture the F-pack and hand to the emission lane."
else
	echo "   => CLASS A/C boundary: state + arm present; the interval mirror +0xDB8 = $bdb8 (100 = the vendor 0x0006 worker wrote it; 0 = the legacy 2.4 path never stages it). If the host scan sees no BSS, the beaconvar2g module adds the G15c/G19c interval re-stage before the 0x0065."
fi
echo
echo "If the host scan DID see the BSS, record this boot as a BEACONING datum and stop - the"
echo "classifier is for the non-beaconing boots. If it did not, this F-pack is the variance datum."
echo "== probe complete (read-only; $probe_fail read fault(s)) =="
