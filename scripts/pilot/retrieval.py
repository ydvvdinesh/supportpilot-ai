"""Retrieve evidence and calculate queue metrics locally."""
import csv
import re
from datetime import datetime



def read(path, required):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        fields = reader.fieldnames or []
        if len(set(fields)) != len(fields) or not required.issubset(fields):
            raise ValueError("Missing or duplicate CSV headers")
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
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise ValueError("Invalid date") from None
    if dt.tzinfo is None:
        raise ValueError("Include a timezone offset on every timestamp")
    return dt


def lexical(queries, docs):
    aliases = {
        "signin": "login", "passphrase": "password", "payments": "payment",
        "wifi": "internet", "photo": "avatar", "picture": "avatar",
        "edits": "changes", "syncing": "sync", "synchronization": "sync",
        "installing": "install", "installation": "install", "installer": "install",
        "crashes": "crash", "crashing": "crash", "fails": "failure", "failed": "failure",
        "billing": "bill", "charges": "charge", "charged": "charge"
    }
    stop = set("a an the my our is are it to of on in for and i we have with can please how do am great service frustrated".split())

    def tokens(s):
        text = re.sub(r"\b(?:log|sign)[ -]in\b", "login", s.casefold())
        text = re.sub(r"\bwi-fi\b", "wifi", text)
        return {aliases.get(w, w) for w in re.findall(r"\w+", text) if w not in stop}
    corpus = list(map(tokens, docs))
    for query in queries:
        q = tokens(query)
        yield [(i, len(q & d) / max(1, len(q | d))) for i, d in enumerate(corpus)]


def semantic(queries, docs, model_dir):
    import os
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    import subprocess, sys, io, json
    from pathlib import Path
    import numpy as np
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


    # Isolate FAISS from Torch because Windows builds can use conflicting OpenMP runtimes.
    def batches(texts):
        return np.vstack([encode(texts[i:i + 32]) for i in range(0, len(texts), 32)])

    from .context import PROTOTYPES, semantic_labels
    vectors = batches(queries)
    history = batches(docs) if docs else vectors[:0]
    prototypes = batches(list(PROTOTYPES.values()))
    labels = list(semantic_labels(vectors, prototypes))
    doc_labels = list(semantic_labels(history, prototypes))
    if not docs:
        return labels, doc_labels, [[] for _ in queries]
    buf = io.BytesIO()
    np.save(buf, history, allow_pickle=False)
    np.save(buf, vectors, allow_pickle=False)
    result = subprocess.run([sys.executable, str(Path(__file__).with_name("search.py"))],
                            input=buf.getvalue(), capture_output=True, check=True, timeout=180)
    return labels, doc_labels, json.loads(result.stdout)
