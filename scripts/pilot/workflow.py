"""Reduce private inputs locally before any optional orchestration."""
import math
from statistics import median

from . import agents as a
from .knowledge import Knowledge
from .retrieval import instant, lexical, semantic


def predict(state):
    hours = state["durations"]
    return {"timed_cases": len(hours), "median_hours": median(hours) if len(hours) >= 3 else None}


STAGES = [a.summarize, a.sentiment, a.prioritize, predict, a.escalate, a.action, a.respond, a.quality]


def compile_graph():
    from langgraph.graph import END, START, StateGraph

    pipeline = StateGraph(dict)
    previous = START
    for stage in STAGES:
        def run(state, fn=stage):
            return {**state, **fn(state)}
        pipeline.add_node(stage.__name__, run)
        pipeline.add_edge(previous, stage.__name__)
        previous = stage.__name__
    pipeline.add_edge(previous, END)
    return pipeline.compile()


def duration(record):
    if not record.get("hours"):
        return None
    try:
        value = float(record["hours"])
    except (ValueError, TypeError):
        raise ValueError("Invalid hours") from None
    if not math.isfinite(value) or not 0 < value <= 87600:
        raise ValueError("Invalid hours")
    return value


def evidence(hits, history, doc_teams, ticket, threshold, team):
    sources, times, guide = [], [], ""
    allowed = {"Payments": "provider status", "Sync": "same workspace",
               "Network": "network permissions", "Setup": "app version"}.get(team)
    for i, score in sorted(hits, key=lambda hit: -hit[1]):
        item = history[i]
        if item["id"] == ticket["id"] or not score >= threshold:
            continue
        if doc_teams[i] != team or team == "General":
            continue
        sources.append({"source": f"H{i+1}", "score": round(score, 3)})
        if duration(item):
            times.append(duration(item))
        if allowed and allowed in item["solution"].casefold():
            guide = allowed
        if len(sources) == 5:
            break
    return dict(evidence=sources, durations=times, guide=guide)


def analyze(tickets, history, now, model_dir=None, threshold=None, *, graph=False, advisor=None, knowledge=()):
    if threshold is None:
        threshold = 0.55 if model_dir else 0.25
    if not 0 < threshold <= 1 or now.tzinfo is None:
        raise ValueError("Invalid threshold or clock")
    for record in history:
        duration(record)
    for group in (tickets, history):
        if len({r["id"].strip() for r in group}) != len(group) or any(
                not r["id"].strip() or not r["text"].strip() for r in group):
            raise ValueError("Missing fields or duplicate IDs")
    kb = Knowledge(knowledge)
    queries = [t["text"] for t in tickets]
    docs = [h["text"] for h in history]
    if not queries:
        return
    if model_dir:
        labels, doc_labels, results = semantic(queries, docs, model_dir)
    else:
        labels, doc_labels = [None] * len(queries), [None] * len(docs)
        results = lexical(queries, docs)
    doc_teams = [a.signals(text, hint)["team"] for text, hint in zip(docs, doc_labels, strict=True)]
    runner = compile_graph() if graph else None
    seen = {}
    for n, (ticket, hits) in enumerate(zip(tickets, results, strict=True), 1):
        state = a.signals(ticket["text"], labels[n-1])
        article = kb.match(ticket["text"], state["team"])
        if article:
            state["team"] = article[0]
        due = ticket.get("due_at")
        state["sla"] = "unknown" if not due else ("overdue" if instant(due) < now else "within SLA")
        state.update(evidence(hits, history, doc_teams, ticket, threshold, state["team"]))
        if article and article[1] != "default":
            state["guide"] = article[1]
        if runner:
            from langsmith import tracing_context
            with tracing_context(enabled=False):
                state = runner.invoke(state)
        else:
            for stage in STAGES:
                state.update(stage(state))
        key = " ".join(ticket["text"].casefold().split())
        alias = f"T{n}"
        out = {k: state[k] for k in ("summary", "team", "sentiment", "priority", "reason", "sla",
                                     "timed_cases", "median_hours", "escalate", "churn_signal",
                                     "action", "draft", "review", "evidence")}
        out.update(knowledge=article[2] if article else None,
                   knowledge_score=article[3] if article else None)
        out.update(id=alias, duplicate_of=seen.get(key))
        seen.setdefault(key, alias)
        if advisor:
            from .advisor import advise
            out["second_opinion"] = advise(state, advisor)
        yield out
