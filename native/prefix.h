#ifndef PREFIXATLAS_PREFIX_H
#define PREFIXATLAS_PREFIX_H

#include <stdint.h>
#ifdef __cplusplus
extern "C" {
#endif

/* Count only complete blocks preceding the first differing token. */
uint32_t common_blocks(const uint32_t *a, const uint32_t *b,
                       uint32_t width, uint32_t block);

/* Rows are in lexicographic order. out[i] compares rows i and i+1.
   A null return indicates success, otherwise the caller receives a diagnostic. */
const char *cuda_neighbors(const uint32_t *sorted, uint32_t rows, uint32_t width,
                           uint32_t block, uint32_t *out);
#ifdef __cplusplus
}
#endif
#endif
