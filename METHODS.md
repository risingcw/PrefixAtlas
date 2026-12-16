# Experiment protocol

## Research question

When does automatic prefix caching change the lowest-cost GPU for a Qwen3 service with p95 time to first nonempty streamed text at or below 1,000 ms? The primary endpoint is the hourly break-even price for a 5090 at each measured 4090 rate. The secondary endpoint is the change in the latency-qualified choice when caching is enabled.

The null outcome is useful. If the chosen GPU stays the same, the price threshold still tells a renter when to reconsider.

## Workload

| Dimension | Pilot | Full design, including pilot |
| --- | --- | --- |
| GPU | RTX 4090 and 5090 | Same |
| Checkpoints | Qwen3 8B and 14B AWQ | Same pinned revisions |
| Prompt length | 1,024 / 4,096 / 8,192 | Same |
| Shared fraction | 0 / 50 / 75% | 0 / 25 / 50 / 75 / 87.5% |
| Concurrent clients | 1 / 8 | 1 / 4 / 8 / 16 |
| Cache | Off / on | Off / on |
| Available host slots per GPU type | 2 | 4 |
| Repeat seeds | 1 | 1 / 2 / 3 |
| Decode | 64 tokens, greedy, EOS ignored | Same |

A cell is one configuration on one host and seed in one cache mode. A batch covers one GPU, host, model and seed in both modes. Choose different physical nodes where possible and keep a private slot-to-node mapping. A slot matches the testing round across GPU types. It does not imply identical hardware. Alternate the first GPU tested across rounds.

Each cell uses one common prefix. A SHAKE-256 stream generates fixed-length token IDs. The first suffix token is unique within the cell. The suffix starts on a 16-token block boundary. The cold control shares zero complete blocks. The same bytes and request indices go to both arms. The digest covers the ordered JSON bodies including sampling fields. Timing and scheduling may differ.

Random token IDs isolate prefill and cache behavior. They cannot measure answer quality or represent a production traffic mix. Every fixed-concurrency worker requests new work immediately after a response. This closed-loop test does not model a fixed arrival rate.

## Optional classroom experiment

The primary design holds the number of documents fixed. The [classroom profile](RUNBOOK.md#classroom-replay) holds the shared portion at 75% and varies the number of distinct readings instead. Each reading has an independent deterministic prefix. The generator assigns requests round-robin and preserves suffixes across all five partitions. Model hashes, repeat seeds and document counts must agree within a cross-GPU pair.

The [offline audit](native/README.md) considers the first 16 rows at once. The serving experiment schedules 512 rows through a pool of 16 workers. A later wave can reuse earlier readings, even in the 16-document condition. Report cache counters, throughput and latency separately from the analytical storage estimate. Optional classroom runs do not count toward the primary matrix.

## Analytical memory baseline

The [8B configuration](https://huggingface.co/Qwen/Qwen3-8B-AWQ/blob/main/config.json) has 36 layers and the [14B configuration](https://huggingface.co/Qwen/Qwen3-14B-AWQ/blob/main/config.json) has 40. Both use eight KV heads of width 128. At two bytes per element, each token occupies 144 KiB or 160 KiB of raw KV data, respectively.

For a prompt of length `L`, concurrency `C` and `S` shared tokens rounded down to whole blocks, an ideal cache stores `C × L − (C − 1) × S` positions. Multiply by `2 × layers × 8 × 128 × 2` bytes per position. For 14B with 16 requests and a 6,144-token prefix, this is 38,912 positions × 160 KiB, or 5.9375 GiB.

This is a storage model at the prompt boundary. It excludes generated tokens, weights, graph buffers, fragmentation and scheduler decisions. The engine can reserve the same physical pool in both modes. A lower analytical footprint need not lower the memory usage shown by `nvidia-smi`.

## Measurement

- Each mode starts a new vLLM process. Set FP16, block size 16, maximum sequence length 8,448, up to 16 sequences and a GPU memory fraction of 0.90. The [vLLM switches](https://docs.vllm.ai/en/v0.16.0/cli/serve/) explicitly enable or disable automatic prefix caching.
- Shuffle the cases with the repeat seed. Use the same order within a pair. A separate warmup request precedes each measured cell and uses a different prefix. The first request for the measured prefix is included.
- Send up to 512 requests per cell. End early on completion. Stop the measurement window after 900 seconds. An incomplete cell halts the batch. Initialization, warmup and teardown are tracked separately from that window.
- Time to first text starts before the HTTP request and ends at the first nonempty text delta. Buffering can make this later than the first generated token. The p95 is the nearest rank, `ceil(0.95 × n)`. End-to-end latency includes streaming and response completion.
- Output throughput equals validated completion tokens divided by elapsed wall time across all workers. Window cost is the entered hourly rate times elapsed seconds divided by 3,600. Compute cost per million output tokens is `hourly × 1,000,000 / (3,600 × output tokens per second)`.
- For matched runs, the 5090 break-even price is `4090 hourly rate × 5090 output throughput / 4090 output throughput`. Only cards meeting the p95 limit qualify. The output can also be `tie` or `neither`.
- For each configuration, publish individual paired values and the median within each host slot over three repeats. Show the median and range of those four host medians. Treat a change in preferred GPU as consistent only if at least three slots agree on both choices. Label other changes mixed. These summaries are a reporting protocol for the eventual study. The CLI emits individual comparisons.

## Validity and limitations

Require an SSE terminator, nonempty output and exact server-reported input and output counts. A missing cache counter remains unknown. Never substitute the requested prefix length for measured hits. Report the count and cause of invalid cells separately, including startup failures and memory errors. The comparison checks matched metadata, digest and completeness. Private server logs may help diagnose failures.

If a batch cannot complete, preserve its partial artifacts and use a fresh output directory for any rerun. Count all retries against the cap. If a pilot configuration consistently fails, publish that boundary, revise the design and recalculate the cost before expanding. Do not silently substitute different settings.

The entered rate must cover the whole single-GPU rental. Record actual start and end charges from the provider separately, including setup, downtime and failed attempts. A window cost alone cannot reconstruct an invoice. External cloud comparisons have different host CPUs, memory, GPU architecture and software environments. Keep them separate from the matched RTX tables.

## Compute plan

These are proposed spending ceilings based on assumed rates. Check [current offers](https://lium.io/pricing) before starting. At a higher price, wait or shrink the study.

| Stage | Cells per GPU type | Window hours per type | Setup and retry allowance per type | Total GPU hours | Maximum cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pilot only | 144 | 36 | 4 | 80 | $44 |
| Full study including pilot | 2,880 | 720 | 80 | 1,600 | $880 |

For each GPU type, `2 models × 3 lengths × 5 fractions × 4 concurrency settings × 2 cache modes × 4 hosts × 3 seeds = 2,880` cells. The cap is 800 hours on a 4090 at $0.40/h and 800 hours on a 5090 at $0.70/h. The pilot counts toward these totals. Setup includes smoke tests. Use `python3 prefixatlas.py plan` to check the arithmetic.

**Stop and reassess after the pilot.** Multiply the observed cell durations in each workload group by remaining counts and add observed setup costs. Reduce the request if less compute is justified. Publish partial results if the allocation or availability is lower. The CLI checks the supplied rate and cell timeouts. The operator must track the cumulative invoice and rental expiry.

| Proposed period after funding | Public checkpoint |
| --- | --- |
| Days 1–10 | Validate model loading and replay on two hosts per card. Publish pilot and revise costs. |
| Days 11–55 | Extend to remaining cases, host slots and seeds within the updated ceiling. Publish weekly CSV files. |
| Days 56–75 | Check outliers, publish cost thresholds and archive anonymized traces with exact revisions. |

The full ceiling would require parallel single-GPU rentals. Prioritize the pilot and reduce scope if the awarded expiry or concurrency limits are tighter. No provider allocation is assumed.
