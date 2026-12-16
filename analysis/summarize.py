"""Aggregate matching 'prefixatlas.py cross' CSVs for a single study revision."""
import argparse
import csv
import math
from pathlib import Path
import sqlite3
import sys


def rows(paths):
    with sqlite3.connect(":memory:") as db:
        db.executescript(Path(__file__).with_name("choices.sql").read_text())
        for path in paths:
            with Path(path).open(newline="", encoding="utf-8") as f:
                for line, row in enumerate(csv.DictReader(f), 2):
                    try:
                        threshold = float(row["parity_5090_usd_h"])
                        if not math.isfinite(threshold):
                            raise ValueError("Non-finite threshold")
                        db.execute("INSERT INTO choices VALUES (?,?,?,?,?,?,?,?)", (
                            row["model"], int(row["documents"]), int(row["host"]),
                            int(row["repeat"]), row["case"], row["arm"],
                            row["lower_cost_under_1s"], threshold))
                    except (ValueError, KeyError, TypeError, sqlite3.Error) as exc:
                        raise ValueError(f"{path} line {line} — {exc}") from exc
        if not db.execute("SELECT COUNT(*) FROM choices").fetchone()[0]:
            raise ValueError("No data rows")
        if db.execute("SELECT 1 FROM pairs WHERE baseline IS NULL OR cached IS NULL").fetchone():
            raise ValueError("Missing a cache arm")
        cursor = db.execute("SELECT * FROM transitions ORDER BY model,documents,workload,host")
        yield [column[0] for column in cursor.description]
        yield from cursor


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csvs", nargs="+", type=Path)
    try:
        csv.writer(sys.stdout, lineterminator="\n").writerows(rows(parser.parse_args().csvs))
    except (ValueError, OSError) as e:
        parser.error(str(e))
