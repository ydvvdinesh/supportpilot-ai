"""Resolve contrast, negation and impact locally before passing fixed signals onward."""
import re

PROTOTYPES = {
    "Access": "I cannot authenticate. Sign in credentials, account recovery and verification code.",
    "Payments": "Billing issue. Payment card declined, duplicate charge on bill, refund and invoice.",
    "Sync": "Files and edits missing across devices. Synchronization between phone and laptop.",
    "Network": "Internet access drops, unstable WiFi and server connection timed out.",
    "Setup": "Software installation failed. Unable to upgrade to the latest version.",
    "Profile": "Edit account profile: picture, name, avatar and personal settings.",
    "Retention": "End my membership, cancel subscription, close account, stop renewing.",
    "Technical": "Software crashes or freezes. Blank screen, bug, service outage or launch error.",
}


def focus(text):
    text = " ".join(text.casefold().replace("’", "'").split())
    text = re.sub(r"\b(?:do not|don't|never|not going to|no need to) (?:want to )?(?:cancel|unsubscribe|switch provider)\b",
                  "keep", text)
    text = re.sub(r"\bnot (?:everyone|all (?:users|customers))\b", "some people", text)
    text = re.sub(r"\b(?:no|without|not) (?:data loss|data breach|outage|unauthorized access|angry|frustrated|furious|blocked)\b", "", text)
    return text.strip(" .,!")


def route(text, topics):
    # Prefer the unresolved request after contrast markers to earlier background.
    for part in reversed(re.split(r"\b(?:but|however|instead|although now)\b|[.;!?]", text)):
        part = re.sub(r"\b(?:after|since) (?:log(?:ging)? in|login|signing in)\b", "", part)
        if re.search(r"\b(?:works now|is fixed|is resolved|working again)\b", part):
            continue
        for name, (pattern, *_) in topics.items():
            if re.search(r"\b(?:" + pattern + r")\b", part):
                return name
    return "General"


def semantic_labels(embeddings, prototypes):
    """Use normalized sentence vectors. Abstain when examples are too close."""
    labels = list(PROTOTYPES)
    for scores in embeddings @ prototypes.T:
        winner, runner = scores.argsort()[-2:][::-1]
        strength = scores[winner]
        margin = strength - scores[runner]
        yield labels[winner] if strength >= 0.38 and margin >= 0.055 else None


def infer(text, topics, suggestion=None):
    text = focus(text)
    team = route(text, topics)
    if team == "General" and suggestion and "works now" not in text:
        team = suggestion
    broad = re.search(r"\b(?:all users|every customer|everyone|company.wide|all customers|entire (?:team|company)|nobody|no one)\b", text)
    blocked = re.search(r"\b(?:fail\w*|block\w*|cannot|can't|unable|outage|down|locked out|crash\w*|frozen|hangs|stuck)\b", text)
    danger = re.search(r"\b(?:data loss|lost all|unauthorized access|account hacked|data breach)\b", text)
    unhappy = re.search(r"\b(?:angry|frustrat\w*|ridiculous|furious|terrible|fed up|disappointed|unacceptable|annoyed)\b", text)
    happy = re.search(r"\b(?:excellent|great service|very helpful|love it|fantastic|delighted|grateful)\b", text)
    leaving = re.search(r"\b(?:cancel my (?:plan|subscription|account)|switch provider|leaving you|unsubscribe|end my membership|close my account)\b", text)
    return dict(team=team, broad=bool(broad), blocked=bool(blocked), danger=bool(danger),
                unhappy=bool(unhappy), happy=bool(happy), leaving=bool(leaving),
                question=bool(re.search(r"(?:^|[.!?] )(?:how |where |can i |could you )", text)))
