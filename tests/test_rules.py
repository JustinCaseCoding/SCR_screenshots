import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def setup(tmp_path, monkeypatch, language="en"):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    cfg = tmp_path / "scrinium"
    (cfg / "tools").mkdir(parents=True, exist_ok=True)
    (cfg / "config.json").write_text(json.dumps({"language": language}), encoding="utf-8")
    folder = tmp_path / "Pictures" / "Screenshots"
    folder.mkdir(parents=True)
    (cfg / "tools" / "screenshots.json").write_text(
        json.dumps({"folder": str(folder), "ocr": False}), encoding="utf-8")
    old = time.time() - 3600
    for name in ("Screenshot 2026-12-12 at 14.31.05.png", "other.jpg", "notes.txt"):
        path = folder / name
        path.write_bytes(b"x")
        os.utime(path, (old, old))
    return folder


def test_preview_does_not_rename(tmp_path, monkeypatch):
    from screenshots import preview

    folder = setup(tmp_path, monkeypatch)
    result = preview()
    assert result["moved"] == 2
    assert (folder / "other.jpg").exists()
    reasons = {item["name"]: item["reason"] for item in result["files"]}
    assert reasons["notes.txt"]


def test_start_renames_and_undo(tmp_path, monkeypatch):
    from screenshots import run_action, start

    folder = setup(tmp_path, monkeypatch)
    result = start()
    assert not result.get("error")
    names = sorted(path.name for path in folder.iterdir())
    assert any(name.endswith("_screenshot.png") and name[:4].isdigit() for name in names)
    assert any(name.endswith("_screenshot.jpg") and name[:4].isdigit() for name in names)
    assert "notes.txt" in names
    undone = run_action(result["data"]["run_id"])
    assert not undone.get("error")
    assert sorted(path.name for path in folder.iterdir()) == [
        "Screenshot 2026-12-12 at 14.31.05.png", "notes.txt", "other.jpg"]


def test_second_run_skips_named_files(tmp_path, monkeypatch):
    from screenshots import start

    folder = setup(tmp_path, monkeypatch)
    start()
    before = sorted(path.name for path in folder.iterdir())
    again = start()
    assert not again.get("error")
    assert sorted(path.name for path in folder.iterdir()) == before


def test_labels_use_ocr_word_or_fallback(tmp_path, monkeypatch):
    from screenshots.logic.rules import slug

    assert slug("Firefox — Settings 2026!") == "firefox-settings-2026"
    assert slug("") == ""
