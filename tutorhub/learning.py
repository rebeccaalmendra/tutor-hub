"""How the tutors learn.

Two loops:

1. Each student (per class). After every exchange, Claude reads the last turn and
   notes which topics the student got right, got wrong, was confused about or
   handled confidently. Each topic keeps a mastery score from 0 to 1 that moves a
   little with every observation. Canvas grades feed the same scores. The tutor
   sees the student's strong and weak topics in its instructions and adapts.

2. The tutor itself (per class). Every so often, and whenever the teacher asks,
   the tutor reviews what students struggle with across the class (counts only,
   no names) and proposes changes to its own teaching notes. Nothing changes
   until the teacher approves, so people stay in control.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime

MODEL = "claude-opus-5-5"
REFLECT_EVERY = 15  # new observations in a class before the tutor reviews itself

# How far one observation moves a topic's score toward 1 (good) or 0 (needs work).
EVIDENCE = {
    "correct": (1.0, 0.30),
    "confident": (1.0, 0.15),
    "incorrect": (0.0, 0.30),
    "confused": (0.0, 0.20),
    "asked": (None, 0.0),  # asking about a topic shows interest, not skill
}
STRONG, WEAK = 0.68, 0.42  # two good answers make a topic strong; one wrong answer flags it


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---- profiles ----------------------------------------------------------------

def empty_profile(name: str = "") -> dict:
    return {"name": name, "topics": {}, "observations": 0, "canvas": None, "updatedAt": now()}


def apply_observation(profile: dict, topic: str, evidence: str, note: str = "", source: str = "tutor") -> None:
    topic = topic.strip()[:60]
    if not topic or evidence not in EVIDENCE:
        return
    t = profile["topics"].setdefault(topic, {"score": 0.5, "n": 0, "last": None, "notes": [], "source": source})
    target, weight = EVIDENCE[evidence]
    if target is not None:
        t["score"] = round(t["score"] + (target - t["score"]) * weight, 3)
        t["n"] += 1
    t["last"] = now()
    if note:
        t["notes"] = (t["notes"] + [note[:140]])[-3:]
    profile["observations"] = profile.get("observations", 0) + 1
    profile["updatedAt"] = now()


def strengths_and_gaps(profile: dict | None) -> tuple[list[str], list[str]]:
    if not profile:
        return [], []
    topics = profile.get("topics", {})
    seen = {k: v for k, v in topics.items() if v["n"] >= 1}
    strong = sorted((k for k, v in seen.items() if v["score"] >= STRONG), key=lambda k: -seen[k]["score"])
    weak = sorted((k for k, v in seen.items() if v["score"] <= WEAK), key=lambda k: seen[k]["score"])
    return strong[:6], weak[:6]


def profile_prompt(profile: dict | None) -> str:
    """The part of the tutor's instructions that describes this student."""
    if not profile:
        return ""
    strong, weak = strengths_and_gaps(profile)
    canvas = profile.get("canvas") or {}
    upcoming = canvas.get("upcoming", [])
    if not (strong or weak or upcoming):
        return ""
    lines = ["WHAT YOU KNOW ABOUT THIS STUDENT"]
    if profile.get("name"):
        lines.append(f"Name: {profile['name']}")
    if strong:
        lines.append("Strong topics: " + "; ".join(strong))
    if weak:
        detail = []
        for k in weak:
            notes = profile["topics"][k].get("notes") or []
            detail.append(k + (f" (recent: {notes[-1]})" if notes else ""))
        lines.append("Needs work: " + "; ".join(detail))
    if upcoming:
        lines.append("Coming up in Canvas: " + "; ".join(f"{a['name']} (due {a['due']})" for a in upcoming[:3]))
    lines.append(
        "\nAdapt to this: on weak topics, slow down, check understanding with a quick question, use a fresh "
        "example, and briefly revisit them when they connect to what the student asks. On strong topics, move "
        "faster and raise the challenge with application or 'what if' questions. Help them prepare for upcoming "
        "work by reviewing the concepts, never by doing the graded work. Be encouraging: don't recite scores or "
        "label the student; if they ask what to work on, tell them plainly."
    )
    return "\n".join(lines)


# ---- reading signals from a conversation -------------------------------------

SIGNAL_SCHEMA = {
    "type": "object",
    "properties": {
        "observations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "topic": {"type": "string"},
                    "evidence": {"type": "string", "enum": list(EVIDENCE)},
                    "note": {"type": "string"},
                },
                "required": ["topic", "evidence", "note"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["observations"],
    "additionalProperties": False,
}


def extract_signals(course: dict, profile: dict, history: list[dict], reply: str) -> list[dict]:
    """Ask Claude what the latest exchange shows about the student's understanding."""
    import anthropic

    known = list(profile.get("topics", {}))[:40]
    recent = history[-3:] + [{"role": "assistant", "content": reply}]
    transcript = "\n\n".join(f"{'STUDENT' if m['role'] == 'user' else 'TUTOR'}: {m['content'][:3000]}" for m in recent)
    instructions = (
        f"You assess student understanding for the course {course.get('code', '')} {course.get('title', '')}.\n"
        "Read the latest exchange and list what it shows about the STUDENT's understanding of specific course topics.\n"
        "- correct: the student answered or explained something correctly.\n"
        "- incorrect: the student answered or explained something wrongly.\n"
        "- confused: the student said or showed they don't understand.\n"
        "- confident: the student applied the idea well without help.\n"
        "- asked: the student only asked about the topic.\n"
        "Judge only what the student wrote, not the tutor. Use short topic names (2-5 words) at the level of a "
        "textbook section. Reuse an existing topic name when it fits: "
        + (", ".join(known) if known else "(none yet)")
        + ". Return an empty list if the exchange shows nothing about understanding. Keep each note under 15 words."
    )
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SIGNAL_SCHEMA}},
        system=instructions,
        messages=[{"role": "user", "content": transcript}],
    )
    if response.stop_reason != "end_turn":
        return []
    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        return json.loads(text).get("observations", [])[:6]
    except json.JSONDecodeError:
        return []


# ---- the tutor reviewing itself ------------------------------------------------

REFLECT_SCHEMA = {
    "type": "object",
    "properties": {
        "suggestions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "why": {"type": "string"},
                    "note": {"type": "string"},
                },
                "required": ["title", "why", "note"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["suggestions"],
    "additionalProperties": False,
}


def class_insights(course: dict, profiles: dict) -> dict:
    """Topic stats across every student in a class. Counts only, no names."""
    topics: dict[str, dict] = {}
    for p in profiles.values():
        for name, t in p.get("topics", {}).items():
            if t["n"] < 1:
                continue
            s = topics.setdefault(name, {"students": 0, "struggling": 0, "strong": 0, "total": 0.0, "notes": []})
            s["students"] += 1
            s["total"] += t["score"]
            s["struggling"] += t["score"] <= WEAK
            s["strong"] += t["score"] >= STRONG
            s["notes"] = (s["notes"] + t.get("notes", [])[-1:])[-4:]
    rows = [
        {"topic": k, "students": v["students"], "struggling": v["struggling"], "strong": v["strong"],
         "avg": round(v["total"] / v["students"], 2), "notes": v["notes"]}
        for k, v in topics.items()
    ]
    rows.sort(key=lambda r: (-r["struggling"], r["avg"]))
    return {"students": len(profiles), "topics": rows}


def reflect(course: dict, insights: dict) -> list[dict]:
    """Ask Claude to propose up to three changes to the tutor's teaching notes."""
    import anthropic
    from .prompts import build_system_prompt

    if not insights["topics"]:
        return []
    stats = "\n".join(
        f"- {r['topic']}: {r['students']} students, {r['struggling']} struggling, {r['strong']} strong, "
        f"average {r['avg']}" + (f". Recent notes: {' | '.join(r['notes'])}" if r["notes"] else "")
        for r in insights["topics"][:25]
    )
    instructions = (
        "You help a course tutor improve how it teaches. Below are the tutor's current instructions and what "
        "students in the class are finding hard or easy. Propose at most three specific, practical teaching notes "
        "the tutor should follow from now on, aimed at the topics where students struggle most. Each note is one "
        "or two sentences written as an instruction to the tutor (for example: 'When explaining X, start with a "
        "concrete turnover example before the formula.'). Don't repeat anything already in its instructions or "
        "teaching notes, don't change course policies, and never suggest doing graded work for students. "
        "Return an empty list if nothing is worth changing."
    )
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=MODEL,
        max_tokens=4000,
        output_config={"effort": "medium", "format": {"type": "json_schema", "schema": REFLECT_SCHEMA}},
        system=instructions,
        messages=[{
            "role": "user",
            "content": f"<tutor_instructions>\n{build_system_prompt(course)}\n</tutor_instructions>\n\n"
                       f"<class_progress students=\"{insights['students']}\">\n{stats}\n</class_progress>",
        }],
    )
    if response.stop_reason != "end_turn":
        return []
    text = next((b.text for b in response.content if b.type == "text"), "")
    try:
        items = json.loads(text).get("suggestions", [])[:3]
    except json.JSONDecodeError:
        return []
    return [{"id": uuid.uuid4().hex[:8], "createdAt": now(), "status": "pending", **s} for s in items if s.get("note")]
