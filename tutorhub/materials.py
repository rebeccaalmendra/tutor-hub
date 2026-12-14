"""Course materials: files and links a teacher adds to a course.

Files are saved under data/materials/<material id>/ on this computer, with the text
the hub could pull out of them next to the file (text.txt). Musty only sees that text,
so the page tells teachers which materials it can actually read:

- Text, Markdown, CSV and HTML files: read directly.
- Word (.docx) and PowerPoint (.pptx): text pulled from the document.
- PDF: text pulled with pypdf, if it's installed. Scanned PDFs (pictures of pages) have no text.
- Anything else (images, .doc, .xlsx …): saved, but Musty can't read it.
- Links: saved and shown to Musty by title and address only. Musty can't open them.

Only signed-in teachers can upload, list or download materials.
"""

from __future__ import annotations

import html
import io
import re
import shutil
import uuid
import zipfile
from pathlib import Path

MAX_TEXT = 60_000        # characters of one material that go into the tutor's instructions
MAX_TOTAL_TEXT = 180_000  # across all of a course's materials
TEXT_TYPES = {".txt", ".md", ".csv", ".tsv", ".html", ".htm", ".json"}


def safe_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._ -]", "_", str(name or "file"))[:100].strip() or "file"


def new_id() -> str:
    return "m" + uuid.uuid4().hex[:12]


def valid_id(mid: str) -> bool:
    return bool(re.fullmatch(r"m[0-9a-f]{12}", mid or ""))


def extract_text(name: str, data: bytes) -> tuple[str, str]:
    """Returns (text, note). An empty text means Musty can't read the file; note says why."""
    ext = Path(name).suffix.lower()
    try:
        if ext in TEXT_TYPES:
            text = data.decode("utf-8", errors="replace")
            if ext in (".html", ".htm"):
                text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", text)))
            return _tidy(text), ""
        if ext == ".docx":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                xml = z.read("word/document.xml").decode("utf-8", errors="replace")
            xml = re.sub(r"</w:p>", "\n", xml)
            return _tidy(html.unescape(re.sub(r"<[^>]+>", "", xml))), ""
        if ext == ".pptx":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                slides = sorted((n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                                key=lambda n: int(re.search(r"\d+", n.rsplit("/", 1)[1]).group()))
                out = []
                for i, n in enumerate(slides, 1):
                    xml = z.read(n).decode("utf-8", errors="replace")
                    words = " ".join(html.unescape(t) for t in re.findall(r"<a:t>([^<]*)</a:t>", xml))
                    if words.strip():
                        out.append(f"Slide {i}: {words}")
            return _tidy("\n".join(out)), ""
        if ext == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError:
                return "", "PDF reading isn't installed. Run: pip install -r requirements.txt, then upload it again."
            reader = PdfReader(io.BytesIO(data))
            text = _tidy("\n".join((p.extract_text() or "") for p in reader.pages))
            return (text, "") if text else ("", "This PDF has no text Musty can read (it may be scanned pages).")
    except Exception:  # noqa: BLE001 - a broken file shouldn't stop the upload
        return "", "Musty couldn't read this file. It's saved, but try a .docx, .pdf or .txt version."
    return "", "Musty can't read this file type. It's saved, but upload a .pdf, .docx, .pptx or .txt for Musty to use it."


def _tidy(text: str) -> str:
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


class MaterialFiles:
    def __init__(self, root: Path):
        self.root = root

    def folder(self, mid: str) -> Path:
        return self.root / mid

    def save(self, name: str, data: bytes) -> dict:
        mid, name = new_id(), safe_name(name)
        text, note = extract_text(name, data)
        d = self.folder(mid)
        d.mkdir(parents=True, exist_ok=True)
        (d / name).write_bytes(data)
        if text:
            (d / "text.txt").write_text(text)
        return {"id": mid, "kind": "file", "file": {"name": name, "size": len(data)},
                "readable": bool(text), "words": len(text.split()), "note": note}

    def save_text(self, text: str) -> dict:
        """For materials saved before uploads existed, that were pasted as text."""
        mid = new_id()
        d = self.folder(mid)
        d.mkdir(parents=True, exist_ok=True)
        (d / "text.txt").write_text(text)
        return {"id": mid, "kind": "text", "readable": True, "words": len(text.split()), "note": ""}

    def text(self, mid: str) -> str:
        f = self.folder(mid) / "text.txt"
        return f.read_text() if valid_id(mid) and f.is_file() else ""

    def file(self, mid: str, name: str) -> Path | None:
        if not valid_id(mid):
            return None
        f = (self.folder(mid) / safe_name(name)).resolve()
        return f if f.is_file() and self.root.resolve() in f.parents and f.name != "text.txt" else None

    def exists(self, mid: str) -> bool:
        return valid_id(mid) and self.folder(mid).is_dir()

    def delete(self, mid: str) -> None:
        if valid_id(mid):
            shutil.rmtree(self.folder(mid), ignore_errors=True)

    def ids(self) -> list[str]:
        return [p.name for p in self.root.iterdir() if valid_id(p.name)] if self.root.is_dir() else []


def clean(items: list, files: MaterialFiles) -> list[dict]:
    """Keeps only the fields a teacher can set, and only files that were really uploaded."""
    out = []
    for m in items or []:
        if not isinstance(m, dict):
            continue
        title = str(m.get("title") or "").strip()[:120]
        use = str(m.get("use") or "").strip()[:500]
        if m.get("kind") == "link":
            url = str(m.get("url") or "").strip()[:1000]
            if re.match(r"^https?://\S+$", url):
                out.append({"id": m.get("id") if valid_id(m.get("id", "")) else new_id(), "kind": "link",
                            "title": title or url, "use": use, "url": url})
        elif m.get("kind") in ("file", "text") and files.exists(m.get("id", "")):
            keep = {k: m.get(k) for k in ("id", "kind", "file", "readable", "words", "note")}
            out.append({**keep, "title": title or (m.get("file") or {}).get("name", "Material"), "use": use})
    return out


def with_text(course: dict, files: MaterialFiles) -> dict:
    """A copy of the course with each readable material's text filled in, for the tutor's instructions."""
    total, mats = 0, []
    for m in course.get("materials", []) or []:
        m = dict(m)
        if m.get("kind") in ("file", "text") and m.get("readable"):
            text = files.text(m.get("id", ""))[:MAX_TEXT]
            text = text[:max(0, MAX_TOTAL_TEXT - total)]
            total += len(text)
            m["text"] = text
        mats.append(m)
    return {**course, "materials": mats}
