# Boot ROM: boot.S -> boot.hex (256 words, read by $readmemh in soc_top.sv)
CROSS  ?= $(if $(shell command -v riscv32-unknown-elf-gcc),riscv32-unknown-elf-,riscv64-unknown-elf-)
CC      = $(CROSS)gcc
FLAGS   = -march=rv32i -mabi=ilp32 -nostdlib -mno-relax -T link.ld -Wl,--no-warn-rwx-segments

all: boot.hex

boot.elf: boot.S link.ld
	$(CC) $(FLAGS) boot.S -o $@

boot.bin: boot.elf
	$(CROSS)objcopy -O binary $< $@
	$(CROSS)size $<

boot.lst: boot.elf
	$(CROSS)objdump -d $< > $@

# fails if the loader does not fit in the 1 KB ROM
boot.hex: boot.bin
	python3 ../tools/bin2hex.py $< $@ 256

clean:
	rm -f boot.elf boot.bin boot.hex boot.lst
