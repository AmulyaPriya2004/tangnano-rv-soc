# Use riscv32-unknown-elf- if installed, else riscv64-unknown-elf- (needs the rv32i/ilp32 multilib).
CROSS  ?= $(if $(shell command -v riscv32-unknown-elf-gcc),riscv32-unknown-elf-,riscv64-unknown-elf-)
CC      = $(CROSS)gcc
CFLAGS  = -march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -Wall -mno-relax
# code and data share the one RAM region, so the RWX segment warning is expected
LDFLAGS = -T link.ld -nostdlib -Wl,--no-warn-rwx-segments

all: firmware.hex

SRC     = start.S main.c lcd.c font.c muldiv.c

firmware.elf: $(SRC) soc.h lcd.h font.h link.ld
	$(CC) $(CFLAGS) $(LDFLAGS) $(SRC) -o $@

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
