#ifndef FONT_H
#define FONT_H

#include <stdint.h>

/* 5x7 font: 5 columns per glyph, bit 0 = top row.
   Glyphs: space, 0-9, A-Z. Anything else draws as a space. */
extern const uint8_t font5x7[37][5];

const uint8_t *font_glyph(char c);

#endif
