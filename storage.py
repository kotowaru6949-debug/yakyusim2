from __future__ import annotations

import json
import os
from typing import Any, Dict, List

from models import LeagueState


SAVES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saves")


def _ensure_dir() -> None:
    os.makedirs(SAVES_DIR, exist_ok=True)


def slot_path(slot_name: str) -> str:
    safe = "".join(ch for ch in slot_name if ch.isalnum() or ch in ("_", "-"))
    if not safe:
        safe = "slot1"
    return os.path.join(SAVES_DIR, f"{safe}.json")


def save_game(state: LeagueState, slot_name: str = "slot1") -> str:
    _ensure_dir()
    path = slot_path(slot_name)
    data = state.to_dict()
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp_path, path)
    return path


def load_game(slot_name: str = "slot1") -> LeagueState:
    path = slot_path(slot_name)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return LeagueState.from_dict(data)


def list_saves() -> List[Dict[str, Any]]:
    _ensure_dir()
    entries: List[Dict[str, Any]] = []
    for fname in sorted(os.listdir(SAVES_DIR)):
        if not fname.endswith(".json"):
            continue
        slot = fname[:-5]
        fpath = os.path.join(SAVES_DIR, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                data = json.load(f)
            tid = data["player_team_id"]
            t = data["teams"][tid]
            entries.append(
                {
                    "slot": slot,
                    "team_name": t["name"],
                    "year": data["year"],
                    "date": data["current_date"],
                    "phase": data["phase"],
                    "record": f"{t['wins']}勝{t['losses']}敗{t['draws']}分",
                    "mtime": os.path.getmtime(fpath),
                }
            )
        except Exception:
            continue
    return entries
