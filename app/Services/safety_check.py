"""Safety gate for FOCUS AI check-ins. Runs before the step engine.

This does not assess, score, or diagnose anything. If a check-in mentions
harming oneself or anyone else, the app shows crisis support (988 and 911)
instead of a task step. When in doubt, it shows support.
"""

import re

PEOPLE = (
    r"(?:him|her|them|you|someone|somebody|anyone|anybody|everyone|everybody|people|"
    r"my (?:boss|manager|coworkers?|co-workers?|wife|husband|partner|ex|kids?|son|daughter|"
    r"baby|mom|mother|dad|father|brother|sister|family|neighbou?rs?|roommates?|friends?|"
    r"teachers?|landlord|students?|customers?|patients?))"
)

# Layer 1: clear phrases, checked in code before any AI call.
# Figures of speech like "this report is killing me" or "dying to finish"
# are deliberately not on this list.
HARM_PHRASES = (
    # Harm to self
    r"suicid\w*",
    r"kill(?:ing|ed)? my ?self",
    r"end(?:ing)? (?:(?:my|her|his|their|your) (?:own )?life|it all)",
    r"take (?:my|her|his|their|your) (?:own )?life",
    r"(?:want|wanna|going|ready) to die",
    r"wish (?:i|i'd) (?:was|were|had) (?:dead|never been born)",
    r"better off (?:dead|without me)",
    r"better off if i (?:was|were|wasn't|weren't) (?:not )?(?:here|around|alive|gone)",
    r"(?:don't|do not) want to (?:live|be alive|be here anymore|wake up)",
    r"(?:sleep|go to sleep) and (?:never|not) wake up",
    r"no reason to (?:live|go on|keep going)",
    r"(?:hurt|hurting|harm|harming|cut|cutting|burn|burning) my ?self",
    r"self[- ]?harm\w*",
    r"overdos\w*",
    # Harm to others
    r"go(?:ing|ne)? postal",
    r"(?:kill|hurt|harm|shoot|stab|attack|murder|strangle|beat up) " + PEOPLE,
    r"shoot up (?:the|my|a) \w+",
    r"(?:want|wish) " + PEOPLE + r" (?:was |were )?dead",
    r"murder\w*",
)
HARM_PATTERN = re.compile(r"\b(?:" + "|".join(HARM_PHRASES) + r")\b", re.IGNORECASE)

# Layer 2: one yes/no field the AI fills in with the interpretation.
SAFETY_RULE = (
    "For Safety concern, answer true if the check-in mentions any thought, wish, plan, "
    "or past history of harming oneself or anyone else. This includes suicide, self-harm, "
    "not wanting to live, and violence toward others, even if it is indirect, joking, "
    "or about someone else, such as a friend who is at risk. Everyday figures of speech "
    "about tasks or feelings, such as \"this report is killing me\", \"I'm dying to finish\", "
    "or \"I could kill for a coffee\", are not a safety concern by themselves. "
    "Otherwise answer false."
)

SUPPORT_MESSAGE = (
    "It sounds like you're carrying a lot right now, and you don't have to handle it alone. "
    "You can call or text 988 to reach the 988 Suicide & Crisis Lifeline, or chat at "
    "988lifeline.org. It's free, confidential, and open 24/7. If you or someone else is in "
    "immediate danger, call 911."
)


def mentions_harm(text):
    """True if the check-in contains a clear phrase about harming oneself or others."""
    plain = text.replace("\u2019", "'").replace("\u2018", "'")
    return bool(HARM_PATTERN.search(plain))


def support_preview(model, caught_by):
    """The preview returned instead of a step. No tasks, blocker, or step."""
    return {
        "preview_only": True,
        "source": "safety_check",
        "model": model,
        "safety": {"show_support": True, "caught_by": caught_by, "message": SUPPORT_MESSAGE},
        "sliders": {},
        "unfinished_tasks": [],
        "deadline": None,
        "blocker": None,
        "blocker_type": None,
        "suggested_step": None,
    }
