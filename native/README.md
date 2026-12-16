# Counting distinct causal blocks

The auditor answers one narrow question. If all rows were simultaneously resident and every eligible block could be shared, how many prompt KV blocks would be needed?

## Why adjacent rows suffice

Split each fixed-length sequence into complete blocks. A block can be shared only when all tokens from the beginning through the end of that block match. After lexicographic sorting, rows sharing a given prefix form a contiguous interval. If any earlier row shares that prefix with the current row, the immediately preceding row must also share it.

The first row contributes all its blocks. Each later row contributes its total minus the number of complete blocks in its longest common prefix with the preceding row. Summing these contributions counts each distinct prefix path once. Comparing token blocks in isolation would incorrectly merge equal suffixes following different text.

The C++ driver sorts indices and invokes the C routine for every neighboring pair. In the CUDA build, the host also copies sorted rows into a dense matrix. Each CUDA thread block processes one row pair. Its lanes scan disjoint token positions, use a shared minimum to record the first differing index and convert that index to complete blocks. A disagreement with the C result fails the process. The Python wrapper independently counts trie edges and compares totals.

For `n` rows of width `w` the worst-case sort costs `O(n log n × w)` token comparisons. The adjacent scans cost `O(n × w)`. For short or dissimilar rows the CPU may finish sooner, especially when PCIe transfers dominate. This program checks correctness, with no speedup claim.

## Reproduce

```bash
make all
python3 reuse.py --backend cpu --check
make cuda
python3 reuse.py --backend cuda --check
```

The default CUDA flags include native code for compute capabilities 8.0, 8.9 and 12.0 plus PTX for 8.0. To target one architecture, for example an RTX 4090, use `make -B cuda GPU_FLAGS="-arch=sm_89"`. Select a toolkit compatible with the target and driver.

## Binary interface

The executables read unsigned little-endian 32-bit integers from standard input. The first three values are the row count, row width in tokens and block size in tokens. Exactly `rows × width` row-major token IDs follow. The width must be divisible by the block size. The auditor rejects empty rows, more than 65,536 rows, over 16,777,216 token IDs, truncated input and trailing bytes.

Output is one JSON object with `blocks`, `distinct` and `reused`. A nonzero exit means an input error, a device failure or disagreement. The Python wrapper never replaces a failed GPU result with a CPU result.

## Interpreting the classroom example

A row has 512 blocks. Its document takes 384 and its individual suffix takes 128. For 16 readers and `D` distinct documents the ideal count in this fixture is `16 × 128 + D × 384`. The generators hold suffixes constant as the number of groups varies. The auditors derive counts from the actual token rows without using this formula.

Each document appears at least once in the first 16 rows. Later serving waves can see a different cache state. The snapshot ignores eviction, cross-request isolation, model-specific attention mechanisms and partial blocks.
