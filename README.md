![PrefixAtlas — When does prefix reuse change which GPU costs less? Analytical prompt KV estimates for Qwen3-14B.](prefixatlas.svg)

# PrefixAtlas

**Choose a GPU for the traffic you actually serve.** PrefixAtlas compares the RTX 4090 and RTX 5090 on [Lium](https://lium.io/) using the same Qwen3 requests, with and without vLLM automatic prefix caching. It calculates the **highest hourly price worth paying for a 5090** while checking a one-second p95 time-to-first-text target.

[Run on Lium](RUNBOOK.md#lium) · [Experimental design](METHODS.md) · [120 memory estimates](kv-estimates.csv) · [AWS and Azure](RUNBOOK.md#aws-and-azure) · [MIT license](LICENSE)

> **Evidence available today** • The workload generator, cost calculations and streaming client have CPU tests, including a local HTTP replay. The memory estimates are reproducible offline. Hardware measurements and provider comparisons are pending.

## A decision that changes with the workload

Imagine a service where 16 requests each carry an 8,192-token prompt. They may be unrelated, or they may share the same 6,144-token policy manual. Under ideal block sharing, the second workload needs far fewer distinct key/value entries.

| Model | Independent prompt KV | 75% shared prefix | Ideal reduction |
| --- | ---: | ---: | ---: |
| [Qwen3-8B-AWQ](https://huggingface.co/Qwen/Qwen3-8B-AWQ) | 18.00 GiB | 5.34 GiB | 70.31% |
| [Qwen3-14B-AWQ](https://huggingface.co/Qwen/Qwen3-14B-AWQ) | 20.00 GiB | 5.94 GiB | 70.31% |

These estimates cover FP16 prompt KV alone. The scheduler, model weights, cache eviction and kernel overhead determine how much of that potential survives on real hardware. **The experiment asks whether reuse changes the cheaper card at a fixed latency target.**

### A price you can use when renting

Suppose a 4090 costs $0.40/h and a 5090 costs $0.70/h. The 5090 must sustain **1.75×** the output throughput to match cost per token. If only one card meets the latency target, that card is the only eligible choice. Both can fail.

```bash
python3 prefixatlas.py parity 0.40 100 175
# Break-even USD/h: 0.7000
```

These rates and speeds are illustrative. The [public Lium feed](https://docs.lium.io/developers/public-nodes-feed) lets you refresh offers without a key. The shortlist requires an available Secure node, a one-GPU minimum, standard VRAM and a rate within the study cap.

## Reproduce in a minute

Use Python 3.11 or 3.12 in the repository root. The first three commands work offline with the standard library.

```bash
python3 prefixatlas.py plan
python3 prefixatlas.py kv > /tmp/atlas-kv.csv
diff -u kv-estimates.csv /tmp/atlas-kv.csv

python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python prefixatlas.py nodes
```

The final command makes one read-only request to Lium. No command above rents a pod. See the [GPU runbook](RUNBOOK.md) for a small paired run on an existing machine.

## What a run produces

| Command | What you get |
| --- | --- |
| `run` | Per-request timing, token counts, optional cache counters, errors, model revision, driver, server flags and a SHA-256 digest of the workload |
| `report` | Matched cache-off and cache-on throughput, p95 first-text latency and change in cost per million output tokens |
| `cross` | Per-workload 5090 break-even rates and a price decision for each cache setting, including ties and cases where neither GPU qualifies |

The runner starts a fresh loopback-only vLLM process for each cache mode. It reverses arm order across hosts and repeats. Failed or mismatched batches stay out of the comparison. [See the validity rules](METHODS.md#validity-and-limitations).

## Where it runs

| Target | Role | Implementation |
| --- | --- | --- |
| **[Lium](https://lium.io/pricing)** · RTX 4090 24 GB / RTX 5090 32 GB | Primary study | Public node selector, GPU and price checks, paired comparison |
| [AWS EC2 G6e](https://aws.amazon.com/ec2/instance-types/g6e/) · L40S | Optional replication | Docker launcher for an existing single-GPU VM |
| [Azure NC A100 v4](https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nca100v4-series) · A100 | Optional replication | Same request stream and report format on an existing VM |

The AWS and Azure launch profiles have been checked in preview mode. They imply no sponsorship or awarded credits. Only the Lium RTX study is included in the [compute plan](METHODS.md#compute-plan).

## Planned public releases

1. **Pilot** — publish paired traces, incomplete cases, actual billed GPU hours and a revised estimate for the remaining grid.
2. **RTX comparison** — release the matched CSV files and a price table by context length, shared prefix and concurrency. Show all four host pairs.
3. **Replication guide** — publish the model hashes, exact commands, environment versions and limitations alongside the tables. Retain negative results.

**Compute attribution.** This is an independent project by [risingcw](https://github.com/risingcw). Lium is the proposed compute provider. If Lium awards credits, this README, the public results and each funded release will link to [Lium](https://lium.io/) and identify the runs those credits supported.

Contributions are welcome, especially reproductions with anonymized hardware metadata and a matched prompt digest. Please keep private logs, machine identifiers and credentials out of public issues.
