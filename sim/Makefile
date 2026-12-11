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
VERILOG_SOURCES := $(abspath ../rtl/rv32i_core.sv ../rtl/uart_tx.sv ../rtl/soc_top.sv)
COMPILE_ARGS += -g2012

# use ../.venv if it exists
ifneq ($(wildcard ../.venv/bin/cocotb-config),)
export PATH := $(abspath ../.venv/bin):$(PATH)
endif

include $(shell cocotb-config --makefiles)/Makefile.sim

firmware.hex: ../firmware/firmware.hex
	cp $< $@

../firmware/firmware.hex:
	$(error Build the firmware first: make -C firmware)

$(COCOTB_RESULTS_FILE): firmware.hex

clean::
	rm -f firmware.hex
