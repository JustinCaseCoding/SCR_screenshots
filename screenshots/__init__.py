from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from .logic.rules import (  # noqa: E402
    ID,
    Plan,
    apply_plan,
    check_folder,
    list_runs,
    load_settings,
    plan_folder,
    resolve_folder,
    say,
    undo_run,
)

NAME = "Screenshot Renamer"
BETA = False

SETTINGS = {
    "folder": (str, "", "screenshots folder; empty means Pictures/Screenshots"),
    "ocr": (bool, True, "read the first text line with tesseract when it is installed"),
}


def _effective(folder=None, ocr=None):
    saved = load_settings()
    chosen = str(folder) if folder else saved.get("folder", "")
    use_ocr = saved.get("ocr", True) if ocr is None else bool(ocr)
    return resolve_folder(chosen), use_ocr


def check() -> tuple:
    folder, _ocr = _effective()
    return check_folder(folder)


def _items(plan: Plan) -> list:
    items = []
    for path in plan.files:
        items.append({
            "name": os.path.basename(path.src),
            "target": os.path.basename(path.dst),
            "reason": "",
            "size": path.size,
        })
    for name, why in plan.skipped:
        if name.startswith("("):
            continue
        items.append({"name": name, "target": "", "reason": why, "size": 0})
    return items


def preview(folder=None, ocr=None) -> dict:
    chosen, use_ocr = _effective(folder, ocr)
    ok, why = check_folder(chosen)
    if not ok:
        return {"files": [], "checked": 0, "error": why}
    plan = plan_folder(chosen, use_ocr)
    items = _items(plan)
    return {
        "files": items,
        "checked": len(items),
        "moved": len(plan.files),
        "skipped": len(plan.skipped),
    }


def start(folder=None, ocr=None) -> dict:
    chosen, use_ocr = _effective(folder, ocr)
    ok, why = check_folder(chosen)
    if not ok:
        return {"text": why, "actions": [], "data": {}, "error": True}
    plan = plan_folder(chosen, use_ocr)
    if not plan.files:
        return {
            "text": say(f"{ID}.no_files"),
            "actions": [],
            "data": {"renamed": 0, "skipped": len(plan.skipped), "folder": chosen},
        }
    run = apply_plan(plan)
    actions = []
    if run.run_id:
        actions.append((say(f"{ID}.undo"), run.run_id))
    data = {
        "renamed": len(run.moved),
        "skipped": len(plan.skipped),
        "folder": chosen,
        "run_id": run.run_id,
    }
    if run.error:
        return {
            "text": say(f"{ID}.done_with_errors", count=len(run.moved), reason=run.error),
            "actions": actions,
            "data": data,
            "error": True,
        }
    return {
        "text": say(f"{ID}.done", count=len(run.moved)),
        "actions": actions,
        "data": data,
    }


def run_action(key: str, **kwargs) -> dict:
    count, errors = undo_run(str(key))
    if errors and count == 0:
        return {
            "text": errors[0],
            "actions": [],
            "data": {"restored": 0, "errors": errors},
            "error": True,
        }
    text = say(f"{ID}.undo_done", count=count)
    if errors:
        text += " " + say(f"{ID}.undo_notes", count=len(errors))
    return {
        "text": text,
        "actions": [],
        "data": {"restored": count, "errors": errors},
    }


def history(limit: int = 20) -> dict:
    runs = list_runs(limit)
    rows = []
    for run in runs:
        rows.append({
            "run_id": run.run_id,
            "when": run.when,
            "renamed": len(run.moved),
            "undone": run.undone,
            "error": run.error,
        })
    return {
        "text": say(f"{ID}.history", count=len(rows)),
        "actions": [],
        "data": {"runs": rows},
    }


COMMANDS = {"history": (history, "show the latest runs")}
