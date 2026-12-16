#!/usr/bin/env python3
"""Research tools for prefix caching on independently rented GPUs."""
import argparse
import asyncio
import csv
import json
from pathlib import Path
import re
import sys
from urllib.request import urlopen

from design import MODELS, TARGETS, budget, cases, kv_gib, offers, parity, positive


def revision(value):
    if not re.fullmatch("[0-9a-f]{40}", value):
        raise argparse.ArgumentTypeError("Expected a full lowercase Hugging Face commit hash")
    return value


def table(rows):
    rows = list(rows)
    if rows:
        out = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(rows)


def estimates():
    for model in MODELS:
        for case in cases("full"):
            yield dict(model=MODELS[model], input_tokens=case.length, concurrency=case.concurrency,
                       prefix_tokens=case.shared, private_gib=kv_gib(model, case, False),
                       shared_gib=kv_gib(model, case, True))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="cmd", required=True)
    cmd.add_parser("kv", help="print analytical prompt KV estimates in CSV")
    cmd.add_parser("plan", help="print pilot and full budget ceilings in USD")
    nodes = cmd.add_parser("nodes", help="read-only Lium single-GPU shortlist")
    nodes.add_argument("--file", type=Path, help="use a saved public feed instead")
    price = cmd.add_parser("parity", help="calculate a second GPU's hourly break-even price")
    price.add_argument("base_usd_h", type=positive)
    price.add_argument("base_tps", type=positive)
    price.add_argument("other_tps", type=positive)
    run = cmd.add_parser("run", help="start local vLLM on an existing Linux GPU host")
    run.add_argument("--profile", choices=("smoke", "pilot", "extension", "full", "classroom"), default="smoke")
    run.add_argument("--documents", type=int, choices=(1, 2, 4, 8, 16), default=1,
                     help="round-robin document count for the classroom profile")
    run.add_argument("--provider", choices=TARGETS, required=True)
    run.add_argument("--model", type=int, choices=MODELS, required=True)
    run.add_argument("--revision", type=revision, required=True)
    run.add_argument("--hourly", type=positive, required=True, help="entire host cost in USD/h")
    run.add_argument("--host", type=int, choices=range(1, 5), required=True, help="anonymous host index")
    run.add_argument("--repeat", type=int, choices=range(1, 4), default=1)
    run.add_argument("--out", required=True, help="new output directory")
    cmd.add_parser("report", help="emit matched off/on pairs in CSV").add_argument("folder")
    both = cmd.add_parser("cross", help="compare Lium 4090 and 5090 folders in CSV")
    both.add_argument("rtx4090")
    both.add_argument("rtx5090")
    args = parser.parse_args(argv)
    if args.cmd == "kv":
        table(estimates())
    elif args.cmd == "plan":
        print(json.dumps({p: budget(p) for p in ("pilot", "full")}, indent=2))
    elif args.cmd == "nodes":
        if args.file:
            feed = json.loads(args.file.read_text())
        else:
            with urlopen("https://lium.io/api/public/v1/nodes", timeout=15) as response:
                feed = json.load(response)
        rows = sorted(offers(feed), key=lambda r: (r["gpu"], r["usd_per_hour"]))
        print(json.dumps(dict(generated_at=feed.get("generated_at"), candidates=rows), indent=2))
    elif args.cmd == "parity":
        print(f"Break-even USD/h: {parity(args.base_usd_h, args.base_tps, args.other_tps):.4f}")
    elif args.cmd == "cross":
        from measure import cross
        table(cross(args.rtx4090, args.rtx5090))
    elif args.cmd == "run":
        from measure import run as execute
        return asyncio.run(execute(args))
    else:
        from measure import report
        table(report(args.folder))
    return 0


if __name__ == "__main__":
    sys.exit(main())
