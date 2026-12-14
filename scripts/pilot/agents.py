"""Local policy agents. Never interpolate input into generated wording."""
from .context import focus, infer, route

# Department, high signal phrases, issue label and a safe follow-up.
TOPICS = {
    "Access": (r"credentials|verification code|login|log in|sign in|locked out|password|two.factor|unauthorized access",
               "Account access issue", "Which sign-in step fails? Please omit any codes or passwords."),
    "Payments": (r"bill|debited|checkout|payment|charged|invoice|billing|refund|card declined",
                 "Payment or billing issue", "Please confirm whether the problem occurs before or after checkout."),
    "Sync": (r"sync\w*|changes missing|different versions|never appear|missing changes|out of date|changes.*device",
             "Changes missing across devices", "Please check whether both devices use the same workspace."),
    "Network": (r"disconnect\w*|connection|internet|wi.fi|offline|network|timeout",
                "Connectivity problem", "Can other applications connect on the same network?"),
    "Setup": (r"install\w*|setup|upgrade|update failed",
              "Installation or update issue", "Which installation step fails and on which operating system?"),
    "Profile": (r"picture|avatar|profile|display name",
                "Profile settings question", "Are you using the web or mobile app?"),
    "Retention": (r"(?:stop|end) my (?:plan|membership)|cancel\w*|unsubscribe|switch provider|close my account",
                  "Cancellation request", "Would you like help reviewing the cancellation steps?"),
    "Technical": (r"frozen|white screen|crash\w*|outage|down|error|data loss|broken",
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
    return route(focus(text), TOPICS)


def signals(text, suggestion=None):
    return infer(text, TOPICS, suggestion)


def summarize(s):
    scope = "Multiple users affected" if s["broad"] else "Scope unconfirmed"
    return {"summary": TOPICS[s["team"]][1] + ". " + scope + "."}


def sentiment(s):
    return {"sentiment": "Frustrated" if s["unhappy"] else "Positive" if s["happy"] else "Unclear",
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
    if s["danger"]:
        intro = "I'm sorry this happened. Please keep account details private."
    elif s["unhappy"]:
        intro = "I'm sorry this has been frustrating."
    elif s["happy"] and not s["blocked"]:
        intro = "Thanks for the kind feedback."
    if s["broad"] and s["blocked"] and not s["danger"]:
        intro += " I understand this affects multiple people."
    return {"draft": intro + " " + s["action"]}


def quality(s):
    if s["action"] not in [v[2] for v in TOPICS.values()] + list(GUIDANCE.values()) and not s["danger"]:
        raise ValueError("Unapproved action")
    if s["draft"] != respond(s)["draft"] or (s["median_hours"] is not None and s["timed_cases"] < 3):
        raise ValueError("Unsupported response")
    return {"review": "Specialist review" if s["escalate"] else "Review before sending"}
