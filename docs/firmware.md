# Firmware

The firmware is a bare-metal C program: no operating system, no C library. It runs from address 0
after reset.

## Files

| File | Contents |
|---|---|
| `firmware/start.S` | `_start`: sets the stack pointer to the top of RAM, calls `main`, then loops |
| `firmware/main.c` | the program: status over the UART and on the screen, counter on the LEDs |
| `firmware/hello.c` | a small example program, for `make load` |
| `firmware/soc.h` | register addresses and `delay_ms()` |
| `firmware/lcd.c`, `lcd.h` | ST7735S screen driver: init, fill, 2x text |
| `firmware/font.c`, `font.h` | 5x7 font: space, 0-9, A-Z |
| `firmware/muldiv.c` | software multiply and divide, called by GCC for `*`, `/`, `%` |
| `firmware/link.ld` | everything (code, read-only data, data, bss) in the 8 KB RAM at 0x0000_0000 |
| `firmware/Makefile` | build: `.elf` -> `.bin` -> `firmware.hex`; also `hello.bin` |
| `boot/boot.S` | the bootloader in the boot ROM (separate build: `make boot`) |
| `tools/bin2hex.py` | binary to one 32-bit word per line, padded to 2048 words |

## Build

```sh
make firmware                 # firmware/firmware.hex
make -C firmware firmware.lst # disassembly, useful to check the code
```

The Makefile compiles with `-march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -mno-relax`.
The size is printed after each build (the program is 2565 bytes, about 31 % of the RAM).

## Using the peripherals from C

`firmware/soc.h` defines every register:

```c
#define UART_TX      REG(0x10000000u)   /* write: send low byte */
#define UART_STATUS  REG(0x10000004u)   /* bit 0: busy */
#define GPIO_OUT     REG(0x20000000u)   /* bits 1:0 drive the LEDs */
#define LCD_DATA     REG(0x30000000u)   /* write: send low byte over SPI */
#define LCD_STATUS   REG(0x30000004u)   /* bit 0: SPI busy */
#define LCD_CTRL     REG(0x30000008u)   /* LCD_SELECT, LCD_DATA_MODE, LCD_RESET, LCD_BACKLIGHT */
#define TIMER_MS     REG(0x40000000u)   /* milliseconds since reset */
```

```c
static void uart_putc(char c) {
    while (UART_STATUS & 1u) { }   /* wait until the UART is free */
    UART_TX = (uint32_t)(uint8_t)c;
}

GPIO_OUT = 3;                      /* both LEDs on (the hardware inverts for the active-low LEDs) */
delay_ms(500);                     /* uses TIMER_MS */
```

Always poll the status register before writing `UART_TX` or `LCD_DATA`: a write while busy is dropped.

## Screen

```c
#include "lcd.h"

lcd_init();                                  /* reset pulse, SWRESET, SLPOUT, COLMOD, MADCTL, DISPON */
lcd_fill(BLACK);                             /* clear all 128 x 160 pixels */
lcd_backlight(1);
lcd_text(8, 8, "HELLO", GREEN, BLACK);       /* x, y of the top-left corner, 12 x 16 cells */
```

- **Coordinates:** the screen is used in its power-on orientation, 128 pixels wide and 160 high,
  (0, 0) at the top left. `lcd_text` draws each character 2x size in a 12 x 16 cell, so 10 characters
  fit on a line. To rotate or mirror the picture, change `LCD_MADCTL` in `lcd.c` (the ST7735S `MADCTL`
  register; `0x00` is the power-on orientation).
- **Colors:** RGB565. `lcd.h` defines `BLACK`, `WHITE` and `GREEN`, which look the same on panels with
  RGB or BGR order. With other colors, red and blue can be swapped depending on the panel.
- **Characters:** space, 0-9 and A-Z; anything else draws as a space.
- **Speed:** one pixel is 2 SPI bytes (64 clocks at 6.75 MHz), so a full clear takes at least 49 ms
  and a character at least 0.5 ms. Redraw only what changes: `main.c` draws `CNT` once and then only the digit.
- **Init timing:** `lcd_init()` waits 10 ms in reset, 120 ms after reset, 150 ms after `SWRESET` and
  120 ms after `SLPOUT`, about 0.4 s in total.

## Limits

| Limit | Why | What to do |
|---|---|---|
| 64-bit `*`, `/`, `%` (`long long`) | the core has no M extension; `muldiv.c` covers 32-bit only | stay with 32-bit values, or add `__muldi3` and friends |
| no `printf`, `malloc`, ... | no C library (`-nostdlib`) | write small helpers, like `uart_puts` in `main.c` |
| `delay_ms()` needs the timer to run | it reads `TIMER_MS` | nothing to do; in simulation one tick is 1 µs instead of 1 ms (see verification) |
| no compressed instructions | the core does not support the C extension | keep `-march=rv32i` |
| code + data + stack = 8 KB | RAM size | check the `size` output; the stack grows down from 0x2000 |
| `.bss` is not cleared by `start.S` | the RAM starts as zero from the padded hex file, which is enough for one run after configuration | clear `.bss` in `start.S` if the program can restart without reconfiguration |
| `fence`, `ecall`, `ebreak`, CSR instructions do nothing | the core decodes them as `nop` | do not rely on them |

## Multiply and divide

The core has no M extension. With `-march=rv32i` GCC never emits `mul` or `div`; for `*`, `/` and
`%` on variables it calls `__mulsi3`, `__divsi3`, `__modsi3`, `__udivsi3` and `__umodsi3`.
Normally they come from libgcc; this firmware links no library, so `firmware/muldiv.c` provides
them (shift-and-add multiply, one-bit-per-step long division). A 32-bit multiply takes up to 32
loop steps and a division 32 steps, so they are slow compared with hardware, but correct.

Where C leaves the result undefined, they return what the M extension would: `x / 0` is -1
(`0xffffffff`), `x % 0` is `x`, `INT_MIN / -1` is `INT_MIN`, `INT_MIN % -1` is 0.

Checked in two ways:

- `make muldiv` compiles `muldiv.c` for the PC and compares all five functions with Python on
  edge values and 200 000 random pairs.
- `main.c` checks a few known results at boot, on the core itself. If one is wrong it prints
  `MATH FAIL` and stops, so the simulation (and `make check` on the board) fails. The "wrong
  divide" case in `make mutants` confirms this.

## Changing the program

1. Edit `firmware/main.c`.
2. If the output changes, update `host/expect.py`: the simulation and the hardware check use it.
   If the screen changes, update `SCREEN` in `sim/test_soc.py`.
3. `make sim` to test in simulation.
4. On the board: `make load PROG=firmware` sends it over the UART (the bootloader bitstream must
   be on the board), or `make bitstream` and `make program` put it into the bitstream; see below.

A new program in its own file, for example `firmware/blink.c`, needs no Makefile change: any
`firmware/NAME.c` is linked with `start.S`, `lcd.c`, `font.c` and `muldiv.c`, so
`make load PROG=blink` compiles and loads it.

## How the program gets into the FPGA

`firmware.hex` is read by `$readmemh` in `soc_top.sv`. In simulation this happens at time 0; in the
FPGA build Yosys puts the content into the block RAM initial values, so it becomes part of the
bitstream. When the FPGA is configured the RAM already holds the program. The core starts in the boot ROM,
which jumps to address 0 right away.

The other way is the bootloader: `make load` (`host/load.py`) sends the boot magic, the core is
reset into the boot ROM, and the boot ROM writes the `.bin` file that follows into the RAM and jumps
to it. That takes about 1 s for 8 KB and needs no new bitstream. The program is the same either way:
linked at address 0, started by `start.S`. `.bss` is not cleared by `start.S` and a loaded program
starts with whatever the previous program left in RAM, so initialise variables you rely on (or clear
`.bss` in `start.S`). The protocol is described in [architecture.md](architecture.md#boot-rom-and-bootloader).
