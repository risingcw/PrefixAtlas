"""CPU-only contract tests. All performance data here are fixtures."""
import asyncio
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx

import design as d
import measure as m


class Contract(unittest.TestCase):
    def test_pilot_is_included_once(self):
        for host in range(1, 5):
            for rep in range(1, 4):
                pilot = d.cases("pilot") if host < 3 and rep == 1 else []
                extra = m.suite_for("extension", host, rep)
                self.assertCountEqual(pilot + extra, d.cases("full"))
        self.assertEqual(d.budget("pilot")["ceiling_usd"], 44)
        self.assertEqual(d.budget("full")["ceiling_usd"], 880)
        self.assertEqual(d.budget("full")["total_gpu_hours"], 1600)

    def test_prefix_exact_and_aligned(self):
        for c in d.cases("full"):
            x, y = d.prompts(c, 1, 2)
            self.assertEqual(len(x), c.length)
            self.assertEqual(c.shared % 16, 0)
            self.assertEqual(x[:c.shared], y[:c.shared])
            self.assertNotEqual(x[c.shared], y[c.shared])
            self.assertLess(max(x + y), 151643)

    def test_golden_digest(self):
        c = d.cases("smoke")[0]
        self.assertEqual(d.bodies(c, 1, 8, 8)[1],
                         "78ef3bb3e9b71e6bc6d042eb8973a36a282c5d21c55d56382b66c8a8e881518a")
        self.assertNotEqual(d.bodies(c, 1, 8, 8)[1], d.bodies(c, 2, 8, 8)[1])

    def test_kv_constants(self):
        case = d.Case(8192, 16, 6)
        self.assertEqual(d.kv_gib(14, case, False), 20)
        self.assertEqual(d.kv_gib(14, case, True), 5.9375)
        self.assertEqual(d.kv_gib(8, case, True), 5.34375)

    def test_csv_is_current(self):
        actual = subprocess.check_output([sys.executable, "prefixatlas.py", "kv"], text=True)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(actual)))), 120)
        self.assertEqual(actual, Path("kv-estimates.csv").read_text())

    def test_hourly_parity(self):
        self.assertAlmostEqual(d.parity(.4, 100, 175), .7)
        for invalid in (0, -1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                d.parity(.4, invalid, 175)

    def test_defensive_feed(self):
        row = dict(id="node", gpu_model="RTX 4090", price_per_gpu_hour=.4, available_now=True,
                   gpu_memory_gb=24, available_gpu_count=2, min_rentable_gpu_count=1, tier="secure")
        bad = [dict(row, **item) for item in [dict(tier="spot"), dict(tier="flex"),
               dict(min_rentable_gpu_count=2), dict(price_per_gpu_hour=.41),
               dict(price_per_gpu_hour=float("nan")), dict(available_gpu_count=0),
               dict(gpu_memory_gb=48), dict(available_now=False)]]
        self.assertEqual(len(list(d.offers({"nodes": [row, {}, *bad]}))), 1)

    def test_launch_flags(self):
        a, b = [m.command(8, "a"*40, mode, 8000) for mode in d.MODES]
        self.assertEqual(a[:-1], b[:-1])
        self.assertEqual(a[-1], "--no-enable-prefix-caching")
        self.assertEqual(b[-1], "--enable-prefix-caching")
        self.assertIn("127.0.0.1", a)

    @patch("measure.subprocess.check_output")
    def test_provider_guards(self, query):
        for provider, sku in [("aws", "L40S"), ("azure", "A100")]:
            query.return_value = f"NVIDIA {sku}, 44500, 580.00"
            self.assertIn(sku, m.gpu_identity(provider, 2)["gpu"])
        query.return_value = "NVIDIA GeForce RTX 4090, 24564, 580.00"
        self.assertEqual(m.gpu_identity("lium", .4)["memory_mib"], 24564)
        with self.assertRaises(ValueError):
            m.gpu_identity("lium", .41)
        query.return_value += "\n" + query.return_value
        with self.assertRaises(ValueError):
            m.gpu_identity("lium", .4)

    def test_partial_cells_never_rank(self):
        one = dict(output=64, ttft_ms=2, elapsed_ms=9, cached=None)
        r = m.summarize([one, {"error": "timeout"}], 4, 2, .36)
        self.assertEqual((r["failures"], r["unfinished"], r["valid"]), (1, 2, False))
        self.assertAlmostEqual(r["usd_per_million"], 3.125)
        self.assertEqual(m.p95(range(1, 21)), 19)

    def test_report_and_cross(self):
        with tempfile.TemporaryDirectory() as tmp:
            left, right = [Path(tmp)/sku for sku in ("4090", "5090")]
            case = d.cases("smoke")[0].key
            for path, rate, speed in [(left, .40, 100), (right, .70, 200)]:
                path.mkdir()
                meta = dict(schema=1, model=d.MODELS[8], revision="a"*40, profile="smoke",
                            host=1, provider="lium", gpu="RTX "+path.name, memory_mib=1,
                            driver="test", vllm="test", repeat=1, hourly=rate, started="fixture", finished="done")
                m.dump(path/"metadata.json", meta)
                for mode in d.MODES:
                    m.dump(path/f"{case}-{mode}.json", dict(**meta, valid=True, mode=mode, target=8,
                           case=case, sha256="fixture", output_tps=speed, mean_cached_tokens=None,
                           p95_ttft_ms=50, usd_per_million=rate*1e6/(3600*speed)))
            self.assertEqual(m.cross(left, right)[0]["lower_cost_under_1s"], "5090")
            on = right/f"{case}-on.json"
            record = json.loads(on.read_text())
            m.dump(on, dict(record, p95_ttft_ms=1500))
            self.assertEqual(m.cross(left, right)[1]["lower_cost_under_1s"], "4090")
            for key, value in [("valid", False), ("sha256", "different"), ("model", "wrong")]:
                m.dump(on, dict(record, **{key: value}))
                with self.assertRaises(ValueError):
                    m.report(right)


class Stream(unittest.IsolatedAsyncioTestCase):
    async def test_replay(self):
        def reply(req):
            data = json.loads(req.content)
            self.assertEqual(req.url.path, "/v1/completions")
            self.assertEqual(len(data["prompt"]), 1024)
            return httpx.Response(200, text='data: {"choices":[{"text":""}]}\n\n'
                'data: {"choices":[{"text":"x"}]}\n\n'
                'data: {"choices":[],"usage":{"prompt_tokens":1024,"completion_tokens":64,'
                '"prompt_tokens_details":{"cached_tokens":768}}}\n\ndata: [DONE]\n\n')
        async with httpx.AsyncClient(base_url="http://localhost", transport=httpx.MockTransport(reply)) as client:
            data = await m.measure(client, d.cases("smoke")[0], 1, 8, 8, .4)
        self.assertTrue(data["valid"])
        self.assertEqual(data["mean_cached_tokens"], 768)
        self.assertEqual(data["completed"], 8)

    async def test_broken_streams(self):
        for stream in ["data: [DONE]", "data: {", 'data: {"choices":[{"text":"x"}]}',
                       'data: {"error":"unavailable"}', 'data: {"choices":[{"text":"x"}],'
                       '"usage":{"prompt_tokens":1024,"completion_tokens":2}}\n\ndata: [DONE]']:
            transport = httpx.MockTransport(lambda req: httpx.Response(200, text=stream))
            async with httpx.AsyncClient(base_url="http://localhost", transport=transport) as client:
                self.assertIn("error", await m.request(client, b"{}", 1024, 0))

    async def test_timeout(self):
        async def slow(client, body, length, index):
            if index != -1:
                await asyncio.sleep(1)
            return {}
        with patch("measure.request", slow):
            r = await m.measure(None, d.cases("smoke")[0], 1, 8, 8, .4, timeout=.01)
        self.assertFalse(r["valid"])
        self.assertEqual(r["unfinished"], 8)
        self.assertIsNone(r["usd_per_million"])


if __name__ == "__main__":
    unittest.main()
