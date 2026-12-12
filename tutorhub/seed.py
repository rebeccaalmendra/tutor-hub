"""Starter tutors, from the senior project notes. Materials get added later."""

SEED_COURSES = [
    {
        "id": "bus-497-people-analytics",
        "code": "BUS 497",
        "title": "People Analytics",
        "professor": "Professor Chase Gharrity",
        "school": "Cal Poly",
        "tutorName": "Musty the Mustang",
        "color": "#e6bd50",
        "description": (
            "Students learn to use data to make strategic HR decisions: employee engagement, turnover "
            "and retention, recruitment and selection, workforce planning, performance and wellness."
        ),
        "objectives": (
            "- Frame an HR problem as an answerable analytics question\n"
            "- Analyze HR data in Excel and R and interpret the results\n"
            "- Tell a clear data story and recommend action\n"
            "- Recognize privacy, bias and fairness risks in employee data"
        ),
        "sources": (
            "1. Required textbook: R for HR: An Introduction to Human Resource Analytics Using R, by David E. Caughlin (rforhr.com)\n"
            "2. Professor's lecture slides\n"
            "3. Course case studies and assignments\n"
            "4. Course syllabus\n"
            "5. General knowledge, only to clarify course concepts"
        ),
        "frameworks": (
            "HR Analytics Project Life Cycle (HRAPLC): 1. Question Formulation, 2. Data Acquisition, "
            "3. Data Management, 4. Data Analysis, 5. Data Interpretation and Storytelling, "
            "6. Deployment and Implementation.\n\n"
            "Strategic question formulation: Strategic Mindset → Problem Definition (problem statement, "
            "decision-makers and stakeholders, scope, goals) → Question Formation. Help students separate "
            "symptoms from root causes, and never treat correlation as causation."
        ),
        "tone": 3,
        "homework": "guide",
        "status": "live",
        "competencies": ["analytics", "evaluation", "privacy"],
        "activity": {
            "title": "Investigate a workforce question with AI",
            "steps": (
                "1. Pick a workforce question (for example: why is first-year turnover rising?) and write it as an answerable research question.\n"
                "2. Decide which variables in a synthetic employee dataset you would need, and why.\n"
                "3. Ask an AI tool for an analysis, then paste its answer here.\n"
                "4. Check the AI analysis: accuracy, missing context, correlation vs. causation, unsupported claims.\n"
                "5. Explain what the data can and can't tell you, and what an HR leader should do next."
            ),
        },
        "modes": ["explain", "quiz", "flashcards", "check", "case", "summary", "evaluate", "activity"],
        "rules": "When giving R code, explain what each important step does. Never fabricate analytical results.",
        "materials": [],
        "starters": [
            "What are the six phases of the HRAPLC?",
            "Help me turn 'turnover is high' into a research question",
            "Help me check an AI-generated turnover analysis",
        ],
    },
    {
        "id": "bus-3388-training",
        "code": "BUS 3388",
        "title": "Training, Developing & Managing Employees",
        "professor": "Dr. Addison Maerz",
        "school": "Cal Poly",
        "tutorName": "Musty the Mustang",
        "color": "#9fd1b4",
        "description": (
            "How organizations design, deliver and evaluate training, and how professionals keep "
            "learning over time, including how AI tools are changing learning and development."
        ),
        "objectives": (
            "- Run a training needs analysis\n"
            "- Write measurable learning objectives\n"
            "- Evaluate training with Kirkpatrick's four levels\n"
            "- Critique an AI-assisted training plan for accuracy and accessibility"
        ),
        "sources": "",
        "frameworks": "ADDIE (Analyze, Design, Develop, Implement, Evaluate); Kirkpatrick's four levels of evaluation.",
        "tone": 4,
        "homework": "guide",
        "status": "live",
        "competencies": ["fluency", "evaluation", "communication"],
        "activity": {
            "title": "Critique an AI-assisted training plan",
            "steps": (
                "1. Choose a job role and a skill gap to train for.\n"
                "2. Write two or three measurable learning objectives.\n"
                "3. Ask an AI tool to draft a short training plan, then paste it here.\n"
                "4. Test the plan against your objectives, accessibility and accuracy. What's missing or wrong?\n"
                "5. Revise the plan and propose how you'd evaluate it with Kirkpatrick's four levels."
            ),
        },
        "modes": ["explain", "quiz", "flashcards", "check", "case", "evaluate", "activity"],
        "rules": "",
        "materials": [],
        "starters": [
            "Explain ADDIE with an example",
            "Is this a good learning objective?",
            "Quiz me on Kirkpatrick's levels",
        ],
    },
]


# A finished example for the activity builder, so the demo has something to open.
SAMPLE_ACTIVITY = {
    "id": "sample-turnover",
    "course": "bus-497-people-analytics",
    "status": "published",
    "source": "sample",
    "starts": 0,
    "completions": 0,
    "inputs": {
        "week": "Week 6: Turnover and retention",
        "materials": "",
        "objective": "Separate symptoms from root causes and frame an answerable people-analytics question",
        "type": "case", "minutes": 25, "format": "pairs", "setting": "class", "level": "core", "aiHelp": "yes", "notes": "",
        "answers": [{"id": "industry", "question": "What kind of organization should the scenario be set in?", "answer": "Hospital or healthcare"}],
    },
    "activity": {
        "title": "The Turnover Detective",
        "hook": "Nurses are leaving Riverbend Health's ICU twice as fast as anywhere else in the hospital. The VP wants to throw money at it by Friday. You have 25 minutes to find out what's really going on.",
        "objective": "Separate symptoms from root causes and frame an answerable people-analytics question",
        "minutes": 25,
        "format": "In pairs",
        "steps": [
            {
                "title": "The ask",
                "minutes": 4,
                "kind": "scenario",
                "body": "You're an HR analyst at **Riverbend Health**, a 600-bed hospital (fictional). This morning the VP of Nursing, **Dana Ortiz**, sent you this:\n\n> \"ICU turnover hit 31% this year. The hospital average is 14%. I want to offer a $10,000 signing bonus for new ICU nurses. Can you back me up with data by Friday?\"\n\nBefore touching any data, remember step 1 of the HR Analytics Project Life Cycle: **Question Formulation**. A good analyst separates what people *see* (symptoms) from *why* it's happening (root causes).",
                "questions": [
                    {
                        "prompt": "Which of these is a symptom, not a root cause?",
                        "type": "choice",
                        "options": ["Nurses are working heavy mandatory overtime", "ICU turnover is 31%", "New managers haven't been trained", "Pay is below the local market"],
                        "answer": 1,
                        "feedback": "The 31% turnover rate is what Dana can see. The other three are possible reasons nurses leave, which is what your analysis needs to test.",
                    }
                ],
            },
            {
                "title": "Read the data",
                "minutes": 7,
                "kind": "data",
                "body": "Here's a synthetic snapshot of four units for the last 12 months:\n\n| Unit | Turnover | Avg. overtime / week | Manager tenure | Engagement (1-5) | Pay vs. market |\n|---|---|---|---|---|---|\n| ICU | 31% | 11.5 hrs | 0.8 yrs | 2.6 | -3% |\n| Emergency | 18% | 6.0 hrs | 4.2 yrs | 3.4 | -4% |\n| Med-Surg | 12% | 3.5 hrs | 6.1 yrs | 3.9 | -3% |\n| Pediatrics | 9% | 2.0 hrs | 5.5 yrs | 4.1 | -2% |\n\nLook across the rows before you decide.",
                "questions": [
                    {
                        "prompt": "Which pattern is most worth investigating first?",
                        "type": "choice",
                        "options": ["Pay, because the ICU is paid below market", "Overtime and manager tenure, because they stand out most in the ICU", "Engagement, because it's the lowest number", "Nothing; four units isn't enough to say anything"],
                        "answer": 1,
                        "feedback": "Every unit is a few percent below market, yet their turnover varies a lot, so pay alone doesn't explain the ICU. Overtime and brand-new management are the clearest differences. Low engagement is probably an effect of those, not a separate cause.",
                    },
                    {
                        "prompt": "What other data would you want before recommending anything, and why?",
                        "type": "text",
                        "options": [],
                        "answer": -1,
                        "feedback": "Strong answers ask for exit interview or stay-survey themes, when people leave (first year vs. later), staffing ratios, and whether turnover rose after the manager change. They also note the privacy rule: use aggregated data, not individual nurses' records.",
                    },
                ],
            },
            {
                "title": "Check the AI's answer",
                "minutes": 6,
                "kind": "scenario",
                "body": "Dana's assistant asked an AI tool to analyze the table. It replied:\n\n> \"The data clearly shows that low pay is causing ICU nurses to leave. A 10% raise and a $10,000 signing bonus will reduce turnover to the hospital average within a year.\"\n\nDecide whether you'd forward this to Dana.",
                "questions": [
                    {
                        "prompt": "What's the biggest problem with the AI's answer?",
                        "type": "choice",
                        "options": ["It should have recommended a larger bonus", "It claims cause and certainty the data can't support, and ignores overtime and management", "AI tools can't read tables", "It's fine; pay is always the main reason people quit"],
                        "answer": 1,
                        "feedback": "Correlation isn't causation, and here pay barely varies between units. The AI states a cause and a guaranteed outcome without evidence. Always check AI output against the data before it reaches a decision-maker.",
                    }
                ],
            },
            {
                "title": "Frame the real question",
                "minutes": 6,
                "kind": "write",
                "body": "Now rewrite Dana's request as an answerable analytics question. Use the strategic question formulation steps:\n\n- **Problem statement:** what's happening, and why it matters (cost, patient care)\n- **Decision-makers and stakeholders:** who acts on this, and who's affected\n- **Scope:** which units, roles and time period\n- **Question:** one specific question the data could answer",
                "questions": [
                    {
                        "prompt": "Write your problem statement and analytics question (4-6 sentences).",
                        "type": "text",
                        "options": [],
                        "answer": -1,
                        "feedback": "For example: \"ICU nurse turnover (31%) is more than double the hospital average, raising agency costs and risking patient care. Dana Ortiz and ICU leadership decide; nurses and patients are affected. Scope: ICU vs. three comparison units, last 24 months. Question: Are overtime hours and manager tenure associated with ICU nurses' decision to leave, after accounting for pay and experience?\"",
                    }
                ],
            },
            {
                "title": "Reflect",
                "minutes": 2,
                "kind": "reflect",
                "body": "Think about Dana's original plan.",
                "questions": [
                    {
                        "prompt": "If Riverbend had paid the signing bonus without this analysis, what might have happened?",
                        "type": "text",
                        "options": [],
                        "answer": -1,
                        "feedback": "New nurses would join the same overtime-heavy unit with an untrained manager, and many would likely leave too. The money treats the symptom, not the cause.",
                    }
                ],
            },
        ],
        "wrapUp": "In one or two sentences: what's the difference between a symptom and a root cause, and why does it matter before you analyze HR data?",
        "teacher": {
            "prep": "Share the link and pair students up. No other materials needed. Works best after the lecture on the HRAPLC and question formulation.",
            "facilitation": [
                "Give pairs 2 minutes on 'The ask', then poll which option they chose.",
                "During 'Read the data', ask pairs to say out loud why pay doesn't explain the ICU.",
                "Have one pair read their framed question aloud and let the class tighten its scope.",
            ],
            "debrief": [
                "Who still thinks pay is the main driver? What evidence would change your mind?",
                "Why is the AI's answer risky even though it sounds confident?",
                "What privacy limits apply if you pulled individual nurses' overtime records?",
            ],
            "rubric": [
                {"criterion": "Symptom vs. cause", "strong": "Clearly separates the turnover rate from testable causes", "developing": "Treats turnover itself as the cause"},
                {"criterion": "Use of data", "strong": "Compares units and notes pay doesn't vary much", "developing": "Picks one number without comparing"},
                {"criterion": "Framed question", "strong": "Specific, scoped, answerable, names stakeholders", "developing": "Vague, e.g. 'Why do nurses quit?'"},
                {"criterion": "AI evaluation", "strong": "Spots the causal overclaim and the missing variables", "developing": "Accepts the AI's answer"},
            ],
            "watchFor": "Students treating correlation as causation, and jumping to pay because it's the most familiar explanation.",
        },
    },
}


# ---- technical sample assignments (Excel and R), with expected answers worked out from the data ----

def _training_data():
    import random
    rnd = random.Random(3388)
    rows = ["trainee_id,department,pre_score,post_score,training_hours,cost_usd"]
    recs = []
    for i in range(1, 21):
        dept = ["Sales", "Support", "Operations"][i % 3]
        pre = rnd.randint(52, 78)
        gain = {"Sales": 16, "Support": 9, "Operations": 5}[dept] + rnd.randint(-4, 6)
        hours = rnd.choice([6, 8, 10, 12])
        recs.append((f"T{i:02d}", dept, pre, min(100, pre + gain), hours, hours * 95 + 150))
    rows += [",".join(map(str, r)) for r in recs]
    return "\n".join(rows), recs


def _pass_opts(passed):
    vals = sorted({passed / 20, min(1, passed / 20 + 0.15), max(0, passed / 20 - 0.2), 1.0})
    return [f"{v:.0%}" for v in vals]


def _excel_sample():
    csv, recs = _training_data()
    gains = [r[3] - r[2] for r in recs]
    avg_gain = sum(gains) / len(gains)
    passed = sum(1 for r in recs if r[3] >= 80)
    by = {d: [r[3] - r[2] for r in recs if r[1] == d] for d in ("Sales", "Support", "Operations")}
    means = {d: sum(v) / len(v) for d, v in by.items()}
    best = max(means, key=means.get)
    total = sum(r[5] for r in recs)
    per_point = total / sum(gains)
    depts = ["Sales", "Support", "Operations"]
    return {
        "id": "sample-training-excel", "course": "bus-3388-training", "status": "published", "source": "sample",
        "starts": 0, "completions": 0,
        "inputs": {"week": "Week 9: Evaluating training (Kirkpatrick)", "materials": "",
                   "objective": "Use spreadsheet formulas to evaluate a training program at Kirkpatrick Level 2 and judge its cost",
                   "type": "excel", "minutes": 35, "format": "individual", "setting": "homework", "level": "core",
                   "aiHelp": "yes", "submit": "yes", "notes": "", "answers": []},
        "activity": {
            "title": "Was the Training Worth It?",
            "hook": "Your company spent thousands on a customer-skills training. The CFO wants to know if it worked, and you have the test scores. Build the analysis in the spreadsheet.",
            "objective": "Use spreadsheet formulas to evaluate a training program at Kirkpatrick Level 2 and judge its cost",
            "minutes": 35, "format": "Individually", "tool": "excel", "dataset": csv,
            "deliverable": "Your completed spreadsheet (or an .xlsx from Excel) and your recommendation to the CFO.",
            "steps": [
                {"title": "Measure the learning", "minutes": 8, "kind": "sheet", "starter": "",
                 "body": "Each row is one trainee (synthetic data). **Kirkpatrick Level 2** asks: did people learn? Compare pre- and post-test scores.\n\n1. In **G1** type `improvement`.\n2. In **G2** enter `=D2-C2`.\n3. Select **G2:G21** and click **Fill down**.\n4. In **I1** type `Avg improvement` and in **J1** enter `=AVERAGE(G2:G21)`.",
                 "questions": [{"prompt": "What is the average improvement (J1), in points?", "type": "text", "options": [], "answer": -1,
                                "feedback": f"About {avg_gain:.1f} points. If you got something very different, check that G2 is =D2-C2 and that you filled it down to row 21."}]},
                {"title": "Who passed?", "minutes": 7, "kind": "sheet", "starter": "",
                 "body": "The passing score is **80**.\n\n1. In **I2** type `Passed` and in **J2** enter `=COUNTIF(D2:D21,\">=80\")`.\n2. In **I3** type `Pass rate` and in **J3** enter `=J2/COUNTA(A2:A21)`.",
                 "questions": [{"prompt": "What share of trainees passed the post-test?", "type": "choice",
                                "options": _pass_opts(passed),
                                "answer": _pass_opts(passed).index(f"{passed / 20:.0%}"),
                                "feedback": f"{passed} of 20 trainees scored 80 or more, a pass rate of {passed / 20:.0%}."}]},
                {"title": "Compare departments", "minutes": 8, "kind": "sheet", "starter": "",
                 "body": "1. Type `Sales`, `Support` and `Operations` in **I5**, **I6** and **I7**.\n2. In **J5** enter `=AVERAGEIF($B$2:$B$21,I5,$G$2:$G$21)`. The `$` signs lock the ranges so they don't move when you fill down.\n3. Select **J5:J7** and click **Fill down**.",
                 "questions": [{"prompt": "Which department improved the most?", "type": "choice", "options": depts, "answer": depts.index(best),
                                "feedback": "Average improvement: " + ", ".join(f"{d} {means[d]:.1f}" for d in depts) + f". {best} gained the most."}]},
                {"title": "What did it cost?", "minutes": 6, "kind": "sheet", "starter": "",
                 "body": "1. In **I9** type `Total cost` and in **J9** enter `=SUM(F2:F21)`.\n2. In **I10** type `Cost per point` and in **J10** enter `=J9/SUM(G2:G21)`.",
                 "questions": [{"prompt": "How much did each point of improvement cost?", "type": "text", "options": [], "answer": -1,
                                "feedback": f"Total cost ${total:,}; about ${per_point:,.0f} per point gained."}]},
                {"title": "Recommend", "minutes": 6, "kind": "write", "starter": "",
                 "body": "Write to the CFO. Your numbers measure **Level 2 (learning)** only.",
                 "questions": [{"prompt": "Was the training worth it? Cite at least two numbers, and name what data you'd need for Level 3 (behavior) or Level 4 (results).", "type": "text", "options": [], "answer": -1,
                                "feedback": "Strong answers cite the improvement and pass rate, note the department differences, and ask for on-the-job behavior or business results (e.g. customer satisfaction, sales) before calling it a success."}]},
            ],
            "wrapUp": "Why can't test scores alone prove a training program paid off?",
            "teacher": {
                "prep": "Assign as homework. Students work in the built-in spreadsheet or download the CSV into Excel and attach their .xlsx.",
                "facilitation": ["Show how Fill down works in 30 seconds before assigning.", "Remind students the dataset is synthetic."],
                "debrief": ["Why did Operations gain the least? What would you check?", "What would Level 4 evidence look like here?"],
                "rubric": [{"criterion": "Formulas", "strong": "All formulas correct and filled down", "developing": "Hard-coded numbers or missing rows"},
                           {"criterion": "Interpretation", "strong": "Cites numbers and Kirkpatrick levels correctly", "developing": "Restates numbers without meaning"},
                           {"criterion": "Recommendation", "strong": "Balanced, names next data to collect", "developing": "Declares success from test scores alone"}],
                "watchFor": "Treating Level 2 learning gains as proof of business results.",
            },
        },
    }


def _r_sample():
    from .activities import sample_employees
    csv = sample_employees()
    rows = [r.split(",") for r in csv.splitlines()[1:]]
    left = [int(r[6]) for r in rows]
    rate = sum(left) / len(left)
    depts = ["ICU", "Emergency", "Med-Surg", "Pediatrics"]
    drate = {d: (lambda v: sum(v) / len(v) if v else 0)([int(r[6]) for r in rows if r[1] == d]) for d in depts}
    top = max(drate, key=drate.get)
    ot = lambda flag: (lambda v: sum(v) / len(v))([float(r[3]) for r in rows if int(r[6]) == flag])
    return {
        "id": "sample-turnover-r", "course": "bus-497-people-analytics", "status": "published", "source": "sample",
        "starts": 0, "completions": 0,
        "inputs": {"week": "Week 6: Turnover and retention", "materials": "",
                   "objective": "Use R to explore turnover data, compare groups and interpret results without overclaiming",
                   "type": "r", "minutes": 40, "format": "individual", "setting": "homework", "level": "core",
                   "aiHelp": "yes", "submit": "yes", "notes": "", "answers": []},
        "activity": {
            "title": "Who's Leaving? Turnover in R",
            "hook": "Riverbend Health gave you a year of (synthetic) nurse data. Use R to find out who's leaving and what might be behind it.",
            "objective": "Use R to explore turnover data, compare groups and interpret results without overclaiming",
            "minutes": 40, "format": "Individually", "tool": "r", "dataset": csv,
            "deliverable": "Your R code and output for each step, plus your recommendation.",
            "steps": [
                {"title": "Load and explore", "minutes": 8, "kind": "code",
                 "starter": "df <- read.csv(\"data.csv\")\nhead(df)\nstr(df)\n\n# TODO: calculate the overall turnover rate\n# (left is 1 if the nurse left, so the mean is the share who left)\n",
                 "body": "Each row is one nurse. `left` is 1 if they left this year. Run the starter code, then finish the TODO.",
                 "questions": [{"prompt": "What is the overall turnover rate?", "type": "text", "options": [], "answer": -1,
                                "feedback": f"mean(df$left) is {rate:.2f}, so about {rate:.0%} of nurses left."}]},
                {"title": "Compare departments", "minutes": 9, "kind": "code",
                 "starter": "rates <- aggregate(cbind(left, overtime_hrs) ~ department, data = df, FUN = mean)\nrates\n\n# TODO: draw a bar chart of turnover by department\n# barplot(rates$left, names.arg = rates$department)\n",
                 "body": "Find the turnover rate and average overtime in each department, then chart turnover.",
                 "questions": [{"prompt": "Which department has the highest turnover?", "type": "choice", "options": depts, "answer": depts.index(top),
                                "feedback": "Turnover by department: " + ", ".join(f"{d} {drate[d]:.0%}" for d in depts) + f". {top} is highest, and it has the most overtime."}]},
                {"title": "Overtime and leaving", "minutes": 9, "kind": "code",
                 "starter": "boxplot(overtime_hrs ~ left, data = df, names = c(\"Stayed\", \"Left\"),\n        ylab = \"Overtime hours per week\")\n\n# TODO: test whether the difference is likely to be chance\n# t.test(overtime_hrs ~ left, data = df)\n",
                 "body": "Do nurses who left work more overtime than those who stayed?",
                 "questions": [{"prompt": "What are the average overtime hours for leavers and stayers, and what does the t-test suggest?", "type": "text", "options": [], "answer": -1,
                                "feedback": f"Leavers averaged about {ot(1):.1f} hours a week and stayers about {ot(0):.1f}. A small p-value means the gap is unlikely to be chance, but it doesn't prove overtime caused anyone to leave."}]},
                {"title": "Model it", "minutes": 8, "kind": "code",
                 "starter": "model <- glm(left ~ overtime_hrs + engagement + tenure_years,\n             data = df, family = binomial)\nsummary(model)\n\n# TODO: which predictors have p-values below 0.05?\n",
                 "body": "A logistic regression looks at several factors at once. Run it and read the coefficients table.",
                 "questions": [{"prompt": "Which factors seem related to leaving once the others are accounted for? What's one limitation of this model?", "type": "text", "options": [], "answer": -1,
                                "feedback": "Look at the Pr(>|z|) column: values under 0.05 suggest a relationship. Here overtime has the strongest positive estimate, but with only 30 nurses none of the factors reach p < 0.05. That's the lesson: a small sample can hide a real effect, and overtime and engagement overlap. Other limits: synthetic data, missing factors like manager quality, and association isn't causation."}]},
                {"title": "Recommend", "minutes": 6, "kind": "write", "starter": "",
                 "body": "Write to the VP of Nursing.",
                 "questions": [{"prompt": "In 3-5 sentences, what should Riverbend investigate or try first? Cite your results.", "type": "text", "options": [], "answer": -1,
                                "feedback": "Strong answers cite the ICU's turnover and overtime gap, propose a test (e.g. reduce mandatory overtime in one unit), and note what the data can't show."}]},
            ],
            "wrapUp": "What's one thing your analysis can't tell Riverbend, and how would you find it out?",
            "teacher": {
                "prep": "Assign as homework. Students code in the built-in R console (no install needed) or in RStudio with the downloaded CSV, then attach their script.",
                "facilitation": ["Demo pressing Run once in class.", "Point students to the hint button if they get an error."],
                "debrief": ["Why might engagement and overtime overlap in the model?", "What would a fair experiment look like?"],
                "rubric": [{"criterion": "Code runs", "strong": "All steps run and TODOs completed", "developing": "Errors or skipped TODOs"},
                           {"criterion": "Interpretation", "strong": "Reads output correctly and cites numbers", "developing": "Misreads or ignores output"},
                           {"criterion": "Caution", "strong": "Notes sample size and causation limits", "developing": "Claims overtime causes turnover"}],
                "watchFor": "Reading a significant p-value as proof of cause.",
            },
        },
    }


TECH_SAMPLES = [_r_sample, _excel_sample]
