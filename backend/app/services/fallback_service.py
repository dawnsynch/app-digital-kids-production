from __future__ import annotations


def mock_revision_questions(grade: int, term: int, subject: str, topic: str, difficulty: str, count: int) -> dict:
    questions = []
    for i in range(1, count + 1):
        questions.append(
            {
                "id": i,
                "question": f"Grade {grade} {subject} question {i}: Explain key idea {i} about {topic} and give one example.",
                "expected_answer": f"The learner should explain a correct idea about {topic} and give a simple example.",
                "marking_guide": "Award 1 mark for a correct explanation and 1 mark for a relevant example.",
                "marks": 2,
                "skill_tested": "Understanding and application",
            }
        )
    return {"questions": questions}


def mock_learning_package(grade: int, subject: str, topic: str, difficulty: str, count: int) -> dict:
    questions = mock_revision_questions(grade, 1, subject, topic, difficulty, count)["questions"]
    return {
        "lesson_title": f"Learning {topic}",
        "objectives": [
            f"Explain the main idea of {topic} in your own words.",
            f"Use {topic} in a simple example.",
        ],
        "explanation": (
            f"{topic} is an important part of {subject}. Start by identifying the main idea, "
            "then connect it to something familiar. Work through one step at a time and check each step."
        ),
        "key_concepts": [f"The meaning of {topic}", "A clear step-by-step method", "Checking an answer"],
        "worked_examples": [{
            "title": "A guided example",
            "problem": f"Show how you would explain one simple example of {topic}.",
            "steps": ["Identify what the example asks.", "Apply the main idea.", "Check that the explanation is clear."],
            "solution": f"A correct example clearly applies the main idea of {topic} and explains why it works.",
        }],
        "questions": questions,
    }


def mock_bible_learning_package(grade: int, topic: dict, difficulty: str, count: int) -> dict:
    title = topic["title"]
    references = ", ".join(topic["scripture_references"])
    question_templates = [
        {
            "question": f"What is the main event or teaching in {title} connected with {references}?",
            "expected_answer": f"The answer identifies the main event or teaching from the lesson about {title}.",
            "marking_guide": "Award one mark for the correct main idea and one mark for a clear supporting detail.",
            "skill_tested": "Identifying the main idea",
        },
        {
            "question": f"Describe one important detail, action, or teaching from {title} and explain why it matters.",
            "expected_answer": f"The answer describes an accurate detail from {title} and explains its importance.",
            "marking_guide": "Award one mark for an accurate detail and one mark for explaining its importance.",
            "skill_tested": "Bible knowledge and explanation",
        },
        {
            "question": f"What character or spiritual lesson can a learner draw from {title}?",
            "expected_answer": f"The answer states a reasonable character or spiritual lesson supported by {title}.",
            "marking_guide": "Award one mark for a relevant lesson and one mark for connecting it to the topic.",
            "skill_tested": "Interpreting a lesson",
        },
        {
            "question": f"How could a Grade {grade} learner apply one lesson from {title} at home or school?",
            "expected_answer": f"The answer gives a safe, practical action that applies a lesson from {title}.",
            "marking_guide": "Award one mark for a practical action and one mark for a clear link to the lesson.",
            "skill_tested": "Practical application",
        },
        {
            "question": f"Summarise {title} in your own words and include one detail from the lesson.",
            "expected_answer": f"The answer gives a clear summary of {title} and includes one accurate lesson detail.",
            "marking_guide": "Award one mark for a clear summary and one mark for an accurate supporting detail.",
            "skill_tested": "Summarising and recall",
        },
    ]
    questions = [
        {"id": index, **template, "marks": 2}
        for index, template in enumerate(question_templates[:count], start=1)
    ]
    return {
        "lesson_title": f"Learning from {title}",
        "objectives": [f"Retell the main events or teaching in {title}.", "Explain one character lesson in your own words."],
        "scripture_references": topic["scripture_references"],
        "scripture_summary": f"This is a child-friendly paraphrase of the main events and teaching connected with {title}.",
        "story_or_explanation": (
            f"The lesson about {title} helps Grade {grade} learners notice choices, consequences, and hope. "
            "Read the approved passage with a trusted adult or suitable Bible edition, then discuss the main idea."
        ),
        "spiritual_lessons": [f"The events or teaching in {title} invite thoughtful, caring action.", "Every person should be treated with dignity."],
        "practical_examples": [f"Choose one action inspired by {title} to practise at home or school today."],
        "reflection_questions": [f"What part of {title} encourages you?", "How could you practise its character lesson this week?"],
        "questions": questions,
    }


def mock_marking(questions: list[dict], answers: list[dict]) -> dict:
    answer_map = {item["question_id"]: item["answer"] for item in answers}
    marked = []
    score = 0.0
    total = 0.0

    for question in questions:
        qid = question["id"]
        total_marks = float(question.get("marks", 2))
        submitted_answer = answer_map.get(qid, "")
        normalized_answer = submitted_answer.strip()
        awarded = total_marks if len(normalized_answer) > 20 else (total_marks / 2 if normalized_answer else 0)
        score += awarded
        total += total_marks
        marked.append(
            {
                "question_id": qid,
                "question": question["question"],
                "student_answer": submitted_answer,
                "expected_answer": question["expected_answer"],
                "marks_awarded": awarded,
                "total_marks": total_marks,
                "feedback": "Good attempt. Add clearer explanation and examples to improve." if normalized_answer else "No answer provided.",
            }
        )

    percentage = round((score / total) * 100, 2) if total else 0
    return {
        "score": score,
        "total_marks": total,
        "percentage": percentage,
        "overall_feedback": "This is a mock marking result. Connect OpenAI for richer feedback.",
        "weak_areas": ["Give fuller answers", "Use examples"],
        "strengths": ["Attempted the questions"],
        "recommendations": ["Revise the topic again", "Try 3 more practice questions"],
        "marked_questions": marked,
    }


def mock_coding_lesson(grade: int, topic: str, minutes: int) -> dict:
    return {
        "title": f"Coding Lesson: {topic}",
        "explanation": f"Today we learn {topic} in a simple way suitable for Grade {grade}.",
        "real_life_example": "Think of a computer program like a recipe. The computer follows each instruction step by step.",
        "activity": "Write five step-by-step instructions for making a cup of tea. This teaches algorithm thinking.",
        "quiz": ["What is an instruction?", "Why must steps be in order?", "Give one example of an algorithm at home."],
        "parent_notes": f"Spend about {minutes} minutes. Focus on simple examples before code syntax.",
    }


def mock_spiritual_lesson(grade: int, theme: str, minutes: int) -> dict:
    return {
        "title": f"Spiritual Lesson: {theme}",
        "bible_reference": "John 14:27",
        "memory_verse_summary": "Jesus teaches that His peace helps us not to be afraid.",
        "story_lesson": "When children face exams or worries, they can pray, trust God, and do their best.",
        "reflection_questions": ["What can make a child worried?", "How can prayer help?", "What is one peaceful action you can take today?"],
        "practical_activity": "Write one worry on paper, pray about it, and write one positive action you will take.",
        "prayer": "Dear God, help me to trust You, learn well, and live with peace and courage. Amen.",
    }


def mock_hobby_activity(
    grade: int,
    category: str,
    difficulty: str,
    available_time_minutes: int,
    available_materials: str,
    activity_type: str,
) -> dict:
    return {
        "title": f"{category} Creative Challenge",
        "objective": f"Help a Grade {grade} learner practice {category.lower()} through a simple {activity_type.lower()} activity.",
        "materials": [item.strip() for item in available_materials.split(",") if item.strip()] or ["Paper", "Pencil"],
        "steps": [
            "Choose one simple idea you want to create.",
            "Plan it with a quick sketch, rhythm, or list of parts.",
            "Create your first version slowly and carefully.",
            "Improve one detail to make it clearer or more interesting.",
            "Share what you made and explain your favorite part.",
        ],
        "estimated_time": f"{available_time_minutes} minutes",
        "reflection_questions": [
            "What did you enjoy most?",
            "What was tricky, and how did you solve it?",
            "What would you change next time?",
        ],
        "parent_involvement": "A parent can encourage the learner, ask questions, and help gather safe materials.",
        "follow_up_activity": f"Try a slightly harder {category.lower()} activity tomorrow using one new idea.",
    }
