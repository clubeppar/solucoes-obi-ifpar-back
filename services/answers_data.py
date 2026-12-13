"""
Single access point for ``questions/answer_urls.json``.

The file is cached in memory and automatically reloaded when its modification
time changes (for example after the admin scripts rewrite it), so the server
never keeps serving stale data.
"""
import json
import os
import threading
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = PROJECT_ROOT / "questions" / "answer_urls.json"

_lock = threading.Lock()
_cache: dict = {}
_cache_mtime: float | None = None

def _sort_years(data: dict) -> dict:
    # numeric years first (ascending), anything unexpected at the end
    return dict(
        sorted(
            data.items(),
            key=lambda item: (not item[0].isdigit(), int(item[0]) if item[0].isdigit() else 0, item[0]),
        )
    )

def get_data(required: bool = True) -> dict:
    """
    Returns the parsed json (years sorted ascending).

    :param required: if True raises ``FileNotFoundError`` when the json does not
                     exist, otherwise returns an empty dict
    """
    global _cache, _cache_mtime

    try:
        mtime = os.path.getmtime(JSON_PATH)
    except FileNotFoundError:
        if required:
            raise FileNotFoundError(
                f"Missing url json file at '{JSON_PATH}', follow the README to fix"
            )
        return {}

    with _lock:
        if _cache_mtime != mtime:
            with JSON_PATH.open("r", encoding="utf-8") as json_file:
                _cache = _sort_years(json.load(json_file))
            _cache_mtime = mtime
        return _cache

def invalidate():
    """Forces the next ``get_data`` call to read the file again."""
    global _cache_mtime
    with _lock:
        _cache_mtime = None
