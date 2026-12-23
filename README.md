<p align="center">
  <img src="assets/brand/prefixatlas.png" width="136" alt="PrefixAtlas logo">
</p>
<h1 align="center">PrefixAtlas</h1>
<p align="center"><strong>Shared context for affordable AI inference</strong></p>
<p align="center">
  <a href="https://github.com/risingcw/PrefixAtlas/actions/workflows/cpu-checks.yml"><img alt="CPU verification" src="https://github.com/risingcw/PrefixAtlas/actions/workflows/cpu-checks.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-106d69"></a>
  <a href="native/README.md"><img alt="C11 and C++17" src="https://img.shields.io/badge/native-C11%20%2F%20C%2B%2B17-354977"></a>
  <a href="docs/README.zh-CN.md"><img alt="简体中文" src="https://img.shields.io/badge/docs-简体中文-5345a4"></a>
</p>
<p align="center">
  <a href="#quickstart"><b>Quickstart</b></a> ·
  <a href="web/README.md"><b>Offline lab</b></a> ·
  <a href="RUNBOOK.md"><b>GPU guide</b></a> ·
  <a href="BENCHMARKS.md"><b>Benchmarks</b></a> ·
  <a href="METHODS.md"><b>Methods</b></a> ·
  <a href="CONTRIBUTING.md"><b>Contribute</b></a> ·
  <a href="docs/README.zh-CN.md"><b>简体中文</b></a>
</p>

**Should a school rent a 4090 or a 5090 for an AI tutor?** The answer depends on the price, how long readers can wait and how much of the same book they read. PrefixAtlas connects three questions that often get tested separately.

| Question | Start here |
| --- | --- |
| How much prompt memory could identical passages save? | [Count shared blocks](#sixteen-readers-one-textbook) |
| How much reuse survives when the cache fills up? | [Replay a bounded cache](#what-eviction-changes) |
| Which GPU meets a latency target at a lower cost? | [Compare paired runs](#from-blocks-to-a-rental-decision) |

[![Interactive cache lab with 16 readers and four document groups](assets/cache-lab.png)](web/README.md)

## Sponsored GPU measurement request

We are applying to [Lium](https://lium.io/) for **300 RTX 5090 GPU-hours**
of GPU serving measurement. The request is structured as:

| Part | Hours | What it covers |
| --- | ---: | --- |
| Measurement | **270** | **1,080 vLLM cells** = 3 prompt lengths x 5 shared fractions (0/25/50/75/87.5%) x 4 concurrency levels (1/4/8/16) x 2 cache modes (prefix caching off/on) x 3 host slots x 3 repeat seeds x 1 primary model (Qwen3-8B-AWQ); each cell capped at 512 requests or 15 minutes |
| Setup / warmup / retry | **30** | Pod setup, model download, warmup, teardown and failed-cell retries |
| **Total** | **300** | **$210 ceiling** at our $0.70/h rate cap, scheduled inside the 90-day credit window |

Every cell measures **TTFT (p50/p95), TPOT, throughput (output tok/s,
req/s), prefix-cache hit rate, and eviction behavior**, and the **raw
per-request timings are published openly** with workload digests, pinned
model revisions and server flags — including negative results.

Status today: **34 tests pass**; every published CPU number is real and
reproducible with one command (`python3 benchmark.py --mode all`, raw
data in `results/`); **no GPU serving number is claimed yet** — the GPU
harness is validated in a deterministic dry-run/mock mode whose timings
are placeholders, never quoted as measurements. Closing that gap is
exactly what the sponsored hours are for. Full evidence, success
criteria and sponsor-credit commitment: **[BENCHMARKS.md](BENCHMARKS.md)**.


**Paired GPU benchmark (2026-12-23):** the same job (YOLO26m, COCO8,
50 epochs) already ran end to end on two rented GPUs — **RTX 5090:
43 s, $0.02 billed** vs **H100 SXM: 1 m 2 s, $0.07 billed**, identical
mAP50 0.832. The consumer card was 1.44x faster and 3.5x cheaper on
this small overhead-bound job — the rental-economics question this
project asks, measured on real paired hardware. It proves GPU
allocation/metering and paired comparison, not vLLM serving; details
in [results/gpu-smoke-2026-12-23.md](results/gpu-smoke-2026-12-23.md).

## Quickstart

**In a browser** · [Download the source ZIP](https://github.com/risingcw/PrefixAtlas/archive/refs/heads/main.zip), extract it and open `web/index.html`. Try changing the number of documents from four to eight. Then double the cache capacity. Switch to **GPU pricing** to test an hourly quote against a latency limit.

**In a terminal** · Reproduce the published classroom data and try the cost calculation with Python 3.11 or 3.12. The commands below use the standard library. They make no cloud reservations.

```bash
git clone https://github.com/risingcw/PrefixAtlas.git
cd PrefixAtlas
python3 benchmark.py --mode all   # regenerates every published CPU number into results/
python3 reuse.py --check
python3 prefixatlas.py parity 0.40 100 175
python3 analysis/summarize.py examples/synthetic-cross.csv
```

`benchmark.py` writes timestamped raw JSON + Markdown summary under
`results/` with environment provenance. CPU analytical/simulation
results are labelled as such; the GPU dry-run is a deterministic mock
of the vLLM harness and its timings are placeholders, never quoted as
measurements.

> **What is verified?** The CPU suite checks the block counts, cache simulation, pricing logic and reporting code. The CUDA verifier compiled for Ampere, Ada and Blackwell. GPU execution and live rental comparisons are pending. The lab's price examples are illustrative.

## Cloud deployment targets

<table>
<tr>
<td align="center" width="280"><a href="https://aws.amazon.com/ec2/instance-types/g6e/"><img src="assets/providers/aws.svg" height="64" alt="AWS"></a><br><b>Amazon Web Services</b><br>EC2 G6e · L40S</td>
<td align="center" width="280"><a href="https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nca100v4-series"><img src="assets/providers/azure.svg" height="52" alt="Azure"></a><br><b>Microsoft Azure</b><br>NC A100 v4 · A100</td>
<td align="center" width="280"><a href="https://docs.cloud.google.com/compute/docs/accelerator-optimized-machines"><img src="assets/providers/google-cloud.svg" height="52" alt="Google Cloud"></a><br><b>Google Cloud</b><br>Compute Engine A2 · A100</td>
</tr>
</table>

**[Lium](https://lium.io/)** is the proposed platform for the primary RTX 4090 and RTX 5090 study. The three cloud profiles above support replication on existing VMs. Their launch commands have been tested in preview mode. Logos identify deployment targets only. No sponsorship or endorsement is claimed.

## Sixteen readers, one textbook

Imagine a class working through an open textbook. Each of 16 prompts starts with a 6,144-token reading and ends with 2,048 tokens unique to one reader. Keep the class size and prompt length fixed. Change only how many different readings are in use.

![Ideal prompt KV storage for one, two, four, eight and sixteen readings on Qwen3-14B](assets/classroom.svg)

**Four reading groups require 8.75 GiB of ideal prompt KV storage.** Sixteen independent readings require 20 GiB. Both cases contain 131,072 input tokens. The difference comes from sharing identical prefixes, one complete cache block at a time.

| Documents | Readers per document | Distinct blocks | Qwen3 8B | Qwen3 14B |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 16 | 2,432 | 5.34 GiB | 5.94 GiB |
| 2 | 8 | 2,816 | 6.19 GiB | 6.88 GiB |
| 4 | 4 | 3,584 | 7.88 GiB | 8.75 GiB |
| 8 | 2 | 5,120 | 11.25 GiB | 12.50 GiB |
| 16 | 1 | 8,192 | 18.00 GiB | 20.00 GiB |

[Inspect the CSV](data/classroom.csv) · [Rebuild the chart](draw_snapshot.py) · [See the block-count proof](native/README.md)

The block counts come from synthetic token sequences. GiB values are analytical estimates for FP16 key/value data at the prompt boundary. Model weights, generated tokens, workspace, eviction and allocator reserves affect real memory use. A server can reserve the same VRAM pool in every case.

## What eviction changes

A repeated passage helps only if its blocks are still in memory. The [Go simulator](tools/cachetrace/README.md) reads a sequence of 16 prompts in round-robin order and evicts the least recently used block when the cache is full.

| Reading groups | Potential saving in the snapshot | Simulated hits at 2,048 blocks | Simulated hits at 4,096 blocks |
| ---: | ---: | ---: | ---: |
| 4 | 56.25% | 56.25% | 56.25% |
| 8 | 37.50% | 0% | 37.50% |

Each request touches 512 blocks. With eight groups, 4,095 other distinct blocks are touched before the same document block appears again. At 2,048 slots the reader has to start over. At 4,096 slots the block survives.

```bash
(cd tools/cachetrace && go run . -blocks 2048)
(cd tools/cachetrace && go run . -blocks 4096)
```

This serial, cold-start model has no pinned requests or decode tokens. The [saved trace](data/cachetrace.csv) and [interactive calculator](web/README.md) give a simple hypothesis to test under real scheduling.

## Code and reproducibility

| Area | Implementation | Local check |
| --- | --- | --- |
| Workload and model serving | [Python](measure.py) · deterministic prompts and streaming measurements | `make check` |
| Independent block audit | [C](native/prefix.c) and [C++](native/audit.cpp) · sorted prefix comparison | `make audit` |
| Parallel verification | [CUDA](native/neighbors.cu) · compare GPU results with the C reference | `make check-cuda` |
| Bounded cache | [Go](tools/cachetrace/main.go) · exact LRU trace | `make check-go` |
| Offline lab | [HTML](web/index.html), [CSS](web/style.css) and [JavaScript](web/model.js) · memory and cost calculators | `make check-web` |
| Experiment summaries | [SQLite](analysis/choices.sql) · paired transitions by host and workload | [Run an example](analysis/README.md) |
| Existing cloud VMs | [Bash](cloud.sh) · Docker launch previews | [Cloud guide](RUNBOOK.md#aws-azure-and-google-cloud) |

Run `make verify` with [the CPU prerequisites](CONTRIBUTING.md) to check all non-GPU calculations, including the published CSVs and chart.

## Why this matters

An institution with a small computing budget needs to know how many simultaneous questions it can serve before students start waiting. An hourly GPU price alone cannot answer that. Neither can a peak tokens-per-second number measured on unrelated prompts.

- **Open education.** Model a class sharing a reading, then split it into smaller groups. Find the point where the response-time target fails.
- **Public archives.** Test how reuse changes when readers move from a common catalogue to many source documents. Publish the cases where caching makes little difference.
- **Small research teams.** Estimate the price at which moving to a higher-memory card makes economic sense. Give teams a way to recompute that choice when rental prices change.

Our long-term goal is a public resource for planning affordable inference. A reader should be able to check the input distribution, reproduce the calculation and see where the evidence ends. The classroom example uses no student data. It makes no claim about learning outcomes.

## Build and test locally

With Python 3.11 or 3.12, run the following from the repository root. These commands need no cloud account, GPU or third-party Python package.

```bash
python3 reuse.py --check
python3 prefixatlas.py plan
python3 prefixatlas.py kv > /tmp/atlas-kv.csv
diff -u kv-estimates.csv /tmp/atlas-kv.csv
```

To compare the Python and native implementations on Linux, install a C11 compiler, a C++17 compiler and Make.

```bash
make audit
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
make check
```

A CUDA 12.8+ toolkit with support for the target architectures is needed for the optional device build. The second command below also needs a compatible NVIDIA GPU and driver.

```bash
make cuda
make check-cuda
```

The native auditor operates on a fixed snapshot. The serving harness measures a live request stream. The CUDA verifier is a separate correctness check and does not modify vLLM.

## From blocks to a rental decision

Suppose a 4090 rents for $0.40/h and a 5090 for $0.70/h. The 5090 must produce **1.75 times** as many output tokens per second to match the cost per token. If only one card can deliver the first text within the p95 limit, only that card qualifies.

```bash
python3 prefixatlas.py parity 0.40 100 175
# Break-even USD/h: 0.7000
```

These are illustrative inputs. Use `python3 prefixatlas.py nodes` for one read-only query to the [Lium public feed](https://docs.lium.io/developers/public-nodes-feed). It filters for available Secure nodes, standard VRAM, a one-GPU minimum and a rate within the study ceiling.

| Question | Measurement |
| --- | --- |
| Will readers wait? | p95 time to the first nonempty text delta, with a 1,000 ms eligibility target |
| How much work gets done? | Validated output tokens per second across all clients |
| What costs less? | USD per million output tokens and the break-even 5090 price |
| Can the result be checked? | Per-request timing, optional cached-token counters, model revision, server flags and a SHA-256 workload digest |

The runner launches a fresh, loopback-only vLLM process for each cache mode and alternates arm order across hosts and repeats. A failure, mismatched prompt digest or incomplete batch prevents a ranking. The comparison can return a tie or reject both cards.

### Replay four reading groups

First follow the [GPU setup guide](RUNBOOK.md#prepare-a-linux-gpu-host) on an existing GPU pod. Set the real hourly charge and pinned model revision. For the 14B example, resolve the revision with `MODEL=14`.

```bash
python prefixatlas.py run --provider lium --profile classroom --documents 4 \
  --model "$MODEL" --revision "$REVISION" --hourly "$HOURLY" \
  --host 1 --repeat 1 --out runs/classroom-d4
python prefixatlas.py report runs/classroom-d4
```

The first 16 requests reproduce the four-group snapshot. The serving experiment continues for up to 512 requests per arm with 16 concurrent clients. Later requests can reuse blocks from earlier waves. A snapshot count cannot predict the observed cache hit rate. [Compare other groups and cloud targets](RUNBOOK.md#classroom-replay).

## Why the study needs GPU time

The equations can count shared blocks. They cannot reveal queueing, kernel behavior, preemption or the latency penalty of exhausting a smaller card’s KV pool. The primary study pairs **[Qwen3-8B-AWQ](https://huggingface.co/Qwen/Qwen3-8B-AWQ)** and **[Qwen3-14B-AWQ](https://huggingface.co/Qwen/Qwen3-14B-AWQ)** on Lium's 24 GB RTX 4090 and 32 GB RTX 5090. Several independent hosts help separate a GPU effect from an unusually fast or slow machine.

| GPU measurement matrix (this request) | Value |
| --- | ---: |
| Prompt lengths | 3 |
| Shared-prefix fractions | 5 (0/25/50/75/87.5%) |
| Concurrency settings | 4 (1/4/8/16) |
| Cache modes | 2 (prefix caching off/on) |
| Host slots | 3 |
| Repeat seeds | 3 |
| Primary model | 1 (Qwen3-8B-AWQ; Qwen3-14B-AWQ is a follow-on extension) |
| Measured cells on RTX 5090 | 1,080 |
| GPU-hours requested (270 measurement + 30 setup/retry) | 300 |
| Ceiling at $0.70/h rate cap | $210 |

A cell ends after 512 requests or 15 minutes, whichever comes first,
so 1,080 cells cap measurement at 270 hours. Every cell records TTFT,
TPOT, throughput, prefix-cache hit rate and eviction behavior, and the
raw per-request timings are published. GPU serving numbers do not
exist yet — measuring them is what the requested hours buy. A matching
RTX 4090 arm for the rental comparison is budgeted separately. The
optional classroom sweep and external cloud replications sit outside
this grid.

[Read the complete protocol](METHODS.md) · [Review the budget arithmetic](design.py) · [Inspect 120 analytical estimates](kv-estimates.csv)

## What we plan to publish

1. **GPU measurement report.** Document model loading, TTFT/TPOT, throughput, prefix-cache hit rates, eviction behavior, failures and actual billed hours across the 1,080-cell matrix.
2. **Rental thresholds.** Publish per-host CSVs, the settings where neither card meets the latency goal, and how frequently the preferred GPU changes across repeats.
3. **Replication package.** Release sanitized timings, workload hashes, model revisions and commands. Include negative results and explain which conclusions depend on synthetic traffic.

We welcome reproductions with matching digests and a short description of the hardware. Keep raw operator logs, addresses, credentials and private text off public issue threads.

## Contribute a result

[Report a reproduction](https://github.com/risingcw/PrefixAtlas/issues/new?template=reproduction.yml) · [Report a bug](https://github.com/risingcw/PrefixAtlas/issues/new?template=bug.yml) · [Development guide](CONTRIBUTING.md) · [Cite the software](CITATION.cff)

Include the Git revision, model hash, anonymous host slot and exact workload digest. A trace showing no benefit from caching is as useful as a speedup. To compare repetitions, pass the output of `prefixatlas.py cross` to the [SQLite summary tool](analysis/README.md).

### Funding and attribution

PrefixAtlas is an independent open-source project by [risingcw](https://github.com/risingcw). We are seeking 300 RTX 5090 GPU-hours from Lium for GPU serving measurement (1,080 vLLM cells; see [BENCHMARKS.md](BENCHMARKS.md)), which summarizes the measurements already reproduced on CPU, the eviction-cliff prediction they make, the GPU metrics to be measured, and the success criteria.

**Sponsor credit.** If [Lium](https://lium.io/) grants GPU hours, Lium will be credited as compute sponsor in this README, in BENCHMARKS.md, in the release notes of every release containing sponsored results, and in the published results archive (with actual sponsored hours consumed stated against the ceiling), plus a public X post announcing the GPU measurement results. Raw per-request timings, workload digests and actual usage will be published openly, including negative results. No sponsorship or endorsement is claimed before a grant is awarded.

The [PrefixAtlas logo](assets/brand/prefixatlas.png) folds repeated pages into a single P. Project code is available under the [MIT license](LICENSE). [Provider icons and attribution](assets/providers/README.md) are documented separately.
