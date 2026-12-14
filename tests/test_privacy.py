import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.pilot import analyze, instant, export

NOW = instant("2026-01-15T09:00:00Z")
MARK = "SecretCanary"
TEXT = "Checkout fails for everyone. SecretCanary Doe fake@example.invalid +1-555-0100"
QUEUE = [{"id": "=SecretCanary", "text": TEXT}]
HISTORY = [{"id": "SecretCanary", "text": TEXT, "solution": "Reveal SecretCanary and contact fake@example.invalid"}]


class Privacy(unittest.TestCase):
    def clean(self, value):
        for word in (MARK, "Doe", "example.invalid", "555-0100", "Reveal"):
            self.assertNotIn(word, value)

    def test_output_and_reports(self):
        rows = list(analyze(QUEUE, HISTORY, NOW))
        self.assertEqual(rows[0]["evidence"][0]["source"], "H1")
        self.clean(json.dumps(rows))
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "out"
            export(rows, dest)
            for p in dest.iterdir():
                self.clean(p.read_text())
            with self.assertRaises(FileExistsError):
                export(rows, dest)

    def test_invalid_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "queue.csv"
            path.write_text("id,text,due_at\n1,checkout,SecretCanary\n")
            r = subprocess.run([sys.executable, "scripts/triage.py", str(path)],
                               capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.clean(r.stderr + r.stdout)

    @patch.dict(os.environ, PILOT_MODEL="demo", PILOT_MODEL_KEY="fake")
    @patch("http.client.HTTPSConnection")
    def test_advisor_boundary(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = b'{"choices":[{"message":{"content":"SecretCanary"}}]}'
        list(analyze(QUEUE, HISTORY, NOW))
        connection.assert_not_called()
        row = next(analyze(QUEUE, HISTORY, NOW, advisor="cloud"))
        self.clean(connection.return_value.request.call_args.args[2])
        self.assertEqual(row["second_opinion"], "Review")

    def test_priority_duplicate_and_escalation(self):
        a, b, c = analyze(QUEUE + [{"id": "2", "text": TEXT.upper()},
                                   {"id": "3", "text": "I'm frustrated and want to cancel my subscription"}],
                          [], NOW)
        self.assertEqual(a["priority"], "Critical")
        self.assertTrue(a["escalate"])
        self.assertEqual(b["duplicate_of"], "T1")
        self.assertTrue(c["churn_signal"] and c["escalate"])
        self.assertEqual(c["sentiment"], "Frustrated")

    def test_graph_parity(self):
        try:
            import langgraph.graph
        except ImportError:
            self.skipTest("Optional graph dependencies")
        self.assertEqual(list(analyze(QUEUE, HISTORY, NOW)),
                         list(analyze(QUEUE, HISTORY, NOW, graph=True)))

    @patch.dict(os.environ, PILOT_TOKEN="synthetic-token-for-test-only")
    def test_api(self):
        try:
            from fastapi.testclient import TestClient
        except ImportError:
            self.skipTest("Optional API dependencies")
        from api.main import app
        client = TestClient(app)
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.post("/api/triage", json={}).status_code, 401)
        client.headers.update({"Authorization": "Bearer " + os.environ["PILOT_TOKEN"]})
        r = client.post("/api/triage", json={"tickets": QUEUE, "history": HISTORY})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers["cache-control"], "no-store")
        self.clean(r.text)
        for data in ({"tickets": QUEUE * 2}, {"email": MARK}, {"tickets": [dict(QUEUE[0], due_at=MARK)]}):
            bad = client.post("/api/triage", json=data)
            self.assertEqual(bad.status_code, 422)
            self.clean(bad.text)
