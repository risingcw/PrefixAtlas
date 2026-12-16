# Cachetrace

A small Go executable for studying the effect of eviction on the classroom workload. It uses only the standard library and does not need model weights. Run from this directory with Go 1.21 or later.

```bash
go test ./...
go run . -requests 16 -blocks 2048
go run . -requests 16 -blocks 4096
```

One serial request touches 384 shared prefix blocks, then 128 private suffix blocks. Each block contains 16 tokens. The trace alternates between 1, 2, 4, 8 or 16 reading groups in round-robin order. A document block has the same identity each time that reading recurs. A private suffix has a new identity on every request. The LRU list moves hits to its front and evicts the oldest block on a miss at capacity.

**The boundary is exact for this trace.** Between two references to the same document block, a cycle of D readers touches 512 × D − 1 distinct other blocks. The block survives with at least 512 × D slots. For four groups the threshold is 2,048 blocks. For eight groups it doubles to 4,096. At that capacity, the second pass over the eight documents hits 3,072 of 8,192 total accesses.

The simulator serializes requests, starts empty and permits eviction of any block. It omits pinned sequences, decode tokens and vLLM scheduling. The sharp transition is a property of this access pattern. See the [default trace](../../data/cachetrace.csv) and the [independent snapshot calculation](../../native/README.md).
