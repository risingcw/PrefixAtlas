![PrefixAtlas — When does prefix reuse change which GPU costs less? An analytical estimate of prompt KV storage.](prefixatlas.svg)

# PrefixAtlas

**How many people can use a local AI tutor on a fixed computing budget?** PrefixAtlas studies one part of that question. When readers ask different questions about the same text, an inference server can reuse the computation for the pages they share. We measure when that reuse changes which GPU a school, library or research group should rent.

[Reproduce the example](#run-the-audit) · [Lium GPU runbook](RUNBOOK.md#lium) · [Compute budget](#why-the-study-needs-gpu-time) · [Methods](METHODS.md) · [MIT](LICENSE)

### Cloud deployment targets

<table>
<tr>
<td align="center" width="280"><a href="https://aws.amazon.com/ec2/instance-types/g6e/"><img src="assets/providers/aws.svg" height="64" alt="AWS"></a><br><b>Amazon Web Services</b><br>EC2 G6e · L40S</td>
<td align="center" width="280"><a href="https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nca100v4-series"><img src="assets/providers/azure.svg" height="52" alt="Azure"></a><br><b>Microsoft Azure</b><br>NC A100 v4 · A100</td>
<td align="center" width="280"><a href="https://docs.cloud.google.com/compute/docs/accelerator-optimized-machines"><img src="assets/providers/google-cloud.svg" height="52" alt="Google Cloud"></a><br><b>Google Cloud</b><br>Compute Engine A2 · A100</td>
</tr>
</table>

**[Lium](https://lium.io/)** is the proposed platform for the primary RTX 4090 and RTX 5090 study. The three cloud profiles above support replication on existing VMs. Their launch commands have been tested in preview mode. Logos identify deployment targets only. No sponsorship or endorsement is claimed.

> **Current evidence** — 25 local tests passed. Two independent CPU algorithms agree on all five classroom scenarios. The CUDA verifier compiles for Ampere, Ada and Blackwell. GPU execution, inference speeds and rental savings remain unverified.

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

## Why this matters

An institution with a small computing budget needs to know how many simultaneous questions it can serve before students start waiting. An hourly GPU price alone cannot answer that. Neither can a peak tokens-per-second number measured on unrelated prompts.

- **Open education.** Model a class sharing a reading, then split it into smaller groups. Find the point where the response-time target fails.
- **Public archives.** Test how reuse changes when readers move from a common catalogue to many source documents. Publish the cases where caching makes little difference.
- **Small research teams.** Estimate the price at which moving to a higher-memory card makes economic sense. Give teams a way to recompute that choice when rental prices change.

Our long-term goal is a public resource for planning affordable inference. A reader should be able to check the input distribution, reproduce the calculation and see where the evidence ends. The classroom example uses no student data. It makes no claim about learning outcomes.

## Run the audit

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

### How the implementations cross-check each other

| Component | Responsibility |
| --- | --- |
| [Python workload generator](design.py) | Build deterministic requests, vary document count and preserve the per-reader suffix. |
| [Python reference](reuse.py) | Count distinct paths in a prefix tree. A block inherits the identity of its parent. |
| [C11 reference](native/prefix.c) | Compare complete token blocks and stop at the first difference. |
| [C++17 auditor](native/audit.cpp) | Sort rows lexicographically and count how many new blocks each row contributes. |
| [CUDA verifier](native/neighbors.cu) | Find each adjacent pair’s earliest mismatch in parallel and check every count against C. |
| [Python serving harness](measure.py) | Replay the same request bodies against vLLM, validate streamed usage and compare prices. |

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

| Primary study | Pilot | Full study including pilot |
| --- | ---: | ---: |
| Prompt lengths | 3 | 3 |
| Shared-prefix fractions | 3 | 5 |
| Concurrency settings | 2 | 4 |
| Cache modes | 2 | 2 |
| Host slots per card | 2 | 4 |
| Repeat seeds | 1 | 3 |
| Measured cells across both cards and models | 288 | 5,760 |
| Maximum GPU-hours including setup | 80 | 1,600 |
| Proposed spending ceiling | $44 | $880 |

A cell ends after 512 requests or 15 minutes, whichever comes first. The full ceiling covers 720 measurement hours and 80 setup or retry hours **per GPU type**. The proposed rates cap the 4090 at $0.40/h and the 5090 at $0.70/h. We will publish actual pilot costs and revise the remaining estimate before expanding. The optional classroom sweep and external cloud replications sit outside this primary grid.

[Read the complete protocol](METHODS.md) · [Review the budget arithmetic](design.py) · [Inspect 120 analytical estimates](kv-estimates.csv)

## What we plan to publish

1. **Pilot report.** Document model loading, throughput, latency, failures and actual billed hours on the first two host pairs.
2. **Rental thresholds.** Publish per-host CSVs, the settings where neither card meets the latency goal, and how frequently the preferred GPU changes across repeats.
3. **Replication package.** Release sanitized timings, workload hashes, model revisions and commands. Include negative results and explain which conclusions depend on synthetic traffic.

We welcome reproductions with matching digests and a short description of the hardware. Keep raw operator logs, addresses, credentials and private text off public issue threads.

### Funding and attribution

PrefixAtlas is an independent open-source project by [risingcw](https://github.com/risingcw). We are seeking GPU time for the paired RTX study. If [Lium](https://lium.io/) provides compute, this README, the published tables and each funded release will identify the supported runs and link to Lium.

Project code is available under the [MIT license](LICENSE). [Provider icons and attribution](assets/providers/README.md) are documented separately.
