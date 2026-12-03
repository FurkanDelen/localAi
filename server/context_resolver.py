# server/context_resolver.py
from __future__ import annotations
import unicodedata
from server.conversation_state import ConversationState


def _norm(s: str) -> str:
    s = s.lower().strip()
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


CONTINUE_P = {"devam","devam et","continue","go on","next","sonraki","tamam","ok","okay","peki","anladim","anlasildim"}
EXPLAIN_P  = {"anlat","acikla","explain","explain it","bunu anlat","detay ver","daha fazla anlat"}
EXAMPLE_P  = {"ornek ver","bir ornek","example","give example","give an example","baska ornek","another example","bir tane daha"}
TEST_P     = {"test et","test et beni","beni test et","quiz yap","bana soru sor","quiz","sinav yap","ilk soruyu sor"}
SIMPLER_P  = {"daha basit","daha kolay anlat","simpler","simplify","basitce anlat","easier","cok zor"}
HARDER_P   = {"daha zor","harder","more advanced","daha ileri","zorlastir","daha detayli"}
FIRST_P    = {"ilkinden baslayalim","ilkinden basla","start first","birincisinden","ilk konudan","baslayalim"}
EVAL_P     = {"dogru mu","yanlis mi","yanlis mi yaptim","is this right","is this correct","kontrol et"}
WHY_P      = {"neden","niye","why","why is that","why wrong","neden yanlis","neden boyle"}
LEVEL_P    = {"seviyem ne","bu konudaki seviyem","ne kadar biliyorum","how good am i","my level","mastery ne"}


def _match(n: str, patterns: set) -> bool:
    if n in patterns:
        return True
    return any(p in n for p in patterns)


def resolve(message: str, state: ConversationState, history: list) -> dict:
    n = _norm(message)
    topic = state.active_topic or ""
    task  = state.active_task  or ""
    question = state.active_question or ""
    last_reply = state.last_ai_reply or ""

    result = {
        "resolved_intent": None,
        "resolved_topic": topic,
        "context_note": "",
        "is_followup": False,
    }

    if _match(n, FIRST_P):
        result["is_followup"] = True
        if state.study_plan_tasks:
            first = state.study_plan_tasks[0]
            t = first.get("concept", topic)
            result.update(resolved_topic=t, resolved_intent="grammar",
                context_note=f"User wants to start with the first study plan item: {t}. Begin teaching this topic now.")
        else:
            result["context_note"] = "User wants to start. Continue with the active topic."
        return result

    if _match(n, EXPLAIN_P):
        result.update(is_followup=True,
            resolved_intent="grammar" if state.active_skill=="grammar" else "english",
            context_note=f"User wants an explanation of: {topic}. Explain clearly at their CEFR level." if topic
                         else "User wants an explanation. Refer to the most recent topic.")
        return result

    if _match(n, EXAMPLE_P):
        result.update(is_followup=True,
            resolved_intent="grammar" if state.active_skill=="grammar" else "english",
            context_note=f"Give a clear example for: {topic}." if topic
                         else "Give another example related to the current topic.")
        return result

    if _match(n, TEST_P):
        result.update(is_followup=True, resolved_intent="quiz",
            context_note=f"User wants to be tested on: {topic}. Create a short quiz." if topic
                         else "Create a quiz on the current topic.")
        return result

    if _match(n, SIMPLER_P):
        result.update(is_followup=True,
            resolved_intent="grammar" if state.active_skill=="grammar" else "english",
            context_note=f"Re-explain {topic} in simpler terms." if topic else "Re-explain more simply.")
        return result

    if _match(n, HARDER_P):
        result.update(is_followup=True,
            resolved_intent="grammar" if state.active_skill=="grammar" else "english",
            context_note=f"Give a more advanced explanation of {topic}." if topic else "Go deeper.")
        return result

    if _match(n, EVAL_P):
        result.update(is_followup=True, resolved_intent="correction",
            context_note=f"Evaluate user's answer to: {question}." if question
                         else "Evaluate the user's previous answer.")
        return result

    if _match(n, WHY_P):
        result.update(is_followup=True,
            resolved_intent="grammar" if state.active_skill=="grammar" else "english",
            context_note=f"User asks why about the previous explanation. Topic: {topic}. Explain the reason." if topic
                         else "User asks why. Explain the reason for your last statement.")
        return result

    if _match(n, LEVEL_P):
        result.update(is_followup=True, resolved_intent="progress",
            context_note=f"User wants to know mastery for: {topic}. Use learner model data." if topic
                         else "User wants their learning level. Use learner model data.")
        return result

    if _match(n, CONTINUE_P):
        result["is_followup"] = True
        if state.active_task == "quiz" or state.active_exercise:
            result.update(resolved_intent="quiz",
                context_note="User wants to continue. Ask the next question.")
        elif topic:
            result.update(resolved_intent=state.active_intent or "english",
                context_note=f"User wants to continue learning about {topic}.")
        return result

    # Short message with known active topic
    if len(message.strip().split()) <= 5 and topic:
        if topic.lower() in n:
            result.update(is_followup=True,
                resolved_intent=state.active_intent or "grammar",
                context_note=f"User mentioned active topic {topic}. Continue teaching.")

    return result