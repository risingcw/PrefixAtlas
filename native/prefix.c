#include "prefix.h"
#include <stddef.h>
#include <string.h>

uint32_t common_blocks(const uint32_t *a, const uint32_t *b,
                       uint32_t width, uint32_t block) {
    if (!a || !b || !block) return 0;
    const uint32_t n = width / block;
    for (uint32_t i = 0; i < n; ++i) {
        const size_t offset = (size_t)i * block;
        if (memcmp(a + offset, b + offset, (size_t)block * sizeof(*a)) != 0)
            return i;
    }
    return n;
}
