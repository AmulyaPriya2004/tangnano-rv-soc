# Boot ROM, at 0x5000_0000. The core starts here after every reset.
#
# Normal reset (power-up, boot_req = 0): jump to the program in RAM at 0.
#
# Reset by the boot magic from the PC (boot_req = 1): load a program over the
# UART (host/load.py), then run it:
#   board -> PC   "LOAD\r\n"
#   PC -> board   length (4 bytes, little endian, 1 to 8192)
#                 the program, written to RAM from address 0
#                 CRC-32 of the program (4 bytes, little endian; zlib.crc32)
#   board -> PC   "OK\r\n" and jump to 0, or "ERR\r\n" and stop
# ERR also comes if no byte arrives for TIMEOUT_MS. boot_req is cleared in both
# cases, so the next magic from the PC starts a new load.
#
# Written in assembly so that it needs no stack and no RAM: everything the
# loader keeps is in registers, and the whole RAM is free for the program.
# The ROM can only be fetched from, so there are no strings in memory: the
# messages are built from immediates.

    .equ UART,       0x10000000     # +0 TX, +4 status, +8 RX byte, +12 boot_req
    .equ TIMER,      0x40000000     # milliseconds since reset
    .equ RAM_SIZE,   8192
    .equ TIMEOUT_MS, 1000
    .equ CRC_POLY,   0xEDB88320     # CRC-32 (reflected), as zlib.crc32

# registers kept for the whole loader:
#   s0 UART base   s1 TIMER base   s2 RAM_SIZE   s3 CRC_POLY
#   s4 length      s5 write address   s6 CRC   s7 return address of get_word

    .section .text
    .globl _start
_start:
    li   s0, UART
    lw   t0, 12(s0)
    andi t0, t0, 1
    beqz t0, run                    # normal reset: run the program in RAM

    li   s1, TIMER
    li   s2, RAM_SIZE
    li   s3, CRC_POLY

    li   a1, 0x44414f4c             # "LOAD"
    jal  send

    jal  s7, get_word               # length
    mv   s4, a0
    beqz s4, fail
    bgtu s4, s2, fail

    li   s5, 0                      # RAM address
    li   s6, -1                     # CRC start value
1:  jal  get_byte
    sb   a0, 0(s5)
    xor  s6, s6, a0                 # CRC, one bit at a time
    li   t0, 8
2:  andi t1, s6, 1
    srli s6, s6, 1
    beqz t1, 3f
    xor  s6, s6, s3
3:  addi t0, t0, -1
    bnez t0, 2b
    addi s5, s5, 1
    bne  s5, s4, 1b
    not  s6, s6

    jal  s7, get_word               # CRC from the PC
    bne  a0, s6, fail

    li   a1, 0x4b4f                 # "OK"
    jal  send
    sw   zero, 12(s0)               # clear boot_req
run:
    jr   zero                       # start the program at address 0

fail:
    li   a1, 0x525245               # "ERR"
    jal  send
    sw   zero, 12(s0)
4:  j    4b

# send: the bytes of a1, lowest first, up to the first zero byte, then "\r\n"
send:
    li   t2, 0x0a0d                 # "\r\n", sent after the message
5:  andi t1, a1, 0xff
    bnez t1, 6f
    beqz t2, 8f
    mv   a1, t2                     # message done, now the line end
    li   t2, 0
    j    5b
6:  lw   t0, 4(s0)                  # wait while TX is busy
    andi t0, t0, 1
    bnez t0, 6b
    sw   t1, 0(s0)
    srli a1, a1, 8
    j    5b
8:  ret

# get_byte: next byte from the UART in a0; goes to fail after TIMEOUT_MS
get_byte:
    lw   t1, 0(s1)                  # start time
9:  lw   t0, 4(s0)
    andi t0, t0, 2
    bnez t0, 10f
    lw   t0, 0(s1)
    sub  t0, t0, t1
    li   t2, TIMEOUT_MS
    bltu t0, t2, 9b
    j    fail
10: lw   a0, 8(s0)
    andi a0, a0, 0xff
    ret

# get_word: 4 bytes, little endian, in a0. Called with jal s7 because it
# calls get_byte, which uses ra.
get_word:
    li   t3, 0                      # shift
    li   t4, 0                      # result
11: jal  get_byte
    sll  a0, a0, t3
    or   t4, t4, a0
    addi t3, t3, 8
    li   t0, 32
    bne  t3, t0, 11b
    mv   a0, t4
    jr   s7
