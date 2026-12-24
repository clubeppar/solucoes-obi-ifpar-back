import argparse
import requests, re, json, zipfile, os.path
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor, as_completed
from pprint import pprint
from pathlib import Path

try:
    from scripts.problem_entry import normalize_data
except ModuleNotFoundError:
    from problem_entry import normalize_data

# global to print errors at end of program
invalid_zips = {}

BASE_URL = "https://olimpiada.ic.unicamp.br"
VERSION = "0.1"
AGENT_NAME = f"ANSWER-LINK-DOWNLOADER/{VERSION}"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = PROJECT_ROOT / "questions" / "answer_urls.json"
ANSWERS_PATH = str(PROJECT_ROOT / "questions" / "answers") + os.path.sep

def get_filtered_urls(data: dict[dict[dict[dict[dict]]]]):
    filtered = []
    folderNames = set()
    for year_key, year in data.items():
        for phase_key, phase in year.items():
            for level_key, level in phase.items():
                level: dict = level
                for name, info in level.items():
                    if not info["downloaded"]:
                        folderName = f"{year_key}_{phase_key}_{name}"
                        if folderName in folderNames: 
                            filtered.append(((info["zip"], True), folderName))
                            continue
                        # url has not been downloaded, append to download later
                        filtered.append((info["zip"], folderName))
                        folderNames.add(folderName)
    
    return filtered

def update_urls(urls: list[str]): # updates to True
    with JSON_PATH.open(encoding="utf-8") as file:
        answer_data = normalize_data(json.load(file))

    def mark_flag_as_downloaded(data, target_url):
        for phases in data.values():
            for levels in phases.values():
                for problems in levels.values():
                    for info in problems.values():
                        if info["zip"] == target_url:
                            info["downloaded"] = True

    for url in urls:
        # support either a string (downloaded zip url) or a (url, name) pair
        if isinstance(url, (list, tuple)) and len(url) > 0:
            target = url[0]
        else:
            target = url

        mark_flag_as_downloaded(answer_data, target)

    # dump all the urls back in the file
    with JSON_PATH.open("w", encoding="utf-8") as dump_file:
        json.dump(answer_data, dump_file, indent=2)


def download_zip(url: list[str, str], base_folder: str | None = None):
    # read at call time (not as the default value) so ANSWERS_PATH can be changed
    base_folder = base_folder or ANSWERS_PATH
    zip_url, name = url[0], url[1]
    
    if isinstance(zip_url, (tuple, list)):
        return True, zip_url
    
    print(f"downloading zip from url {url}")
    # get zip name from the url to use as a folder name
    subfolder = name

    res = requests.get(BASE_URL + zip_url, timeout=10, headers={"User-Agent": AGENT_NAME})

    if res.status_code != 200 and res.status_code != 201:
        invalid_zips[zip_url] = f"ERROR {res.status_code}"
        print(f"Could not access zip from page {BASE_URL+zip_url}, error: {res.status_code}")
        return False, zip_url # silently fail as to not prevent other downloads from working


    zip_bytes = BytesIO(res.content)
    try:
        with zipfile.ZipFile(zip_bytes) as zip:
            for info in zip.infolist():
                # validate file names to avoid names like "../../path" or absolute paths
                # allow normal filenames with dots and directories, but reject traversal/absolute
                name = info.filename
                # normalize separators
                name_norm = name.replace("\\", "/")

                # skip directory entries
                if name_norm.endswith("/"):
                    continue

                if name_norm.startswith("/") or os.path.isabs(name) or any(part == ".." for part in name_norm.split("/")):
                    invalid_zips[zip_url] = f"Bad File Name {name}"
                    print(f"zip at {zip_url} contained invalid file name \"{name}\", skipping")
                    return False, zip_url
            zip.extractall(base_folder + subfolder)
    except zipfile.BadZipFile:
        invalid_zips[zip_url] = "Bad Zip File"
        print(f"zip at {zip_url} was invalid, skipping")
        return False, zip_url
    except FileExistsError:
        return True, zip_url
    
    # success?
    return True, zip_url

def _no_progress(stage=None, current=None, total=None):
    pass

def download_zips_parallel(urls: list[list[str, str]], base_folder: str | None = None, max_workers=10, progress=None):
    # progress(stage, current, total) is called after each zip (see services/jobs.py)
    progress = progress or _no_progress
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_urls = {executor.submit(download_zip, url, base_folder): url for url in urls}
        stage = "Baixando gabaritos"
        progress(stage, 0, len(future_to_urls))

        for done, future in enumerate(as_completed(future_to_urls), start=1):
            progress(stage, done, len(future_to_urls))
            if future.result() and future.result()[0]:
                results.append(future.result()[1])
    
    return results

def main(years: set[str] | None = None, progress=None) -> dict:
    # errors of this run only (the dict is module level)
    invalid_zips.clear()

    with JSON_PATH.open(encoding="utf-8") as file:
        answer_data = normalize_data(json.load(file))

    if years:
        answer_data = {year: data for year, data in answer_data.items() if year in years}

    answer_urls = get_filtered_urls(answer_data)

    # download all the zips
    downloaded = download_zips_parallel(answer_urls, progress=progress)
    if progress: progress("Salvando")

    # update the urls file
    update_urls(downloaded)

    # pretty print all errors to stdout
    pprint(invalid_zips, indent=2)

    return {
        "downloaded": len({url[0] if isinstance(url, (list, tuple)) else url for url in downloaded}),
        "errors": dict(invalid_zips),
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Downloads the answer zips that were not downloaded yet")
    parser.add_argument("years", nargs="*", help="only these years (e.g. 2025 2024)")
    args = parser.parse_args()
    print(main(set(args.years) or None))
