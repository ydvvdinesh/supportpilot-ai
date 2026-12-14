# SupportPilot AI

Turn a support queue into a prioritized review list and draft replies. The host agent reads [SKILL.md](SKILL.md) and handles language, routing and recommendations. The Python helper calculates deadlines, retrieves evidence and reports elapsed time statistics. It produces JSON and never sends email.

## Try the synthetic queue

From this directory with Python 3.11 or 3.12, run

```sh
python scripts/triage.py assets/queue.csv --history assets/history.csv --as-of 2026-01-15T09:00:00Z
python -m unittest discover -s tests -v
```

Q1 is overdue. Its three matching cases took 2, 4 and 9 hours, so the median is 4 hours. Q2 has no supplied deadline. Q3 is within its deadline. Neither Q2 nor Q3 has enough data for an estimate.

For a complete draft workflow, give a file-capable agent this prompt

> Follow SKILL.md to triage assets/queue.csv against assets/history.csv as of 2026-01-15T09:00:00Z. Show overdue cases first and draft one reply per ticket for my review.

## Bring your own data

Use UTF-8 CSV with unique IDs. Include only open cases in the queue and resolved cases in the history. Use the example headers. Omit due_at or hours when unknown. A resolution date alone cannot establish elapsed hours. The script includes ticket text and matching history in its output. Minimize the fields provided and check your host agent's data handling before using customer data.

Default search uses word overlap and needs no extra packages. For optional semantic search, create a virtual environment, install with `python -m pip install -r requirements.txt` and supply `--model-dir PATH` pointing to a local sentence-transformers/all-MiniLM-L6-v2 snapshot containing tokenizer files, config.json and model.safetensors. Weights are excluded from the ZIP. FAISS builds an in-memory index each run. Semantic search uses the first 256 tokens of each input.

The helper returns up to five candidates. Tune `--threshold` on known examples before relying on matches. Defaults are 0.25 for word overlap and 0.55 for cosine similarity. Review cited cases before using their solutions. The median describes past cases and carries no service guarantee.
