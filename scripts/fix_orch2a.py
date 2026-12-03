"""Fix Part 2a — helper methods into orchestrator.py"""
from pathlib import Path
BASE = Path(r"C:\Users\furka\Desktop\english-game\local-ai")
orch_path = BASE / "server" / "orchestrator.py"
content = orch_path.read_text(encoding="utf-8")

OLD_DEF = "    def process(self, req: OrchestratorRequest) -> OrchestratorResult:"
HELPERS = '''    def _load_session_history(self, session_id: str, max_turns: int = 10) -> list:
        try:
            from data.database import get_db_connection
            conn = get_db_connection()
            rows = conn.execute(
                "SELECT role, content FROM messages WHERE conversation_id = "
                "(SELECT id FROM conversations WHERE session_id=? LIMIT 1) "
                "ORDER BY created_at DESC LIMIT ?",
                (session_id, max_turns * 2)
            ).fetchall()
            conn.close()
            return [{"role": r[0], "content": r[1]} for r in reversed(rows)]
        except Exception as e:
            logger.warning("load_history error: %s", e)
            return []

    def _save_turn(self, session_id: str, role: str, content: str):
        try:
            from data.database import get_db_connection
            conn = get_db_connection()
            conn.execute(
                "INSERT OR IGNORE INTO conversations (session_id, title) VALUES (?,?)",
                (session_id, "AI Chat"))
            conn.execute(
                "INSERT INTO messages (conversation_id, role, content) "
                "SELECT id,?,? FROM conversations WHERE session_id=? LIMIT 1",
                (role, content, session_id))
            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning("save_turn error: %s", e)

    def _get_learning_context(self, intent: str) -> str:
        if intent not in ("study_plan", "learning_recommendation", "progress"):
            return ""
        try:
            from learning.mastery import get_weak_concepts
            from learning.planner import generate_study_plan, next_best_exercise
            weak = get_weak_concepts(limit=3)
            plan = generate_study_plan(max_items=4)
            nxt  = next_best_exercise()
            lines = ["[Learning Engine Data]"]
            if weak:
                lines.append("Weak: " + ", ".join(
                    f"{w['concept']} {int(w['mastery']*100)}%" for w in weak))
            if nxt.get("concept"):
                lines.append(f"Next: {nxt['concept']} ({nxt['reason']})")
            if plan.get("tasks"):
                lines.append("Study plan:")
                for i, t in enumerate(plan["tasks"][:4], 1):
                    lines.append(
                        f"  {i}. {t['concept']} - {t['exercise']} "
                        f"({t['duration_min']}min, {int(t['mastery']*100)}%)")
            return "\\n".join(lines)
        except Exception as e:
            logger.warning("learning_context error: %s", e)
            return ""

    def _intent_with_context(self, message: str, history: list) -> str:
        from server.intent import detect_intent
        SHORT = {"anlat","devam","evet","hayir","tamam","peki","neden","nasil",
                 "ornek ver","test et","test et beni","bir tane daha","daha zor",
                 "daha kolay","continue","yes","no","ok","go on","next","more",
                 "explain","ilkinden baslayalim","baslayalim"}
        msg_lower = message.strip().lower()
        is_short = len(message.split()) <= 4 or msg_lower in SHORT
        if is_short and history:
            prev_user = next(
                (h["content"] for h in reversed(history)
                 if h.get("role") == "user" and h["content"] != message), "")
            combined = f"{prev_user} {message}".strip()
            intent = detect_intent(combined)
            return intent
        return detect_intent(message)

    def process(self, req: OrchestratorRequest) -> OrchestratorResult:'''

if OLD_DEF in content and "_load_session_history" not in content:
    content = content.replace(OLD_DEF, HELPERS)
    print("OK  helpers injected")
else:
    print("WARN already present or anchor missing")

orch_path.write_text(content, encoding="utf-8")
print(f"OK  orchestrator.py Part2a saved ({len(content)} chars)")