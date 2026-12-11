# Tang Nano 20K RV32I SoC: one entry point for every step.
# Run `make` or `make help` to see the targets.

# USB-serial port of the board, and how long `make check` waits (seconds)
PORT    ?= /dev/ttyUSB1
TIMEOUT ?= 30
BOARD   := tangnano20k
BITFILE := impl/soc_top.fs
CORE    ?= ../riscv-5stage-pipeline

# use the project's virtual environment if it exists
PYTHON  := $(if $(wildcard .venv/bin/python),.venv/bin/python,python3)
# PATH for the simulation sub-makes. It must be set before the sub-make starts:
# make before 4.4 does not pass exported variables to $(shell), which cocotb uses.
WITH_VENV := $(if $(wildcard .venv/bin/cocotb-config),PATH="$(abspath .venv/bin):$$PATH")

RTL := rtl/rv32i_core.sv rtl/uart_tx.sv rtl/spi_tx.sv rtl/soc_top.sv

.PHONY: help all setup core firmware muldiv sim mutants lint bitstream program flash check diagrams clean

help:
	@echo "Tang Nano 20K RV32I SoC"
	@echo ""
	@echo "  make setup       create .venv and install the Python tools"
	@echo "  make core        re-import the core from $(CORE)"
	@echo "  make firmware    build firmware/firmware.hex"
	@echo "  make muldiv      test the software multiply / divide on the PC"
	@echo "  make sim         run the cocotb simulation"
	@echo "  make mutants     check that the simulation test catches 11 broken designs"
	@echo "  make lint        Verilator lint of the RTL"
	@echo "  make bitstream   synthesis, place and route, $(BITFILE)"
	@echo "  make program     load the bitstream into the FPGA (SRAM, lost at power-off)"
	@echo "  make flash       write the bitstream to the on-board flash"
	@echo "  make check       read the UART and compare with the expected text (PORT=$(PORT))"
	@echo "  make diagrams    redraw docs/images/*.svg"
	@echo "  make all         firmware + muldiv + lint + sim"
	@echo "  make clean       remove build outputs"

all: firmware muldiv lint sim

setup:
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt

core:
	tools/import_core.sh $(CORE)

firmware:
	$(MAKE) -C firmware

# firmware/muldiv.c compiled for the PC and compared with Python
muldiv:
	python3 tools/test_muldiv.py

sim: firmware
	$(WITH_VENV) $(MAKE) -C sim

mutants: firmware
	$(WITH_VENV) scripts/check_mutants.sh

# DECLFILENAME is off because rv32i_core.sv holds all modules of the core in one file
lint:
	verilator --lint-only -Wall -Wno-DECLFILENAME --top-module soc_top $(RTL)

bitstream: firmware
	scripts/build_oss.sh

program:
	@test -f $(BITFILE) || { echo "no $(BITFILE): run make bitstream first"; exit 1; }
	openFPGALoader -b $(BOARD) $(BITFILE)

flash:
	@test -f $(BITFILE) || { echo "no $(BITFILE): run make bitstream first"; exit 1; }
	openFPGALoader -b $(BOARD) -f $(BITFILE)

check:
	$(PYTHON) host/check_uart.py $(PORT) $(TIMEOUT)

diagrams:
	python3 docs/diagrams/make_diagrams.py

clean:
	$(MAKE) -C firmware clean
	rm -rf impl firmware.hex sim/sim_build sim/results.xml sim/firmware.hex sim/screen.png sim/screen_expected.png sim/__pycache__ host/__pycache__
