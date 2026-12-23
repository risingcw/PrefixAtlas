"""Tests for the one-command benchmark evidence runner."""
import csv
import json
from pathlib import Path
import tempfile
import unittest

import benchmark

ROOT = Path(__file__).resolve().parent


class CpuBenchmarkTest(unittest.TestCase):
    def test_lru_matches_published_trace(self):
        with (ROOT / "data" / "cachetrace.csv").open() as handle:
            published = list(csv.DictReader(handle))
        for row in published:
            got = benchmark.lru_simulate(int(row["documents"]),
                                         capacity=int(row["capacity_blocks"]))
            self.assertEqual(got["hits"], int(row["hits"]))
            self.assertEqual(got["misses"], int(row["misses"]))
            self.assertEqual(got["evictions"], int(row["evictions"]))
            self.assertAlmostEqual(got["hit_pct"], float(row["hit_pct"]), places=4)

    def test_eviction_cliff(self):
        self.assertEqual(benchmark.lru_simulate(4, capacity=2048)["hit_pct"], 56.25)
        self.assertEqual(benchmark.lru_simulate(8, capacity=2048)["hit_pct"], 0.0)

    def test_cpu_record_is_labelled_and_real(self):
        record = benchmark.cpu_benchmark(seed=1)
        self.assertEqual(record["measured_on"], "cpu")
        kv = {row["documents"]: row for row in record["kv_footprint"]["rows"]}
        self.assertEqual(kv[1]["distinct"], 2432)
        self.assertAlmostEqual(kv[1]["kv_14b_gib"], 5.9375)
        self.assertEqual(kv[16]["saved_pct"], 0.0)
        request = record["cost_model"]["request"]
        self.assertEqual(request["grant_5090_hours"], 300)
        self.assertEqual(request["measurement_hours"], 270)
        self.assertEqual(request["overhead_hours"], 30)
        self.assertEqual(request["cells"], 1080)
        self.assertEqual(request["ceiling_usd"], 210)

    def test_write_results_round_trip(self):
        record = benchmark.cpu_benchmark(seed=1)
        record["environment"] = benchmark.environment(1, dict(mode="cpu"))
        with tempfile.TemporaryDirectory() as tmp:
            json_path, md_path = benchmark.write_results(record, tmp)
            loaded = json.loads(json_path.read_text())
            self.assertEqual(loaded["kind"], "cpu")
            self.assertIn("python", loaded["environment"])
            self.assertIn("git", loaded["environment"])
            self.assertIn("56.25%", md_path.read_text())


class GpuDryRunTest(unittest.TestCase):
    def test_mock_is_labelled_everywhere(self):
        record = benchmark.gpu_dry_run(seed=1)
        self.assertEqual(record["measured_on"], "mock")
        self.assertTrue(record["cells"])
        for cell in record["cells"]:
            self.assertTrue(cell["mock"])
            self.assertEqual(len(cell["sha256"]), 64)
            self.assertTrue(all(row["mock"] for row in cell["rows"]))

    def test_grant_matrix_arithmetic(self):
        grant = benchmark.cell_matrix("grant")
        # 3 lengths x 5 fractions x 4 concurrency x 2 cache modes
        # x 3 host slots x 3 seeds x 1 primary model = 1,080 cells;
        # 1,080 x 15 min cap = 270 measurement hours, +30 overhead = 300.
        self.assertEqual(grant["cells"], 3 * 5 * 4 * 2 * 3 * 3 * 1)
        self.assertEqual(grant["cells"], 1080)
        self.assertEqual(grant["cells"] * 900, grant["measurement_hours"] * 3600)
        self.assertEqual(grant["measurement_hours"] + grant["overhead_hours"],
                         grant["total_hours"])
        self.assertEqual(grant["total_hours"], 300)
        self.assertEqual(grant["per_cell_cap"], dict(requests=512, seconds=900))


if __name__ == "__main__":
    unittest.main()
