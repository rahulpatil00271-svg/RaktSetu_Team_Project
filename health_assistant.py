"""ASK RAKTASETU — Reliable local healthcare information assistant (no paid AI API required).

Uses the curated SQLAlchemy MedicalKnowledge table with transparent source references.
Detects emergency symptom keywords and strictly advises immediate emergency medical care.
Never diagnoses diseases, interprets lab values, or prescribes medication.
"""

import re
from typing import Dict, List

from modules.knowledge_base import ensure_default_knowledge, list_articles

_EMERGENCY_PATTERNS = [
    r"\bchest pain\b",
    r"\bheart attack\b",
    r"\bdifficulty breathing\b",
    r"\bshortness of breath\b",
    r"\bcan'?t breathe\b",
    r"\bsevere bleeding\b",
    r"\buncontrolled bleeding\b",
    r"\bheavy bleeding\b",
    r"\bunconscious\b",
    r"\bpassed out\b",
    r"\bfainted\b",
    r"\bseizure\b",
    r"\bstroke\b",
    r"\bslurred speech\b",
    r"\bfacial droop\b",
    r"\bsuicid",
    r"\boverdose\b",
    r"\bpoisoning\b",
    r"\banaphylaxis\b",
    r"\bsevere allergic\b",
]

_PERSONAL_ADVICE_PATTERNS = [
    r"\bdiagnos",
    r"\bprescrib",
    r"\bwhat medicine\b",
    r"\bwhich medicine\b",
    r"\bdosage\b",
    r"\bshould i take\b",
    r"\bdo i have\b",
    r"\bmy report says\b",
    r"\binterpret my\b",
]

_STOP_WORDS = {
    "what", "is", "are", "the", "a", "an", "of", "for", "to", "in", "on", "with",
    "and", "or", "how", "should", "someone", "can", "who", "during", "after", "about",
    "me", "my", "i", "it", "this", "that", "between", "does", "do", "tell", "know",
}


def detect_emergency(text: str) -> bool:
    low = (text or "").lower()
    return any(re.search(pat, low) for pat in _EMERGENCY_PATTERNS)


def detect_personal_medical_advice(text: str) -> bool:
    low = (text or "").lower()
    return any(re.search(pat, low) for pat in _PERSONAL_ADVICE_PATTERNS)


def _tokenize(text: str) -> List[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [w for w in words if len(w) > 1 and w not in _STOP_WORDS]


def answer_question(user_query: str, category: str = "All") -> Dict:
    """Return a structured, source-cited answer from the curated medical knowledge base."""
    ensure_default_knowledge()
    clean_query = (user_query or "").strip()
    if not clean_query:
        return {
            "kind": "info",
            "title": "Please enter a question",
            "answer": "Choose a suggested question below or type a topic such as blood groups, donation preparation, or haemoglobin.",
            "sources": [],
            "related": [],
        }

    if detect_emergency(clean_query):
        return {
            "kind": "emergency",
            "title": "Potential Medical Emergency — Seek Immediate Care",
            "answer": (
                "If you or someone nearby is experiencing severe or life-threatening symptoms, "
                "do NOT wait for a chat response. Call your local emergency medical service "
                "immediately (for example 108 / 112 in India, 911 in the US/Canada, 999 in the UK) "
                "or go to the nearest hospital emergency department right away."
            ),
            "sources": [
                {
                    "name": "RAKTASETU Emergency Safety Guidance",
                    "url": "",
                    "date": "Active Safety Policy",
                }
            ],
            "related": [],
        }

    if detect_personal_medical_advice(clean_query):
        return {
            "kind": "medical_consult",
            "title": "Please Consult a Qualified Healthcare Professional",
            "answer": (
                "ASK RAKTASETU cannot diagnose medical conditions, interpret personal lab reports, "
                "or prescribe medicines and dosages. Please share your symptoms or blood test "
                "results directly with a qualified doctor. You can use the **Find Nearby Medical Help** "
                "page to search for clinics, doctors, or hospitals in your area."
            ),
            "sources": [
                {
                    "name": "RAKTASETU Medical Safety Boundary",
                    "url": "",
                    "date": "Active Safety Policy",
                }
            ],
            "related": [],
        }

    articles = list_articles(category=category, include_inactive=False)
    query_tokens = _tokenize(clean_query)
    q_low = clean_query.lower()

    scored = []
    for art in articles:
        q_text = art.question.lower()
        t_text = art.title.lower()
        k_text = (art.keywords or "").lower()
        a_text = art.answer.lower()
        score = 0
        if q_low == q_text or q_low in q_text:
            score += 20
        elif q_low in t_text:
            score += 12
        for tok in query_tokens:
            if tok in t_text:
                score += 5
            if tok in q_text:
                score += 4
            if tok in k_text:
                score += 3
            if tok in a_text:
                score += 1
        if score > 0:
            scored.append((score, art))

    scored.sort(key=lambda item: item[0], reverse=True)

    if not scored:
        return {
            "kind": "not_found",
            "title": "No Exact Match in Curated Knowledge Base",
            "answer": (
                "I do not have a verified article matching that exact question, and RAKTASETU "
                "never invents medical facts. For personal health questions or clinical guidance, "
                "please consult a qualified healthcare professional or licensed blood bank. "
                "You can also browse the topic categories to see verified educational articles."
            ),
            "sources": [],
            "related": [a.question for a in articles[:4]],
        }

    best_art = scored[0][1]
    related_qs = [art.question for _, art in scored[1:4]]
    return {
        "kind": "answer",
        "title": best_art.title,
        "category": best_art.category,
        "answer": best_art.answer,
        "sources": [
            {
                "name": best_art.source_name,
                "url": best_art.source_url or "",
                "date": best_art.published_date,
            }
        ],
        "related": related_qs,
    }
