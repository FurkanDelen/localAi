# learning/planner.py
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from learning.mastery import (get_all_mastery, get_weak_concepts,
                               get_overdue_for_review, MASTERY_THRESHOLD)
from data.database import get_connection

CORE_GRAMMAR = [
    "present simple","past simple","present perfect","present continuous",
    "past continuous","future simple","conditionals","passive voice",
    "articles","prepositions","modal verbs","relative clauses",
    "reported speech","gerunds and infinitives","comparatives",
]

def _get_profile() -> dict:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM learner_profile ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else {}
    finally:
        conn.close()


def generate_study_plan(max_items: int = 5) -> dict:
    profile = _get_profile()
    level   = profile.get("current_level", "B1")
    weak    = get_weak_concepts(limit=10)
    overdue = get_overdue_for_review(days=5)
    all_m   = {c["concept"]: c for c in get_all_mastery()}
    tasks   = []
    for c in overdue[:2]:
        tasks.append({"priority":1,"concept":c["concept"],
                      "reason":"overdue_review","exercise":"mixed_practice",
                      "duration_min":10,"mastery":c["mastery"]})
    for c in weak[:3]:
        if any(t["concept"]==c["concept"] for t in tasks): continue
        tasks.append({"priority":2,"concept":c["concept"],
                      "reason":"weak_concept","exercise":"explanation_then_exercise",
                      "duration_min":15,"mastery":c["mastery"]})
    for concept in CORE_GRAMMAR:
        if len(tasks) >= max_items: break
        if any(t["concept"]==concept for t in tasks): continue
        info = all_m.get(concept)
        if info is None or info["mastery"] < MASTERY_THRESHOLD:
            tasks.append({"priority":3,"concept":concept,
                          "reason":"curriculum","exercise":"quiz",
                          "duration_min":10,
                          "mastery":info["mastery"] if info else 0.3})
    tasks = sorted(tasks, key=lambda x:(x["priority"],x["mastery"]))[:max_items]
    return {"level":level,"tasks":tasks,
            "total_duration_min":sum(t["duration_min"] for t in tasks),
            "generated_at":__import__("datetime").datetime.utcnow().isoformat()}


def next_best_exercise(last_concept: str = "") -> dict:
    """Select next exercise using mastery + errors + forgetting risk."""
    try:
        from learning.errors import get_active_errors
        active_errors = get_active_errors(limit=5)
    except Exception:
        active_errors = []

    overdue = get_overdue_for_review(days=3)
    weak    = get_weak_concepts(limit=5)

    # Priority 1: overdue spaced repetition
    if overdue:
        c = overdue[0]
        return {"concept": c["concept"], "reason": "overdue_review",
                "mastery": c["mastery"], "exercise": "spaced_repetition",
                "priority": 0.95, "error_context": None}

    # Priority 2: recurring error with low mastery
    if active_errors:
        for err in active_errors:
            err_concept = err.get("concept","").replace("_"," ")
            for wc in weak:
                if err_concept in wc["concept"] or wc["concept"] in err_concept:
                    return {"concept": wc["concept"], "reason": "recurring_error",
                            "mastery": wc["mastery"], "exercise": "targeted_practice",
                            "priority": 0.90,
                            "error_context": {
                                "learner_text": err.get("learner_text",""),
                                "corrected": err.get("corrected_text",""),
                                "frequency": err.get("frequency",1)}}
        err = active_errors[0]
        return {"concept": err.get("concept","general").replace("_"," "),
                "reason": "recurring_error", "mastery": 0.35,
                "exercise": "targeted_practice", "priority": 0.88,
                "error_context": {"learner_text": err.get("learner_text",""),
                                  "corrected": err.get("corrected_text",""),
                                  "frequency": err.get("frequency",1)}}

    # Priority 3: weakest concept (exclude last)
    if weak:
        for c in weak:
            if c["concept"] != last_concept:
                return {"concept": c["concept"], "reason": "weakest_skill",
                        "mastery": c["mastery"], "exercise": "explanation_and_quiz",
                        "priority": 0.80, "error_context": None}

    # Priority 4: curriculum progression
    all_m = {c["concept"]: c for c in get_all_mastery()}
    for concept in CORE_GRAMMAR:
        if concept == last_concept: continue
        info = all_m.get(concept)
        if info is None or info["mastery"] < MASTERY_THRESHOLD:
            return {"concept": concept, "reason": "curriculum_progression",
                    "mastery": info["mastery"] if info else 0.3,
                    "exercise": "introduction_and_quiz",
                    "priority": 0.65, "error_context": None}

    return {"concept": "advanced_grammar", "reason": "all_core_mastered",
            "mastery": 1.0, "exercise": "free_conversation",
            "priority": 0.50, "error_context": None}


def get_insights(limit: int = 5) -> list:
    conn     = get_connection()
    insights = []
    try:
        rows = conn.execute(
            """SELECT concept, MIN(mastery) as first_m, MAX(mastery) as last_m
               FROM mastery_history
               WHERE created_at >= datetime('now','-14 days')
               GROUP BY concept HAVING last_m - first_m > 0.05
               ORDER BY (last_m - first_m) DESC LIMIT 3""").fetchall()
        for r in rows:
            delta = round((r["last_m"]-r["first_m"])*100)
            insights.append({"type":"improvement",
                "message":f"Your {r['concept']} accuracy improved by {delta}% in the last 2 weeks.",
                "concept":r["concept"]})
        errors = conn.execute(
            """SELECT concept, COUNT(*) as cnt FROM learning_events
               WHERE outcome='wrong' AND created_at >= datetime('now','-30 days')
               GROUP BY concept ORDER BY cnt DESC LIMIT 2""").fetchall()
        for e in errors:
            insights.append({"type":"recurring_error",
                "message":f"You frequently make errors with {e['concept']}. Focus on this area.",
                "concept":e["concept"]})
        streaks = conn.execute(
            "SELECT concept, streak FROM concept_mastery WHERE streak>=3 ORDER BY streak DESC LIMIT 2"
        ).fetchall()
        for s in streaks:
            insights.append({"type":"streak",
                "message":f"You have a {s['streak']}-correct streak on {s['concept']}!",
                "concept":s["concept"]})
    finally:
        conn.close()
    return insights[:limit]