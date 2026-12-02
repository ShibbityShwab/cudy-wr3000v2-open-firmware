@ C2-intc qemu experiments: dispatcher playback + registration-path playback
.syntax unified
.arm
.section .text
.global _start
_start:
    ldr sp, =0x4807F000
    ldr r0, =0x09000000
    ldr r1, =0x70
    str r1, [r0, #0x2c]
    ldr r1, =0x301
    str r1, [r0, #0x30]
    ldr r0, =msg_banner
    bl puts

    @ ---- dispatcher cases (same as harness 1) ----
    ldr r0, =0x31
    ldr r1, =0x31
    bl run_disp
    ldr r0, =0x5F
    ldr r1, =0x5F
    bl run_disp
    ldr r0, =0x60
    ldr r1, =0x60
    bl run_disp
    ldr r0, =0x3FF
    ldr r1, =-1
    bl run_disp
    ldr r0, =0x10000031
    ldr r1, =0x31
    bl run_disp
    ldr r0, =0
    ldr r1, =-1
    bl run_disp
    ldr r0, =0x31
    ldr r1, =0x47
    bl run_disp

    @ ---- registration-path playback ----
    @ reset RAM table + MMIO
    bl reset_state
    @ registrar: id=0x31 prio=5 handler=0xB54C9
    ldr r0, =0x31
    ldr r1, =5
    ldr r2, =0xB54C9
    bl call_registrar
    mov r8, r0                 @ return code
    ldr r0, =0x4807D000
    ldr r0, [r0, #0x98]        @ slot 0 -> not used
    ldr r0, =0x4807D098
    add r0, r0, #0xC4          @ +4*0x31
    ldr r4, [r0]               @ handler slot for id 0x31
    ldr r0, =0x40161800
    ldr r5, [r0, #0x30]        @ target-core word for id 0x31
    ldr r0, =msg_reg1
    bl puts
    mov r0, r8
    bl puthex
    ldr r0, =msg_slot
    bl puts
    mov r0, r4
    bl puthex
    ldr r0, =msg_tgt
    bl puts
    mov r0, r5
    bl puthex
    ldr r0, =msg_nl
    bl puts
    @ duplicate registration -> expect 0xFFFFFFFF
    ldr r0, =0x31
    ldr r1, =5
    ldr r2, =0xB54C9
    bl call_registrar
    mov r8, r0
    ldr r0, =msg_dup
    bl puts
    mov r0, r8
    bl puthex
    ldr r0, =msg_nl
    bl puts
    @ priority block: id=0x31 prio=5
    ldr r0, =0x31
    ldr r1, =5
    bl call_priority
    ldr r0, =0x40161400
    ldr r4, [r0, #0x30]
    ldr r0, =msg_prio
    bl puts
    mov r0, r4
    bl puthex
    ldr r0, =msg_nl
    bl puts
    @ enable blocks: id 0x31 then 0x37
    ldr r0, =0x31
    bl call_enable
    ldr r0, =0x31
    ldr r1, =0x37
    ldr r0, =0x40161100
    ldr r4, [r0, #4]
    ldr r0, =msg_en1
    bl puts
    mov r0, r4
    bl puthex
    ldr r0, =msg_nl
    bl puts
    ldr r0, =0x37
    bl call_enable
    ldr r0, =0x40161100
    ldr r4, [r0, #4]
    ldr r0, =msg_en2
    bl puts
    mov r0, r4
    bl puthex
    ldr r0, =msg_nl
    bl puts
    ldr r0, =msg_done
    bl puts
1:  b 1b

@ reset_state: zero handler area + target/priority regs, set count/threshold
reset_state:
    push {r0,r1,r2,lr}
    ldr r0, =0x4807D000
    mov r1, #0
    ldr r2, =0x100
2:  str r1, [r0], #4
    subs r2, r2, #1
    bne 2b
    ldr r0, =0x4807D000
    ldr r1, =0x60
    str r1, [r0]              @ count word [0x17D398]
    ldr r0, =0x40160104
    ldr r1, =0xFF
    str r1, [r0]              @ priority threshold
    ldr r0, =0x40161400
    mov r1, #0
    str r1, [r0, #0x30]
    ldr r0, =0x40161800
    mov r1, #0
    str r1, [r0, #0x30]
    ldr r0, =0x40161100
    mov r1, #0
    str r1, [r0, #4]
    pop {r0,r1,r2,pc}

@ call_registrar: r0=id r1=prio r2=handler ; returns r0
call_registrar:
    push {lr}
    ldr r3, =0x48003001
    blx r3
    pop {lr}
    bx lr

@ call_priority: r0=id r1=prio
call_priority:
    push {lr}
    ldr r3, =0x48004001
    blx r3
    pop {lr}
    bx lr

@ call_enable: r0=id
call_enable:
    push {lr}
    ldr r3, =0x48005001
    blx r3
    pop {lr}
    bx lr

@ run_disp: r0=pending r1=install id or -1
run_disp:
    push {r4,r5,r6,r7,r8,lr}
    mov r4, r0
    mov r5, r1
    ldr r0, =0x4807D000
    mov r1, #0
    ldr r2, =0x100
2:  str r1, [r0], #4
    subs r2, r2, #1
    bne 2b
    ldr r0, =0x4807DF00
    mov r1, #0
    str r1, [r0]
    ldr r0, =0x40160110
    mov r1, #0
    str r1, [r0]
    ldr r0, =0x4016010C
    str r4, [r0]
    ldr r0, =-1
    cmp r5, r0
    beq 3f
    ldr r0, =0x4807D000
    add r0, r0, #0x98
    add r0, r0, r5, lsl #2
    ldr r1, =handler_stub
    orr r1, r1, #1
    str r1, [r0]
3:  ldr r3, =0x48001001
    ldr lr, =4f
    bx r3
4:  ldr r0, =0x40160110
    ldr r6, [r0]
    ldr r0, =0x4807DF00
    ldr r7, [r0]
    ldr r0, =msg_case
    bl puts
    mov r0, r4
    bl puthex
    ldr r0, =msg_eoi
    bl puts
    mov r0, r6
    bl puthex
    ldr r0, =msg_marker
    bl puts
    mov r0, r7
    bl puthex
    ldr r0, =msg_nl
    bl puts
    pop {r4,r5,r6,r7,r8,pc}

.thumb
.thumb_func
handler_stub:
    ldr r0, =0x4807DF00
    ldr r1, =0x48414E44
    str r1, [r0]
    bx lr
.arm

puts:
    push {r1,r2,lr}
    ldr r2, =0x09000000
1:  ldrb r1, [r0], #1
    cmp r1, #0
    beq 2f
    str r1, [r2]
    b 1b
2:  pop {r1,r2,pc}

puthex:
    push {r0,r1,r2,r3,lr}
    ldr r2, =0x09000000
    mov r3, #8
3:  mov r1, r0, lsr #28
    cmp r1, #9
    addle r1, r1, #0x30
    addgt r1, r1, #0x37
    str r1, [r2]
    lsl r0, r0, #4
    subs r3, r3, #1
    bne 3b
    pop {r0,r1,r2,r3,pc}

.section .rodata
msg_banner: .asciz "C2-INTC-REGISTRATION-TRACE v2\n"
msg_case:   .asciz "DISP req="
msg_eoi:    .asciz " eoi="
msg_marker: .asciz " marker="
msg_reg1:   .asciz "REG rc="
msg_slot:   .asciz " slot31="
msg_tgt:    .asciz " tgt="
msg_dup:    .asciz "DUP rc="
msg_prio:   .asciz "PRIO word30="
msg_en1:    .asciz "EN 0x31 word="
msg_en2:    .asciz "EN 0x37 word="
msg_nl:     .asciz "\n"
msg_done:   .asciz "DONE\n"

.section .dispatch,"a"
.incbin "dispatch_block.bin"
.section .regblk,"a"
.incbin "block_registrar.bin"
.section .prioblk,"a"
.incbin "block_priority.bin"
.section .enblk,"a"
.incbin "block_enable.bin"
.section .tgtblob,"a"
.incbin "targetcore_blob.bin"
