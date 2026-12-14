"""Rank local examples using corpus-weighted words and character trigrams."""
from collections import Counter
from math import log, sqrt
import re

from .agents import TOPICS

ACTIONS = {"Payments": "provider status", "Setup": "app version",
           "Network": "network permissions", "Sync": "same workspace"}
STOP = set("i a an the my and or with are how to on do for me is it can please this of in".split())


def features(text):
    tokens = set(re.findall(r"\w+", text.casefold())) - STOP
    grams = {"#" + w[i:i+3] for w in tokens if len(w) >= 5 for i in range(len(w)-2)}
    return {**dict.fromkeys(tokens, 1.0), **dict.fromkeys(grams, 0.24)}


class Knowledge:
    def __init__(self, examples):
        self.records = []
        counts = Counter()
        for item in examples:
            team, action = item["team"], item["action"]
            if team not in TOPICS or team == "General" or (
                    action != "default" and action != ACTIONS.get(team)):
                raise ValueError("Unknown team or action")
            terms = features(item["text"])
            if not terms:
                raise ValueError("Empty knowledge example")
            counts.update(terms.keys())
            self.records.append((team, action, terms))
        self.weights = {k: 1 + log((len(examples)+1)/(v+1)) for k, v in counts.items()}

    def vector(self, terms):
        weighted = {k: v*self.weights.get(k, 1) for k, v in terms.items()}
        size = sqrt(sum(v*v for v in weighted.values())) or 1
        return {k: v/size for k, v in weighted.items()}

    def match(self, text, team):
        query = self.vector(features(text))
        ranked = []
        for n, (candidate, action, terms) in enumerate(self.records, 1):
            if team not in ("General", candidate):
                continue
            overlap = terms.keys() & query.keys()
            shared = sum(not k.startswith("#") for k in overlap)
            if shared < 2 and terms.keys() != query.keys():
                continue
            example = self.vector(terms)
            score = sum(query[k]*example[k] for k in sorted(overlap))
            if score >= 0.55:
                ranked.append((score, candidate, action, n))
        if not ranked:
            return None
        score, topic, action, index = max(ranked)
        if any(score - other < 0.08 and (other_team, other_action) != (topic, action)
               for other, other_team, other_action, _ in ranked):
            return None
        return topic, action, f"K{index}", round(score, 3)
