from __future__ import annotations

from typing import Any

from fastapi import HTTPException

BIBLE_CATALOG_VERSION = "phase4c1-curated-v1"

# This is a deliberately small, reviewed catalog. It stores references, not
# copyrighted verse text, and can be expanded only through a content review.
_CATEGORIES = (
    ("bible-stories", "Bible Stories", "Understand important Bible stories and their lessons."),
    ("life-and-teachings-of-jesus", "Life and Teachings of Jesus", "Learn from Jesus' actions and teaching."),
    ("christian-values", "Christian Values", "Explore kindness, honesty, forgiveness, and service."),
    ("prayer-and-spiritual-growth", "Prayer and Spiritual Growth", "Build thoughtful habits of prayer and trust."),
    ("character-development", "Character Development", "Grow courage, responsibility, patience, and wisdom."),
    ("bible-knowledge", "Bible Knowledge", "Build age-appropriate Bible knowledge and comprehension."),
)

_TOPICS = (
    ("david-and-goliath", "bible-stories", "David and Goliath", ("1 Samuel 17:1-58",)),
    ("noah-and-the-ark", "bible-stories", "Noah and the Ark", ("Genesis 6:9-22", "Genesis 7:1-24", "Genesis 8:1-22")),
    ("the-good-samaritan", "life-and-teachings-of-jesus", "The Good Samaritan", ("Luke 10:25-37",)),
    ("jesus-calms-the-storm", "life-and-teachings-of-jesus", "Jesus Calms the Storm", ("Mark 4:35-41",)),
    ("the-lost-sheep", "christian-values", "The Lost Sheep", ("Luke 15:1-7",)),
    ("fruit-of-the-spirit", "christian-values", "Fruit of the Spirit", ("Galatians 5:22-23",)),
    ("the-lords-prayer", "prayer-and-spiritual-growth", "The Lord's Prayer", ("Matthew 6:9-13",)),
    ("daniels-courage", "character-development", "Daniel's Courage", ("Daniel 6:1-28",)),
    ("zacchaeus-makes-things-right", "character-development", "Zacchaeus Makes Things Right", ("Luke 19:1-10",)),
    ("books-and-sections-of-the-bible", "bible-knowledge", "Books and Sections of the Bible", ("Luke 24:44-45",)),
)


def _topic_payload(record: tuple[str, str, str, tuple[str, ...]]) -> dict[str, Any]:
    topic_id, category_id, title, references = record
    return {
        "id": topic_id,
        "category_id": category_id,
        "title": title,
        "scripture_references": list(references),
        "supported_grades": [5, 6, 7],
        "verification_status": "technical_review_complete_human_review_pending",
    }


def bible_options_for_grade(grade: int) -> dict[str, Any]:
    if grade not in {5, 6, 7}:
        raise HTTPException(status_code=400, detail="Bible Learning is available for Grades 5 to 7")
    topics = [_topic_payload(record) for record in _TOPICS]
    return {
        "catalog_version": BIBLE_CATALOG_VERSION,
        "scripture_text_policy": "references_and_paraphrases_only",
        "categories": [
            {
                "id": category_id,
                "name": name,
                "description": description,
                "topics": [topic for topic in topics if topic["category_id"] == category_id],
            }
            for category_id, name, description in _CATEGORIES
        ],
        "question_counts": [5],
    }


def bible_topic(category_id: str, topic_id: str, grade: int) -> dict[str, Any]:
    options = bible_options_for_grade(grade)
    for category in options["categories"]:
        if category["id"] != category_id:
            continue
        for topic in category["topics"]:
            if topic["id"] == topic_id:
                return {**topic, "category_name": category["name"]}
        raise HTTPException(status_code=400, detail="The selected Bible topic is not available in this category")
    raise HTTPException(status_code=400, detail="The selected Bible Learning category is not supported")
