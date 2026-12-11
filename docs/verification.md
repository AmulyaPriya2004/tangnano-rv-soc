# Verification

![Flow](images/flow.svg)

The same firmware and the same expected text are used in simulation and on the board.
`host/expect.py` holds the expected lines; both `sim/test_soc.py` and `host/check_uart.py` call its
`check()` function, which checks that every line is there and in the right order. The screen is
checked in simulation with a model of the ST7735S (`sim/st7735_model.py`) that is fed from the SPI
pins.

## Checks

| Check | Command | What it shows |
|---|---|---|
| Simulation | `make sim` | the firmware runs on the core, prints the expected text and draws the expected screen; a program loads through the bootloader |
| Broken designs | `make mutants` | the simulation test fails when the design is wrong |
| Lint | `make lint` | `verilator --lint-only -Wall` is clean |
| Synthesis, place and route | `make bitstream` | the design fits and meets timing at 27 MHz |
| Hardware | `make check` | the board prints the expected text |
| CI | GitHub Actions | runs the first four on every push |

## The simulation test

`sim/test_soc.py` (cocotb, Icarus Verilog) simulates all of `soc_top`: core, RAM with the real
`firmware.hex`, UART, GPIO, SPI port and timer. It watches the pins like the PC and the screen do on
the board; the only internal signals it reads are `uart_go` (step 4) and the timer value, to
timestamp screen commands.

1. A 27 MHz clock is started. The power-on reset comes from the design itself.
2. `read_byte()` receives UART frames from the `uart_tx` pin: it waits for the start bit, samples
   each data bit in the middle of its bit period, and checks the stop bit. It fails if no start bit
   comes within 5 million cycles (core or firmware stuck), or if a frame is broken.
3. The received text is compared with `host/expect.py`.
4. A monitor counts the cycles where the SoC starts a UART frame (`uart_go`). The count must equal
   the number of received characters.
5. `led_n` must be `00`: the last count is 7, the LEDs show bits 1:0 and are active low.
6. A second monitor decodes the SPI pins (SCLK rising edge, MSB first, RS sampled with the last bit)
   into bytes for the screen model. Any SCLK pulse with CS high, or a byte while the screen is in
   reset, is an error.
7. The model checks the init sequence: `SWRESET`, `SLPOUT`, `COLMOD 0x05`, `MADCTL 0x00`, `DISPON`,
   with at least 120 ms from the end of the reset pulse to `SWRESET`, from `SWRESET` to `SLPOUT`, and
   after `SLPOUT`.
8. The model keeps a 128 x 160 frame buffer (column / row windows, `RAMWR` pixel data). At the end
   every pixel must have been written, the backlight must be on, and the picture must equal the
   expected one pixel for pixel. The expected picture is drawn by the test itself from the same font
   table (`firmware/font.c`) and the layout in `SCREEN`. The decoded picture is saved as
   `sim/screen.png` (and `sim/screen_expected.png` if they differ).

Step 4 matters because `uart_tx` ignores `valid` while it is busy: if a store reached the UART twice,
the second write would be dropped and the text on the pin would still be right.

The firmware waits 120 ms several times for the screen. To keep the simulation short, the sim
Makefile sets the timer's `MS_DIV` to 27 instead of 27000 (one tick = 1 µs); the firmware and all
other hardware are the same as on the board. Run time is about one minute (94 ms of simulated time,
about 2.5 million cycles).

## The bootloader test

`sim/test_boot.py` runs second, in the same simulation, so the RAM holds `firmware/main.c` and that
program is running. The test drives the `uart_rx` pin like `host/load.py` does (8N1, 115200 baud) and
decodes `uart_tx`:

1. The boot magic, then nothing: `LOAD`, then `ERR` after the 1000-tick timeout.
2. The magic and a program with a wrong CRC. The program is the magic itself, twice, so the hardware
   must ignore it during the load: the answer must be exactly `ERR` (no second `LOAD`).
3. The magic and `firmware/hello.bin` with the right CRC: exactly `OK`, then `HELLO FROM RAM`, which
   only the loaded program prints; `boot_req` must be clear again.

It takes about 20 ms of simulated time (12 s). `host/load.py` itself was tried against a simulated
serial device (a pty answering like the boot ROM): load, `--check` with PASS, an `ERR` answer and no
answer.

## Does the test catch bugs?

`make mutants` (`scripts/check_mutants.sh`) copies the project to a temporary directory sixteen times,
breaks each copy in a different way, runs the simulation, and checks that it fails with the expected
message. The cases run in parallel (`JOBS=n` sets how many); the project itself is not changed.

| Broken design | Change | Test fails with |
|---|---|---|
| wrong text | firmware counts to 6 instead of 7 | `missing line: 'CNT 7'` |
| bus never ready | `dmem_ready` stuck at 0 | `no start bit, core or firmware is stuck (received so far: '')` |
| wrong baud rate | UART `DIV` 117 instead of 234 | `no stop bit (framing error)` |
| no wait state | `imem_ready` without the wait cycle | `missing line: 'BOOT OK'` (the core runs wrong instructions) |
| LED polarity | LEDs not inverted | `led_n = 11` |
| store sent twice | store in both cycles of the handshake | `142 UART writes for 71 characters` |
| SPI bit order | SPI sends LSB first | `init sequence [...]` |
| screen RS stuck | RS (data / command) always 0 | `init sequence [...]` |
| short reset delay | firmware waits 1 ms after the screen reset instead of 120 | `only 6 ms from reset to SWRESET (need 120)` |
| wrong pixel order | font columns scaled wrongly in the driver | `screen differs from the expected picture in 880 pixels` |
| wrong divide | long division in `muldiv.c` subtracts one step too late | `no start bit [...] (received so far: 'MATH FAIL\r\n')` |
| RX bit order | `uart_rx` shifts the bits in the wrong direction | `after the boot magic: no b'LOAD\r\n'` |
| magic during load | the magic also resets during a load | `after a wrong CRC: b'LOADLOAD\r\nERR\r\n'` |
| CRC not checked | the boot ROM skips the CRC compare | `after a wrong CRC: no b'ERR\r\n' (received b'OK\r\n')` |
| no timeout | the boot ROM waits for a byte forever | `after a timeout: no b'ERR\r\n'` |
| boot_req kept | the boot ROM does not clear `boot_req` after a load | `boot_req still set after the load` |

```
$ make mutants
wrong text         ok, failed with: ["missing line: 'CNT 7'"]
bus never ready    ok, failed with: no start bit, core or firmware is stuck (received so far: '')
wrong baud rate    ok, failed with: no stop bit (framing error)
no wait state      ok, failed with: ["missing line: 'BOOT OK'", "missing line: 'CNT 0'", "missin ...
LED polarity       ok, failed with: led_n = 11
store sent twice   ok, failed with: 142 UART writes for 71 characters
SPI bit order      ok, failed with: ["init sequence [('0x80', []), ('0x80', []), ('0x0', [128]), ...
screen RS stuck    ok, failed with: ["init sequence [('SWRESET', []), ('SLPOUT', []), ('COLMOD', ...
short reset delay  ok, failed with: ['only 6 ms from reset to SWRESET (need 120)']
wrong pixel order  ok, failed with: screen differs from the expected picture in 880 pixels, firs ...
wrong divide       ok, failed with: no start bit, core or firmware is stuck (received so far: 'M ...
RX bit order       ok, failed with: after the boot magic: no b'LOAD\r\n' (received b'')
magic during load  ok, failed with: after a wrong CRC: b'LOADLOAD\r\nERR\r\n'
CRC not checked    ok, failed with: after a wrong CRC: no b'ERR\r\n' (received b'OK\r\n')
no timeout         ok, failed with: after a timeout: no b'ERR\r\n' (received b'')
boot_req kept      ok, failed with: boot_req still set after the load

All 16 broken designs were caught.
```

The "short reset delay" case reports 6 ticks, not 1: in simulation a tick is only 1 µs
(`MS_DIV = 27`), so the instructions between the delay and the end of the `SWRESET` byte add a few
ticks.

The script itself reports an error if a change does not apply, if a broken design passes, or if it
fails for a different reason than expected.

## Software multiply and divide

```sh
make muldiv
```

compiles `firmware/muldiv.c` for the PC (host gcc, shared library), calls the five functions through
ctypes and compares them with Python on edge values (0, 1, -1, `INT_MIN`, `INT_MAX`, ...) and
200 000 random pairs, using the RISC-V M extension results for division by zero and overflow. On
the core, the boot check in `main.c` runs a few of the same operations; a wrong result stops the
firmware before `BOOT OK`, which the "wrong divide" case above checks.

## The core

The core is verified in its own repository
([riscv-5stage-pipeline](https://github.com/AmulyaPriya2004/riscv-5stage-pipeline)): unit
testbenches for every module, the official rv32ui compliance tests, random tests and C programs,
all with 6 memory wait-state settings including 1/1, which is the timing used here. Run
`make regress` there before importing a changed core.

## Lint

```sh
make lint
```

runs `verilator --lint-only -Wall` on the whole SoC. `DECLFILENAME` is turned off because
`rv32i_core.sv` holds all modules of the core in one file. Two signals are intentionally partly
unused (the upper address bits and the core's `retire` output); they carry a `lint_off UNUSEDSIGNAL`
comment around their declaration.

## Synthesis and timing

`make bitstream` stops on the first error: Yosys must report 0 problems in its `check` pass, and
nextpnr must finish. CI additionally checks that the routed design meets 27 MHz. Reports are written
to `impl/` (`synth_stat.txt`, `pnr.log`).

## Adding a test

1. Change the firmware in `firmware/main.c`.
2. Change the expected lines in `host/expect.py`: simulation and hardware check both follow. If the
   screen layout changes, update `SCREEN` in `sim/test_soc.py`.
3. `make sim`, then `make mutants` (the "wrong text" case expects a line `CNT 7`; update it if you
   change the text).
