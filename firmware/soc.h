/* Register addresses of the SoC. Must match rtl/soc_top.sv and the memory map in README.md. */
#ifndef SOC_H
#define SOC_H

#include <stdint.h>

#define REG(addr)    (*(volatile uint32_t *)(addr))

#define UART_TX      REG(0x10000000u)   /* write: send low byte */
#define UART_STATUS  REG(0x10000004u)   /* bit 0: busy */
#define GPIO_OUT     REG(0x20000000u)   /* bits 1:0 drive the LEDs */
#define LCD_DATA     REG(0x30000000u)   /* write: send low byte over SPI */
#define LCD_STATUS   REG(0x30000004u)   /* bit 0: SPI busy */
#define LCD_CTRL     REG(0x30000008u)   /* see LCD_SELECT ... below */
#define TIMER_MS     REG(0x40000000u)   /* milliseconds since reset */

#define LCD_SELECT     (1u << 0)        /* CS low */
#define LCD_DATA_MODE  (1u << 1)        /* RS high: data, low: command */
#define LCD_RESET      (1u << 2)        /* hold the screen in reset */
#define LCD_BACKLIGHT  (1u << 3)

static inline void delay_ms(uint32_t ms) {
    uint32_t start = TIMER_MS;
    while (TIMER_MS - start < ms) { }
}

#endif
