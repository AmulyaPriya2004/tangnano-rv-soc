# Use riscv32-unknown-elf- if installed, else riscv64-unknown-elf- (needs the rv32i/ilp32 multilib).
CROSS  ?= $(if $(shell command -v riscv32-unknown-elf-gcc),riscv32-unknown-elf-,riscv64-unknown-elf-)
CC      = $(CROSS)gcc
CFLAGS  = -march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -Wall -mno-relax
LDFLAGS = -T link.ld -nostdlib

all: firmware.hex

firmware.elf: start.S main.c link.ld
	$(CC) $(CFLAGS) $(LDFLAGS) start.S main.c -o $@

firmware.bin: firmware.elf
	$(CROSS)objcopy -O binary $< $@
	$(CROSS)size $<

firmware.lst: firmware.elf
	$(CROSS)objdump -d $< > $@

# 2048 words = 8 KB RAM, pad so $$readmemh fills all of it
firmware.hex: firmware.bin
	python3 ../tools/bin2hex.py $< $@ 2048

clean:
	rm -f firmware.elf firmware.bin firmware.hex firmware.lst
