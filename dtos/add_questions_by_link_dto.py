from errors.missing_field import MissingField
from errors.invalid_field import InvalidField
from scripts.add_by_link import is_allowed_url, ALLOWED_HOST

PHASES = ("cf", "0", "1", "2", "3")

class AddQuestionsByLinkDTO:
    def __init__(self, year, phase, url, download=False):
        # numbers are accepted too: {"year": 2026, "phase": 1}
        self.year = str(year).strip() if year is not None else None
        self.phase = str(phase).strip().lower() if phase is not None else None
        self.url = url.strip() if isinstance(url, str) else url
        self.download = bool(download)

        self.validate()

    def validate(self):
        if not self.year:
            raise MissingField("Missing field \"year\"")
        if not (self.year.isdigit() and len(self.year) == 4):
            raise InvalidField("Invalid field \"year\", must be a year like 2026")

        if not self.phase:
            raise MissingField("Missing field \"phase\"")
        if self.phase not in PHASES:
            raise InvalidField(f"Invalid field \"phase\", not in {list(PHASES)}")

        if not self.url:
            raise MissingField("Missing field \"url\"")
        if not isinstance(self.url, str) or not is_allowed_url(self.url):
            raise InvalidField(f"Invalid field \"url\", must be a link of {ALLOWED_HOST}")
