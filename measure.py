"""Loopback-only vLLM measurements and paired comparisons for PrefixAtlas."""
import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
import importlib.metadata
import json
import math
import os
from pathlib import Path
import random
import signal
import socket
import subprocess
import time

import httpx

from design import BLOCK, MAX_SECONDS, MODELS, MODES, OUTPUT, RATES, TARGETS, bodies, cases, parity, positive


def utc():
    return datetime.now(timezone.utc).isoformat()


async def request(client, body, length, index):
    start = time.perf_counter()
    first = None
    usage = None
    done = False
    try:
        async with client.stream("POST", "/v1/completions", content=body,
                                 headers={"Content-Type": "application/json"}) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    done = True
                    break
                event = json.loads(data)
                if "error" in event:
                    raise ValueError("server stream error")
                if event.get("choices") and event["choices"][0].get("text") and first is None:
                    first = time.perf_counter()
                if event.get("usage"):
                    usage = event["usage"]
        if not done or first is None or not usage or usage.get("prompt_tokens") != length:
            raise ValueError("incomplete stream or wrong input count")
        if usage.get("completion_tokens") != OUTPUT:
            raise ValueError("wrong output count")
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens")
        if cached is not None and (type(cached) is not int or not 0 <= cached <= length):
            raise ValueError("invalid cached token count")
        return dict(index=index, ttft_ms=(first-start)*1000, elapsed_ms=(time.perf_counter()-start)*1000,
                    output=OUTPUT, cached=cached)
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        # Do not export request contents, URL, exception strings or generated text.
        code = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
        return dict(index=index, error=type(exc).__name__, http_status=code)


def p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def summarize(rows, target, seconds, hourly):
    good = [r for r in rows if "error" not in r]
    tps = sum(r["output"] for r in good) / positive(seconds)
    costs = positive(hourly) * seconds / 3600
    cached = [r["cached"] for r in good if r["cached"] is not None]
    return dict(target=target, completed=len(good), failures=len(rows)-len(good),
                unfinished=target-len(rows), valid=len(good) == target,
                seconds=seconds, output_tps=tps, window_usd=costs,
                usd_per_million=hourly*1e6/(3600*tps) if tps else None,
                p95_ttft_ms=p95([r["ttft_ms"] for r in good]) if good else None,
                p95_e2e_ms=p95([r["elapsed_ms"] for r in good]) if good else None,
                mean_cached_tokens=sum(cached)/len(cached) if cached and len(cached)==len(good) else None)


async def measure(client, case, seed, count, model, rate, timeout=MAX_SECONDS, documents=1):
    payloads, fingerprint = bodies(case, seed, count, model, documents)
    # A different seed primes kernels without deliberately planting a cache hit.
    warm = bodies(case, f"warm-{seed}", 1, model)[0][0]
    check = await asyncio.wait_for(request(client, warm, case.length, -1), 180)
    if "error" in check:
        raise RuntimeError(f"Warmup failed: {check}")
    queue = iter(enumerate(payloads))
    rows = []

    async def worker():
        for i, payload in queue:
            rows.append(await request(client, payload, case.length, i))

    begin = time.perf_counter()
    try:
        await asyncio.wait_for(asyncio.gather(*(worker() for _ in range(case.concurrency))), timeout)
    except asyncio.TimeoutError:
        pass
    elapsed = time.perf_counter() - begin
    return dict(sha256=fingerprint, rows=sorted(rows, key=lambda r: r["index"]),
                **summarize(rows, count, elapsed, rate))


def command(model, revision, mode, port):
    flag = {"off": "--no-enable-prefix-caching", "on": "--enable-prefix-caching"}[mode]
    return ["vllm", "serve", MODELS[model], "--revision", revision, "--tokenizer-revision", revision,
            "--host", "127.0.0.1", "--port", str(port), "--dtype", "half",
            "--gpu-memory-utilization", "0.90", "--block-size", str(BLOCK),
            "--max-model-len", "8448", "--max-num-seqs", "16", "--enable-prompt-tokens-details", flag]


@contextmanager
def server(cmd, log):
    with log.open("xb") as handle:
        proc = subprocess.Popen(cmd, start_new_session=True, stdout=handle, stderr=subprocess.STDOUT)
        try:
            yield proc
        finally:
            try:
                os.killpg(proc.pid, signal.SIGTERM)
                proc.wait(timeout=40)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
            except ProcessLookupError:
                proc.wait()


async def ready(client, proc, name):
    until = time.monotonic() + 1200
    while time.monotonic() < until:
        if proc.poll() is not None:
            raise RuntimeError("vLLM exited. Inspect the local server log.")
        try:
            answer = await client.get("/v1/models", timeout=4)
            if answer.status_code == 200 and name in {d["id"] for d in answer.json()["data"]}:
                return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(2)
    raise RuntimeError("vLLM failed to become ready within 20 min")


def gpu_identity(provider, hourly):
    line = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total,driver_version",
                                    "--format=csv,noheader,nounits"], text=True).strip().splitlines()
    if len(line) != 1:
        raise ValueError("Expose exactly one GPU to nvidia-smi")
    name, memory, driver = [x.strip() for x in line[0].split(",")]
    label = next((tag for tag in TARGETS[provider] if tag in name), None)
    if not label:
        raise ValueError(f"Unexpected GPU for {provider}: {name}")
    if provider == "lium":
        expected = {"RTX 4090": 24, "RTX 5090": 32}[label]
        if abs(float(memory)/1024-expected) > 1 or hourly > RATES[label]:
            raise ValueError("Outside the Lium VRAM or hourly rate limits")
    return dict(gpu=name, memory_mib=int(memory), driver=driver)


def dump(path, record):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


def suite_for(profile, host, repeat):
    suite = cases(profile)
    if profile == "extension" and host <= 2 and repeat == 1:
        suite = [c for c in suite if c not in cases("pilot")]
    return suite


async def run(args):
    if args.profile == "pilot" and (args.host > 2 or args.repeat != 1):
        raise ValueError("Pilot covers hosts 1 and 2, repeat 1 only")
    documents = getattr(args, "documents", 1)
    if documents != 1 and args.profile != "classroom":
        raise ValueError("Multiple documents require the classroom profile")
    version = importlib.metadata.version("vllm")
    if version != "0.16.0":
        raise ValueError("Use the vLLM version pinned in requirements-gpu.txt")
    hardware = gpu_identity(args.provider, args.hourly)
    folder = Path(args.out)
    folder.mkdir(parents=True, exist_ok=False)
    count = 8 if args.profile == "smoke" else 512
    order = MODES if (args.host + args.repeat) % 2 == 0 else MODES[::-1]
    meta = dict(schema=1, documents=documents, provider=args.provider, host=args.host, repeat=args.repeat,
                model=MODELS[args.model], revision=args.revision, hourly=args.hourly,
                profile=args.profile, vllm=version, started=utc(), order=order, **hardware)
    dump(folder / "metadata.json", meta)
    suite = suite_for(args.profile, args.host, args.repeat)
    random.Random(args.repeat).shuffle(suite)
    for mode in order:
        # Never attach to an existing endpoint.
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        cmd = command(args.model, args.revision, mode, port)
        with server(cmd, folder / f"{mode}.log") as proc:
            async with httpx.AsyncClient(base_url=f"http://127.0.0.1:{port}", timeout=180,
                                         trust_env=False) as client:
                await ready(client, proc, meta["model"])
                for case in suite:
                    print(mode, case.key, flush=True)
                    result = await measure(client, case, args.repeat, count, args.model,
                                           args.hourly, documents=documents)
                    record = dict(**meta, mode=mode, command=cmd, case=case.key, finished=utc(), **result)
                    dump(folder / f"{case.key}-{mode}.json", record)
                    if not record["valid"]:
                        print("Incomplete cell saved. Batch aborted. Delete or release the rented GPU separately.")
                        return 2
    dump(folder / "metadata.json", dict(**meta, finished=utc()))
    return 0


def compare(off, on):
    fields = ("schema", "model", "revision", "profile", "sha256", "case", "target",
              "host", "provider", "gpu", "memory_mib", "driver", "vllm", "repeat", "hourly", "started")
    if off.get("documents", 1) != on.get("documents", 1):
        raise ValueError("Unmatched document counts")
    if (off["mode"], on["mode"]) != MODES or any(off[k] != on[k] for k in fields):
        raise ValueError("Unmatched runs")
    if not off["valid"] or not on["valid"]:
        raise ValueError("Incomplete pair")
    if off["mean_cached_tokens"] not in (0, None):
        raise ValueError("Unexpected cache hits in baseline")
    return dict(case=on["case"], documents=on.get("documents", 1), sha256=on["sha256"], base_tps=off["output_tps"],
                cache_tps=on["output_tps"], base_p95_ms=off["p95_ttft_ms"],
                cache_p95_ms=on["p95_ttft_ms"], cache_usd_per_million=on["usd_per_million"],
                cost_change_pct=100*(on["usd_per_million"]/off["usd_per_million"]-1),
                ttft_change_pct=100*(on["p95_ttft_ms"]/off["p95_ttft_ms"]-1),
                cached_tokens=on["mean_cached_tokens"])


def report(folder):
    path = Path(folder)
    meta = json.loads((path / "metadata.json").read_text())
    if "finished" not in meta:
        raise ValueError("Unfinished batch. Inspect local artifacts.")
    results = []
    for case in suite_for(meta["profile"], meta["host"], meta["repeat"]):
        pair = [json.loads((path / f"{case.key}-{mode}.json").read_text()) for mode in MODES]
        if any(r["case"] != case.key or any(r[k] != meta[k] for k in meta if k != "finished") for r in pair):
            raise ValueError("Mixed batch")
        results.append(compare(*pair))
    return results


def cross(left, right):
    """Compare equal workloads on different cards. Evaluate a 1 s p95 TTFT constraint."""
    a, b = [json.loads((Path(d) / "metadata.json").read_text()) for d in (left, right)]
    if any(meta["provider"] != "lium" or gpu not in meta["gpu"]
           for gpu, meta in zip(("RTX 4090", "RTX 5090"), (a, b))):
        raise ValueError("Expected a Lium 4090 and 5090, in order")
    if a.get("documents", 1) != b.get("documents", 1):
        raise ValueError("Unmatched document counts")
    if any(a[k] != b[k] for k in ("revision", "profile", "repeat", "model", "vllm", "host")):
        raise ValueError("Unmatched cross-GPU configuration")
    pairs = []
    for x, y in zip(report(left), report(right), strict=True):
        if x["case"] != y["case"] or x["sha256"] != y["sha256"]:
            raise ValueError("Unmatched prompts")
        for arm in ("base", "cache"):
            limit = parity(a["hourly"], x[arm+"_tps"], y[arm+"_tps"])
            feasible = (x[arm+"_p95_ms"] <= 1000, y[arm+"_p95_ms"] <= 1000)
            if all(feasible):
                best = "tie" if math.isclose(b["hourly"], limit) else ("5090" if b["hourly"] < limit else "4090")
            else:
                best = "4090" if feasible[0] else ("5090" if feasible[1] else "neither")
            pairs.append(dict(model=a["model"], documents=a.get("documents", 1), host=a["host"], repeat=a["repeat"], case=x["case"],
                              arm=arm, rate_4090=a["hourly"], rate_5090=b["hourly"],
                              tps_4090=x[arm+"_tps"], tps_5090=y[arm+"_tps"],
                              p95_ms_4090=x[arm+"_p95_ms"], p95_ms_5090=y[arm+"_p95_ms"],
                              parity_5090_usd_h=limit, lower_cost_under_1s=best))
    return pairs
