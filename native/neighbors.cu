// One CTA per adjacent pair. Each lane scans a strided subsequence and
// contributes its first mismatch to a shared minimum, in token units.
#include "prefix.h"
#include <cuda_runtime.h>

namespace {
__global__ void neighbor_lcp(const uint32_t *rows, uint32_t width,
                             uint32_t block, uint32_t *result) {
    __shared__ unsigned int earliest;
    if (threadIdx.x == 0) earliest = width;
    __syncthreads();
    const uint32_t *left = rows + size_t(blockIdx.x) * width;
    const uint32_t *right = left + width;
    for (uint32_t j = threadIdx.x; j < width; j += blockDim.x) {
        if (left[j] != right[j]) {
            atomicMin(&earliest, j);
            break;
        }
    }
    __syncthreads();
    if (threadIdx.x == 0) result[blockIdx.x] = earliest / block;
}

struct Buffer {
    uint32_t *ptr = nullptr;
    Buffer() = default;
    Buffer(const Buffer &) = delete;
    Buffer &operator=(const Buffer &) = delete;
    ~Buffer() { if (ptr) cudaFree(ptr); }
};
}

#define CUDA_TRY(call) do { const cudaError_t e = (call); \
    if (e != cudaSuccess) return cudaGetErrorString(e); } while (false)

extern "C" const char *cuda_neighbors(const uint32_t *sorted, uint32_t rows,
                                      uint32_t width, uint32_t block, uint32_t *out) {
    if (!sorted || !rows || !width || !block || width % block ||
        rows > 65536 || uint64_t(rows) * width > (1u << 24))
        return "invalid dimensions";
    if (rows == 1) return nullptr;
    if (!out) return "missing output buffer";
    const size_t src_size = size_t(rows) * width * sizeof(uint32_t);
    const size_t dst_size = size_t(rows - 1) * sizeof(uint32_t);
    Buffer src, dst;
    CUDA_TRY(cudaMalloc(&src.ptr, src_size));
    CUDA_TRY(cudaMalloc(&dst.ptr, dst_size));
    CUDA_TRY(cudaMemcpy(src.ptr, sorted, src_size, cudaMemcpyHostToDevice));
    neighbor_lcp<<<rows - 1, 128>>>(src.ptr, width, block, dst.ptr);
    CUDA_TRY(cudaGetLastError());
    CUDA_TRY(cudaMemcpy(out, dst.ptr, dst_size, cudaMemcpyDeviceToHost));
    return nullptr;
}
