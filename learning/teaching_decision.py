# learning/teaching_decision.py
# Teaching Decision Engine — decides next action based on learner model.
from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

ACTIONS = ['explain','ask','hint','practice','test','correct','review','move_on','transfer']

STRATEGIES = ['direct_explanation','example_first','rule_first','socratic',
              'guided_discovery','contrastive_examples','retrieval_practice','roleplay']

def decide_action(mastery: float, trend: str, streak: int,
                  last_action: str = '', errors: list = None,
                  turn_count: int = 0) -> str:
    errors = errors or []
    if errors and last_action in ('explain','example_first','direct_explanation'):
        return 'correct'
    if mastery < 0.30:
        return 'explain'
    if mastery < 0.50:
        if last_action == 'explain':
            return 'practice'
        if last_action == 'practice' and errors:
            return 'hint'
        return 'practice'
    if mastery < 0.70:
        if last_action in ('practice','hint'):
            return 'test'
        if streak >= 3:
            return 'test'
        return 'practice'
    if mastery < 0.85:
        if streak >= 3:
            return 'transfer'
        return 'test'
    if trend == 'declining':
        return 'review'
    return 'move_on'

def decide_strategy(concept: str, mastery: float, level: str = 'B1',
                    preferred: str = '', best_known: str = '') -> str:
    if best_known:
        return best_known
    if preferred:
        return preferred
    if mastery < 0.30:
        return 'direct_explanation'
    if mastery < 0.50:
        return 'example_first'
    if mastery < 0.70:
        return 'contrastive_examples'
    if mastery < 0.85:
        return 'retrieval_practice'
    return 'socratic'

def decide_difficulty(mastery: float, streak: int, last_correct: bool = True) -> str:
    if mastery >= 0.85 and streak >= 2:
        return 'hard'
    if mastery >= 0.65 and last_correct:
        return 'hard' if streak >= 3 else 'medium'
    if mastery >= 0.50:
        return 'medium'
    if mastery >= 0.30 and last_correct:
        return 'medium'
    return 'easy'

def build_teaching_context(concept: str, mastery_data: dict,
                            errors: list = None, last_action: str = '',
                            turn_count: int = 0, level: str = 'B1',
                            best_strategy: str = '') -> dict:
    errors = errors or []
    mastery = mastery_data.get('mastery', 0.3)
    trend = mastery_data.get('trend', 'unknown')
    streak = mastery_data.get('streak', 0)
    action = decide_action(mastery, trend, streak, last_action, errors, turn_count)
    strategy = decide_strategy(concept, mastery, level, best_known=best_strategy)
    difficulty = decide_difficulty(mastery, streak)
    explanation_depth = _explanation_depth(level, mastery)
    return {
        'concept': concept,
        'action': action,
        'strategy': strategy,
        'difficulty': difficulty,
        'explanation_depth': explanation_depth,
        'mastery': mastery,
        'trend': trend,
        'streak': streak,
        'active_errors': len(errors),
        'turn_count': turn_count,
    }

def _explanation_depth(level: str, mastery: float) -> str:
    lvl = level.upper()
    if lvl in ('A1','A2'):
        return 'very_simple'
    if lvl == 'B1':
        return 'simple' if mastery < 0.5 else 'balanced'
    if lvl == 'B2':
        return 'balanced' if mastery < 0.7 else 'detailed'
    if lvl in ('C1','C2'):
        return 'advanced'
    return 'balanced'

def format_action_instruction(ctx: dict) -> str:
    action = ctx.get('action','explain')
    concept = ctx.get('concept','this topic')
    difficulty = ctx.get('difficulty','medium')
    depth = ctx.get('explanation_depth','balanced')
    strategy = ctx.get('strategy','direct_explanation')
    if action == 'explain':
        style = {'very_simple':'Use very simple language, short sentences, basic examples.',
                 'simple':'Use simple English. Give 1-2 short examples.',
                 'balanced':'Explain clearly with 2-3 examples. Mention common mistakes.',
                 'detailed':'Give a detailed explanation with rules, examples and exceptions.',
                 'advanced':'Give an advanced explanation covering nuance, register and collocations.'}.get(depth,'Explain clearly with examples.')
        return f'TEACH: Explain {concept}. {style}'
    if action == 'practice':
        return f'PRACTICE: Give the learner a {difficulty}-level practice exercise on {concept}. Ask them to produce a sentence or answer a question. Wait for their response.'
    if action == 'test':
        return f'TEST: Ask one {difficulty}-level question to test the learner on {concept}. Do not give hints. Wait for their answer.'
    if action == 'correct':
        return f'CORRECT: The learner made an error. Gently identify the exact mistake, explain why it is wrong, give the corrected version and the rule. Then continue.'
    if action == 'hint':
        return f'HINT: The learner is struggling with {concept}. Give a gentle hint without revealing the full answer.'
    if action == 'review':
        return f'REVIEW: The learner has not practiced {concept} recently and may be forgetting. Do a quick review with one question.'
    if action == 'transfer':
        return f'TRANSFER: The learner knows {concept} well in controlled exercises. Now ask them to use it in a new real-world context or sentence.'
    if action == 'move_on':
        return f'MOVE_ON: The learner has mastered {concept}. Briefly acknowledge this and suggest the next concept to study.'
    return f'Continue teaching {concept}.'
