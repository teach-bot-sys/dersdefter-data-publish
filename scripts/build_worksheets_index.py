#!/usr/bin/env python3
"""Scan worksheets/ recursively and generate worksheets/index.json.

Safe to run both locally and from GitHub Actions. No manual JSON editing needed:
drop PDF/DOCX/DOC files into worksheets/<sinif>/<ders>/<dosya>.pdf and run this script.
Optional overrides can be placed in worksheets/metadata.json keyed by path relative
to worksheets/ (e.g. "10-sinif/ingilizce/Theme-1.pdf").
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

BASE_URL = "https://teach-bot-sys.github.io/dersdefter-data-publish/"
ALLOWED_EXTENSIONS = {".pdf", ".docx", ".doc"}
IGNORED_FILENAMES = {"readme.md", "index.json", "metadata.json"}

SUBJECT_MAP = {
    "ingilizce": "İngilizce",
    "english": "İngilizce",
    "matematik": "Matematik",
    "fizik": "Fizik",
    "kimya": "Kimya",
    "biyoloji": "Biyoloji",
    "tarih": "Tarih",
    "cografya": "Coğrafya",
    "felsefe": "Felsefe",
    "turk-dili-ve-edebiyati": "Türk Dili ve Edebiyatı",
    "turk_dili_ve_edebiyati": "Türk Dili ve Edebiyatı",
    "edebiyat": "Türk Dili ve Edebiyatı",
    "tde": "Türk Dili ve Edebiyatı",
    "turkce": "Türkçe",
    "fen-bilimleri": "Fen Bilimleri",
    "fen": "Fen Bilimleri",
    "sosyal-bilgiler": "Sosyal Bilgiler",
    "sosyal": "Sosyal Bilgiler",
    "din-kulturu": "Din Kültürü ve Ahlak Bilgisi",
    "din-kulturu-ve-ahlak-bilgisi": "Din Kültürü ve Ahlak Bilgisi",
    "dkab": "Din Kültürü ve Ahlak Bilgisi",
    "almanca": "Almanca",
    "fransizca": "Fransızca",
    "arapca": "Arapça",
    "bilisim": "Bilişim Teknolojileri",
    "bilisim-teknolojileri": "Bilişim Teknolojileri",
    "gorsel-sanatlar": "Görsel Sanatlar",
    "muzik": "Müzik",
    "beden-egitimi": "Beden Eğitimi",
    "hayat-bilgisi": "Hayat Bilgisi",
    "inkilap": "T.C. İnkılap Tarihi ve Atatürkçülük",
    "inkilap-tarihi": "T.C. İnkılap Tarihi ve Atatürkçülük",
    "rehberlik": "Rehberlik",
    "psikoloji": "Psikoloji",
    "sosyoloji": "Sosyoloji",
    "mantik": "Mantık",
    "saglik": "Sağlık Bilgisi",
    "teknoloji-tasarim": "Teknoloji ve Tasarım",
}

TURKISH_FOLD = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def slug_key(raw: str) -> str:
    folded = raw.translate(TURKISH_FOLD).lower().strip()
    folded = re.sub(r"[\s_]+", "-", folded)
    folded = re.sub(r"-+", "-", folded)
    return folded.strip("-")


def infer_grade(parts: tuple[str, ...]) -> str:
    for part in parts:
        key = slug_key(part)
        if "hazirlik" in key:
            return "Hazırlık"
        m = re.fullmatch(r"(\d{1,2})(?:-sinif|-snf|sinif)?", key)
        if m:
            num = int(m.group(1))
            if 1 <= num <= 12:
                return f"{num}. Sınıf"
        m2 = re.search(r"(?:^|-)(\d{1,2})-sinif(?:$|-)", key)
        if m2:
            num = int(m2.group(1))
            if 1 <= num <= 12:
                return f"{num}. Sınıf"
    return "Genel"


def humanize_slug(raw: str) -> str:
    cleaned = re.sub(r"[-_]+", " ", raw).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return "Genel"
    if cleaned == cleaned.lower():
        return " ".join(w.capitalize() for w in cleaned.split(" "))
    return cleaned


def infer_subject(parts: tuple[str, ...]) -> str:
    # Check folder segments excluding filename
    folders = parts[:-1]
    for folder in folders:
        key = slug_key(folder)
        if "hazirlik" in key or re.fullmatch(r"(\d{1,2})(?:-sinif|-snf|sinif)?", key):
            continue
        if key in SUBJECT_MAP:
            return SUBJECT_MAP[key]
        # Strip leading grade prefix like "10-sinif-ingilizce"
        stripped = re.sub(r"^\d{1,2}-sinif-", "", key)
        if stripped in SUBJECT_MAP:
            return SUBJECT_MAP[stripped]
        return humanize_slug(folder)
    return "Genel"


def infer_title(stem: str) -> str:
    cleaned = re.sub(r"[-_]+", " ", stem).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return stem
    if cleaned == cleaned.lower():
        return " ".join(w.capitalize() for w in cleaned.split(" "))
    return cleaned


def infer_program(stem: str) -> str:
    key = slug_key(stem)
    if "eski" in key or "legacy" in key:
        return "Eski Program"
    return "Maarif"


def git_updated_at(repo_root: Path, rel_path: str, file_path: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_root), "log", "-1", "--format=%cI", "--", rel_path],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        if out:
            dt = datetime.fromisoformat(out.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        pass
    mtime = file_path.stat().st_mtime
    return datetime.fromtimestamp(mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_index(repo_root: Path, worksheets_dir: Path | None = None) -> dict:
    ws_dir = worksheets_dir or (repo_root / "worksheets")
    ws_dir.mkdir(parents=True, exist_ok=True)

    metadata_path = ws_dir / "metadata.json"
    overrides: dict = {}
    if metadata_path.is_file():
        loaded = json.loads(metadata_path.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            overrides = loaded

    items = []
    for file_path in sorted(ws_dir.rglob("*")):
        if not file_path.is_file():
            continue
        if any(part.startswith(".") for part in file_path.relative_to(ws_dir).parts):
            continue
        if file_path.name.lower() in IGNORED_FILENAMES:
            continue
        ext = file_path.suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            continue

        rel_to_ws = file_path.relative_to(ws_dir)
        rel_ws_posix = rel_to_ws.as_posix()
        repo_rel_posix = f"worksheets/{rel_ws_posix}"
        raw_bytes = file_path.read_bytes()
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        meta = overrides.get(rel_ws_posix, {}) if isinstance(overrides.get(rel_ws_posix), dict) else {}

        grade = str(meta.get("grade") or infer_grade(rel_to_ws.parts)).strip()
        subject = str(meta.get("subject") or infer_subject(rel_to_ws.parts)).strip()
        title = str(meta.get("title") or infer_title(file_path.stem)).strip()
        program = str(meta.get("program") or infer_program(file_path.stem)).strip()
        description = str(meta.get("description") or "").strip()
        item_format = ext.lstrip(".").upper()
        url = BASE_URL + quote(repo_rel_posix, safe="/")
        updated_at = str(meta.get("updatedAt") or git_updated_at(repo_root, repo_rel_posix, file_path)).strip()
        item_id = hashlib.sha256(repo_rel_posix.encode("utf-8")).hexdigest()[:12]

        items.append({
            "id": item_id,
            "title": title,
            "grade": grade,
            "subject": subject,
            "program": program,
            "description": description,
            "format": item_format,
            "path": repo_rel_posix,
            "url": url,
            "sizeBytes": len(raw_bytes),
            "updatedAt": updated_at,
            "sha256": sha256,
        })

    items.sort(key=lambda x: (x["grade"], x["subject"], x["title"]))
    items.sort(key=lambda x: x["updatedAt"], reverse=True)

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    index_updated = items[0]["updatedAt"] if items else now_iso

    return {
        "schemaVersion": 1,
        "updatedAt": index_updated,
        "baseUrl": BASE_URL,
        "items": items,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--worksheets-dir", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    payload = build_index(args.repo_root.resolve(), args.worksheets_dir.resolve() if args.worksheets_dir else None)
    out_path = args.output or ((args.worksheets_dir or (args.repo_root / "worksheets")) / "index.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} with {len(payload['items'])} worksheet(s)")


if __name__ == "__main__":
    main()
