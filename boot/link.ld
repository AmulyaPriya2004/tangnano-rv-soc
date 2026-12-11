OUTPUT_ARCH("riscv")
ENTRY(_start)
/* boot ROM in soc_top.sv: 256 words at 0x5000_0000, instruction fetch only */
MEMORY { ROM (rx) : ORIGIN = 0x50000000, LENGTH = 1K }
SECTIONS {
    .text : { *(.text*) } > ROM
    /* the ROM cannot be read as data, so the loader must not have any */
    /DISCARD/ : { *(.data*) *(.rodata*) *(.bss*) }
}
