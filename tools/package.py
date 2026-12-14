"""Build a reproducible, allowlisted Community skill and exercise the extracted ZIP."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
FILES = ["SKILL.md", "LICENSE", "agents/openai.yaml", "requirements.txt",
         "requirements-extra.txt", "assets/queue.csv", "assets/history.csv", "assets/knowledge.csv", "scripts/triage.py"]
FILES += ["scripts/pilot/" + name + ".py" for name in
          "__init__ advisor agents context knowledge reports retrieval search workflow".split()]


def build(path):
    with ZipFile(path, "w") as archive:
        for name in FILES:
            data = (ROOT / name).read_bytes().replace(b"\r\n", b"\n")
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    with tempfile.TemporaryDirectory() as tmp, ZipFile(path) as archive:
        if archive.testzip() or archive.namelist() != FILES:
            raise ValueError("Bad archive")
        archive.extractall(tmp)
        raw = subprocess.check_output([sys.executable, "-S", "scripts/triage.py", "assets/queue.csv",
                                       "--history", "assets/history.csv", "--knowledge", "assets/knowledge.csv", "--as-of", "2026-01-15T09:00:00Z"],
                                      cwd=tmp)
        rows = json.loads(raw)["tickets"]
        if len(rows) != 3 or rows[0]["knowledge"] != "K1" or rows[0]["median_hours"] != 4 or rows[0]["sla"] != "overdue":
            raise ValueError("Unexpected demo results")
    print("Verified", path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    build(parser.parse_args().file)
