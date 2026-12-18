"""FastAPI entry point for a read-only brain dump preview."""

from typing import List, Optional

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, StrictBool, StrictStr

from app.Services.checkin_parser import MAX_TEXT_LENGTH, parse_checkin
from app.Services.checkin_ai_preview import (
    FixtureInputRequired, PreviewDisabled, PreviewUnavailable, preview_ai, safety_gate,
)
from app.Services.safety_check import PAST_NOTE, support_preview
from app.Services.step_feedback import (
    MAX_NOTE_LENGTH, MAX_STEP_TEXT_LENGTH, REASONS, STEP_NAMES, clean_situations, reason_group,
    record_feedback,
)

router = APIRouter()


class CheckInText(BaseModel):
    text: StrictStr = Field(
        description=f"English check-in text, up to {MAX_TEXT_LENGTH} characters."
    )


def validate_text(text):
    if len(text) > MAX_TEXT_LENGTH:
        raise HTTPException(422, f"Use at most {MAX_TEXT_LENGTH} characters.")
    if not text.strip():
        raise HTTPException(422, "Enter a check-in before parsing.")


@router.post("/parse_checkin", tags=["Check-in preview"])
async def preview_checkin(body: CheckInText):
    validate_text(body.text)
    # Safety first, as in the AI preview: the phrase check, plus the AI in
    # live mode. Any harm mention that isn't clearly past gets the support box.
    gate = await safety_gate(body.text)
    if gate == "support":
        return support_preview(None, "safety_gate")
    result = parse_checkin(body.text)
    # Clearly past (over a week, recovered): normal suggestions plus the 988 line.
    result["safety_note"] = PAST_NOTE if gate == "past" else None
    return result


@router.post("/preview_ai_checkin", tags=["Check-in preview"])
async def preview_ai_checkin(body: CheckInText, response: Response):
    """Return an interpretation for debugging only. Does not save a check-in."""
    validate_text(body.text)
    response.headers["Cache-Control"] = "no-store"
    try:
        return await preview_ai(body.text)
    except FixtureInputRequired:
        raise HTTPException(422, "Demo mode accepts only the fictional Case 7 résumé example.") from None
    except PreviewDisabled:
        raise HTTPException(503, "AI preview is disabled. The rules parser is still available.") from None
    except PreviewUnavailable:
        raise HTTPException(502, "AI preview did not complete. The rules parser is still available.") from None


class StepFeedback(BaseModel):
    step_name: StrictStr
    did_it: StrictBool
    helped: Optional[StrictBool] = None
    reasons: List[StrictStr] = []
    note: Optional[StrictStr] = None
    step_text: Optional[StrictStr] = None  # The wording the person saw.
    situations: List[StrictStr] = []  # The step's "Based on" list.


@router.post("/step_feedback", tags=["Check-in preview"])
async def step_feedback(body: StepFeedback):
    """Save Did it (helped or not, and why) or Skipped for the suggested step."""
    note = " ".join((body.note or "").split()) or None
    # Safety first, before any other check: a harm mention in the note shows
    # support, and nothing is saved. A note alone is enough to reach this.
    if note and await safety_gate(note[:MAX_TEXT_LENGTH]) == "support":
        return support_preview(None, "safety_gate")
    if note and len(note) > MAX_NOTE_LENGTH:
        raise HTTPException(422, f"Use at most {MAX_NOTE_LENGTH} characters in the note.")
    if body.step_name not in STEP_NAMES:
        raise HTTPException(422, "Unknown step.")
    if body.did_it and body.helped is None:
        raise HTTPException(422, "Choose Helped or Didn't help.")
    if not body.did_it and body.helped is not None:
        raise HTTPException(422, "A skipped step has no Helped answer.")
    group = reason_group(body.did_it, body.helped)
    if any(code not in REASONS[group] for code in body.reasons) or len(set(body.reasons)) != len(body.reasons):
        raise HTTPException(422, "Unknown reason.")
    if body.did_it and not body.reasons and not note:
        raise HTTPException(422, "Choose at least one reason or write a note.")
    step_text = " ".join((body.step_text or "").split())[:MAX_STEP_TEXT_LENGTH] or None
    # Unknown situation names are dropped, not refused.
    situations = clean_situations(body.situations)
    learned = record_feedback(body.step_name, body.did_it, body.helped, body.reasons, note, step_text,
                              situations)
    return {"saved": True, "step": body.step_name, "learned": learned, "situations": situations}
