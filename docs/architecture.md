# Architecture

![SoC overview](images/soc_overview.svg)

`rtl/soc_top.sv` connects the core to an 8 KB RAM, a 1 KB boot ROM and four peripherals.
Everything runs on the 27 MHz board clock; there is no PLL and only one clock domain.

## Blocks

| Block | Where | Function |
|---|---|---|
| `riscv_core` | `rtl/rv32i_core.sv` | 5-stage RV32I pipeline, separate instruction and data ports |
| wait-state logic | `soc_top.sv` | one wait state on each memory port |
| RAM | `soc_top.sv` | 2048 x 32 bit, initialised from `firmware.hex`, maps to 8 Gowin block RAMs |
| boot ROM | `soc_top.sv`, `boot/boot.S` | 256 x 32 bit on the fetch port, the bootloader; built from logic |
| address decode | `soc_top.sv` | selects RAM or a peripheral from `dmem_addr[31:28]` |
| UART TX | `rtl/uart_tx.sv` | 8N1, 115200 baud (`DIV = 234` clocks per bit) |
| UART RX | `rtl/uart_rx.sv`, `soc_top.sv` | 8N1 receiver, one-byte buffer, boot magic detection |
| GPIO | `soc_top.sv` | 6-bit output register, bits 1:0 drive the two LEDs |
| SPI screen port | `rtl/spi_tx.sv`, `soc_top.sv` | SPI mode 0 transmitter (6.75 MHz) and the screen's control lines |
| timer | `soc_top.sv` | counts milliseconds since reset |
| reset | `soc_top.sv` | holds the core in reset for 16 cycles after configuration and after the boot magic |

## Memory map

| Address | Size | Access | Function |
|---|---|---|---|
| 0x0000_0000 | 8 KB | r/w | program and data RAM, initialised from `firmware.hex` |
| 0x1000_0000 | word | w | UART TX data (low byte sent) |
| 0x1000_0004 | word | r | UART status: bit 0 = TX busy, bit 1 = RX byte waiting |
| 0x1000_0008 | word | r | UART RX data (the byte; reading it clears status bit 1) |
| 0x1000_000C | word | r/w | boot request: bit 0 = 1 after a reset by the boot magic; any write clears it |
| 0x2000_0000 | word | r/w | GPIO output, bits 1:0 drive two LEDs (active low on the board); pins 17-20 of the other four LEDs are used by the screen |
| 0x3000_0000 | word | w | screen SPI data (low byte sent, MSB first) |
| 0x3000_0004 | word | r | screen SPI status, bit 0 = busy |
| 0x3000_0008 | word | r/w | screen control: bit 0 select (CS low), bit 1 data (RS high), bit 2 hold in reset, bit 3 backlight |
| 0x4000_0000 | word | r | milliseconds since reset |
| 0x5000_0000 | 1 KB | x | boot ROM, instruction fetch only; the core starts here (`RESET_PC`) |

Only the bits needed are decoded: `dmem_addr[31:28]` selects the region, `[12:2]` the RAM word and
`[3:2]` the register inside a peripheral. Writes need the exact register address. Reads are simpler:
in the UART region +8 returns the received byte, +12 the boot request and every other address the
status; any address in the screen region returns the SPI status except +8, which returns the control
register; unused regions, including the boot ROM, read as zero. Addresses
inside the RAM region repeat (for example 0x0000_2000 reads the same word as 0x0000_0000).

## Core interface

Both core ports use a request / ready handshake (described in detail in the core's
`docs/memory_interface.md`):

| Signal | Dir (core) | Meaning |
|---|---|---|
| `imem_req`, `imem_addr` | out | fetch request and address |
| `imem_rdata`, `imem_ready` | in | instruction, valid in the cycle where ready is high |
| `dmem_req`, `dmem_we`, `dmem_be`, `dmem_addr`, `dmem_wdata` | out | data request; byte enables and store data already on the right byte lanes |
| `dmem_rdata`, `dmem_ready` | in | load data, valid in the ready cycle; a store is written at the end of the ready cycle |
| `retire` | out | one pulse per finished instruction (not used here) |

The core keeps the request stable until it sees `ready` and freezes its whole pipeline while it
waits. A finished access is not sent again.

## One wait state

![One wait state](images/wait_state.svg)

The Gowin block RAM has a synchronous read: the data comes out one clock after the address. The core
wants the data in the cycle where `ready` is high. So `soc_top` makes every access take two cycles:

```verilog
always @(posedge clk27) begin
    i_wait <= !rst && imem_req && !imem_ready;
    d_wait <= !rst && dmem_req && !dmem_ready;
end
assign imem_ready = imem_req && i_wait;
assign dmem_ready = dmem_req && d_wait;
```

- **Cycle 1:** `req` is high, `ready` is low. The RAM read (or peripheral read) is registered at the
  end of the cycle.
- **Cycle 2:** `ready` is high and the registered data is on `rdata`. A store is written at the end
  of this cycle, and only then (`wr = dmem_ready && dmem_we`), so every store happens exactly once.
- After `ready` the flag clears, so a request in the next cycle is a new access.

The core's own regression runs every program with 1/1 wait states, so the core is tested with
exactly this timing. The cost is speed: every fetch takes two cycles, about half the speed of a
zero-wait memory. For this SoC that does not matter (the UART is the bottleneck: one character takes
2340 clocks).

## RAM

One array, two ports:

- **port A**, read only: instruction fetch (`imem_q <= mem[iword]`)
- **port B**, read / write with byte enables: loads and stores

Yosys infers Gowin true dual-port block RAM (`DPX9B`) from this code, 8 blocks for 8 KB. The RAM is
initialised with `$readmemh("firmware.hex")`, so the program is part of the bitstream. `bin2hex.py`
pads the file to 2048 words, so unused RAM starts as zero.

## Read path

```verilog
always @(posedge clk27) begin
    rd_ram <= sel_ram;
    if (sel_uart)      periph_q <= (reg_sel == 2'd2) ? {24'd0, rx_byte}           // simplified,
                                 : (reg_sel == 2'd3) ? {31'd0, boot_req}          // a case
                                 : {30'd0, rx_full, uart_busy};                   // statement
    else if (sel_gpio) periph_q <= {26'd0, led_q};
    else if (sel_lcd)  periph_q <= (reg_sel == 2'd2) ? {28'd0, lcd_ctrl} : {31'd0, spi_busy};
    else if (sel_tmr)  periph_q <= ms_cnt;
    else               periph_q <= 32'd0;
end
assign dmem_rdata = rd_ram ? ram_q : periph_q;
```

The peripheral read is registered in the same cycle as the RAM read, so all data reads follow the
same one-wait-state timing.

## UART

`uart_tx.sv` sends 8N1 frames, LSB first. A write to 0x1000_0000 starts a frame with the low byte;
`busy` stays high until the stop bit is done. `valid` is ignored while busy, so software must poll
the status register before each write (the firmware's `uart_putc` does this).

`DIV = 234`: 27 MHz / 234 = 115385 baud, 0.16 % from 115200, well inside UART tolerance.
`DIV` is set in `soc_top.sv` and must be the same in `sim/test_soc.py`.

`uart_rx.sv` receives on pin 70. The pin goes through two flip-flops first (it is not synchronous to
the clock). A falling edge starts a frame; the start bit is checked in its middle, then each data bit
is sampled in its middle, and the byte is only accepted with a correct stop bit. The byte goes into a
one-byte buffer: status bit 1 says it is there, reading 0x1000_0008 takes it. There is no FIFO, so
software must read each byte within one frame time (87 µs, about 2300 clocks).

## Boot ROM and bootloader

The core's `RESET_PC` parameter is set to 0x5000_0000 in `soc_top.sv` (the core itself is not
changed), so after every reset it fetches from the boot ROM. The ROM holds `boot/boot.S`, read with
`$readmemh("boot.hex")`. It sits on the fetch port only, selected with a registered copy of
`imem_addr[31:28]`, the same way the data port selects RAM or peripheral data. The ROM is built from
logic (`rom_style = "logic"`, about 750 LUTs): as a block RAM, nextpnr reported hold violations on its
address pins.

**Reset by the boot magic.** `soc_top.sv` keeps the last three received bytes. When the fourth makes
`B0 07 10 AD`, the reset counter starts again (16 cycles of `rst`) and `boot_req` is set. `boot_req`
survives the reset; while it is set the magic is ignored, so the program being loaded may contain
those bytes. The RAM is not touched by the reset.

**The boot ROM program** (assembly, no stack, no RAM use):

1. `boot_req` = 0 (power-up): jump to address 0, the program in RAM. A few cycles.
2. `boot_req` = 1: send `LOAD\r\n`, receive the length (4 bytes, little endian, 1 to 8192), the
   program byte by byte into RAM from address 0, then the CRC-32 (zlib's, 4 bytes). The CRC is
   computed while receiving, one bit at a time, well within the 2300 clocks per byte.
3. CRC right: send `OK\r\n`, clear `boot_req`, jump to 0. Wrong CRC or length, or no byte for
   1000 ms: send `ERR\r\n`, clear `boot_req`, stop. In both cases the next magic starts a new load.

The PC side is `host/load.py` (`make load`).

## Screen (SPI)

The screen is a 160x128 TFT with an ST7735S controller, connected with five signals plus the
backlight:

| Signal | Port | Pin | Driven by |
|---|---|---|---|
| SCLK | `lcd_sclk` | 18 | `spi_tx` |
| SDA (MOSI) | `lcd_mosi` | 19 | `spi_tx` |
| RS (data / command) | `lcd_dc` | 17 | control bit 1 |
| RES (reset, active low) | `lcd_rst_n` | 20 | control bit 2, inverted |
| CS (active low) | `lcd_cs_n` | 31 | control bit 0, inverted |
| backlight | `lcd_bl` | 30 | control bit 3 |

`spi_tx.sv` sends one byte per write to 0x3000_0000: SPI mode 0 (SCLK idles low, the screen samples
on the rising edge), MSB first, `DIV = 2` clocks per half period, so 27 MHz / 4 = 6.75 MHz and 32
clocks per byte. The ST7735S accepts up to about 15 MHz; 6.75 MHz is the speed `lnf-2026-core` uses
with the same screen. Like the UART, `valid` is ignored while busy, so the firmware polls the status
register before each byte, and it only changes RS or CS when the SPI is idle.

The control register starts as `0100` after configuration: the screen is held in reset, deselected,
with the backlight off, until the firmware's `lcd_init()` takes over. The firmware uses the screen in
its power-on orientation (128 wide, 160 high) with 16-bit RGB565 colour. Clearing the whole screen is
40960 bytes, at least 48 ms at this SPI speed (32 clocks per byte) plus the firmware loop.

## Timer

A prescaler counts `MS_DIV` clocks (27000 on the board), then the 32-bit counter at 0x4000_0000
goes up by one: milliseconds since reset. The firmware's `delay_ms()` uses it for the screen's reset
and wake-up delays (120 ms and more). The simulation sets `MS_DIV = 27`, so one tick is 1 µs there
and the delays take 1000 times fewer cycles; nothing else differs.

## Reset

A 5-bit counter starts at 0 after configuration and holds `rst` high until it reaches 16. The boot
magic on the UART starts it again. The core, the screen control register, the timer and the RX
buffer reset on `rst`; the RAM keeps its content and `boot_req` keeps its value. There is no reset
button input: the program runs once per configuration or load.

## FPGA resources

From `make bitstream` (Yosys + nextpnr, GW2AR-LV18QN88C8/I7):

| Resource | Used | Available | |
|---|---:|---:|---:|
| LUT4 | 6975 | 20736 | 33 % |
| flip-flops | 1841 | 15552 | 11 % |
| block RAM | 8 | 46 | 17 % |
| ALU | 362 | 15552 | 2 % |

Timing after routing: 27 MHz needed. The maximum changes from build to build because placement
changes: between 57 and 92 MHz in the builds so far (87.51 MHz for the numbers in the table above).
CI checks that every build meets 27 MHz.

Most of the logic and flip-flops are in the core; its register file is built from flip-flops because it is reset to zero.
