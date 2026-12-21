"""
Adds the problems of one OBI page given by its link, for pages that are not
in the usual "provas passadas" structure, e.g.:

    https://olimpiada.ic.unicamp.br/resultados/fase1/programacao/cadernos/

Year and phase are informed by whoever runs it (they are not read from the
page). Levels and exam PDFs are read from the page headings ("Nível ...").

Usage:
    python scripts/add_by_link.py 2026 1 https://olimpiada.ic.unicamp.br/resultados/fase1/programacao/cadernos/
"""
import argparse
import json
import re
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

try:
    from scripts import get_urls, update_urls
    from scripts.problem_entry import normalize_problem
except ModuleNotFoundError:
    import get_urls, update_urls
    from problem_entry import normalize_problem

ALLOWED_HOST = urlparse(get_urls.BASE_URL).hostname  # olimpiada.ic.unicamp.br
AGENT_NAME = f"ANSWER-LINK_ADD/{get_urls.VERSION}"


class PageError(Exception):
    """The page could not be read (network error or HTTP status)."""


def is_allowed_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.scheme in ("http", "https") and parsed.hostname == ALLOWED_HOST


def scrape_page(url: str, year: str, phase: str) -> list[dict]:
    """Returns the zips found in the page (``get_urls.parse_zips`` format)."""
    try:
        res = requests.get(url, timeout=15, headers={"User-Agent": AGENT_NAME})
    except requests.RequestException as e:
        raise PageError(f"Could not access the page: {e}") from e

    if res.status_code not in (200, 201):
        raise PageError(f"The page answered with HTTP {res.status_code}")

    document = BeautifulSoup(res.text, "html.parser")
    zips = get_urls.parse_zips(
        document, re.compile(r".+\.zip$", re.IGNORECASE), page_url=url, year=year, phase=phase
    )

    # downloads use BASE_URL + path: keep only the path (links may be absolute or relative)
    for item in zips:
        absolute = urljoin(url, item["link"])
        item["link"] = urlparse(absolute).path if is_allowed_url(absolute) else absolute

    return zips


def main(year: str, phase: str, url: str, progress=None) -> dict:
    """
    Scrapes ``url`` and merges its problems into the json under ``year`` and
    ``phase`` (problems already downloaded keep their ``downloaded`` flag).

    :returns: ``{"year", "phase", "problems": [{level, name, zip, pdf, new}]}``
    """
    progress = progress or get_urls._no_progress
    year, phase = str(year), str(phase).lower()

    progress("Lendo a página")
    zips = scrape_page(url, year, phase)
    parsed = json.loads(json.dumps(get_urls.parse_urls(zips)))

    existing = update_urls.load_existing_data()
    old_levels = existing.get(year, {}).get(phase, {})

    problems = []
    for level, level_problems in parsed.get(year, {}).get(phase, {}).items():
        for name, info in level_problems.items():
            info = normalize_problem(info)
            problems.append({
                "level": level,
                "name": name,
                "zip": info["zip"],
                "pdf": info["pdf"],
                "new": name not in old_levels.get(level, {}),
            })

    if problems:
        progress("Salvando")
        update_urls.save_data(update_urls.merge_data(existing, parsed))

    return {"year": year, "phase": phase, "problems": problems}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Adds the problems of an OBI page given by its link")
    parser.add_argument("year", help="year of the problems, e.g. 2026")
    parser.add_argument("phase", help="phase of the problems: 0, 1, 2, 3 or cf")
    parser.add_argument("url", help="link of the page (olimpiada.ic.unicamp.br)")
    args = parser.parse_args()

    if not is_allowed_url(args.url):
        raise SystemExit(f"Only links of {ALLOWED_HOST} are accepted")

    result = main(args.year, args.phase, args.url)
    for problem in result["problems"]:
        print(f"{'NEW ' if problem['new'] else '    '}[{problem['level'] or '-'}] {problem['name']}: {problem['zip']} | pdf: {problem['pdf']}")
    print(f"{len(result['problems'])} problems found")
