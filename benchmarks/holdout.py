"""Additional frozen paraphrases, kept separate from the development templates."""
import sys
from evaluate import CASES, analyze, datetime, timezone

QUERIES = {
    "Access": ["The portal refuses my passphrase", "Reset link expired", "Two-factor prompt loops"],
    "Payments": ["My bank shows the same transaction twice", "Can I get a receipt?", "Payment went through twice"],
    "Sync": ["The phone still has yesterday's notes", "My files differ across devices", "Nothing syncs anymore"],
    "Network": ["Server unreachable on mobile broadband", "The internet drops every few seconds", "Lost connectivity again"],
    "Setup": ["The patch won't apply", "Package wizard hangs", "Installation stalls at the end"],
    "Profile": ["Where can I edit my bio?", "Change my public nickname", "How do I crop the avatar?"],
    "Retention": ["Please terminate my subscription", "I would like to stop renewing", "Please cancel at the next cycle"],
    "Technical": ["The dashboard is unresponsive", "Application closes on startup", "It crashes when exporting"],
    "General": ["Could an operator contact me?", "Question about your service", "Can you help today?"],
}

if __name__ == "__main__":
    history = [dict(id=k, text=v[0], solution="Review") for k, v in CASES.items() if v[0]]
    keys = [k for k in QUERIES for _ in QUERIES[k]]
    queue = [dict(id=str(i), text=x) for i, x in enumerate(x for group in QUERIES.values() for x in group)]
    rows = list(analyze(queue, history, datetime.now(timezone.utc), sys.argv[1] if len(sys.argv)>1 else None))
    print("Holdout routing", sum(r["team"] == k for r, k in zip(rows, keys, strict=True)), "/", len(keys))
