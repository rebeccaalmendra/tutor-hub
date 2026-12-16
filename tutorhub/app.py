"""Tutor Hub: course tutors that teachers set up and students learn with.

    python3 -m tutorhub.app             # opens in its own window (pywebview), or a browser tab
    python3 -m tutorhub.app --browser   # always a browser tab
    python3 -m tutorhub.app --port 8790

The page is served on 127.0.0.1, so only this computer can reach it. When a host
such as Render sets PORT, it listens for outside visitors instead (see README).
Tutors and usage counts are saved in data/hub.json. Chat history stays in the
student's browser.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import threading
import time
import uuid
import webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import activities, auth, canvas, learning, materials
from .prompts import SCHOOL, TUTOR_NAME, build_system_prompt, homework_key
from .seed import SAMPLE_ACTIVITY, SEED_COURSES, TECH_SAMPLES

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = Path(__file__).resolve().parent / "web"
DATA_FILE = ROOT / "data" / "hub.json"
UPLOAD_DIR = ROOT / "data" / "uploads"  # files students turn in: uploads/<activity>/<student>/<file>
MAX_UPLOAD = 25 * 1024 * 1024  # bytes per turn-in request
MATERIALS_DIR = ROOT / "data" / "materials"  # course materials teachers upload; teachers only
CANVAS_FILE = ROOT / "data" / "canvas.json"  # students' Canvas tokens; stays on this computer
MODEL = "claude-opus-5-5"
HEADER = "X-Tutor-Hub"  # browsers can't send this cross-site without permission

MODE_PREFIX = {
    "explain": "[Mode: Explain a concept] ",
    "quiz": "[Mode: Quiz me, one question at a time] ",
    "flashcards": "[Mode: Make flashcards] ",
    "check": "[Mode: Check my work] ",
    "case": "[Mode: Case study walkthrough] ",
    "summary": "[Mode: Summarize] ",
    "evaluate": "[Mode: Evaluate AI output] ",
    "activity": "[Mode: Course activity] ",
    "review": "[Mode: Review my weak spots] ",
}
STUDENT_ID = re.compile(r"^[a-z0-9-]{8,40}$")


# ---- storage -----------------------------------------------------------------

class Store:
    def __init__(self, path: Path, files: materials.MaterialFiles | None = None):
        self.path = path
        self.files = files or materials.MaterialFiles(MATERIALS_DIR)
        self.lock = threading.Lock()
        if path.exists():
            self.data = json.loads(path.read_text())
            # Give starter tutors any fields added since they were first saved.
            for seed in SEED_COURSES:
                c = self.course(seed["id"])
                if c is not None and "competencies" not in c:  # saved before competencies existed
                    c["modes"] = c.get("modes", []) + [m for m in seed["modes"] if m not in c.get("modes", [])]
                    for k, v in seed.items():
                        c.setdefault(k, v)
            self.save()
        else:
            self.data = {"courses": [dict(c) for c in SEED_COURSES], "stats": {}, "activity": {}}
            self.save()
        for c in self.data["courses"]:
            c["tutorName"] = TUTOR_NAME
        self.data.setdefault("profiles", {})  # course id -> student id -> profile
        self.data.setdefault("reflect", {})   # course id -> observations since the tutor last reviewed itself
        self.data.setdefault("activities", [])  # activities built with the activity builder
        self.data.setdefault("submissions", {})  # activity id -> student id -> latest turn-in
        self.data.setdefault("answerLog", {})  # activity id -> student id -> question -> first pick and wrong picks
        if self.migrate():
            self.save()
        if not self.data.get("sampleActivity"):  # add the example once; if a teacher deletes it, it stays gone
            self.data["activities"].append({**json.loads(json.dumps(SAMPLE_ACTIVITY)), "createdAt": learning.now(), "updatedAt": learning.now()})
            self.data["sampleActivity"] = True
            self.save()
        if not self.data.get("techSamples"):  # the Excel and R examples, added once
            for make in TECH_SAMPLES:
                self.data["activities"].insert(0, {**make(), "createdAt": learning.now(), "updatedAt": learning.now()})
            self.data["techSamples"] = True
            self.save()

    def migrate(self) -> bool:
        """Brings courses saved by earlier versions up to date without losing anything."""
        changed = False
        for c in self.data["courses"]:
            hw = homework_key(c.get("homework"))
            if c.get("homework") != hw:  # old options: strict -> concepts, explain -> example
                c["homework"] = hw
                changed = True
            if "customSkills" not in c:
                c["customSkills"] = []
                changed = True
            if c.get("school") != SCHOOL:  # every course is Cal Poly San Luis Obispo
                c["school"] = SCHOOL
                changed = True
            mats = []
            for m in c.get("materials", []) or []:
                if isinstance(m, dict) and "id" not in m and (m.get("text") or "").strip():
                    m = {**self.files.save_text(m["text"]), "title": m.get("title") or "Course material", "use": ""}
                    changed = True
                if isinstance(m, dict) and "id" in m:
                    mats.append(m)
            if mats != c.get("materials"):
                c["materials"] = mats
                changed = True
        return changed

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2))
        tmp.replace(self.path)

    def course(self, cid: str) -> dict | None:
        return next((c for c in self.data["courses"] if c["id"] == cid), None)

    def upsert(self, course: dict) -> dict:
        with self.lock:
            keep = ("id", "code", "title", "professor", "color", "description", "objectives", "sources", "frameworks",
                    "tone", "homework", "competencies", "customSkills", "activity", "modes", "rules", "materials", "starters")
            course = {k: v for k, v in course.items() if k in keep}
            course["tutorName"], course["school"] = TUTOR_NAME, SCHOOL
            course["homework"] = homework_key(course.get("homework"))
            course["customSkills"] = list(dict.fromkeys(str(x).strip()[:80] for x in course.get("customSkills") or [] if str(x).strip()))[:12]
            course["materials"] = materials.clean(course.get("materials"), self.files)
            old = self.course(course.get("id") or "") or {}
            for m in old.get("materials", []):  # files the teacher removed
                if m.get("id") not in {x["id"] for x in course["materials"]}:
                    self.files.delete(m.get("id", ""))
            if not course.get("id"):
                course["id"] = slug(course.get("code") or course.get("title") or "class") + "-" + uuid.uuid4().hex[:4]
                course["createdAt"] = datetime.now().isoformat(timespec="seconds")
            course["updatedAt"] = datetime.now().isoformat(timespec="seconds")
            for i, c in enumerate(self.data["courses"]):
                if c["id"] == course["id"]:
                    self.data["courses"][i] = {**c, **course}
                    break
            else:
                self.data["courses"].append(course)
            self.save()
            return self.course(course["id"])

    def delete(self, cid: str) -> None:
        with self.lock:
            for m in (self.course(cid) or {}).get("materials", []):
                self.files.delete(m.get("id", ""))
            self.data["courses"] = [c for c in self.data["courses"] if c["id"] != cid]
            self.data["stats"].pop(cid, None)
            self.save()

    def record(self, cid: str, mode: str, new_session: bool) -> None:
        with self.lock:
            s = self.data["stats"].setdefault(cid, {"questions": 0, "sessions": 0, "modes": {}, "lastAt": None})
            s["questions"] += 1
            s["sessions"] += 1 if new_session else 0
            s["modes"][mode or "ask"] = s["modes"].get(mode or "ask", 0) + 1
            s["lastAt"] = datetime.now().isoformat(timespec="seconds")
            day = date.today().isoformat()
            self.data["activity"][day] = self.data["activity"].get(day, 0) + 1
            self.save()


    # ---- activities ----

    def activity(self, aid: str) -> dict | None:
        return next((a for a in self.data["activities"] if a["id"] == aid), None)

    def add_activity(self, cid: str, inputs: dict, act: dict, source: str) -> dict:
        with self.lock:
            rec = {"id": uuid.uuid4().hex[:10], "course": cid, "status": "draft", "source": source,
                   "createdAt": learning.now(), "updatedAt": learning.now(), "starts": 0, "completions": 0,
                   "inputs": inputs, "activity": act}
            self.data["activities"].insert(0, rec)
            self.save()
            return rec

    def update_activity(self, aid: str, **fields) -> dict | None:
        with self.lock:
            a = self.activity(aid)
            if a:
                a.update(fields, updatedAt=learning.now())
                self.save()
            return a

    def count_activity(self, aid: str, kind: str) -> None:
        with self.lock:
            a = self.activity(aid)
            if a and kind in ("starts", "completions"):
                a[kind] = a.get(kind, 0) + 1
                self.save()

    def delete_activity(self, aid: str) -> None:
        with self.lock:
            self.data["activities"] = [a for a in self.data["activities"] if a["id"] != aid]
            self.data["submissions"].pop(aid, None)
            self.data["answerLog"].pop(aid, None)
            self.save()

    def log_answer(self, aid: str, sid: str, key: str, choice: int) -> None:
        """Records a student's multiple-choice pick: the first one counts toward 'right on first try'."""
        with self.lock:
            a = self.activity(aid)
            if not a or a["status"] != "published":
                return
            q = self.data["answerLog"].setdefault(aid, {}).setdefault(sid, {}).setdefault(key, {"first": choice, "wrong": []})
            step, _, k = key.partition("-")
            try:
                right = a["activity"]["steps"][int(step)]["questions"][int(k)].get("answer")
            except (ValueError, IndexError, KeyError):
                return
            if choice != right and choice not in q["wrong"]:
                q["wrong"].append(choice)
            self.save()

    def unused_material_files(self) -> list[str]:
        used = {m.get("id") for c in self.data["courses"] for m in c.get("materials", [])}
        return [mid for mid in self.files.ids() if mid not in used]

    def submit(self, aid: str, sid: str, rec: dict) -> dict:
        with self.lock:
            subs = self.data["submissions"].setdefault(aid, {})
            prev = subs.get(sid) or {}
            rec.update(student=sid, submittedAt=learning.now(), attempt=prev.get("attempt", 0) + 1,
                       feedback=prev.get("feedback"))
            subs[sid] = rec
            self.save()
            return rec

    def give_feedback(self, aid: str, sid: str, score: str, comment: str) -> dict | None:
        with self.lock:
            rec = self.data["submissions"].get(aid, {}).get(sid)
            if rec:
                rec["feedback"] = {"score": score[:20], "comment": comment[:4000], "at": learning.now()}
                self.save()
            return rec

    # ---- learning ----

    def profile(self, cid: str, sid: str, name: str = "") -> dict:
        with self.lock:
            p = self.data["profiles"].setdefault(cid, {}).setdefault(sid, learning.empty_profile(name))
            if name and p.get("name") != name:
                p["name"] = name
            return json.loads(json.dumps(p))  # a copy

    def observe(self, cid: str, sid: str, observations: list[dict], source: str = "tutor") -> int:
        """Apply observations; returns how many the class has had since the tutor last reviewed itself."""
        with self.lock:
            p = self.data["profiles"].setdefault(cid, {}).setdefault(sid, learning.empty_profile())
            for o in observations:
                learning.apply_observation(p, o.get("topic", ""), o.get("evidence", ""), o.get("note", ""), source)
            self.data["reflect"][cid] = self.data["reflect"].get(cid, 0) + len(observations)
            self.save()
            return self.data["reflect"][cid]

    def set_canvas(self, cid: str, sid: str, summary: dict | None) -> None:
        with self.lock:
            p = self.data["profiles"].setdefault(cid, {}).setdefault(sid, learning.empty_profile())
            # Replace earlier Canvas evidence instead of counting the same grades twice.
            p["topics"] = {k: v for k, v in p["topics"].items() if v.get("source") != "canvas"}
            p["canvas"] = summary
            if summary:
                for topic, ev, note in canvas.canvas_evidence(summary.get("graded", [])):
                    learning.apply_observation(p, topic, ev, note, source="canvas")
            self.save()

    def clear_canvas(self, sid: str) -> None:
        with self.lock:
            for byid in self.data["profiles"].values():
                p = byid.get(sid)
                if p:
                    p["topics"] = {k: v for k, v in p["topics"].items() if v.get("source") != "canvas"}
                    p["canvas"] = None
            self.save()

    def reset_profile(self, cid: str, sid: str) -> None:
        with self.lock:
            self.data["profiles"].get(cid, {}).pop(sid, None)
            self.save()

    def add_suggestions(self, cid: str, items: list[dict]) -> None:
        with self.lock:
            self.data["reflect"][cid] = 0
            c = self.course(cid)
            if c is not None:
                c["suggestions"] = [x for x in c.get("suggestions", []) if x["status"] == "pending"][-6:] + items
                c["lastReflectAt"] = learning.now()
            self.save()

    def decide(self, cid: str, sug_id: str, approve: bool) -> None:
        with self.lock:
            c = self.course(cid)
            for x in (c or {}).get("suggestions", []):
                if x["id"] == sug_id and x["status"] == "pending":
                    x["status"] = "approved" if approve else "rejected"
                    if approve:
                        c.setdefault("teachingNotes", []).append(
                            {"id": x["id"], "title": x["title"], "note": x["note"], "approvedAt": learning.now()})
            if c is not None:
                c["suggestions"] = [x for x in c.get("suggestions", []) if x["status"] == "pending"]
            self.save()

    def remove_note(self, cid: str, note_id: str) -> None:
        with self.lock:
            c = self.course(cid)
            if c is not None:
                c["teachingNotes"] = [n for n in c.get("teachingNotes", []) if n["id"] != note_id]
            self.save()


class CanvasTokens:
    """Students' Canvas addresses and tokens, kept in their own file."""

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.Lock()
        self.data = json.loads(path.read_text()) if path.exists() else {}

    def get(self, sid: str) -> dict | None:
        return self.data.get(sid)

    def put(self, sid: str, value: dict | None) -> None:
        with self.lock:
            if value:
                self.data[sid] = value
            else:
                self.data.pop(sid, None)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.data, indent=2))
            os.chmod(self.path, 0o600)  # only this Mac user can read it


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:24] or "class"


# ---- Claude ------------------------------------------------------------------

def has_credentials() -> bool:
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    return (Path.home() / ".config" / "anthropic").exists()


def stream_tutor_reply(course: dict, messages: list[dict], profile: dict | None = None, extra: str = ""):
    """Yields text chunks of the tutor's answer."""
    try:
        import anthropic
    except ImportError:
        yield demo_reply(course, "The anthropic package isn't installed. Run: pip install -r requirements.txt")
        return
    if not has_credentials():
        yield demo_reply(course, None)
        return

    client = anthropic.Anthropic()
    try:
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=16000,
            thinking={"type": "adaptive"},
            output_config={"effort": "medium"},
            # If Claude Opus 5.5 declines a request, the API retries it on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            system=build_system_prompt(course, profile) + extra,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                yield text
            final = stream.get_final_message()
            if final.stop_reason == "refusal":
                yield "\n\n_I can't help with that one. Try rephrasing, or ask your instructor._"
            elif final.stop_reason == "max_tokens":
                yield "\n\n_(Answer cut short. Ask me to continue.)_"
    except anthropic.AuthenticationError:
        yield "\n\n**The tutor couldn't sign in to Claude.** Check the API key or run `ant auth login`, then restart the hub."
    except anthropic.RateLimitError:
        yield "\n\n**Too many questions at once.** Wait a few seconds and try again."
    except anthropic.APIStatusError as e:
        yield f"\n\n**Claude returned an error ({e.status_code}).** Try again in a moment."
    except anthropic.APIConnectionError:
        yield "\n\n**Couldn't reach Claude.** Check the internet connection and try again."


def demo_reply(course: dict, problem: str | None) -> str:
    name = TUTOR_NAME
    why = problem or (
        "Claude isn't connected yet, so this is a preview reply. To turn the tutor on, run "
        "`ant auth login` (or set `ANTHROPIC_API_KEY`) and restart the hub."
    )
    return (
        f"**Hi, I'm {name} for {course.get('code', '')} {course.get('title', '')}.**\n\n"
        f"{why}\n\n"
        "Once connected I'll answer from the course materials your instructor adds, quiz you, "
        "make flashcards and review your work step by step."
    )


# ---- HTTP --------------------------------------------------------------------

def query(path: str) -> dict:
    from urllib.parse import parse_qs, urlparse
    return {k: v[0] for k, v in parse_qs(urlparse(path).query).items()}


# What students can see of a course. Teachers get everything.
PUBLIC_COURSE = ("id", "code", "title", "professor", "color", "tutorName", "description", "competencies",
                 "customSkills", "activity", "modes", "starters")


def public_course(c: dict, published: int) -> dict:
    mats = c.get("materials", [])
    return {**{k: c.get(k) for k in PUBLIC_COURSE}, "activities": published,
            "materialCount": sum(1 for m in mats if m.get("readable")), "linkCount": sum(1 for m in mats if m.get("kind") == "link")}


class Handler(BaseHTTPRequestHandler):
    store: Store
    tokens: "CanvasTokens"
    sessions: auth.Sessions
    protocol_version = "HTTP/1.1"  # needed for the chunked (streamed) tutor replies

    def log_message(self, *args):  # quiet
        pass

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_UPLOAD:
            raise ValueError("too large")
        return json.loads(self.rfile.read(n) or b"{}")

    def _allowed(self) -> bool:
        if self.headers.get(HEADER) != "1":
            self._json({"error": "forbidden"}, 403)
            return False
        return True

    def is_teacher(self) -> bool:
        return self.sessions.valid(auth.cookie_token(self.headers.get("Cookie")))

    def _teacher(self) -> bool:
        """For teacher-only requests: answers 401 and returns False when not signed in."""
        if self.is_teacher():
            return True
        self._json({"error": "Sorry, you are not authorized to access the teacher view.", "auth": True}, 401)
        return False

    def login(self, b: dict):
        if self.sessions.too_many_failures():
            return self._json({"error": "Too many tries. Wait a minute and try again."}, 429)
        if not auth.check_password(str(b.get("password", ""))):
            self.sessions.failed()
            time.sleep(0.4)
            return self._json({"error": "Sorry, you are not authorized to access the teacher view."}, 401)
        token = self.sessions.create()
        body = json.dumps({"ok": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Set-Cookie", f"{auth.COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={auth.SESSION_HOURS * 3600}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def logout(self):
        self.sessions.end(auth.cookie_token(self.headers.get("Cookie")))
        body = b'{"ok": true}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Set-Cookie", f"{auth.COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/state":
            d, teacher = self.store.data, self.is_teacher()
            pub = {}
            for a in d["activities"]:
                if a["status"] == "published":
                    pub[a["course"]] = pub.get(a["course"], 0) + 1
            if teacher:
                courses = [{**c, "activities": pub.get(c["id"], 0)} for c in d["courses"]]
                return self._json({"courses": courses, "stats": d["stats"], "activity": d["activity"],
                                   "connected": has_credentials(), "model": MODEL, "teacher": True})
            return self._json({"courses": [public_course(c, pub.get(c["id"], 0)) for c in d["courses"]],
                               "stats": {}, "activity": {}, "connected": has_credentials(), "model": MODEL, "teacher": False})
        if path == "/api/teacher/session":
            return self._json({"teacher": self.is_teacher()})
        if path == "/api/profile":
            q = query(self.path)
            return self._json(self.profile_view(q.get("course", ""), q.get("student", "")))
        if path.startswith("/api/insights/"):
            if not self._teacher():
                return
            cid = path.rsplit("/", 1)[1]
            c = self.store.course(cid)
            if not c:
                return self._json({"error": "not found"}, 404)
            ins = learning.class_insights(c, self.store.data["profiles"].get(cid, {}))
            return self._json({**ins, "suggestions": c.get("suggestions", []), "teachingNotes": c.get("teachingNotes", []),
                               "lastReflectAt": c.get("lastReflectAt"), "untilReview": max(0, learning.REFLECT_EVERY - self.store.data["reflect"].get(cid, 0))})
        if path == "/api/activities":
            cid, teacher = query(self.path).get("course"), self.is_teacher()
            if teacher:
                items = [{k: v for k, v in a.items() if k != "inputs"} | {"objective": a["inputs"].get("objective", ""), "week": a["inputs"].get("week", ""), "submit": a["inputs"].get("submit", "yes"), "turnedIn": len(self.store.data["submissions"].get(a["id"], {}))}
                         for a in self.store.data["activities"] if not cid or a["course"] == cid]
            else:  # students: published activities only, without the teacher guide
                items = [{"id": a["id"], "course": a["course"], "status": a["status"], "week": a["inputs"].get("week", ""),
                          "submit": a["inputs"].get("submit", "yes"),
                          "activity": {k: a["activity"].get(k) for k in ("title", "hook", "minutes", "tool", "objective")}}
                         for a in self.store.data["activities"] if a["status"] == "published" and (not cid or a["course"] == cid)]
            return self._json({"activities": items})
        if path.startswith("/api/activities/") and path.endswith("/insights"):
            if not self._teacher():
                return
            a = self.store.activity(path.split("/")[3])
            return self._json(self.activity_insights(a) if a else {"error": "not found"}, 200 if a else 404)
        if path.startswith("/api/activities/"):
            if not self._teacher():
                return
            a = self.store.activity(path.rsplit("/", 1)[1])
            return self._json(a if a else {"error": "not found"}, 200 if a else 404)
        if path.startswith("/api/materials/"):  # /api/materials/<id>/<file name>
            if not self._teacher():
                return
            parts = path.split("/")
            from urllib.parse import unquote
            f = self.store.files.file(parts[3], unquote(parts[4])) if len(parts) == 5 else None
            if not f:
                return self._json({"error": "not found"}, 404)
            body = f.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{f.name}"')
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path.startswith("/api/activity/") and path.endswith("/submission"):  # a student's own turn-in
            sid = query(self.path).get("student", "")
            rec = self.store.data["submissions"].get(path.split("/")[3], {}).get(sid) if STUDENT_ID.match(sid) else None
            return self._json({"submission": rec})
        if path.startswith("/api/submissions/"):
            if not self._teacher():
                return
            parts = path.split("/")  # /api/submissions/<aid>[/<sid>/files/<name>]
            if len(parts) == 4:
                subs = sorted(self.store.data["submissions"].get(parts[3], {}).values(), key=lambda x: x["submittedAt"], reverse=True)
                return self._json({"submissions": subs})
            if len(parts) == 7 and parts[5] == "files":
                return self.send_upload(parts[3], parts[4], parts[6])
            return self._json({"error": "not found"}, 404)
        if path.startswith("/api/activity/"):  # what students see
            a = self.store.activity(path.rsplit("/", 1)[1])
            if not a or (a["status"] != "published" and not (query(self.path).get("preview") == "1" and self.is_teacher())):
                return self._json({"error": "This activity isn't available. Ask your instructor for a new link."}, 404)
            c = self.store.course(a["course"]) or {}
            act = {k: v for k, v in a["activity"].items() if k != "teacher"}
            return self._json({"id": a["id"], "status": a["status"], "aiHelp": a["inputs"].get("aiHelp", "yes") == "yes",
                               "submit": a["inputs"].get("submit", "yes") == "yes",
                               "course": {"id": c.get("id"), "code": c.get("code"), "title": c.get("title"), "professor": c.get("professor"), "color": c.get("color")},
                               "tutor": TUTOR_NAME, "activity": act})
        if path.startswith("/a/"):
            path = "/activity.html"
        if path.startswith("/api/prompt/"):
            if not self._teacher():
                return
            c = self.store.course(path.rsplit("/", 1)[1])
            return self._json({"prompt": build_system_prompt(materials.with_text(c, self.store.files))} if c else {"error": "not found"}, 200 if c else 404)
        name = "index.html" if path in ("/", "") else path.lstrip("/")
        f = (WEB_DIR / name).resolve()
        if WEB_DIR not in f.parents or not f.is_file():
            return self._json({"error": "not found"}, 404)
        types = {".html": "text/html; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".js": "text/javascript", ".css": "text/css", ".json": "application/json"}
        body = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", types.get(f.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if not self._allowed():
            return
        path = self.path.split("?")[0]
        if path == "/api/teacher/login":
            return self.login(self._body())
        if path == "/api/teacher/logout":
            return self.logout()
        if path == "/api/chat":
            return self.chat(self._body())
        teacher_only = (path in ("/api/courses", "/api/preview-prompt", "/api/materials", "/api/suggestions", "/api/notes/remove")
                        or path.startswith(("/api/activities", "/api/submissions/", "/api/reflect/")))
        if teacher_only and not self._teacher():
            self.close_connection = True
            return
        if path == "/api/courses":
            return self._json(self.store.upsert(self._body()))
        if path == "/api/preview-prompt":
            c = self._body()
            c["materials"] = materials.clean(c.get("materials"), self.store.files)
            return self._json({"prompt": build_system_prompt(materials.with_text(c, self.store.files))})
        try:
            b = self._body()
        except ValueError:
            self.close_connection = True
            return self._json({"error": "That's too big to turn in (25 MB max). Try smaller files."}, 413)
        sid = b.get("student", "")
        if path == "/api/profile/reset" and STUDENT_ID.match(sid):
            self.store.reset_profile(b.get("course", ""), sid)
            return self._json({"ok": True})
        if path == "/api/canvas/connect" and STUDENT_ID.match(sid):
            try:
                base = canvas.clean_base(b.get("base", ""))
                token = b.get("token", "").strip()
                if not token:
                    raise canvas.CanvasError("Paste your Canvas access token.")
                courses = canvas.list_courses(base, token)
            except canvas.CanvasError as e:
                return self._json({"error": str(e)}, 400)
            self.tokens.put(sid, {"base": base, "token": token, "connectedAt": learning.now()})
            return self._json({"ok": True, "courses": len(courses)})
        if path == "/api/canvas/sync" and STUDENT_ID.match(sid):
            return self.canvas_sync(sid, b.get("course", ""))
        if path == "/api/canvas/disconnect" and STUDENT_ID.match(sid):
            self.tokens.put(sid, None)
            self.store.clear_canvas(sid)
            return self._json({"ok": True})
        if path.startswith("/api/activities"):
            return self.activity_post(path, b)
        if path.startswith("/api/activity/") and path.endswith("/submit"):
            return self.turn_in(path.split("/")[3], b)
        if path.startswith("/api/submissions/") and path.endswith("/feedback"):
            parts = path.split("/")
            rec = self.store.give_feedback(parts[3], parts[4], str(b.get("score", "")), str(b.get("comment", "")))
            return self._json(rec if rec else {"error": "not found"}, 200 if rec else 404)
        if path == "/api/materials":  # a teacher uploads a file; it's linked to a course when the course is saved
            import base64
            try:
                data = base64.b64decode(b.get("data", ""), validate=True)
            except ValueError:
                return self._json({"error": "That file couldn't be read. Try again."}, 400)
            if not data:
                return self._json({"error": "That file is empty."}, 400)
            return self._json(self.store.files.save(str(b.get("name", "file")), data))
        if path.startswith("/api/activity/") and path.endswith("/answer"):
            if STUDENT_ID.match(sid) and re.fullmatch(r"\d{1,2}-\d{1,2}", str(b.get("key", ""))) and isinstance(b.get("choice"), int):
                self.store.log_answer(path.split("/")[3], sid, b["key"], b["choice"])
            return self._json({"ok": True})
        if path.startswith("/api/activity/") and path.endswith("/event"):
            self.store.count_activity(path.split("/")[3], {"start": "starts", "done": "completions"}.get(b.get("kind"), ""))
            return self._json({"ok": True})
        if path.startswith("/api/reflect/"):
            return self.reflect_now(path.rsplit("/", 1)[1])
        if path == "/api/suggestions":
            self.store.decide(b.get("course", ""), b.get("id", ""), b.get("action") == "approve")
            return self._json({"ok": True})
        if path == "/api/notes/remove":
            self.store.remove_note(b.get("course", ""), b.get("id", ""))
            return self._json({"ok": True})
        self._json({"error": "not found"}, 404)

    # ---- turning in work ----

    def turn_in(self, aid: str, b: dict):
        import base64
        a, sid = self.store.activity(aid), b.get("student", "")
        if not a or a["status"] != "published":
            return self._json({"error": "This assignment isn't open for turn-in."}, 404)
        if not STUDENT_ID.match(sid) or not str(b.get("name", "")).strip():
            return self._json({"error": "Add your name before turning in."}, 400)
        folder = UPLOAD_DIR / aid / sid
        files = []
        for f in (b.get("files") or [])[:5]:
            name = re.sub(r"[^A-Za-z0-9._ -]", "_", str(f.get("name", "file")))[:80].strip() or "file"
            try:
                data = base64.b64decode(f.get("data", ""), validate=True)
            except ValueError:
                return self._json({"error": f"{name} couldn't be read. Try attaching it again."}, 400)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
            files.append({"name": name, "size": len(data)})
        keep = {k: b.get(k) for k in ("answers", "reflection", "code", "outputs", "sheet", "sheetValues")}
        prev = self.store.data["submissions"].get(aid, {}).get(sid) or {}
        old_files = {f["name"]: f for f in prev.get("files", [])}
        if not files and b.get("keepFiles"):
            files = list(old_files.values())
        rec = self.store.submit(aid, sid, {"name": str(b["name"]).strip()[:60], "files": files, **keep})
        return self._json({"ok": True, "submittedAt": rec["submittedAt"], "attempt": rec["attempt"]})

    def send_upload(self, aid: str, sid: str, name: str):
        from urllib.parse import unquote
        f = (UPLOAD_DIR / aid / sid / unquote(name)).resolve()
        if UPLOAD_DIR.resolve() not in f.parents or not f.is_file():
            return self._json({"error": "not found"}, 404)
        body = f.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Content-Disposition", f'attachment; filename="{f.name}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # ---- activity builder ----

    def activity_post(self, path: str, b: dict):
        use_claude = has_credentials()
        try:
            if path in ("/api/activities/objectives", "/api/activities/questions", "/api/activities/build"):
                course = self.store.course(b.get("course", ""))
                if not course:
                    return self._json({"error": "Pick a class first."}, 400)
                inputs = {k: b.get(k) for k in ("week", "materials", "objective", "type", "minutes", "format", "setting", "level", "aiHelp", "submit", "notes", "answers")}
                inputs["materials"] = (inputs["materials"] or "")[:activities.MAX_MATERIALS]
                if path.endswith("objectives"):
                    return self._json({"objectives": activities.suggest_objectives(course, inputs, use_claude), "template": not use_claude})
                if not (inputs.get("objective") or "").strip():
                    return self._json({"error": "Add the skill or learning objective first."}, 400)
                if path.endswith("questions"):
                    return self._json({"questions": activities.follow_up_questions(course, inputs, use_claude), "template": not use_claude})
                act = activities.build(course, inputs, use_claude)
                return self._json(self.store.add_activity(course["id"], inputs, act, "claude" if use_claude else "template"))
            parts = path.split("/")  # /api/activities/<id>/<action>
            a = self.store.activity(parts[3]) if len(parts) == 5 else None
            if not a:
                return self._json({"error": "not found"}, 404)
            if parts[4] == "status":
                return self._json(self.store.update_activity(a["id"], status="published" if b.get("status") == "published" else "draft"))
            if parts[4] == "revise":
                feedback = (b.get("feedback") or "").strip()
                if not feedback:
                    return self._json({"error": "Say what to change."}, 400)
                act = activities.revise(self.store.course(a["course"]) or {}, a["inputs"], a["activity"], feedback, use_claude)
                return self._json(self.store.update_activity(a["id"], activity=act, source="claude"))
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:  # noqa: BLE001 - surface API problems to the teacher
            return self._json({"error": f"Claude didn't finish ({type(e).__name__}). Try again in a moment."}, 502)
        return self._json({"error": "not found"}, 404)

    # ---- learning endpoints ----

    def profile_view(self, cid: str, sid: str) -> dict:
        if not STUDENT_ID.match(sid) or not self.store.course(cid):
            return {"error": "unknown"}
        p = self.store.data["profiles"].get(cid, {}).get(sid) or learning.empty_profile()
        strong, weak = learning.strengths_and_gaps(p)
        topics = sorted(({"topic": k, **v} for k, v in p["topics"].items() if v["n"] >= 1), key=lambda t: t["score"])
        tok = self.tokens.get(sid)
        return {"strong": strong, "weak": weak, "topics": topics, "observations": p.get("observations", 0),
                "canvas": {"connected": bool(tok), "base": tok["base"] if tok else None, **(p.get("canvas") or {})},
                "learning": has_credentials()}

    def canvas_sync(self, sid: str, cid: str):
        tok, course = self.tokens.get(sid), self.store.course(cid)
        if not tok or not course:
            return self._json({"error": "Connect Canvas first."}, 400)
        try:
            courses = canvas.list_courses(tok["base"], tok["token"])
            match = canvas.match_course(courses, course.get("code", ""))
            if not match:
                return self._json({"error": f"No active Canvas course matches {course.get('code')}."}, 404)
            summary = canvas.course_summary(tok["base"], tok["token"], match["id"])
        except canvas.CanvasError as e:
            return self._json({"error": str(e)}, 400)
        summary.update({"course": match["name"], "syncedAt": learning.now()})
        self.store.set_canvas(cid, sid, summary)
        return self._json({"ok": True, "graded": len(summary["graded"]), "upcoming": len(summary["upcoming"]), "course": match["name"]})

    def reflect_now(self, cid: str):
        course = self.store.course(cid)
        if not course:
            return self._json({"error": "not found"}, 404)
        if not has_credentials():
            return self._json({"error": "Connect Claude first: the tutor needs it to review itself."}, 400)
        ins = learning.class_insights(course, self.store.data["profiles"].get(cid, {}))
        if not ins["topics"]:
            return self._json({"error": "Not enough student activity yet. Try again once students have studied."}, 400)
        try:
            items = learning.reflect(course, ins)
        except Exception as e:  # noqa: BLE001 - surface any API problem to the teacher
            return self._json({"error": f"The review didn't finish ({type(e).__name__}). Try again."}, 502)
        self.store.add_suggestions(cid, items)
        return self._json({"ok": True, "suggestions": len(items)})

    def activity_insights(self, a: dict) -> dict:
        """How students are doing on one activity, from what the hub actually recorded."""
        aid, act = a["id"], a["activity"]
        subs = self.store.data["submissions"].get(aid, {})
        log = self.store.data["answerLog"].get(aid, {})
        questions = []
        for i, step in enumerate(act.get("steps", [])):
            for k, q in enumerate(step.get("questions", [])):
                key = f"{i}-{k}"
                row = {"step": i + 1, "stepTitle": step.get("title", ""), "prompt": q.get("prompt", ""), "type": q.get("type")}
                if q.get("type") == "choice":
                    picks = [v for v in (s.get(key) for s in log.values()) if v]
                    wrong: dict[int, int] = {}
                    if picks:  # recorded as students answer
                        first_right = sum(1 for v in picks if v["first"] == q.get("answer"))
                        for v in picks:
                            for w in v["wrong"]:
                                wrong[w] = wrong.get(w, 0) + 1
                        n = len(picks)
                    else:  # older turn-ins only have the final answer
                        answers = [x for s in subs.values() for x in s.get("answers") or []
                                   if x.get("step") == i + 1 and x.get("prompt") == q.get("prompt") and x.get("correct") is not None]
                        n, first_right = len(answers), sum(1 for x in answers if x["correct"])
                        for x in answers:
                            if not x["correct"] and x.get("answer") in q.get("options", []):
                                w = q["options"].index(x["answer"])
                                wrong[w] = wrong.get(w, 0) + 1
                    top = max(wrong.items(), key=lambda kv: kv[1]) if wrong else None
                    row.update(answered=n, firstTry=first_right, correctOption=q["options"][q["answer"]] if 0 <= q.get("answer", -1) < len(q.get("options", [])) else "",
                               commonWrong={"option": q["options"][top[0]], "count": top[1]} if top and top[0] < len(q.get("options", [])) else None)
                else:
                    written = [x for s in subs.values() for x in s.get("answers") or []
                               if x.get("step") == i + 1 and x.get("prompt") == q.get("prompt") and str(x.get("answer") or "").strip()]
                    row.update(answered=len(written))
                questions.append(row)
        review = [q for q in questions if q["type"] == "choice" and q["answered"] >= 3 and q["firstTry"] / q["answered"] < 0.6]
        return {"starts": a.get("starts", 0), "completions": a.get("completions", 0), "turnedIn": len(subs),
                "respondents": len(set(log) | set(subs)), "questions": questions,
                "review": [{"step": q["step"], "stepTitle": q["stepTitle"], "prompt": q["prompt"],
                            "pct": round(100 * q["firstTry"] / q["answered"])} for q in review]}

    def do_DELETE(self):
        if not self._allowed() or not self._teacher():
            return
        if self.path.startswith("/api/courses/"):
            self.store.delete(self.path.rsplit("/", 1)[1])
            return self._json({"ok": True})
        if self.path.startswith("/api/activities/"):
            self.store.delete_activity(self.path.rsplit("/", 1)[1])
            return self._json({"ok": True})
        self._json({"error": "not found"}, 404)

    def chat(self, req: dict):
        if req.get("preview"):  # the editor's test chat, with the teacher's unsaved settings
            if not self._teacher():
                return
            course = dict(req.get("course") or {})
            course["materials"] = materials.clean(course.get("materials"), self.store.files)
        else:
            course = self.store.course(req.get("courseId", ""))
        if course:
            course = materials.with_text(course, self.store.files)
        if not course:
            return self._json({"error": "class not found"}, 404)
        history = [m for m in req.get("messages", []) if m.get("role") in ("user", "assistant") and m.get("content")]
        if not history or history[-1]["role"] != "user":
            return self._json({"error": "no question"}, 400)
        mode = req.get("mode", "")
        raw_history = [dict(m) for m in history]
        history[-1] = {"role": "user", "content": MODE_PREFIX.get(mode, "") + history[-1]["content"]}
        sid = req.get("student", "")
        learn = not req.get("preview") and STUDENT_ID.match(sid or "")
        profile = self.store.profile(course["id"], sid, str(req.get("name", ""))[:40]) if learn else None
        if not req.get("preview"):
            self.store.record(course["id"], mode, new_session=len(history) == 1)
        extra = ""
        act = self.store.activity(str(req.get("activityId", "")))
        if act and act["course"] == course["id"]:
            a, n = act["activity"], int(req.get("step") or 0)
            step = a["steps"][n] if 0 <= n < len(a["steps"]) else None
            extra = ("\n\nCURRENT ACTIVITY\nThe student is working on the class activity \"" + a["title"] + "\" (objective: " + a["objective"] + ")."
                     + (f" They are on step {n + 1}, \"{step['title']}\":\n{step['body']}\nQuestions: " + "; ".join(q["prompt"] for q in step["questions"]) if step else "")
                     + "\nGive hints and ask guiding questions, keep replies short, and don't give away answers to the activity's questions.")
            work = str(req.get("work") or "")[:4000]
            if work:
                extra += "\n\nThe student's current work (help them debug or improve it, but don't write the solution for them):\n" + work

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        try:
            reply = []
            for chunk in stream_tutor_reply(course, history, profile, extra):
                reply.append(chunk)
                data = chunk.encode()
                self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
        except (BrokenPipeError, ConnectionResetError):
            return  # student closed the page mid-answer
        if learn and has_credentials():
            threading.Thread(target=self.learn_from_turn, args=(course, sid, raw_history, "".join(reply)), daemon=True).start()

    def learn_from_turn(self, course: dict, sid: str, history: list[dict], reply: str) -> None:
        """Runs after the answer is sent, so the student never waits for it."""
        try:
            profile = self.store.profile(course["id"], sid)
            obs = learning.extract_signals(course, profile, history, reply)
            if not obs:
                return
            pending = self.store.observe(course["id"], sid, obs)
            if pending >= learning.REFLECT_EVERY:
                ins = learning.class_insights(course, self.store.data["profiles"].get(course["id"], {}))
                self.store.add_suggestions(course["id"], learning.reflect(self.store.course(course["id"]), ins))
        except Exception as e:  # noqa: BLE001 - learning is best-effort; never break the chat
            print(f"[learning] skipped: {type(e).__name__}: {e}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Tutor Hub")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8790)))  # hosts like Render set PORT
    ap.add_argument("--browser", action="store_true", help="open in a browser tab instead of a window")
    ap.add_argument("--no-open", action="store_true", help="just run the server")
    args = ap.parse_args()

    Handler.store = Store(DATA_FILE)
    Handler.tokens = CanvasTokens(CANVAS_FILE)
    Handler.sessions = auth.Sessions()
    for mid in Handler.store.unused_material_files():  # uploads from a course setup that was never saved
        folder = Handler.store.files.folder(mid)
        if time.time() - folder.stat().st_mtime > 86400:
            Handler.store.files.delete(mid)
    # On a personal computer the hub only answers this computer. A host like Render sets PORT,
    # and then the hub listens for outside visitors (the host adds HTTPS in front).
    host = os.environ.get("HOST") or ("0.0.0.0" if os.environ.get("PORT") else "127.0.0.1")
    server = ThreadingHTTPServer((host, args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Tutor Hub running at {url}  (Claude {'connected' if has_credentials() else 'not connected: preview replies'})")

    if args.no_open:
        server.serve_forever()
        return
    threading.Thread(target=server.serve_forever, daemon=True).start()
    if not args.browser:
        try:
            import webview  # pywebview
            webview.create_window("Tutor Hub", url, width=1320, height=860, min_size=(960, 640), background_color="#ecedea")
            webview.start()
            return
        except ImportError:
            pass
    webbrowser.open(url)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
