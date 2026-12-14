"""Reproducible synthetic development set. No customer input or external calls."""
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.pilot import analyze

# One historical reference and five distinct queries per topic.
CASES = {
    "Access": ["I cannot log in to my account", "Login keeps looping", "Cannot sign in",
               "Forgot my credentials", "Locked out again", "My verification code never arrived"],
    "Payments": ["Checkout fails when paying by card", "Checkout fails on mobile",
                 "My bill is double", "I was charged twice", "Card declined at checkout",
                 "Login works but I need a refund"],
    "Sync": ["Edits fail to sync between devices", "Notes never appear on my tablet",
             "My edits do not sync", "Laptop changes missing on mobile", "Sync is delayed",
             "Desktop and phone show different versions"],
    "Network": ["The internet connection drops", "Internet connection drops every hour",
                "Offline despite wifi", "The connection drops", "Frequent timeout",
                "The app disconnects repeatedly"],
    "Setup": ["I cannot install the update", "Failed to install the update",
              "The installer stops at 80 percent", "Setup hangs", "Unable to upgrade",
              "My update failed on Windows"],
    "Profile": ["How can I change my avatar", "Where can I change my avatar",
                "Edit my display name", "My profile is blank", "Replace my picture",
                "Change profile photo after login"],
    "Retention": ["I want to cancel my subscription", "How do I cancel my subscription",
                  "Close my account", "Stop my membership", "Please unsubscribe me",
                  "I want to end my plan"],
    "Technical": ["App crashes during launch", "App crashes at launch",
                  "App frozen after launch", "The service is down", "White screen on startup",
                  "Unexpected error on launch"],
    "General": ["", "Hello there", "Help me please", "Is anyone here",
                "I need advice", "Where do I start"],
}
TONES = [("", "Unclear"), ("I am frustrated. ", "Frustrated"), ("Great service! ", "Positive")]


def evaluate(model=None):
    history = [dict(id=k, text=v[0], solution="Review") for k, v in CASES.items() if v[0]]
    truth = [(team, tone, prefix + message) for team, cases in CASES.items()
             for message in cases[1:] for prefix, tone in TONES]
    queue = [dict(id=str(i), text=row[2]) for i, row in enumerate(truth)]
    rows = list(analyze(queue, history, datetime.now(timezone.utc), model_dir=model))
    route = mood = hits = returned = eligible = 0
    for (team, tone, _), row in zip(truth, rows, strict=True):
        route += row["team"] == team
        mood += row["sentiment"] == tone
        eligible += team != "General"
        if row["evidence"]:
            returned += 1
            source = row["evidence"][0]["source"]
            if source.startswith("H"):
                hits += history[int(source[1:]) - 1]["id"] == team
    return {"routing": (route, len(rows)), "sentiment": (mood, len(rows)),
            "top_topic_precision": (hits, returned), "topic_coverage": (hits, eligible)}


if __name__ == "__main__":
    print(evaluate(sys.argv[1] if len(sys.argv) > 1 else None))
