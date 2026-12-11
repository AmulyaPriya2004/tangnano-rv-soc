# Getting started

This page sets up the tools and runs the first simulation. Going to the board is in
[board_guide.md](board_guide.md).

## Tools

| Tool | Used for | Tested version |
|---|---|---|
| RISC-V GCC (`riscv32-unknown-elf-` or `riscv64-unknown-elf-`) with rv32i/ilp32 support | firmware | riscv64-unknown-elf-gcc 14.2.0 |
| Icarus Verilog | simulation | 12.0 |
| Python 3 + cocotb | simulation testbench | Python 3.13, cocotb 2.1.0 |
| Verilator | lint (optional) | 5.008 |
| YoWASP Yosys, nextpnr-himbaechel (Gowin), Apycula | bitstream | Yosys 0.71 (YoWASP) |
| openFPGALoader | programming the board | |
| pyserial | reading the board's UART | |

The firmware Makefile uses `riscv32-unknown-elf-gcc` if it is installed, otherwise
`riscv64-unknown-elf-gcc`. Both work, because the firmware is built with `-march=rv32i -mabi=ilp32
-nostdlib` and needs no C library.

## Install (Ubuntu / Debian)

```sh
sudo apt install gcc-riscv64-unknown-elf iverilog verilator openfpgaloader python3-venv
```

Then, in the repository:

```sh
make setup
```

`make setup` creates `.venv/` and installs everything in [requirements.txt](../requirements.txt):
cocotb, pyserial and the YoWASP FPGA tools (Yosys, nextpnr, Apycula). The YoWASP tools are
WebAssembly builds, so they need no compiler and run the same on every machine. `sim/Makefile`,
`scripts/build_oss.sh` and `make check` use `.venv/` automatically when it exists.

Check the install:

```sh
riscv64-unknown-elf-gcc --version
iverilog -V | head -1
.venv/bin/python -c "import cocotb; print(cocotb.__version__)"
```

## First run

```sh
make all
```

This builds the firmware, lints the RTL and runs the simulation. The end of the output should be:

```
** TESTS=1 PASS=1 FAIL=0 SKIP=0 **
```

The simulation log also prints the text the firmware sent over the UART, and the decoded screen is
saved as `sim/screen.png`:

```
'BOOT OK\r\nCNT 0\r\nCNT 1\r\n ... CNT 7\r\nDONE\r\n'
74 screen commands, picture in sim/screen.png
```

The simulation takes about a minute: most of it is the firmware clearing the screen over SPI.

## The core

`rtl/rv32i_core.sv` is a copy of the 5-stage core from
[riscv-5stage-pipeline](https://github.com/AmulyaPriya2004/riscv-5stage-pipeline), already in the
repository. To take a newer version of the core, clone it next to this repository and run:

```sh
make core                                  # uses ../riscv-5stage-pipeline
make core CORE=/path/to/riscv-5stage-pipeline
```

`tools/import_core.sh` joins the core's files in the order of its `rtl/files.f` and leaves out its
simulation-only memories and top. It does not change the core's code. Run the core's own regression
(`make regress` in the core repository) before you import a changed core.

## Next steps

- [board_guide.md](board_guide.md): build the bitstream and run it on the Tang Nano 20K
- [firmware.md](firmware.md): write your own program
- [verification.md](verification.md): what the tests check
