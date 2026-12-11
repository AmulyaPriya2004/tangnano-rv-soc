# Use riscv32-unknown-elf- if installed, else riscv64-unknown-elf- (needs the rv32i/ilp32 multilib).
CROSS  ?= $(if $(shell command -v riscv32-unknown-elf-gcc),riscv32-unknown-elf-,riscv64-unknown-elf-)
CC      = $(CROSS)gcc
CFLAGS  = -march=rv32i -mabi=ilp32 -Os -ffreestanding -nostdlib -Wall -mno-relax
# code and data share the one RAM region, so the RWX segment warning is expected
LDFLAGS = -T link.ld -nostdlib -Wl,--no-warn-rwx-segments

all: firmware.hex hello.bin

# keep the .elf files (needed for .lst and debugging)
.SECONDARY:

SRC     = start.S main.c lcd.c font.c muldiv.c

firmware.elf: $(SRC) soc.h lcd.h font.h link.ld
	$(CC) $(CFLAGS) $(LDFLAGS) $(SRC) -o $@

# hello.c: a second, small program, for loading over the UART (make load PROG=hello)
hello.elf: start.S hello.c soc.h link.ld
	$(CC) $(CFLAGS) $(LDFLAGS) start.S hello.c -o $@

# any other program, firmware/NAME.c, with the screen driver and multiply / divide:
#   make NAME.bin, or from the top: make load PROG=NAME
%.elf: start.S %.c lcd.c font.c muldiv.c soc.h lcd.h font.h link.ld
	$(CC) $(CFLAGS) $(LDFLAGS) start.S $*.c lcd.c font.c muldiv.c -o $@

%.bin: %.elf
	$(CROSS)objcopy -O binary $< $@
	$(CROSS)size $<

%.lst: %.elf
	$(CROSS)objdump -d $< > $@

# 2048 words = 8 KB RAM, pad so $$readmemh fills all of it
firmware.hex: firmware.bin
	python3 ../tools/bin2hex.py $< $@ 2048

clean:
	rm -f *.elf *.bin *.lst firmware.hex
