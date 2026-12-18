"""Did it / Skipped feedback on the check-in's suggested step.

Saves each answer to app/step_feedback.json and keeps the learned step
weights in app/learned_interventions.json, so the next check-in's
suggestion uses what was learned. One local person for now.
"""

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.Services.decision_engine import BLOCKER_SITUATIONS
from app.Services.interventions import INTERVENTIONS
from app.Services.optimization_engine import update_intervention_weights

APP_DIR = Path(__file__).parent.parent
FEEDBACK_FILE = APP_DIR / "step_feedback.json"
LEARNED_FILE = APP_DIR / "learned_interventions.json"

# The reason chips the page shows. Codes are saved; labels are what people see.
REASONS = {
    "helped": {
        "small_enough": "It was small enough to start",
        "fit_needs": "It fit what I needed",
        "got_unstuck": "It got me unstuck",
        "other": "Something else",
    },
    "not_helped": {
        "too_big": "It was too big",
        "didnt_fit": "It didn't fit my situation",
        "bad_timing": "Bad timing",
        "still_stuck": "I was still stuck",
        "other": "Something else",
    },
    "skipped": {
        "not_now": "Not the right time",
        "didnt_fit": "It didn't fit",
        "did_other": "I did something else instead",
        "other": "Something else",
    },
}
MAX_NOTE_LENGTH = 200
MAX_STEP_TEXT_LENGTH = 240
LEARNED_FIELDS = ("weight", "confidence", "fatigue", "skipped")
STEP_NAMES = {item["name"] for item in INTERVENTIONS}

# The eight situation names decision_engine can give a check-in. Each answer
# saves the ones its step was based on, so the check-in learns which step
# works in which situation.
SITUATIONS = (
    "Low motivation", "Low energy", "Inconsistent behavior", "High risk",
    *BLOCKER_SITUATIONS.values(), "Clear task",
)
SITUATION_WINDOW = 20    # Look at the last 20 Did it answers per step and situation.
SITUATION_MIN_TRIES = 2  # A situation counts only after 2 Did it answers.

_lock = threading.Lock()


def reason_group(did_it, helped):
    if not did_it:
        return "skipped"
    return "helped" if helped else "not_helped"


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    # Write a temp file, then swap it in, so a crash can't leave half a file.
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)


def load_learned_interventions():
    """The step list with learned numbers. Names, descriptions, and tags
    always come from interventions.py; only the four learned numbers are kept."""
    saved = read_json(LEARNED_FILE, [])
    learned = {item.get("name"): item for item in saved if isinstance(item, dict)}
    steps = []
    for item in INTERVENTIONS:
        step = dict(item)
        for field in LEARNED_FIELDS:
            value = learned.get(item["name"], {}).get(field)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                step[field] = value
        steps.append(step)
    return steps


def clean_situations(situations):
    """Keep only known situation names, once each, in their original order."""
    kept = []
    for name in situations or []:
        if name in SITUATIONS and name not in kept:
            kept.append(name)
    return kept


def situation_tries(step_name, situation):
    """Helped and Didn't help counts for one step type in one situation.
    Skipped answers aren't tries: only steps the person did teach whether
    a step works. Answers saved before situations existed are left out."""
    records = [
        r for r in read_json(FEEDBACK_FILE, [])
        if isinstance(r, dict) and r.get("step") == step_name and r.get("did_it") is True
        and situation in (r.get("situations") or [])
    ][-SITUATION_WINDOW:]
    helped = sum(1 for r in records if r.get("helped") is True)
    return {"situation": situation, "helped": helped, "not_helped": len(records) - helped,
            "tries": len(records), "counts": len(records) >= SITUATION_MIN_TRIES}


def situation_summary(step_name, situations):
    """What has been learned for this step in each of this check-in's situations."""
    return [situation_tries(step_name, name) for name in clean_situations(situations)]


def situation_scores(situations):
    """For each step type, the average situation score (-1 to +1) over this
    check-in's situations that count. Steps with none that count get 0.
    The ranking multiplies this by 0.10."""
    scores = {}
    for step_name in STEP_NAMES:
        counted = [
            (t["helped"] - t["not_helped"]) / t["tries"]
            for t in situation_summary(step_name, situations) if t["counts"]
        ]
        scores[step_name] = sum(counted) / len(counted) if counted else 0
    return scores


def recent_feedback(step_name, limit=3):
    """The last few answers on this step type, for the step-wording AI."""
    records = [r for r in read_json(FEEDBACK_FILE, []) if isinstance(r, dict) and r.get("step") == step_name]
    recent = []
    for record in records[-limit:]:
        group = reason_group(record.get("did_it"), record.get("helped"))
        recent.append({
            "step_shown": record.get("step_text"),
            "result": {"helped": "did it, helped", "not_helped": "did it, didn't help",
                       "skipped": "skipped"}[group],
            "reasons": [REASONS[group].get(code, code) for code in record.get("reasons", [])],
            "note": record.get("note"),
        })
    return recent


def record_feedback(step_name, did_it, helped, reasons, note, step_text=None, situations=None):
    """Save one answer and update the learned weights. Returns the step's new numbers."""
    group = reason_group(did_it, helped)
    with _lock:
        before = load_learned_interventions()
        fatigue_before = next(s.get("fatigue", 0) for s in before if s["name"] == step_name)
        after = update_intervention_weights(before, {
            "overall": {"helped": 1, "not_helped": -1, "skipped": 0}[group],
            "selected_intervention": step_name,
            "complied": did_it,
        })
        if group == "helped":
            # Your decision: a step that helped doesn't build fatigue, so it
            # isn't pushed aside for working. Didn't help and Skipped still do.
            for step in after:
                if step["name"] == step_name:
                    step["fatigue"] = fatigue_before
        write_json(LEARNED_FILE, [
            {"name": s["name"], **{field: s.get(field, 0) for field in LEARNED_FIELDS}} for s in after
        ])
        records = read_json(FEEDBACK_FILE, [])
        if not isinstance(records, list):
            records = []
        records.append({
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "step": step_name,
            "step_text": step_text,
            "did_it": did_it,
            "helped": helped,
            "reasons": reasons,
            "note": note,
            "situations": clean_situations(situations),
        })
        write_json(FEEDBACK_FILE, records)
    step = next(s for s in after if s["name"] == step_name)
    return {field: step.get(field, 0) for field in LEARNED_FIELDS}
