#!/usr/bin/env python3
"""One-command PrefixAtlas benchmark evidence runner.

CPU mode (default) runs the reproducible measurements that need no GPU:
analytical KV footprint, exact LRU eviction simulation, and the cost model.
Every number is computed at run time; nothing is copied from the docs.

GPU dry-run mode exercises the vLLM measurement contract (workload digests,
cell matrix, result-file schema) with a deterministic mock. Mock timings are
labelled ``mock`` everywhere and must never be quoted as measurements. The
real GPU run is ``python prefixatlas.py run ...`` (see RUNBOOK.md).

Outputs land in ``results/`` as a timestamped JSON raw-data file plus a
Markdown summary, both carrying environment provenance (Python version,
platform, git commit, seed, parameters).
"""
import argparse
from collections import OrderedDict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

from design import BLOCK, MAX_SECONDS, MODELS, MODES, RATES, bodies, cases, parity
from reuse import snapshot

ROOT = Path(__file__).resolve().parent
DOCUMENTS = (1, 2, 4, 8, 16)
CAPACITIES = (1024, 2048, 4096, 8192)
PREFIX_BLOCKS = 6144 // BLOCK   # shared reading, classroom profile
PRIVATE_BLOCKS = 2048 // BLOCK  # per-reader suffix

# Lium grant request: one 300 RTX 5090 GPU-hour award.
# 270 measurement hours at the 15-minute per-cell cap = 1,080 cells:
# 3 prompt lengths x 5 shared fractions x 4 concurrency levels
# x 2 cache modes x 3 host slots x 3 repeat seeds x 1 primary model.
# The second model (Qwen3-14B-AWQ) is a follow-on extension, not in
# this request. Remaining 30 hours: setup, warmup, teardown, retries.
GRANT = dict(
    gpu="RTX 5090",
    total_hours=300,
    measurement_hours=270,
    overhead_hours=30,
    prompt_lengths=3,
    shared_fractions=[0, 0.25, 0.5, 0.75, 0.875],
    concurrency=[1, 4, 8, 16],
    cache_modes=2,
    host_slots=3,
    repeat_seeds=3,
    primary_models=1,
    extension_model="Qwen3-14B-AWQ (follow-on extension, not in this request)",
    per_cell_cap=dict(requests=512, seconds=MAX_SECONDS),
)
GRANT["cells"] = (GRANT["prompt_lengths"] * len(GRANT["shared_fractions"])
                  * len(GRANT["concurrency"]) * GRANT["cache_modes"]
                  * GRANT["host_slots"] * GRANT["repeat_seeds"]
                  * GRANT["primary_models"])
assert GRANT["cells"] * MAX_SECONDS == GRANT["measurement_hours"] * 3600
assert GRANT["measurement_hours"] + GRANT["overhead_hours"] == GRANT["total_hours"]


def git_state():
    def run(*args):
        try:
            return subprocess.check_output(["git", *args], cwd=ROOT, text=True,
                                           stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    commit = run("rev-parse", "HEAD")
    dirty = run("status", "--porcelain")
    return dict(commit=commit, dirty=bool(dirty) if dirty is not None else None)


def environment(seed, parameters):
    return dict(
        generated_at=datetime.now(timezone.utc).isoformat(),
        python=sys.version.split()[0],
        platform=platform.platform(),
        machine=platform.machine(),
        git=git_state(),
        seed=seed,
        parameters=parameters,
    )


def lru_simulate(documents, requests=16, capacity=2048):
    """Exact serial LRU replay; mirrors tools/cachetrace/main.go.

    Block identity is (owner, position): a document prefix block is shared
    by its readers, a suffix block belongs to one reader only.
    """
    cache = OrderedDict()
    hits = misses = evictions = 0

    def touch(key):
        nonlocal hits, misses, evictions
        if key in cache:
            hits += 1
            cache.move_to_end(key)
            return
        misses += 1
        if capacity == 0:
            return
        if len(cache) == capacity:
            cache.popitem(last=False)
            evictions += 1
        cache[key] = None

    for i in range(requests):
        for j in range(PREFIX_BLOCKS):
            touch((i % documents, j))
        for j in range(PRIVATE_BLOCKS):
            touch((-1 - i, j))
    total = hits + misses
    return dict(documents=documents, requests=requests, capacity_blocks=capacity,
                hits=hits, misses=misses, evictions=evictions,
                hit_pct=round(100 * hits / total, 4) if total else 0.0)


def timed(fn, repeats=5):
    samples = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = fn()
        samples.append((time.perf_counter() - start) * 1000)
    return result, dict(repeats=repeats, median_ms=round(statistics.median(samples), 3),
                        min_ms=round(min(samples), 3), max_ms=round(max(samples), 3))


def cpu_benchmark(seed=1):
    """Real CPU measurements. Analytical/simulation results, not GPU data."""
    kv_rows, kv_timing = timed(lambda: [snapshot(n, "python", seed) for n in DOCUMENTS])
    lru_rows, lru_timing = timed(
        lambda: [lru_simulate(d, capacity=c) for c in CAPACITIES for d in DOCUMENTS])
    cost = dict(
        parity_example=dict(base_gpu="RTX 4090", base_usd_h=RATES["RTX 4090"],
                            base_tps=100, other_gpu="RTX 5090", other_tps=175,
                            breakeven_usd_h=parity(RATES["RTX 4090"], 100, 175)),
        grant=dict(GRANT),
        request=dict(
            grant_5090_hours=GRANT["total_hours"],
            measurement_hours=GRANT["measurement_hours"],
            overhead_hours=GRANT["overhead_hours"],
            cells=GRANT["cells"],
            rate_cap_usd_h=RATES["RTX 5090"],
            ceiling_usd=round(GRANT["total_hours"] * RATES["RTX 5090"], 2),
        ),
    )
    return dict(
        kind="cpu",
        measured_on="cpu",
        note="Analytical KV model + exact LRU simulation + cost arithmetic, "
             "computed on CPU at run time. No GPU was used; serving "
             "throughput/latency remain unmeasured until the sponsored GPU run.",
        kv_footprint=dict(rows=kv_rows, timing=kv_timing),
        lru_eviction=dict(rows=lru_rows, timing=lru_timing),
        cost_model=cost,
    )


def cell_matrix(profile="grant"):
    """GPU measurement matrix for the 300-hour Lium grant request."""
    if profile != "grant":
        raise ValueError(f"unknown profile: {profile!r}")
    return dict(
        profile="grant",
        gpu=GRANT["gpu"],
        primary_model=MODELS[8],
        extension_model=GRANT["extension_model"],
        prompt_lengths=GRANT["prompt_lengths"],
        shared_fractions=GRANT["shared_fractions"],
        concurrency=GRANT["concurrency"],
        cache_modes=list(MODES),
        host_slots_per_gpu=GRANT["host_slots"],
        repeat_seeds=GRANT["repeat_seeds"],
        cells=GRANT["cells"],
        cells_per_gpu_type=GRANT["cells"],
        per_cell_cap=dict(GRANT["per_cell_cap"]),
        measurement_hours=GRANT["measurement_hours"],
        overhead_hours=GRANT["overhead_hours"],
        total_hours=GRANT["total_hours"],
        metrics=["ttft_ms", "tpot_ms", "output_tokens_per_s",
                 "prefix_cache_hit_rate", "evictions",
                 "raw per-request timings (published)"],
    )


def gpu_dry_run(seed=1, profile="smoke", model=8, count=8):
    """Mock the vLLM cell contract end to end. NOT a measurement.

    Builds the real deterministic workload bodies and digests, then fills
    the measure.py result schema with deterministic placeholder timings so
    downstream reporting can be validated before any GPU is rented.
    """
    suite = cases(profile)
    cells = []
    for mode in MODES:
        for case in suite:
            payloads, digest = bodies(case, seed, count, model)
            rows = []
            for index in range(count):
                # Deterministic placeholder derived from the workload digest.
                jitter = int(hashlib.sha256(f"{digest}/{mode}/{index}".encode())
                             .hexdigest()[:4], 16) % 50
                rows.append(dict(index=index, ttft_ms=100.0 + jitter,
                                 elapsed_ms=1000.0 + jitter, output=64,
                                 cached=case.shared if mode == "on" else 0,
                                 mock=True))
            cells.append(dict(
                schema=1, mock=True, measured_on="mock",
                provider="lium", profile=profile, model=MODELS[model],
                mode=mode, case=case.key, sha256=digest,
                target=count, completed=count, failures=0, unfinished=0,
                valid=True, rows=rows,
                note="MOCK dry-run placeholder timings; not measured on any GPU.",
            ))
    return dict(
        kind="gpu-dry-run",
        measured_on="mock",
        note="Deterministic mock of the vLLM harness contract (digests, cell "
             "schema, reporting shape). Timings are placeholders and must "
             "not be quoted. Real run: python prefixatlas.py run --provider "
             "lium --profile smoke --model 8 --revision <sha> --hourly "
             "<usd/h> --host 1 --repeat 1 --out runs/smoke",
        profile=profile,
        cells=cells,
        matrices=dict(grant=cell_matrix("grant")),
    )


def fmt(value, places=2):
    quantum = Decimal(1).scaleb(-places)
    return str(Decimal(str(value)).quantize(quantum, rounding=ROUND_HALF_UP))


def render_markdown(record):
    env = record["environment"]
    lines = [
        f"# PrefixAtlas benchmark run — {record['kind']}",
        "",
        f"- Generated: {env['generated_at']}",
        f"- Python {env['python']} on {env['platform']}",
        f"- Git commit: {env['git']['commit']} (dirty: {env['git']['dirty']})",
        f"- Seed: {env['seed']}",
        "",
        f"> {record['note']}",
        "",
    ]
    if record["kind"] == "cpu":
        lines += ["## KV footprint (CPU analytical model)", "",
                  "| Documents | Distinct blocks | Blocks saved | Qwen3-8B KV | Qwen3-14B KV |",
                  "| ---: | ---: | ---: | ---: | ---: |"]
        for row in record["kv_footprint"]["rows"]:
            lines.append(f"| {row['documents']} | {row['distinct']:,} | "
                         f"{fmt(row['saved_pct'])}% | {fmt(row['kv_8b_gib'])} GiB | "
                         f"{fmt(row['kv_14b_gib'])} GiB |")
        lines += ["", "## LRU eviction simulation (CPU, exact)", "",
                  "| Capacity (blocks) | " + " | ".join(f"{d} doc" for d in DOCUMENTS) + " |",
                  "| ---: | " + " | ".join("---:" for _ in DOCUMENTS) + " |"]
        by_capacity = {}
        for row in record["lru_eviction"]["rows"]:
            by_capacity.setdefault(row["capacity_blocks"], {})[row["documents"]] = row["hit_pct"]
        for capacity in CAPACITIES:
            lines.append(f"| {capacity:,} | " + " | ".join(
                f"{fmt(by_capacity[capacity][d])}%" for d in DOCUMENTS) + " |")
        req = record["cost_model"]["request"]
        lines += ["", "## Cost model (arithmetic, rate caps from design.py)", "",
                  f"- Lium grant request: {req['grant_5090_hours']:.0f} RTX 5090 "
                  f"GPU-hours ({req['measurement_hours']:.0f} measurement = "
                  f"{req['cells']:,} cells at the 15-minute cap + "
                  f"{req['overhead_hours']:.0f} setup/warmup/retry; ceiling "
                  f"${req['ceiling_usd']:.0f} at ${req['rate_cap_usd_h']:.2f}/h)",
                  "- GPU serving throughput/latency: **not yet measured** "
                  "(pending sponsored GPU run).", ""]
    else:
        lines += ["## Mock cells (placeholder timings — do not quote)", "",
                  "| Case | Mode | Requests | Workload SHA-256 |",
                  "| --- | --- | ---: | --- |"]
        for cell in record["cells"]:
            lines.append(f"| {cell['case']} | {cell['mode']} | {cell['target']} | "
                         f"`{cell['sha256'][:16]}…` |")
        lines.append("")
    return "\n".join(lines)


def write_results(record, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = record["environment"]["generated_at"].replace(":", "").replace("-", "")[:15]
    stem = f"{stamp}-{record['kind']}"
    json_path = out_dir / f"{stem}.json"
    md_path = out_dir / f"{stem}.md"
    json_path.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    md_path.write_text(render_markdown(record))
    return json_path, md_path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("cpu", "gpu-dry-run", "all"), default="cpu")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--out", default=str(ROOT / "results"),
                        help="output directory (default: results/)")
    parser.add_argument("--print", action="store_true", help="also print the Markdown summary")
    args = parser.parse_args(argv)

    records = []
    if args.mode in ("cpu", "all"):
        records.append(cpu_benchmark(args.seed))
    if args.mode in ("gpu-dry-run", "all"):
        records.append(gpu_dry_run(args.seed))
    for record in records:
        record["environment"] = environment(
            args.seed, dict(mode=args.mode, documents=list(DOCUMENTS),
                            capacities=list(CAPACITIES)))
        json_path, md_path = write_results(record, args.out)
        print(f"{record['kind']}: {json_path}")
        print(f"{record['kind']}: {md_path}")
        if args.print:
            print(render_markdown(record))
    return 0


if __name__ == "__main__":
    sys.exit(main())
