import unittest
import tempfile
from pathlib import Path
from scripts.triage import analyze, instant, read

NOW = instant("2026-01-15T09:00:00Z")


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.queue = read("assets/queue.csv", {"id", "text"})
        self.history = read("assets/history.csv", {"id", "text", "solution"})

    def test_queue(self):
        a, b, c = analyze(self.queue, self.history, NOW)
        self.assertEqual([a["sla"], b["sla"], c["sla"]], ["overdue", "unknown", "within SLA"])
        self.assertEqual(a["median_hours"], 4)
        self.assertEqual(b["evidence"], [])
        self.assertIsNone(b["median_hours"])

    def test_excludes_self_and_sparse_samples(self):
        self.queue[0]["id"] = "R1"
        a = next(analyze(self.queue, self.history, NOW))
        self.assertEqual(a["timed_cases"], 2)
        self.assertIsNone(a["median_hours"])

    def test_unknown_history(self):
        self.assertFalse(next(analyze(self.queue, [], NOW))["evidence"])

    def test_reject_naive_time(self):
        with self.assertRaises(ValueError):
            instant("2026-01-01T00:00:00")

    def test_bad_durations(self):
        for hours in ("nan", "-1", "inf", "yesterday"):
            self.history[0]["hours"] = hours
            with self.assertRaises(ValueError):
                list(analyze(self.queue, self.history, NOW))

    def test_duplicate_id(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "queue.csv"
            path.write_text("id,text\nA,one\nA,two\n")
            with self.assertRaises(ValueError):
                read(path, {"id", "text"})
