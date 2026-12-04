"""One-time diagnostic for the FOCUS AI live preview's Orchestrator connection.

Run from C:\\Focus Application\\Backend in the terminal that has PERPLEXITY_API_KEY set:
    python focusai_orchestrator_check.py

It sends four tiny requests and prints each HTTP status plus a short excerpt of the
reply. It never prints the key, and it doesn't touch sliders, history, or the app.
"""

import importlib.util
import json
import os
import pathlib
import sys
import urllib.request
from urllib.error import HTTPError, URLError

URL = "https://api.perplexity.ai/orchestrator/v1/chat/completions"
CHECKIN = (
    "I'm exhausted today. I still need to send the invoice by Friday at 3 p.m., "
    "but I can't send it until Sam gives me the purchase order number."
)

key = os.environ.get("PERPLEXITY_API_KEY", "")
if not key.strip():
    sys.exit("PERPLEXITY_API_KEY isn't set in this terminal.")
print(f"Key: {len(key)} characters, "
      f"{'has' if key != key.strip() else 'no'} leading/trailing spaces, "
      f"{'ASCII only' if key.isascii() else 'contains non-ASCII characters'}, "
      f"{'no' if key.strip().isprintable() else 'HAS'} hidden control characters, "
      f"starts with {key.strip()[:5]!r}")
key = key.strip()

preview_path = pathlib.Path("app") / "Services" / "checkin_ai_preview.py"
spec = importlib.util.spec_from_file_location("checkin_ai_preview", preview_path)
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)
system_prompt = preview.PROMPT.removesuffix("Check-in:\n") + preview.FORMAT_INSTRUCTIONS


def send(label, body, user_agent=None):
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    if user_agent:
        headers["User-Agent"] = user_agent
    request = urllib.request.Request(
        URL, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            status, server, raw = response.status, response.headers.get("server"), response.read()
    except HTTPError as exc:
        status, server, raw = exc.code, exc.headers.get("server"), exc.read()
    except URLError as exc:
        print(f"{label}: connection error: {exc.reason}")
        return
    text = " ".join(raw.decode("utf-8", "replace").split())
    print(f"{label}: HTTP {status} | server={server} | {len(raw)} bytes | {text[:300] or '(empty)'}")


simple = {"messages": [{"role": "user", "content": "Reply with the word ok."}],
          "max_completion_tokens": 50}

send("A  gpt-5.4-mini, simple, default user agent",
     {"model": "openai/gpt-5.4-mini", **simple})
send("B  gpt-5.4-mini, simple, custom user agent",
     {"model": "openai/gpt-5.4-mini", **simple}, user_agent="FOCUS-AI-debug/0.1")
send("C  glm-5.3-flash, simple, custom user agent",
     {"model": "perplexity/glm-5.3-flash", **simple}, user_agent="FOCUS-AI-debug/0.1")
send("D  gpt-5.4-mini, full preview request, custom user agent", {
    "model": "openai/gpt-5.4-mini",
    "messages": [{"role": "system", "content": system_prompt},
                 {"role": "user", "content": CHECKIN}],
    "max_completion_tokens": 4096,
    "response_format": {"type": "json_schema", "json_schema": {
        "name": "checkinpreview", "schema": preview.PREVIEW_SCHEMA, "strict": True}},
}, user_agent="FOCUS-AI-debug/0.1")
