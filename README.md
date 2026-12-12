# Tutor Hub

**Senior project:** AI Integration in the Management & Human Resources Curriculum

A hub of course tutors. Teachers set up a tutor for their class in three short steps. Students pick a class and study with it: they can ask questions, get concepts explained, take quizzes, make flashcards, get feedback on their work and walk through case studies. The tutor guides students through the reasoning and doesn't hand over answers, following the "learning-first assistant" idea in the project notes.

## What's in it

- **Learn:** students pick a class and study with its tutor: ask, explain, quiz, flashcards, check my work, case study, summarize, **evaluate AI output**, and the instructor's **course activity**, run one step at a time.
- **Teach:** a dashboard of tutors with pathway status, usage, study-mode mix and **skill coverage** across the five competencies, plus a three-step tutor setup with a live test chat.
- **Project:** the roadmap from the team's curriculum hub: overview and priorities, deliverables, the five AI-readiness competencies, course pathways (with a button to open or set up each tutor), timeline, learning-assistant boundaries and the faculty interview guide.

Every tutor follows the learning-assistant boundaries: it supports student reasoning, isn't a grader or HR decision-maker, names course sources and labels general background, and uses synthetic or public data only.

## How the tutors learn

**Each student.** After every answer, Claude reads the exchange in the background and notes which topics the student got right, got wrong, was confused about or handled confidently. Each topic keeps a 0–1 mastery score. The tutor sees the student's strong and weak topics and adapts: it slows down and checks understanding on weak topics, and raises the challenge on strong ones. Students see their own progress, can run **Review weak spots**, and can clear their progress anytime.

**Canvas.** A student can connect their own Canvas account with a personal access token. The hub reads only that student's courses, scores and due dates. Scores of 90% or more count as strengths, scores under 70% become topics to work on, and upcoming assignments get prep help (never the answers). The token stays in `data/canvas.json` on this computer. Some schools turn off personal tokens; those need a developer key from the Canvas admin.

**The tutor itself.** Every 15 observations in a class (or when the teacher asks), the tutor reviews what students struggle with (counts only, no names) and proposes up to three changes to how it teaches. A suggestion only takes effect once the teacher approves it under **Teach → Insights**, and teachers can remove approved notes anytime.

## Activity builder

Teachers don't have to invent activities. Under **Teach → Activities**:

1. Paste the week's materials (or upload a text file) and name the week.
2. Write the skill or learning objective, or pick one Musty the Mustang suggests from the materials.
3. Choose the type (case, role-play, data investigation, debate, decision game, AI critique, quick-fire), length, group size, setting, level, and whether students can ask Musty the Mustang for hints.
4. Answer up to three follow-up questions Claude asks about the activity.
5. Claude designs the full activity: timed steps with a scenario or synthetic data, questions with feedback, a wrap-up reflection, and a teacher guide (facilitation, debrief questions, rubric, misconceptions to watch for).

The teacher reviews it, asks for changes in plain words, and publishes. Publishing creates a link (`/a/<id>`) that opens the student view in a new tab, and lists the activity in that class's tutor. Students' answers stay in their browser; the teacher only sees how many started and finished. Without Claude connected, a simple template stands in so the flow can be shown, and a finished sample activity (BUS 497, "The Turnover Detective") is included.

## Excel and R assignments

Pick **Excel assignment** or **R coding assignment** as the activity type and Claude builds a technical assignment around a synthetic dataset:

- **Excel:** students work in a spreadsheet built into the page (`web/sheet.js`), preloaded with the data. It supports cell references, `$` absolute references, ranges, Fill down, copy/paste, and SUM, AVERAGE, COUNT, COUNTA, MIN, MAX, MEDIAN, STDEV, ROUND, ABS, SQRT, IF, AND, OR, NOT, COUNTIF, SUMIF, AVERAGEIF and CORREL. Students can also download the CSV and work in Excel.
- **R:** students write and run real R in the page with [webR](https://docs.r-wasm.org/webr/latest/) (R compiled to WebAssembly, loaded from webr.r-wasm.org the first time, so it needs internet). The data is `data.csv`, all steps share one R session, and plots show inline. Students can also use RStudio.

**Turning in.** Students turn in their answers, code and output or spreadsheet, plus up to 5 files (e.g. an .xlsx or .R script). Files are saved in `data/uploads/`. Teachers open each submission on the activity page, see the code, output, plots and formulas, download files, and send a score and comments, which the student sees when they reopen the assignment. Turning in again replaces the earlier version.

Samples: **Who's Leaving? Turnover in R** (BUS 497) and **Was the Training Worth It?** (Excel, BUS 3388). Their expected answers are calculated from the datasets.

## Run it on your computer

You need **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/)) and git. It works on Mac and Windows.

**Mac**

```bash
git clone https://github.com/rebeccaalmendra/tutor-hub.git
cd tutor-hub
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m tutorhub.app
```

**Windows** (PowerShell)

```powershell
git clone https://github.com/rebeccaalmendra/tutor-hub.git
cd tutor-hub
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m tutorhub.app
```

Tutor Hub opens in its own window. Add `--browser` to open it in a browser tab instead (http://127.0.0.1:8790). The first run creates the sample courses and activities.

**Turn on Claude.** Without it, the app runs in preview mode: tutors give placeholder replies and the activity builder uses templates. To connect, run `ant auth login`, or set an `ANTHROPIC_API_KEY` from [console.anthropic.com](https://console.anthropic.com), then restart. Each person uses their own key.

**Good to know**

- Each computer keeps its own data in `data/` (courses, student progress, turned-in work). It isn't in git, so teammates don't share it.
- The app only answers on this computer (127.0.0.1). Students on other devices can't open its links yet; that needs it hosted on a server.
- R assignments download webR (about 30 MB) the first time, so they need internet.

## How it's built

| Part | File |
|---|---|
| Server: tutors, usage counts, streamed chat | `tutorhub/app.py` |
| Turns the teacher's settings into the tutor's instructions | `tutorhub/prompts.py` |
| Starter tutors (BUS 497 People Analytics, BUS 3388 Training & Development) | `tutorhub/seed.py` |
| The whole interface | `tutorhub/web/index.html` |
| Student profiles, signal reading, the tutor's self-review | `tutorhub/learning.py` |
| Canvas connection | `tutorhub/canvas.py` |
| Activity builder (Claude prompts, schema, template) | `tutorhub/activities.py` |
| Student activity page (R console, turn-in) | `tutorhub/web/activity.html` |
| Built-in spreadsheet | `tutorhub/web/sheet.js` |
| Project page content (overview, competencies, pathways, timeline, interview guide). Edit this to update the page | `tutorhub/web/project.json` |

- **Model:** Claude Opus 5.5 with adaptive thinking. If it declines a request, the API retries it on a fallback model.
- **Storage:** tutors and usage counts are saved in `data/hub.json`. Each student's chat history stays in their own browser.
- **Privacy:** the server only listens on this computer (127.0.0.1). Every tutor reminds students not to share confidential or personal data.

## Next step: course materials

Each tutor already has a `materials` list, and `prompts.py` puts any materials into the tutor's instructions with a source-priority rule. The upload screen comes next (step 3 of the setup shows where it goes).
