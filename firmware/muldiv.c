/* Software multiply and divide for RV32I.
 *
 * The core has no M extension, so GCC (-march=rv32i) turns a * b, a / b and
 * a % b on variables into calls to these functions. They normally come from
 * libgcc, which this firmware does not link (-nostdlib).
 *
 * Where C leaves the result undefined, they return what the RISC-V M extension
 * would: x / 0 = -1 (0xffffffff unsigned), x % 0 = x, INT_MIN / -1 = INT_MIN,
 * INT_MIN % -1 = 0.
 *
 * Only 32-bit int / long. 64-bit (long long) multiply and divide are not here
 * and fail to link.
 *
 * Do not use *, / or % in this file: GCC would call the functions themselves.
 */
#include <stdint.h>

uint32_t __mulsi3(uint32_t a, uint32_t b);
uint32_t __udivsi3(uint32_t n, uint32_t d);
uint32_t __umodsi3(uint32_t n, uint32_t d);
int32_t  __divsi3(int32_t a, int32_t b);
int32_t  __modsi3(int32_t a, int32_t b);

/* shift and add: one bit of b per step, at most 32 steps */
uint32_t __mulsi3(uint32_t a, uint32_t b)
{
    uint32_t r = 0;

    while (b) {
        if (b & 1)
            r += a;
        a <<= 1;
        b >>= 1;
    }
    return r;
}

/* long division, one quotient bit per step, from the top bit down.
 * r < d before each shift, so r << 1 does not overflow: for d <= 2^31 r has at
 * most 31 bits, and for a larger d nothing is subtracted before the last step,
 * so r is just the top bits of n. */
static uint32_t udivmod(uint32_t n, uint32_t d, uint32_t *rem)
{
    uint32_t q = 0, r = 0;

    if (d == 0) {
        *rem = n;
        return 0xffffffffu;
    }

    for (int i = 31; i >= 0; i--) {
        r = (r << 1) | ((n >> i) & 1);
        if (r >= d) {
            r -= d;
            q |= 1u << i;
        }
    }
    *rem = r;
    return q;
}

uint32_t __udivsi3(uint32_t n, uint32_t d)
{
    uint32_t r;
    return udivmod(n, d, &r);
}

uint32_t __umodsi3(uint32_t n, uint32_t d)
{
    uint32_t r;
    udivmod(n, d, &r);
    return r;
}

/* signed: divide the magnitudes, then fix the signs.
 * The quotient is negative if the signs differ, the remainder has the sign of a. */
int32_t __divsi3(int32_t a, int32_t b)
{
    uint32_t ua = a < 0 ? -(uint32_t)a : (uint32_t)a;
    uint32_t ub = b < 0 ? -(uint32_t)b : (uint32_t)b;
    uint32_t r, q;

    if (b == 0)
        return -1;
    q = udivmod(ua, ub, &r);
    return (int32_t)((a < 0) != (b < 0) ? -q : q);
}

int32_t __modsi3(int32_t a, int32_t b)
{
    uint32_t ua = a < 0 ? -(uint32_t)a : (uint32_t)a;
    uint32_t ub = b < 0 ? -(uint32_t)b : (uint32_t)b;
    uint32_t r;

    udivmod(ua, ub, &r);
    return (int32_t)(a < 0 ? -r : r);
}
