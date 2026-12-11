# Verification

![Flow](images/flow.svg)

The same firmware and the same expected text are used in simulation and on the board.
`host/expect.py` holds the expected lines; both `sim/test_soc.py` and `host/check_uart.py` call its
`check()` function, which checks that every line is there and in the right order.

## Checks

| Check | Command | What it shows |
|---|---|---|
| Simulation | `make sim` | the firmware runs on the core and prints the expected text |
| Broken designs | `make mutants` | the simulation test fails when the design is wrong |
| Lint | `make lint` | `verilator --lint-only -Wall` is clean |
| Synthesis, place and route | `make bitstream` | the design fits and meets timing at 27 MHz |
| Hardware | `make check` | the board prints the expected text |
| CI | GitHub Actions | runs the first four on every push |

## The simulation test

`sim/test_soc.py` (cocotb, Icarus Verilog) simulates all of `soc_top`: core, RAM with the real
`firmware.hex`, UART and GPIO. It has no access to the core's internals; it watches the pins like
the PC does on the board.

1. A 27 MHz clock is started. The power-on reset comes from the design itself.
2. `read_byte()` receives UART frames from the `uart_tx` pin: it waits for the start bit, samples
   each data bit in the middle of its bit period, and checks the stop bit. It fails if no start bit
   comes within 200,000 cycles (core or firmware stuck), or if a frame is broken.
3. The received text is compared with `host/expect.py`.
4. A monitor counts the cycles where the SoC starts a UART frame (`uart_go`). The count must equal
   the number of received characters.
5. At the end, `led_n` must be `111000`: the last count is 7 and the LEDs are active low.

Step 4 matters because `uart_tx` ignores `valid` while it is busy: if a store reached the UART twice,
the second write would be dropped and the text on the pin would still be right.

Run time is about 4 seconds (6.2 ms of simulated time).

## Does the test catch bugs?

`make mutants` (`scripts/check_mutants.sh`) copies the project to a temporary directory six times,
breaks each copy in a different way, runs the simulation, and checks that it fails with the expected
message. The project itself is not changed.

| Broken design | Change | Test fails with |
|---|---|---|
| wrong text | firmware counts to 6 instead of 7 | `missing line: 'CNT 7'` |
| bus never ready | `dmem_ready` stuck at 0 | `no start bit, core or firmware is stuck` |
| wrong baud rate | UART `DIV` 117 instead of 234 | `no stop bit (framing error)` |
| no wait state | `imem_ready` without the wait cycle | `no start bit, core or firmware is stuck` |
| LED polarity | LEDs not inverted | `led_n = 000111` |
| store sent twice | store in both cycles of the handshake | `142 UART writes for 71 characters` |

```
$ make mutants
wrong text         ok, failed with: ["missing line: 'CNT 7'"]
bus never ready    ok, failed with: no start bit, core or firmware is stuck
wrong baud rate    ok, failed with: no stop bit (framing error)
no wait state      ok, failed with: no start bit, core or firmware is stuck
LED polarity       ok, failed with: led_n = 000111
store sent twice   ok, failed with: 142 UART writes for 71 characters

All 6 broken designs were caught.
```

The script itself reports an error if a change does not apply, if a broken design passes, or if it
fails for a different reason than expected.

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
2. Change the expected lines in `host/expect.py`: simulation and hardware check both follow.
3. `make sim`, then `make mutants` (the "wrong text" case expects a line `CNT 7`; update it if you
   change the text).
