"""Local policy agents. Never interpolate input into generated wording."""
import re

# Department, high signal phrases, issue label and a safe follow-up.
TOPICS = {
    "Access": (r"login|log in|sign in|locked out|password|two.factor|unauthorized access",
               "Account access issue", "Which sign-in step fails? Please omit any codes or passwords."),
    "Payments": (r"checkout|payment|charged|invoice|billing|refund|card declined",
                 "Payment or billing issue", "Please confirm whether the problem occurs before or after checkout."),
    "Sync": (r"sync\w*|never appear|missing changes|out of date|changes.*device",
             "Changes missing across devices", "Please check whether both devices use the same workspace."),
    "Network": (r"connection|internet|wi.fi|offline|network|timeout",
                "Connectivity problem", "Can other applications connect on the same network?"),
    "Setup": (r"install\w*|setup|upgrade|update failed",
              "Installation or update issue", "Which installation step fails and on which operating system?"),
    "Profile": (r"avatar|profile|display name",
                "Profile settings question", "Are you using the web or mobile app?"),
    "Retention": (r"cancel\w*|unsubscribe|switch provider|close my account",
                  "Cancellation request", "Would you like help reviewing the cancellation steps?"),
    "Technical": (r"crash\w*|outage|down|error|data loss|broken",
                  "Service disruption", "Which part of the service is affected?"),
    "General": (r"(?!)", "Request needs clarification", "What were you trying to do when the issue occurred?")
}

GUIDANCE = {
    "provider status": "Please check the payment provider's status page for an incident.",
    "same workspace": "Please check whether both devices use the same workspace.",
    "network permissions": "Please check the app's network permissions.",
    "app version": "Which version of the app are you using?"
}


def classify(text):
    return next((k for k, (pattern, *_) in TOPICS.items()
                 if re.search(r"\b(?:" + pattern + r")\b", text)), "General")


def signals(text):
    text = " ".join(text.casefold().split())
    return dict(team=classify(text),
                broad=bool(re.search(r"all users|every customer|everyone|company.wide|all customers", text)),
                blocked=bool(re.search(r"fail|block|cannot|can.t|unable|outage|down\b|locked out|crash", text)),
                danger=bool(re.search(r"data loss|lost all|unauthorized access|account hacked|data breach", text)),
                unhappy=bool(re.search(r"angry|frustrat|ridiculous|furious|terrible|fed up", text)),
                leaving=bool(re.search(r"\bcancel my (plan|subscription|account)|switch provider|leaving you|unsubscribe", text)),
                question=text.startswith(("how ", "where ", "can i ")))


def summarize(s):
    scope = "Multiple users affected" if s["broad"] else "Scope unconfirmed"
    return {"summary": TOPICS[s["team"]][1] + ". " + scope + "."}


def sentiment(s):
    return {"sentiment": "Frustrated" if s["unhappy"] else "Unclear",
            "churn_signal": s["leaving"]}


def prioritize(s):
    if s["danger"] or (s["broad"] and s["blocked"]):
        return {"priority": "Critical", "reason": "Possible data incident or widespread blocker"}
    if s["blocked"]:
        return {"priority": "High", "reason": "Blocked workflow"}
    if s["question"]:
        return {"priority": "Low", "reason": "Information request"}
    return {"priority": "Medium", "reason": "Impact needs confirmation"}


def escalate(s):
    return {"escalate": s["priority"] == "Critical" or s["sla"] == "overdue"
            or s["churn_signal"] or s["team"] == "General"}


def action(s):
    if s["danger"]:
        return {"action": "Please pause further changes while a specialist reviews the issue."}
    return {"action": GUIDANCE.get(s["guide"], TOPICS[s["team"]][2])}


def respond(s):
    intro = "I'm sorry for the disruption." if s["blocked"] or s["unhappy"] else "Thanks for reaching out."
    return {"draft": intro + " " + s["action"]}


def quality(s):
    if s["action"] not in [v[2] for v in TOPICS.values()] + list(GUIDANCE.values()) and not s["danger"]:
        raise ValueError("Unapproved action")
    if s["draft"] != respond(s)["draft"] or (s["median_hours"] is not None and s["timed_cases"] < 3):
        raise ValueError("Unsupported response")
    return {"review": "Specialist review" if s["escalate"] else "Review before sending"}
