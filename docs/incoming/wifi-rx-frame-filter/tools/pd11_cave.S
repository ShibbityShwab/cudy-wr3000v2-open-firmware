@ PD11 filter cave - entered from CA 0xB9D20 (the vendor split branch site).
@ Entry: r4 = received-frame item node, r5 = rxinfo block (slotbase+0xC).
@ Exit:  b.w 0xB9EAA = the vendor delivery entry (the original bne.w target)
@        bx lr       = CA 0xB9D24 = the vendor local-management path (fall-through)
@ Clobbers r0-r3/r12 only; no stack use; r4-r11 preserved.
@ Unarmed (ARM flag != 0x5A): control flow is behaviour-identical to the vendor
@ decision.  Armed: only a split-8 (route==8), D2-rejected (bits4-6 != 0x40),
@ management-request (FC byte 0: type==mgmt, subtype in {0,2,4,0xB}) frame is
@ handed to the delivery entry.
    .syntax unified
    .thumb
    .section .text
    .global cave_start
cave_start:
    ldr.w   r12, cnt_lit           @ counters C0..C5 (CA 0x108380)
    ldrh.w  r3, [r5, #0x15]        @ the normalized route/D2 word
    and     r3, r3, #0x0c          @ the vendor split selector (bits 2-3)
    cmp     r3, #8
    bne.w   route_ne8
    @ ---- route == 8: the vendor local-management path ----
    ldrb    r3, [r12, #0]          @ C0: split-8 frames entering
    adds    r3, #1
    strb    r3, [r12, #0]
    ldrh.w  r3, [r5, #0x15]
    and.w   r3, r3, #0x70          @ the vendor D2 field (bits 4-6)
    cmp     r3, #0x40              @ 0x40 = vendor consumes locally (id14/15)
    beq.w   d2_ok
    ldrb    r3, [r12, #2]          @ C2: D2-rejected (the 0x6FC drop set)
    adds    r3, #1
    strb    r3, [r12, #2]
    @ ---- the arm gate: host-set magic, default 0 (fail-closed) ----
    ldr.w   r1, arm_lit
    ldrb    r1, [r1]
    cmp     r1, #0x5a
    bne.w   keep                   @ unarmed: exact vendor route
    @ ---- the client signature: MPDU frame-control byte 0 ----
    ldrb    r3, [r5, #0x30]        @ MPDU byte 0 = 802.11 FC byte 0
    and     r3, r3, #0x0c          @ frame type: 0 = management
    cmp     r3, #0
    bne.w   armed_keep
    ldrb    r3, [r5, #0x30]
    and.w   r3, r3, #0xf0          @ the 802.11 subtype nibble
    cmp     r3, #0xb0              @ authentication (client request)
    beq.w   redirect
    cmp     r3, #0x40              @ probe request (client scan)
    beq.w   redirect
    cmp     r3, #0x00              @ association request
    beq.w   redirect
    cmp     r3, #0x20              @ reassociation request
    beq.w   redirect
    b.w     armed_keep
redirect:
    ldrb    r3, [r12, #3]          @ C3: client frame redirected to delivery
    adds    r3, #1
    strb    r3, [r12, #3]
    b.w     delivery
armed_keep:
    ldrb    r3, [r12, #4]          @ C4: armed but not a client request
    adds    r3, #1
    strb    r3, [r12, #4]
keep:
    bx      lr                     @ -> CA 0xB9D24 (the vendor local path)
d2_ok:
    ldrb    r3, [r12, #1]          @ C1: D2 == 0x40 (vendor-consumed subset)
    adds    r3, #1
    strb    r3, [r12, #1]
    bx      lr
route_ne8:
    ldrb    r3, [r12, #5]          @ C5: route != 8 (vendor delivery through the split)
    adds    r3, #1
    strb    r3, [r12, #5]
delivery:
    b.w     0xb9eaa                @ the vendor delivery entry, unchanged
    .align 4
cnt_lit:
    .word   0x00108380             @ C0..C5 bytes, CA 0x108380 (phys 0x407C0380)
arm_lit:
    .word   0x00108390             @ the arm flag byte, CA 0x108390 (phys 0x407C0390)
