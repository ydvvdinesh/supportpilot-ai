"""In-memory FAISS worker receiving normalized matrices through a private pipe."""
import io
import json
import sys


def main():
    import faiss
    import numpy as np

    stream = io.BytesIO(sys.stdin.buffer.read())
    history = np.load(stream, allow_pickle=False)
    queries = np.load(stream, allow_pickle=False)
    index = faiss.IndexFlatIP(history.shape[1])
    index.add(history)
    scores, ids = index.search(queries, min(12, len(history)))
    print(json.dumps([list(zip(i, s)) for i, s in zip(ids.tolist(), scores.tolist())]))


if __name__ == "__main__":
    main()
