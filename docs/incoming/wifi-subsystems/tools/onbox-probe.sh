#!/bin/sh
# onbox-probe.sh - the firmware-RAM readback lines of PROBE-PACK.md, as fired on the box.
# Run AFTER the AP is up (BSS started); a pre-AP zero is not a negative.
# These are the lines generated offline by tools/readback_pack.py; regenerate if the decode
# changes, do not hand-edit addresses.
#
# usage:  sh onbox-probe.sh ba      # BA pool + one station slot (idx 0, tid 0)
#         sh onbox-probe.sh rc      # rate-control ar context (band 0)
#         sh onbox-probe.sh rc-user # the host-message readback (rc_ration_get) reminder
# `bar0read3` is the existing on-box helper (reads u32 at a firmware-RAM phys address).
set -u

case "${1:-}" in
ba)
  # BA pool descriptor: count / stride / base (expect 0x0092 / 0x00000388 / 0x00126D18)
  bar0read3 0x40829510
  bar0read3 0x40829514
  bar0read3 0x40829524
  # station 0, TID 0 slot context (addr = base + 0*0x388 + 0xEC + 0*0x20)
  # slot+0x10: BAW u16 | count u8 | STATE u8 (2 = armed)
  bar0read3 0x407DEE14
  # slot+0x18: timeout u16 | seq/value u16
  bar0read3 0x407DEE1C
  # slot+0x00: byte +0x05 = role (1/2)
  bar0read3 0x407DEE04
  # A-MPDU aggregation number (key 0x01DB), 0 = untouched
  bar0read3 0x4081DBD0
  # module[0xDA]: low 3 bits = BAW class (key 0x032C), bits 6/7 = TWT
  bar0read3 0x4082CCCA
  ;;
rc)
  # ar context band0: byte +0x02 of this word = RATE MODE (0 auto / 1 fixed)
  bar0read3 0x40843184
  # the 26 ar_dev_param knobs (u8/u16/u32 at the decoded offsets)
  bar0read3 0x40843190   # knob 0  sudden_good_delta_gdpt_ratio      u16 @+0x0C
  bar0read3 0x40843192   # knob 1  sudden_bad_delta_gdpt_ratio       u16 @+0x0E
  bar0read3 0x408431B8   # knob 12 tx_rate_aging_time               u32 @+0x34
  bar0read3 0x408431F8   # knob 18 vht_priv_rate_probe_switch       u8  @+0x74
  bar0read3 0x408431FC   # knob 25 ascend_bw_gdpt_better_thrd       u16 @+0x78
  # per-station rate state (idx 0): TX rate descriptor +0x47C / RX rec k=0 +0x40
  bar0read3 0x408437C8
  bar0read3 0x4084378C
  # rate table (runtime): legacy block rank0 rate words
  bar0read3 0x408279B4
  ;;
rc-user)
  echo "primary readback is the host message:"
  echo "  echo <client-mac> > \$D/rc_ration_get ; cat \$D/rc_status ; cat \$D/rc_log"
  echo "  value[6..10] = TX phy/bw/nss/mcs/gi ; value[11..15] = RX mirror"
  echo "  value[16..17] = 0 ok / 0x8B2D station-or-TX-record absent"
  ;;
*)
  echo "usage: sh $0 ba|rc|rc-user" >&2
  exit 2
  ;;
esac
