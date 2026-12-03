# server/assessment_fallback.py
# Hardcoded fallback assessments for all CEFR levels.
# Used when LLM output is truncated or invalid.
# Always returns exactly 5 questions: 3 grammar + 2 vocabulary.

_Q: dict[str, list] = {
    "A1": [
        {"id":1,"type":"grammar","question":"___ is your name?","options":["a) What","b) Where","c) Who","d) How"],"answer":"a) What"},
        {"id":2,"type":"grammar","question":"She ___ a teacher.","options":["a) am","b) is","c) are","d) be"],"answer":"b) is"},
        {"id":3,"type":"grammar","question":"I ___ two brothers.","options":["a) have","b) has","c) having","d) had"],"answer":"a) have"},
        {"id":4,"type":"vocabulary","question":"Opposite of 'big':","options":["a) small","b) tall","c) fast","d) old"],"answer":"a) small"},
        {"id":5,"type":"vocabulary","question":"Which word is a colour?","options":["a) blue","b) table","c) walk","d) happy"],"answer":"a) blue"},
    ],
    "A2": [
        {"id":1,"type":"grammar","question":"She ___ to school every day.","options":["a) go","b) goes","c) going","d) gone"],"answer":"b) goes"},
        {"id":2,"type":"grammar","question":"We ___ dinner when he arrived.","options":["a) eat","b) ate","c) were eating","d) eaten"],"answer":"c) were eating"},
        {"id":3,"type":"grammar","question":"___ you ever been to London?","options":["a) Have","b) Did","c) Do","d) Are"],"answer":"a) Have"},
        {"id":4,"type":"vocabulary","question":"'Exhausted' means very:","options":["a) tired","b) hungry","c) happy","d) cold"],"answer":"a) tired"},
        {"id":5,"type":"vocabulary","question":"She works in a hospital. She is a:","options":["a) nurse","b) pilot","c) chef","d) driver"],"answer":"a) nurse"},
    ],
    "B1": [
        {"id":1,"type":"grammar","question":"If it rains, we ___ stay inside.","options":["a) will","b) would","c) shall","d) should"],"answer":"a) will"},
        {"id":2,"type":"grammar","question":"The report ___ by the team last week.","options":["a) wrote","b) was written","c) has written","d) write"],"answer":"b) was written"},
        {"id":3,"type":"grammar","question":"I wish I ___ more time.","options":["a) have","b) had","c) having","d) has"],"answer":"b) had"},
        {"id":4,"type":"vocabulary","question":"'Ambitious' describes someone who:","options":["a) wants success","b) feels tired","c) looks happy","d) speaks quietly"],"answer":"a) wants success"},
        {"id":5,"type":"vocabulary","question":"Correct collocation with 'decision':","options":["a) make a decision","b) do a decision","c) take a decision","d) have a decision"],"answer":"a) make a decision"},
    ],
    "B2": [
        {"id":1,"type":"grammar","question":"Had she ___ earlier, she wouldn't have missed the train.","options":["a) left","b) leave","c) leaving","d) leaves"],"answer":"a) left"},
        {"id":2,"type":"grammar","question":"The project ___ by end of next month.","options":["a) will complete","b) will have been completed","c) completes","d) has completed"],"answer":"b) will have been completed"},
        {"id":3,"type":"grammar","question":"She insisted that he ___ on time.","options":["a) is","b) be","c) was","d) being"],"answer":"b) be"},
        {"id":4,"type":"vocabulary","question":"'Inevitable' means:","options":["a) certain to happen","b) easy to avoid","c) difficult to find","d) hard to understand"],"answer":"a) certain to happen"},
        {"id":5,"type":"vocabulary","question":"'Draw' collocates with:","options":["a) a conclusion","b) a mistake","c) a journey","d) a decision"],"answer":"a) a conclusion"},
    ],
    "C1": [
        {"id":1,"type":"grammar","question":"Not until recently ___ the extent of the problem.","options":["a) we realised","b) did we realise","c) we did realise","d) realised we"],"answer":"b) did we realise"},
        {"id":2,"type":"grammar","question":"___ as she was, she refused to give up.","options":["a) Exhausted","b) Exhausting","c) Having exhausted","d) She exhausted"],"answer":"a) Exhausted"},
        {"id":3,"type":"grammar","question":"The findings suggest more research ___ conducted.","options":["a) should be","b) should","c) would be","d) must"],"answer":"a) should be"},
        {"id":4,"type":"vocabulary","question":"'Ubiquitous' means:","options":["a) found everywhere","b) very expensive","c) difficult to use","d) rarely seen"],"answer":"a) found everywhere"},
        {"id":5,"type":"vocabulary","question":"'Shed light on' means to:","options":["a) clarify something","b) ignore a problem","c) reduce complexity","d) create confusion"],"answer":"a) clarify something"},
    ],
    "C2": [
        {"id":1,"type":"grammar","question":"Were it not for her, the situation ___ far worse.","options":["a) would have been","b) will have been","c) would be","d) had been"],"answer":"a) would have been"},
        {"id":2,"type":"grammar","question":"The committee recommended the policy ___ forthwith.","options":["a) be rescinded","b) is rescinded","c) was rescinded","d) rescind"],"answer":"a) be rescinded"},
        {"id":3,"type":"grammar","question":"Scarcely ___ sat down when the alarm sounded.","options":["a) had he","b) he had","c) has he","d) he has"],"answer":"a) had he"},
        {"id":4,"type":"vocabulary","question":"'Perspicacious' describes someone who is:","options":["a) keenly perceptive","b) easily confused","c) overly cautious","d) stubbornly persistent"],"answer":"a) keenly perceptive"},
        {"id":5,"type":"vocabulary","question":"'To prevaricate' means to:","options":["a) speak evasively","b) plan carefully","c) argue forcefully","d) act decisively"],"answer":"a) speak evasively"},
    ],
}

_W: dict[str, dict] = {
    "A1": {"prompt":"Write 2 sentences about yourself.","guidance":"Use 'I am' and 'I have'.","min_words":15},
    "A2": {"prompt":"Write about your daily routine.","guidance":"Use simple present tense.","min_words":30},
    "B1": {"prompt":"Describe a memorable past experience.","guidance":"Use past simple and past continuous.","min_words":50},
    "B2": {"prompt":"Discuss advantages and disadvantages of remote work.","guidance":"Use linking language and formal register.","min_words":80},
    "C1": {"prompt":"Evaluate the impact of social media on political discourse.","guidance":"Use hedging language and complex structures.","min_words":120},
    "C2": {"prompt":"Critically assess whether economic growth and sustainability are incompatible.","guidance":"Demonstrate mastery of rhetoric and precise vocabulary.","min_words":150},
}


def get_fallback_assessment(level: str) -> dict:
    """
    Return a hardcoded fallback assessment when LLM generation fails.
    Always valid: exactly 5 questions (3 grammar + 2 vocabulary) + writing_task.
    All CEFR levels A1-C2 supported.
    """
    lvl = level.upper() if level.upper() in _Q else "B1"
    return {
        "level": lvl,
        "total_questions": 5,
        "instructions": "Choose the best answer for each question.",
        "questions": [dict(q) for q in _Q[lvl]],
        "writing_task": dict(_W[lvl]),
        "validation": {
            "grammar_questions": 3,
            "vocabulary_questions": 2,
            "writing_task_present": True,
            "schema_valid": True,
        },
        "source": "fallback_template",
        "note": "Template used because AI response was incomplete. Content is valid and level-appropriate.",
    }