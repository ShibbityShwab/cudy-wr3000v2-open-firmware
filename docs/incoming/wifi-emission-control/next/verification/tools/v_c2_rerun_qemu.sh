#!/bin/sh
# v_c2_rerun_qemu.sh - regenerate the C2 qemu playbacks from the COMMITTED recipe.
# Usage: sh v_c2_rerun_qemu.sh [scratch-dir]
# Writes only to the scratch dir (default /tmp/vc2-qemu) and prints the serial output.
# Host-only: no device contact.
set -e
REPO=/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
TC=$REPO/opensource/docs/incoming/wifi-emission-control/next/trackC
SCR=/tmp/vc2-qemu
if [ -n "$1" ]; then SCR=$1; fi
FW=/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
mkdir -p "$SCR"
cp "$TC/C2-qemu-gen.py" "$TC/C2-qemu-harness.s" "$TC/C2-qemu-link.ld" "$SCR/"
cd "$SCR"
FW="$FW" "$REPO/.provision-venv/bin/python" C2-qemu-gen.py
PATH=$REPO/build/linux-kbuild/toolchain/bin:$PATH
export PATH
arm-none-linux-gnueabihf-as -march=armv7-a -o harness.o C2-qemu-harness.s
arm-none-linux-gnueabihf-ld -T C2-qemu-link.ld -o harness.elf harness.o
timeout 10 qemu-system-arm -M virt -m 256 -nographic -kernel harness.elf -d in_asm -D trace.log > serial.out 2>/dev/null || true
cat serial.out
