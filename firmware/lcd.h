/* Driver for the 160x128 ST7735S screen on the SPI port.
   The screen is used in its power-on orientation: 128 wide, 160 high. */
#ifndef LCD_H
#define LCD_H

#include <stdint.h>

#define LCD_WIDTH   128
#define LCD_HEIGHT  160

/* RGB565 colors. Only colors that look the same with RGB or BGR panels. */
#define BLACK  0x0000u
#define WHITE  0xFFFFu
#define GREEN  0x07E0u

void lcd_init(void);
void lcd_backlight(int on);
void lcd_fill(uint16_t color);
/* Text at 2x size: each character is a 12 x 16 pixel cell. */
void lcd_text(int x, int y, const char *s, uint16_t fg, uint16_t bg);

#endif
