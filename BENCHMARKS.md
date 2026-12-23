<p align="center">
  <img src="assets/brand/prefixatlas.png" width="96" alt="PrefixAtlas logo">
</p>

# Benchmark status and sponsor evidence

This page collects what PrefixAtlas has already measured, what remains
unmeasured, and the smallest GPU run that would close the gap. It is the
evidence summary for sponsored-compute applications (Lium, Modal for
Builders, and similar programs). The full protocol is in
[METHODS.md](METHODS.md); operating instructions are in
[RUNBOOK.md](RUNBOOK.md).

## What the project tests

When 16 readers share the same textbook passage, an LLM server with
automatic prefix caching can store the shared prompt's KV blocks once
instead of 16 times. PrefixAtlas measures how much memory that saves,
how much of the saving survives cache eviction, and whether the saving
changes which rented GPU (RTX 4090 vs RTX 5090) meets a p95
time-to-first-text target of 1,000 ms at lower cost.

## Measured so far (CPU, reproducible today)

All numbers below were reproduced from a clean clone with the commands
shown. No GPU, cloud account, or third-party package beyond
`requirements.txt` is needed.

**One command regenerates every number on this page** and writes the raw
data with environment provenance (Python version, platform, git commit,
seed, parameters) to `results/`:

```bash
python3 benchmark.py --mode all   # CPU measurements + GPU harness dry-run
```

That produces `results/<timestamp>-cpu.json` (raw data) and
`results/<timestamp>-cpu.md` (summary tables), plus a
`gpu-dry-run` pair that exercises the vLLM harness contract with a
deterministic mock. **CPU results and GPU results are kept strictly
separate:** everything in this section is analytical/simulation output
computed on CPU; mock dry-run timings are placeholders and are never
quoted; real serving throughput and latency are unmeasured until the
sponsored GPU run below runs.

### Analytical block counts and KV footprint

16 requests, 8,192-token prompts, 6,144-token shared reading, 16-token
blocks (`python3 reuse.py --check`):

| Documents | Distinct blocks | Blocks saved | Qwen3-8B KV | Qwen3-14B KV |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 2,432 | 70.31% | 5.34 GiB | 5.94 GiB |
| 2 | 2,816 | 65.63% | 6.19 GiB | 6.88 GiB |
| 4 | 3,584 | 56.25% | 7.88 GiB | 8.75 GiB |
| 8 | 5,120 | 37.50% | 11.25 GiB | 12.50 GiB |
| 16 | 8,192 | 0% | 18.00 GiB | 20.00 GiB |

![Analytical KV footprint by document count](assets/benchmark-kv-footprint.png)

The same counts are produced independently by the Python, C11, and
C++17 implementations, and the CUDA verifier compiles for Ampere, Ada,
and Blackwell. The Python test suite passes (34 tests, 3 skipped where
optional backends are absent): `python3 -m unittest`.

### Eviction cliff (exact LRU simulation)

Replaying the 16 prompts round-robin through a 2,048-block cache
([data/cachetrace.csv](data/cachetrace.csv), Go simulator in
`tools/cachetrace`):

| Documents | Cache hit rate at 2,048 blocks |
| ---: | ---: |
| 1 | 70.31% |
| 2 | 65.63% |
| 4 | 56.25% |
| 8 | 0% |
| 16 | 0% |

![LRU hit rate collapsing between four and eight documents](assets/benchmark-eviction-cliff.png)

The drop from 56.25% to 0% between four and eight documents is the
central prediction to test on real hardware: once the working set
exceeds the cache, reuse collapses instead of degrading gradually.

### Cost break-even arithmetic

`python3 prefixatlas.py parity 0.40 100 175` → a 5090 rented at
$0.70/h must deliver 1.75× the output throughput of a 4090 at $0.40/h
to match cost per token. The grant budget below is computed by
`python3 benchmark.py` (300 RTX 5090 GPU-hours, $210 ceiling at the
$0.70/h rate cap).

## Not yet measured

- Real vLLM serving throughput, p95 time-to-first-text, and cached-token
  counters on physical RTX 4090 / 5090 hosts. The harness
  (`measure.py`, `prefixatlas.py run`) is written and unit-tested
  against a loopback stub, but no GPU cell has run yet.
- Whether the eviction cliff appears at the predicted cache size under
  real scheduling, preemption, and decode traffic.

This is exactly the gap sponsored GPU hours would close. The project
does not need compute to start; it needs compute to validate a
prediction that is already stated numerically above.

## Smallest validating GPU run

One host, one card, under two GPU-hours:

1. Smoke batch (8 requests per cache mode) to verify model load,
   streaming, and cached-token reporting:
   `python prefixatlas.py run --provider lium --profile smoke ...`
   (full command in [RUNBOOK.md](RUNBOOK.md#smoke-test)).
2. One classroom cell pair at 4 and 8 documents, cache off vs on,
   Qwen3-8B-AWQ, 16 concurrent clients. This directly tests the
   predicted 56.25% → 0% hit-rate cliff.
3. Publish the per-request timings, workload SHA-256 digest, model
   revision, server flags, and the filled table below, including a
   negative result if the cliff does not appear.

### Results table (to be filled by the first GPU run)

| Documents | Cache | Hit rate | Output tok/s | p95 TTFT (ms) | USD / 1M tokens |
| ---: | --- | ---: | ---: | ---: | ---: |
| 4 | off | | | | |
| 4 | on | | | | |
| 8 | off | | | | |
| 8 | on | | | | |

## The request: 300 RTX 5090 GPU-hours of GPU measurement

We are applying to Lium for **300 sponsored RTX 5090 GPU-hours** in a
single award, spent entirely on GPU serving measurement under vLLM
(Qwen3-8B-AWQ primary model; Qwen3-14B-AWQ is a follow-on extension
outside this request). Credit is expected to expire 90 days after
issue; the schedule finishes inside that window (smoke and first cells
in week 1, full matrix by day 75). The arithmetic is computed by
`python3 benchmark.py` (`cell_matrix("grant")`), not hand-typed.

| Use | GPU-hours |
| --- | ---: |
| Measurement: 1,080 cells, each capped at 512 requests or 15 minutes | 270 |
| Setup, warmup, teardown, and retries | 30 |
| **Total request** | **300** |

Cell matrix: 3 prompt lengths × 5 shared fractions (0/25/50/75/87.5%)
× 4 concurrency levels (1/4/8/16) × 2 cache modes (prefix caching
off/on) × 3 host slots × 3 repeat seeds × 1 primary model
= **1,080 cells**; 1,080 × 15-minute cap = 270 measurement hours.
At the study's $0.70/h rate cap this is a $210 ceiling. A matching
RTX 4090 arm for the rental comparison is budgeted separately and is
not part of this request.

### GPU metrics measured in every cell

- **TTFT** (time to first token): p50/p95 per cell, from streamed
  responses.
- **TPOT** (time per output token) and end-to-end latency.
- **Throughput**: output tokens/s and completed requests/s at each
  concurrency level.
- **Prefix cache hit rate**: vLLM cached-token counters vs prompt
  tokens, cache off vs on — the direct test of the predicted
  56.25% → 0% eviction cliff.
- **Eviction behavior**: cache occupancy/evictions across the
  shared-fraction sweep, locating where reuse collapses under real
  scheduling and preemption.
- **Raw per-request timings** for every cell, published openly with
  workload SHA-256 digests, pinned model revision, and server flags —
  including negative results.

None of these GPU numbers exist yet: GPU serving is **unmeasured**
today, and the dry-run mock timings in `results/` are placeholders
that must not be quoted. Measuring them is exactly what the 300 hours
buy.

### Success criteria

1. Smoke batch passes on all three host slots: model loads, streaming
   and cached-token counters verified, workload digests match the
   dry-run.
2. At least 90% of the 1,080 cells complete validly (512 validated
   responses or a clean 15-minute cap) with failures itemized.
3. The classroom pair (4 vs 8 documents, cache off/on) is measured and
   published whether or not the predicted 56.25% → 0% cliff appears.
4. Actual billed hours and cost are published against the 300-hour
   ceiling, with per-cell TTFT/TPOT/throughput/hit-rate tables and
   the raw per-request timings.

### What the sponsor gets

- A public, reproducible answer to a rental question every small AI
  team faces, measured on the sponsor's hardware, with the sponsor
  identified in the README, BENCHMARKS.md, and each funded release.
- Per-host CSVs, raw per-request timings, workload SHA-256 digests,
  pinned model revisions, and server flags for every cell — including
  negative results.
- Actual billed hours published against the 300-hour ceiling.

Every sponsored run will be identified as such in the README and
release notes.

## Sponsor credit (public_credit commitment)

If Lium grants GPU hours, PrefixAtlas will publicly credit Lium as the
compute sponsor in all of the following, for every funded run:

- the README funding section and this page, naming Lium and linking to
  https://lium.io/;
- each GitHub release that contains sponsored results, in the release
  notes;
- the published results tables and raw-data archive, which will state
  the actual sponsored hours consumed against the ceiling above;
- a public post (X) announcing the GPU measurement results and
  thanking Lium, once the results are published.

Raw per-request timings, workload digests, model revisions, server
flags, and actual usage will be published openly, including negative
results. No sponsorship or endorsement is claimed before a grant is
actually awarded.

**GPU smoke test (2026-12-23):** a tiny real-GPU job already ran end to end on a rented **RTX 5090 32 GB** — YOLO26n on COCO8, 3 epochs, **15 s, $0.01 billed**, mAP50-95 0.659. It proves GPU allocation/metering, not vLLM serving; details in [results/gpu-smoke-2026-12-23.md](results/gpu-smoke-2026-12-23.md).
