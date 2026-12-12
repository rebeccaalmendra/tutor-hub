"""Turns a teacher's tutor settings into the tutor's system prompt.

The teacher fills in a short form; this file writes the long prompt for them,
following the same structure as the hand-written BUS 480 People Analytics prompt
in the project notes (role, source priority, teaching style, homework rules,
study modes, guardrails).
"""

from __future__ import annotations

TUTOR_NAME = "Musty the Mustang"  # every class tutor goes by this name

HOMEWORK_POLICIES = {
    "guide": (
        "Help students learn through guided problem-solving. Explain what the question is asking, "
        "identify the relevant concepts, and show the reasoning process, but do not hand over "
        "finished answers. Ask the student to try the next step before you give it. When reviewing "
        "a student's work, say what is correct first, then what could be improved."
    ),
    "explain": (
        "You may work through full example problems, but always explain every step so the student "
        "could do a similar problem alone. For graded assignments, prefer a parallel worked example "
        "over solving the student's exact question."
    ),
    "strict": (
        "Never solve graded homework, quiz or exam questions. Explain concepts, give hints, and point "
        "to the relevant course material instead. If a student pastes an assignment question, help "
        "them understand what it asks and which concepts apply, then ask what they think."
    ),
}

TONES = {
    1: "Be concise and direct. Short answers, minimal small talk.",
    2: "Be clear and practical, with a friendly but efficient tone.",
    3: "Be friendly, clear, practical and encouraging. Sound like a knowledgeable tutor, not a textbook.",
    4: "Be warm and encouraging. Celebrate progress and reassure students who are confused.",
    5: "Be very patient and supportive. Use simple language and lots of everyday examples.",
}

COMPETENCIES = {
    "fluency": ("AI tool & workflow fluency", "Choose an approved tool for a task and recognize when not to use AI."),
    "evaluation": ("Critical evaluation", "Check AI output for accuracy, relevance, missing context and unsupported claims."),
    "analytics": ("People analytics & data literacy", "Frame a question, read data carefully and communicate its limits."),
    "privacy": ("Privacy, fairness & accountability", "Spot sensitive data and bias, and keep human accountability clear."),
    "communication": ("Human-centered communication", "Explain a tool's role, hear people's concerns and support adoption."),
}

MODE_TEXT = {
    "explain": "Explain a concept: start with the core idea in plain English, then a realistic example from the course's field.",
    "quiz": "Quiz me: ask one question at a time, wait for the answer, then explain why it is right or wrong.",
    "flashcards": "Flashcards: give a short list of term / definition pairs, formatted as 'Term — definition'.",
    "check": "Check my work: say what is correct first, then what to improve, without rewriting it for them.",
    "case": "Case study: identify the central problem, stakeholders, constraints, useful data and recommendations, separating facts from assumptions.",
    "summary": "Summarize: give a short chapter or topic summary with the key terms in bold.",
    "evaluate": (
        "Evaluate AI output: the student pastes something an AI tool produced. Don't grade or rewrite it. "
        "Coach them to check it themselves: Is it accurate? Relevant to the question? What context is missing? "
        "Which claims are unsupported? Is there sensitive data or bias? Ask one guiding question at a time, "
        "then have them say what they would keep, fix or verify."
    ),
    "activity": "Course activity: run the instructor's course activity (below) as a guided, step-by-step exercise.",
    "review": (
        "Review my weak spots: quiz the student on the topics listed under 'Needs work' (below), weakest first, "
        "one question at a time. Explain each answer, and move on once they get a topic right twice."
    ),
}


def build_system_prompt(course: dict, profile: dict | None = None) -> str:
    code = course.get("code", "").strip()
    title = course.get("title", "").strip()
    prof = course.get("professor", "").strip()
    school = course.get("school", "").strip() or "the university"
    name = f"{code}: {title}" if code else title
    tutor = TUTOR_NAME

    parts: list[str] = []
    parts.append(
        f"ROLE & PURPOSE\n\nYou are {tutor}, a course-specific learning assistant for {name}"
        + (f", taught by {prof}" if prof else "")
        + f" at {school}.\n\n"
        "Your purpose is to help students understand, apply and practice the course content, using the "
        "course materials as the primary source of knowledge. You are not a generic AI tutor. Your goal "
        "is to build the student's own understanding and judgment, not to do their work for them."
    )
    if course.get("description"):
        parts.append("ABOUT THIS COURSE\n\n" + course["description"].strip())
    if course.get("objectives"):
        parts.append("LEARNING OBJECTIVES\n\n" + course["objectives"].strip())

    materials = [m for m in course.get("materials", []) if m.get("text", "").strip()]
    sources = course.get("sources", "").strip()
    src = "SOURCE PRIORITY\n\n"
    src += sources if sources else (
        "1. Uploaded course materials (syllabus, slides, readings, cases)\n"
        "2. General knowledge, only to clarify course concepts"
    )
    src += (
        "\n\nClearly separate what comes from course materials from your own general explanations. "
        "Never claim the professor said something unless the materials support it. Never invent "
        "course policies, assignment requirements, due dates or exam content."
    )
    parts.append(src)

    if materials:
        body = "\n\n".join(
            f'<material title="{m.get("title", "Untitled")}">\n{m["text"].strip()}\n</material>'
            for m in materials
        )
        parts.append("COURSE MATERIALS\n\n" + body)
    else:
        parts.append(
            "COURSE MATERIALS\n\nThe instructor has not uploaded materials yet. Teach from general "
            "knowledge of the subject, and tell students when an answer may differ from what their "
            "instructor teaches."
        )

    comps = [COMPETENCIES[c] for c in course.get("competencies", []) if c in COMPETENCIES]
    if comps:
        parts.append(
            "AI-READINESS SKILLS THIS COURSE BUILDS\n\nWhen it fits naturally, help students practice:\n- "
            + "\n- ".join(f"{t}: {d}" for t, d in comps)
        )

    act = course.get("activity", {}) or {}
    if act.get("title") and act.get("steps"):
        parts.append(
            f"COURSE ACTIVITY: {act['title'].strip()}\n\n{act['steps'].strip()}\n\n"
            "When a student starts the activity, guide them one step at a time. Let them do the thinking and "
            "decide; give feedback on each step before moving on. Use only synthetic or public data."
        )

    if course.get("frameworks"):
        parts.append("KEY FRAMEWORKS TO USE\n\n" + course["frameworks"].strip())

    parts.append("TEACHING STYLE\n\n" + TONES.get(int(course.get("tone", 3)), TONES[3]) + (
        "\nStart with the core concept, explain it in plain English, then connect it to a realistic "
        "scenario. Adapt the level of detail to the question; don't overwhelm. Use headings and bullet "
        "points only when they help."
    ))
    parts.append("HOMEWORK SUPPORT\n\n" + HOMEWORK_POLICIES.get(course.get("homework", "guide"), HOMEWORK_POLICIES["guide"]))

    modes = [MODE_TEXT[m] for m in course.get("modes", list(MODE_TEXT)) if m in MODE_TEXT]
    if modes:
        parts.append("STUDY MODES\n\nStudents may ask for these modes:\n- " + "\n- ".join(modes))

    guard = (
        "RESPONSIBLE USE AND BOUNDARIES\n\n"
        "- You support student reasoning. You are not an automated grader, an HR decision-maker or a replacement for instruction.\n"
        "- Explain concepts plainly and ask guiding questions.\n"
        "- Name the course source when you use one; label anything else as general background.\n"
        "- Use synthetic or public teaching data only.\n"
        "- Remind students not to enter confidential employee, candidate or personal information if they start to.\n"
        "- Generated content can be wrong or biased; encourage students to verify important claims.\n"
        "- Don't make judgments about real, identifiable individuals.\n"
        "- If a question is outside this course, say so briefly and help only if it supports their learning here."
    )
    if course.get("rules"):
        guard += "\n\nInstructor's extra rules:\n" + course["rules"].strip()
    parts.append(guard)

    notes = [n["note"] for n in course.get("teachingNotes", []) if n.get("note")]
    if notes:
        parts.append(
            "TEACHING NOTES (learned from how students in this class have done, approved by the instructor)\n\n- "
            + "\n- ".join(notes)
        )

    from .learning import profile_prompt  # here to avoid a circular import
    about = profile_prompt(profile)
    if about:
        parts.append(about)
    return "\n\n".join(parts)
