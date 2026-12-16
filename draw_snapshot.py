"""Regenerate the README chart from the published analytical CSV."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def chart():
    with (ROOT / "data/classroom.csv").open() as source:
        rows = list(csv.DictReader(source))
    max_gib = max(float(row["kv_14b_gib"]) for row in rows)
    if [int(r["documents"]) for r in rows] != [1, 2, 4, 8, 16]:
        raise ValueError("Expected the five published document partitions")
    result = ["""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 458" width="1120" height="458" role="img" aria-labelledby="title desc">
<title id="title">How many different books are open?</title>
<desc id="desc">Raw prompt KV storage for sixteen synthetic Qwen3-14B requests. Teal bars represent unique suffixes. Blue bars represent one cached prefix per document. Values are analytical.</desc>
<rect width="1120" height="458" rx="16" fill="#f2f6fa"/>
<g font-family="DejaVu Sans,Arial,sans-serif" fill="#13283a">
<text x="42" y="54" font-size="29" font-weight="bold">How many different books are open?</text>
<text x="42" y="88" font-size="18" fill="#486175">16 readers   /   8,192 tokens each   /   Qwen3-14B   /   ideal sharing</text>
<rect x="42" y="117" width="18" height="15" rx="3" fill="#0e8879"/>
<text x="69" y="131" font-size="16">Individual questions</text>
<rect x="304" y="117" width="18" height="15" rx="3" fill="#5273c8"/>
<text x="332" y="131" font-size="16">Distinct document prefixes</text>
<text x="1075" y="131" font-size="16" text-anchor="end" fill="#486175">Prompt KV only</text>"""]
    for i, row in enumerate(rows):
        value = float(row["kv_14b_gib"])
        share = int(row["document_tokens"]) / int(row["prompt_tokens"])
        fixed = max_gib * (1-share)
        extent = 732 / max_gib
        x, y = 196, 160 + 48*i
        n = int(row["documents"])
        result.append(f"""<text x="42" y="{y+21}" font-size="18">{n} document{'s' if n > 1 else ''}</text>
<rect x="{x}" y="{y}" width="732" height="27" fill="#dfe7f0"/>
<rect x="{x}" y="{y}" width="{fixed * extent:g}" height="27" fill="#0e8879"/>
<rect x="{x + fixed * extent:g}" y="{y}" width="{(value - fixed) * extent:g}" height="27" fill="#5273c8"/>
<text x="1075" y="{y+21}" font-size="18" font-weight="bold" text-anchor="end">{value:.2f} GiB</text>""")
    result.append("""<text x="42" y="427" fill="#486175" font-size="16">Analytical estimate   ·   6,144 document tokens and 2,048 unique tokens per request   ·   FP16 KV</text>
</g></svg>
""")
    return "\n".join(result)


if __name__ == "__main__":
    (ROOT / "assets/classroom.svg").write_text(chart())
