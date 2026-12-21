"""
Single access point for ``questions/answer_urls.json``.

The file is cached in memory and automatically reloaded when its modification
time changes (for example after the admin scripts rewrite it), so the server
never keeps serving stale data.
"""
import hashlib
import json
import os
import threading
from pathlib import Path

from scripts.problem_entry import normalize_data

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = PROJECT_ROOT / "questions" / "answer_urls.json"

_lock = threading.Lock()
_cache: dict = {}
_cache_mtime: float | None = None
_cache_version: str = ""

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
    Returns the parsed json (years sorted ascending), with every problem in
    the dict format ``{"zip", "downloaded", "pdf"}`` (see ``scripts/problem_entry.py``).

    :param required: if True raises ``FileNotFoundError`` when the json does not
                     exist, otherwise returns an empty dict
    """
    global _cache, _cache_mtime, _cache_version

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
            raw = JSON_PATH.read_bytes()
            _cache = _sort_years(normalize_data(json.loads(raw.decode("utf-8"))))
            _cache_version = hashlib.sha1(raw).hexdigest()[:16]
            _cache_mtime = mtime
        return _cache

def get_version() -> str:
    """
    Short hash of the current json content. Changes whenever the questions
    change, so clients can keep a cached copy and only download it again
    when this value is different.
    """
    get_data(required=False)
    return _cache_version

def invalidate():
    """Forces the next ``get_data`` call to read the file again."""
    global _cache_mtime
    with _lock:
        _cache_mtime = None
