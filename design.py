"""PrefixAtlas experiment contract. Standard library only."""
from dataclasses import dataclass
import hashlib
import itertools
import json
import math
import struct

MODELS = {n: f"Qwen/Qwen3-{n}B-AWQ" for n in (8, 14)}
LAYERS = {8: 36, 14: 40}
RATES = {"RTX 4090": 0.40, "RTX 5090": 0.70}
TARGETS = {"lium": ("RTX 4090", "RTX 5090"), "aws": ("L40S",), "azure": ("A100",), "gcp": ("A100",)}
MODES = ("off", "on")
MAX_SECONDS = 900
OUTPUT = 64
BLOCK = 16


@dataclass(frozen=True)
class Case:
    length: int
    concurrency: int
    eighths: int

    @property
    def shared(self):
        return self.length * self.eighths // 8

    @property
    def key(self):
        return f"in{self.length}-c{self.concurrency}-p{self.eighths}of8"


def cases(profile):
    if profile == "classroom":
        return [Case(8192, 16, 6)]
    if profile == "smoke":
        return [Case(1024, 2, 6)]
    if profile not in ("pilot", "full", "extension"):
        raise ValueError("Unknown profile")
    conc, fractions = ((1, 8), (0, 4, 6)) if profile == "pilot" else ((1, 4, 8, 16), (0, 2, 4, 6, 7))
    return [Case(*parts) for parts in itertools.product((1024, 4096, 8192), conc, fractions)]


def budget(profile):
    hosts, repeats, reserve = {"pilot": (2, 1, 4), "full": (4, 3, 80)}[profile]
    cells = len(MODELS) * len(cases(profile)) * len(MODES) * hosts * repeats
    hours = cells * MAX_SECONDS / 3600
    costs = {gpu: round(rate * (hours + reserve), 2) for gpu, rate in RATES.items()}
    return dict(cells_per_sku=cells, measurement_hours_per_sku=hours,
                overhead_hours_per_sku=reserve, total_gpu_hours=2*(hours+reserve),
                usd_per_sku=costs, ceiling_usd=sum(costs.values()))


def kv_gib(model, case, sharing):
    """FP16 KV only, prompt boundary, one copy of each fully shared block."""
    shared = (case.shared // BLOCK * BLOCK) if sharing else 0
    positions = case.length * case.concurrency - shared * (case.concurrency - 1)
    return positions * (2 * LAYERS[model] * 8 * 128 * 2) / 2**30


def tokens(key, count):
    raw = hashlib.shake_256(key.encode()).digest(2 * count)
    return [1024 + x for x in struct.unpack(f"<{count}H", raw)]


def prompts(case, seed, count, documents=1):
    """Cycle through document prefixes. Preserve each unique suffix across scenarios."""
    if not 1 <= count <= 4096 or not 0 <= case.shared < case.length:
        raise ValueError("Invalid request count or prefix")
    key = f"atlas-v1/{seed}/{case.key}"
    if not 1 <= documents <= min(16, count):
        raise ValueError("Document count must be in 1..min(16, requests)")
    prefixes = [tokens(key if i == 0 else f"{key}/doc/{i}", case.shared)
                for i in range(documents)]
    # Suffix markers occupy a disjoint range of ordinary Qwen vocabulary IDs.
    for i in range(count):
        yield prefixes[i % documents] + [68000 + i] + tokens(f"{key}/{i}", case.length - case.shared - 1)


def bodies(case, seed, count, model, documents=1):
    result, digest = [], hashlib.sha256()
    for prompt in prompts(case, seed, count, documents):
        payload = dict(model=MODELS[model], prompt=prompt, max_tokens=OUTPUT, temperature=0,
                       ignore_eos=True, stream=True, stream_options={"include_usage": True},
                       add_special_tokens=False)
        item = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode()
        digest.update(item + b"\n")
        result.append(item)
    return result, digest.hexdigest()


def positive(value):
    value = float(value)
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Expected a positive finite number")
    return value


def offers(feed, ceilings=RATES):
    """Require each scheduling field. Never interpret missing terms as a bargain."""
    for row in feed["nodes"]:
        gpu = row.get("gpu_model")
        if gpu not in ceilings or row.get("tier") != "secure" or row.get("available_now") is not True:
            continue
        if row.get("min_rentable_gpu_count") != 1 or not row.get("id"):
            continue
        try:
            rate = positive(row["price_per_gpu_hour"])
            if rate > ceilings[gpu] or int(row["available_gpu_count"]) < 1:
                continue
            if float(row["gpu_memory_gb"]) != {"RTX 4090": 24, "RTX 5090": 32}[gpu]:
                continue
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        yield {"gpu": gpu, "usd_per_hour": rate, "node": row["id"], "url": row.get("rent_url")}


def parity(base_rate, base_tps, other_tps):
    """The other card's maximum hourly rate at the same output cost."""
    return positive(base_rate) * positive(other_tps) / positive(base_tps)
