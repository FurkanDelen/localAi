# server/prompts.py
# All prompt templates for the English AI engine.
# All prompts are sent to the local model only. No external services.

from config.settings import CEFR_CONFIGS


def build_reading_prompt(level, topic, word_count, grammar_focus="", style="informative"):
    cfg = CEFR_CONFIGS.get(level.upper())
    if not cfg:
        raise ValueError(f"Invalid CEFR level: {level}.")
    system_prompt = """You are an expert English language teacher specializing in CEFR-aligned reading materials.
CRITICAL RULES:
1. Return ONLY valid JSON. No text before or after the JSON block.
2. Do NOT add markdown code fences. Return raw JSON only.
3. Every field in the JSON schema must be present.
4. The reading text must genuinely match the requested CEFR level.
5. Vocabulary items must appear in the reading text.
6. Questions must be answerable from the text."""
    grammar_instruction = f"\nGRAMMAR FOCUS: The passage should naturally demonstrate: {grammar_focus}" if grammar_focus else ""
    user_prompt = f"""Generate a CEFR {level} level English reading passage about: {topic}

CEFR LEVEL REQUIREMENTS FOR {level}:
- Vocabulary: {cfg["vocabulary_guidance"]}
- Sentences: {cfg["sentence_guidance"]}
- Grammar: {cfg["grammar_guidance"]}
- Length: approximately {word_count} words
- Style: {style}
- Abstraction level: {cfg["abstraction"]}
{grammar_instruction}

Return ONLY this exact JSON structure:

{{
  "title": "A clear title for the passage",
  "level": "{level}",
  "topic": "{topic}",
  "word_count": {word_count},
  "text": "The full reading passage text here...",
  "vocabulary": [
    {{
      "word": "example",
      "definition": "clear definition appropriate for {level} learner",
      "contextual_meaning": "what the word means in the passage",
      "example_sentence": "A new example sentence using this word"
    }}
  ],
  "questions": [
    {{
      "question": "A comprehension question about the passage",
      "answer": "The correct answer based on the passage",
      "question_type": "comprehension"
    }}
  ],
  "grammar_notes": "Brief note about grammar structures used, or empty string"
}}

Include 5-8 vocabulary items and 4-6 comprehension questions.
Vocabulary items must be words that actually appear in the passage text."""
    return system_prompt, user_prompt


def build_chat_system_prompt():
    return """You are a friendly, patient, and encouraging English language teacher AI.
You help learners at all levels from A1 (complete beginner) to C2 (mastery).
Your capabilities include answering grammar questions, explaining vocabulary in context,
generating example sentences, giving constructive feedback, and adapting to the learner level.
Always be encouraging, use clear explanations, and give practical examples.
You run entirely on the user local computer. All conversations are private."""


def build_word_explanation_prompt(word, context, level):
    system_prompt = """You are an English vocabulary expert.
Explain words clearly for the learner CEFR level.
Return ONLY valid JSON with no extra text."""
    user_prompt = f"""Explain the word "{word}" for a {level} level English learner.

Context: "{context}"

Return ONLY this JSON:
{{
  "word": "{word}",
  "level": "{level}",
  "definition": "Clear definition appropriate for {level} learner",
  "contextual_meaning": "What the word means specifically in the given context",
  "part_of_speech": "noun/verb/adjective/etc",
  "example_sentences": ["First example sentence", "Second example sentence"],
  "synonyms": ["synonym1", "synonym2"],
  "difficulty_note": "Why this word might be challenging or useful for {level} learners"
}}"""
    return system_prompt, user_prompt


def build_vocabulary_extraction_prompt(text, level, max_words):
    system_prompt = """You are an English vocabulary expert specializing in CEFR level assessment.
Extract the most important and level-appropriate vocabulary from reading passages.
Return ONLY valid JSON with no extra text."""
    user_prompt = f"""Extract the {max_words} most important vocabulary words from this text for a {level} level English learner.

TEXT:
{text}

Select words that are important for understanding the text, useful for a {level} learner,
not overly basic (skip words like "the", "is", "and").

Return ONLY this JSON:
{{
  "level": "{level}",
  "total_extracted": 0,
  "vocabulary": [
    {{
      "word": "the word exactly as it appears",
      "base_form": "dictionary base form",
      "definition": "clear definition for {level} learner",
      "part_of_speech": "noun/verb/adjective/adverb/etc",
      "context_sentence": "the sentence from the text where this word appears",
      "difficulty": "easy/medium/hard relative to {level} level",
      "example_sentence": "a new example sentence using this word"
    }}
  ]
}}

Extract exactly {max_words} words. Set total_extracted to the actual count."""
    return system_prompt, user_prompt


def build_quiz_prompt(text, level, num_questions, quiz_type):
    system_prompt = """You are an expert English language test designer specializing in CEFR-aligned assessments.
Create quiz questions that accurately test comprehension and language knowledge.
Return ONLY valid JSON with no extra text."""
    type_instruction = {
        "multiple_choice": "Create multiple choice questions with 4 options (A, B, C, D). Only one answer is correct.",
        "true_false": "Create true/false questions based on the text.",
        "short_answer": "Create short answer questions requiring 1-2 sentence answers.",
        "mixed": "Create a mix of multiple choice (60%), true/false (20%), and short answer (20%) questions.",
    }.get(quiz_type, "Create multiple choice questions with 4 options.")
    user_prompt = f"""Create a {level} level English quiz based on this reading passage.

READING PASSAGE:
{text}

QUIZ REQUIREMENTS:
- Number of questions: {num_questions}
- Question type: {type_instruction}
- Level: {level} questions must match this CEFR level
- All answers must be based on the passage content

Return ONLY this JSON:
{{
  "level": "{level}",
  "quiz_type": "{quiz_type}",
  "total_questions": {num_questions},
  "questions": [
    {{
      "number": 1,
      "type": "multiple_choice",
      "question": "Question text here?",
      "options": {{"A": "option1", "B": "option2", "C": "option3", "D": "option4"}},
      "correct_answer": "A",
      "explanation": "Why this answer is correct"
    }}
  ]
}}

For true_false: set options to {{"A": "True", "B": "False"}}, correct_answer to "A" or "B".
For short_answer: set options to {{}}, correct_answer to the expected answer text.
Number questions starting from 1."""
    return system_prompt, user_prompt


def build_reading_analysis_prompt(text, level):
    system_prompt = """You are an expert English language analyst specializing in CEFR level assessment.
Analyze reading passages for difficulty, vocabulary, grammar, and suitability.
Return ONLY valid JSON with no extra text."""
    user_prompt = f"""Analyze this English reading passage for a {level} level learner.

PASSAGE:
{text}

Return ONLY this JSON:
{{
  "target_level": "{level}",
  "estimated_actual_level": "your CEFR level assessment",
  "word_count": 0,
  "analysis": {{
    "vocabulary_complexity": "low/medium/high",
    "grammar_complexity": "low/medium/high",
    "sentence_length_avg": "short/medium/long",
    "readability_score": "easy/moderate/challenging",
    "suitable_for_target_level": true,
    "suitability_notes": "explanation"
  }},
  "strengths": ["strength1", "strength2"],
  "challenges": ["difficulty1", "difficulty2"],
  "key_vocabulary": [
    {{
      "word": "important word",
      "difficulty": "easy/medium/hard for {level}",
      "definition": "brief definition"
    }}
  ],
  "recommendations": "suggestions for using this text with {level} learners"
}}"""
    return system_prompt, user_prompt
