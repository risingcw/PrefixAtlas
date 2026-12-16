"""End-to-end HTTP test. A separate CPU process stands in for vLLM."""
import argparse
import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import measure


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        assert self.path == "/v1/models"
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"data": [{"id": self.server.model}]}).encode())

    def do_POST(self):
        assert self.path == "/v1/completions"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert body["stream"] and body["ignore_eos"] and body["model"] == self.server.model
        events = [{"choices": [{"text": "demo"}]},
                  {"choices": [], "usage": {"prompt_tokens": len(body["prompt"]),
                    "completion_tokens": body["max_tokens"],
                    "prompt_tokens_details": {"cached_tokens": self.server.cached}}}]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for event in events:
            self.wfile.write(f"data: {json.dumps(event)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")


class Loopback(unittest.TestCase):
    def test_both_arms_via_subprocess(self):
        def command(model, revision, mode, port):
            return [sys.executable, str(Path(__file__).resolve()), "--stand-in",
                    str(port), measure.MODELS[model], mode]

        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "batch"
            args = argparse.Namespace(host=1, repeat=1, profile="smoke", provider="lium",
                                      hourly=.4, revision="a"*40, model=8, out=out)
            identity = {"gpu": "TEST ONLY", "memory_mib": 0, "driver": "TEST ONLY"}
            with patch("measure.importlib.metadata.version", return_value="0.16.0"), \
                    patch("measure.gpu_identity", return_value=identity), patch("measure.command", command):
                self.assertEqual(asyncio.run(measure.run(args)), 0)
            results = measure.report(out)
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["cached_tokens"], 768)
            for path in out.glob("in*.json"):
                record = json.loads(path.read_text())
                self.assertEqual(len(record["rows"]), 8)
                self.assertNotIn("demo", path.read_text())


if __name__ == "__main__" and "--stand-in" in sys.argv:
    with ThreadingHTTPServer(("127.0.0.1", int(sys.argv[2])), Handler) as server:
        server.model = sys.argv[3]
        server.cached = 768 if sys.argv[4] == "on" else 0
        server.serve_forever()
elif __name__ == "__main__":
    unittest.main()
