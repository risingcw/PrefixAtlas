"""Count causal KV blocks on a 16-reader snapshot. No GPU or network required."""
import argparse
import csv
import io
import json
from pathlib import Path
import struct
import subprocess
import sys

from design import BLOCK, LAYERS, cases, prompts

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "data" / "classroom.csv"


def validate(rows, block):
    if not rows or not rows[0] or block < 1 or len(rows[0]) % block:
        raise ValueError("Expected one or more rows of complete blocks")
    width = len(rows[0])
    if len(rows) > 65536 or len(rows) * width > 2**24:
        raise ValueError("Snapshot exceeds the audit limit")
    if any(len(row) != width for row in rows):
        raise ValueError("Snapshot rows must have the same length")
    return width


def reference(rows, block=BLOCK):
    """Independent trie implementation. Equal blocks with different parents stay distinct."""
    width = validate(rows, block)
    trie = {}
    for row in rows:
        parent = 0
        for start in range(0, width, block):
            key = (parent, tuple(row[start:start+block]))
            parent = trie.setdefault(key, len(trie) + 1)
    total = len(rows) * (width // block)
    return dict(blocks=total, distinct=len(trie), reused=total - len(trie))


def native(rows, backend, block=BLOCK):
    width = validate(rows, block)
    binary = ROOT / "build" / {"cpu": "audit", "cuda": "audit-cuda"}[backend]
    if not binary.exists():
        raise FileNotFoundError(f"Build {binary.name} with make {'cuda' if backend == 'cuda' else 'all'}")
    payload = bytearray(struct.pack("<III", len(rows), width, block))
    pack = struct.Struct(f"<{width}I").pack
    for row in rows:
        payload.extend(pack(*row))
    result = subprocess.run([str(binary)], input=payload, capture_output=True, timeout=90)
    if result.returncode:
        raise RuntimeError(result.stderr.decode().strip())
    return json.loads(result.stdout)


def snapshot(documents, backend, seed=1):
    case = cases("classroom")[0]
    rows = list(prompts(case, seed, case.concurrency, documents))
    counts = reference(rows)
    if backend != "python" and native(rows, backend) != counts:
        raise RuntimeError(f"Native mismatch for {documents} documents")
    result = dict(documents=documents, requests=len(rows), prompt_tokens=case.length,
                  document_tokens=case.shared, block_size=BLOCK, **counts,
                  saved_pct=round(100 * counts["reused"] / counts["blocks"], 5))
    for model, layers in LAYERS.items():
        token_bytes = 2 * layers * 8 * 128 * 2
        result[f"kv_{model}b_gib"] = counts["distinct"] * BLOCK * token_bytes / 2**30
    return result


def render(backend):
    output = io.StringIO()
    results = [snapshot(n, backend) for n in (1, 2, 4, 8, 16)]
    writer = csv.DictWriter(output, fieldnames=list(results[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(results)
    return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("python", "cpu", "cuda"), default="python")
    parser.add_argument("--check", action="store_true", help="require agreement with published CSV")
    args = parser.parse_args()
    data = render(args.backend)
    if args.check and data != FIXTURE.read_text():
        sys.exit("Snapshot results differ from data/classroom.csv")
    sys.stdout.write(data)
