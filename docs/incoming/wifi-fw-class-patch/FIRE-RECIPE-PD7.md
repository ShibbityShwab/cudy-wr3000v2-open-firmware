# FIRE-RECIPE - the combined PD7 (RX class + 5G emission) diagnostic image

**Bench-only research artifact; never shipped.** The three segments are the PD5_CLASS stamp
and the PD6_5G pair (S1 the 0x0065 interval data, S2 the band-drive branch), all on the PD4
base; the builder refuses same-source recipe composition, so this one recipe carries all
three windows (they are disjoint: file 0x7586/0x1F556/0xC750).

## The fire (one rung, one boot)

    scp /home/shibbityshwab/fwpatch7/FIRMWARE.PD7.bin root@192.168.1.1:/lib/firmware/hi_wifi/FIRMWARE.PD7.bin
    sha256sum /lib/firmware/hi_wifi/FIRMWARE.PD7.bin   # 9c8865ea1e9f6189f9cdd1fb0fd3b5ab6d7837d0a695968423fa62c8c9f6f2e9

Then ONE boot: the 2.4 line for the RX half (fw_path=hi_wifi/FIRMWARE.PD7.bin; the RX fire:
ladder, W2 heads, C2 type 1, N1=4, the AP, the auth stimulus -> PPD5-1 template byte 0x01 +
host g1 id13) OR the R5 5G line for the beacon half (fw_path=hi_wifi/FIRMWARE.PD7.bin;
interface-before-C2, C2 type 1, ch40 hostapd -> the 5200 MHz observer scan). The two halves
need separate boots (the load line differs).

Rollback: reload with fw_path=hi_wifi/FIRMWARE.PD4.bin, power-cycle, never rmmod.
