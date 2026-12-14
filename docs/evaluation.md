# Release evaluation · v0.2.0

All inputs are synthetic English examples. Development cases were available while improving the rules. They demonstrate regression behavior, not a production accuracy estimate.

| Measurement | Prior version | Current default | Current with MiniLM |
|---|---:|---:|---:|
| Development routing | 96/135 | 135/135 | 135/135 |
| Development sentiment | 90/135 | 135/135 | 135/135 |
| Separate paraphrase routing | 11/27 | 11/27 | 21/27 |
| Correct topic among returned first hits | 22/22 | 25/25 | 46/46 |
| Correct first hit across eligible cases | 22/120 | 25/120 | 46/120 |

The prior column uses the default pipeline at b291d9f. Its optional semantic retrieval returned 40 correct first hits among 42 responses, covering 40 of 120 eligible cases. The new model-assisted workflow still missed 74 eligible queries. Always allow abstention. Do not use a topic match alone to prescribe a fix.

## Method and limitations

The development set combines 45 underlying messages across nine queues with three tone prefixes. Several examples share words with the router. Each historical topic has one reference. General questions have no relevant record. A hit means the source topic matches the label after filtering. This metric does not measure solution correctness. The separate 27 paraphrases cover three examples per queue without the tone prefixes. Model routing uses a local all-MiniLM-L6-v2 snapshot, normalized vectors and a minimum similarity and margin for unresolved topics.

Run from the project root.

    python benchmarks/evaluate.py
    python benchmarks/holdout.py
    python benchmarks/evaluate.py PATH_TO_MINILM
    python benchmarks/holdout.py PATH_TO_MINILM

Sentiment can miss sarcasm. Negation handling covers common phrases only. Response wording is constrained in Python. A host agent can adapt it using projected signals. Neither a resolution-time guarantee nor autonomous sending is supported.
