// Compute distinct causal KV blocks for a simultaneous snapshot.
// Every prefix occupies one contiguous interval in lexicographic order.
// Thus only the previous row can supply each new row's longest earlier match.
#include "prefix.h"
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <stdexcept>
#include <vector>

static uint32_t read_u32() {
    unsigned char b[4];
    if (!std::cin.read(reinterpret_cast<char *>(b), 4))
        throw std::runtime_error("truncated little-endian input");
    return uint32_t(b[0]) | (uint32_t(b[1]) << 8) | (uint32_t(b[2]) << 16)
           | (uint32_t(b[3]) << 24);
}

int main() try {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    const auto n = read_u32(), width = read_u32(), block = read_u32();
    const uint64_t cells = uint64_t(n) * width;
    if (!n || n > 65536 || !width || !block || width % block || cells > (1u << 24))
        throw std::runtime_error("invalid or oversized dimensions");
    std::vector<uint32_t> ids(cells), order(n);
    std::generate(ids.begin(), ids.end(), read_u32);
    if (std::cin.peek() != std::char_traits<char>::eof())
        throw std::runtime_error("trailing data");
    std::iota(order.begin(), order.end(), 0u);
    const auto row = [&](uint32_t i) { return ids.data() + size_t(i) * width; };
    std::sort(order.begin(), order.end(), [&](uint32_t a, uint32_t b) {
        return std::lexicographical_compare(row(a), row(a) + width, row(b), row(b) + width);
    });
    std::vector<uint32_t> matches(n - 1);
    for (uint32_t i = 1; i < n; ++i)
        matches[i - 1] = common_blocks(row(order[i - 1]), row(order[i]), width, block);

#ifdef ATLAS_CUDA
    std::vector<uint32_t> sorted(cells), device_matches(n - 1);
    for (uint32_t i = 0; i < n; ++i)
        std::copy_n(row(order[i]), width, sorted.data() + size_t(i) * width);
    const char *error = cuda_neighbors(sorted.data(), n, width, block, device_matches.data());
    if (error) throw std::runtime_error(error);
    if (matches != device_matches) throw std::runtime_error("CUDA and C prefix counts differ");
#endif
    const uint64_t shared = std::accumulate(matches.begin(), matches.end(), uint64_t{0});
    std::cout << "{\"blocks\":" << cells / block << ",\"distinct\":" << cells / block - shared
              << ",\"reused\":" << shared << "}\n";
    return 0;
} catch (const std::exception &e) {
    std::cerr << "audit: " << e.what() << '\n';
    return 2;
}
