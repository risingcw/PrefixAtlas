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
and Blackwell. The Python test suite passes (28 tests, 3 skipped where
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
to match cost per token. The pilot and full-study budgets are computed
by `python3 prefixatlas.py plan` (pilot ceiling $44 / 80 GPU-hours;
full ceiling $880 / 1,600 GPU-hours).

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

## The request: 800 RTX 5090 GPU-hours

We are applying for **800 sponsored RTX 5090 GPU-hours** — the complete
5090 arm of the full study. The budget arithmetic is computed by
`python3 prefixatlas.py plan` and detailed in
[METHODS.md](METHODS.md#compute-plan):

| Use | GPU-hours |
| --- | ---: |
| Measurement: 2,880 cells (3 prompt lengths × 5 shared fractions × 4 concurrency levels × 2 cache modes × 4 host slots × 3 repeat seeds × 2 models), each capped at 512 requests or 15 minutes | 720 |
| Setup, warmup, teardown, and retries | 80 |
| **Total request** | **800** |

![Breakdown of the 800 sponsored RTX 5090 GPU-hours](assets/benchmark-request-800h.png)

At the study's $0.70/h rate cap this is a $560 ceiling for the 5090
arm; the matching 4090 arm (another 800 hours, $320 ceiling) is
budgeted separately. A smaller first tranche also works: the pilot is
40 RTX 5090 hours within an 80-hour, $44 two-card ceiling, and its
results would be published before any expansion.

### What the sponsor gets

- A public, reproducible answer to a rental question every small AI
  team faces, measured on the sponsor's hardware, with the sponsor
  identified in the README, BENCHMARKS.md, and each funded release.
- Per-host CSVs, raw per-request timings, workload SHA-256 digests,
  pinned model revisions, and server flags for every cell — including
  negative results.
- Actual billed hours published against the ceilings above, and a
  revised estimate before any follow-on request.

Every sponsored run will be identified as such in the README and
release notes.
