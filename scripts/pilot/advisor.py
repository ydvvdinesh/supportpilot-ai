"""Opt-in second opinion using only a fixed category vocabulary."""
import http.client
import json
import os


def advise(state, mode):
    if mode not in ("local", "cloud"):
        raise ValueError("Invalid provider")
    cloud = mode == "cloud"
    model = os.environ["PILOT_MODEL"]
    headers = {"Content-Type": "application/json"}
    if cloud:
        headers["Authorization"] = "Bearer " + os.environ["PILOT_MODEL_KEY"]
        client = http.client.HTTPSConnection("api.openai.com", timeout=20)
    else:
        client = http.client.HTTPConnection("127.0.0.1", 11434, timeout=20)
    prompt = ("Choose ROUTINE or SPECIALIST for this situation. Output only that word. "
              + state["summary"] + " " + state["reason"] + " " + state["sentiment"])
    body = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    try:
        client.request("POST", "/v1/chat/completions", json.dumps(body), headers)
        reply = client.getresponse()
        if reply.status != 200:
            return "Unavailable"
        value = json.loads(reply.read(65536))["choices"][0]["message"]["content"].strip()
        return value if value in {"ROUTINE", "SPECIALIST"} else "Review"
    except Exception:
        return "Unavailable"
    finally:
        client.close()
