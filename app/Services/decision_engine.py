# Task situations from the check-in's blocker type.
BLOCKER_SITUATIONS = {
    "person": "Waiting on someone",
    "decision": "Can't choose a task",
    "thing": "Blocked by a thing",
    "know_how": "Don't know how",
}


def analyze_behavioral_state(state, blocker_type=None, has_task=False):
    """
    Analyze behavioral state and generate
    dynamic risks/opportunities from actual metrics.

    blocker_type and has_task are optional. When given,
    one task situation is added to risks so the
    optimizer can use it.
    """

    motivation = state.get("motivation", 0.5)
    energy = state.get("energy", 0.5)
    consistency = state.get("consistency", 0.5)
    risk = state.get("risk", 0.5)

    risks = []
    opportunities = []

    # --------------------------
    # Risk Detection
    # --------------------------

    if motivation < 0.3:
        risks.append("Low motivation")

    if energy < 0.3:
        risks.append("Low energy")

    if consistency < 0.3:
        risks.append("Inconsistent behavior")

    if risk > 0.7:
        risks.append("High risk")

    # --------------------------
    # Task Situation
    # --------------------------

    if blocker_type in BLOCKER_SITUATIONS:
        risks.append(BLOCKER_SITUATIONS[blocker_type])
    elif blocker_type == "none" and has_task:
        risks.append("Clear task")

    # --------------------------
    # Opportunity Detection
    # --------------------------

    if motivation > 0.7:
        opportunities.append(
            "High motivation available"
        )

    if energy > 0.7:
        opportunities.append(
            "High energy available"
        )

    if consistency > 0.7:
        opportunities.append(
            "Strong consistency trend"
        )

    if risk < 0.3:
        opportunities.append(
            "Low risk environment"
        )

    return {
        "risks": risks,
        "opportunities": opportunities
    }
