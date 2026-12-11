# Firmware

The firmware is a bare-metal C program: no operating system, no C library. It runs from address 0
after reset.

## Files

| File | Contents |
|---|---|
| `firmware/start.S` | `_start`: sets the stack pointer to the top of RAM, calls `main`, then loops |
| `firmware/main.c` | the program |
| `firmware/link.ld` | everything (code, read-only data, data, bss) in the 8 KB RAM at 0x0000_0000 |
| `firmware/Makefile` | build: `.elf` -> `.bin` -> `firmware.hex` |
| `tools/bin2hex.py` | binary to one 32-bit word per line, padded to 2048 words |

## Build

```sh
make firmware                 # firmware/firmware.hex
make -C firmware firmware.lst # disassembly, useful to check the code
```

The Makefile compiles with `-march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -mno-relax`.
The size is printed after each build (the example program is 247 bytes).

## Using the peripherals from C

```c
#define UART_TX      (*(volatile uint32_t *)0x10000000u)
#define UART_STATUS  (*(volatile uint32_t *)0x10000004u)  /* bit 0: busy */
#define GPIO_OUT     (*(volatile uint32_t *)0x20000000u)

static void uart_putc(char c) {
    while (UART_STATUS & 1u) { }   /* wait until the UART is free */
    UART_TX = (uint32_t)(uint8_t)c;
}

GPIO_OUT = 0x3F;                   /* all six LEDs on (the hardware inverts for the active-low LEDs) */
```

Always poll `UART_STATUS` before writing `UART_TX`: a write while the UART is busy is dropped.

## Limits

| Limit | Why | What to do |
|---|---|---|
| no `*`, `/`, `%` on variables | the core is RV32I without the M extension, and no libgcc is linked | write shifts and adds, or link libgcc (`-lgcc`) for software multiply / divide |
| no `printf`, `malloc`, ... | no C library (`-nostdlib`) | write small helpers, like `uart_puts` in `main.c` |
| no compressed instructions | the core does not support the C extension | keep `-march=rv32i` |
| code + data + stack = 8 KB | RAM size | check the `size` output; the stack grows down from 0x2000 |
| `.bss` is not cleared by `start.S` | the RAM starts as zero from the padded hex file, which is enough for one run after configuration | clear `.bss` in `start.S` if the program can restart without reconfiguration |
| `fence`, `ecall`, `ebreak`, CSR instructions do nothing | the core decodes them as `nop` | do not rely on them |

## Changing the program

1. Edit `firmware/main.c`.
2. If the output changes, update `host/expect.py`: the simulation and the hardware check use it.
3. `make sim` to test in simulation.
4. `make bitstream` and `make program` to run it on the board (the program is stored in the
   bitstream, so the bitstream must be rebuilt).

## How the program gets into the FPGA

`firmware.hex` is read by `$readmemh` in `soc_top.sv`. In simulation this happens at time 0; in the
FPGA build Yosys puts the content into the block RAM initial values, so it becomes part of the
bitstream. When the FPGA is configured the RAM already holds the program, and the core starts at
address 0 when the power-on reset ends.
