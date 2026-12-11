#include <stdint.h>

#include "lcd.h"
#include "soc.h"

static void uart_putc(char c) {
    while (UART_STATUS & 1u) { }   /* poll before every write */
    UART_TX = (uint32_t)(uint8_t)c;
}

static void uart_puts(const char *s) {
    while (*s) uart_putc(*s++);
}

int main(void) {
    char cnt[] = "CNT 0";

    lcd_init();
    lcd_fill(BLACK);
    lcd_backlight(1);

    uart_puts("BOOT OK\r\n");
    lcd_text(8, 8, "BOOT OK", GREEN, BLACK);

    lcd_text(8, 56, "CNT", WHITE, BLACK);
    for (uint32_t i = 0; i < 8; i++) {
        GPIO_OUT = i;
        cnt[4] = (char)('0' + i);   /* i < 10; avoids / and % (no M extension, no libgcc) */
        uart_puts(cnt);
        uart_puts("\r\n");
        lcd_text(8 + 4 * 12, 56, &cnt[4], WHITE, BLACK);   /* only the digit changes */
    }

    uart_puts("DONE\r\n");
    lcd_text(8, 104, "DONE", GREEN, BLACK);
    for (;;) { }
}
