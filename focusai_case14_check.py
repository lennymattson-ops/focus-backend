"""One-time check: show the model's raw Case 14 evidence before the backend verifies it.

Run from C:\\Focus Application\\Backend in the terminal that has PERPLEXITY_API_KEY set:
    python focusai_case14_check.py

Sends Case 14 once (fictional text) and prints the raw Stress / Risk suggestion and
blocker exactly as the model returned them. It never prints the key and doesn't
touch sliders, history, or the app.
"""

import importlib.util
import os
import pathlib
import sys

CASE_14 = (
    "I missed my morning walk today. We usually have a team review on Fridays. "
    "I'm so anxious about the slides that I can't decide whether to fix the charts "
    "or rewrite the intro first."
)

key = os.environ.get("PERPLEXITY_API_KEY", "").strip()
if not key:
    sys.exit("PERPLEXITY_API_KEY isn't set in this terminal.")

path = pathlib.Path("app") / "Services" / "checkin_ai_preview.py"
spec = importlib.util.spec_from_file_location("checkin_ai_preview", path)
preview = importlib.util.module_from_spec(spec)
spec.loader.exec_module(preview)

raw = preview.request_public_model(CASE_14, key)
risk = raw["sliders"]["risk"]
print("Raw Stress / Risk label:   ", repr(risk["label"]))
print("Raw Stress / Risk evidence:", repr(risk["evidence"]))
print("Raw blocker:               ", repr(raw["blocker"]))
evidence = risk["evidence"] or ""
QUOTES = "\"'“”‘’"
print("Starts or ends with a quote mark:", bool(evidence) and (evidence[0] in QUOTES or evidence[-1] in QUOTES))
print("After backend check:       ", preview.read_label(CASE_14, risk, "risk")["label"])
