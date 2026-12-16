"""Validate prefix semantics using independent trie and sorted-row algorithms."""
import json
import os
from pathlib import Path
import random
import struct
import subprocess
import unittest
from unittest.mock import patch

from design import bodies, cases, prompts
from measure import gpu_identity
import reuse

ROOT = Path(__file__).resolve().parent


class Snapshot(unittest.TestCase):
    def test_document_partition(self):
        for n in (1, 2, 4, 8, 16):
            sample = reuse.snapshot(n, "python")
            self.assertEqual(sample["distinct"], 16 * 128 + n * 384)
            self.assertEqual(sample["blocks"], 8192)
        self.assertEqual(reuse.snapshot(4, "python")["kv_14b_gib"], 8.75)

    def test_csv(self):
        self.assertEqual(reuse.render("python"), reuse.FIXTURE.read_text())

    def test_causal_parent(self):
        # The second block is identical, but its causal history differs.
        self.assertEqual(reuse.reference([[1, 2, 3, 4], [9, 2, 3, 4]], 2)["distinct"], 4)
        self.assertEqual(reuse.reference([[1, 2, 3, 4], [1, 2, 3, 5]], 2)["distinct"], 3)

    def test_replay_matches_snapshot(self):
        case = cases("classroom")[0]
        snapshot = list(prompts(case, 1, 16, 4))
        data, digest = bodies(case, 1, 16, 14, 4)
        self.assertEqual(snapshot, [json.loads(body)["prompt"] for body in data])
        self.assertNotEqual(digest, bodies(case, 1, 16, 14)[1])
        self.assertEqual(snapshot[0][:6144], snapshot[4][:6144])
        self.assertNotEqual(snapshot[0][6144], snapshot[4][6144])
        self.assertNotEqual(snapshot[0][:6144], snapshot[1][:6144])
        self.assertEqual([row[6144:] for row in snapshot],
                         [row[6144:] for row in prompts(case, 1, 16)])

    def test_invalid_shape(self):
        for rows in ([], [[]], [[1, 2], [1]], [[1, 2, 3]]):
            with self.assertRaises(ValueError):
                reuse.reference(rows, 2)
        with self.assertRaises(ValueError):
            list(prompts(cases("classroom")[0], 1, 2, 4))

    @patch("measure.subprocess.check_output")
    def test_gcp_gpu_guard(self, query):
        query.return_value = "NVIDIA A100-SXM4-40GB, 40536, 580.0"
        self.assertEqual(gpu_identity("gcp", 1.23)["memory_mib"], 40536)
        query.return_value = "NVIDIA L4, 23034, 580.0"
        with self.assertRaises(ValueError):
            gpu_identity("gcp", 1.23)

    def test_cloud_previews(self):
        env = dict(os.environ, REVISION="b" * 40, MODEL="14", PROFILE="classroom",
                   HOURLY="1.23", DOCUMENTS="4")
        for provider in ("aws", "azure", "gcp"):
            output = subprocess.check_output(["bash", "cloud.sh", provider, "preview"],
                                             env=env, text=True, cwd=ROOT)
            self.assertIn("--provider " + provider, output)
            self.assertIn("--documents 4", output)
            self.assertIn("--profile classroom", output)


@unittest.skipUnless((ROOT / "build/audit").exists(), "Build the CPU auditor with make all")
class Native(unittest.TestCase):
    def test_fuzz_shared_rows(self):
        rng = random.Random(129)
        for _ in range(48):
            block = rng.choice((1, 2, 3, 16, 32))
            width = block * rng.randint(1, 15)
            rows = []
            for _ in range(rng.randint(1, 28)):
                suffix = [rng.randrange(4) for _ in range(width)]
                cut = rng.randint(0, width) if rows else 0
                prefix = rng.choice(rows)[:cut] if rows else []
                rows.append(prefix + suffix[cut:])
            rng.shuffle(rows)
            self.assertEqual(reuse.native(rows, "cpu", block), reuse.reference(rows, block))

    def test_exact_duplicates(self):
        for n in (1, 2, 16):
            rows = [[2**32 - 1] * 32] * n
            self.assertEqual(reuse.native(rows, "cpu")["distinct"], 2)

    def test_invalid_stream(self):
        for packet in (b"", struct.pack("<III", 1, 4, 0), struct.pack("<III", 2, 4, 2),
                       struct.pack("<III", 65536, 65536, 1), struct.pack("<IIIII", 1, 1, 1, 4, 9)):
            r = subprocess.run([str(ROOT / "build/audit")], input=packet, capture_output=True)
            self.assertEqual(r.returncode, 2)
            self.assertFalse(r.stdout)
