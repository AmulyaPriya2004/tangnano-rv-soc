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

/* Boot check of the software multiply / divide (muldiv.c) on the core.
 * Expected values computed on the PC. volatile keeps GCC from working the
 * answers out at compile time, so the calls really run. */
static const volatile struct {
    int32_t a, b, mul, div, mod;
    uint32_t udiv, umod;
} math_tests[] = {
    { 1234, 567, 699678, 2, 100, 2u, 100u },
    { -1234, 567, -699678, -2, -100, 7574896u, 30u },
    { 100000, -7, -700000, -14285, 5, 0u, 100000u },
    { -2147483647, 10, 10, -214748364, -7, 214748364u, 9u },
    { 65535, 65537, -1, 0, 65535, 0u, 65535u },
    { 7, -3, -21, -2, 1, 0u, 7u },
    { 305419896, 4096, 1164410880, 74565, 1656, 74565u, 1656u },
};

static int math_ok(void) {
    for (uint32_t i = 0; i < sizeof math_tests / sizeof math_tests[0]; i++) {
        int32_t a = math_tests[i].a, b = math_tests[i].b;
        uint32_t ua = (uint32_t)a, ub = (uint32_t)b;
        if (a * b != math_tests[i].mul || a / b != math_tests[i].div ||
            a % b != math_tests[i].mod || ua / ub != math_tests[i].udiv ||
            ua % ub != math_tests[i].umod)
            return 0;
    }
    return 1;
}

int main(void) {
    char cnt[] = "CNT 0";

    /* stop before BOOT OK if the maths is wrong, so the UART check fails */
    if (!math_ok()) {
        uart_puts("MATH FAIL\r\n");
        for (;;) { }
    }

    lcd_init();
    lcd_fill(BLACK);
    lcd_backlight(1);

    uart_puts("BOOT OK\r\n");
    lcd_text(8, 8, "BOOT OK", GREEN, BLACK);

    lcd_text(8, 56, "CNT", WHITE, BLACK);
    for (uint32_t i = 0; i < 8; i++) {
        GPIO_OUT = i;
        cnt[4] = (char)('0' + i % 10);
        uart_puts(cnt);
        uart_puts("\r\n");
        lcd_text(8 + 4 * 12, 56, &cnt[4], WHITE, BLACK);   /* only the digit changes */
    }

    uart_puts("DONE\r\n");
    lcd_text(8, 104, "DONE", GREEN, BLACK);
    for (;;) { }
}
