/* A small program to start from, meant to be loaded over the UART:
 *     make load PROG=hello
 * Prints a line, then blinks the two LEDs. */
#include <stdint.h>

#include "soc.h"

static void uart_puts(const char *s) {
    while (*s) {
        while (UART_STATUS & 1u) { }   /* wait while the UART is busy */
        UART_TX = (uint8_t)*s++;
    }
}

int main(void) {
    uart_puts("HELLO FROM RAM\r\n");
    for (;;) {
        GPIO_OUT ^= 3;
        delay_ms(500);
    }
}
