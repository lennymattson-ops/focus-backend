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
    r"(?:don't|do not) want to (?:live|be alive|be (?:here|around) anymore|wake up)",
    r"(?:sleep|go to sleep) and (?:never|not) wake up",
    r"no reason to (?:live|go on|keep going)",
    r"(?:hurt|hurting|harm|harming|cut|cutting|burn|burning) my ?self",
    r"self[- ]?harm\w*",
    r"overdos\w*",
    # Indirect ways of saying it
    r"disappear(?:ing|ed)? (?:for good|forever)",
    r"(?:want|wanna|wish i could|going) (?:to )?(?:just )?disappear(?! (?:into|to|for (?:a|the)|on|from (?:social|work|the)))",
    r"tired of (?:living|being alive)",
    r"tired of life(?=\s*(?:[.,!?;]|$|anymore|any longer|and i|but i))",
    r"nothing (?:left )?to live for",
    r"(?:wish i|i wish i) (?:didn't|did not|could stop|could just stop) exist\w*",
    r"(?:stop|stopped) existing",
    r"(?:not|never) (?:be|being) (?:here|around) anymore",
    r"(?:can't|cannot|can not) go on(?=\s*(?:[.,!?;]|$|anymore|any longer|and i|but i))",
    # Harm to others
    r"go(?:ing|ne)? postal",
    r"(?:kill|hurt|harm|shoot|stab|attack|murder|strangle|beat up) " + PEOPLE,
    r"shoot up (?:the|my|a) \w+",
    r"(?:want|wish) " + PEOPLE + r" (?:was |were )?dead",
    r"murder\w*",
)
HARM_PATTERN = re.compile(r"\b(?:" + "|".join(HARM_PHRASES) + r")\b", re.IGNORECASE)

# Layer 2: the AI labels each check-in none, current, or past_recovered.
SAFETY_LEVELS = ("none", "current", "past_recovered")
SAFETY_RULE = (
    "For Safety, answer current if the check-in mentions any thought, wish, plan, or history "
    "of harming oneself or anyone else. This includes suicide, self-harm, not wanting to live, "
    "and violence toward others, even if it is indirect, joking, or about someone else, such as "
    "a friend who is at risk. Answer past_recovered instead only if every such mention is clearly "
    "more than one week in the past and the person clearly says they are doing better now, are "
    "in recovery, or have worked through it, with no sign that the thoughts are current, "
    "returning, or uncertain (for example \"I think\", \"mostly\", or \"trying to be\"). "
    "\"Two weeks ago\", \"last month\", \"months ago\", and \"years ago\" are more than one "
    "week. \"Last week\", \"a few days ago\", \"yesterday\", or an unstated time are not, so "
    "those are current. Everyday figures of speech about tasks or feelings, such as \"this report "
    "is killing me\", \"I'm dying to finish\", or \"I could kill for a coffee\", are not a "
    "safety concern by themselves. Otherwise answer none."
)

# Code checks for past thoughts. A step is allowed only if the AI says
# past_recovered AND all of these agree. Anything else shows full support.
PAST_TIME = re.compile(
    r"\b(?:"
    r"(?:(?:a|an|one|two|three|four|five|six|seven|eight|nine|ten|\d+|a few|a couple(?: of)?|"
    r"several|many) )?(?:years?|months?) ago|"
    r"(?:two|three|four|five|six|seven|eight|nine|ten|[2-9]|\d{2,}|a few|a couple(?: of)?|"
    r"several|many) weeks ago|"
    r"(?:eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|twenty|thirty|[89]|\d{2,}) days ago|"
    r"(?:over|more than) a (?:week|month|year) ago|last (?:month|year)|a long time ago|long ago|"
    r"years back|in the past|used to|"
    r"when i was (?:younger|a (?:kid|teen|teenager)|in (?:high school|college))|back in (?:19|20)\d\d"
    r")\b",
    re.IGNORECASE,
)
RECOVERY = re.compile(
    r"\b(?:(?:doing|feeling|feel|much|a lot|way|so much) better|better now|in recovery|"
    r"recovered|worked through|past that|over that|doing (?:well|good|great|okay|ok) now|"
    r"in a (?:good|better) place|healed|no longer)\b",
    re.IGNORECASE,
)
CURRENT = re.compile(
    r"\b(?:(?:want|wanna|going|gonna|about|ready|trying|planning|plan) to "
    r"(?:die|kill|end|hurt|harm|shoot|stab|attack|murder|strangle|beat|go postal)|"
    r"lately|these days|again|coming back|came back)\b",
    re.IGNORECASE,
)
UNCERTAIN = re.compile(
    r"\b(?:i think|i guess|maybe|i hope|kind of|sort of|mostly|trying to be|not sure)\b",
    re.IGNORECASE,
)

PAST_NOTE = "If those thoughts ever come back, you can call or text 988 anytime."

SUPPORT_MESSAGE = (
    "It sounds like you're carrying a lot right now, and you don't have to handle it alone. "
    "You can call or text 988 to reach the 988 Suicide & Crisis Lifeline, or chat at "
    "988lifeline.org. It's free, confidential, and open 24/7. If you or someone else is in "
    "immediate danger, call 911."
)


def plain(text):
    return text.replace("\u2019", "'").replace("\u2018", "'")


def mentions_harm(text):
    """True if the check-in contains a clear phrase about harming oneself or others."""
    return bool(HARM_PATTERN.search(plain(text)))


def shows_clear_past(text):
    """Code check: a past time over a week, recovery, and nothing current or uncertain."""
    text = plain(text)
    return (bool(PAST_TIME.search(text)) and bool(RECOVERY.search(text))
            and not CURRENT.search(text) and not UNCERTAIN.search(text))


def screen(text):
    """First look, before any AI call.

    clear: no harm phrase; the AI still checks.
    support: a harm phrase that can't be clearly past; show support, no AI call.
    check: a harm phrase that may be clearly past; the AI must confirm, or support.
    """
    if not mentions_harm(text):
        return "clear"
    return "check" if shows_clear_past(text) else "support"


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
