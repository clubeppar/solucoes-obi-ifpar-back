#!/usr/bin/env bash

# Build of the production server (Render): installs the dependencies and downloads the problems and answers that the site will have.

# Render > Settings > Build Command:  bash build.sh

# Years read from the "provas passadas" pages of the OBI: environment variable OBI_DEFAULT_YEARS, separated by commas (e.g. 2025,2024,2023).
# The current edition is not there yet, so it is added by the links below.
set -euo pipefail

YEARS="${OBI_DEFAULT_YEARS:-2025,2024,2023,2022}"
YEARS="${YEARS//,/ }"

# Current edition: one "<phase> <link>" per line (phases: 0, 1, 2, 3 or cf).
CURRENT_YEAR=2026
CURRENT_PAGES="
1  https://olimpiada.ic.unicamp.br/resultados/fase1/programacao/cadernos/
1  https://olimpiada.ic.unicamp.br/resultados/fase1b/programacao/cadernos/
2  https://olimpiada.ic.unicamp.br/resultados/fase2/programacao/cadernos/
cf https://olimpiada.ic.unicamp.br/resultados/cfobi/programacao/cadernos/
3  https://olimpiada.ic.unicamp.br/resultados/fase3/programacao/cadernos/
"

start=$SECONDS

echo "==> Installing the dependencies"
pip install -r requirements.txt

echo "==> Problems of $YEARS (provas passadas)"
python scripts/update_urls.py $YEARS

echo "==> Problems of $CURRENT_YEAR (by link)"
while read -r phase url; do
    [ -z "$phase" ] && continue
    python scripts/add_by_link.py "$CURRENT_YEAR" "$phase" "$url"
done <<< "$CURRENT_PAGES"

echo "==> Downloading the answers"
python scripts/download_answers.py $CURRENT_YEAR $YEARS

echo "==> Build done in $(( (SECONDS - start) / 60 )) min"
echo "Answers: $(ls questions/answers | wc -l) problems, $(du -sh questions/answers | cut -f1)"
