"""Activity builder: the professor gives the week's materials and the skill they want
students to solidify; Claude asks a few follow-up questions, then designs a complete,
clickable class activity (student steps plus a teacher guide).

Without Claude connected, a simple template builds the activity so the flow can be
demonstrated; it is clearly marked as a template.
"""

from __future__ import annotations

import json

from .prompts import COMPETENCIES, TUTOR_NAME

MODEL = "claude-opus-5-5"
MAX_MATERIALS = 60_000  # characters of weekly material sent to Claude

TYPES = {
    "auto": "Let Musty the Mustang choose the best format",
    "case": "Case scenario: students work through a realistic workplace situation",
    "roleplay": "Role-play: students take roles (e.g. HR partner, manager, employee) in a conversation",
    "data": "Data investigation: students explore a small synthetic dataset and draw conclusions",
    "debate": "Debate: students argue positions on a contested question",
    "decision": "Decision game: students make a series of choices and see consequences",
    "critique": "Critique AI output: students evaluate an AI-generated draft for accuracy, bias and fit",
    "quiz": "Quick-fire challenge: fast questions with instant feedback",
    "excel": "Excel assignment: students analyze a small synthetic dataset with spreadsheet formulas (in the built-in spreadsheet, or in Excel)",
    "r": "R assignment: students write and run R code on a small synthetic dataset (in the built-in R console, or in RStudio)",
}
FORMATS = {"individual": "individually", "pairs": "in pairs", "groups": "in small groups (3-5)", "class": "as a whole class"}
SETTINGS = {"class": "during class", "homework": "as homework", "online": "online / asynchronously"}
LEVELS = {  # shown to teachers as First look / Practice / Challenge
    "intro": "first look: students are new to this topic, so build understanding step by step",
    "core": "practice: students have learned the basics and are applying them",
    "stretch": "challenge: students know this well and are ready to go further",
}
TECHNICAL = {"excel", "r"}
SUBMIT = {"yes": "Students turn in their work at the end (answers, code or spreadsheet, and any files).",
          "no": "Practice only: nothing is turned in."}
SHEET_FUNCTIONS = "SUM, AVERAGE, COUNT, COUNTA, MIN, MAX, MEDIAN, STDEV, ROUND, ABS, SQRT, IF, AND, OR, NOT, COUNTIF, SUMIF, AVERAGEIF, CORREL"
AI_HELP = {"yes": f"Students may ask {TUTOR_NAME} (the course AI tutor) for hints during the activity.",
           "no": "Students complete this activity without AI help."}


# ---- schemas ---------------------------------------------------------------------

OBJECTIVES_SCHEMA = {
    "type": "object",
    "properties": {"objectives": {"type": "array", "items": {
        "type": "object",
        "properties": {"text": {"type": "string"}, "why": {"type": "string"}},
        "required": ["text", "why"], "additionalProperties": False}}},
    "required": ["objectives"], "additionalProperties": False,
}

QUESTIONS_SCHEMA = {
    "type": "object",
    "properties": {"questions": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "id": {"type": "string"},
            "question": {"type": "string"},
            "why": {"type": "string"},
            "options": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["id", "question", "why", "options"], "additionalProperties": False}}},
    "required": ["questions"], "additionalProperties": False,
}

_QUESTION = {
    "type": "object",
    "properties": {
        "prompt": {"type": "string"},
        "type": {"type": "string", "enum": ["choice", "text"]},
        "options": {"type": "array", "items": {"type": "string"}},
        "answer": {"type": "integer", "description": "Index of the best option for choice questions; -1 for text questions."},
        "feedback": {"type": "string", "description": "Shown after answering: why the best answer is best, or what a strong text answer includes."},
    },
    "required": ["prompt", "type", "options", "answer", "feedback"], "additionalProperties": False,
}

ACTIVITY_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "hook": {"type": "string", "description": "One or two sentences that make a student want to start."},
        "objective": {"type": "string"},
        "minutes": {"type": "integer"},
        "format": {"type": "string"},
        "steps": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "minutes": {"type": "integer"},
                "kind": {"type": "string", "enum": ["read", "scenario", "data", "choice", "write", "discuss", "roleplay", "reflect", "code", "sheet"]},
                "starter": {"type": "string", "description": "For code steps: starter R code with TODO comments. Empty for every other step."},
                "body": {"type": "string", "description": "What the student reads or does in this step. Light markdown allowed (**bold**, lists, tables)."},
                "questions": {"type": "array", "items": _QUESTION},
            },
            "required": ["title", "minutes", "kind", "body", "starter", "questions"], "additionalProperties": False}},
        "tool": {"type": "string", "enum": ["none", "excel", "r"], "description": "The workspace students use: the built-in spreadsheet (excel), R console (r), or none."},
        "dataset": {"type": "string", "description": "For excel and r assignments: a synthetic CSV dataset with a header row (10-40 rows). Empty otherwise."},
        "deliverable": {"type": "string", "description": "What students turn in, in one sentence. Empty if nothing is turned in."},
        "wrapUp": {"type": "string", "description": "A closing reflection prompt for the student."},
        "teacher": {
            "type": "object",
            "properties": {
                "prep": {"type": "string"},
                "facilitation": {"type": "array", "items": {"type": "string"}},
                "debrief": {"type": "array", "items": {"type": "string"}},
                "rubric": {"type": "array", "items": {
                    "type": "object",
                    "properties": {"criterion": {"type": "string"}, "strong": {"type": "string"}, "developing": {"type": "string"}},
                    "required": ["criterion", "strong", "developing"], "additionalProperties": False}},
                "watchFor": {"type": "string", "description": "Common misconceptions to watch for."},
            },
            "required": ["prep", "facilitation", "debrief", "rubric", "watchFor"], "additionalProperties": False,
        },
    },
    "required": ["title", "hook", "objective", "minutes", "format", "tool", "dataset", "deliverable", "steps", "wrapUp", "teacher"],
    "additionalProperties": False,
}


# ---- prompts ---------------------------------------------------------------------

def _course_block(course: dict) -> str:
    comps = [f"{COMPETENCIES[k][0]} ({COMPETENCIES[k][1]})" for k in course.get("competencies", []) if k in COMPETENCIES]
    lines = [f"Course: {course.get('code', '')} {course.get('title', '')}, taught by {course.get('professor', '')} at Cal Poly San Luis Obispo."]
    if course.get("description"):
        lines.append(f"About the course: {course['description']}")
    if course.get("objectives"):
        lines.append(f"Course objectives: {course['objectives']}")
    if course.get("frameworks"):
        lines.append(f"Key frameworks: {course['frameworks']}")
    if comps:
        lines.append("AI-readiness skills this course builds: " + "; ".join(comps))
    return "\n".join(lines)


def _request_block(req: dict) -> str:
    materials = (req.get("materials") or "").strip()[:MAX_MATERIALS]
    parts = [
        f"<week>{req.get('week') or 'This week'}</week>",
        f"<materials>\n{materials or '(No materials pasted. Use the course description and objective.)'}\n</materials>",
        f"<learning_objective>{req.get('objective', '').strip()}</learning_objective>",
        "<details>",
        f"Activity type: {TYPES.get(req.get('type', 'auto'), TYPES['auto'])}",
        f"Length: about {int(req.get('minutes') or 20)} minutes",
        f"Students work {FORMATS.get(req.get('format', 'individual'), 'individually')}, {SETTINGS.get(req.get('setting', 'class'), 'during class')}.",
        f"Level: {LEVELS.get(req.get('level', 'core'), 'core practice')}",
        AI_HELP.get(req.get("aiHelp", "yes"), AI_HELP["yes"]),
        SUBMIT.get(req.get("submit", "yes"), SUBMIT["yes"]),
    ]
    if req.get("notes"):
        parts.append(f"Professor's notes: {req['notes']}")
    parts.append("</details>")
    answers = [a for a in req.get("answers", []) if a.get("answer")]
    if answers:
        parts.append("<follow_up_answers>")
        parts += [f"Q: {a.get('question', '')}\nA: {a['answer']}" for a in answers]
        parts.append("</follow_up_answers>")
    return "\n".join(parts)


DESIGNER = (
    "You design active-learning activities for university business and HR courses. The professor gives you "
    "this week's materials and one skill or learning objective; your job is to save them the work of inventing "
    "an engaging activity themselves.\n\n"
    "A good activity:\n"
    "- makes students DO something with the idea (decide, analyze, argue, build, critique), not just read about it;\n"
    "- is grounded in this week's materials: use their concepts, frameworks and vocabulary, and say which part of "
    "the materials each step draws on;\n"
    "- uses a realistic workplace situation with fictional people and synthetic data only (never real employees "
    "or real personal data), and treats HR decisions ethically: fairness, privacy and human judgment;\n"
    "- fits the time: step minutes add up to the requested length;\n"
    "- builds from easier to harder, with feedback along the way and a reflection at the end;\n"
    "- speaks to students directly (\"you\"), in plain, friendly language.\n"
)


def _call(system: str, user: str, schema: dict, effort: str, max_tokens: int) -> dict:
    import anthropic

    client = anthropic.Anthropic()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=max_tokens,
        thinking={"type": "adaptive"},
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        # If Claude Opus 5.5 declines a request, the API retries it on a fallback model.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        system=system,
        messages=[{"role": "user", "content": user}],
    ) as stream:
        final = stream.get_final_message()
    if final.stop_reason == "refusal":
        raise ValueError("Claude declined to build this activity. Try rewording the objective.")
    if final.stop_reason == "max_tokens":
        raise ValueError("The activity came out too long. Try a shorter length or fewer steps.")
    text = next((b.text for b in final.content if b.type == "text"), "")
    return json.loads(text)


# ---- public functions --------------------------------------------------------------

def suggest_objectives(course: dict, req: dict, use_claude: bool) -> list[dict]:
    if not use_claude:
        return template_objectives(course, req)
    system = DESIGNER + "\nSuggest 4 specific, measurable learning objectives an activity this week could solidify. Start each with an action verb (apply, evaluate, compare, design...). Keep each under 20 words, and the why under 15."
    out = _call(system, _course_block(course) + "\n\n" + _request_block(req), OBJECTIVES_SCHEMA, "low", 4000)
    return out.get("objectives", [])[:4]


def follow_up_questions(course: dict, req: dict, use_claude: bool) -> list[dict]:
    if not use_claude:
        return template_questions(req)
    system = DESIGNER + (
        "\nBefore designing, ask the professor up to 3 short follow-up questions whose answers would most change "
        "the activity (for example the scenario's industry, what students already know, what they should hand in, "
        "a misconception to target). Don't ask about anything the details already answer. Give 3-4 concise answer "
        "options for each so the professor can just click; they can also type their own."
    )
    out = _call(system, _course_block(course) + "\n\n" + _request_block(req), QUESTIONS_SCHEMA, "low", 4000)
    return out.get("questions", [])[:3]


def build(course: dict, req: dict, use_claude: bool) -> dict:
    if not use_claude:
        return template_activity(course, req)
    system = DESIGNER + (
        "\nDesign the complete activity now. Use 3-6 steps. Include at least one choice question with "
        "specific feedback, at least one written response, and end with a reflection that ties back to the "
        "objective. Put any scenario, dataset (as a small markdown table) or AI draft to critique directly in a "
        "step's body so the activity is self-contained. The teacher guide should let a busy professor run it "
        "with five minutes of prep."
    )
    if req.get("type") == "excel":
        system += (
            "\n\nThis is an EXCEL assignment. Set tool to \"excel\" and put a realistic synthetic dataset in `dataset` "
            "as CSV (header row, 15-40 rows, fictional IDs, no real people). Students work in ONE built-in spreadsheet "
            "that starts with this data in columns A onward, row 1 as headers. Use \"sheet\" steps that tell students "
            "exactly which formulas to build and where (e.g. 'In H2, calculate improvement with =E2-D2 and fill it down "
            "to H21'; 'In K2, use =AVERAGEIF(...)'). Only these functions work in the built-in sheet: " + SHEET_FUNCTIONS + ". "
            "To fill a formula down, students select from the formula cell down to the last row and click Fill down (Ctrl+D); relative references shift like in Excel, so tell students to use $ absolute references (e.g. $B$2:$B$31) for ranges that must not move. In each step's questions, ask for the result "
            "they found (choice or text) and give the expected value in the feedback. Leave `starter` empty."
        )
    elif req.get("type") == "r":
        system += (
            "\n\nThis is an R assignment. Set tool to \"r\" and put a realistic synthetic dataset in `dataset` as CSV "
            "(header row, 20-40 rows, fictional IDs). It is saved as data.csv in the working directory. Use \"code\" "
            "steps: each has `starter` R code (base R only, no packages; the first step loads the data with "
            "df <- read.csv(\"data.csv\")) with TODO comments for students to complete. All steps share one R session, "
            "so later steps can use objects from earlier ones. Prefer functions like head, str, summary, mean, table, "
            "aggregate, tapply, cor, lm, t.test, boxplot, barplot, plot. In each step's questions, ask what their output "
            "shows and give the expected values in the feedback."
        )
    else:
        system += "\n\nSet tool to \"none\", and leave `dataset` and every step's `starter` empty."
    return _call(system, _course_block(course) + "\n\n" + _request_block(req), ACTIVITY_SCHEMA, "medium", 16000)


def revise(course: dict, req: dict, activity: dict, feedback: str, use_claude: bool) -> dict:
    if not use_claude:
        raise ValueError("Revising needs Claude connected.")
    system = DESIGNER + "\nYou designed the activity below. Revise it following the professor's feedback. Keep everything they didn't ask to change."
    user = (_course_block(course) + "\n\n" + _request_block(req) + "\n\n<current_activity>\n"
            + json.dumps(activity) + "\n</current_activity>\n\n<professor_feedback>" + feedback + "</professor_feedback>")
    return _call(system, user, ACTIVITY_SCHEMA, "medium", 16000)


# ---- templates (used when Claude isn't connected) -------------------------------------

def template_objectives(course: dict, req: dict) -> list[dict]:
    topic = (req.get("week") or course.get("title") or "this week's topic").strip()
    return [
        {"text": f"Apply the main framework from {topic} to a realistic workplace case", "why": "Moves from knowing to doing"},
        {"text": f"Evaluate an AI-generated answer about {topic} for accuracy and bias", "why": "Builds AI-readiness"},
        {"text": f"Compare two approaches from {topic} and justify a recommendation", "why": "Practices judgment"},
        {"text": f"Explain {topic} to a non-expert manager in plain language", "why": "Builds communication"},
    ]


def template_questions(req: dict) -> list[dict]:
    return [
        {"id": "industry", "question": "What kind of organization should the scenario be set in?", "why": "Makes the case feel real to your students",
         "options": ["Tech startup", "Hospital or healthcare", "Retail chain", "Public agency"]},
        {"id": "prior", "question": "How familiar are students with this topic already?", "why": "Sets the starting difficulty",
         "options": ["Brand new this week", "Covered in lecture", "Practiced before"]},
        {"id": "output", "question": "What should students hand in at the end?", "why": "Shapes the final step",
         "options": ["Nothing, discussion only", "A short written recommendation", "Their answers to each step"]},
    ]


def sample_employees(n: int = 30) -> str:
    """A small synthetic HR dataset (fixed seed, no real people)."""
    import random
    rnd = random.Random(497)
    rows = ["employee_id,department,tenure_years,overtime_hrs,engagement,salary_k,left"]
    for i in range(1, n + 1):
        dept = rnd.choice(["ICU", "Emergency", "Med-Surg", "Pediatrics"])
        ot = round(max(0, rnd.gauss({"ICU": 11, "Emergency": 6, "Med-Surg": 4, "Pediatrics": 2}[dept], 2)), 1)
        eng = round(min(5, max(1, rnd.gauss(4.3 - ot * 0.12, 0.4))), 1)
        left = 1 if rnd.random() < min(0.9, 0.05 + ot * 0.04 + (4 - eng) * 0.1) else 0
        rows.append(f"E{i:03d},{dept},{round(rnd.uniform(0.3, 12), 1)},{ot},{eng},{rnd.randint(68, 104)},{left}")
    return "\n".join(rows)


def template_technical(course: dict, req: dict, tool: str) -> dict:
    minutes = int(req.get("minutes") or 30)
    objective = req.get("objective", "").strip() or "Analyze HR data to answer a workforce question"
    week = req.get("week") or "this week"
    split = [max(3, round(minutes * f)) for f in (0.3, 0.35, 0.2, 0.15)]
    if tool == "excel":
        steps = [
            {"title": "Explore the data", "minutes": split[0], "kind": "sheet", "starter": "",
             "body": "The spreadsheet holds 30 synthetic employee records. Column G (`left`) is 1 if the person left this year.\n\n- In **I1** type `Turnover rate`, and in **J1** enter `=AVERAGE(G2:G31)`.\n- In **I2** type `Avg overtime`, and in **J2** enter `=AVERAGE(D2:D31)`.",
             "questions": [{"prompt": "What is the overall turnover rate (J1)?", "type": "text", "options": [], "answer": -1, "feedback": "Format it as a percentage: the share of the 30 employees with left = 1."}]},
            {"title": "Compare departments", "minutes": split[1], "kind": "sheet", "starter": "",
             "body": "List the departments in **I4:I7** (ICU, Emergency, Med-Surg, Pediatrics). In **J4** use `=AVERAGEIF($B$2:$B$31,I4,$G$2:$G$31)` for each department's turnover rate, and in **K4** `=AVERAGEIF($B$2:$B$31,I4,$D$2:$D$31)` (the `$` signs keep the ranges fixed when you fill down) for its average overtime. Then select J4:K7 and click **Fill down**.",
             "questions": [{"prompt": "Which department has the highest turnover?", "type": "choice", "options": ["ICU", "Emergency", "Med-Surg", "Pediatrics"], "answer": 0, "feedback": "ICU: it also has the most overtime, the pattern worth investigating."}]},
            {"title": "Check the relationship", "minutes": split[2], "kind": "sheet", "starter": "",
             "body": "In **I9** type `Overtime vs. engagement` and in **J9** enter `=CORREL(D2:D31,E2:E31)`.",
             "questions": [{"prompt": "What does the correlation tell you, and what can't it tell you?", "type": "text", "options": [], "answer": -1, "feedback": "A negative value means more overtime goes with lower engagement. It doesn't prove overtime causes it."}]},
            {"title": "Recommend", "minutes": split[3], "kind": "write", "starter": "", "body": "Use your numbers.",
             "questions": [{"prompt": "Write a 3-4 sentence recommendation to the VP, citing at least two of your results.", "type": "text", "options": [], "answer": -1, "feedback": "Strong answers cite specific numbers and note a limitation."}]},
        ]
    else:
        steps = [
            {"title": "Load and explore", "minutes": split[0], "kind": "code",
             "starter": "df <- read.csv(\"data.csv\")\nhead(df)\nstr(df)\n\n# TODO: what share of employees left? (hint: mean of df$left)\n",
             "body": "The data has 30 synthetic employee records; `left` is 1 if the person left this year. Run the code, then finish the TODO.",
             "questions": [{"prompt": "What is the overall turnover rate?", "type": "text", "options": [], "answer": -1, "feedback": "mean(df$left) gives the share who left."}]},
            {"title": "Turnover by department", "minutes": split[1], "kind": "code",
             "starter": "# Turnover rate and average overtime by department\naggregate(cbind(left, overtime_hrs) ~ department, data = df, FUN = mean)\n\n# TODO: make a bar chart of turnover by department with barplot()\n",
             "body": "Compare departments.",
             "questions": [{"prompt": "Which department has the highest turnover?", "type": "choice", "options": ["ICU", "Emergency", "Med-Surg", "Pediatrics"], "answer": 0, "feedback": "ICU, which also has the most overtime."}]},
            {"title": "Overtime and leaving", "minutes": split[2], "kind": "code",
             "starter": "# Do leavers work more overtime?\nboxplot(overtime_hrs ~ left, data = df, names = c(\"Stayed\", \"Left\"))\n\n# TODO: run t.test(overtime_hrs ~ left, data = df)\n",
             "body": "Test whether leavers worked more overtime.",
             "questions": [{"prompt": "What does the t-test suggest, and what can't it prove?", "type": "text", "options": [], "answer": -1, "feedback": "Leavers worked more overtime on average; a small p-value says the gap is unlikely to be chance, but it doesn't prove overtime caused them to leave."}]},
            {"title": "Recommend", "minutes": split[3], "kind": "write", "starter": "", "body": "Use your results.",
             "questions": [{"prompt": "Write a 3-4 sentence recommendation citing your results.", "type": "text", "options": [], "answer": -1, "feedback": "Strong answers cite specific numbers and note a limitation."}]},
        ]
    return {
        "title": f"{week}: {'Excel' if tool == 'excel' else 'R'} workforce analysis",
        "hook": "Turnover is climbing and leadership wants answers backed by data. Here's the dataset; find out what's going on.",
        "objective": objective, "minutes": minutes,
        "format": FORMATS.get(req.get("format", "individual"), "individually").capitalize(),
        "tool": tool, "dataset": sample_employees(),
        "deliverable": "Your completed " + ("spreadsheet" if tool == "excel" else "R code and output") + " and your recommendation." if req.get("submit", "yes") == "yes" else "",
        "steps": steps,
        "wrapUp": "What did the data show, and what would you want to know before acting on it?",
        "teacher": {
            "prep": "Built from a template because Claude isn't connected. Connect Claude for an assignment designed from your materials.",
            "facilitation": ["Share the link; students work in the page or in " + ("Excel" if tool == "excel" else "RStudio") + " and upload their file.", "Check in during step 2."],
            "debrief": ["Which department stood out, and why might that be?", "Why isn't correlation proof of cause?"],
            "rubric": [{"criterion": "Correct analysis", "strong": "Formulas/code run and give correct results", "developing": "Errors or missing steps"},
                       {"criterion": "Interpretation", "strong": "Cites numbers and limits", "developing": "Restates output only"}],
            "watchFor": "Treating correlation as causation.",
        },
    }


def template_activity(course: dict, req: dict) -> dict:
    if req.get("type") in TECHNICAL:
        return template_technical(course, req, req["type"])
    minutes = int(req.get("minutes") or 20)
    objective = req.get("objective", "").strip() or "Apply this week's key idea"
    answers = {a.get("id"): a.get("answer") for a in req.get("answers", [])}
    org = (answers.get("industry") or "mid-sized company").split(" or ")[0].lower()
    org = ("an " if org[0] in "aeiou" else "a ") + org
    week = req.get("week") or "this week's materials"
    excerpt = " ".join((req.get("materials") or "").split())[:420]
    split = [max(2, round(minutes * f)) for f in (0.15, 0.3, 0.35, 0.2)]
    return {
        "title": f"{week}: put it to work",
        "hook": f"You've just joined the people team at {org}, and your manager needs your help today.",
        "objective": objective,
        "minutes": minutes,
        "format": FORMATS.get(req.get("format", "individual"), "individually").capitalize(),
        "tool": "none", "dataset": "", "deliverable": "Your answers to each step." if req.get("submit", "yes") == "yes" else "",
        "steps": [
            {"title": "Warm up", "minutes": split[0], "kind": "read",
             "body": f"Skim the key idea from {week}." + (f"\n\n> {excerpt}…" if excerpt else "") + "\n\nIn one sentence, what is it for?",
             "questions": [{"prompt": "In one sentence, what problem does this idea help HR solve?", "type": "text", "options": [], "answer": -1,
                            "feedback": "A strong answer names a real workplace problem and how the idea helps with it."}]},
            {"title": "The situation", "minutes": split[1], "kind": "scenario",
             "body": f"At {org}, turnover in one team doubled this year. Your manager, **Jordan Lee**, wants to act fast and asks you what to do first.",
             "questions": [{"prompt": "What should you do first?", "type": "choice",
                            "options": ["Launch a new perks program right away", "Define the question and gather evidence before acting", "Ask an AI tool for the answer and send it to Jordan", "Wait and see if it fixes itself"],
                            "answer": 1, "feedback": "Start by framing the question and looking at evidence. Acting without it risks solving the wrong problem."}]},
            {"title": "Apply it", "minutes": split[2], "kind": "write",
             "body": f"Use this week's idea to work toward the objective: **{objective}**.",
             "questions": [{"prompt": "Write a short recommendation for Jordan (3-5 sentences). Name the evidence you'd use.", "type": "text", "options": [], "answer": -1,
                            "feedback": "Strong answers connect the idea to the case, name specific evidence and note one risk or limitation."}]},
            {"title": "Reflect", "minutes": split[3], "kind": "reflect",
             "body": "Look back at your recommendation.",
             "questions": [{"prompt": "What would change your recommendation, and what would you want a human to double-check?", "type": "text", "options": [], "answer": -1,
                            "feedback": "Good reflections name an assumption and where human judgment matters."}]},
        ],
        "wrapUp": f"How does today's activity connect to the objective: {objective}?",
        "teacher": {
            "prep": "Built from a template because Claude isn't connected. Connect Claude for an activity designed from your materials.",
            "facilitation": ["Give students the link and the time limit.", "Circulate during 'Apply it' and ask for their evidence.", "Leave five minutes for the debrief."],
            "debrief": ["What did most people choose first, and why?", "What evidence did you find most convincing?"],
            "rubric": [{"criterion": "Uses the concept", "strong": "Applies it accurately to the case", "developing": "Mentions it without applying it"},
                       {"criterion": "Evidence", "strong": "Names specific, relevant evidence", "developing": "Relies on opinion"}],
            "watchFor": "Jumping to solutions before defining the problem.",
        },
    }
