#!/usr/bin/env python3
"""C2-qemu-gen.py - build the patched playback blocks for the C2 qemu experiments.

Reads the pinned firmware in place (never writes vendor bytes into the repo), emits:
  dispatch_block.bin    - IRQ dispatcher CA 0xC2EFC (0x128 B) with externals NOP-ed and
                          the record-base/lock literals relocated into qemu RAM
  block_registrar.bin   - registrar CA 0xC74B0 (0xA0 B), locks/priority stubbed
  block_priority.bin    - priority  CA 0xC1A3C (0x50 B)
  block_enable.bin      - enable    CA 0xC6FF4 (0x60 B), locks stubbed
  targetcore_blob.bin   - target-core table CA 0x105F8C (0x130 B, data copy)

Then build+run (toolchain from the repo, qemu-system-arm):
  <this script>                      # writes the .bin files into cwd
  arm-none-linux-gnueabihf-as -march=armv7-a -o harness.o C2-qemu-harness.s
  arm-none-linux-gnueabihf-ld -T C2-qemu-link.ld -o harness.elf harness.o
  qemu-system-arm -M virt -m 256 -nographic -kernel harness.elf

Expected serial output is in C2-intc.md sec. 5/A.2.
"""
import struct, sys, os

FW = os.environ.get('FW', '/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin')
CA = 0x40000
D = open(FW, 'rb').read()

def grab(ca, n):
    b = bytearray(D[ca - CA:ca - CA + n])
    assert len(b) == n, (hex(ca), n)
    return b

def setw(b, off, val):
    b[off:off+4] = struct.pack('<I', val)

def nop_bl(b, ca, base):
    off = ca - base
    assert (b[off + 1] & 0xF8) == 0xF0, ('not a BL', hex(ca), b[off:off + 4].hex())
    b[off:off + 4] = bytes.fromhex('00bf00bf')

# ---- dispatcher CA 0xC2EFC (len 0x128) ----
base = 0xC2EFC
b = grab(base, 0x128)
for ca in (0xC2F2A, 0xC2F34, 0xC2F42, 0xC2F54, 0xC2F64):   # timestamp/lock/unlock
    nop_bl(b, ca, base)
setw(b, 0x114, 0x4016010C)   # pending word (hardware MMIO -> qemu RAM)
setw(b, 0x118, 0x4807D000)   # record base 0x17D398 -> qemu RAM
setw(b, 0x11C, 0xFFFFF000)   # stack-page mask (unchanged)
setw(b, 0x120, 0x4807D040)   # lock 0x17D3D8 -> qemu RAM
setw(b, 0x124, 0x40160110)   # EOI address (qemu RAM)
open('dispatch_block.bin', 'wb').write(b)

# ---- registrar CA 0xC74B0 (len 0xA0) ----
base = 0xC74B0
b = grab(base, 0xA0)
for ca in (0xC74C0, 0xC74D6, 0xC74EC, 0xC752C):
    nop_bl(b, ca, base)
b[0x40:0x44] = bytes.fromhex('00260020')   # movs r6,#0 ; movs r0,#0  (success path)
setw(b, 0x84, 0x4807D000)   # record base 0x17D398
setw(b, 0x88, 0x4807E000)   # target-core table 0x105F8C -> qemu RAM
setw(b, 0x8C, 0x40161800)   # target-core register block (qemu RAM)
setw(b, 0x90, 0x4807DB78)   # lock 0x17DF10
open('block_registrar.bin', 'wb').write(b)

# ---- priority CA 0xC1A3C (len 0x50) ----
base = 0xC1A3C
b = grab(base, 0x50)
assert struct.unpack_from('<I', b, 0x44)[0] == 0x40160104
setw(b, 0x48, 0x4807D000)   # record base 0x17D398
setw(b, 0x4C, 0x40161400)   # priority block (qemu RAM)
open('block_priority.bin', 'wb').write(b)

# ---- enable CA 0xC6FF4 (len 0x60) ----
base = 0xC6FF4
b = grab(base, 0x60)
for ca in (0xC700C, 0xC7036):
    nop_bl(b, ca, base)
setw(b, 0x4C, 0x4807D000)   # record base 0x17D398
setw(b, 0x50, 0x40161100)   # enable W1S block (qemu RAM)
setw(b, 0x54, 0x4807DB78)   # lock 0x17DF10
open('block_enable.bin', 'wb').write(b)

# ---- target-core table CA 0x105F8C (data copy) ----
open('targetcore_blob.bin', 'wb').write(grab(0x105F8C, 0x130))
print('blocks written: dispatch/registrar/priority/enable/targetcore')
