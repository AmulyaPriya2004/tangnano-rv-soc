# Tang Nano 20K RV32I SoC

[![CI](https://github.com/AmulyaPriya2004/tangnano-rv-soc/actions/workflows/ci.yml/badge.svg)](https://github.com/AmulyaPriya2004/tangnano-rv-soc/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

A small RISC-V system-on-chip for the Sipeed Tang Nano 20K (Gowin GW2AR-18 FPGA). It runs a
5-stage pipelined RV32I core, 8 KB of block RAM, a UART, LEDs and a 160x128 SPI screen. One C
firmware runs both in a cocotb simulation and on the board: it prints its status over the UART and
draws it on the screen, and the simulation checks both, down to every pixel of the screen.

![SoC overview](docs/images/soc_overview.svg)

## Features

- **Core:** 5-stage in-order RV32I pipeline with forwarding and hazard detection, from
  [riscv-5stage-pipeline](https://github.com/AmulyaPriya2004/riscv-5stage-pipeline), used unchanged
- **Memory:** 8 KB dual-port block RAM (fetch and data port), loaded from the firmware at configuration
- **Peripherals:** UART TX (115200 baud, 8N1) to the board's USB-serial bridge, SPI port for a
  160x128 ST7735S screen, millisecond timer, 2 LEDs
- **Firmware:** bare-metal C with a small ST7735S driver, a 5x7 font and software multiply / divide
  (the core has no M extension)
- **Bus adapter:** the core's request / ready handshake on synchronous block RAM, one wait state per access
- **Verification:** cocotb test that decodes the UART and SPI pins, with a model of the screen that
  checks the init sequence, the reset delays and the final picture pixel by pixel; a second check
  makes sure the test catches 11 deliberately broken designs
- **Open-source FPGA flow:** Yosys, nextpnr-himbaechel and gowin_pack; one `make` target per step
- **CI:** firmware, lint, simulation, broken-design check and bitstream on every push

## Results

| | |
|---|---|
| FPGA | GW2AR-LV18QN88C8/I7 (Tang Nano 20K) |
| Clock | 27 MHz, timing met; maximum after routing 57–92 MHz depending on the build |
| LUT4 | 6230 / 20736 (30 %) |
| Flip-flops | 1735 / 15552 (11 %) |
| Block RAM | 8 / 46 (17 %) |
| Firmware size | 2565 bytes of 8 KB |
| Simulation | PASS, 11 / 11 broken designs caught |
| Lint | `verilator --lint-only -Wall` clean |

## Quick start

```sh
git clone https://github.com/AmulyaPriya2004/tangnano-rv-soc.git
cd tangnano-rv-soc
make setup          # Python environment: cocotb, pyserial, Yosys, nextpnr
make all            # firmware + lint + simulation
make bitstream      # impl/soc_top.fs
make check          # terminal 1: wait for the board's UART output
make program        # terminal 2: load the bitstream
```

Tool installation is in [docs/getting_started.md](docs/getting_started.md), the full board
procedure in [docs/board_guide.md](docs/board_guide.md).

Expected output, in simulation and on the board. UART (`make check`):

```
BOOT OK
CNT 0
...
CNT 7
DONE
PASS
```

Screen, as the simulation decodes it from the SPI pins (`sim/screen.png`, shown 2x):

![Simulated screen](docs/images/screen_sim.png)

## What the core can run

The core implements the **RV32I base instruction set**, 37 instructions:

| Group | Instructions |
|---|---|
| arithmetic and logic | `add sub and or xor sll srl sra slt sltu` and the immediate forms `addi andi ori xori slli srli srai slti sltiu` |
| constants and addresses | `lui auipc` |
| memory | `lb lh lw lbu lhu sb sh sw` |
| branches and jumps | `beq bne blt bge bltu bgeu jal jalr` |

Not supported, and what that means for a C program:

| Missing | Effect | What the firmware does |
|---|---|---|
| M extension (`mul`, `div`, `rem`) | the core decodes only the opcode, so a `mul` instruction would run as `add` | built with `-march=rv32i`, GCC calls `firmware/muldiv.c` for `*`, `/`, `%` (32-bit) |
| C extension (16-bit instructions) | not decoded | `-march=rv32i` |
| `fence`, `ecall`, `ebreak`, CSRs | run as `nop` | not used |
| interrupts, exceptions | none | peripherals are polled |
| C library | `-nostdlib`: no `printf`, `malloc` | small helpers such as `uart_puts` |

## Running your own C program

1. Write the program in `firmware/main.c` (or add `.c` files to `SRC` in `firmware/Makefile`). The
   registers are in `firmware/soc.h`, the screen functions in `firmware/lcd.h`:

   ```c
   #include <stdint.h>
   #include "soc.h"
   #include "lcd.h"

   static void uart_puts(const char *s) {
       while (*s) {
           while (UART_STATUS & 1u) { }    /* wait while the UART is busy */
           UART_TX = (uint8_t)*s++;
       }
   }

   int main(void) {
       lcd_init();
       lcd_fill(BLACK);
       lcd_backlight(1);
       lcd_text(8, 8, "HELLO", GREEN, BLACK);   /* font: space, 0-9, A-Z */
       uart_puts("HELLO\r\n");
       for (;;) {
           GPIO_OUT ^= 3;                  /* blink both LEDs */
           delay_ms(500);
       }
   }
   ```

2. Build and run it:

   ```sh
   make firmware      # compile; prints the size (code + data + stack must fit in 8 KB)
   make bitstream     # put the program into the FPGA image
   make program       # load it (make flash to keep it after power-off)
   ```

   The UART output can be read with any terminal at 115200 baud, e.g. `screen /dev/ttyUSB1 115200`.

3. `make sim` and `make check` compare with the output of the original program. For a new program,
   change the expected lines in `host/expect.py` and the expected screen in `SCREEN` in
   `sim/test_soc.py`; until then those checks fail, as they should.

**Why the bitstream is rebuilt for every program.** There is no boot loader and no flash reader in
the SoC: the program lives in the block RAM, and the block RAM's start content is part of the
bitstream (`$readmemh` in `soc_top.sv`, turned into block RAM initial values by Yosys). When the
FPGA is configured the RAM already holds the program and the core starts at address 0. A new
program therefore means a new bitstream. `make bitstream` runs the whole flow (synthesis, place and
route, packing), about 4 minutes.

More in [docs/firmware.md](docs/firmware.md).

## Make targets

| Command | What it does |
|---|---|
| `make setup` | create `.venv` and install the Python tools |
| `make firmware` | build `firmware/firmware.hex` |
| `make sim` | cocotb simulation of the whole SoC |
| `make muldiv` | test the software multiply / divide on the PC (200 000 value pairs) |
| `make mutants` | check that the simulation test fails on 11 broken designs |
| `make lint` | Verilator lint |
| `make bitstream` | synthesis, place and route, bitstream (`impl/soc_top.fs`) |
| `make program` | load the bitstream into the FPGA (SRAM) |
| `make flash` | write the bitstream to the on-board flash |
| `make check` | read the UART and compare with the expected text (`PORT=/dev/ttyUSB1`) |
| `make core` | re-import the core from `../riscv-5stage-pipeline` |
| `make diagrams` | redraw `docs/images/*.svg` |
| `make clean` | remove build outputs |

## Memory map

| Address | Size | Access | Function |
|---|---|---|---|
| 0x0000_0000 | 8 KB | r/w | program and data RAM, initialised from `firmware.hex` |
| 0x1000_0000 | word | w | UART TX data (low byte sent) |
| 0x1000_0004 | word | r | UART status, bit 0 = busy |
| 0x2000_0000 | word | r/w | GPIO output, bits 1:0 drive two LEDs (active low on the board); pins 17-20 of the other four LEDs are used by the screen |
| 0x3000_0000 | word | w | screen SPI data (low byte sent, MSB first) |
| 0x3000_0004 | word | r | screen SPI status, bit 0 = busy |
| 0x3000_0008 | word | r/w | screen control: bit 0 select (CS low), bit 1 data (RS high), bit 2 hold in reset, bit 3 backlight |
| 0x4000_0000 | word | r | milliseconds since reset |

## Documentation

| Page | Contents |
|---|---|
| [Getting started](docs/getting_started.md) | tools, installation, first simulation, importing the core |
| [Board guide](docs/board_guide.md) | building, programming and checking the Tang Nano 20K, troubleshooting |
| [Architecture](docs/architecture.md) | blocks, memory map, core interface, wait-state timing, resources |
| [Verification](docs/verification.md) | simulation test, broken-design check, lint, CI |
| [Firmware](docs/firmware.md) | writing programs, peripherals from C, limits |

## Repository layout

```
rtl/            soc_top.sv, uart_tx.sv, spi_tx.sv, rv32i_core.sv (the core, generated by tools/import_core.sh)
firmware/       start.S, main.c, lcd.c (screen driver), font.c, muldiv.c (multiply / divide), soc.h, link.ld
sim/            cocotb test, st7735_model.py (screen model), Makefile (Icarus Verilog)
host/           expect.py (expected output), check_uart.py (hardware check)
constraints/    tangnano20k.cst (pins)
scripts/        build_oss.sh (open-source flow), build_gowin.tcl (Gowin IDE), check_mutants.sh
tools/          import_core.sh, bin2hex.py, test_muldiv.py
docs/           documentation, diagrams/ draws images/*.svg
```

## Not verified

- **Pins:** not checked against the schematic. Clock (4), UART TX (69) and the screen pins (17-20, 30, 31)
  match the Tang Nano setup in `lnf-2026-core` (`synth/tangnano.cst`). The LED pins (15, 16) are from
  memory; the LEDs being active low is from the Sipeed board page.
- **Screen orientation and colors:** the screen is used in its power-on orientation, as in `lnf-2026-core`.
  Only black, white and green are used, which look the same on RGB and BGR panels.
- **Gowin IDE flow:** `scripts/build_gowin.tcl` is not tested; the open-source flow is the tested one.
- **cocotb 1.x:** tested with cocotb 2.1.0; the test supports both clock argument names.

## License

[MIT](LICENSE)
