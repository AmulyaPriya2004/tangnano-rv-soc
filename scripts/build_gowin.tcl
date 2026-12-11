# Run from the repository root: gw_sh scripts/build_gowin.tcl
# [verify] device name for the Tang Nano 20K (GW2AR-18) in your Gowin EDU version.
# The part number matches the one lnf-2026-core uses with nextpnr (GW2AR-LV18QN88C8/I7).
# Not run here: gw_sh is not installed. scripts/build_oss.sh is the tested flow.
set_device -name GW2AR-18C GW2AR-LV18QN88C8/I7
set_option -top_module soc_top
set_option -verilog_std sysv2017
add_file rtl/soc_top.sv
add_file rtl/uart_tx.sv
add_file rtl/uart_rx.sv
add_file rtl/spi_tx.sv
add_file rtl/rv32i_core.sv
add_file constraints/tangnano20k.cst
run all
