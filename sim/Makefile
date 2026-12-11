# cocotb simulation of soc_top with Icarus Verilog.
# Build the firmware and boot ROM first (make -C ../firmware, make -C ../boot);
# firmware.hex and boot.hex are copied here automatically because soc_top reads
# them with $readmemh from the run directory.
# test_soc: firmware/main.c from power-up. test_boot: loads firmware/hello.bin
# over the UART (runs second, in the same simulation).
SIM ?= icarus
TOPLEVEL_LANG := verilog
# cocotb 2.x names, then the 1.x names
COCOTB_TOPLEVEL := soc_top
COCOTB_TEST_MODULES := test_soc,test_boot
TOPLEVEL := soc_top
MODULE := test_soc,test_boot
VERILOG_SOURCES := $(abspath ../rtl/rv32i_core.sv ../rtl/uart_tx.sv ../rtl/uart_rx.sv ../rtl/spi_tx.sv ../rtl/soc_top.sv)
COMPILE_ARGS += -g2012
# 1 timer tick = 27 cycles instead of 27000, so the screen's 120 ms delays do not
# take minutes to simulate. Must match MS_DIV in sim/test_soc.py.
COMPILE_ARGS += -Psoc_top.MS_DIV=27

# Use ../.venv if it exists. This works with make 4.4 or newer; older make does
# not pass the new PATH to $(shell), so run `make sim` from the repository root
# (it sets PATH before starting this makefile) or activate .venv first.
ifneq ($(wildcard ../.venv/bin/cocotb-config),)
export PATH := $(abspath ../.venv/bin):$(PATH)
endif

COCOTB_MAKEFILES := $(shell cocotb-config --makefiles 2>/dev/null)
ifeq ($(COCOTB_MAKEFILES),)
$(error cocotb-config not found: run "make sim" from the repository root, or activate .venv)
endif
include $(COCOTB_MAKEFILES)/Makefile.sim

firmware.hex: ../firmware/firmware.hex
	cp $< $@

boot.hex: ../boot/boot.hex
	cp $< $@

../firmware/firmware.hex ../firmware/hello.bin:
	$(error Build the firmware first: make -C firmware)

../boot/boot.hex:
	$(error Build the boot ROM first: make -C boot)

$(COCOTB_RESULTS_FILE): firmware.hex boot.hex ../firmware/hello.bin

clean::
	rm -f firmware.hex boot.hex screen.png screen_expected.png
