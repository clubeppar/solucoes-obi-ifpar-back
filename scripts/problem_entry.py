"""
Format of each problem inside ``questions/answer_urls.json``:
    "pizzaria": {
        "zip": "/static/extras/obi2025/gabaritos/2025f1pj_pizzaria.zip",
        "downloaded": true,
        "pdf": "https://olimpiada.ic.unicamp.br/static/extras/obi2025/provas/ProvaOBI2025_f1p1.pdf"
    }
``pdf`` is ``null`` when the exam PDF was not found. The old format
(``[zip, downloaded]``) is still accepted and converted when read.
"""

def make_problem(zip_url: str, downloaded: bool = False, pdf: str | None = None) -> dict:
    return {"zip": zip_url, "downloaded": bool(downloaded), "pdf": pdf}

def normalize_problem(info) -> dict:
    """Converts any supported format to the dict format."""
    if isinstance(info, dict):
        return make_problem(info.get("zip"), info.get("downloaded", False), info.get("pdf"))
    if isinstance(info, (list, tuple)):
        zip_url = info[0] if len(info) > 0 else None
        downloaded = info[1] if len(info) > 1 else False
        pdf = info[2] if len(info) > 2 else None
        return make_problem(zip_url, downloaded, pdf)
    raise ValueError(f"Unsupported problem format: {info!r}")

def normalize_data(data: dict) -> dict:
    """Returns a copy of the whole json with every problem in the dict format."""
    return {
        year: {
            phase: {
                level: {name: normalize_problem(info) for name, info in problems.items()}
                for level, problems in levels.items()
            }
            for phase, levels in phases.items()
        }
        for year, phases in data.items()
    }
