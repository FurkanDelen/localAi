# server/conversation_state.py
from __future__ import annotations
import time, threading, unicodedata
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class ConversationState:
    session_id: str
    active_topic: Optional[str] = None
    active_skill: Optional[str] = None
    active_intent: Optional[str] = None
    active_task: Optional[str] = None
    active_cefr: Optional[str] = None
    active_exercise: Optional[str] = None
    active_question: Optional[str] = None
    last_ai_reply: Optional[str] = None
    study_plan_tasks: list = field(default_factory=list)
    study_plan_index: int = 0
    correction_intensity: str = "medium"
    teaching_mode: str = "adaptive"
    conversation_mode: str = "general"
    turn_count: int = 0
    last_updated: float = field(default_factory=time.time)

    def update_topic(self, topic: str, skill: str = "grammar"):
        self.active_topic = topic
        self.active_skill = skill
        self.last_updated = time.time()

    def update_task(self, task: str):
        self.active_task = task
        self.last_updated = time.time()

    def set_study_plan(self, tasks: list):
        self.study_plan_tasks = tasks
        self.study_plan_index = 0
        self.last_updated = time.time()

    def current_plan_task(self) -> Optional[dict]:
        if self.study_plan_tasks and self.study_plan_index < len(self.study_plan_tasks):
            return self.study_plan_tasks[self.study_plan_index]
        return None

    def advance_plan(self):
        if self.study_plan_index < len(self.study_plan_tasks) - 1:
            self.study_plan_index += 1

    def to_context_string(self) -> str:
        parts = []
        if self.active_topic:
            parts.append(f"Active topic: {self.active_topic}")
        if self.active_task:
            parts.append(f"Current task: {self.active_task}")
        if self.active_exercise:
            parts.append(f"Current exercise: {self.active_exercise[:120]}")
        if self.active_question:
            parts.append(f"Last question asked: {self.active_question[:120]}")
        if self.study_plan_tasks and self.study_plan_index < len(self.study_plan_tasks):
            t = self.study_plan_tasks[self.study_plan_index]
            parts.append(f"Study plan item {self.study_plan_index+1}: {t.get('concept','')}")
        return "\n".join(parts)
