"""Retrieve evidence and calculate queue metrics locally."""
import argparse
import csv
import json
import math
import re
from datetime import datetime, timezone
from statistics import median


def read(path, required):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not required.issubset(fields):
            raise ValueError(f"{path} needs unique headers including {sorted(required)}")
        rows = []
        seen = set()
        for raw in reader:
            if None in raw or None in raw.values():
                raise ValueError(f"Incorrect field count on line {reader.line_num}")
            row = {k: v.strip() for k, v in raw.items()}
            if not all(row[k] for k in required) or row["id"] in seen:
                raise ValueError(f"Missing field or duplicate ID on line {reader.line_num}")
            seen.add(row["id"])
            rows.append(row)
        return rows


def instant(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Include a timezone offset on every timestamp")
    return dt


def lexical(queries, docs):
    def tokens(s):
        return set(re.findall(r"\w+", s.casefold())) - set(
            "a an the my our is are it to of on in for and i we have with can please".split())
    corpus = list(map(tokens, docs))
    for query in queries:
        q = tokens(query)
        yield [(i, len(q & d) / max(1, len(q | d))) for i, d in enumerate(corpus)]


def semantic(queries, docs, model_dir):
    import faiss
    import torch
    from transformers import AutoModel, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    model = AutoModel.from_pretrained(model_dir, local_files_only=True, use_safetensors=True)
    model.eval()

    @torch.inference_mode()
    def encode(texts):
        batch = tokenizer(texts, padding=True, truncation=True, max_length=256,
                          return_tensors="pt")
        mask = batch.attention_mask.unsqueeze(-1)
        hidden = model(**batch).last_hidden_state
        mean = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
        return torch.nn.functional.normalize(mean).contiguous().numpy()

    index = faiss.IndexFlatIP(model.config.hidden_size)
    for start in range(0, len(docs), 32):
        index.add(encode(docs[start:start + 32]))
    for start in range(0, len(queries), 32):
        scores, ids = index.search(encode(queries[start:start + 32]), min(12, len(docs)))
        for indices, values in zip(ids, scores):
            yield list(zip(indices.tolist(), values.tolist()))


def analyze(tickets, history, now, model_dir=None, threshold=None):
    if threshold is None:
        threshold = 0.55 if model_dir else 0.25
    if not 0 < threshold <= 1:
        raise ValueError("Threshold must be in (0, 1]")
    for item in history:
        if item.get("hours"):
            hours = float(item["hours"])
            if not math.isfinite(hours) or hours <= 0:
                raise ValueError(f"Invalid elapsed hours for {item['id']}")
    queries = [t["text"] for t in tickets]
    docs = [h["text"] for h in history]
    results = semantic(queries, docs, model_dir) if docs and model_dir else lexical(queries, docs)
    for ticket, hits in zip(tickets, results, strict=True):
        due = ticket.get("due_at")
        sla = "unknown" if not due else ("overdue" if instant(due) < now else "within SLA")
        matches = []
        for i, score in sorted(hits, key=lambda pair: -pair[1]):
            record = history[i]
            if record["id"] == ticket["id"] or score < threshold:
                continue
            matches.append(dict(record, score=round(score, 4)))
            if len(matches) == 5:
                break
        times = [float(m["hours"]) for m in matches if m.get("hours")]
        yield dict(id=ticket["id"], text=ticket["text"], sla=sla, evidence=matches,
                   timed_cases=len(times), median_hours=median(times) if len(times) >= 3 else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tickets")
    parser.add_argument("--history")
    parser.add_argument("--model-dir")
    parser.add_argument("--threshold", type=float)
    parser.add_argument("--as-of", type=instant, default=datetime.now(timezone.utc))
    args = parser.parse_args()
    try:
        tickets = read(args.tickets, {"id", "text"})
        if not tickets:
            raise ValueError("Empty queue")
        history = read(args.history, {"id", "text", "solution"}) if args.history else []
        rows = list(analyze(tickets, history, args.as_of, args.model_dir, args.threshold))
        print(json.dumps({"as_of": args.as_of.isoformat(), "tickets": rows}, indent=2))
    except (ValueError, OSError, csv.Error, ImportError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
