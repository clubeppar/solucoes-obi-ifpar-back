import json
import re
from pathlib import Path
from collections import defaultdict
from pprint import pprint
# Importando as funções do get_urls script 
import argparse
try:
    from scripts import get_urls
    from scripts.problem_entry import normalize_data, normalize_problem
except ModuleNotFoundError:
    import get_urls
    from problem_entry import normalize_data, normalize_problem

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = PROJECT_ROOT / "questions" / "answer_urls.json"

def load_existing_data() -> dict:
    #Carrega o JSON atual se ele existir, caso contrário retorna um dicionário vazio.
    if JSON_PATH.exists():
        try:
            with JSON_PATH.open("r", encoding="utf-8") as f:
                return normalize_data(json.load(f))
        except json.JSONDecodeError:
            print("Aviso: O arquivo JSON estava corrompido. Começando do zero.")
            return {}
    return {}

def select_new_years(json_years, web_scraped_years) -> dict:
    years = web_scraped_years.copy()
    for year in web_scraped_years:
        match = re.search(r"OBI(\d+)", year)
        if match.group(1) in json_years.keys():
            years.remove(f"/passadas/OBI{match.group(1)}/")

    return years


def merge_data(existing: dict, new_data: dict) -> dict:
    """
    Joins both jsons. Data scraped now wins (it may bring a new zip or pdf),
    but problems already downloaded keep ``downloaded`` if the zip is the same.
    """
    def tree():
        return defaultdict(tree)

    merged = tree()
    for year, phases in existing.items():
        for phase, levels in phases.items():
            for level, files in levels.items():
                for filename, data in files.items():
                    merged[year][phase][level][filename] = normalize_problem(data)
                    
    for year, phases in new_data.items():
        for phase, levels in phases.items():
            for level, files in levels.items():
                for filename, data in files.items():
                    data = normalize_problem(data)
                    old = existing.get(year, {}).get(phase, {}).get(level, {}).get(filename)
                    if old is not None:
                        old = normalize_problem(old)
                        if old["zip"] == data["zip"]:
                            data["downloaded"] = old["downloaded"]
                        if data["pdf"] is None:
                            data["pdf"] = old["pdf"]  # keeps a pdf filled by hand
                    merged[year][phase][level][filename] = data
                    
    return merged

def main(years_set: set[str] | None = None, refresh_existing: bool = False, progress=None) -> dict:
    """
    :param years_set: only these years (all of them if None)
    :param refresh_existing: also scrape the years already in the json (to
                             fill new fields such as ``pdf``) without losing
                             their ``downloaded`` flags
    """

    progress = progress or get_urls._no_progress
    progress("Lendo a lista de anos da OBI")
    web_scraped_years = get_urls.get_links(r"/passadas/", re.compile(r"^/passadas/OBI.+"))

    if years_set:
        web_scraped_years = [year for year in web_scraped_years if year[13:-1] in years_set]

    json_data = load_existing_data()

    if refresh_existing:
        years = list(web_scraped_years)
    else:
        years = select_new_years(json_years=json_data,web_scraped_years=web_scraped_years)
    pprint(f'Anos encontrados: {", ".join(years)}')


    # aproveitando a lógica de get_urls
    exams = get_urls.get_links_parallel(years, re.compile(r"^/passadas/OBI\d{4}.+programacao.+"),
                                        progress=progress, stage="Lendo as provas de cada ano")
    
    answer_urls = get_urls.get_zips_parallel(exams, re.compile(r".+\.zip"),
                                             progress=progress, stage="Lendo os gabaritos de cada prova")
    progress("Salvando")

    new_parsed_data = get_urls.parse_urls(answer_urls)

    # Junta os dois Jsons em um só
    final_data = merge_data(json_data, new_parsed_data)
    save_data(final_data)

    scraped_years = sorted(new_parsed_data)
    return {"years": scraped_years, "problems": get_urls.count_problems(new_parsed_data)}

def save_data(data: dict):
    JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    with JSON_PATH.open("w", encoding="utf-8") as dump_file:
        json.dump(data, dump_file, indent=2)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Adds the OBI years that are not in the json yet")
    parser.add_argument("years", nargs="*", help="only these years (e.g. 2025 2024)")
    parser.add_argument("--refresh", action="store_true", help="also scrape the years already in the json (fills the pdf links) keeping the downloaded flags")
    args = parser.parse_args()
    main(set(args.years) or None, refresh_existing=args.refresh)
