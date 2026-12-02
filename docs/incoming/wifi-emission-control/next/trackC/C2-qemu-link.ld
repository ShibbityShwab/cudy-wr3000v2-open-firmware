ENTRY(_start)
SECTIONS
{
  . = 0x48000000;
  .text : { *(.text) }
  . = 0x48001000;
  .dispatch : { KEEP(*(.dispatch)) }
  . = 0x48003000;
  .regblk : { KEEP(*(.regblk)) }
  . = 0x48004000;
  .prioblk : { KEEP(*(.prioblk)) }
  . = 0x48005000;
  .enblk : { KEEP(*(.enblk)) }
  . = 0x4807E000;
  .tgtblob : { KEEP(*(.tgtblob)) }
  . = 0x48002000;
  .rodata : { *(.rodata*) }
}
