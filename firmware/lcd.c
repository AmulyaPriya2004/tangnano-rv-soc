#include "lcd.h"
#include "font.h"
#include "soc.h"

/* ST7735S commands */
#define SWRESET  0x01
#define SLPOUT   0x11
#define DISPON   0x29
#define CASET    0x2A
#define RASET    0x2B
#define RAMWR    0x2C
#define MADCTL   0x36
#define COLMOD   0x3A

#define LCD_MADCTL  0x00   /* power-on orientation; change to rotate or mirror */

static uint32_t ctrl;      /* last value written to LCD_CTRL */

static void set_ctrl(uint32_t value) {
    while (LCD_STATUS & 1u) { }      /* never change RS or CS during a byte */
    ctrl = value;
    LCD_CTRL = value;
}

static inline __attribute__((always_inline)) void spi_send(uint8_t b) {
    while (LCD_STATUS & 1u) { }
    LCD_DATA = b;
}

static void cmd(uint8_t c) {
    if (ctrl & LCD_DATA_MODE) set_ctrl(ctrl & ~LCD_DATA_MODE);
    spi_send(c);
}

static void data(uint8_t d) {
    if (!(ctrl & LCD_DATA_MODE)) set_ctrl(ctrl | LCD_DATA_MODE);
    spi_send(d);
}

/* Pixel data after window(): RS is already high, so only feed the SPI. */
static inline __attribute__((always_inline)) void pixel(uint16_t color) {
    spi_send((uint8_t)(color >> 8));
    spi_send((uint8_t)color);
}

static void window(int x0, int y0, int x1, int y1) {
    cmd(CASET);
    data(0); data((uint8_t)x0); data(0); data((uint8_t)x1);
    cmd(RASET);
    data(0); data((uint8_t)y0); data(0); data((uint8_t)y1);
    cmd(RAMWR);
    set_ctrl(ctrl | LCD_DATA_MODE);  /* pixel data follows */
}

void lcd_init(void) {
    set_ctrl(LCD_RESET);             /* hardware reset pulse */
    delay_ms(10);
    set_ctrl(0);
    delay_ms(120);                   /* reset to first command: 120 ms */

    set_ctrl(LCD_SELECT);
    cmd(SWRESET);
    delay_ms(150);                   /* SWRESET to SLPOUT: at least 120 ms */
    cmd(SLPOUT);
    delay_ms(120);                   /* wake up from sleep: 120 ms */
    cmd(COLMOD); data(0x05);         /* 16 bits per pixel (RGB565) */
    cmd(MADCTL); data(LCD_MADCTL);
    cmd(DISPON);
}

void lcd_backlight(int on) {
    set_ctrl(on ? (ctrl | LCD_BACKLIGHT) : (ctrl & ~LCD_BACKLIGHT));
}

void lcd_fill(uint16_t color) {
    window(0, 0, LCD_WIDTH - 1, LCD_HEIGHT - 1);
    for (int i = 0; i < LCD_WIDTH * LCD_HEIGHT; i++)
        pixel(color);
}

static void draw_char(int x, int y, char c, uint16_t fg, uint16_t bg) {
    const uint8_t *g = font_glyph(c);
    window(x, y, x + 11, y + 15);
    for (int row = 0; row < 16; row++) {
        int gr = row >> 1;               /* 2x: each font pixel is 2 x 2 */
        for (int col = 0; col < 12; col++) {
            int gc = col >> 1;
            int on = gc < 5 && gr < 7 && ((g[gc] >> gr) & 1u);
            pixel(on ? fg : bg);
        }
    }
}

void lcd_text(int x, int y, const char *s, uint16_t fg, uint16_t bg) {
    for (; *s; s++, x += 12)
        draw_char(x, y, *s, fg, bg);
}
