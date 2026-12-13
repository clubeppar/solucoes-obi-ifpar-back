import requests, re, json
from bs4 import BeautifulSoup, Tag
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
from pathlib import Path
from urllib.parse import urljoin

try:
    from scripts.problem_entry import make_problem
except ModuleNotFoundError:
    from problem_entry import make_problem

BASE_URL = "https://olimpiada.ic.unicamp.br"
VERSION = "0.1"
AGENT_NAME = f"ANSWER-LINK_SCRAPE/{VERSION}"

def get_links(url: str, filter: re.Pattern = None):
    # get all links in the url relative to the obi website with an optional regex filter
    print(f"Getting from url: {url}")
    res = requests.get(BASE_URL + url, timeout=10, headers={"User-Agent": AGENT_NAME})
    
    if res.status_code != 200 and res.status_code != 201:
        print(f"Could not get links from page {BASE_URL+url}, error: {res.status_code}")
        return [] # silently fail as to not halt the entire program
        
    document = BeautifulSoup(res.text, "html.parser")

    links = document.find_all("a")
    if filter:
        filtered_links = []
        for link in links:
            filtered = filter.match(link.attrs["href"])
            if filtered != None:
                filtered_links.append(filtered.string)
    
        return filtered_links
    return links

def get_links_parallel(urls: list[str], filter: re.Pattern=None, max_workers=10):
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_urls = {executor.submit(get_links, url, filter): url for url in urls}

        for future in as_completed(future_to_urls):
            results.extend(future.result())
    
    return results

def get_zips(url: str, filter: re.Pattern = None):
    print(f"Getting from url: {url}")
    res = requests.get(BASE_URL + url, timeout=10, headers={"User-Agent": AGENT_NAME})
    
    if res.status_code != 200 and res.status_code != 201:
        print(f"Could not get links from page {BASE_URL+url}, error: {res.status_code}")
        return [] # silently fail as to not halt the entire program
        
    document = BeautifulSoup(res.text, "html.parser")

    return parse_zips(document, filter, page_url=BASE_URL + url)

def get_zips_parallel(urls: list[str], filter: re.Pattern=None, max_workers=10):
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_urls = {executor.submit(get_zips, url, filter): url for url in urls}

        for future in as_completed(future_to_urls):
            results.extend(future.result())
    
    return results

PDF_LINK = re.compile(r".+\.pdf$", re.IGNORECASE)

def find_level_heading(link: Tag) -> Tag | None:
    # closest previous heading (h4 > h3 > h2 > h1) that names a level ("Nível ...")
    for tag in ("h4", "h3", "h2", "h1"):
        title = link.find_previous(tag)
        if title is not None and re.match(r"Nível.+", title.get_text().strip()):
            return title
    return None

def find_exam_pdf(link: Tag, heading: Tag | None, page_url: str) -> str | None:
    """
    Absolute url of the exam PDF of the level ``link`` belongs to, looking at
    the previous PDF links under the same level heading. A link with "prova"
    in it is preferred (other PDFs may be comments/solutions).
    """
    candidates = []
    for pdf in link.find_all_previous("a", href=PDF_LINK):
        if find_level_heading(pdf) is not heading:
            break  # left the section of this level
        candidates.append(pdf.attrs["href"])

    if not candidates:
        return None

    chosen = next((href for href in candidates if "prova" in href.lower()), candidates[0])
    return urljoin(page_url, chosen)

def parse_zips(document: BeautifulSoup, filter: re.Pattern = None, page_url: str = BASE_URL + "/") -> dict:
    links: list[Tag] = document.find_all("a", href=True)
    
    res = []
    
    for link in links:
        if filter is not None and not filter.match(link.attrs["href"]): continue
        heading = find_level_heading(link)
        title = heading.get_text() if heading is not None else ""
        
        pmatch = re.match(re.compile(r"/static/extras/obi(\d{4})/.*?(cf|f\d+)", re.IGNORECASE), link.attrs["href"])
        
        year = pmatch.group(1)
        phase = pmatch.group(2)
        
        if phase[0] == "f": phase = phase[1]
        
        res.append({
            "link": link.attrs["href"],
            "pdf": find_exam_pdf(link, heading, page_url),
            "level": convert_level(title),
            "phase": phase,
            "year": year
        })
    
    return res

def convert_level(level: str) -> str:
    level = level.strip().lower()

    patterns = [
        (r"^nível\s*m.*$", "m"),
        (r"^nível\s*s.*$", "s"),
        (r"^nível\s*j.*$", "j"),
        (r"^nível\s*u.*$", "u"),
        (r"^nível\s*1$", "1"),
        (r"^nível\s*2$", "2"),
        (r"^nível\s*3$", "3"),
    ]

    for pattern, result in patterns:
        if re.match(pattern, level, re.IGNORECASE):
            return result

    return ""

def parse_urls(urls: list[dict]):
    def tree(): # on no value the dict creates a new dict
        return defaultdict(tree)

    parsed = tree()
    
    urls = sorted(urls, key=lambda url: (url["year"], url["phase"], url["level"]))
    
    for link in urls:
        data = make_problem(link["link"], False, link.get("pdf"))
        
        name = re.match(re.compile(r".+_(.+)\.zip"), link["link"]).group(1)

        parsed[link["year"]][link["phase"]][link["level"]][name] = data
    
    return parsed

def main(years_set: set[str] | None = None):
    # won't explain all the regex in here, just know they match the links needed
    years = get_links("/passadas/", re.compile(r"^/passadas/OBI.+"))
    if years_set:
        years = [year for year in years if year[13:-1] in years_set]

    exams = get_links_parallel(years, re.compile(r"^/passadas/OBI\d{4}.+programacao.+"))
    
    answer_urls = get_zips_parallel(exams, re.compile(r".+\.zip"))

    output_path = Path("questions/answer_urls.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # dump all the urls in a file
    with output_path.open("w") as dump_file:
        json.dump(parse_urls(answer_urls), dump_file, indent=2)
        
if __name__ == "__main__":
    main()
