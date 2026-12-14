"""Store only the controlled projection. A token grants access to one local queue."""
import json
import sqlite3
from datetime import datetime, timezone
from threading import RLock

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

from scripts.pilot import instant


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    version: int = Field(ge=1)
    status: Literal["New", "In progress", "Waiting", "Resolved"] | None = None
    owner: Literal["Unassigned", "Desk A", "Desk B", "Desk C", "Specialist"] | None = None
    reviewed: bool | None = None


class Conflict(Exception):
    pass


class Workspace:
    def __init__(self, path=":memory:"):
        self.persistent = path != ":memory:"
        self.lock = RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("""CREATE TABLE IF NOT EXISTS cases (
            number INTEGER PRIMARY KEY AUTOINCREMENT,
            version INTEGER NOT NULL,
            record TEXT NOT NULL)""")

    def add(self, rows, deadlines):
        now = datetime.now(timezone.utc).isoformat()
        aliases = {}
        with self.lock, self.db:
            for row, due in zip(rows, deadlines, strict=True):
                key = self.db.execute("INSERT INTO cases(version, record) VALUES (1,'{}')").lastrowid
                aliases[row["id"]] = key
                record = dict(row, id=key, duplicate_of=aliases.get(row["duplicate_of"]),
                              status="New", owner="Unassigned", reviewed=False, version=1,
                              due=instant(due).astimezone(timezone.utc).isoformat() if due else None,
                              created=now, closed=None, events=[["Created", now]])
                self.db.execute("UPDATE cases SET record=? WHERE number=?", (json.dumps(record), key))
        return list(aliases.values())

    def change(self, number, patch):
        with self.lock, self.db:
            found = self.db.execute("SELECT record FROM cases WHERE number=?", (number,)).fetchone()
            if not found:
                raise KeyError()
            row = json.loads(found[0])
            if row["version"] != patch.version:
                raise Conflict()
            now = datetime.now(timezone.utc).isoformat()
            for field in ("owner", "reviewed", "status"):
                value = getattr(patch, field)
                if value is None or row[field] == value:
                    continue
                if field == "status":
                    if value == "Resolved" and (not row["reviewed"] or row["owner"] == "Unassigned"):
                        raise ValueError()
                    row["closed"] = now if value == "Resolved" else None
                row[field] = value
                event = ("Draft reviewed" if value else "Review reset") if field == "reviewed" else value
                row["events"].append([event, now])
            if row["status"] == "Resolved" and (not row["reviewed"] or row["owner"] == "Unassigned"):
                raise ValueError()
            row["events"] = row["events"][-25:]
            row["version"] += 1
            changed = self.db.execute("UPDATE cases SET record=?, version=? WHERE number=? AND version=?",
                                      (json.dumps(row), row["version"], number, patch.version))
            if not changed.rowcount:
                raise Conflict()

    def snapshot(self):
        with self.lock:
            rows = [json.loads(item[0]) for item in self.db.execute("SELECT record FROM cases ORDER BY number DESC")]
        now = datetime.now(timezone.utc)
        for row in rows:
            end = instant(row["closed"]) if row["closed"] else now
            if row["due"]:
                row["sla"] = "overdue" if instant(row["due"]) < end else "within SLA"
            row["escalate"] = not row["closed"] and (row["escalate"] or row["sla"] == "overdue")
            row["review"] = "Reviewed" if row["reviewed"] else (
                "Specialist review" if row["escalate"] else "Review before sending")
        return {"tickets": rows, "persistent": self.persistent}
