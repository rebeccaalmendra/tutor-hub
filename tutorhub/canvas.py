"""Canvas LMS connection, one student at a time.

Each student connects their own Canvas account with a personal access token
(Canvas: Account → Settings → New access token). The hub then reads only that
student's own courses, assignments and scores, which they can already see in
Canvas. No teacher account and no class roster are involved.

The token is kept in data/canvas.json on this computer and is never sent back to
the browser. Some schools turn off personal access tokens; then this needs the
school's Canvas admin to set up a developer key instead.

Canvas REST API used:
    GET /api/v1/courses?enrollment_state=active
    GET /api/v1/courses/:id/assignments?include[]=submission
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone


class CanvasError(Exception):
    pass


def clean_base(url: str) -> str:
    url = url.strip().rstrip("/")
    if not re.match(r"^https://[a-z0-9.-]+(:\d+)?$", url, re.I) and not url.startswith("http://127.0.0.1"):
        raise CanvasError("Use your school's Canvas address, like https://yourschool.instructure.com")
    return url


def _get(base: str, token: str, path: str, params: dict | None = None) -> list | dict:
    url = f"{base}/api/v1/{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    out: list = []
    for _ in range(10):  # follow up to 10 pages
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read() or b"null")
                link = r.headers.get("Link", "")
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise CanvasError("Canvas didn't accept that access token. Make a new one and try again.")
            raise CanvasError(f"Canvas returned an error ({e.code}).")
        except (urllib.error.URLError, TimeoutError):
            raise CanvasError("Couldn't reach Canvas. Check the address and your internet connection.")
        if not isinstance(data, list):
            return data
        out.extend(data)
        nxt = re.search(r'<([^>]+)>;\s*rel="next"', link)
        if not nxt or not nxt.group(1).startswith(base):
            break
        url = nxt.group(1)
    return out


def list_courses(base: str, token: str) -> list[dict]:
    courses = _get(base, token, "courses", {"enrollment_state": "active", "per_page": 100})
    return [{"id": c["id"], "name": c.get("name", ""), "code": c.get("course_code", "")}
            for c in courses if isinstance(c, dict) and c.get("id") and not c.get("access_restricted_by_date")]


def match_course(courses: list[dict], code: str) -> dict | None:
    """Find the Canvas course for a hub course code: 'BUS 497' matches 'BUS-497-01' or 'BUS 497 (Fall)', not 'BUS 4970'."""
    m = re.match(r"\s*([A-Za-z]+)\s*[-_ ]?\s*(\d+)", code or "")
    if not m:
        return None
    pattern = re.compile(rf"(?<![A-Z]){m.group(1).upper()}[\s_-]*{m.group(2)}(?!\d)")
    for c in courses:
        if pattern.search(f"{c['code']} {c['name']}".upper()):
            return c
    return None


def course_summary(base: str, token: str, canvas_course_id: int) -> dict:
    """Graded and upcoming assignments for this student in one course."""
    items = _get(base, token, f"courses/{int(canvas_course_id)}/assignments",
                 {"include[]": "submission", "per_page": 100, "order_by": "due_at"})
    graded, upcoming = [], []
    today = datetime.now(timezone.utc)
    for a in items:
        sub = a.get("submission") or {}
        pts = a.get("points_possible") or 0
        score = sub.get("score")
        if score is not None and pts and sub.get("workflow_state") == "graded" and not sub.get("excused"):
            graded.append({"name": a.get("name", "Assignment"), "pct": round(100 * score / pts)})
        due = a.get("due_at")
        if due and not sub.get("submitted_at") and sub.get("workflow_state") in (None, "unsubmitted"):
            when = datetime.fromisoformat(due.replace("Z", "+00:00"))
            if when >= today:
                upcoming.append({"name": a.get("name", "Assignment"), "due": when.strftime("%a %b %d"), "at": due})
    upcoming.sort(key=lambda x: x["at"])
    return {"graded": graded[-30:], "upcoming": [{"name": u["name"], "due": u["due"]} for u in upcoming[:5]]}


def canvas_evidence(graded: list[dict]) -> list[tuple[str, str, str]]:
    """Turn assignment scores into topic evidence: (topic, evidence, note)."""
    out = []
    for g in graded:
        topic = re.sub(r"\s+", " ", g["name"]).strip()[:60]
        if g["pct"] >= 90:
            out.append((topic, "correct", f"Scored {g['pct']}% in Canvas"))
        elif g["pct"] < 70:
            out.append((topic, "incorrect", f"Scored {g['pct']}% in Canvas"))
    return out
