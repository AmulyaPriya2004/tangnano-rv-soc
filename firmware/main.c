#include <stdint.h>

#define UART_TX      (*(volatile uint32_t *)0x10000000u)
#define UART_STATUS  (*(volatile uint32_t *)0x10000004u)  /* bit 0: busy */
#define GPIO_OUT     (*(volatile uint32_t *)0x20000000u)

static void uart_putc(char c) {
    while (UART_STATUS & 1u) { }   /* poll before every write */
    UART_TX = (uint32_t)(uint8_t)c;
}

static void uart_puts(const char *s) {
    while (*s) uart_putc(*s++);
}

static void uart_digit(uint32_t d) {   /* d < 10; avoids / and % (no M extension, no libgcc) */
    uart_putc((char)('0' + d));
}

int main(void) {
    uart_puts("BOOT OK\r\n");
    for (uint32_t i = 0; i < 8; i++) {
        GPIO_OUT = i;
        uart_puts("CNT ");
        uart_digit(i);
        uart_puts("\r\n");
    }
    uart_puts("DONE\r\n");
    for (;;) { }
}
