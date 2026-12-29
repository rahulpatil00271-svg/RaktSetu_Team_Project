"""Curated, source-referenced medical & blood donation knowledge base (database-backed)."""

from typing import Dict, List, Optional, Tuple

from config import KNOWLEDGE_CATEGORIES
from database.db import get_db
from database.models import MedicalKnowledge

# Reliable educational articles sourced from widely established public health bodies.
# General educational content only — never diagnoses, prescribes, or invents medical facts.
DEFAULT_ARTICLES: List[Dict[str, str]] = [
    {
        "title": "What Are the Different Blood Groups?",
        "category": "Blood Groups",
        "question": "What are the different blood groups?",
        "answer": (
            "Human blood is most commonly classified using the ABO system (A, B, AB, and O) "
            "combined with the Rh factor (positive + or negative -), forming eight main blood groups: "
            "A+, A-, B+, B-, AB+, AB-, O+, and O-. The group depends on whether specific markers "
            "(antigens) are present on the surface of red blood cells."
        ),
        "source_name": "World Health Organization (WHO) — Blood Safety",
        "source_url": "https://www.who.int/health-topics/blood-safety",
        "published_date": "2024-06-14",
        "keywords": "blood groups abo types a b ab o positive negative antigens eight",
    },
    {
        "title": "What Is the Rh Factor?",
        "category": "Blood Groups",
        "question": "What is Rh factor?",
        "answer": (
            "The Rh factor (Rhesus D antigen) is a protein that may or may not be present on the "
            "surface of red blood cells. If the protein is present, your blood group is Rh positive (+). "
            "If it is absent, your blood group is Rh negative (-). Rh compatibility matters for blood "
            "transfusions and during pregnancy care, which is always managed by medical professionals."
        ),
        "source_name": "NHS — Blood Groups",
        "source_url": "https://www.nhs.uk/conditions/blood-groups/",
        "published_date": "2023-10-10",
        "keywords": "rh factor rhesus positive negative antigen pregnancy transfusion",
    },
    {
        "title": "What Is Blood Compatibility?",
        "category": "Blood Groups",
        "question": "What is blood compatibility?",
        "answer": (
            "Blood compatibility determines which donor blood products can be safely given to a "
            "recipient so the immune system does not react against unfamiliar antigens. For red blood "
            "cells, ABO and Rh groups are checked first; however, hospital blood banks always perform "
            "laboratory crossmatching and antibody screening before any transfusion. Never rely on a "
            "chart or app alone for transfusion compatibility."
        ),
        "source_name": "American Red Cross — Blood Type Basics",
        "source_url": "https://www.redcrossblood.org/donate-blood/blood-types.html",
        "published_date": "2024-05-01",
        "keywords": "compatibility universal donor recipient crossmatch o negative ab positive",
    },
    {
        "title": "Who Can Donate Blood?",
        "category": "Blood Donation",
        "question": "Who can donate blood?",
        "answer": (
            "In general, healthy adults who meet local age, weight, haemoglobin, and health screening "
            "criteria set by national blood transfusion authorities can donate whole blood. Rules vary "
            "by country and blood centre (for example regarding recent travel, medications, tattoos, "
            "or medical conditions). Final donor eligibility is always determined during an in-person "
            "screening by qualified blood bank staff."
        ),
        "source_name": "World Health Organization — Blood Donor Selection",
        "source_url": "https://www.who.int/publications/i/item/9789241548519",
        "published_date": "2024-01-15",
        "keywords": "who can donate eligibility age weight requirements healthy",
    },
    {
        "title": "What Happens During Blood Donation?",
        "category": "Blood Donation",
        "question": "What happens during blood donation?",
        "answer": (
            "A typical whole-blood donation visit has four steps: (1) registration and a brief "
            "health questionnaire, (2) a mini health check (pulse, blood pressure, temperature, "
            "and a quick haemoglobin check), (3) the blood collection itself, which usually takes "
            "about 8–10 minutes using sterile single-use equipment, and (4) a short rest with light "
            "refreshments before leaving."
        ),
        "source_name": "NHS Blood and Transplant — What Happens on the Day",
        "source_url": "https://www.blood.co.uk/the-donation-process/what-happens-on-the-day/",
        "published_date": "2024-03-20",
        "keywords": "process happens during donation steps screening collection needle sterile",
    },
    {
        "title": "How to Prepare for Blood Donation",
        "category": "Donation Preparation",
        "question": "How should someone prepare for blood donation?",
        "answer": (
            "Public health blood services generally advise donors to: get adequate sleep the night "
            "before, eat a balanced meal before arriving (avoiding very fatty foods), drink plenty of "
            "water or non-alcoholic fluids, wear clothing with sleeves that roll up comfortably, and "
            "bring valid photo identification along with a list of any medications you take."
        ),
        "source_name": "American Red Cross — Tips for a Successful Donation",
        "source_url": "https://www.redcrossblood.org/donate-blood/blood-donation-process/before-during-after.html",
        "published_date": "2024-02-10",
        "keywords": "prepare preparation before donating water food sleep checklist",
    },
    {
        "title": "What to Know After Donating Blood",
        "category": "After Donation",
        "question": "What should someone know after donating blood?",
        "answer": (
            "After donating, rest briefly at the refreshment area, keep the bandage dry and on for "
            "several hours, drink extra fluids over the next 24–48 hours, and avoid strenuous lifting "
            "or intense exercise for the rest of the day. If you feel dizzy, lie down with your feet "
            "elevated and contact the blood centre or a doctor if symptoms persist."
        ),
        "source_name": "NHS Blood and Transplant — After Your Donation",
        "source_url": "https://www.blood.co.uk/the-donation-process/after-your-donation/",
        "published_date": "2024-03-20",
        "keywords": "after donation recovery rest fluids dizzy bandage exercise care",
    },
    {
        "title": "Whole Blood vs Blood Components",
        "category": "Blood Components",
        "question": "What is the difference between whole blood and blood components?",
        "answer": (
            "Whole blood contains red blood cells, white blood cells, platelets, and plasma together. "
            "In modern blood banks, a single whole-blood donation is often separated into individual "
            "components—red blood cells (to carry oxygen), platelets (to help clotting), and plasma "
            "(the liquid portion with clotting proteins)—so each patient receives only the specific "
            "component their doctor prescribes."
        ),
        "source_name": "World Health Organization — Blood Transfusion Safety",
        "source_url": "https://www.who.int/health-topics/blood-safety",
        "published_date": "2024-06-14",
        "keywords": "whole blood components plasma red blood cells separation transfusion",
    },
    {
        "title": "What Are Platelets?",
        "category": "Blood Components",
        "question": "What are platelets?",
        "answer": (
            "Platelets are tiny cell fragments in the blood that help form clots to stop bleeding "
            "after an injury. Platelet transfusions are frequently needed during certain cancer "
            "treatments, major surgeries, or severe infections that lower platelet counts. Platelets "
            "have a short shelf life (typically 5–7 days), so regular donations help keep supply steady."
        ),
        "source_name": "American Red Cross — Platelet Donations",
        "source_url": "https://www.redcrossblood.org/donate-blood/how-to-donate/types-of-blood-donations/platelet-donation.html",
        "published_date": "2024-04-12",
        "keywords": "platelets clotting bleeding shelf life transfusion component",
    },
    {
        "title": "What Is Haemoglobin?",
        "category": "General Health Information",
        "question": "What is haemoglobin?",
        "answer": (
            "Haemoglobin is an iron-rich protein inside red blood cells that carries oxygen from the "
            "lungs to tissues throughout the body and returns carbon dioxide to the lungs. Blood banks "
            "check haemoglobin levels before every donation to help protect donor safety. Only a "
            "healthcare professional can interpret whether a specific lab value is normal for you."
        ),
        "source_name": "NHS — Haemoglobin & Blood Tests",
        "source_url": "https://www.nhs.uk/conditions/iron-deficiency-anaemia/",
        "published_date": "2024-02-01",
        "keywords": "haemoglobin hemoglobin iron oxygen protein red blood cell hb",
    },
    {
        "title": "What Is Anaemia?",
        "category": "General Health Information",
        "question": "What is anaemia?",
        "answer": (
            "Anaemia is a condition in which the body has fewer healthy red blood cells or lower "
            "haemoglobin than needed to carry adequate oxygen to tissues. Common symptoms can include "
            "fatigue, weakness, pale skin, or shortness of breath, and causes range from iron or "
            "vitamin deficiency to chronic conditions. If you suspect anaemia, consult a qualified "
            "doctor for proper testing and treatment—never self-diagnose."
        ),
        "source_name": "World Health Organization — Anaemia Fact Sheet",
        "source_url": "https://www.who.int/news-room/fact-sheets/detail/anaemia",
        "published_date": "2023-05-01",
        "keywords": "anaemia anemia fatigue iron deficiency low haemoglobin weakness",
    },
    {
        "title": "What Is the Purpose of a Blood Test?",
        "category": "General Health Information",
        "question": "What is the purpose of a blood test?",
        "answer": (
            "Healthcare professionals order blood tests to assess overall health, evaluate symptoms, "
            "check organ function, monitor ongoing conditions, screen for infections, or confirm "
            "blood group and compatibility before procedures. Individual blood test values should "
            "always be reviewed by a qualified doctor who knows your medical history and reference ranges."
        ),
        "source_name": "NHS — Blood Tests",
        "source_url": "https://www.nhs.uk/conditions/blood-tests/",
        "published_date": "2024-01-18",
        "keywords": "blood test lab cbc report purpose screening diagnosis doctor",
    },
]


def ensure_default_knowledge() -> int:
    """Seed the curated FAQ knowledge base once if empty. Never overwrites admin edits."""
    with get_db() as db:
        if db.query(MedicalKnowledge.id).first() is not None:
            return 0
        for item in DEFAULT_ARTICLES:
            db.add(MedicalKnowledge(**item, is_active=True))
        return len(DEFAULT_ARTICLES)


def list_articles(
    category: str = "All",
    search_query: str = "",
    include_inactive: bool = False,
) -> List[MedicalKnowledge]:
    ensure_default_knowledge()
    q = (search_query or "").strip().lower()
    with get_db() as db:
        query = db.query(MedicalKnowledge)
        if not include_inactive:
            query = query.filter(MedicalKnowledge.is_active.is_(True))
        if category and category != "All":
            query = query.filter(MedicalKnowledge.category == category)
        rows = query.order_by(MedicalKnowledge.category.asc(), MedicalKnowledge.title.asc()).all()
    if not q:
        return rows
    tokens = [t for t in q.split() if len(t) > 1]
    matched = []
    for row in rows:
        hay = f"{row.title} {row.question} {row.answer} {row.keywords or ''} {row.category}".lower()
        if q in hay or any(tok in hay for tok in tokens):
            matched.append(row)
    return matched


def get_knowledge_count() -> int:
    ensure_default_knowledge()
    with get_db() as db:
        return db.query(MedicalKnowledge).filter(MedicalKnowledge.is_active.is_(True)).count()


def create_article(
    title: str,
    category: str,
    question: str,
    answer: str,
    source_name: str,
    published_date: str,
    source_url: str = "",
    keywords: str = "",
) -> Tuple[bool, str]:
    if len((title or "").strip()) < 3 or len((question or "").strip()) < 5:
        return False, "Title and question are required."
    if len((answer or "").strip()) < 15:
        return False, "Please provide a clear, factual educational answer."
    if category not in KNOWLEDGE_CATEGORIES:
        return False, "Please select a valid topic category."
    if len((source_name or "").strip()) < 2:
        return False, "A source reference name is required for all health articles."
    with get_db() as db:
        db.add(
            MedicalKnowledge(
                title=title.strip()[:180],
                category=category,
                question=question.strip()[:260],
                answer=answer.strip(),
                source_name=source_name.strip()[:160],
                source_url=(source_url or "").strip()[:300] or None,
                published_date=(published_date or "").strip()[:30] or "Unspecified",
                keywords=(keywords or "").strip()[:400] or None,
                is_active=True,
            )
        )
    return True, "Knowledge base article added."


def toggle_article_active(article_id: int) -> Tuple[bool, str]:
    with get_db() as db:
        row = db.query(MedicalKnowledge).filter(MedicalKnowledge.id == article_id).first()
        if not row:
            return False, "Article not found."
        row.is_active = not row.is_active
        state = "published" if row.is_active else "hidden"
        return True, f"Article '{row.title}' is now {state}."


def delete_article(article_id: int) -> Tuple[bool, str]:
    with get_db() as db:
        row = db.query(MedicalKnowledge).filter(MedicalKnowledge.id == article_id).first()
        if not row:
            return False, "Article not found."
        db.delete(row)
        return True, "Article deleted."
