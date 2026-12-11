# cocotb simulation of soc_top with Icarus Verilog.
# Build the firmware first (make -C ../firmware); firmware.hex is copied here
# automatically because soc_top reads it with $readmemh from the run directory.
SIM ?= icarus
TOPLEVEL_LANG := verilog
# cocotb 2.x names, then the 1.x names
COCOTB_TOPLEVEL := soc_top
COCOTB_TEST_MODULES := test_soc
TOPLEVEL := soc_top
MODULE := test_soc
VERILOG_SOURCES := $(abspath ../rtl/rv32i_core.sv ../rtl/uart_tx.sv ../rtl/spi_tx.sv ../rtl/soc_top.sv)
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

../firmware/firmware.hex:
	$(error Build the firmware first: make -C firmware)

$(COCOTB_RESULTS_FILE): firmware.hex

clean::
	rm -f firmware.hex screen.png screen_expected.png
