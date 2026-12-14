import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts.pilot import analyze

TOKEN = "development-only-synthetic-token"
CASE = {"id": "CANARY", "text": "Checkout fails for every customer CANARY"}
NOW = datetime.now(timezone.utc)


class KnowledgeTests(unittest.TestCase):
    def test_unknown_topic_and_timing(self):
        kb = [dict(text="Portal rejects passphrase", team="Access", action="default")]
        result = next(analyze([dict(CASE, text="Portal rejects passphrase again")], [], NOW, knowledge=kb))
        self.assertEqual(result["team"], "Access")
        self.assertEqual(result["knowledge"], "K1")
        self.assertIsNone(result["median_hours"])
        self.assertFalse(result["evidence"])

    def test_conflict_and_unapproved_action(self):
        a = dict(text="Portal rejects passphrase", team="Access", action="default")
        row = dict(CASE, text=a["text"])
        result = next(analyze([row], [], NOW, knowledge=[a, dict(a, team="Technical")]))
        self.assertIsNone(result["knowledge"])
        with self.assertRaises(ValueError):
            next(analyze([row], [], NOW, knowledge=[dict(a, action="CANARY")]))


class Desk(unittest.TestCase):
    def setUp(self):
        try:
            from fastapi.testclient import TestClient
        except ImportError:
            self.skipTest("Install the web dependencies")
        from api import main
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "private.db"
        self.enterContext(patch.dict(os.environ, PILOT_TOKEN=TOKEN, PILOT_KB="assets/knowledge.csv"))
        self.main = main
        self.store = main.Workspace(self.path)
        self.addCleanup(self.store.db.close)
        self.enterContext(patch.object(main, "store", self.store))
        self.client = self.enterContext(TestClient(main.app))
        self.client.headers["Authorization"] = "Bearer " + TOKEN

    def add(self):
        data = {"tickets": [CASE, dict(CASE, id="B")],
                "history_csv": "id,text,solution,hours\nA,Checkout fails for every customer,CANARY,2"}
        result = self.client.post("/api/inbox", json=data)
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("CANARY", result.text)
        return result.json()["tickets"]

    def test_sanitized_storage(self):
        second, first = self.add()
        self.assertEqual(second["duplicate_of"], first["id"])
        self.assertEqual(first["knowledge"], "K1")
        self.assertEqual(first["timed_cases"], 1)
        self.assertNotIn(b"CANARY", self.path.read_bytes())
        reopened = self.main.Workspace(self.path)
        self.addCleanup(reopened.db.close)
        self.assertEqual(len(reopened.snapshot()["tickets"]), 2)

    def test_lifecycle(self):
        self.add()
        url = "/api/inbox/1"
        def change(version, **fields):
            return self.client.patch(url, json=dict(version=version, **fields))
        self.assertEqual(change(1, status="Resolved").status_code, 422)
        self.assertEqual(change(1, owner="Desk A", reviewed=True, status="Resolved").status_code, 200)
        self.assertEqual(change(1, owner="Desk B").status_code, 409)
        result = change(2, status="In progress").json()["tickets"][-1]
        self.assertIsNone(result["closed"])
        self.assertTrue(result["escalate"])
        self.assertEqual(result["version"], 3)
        self.assertEqual(change(3, owner="CANARY").status_code, 422)

    def test_deadline(self):
        row = dict(CASE, text="How can I change my avatar?", due_at="2020-01-01T00:00:00Z")
        result = self.client.post("/api/inbox", json={"tickets":[row]}).json()["tickets"][0]
        self.assertTrue(result["escalate"])
        self.assertEqual(result["sla"], "overdue")

    def test_unauthorized(self):
        self.client.headers.clear()
        for method, path in [("GET",""), ("POST",""), ("PATCH","/1")]:
            result = self.client.request(method, "/api/inbox"+path)
            self.assertEqual(result.status_code, 401)
        self.assertEqual(self.client.get("/private.db").status_code, 404)

    def test_atomic_reject(self):
        result = self.client.post("/api/inbox", json={"tickets":[CASE,dict(CASE,id="B",due_at="CANARY")]})
        self.assertEqual(result.status_code, 422)
        self.assertNotIn("CANARY", result.text)
        self.assertFalse(self.store.snapshot()["tickets"])
