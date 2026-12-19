"""Where things are: the route planner folder (whose trip library we read) and the journal's own data folder.

Both can be set in settings.json next to journal_app.py:
    {"planner": "C:\\Users\\you\\Documents\\GitHub\\sierra-route-planner",
     "data": "C:\\Users\\you\\Documents\\Trip Journal"}
Without it, the planner is looked for next to this folder, and data goes in Documents\\Trip Journal.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ROOT / "settings.json"


def settings() -> dict:
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def planner_dir() -> Path | None:
    s = settings().get("planner") or os.environ.get("TRIP_JOURNAL_PLANNER")
    tries = [Path(s)] if s else []
    tries += [ROOT.parent / "sierra-route-planner", Path.home() / "Documents" / "GitHub" / "sierra-route-planner"]
    for p in tries:
        if (p / "planner" / "library.py").exists():
            return p
    return None


def data_dir() -> Path:
    s = settings().get("data") or os.environ.get("TRIP_JOURNAL_DATA")
    p = Path(s) if s else Path.home() / "Documents" / "Trip Journal"
    p.mkdir(parents=True, exist_ok=True)
    return p


def library_module():
    """The route planner's library code, so both apps read trips the same way."""
    p = planner_dir()
    if p is None:
        raise RuntimeError("Could not find the route planner folder (sierra-route-planner). "
                           "Put its path in settings.json as \"planner\".")
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
    from planner import library  # noqa: E402
    return library


def library_dir() -> Path:
    s = settings().get("library") or os.environ.get("TRIP_JOURNAL_LIBRARY")
    return Path(s) if s else planner_dir() / "library"
