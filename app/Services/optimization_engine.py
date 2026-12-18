from typing import List, Dict
from app.Services.context_memory import (
    get_context_score,
    get_context_learning_score  
    )
import random

from app.Services.drift_detector import detect_behavioral_drift
# ---------------------------------------------------------
# Phase 10.8
# Starvation Protection
# ---------------------------------------------------------

MIN_WEIGHT_FLOOR = 0.08

# ---------------------------------------------------------
# Task Situations
# Situation names come from decision_engine
# (BLOCKER_SITUATIONS and "Clear task"). The bonus is
# larger than the 0.20 slider bonus so a named task
# situation outranks a slider risk.
# ---------------------------------------------------------

TASK_SITUATION_TAGS = {
    "Waiting on someone": "prerequisite_support",
    "Can't choose a task": "task_choice",
    "Blocked by a thing": "blocker_workaround",
    "Clear task": "task_start",
}

TASK_SITUATION_BONUS = 0.35

# Backup step for each task situation, used when the main step is
# set aside (fatigue). Smaller than the main bonus, so the main step
# wins until it has been set aside.
TASK_SITUATION_BACKUPS = {
    "Clear task": "Risk Reduction",
    "Waiting on someone": "Planning",
    "Can't choose a task": "Smallest Step",
    "Blocked by a thing": "Planning",
}

TASK_BACKUP_BONUS = 0.05


def update_intervention_weights(
    interventions: List[Dict],
    effectiveness_history: Dict[str, float],
    learning_rate: float = 0.05,
):
    """
    Learning Engine

    Long-term memory:
        weight

    Short-term memory:
        confidence

    Repetition memory:
        fatigue
    """

    updated = []

    overall = effectiveness_history.get(
        "overall",
        0
    )

    selected_name = effectiveness_history.get(
        "selected_intervention"
    )

    # Phase 14.0: did the user actually do the selected
    # intervention? Old payloads without this field are
    # treated as compliant so nothing breaks.
    complied = effectiveness_history.get(
        "complied",
        True
    )

    for intervention in interventions:

        current_weight = intervention.get(
            "weight",
            0.167
        )

        current_confidence = intervention.get(
            "confidence",
            0.0
        )

        current_fatigue = intervention.get(
            "fatigue",
            0
        )

        current_skipped = intervention.get(
            "skipped",
            0
        )

        new_weight = current_weight

        # Confidence decay
        new_confidence = (
            current_confidence * 0.90
        )

        new_fatigue = current_fatigue

        # Skip count carries forward unchanged unless this
        # intervention was selected (then it depends on compliance)
        new_skipped = current_skipped

        if intervention["name"] == selected_name:

            # Fatigue builds on DELIVERY, so it applies
            # whether or not the user complied
            new_fatigue += 1

            if complied:

                new_skipped = max(
                    0,
                    current_skipped - 1
                )

                adjustment = (
                    overall * learning_rate
                )

                # -------------------------------------------------
                # Phase 13.4
                # Contextual Weight Learning
                # -------------------------------------------------

                context_learning_score = (
                    intervention.get(
                        "context_learning_score",
                        0
                    )
                )

                adjustment += (
                    context_learning_score * 0.10
                )

                new_weight = (
                    current_weight
                    + adjustment
                )

                # -------------------------------------------------
                # Phase 10.9
                # Confidence Momentum
                # -------------------------------------------------

                confidence_delta = (
                    overall * 0.05
                )

                if abs(overall) >= 1.5:
                    confidence_delta *= 1.25

                new_confidence += confidence_delta

            else:

                # -------------------------------------------------
                # Phase 14.0
                # Skipped: the observed outcome is NOT
                # attributable to this intervention, so its
                # effectiveness must NOT touch the weight or
                # confidence. Only the skip counter moves -
                # it lowers selection priority separately.
                # -------------------------------------------------

                new_skipped = min(
                    current_skipped + 1,
                    10
                )

        else:

            # Fatigue recovery
            new_fatigue = max(
                0,
                current_fatigue - 1
            )

        # -------------------------------------------------
        # Phase 10.8
        # Starvation Protection
        # (applies to ALL interventions, including the
        #  selected one - previously this block was
        #  indented inside the else branch, which
        #  dropped the selected intervention from the
        #  updated list entirely)
        # -------------------------------------------------

        new_weight = max(
            MIN_WEIGHT_FLOOR,
            min(new_weight, 1.0)
        )

        new_confidence = max(
            -0.25,
            min(new_confidence, 0.25)
        )

        new_fatigue = min(
            new_fatigue,
            10
        )

        updated.append({
            **intervention,
            "weight": round(
                new_weight,
                3
            ),
            "confidence": round(
                new_confidence,
                3
            ),
            "fatigue": new_fatigue,
            "skipped": new_skipped
        })

    total = sum(
        i["weight"]
        for i in updated
    )

    if total > 0:

        normalized = []

        for intervention in updated:

            normalized.append({
                **intervention,
                "weight": round(
                    intervention["weight"]
                    / total,
                    3
                )
            })

        return normalized

    return updated

def drift_aware_score(
    intervention: Dict,
    drift: Dict,
    analysis: Dict = None,
    situation_scores: Dict[str, float] = None,
):
    """
    Final ranking score.

    Components:
    - Weight
    - Confidence
    - Fatigue
    -Contextual Weighting
    - Drift bonuses
    - Decision alignment bonuses
    """

    fatigue = intervention.get(
        "fatigue",
        0
    )

    # -------------------------------------------------
    # Phase 11.0
    # Adaptive Fatigue Scaling
    # -------------------------------------------------

    fatigue_penalty = (
        fatigue * 0.15
    )

    # Medium fatigue
    if fatigue >= 3:
        fatigue_penalty += 0.15

    # Heavy fatigue
    if fatigue >= 5:
        fatigue_penalty += 0.25

    # Severe fatigue
    if fatigue >= 7:
        fatigue_penalty += 0.35

    # -------------------------------------------------
    # Phase 14.0
    # Skip Penalty
    #
    # An intervention the user keeps ignoring loses
    # selection priority - but this is deliberately
    # SEPARATE from effectiveness learning: skipping
    # says nothing about whether the intervention
    # works, only about its friction.
    # -------------------------------------------------

    skipped = intervention.get(
        "skipped",
        0
    )

    skip_penalty = skipped * 0.05

    score = (
        intervention.get(
            "weight",
            0
        )
        + intervention.get(
            "confidence",
            0
        )
        - fatigue_penalty
        - skip_penalty
    )

    tags = intervention.get(
        "tags",
        []
    )
    # -------------------------------------------------
    # Phase 13.2
    # Context Learning Memory
    #
    # The check-in passes situation_scores learned from
    # its own Did it answers (step_feedback.py), and then
    # context_memory.json is not read. The Loop and
    # Optimize pages pass nothing, so they keep using
    # context_memory.json exactly as before.
    # -------------------------------------------------

    if situation_scores is not None:

        score += (
            situation_scores.get(
                intervention["name"],
                0
            ) * 0.10
        )

    elif analysis:

        risks = analysis.get(
            "risks",
            []
        )

        for risk in risks:

            context_score = (
                get_context_score(
                    risk,
                    intervention["name"]
                )
            )

            score += (
                context_score * 0.10
            )

    # -------------------------------------------------
    # Phase 12.0
    # Contextual Weighting
    # -------------------------------------------------

    if analysis:

        risks = analysis.get(
            "risks",
            []
        )

        # Low motivation context
        if (
            "Low motivation" in risks
            and "motivation_support" in tags
        ):
            score += 0.20

        # Low energy context
        if (
            "Low energy" in risks
            and "energy_support" in tags
        ):
            score += 0.20

        # Consistency problem context
        if (
            "Inconsistent behavior" in risks
            and (
                "routine" in tags
                or
                "consistency_support" in tags
            )
        ):
            score += 0.20

        # Risk problem context
        if (
            "High risk" in risks
            and "risk_reduction" in tags
        ):
            score += 0.20

        # Task situation context
        for situation, tag in TASK_SITUATION_TAGS.items():
            if situation in risks and tag in tags:
                score += TASK_SITUATION_BONUS
            if (
                situation in risks
                and TASK_SITUATION_BACKUPS.get(situation)
                == intervention["name"]
            ):
                score += TASK_BACKUP_BONUS
    # -------------------------
    # Drift Bonuses
    # -------------------------

    if (
        drift.get("motivation")
        == "decreasing"
        and
        "motivation_support"
        in tags
    ):
        score += 0.10

    if (
        drift.get("consistency")
        == "decreasing"
        and
        "routine"
        in tags
    ):
        score += 0.10

    if (
        drift.get("risk")
        == "increasing"
        and
        "risk_reduction"
        in tags
    ):
        score += 0.10

    if drift.get(
        "intervention_fatigue"
    ):
        score -= 0.15
 
    return score

def select_intervention(
    interventions: List[Dict],
    drift: Dict,
    analysis: Dict = None,
    exploration_rate: float = 0.15,
    situation_scores: Dict[str, float] = None,
):
    """
    Selection Engine

    85% exploit
    15% explore
    """

    if not interventions:
        return None

    scored = [
        (
            intervention,
            drift_aware_score(
                intervention,
                drift,
                analysis,
                situation_scores
            )
        )
        for intervention in interventions
    ]

    scored.sort(
        key=lambda x: x[1],
        reverse=True
    )

    if (
        random.random()
        < exploration_rate
    ):

        alternatives = [
            item[0]
            for item in scored[1:]
        ]

        if alternatives:
            return random.choice(
                alternatives
            )

    return scored[0][0]

def optimize(
    interventions: List[Dict],
    effectiveness_history: Dict[str, float],
    full_history: List[Dict] = None,
    decision_analysis: Dict = None,
):
    """
    Phase 13.4 Optimization Pipeline
    """

    if decision_analysis:

        risks = decision_analysis.get(
            "risks",
            []
        )

        enriched = []

        for intervention in interventions:

            context_learning_score = (
                get_context_learning_score(
                    risks,
                    intervention["name"]
                )
            )

            enriched.append({
                **intervention,
                "context_learning_score":
                    context_learning_score
            })

        interventions = enriched

    updated = update_intervention_weights(
        interventions,
        effectiveness_history,
    )

    drift = detect_behavioral_drift(
        full_history or []
    )

    best = select_intervention(
        updated,
        drift,
        decision_analysis,
    )

    return {
        "updated_interventions": updated,
        "selected_intervention": best,
        "effectiveness_history": effectiveness_history,
        "drift": drift,
    }