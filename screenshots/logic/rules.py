from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass, field

ID = "screenshots"
_HERE = os.path.dirname(os.path.abspath(__file__))
_TOOL_DIR = os.path.dirname(_HERE)
if _TOOL_DIR not in sys.path:
    sys.path.insert(0, _TOOL_DIR)

IMAGE_EXTENSIONS = ("png", "jpg", "jpeg", "webp", "bmp", "tif", "tiff")
_NAMED = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}(_[a-z0-9._-]+)?\.[a-zA-Z0-9]+$")
_FALLBACK = {}


def say(key: str, **tokens) -> str:
    global _FALLBACK
    value = None
    try:
        from scrinium import texts as host_texts
        value = host_texts.say(key, **tokens)
        if value == key or value == f"<{key}>":
            value = None
    except Exception:
        value = None
    if value is None:
        code = "en"
        try:
            with open(os.path.join(config_root(), "config.json"), encoding="utf-8") as fh:
                saved = json.load(fh)
            lang = str(saved.get("language", "en")).lower()
            if lang.startswith("de") or lang == "german":
                code = "de"
        except (OSError, ValueError):
            pass
        table = _FALLBACK.get(code)
        if table is None:
            import runpy
            path = os.path.join(_TOOL_DIR, "language", code + ".py")
            try:
                table = runpy.run_path(path).get("TEXTS", {})
            except Exception:
                table = {}
            if code != "en" and not table:
                path = os.path.join(_TOOL_DIR, "language", "en.py")
                try:
                    table = runpy.run_path(path).get("TEXTS", {})
                except Exception:
                    table = {}
            _FALLBACK[code] = table
        value = table.get(key)
        if value is None:
            value = key
        try:
            value = value.format(**tokens)
        except Exception:
            pass
    return str(value)


def config_root() -> str:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return os.path.join(xdg, "scrinium")
    if os.environ.get("APPDATA"):
        return os.path.join(os.environ["APPDATA"], "Scrinium")
    if os.name == "nt":
        return os.path.join(os.path.expanduser("~"), "Scrinium")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Scrinium")
    return os.path.join(os.path.expanduser("~"), ".config", "scrinium")


def settings_file() -> str:
    return os.path.join(config_root(), "tools", f"{ID}.json")


def runs_file() -> str:
    return os.path.join(config_root(), "tools", f"{ID}_runs.json")


def load_settings() -> dict:
    values = {"folder": "", "ocr": True}
    try:
        with open(settings_file(), encoding="utf-8") as fh:
            saved = json.load(fh)
        if isinstance(saved, dict):
            if isinstance(saved.get("folder"), str):
                values["folder"] = saved["folder"]
            if isinstance(saved.get("ocr"), bool):
                values["ocr"] = saved["ocr"]
    except (OSError, ValueError):
        pass
    return values


def resolve_folder(value: str) -> str:
    if value:
        return os.path.expanduser(value)
    return os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")


def check_folder(folder: str) -> tuple:
    if not folder:
        return False, say(f"{ID}.folder_missing", folder="")
    if not os.path.isdir(folder):
        return False, say(f"{ID}.folder_missing", folder=folder)
    if not os.access(folder, os.W_OK):
        return False, say(f"{ID}.no_access", folder=folder)
    return True, ""


def slug(text: str, limit: int = 48) -> str:
    low = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode("ascii")
    low = re.sub(r"[^a-z0-9]+", "-", low).strip("-")
    if len(low) > limit:
        low = low[:limit].rstrip("-")
    return low


def ocr_line(path: str) -> str:
    if not shutil.which("tesseract"):
        return ""
    try:
        done = subprocess.run(
            ["tesseract", path, "stdout", "--psm", "6"],
            capture_output=True, text=True, timeout=20,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if done.returncode != 0:
        return ""
    for line in done.stdout.splitlines():
        clean = line.strip()
        if len(clean) >= 3:
            return clean
    return ""


def already_named(name: str) -> bool:
    return bool(_NAMED.match(name))


@dataclass
class FilePlan:
    src: str
    dst: str
    size: int
    label: str
    renamed: bool = False


@dataclass
class Plan:
    folder: str
    files: list = field(default_factory=list)
    skipped: list = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.files)


def free_name(path: str, start: int = 1) -> tuple:
    stem, ext = os.path.splitext(path)
    number = start
    while os.path.exists(f"{stem}_{number:02d}{ext}"):
        number += 1
    return f"{stem}_{number:02d}{ext}", True


def plan_folder(folder: str, ocr: bool = True) -> Plan:
    plan = Plan(folder=folder)
    if not folder or not os.path.isdir(folder):
        return plan
    try:
        names = sorted(os.listdir(folder))
    except OSError as exc:
        plan.skipped.append(("(folder)", say(f"{ID}.folder_read_error", error=exc)))
        return plan
    taken: set = set()
    for name in names:
        path = os.path.join(folder, name)
        if not os.path.isfile(path):
            continue
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext not in IMAGE_EXTENSIONS:
            plan.skipped.append((name, say(f"{ID}.reason.not_image")))
            continue
        if already_named(name):
            plan.skipped.append((name, say(f"{ID}.reason.already_named")))
            continue
        try:
            mtime = os.path.getmtime(path)
            size = os.path.getsize(path)
        except OSError:
            plan.skipped.append((name, say(f"{ID}.reason.unreadable")))
            continue
        raw_label = ocr_line(path) if ocr else ""
        label = slug(raw_label) or "screenshot"
        stamp = time.strftime("%Y-%m-%d_%H-%M-%S", time.localtime(mtime))
        target = os.path.join(folder, f"{stamp}_{label}.{ext}")
        renamed = False
        if os.path.exists(target):
            target, renamed = free_name(target)
        key = os.path.normcase(os.path.abspath(target))
        if key in taken:
            target, renamed = free_name(target, start=2)
            key = os.path.normcase(os.path.abspath(target))
        taken.add(key)
        plan.files.append(FilePlan(
            src=os.path.abspath(path),
            dst=os.path.abspath(target),
            size=size,
            label=label,
            renamed=renamed,
        ))
    return plan


@dataclass
class Run:
    run_id: str
    when: float
    moved: list = field(default_factory=list)
    error: str = ""
    undone: bool = False


def _run_id() -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    existing = {item.get("run_id") for item in _read_runs()}
    if stamp not in existing:
        return stamp
    number = 2
    while f"{stamp}-{number}" in existing:
        number += 1
    return f"{stamp}-{number}"


def _read_runs() -> list:
    try:
        with open(runs_file(), encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
    except (OSError, ValueError):
        pass
    return []


def _write_runs(runs: list) -> None:
    path = runs_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(runs[-500:], fh, indent=1, ensure_ascii=False)
    except OSError:
        pass


def apply_plan(plan: Plan) -> Run:
    run = Run(run_id=_run_id(), when=time.time())
    if plan is None or not plan.files:
        return run
    for item in plan.files:
        try:
            os.replace(item.src, item.dst)
            run.moved.append((item.src, item.dst))
        except OSError as exc:
            run.error = str(exc)
    stored = _read_runs()
    stored.append({
        "run_id": run.run_id,
        "when": run.when,
        "moved": [[src, dst] for src, dst in run.moved],
        "error": run.error,
        "undone": False,
    })
    _write_runs(stored)
    return run


def list_runs(limit: int = 20) -> list:
    rows = []
    for rec in reversed(_read_runs()[-limit:]):
        rows.append(Run(
            run_id=str(rec.get("run_id", "")),
            when=float(rec.get("when", 0) or 0),
            moved=[tuple(item) for item in rec.get("moved", [])],
            error=str(rec.get("error", "") or ""),
            undone=bool(rec.get("undone", False)),
        ))
    return rows


def undo_run(run_id: str) -> tuple:
    runs = _read_runs()
    for rec in reversed(runs):
        if rec.get("run_id") != run_id:
            continue
        if rec.get("undone"):
            return 0, [say(f"{ID}.undo_failed")]
        count = 0
        errors = []
        for src, dst in reversed(rec.get("moved", [])):
            name = os.path.basename(dst)
            if not os.path.exists(dst):
                errors.append(say(f"{ID}.undo_missing", name=name))
                continue
            try:
                target = src
                if os.path.exists(target):
                    stem, ext = os.path.splitext(src)
                    number = 1
                    while os.path.exists(target):
                        target = f"{stem}_restored{number:02d}{ext}"
                        number += 1
                os.replace(dst, target)
                count += 1
            except OSError as exc:
                errors.append(say(f"{ID}.undo_error", name=name, reason=exc))
        rec["undone"] = True
        _write_runs(runs)
        return count, errors
    return 0, [say(f"{ID}.undo_failed")]
