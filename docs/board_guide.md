# Running on the Tang Nano 20K

Step-by-step guide from source to a running board. Set up the tools first
([getting_started.md](getting_started.md)) and make sure `make all` passes.

## What you need

- Sipeed Tang Nano 20K
- 160x128 SPI TFT screen with an ST7735S controller, wired as in step 2
- USB-C cable that carries data (some cables only carry power)
- Linux PC with the tools from [getting_started.md](getting_started.md)

## The board

From the [Sipeed Tang Nano 20K page](https://wiki.sipeed.com/hardware/en/tang/tang-nano-20k/nano-20k.html):

| Item | Detail |
|---|---|
| FPGA | Gowin GW2AR-LV18QN88C8/I7 |
| Logic | 20736 LUT4, 15552 flip-flops |
| Block RAM | 46 blocks, 828 Kbit |
| Other memory | 64 Mbit SDR SDRAM (32 bit), 64 Mbit flash for the bitstream |
| Clocks | 27 MHz crystal; MS5351 clock generator for 3 more clocks; 2 PLLs in the FPGA |
| Debugger | BL616: JTAG for the FPGA, USB to UART, USB to SPI, MS5351 control |
| I/O on the board | 6 LEDs (low level = on), 1 WS2812 RGB LED, 2 user keys, TF card slot, HDMI, 40-pin RGB LCD connector, MAX98357A audio amplifier |

This project uses the FPGA, the 27 MHz clock, the BL616 (programming and UART), two of the LEDs and
the SPI screen. The BL616 does two jobs over the same USB-C cable, so no extra programmer or serial
adapter is needed.

## 1. One-time PC setup

Allow your user to open the serial port and the USB programmer:

```sh
sudo usermod -aG dialout,plugdev $USER
```

Log out and in again so the new groups take effect (`groups` should list `dialout`).

If `openFPGALoader` later reports that it cannot open the USB device, install its udev rules:
copy `99-openfpgaloader.rules` from the [openFPGALoader repository](https://github.com/trabucayre/openFPGALoader)
to `/etc/udev/rules.d/`, then:

```sh
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## 2. Check the pins

Open [constraints/tangnano20k.cst](../constraints/tangnano20k.cst) and compare every pin with the
Sipeed Tang Nano 20K schematic (linked from the board page) and with your screen wiring:

| Signal | Pin in the .cst | Connects to |
|---|---|---|
| `clk27` | 4 | 27 MHz oscillator |
| `uart_tx` | 69 | BL616 USB-serial bridge (FPGA TX) |
| `led_n[0]`, `led_n[1]` | 15, 16 | on-board LEDs, active low |
| `lcd_dc` | 17 | screen RS (data / command) |
| `lcd_sclk` | 18 | screen SCLK |
| `lcd_mosi` | 19 | screen SDA |
| `lcd_rst_n` | 20 | screen RES |
| `lcd_bl` | 30 | screen backlight (BLK / LED) |
| `lcd_cs_n` | 31 | screen CS |

The screen also needs power: VCC to 3.3 V and GND to ground. The screen pins are the ones
`lnf-2026-core` uses with the same screen. If your screen is wired to other pins, change the
`IO_LOC` lines; the port names stay the same.

## 3. Build

```sh
make firmware        # C -> firmware/firmware.hex
make sim             # must pass before you go to the board
make bitstream       # about 3-4 minutes
```

`make bitstream` runs `scripts/build_oss.sh`: Yosys synthesis, nextpnr place and route for
`GW2AR-LV18QN88C8/I7`, and `gowin_pack`. Check the end of the output:

```
Info: Max frequency for clock 'u_core.clk': 87.51 MHz (PASS at 27.00 MHz)
Info:                 LUT4:    6975/  20736    33%
Info:                  DFF:    1841/  15552    11%
Info:                BSRAM:       8/     46    17%
== bitstream
wrote impl/soc_top.fs
```

The MHz number changes between builds (57 to 92 MHz so far). What matters is `PASS at 27.00 MHz`.

The firmware is part of the bitstream (it is the initial content of the block RAM), so after every
firmware change run `make bitstream` again.

## 4. Connect the board

Plug in the board, then:

```sh
openFPGALoader -b tangnano20k --detect   # should list the GW2AR-18
ls /dev/ttyUSB*                           # the BL616 shows up as two ports
```

One port is JTAG, the other is the UART. The UART is usually `/dev/ttyUSB1`; if you see no text in
step 5, use the other one (`PORT=/dev/ttyUSB0`).

## 5. Program and check

The firmware prints its text once, right after the FPGA starts. There is no reset button input, so
start the checker first and program the board while it waits.

Terminal 1, waits up to 30 seconds for the text:

```sh
make check                       # or: make check PORT=/dev/ttyUSB0 TIMEOUT=60
```

Terminal 2, within those 30 seconds:

```sh
make program
```

Terminal 1 prints the received text and the result:

```
BOOT OK
CNT 0
...
CNT 7
DONE

PASS
```

`make check` exits with status 0 on PASS and 1 on FAIL, so it can be used in scripts.

## 6. Check the screen and the LEDs

`make check` only reads the UART; check the rest by eye.

**Screen.** About half a second after programming (the screen's reset and wake-up delays), the
backlight comes on and the screen shows:

![Expected screen](images/screen_sim.png)

`BOOT OK` and `DONE` in green, `CNT` in white with the digit counting from 0 to 7. The counting
takes only a few milliseconds, so you will see the final `CNT 7`. This picture is what the
simulation decoded from the SPI pins; it is checked pixel for pixel in `make sim`.

**LEDs.** The last counter value is 7 (binary 111). LEDs 0 and 1 show bits 1:0 and are active low,
so after the run both are **on**.

## SRAM or flash

| | Command | Survives power-off | Use for |
|---|---|---|---|
| SRAM | `make program` | no | development, the PASS check |
| flash | `make flash` | yes | keeping the design on the board |

After `make flash` the design starts at every power-up, but the text is printed before the serial
port can be opened, so use `make program` for the UART check.

## Loading programs over the UART

With the bootloader, a new program does not need a new bitstream. Write the bitstream to flash once:

```sh
make bitstream
make flash
```

Then, for every program (the board stays connected; the same serial port as `make check`):

```sh
make load                  # firmware/hello.bin: prints HELLO FROM RAM, then blinks the LEDs
make load PROG=firmware    # the main program, firmware/firmware.bin
make load-check            # the main program, and compare its output like make check (PASS)
```

`make load` prints, for example:

```
sent 129 bytes from firmware/hello.bin (0.01 s)
loaded, the program says:
HELLO FROM RAM
```

The loaded program is lost at power-off; the flash then starts the program that is in the
bitstream again. To use another port: `make load PORT=/dev/ttyUSB0`.

## Gowin IDE instead of the open-source tools

```sh
cp firmware/firmware.hex boot/boot.hex .
gw_sh scripts/build_gowin.tcl
```

Then load the generated `.fs` file with the Gowin Programmer. This flow is not tested; check the
device name in `scripts/build_gowin.tcl` for your IDE version, and that the IDE finds
`firmware.hex` and `boot.hex` (the `$readmemh` paths are relative to the project directory).

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `Permission denied` on `/dev/ttyUSB*` | user not in `dialout` | step 1, then log out and in |
| `openFPGALoader` finds no board | udev rules, or a power-only cable | step 1, try another cable |
| `make check` prints FAIL with empty text | wrong port, or the board was programmed before `make check` started | other `PORT`, start `make check` first |
| garbled characters | baud rate mismatch | `DIV` must be 234 in `rtl/soc_top.sv` and `sim/test_soc.py` (115200 baud at 27 MHz) |
| LEDs show the inverse pattern | LED polarity | change `assign led_n = ~led_q[1:0];` in `rtl/soc_top.sv` |
| screen stays dark | backlight not connected, or wrong pin | check VCC, GND and the BLK / LED wire (pin 30) |
| backlight on, picture white or noise | SPI or RS / RES / CS wiring | compare the wiring with step 2; check that the UART says `DONE` (then the firmware ran) |
| picture rotated or mirrored | the panel's orientation | change `LCD_MADCTL` in `firmware/lcd.c` (for example `0xC0` turns it 180 degrees) |
| picture shifted by 1-2 pixels, garbage at an edge | some panels have an address offset | add the offset to `x0`, `x1`, `y0`, `y1` in `window()` in `firmware/lcd.c` |
| board not found, or UART garbled at 4x the baud rate | old BL616 debugger firmware (Sipeed FAQ) | connect without a USB hub, try another cable, update the debugger firmware ([Sipeed guide](https://wiki.sipeed.com/hardware/en/tang/common-doc/update_debugger.html)) |
| `make bitstream` fails in nextpnr | see `impl/pnr.log` | the last lines name the problem (often a pin name that does not match the .cst) |
| works in simulation, not on the board | old bitstream | run `make bitstream` again after every firmware or RTL change |
| `make load`: no LOAD from the board | a bitstream without the bootloader, wrong port, or another program reading the port (`load.py` already tries 3 times) | `make bitstream` and `make flash`, check `PORT`, close other serial programs, run `make load` again |
| `make load`: the board answered ERR | bytes lost or changed on the way | run it again; if it repeats, try another USB cable or port |
