#!/bin/sh
# mock bar0read for the host-side probe-script test (no device).
# Values model a healthy beaconing 2.4 GHz boot (the EDCA-fire readback +
# the expected band-0 emission words).
addr=$(echo "$1" | tr "A-F" "a-f")
case "$addr" in
  # --- mctx (phys = 0x406b8000 + CPU CA) ---
  0x407d175c) echo 0x00000002 ;;   # +0x04: type byte = 2
  0x407d1764) echo 0x00010000 ;;   # +0x0E = 1 (G12) at byte2
  0x407d1768) echo 0x05000006 ;;   # ch6 / band0 / field0 / valid5
  0x407d18e8) echo 0x01010f18 ;;   # the VAP pointer
  0x407d1b98) echo 0x00000001 ;;   # b440 = 1
  0x407d1bf4) echo 0x0104fea8 ;;   # p49c
  0x407d1bf8) echo 0x0104fd90 ;;   # p4a0
  0x407d1bfc) echo 0x01630000 ;;   # p4a6 in bytes 2-3
  0x407d1c04) echo 0x010067a8 ;;   # the start helper
  0x407d1c08) echo 0x00174bf0 ;;   # per-link
  0x407d1c0c) echo 0x0015ca08 ;;   # bank
  0x407d1c10) echo 0x0015ca08 ;;   # band object
  # --- band object 0x15ca08 ---
  0x40814a08) echo 0x00000000 ;;   # entry0
  0x40814a18) echo 0x00010000 ;;   # +0x12 count byte2 = 1
  0x40814ca8) echo 0x40042000 ;;   # +0x2A0 status window
  0x40814cb0) echo 0x400b2000 ;;   # +0x2A8 device-word base
  0x40814a6c) echo 0x00000001 ;;   # +0x64 counter = 1
  0x408157c0) echo 0x00000064 ;;   # +0xDB8 interval mirror = 100
  0x40815774) echo 0x00000000 ;;   # +0xD6E band-id = 0
  0x408158d0) echo 0x00000001 ;;   # +0xEC8 band-up = 1
  0x40815ed8) echo 0x00000200 ;;   # state[0]=0 state[1]=2 (the 0x4AF0C arm)
  0x40815edc) echo 0x00000000 ;;   # state[4]=0 (the 0x4C3FC bind)
  0x408156c0) echo 0x00000900 ;;   # +0xCB9 counter = 9
  0x408156c8) echo 0x00010000 ;;   # +0xCC2 = 1
  0x40816408) echo 0x00174bf0 ;;   # +0x1A00 publish
  # --- per-link 0x174bf0 ---
  0x4082d2a8) echo 0x00177770 ;;   # +0x6B8 frame buffer
  0x4082d2ac) echo 0x01004390 ;;   # +0x6BC aux
  0x4082d2b0) echo 0x00178880 ;;   # +0x6C0 descriptor
  0x4082d2b4) echo 0x00000000 ;;   # class-B: no beacon state
  0x4082cd0c) echo 0x00000000 ;;   # +0x11D band byte 0
  0x4082cea8) echo 0x00179990 ;;   # +0x2B8 per-slot record
  0x4082dea8) echo 0x00000000 ;;   # +0xC00 record +0x6B8
  0x4082deb4) echo 0x00000000 ;;   # +0xC00 record +0x6C4/6
  # --- device IO (phys = 0x403b8000 + CA) ---
  0x404c0214) echo 0x0000000f ;;   # 0x40108214 band0 MAC enable
  0x404c880c) echo 0x00000001 ;;   # 0x4011080C band0 MAC-start bit
  0x404c020c) echo 0x7f804280 ;;   # 0x4010820C band0 TRX
  0x404c0228) echo 0x00000f00 ;;   # 0x40108228 band0 self-test
  0x404c851c) echo 0x000000ff ;;   # 0x4011051C
  0x404c8520) echo 0x000000ff ;;   # 0x40110520
  0x404c4220) echo 0x00001039 ;;   # 0x4010C220 band1 arm (control)
  0x404cc548) echo 0x00006101 ;;   # 0x40114548 band1 MAC block
  0x404c6150) echo 0x00000033 ;;   # 0x4010E150 band1 TRX
  0x404b9220) echo 0x0000000f ;;   # 0x40101220 run (bit1 set)
  0x404b9208) echo 0x00000000 ;;   # 0x40101208 suspend
  *) echo 0x00000000 ;;
esac
